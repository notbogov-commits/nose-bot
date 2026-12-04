"""Движок роликов ИИнсайд: маскот по слоям, типографика, окна чата, рендер в mp4.

Всё рисуется кодом (Pillow + numpy), кадры уходят в ffmpeg.
"""
import json, math, os, pathlib, subprocess, functools
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

LIB = pathlib.Path(__file__).resolve().parent
W, H, FPS = 1920, 1080, 30

BG = (11, 15, 26)
GRAPHITE = (22, 28, 46)
TEAL = (34, 227, 196)
VIOLET = (124, 92, 255)
YELLOW = (255, 210, 63)
RED = (255, 77, 109)
WHITE = (242, 244, 248)
MUTED = (140, 150, 170)
# Цвета кубика (глаза, антенна, частицы) — меняются вместе с гаммой ролика
EYE_WHITE, EYE_LINE, EYE_GLOW = (236, 252, 250), (190, 255, 245), (120, 255, 240)
ANT_HALO, ANT_CORE = (200, 150, 255), (255, 240, 255)
PART_COLS = ((235, 250, 255), (170, 245, 235))
CUBE_HUE = 0                          # поворот оттенка кубика, градусы

# Гамма ролика задаётся до импорта: PALETTE=warm → графит, чёрный, тёплый оранжевый (ролик 02).
PALETTE = os.environ.get("PALETTE", "cold")
if PALETTE == "warm":
    BG = (20, 20, 22)
    GRAPHITE = (40, 40, 43)
    TEAL = (255, 140, 56)             # главный акцент — тёплый оранжевый (имя оставлено ради совместимости)
    VIOLET = (214, 84, 44)            # второй акцент — глубокий медно-красный
    YELLOW = (255, 206, 110)
    RED = (255, 72, 96)
    WHITE = (246, 242, 236)
    MUTED = (154, 147, 140)
    EYE_WHITE, EYE_LINE, EYE_GLOW = (255, 248, 238), (255, 226, 196), (255, 186, 120)
    ANT_HALO, ANT_CORE = (255, 170, 90), (255, 244, 225)
    PART_COLS = ((255, 246, 232), (255, 200, 150))
    CUBE_HUE = 196                    # бирюза кубика (~188°) → оранжевый (~24°)
elif PALETTE == "tg":                 # спецвыпуск про Телеграм: тёмная тема Телеграма, фирменный синий + премиум-фиолетовый
    BG = (14, 22, 33)
    GRAPHITE = (23, 33, 43)
    TEAL = (52, 176, 240)             # главный акцент — синий Телеграма
    VIOLET = (160, 120, 255)          # второй акцент — премиум-фиолетовый
    YELLOW = (255, 214, 120)
    RED = (255, 77, 109)
    WHITE = (245, 247, 250)
    MUTED = (125, 143, 165)
    EYE_WHITE, EYE_LINE, EYE_GLOW = (240, 249, 255), (196, 232, 255), (120, 200, 255)
    ANT_HALO, ANT_CORE = (180, 150, 255), (245, 240, 255)
    PART_COLS = ((230, 244, 255), (200, 185, 255))
    CUBE_HUE = 1
elif PALETTE == "sky":                # спецвыпуск про Телеграм: вечернее небо, голубой + абрикос
    BG = (13, 20, 44)
    GRAPHITE = (26, 38, 74)
    TEAL = (102, 196, 255)            # главный акцент — небесно-голубой
    VIOLET = (255, 176, 136)          # второй акцент — тёплый абрикос
    YELLOW = (255, 216, 140)
    RED = (255, 77, 109)
    WHITE = (244, 247, 252)
    MUTED = (150, 166, 198)
    EYE_WHITE, EYE_LINE, EYE_GLOW = (240, 249, 255), (196, 232, 255), (130, 205, 255)
    ANT_HALO, ANT_CORE = (255, 180, 140), (255, 242, 230)
    PART_COLS = ((236, 246, 255), (255, 214, 190))
    CUBE_HUE = 1

# Сетка кадра: поля 120 px, всё выравнивается по этим линиям.
MARGIN = 120
CX, CY = W // 2, H // 2               # центр кадра
SPLIT_L = 520                         # центр левой колонки (маскот в раскладке «маскот + плашки»)
SPLIT_X = 900                         # левая граница правой колонки (плашки, списки)
SPLIT_R = (SPLIT_X + W - MARGIN) // 2 # центр правой колонки = 1350
SPLIT_W = W - MARGIN - SPLIT_X        # ширина правой колонки = 900


# ---------------------------------------------------------------- утилиты
def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def back_out(x, s=1.7):
    x = min(max(x, 0.0), 1.0) - 1
    return x * x * ((s + 1) * x + s) + 1


def win(t, a, b, fade=0.35):
    """Видимость элемента на отрезке [a, b] с плавным входом и выходом."""
    if t < a or t > b:
        return 0.0
    return min(ease((t - a) / fade), ease((b - t) / fade))


@functools.lru_cache(None)
def font(name, size):
    return ImageFont.truetype(str(LIB / "fonts" / f"{name}.ttf"), size)


def to_arr(img):
    return np.asarray(img, np.float32) / 255.0


def screen(dst, src, x, y, k=1.0):
    """Экранное сложение светящегося слоя (чёрный = прозрачный)."""
    h, w = src.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1:
        return
    s = src[y0 - y:y1 - y, x0 - x:x1 - x] * k
    d = dst[y0:y1, x0:x1]
    dst[y0:y1, x0:x1] = 1 - (1 - d) * (1 - s)


def over(dst, rgba, x, y, k=1.0):
    """Обычное наложение RGBA-слоя (float 0..1)."""
    h, w = rgba.shape[:2]
    x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + w, W), min(y + h, H)
    if x0 >= x1 or y0 >= y1 or k <= 0:
        return
    s = rgba[y0 - y:y1 - y, x0 - x:x1 - x]
    a = s[..., 3:4] * k
    dst[y0:y1, x0:x1] = dst[y0:y1, x0:x1] * (1 - a) + s[..., :3] * a


VREF = "ЙЁДАру"   # эталон высоты строки (верх Й/Ё, низ р/у)


@functools.lru_cache(192)
def text_layer(text, fnt, size, color, glow=0, stroke=0):
    """RGBA-картинка строки текста (float), с необязательным свечением."""
    f = font(fnt, size)
    pad = glow * 3 + stroke + 8
    l, _, r, _ = f.getbbox(text)
    _, t, _, b = f.getbbox(VREF)          # высота — по шрифту, а не по буквам строки: ровная базовая линия
    if not text.strip():
        l, r = 0, 1
    img = Image.new("RGBA", (r - l + pad * 2, b - t + pad * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.text((pad - l, pad - t), text, font=f, fill=color + (255,),
           stroke_width=stroke, stroke_fill=BG + (255,))
    if glow:
        g = img.filter(ImageFilter.GaussianBlur(glow))
        a = np.asarray(g, np.float32) / 255
        a[..., 3] *= 0.8
        base = np.asarray(img, np.float32) / 255
        out = a.copy()
        out[..., :3] = base[..., :3] * base[..., 3:4] + a[..., :3] * (1 - base[..., 3:4])
        out[..., 3] = np.maximum(base[..., 3], a[..., 3])
        return out, pad
    return np.asarray(img, np.float32) / 255, pad


CAP_FIRST = False          # правило автора: каждая строка на экране с большой буквы (или капсом)
CAP_KEEP = {"нсайд"}       # исключения: вторая половина логотипа «ИИнсайд»


def put_text(frame, text, x, y, fnt="Manrope-Bold", size=48, color=WHITE, k=1.0,
             anchor="lt", glow=0, stroke=0):
    """Текст по якорю: l/m/r по горизонтали, t/m/b по вертикали."""
    if k <= 0.003:
        return
    if CAP_FIRST and text[:1].islower() and text not in CAP_KEEP:
        text = text[0].upper() + text[1:]
    arr, pad = text_layer(text, fnt, size, color, glow, stroke)
    h, w = arr.shape[:2]
    cw, ch = w - pad * 2, h - pad * 2
    ox = {"l": 0, "m": cw / 2, "r": cw}[anchor[0]]
    oy = {"t": 0, "m": ch / 2, "b": ch}[anchor[1]]
    over(frame, arr, int(x - ox - pad), int(y - oy - pad), k)
    return cw, ch


def text_size(text, fnt, size):
    if CAP_FIRST and text[:1].islower() and text not in CAP_KEEP:
        text = text[0].upper() + text[1:]
    f = font(fnt, size)
    l, _, r, _ = f.getbbox(text)
    _, t, _, b = f.getbbox(VREF)
    return r - l, b - t


@functools.lru_cache(256)
def radial(r, color, power=2.0):
    """Мягкое круглое свечение (RGB float) радиуса r."""
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    k = np.clip(1 - np.sqrt(xx ** 2 + yy ** 2) / r, 0, 1) ** power
    return k[..., None] * (np.array(color, np.float32) / 255)


def rrect(size, radius, fill, outline=None, width=2, ss=2):
    """Скруглённый прямоугольник RGBA (float) со сглаживанием."""
    w, h = size
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    ImageDraw.Draw(img).rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius * ss,
                                          fill=fill, outline=outline, width=width * ss)
    return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255


# ---------------------------------------------------------------- фон
@functools.lru_cache(None)
def background(seed=42, alpha=0.22, net_only=False):
    """Тёмный фон с едва заметной нейросетью по краям (центр спокойный)."""
    rnd = np.random.default_rng(seed)
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = rnd.uniform([0, 0], [W, H], (70, 2))
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            dist = math.dist(a, b)
            if dist < 260:
                k = (1 - dist / 260) * alpha
                col = TEAL if rnd.random() < 0.75 else VIOLET
                d.line([tuple(a), tuple(b)], fill=tuple(int(c * k) for c in col), width=2)
    for p in pts:
        r = rnd.choice([3, 4, 6])
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r], fill=tuple(int(c * alpha * 1.6) for c in TEAL))
    net = to_arr(img)
    net = net + to_arr(img.filter(ImageFilter.GaussianBlur(5))) * 0.8
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    calm = np.clip(np.sqrt(((xx - W / 2) / (W * 0.42)) ** 2 + ((yy - H / 2) / (H * 0.5)) ** 2), 0, 1) ** 2
    if net_only:
        return net * calm[..., None]
    bg = np.array(BG, np.float32) / 255
    vign = 1 - 0.35 * np.clip(np.sqrt(((xx - W / 2) / W) ** 2 + ((yy - H / 2) / H) ** 2) * 1.4, 0, 1)
    return np.clip(bg * vign[..., None] + net * calm[..., None], 0, 1)


# ---------------------------------------------------------------- маскот
def warm_cube(img):
    """Перекраска кубика в тёплую гамму: бирюза → оранжевый, фиолетовая антенна → тёплый янтарь."""
    import cv2
    hsv = cv2.cvtColor(img.astype(np.float32), cv2.COLOR_RGB2HSV)
    h = hsv[..., 0]
    teal = (h > 130) & (h < 232)
    vio = (h >= 232) & (h < 340)
    h[teal] = np.clip(30 + (h[teal] - 188) * 0.35, 18, 40)
    h[vio] = 38
    hsv[..., 1] *= np.where(teal, 0.92, 0.8)
    hsv[..., 2] = np.clip(hsv[..., 2] * 1.15, 0, 1)
    return np.clip(cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB), 0, 1)


def sky_cube(img):
    """Перекраска кубика в «небо»: бирюза → небесно-голубой, фиолетовая антенна → абрикос."""
    import cv2
    hsv = cv2.cvtColor(img.astype(np.float32), cv2.COLOR_RGB2HSV)
    h = hsv[..., 0]
    teal = (h > 130) & (h < 232)
    vio = (h >= 232) & (h < 340)
    h[teal] = 203 + (h[teal] - 188) * 0.4
    h[vio] = 262 if PALETTE == "tg" else 22
    hsv[..., 1] *= np.where(teal, 0.85, 0.7)
    hsv[..., 2] = np.clip(hsv[..., 2] * 1.1, 0, 1)
    return np.clip(cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB), 0, 1)


def hue_shift(img, deg, sat=1.0, val=1.0):
    """Поворот оттенка float-RGB картинки (0..1) на deg градусов."""
    import cv2
    hsv = cv2.cvtColor(img.astype(np.float32), cv2.COLOR_RGB2HSV)
    hsv[..., 0] = (hsv[..., 0] + deg) % 360
    hsv[..., 1] = np.clip(hsv[..., 1] * sat, 0, 1)
    hsv[..., 2] = hsv[..., 2] * val
    return np.clip(cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB), 0, 1)


EMOTIONS = {
    #            look x, y    верх. веко  наклон  ниж. веко  размер  зрачок
    "neutral":   dict(lx=0.25, ly=0.0,  up=0.10, tilt=0,   lo=0.00, sc=1.00, pu=1.00),
    "guilty":    dict(lx=-0.45, ly=0.55, up=0.38, tilt=14,  lo=0.05, sc=0.97, pu=1.00),
    "sly":       dict(lx=0.65, ly=0.05, up=0.36, tilt=-8,  lo=0.28, sc=1.00, pu=0.95),
    "suspicious": dict(lx=0.75, ly=0.0, up=0.48, tilt=0,   lo=0.22, sc=1.00, pu=0.90),
    "surprised": dict(lx=0.0, ly=-0.1,  up=0.00, tilt=0,   lo=0.00, sc=1.10, pu=0.72),
    "determined": dict(lx=0.0, ly=0.05, up=0.30, tilt=-14, lo=0.10, sc=1.00, pu=1.00),
    "happy":     dict(lx=0.1, ly=-0.25, up=0.00, tilt=0,   lo=0.42, sc=1.03, pu=1.00),
    "think":     dict(lx=0.55, ly=-0.6, up=0.12, tilt=6,   lo=0.00, sc=1.00, pu=0.95),
}


def mix(a, b, k):
    return {key: a[key] + (b[key] - a[key]) * k for key in a}


class Mascot:
    """Кубик ИИнсайд: база без глаз + рисованные глаза + антенна."""

    LID = (12, 150, 160)

    def __init__(self, pad=0):
        rig = json.load(open(LIB / "rig" / "rig.json"))
        self.S = rig["size"]
        self.eyes = rig["eyes"]
        self.ant = rig["antenna"]
        base = np.asarray(Image.open(LIB / "rig" / "cube_base.png").convert("RGB"), np.float32) / 255
        corner = np.array([base[:40, :40].reshape(-1, 3).max(0)]) + 0.02
        self.base = np.clip((base - corner) * 1.12, 0, 1)            # чёрный фон = прозрачный
        if CUBE_HUE:
            self.base = sky_cube(self.base) if PALETTE in ("sky", "tg") else warm_cube(self.base)
        c1, c2 = self.eyes
        self.tilt = math.degrees(math.atan2(c2["cy"] - c1["cy"], c2["cx"] - c1["cx"]))
        lum = self.base.max(2)
        ys, xs = np.nonzero(lum > 0.10)
        self.bbox = (xs.min(), ys.min(), xs.max(), ys.max())   # видимая часть кубика
        self.cache = {}
        self.scale = 1.0
        if pad:                       # запас по краям, чтобы ореол антенны не обрезался
            # нарисованное свечение в PNG срезано верхним краем исходника: плавно гасим его
            # над шариком антенны, дальше светит программный ореол (без резкой границы)
            top = max(1, int(self.ant["cy"] - self.ant["r"]))
            ramp = np.clip(np.arange(top, dtype=np.float32) / top, 0, 1)
            self.base[:top] *= (ramp * ramp * (3 - 2 * ramp))[:, None, None]
            self.base = np.pad(self.base, ((pad, pad), (pad, pad), (0, 0)))
            self.eyes = [dict(e, cx=e["cx"] + pad, cy=e["cy"] + pad) for e in self.eyes]
            self.ant = dict(self.ant, cx=self.ant["cx"] + pad, cy=self.ant["cy"] + pad)
            self.bbox = tuple(v + pad for v in self.bbox)
            self.S += 2 * pad
            self.scale = self.S / (self.S - 2 * pad)   # во столько раз увеличивать size при вписывании

    def _eye(self, e, side, p, blink):
        """Один глаз в собственной системе координат лица, ss=2."""
        ss = 2
        w, h = e["w"] * p["sc"], e["h"] * p["sc"]
        R = int(max(w, h) * 0.75)
        Wd = R * 2 * ss
        img = Image.new("RGBA", (Wd, Wd), (0, 0, 0, 0))
        cx = cy = Wd / 2
        rel = e["angle"] - self.tilt                      # наклон глаза относительно лица
        a = math.radians(rel)
        pts = [(cx + (w / 2 * math.cos(u) * math.cos(a) - h / 2 * math.sin(u) * math.sin(a)) * ss,
                cy + (w / 2 * math.cos(u) * math.sin(a) + h / 2 * math.sin(u) * math.cos(a)) * ss)
               for u in np.linspace(0, 2 * math.pi, 120)]
        # маска глаза
        emask = Image.new("L", (Wd, Wd), 0)
        ImageDraw.Draw(emask).polygon(pts, fill=255)
        white = Image.new("RGBA", (Wd, Wd), EYE_WHITE + (255,))
        # зрачок
        pd = ImageDraw.Draw(white)
        pw, ph = w * 0.50 * p["pu"], h * 0.54 * p["pu"]
        px = cx + p["lx"] * w * 0.24 * ss
        py = cy + p["ly"] * h * 0.20 * ss
        pd.ellipse([px - pw / 2 * ss, py - ph / 2 * ss, px + pw / 2 * ss, py + ph / 2 * ss], fill=(8, 22, 40, 255))
        hr = pw * 0.17 * ss
        hx, hy = px + pw * 0.2 * ss, py - ph * 0.22 * ss
        pd.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=(255, 255, 255, 255))
        img.paste(white, (0, 0), emask)
        # веки: верхнее (наклон: + = внешний край ниже) и нижнее
        up = min(1.0, p["up"] + blink * (1 - p["up"]))
        lo = p["lo"] * (1 - blink)
        top, bot = cy - h / 2 * ss * 1.05, cy + h / 2 * ss * 1.05
        span = bot - top
        sgn = -1 if side == 0 else 1                       # внешний край: слева у левого глаза
        tl = math.tan(math.radians(p["tilt"]))
        lid = Image.new("L", (Wd, Wd), 0)
        ld = ImageDraw.Draw(lid)
        edge = []
        if up > 0.001:
            yl = top + span * up
            f = lambda x: yl + sgn * (x - cx) * tl
            poly = [(0, 0), (Wd, 0), (Wd, f(Wd)), (0, f(0))]
            ld.polygon(poly, fill=255)
            edge.append(((0, f(0)), (Wd, f(Wd))))
        if lo > 0.001:
            yb = bot - span * lo * 0.6
            ld.ellipse([cx - w * ss * 0.9, yb, cx + w * ss * 0.9, yb + span * 1.6], fill=255)
        lidm = Image.fromarray((np.asarray(lid, np.float32) * np.asarray(emask, np.float32) / 255).astype(np.uint8))
        arr = np.asarray(img).copy()
        arr[..., 3] = (arr[..., 3].astype(np.float32) * (1 - np.asarray(lidm, np.float32) / 255)).astype(np.uint8)
        img = Image.fromarray(arr)
        # линия века
        ed = ImageDraw.Draw(img)
        if blink > 0.85:                                   # закрытый глаз: дужка
            d2 = ImageDraw.Draw(img)
            yb = cy + h * ss * 0.08
            d2.arc([cx - w / 2 * ss * 0.9, yb - h * ss * 0.25, cx + w / 2 * ss * 0.9, yb + h * ss * 0.25],
                   15, 165, fill=EYE_LINE + (255,), width=7 * ss)
        elif up > 0.02:
            emk = np.asarray(emask) > 0
            line = Image.new("L", (Wd, Wd), 0)
            for (x0, y0), (x1, y1) in edge:
                ImageDraw.Draw(line).line([(x0, y0), (x1, y1)], fill=255, width=5 * ss)
            ln = (np.asarray(line) > 0) & emk
            arr = np.asarray(img).copy()
            arr[ln] = EYE_LINE + (255,)
            img = Image.fromarray(arr)
        img = img.resize((Wd // ss, Wd // ss), Image.LANCZOS)
        # мягкое свечение вокруг глаза
        a = np.asarray(img, np.float32) / 255
        glow = np.asarray(Image.fromarray((a[..., 3] * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(10)),
                          np.float32) / 255
        rgb = a[..., :3] * a[..., 3:4] + (np.array(EYE_GLOW) / 255) * (glow * 0.35 * (1 - a[..., 3]))[..., None]
        alpha = np.maximum(a[..., 3], glow * 0.35)
        out = Image.fromarray((np.dstack([rgb / np.maximum(alpha, 1e-4)[..., None], alpha]) * 255)
                              .clip(0, 255).astype(np.uint8), "RGBA")
        return out.rotate(-self.tilt, resample=Image.BICUBIC)

    def render(self, emo="neutral", emo2=None, k=0.0, blink=0.0, voice=0.0):
        """Кадр кубика 1200x1200 (float RGB на чёрном)."""
        p = EMOTIONS[emo] if emo2 is None else mix(EMOTIONS[emo], EMOTIONS[emo2], ease(k))
        key = (tuple(round(v, 2) for v in p.values()), round(blink, 2))
        if key not in self.cache:
            layer = Image.new("RGBA", (self.S, self.S), (0, 0, 0, 0))
            for i, e in enumerate(self.eyes):
                eye = self._eye(e, i, p, blink)
                layer.alpha_composite(eye, (int(e["cx"] - eye.width / 2), int(e["cy"] - eye.height / 2)))
            if len(self.cache) > 400:
                self.cache.clear()
            self.cache[key] = np.asarray(layer, np.float32) / 255
        ey = self.cache[key]
        out = self.base * (1 - ey[..., 3:4]) + ey[..., :3] * ey[..., 3:4]
        # антенна дышит голосом
        v = min(1.0, voice) ** 0.8
        for rr, col, pw, amp in [(2.0 + 3.2 * v, ANT_HALO, 2.2, 0.15 + 0.85 * v),   # ореол
                                 (0.9 + 0.5 * v, ANT_CORE, 1.6, 0.05 + 0.95 * v)]:  # горячая сердцевина
            g = radial(max(2, int(self.ant["r"] * rr)), col, pw)
            gx, gy = int(self.ant["cx"] - g.shape[1] / 2), int(self.ant["cy"] - g.shape[0] / 2)
            x0, y0 = max(0, gx), max(0, gy)
            sl = out[y0:gy + g.shape[0], x0:gx + g.shape[1]]
            gg = g[y0 - gy:y0 - gy + sl.shape[0], x0 - gx:x0 - gx + sl.shape[1]]
            sl[:] = 1 - (1 - sl) * (1 - gg * amp)
        return out


# ---------------------------------------------------------------- частицы переднего плана
_PART = None


def _particles_init(n=70, seed=7):
    rnd = np.random.default_rng(seed)
    ps = []
    for _ in range(n):
        depth = rnd.uniform(0, 1)                      # ближе — крупнее, быстрее, ярче
        ang = rnd.uniform(0, 6.283)
        sp = 10 + 30 * depth
        ps.append(dict(x=rnd.uniform(0, W), y=rnd.uniform(0, H), r=int(2 + depth * 3),
                       vx=math.cos(ang) * sp, vy=math.sin(ang) * sp - 6,
                       wob=rnd.uniform(10, 40), ph=rnd.uniform(0, 6.28), per=rnd.uniform(5, 11),
                       a=0.35 + 0.45 * depth, tw=rnd.uniform(0.2, 0.6), twp=rnd.uniform(2, 6),
                       col=PART_COLS[0] if rnd.random() < 0.75 else PART_COLS[1]))
    return ps


@functools.lru_cache(64)
def _bokeh(r, col):
    """Маленькая мягкая светящаяся точка."""
    R = r * 3
    yy, xx = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    d = np.sqrt(xx ** 2 + yy ** 2)
    a = np.exp(-(d / r) ** 2) + 0.18 * np.exp(-(d / (r * 2.4)) ** 2)
    return np.clip(a, 0, 1)[..., None] * (np.array(col, np.float32) / 255)


def particles(frame, t, k=1.0):
    """Мелкие частицы, свободно летающие в разные стороны поверх кадра (ненавязчиво)."""
    global _PART
    if _PART is None:
        _PART = _particles_init()
    for p in _PART:
        x = (p["x"] + p["vx"] * t + p["wob"] * math.sin(t * 6.283 / p["per"] + p["ph"])) % (W + 60) - 30
        y = (p["y"] + p["vy"] * t + p["wob"] * math.cos(t * 6.283 / (p["per"] * 1.3) + p["ph"])) % (H + 60) - 30
        a = p["a"] * (1 - p["tw"] + p["tw"] * (0.5 + 0.5 * math.sin(t * 6.283 / p["twp"] + p["ph"]))) * k
        spr = _bokeh(p["r"], p["col"])
        screen(frame, spr, int(x - spr.shape[1] / 2), int(y - spr.shape[0] / 2), a)


def blink_at(t, seed=1, every=3.6):
    """Моргание: 0..1, раз в несколько секунд, иногда двойное."""
    rnd = np.random.default_rng(seed)
    times, s = [], 1.2
    while s < 4000:
        times.append(s)
        if rnd.random() < 0.18:
            times.append(s + 0.32)
        s += every * rnd.uniform(0.6, 1.4)
    for b in times:
        d = t - b
        if 0 <= d < 0.18:
            return math.sin(d / 0.18 * math.pi)
    return 0.0


def place_mascot(frame, img, cx, cy, size, t, k=1.0, bob=True, shadow=True, bbox=None):
    """Вписывает кубик: центр ВИДИМОЙ части (с антенной) ставится в (cx, cy)."""
    if k <= 0.003:
        return
    if bbox is not None:
        s_ = size / img.shape[0]
        bx = (bbox[0] + bbox[2]) / 2 * s_
        by = (bbox[1] + bbox[3]) / 2 * s_
        cx, cy = cx + size / 2 - bx, cy + size / 2 - by
    dy = math.sin(t * 2 * math.pi / 2.8) * size * 0.018 if bob else 0
    rot = math.sin(t * 2 * math.pi / 5.3) * 1.4 if bob else 0
    im = Image.fromarray((img * 255).astype(np.uint8)).resize((size, size), Image.BILINEAR)
    if rot:
        im = im.rotate(rot, resample=Image.BILINEAR)
    arr = np.asarray(im, np.float32) / 255
    if shadow:
        sw = int(size * 0.34 * (1 - dy / size * 2))
        sh = radial(sw, TEAL, 1.6)
        sh = np.asarray(Image.fromarray((sh * 255).astype(np.uint8)).resize((sw * 2, max(sw // 5, 4))),
                        np.float32) / 255
        bottom = (bbox[3] / img.shape[0] * size - size / 2) if bbox is not None else size * 0.43
        screen(frame, sh, int(cx - sw), int(cy + bottom + size * 0.03), 0.55 * k)
    screen(frame, arr, int(cx - size / 2), int(cy - size / 2 + dy), k)


# ---------------------------------------------------------------- голос
def envelope(wav_path, fps=FPS):
    """Громкость голоса по кадрам 0..1 (для антенны)."""
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(wav_path), "-ac", "1", "-ar", "16000",
                                   "-f", "s16le", "-"])
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    hop = 16000 // fps
    n = len(x) // hop
    rms = np.sqrt((x[:n * hop].reshape(n, hop) ** 2).mean(1))
    rms = rms / (np.percentile(rms, 97) + 1e-6)
    sm = np.convolve(np.clip(rms, 0, 1), np.ones(3) / 3, "same")
    return sm


def silences(path, noise="-35dB", d=0.18):
    out = subprocess.run(["ffmpeg", "-i", str(path), "-af", f"silencedetect=n={noise}:d={d}", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = [float(l.split("silence_start: ")[1]) for l in out.splitlines() if "silence_start" in l]
    en = [float(l.split("silence_end: ")[1].split()[0]) for l in out.splitlines() if "silence_end" in l]
    return list(zip(st, en))


def phrase_times(text, path, duration):
    """Разбивает реплику на предложения и находит их начало по паузам в аудио."""
    import re
    parts = [p for p in re.split(r"(?<=[.!?»])\s+(?=[А-ЯЁA-Z«])", text) if p.strip()]
    gaps = [(a + b) / 2 for a, b in silences(path) if 0.2 < a < duration - 0.2]
    total = sum(len(p) for p in parts)
    starts, acc = [0.0], 0
    for p in parts[:-1]:
        acc += len(p)
        guess = duration * acc / total
        if gaps:
            g = min(gaps, key=lambda x: abs(x - guess))
            guess = g if abs(g - guess) < 1.6 else guess
        starts.append(guess)
    return list(zip(parts, starts))


# ---------------------------------------------------------------- рендер
def render(make_frame, duration, out_path, audio=None, workers=4):
    """Рендерит кадры параллельно кусками и склеивает в mp4."""
    import multiprocessing as mp
    out_path = pathlib.Path(out_path)
    tmp = out_path.parent / "_parts"
    tmp.mkdir(exist_ok=True)
    n = int(duration * FPS)
    chunks = [(i * n // workers, (i + 1) * n // workers, tmp / f"p{i}.mp4") for i in range(workers)]
    with mp.get_context("fork").Pool(workers) as pool:
        pool.starmap(_render_chunk, [(make_frame, a, b, str(p)) for a, b, p in chunks])
    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.name}'\n" for _, _, p in chunks))
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst)]
    if audio:
        cmd += ["-i", str(audio), "-c:a", "aac", "-b:a", "192k", "-shortest"]
    cmd += ["-c:v", "copy", "-movflags", "+faststart", str(out_path)]
    subprocess.run(cmd, check=True)
    for _, _, p in chunks:
        p.unlink()
    lst.unlink()
    tmp.rmdir()


def _render_chunk(make_frame, a, b, path):
    proc = subprocess.Popen(["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                             "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "medium",
                             "-crf", "18", "-pix_fmt", "yuv420p", path], stdin=subprocess.PIPE)
    for i in range(a, b):
        fr = make_frame(i / FPS)
        proc.stdin.write((np.clip(fr, 0, 1) * 255).astype(np.uint8).tobytes())
    proc.stdin.close()
    proc.wait()
