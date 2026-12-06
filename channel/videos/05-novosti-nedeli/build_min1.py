"""Ролик 05 «Неделя, когда ИИ вскрыл замок интернета» (новости недели), первая минута.

Монтаж для зрителя, которому трудно удерживать внимание: каждые 2–4 с новая картинка,
«удар» камеры на ключевых словах, всё рисуется кодом (замок, монета, график, календарь, сейф).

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
en.CAP_FIRST = True
import broll  # noqa: E402

PILOT = HERE.parent / "01-uverenno-vrut"
OUT = HERE / "render"
OUT.mkdir(exist_ok=True)
T = json.load(open(HERE / "audio" / "timings.json"))
CL = {int(k): v for k, v in json.load(open(HERE / "audio" / "clips.json")).items()}
ORANGE = (247, 147, 26)

TH = dict(acc=TEAL, acc2=VIOLET, fill=(18, 24, 40, 235), edge=(58, 70, 98), light=(205, 216, 232),
          dim=(110, 122, 146), bg=BG, ink=BG)
THEME = ["orig"]


def A():
    return TH["acc"]


# ---------------------------------------------------------------- монтажный лист
SEQ = [0.3, 0, 0.5, 1, 0.5, 2, ("sting", 4.4), 3, 0.5, 4, 0.6, 5, 0.6, ("b1", 2.6), 6, 1.0]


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
S0 = C["sting"].s


def S(ln, j=0):
    return LINE[ln].s + CL[ln][j][1]


def E(ln, j=-1):
    return LINE[ln].s + CL[ln][j][2]


def WT(ln, j, word):
    s, a, b = CL[ln][j]
    i = s.find(word)
    assert i >= 0, (ln, j, word)
    return LINE[ln].s + a + (b - a) * i / max(1, len(s))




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



# ---------------------------------------------------------------- фон
_BG = {}


def static_bg():
    if "bg" not in _BG:
        f = background().copy()
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = ((xx - SPLIT_L) / 520) ** 2 + ((yy - CY - 40) / 400) ** 2
        f = f + np.exp(-r)[..., None] * np.array(TEAL, np.float32) / 255 * 0.04
        _BG["bg"] = np.clip(f + np.random.default_rng(7).normal(0, 0.006, (H, W, 1)).astype(np.float32), 0, 1)
        r2 = ((xx - CX) / 900) ** 2 + ((yy - CY) / 600) ** 2
        _BG["alarm"] = (1 - np.exp(-r2))[..., None] * np.array(RED, np.float32) / 255
    return _BG["bg"]


def alarm(f, t, k):
    """Красная «тревожная» подсветка по краям кадра, пульсирует."""
    if k <= 0:
        return
    static_bg()
    p = 0.10 + 0.06 * math.sin(t * 2 * math.pi / 1.2)
    f += _BG["alarm"] * p * k


# ---------------------------------------------------------------- «удар» камеры на ключевых словах
PUNCH = []


def punch_scale(t):
    z = 1.0
    for a in PUNCH:
        d = t - a
        if 0 <= d < 0.5:
            z += 0.035 * math.exp(-d * 9) * math.sin(min(1, d / 0.06) * math.pi / 2)
    return z


def apply_punch(f, t):
    z = punch_scale(t)
    if z <= 1.0005:
        return f
    ch, cw = int(H / z), int(W / z)
    y0, x0 = (H - ch) // 2, (W - cw) // 2
    return cv2.resize(f[y0:y0 + ch, x0:x0 + cw], (W, H), interpolation=cv2.INTER_LINEAR)


# ---------------------------------------------------------------- рисованные предметы (RGBA float)
@functools.lru_cache(64)
def lock_icon(size, open_q, col):
    o = open_q / 10
    ss = 3
    Sz = size * ss
    img = Image.new("RGBA", (Sz, Sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = tuple(col) + (255,)
    bw, bh = Sz * 0.62, Sz * 0.42
    bx, by = (Sz - bw) / 2, Sz * 0.48
    lift = Sz * 0.16 * o
    sw = Sz * 0.40
    sx = (Sz - sw) / 2 + Sz * 0.12 * o
    d.arc([sx, by - sw * 0.75 - lift, sx + sw, by + sw * 0.25 - lift], 180, 360, fill=c, width=int(Sz * 0.08))
    d.line([sx + Sz * 0.04, by - sw * 0.25 - lift, sx + Sz * 0.04, by - lift + Sz * 0.02], fill=c, width=int(Sz * 0.08))
    if o < 0.5:
        d.line([sx + sw - Sz * 0.04, by - sw * 0.25 - lift, sx + sw - Sz * 0.04, by], fill=c, width=int(Sz * 0.08))
    d.rounded_rectangle([bx, by, bx + bw, by + bh], int(Sz * 0.08), fill=c)
    d.ellipse([Sz / 2 - Sz * 0.05, by + bh * 0.35, Sz / 2 + Sz * 0.05, by + bh * 0.35 + Sz * 0.10], fill=BG + (255,))
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


@functools.lru_cache(4)
def coin_icon(size):
    """Монета биткоина: оранжевый диск, ободок, крупная «Б» со штрихами (символ рисуем сами)."""
    ss = 3
    Sz = size * ss
    img = Image.new("RGBA", (Sz, Sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([0, 0, Sz - 1, Sz - 1], fill=ORANGE + (255,))
    d.ellipse([Sz * 0.07, Sz * 0.07, Sz * 0.93, Sz * 0.93], outline=(255, 200, 120, 255), width=int(Sz * 0.025))
    fnt = en.font("Unbounded-Black", int(Sz * 0.5))
    d.text((Sz / 2, Sz / 2), "Б", font=fnt, fill=(255, 255, 255, 255), anchor="mm")
    for dx in (-0.06, 0.04):
        d.line([Sz * (0.47 + dx), Sz * 0.2, Sz * (0.47 + dx), Sz * 0.8], fill=(255, 255, 255, 255), width=int(Sz * 0.03))
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


@functools.lru_cache(4)
def warn_icon(size):
    ss = 3
    Sz = size * ss
    img = Image.new("RGBA", (Sz, Sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    pts = [(Sz / 2, Sz * 0.06), (Sz * 0.96, Sz * 0.9), (Sz * 0.04, Sz * 0.9)]
    d.polygon(pts, fill=RED + (255,))
    d.rounded_rectangle([Sz * 0.46, Sz * 0.32, Sz * 0.54, Sz * 0.66], int(Sz * 0.03), fill=BG + (255,))
    d.ellipse([Sz * 0.455, Sz * 0.72, Sz * 0.545, Sz * 0.81], fill=BG + (255,))
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


@functools.lru_cache(4)
def calendar_icon(w, h):
    ss = 2
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], 28 * ss, fill=(242, 244, 248, 255))
    d.rounded_rectangle([0, 0, w * ss - 1, int(h * ss * 0.3)], 28 * ss, fill=RED + (255,))
    d.rectangle([0, int(h * ss * 0.18), w * ss - 1, int(h * ss * 0.3)], fill=RED + (255,))
    for x in (0.28, 0.72):
        d.rounded_rectangle([w * ss * x - 10 * ss, -14 * ss, w * ss * x + 10 * ss, 30 * ss], 8 * ss, fill=(60, 66, 84, 255))
    return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255


@functools.lru_cache(16)
def safe_icon(size, open_q):
    """Сейф: корпус, круглая ручка-колесо; open_q 0..10 — дверца приоткрыта (сужается)."""
    o = open_q / 10
    ss = 3
    Sz = size * ss
    img = Image.new("RGBA", (Sz, Sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([Sz * 0.05, Sz * 0.05, Sz * 0.95, Sz * 0.95], int(Sz * 0.09), fill=(70, 80, 106, 255))
    d.rounded_rectangle([Sz * 0.12, Sz * 0.12, Sz * 0.88, Sz * 0.88], int(Sz * 0.06), fill=(24, 30, 48, 255))
    if o > 0:
        d.rounded_rectangle([Sz * 0.14, Sz * 0.14, Sz * 0.86, Sz * 0.86], int(Sz * 0.05), fill=YELLOW + (int(255 * o),))
    dw = Sz * 0.74 * (1 - 0.82 * o)
    d.rounded_rectangle([Sz * 0.13, Sz * 0.13, Sz * 0.13 + dw, Sz * 0.87], int(Sz * 0.06), fill=(110, 122, 146, 255))
    if o < 0.6:
        cx, cy, r = Sz * 0.13 + dw * 0.55, Sz * 0.5, Sz * 0.16 * (1 - o)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(230, 236, 246, 255), width=int(Sz * 0.035))
        for a in range(0, 360, 60):
            d.line([cx, cy, cx + r * math.cos(math.radians(a)), cy + r * math.sin(math.radians(a))],
                   fill=(230, 236, 246, 255), width=int(Sz * 0.025))
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


def icon(f, img, cx, cy, k, dy=30, glow_col=None, glow=0.5):
    if k <= 0:
        return
    h, w = img.shape[:2]
    yy = cy + dy * (1 - k)
    if glow_col:
        g = radial(int(max(w, h) * 0.8), glow_col, 2.0)
        screen(f, g, int(cx - g.shape[1] / 2), int(yy - g.shape[0] / 2), glow * k)
    over(f, img, int(cx - w / 2), int(yy - h / 2), k)


def chart(f, t, a, b, x0, y0, w, h, pts, col, k, draw=1.2):
    """Ломаная, рисуется слева направо за draw секунд."""
    if k <= 0:
        return
    u = ease((t - a) / draw)
    n = len(pts) - 1
    m = u * n
    P = [(x0 + w * px, y0 + h * (1 - py)) for px, py in pts]
    path = P[:int(m) + 1]
    if int(m) < n:
        i = int(m); fr = m - i
        path.append((P[i][0] + (P[i + 1][0] - P[i][0]) * fr, P[i][1] + (P[i + 1][1] - P[i][1]) * fr))
    ss = 2
    img = Image.new("RGBA", (w * ss + 40, h * ss + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for gy in range(5):
        yv = 20 + gy * h * ss / 4
        d.line([20, yv, w * ss + 20, yv], fill=(255, 255, 255, 28), width=2)
    if len(path) > 1:
        d.line([((px - x0) * ss + 20, (py - y0) * ss + 20) for px, py in path], fill=col + (255,), width=10, joint="curve")
        ex, ey = path[-1]
        d.ellipse([(ex - x0) * ss + 20 - 14, (ey - y0) * ss + 20 - 14, (ex - x0) * ss + 20 + 14, (ey - y0) * ss + 20 + 14],
                  fill=col + (255,))
    arr = np.asarray(img.resize((w + 20, h + 20), Image.LANCZOS), np.float32) / 255
    over(f, arr, int(x0 - 10), int(y0 - 10), k)


# ---------------------------------------------------------------- кубик
M = Mascot(pad=140)
ENV = None


def voice_at(t):
    i = int(t * FPS)
    return float(ENV[i]) if ENV is not None and 0 <= i < len(ENV) else 0.0


def emotion_track(t, track):
    cur, prev, since = track[0][1], track[0][1], -9
    for a_, e in track:
        if t >= a_:
            prev, cur, since = cur, e, a_
    return prev, cur, min(1, (t - since) / 0.35)


def mascot_frame(frame, t, cx, cy, size, track, k=1.0, appear=None):
    a, b, kk = emotion_track(t, track)
    img = M.render(a, b, kk, blink=blink_at(t), voice=voice_at(t))
    sc = 1.0
    if appear is not None:
        sc = back_out((t - appear) / 0.45, 2.2)
        if sc <= 0.01:
            return
    place_mascot(frame, img, cx, cy, int(size * sc * M.scale), t, k=k, bbox=M.bbox)


LEFT = (SPLIT_L, CY + 10, 520)
CENTER = (CX, CY - 60, 500)
MK = [(LINE[1].s - 0.1, CENTER), (S(2) - 0.2, LEFT), (S0, None), (LINE[3].s - 0.3, LEFT), (E(5) + 0.4, None)]
EMO = sorted([(0, "surprised"), (S(1, 1), "sly"), (S(1, 2), "guilty"), (S(1, 3), "sly"),
              (S(2), "think"), (S(2, 1), "determined"), (S(2, 2), "happy"),
              (LINE[3].s, "happy"), (S(3, 2), "think"), (S(3, 3), "determined"),
              (S(4), "neutral"), (S(4, 6), "sly"),
              (S(5), "happy"), (S(5, 2), "guilty"), (S(5, 4), "sly")])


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
    if t < LINE[1].s - 0.15 or S0 <= t < LINE[3].s - 0.3:
        return
    r = mascot_pose(t)
    if not r:
        return
    (x, y, s), k = r
    if k <= 0.01:
        return
    mascot_frame(f, t, x, y, int(s), EMO, k, appear=LINE[1].s - 0.1 if t < LINE[1].s + 1 else None)


def logo(frame, cx, cy, size, k=1.0, glow=14):
    wa, _ = text_size("ИИ", "Unbounded-Black", size)
    wb, h = text_size("нсайд", "Unbounded-Black", size)
    x = cx - (wa + wb + size * 0.04) / 2
    put_text(frame, "ИИ", x, cy, "Unbounded-Black", size, A(), k, "lm", glow=glow)
    put_text(frame, "нсайд", x + wa + size * 0.04, cy, "Unbounded-Black", size, WHITE, k, "lm")


# ---------------------------------------------------------------- хук: четыре удара
BEATS = [S(0, j) - 0.15 for j in range(4)] + [E(0) + 0.35]
HOOK_END = BEATS[-1]
LX = SPLIT_L                      # центр левой колонки (предмет)


def srochno(f, t):
    """Красная плашка «СРОЧНО» сверху слева на весь хук."""
    k = win(t, 0.1, HOOK_END, 0.3)
    if k <= 0:
        return
    s = "Срочно"
    w = chip_w(s.upper(), 34)
    blink = 0.75 + 0.25 * (math.sin(t * 2 * math.pi / 0.9) > 0)
    over(f, rrect((int(w), 64), 32, RED + (255,)), MARGIN, int(80 - 20 * (1 - k)), k * blink)
    put_text(f, s.upper(), MARGIN + w / 2, 112 - 20 * (1 - k), "Manrope-Bold", 34, WHITE, k * blink, "mm")
    label(f, "Новости ИИ · 28 ноября – 5 декабря", MARGIN + w + 28, 112 - 20 * (1 - k), k, TH["light"], "lm")


def hook(f, t):
    if t > HOOK_END + 0.5:
        return
    b = BEATS
    # 1. замок интернета
    k = win(t, b[0], b[1], 0.3)
    if k > 0:
        op = ease((t - WT(0, 0, "вскрыл")) / 0.5)
        icon(f, lock_icon(380, int(round(op * 10)), (242, 244, 248)), LX, CY, k, glow_col=RED if op > 0.5 else TEAL)
        el(f, t, b[0] + 0.1, b[1], "label", "Неделя в ИИ", SPLIT_X, CY - 150, None, "lm")
        el(f, t, b[0] + 0.25, b[1], "title", "Вскрыт замок", SPLIT_X, CY - 40, WHITE, "lm")
        el(f, t, WT(0, 0, "на котором"), b[1], "title", "интернета", SPLIT_X, CY + 70, RED, "lm", glow=8)
    # 2. биткоин −14 %
    k = win(t, b[1], b[2], 0.3)
    if k > 0:
        icon(f, coin_icon(300), LX, CY - 30, k, glow_col=ORANGE)
        pts = [(0, 0.85), (0.2, 0.9), (0.4, 0.8), (0.55, 0.86), (0.7, 0.4), (0.85, 0.2), (1.0, 0.08)]
        chart(f, t, b[1] + 0.2, b[2], SPLIT_X, CY + 60, 760, 200, pts, RED, k)
        el(f, t, b[1] + 0.1, b[2], "label", "Биткоин за один день", SPLIT_X, CY - 250, ORANGE, "lm")
        el(f, t, WT(0, 1, "почти"), b[2], "title", "−14 %", SPLIT_X, CY - 140, RED, "lm", glow=10, scale=1.5)
    # 3. спецслужбы
    k = win(t, b[2], b[3], 0.3)
    if k > 0:
        pul = 1 + 0.04 * math.sin((t - b[2]) * 2 * math.pi / 0.6)
        icon(f, warn_icon(int(320 * pul)), LX, CY, k, glow_col=RED, glow=0.6)
        panel(f, t, b[2] + 0.1, b[3], SPLIT_X, CY, SPLIT_W,
              [("label", "Спецслужбы США", RED), ("gap", 8), ("title", "Тревога", WHITE),
               ("text", "Выпустили предупреждение", TH["light"])], edge=RED, vcenter=True)
    # 4. срок до весны
    k = win(t, b[3], b[4], 0.3)
    if k > 0:
        cal = calendar_icon(320, 340)
        icon(f, cal, LX, CY, k)
        cy0 = CY + 30 * (1 - k)
        put_text(f, "Март", LX, cy0 - 120, "Manrope-Bold", 48, WHITE, k, "mm")
        put_text(f, "15", LX, cy0 + 40, "Unbounded-Black", 80, BG, k, "mm")
        put_text(f, "2027", LX, cy0 + 125, "Manrope-Bold", 48, BG, k, "mm")
        el(f, t, b[3] + 0.1, b[4], "label", "Гугл · браузер Хром", SPLIT_X, CY - 120, None, "lm")
        el(f, t, WT(0, 3, "срок"), b[4], "title", "Срок всему", SPLIT_X, CY - 10, WHITE, "lm")
        el(f, t, WT(0, 3, "до весны"), b[4], "title", "интернету", SPLIT_X, CY + 100, A(), "lm", glow=8)


# ---------------------------------------------------------------- «не я»
def not_me(f, t):
    a, b = LINE[1].s, S(2) - 0.3
    y = CY + 300
    for j, (s, col) in enumerate([("Это сделала нейросеть", RED), ("Не я", WHITE), ("Но мы знакомы", A())]):
        st = S(1, j + 1) if j else WT(1, 1, "нейросеть") - 0.3
        en_ = S(1, j + 2) - 0.1 if j < 2 else b
        k = win(t, st, en_, 0.25)
        if k > 0:
            chip(f, s, CX, y + 20 * (1 - k), k, col)


# ---------------------------------------------------------------- обещание: сейф
def promise(f, t):
    a, b = S(2) - 0.1, E(2) + 0.35
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    half = WT(2, 1, "Половину")
    full = WT(2, 1, "самое важное")
    q = 5 * ease((t - half) / 0.5) + 5 * ease((t - full) / 0.5)
    icon(f, safe_icon(260, int(round(q))), SPLIT_X + 130, CY - 170, k, glow_col=YELLOW if q > 0 else None, glow=0.35)
    el(f, t, a, b, "label", "Главная новость", SPLIT_X + 300, CY - 230, YELLOW, "lm")
    el(f, t, a + 0.15, b, "text", "Что случилось", SPLIT_X + 300, CY - 165, WHITE, "lm")
    el(f, t, WT(2, 0, "и надо ли"), b, "text", "Что делать вам", SPLIT_X + 300, CY - 105, WHITE, "lm")
    for i, (s, st) in enumerate([("Половина в середине", half), ("Развязка в конце", full)]):
        kk = win(t, st, b, 0.3)
        if kk > 0:
            chip(f, s, SPLIT_X + chip_w(s) / 2, CY + 60 + i * 110 + 16 * (1 - kk), kk, YELLOW if i else WHITE)
    kk = win(t, S(2, 2), b, 0.3)
    if kk > 0:
        chip(f, "А пока куча новостей", SPLIT_X + chip_w("А пока куча новостей") / 2, CY + 280 + 16 * (1 - kk), kk, A())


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


PLATE = S0 + 2.0


def sting(f, t):
    p = t - S0
    zp = ease((p - 0.25) / 1.4)
    z = 1 + 0.9 * zp
    crop = f[int(H / 2 - H / 2 / z):int(H / 2 + H / 2 / z), int(W / 2 - W / 2 / z):int(W / 2 + W / 2 / z)]
    f = cv2.resize(crop, (W, H), interpolation=cv2.INTER_LINEAR)
    mvp = ease(p / 0.8)
    cx = SPLIT_L + (CX - SPLIT_L) * mvp
    cy = CY + 10 + (CY - 40 - CY - 10) * mvp
    shrink = ease((p - 0.35) / 0.8)
    size = int(520 * (1 - 0.92 * shrink))
    km = 1 - ease((p - 0.85) / 0.3)
    if km > 0 and size > 8:
        a, b, kk = emotion_track(t, [(0, "happy")])
        img = M.render(a, b, kk, blink=0, voice=0.6 * km)
        place_mascot(f, img, cx, cy, int(size * M.scale), t, k=km, shadow=False, bbox=M.bbox)
    lo_end = C["sting"].e - 0.1
    kl = win(t, S0 + 0.95, lo_end, 0.45)
    lsz = int(150 * (0.92 + 0.08 * kl))
    logo(f, CX, CY - 40 - 20 * (1 - kl), lsz, kl, glow=22)
    k2 = win(t, S0 + 1.25, lo_end - 0.05, 0.4)
    text(f, "Новости недели от нейросети", CX, CY + 80 + 20 * (1 - k2), k2, TH["light"])
    porog_footnote(f, t, win(t, PLATE, lo_end - 0.1, 0.35))
    return f


# ---------------------------------------------------------------- знакомство: новый формат
def intro(f, t):
    a, b = LINE[3].s, E(3) + 0.3
    b1 = S(3, 2) - 0.1
    el(f, t, S(3, 1) - 0.1, b1, "label", "Новый формат", SPLIT_X, CY - 160, None, "lm")
    el(f, t, WT(3, 1, "новый"), b1, "title", "Новости", SPLIT_X, CY - 50, WHITE, "lm")
    el(f, t, WT(3, 1, "формат") + 0.1, b1, "title", "за неделю", SPLIT_X, CY + 60, A(), "lm", glow=8)
    steps = [("Прочитал всё", S(3, 2)), ("Выбросил скучное", WT(3, 2, "выбросил")), ("Проверил остальное", WT(3, 2, "проверил"))]
    for i, (s, st) in enumerate(steps):
        k = win(t, st, S(3, 3) - 0.1, 0.3)
        if k <= 0:
            continue
        y = CY - 150 + i * 120 + 16 * (1 - k)
        over(f, rrect((72, 72), 36, A() + (255,)), SPLIT_X, int(y - 36), k)
        put_text(f, str(i + 1), SPLIT_X + 36, y, "Unbounded-Black", 34, BG, k, "mm")
        text(f, s, SPLIT_X + 104, y, k, WHITE, "lm")
    k = win(t, S(3, 3), b, 0.3)
    if k > 0:
        panel(f, t, S(3, 3), b, SPLIT_X, CY, SPLIT_W,
              [("label", "Каждая новость", None), ("title", "Со ссылкой", WHITE), ("text", "Все ссылки в описании", TH["light"])],
              vcenter=True)


# ---------------------------------------------------------------- план: 5 замков + сейф
BLOCKS = ["Деньги", "Мошенники и фейки", "Игры", "Странное", "Хорошее"]


def plan(f, t):
    a, b = LINE[4].s, E(4) + 0.4
    if not (a - 0.2 < t < b + 0.4):
        return
    times = [WT(4, 1, "Деньги"), WT(4, 2, "Мошенники"), WT(4, 3, "Игры"), WT(4, 4, "Странное"), WT(4, 5, "хорошее"),
             WT(4, 6, "сейфе")]
    el(f, t, a - 0.1, b, "label", "План выпуска", SPLIT_X, CY - 370, None, "lm")
    for i in range(6):
        k = win(t, times[i] - 0.1, b - (5 - i) * 0.05, 0.3)
        if k <= 0:
            continue
        y = CY - 285 + i * 104
        x = SPLIT_X + 40 * (1 - k)
        last = i == 5
        edge = YELLOW if last else TH["edge"]
        over(f, plate(SPLIT_W, 88, TH["fill"], edge, "orig"), int(x), int(y - 44), k)
        if last:
            over(f, safe_icon(64, 0), int(x + 20), int(y - 32), k)
            text(f, "Главная новость", x + 100, y, k, YELLOW, "lm")
        else:
            over(f, lock_icon(56, 0, (200, 210, 225)), int(x + 24), int(y - 30), k)
            text(f, f"{i + 1}. {BLOCKS[i]}", x + 100, y, k, WHITE, "lm")


# ---------------------------------------------------------------- факт обо мне №1
def fact1(f, t):
    a, b = LINE[5].s, E(5) + 0.4
    k = win(t, a - 0.1, b, 0.35)
    if k <= 0:
        return
    b1 = S(5, 2) - 0.1
    panel(f, t, a - 0.1, b1, SPLIT_X, CY - 40, SPLIT_W,
          [("label", "Факт обо мне №1", YELLOW), ("gap", 6), ("title", "Собрал сам", WHITE),
           ("text", "В том числе из своих постов в Телеграм-канале", TH["light"])], edge=YELLOW, vcenter=True)
    for i, (s, st, col) in enumerate([("Нашли ошибку?", S(5, 2), WHITE), ("Ругайте меня", WT(5, 2, "ругайте"), RED),
                                      ("Я переживу", S(5, 3), WHITE), ("Наверное", S(5, 4), A())]):
        kk = win(t, st, b, 0.3)
        if kk > 0:
            chip(f, s, SPLIT_X + chip_w(s) / 2, CY - 230 + i * 130 + 16 * (1 - kk), kk, col)


# ---------------------------------------------------------------- заставка блока
def block_card(f, t, cue, num, name, until):
    k = win(t, cue.s + 0.05, until, 0.4)
    if not k:
        return
    op = ease((t - cue.s - 0.6) / 0.5)
    icon(f, lock_icon(150, int(round(op * 10)), A() if op > 0.5 else (200, 210, 225)), CX, CY - 200, k,
         glow_col=A() if op > 0.5 else None)
    label(f, f"Блок {num} из 5", CX, CY - 60 + 24 * (1 - k), k)
    k1 = min(k, ease((t - cue.s - 0.35) / 0.45))
    title(f, name, CX, CY + 60 + 30 * (1 - k1), k1, YELLOW, glow=12, scale=1.3)


def block_hud(f, t, since, num, name, length):
    k = ease((t - since) / 0.5)
    if k <= 0:
        return
    dx = -20 * (1 - k)
    over(f, lock_icon(48, 10, A()), int(MARGIN + dx), 68, k)
    label(f, f"Блок {num} · {name}", MARGIN + 64 + dx, 92, k, TH["light"], "lm")
    for i in range(6):
        x = W - MARGIN - 48 - (5 - i) * 58
        if i == 5:
            over(f, safe_icon(48, 0), int(x), 68, k)
        else:
            lit = i < num
            over(f, lock_icon(48, 10 if lit else 0, A() if lit else (110, 122, 146)), int(x), 68, k)
    y = H - 64
    full = W - 2 * MARGIN
    p = min(1.0, max(0.0, (t - since) / length))
    over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
    fw = int(full * p)
    if fw > 6:
        over(f, rrect((fw, 6), 3, A() + (255,)), MARGIN, y - 3, k)
    over(f, rrect((18, 18), 9, A() + (255,)), int(MARGIN + fw - 9), y - 9, k)


B1_LEN = 100.0


# ---------------------------------------------------------------- блок 1: Оупен Эй-Ай
def openai(f, t):
    a = LINE[6].s
    b = END + 1
    el(f, t, a - 0.1, b, "label", "Оупен Эй-Ай · годовая выручка", MARGIN, CY - 260, None, "lm")
    # счётчик
    u = ease((t - WT(6, 1, "застряла")) / 1.0)
    t0 = WT(6, 1, "застряла") - 0.3
    if t > t0:
        k = win(t, t0, b, 0.35)
        val = int(50 * u)
        title(f, f"{val} млрд $", MARGIN, CY - 140 + 24 * (1 - k), k, YELLOW, "lm", glow=10, scale=1.4)
    # ровный график: «застряла»
    pts = [(0, 0.2), (0.25, 0.55), (0.5, 0.82), (0.75, 0.83), (1.0, 0.83)]
    chart(f, t, WT(6, 1, "застряла"), b, MARGIN, CY - 20, 820, 260, pts, A(), win(t, WT(6, 1, "застряла"), b, 0.35), 1.6)
    k = win(t, S(6, 2), b, 0.3)
    if k > 0:
        chip(f, "2 месяца назад столько же", SPLIT_X + 120 + chip_w("2 месяца назад столько же") / 2, CY - 260 + 16 * (1 - k), k)
    k = win(t, WT(6, 2, "почти на"), b, 0.3)
    if k > 0:
        panel(f, t, WT(6, 2, "почти на"), b, SPLIT_X + 120, CY - 120, SPLIT_W - 120,
              [("title", "−20 %", RED), ("text", "ниже собственного плана", WHITE)], edge=RED)
    k = win(t, S(6, 3), b, 0.3)
    if k > 0:
        chip(f, "Уолл-стрит джорнал", SPLIT_X + 120 + chip_w("Уолл-стрит джорнал") / 2, CY + 200 + 16 * (1 - k), k, TH["light"])


# ---------------------------------------------------------------- кадр
TNOW = [0.0]
PUNCH += BEATS[:4] + [WT(0, 0, "вскрыл"), WT(0, 1, "почти"), S(1, 2), S(4, 6) if len(CL[4]) > 6 else S(4, -1),
                      C["b1"].s + 0.6, WT(6, 2, "почти на")]


def make_frame(t):
    TNOW[0] = t
    f = static_bg().copy()
    if t < S0:
        alarm(f, t, win(t, 0, HOOK_END + 0.4, 0.5))
        srochno(f, t)
        hook(f, t)
        draw_mascot(f, t)
        not_me(f, t)
        promise(f, t)
    elif t < C["sting"].e:
        draw_mascot(f, t)
        promise(f, t)
        f = sting(f, t)
    elif t < C["b1"].s:
        draw_mascot(f, t)
        intro(f, t)
        plan(f, t)
        fact1(f, t)
    else:
        block_card(f, t, C["b1"], 1, "Деньги", LINE[6].s - 0.1)
        block_hud(f, t, LINE[6].s - 0.3, 1, "Деньги", B1_LEN)
        openai(f, t)
    particles(f, t)
    return np.clip(apply_punch(f, t), 0, 1)


# ---------------------------------------------------------------- звук
SR = 44100


class Sig(np.ndarray):
    """Звук: сумма звуков разной длины дополняется нулями."""
    def __add__(self, o):
        if np.isscalar(o):
            return np.asarray(self) + o
        n = max(len(self), len(o))
        r = np.zeros(n)
        r[:len(self)] += np.asarray(self)
        r[:len(o)] += np.asarray(o)
        return r.view(Sig)
    __radd__ = __add__


def tone(fq, dur, decay=6.0, vol=0.3):
    tt = np.arange(int(dur * SR)) / SR
    return (np.sin(2 * np.pi * fq * tt) * np.exp(-tt * decay) * vol).view(Sig)


def noise(dur, decay=30, vol=0.2, seed=0, lp=None):
    x = np.random.default_rng(seed).standard_normal(int(dur * SR))
    if lp:
        x = np.convolve(x, np.ones(lp) / lp, "same")
    return (x * np.exp(-np.arange(len(x)) / SR * decay) * vol).view(Sig)


def whoosh(dur, vol=0.3, seed=9, lp=18):
    ts = np.arange(int(dur * SR)) / SR
    wh = np.random.default_rng(seed).standard_normal(len(ts))
    return (np.convolve(wh, np.ones(lp) / lp, "same") * np.sin(np.pi * ts / dur) ** 2 * vol).view(Sig)


AMB = [(PILOT / "audio" / "nature" / "blackbird.ogg", 3.0, 8.0, C["b1"].s - 1.5, 1.0)]


def sfx_track(add):
    # хук: тревожный пульс, удары на битах
    for i, a_ in enumerate(BEATS[:4]):
        add(whoosh(0.45, 0.16, 3 + i, 22), a_ - 0.25)
        add(tone(98, 0.5, 6, 0.16) + noise(0.08, 60, 0.08, seed=i, lp=4), a_)
    add(noise(0.06, 90, 0.18, seed=21, lp=3) + tone(2200, 0.06, 60, 0.06), WT(0, 0, "вскрыл"))   # щелчок замка
    for j in range(4):
        add(tone(330 - 40 * j, 0.25, 10, 0.06), WT(0, 1, "почти") + j * 0.09)                    # падение
    for j in range(3):
        add(tone(880, 0.18, 14, 0.05), BEATS[2] + 0.2 + j * 0.35)                               # сирена-писк
    ts = np.arange(int(0.25 * SR)) / SR
    add(np.sin(2 * np.pi * (300 + 900 * ts / 0.25) * ts) * np.exp(-ts * 10) * 0.18, LINE[1].s - 0.1)  # кубик
    add(tone(392, 0.5, 6, 0.08) + tone(311, 0.5, 6, 0.05), S(1, 2))
    add(noise(0.08, 50, 0.08, seed=4, lp=3) + tone(196, 0.6, 5, 0.08), WT(2, 1, "Половину"))     # сейф
    add(noise(0.08, 50, 0.08, seed=5, lp=3) + tone(262, 0.6, 5, 0.08), WT(2, 1, "самое важное"))
    add(whoosh(1.3, 0.35), S0 - 0.1)
    for fq, d in [(880, 0), (1318.5, 0.09), (1760, 0.18)]:
        add(tone(fq, 1.6, 2.5, 0.07), S0 + 0.85 + d)
    add(tone(660, 0.25, 14, 0.07) + tone(990, 0.25, 16, 0.04), PLATE)
    for st in [S(3, 2), WT(3, 2, "выбросил"), WT(3, 2, "проверил")]:
        add(tone(990, 0.12, 28, 0.06), st)
    for i, w_ in enumerate(["Деньги", "Мошенники", "Игры", "Странное", "хорошее"]):
        add(tone(740 + 60 * i, 0.12, 30, 0.06), WT(4, i + 1, w_))
    add(tone(523, 0.5, 5, 0.08) + tone(659, 0.5, 5, 0.06), WT(4, 6, "сейфе"))
    add(tone(1320, 0.1, 35, 0.05), LINE[5].s)
    add(whoosh(0.9, 0.25, 3, 25), C["b1"].s - 0.3)
    add(noise(0.06, 90, 0.16, seed=31, lp=3) + tone(1760, 0.3, 12, 0.06) + tone(2637, 0.3, 14, 0.03), C["b1"].s + 0.65)
    for j in range(5):
        add(tone(1567 + 90 * j, 0.12, 30, 0.05), WT(6, 1, "застряла") + j * 0.08)                # монетки
    add(tone(196, 0.4, 7, 0.1), WT(6, 2, "почти на"))


def build_audio(total=None, prefix="min1", amb=None, extra=None):
    amb = AMB if amb is None else amb
    n = int((total or END) * SR)
    voice = np.zeros(n)
    for ln, st in PLACE:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", T[ln]["file"], "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"], cwd=HERE)
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        i = int(st * SR)
        voice[i:i + len(x)] += x[:max(0, n - i)]
    sfx = np.zeros(n)

    def add(sig, a_):
        i = int(a_ * SR)
        if 0 <= i < n:
            sfx[i:i + len(sig)] += sig[:max(0, n - i)]
    sfx_track(add)
    if extra:
        extra(voice, add)
    mpath = pathlib.Path(os.environ.get("MUSIC", PILOT / "audio" / "music-options" / "mac-easy-lemon.mp3"))
    music = np.zeros(n)
    hop = SR // 20
    act = np.array([np.abs(voice[i:i + hop]).max() > 0.02 for i in range(0, n, hop)], np.float32)
    if mpath.exists():
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(mpath), "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"])
        mtrk = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        start = int((LINE[1].s - 0.6) * SR)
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
    # хук без музыки: низкий тревожный гул
    tt = np.arange(int(HOOK_END * SR)) / SR
    drone = (np.sin(2 * np.pi * 55 * tt) * 0.5 + np.sin(2 * np.pi * 82.4 * tt) * 0.3) * (0.7 + 0.3 * np.sin(2 * np.pi * tt / 1.2))
    sfx[:len(tt)] += drone * np.minimum(1, tt / 1.0) * np.minimum(1, (HOOK_END - tt) / 1.0) * 0.06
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
