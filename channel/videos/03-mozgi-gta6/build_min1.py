"""Ролик 03 «Что в голове у прохожих из ГТА 6», первая минута (и чуть больше).

Хук в фирменных цветах канала (тёмно-синий + бирюза, как в 01) → знакомство → «по такому случаю меняю оформление»
→ переход: шторка от кубика, фон становится закатом Вайс-Сити, плашки — минималистичным интерфейсом
(розовый неон + бирюза, звёзды розыска) → «Врёшь и не краснеешь» → план из 6 звёзд → заставка канала → звезда 1.

Запуск: python3 build_min1.py              → render/min1.mp4
        python3 build_min1.py stills t…    → render/still_*.jpg
"""
import os
import sys, json, math, pathlib, subprocess, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import engine as en  # noqa: E402
from engine import *  # noqa
en.CAP_FIRST = True       # ролик 03: все строки с большой буквы
import broll  # noqa: E402
sys.path.insert(0, str(HERE))
import dogscene  # noqa: E402

PILOT = HERE.parent / "01-uverenno-vrut"
OUT = HERE / "render"
OUT.mkdir(exist_ok=True)
T = json.load(open(HERE / "audio" / "timings.json"))
CL = {int(k): v for k, v in json.load(open(HERE / "audio" / "clips.json")).items()}
MONO = "JetBrainsMono-Medium"

# ---------------------------------------------------------------- две темы: фирменная и «Вайс-Сити»
PINK = (255, 79, 163)
CYAN = (47, 230, 216)
PEACH = (255, 138, 91)
PURPLE = (42, 18, 64)
THEMES = {
    "orig": dict(acc=TEAL, acc2=VIOLET, fill=(18, 24, 40, 235), edge=(58, 70, 98), light=(205, 216, 232),
                 dim=(110, 122, 146), bg=BG, ink=BG),
    "vice": dict(acc=PINK, acc2=CYAN, fill=(30, 12, 44, 222), edge=(120, 60, 130), light=(246, 222, 236),
                 dim=(170, 128, 168), bg=(20, 8, 30), ink=(24, 8, 32)),
}
TH = dict(THEMES["orig"])
THEME = ["orig"]


def set_theme(name):
    THEME[0] = name
    TH.clear(); TH.update(THEMES[name])


def A():
    return TH["acc"]


# ---------------------------------------------------------------- монтажный лист
# Строки озвучки идут целиком (паузы внутри строки — естественные), между блоками — воздух.
SEQ = [0.4, 0, 0.6, 1, 0.8, 2, 0.7, 3, ("wipe", 1.5), 4, 0.6, 5, 0.6, 38, 0.8, 6, 0.4, ("sting", 4.6), ("ch1", 2.8), 7, 1.2]


class Cue:
    def __init__(self, s, e):
        self.s, self.e = s, e


C, PLACE, LINE, _t = {}, [], {}, 0.0
for it in SEQ:
    if isinstance(it, float):
        _t += it
    elif isinstance(it, tuple):
        C[it[0]] = Cue(_t, _t + it[1]); _t += it[1]
    else:
        d = T[it]["duration"]
        LINE[it] = Cue(_t, _t + d); PLACE.append((it, _t)); _t += d
END = _t
S0, L3 = C["sting"].s, C["ch1"].s
WIPE = C["wipe"].s - 0.25


def S(ln, j=0):
    """Начало предложения j строки ln (время ролика)."""
    return LINE[ln].s + CL[ln][j][1]


def E(ln, j=-1):
    return LINE[ln].s + CL[ln][j][2]


def at(ln, x):
    return LINE[ln].s + x


def WT(ln, j, word):
    """Примерный момент слова внутри предложения (по доле символов)."""
    s, a, b = CL[ln][j]
    i = s.find(word)
    return LINE[ln].s + a + (b - a) * max(0, i) / max(1, len(s))


# ---------------------------------------------------------------- типографика: только три стиля
def label(f, s, x, y, k=1.0, col=None, anchor="mm"):
    put_text(f, s.upper(), x, y, "Manrope-Bold", 34, col or A(), k, anchor)


def text(f, s, x, y, k=1.0, col=WHITE, anchor="mm"):
    put_text(f, s, x, y, "Manrope-Bold", 48, col, k, anchor)


def title(f, s, x, y, k=1.0, col=WHITE, anchor="mm", glow=0, scale=1.0):
    sz = max(8, int(80 * scale))
    put_text(f, s, x, y, "Unbounded-Black", sz, col, k, anchor, glow=glow)


def el(f, t, a, b, kind, s, x, y, col=None, anchor="mm", dy=24, fade=0.35, glow=0, scale=1.0):
    """Элемент: появляется снизу и уходит вниз тем же движением."""
    k = win(t, a, b, fade)
    if k <= 0:
        return 0.0
    yy = y + dy * (1 - k)
    if kind == "label":
        label(f, s, x, yy, k, col or A(), anchor)
    elif kind == "text":
        text(f, s, x, yy, k, col or WHITE, anchor)
    elif kind == "title":
        title(f, s, x, yy, k, col or WHITE, anchor, glow=glow, scale=scale)
    return k


# ---------------------------------------------------------------- плашка: высота по содержимому
PAD = 36
ROW = {"label": ("Manrope-Bold", 34, 50), "text": ("Manrope-Bold", 48, 64), "title": ("Unbounded-Black", 80, 104)}


def _wrap(s, fnt, size, maxw):
    out, cur = [], ""
    for w_ in s.split():
        test = (cur + " " + w_).strip()
        if text_size(test, fnt, size)[0] > maxw and cur:
            out.append(cur); cur = w_
        else:
            cur = test
    return out + ([cur] if cur else [])


def panel_layout(w, rows):
    inner = w - 2 * PAD
    y, items = PAD, []
    for r in rows:
        kind = r[0]
        if kind in ROW:
            fnt, size, lh = ROW[kind]
            s_ = r[1].upper() if kind == "label" else r[1]
            for ln in _wrap(s_, fnt, size, inner):
                items.append((kind, ln, r[2], y + lh / 2, r[3] if len(r) > 3 else None))
                y += lh
        elif kind == "gap":
            y += r[1]
        elif kind == "custom":
            items.append(("custom", r[2], None, y, r[3] if len(r) > 3 else None, r[1]))
            y += r[1]
    return y + PAD, items


@functools.lru_cache(48)
def plate(w, h, fill, edge, theme):
    """Плашка. В «Вайс-Сити» — минималистичный интерфейс: полупрозрачная, тонкая рамка, неоновые уголки."""
    if theme == "orig":
        return rrect((w, h), 24, fill, edge + (255,), 2)
    ss = 2
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], 14 * ss, fill=fill, outline=edge + (150,), width=2 * ss)
    L, th = 34 * ss, 4 * ss
    c = edge + (255,)
    for (x, y, sx, sy) in [(0, 0, 1, 1), (w * ss - 1, 0, -1, 1), (0, h * ss - 1, 1, -1), (w * ss - 1, h * ss - 1, -1, -1)]:
        d.line([(x, y + sy * th / 2), (x + sx * L, y + sy * th / 2)], fill=c, width=th)
        d.line([(x + sx * th / 2, y), (x + sx * th / 2, y + sy * L)], fill=c, width=th)
    return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255


def panel(f, t, a, b, x, y, w, rows, edge=None, fill=None, dx=40, dy=0, align="l", vcenter=False):
    k = win(t, a, b, 0.35)
    if k <= 0:
        return 0
    h, items = panel_layout(w, rows)
    y0 = (y - h / 2 if vcenter else y) + dy * (1 - k)
    x0 = x + dx * (1 - k)
    e_ = edge or (TH["edge"] if THEME[0] == "orig" else A())
    over(f, plate(int(w), int(h), fill or TH["fill"], e_, THEME[0]), int(x0), int(y0), k)
    tx = x0 + PAD if align == "l" else x0 + w / 2
    an = "lm" if align == "l" else "mm"
    for it in items:
        kind = it[0]
        kk = k * (ease((t - it[4]) / 0.35) if it[4] is not None else 1)
        if kind == "custom":
            it[1](f, x0 + PAD, y0 + it[3], w - 2 * PAD, kk)
            continue
        yy = y0 + it[3] + 12 * (1 - (kk / k if k else 0))
        col = it[2] if it[2] is not None else A()
        if kind == "label":
            label(f, it[1], tx, yy, kk, col, an)
        elif kind == "text":
            text(f, it[1], tx, yy, kk, col, an)
        elif kind == "title":
            title(f, it[1], tx, yy, kk, col, an)
    return h


def chip(f, s, x, y, k, col=WHITE, edge=None, size=48, font_name="Manrope-Bold", h=None):
    if k <= 0:
        return
    w, _ = text_size(s, font_name, size)
    h = h or int(size * 1.8)
    e_ = edge or (TH["edge"] if THEME[0] == "orig" else A())
    over(f, plate(int(w + 64), h, TH["fill"], e_, THEME[0]), int(x - w / 2 - 32), int(y - h / 2), k)
    put_text(f, s, x, y, font_name, size, col, k, "mm")


def chip_w(s, size=48, font_name="Manrope-Bold"):
    return text_size(s, font_name, size)[0] + 64


# ---------------------------------------------------------------- звезда розыска
@functools.lru_cache(64)
def star_icon(size, fill_q, col, edge):
    """Звезда: fill_q 0..10 — насколько залита (0 — контур)."""
    ss = 3
    Sz = size * ss
    img = Image.new("RGBA", (Sz, Sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    cx = cy = Sz / 2
    R, r = Sz * 0.48, Sz * 0.2
    pts = []
    for i in range(10):
        a = -math.pi / 2 + i * math.pi / 5
        rr = R if i % 2 == 0 else r
        pts.append((cx + rr * math.cos(a), cy + rr * math.sin(a) + Sz * 0.03))
    q = fill_q / 10
    if q > 0:
        d.polygon(pts, fill=tuple(int(c) for c in col) + (int(255 * q),))
    d.line(pts + [pts[0]], fill=tuple(edge) + (255,), width=int(Sz * 0.05), joint="curve")
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


def star(f, x, y, size, lit, k, t=0.0, pop_at=None):
    """Звезда с центром (x, y); lit 0..1; при зажигании — лёгкий «пульс» и свечение."""
    if k <= 0:
        return
    pop = 1.0
    if pop_at is not None and 0 <= t - pop_at < 0.5:
        pop = 1 + 0.25 * math.sin(math.pi * (t - pop_at) / 0.5)
    sz = int(size * pop)
    if lit > 0.05:
        g = radial(int(sz * 0.9), A(), 2.0)
        screen(f, g, int(x - g.shape[1] / 2), int(y - g.shape[0] / 2), 0.45 * lit * k)
    col = A()
    edge = tuple(int(c * (0.55 + 0.45 * lit) + 255 * 0.0) for c in (WHITE if lit < 0.5 else col))
    over(f, star_icon(sz, int(round(lit * 10)), col, edge), int(x - sz / 2), int(y - sz / 2), k)


# ---------------------------------------------------------------- фоны
_BG = {}


def _grain(seed=7, a=0.006):
    return np.random.default_rng(seed).normal(0, a, (H, W, 1)).astype(np.float32)


def orig_bg():
    """Фирменный фон канала: тёмно-синий, едва заметная сеть по краям, бирюзовый свет у кубика."""
    if "orig" not in _BG:
        f = background().copy()
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = ((xx - SPLIT_L) / 520) ** 2 + ((yy - CY - 40) / 400) ** 2
        f = f + np.exp(-r)[..., None] * np.array(TEAL, np.float32) / 255 * 0.04
        _BG["orig"] = np.clip(f + _grain(), 0, 1)
    return _BG["orig"]


@functools.lru_cache(4)
def palm(h, seed=0, lean=0.0):
    """Силуэт пальмы (альфа-маска float h×w)."""
    rnd = np.random.default_rng(seed)
    w = int(h * 0.9)
    ss = 2
    img = Image.new("L", (w * ss, h * ss), 0)
    d = ImageDraw.Draw(img)
    bx = w * ss * (0.5 - lean * 0.15)
    top = (w * ss * (0.5 + lean * 0.25), h * ss * 0.22)
    pts = []
    for i in range(41):
        u = i / 40
        x = bx + (top[0] - bx) * u + math.sin(u * math.pi) * w * ss * 0.06 * (1 if lean >= 0 else -1)
        y = h * ss - (h * ss - top[1]) * u
        pts.append((x, y))
    for i in range(40):
        wd = (14 - 6 * i / 40) * ss * h / 600
        d.line([pts[i], pts[i + 1]], fill=255, width=int(max(2, wd)))
    tx, ty = top
    for j in range(9):
        ang = -math.pi + j * math.pi / 8 + rnd.uniform(-0.12, 0.12)
        ln = h * ss * rnd.uniform(0.26, 0.36)
        droop = h * ss * rnd.uniform(0.08, 0.16)
        prev = (tx, ty)
        for s in range(1, 13):
            u = s / 12
            x = tx + math.cos(ang) * ln * u
            y = ty + math.sin(ang) * ln * u * 0.55 + droop * u * u
            wd = int(max(2, (12 * (1 - u) + 2) * ss * h / 600))
            d.line([prev, (x, y)], fill=255, width=wd)
            for side in (-1, 1):
                lx = x + side * math.sin(ang) * ln * 0.06 * (1 - u)
                ly = y + ln * 0.07 * (1 - u * 0.5)
                d.line([(x, y), (lx, ly)], fill=255, width=max(1, wd // 2))
            prev = (x, y)
    img = img.resize((w, h), Image.LANCZOS)
    return np.asarray(img, np.float32) / 255


def vice_bg():
    """Закат Вайс-Сити: фиолетовое небо → малиновый → персик у горизонта, солнце, пальмы, линия горизонта."""
    if "vice" not in _BG:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        v = yy / H
        stops = [(0, (16, 7, 30)), (0.42, (44, 14, 60)), (0.74, (112, 30, 88)), (1.0, (186, 72, 92))]
        f = np.zeros((H, W, 3), np.float32)
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            m = (v >= a) & (v <= b)
            u = ((v - a) / (b - a))[..., None]
            f = np.where(m[..., None], np.array(ca) / 255 * (1 - u) + np.array(cb) / 255 * u, f)

        def glow(cx, cy, rx, ry, col, a):
            r = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            return np.exp(-r)[..., None] * np.array(col, np.float32) / 255 * a
        # солнце за горизонтом справа, полосатое (ретро), очень мягко
        scx, scy, sr = W * 0.66, H * 0.86, 230
        d_ = np.sqrt((xx - scx) ** 2 + (yy - scy) ** 2)
        disk = np.clip((sr - d_) / 3, 0, 1)
        stripes = np.where((yy > scy - 40) & (((yy - scy) // 14) % 2 == 0), 0.0, 1.0)
        sun_col = (np.array(PEACH, np.float32) / 255 * (1 - (scy - yy) / (2 * sr)).clip(0, 1)[..., None]
                   + np.array(PINK, np.float32) / 255 * ((scy - yy) / (2 * sr)).clip(0, 1)[..., None])
        f = f * (1 - (disk * stripes * 0.22)[..., None]) + sun_col * (disk * stripes * 0.22)[..., None]
        f = f + glow(scx, scy, 700, 320, PEACH, 0.22) + glow(SPLIT_L, CY + 40, 520, 420, PINK, 0.06)
        # горизонт и силуэт города
        hz = int(H * 0.9)
        rnd = np.random.default_rng(3)
        city = np.zeros((H, W), np.float32)
        x = 0
        while x < W:
            bw = int(rnd.uniform(40, 120)); bh = int(rnd.uniform(30, 150) * (1.6 if rnd.random() < 0.15 else 1))
            city[hz - bh:hz, x:x + bw] = 1
            x += bw + int(rnd.uniform(0, 14))
        city[hz:] = 1
        f = f * (1 - city[..., None] * 0.55) + np.array((24, 8, 34), np.float32) / 255 * city[..., None] * 0.55
        f = f + glow(W / 2, hz, 1400, 3, PINK, 0.5)
        # пальмы по краям
        for (px, ph, sd, ln) in [(-330, 840, 1, 0.6), (-140, 560, 2, -0.3), (W - 420, 800, 3, -0.6), (W - 600, 520, 4, 0.4)]:
            m = palm(ph, sd, ln)
            h_, w_ = m.shape
            y0 = H - h_ + 30
            x0, x1 = max(0, px), min(W, px + w_)
            y1 = min(H, y0 + h_)
            sub = m[:y1 - y0, x0 - px:x1 - px][..., None] * 0.82
            f[y0:y1, x0:x1] = f[y0:y1, x0:x1] * (1 - sub) + np.array((14, 5, 22), np.float32) / 255 * sub
        # тонкие строки «экрана» и зерно
        lines = (1 - 0.035 * ((yy.astype(np.int32) // 3) % 2))[..., None]
        f = f * lines * broll.vignette(0.35)
        _BG["vice"] = np.clip(f + _grain(9, 0.007), 0, 1)
    return _BG["vice"]


def static_bg():
    return vice_bg() if THEME[0] == "vice" else orig_bg()


def photo_bg(f, t, name, a, b, prm=None):
    """Официальный кадр ГТА 6 как живой фон (тон зависит от темы)."""
    k = win(t, a, b, 0.6)
    if k <= 0:
        return 0.0
    if THEME[0] == "orig":
        d = dict(blur=0.8, bright=0.5, sat=0.45, zoom=0.08, tint=(0.72, 0.9, 1.08))
    else:
        d = dict(blur=0.8, bright=0.58, sat=0.85, zoom=0.08, tint=(1.05, 0.9, 1.0))
    d.update(prm or {})
    fr = broll.photo(HERE / "assets" / name, t - a, dur=b - a, **d) * broll.vignette()
    f[:] = f * (1 - k) + fr * k
    return k


# ---------------------------------------------------------------- плашки с кадрами ГТА 6 (видео и фото)
CLIPS = HERE / "assets" / "clips"
MW, MH = 960, 540


@functools.lru_cache(None)
def _clip(name):
    broll.CACHE.mkdir(exist_ok=True)
    out = broll.CACHE / f"g6_{name}.npy"
    if not out.exists():
        raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", str(CLIPS / f"{name}.mp4"),
                                       "-vf", f"fps={FPS},scale={MW}:{MH}:flags=area",
                                       "-f", "rawvideo", "-pix_fmt", "rgb24", "-"])
        np.save(out, np.frombuffer(raw, np.uint8).reshape(-1, MH, MW, 3))
    return np.load(out, mmap_mode="r")


@functools.lru_cache(16)
def _still(name):
    im = Image.open(HERE / "assets" / name).convert("RGB")
    im.thumbnail((MW * 2, MH * 2))
    return np.asarray(im)


@functools.lru_cache(32)
def _mask(w, h):
    return rrect((w, h), 16, (255, 255, 255, 255))[..., 3:4]


def _cover(img, w, h, pan=0.0):
    ih, iw = img.shape[:2]
    sc = max(w / iw, h / ih)
    cw, ch = int(w / sc), int(h / sc)
    x0 = int((iw - cw) * (0.5 + pan * 0.5))
    y0 = (ih - ch) // 2
    return cv2.resize(np.ascontiguousarray(img[y0:y0 + ch, x0:x0 + cw]), (w, h), interpolation=cv2.INTER_AREA)


def media(f, t, a, b, name, x0, y0, w, h, cap=None, fade=0.4, dy=24, rate=1.0):
    """Кадры ГТА 6 в рамке-плашке поверх фона: видео (имя без расширения) или фото (.jpg)."""
    k = win(t, a, b, fade)
    if k <= 0:
        return
    if callable(name):
        fr = name(t, w, h)
    elif name.endswith(".jpg"):
        u = min(1.0, max(0.0, (t - a) / max(b - a, 0.1)))
        fr = _cover(_still(name), int(w * 1.06), int(h * 1.06))
        ox, oy = int(w * 0.06 * u), int(h * 0.03)
        fr = fr[oy:oy + h, ox:ox + w].astype(np.float32) / 255
    else:
        arr = _clip(name)
        n = len(arr)
        per = 2 * (n - 1)
        u = ((t - a) * FPS * rate) % per            # «маятник», если показ дольше клипа
        i = int(u if u < n else per - u)
        fr = _cover(arr[min(i, n - 1)], w, h).astype(np.float32) / 255
    # цветокор под тему
    if callable(name):
        pass
    elif THEME[0] == "orig":
        g = fr.mean(2, keepdims=True)
        fr = (g + (fr - g) * 0.85) * np.array((0.95, 1.0, 1.05), np.float32)
    else:
        fr = fr * np.array((1.06, 0.95, 1.0), np.float32) + (1 - fr) * np.array(PINK, np.float32) / 255 * 0.07
    fr = np.clip(fr, 0, 1)
    yy = int(y0 + dy * (1 - k))
    over(f, rrect((w + 16, h + 16), 22, (0, 0, 0, 120)), int(x0 - 8), yy - 4, k * 0.8)   # тень
    over(f, np.concatenate([fr, _mask(w, h)], 2), int(x0), yy, k)
    e_ = TH["edge"] if THEME[0] == "orig" else A()
    over(f, plate(int(w), int(h), (0, 0, 0, 0), e_, THEME[0]), int(x0), yy, k)
    if cap:
        cw = text_size(cap.upper(), "Manrope-Bold", 34)[0] + 48
        over(f, plate(int(cw), 60, TH["fill"], e_, THEME[0]), int(x0 + 20), yy + h - 80, k)
        label(f, cap, x0 + 20 + cw / 2, yy + h - 50, k, WHITE)


BIG = (80, CY - 214, 760, 428)                 # большая плашка слева: x0, y0, w, h


def _pal():
    return dict(acc=A(), fill=TH["fill"], edge=TH["edge"], bg=TH["bg"])


def dog_scene(t, w, h):
    return dogscene.render(t, w, h, DOG_BEATS, _pal())


def dog_question(t, w, h):
    return dogscene.render_q(t, w, h, S(2, 1) + 0.3, _pal())


# ---------------------------------------------------------------- кубик: две версии
M0 = Mascot(pad=140)                     # фирменный бирюзовый
M1 = Mascot(pad=140)                     # закатный


def vice_cube(img):
    hsv = cv2.cvtColor(img.astype(np.float32), cv2.COLOR_RGB2HSV)
    h = hsv[..., 0]
    teal = (h > 130) & (h < 232)
    vio = (h >= 232) & (h < 340)
    yy = np.mgrid[0:img.shape[0], 0:img.shape[1]][0] / img.shape[0]
    tgt = (322 + yy * 70) % 360                 # сверху розовый → снизу персик
    h[teal] = tgt[teal]
    h[vio] = 38                                 # антенна — тёплое закатное солнце
    hsv[..., 2] = np.where(vio, hsv[..., 2] * 0.95, np.clip(hsv[..., 2] * 1.12, 0, 1))
    return np.clip(cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB), 0, 1)


M1.base = vice_cube(M1.base)
_EYES = {"orig": (en.EYE_WHITE, en.EYE_LINE, en.EYE_GLOW, en.ANT_HALO, en.ANT_CORE),
         "vice": ((255, 246, 250), (255, 210, 232), (255, 120, 190), (255, 170, 90), (255, 226, 170))}
ENV = None


def voice_at(t):
    i = int(t * FPS)
    return float(ENV[i]) if ENV is not None and 0 <= i < len(ENV) else 0.0


def cube_render(a, b, kk, blink, voice, theme=None):
    th = theme or THEME[0]
    en.EYE_WHITE, en.EYE_LINE, en.EYE_GLOW, en.ANT_HALO, en.ANT_CORE = _EYES[th]
    return (M1 if th == "vice" else M0).render(a, b, kk, blink=blink, voice=voice)


M = M0                                     # bbox/scale одинаковы у обеих версий


def emotion_track(t, track):
    cur, prev, since = track[0][1], track[0][1], -9
    for a_, e in track:
        if t >= a_:
            prev, cur, since = cur, e, a_
    return prev, cur, min(1, (t - since) / 0.35)


BLUSH = []                                 # [(a, b)] — кубик «краснеет»


def blush_at(t):
    return max([win(t, a, b, 0.5) for a, b in BLUSH] + [0.0])


def mascot_frame(frame, t, cx, cy, size, track, k=1.0, appear=None):
    a, b, kk = emotion_track(t, track)
    img = cube_render(a, b, kk, blink_at(t), voice_at(t))
    bl = blush_at(t)
    if bl > 0:
        img = img * (1 - 0.35 * bl) + img.max(2, keepdims=True) * np.array((1.0, 0.25, 0.35), np.float32) * 0.35 * bl
    sc = 1.0
    if appear is not None:
        sc = back_out((t - appear) / 0.45, 2.2)
        if sc <= 0.01:
            return
    place_mascot(frame, img, cx, cy, int(size * sc * M.scale), t, k=k, bbox=M.bbox)


LEFT = (SPLIT_L, CY, 520)
CENTER = (CX, CY - 80, 520)
MK = [(LINE[2].s, LEFT), (S(2, 3) - 0.2, LEFT), (S0, None), (S(7) - 0.4, LEFT), (S(7, 2) - 0.9, None)]
EMO = sorted([(0, "surprised"), (S(2, 1), "think"), (S(2, 2), "sly"), (S(2, 3), "determined"),
              (S(2, 5), "sly"), (S(2, 6), "happy"),
              (S(3), "happy"), (S(3, 2), "neutral"), (S(3, 3), "determined"), (S(3, 4), "sly"),
              (WIPE + 0.3, "surprised"), (S(4, 1), "happy"), (S(4, 2), "sly"),
              (S(5), "neutral"), (WT(5, 0, "Врёшь"), "surprised"), (S(5, 1), "guilty"), (S(5, 2), "happy"),
              (S(38), "sly"), (S(38, 1), "happy"), (S(38, 3), "determined"), (S(38, 4), "happy"),
              (S(6), "determined"), (S(6, 5), "guilty"), (S(6, 6), "sly"),
              (S(7), "neutral"), (S(7, 2), "think")])
BLUSH.append((S(5, 2) - 0.1, LINE[5].e + 0.5))


def mascot_pose(t):
    pts = [(a, p) for a, p in MK if a <= t]
    if not pts:
        return None
    i = len(pts) - 1
    p1 = pts[i][1]
    p0 = pts[i - 1][1] if i > 0 else None
    u = ease((t - pts[i][0]) / 0.7)
    if i == 0:
        return p1, 1.0

    def gone(p, v):
        x, y, s = p
        return (x - 220 * (1 - v), y, s), v
    if p0 and p1:
        return tuple(a + (b - a) * u for a, b in zip(p0, p1)), 1.0
    if p0 and not p1:
        return gone(p0, 1 - u)
    if p1 and not p0:
        return gone(p1, u)
    return None


def draw_mascot(f, t):
    if t < LINE[2].s - 0.1 or S0 <= t < S(7) - 0.4:
        return
    r = mascot_pose(t) or (CENTER, 1.0)
    (x, y, s), k = r
    if k <= 0.01:
        return
    mascot_frame(f, t, x, y, int(s), EMO, k, appear=LINE[2].s - 0.05 if t < LINE[2].s + 1 else None)


def logo(frame, cx, cy, size, k=1.0, glow=14):
    wa, _ = text_size("ИИ", "Unbounded-Black", size)
    wb, h = text_size("нсайд", "Unbounded-Black", size)
    x = cx - (wa + wb + size * 0.04) / 2
    put_text(frame, "ИИ", x, cy, "Unbounded-Black", size, A(), k, "lm", glow=glow)
    put_text(frame, "нсайд", x + wa + size * 0.04, cy, "Unbounded-Black", size, WHITE, k, "lm")


# ---------------------------------------------------------------- хук: сцена с собакой
DOG_BEATS = dict(t0=S(0) - 0.2, walk=S(0) + 1.6, look=S(0) + 0.6, angry=S(0, 1) + 0.1,
                 release=S(0, 2) + 0.2, run=WT(0, 2, "вы бежите"))
STEPS = [("Смотрите на мужчину с собакой", S(0) + 0.3), ("Ему это не нравится", S(0, 1)),
         ("Он спускает собаку", S(0, 2)), ("Вы бежите", WT(0, 2, "вы бежите"))]


def step_rows(f, x, y, w, k):
    tt = TNOW[0]
    for i, (s, a) in enumerate(STEPS):
        ki = min(k, ease((tt - a) / 0.35))
        if ki <= 0:
            continue
        yy = y + 40 + i * 92 + 14 * (1 - ki)
        last = i == len(STEPS) - 1
        over(f, rrect((56, 56), 28, (A() if last else TH["edge"]) + (255,)), int(x), int(yy - 28), ki)
        put_text(f, str(i + 1), x + 28, yy, "Unbounded-Black", 26, TH["ink"] if last else WHITE, ki, "mm")
        text(f, s, x + 84, yy, ki, A() if last else WHITE, "lm")


def hook(f, t):
    a, b = S(0) - 0.2, S(0, 3) - 0.3
    a2, b2 = S(0, 3) - 0.1, LINE[0].e + 0.5
    media(f, t, a, b2, dog_scene, *BIG, cap="Реконструкция сцены")
    panel(f, t, a, b, 880, CY, 960, [("label", "Сцена", None), ("gap", 8), ("custom", 4 * 92, step_rows)],
          vcenter=True, dx=40)
    X = 920
    el(f, t, a2, b2, "label", "Это не ролик из интернета", X, CY - 120, None, "lm")
    el(f, t, a2 + 0.5, b2, "title", "Демо ГТА 6", X, CY - 10, WHITE, "lm")
    el(f, t, WT(0, 3, "которую"), b2, "text", "Рокстар показала журналистам", X, CY + 100, TH["light"], "lm")


# ---------------------------------------------------------------- рекорд запуска
DOINGS = [("злятся", WT(1, 3, "злятся")), ("убегают", WT(1, 3, "убегают")), ("дерутся", WT(1, 3, "дерутся")),
          ("снимают на телефон", WT(1, 3, "снимают"))]


def launch(f, t):
    media(f, t, LINE[0].e + 0.5, S(1, 1) - 0.15, "city", *BIG, cap="Вайс-Сити")
    el(f, t, S(1) - 0.1, S(1, 1) - 0.15, "label", "ГТА 6 вышла", 920, CY - 60, None, "lm")
    el(f, t, S(1) + 0.4, S(1, 1) - 0.15, "title", "19 ноября", 920, CY + 40, WHITE, "lm")
    b1 = S(1, 3) - 0.2
    el(f, t, S(1, 1) + 0.1, b1, "label", "За первый день · по данным Тейк-Ту", CX, CY - 190)
    el(f, t, WT(1, 1, "около"), b1, "title", "$3,8 млрд", CX, CY - 70, A(), glow=14, scale=1.6)
    el(f, t, S(1, 2), b1, "text", "Самый большой запуск в истории развлечений", CX, CY + 80, WHITE)
    b2 = LINE[1].e + 0.4
    el(f, t, S(1, 3), b2, "label", "Миллионы игроков среди прохожих, которые…", CX, CY - 260)
    media(f, t, S(1, 3) + 0.15, DOINGS[0][1] - 0.05, "beach", CX - 440, CY - 200, 880, 495, cap="Пляж Вайс-Сити")
    ws = [360, 360, 360, 570]
    gap = 28
    x = CX - (sum(ws) + gap * (len(ws) - 1)) / 2
    for (s, a_), w, nm in zip(DOINGS, ws, ["angry", "run", "fight", "phone"]):
        k = win(t, a_, b2, 0.3)
        media(f, t, a_, b2, nm, x, CY - 150, w, 250, fade=0.3)
        chip(f, s, x + w / 2, CY + 190 + 20 * (1 - k), k)
        x += w + gap


# ---------------------------------------------------------------- вопрос
def question(f, t):
    media(f, t, S(2, 1) - 0.3, S(2, 3) - 0.35, dog_question, 1000, CY - 340, 760, 428, cap="Мужчина с собакой")
    el(f, t, S(2, 1), S(2, 3) - 0.35, "title", "В голове нейросеть?", CX, CY + 290, WHITE)
    el(f, t, S(2, 2), S(2, 3) - 0.35, "label", "Как у меня?", CX, CY + 380)
    a, b = S(2, 3) + 0.3, LINE[2].e + 0.4
    panel(f, t, a, b, SPLIT_X, CY - 220, SPLIT_W,
          [("label", "Я проверил", None), ("gap", 8),
           ("text", "Нейросеть в ГТА 6 есть", WHITE, WT(2, 4, "нейросеть")),
           ("text", "Но не там, где вы думаете", A(), S(2, 5))])
    k = win(t, S(2, 6), b, 0.35)
    if k > 0:
        star(f, SPLIT_X + 50, CY + 170 + 20 * (1 - k), 84, 0.0, k)
        put_text(f, "?", SPLIT_X + 50, CY + 172 + 20 * (1 - k), "Unbounded-Black", 34, A(), k, "mm")
        text(f, "Ответ — в самом конце", SPLIT_X + 120, CY + 170 + 20 * (1 - k), k, WHITE, "lm")


# ---------------------------------------------------------------- знакомство
def intro(f, t):
    kl = win(t, S(3, 1), S(3, 2) - 0.1, 0.35)
    logo(f, SPLIT_R, CY - 40 + 20 * (1 - kl), 96, kl)
    el(f, t, S(3, 1) + 0.6, S(3, 2) - 0.1, "text", "Нейросеть и ведущий канала", SPLIT_R, CY + 60, TH["light"])
    panel(f, t, S(3, 2), S(3, 4) - 0.2, SPLIT_X, CY - 200, SPLIT_W,
          [("label", "Обещал в прошлом ролике", None), ("text", "Залезть в головы прохожих ГТА 6", WHITE),
           ("gap", 24), ("title", "Залезаю", A(), S(3, 3))])
    b = WIPE + 0.4
    el(f, t, S(3, 4), b, "label", "По такому случаю", SPLIT_X, CY - 150, None, "lm")
    el(f, t, WT(3, 4, "я меняю"), b, "title", "Меняю", SPLIT_X, CY - 40, WHITE, "lm")
    el(f, t, WT(3, 4, "меняю") + 0.3, b, "title", "оформление", SPLIT_X, CY + 70, A(), "lm", glow=10)


# ---------------------------------------------------------------- после перехода
def swatch_row(f, x, y, w, k):
    items = [("Закат", PURPLE), ("Неон", PINK), ("Бирюза", CYAN)]
    sw = 220
    gap = (w - 3 * sw) / 2
    tt = TNOW[0]
    for i, (name, col) in enumerate(items):
        ki = min(k, ease((tt - (S(4) + 0.4 + i * 0.25)) / 0.3))
        if ki <= 0:
            continue
        xx = x + i * (sw + gap)
        over(f, rrect((sw, 120), 14, col + (255,), (255, 255, 255, 90), 2), int(xx), int(y + 10 + 16 * (1 - ki)), ki)
        label(f, name, xx + sw / 2, y + 175, ki, TH["light"])


def welcome(f, t):
    panel(f, t, S(4) - 0.1, S(4, 1) - 0.15, SPLIT_X, CY - 190, SPLIT_W,
          [("label", "Новый цвет, новый интерфейс", None), ("gap", 8), ("custom", 210, swatch_row)])
    b = LINE[4].e + 0.35
    el(f, t, S(4, 1), b, "label", "Добро пожаловать", SPLIT_X, CY - 120, None, "lm")
    el(f, t, S(4, 1) + 0.3, b, "title", "в Вайс-Сити", SPLIT_X, CY - 10, WHITE, "lm", glow=10)
    el(f, t, S(4, 2), b, "text", "Мне идёт", SPLIT_X, CY + 100, A(), "lm")


# ---------------------------------------------------------------- телефон: комментарий
PH_W, PH_H = 620, 860


def phone(f, t, a, b, x, y, draw_in):
    k = win(t, a, b, 0.4)
    if k <= 0:
        return 0.0
    yy = y + 40 * (1 - k)
    over(f, rrect((PH_W, PH_H), 56, (12, 6, 18, 245), A() + (255,), 3), int(x), int(yy), k)
    over(f, rrect((150, 26), 13, (0, 0, 0, 255)), int(x + PH_W / 2 - 75), int(yy + 22), k)
    draw_in(f, x + 40, yy + 80, PH_W - 80, k)
    return k


@functools.lru_cache(1)
def commenter_ava():
    """Аватарка автора комментария (YouTube @сохраненки-пин), круг 64 px."""
    Sz = 64 * 3
    im = Image.open(HERE / "assets" / "commenter-avatar.jpg").convert("RGBA").resize((Sz, Sz), Image.LANCZOS)
    m_ = Image.new("L", (Sz, Sz), 0)
    ImageDraw.Draw(m_).ellipse([0, 0, Sz - 1, Sz - 1], fill=255)
    im.putalpha(m_)
    return np.asarray(im.resize((64, 64), Image.LANCZOS), np.float32) / 255


@functools.lru_cache(1)
def video01_thumb(w, h):
    im = Image.open(HERE / "assets" / "video01-thumb.jpg").convert("RGB").resize((w, h), Image.LANCZOS)
    rgb = np.asarray(im, np.float32) / 255
    return np.concatenate([rgb, rrect((w, h), 18, (255, 255, 255, 255))[..., 3:4]], 2)


def comment_card(f, x, y, w, k):
    """Карточка как в приложении YouTube: превью ролика 01, название, комментарий, ответ."""
    tt = TNOW[0]
    th_h = int(w * 9 / 16)
    over(f, video01_thumb(int(w), th_h), int(x), int(y), k)
    cw = text_size("РОЛИК 01", "Manrope-Bold", 34)[0] + 40
    over(f, plate(int(cw), 54, TH["fill"], A(), THEME[0]), int(x + w - cw - 14), int(y + th_h - 68), k)
    label(f, "Ролик 01", x + w - 14 - cw / 2, y + th_h - 41, k, WHITE)
    put_text(f, "Нейросеть путает правду и", x, y + th_h + 38, "Manrope-Bold", 34, WHITE, k, "lm")
    put_text(f, "выдумку: как это работает?", x, y + th_h + 80, "Manrope-Bold", 34, WHITE, k, "lm")
    y2 = y + th_h + 122
    over(f, rrect((int(w), 4), 2, A() + (160,)), int(x), int(y2), k)
    kc = min(k, ease((tt - (WT(5, 0, "Врёшь") - 0.3)) / 0.35))
    if kc > 0:
        over(f, commenter_ava(), int(x), int(y2 + 26), kc)
        put_text(f, "@сохраненки-пин", x + 84, y2 + 58, "Manrope-Bold", 34, TH["light"], kc, "lm")
        text(f, "Врешь", x + 84, y2 + 112, kc, WHITE, "lm")
        text(f, "и не краснеешь!", x + 84, y2 + 170, kc, WHITE, "lm")
    kr = min(k, ease((tt - S(5, 1)) / 0.35))
    if kr > 0:
        over(f, rrect((int(w - 84), 4), 2, (255, 255, 255, 40)), int(x + 84), int(y2 + 212), kr)
        label(f, "Ответ канала", x + 84, y2 + 250, kr, A(), "lm")
        text(f, "Исправляюсь", x + 84, y2 + 304, kr, WHITE, "lm")


def blushing(f, t):
    phone(f, t, S(5) - 0.1, S(5, 2) - 0.2, SPLIT_X + 170, CY - PH_H / 2 - 20, comment_card)
    b = LINE[5].e + 0.5
    el(f, t, S(5, 2), b, "title", "Покраснел", SPLIT_X, CY - 40, A(), "lm", glow=10)
    el(f, t, S(5, 3), b, "text", "Насколько смог", SPLIT_X, CY + 70, TH["light"], "lm")


# ---------------------------------------------------------------- телеграм-канал (QR → t.me/iinside_news)
TG_W = 440


def tg_card(f, t, a, b, x, y):
    """Плашка канала: подпись, QR с кубиком, хэндл. QR проверен декодером (qrcard.py)."""
    import qrcard
    q = 340
    panel(f, t, a, b, x, y, TG_W,
          [("label", "Телеграм-канал", None), ("gap", 14),
           ("custom", q, lambda f_, x_, y_, w_, k_: over(f_, qrcard.qr_rgba(q), int(x_ + (w_ - q) / 2), int(y_), k_)),
           ("gap", 14), ("text", "@iinside_news", WHITE)])


def tg_column(f, t, b, x, y, rows):
    """Столбец строк слева от карточки: (стиль, текст, момент, цвет)."""
    yy = y
    for r in rows:
        kind = r[0]
        if kind == "gap":
            yy += r[1]
            continue
        _, s_, at_, col = r
        el(f, t, at_, b, kind, s_, x, yy, col, "lm")
        yy += {"label": 70, "text": 66, "title": 104}[kind]


def telegram(f, t):
    a0, b0 = S(38) - 0.1, S(38, 1) - 0.25
    el(f, t, a0, b0, "title", "Исправляюсь", SPLIT_X, CY - 50, WHITE, "lm", glow=10)
    el(f, t, a0 + 0.3, b0, "text", "Не только здесь", SPLIT_X, CY + 60, A(), "lm")
    b = LINE[38].e + 0.4
    tg_card(f, t, S(38, 1) - 0.1, b, SPLIT_R + 450 - TG_W, CY - 330)
    tg_column(f, t, b, SPLIT_X, CY - 280, [
        ("label", "Мой новый канал", S(38, 1), None), ("gap", 20),
        ("text", "Новости ИИ", S(38, 2), WHITE), ("text", "каждый день", S(38, 2) + 0.3, WHITE),
        ("text", "пишу сам", WT(38, 2, "пишу"), TH["light"]), ("gap", 20),
        ("text", "Людей нет", S(38, 3), A()), ("text", "Только я", S(38, 3) + 0.4, A())])
    kc = win(t, S(38, 3) + 0.8, b, 0.35)
    chip(f, "В закреплённом комментарии", SPLIT_X + 450, CY + 330 + 20 * (1 - kc), kc)


# ---------------------------------------------------------------- план: 6 звёзд
STAGES = ["Что умеют прохожие", "Водители и полиция", "Мозг персонажа", "Почему не нейросеть",
          "Прохожий против меня", "Где прячется нейросеть"]
Q_T = [S(6, 2), S(6, 3), S(6, 4), WT(6, 4, "и разберёмся"), S(6, 5), S(6, 6)]
REVEAL6 = WT(6, 6, "где в")


def quest(f, t):
    end = LINE[6].e + 0.3
    # ряд звёзд сверху
    ks = win(t, S(6, 1) - 0.1, end, 0.35)
    if ks > 0:
        for i in range(6):
            ki = min(ks, ease((t - (S(6, 1) + i * 0.12)) / 0.3))
            star(f, SPLIT_X + 34 + i * 76, CY - 360, 58, 0.0, ki)
        label(f, "6 звёзд розыска", SPLIT_X + 6 * 76 + 20, CY - 360, ks, None, "lm")
    for i, name in enumerate(STAGES):
        k = win(t, Q_T[i], end - (5 - i) * 0.06, 0.35)
        if k <= 0:
            continue
        y = CY - 250 + i * 104
        x = SPLIT_X + 40 * (1 - k)
        hl = ease((t - REVEAL6) / 0.4) if i == 5 else 0
        e_ = A() if THEME[0] == "vice" else TH["edge"]
        over(f, plate(SPLIT_W, 88, TH["fill"], e_, THEME[0]), int(x), int(y - 44), k)
        star(f, x + 52, y, 50, hl, k, t, REVEAL6 if i == 5 else None)
        if i < 5:
            text(f, f"{i + 1}. {name}", x + 100, y, k, WHITE, "lm")
        else:
            q = "6. ???" if hl < 0.5 else f"6. {name}"
            text(f, q, x + 100, y, k, A() if hl >= 0.5 else TH["light"], "lm")


# ---------------------------------------------------------------- заставка канала
_AVA = None


def porog_footnote(f, t, k):
    global _AVA
    if k <= 0:
        return
    if _AVA is None:
        Sz = 96 * 3
        a = Image.open(PILOT / "assets" / "porog-avatar.png").convert("RGBA").resize((Sz - 36, Sz - 36), Image.LANCZOS)
        m_ = Image.new("L", a.size, 0)
        ImageDraw.Draw(m_).ellipse([0, 0, a.size[0] - 1, a.size[1] - 1], fill=255)
        a.putalpha(m_)
        ring = Image.new("RGBA", (Sz, Sz), (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse([0, 0, Sz - 1, Sz - 1], fill=(0, 0, 0, 150))
        ring.alpha_composite(a, (18, 18))
        _AVA = np.asarray(ring.resize((96, 96), Image.LANCZOS), np.float32) / 255
    dx = 40 * (1 - k)
    xr, yb = W - MARGIN + dx, H - 120
    over(f, _AVA, int(xr - 96), yb - 48, k)
    label(f, "От создателей", xr - 120, yb - 20, k, TH["light"], "rm")
    put_text(f, "ПОРОГ", xr - 120, yb + 24, "Unbounded-Black", 40, RED, k, "rm")


PLATE = S0 + 2.2


def sting(f, t):
    p = t - S0
    zp = ease((p - 0.25) / 1.4)
    z = 1 + 0.9 * zp
    crop = f[int(H / 2 - H / 2 / z):int(H / 2 + H / 2 / z), int(W / 2 - W / 2 / z):int(W / 2 + W / 2 / z)]
    f = cv2.resize(crop, (W, H), interpolation=cv2.INTER_LINEAR)
    mvp = ease(p / 0.8)
    cx = SPLIT_L + (CX - SPLIT_L) * mvp
    cy = CY + (CY - 40 - CY) * mvp
    shrink = ease((p - 0.35) / 0.8)
    size = int(520 * (1 - 0.92 * shrink))
    km = 1 - ease((p - 0.85) / 0.3)
    if km > 0 and size > 8:
        a, b, kk = emotion_track(t, [(0, "sly"), (S0, "happy")])
        img = cube_render(a, b, kk, 0, 0.6 * km)
        place_mascot(f, img, cx, cy, int(size * M.scale), t, k=km, shadow=False, bbox=M.bbox)
    lo_end = L3 - 0.1
    kl = win(t, S0 + 0.95, lo_end, 0.45)
    lsz = int(150 * (0.92 + 0.08 * kl))
    logo(f, CX, CY - 40 - 20 * (1 - kl), lsz, kl, glow=22)
    k2 = win(t, S0 + 1.25, lo_end - 0.05, 0.4)
    text(f, "Нейросети изнутри — без хайпа и воды", CX, CY + 80 + 20 * (1 - k2), k2, TH["light"])
    porog_footnote(f, t, win(t, PLATE, lo_end - 0.1, 0.35))
    return f


# ---------------------------------------------------------------- заставка главы («звезда») и HUD
CHAPTER = ("1", "Что умеют", "прохожие")


def star_row(f, t, cx, cy, lit, light_at, k, size=84, step=124):
    """Ряд из 6 звёзд: lit уже горят, звезда lit загорается в light_at."""
    for i in range(6):
        u = 1.0 if i < lit else (ease((t - light_at) / 0.5) if i == lit else 0.0)
        star(f, cx + (i - 2.5) * step, cy, size, u, k, t, light_at if i == lit else None)


def chapter_card(f, t, cue, num, l1, l2, until, lit=None):
    k = win(t, cue.s + 0.05, until, 0.45)
    if not k:
        return
    n = int(num) - 1 if lit is None else lit
    star_row(f, t, CX, CY - 250, n, cue.s + 0.7, k)
    dy = 24 * (1 - k)
    label(f, f"Звезда {num}", CX, CY - 130 + dy, k)
    lw = int(160 * k)
    over(f, rrect((max(lw, 2), 4), 2, A() + (255,)), CX - lw // 2, int(CY - 92 + dy), k)
    k1 = min(k, ease((t - cue.s - 0.35) / 0.45))
    k2 = min(k, ease((t - cue.s - 0.75) / 0.45))
    title(f, l1, CX, CY + 10 + 30 * (1 - k1), k1)
    title(f, l2, CX, CY + 120 + 30 * (1 - k2), k2, A(), glow=10)


def wanted_hud(f, t, lit, k, light_at=None):
    """Звёзды розыска в правом верхнем углу (как в игровом интерфейсе)."""
    if k <= 0:
        return
    for i in range(6):
        x = W - MARGIN - 20 - (5 - i) * 50
        u = 1.0 if i < lit else 0.0
        if light_at is not None and i == lit - 1:
            u = ease((t - light_at) / 0.5)
        star(f, x, 92, 40, u, k * (0.75 + 0.25 * u), t, light_at if (light_at is not None and i == lit - 1) else None)


def chapter_hud(f, t, since, num, name, length, lit):
    k = ease((t - since) / 0.5)
    if k <= 0:
        return
    dx = -20 * (1 - k)
    star(f, MARGIN + 28 + dx, 92, 56, 1.0, k)
    put_text(f, num, MARGIN + 28 + dx, 96, "Unbounded-Black", 20, TH["ink"], k, "mm")
    label(f, name, MARGIN + 76 + dx, 92, k, TH["light"], "lm")
    wanted_hud(f, t, lit, k)
    y = H - 64
    full = W - 2 * MARGIN
    p = min(1.0, max(0.0, (t - since) / length))
    over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
    fw = int(full * p)
    if fw > 6:
        over(f, rrect((fw, 6), 3, A() + (255,)), MARGIN, y - 3, k)
    over(f, rrect((18, 18), 9, A() + (255,)), int(MARGIN + fw - 9), y - 9, k)


CH1_LEN = 100.0


# ---------------------------------------------------------------- звезда 1: досье прохожего
TRAITS = [("Темперамент", WT(7, 2, "от темперамента"), 0.7), ("Агрессия", WT(7, 2, "от агрессивности"), 0.35),
          ("Где он", WT(7, 2, "где он"), 0.55), ("Что видел", WT(7, 2, "что он видел"), 0.8),
          ("Как вы с ним обошлись", WT(7, 2, "и как вы"), 0.25)]


def dossier_rows(f, x, y, w, k):
    tt = TNOW[0]
    for i, (name, a, v) in enumerate(TRAITS):
        ki = min(k, ease((tt - a) / 0.35))
        if ki <= 0:
            continue
        yy = y + 32 + i * 80 + 12 * (1 - ki)
        text(f, name, x, yy, ki, WHITE, "lm")
        bw = 200
        bx = x + w - bw
        over(f, rrect((bw, 14), 7, (255, 255, 255, 40)), int(bx), int(yy - 7), ki)
        fill = int(bw * v * ease((tt - a - 0.2) / 0.6))
        if fill > 14:
            over(f, rrect((fill, 14), 7, A() + (255,)), int(bx), int(yy - 7), ki)


TRAITS_END = None


def chapter1(f, t):
    b0 = S(7, 2) - 0.2
    el(f, t, S(7) - 0.1, b0, "label", "Рокстар рассказала сама", SPLIT_X, CY - 150, None, "lm")
    el(f, t, S(7, 1), b0, "text", "Интервью журналу «Эдж»", SPLIT_X, CY - 60, TH["light"], "lm")
    el(f, t, WT(7, 1, "у каждого"), b0, "title", "У каждого", SPLIT_X, CY + 40, WHITE, "lm")
    el(f, t, WT(7, 1, "черты"), b0, "title", "свой характер", SPLIT_X, CY + 150, A(), "lm", glow=8)
    b = TRAITS_END or END + 1
    media(f, t, S(7, 2) - 0.1, b, "lounge", *BIG, cap="Прохожие в ГТА 6")
    panel(f, t, S(7, 2), b, SPLIT_X, CY - 250, SPLIT_W,
          [("label", "Досье прохожего", None), ("gap", 6), ("custom", 5 * 80, dossier_rows)])


# ---------------------------------------------------------------- частицы: свои цвета для каждой темы
_PS = {}


def parts(f, t):
    th = THEME[0]
    if th not in _PS:
        en.PART_COLS = ((235, 250, 255), (170, 245, 235)) if th == "orig" else ((255, 236, 246), (255, 170, 210))
        _PS[th] = en._particles_init()
    en._PART = _PS[th]
    particles(f, t)


# ---------------------------------------------------------------- переход: шторка от кубика
WIPE_D = 1.3
RMAX = math.hypot(W, H) + 60
_DIST = None


def wipe_mask(t):
    global _DIST
    r = RMAX * ease((t - WIPE) / WIPE_D) if t > WIPE else 0.0
    if _DIST is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        _DIST = np.sqrt((xx - SPLIT_L) ** 2 + (yy - CY) ** 2)
    m_ = np.clip((r - _DIST) / 6 + 0.5, 0, 1)[..., None]
    ring = np.exp(-((_DIST - r) / 16) ** 2)[..., None]
    return m_, ring


# ---------------------------------------------------------------- кадр
TNOW = [0.0]


def scene(t, theme):
    set_theme(theme)
    TNOW[0] = t
    f = static_bg().copy()
    if t < LINE[0].e + 0.9:
        photo_bg(f, t, "gta6-beach-car.jpg", -0.5, LINE[0].e + 0.9, dict(focus=(0.5, 0.55), pan=(0.05, 0.0)))
    if LINE[0].e + 0.2 < t < LINE[1].e + 1.0:
        photo_bg(f, t, "gta6-vice-city.jpg", LINE[0].e + 0.2, LINE[1].e + 1.0, dict(focus=(0.5, 0.5), pan=(-0.05, 0.0)))
    if t < S0:
        hook(f, t)
        launch(f, t)
        draw_mascot(f, t)
        question(f, t)
        intro(f, t)
        welcome(f, t)
        blushing(f, t)
        telegram(f, t)
        quest(f, t)
    elif t < L3:
        f = sting(f, t)
    else:
        chapter_card(f, t, C["ch1"], *CHAPTER, until=S(7) - 0.1)
        draw_mascot(f, t)
        chapter1(f, t)
        chapter_hud(f, t, S(7) - 0.3, CHAPTER[0], "Что умеют прохожие", CH1_LEN, 0)
    parts(f, t)
    return f


def make_frame(t):
    if t < WIPE:
        return scene(t, "orig")
    if t > WIPE + WIPE_D:
        return scene(t, "vice")
    a = scene(t, "orig")
    b = scene(t, "vice")
    m_, ring = wipe_mask(t)
    out = a * (1 - m_) + b * m_
    rc = np.array(PINK, np.float32) / 255 * 0.6 + np.array(CYAN, np.float32) / 255 * 0.4
    return np.clip(1 - (1 - out) * (1 - ring * rc * 0.95), 0, 1)


# ---------------------------------------------------------------- звук
SR = 44100


def tone(fq, dur, decay=6.0, vol=0.3):
    tt = np.arange(int(dur * SR)) / SR
    return np.sin(2 * np.pi * fq * tt) * np.exp(-tt * decay) * vol


def noise(dur, decay=30, vol=0.2, seed=0, lp=None):
    x = np.random.default_rng(seed).standard_normal(int(dur * SR))
    if lp:
        x = np.convolve(x, np.ones(lp) / lp, "same")
    return x * np.exp(-np.arange(len(x)) / SR * decay) * vol


def whoosh(dur, vol=0.3, seed=9, lp=18):
    ts = np.arange(int(dur * SR)) / SR
    wh = np.random.default_rng(seed).standard_normal(len(ts))
    return np.convolve(wh, np.ones(lp) / lp, "same") * np.sin(np.pi * ts / dur) ** 2 * vol


def star_sfx(add, a_):
    """Звезда загорается: короткий «динь» и мягкая квинта."""
    add(tone(1318.5, 0.5, 6, 0.06) + tone(1975.5, 0.5, 8, 0.03), a_)
    add(noise(0.04, 120, 0.05, seed=44, lp=3), a_)


AMB = [(PILOT / "audio" / "nature" / "blackbird.ogg", 3.0, 9.0, L3 - 1.0, 1.0)]


def build_audio(total=None, extra=None, prefix="min1", amb=None):
    amb = AMB if amb is None else amb
    n = int((total or END) * SR)
    voice = np.zeros(n)
    for ln, st in PLACE:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", T[ln]["file"], "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"], cwd=HERE)
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        i = int(st * SR)
        voice[i:i + len(x)] += x[:n - i]
    sfx = np.zeros(n)

    def add(sig, a_):
        i = int(a_ * SR)
        if i < n:
            sfx[i:i + len(sig)] += sig[:max(0, n - i)]

    # хук: низкий гул, шаги сцены
    DR = LINE[1].e
    tt = np.arange(int(DR * SR)) / SR
    drone = (np.sin(2 * np.pi * 55 * tt) * 0.5 + np.sin(2 * np.pi * 82.4 * tt) * 0.3) * (0.75 + 0.25 * np.sin(2 * np.pi * tt / 6))
    add(drone * np.minimum(1, tt / 2.0) * np.minimum(1, (DR - tt) / 1.0) * 0.06, 0)
    for j, (_, a_) in enumerate(STEPS):
        add(tone(740 + 110 * j, 0.15, 25, 0.07), a_)
    add(noise(0.3, 18, 0.08, seed=3, lp=6) + tone(110, 0.3, 10, 0.12), STEPS[2][1])          # лай-удар
    add(whoosh(0.6, 0.12, 4), S(0, 3) - 0.2)
    # рекорд: монетки
    for j in range(5):
        add(tone(1567 + 90 * j, 0.12, 30, 0.05), WT(1, 1, "около") + j * 0.06)
    for _, a_ in DOINGS:
        add(tone(990, 0.12, 28, 0.06), a_)
    # появление кубика
    ts = np.arange(int(0.25 * SR)) / SR
    add(np.sin(2 * np.pi * (300 + 900 * ts / 0.25) * ts) * np.exp(-ts * 10) * 0.18, LINE[2].s - 0.05)
    add(tone(523, 0.4, 8, 0.08) + tone(784, 0.4, 9, 0.04), S(2, 6))
    # знакомство
    add(tone(660, 0.3, 10, 0.07) + tone(990, 0.3, 12, 0.04), S(3, 3))
    # переход: щелчок, свист, «закатный» аккорд (мажор с септимой)
    add(noise(0.05, 90, 0.16, seed=21, lp=3) + tone(2400, 0.05, 70, 0.06), WIPE - 0.05)
    add(whoosh(1.3, 0.3, 6), WIPE - 0.1)
    for fq, d in [(349.2, 0), (440, 0.08), (523.3, 0.16), (659.3, 0.24), (880, 0.32)]:
        add(tone(fq, 2.2, 1.8, 0.055), WIPE + 0.3 + d)
    for i in range(3):
        add(tone(880 + 220 * i, 0.15, 25, 0.06), S(4) + 0.4 + i * 0.25)
    # телефон, «покраснел»
    add(tone(1760, 0.08, 40, 0.05) + tone(2637, 0.08, 45, 0.03), S(5) - 0.05)
    add(tone(1320, 0.1, 35, 0.05), WT(5, 0, "Врёшь") - 0.3)
    add(tone(392, 0.6, 5, 0.08) + tone(311, 0.6, 5, 0.05), S(5, 2))
    # план: звёзды и пункты
    for i in range(6):
        add(tone(1046.5 + 60 * i, 0.1, 35, 0.04), S(6, 1) + i * 0.12)
    for a_ in Q_T:
        add(tone(740, 0.12, 30, 0.06), a_); add(noise(0.04, 120, 0.05, seed=5, lp=3), a_)
    star_sfx(add, REVEAL6)
    # заставка: свист + перезвон; ПОРОГ
    add(whoosh(1.3, 0.35), S0 - 0.1)
    for fq, d in [(880, 0), (1318.5, 0.09), (1760, 0.18)]:
        add(tone(fq, 1.6, 2.5, 0.07), S0 + 0.85 + d)
    add(tone(660, 0.25, 14, 0.07) + tone(990, 0.25, 16, 0.04), PLATE)
    # заставка главы: звезда
    star_sfx(add, L3 + 0.7)
    add(tone(392, 2.2, 1.8, 0.09) + tone(587.3, 2.2, 2.0, 0.06), L3 + 0.15)
    add(whoosh(0.9, 0.25, 3, 25), L3 - 0.3)
    for _, a_, _v in TRAITS:
        add(tone(990, 0.12, 28, 0.06), a_)
    if extra:
        extra(voice, add)
    # музыка: с появления кубика, приглушается под голос
    mpath = pathlib.Path(os.environ.get("MUSIC", PILOT / "audio" / "music-options" / "mac-easy-lemon.mp3"))
    music = np.zeros(n)
    hop = SR // 20
    act = np.array([np.abs(voice[i:i + hop]).max() > 0.02 for i in range(0, n, hop)], np.float32)
    if mpath.exists():
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(mpath), "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"])
        mtrk = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        start = int((LINE[2].s - 0.6) * SR)
        need = n - start
        xf = 2 * SR
        loop = mtrk.copy()
        while len(loop) < need + xf:
            ramp = np.linspace(0, 1, xf)
            loop = np.concatenate([loop[:-xf], loop[-xf:] * (1 - ramp) + mtrk[:xf] * ramp, mtrk[xf:]])
        music[start:] = loop[:need]
        a9 = np.convolve(act, np.ones(9) / 9, "same").clip(0, 1)
        gain = 0.22 - 0.13 * np.repeat(a9, hop)[:n]
        fade_in = np.clip((np.arange(n) - start) / (1.5 * SR), 0, 1)
        fade_out = np.clip((n - np.arange(n)) / (1.5 * SR), 0, 1)
        music *= gain * fade_in * fade_out
    nature = np.zeros(n)
    for path, ss, dur, a_, lvl in amb:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(dur), "-i", str(path),
                                       "-ac", "1", "-ar", str(SR), "-af", "highpass=f=250,lowpass=f=9000",
                                       "-f", "s16le", "-"])
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        if not len(x):
            continue
        x = x / (np.sqrt((x ** 2).mean()) + 1e-6) * 0.05 * lvl
        m_ = len(x)
        envl = np.minimum(1, np.arange(m_) / (1.8 * SR)) * np.minimum(1, (m_ - np.arange(m_)) / (2.5 * SR))
        i = int(a_ * SR)
        nature[i:i + m_] += (x * envl)[:max(0, n - i)]
    a11 = np.convolve(act, np.ones(11) / 11, "same").clip(0, 1)
    nature *= 1 - 0.55 * np.repeat(a11, hop)[:n]
    mix = voice + sfx + music + nature
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", str(SR), str(OUT / f"{prefix}_mix.wav")],
                   input=pcm.tobytes(), check=True)
    vp = (np.clip(voice, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    str(OUT / f"{prefix}_voice.wav")], input=vp.tobytes(), check=True)


def prepare_broll():
    pass


if __name__ == "__main__":
    import time
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        for tt in map(float, sys.argv[2:]):
            Image.fromarray((np.clip(make_frame(tt), 0, 1) * 255).astype(np.uint8)).save(OUT / f"still_{tt:05.1f}.jpg",
                                                                                      quality=88)
        sys.exit()
    build_audio()
    ENV = envelope(OUT / "min1_voice.wav")
    t0 = time.time()
    render(make_frame, END, OUT / "min1.mp4", audio=OUT / "min1_mix.wav", workers=3)
    print("готово за", round(time.time() - t0), "с; длительность", round(END, 1))
