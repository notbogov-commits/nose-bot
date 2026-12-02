"""Живые фоны из стоковых видео (Pexels): размытые, затемнённые, в цветах канала.

Клип один раз декодируется в маленькие кадры (320x180, 30 fps) и кешируется на диске,
во время рендера кадр размывается, тонируется и растягивается до 1920x1080.
"""
import pathlib, subprocess, functools
import numpy as np
import cv2

SW, SH, SFPS = 320, 180, 30
CACHE = pathlib.Path("/tmp/inside_broll_cache")


def prepare(name, src, start=0.0, dur=None):
    CACHE.mkdir(exist_ok=True)
    out = CACHE / f"{name}.npy"
    if out.exists():
        return
    cmd = ["ffmpeg", "-v", "error", "-ss", str(start), "-i", str(src)]
    if dur:
        cmd += ["-t", str(dur)]
    cmd += ["-vf", f"fps={SFPS},scale={SW}:{SH}:flags=area", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    raw = subprocess.check_output(cmd)
    arr = np.frombuffer(raw, np.uint8).reshape(-1, SH, SW, 3)
    np.save(out, arr)


@functools.lru_cache(None)
def _load(name):
    return np.load(CACHE / f"{name}.npy", mmap_mode="r")


def frame(name, t, speed=0.6, blur=2.0, bright=0.42, tint=(0.55, 0.85, 1.0), sat=0.55, zoom=0.04, dur=10.0):
    """Кадр фона (float RGB 1920x1080). t — секунды от начала сцены; плавный наезд камеры."""
    a = _load(name)
    n = len(a)
    pos = t * speed * SFPS
    period = 2 * (n - 1)
    pos = pos % period
    if pos > n - 1:                          # пинг-понг, чтобы не было скачка при повторе
        pos = period - pos
    i = int(pos)
    j = min(i + 1, n - 1)
    w = pos - i
    f = a[i].astype(np.float32) * (1 - w) + a[j].astype(np.float32) * w
    f /= 255.0
    # цвет: приглушаем насыщенность, тонируем в сине-бирюзовый, затемняем
    g = f.mean(2, keepdims=True)
    f = g + (f - g) * sat
    f = f * np.array(tint, np.float32) * bright
    if blur > 0:
        f = cv2.GaussianBlur(f, (0, 0), blur)
    # медленный наезд
    z = 1 + zoom * min(1.0, t / max(dur, 0.1))
    ch, cw = int(SH / z), int(SW / z)
    y0, x0 = (SH - ch) // 2, (SW - cw) // 2
    f = f[y0:y0 + ch, x0:x0 + cw]
    return cv2.resize(f, (1920, 1080), interpolation=cv2.INTER_CUBIC)


@functools.lru_cache(None)
def vignette(strength=0.55):
    yy, xx = np.mgrid[0:1080, 0:1920].astype(np.float32)
    r = np.sqrt(((xx - 960) / 960) ** 2 + ((yy - 540) / 540) ** 2) / 1.414
    return (1 - strength * np.clip(r, 0, 1) ** 1.6)[..., None]


@functools.lru_cache(None)
def _photo(path):
    im = cv2.cvtColor(cv2.imread(str(path)), cv2.COLOR_BGR2RGB)
    h, w = im.shape[:2]
    s = 1280 / w
    return cv2.resize(im, (1280, int(h * s)), interpolation=cv2.INTER_AREA).astype(np.float32) / 255


def photo(path, t, dur=10.0, blur=1.2, bright=0.5, tint=(0.75, 0.9, 1.0), sat=0.6, zoom=0.08,
          pan=(0.0, 0.0), focus=(0.5, 0.5)):
    """Фото (Викисклад) как живой фон: медленный наезд + панорама (Ken Burns), тон канала."""
    im = _photo(path)
    ih, iw = im.shape[:2]
    p = min(1.0, max(0.0, t / max(dur, 0.1)))
    p = p * p * (3 - 2 * p) * 0.6 + p * 0.4          # мягкий старт, без остановки
    z = 1 + zoom * p
    cw = iw / z
    ch = cw * 9 / 16
    if ch > ih:
        ch = ih / z; cw = ch * 16 / 9
    cx = iw * (focus[0] + pan[0] * p)
    cy = ih * (focus[1] + pan[1] * p)
    x0 = min(max(cx - cw / 2, 0), iw - cw)
    y0 = min(max(cy - ch / 2, 0), ih - ch)
    M = np.float32([[cw / 640, 0, x0], [0, ch / 360, y0]])
    f = cv2.warpAffine(im, M, (640, 360), flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
    g = f.mean(2, keepdims=True)
    f = (g + (f - g) * sat) * np.array(tint, np.float32) * bright
    if blur > 0:
        f = cv2.GaussianBlur(f, (0, 0), blur)
    return cv2.resize(f, (1920, 1080), interpolation=cv2.INTER_CUBIC)
