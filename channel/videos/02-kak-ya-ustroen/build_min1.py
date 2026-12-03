"""Ролик 02 «Как я устроен внутри», первая минута.

Хук (номера токенов, дождь из чисел) → знакомство (кубик ещё бирюзовый, как в ролике 01) → шторка-перекраска
в графит и тёплый оранжевый → «ФАКТ ОБО МНЕ №1» → план-квест из 5 уровней → заставка канала → глава 1.

Запуск: python3 build_min1.py              → render/min1.mp4
        python3 build_min1.py stills t…    → render/still_*.jpg
"""
import os
os.environ.setdefault("PALETTE", "warm")          # гамма ролика 02 — до импорта движка
import sys, json, math, pathlib, subprocess, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from engine import *  # noqa
import broll  # noqa: E402

PILOT = HERE.parent / "01-uverenno-vrut"
OUT = HERE / "render"
OUT.mkdir(exist_ok=True)
T = json.load(open(HERE / "audio" / "timings.json"))
CL = {int(k): v for k, v in json.load(open(HERE / "audio" / "clips.json")).items()}
MONO = "JetBrainsMono-Medium"

# Цвета плашек в тёплой гамме
FILL = (34, 34, 37, 235)
EDGE = (82, 82, 88)
DIM = (96, 88, 80)
LIGHT = (222, 214, 204)
ORANGE = TEAL                    # главный акцент (в движке переопределён на оранжевый)

# ---------------------------------------------------------------- монтажный лист
# Строки озвучки идут целиком (паузы внутри строки — естественные), между блоками — воздух.
SEQ = [0.4, 0, 0.5, 1, 0.9, 2, ("wipe", 1.6), 37, 1.0, 3, 0.7, 4, 0.4, ("sting", 4.6), ("ch1", 2.8), 5, 1.2]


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
S0, L3, WIPE = C["sting"].s, C["ch1"].s, C["wipe"].s + 0.35


def S(ln, j=0):
    """Начало предложения j строки ln (время ролика)."""
    return LINE[ln].s + CL[ln][j][1]


def E(ln, j=-1):
    return LINE[ln].s + CL[ln][j][2]


def at(ln, x):
    """Момент x секунд от начала строки ln."""
    return LINE[ln].s + x


# ---------------------------------------------------------------- типографика: только три стиля
def label(f, s, x, y, k=1.0, col=ORANGE, anchor="mm"):
    put_text(f, s.upper(), x, y, "Manrope-Bold", 34, col, k, anchor)


def text(f, s, x, y, k=1.0, col=WHITE, anchor="mm"):
    put_text(f, s, x, y, "Manrope-Bold", 48, col, k, anchor)


def title(f, s, x, y, k=1.0, col=WHITE, anchor="mm", glow=0, scale=1.0):
    sz = max(8, int(80 * scale))
    if glow:
        put_text(f, s, x, y, "Unbounded-Black", sz, col, k, anchor, glow=glow)
    else:
        put_text(f, s, x, y, "Unbounded-Black", sz, col, k, anchor)


def mono(f, s, x, y, k=1.0, col=WHITE, anchor="mm", size=56):
    put_text(f, s, x, y, MONO, size, col, k, anchor)


def el(f, t, a, b, kind, s, x, y, col=WHITE, anchor="mm", dy=24, fade=0.35, glow=0):
    """Элемент: появляется снизу и уходит вниз тем же движением."""
    k = win(t, a, b, fade)
    if k <= 0:
        return 0.0
    yy = y + dy * (1 - k)
    if kind == "label":
        label(f, s, x, yy, k, col, anchor)
    elif kind == "text":
        text(f, s, x, yy, k, col, anchor)
    elif kind == "title":
        title(f, s, x, yy, k, col, anchor, glow=glow)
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
        elif kind == "pair":                       # ("pair", слева, справа, цвет справа[, время])
            items.append(("pair", r[1], r[2], y + 32, r[4] if len(r) > 4 else None, r[3]))
            y += 64
        elif kind == "gap":
            y += r[1]
        elif kind == "custom":
            items.append(("custom", r[2], None, y, None, r[1]))
            y += r[1]
    return y + PAD, items


def panel(f, t, a, b, x, y, w, rows, edge=EDGE, fill=FILL, dx=40, dy=0, align="l", vcenter=False):
    k = win(t, a, b, 0.35)
    if k <= 0:
        return 0
    h, items = panel_layout(w, rows)
    y0 = (y - h / 2 if vcenter else y) + dy * (1 - k)
    x0 = x + dx * (1 - k)
    over(f, rrect((int(w), int(h)), 24, fill, edge + (255,), 2), int(x0), int(y0), k)
    tx = x0 + PAD if align == "l" else x0 + w / 2
    an = "lm" if align == "l" else "mm"
    for it in items:
        kind = it[0]
        kk = k * (ease((t - it[4]) / 0.35) if it[4] is not None else 1)
        if kind == "custom":
            it[1](f, x0 + PAD, y0 + it[3], w - 2 * PAD, k)
            continue
        yy = y0 + it[3] + 12 * (1 - (kk / k if k else 0))
        if kind == "label":
            label(f, it[1], tx, yy, kk, it[2], an)
        elif kind == "text":
            text(f, it[1], tx, yy, kk, it[2], an)
        elif kind == "title":
            title(f, it[1], tx, yy, kk, it[2], an)
        elif kind == "pair":
            text(f, it[1], x0 + PAD, yy, kk, WHITE, "lm")
            put_text(f, it[2], x0 + w - PAD, yy, MONO, 44, it[5], kk, "rm")
    return h


def chip(f, s, x, y, k, col=WHITE, edge=EDGE, fill=FILL, size=56, font_name=MONO, h=None, box=1.0):
    """Фишка с текстом по центру (x, y); box — проявление рамки (при разрезании строки рамки появляются,
    когда кусочки уже разошлись)."""
    if k <= 0:
        return
    w, _ = text_size(s, font_name, size)
    h = h or int(size * 1.7)
    if box > 0:
        over(f, rrect((int(w + 48), h), 18, fill, edge + (255,), 3), int(x - w / 2 - 24), int(y - h / 2), k * box)
    put_text(f, s, x, y, font_name, size, col, k, "mm")


def chip_w(s, size=56, font_name=MONO):
    return text_size(s, font_name, size)[0] + 48


# ---------------------------------------------------------------- фон
_STATIC = None


def static_bg():
    """Статичный фон: графит с тёплым светом, тонкая сеть по краям, зерно."""
    global _STATIC
    if _STATIC is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        f = np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32) / 255
        top = np.array((44, 44, 46), np.float32) / 255           # нейтральный графит сверху
        f = f + (top - f) * np.clip(1 - yy / H, 0, 1)[..., None] * 0.9

        def glow(cx, cy, rx, ry, col, a):
            r = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            return np.exp(-r)[..., None] * np.array(col, np.float32) / 255 * a
        grey = (200, 200, 204)
        f = f + glow(SPLIT_L, CY + 40, 560, 420, grey, 0.05) + glow(W - 260, 120, 700, 420, grey, 0.04)
        f = f + glow(SPLIT_L, CY + 40, 380, 300, ORANGE, 0.025)   # чуть тепла только у кубика
        net = background(net_only=True)
        net = net.mean(2, keepdims=True) * 0.8 + net * 0.2            # сеть почти серая
        f = 1 - (1 - f) * (1 - net * 0.6)
        f = f * broll.vignette(0.45)
        grain = np.random.default_rng(7).normal(0, 0.006, (H, W, 1)).astype(np.float32)
        _STATIC = np.clip(f + grain, 0, 1)
    return _STATIC


def cold(f):
    """Кадр «до перекраски»: как в ролике 01 — тёмно-синий фон, бирюзовые акценты."""
    hsv = cv2.cvtColor(f.astype(np.float32), cv2.COLOR_RGB2HSV)
    h, s, v = hsv[..., 0], hsv[..., 1], hsv[..., 2]
    warm = (h < 75) & (s > 0.12)            # красный (зачёркивания) не трогаем
    hh = h
    tgt = 178 + 42 * np.clip(1 - v * 3.5, 0, 1)          # яркое → бирюза, тёмное → синий
    h[:] = np.where(warm, np.clip(tgt + (hh - 28) * 0.8, 150, 225), h)
    out = cv2.cvtColor(hsv, cv2.COLOR_HSV2RGB)
    w = (np.clip(1 - v * 3.2, 0, 1) * np.clip(1 - s * 2.5, 0, 1))[..., None]      # тёмные серые → синие
    out = out * (1 - w) + out * np.array((0.72, 1.0, 1.95), np.float32) * w
    return np.clip(out, 0, 1)


# ---------------------------------------------------------------- дождь из чисел
COLS = []


def _rain_init():
    rnd = np.random.default_rng(11)
    for i, x in enumerate(range(40, W, 68)):
        img = Image.new("L", (64, 2 * H), 0)
        d = ImageDraw.Draw(img)
        fnt = font(MONO, 34)
        for y in range(0, 2 * H, 46):
            if rnd.random() < 0.72:
                d.text((32, y + 23), str(rnd.integers(0, 10)), font=fnt, fill=int(rnd.uniform(90, 255)), anchor="mm")
        a = np.asarray(img, np.float32) / 255
        COLS.append(dict(x=x - 32, a=a, sp=rnd.uniform(90, 240), ph=rnd.uniform(0, 2 * H), lvl=rnd.uniform(0.35, 1)))


def rain(f, t, k):
    if k <= 0:
        return
    if not COLS:
        _rain_init()
    col = np.array(ORANGE, np.float32) / 255
    for c in COLS:
        off = int((c["ph"] + c["sp"] * t) % H)
        a = c["a"][H - off:2 * H - off]
        spr = a[..., None] * col
        screen(f, spr, c["x"], 0, k * 0.32 * c["lvl"])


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


LEFT = (SPLIT_L, CY, 520)
CENTER = (CX, CY - 70, 560)
MK = [(S(2) + 3.0, CENTER), (S(2, 2), LEFT), (S0, None), (S(5) - 0.4, LEFT)]
EMO = sorted([(0, "surprised"), (S(2, 1), "happy"), (S(2, 2), "neutral"), (S(2, 3), "determined"),
              (S(2, 4), "sly"), (S(2, 5), "happy"), (S(37), "sly"), (S(37, 2), "happy"),
              (WIPE + 0.2, "surprised"), (S(3, 1), "happy"), (S(3, 3), "neutral"), (S(3, 4), "happy"),
              (S(3, 5), "sly"), (S(4), "determined"), (S(4, 2), "sly"),
              (S(5), "neutral"), (S(5, 1), "think"), (S(5, 3), "surprised")])


def mascot_pose(t):
    """Позы с плавным переходом 0.7 с; None — кубик уезжает влево из колонки."""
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
    if t < LINE[2].s - 0.1 or S0 <= t < S(5) - 0.4:
        return
    r = mascot_pose(t) or (CENTER, 1.0)
    (x, y, s), k = r
    mascot_frame(f, t, x, y, int(s), EMO, k, appear=LINE[2].s - 0.05 if t < LINE[2].s + 1 else None)


def logo(frame, cx, cy, size, k=1.0, glow=14):
    wa, _ = text_size("ИИ", "Unbounded-Black", size)
    wb, h = text_size("нсайд", "Unbounded-Black", size)
    x = cx - (wa + wb + size * 0.04) / 2
    put_text(frame, "ИИ", x, cy, "Unbounded-Black", size, ORANGE, k, "lm", glow=glow)
    put_text(frame, "нсайд", x + wa + size * 0.04, cy, "Unbounded-Black", size, WHITE, k, "lm")


# ---------------------------------------------------------------- хук: «Привет! Как дела?» → номера
HOOK = ["При", "вет", "!", " Как", " дела", "?"]
NUMS = ["9012", "4471", "0", "31203", "15781", "30"]          # номера условные (подпись на экране)
L0 = LINE[0].s
NUM_T = [at(0, 4.5), at(0, 6.2), at(0, 8.05), at(0, 8.3), at(0, 8.5), at(0, 8.7)]
TYPE_A, TYPE_B = at(0, 0.05), at(0, 2.2)
SPLIT_T = at(0, 3.05)
NOLET = at(0, 9.75)               # «Ни одной буквы»
ONLY = at(0, 10.95)               # «Только номера»
NAME = at(0, 12.05)               # «Даже моё имя…»
NAME_SPLIT = at(0, 13.2)
HOOK_END = LINE[0].e + 0.35
ROW_Y = CY - 70
GAP = 26


def hook_positions():
    ws = [max(chip_w(s.strip()), chip_w(nm)) for s, nm in zip(HOOK, NUMS)]
    tot = sum(ws) + GAP * (len(ws) - 1)
    xs, x = [], CX - tot / 2
    for w in ws:
        xs.append(x + w / 2); x += w + GAP
    # «слитные» позиции: как буквы стоят в строке ввода
    full = "".join(HOOK)
    fw, _ = text_size(full, MONO, 56)
    x0, cs = CX - fw / 2, []
    acc = ""
    for s in HOOK:
        a = text_size(acc, MONO, 56)[0] if acc else 0
        b = text_size(acc + s, MONO, 56)[0]
        cs.append(x0 + (a + b) / 2)
        acc += s
    return xs, cs


HX, HC = hook_positions()


def hook(f, t):
    if t > HOOK_END + 0.1:
        return
    kall = win(t, L0 - 0.2, HOOK_END, 0.4)
    # строка ввода с печатью
    kb = min(kall, 1 - ease((t - SPLIT_T) / 0.3))
    if kb > 0:
        full = "".join(HOOK)
        n = int(len(full) * min(1, max(0, (t - TYPE_A) / (TYPE_B - TYPE_A))))
        bw = 1080
        over(f, rrect((bw, 132), 30, FILL, EDGE + (255,), 2), int(CX - bw / 2), int(ROW_Y - 66), kb)
        fw, _ = text_size(full, MONO, 56)
        if t < SPLIT_T:                # в момент разреза текст строки подменяется кусочками на тех же местах
            put_text(f, full[:n], CX - fw / 2, ROW_Y, MONO, 56, WHITE, kb, "lm")
        if t < SPLIT_T and (n < len(full) or (t * 2) % 2 < 1.2):
            cx_ = CX - fw / 2 + (text_size(full[:n], MONO, 56)[0] if n else 0) + 10
            over(f, rrect((6, 66), 3, ORANGE + (255,)), int(cx_), int(ROW_Y - 33), kb)
    # подпись: «вы видите» → «я вижу»
    el(f, t, at(0, 1.6), SPLIT_T - 0.05, "label", "Это видите вы", CX, ROW_Y - 170, LIGHT)
    el(f, t, SPLIT_T + 0.3, NAME - 0.1, "label", "А это вижу я", CX, ROW_Y - 170, ORANGE)
    # кусочки
    sp = ease((t - SPLIT_T) / 0.6)
    gone = ease((t - NOLET) / 0.3)                 # буквы уходят вверх…
    up = ease((t - NOLET - 0.35) / 0.5)            # …и только потом номера встают на их место
    if t >= SPLIT_T:
        kc = kall * (1 - gone)
        for i, s in enumerate(HOOK):
            x = HC[i] + (HX[i] - HC[i]) * sp
            if kc > 0:
                chip(f, s.strip(), x, ROW_Y - 30 * gone, kc, box=ease((sp - 0.6) / 0.4))
        for i, s in enumerate(NUMS):
            kn = min(kall, ease((t - NUM_T[i]) / 0.3))
            if kn <= 0:
                continue
            grow = 1 + 0.25 * math.sin(math.pi * min(1, max(0, (t - ONLY) / 0.5)))
            y = ROW_Y + 130 - 130 * up + 20 * (1 - kn)
            sz = int(56 * grow)
            chip(f, s, HX[i], y, kn, ORANGE, ORANGE, size=sz)
    # моё имя: «ИИнсайд» → два кусочка → два номера
    kname = win(t, NAME, HOOK_END, 0.35)
    if kname > 0:
        ny = CY + 190
        sp2 = ease((t - NAME_SPLIT) / 0.5)
        wa, wb = chip_w("ИИ"), chip_w("нсайд")
        xa = CX - (wa + wb + GAP * sp2) / 2 + wa / 2
        xb = CX + (wa + wb + GAP * sp2) / 2 - wb / 2
        if sp2 <= 0:
            chip(f, "ИИнсайд", CX, ny + 20 * (1 - kname), kname)
        else:
            chip(f, "ИИ", xa - 24 * sp2, ny, kname)
            chip(f, "нсайд", xb + 24 * sp2, ny, kname)
            kn = min(kname, ease((t - NAME_SPLIT - 0.45) / 0.3))
            chip(f, "22510", xa - 24 * sp2, ny + 130 + 20 * (1 - kn), kn, ORANGE, ORANGE)
            chip(f, "81347", xb + 24 * sp2, ny + 130 + 20 * (1 - kn), kn, ORANGE, ORANGE)
    el(f, t, NUM_T[0], NAME - 0.1, "label", "Номера для примера", CX, H - 150, MUTED)


# ---------------------------------------------------------------- «внутри нет слов» → дождь из чисел
NOT = [("слов", S(1) + 1.5), ("картинок", S(1, 1) + 0.3), ("голосов", S(1, 1) + 1.4),
       ("шкафа с фактами", S(1, 1) + 2.8)]


def no_words(f, x, y, w, k):
    for i, (s, a) in enumerate(NOT):
        cx = x + (w / 4 if i % 2 == 0 else 3 * w / 4)
        cy = y + 40 + (i // 2) * 84
        text(f, s, cx, cy, k, WHITE)
        tt = TNOW[0]
        if tt > a:
            p = ease_out((tt - a) / 0.3)
            tw, _ = text_size(s, "Manrope-Bold", 48)
            over(f, rrect((max(6, int((tw + 24) * p)), 8), 4, RED + (255,)), int(cx - tw / 2 - 12), int(cy - 2), k)


TNOW = [0.0]


def inside(f, t):
    a, b = LINE[1].s - 0.1, S(1, 2) - 0.6
    panel(f, t, a, b, CX - 520, CY, 1040, [("label", "Внутри меня нет", ORANGE), ("gap", 10),
                                         ("custom", 168, no_words)], vcenter=True, dx=0, dy=30, align="c")
    k = win(t, S(1, 2) - 0.3, LINE[1].e + 0.6, 0.4)
    if k > 0:
        panel(f, t, S(1, 2) - 0.3, LINE[1].e + 0.6, CX - 420, CY, 840,
              [("title", "Только числа", WHITE), ("text", "Очень много чисел", ORANGE)], vcenter=True, dx=0,
              dy=30, align="c")


# ---------------------------------------------------------------- знакомство
def intro(f, t):
    kl = win(t, S(2, 1), S(2, 2) - 0.1, 0.35)
    logo(f, CX, CY + 290 + 20 * (1 - kl), 76, kl)
    el(f, t, S(2, 1) + 1.0, S(2, 2) - 0.1, "text", "Нейросеть и ведущий канала", CX, CY + 380, LIGHT)
    a, b = S(2, 2) + 0.5, S(2, 4) - 0.25
    panel(f, t, a, b, SPLIT_X, CY - 200, SPLIT_W,
          [("label", "Обещал в прошлом ролике", ORANGE), ("text", "Показать, как я устроен внутри", WHITE),
           ("gap", 24), ("text", "Обещания надо выполнять.", LIGHT, S(2, 3)),
           ("text", "Даже если ты кубик", ORANGE, S(2, 3) + 1.3)])
    el(f, t, S(2, 4), LINE[2].e + 0.3, "title", "Вскрываюсь", SPLIT_R, CY - 60)
    el(f, t, S(2, 5), LINE[2].e + 0.3, "text", "Аккуратно и без паники", SPLIT_R, CY + 60, ORANGE)


# ---------------------------------------------------------------- затравка: в конце — ГТА 6
# кадры из игры (официальный сайт Rockstar Games, по просьбе автора)
TEASER_PH = [("gta6-vice-city.jpg", lambda: (S(37) - 0.5, S(37, 1) + 0.3), dict(focus=(0.55, 0.5), pan=(0.04, 0.0))),
             ("gta6-beach.jpg", lambda: (S(37, 1) - 0.3, LINE[37].e + 0.9), dict(focus=(0.45, 0.5), pan=(-0.04, 0.0)))]


def teaser_bg(f, t):
    for name, ab, prm in TEASER_PH:
        a, b = ab()
        k = win(t, a, b, 0.6)
        if k > 0:
            d = dict(blur=0.6, bright=0.62, sat=0.85, zoom=0.08, tint=(1.0, 0.97, 0.94))
            d.update(prm)
            fr = broll.photo(HERE / "assets" / name, t - a, dur=b - a, **d) * broll.vignette()
            f[:] = f * (1 - k) + fr * k


def teaser(f, t):
    a, b = S(37) - 0.1, LINE[37].e + 0.6
    panel(f, t, a, b, SPLIT_X, CY - 190, SPLIT_W,
          [("label", "В конце ролика", ORANGE), ("text", "Куда заглянем дальше", WHITE),
           ("gap", 24), ("text", "Подсказка: самая обсуждаемая", LIGHT, S(37, 1)),
           ("text", "игра в мире", LIGHT, S(37, 1) + 0.6)])
    el(f, t, S(37, 2), b, "title", "ГТА 6", SPLIT_X, CY + 250, ORANGE, "lm", glow=12)


# ---------------------------------------------------------------- шторка-перекраска
WIPE_D = 1.2
RMAX = math.hypot(W, H) + 60


def wipe_r(t):
    return RMAX * ease((t - WIPE) / WIPE_D) if t > WIPE else 0.0


_DIST = None


def apply_wipe(f, t):
    """До шторки весь кадр холодный (как в ролике 01); шторка расходится кругом от кубика."""
    global _DIST
    r = wipe_r(t)
    if r >= RMAX - 1:
        return f
    c = cold(f)
    if r <= 0:
        return c
    if _DIST is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        _DIST = np.sqrt((xx - SPLIT_L) ** 2 + (yy - CY) ** 2)
    m_ = np.clip((r - _DIST) / 6 + 0.5, 0, 1)[..., None]
    out = c * (1 - m_) + f * m_
    ring = np.exp(-((_DIST - r) / 14) ** 2)[..., None] * (np.array(ORANGE, np.float32) / 255)
    return np.clip(1 - (1 - out) * (1 - ring * 0.9), 0, 1)


# ---------------------------------------------------------------- «я перекрасился», ФАКТ ОБО МНЕ №1
def swatches(f, x, y, w, k):
    items = [("Графит", (52, 50, 48)), ("Чёрный", (8, 8, 8)), ("Оранжевый", ORANGE)]
    sw = 200
    gap = (w - 3 * sw) / 2
    tt = TNOW[0]
    for i, (name, col) in enumerate(items):
        ki = min(k, ease((tt - (S(3, 4) + 0.3 + i * 0.25)) / 0.3))
        if ki <= 0:
            continue
        hl = ease((tt - (S(3, 4) + 3.2)) / 0.4) if i == 2 else 0
        xx = x + i * (sw + gap)
        over(f, rrect((sw, 150), 20, col + (255,), (ORANGE if hl > 0.5 else EDGE) + (255,), 3 + int(3 * hl)),
             int(xx), int(y + 10 + 16 * (1 - ki)), ki)
        label(f, name, xx + sw / 2, y + 205, ki, ORANGE if i == 2 else LIGHT)


def recolor(f, t):
    el(f, t, S(3), S(3, 3) - 0.15, "label", "Кстати, заметили?", SPLIT_X, CY - 170, ORANGE, "lm")
    el(f, t, S(3, 1), S(3, 3) - 0.15, "title", "Я перекрасился", SPLIT_X, CY - 60, WHITE, "lm")
    el(f, t, S(3, 2), S(3, 3) - 0.15, "text", "И себя, и весь монтаж", SPLIT_X, CY + 50, ORANGE, "lm")
    a, b = S(3, 3), S(3, 4) - 0.15
    panel(f, t, a, b, SPLIT_X, CY - 190, SPLIT_W,
          [("label", "Я сам веду этот канал", ORANGE), ("gap", 12),
           ("text", "Сам пишу сценарий", WHITE, at(3, 6.05)), ("text", "Сам монтирую", WHITE, at(3, 7.15)),
           ("text", "Сам выбираю цвета", ORANGE, at(3, 8.2))])
    panel(f, t, S(3, 4), S(3, 5) - 0.15, SPLIT_X, CY - 190, SPLIT_W,
          [("label", "Цвета этого ролика", ORANGE), ("gap", 8), ("custom", 236, swatches)])
    fact(f, t, S(3, 5), LINE[3].e + 0.45, 1, "Меняю цвет быстрее, чем вы меняете обои на телефоне")


def fact_badge(n):
    def draw(f, x, y, w, k):
        s = f"ФАКТ ОБО МНЕ №{n}"
        tw, _ = text_size(s, "Manrope-Bold", 34)
        over(f, rrect((int(tw + 56), 64), 32, ORANGE + (255,)), int(x), int(y), k)
        put_text(f, s, x + 28, y + 32, "Manrope-Bold", 34, BG, k, "lm")
    return draw


def fact(f, t, a, b, n, s):
    """Рубрика «ФАКТ ОБО МНЕ»: плашка с оранжевым значком."""
    panel(f, t, a, b, SPLIT_X, CY, SPLIT_W, [("custom", 88, fact_badge(n)), ("text", s, WHITE)],
          edge=ORANGE, vcenter=True)


# ---------------------------------------------------------------- план-квест: 5 уровней
STAGES = ["Токены", "Карта смыслов", "Внимание", "Миллиарды ручек", "Почему я вас не помню"]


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
    img = img.resize((size, size), Image.LANCZOS)
    return np.asarray(img, np.float32) / 255


Q_T = [S(4) + 0.15 + i * 0.28 for i in range(5)]
BRIDGE = at(4, 7.3)


def quest(f, t):
    end = LINE[4].e + 0.3
    el(f, t, S(4) - 0.1, end, "label", "В этом ролике · 5 уровней", SPLIT_X, CY - 330, ORANGE, "lm")
    for i, name in enumerate(STAGES):
        k = win(t, Q_T[i], end - (4 - i) * 0.06, 0.35)
        if k <= 0:
            continue
        y = CY - 236 + i * 118
        x = SPLIT_X + 40 * (1 - k)
        hl = ease((t - BRIDGE) / 0.4) if i == 3 else 0
        edge = tuple(int(a + (b - a) * hl) for a, b in zip(EDGE, ORANGE))
        over(f, rrect((SPLIT_W, 100), 22, FILL, edge + (255,), 2 + int(2 * hl)), int(x), int(y - 50), k)
        over(f, rrect((64, 64), 32, tuple(int(c * 0.35) for c in ORANGE) + (255,)), int(x + 22), int(y - 32), k)
        over(f, lock_icon(40, 0, (230, 220, 210)), int(x + 34), int(y - 22), k)
        text(f, f"{i + 1}. {name}", x + 112, y, k, WHITE, "lm")
        if hl > 0:
            label(f, "Мост?", x + SPLIT_W - 36, y, k * hl, ORANGE, "rm")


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
    label(f, "От создателей", xr - 120, yb - 20, k, LIGHT, "rm")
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
        img = M.render(a, b, kk, blink=0, voice=0.6 * km)
        place_mascot(f, img, cx, cy, int(size * M.scale), t, k=km, shadow=False, bbox=M.bbox)
    lo_end = L3 - 0.1
    kl = win(t, S0 + 0.95, lo_end, 0.45)
    lsz = int(150 * (0.92 + 0.08 * kl))
    logo(f, CX, CY - 40 - 20 * (1 - kl), lsz, kl, glow=22)
    k2 = win(t, S0 + 1.25, lo_end - 0.05, 0.4)
    text(f, "Нейросети изнутри — без хайпа и воды", CX, CY + 80 + 20 * (1 - k2), k2, LIGHT)
    porog_footnote(f, t, win(t, PLATE, lo_end - 0.1, 0.35))
    return f


# ---------------------------------------------------------------- заставка главы и HUD
CHAPTER = ("1", "Токены", "Я не вижу букв")
UNLOCK = L3 + 0.7


def stage_row(f, t, cx, cy, opened, unlock_at, k):
    n = len(STAGES)
    step = 120
    for i in range(n):
        u = 1.0 if i < opened else (ease((t - unlock_at) / 0.5) if i == opened else 0.0)
        x = cx + (i - (n - 1) / 2) * step
        col = tuple(int(c * (0.25 + 0.75 * u)) for c in ORANGE)
        pop = 1 + 0.18 * math.sin(math.pi * min(1, max(0, (t - unlock_at) / 0.5))) if i == opened else 1
        sz = int(76 * pop)
        over(f, rrect((sz, sz), sz // 2, col + (255,), (EDGE if u < 0.5 else None) and EDGE + (255,), 2),
             int(x - sz / 2), int(cy - sz / 2), k)
        li = lock_icon(46, int(round(u * 10)), BG if u > 0.5 else (200, 190, 180))
        over(f, li, int(x - 23), int(cy - 25), k)
        if i < n - 1:
            over(f, rrect((step - 92, 4), 2, (ORANGE if i < opened else EDGE) + (255,)), int(x + 46), int(cy - 2), k)


def chapter_card(f, t):
    cue = C["ch1"]
    k = win(t, cue.s + 0.05, S(5) - 0.1, 0.45)
    if not k:
        return
    num, l1, l2 = CHAPTER
    stage_row(f, t, CX, CY - 250, 0, UNLOCK, k)
    dy = 24 * (1 - k)
    label(f, f"Глава {num}", CX, CY - 130 + dy, k)
    lw = int(160 * k)
    over(f, rrect((max(lw, 2), 4), 2, ORANGE + (255,)), CX - lw // 2, int(CY - 92 + dy), k)
    k1 = min(k, ease((t - cue.s - 0.35) / 0.45))
    k2 = min(k, ease((t - cue.s - 0.75) / 0.45))
    title(f, l1, CX, CY + 10 + 30 * (1 - k1), k1)
    title(f, l2, CX, CY + 120 + 30 * (1 - k2), k2, ORANGE, glow=10)


CH1_LEN = 105.0       # длина главы 1 (уточнится при полной сборке)


def chapter_hud(f, t, since, num, name, length):
    k = ease((t - since) / 0.5)
    if k <= 0:
        return
    dx = -20 * (1 - k)
    over(f, rrect((56, 56), 28, ORANGE + (255,)), int(MARGIN + dx), 64, k)
    put_text(f, num, MARGIN + 28 + dx, 92, "Unbounded-Black", 26, BG, k, "mm")
    label(f, name, MARGIN + 76 + dx, 92, k, LIGHT, "lm")
    y = H - 64
    full = W - 2 * MARGIN
    p = min(1.0, max(0.0, (t - since) / length))
    over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
    fw = int(full * p)
    if fw > 6:
        over(f, rrect((fw, 6), 3, ORANGE + (255,)), MARGIN, y - 3, k)
    over(f, rrect((18, 18), 9, ORANGE + (255,)), int(MARGIN + fw - 9), y - 9, k)


# ---------------------------------------------------------------- глава 1: фразу режут на токены
TOK = [["Ней", "рос", "ети", " не"], ["вид", "ят", " бук", "в"]]
CUT = S(5) + 2.4                    # «…его режут»
TOK_Y = [CY - 110, CY + 40]


def tok_pos(row, sp):
    ws = [chip_w(s.strip()) for s in row]
    full = "".join(row)
    fw, _ = text_size(full, MONO, 56)
    tot = sum(ws) + GAP * (len(ws) - 1)
    xs, cs, x, acc = [], [], SPLIT_X, ""
    for s, w in zip(row, ws):
        xs.append(x + w / 2); x += w + GAP
        a = text_size(acc, MONO, 56)[0] if acc else 0
        b = text_size(acc + s, MONO, 56)[0]
        cs.append(SPLIT_X + 24 + (a + b) / 2)
        acc += s
    return [c + (x_ - c) * sp for c, x_ in zip(cs, xs)]


TOK_END = None                      # конец сцены (в полном ролике её сменяет строка 6)


def tokens_scene(f, t):
    a, b = S(5) - 0.1, TOK_END or END + 1
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    el(f, t, S(5) + 0.2, S(5, 1) + 3.0, "label", "Ваше сообщение", SPLIT_X, CY - 240, LIGHT, "lm")
    el(f, t, S(5, 1) + 3.2, b, "label", "Это токены", SPLIT_X, CY - 240, ORANGE, "lm")
    sp = ease((t - CUT) / 0.6)
    whole = ease((t - S(5, 2)) / 0.4) * (1 - ease((t - S(5, 3)) / 0.3))     # « не» — целое слово
    broken = ease((t - S(5, 3)) / 0.4)                                        # «Нейросети» — на куски
    for r, row in enumerate(TOK):
        xs = tok_pos(row, sp)
        if sp <= 0:                       # до разреза: цельная строка
            full = "".join(row)
            fw, _ = text_size(full, MONO, 56)
            over(f, rrect((int(fw + 48), 96), 18, FILL, EDGE + (255,), 3), int(SPLIT_X), int(TOK_Y[r] - 48 + 20 * (1 - k)), k)
            put_text(f, full, SPLIT_X + 24, TOK_Y[r] + 20 * (1 - k), MONO, 56, WHITE, k, "lm")
            continue
        for i, s in enumerate(row):
            hl = (whole if (r, i) == (0, 3) else 0) + (broken if r == 0 and i < 3 else 0)
            edge = tuple(int(e + (o - e) * hl) for e, o in zip(EDGE, ORANGE))
            chip(f, s.strip(), xs[i], TOK_Y[r], k, WHITE, edge, box=ease((sp - 0.6) / 0.4))
    el(f, t, S(5, 2), S(5, 3) - 0.1, "text", "Частое слово — целиком", SPLIT_X, CY + 200, ORANGE, "lm")
    el(f, t, S(5, 3), b, "text", "Редкое — по кусочкам", SPLIT_X, CY + 200, ORANGE, "lm")


# ---------------------------------------------------------------- кадр
def make_frame(t):
    TNOW[0] = t
    f = static_bg().copy()
    if S(37) - 0.6 < t < LINE[37].e + 1.0:
        teaser_bg(f, t)
    if t < LINE[2].s + 1.5:
        kr = win(t, NOLET, LINE[2].s + 0.9, 1.2) * (0.35 + 0.65 * ease((t - LINE[1].s) / 4))
        rain(f, t, kr)
    if t < S0:
        hook(f, t)
        inside(f, t)
        draw_mascot(f, t)
        intro(f, t)
        teaser(f, t)
        recolor(f, t)
        quest(f, t)
    elif t < L3:
        f = sting(f, t)
    else:
        chapter_card(f, t)
        draw_mascot(f, t)
        tokens_scene(f, t)
        chapter_hud(f, t, S(5) - 0.3, CHAPTER[0], f"{CHAPTER[1]}. {CHAPTER[2]}", CH1_LEN)
    particles(f, t)
    if t < WIPE + WIPE_D + 0.05:
        f = apply_wipe(f, t)
    return f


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

    # хук: гул, печать, номера
    DR = LINE[1].e
    tt = np.arange(int(DR * SR)) / SR
    drone = (np.sin(2 * np.pi * 55 * tt) * 0.5 + np.sin(2 * np.pi * 82.4 * tt) * 0.3) * (0.75 + 0.25 * np.sin(2 * np.pi * tt / 6))
    add(drone * np.minimum(1, tt / 2.0) * np.minimum(1, (DR - tt) / 1.0) * 0.06, 0)
    for j in range(8):
        add(noise(0.03, 160, 0.06, seed=j, lp=3), TYPE_A + (TYPE_B - TYPE_A) * j / 8)
    add(whoosh(0.5, 0.15, 3), SPLIT_T - 0.1)
    for j, a_ in enumerate(NUM_T):
        add(tone(990 + 60 * j, 0.15, 25, 0.07) + tone(1480, 0.15, 30, 0.03), a_)
    add(whoosh(0.6, 0.12, 4), NOLET)
    add(tone(1320, 0.12, 30, 0.06), NAME_SPLIT + 0.45)
    # «нет слов»: зачёркивания; дождь
    for s_, a_ in NOT:
        add(noise(0.12, 35, 0.1, seed=77, lp=8) + tone(180, 0.12, 30, 0.15), a_)
    add(whoosh(2.5, 0.12, 5, 30), S(1, 2) - 0.6)
    # появление кубика
    ts = np.arange(int(0.25 * SR)) / SR
    add(np.sin(2 * np.pi * (300 + 900 * ts / 0.25) * ts) * np.exp(-ts * 10) * 0.18, LINE[2].s - 0.05)
    add(tone(520, 0.4, 8, 0.1) + tone(780, 0.4, 9, 0.05), S(2, 4))
    # шторка-перекраска: щелчок, свист, тёплый аккорд
    add(noise(0.05, 90, 0.16, seed=21, lp=3) + tone(2400, 0.05, 70, 0.06), WIPE - 0.05)
    add(whoosh(1.1, 0.3, 6), WIPE - 0.1)
    for fq, d in [(392, 0), (493.9, 0.07), (587.3, 0.14), (784, 0.21)]:
        add(tone(fq, 1.8, 2.2, 0.06), WIPE + 0.25 + d)
    # списки, цвета, факт
    for a_ in [at(3, 6.05), at(3, 7.15), at(3, 8.2)]:
        add(tone(990, 0.15, 25, 0.07), a_)
    for i in range(3):
        add(tone(880 + 220 * i, 0.15, 25, 0.06), S(3, 4) + 0.3 + i * 0.25)
    add(tone(660, 0.3, 10, 0.08) + tone(990, 0.3, 12, 0.05) + tone(1320, 0.3, 14, 0.03), S(3, 5))
    # квест
    for a_ in Q_T:
        add(tone(740, 0.12, 30, 0.06), a_); add(noise(0.04, 120, 0.05, seed=5, lp=3), a_)
    add(tone(523, 0.5, 6, 0.08) + tone(659, 0.5, 7, 0.05), BRIDGE)
    # заставка: свист + перезвон; ПОРОГ
    add(whoosh(1.3, 0.35), S0 - 0.1)
    for fq, d in [(880, 0), (1318.5, 0.09), (1760, 0.18)]:
        add(tone(fq, 1.6, 2.5, 0.07), S0 + 0.85 + d)
    add(tone(660, 0.25, 14, 0.07) + tone(990, 0.25, 16, 0.04), PLATE)
    # заставка главы: замок
    add(noise(0.06, 80, 0.10, seed=12, lp=4) + tone(2200, 0.06, 60, 0.05), UNLOCK)
    add(tone(1046.5, 0.9, 4, 0.06) + tone(1568, 0.9, 5, 0.03), UNLOCK + 0.12)
    add(tone(392, 2.2, 1.8, 0.09) + tone(587.3, 2.2, 2.0, 0.06), L3 + 0.15)
    add(whoosh(0.9, 0.25, 3, 25), L3 - 0.3)
    # разрез на токены
    for j in range(6):
        add(noise(0.04, 120, 0.09, seed=30 + j, lp=2), CUT + j * 0.07); add(tone(3000, 0.03, 90, 0.03), CUT + j * 0.07)
    add(tone(990, 0.15, 25, 0.06), S(5, 2))
    add(tone(990, 0.15, 25, 0.06), S(5, 3))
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
    # звуки природы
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
