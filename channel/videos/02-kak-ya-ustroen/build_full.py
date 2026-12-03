"""Ролик 02 «Как я устроен внутри» целиком: первая минута (build_min1) + главы 1–5 + финал + конечная заставка.

Запуск: python3 -c "import build_full as b; b.build()"   → звук render/full_mix.wav, full_voice.wav
        ../tools/render.sh                               → render/full.mp4
        python3 build_full.py stills t…                  → render/still_*.jpg

Правила те же, что в первой минуте: три стиля текста, всё в плашках, без наложений,
что появилось — уходит тем же движением, паузы только между блоками.
"""
import os
os.environ.setdefault("PALETTE", "warm")
import sys, json, math, pathlib, subprocess, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import build_min1 as m  # noqa: E402
from engine import *  # noqa
import broll  # noqa: E402

label, text, title, el, panel, chip, chip_w = m.label, m.text, m.title, m.el, m.panel, m.chip, m.chip_w
LIGHT, FILL, EDGE, ORANGE, MONO = m.LIGHT, m.FILL, m.EDGE, m.ORANGE, m.MONO
A = HERE / "assets"
T, CL, OUT = m.T, m.CL, m.OUT
RX, RW, RC = SPLIT_X, SPLIT_W, SPLIT_R
DARK = (26, 24, 22)

# ---------------------------------------------------------------- монтажный лист после первой минуты
T0 = m.LINE[5].e + 0.3
SEQ2 = [6, 0.3, 7, 0.3, 8, 0.3, 9, 0.3, 10, 0.8, ("ch2", 2.8),
        11, 0.3, 12, 0.3, 13, 0.3, 14, 0.8, ("ch3", 2.8),
        15, 0.3, 16, 0.3, 17, 0.3, 18, 0.3, 19, 0.3, 20, 0.8, ("ch4", 2.8),
        21, 0.3, 22, 0.3, 23, 0.3, 24, 0.3, 25, 0.3, 26, 0.3, 27, 0.8, ("ch5", 2.8),
        28, 0.3, 29, 0.3, 30, 0.3, 31, 0.3, 32, 0.3, 33, 0.8, ("fin", 2.8),
        34, 0.3, 35, 0.3, 36, ("endscreen", 16.0)]

LINE, CUE, PLACE2 = dict(m.LINE), {}, []
_t = T0
for it in SEQ2:
    if isinstance(it, float):
        _t += it
    elif isinstance(it, tuple):
        CUE[it[0]] = m.Cue(_t, _t + it[1]); _t += it[1]
    else:
        d = T[it]["duration"]
        LINE[it] = m.Cue(_t, _t + d); PLACE2.append((it, _t)); _t += d
TOTAL = _t


def S(ln, j=0):
    return LINE[ln].s + CL[ln][j][1]


def E(ln, j=-1):
    return LINE[ln].s + CL[ln][j][2]


def at(ln, x):
    return LINE[ln].s + x


m.TOK_END = S(6) - 0.1                 # фраза из главы 1 уходит, когда начинается словарь

# ---------------------------------------------------------------- главы (квест: 5 уровней)
# (номер, строка 1, строка 2, подпись HUD, открыто уровней)
CHAPTERS = {
    "ch2": ("2", "Карта смыслов", "Где живут слова", "Карта смыслов", 1),
    "ch3": ("3", "Внимание", "Слова смотрят друг на друга", "Внимание", 2),
    "ch4": ("4", "Миллиарды ручек", "Кто меня настроил", "Миллиарды ручек", 3),
    "ch5": ("5", "Память", "Почему я вас не помню", "Почему я вас не помню", 4),
    "fin": ("", "Итог", "одной фразой", "Итог", 5),
}
ORDER = ["ch2", "ch3", "ch4", "ch5", "fin"]
HUD = [("1", f"{m.CHAPTER[1]}. {m.CHAPTER[2]}", m.S(5) - 0.3, CUE["ch2"].s)]
for i, key in enumerate(ORDER):
    num, l1, l2, name, _ = CHAPTERS[key]
    end = CUE[ORDER[i + 1]].s if i + 1 < len(ORDER) else CUE["endscreen"].s
    HUD.append((num, name, CUE[key].e - 0.1, end))
m.CH1_LEN = HUD[0][3] - HUD[0][2]

# ---------------------------------------------------------------- фото (Викисклад) — фоном на отрезке
PHOTOS = []


def photo(name, a, b, **prm):
    d = dict(blur=0.8, bright=0.55, sat=0.55, zoom=0.08, pan=(0.03, 0.0), focus=(0.5, 0.5), tint=(1.0, 0.95, 0.9))
    d.update(prm)
    PHOTOS.append((name, a, b, d))


def bg_at(t):
    f = m.static_bg().copy()
    for name, a, b, prm in PHOTOS:
        k = win(t, a, b, 0.6)
        if k > 0 and (A / name).exists():
            fr = broll.photo(A / name, t - a, dur=b - a, **prm) * broll.vignette()
            f = f * (1 - k) + fr * k
    return f


# ---------------------------------------------------------------- кубик: позы
LEFT = (SPLIT_L, CY, 520)
MK = [(m.S(5) - 0.4, LEFT)]
EMO = []


def mk(t, pose):
    MK.append((t, pose))


def emo(t, e):
    EMO.append((t, e))


def mascot_pose(t):
    pts = [(a, p) for a, p in MK if a <= t]
    if not pts:
        return None
    i = len(pts) - 1
    p1 = pts[i][1]
    p0 = pts[i - 1][1] if i > 0 else None
    u = ease((t - pts[i][0]) / 0.7)

    def gone(p, v):
        x, y, s = p
        if x < CX - 100:
            return (x - 220 * (1 - v), y, s), v
        return (x, y + 40 * (1 - v), s * (0.85 + 0.15 * v)), v
    if p0 and p1:
        return tuple(a + (b - a) * u for a, b in zip(p0, p1)), 1.0
    if p0 and not p1:
        return gone(p0, 1 - u)
    if p1 and not p0:
        return gone(p1, u)
    return None


def draw_mascot(f, t):
    r = mascot_pose(t)
    if not r or r[1] <= 0.01:
        return
    (x, y, s), k = r
    m.mascot_frame(f, t, x, y, int(s), sorted(m.EMO + EMO), k)


# ---------------------------------------------------------------- примитивы
SCENES = []


def scene(fn):
    SCENES.append(fn)
    return fn


def layer_line(pts, col, width, k):
    """Ломаная/кривая на прозрачном слое всего кадра (для стрелок, линий внимания)."""
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(img).line(pts, fill=tuple(col) + (255,), width=int(width), joint="curve")
    return img


def arrow(f, p0, p1, k, col=None, width=6, p=1.0):
    """Стрелка p0 → p1, прорисовывается на долю p."""
    if k <= 0 or p <= 0:
        return
    col = col or ORANGE
    x0, y0 = p0
    x1, y1 = x0 + (p1[0] - x0) * p, y0 + (p1[1] - y0) * p
    xa, ya = min(x0, x1) - 40, min(y0, y1) - 40
    w, h = int(abs(x1 - x0) + 80), int(abs(y1 - y0) + 80)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line([(x0 - xa, y0 - ya), (x1 - xa, y1 - ya)], fill=col + (255,), width=width)
    ang = math.atan2(y1 - y0, x1 - x0)
    hs = 22
    tip = (x1 - xa, y1 - ya)
    d.polygon([tip, (tip[0] - hs * math.cos(ang - 0.45), tip[1] - hs * math.sin(ang - 0.45)),
               (tip[0] - hs * math.cos(ang + 0.45), tip[1] - hs * math.sin(ang + 0.45))], fill=col + (255,))
    over(f, np.asarray(img, np.float32) / 255, int(xa), int(ya), k)


@functools.lru_cache(128)
def knob_img(r, ang_q, hot):
    """Ручка пульта: круг с риской; ang_q — угол в градусах, шаг 6°."""
    ss = 3
    R = r * ss
    img = Image.new("RGBA", (2 * R + 8, 2 * R + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = R + 4
    d.ellipse([4, 4, 2 * R + 4, 2 * R + 4], fill=(46, 46, 50, 255), outline=(ORANGE if hot else EDGE) + (255,),
              width=3 * ss)
    a = math.radians(ang_q - 90)
    d.line([(c, c), (c + R * 0.78 * math.cos(a), c + R * 0.78 * math.sin(a))], fill=ORANGE + (255,), width=4 * ss)
    img = img.resize((img.width // ss, img.height // ss), Image.LANCZOS)
    return np.asarray(img, np.float32) / 255


def knob(f, cx, cy, r, ang, k, hot=False):
    im = knob_img(r, int(round(ang / 6)) * 6 % 360, hot)
    over(f, im, int(cx - im.shape[1] / 2), int(cy - im.shape[0] / 2), k)


RND = np.random.default_rng(4)
KNOB_RAND = RND.uniform(-150, 150, 40)
KNOB_GOOD = RND.uniform(-40, 40, 40)


def knob_grid(f, t, k, x0, y0, cols, rows, settle=0.0, jitter=0.0, hot=()):
    """Сетка ручек: от случайных положений (settle=0) к осмысленным (settle=1)."""
    gap = 120
    for i in range(cols * rows):
        r_, c_ = divmod(i, cols)
        ki = k
        ang = KNOB_RAND[i % 40] + (KNOB_GOOD[i % 40] - KNOB_RAND[i % 40]) * settle
        ang += jitter * math.sin(t * 7 + i)
        knob(f, x0 + c_ * gap, y0 + r_ * gap, 40, ang, ki, i in hot)


def chat_box(t, w, h, head, msgs, fs=38):
    """Окно чата в тёплой гамме. msgs: dict(who=user|ai, s, a, b, col, out=(время ухода))."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 26, fill=(28, 28, 31, 245), outline=EDGE + (255,), width=2)
    d.rounded_rectangle([0, 0, w - 1, 70], 26, fill=(40, 40, 44, 255))
    d.rectangle([0, 40, w - 1, 70], fill=(40, 40, 44, 255))
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse([28 + i * 30, 27, 44 + i * 30, 43], fill=c)
    d.text((140, 35), head, font=font("Manrope-Bold", 34), fill=WHITE, anchor="lm")
    body = Image.new("RGBA", (w, 2400), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    fnt = font(MONO, fs)
    lh = int(fs * 1.42)
    y = 26
    for msg in msgs:
        if t < msg["a"]:
            continue
        s = msg["s"]
        n = int(len(s) * min(1, (t - msg["a"]) / max(msg["b"] - msg["a"], 0.01)))
        fade = 1.0
        if "out" in msg and t > msg["out"]:
            fade = max(0.0, 1 - (t - msg["out"]) / 0.6)
            if fade <= 0:
                continue
        al = int(255 * fade)
        col = msg.get("col", (232, 226, 218))
        if msg["who"] == "user":
            lines = m._wrap(s, MONO, fs, w * 0.70)
            bw = max(fnt.getlength(l_) for l_ in lines) + 48
            bh = len(lines) * lh + 28
            x = w - 36 - bw
            bd.rounded_rectangle([x, y, x + bw, y + bh], 20, fill=(92, 56, 32, al))
            left = n
            for i, ln in enumerate(lines):
                bd.text((x + 24, y + 14 + i * lh), ln[:max(0, left)], font=fnt, fill=WHITE + (al,))
                left -= len(ln) + 1
            y += bh + 24
        else:
            bd.ellipse([28, y + 2, 76, y + 50], fill=ORANGE + (al,))
            bd.text((52, y + 26), "ИИ", font=font("Manrope-Bold", 22), fill=DARK + (al,), anchor="mm")
            lines = m._wrap(s, MONO, fs, w - 140)
            y += 2
            left = n
            for ln in lines:
                bd.text((96, y + 6), ln[:max(0, left)], font=fnt, fill=col + (al,))
                left -= len(ln) + 1
                y += lh
            y += 24
    scroll = max(0, y - (h - 72) + 16)
    view = np.asarray(body.crop((0, int(scroll), w, int(scroll) + h - 72))).copy()
    fade = np.clip(np.arange(view.shape[0]) / 50.0, 0, 1)
    view[..., 3] = (view[..., 3] * fade[:, None]).astype(np.uint8)
    img.alpha_composite(Image.fromarray(view), (0, 72))
    return np.asarray(img, np.float32) / 255


def chat(f, t, a, b, x, y, w, h, head, msgs, fs=38):
    k = win(t, a, b, 0.4)
    if k <= 0:
        return 0
    over(f, chat_box(t, w, h, head, msgs, fs), int(x), int(y + 50 * (1 - k)), k)
    return k


def num_chip(f, s, x, y, k, col=None):
    col = col or ORANGE
    chip(f, s, x, y, k, col, col, size=44)


# ======================================================================== ГЛАВА 1 (продолжение)
emo(S(6), "neutral"); emo(S(6, 3), "sly"); emo(S(6, 5), "happy")
DICT = [("ней", "4 412"), ("рос", "9 120"), ("ети", "731"), ("кот", "18 304"), ("при", "9 012"), ("вет", "4 471"),
        ("дела", "15 781"), ("мост", "27 115"), ("ключ", "40 236"), ("кофе", "33 090")]


@scene
def l6(f, t):
    a, b = S(6) - 0.1, E(6) + 0.3
    el(f, t, a, S(6, 1) - 0.1, "label", "Мой словарь", RX, CY - 160, ORANGE, "lm")
    el(f, t, a + 0.3, S(6, 1) - 0.1, "title", "≈ 100 000", RX, CY - 50, WHITE, "lm")
    el(f, t, a + 0.8, S(6, 1) - 0.1, "text", "кусочков у многих моделей", RX, CY + 60, LIGHT, "lm")
    # словарь прокручивается: кусочек → номер
    k = win(t, S(6, 1), S(6, 3) - 0.1, 0.35)
    if k > 0:
        over(f, rrect((RW, 560), 24, FILL, EDGE + (255,), 2), int(RX + 40 * (1 - k)), CY - 300, k)
        label(f, "Кусочек → номер", RX + 36 + 40 * (1 - k), CY - 250, k, ORANGE, "lm")
        sc = (t - S(6, 1)) * 34
        for i in range(-1, 6):
            j = int(sc // 76) + i
            y = CY - 150 + i * 76 - (sc % 76)
            if y < CY - 190 or y > CY + 220:
                continue
            ky = k * min(1, (y - (CY - 190)) / 40, (CY + 220 - y) / 40)
            s, n = DICT[j % len(DICT)]
            put_text(f, s, RX + 36 + 40 * (1 - k), y, MONO, 44, WHITE, ky, "lm")
            put_text(f, n, RX + RW - 36 + 40 * (1 - k), y, MONO, 44, ORANGE, ky, "rm")
    panel(f, t, S(6, 3), b, RX, CY - 190, RW,
          [("label", "Тоже токены", ORANGE), ("gap", 8),
           ("pair", "Пробел", "220", ORANGE, S(6, 3) + 0.5), ("pair", "Запятая", "11", ORANGE, S(6, 3) + 1.3),
           ("pair", "Смайлик", "9468", ORANGE, S(6, 4) + 0.6), ("pair", "…иногда ещё", "+ 237", ORANGE, S(6, 5))])


emo(S(7), "think"); emo(S(7, 1), "guilty"); emo(S(7, 3), "sly")
WORD = ["сосред", "оточ", "енн", "ость"]
WNUM = ["48 213", "9 921", "3 310", "1 407"]


@scene
def l7(f, t):
    a, b = S(7) - 0.1, E(7) + 0.3
    el(f, t, a, b, "label", "Первая странность", RX, CY - 250, ORANGE, "lm")
    k = win(t, S(7, 1), b, 0.35)
    if k > 0:
        x = RX
        hide = ease((t - S(7, 3)) / 0.3)                 # сначала уходят буквы…
        show = ease((t - S(7, 3) - 0.35) / 0.35)         # …потом на их месте встают номера
        for s, n in zip(WORD, WNUM):
            w = max(chip_w(s), chip_w(n, 44))
            cx = x + w / 2
            if hide < 1:
                chip(f, s, cx, CY - 120 + 16 * hide, k * (1 - hide))
            if show > 0:
                num_chip(f, n, cx, CY - 120 - 16 * (1 - show), k * show)
            x += w + 20
    el(f, t, S(7, 1) + 0.8, S(7, 3) - 0.1, "text", "Сколько тут букв «о»?", RX, CY + 30, WHITE, "lm")
    el(f, t, S(7, 2), S(7, 3) - 0.1, "text", "Слово целиком я не вижу", RX, CY + 110, ORANGE, "lm")
    el(f, t, S(7, 3) + 0.4, b, "text", "Я вижу четыре номера.", RX, CY + 30, WHITE, "lm")
    el(f, t, S(7, 3) + 1.2, b, "text", "Буквы спрятаны внутри", RX, CY + 110, ORANGE, "lm")


emo(S(8), "think"); emo(S(8, 3), "guilty"); emo(S(8, 4), "sly")


def blocks(f, x, y, n, k, col, at0):
    for i in range(n):
        ki = min(k, ease((TNOW[0] - (at0 + i * 0.1)) / 0.25))
        over(f, rrect((72, 56), 12, col + (255,)), int(x + i * 84), int(y - 28 + 10 * (1 - ki)), ki)


TNOW = [0.0]


@scene
def l8(f, t):
    a, b = S(8) - 0.1, E(8) + 0.3
    el(f, t, a, S(8, 3) - 0.1, "label", "Вторая странность", RX, CY - 250, ORANGE, "lm")
    k = win(t, S(8, 2), S(8, 3) - 0.1, 0.35)
    if k > 0:
        text(f, "Одна и та же фраза", RX, CY - 160, k, WHITE, "lm")
        label(f, "По-английски · 5", RX, CY - 70, k, LIGHT, "lm")
        blocks(f, RX, CY - 10, 5, k, (110, 108, 112), S(8, 2) + 0.4)
        label(f, "По-русски · 9", RX, CY + 80, k, ORANGE, "lm")
        blocks(f, RX, CY + 140, 9, k, ORANGE, S(8, 2) + 1.4)
        label(f, "Кусочков, примерно", RX, CY + 230, k, MUTED, "lm")
    el(f, t, S(8, 1), S(8, 2) - 0.1, "text", "Словари собирали", RX, CY - 60, WHITE, "lm")
    el(f, t, S(8, 1) + 0.4, S(8, 2) - 0.1, "text", "на английских текстах", RX, CY + 10, ORANGE, "lm")
    el(f, t, S(8, 3), b, "label", "Лимиты считают в токенах", RX, CY - 120, ORANGE, "lm")
    el(f, t, S(8, 4), b, "title", "По-русски", RX, CY - 10, WHITE, "lm")
    el(f, t, S(8, 4) + 0.3, b, "title", "чуть дороже", RX, CY + 94, ORANGE, "lm", glow=10)


emo(S(9), "happy"); emo(S(9, 2), "sly")


@scene
def l9(f, t):
    m.fact(f, t, S(9) - 0.1, E(9) + 0.3, 2, "Этот сценарий я тоже писал токенами. Даже слово «номер» было номером")


emo(S(10), "neutral"); emo(S(10, 1), "think"); emo(S(10, 2), "determined")


@scene
def l10(f, t):
    a, b = S(10) - 0.1, E(10) + 0.3
    k = win(t, S(10, 1), b, 0.35)
    if k > 0:
        num_chip(f, "9012", RC, CY - 180 + 20 * (1 - k), k)
        for i, s in enumerate(["привет", "пылесос"]):
            kk = min(k, ease((t - S(10, 1) - 2.0 - i * 0.8) / 0.3))
            x = RC + (-220 if i == 0 else 220)
            chip(f, s, x, CY + 20, kk, WHITE, size=48, font_name="Manrope-Bold")
            arrow(f, (RC + (-40 if i == 0 else 40), CY - 130), (x, CY - 30), kk, EDGE, 5)
        el(f, t, S(10, 1) + 4.2, b, "text", "Номер ни на что не похож", RC, CY + 150, LIGHT)
    el(f, t, a, S(10, 1) - 0.1, "text", "Номера у меня есть", RC, CY, WHITE)
    el(f, t, S(10, 2), b, "title", "Нужен смысл", RC, CY + 260, ORANGE, glow=10)


# ======================================================================== ГЛАВА 2. Карта смыслов
MAP = (RX, 170, RW, 700)          # x, y, w, h — поле карты в правой колонке


def mp(u, v):
    x, y, w, h = MAP
    return x + u * w, y + v * h


def map_field(f, t, a, b):
    k = win(t, a, b, 0.45)
    if k <= 0:
        return 0
    x, y, w, h = MAP
    over(f, rrect((w, h), 24, (26, 26, 29, 225), EDGE + (255,), 2), x, int(y + 20 * (1 - k)), k)
    for i in range(1, 6):                                      # тонкая сетка
        over(f, rrect((w - 4, 2), 1, (255, 255, 255, 14)), x + 2, int(y + h * i / 6), k)
        over(f, rrect((2, h - 4), 1, (255, 255, 255, 14)), int(x + w * i / 6), y + 2, k)
    return k


def dot(f, t, u, v, word, at_, k, col=None, side="r", hl=0.0):
    kk = min(k, ease((t - at_) / 0.3))
    if kk <= 0:
        return
    col = col or WHITE
    x, y = mp(u, v)
    r = int(12 + 6 * hl)
    over(f, rrect((2 * r, 2 * r), r, ORANGE + (255,)), int(x - r), int(y - r), kk)
    if hl > 0:
        g = radial(40, ORANGE, 2.0)
        screen(f, g, int(x - 40), int(y - 40), kk * hl * 0.8)
    if word:
        if side == "r":
            text(f, word, x + 28, y, kk, col, "lm")
        else:
            text(f, word, x - 28, y, kk, col, "rm")


emo(S(11), "neutral"); emo(S(11, 2), "surprised"); emo(S(11, 3), "think"); emo(S(11, 4), "happy")


@scene
def l11(f, t):
    a, b = S(11) - 0.1, E(11) + 0.3
    k1 = win(t, a, S(11, 3) - 0.1, 0.35)
    if k1 > 0:
        chip(f, "кот", RX + 80, CY - 200 + 20 * (1 - k1), k1)
        n = int(min(1, max(0, (t - S(11) - 0.8) / 2.2)) * 5)
        vals = ["0.12", "−0.83", "0.44", "0.07", "…"]
        put_text(f, "[" + ", ".join(vals[:n]) + ("]" if n == 5 else ""), RX, CY - 90, MONO, 44, ORANGE, k1, "lm")
        el(f, t, S(11, 1), S(11, 3) - 0.1, "label", "Координаты на карте смыслов", RX, CY - 10, LIGHT, "lm")
        el(f, t, S(11, 2), S(11, 3) - 0.1, "title", "12 288", RX, CY + 100, WHITE, "lm")
        el(f, t, S(11, 2) + 0.6, S(11, 3) - 0.1, "text", "координат у Джи-Пи-Ти-3", RX, CY + 200, ORANGE, "lm")
    k = map_field(f, t, S(11, 3), E(13) + 0.3)
    if k > 0 and t < S(12) + 0.3:
        kk = min(k, 1 - ease((t - (S(12) - 0.2)) / 0.4))
        dot(f, t, 0.20, 0.30, "кот", S(11, 4), kk)
        dot(f, t, 0.28, 0.42, "кошка", S(11, 4) + 1.0, kk)
        dot(f, t, 0.18, 0.58, "собака", S(11, 4) + 2.2, kk)
        dot(f, t, 0.88, 0.86, "налоговая", S(11, 4) + 3.4, kk, side="l")


emo(S(12), "surprised"); emo(S(12, 2), "think"); emo(S(12, 4), "sly"); emo(S(12, 6), "happy")


@scene
def l12(f, t):
    a, b = S(12), E(12) + 0.3
    el(f, t, S(12) + 0.4, S(12, 2) - 0.2, "label", "На карте есть направления", RX + 36, 230, ORANGE, "lm")
    el(f, t, S(12, 1), S(12, 2) - 0.2, "text", "Гугл, 2013: Миколов", RX + 36, CY - 40, WHITE, "lm")
    el(f, t, S(12, 1) + 0.5, S(12, 2) - 0.2, "text", "и коллеги", RX + 36, CY + 30, LIGHT, "lm")
    # король − мужчина + женщина ≈ королева
    k = win(t, S(12, 2), S(12, 3) - 0.1, 0.35)
    if k > 0:
        dot(f, t, 0.15, 0.75, "мужчина", S(12, 2), k)
        dot(f, t, 0.30, 0.25, "король", S(12, 2) + 0.4, k)
        arrow(f, mp(0.15, 0.73), mp(0.29, 0.29), k, LIGHT, 5, ease((t - S(12, 2) - 1.2) / 0.6))
        dot(f, t, 0.50, 0.80, "женщина", S(12, 2) + 3.0, k)
        arrow(f, mp(0.50, 0.78), mp(0.64, 0.34), k, ORANGE, 6, ease((t - S(12, 2) - 4.2) / 0.6))
        dot(f, t, 0.65, 0.30, "королева", S(12, 2) + 4.9, k, hl=ease((t - S(12, 2) - 4.9) / 0.4))
    k = win(t, S(12, 3), S(12, 4) - 0.1, 0.35)
    if k > 0:
        dot(f, t, 0.15, 0.75, "Франция", S(12, 3), k)
        dot(f, t, 0.30, 0.25, "Париж", S(12, 3), k)
        arrow(f, mp(0.15, 0.73), mp(0.29, 0.29), k, LIGHT, 5, ease((t - S(12, 3) - 0.6) / 0.5))
        dot(f, t, 0.50, 0.80, "Италия", S(12, 3) + 1.6, k)
        arrow(f, mp(0.50, 0.78), mp(0.64, 0.34), k, ORANGE, 6, ease((t - S(12, 3) - 2.0) / 0.5))
        dot(f, t, 0.65, 0.30, "Рим", S(12, 3) + 2.7, k, hl=ease((t - S(12, 3) - 2.7) / 0.4))
    el(f, t, S(12, 4), S(12, 6) - 0.1, "text", "Это правило никто не писал", RX + 36, CY - 40, WHITE, "lm")
    el(f, t, S(12, 5), S(12, 6) - 0.1, "text", "Оно проступило из текстов", RX + 36, CY + 40, ORANGE, "lm")
    el(f, t, S(12, 6), b, "label", "Работает не всегда, но идея верная", RX + 36, CY - 80, LIGHT, "lm")
    el(f, t, S(12, 6) + 2.5, b, "title", "Смысл —", RX + 36, CY + 10, WHITE, "lm")
    el(f, t, S(12, 6) + 3.0, b, "text", "это место на карте", RX + 36, CY + 100, ORANGE, "lm")


emo(S(13), "sly"); emo(S(13, 3), "happy")


@scene
def l13(f, t):
    a, b = S(13), E(13) + 0.3
    k = win(t, S(13, 1), b, 0.35)
    if k > 0:
        pull = ease((t - S(13, 2) - 0.5) / 1.2)
        dot(f, t, 0.44 + 0.08 * pull, 0.45, "понедельник", S(13, 2) + 0.3, k, side="l")
        dot(f, t, 0.70 - 0.10 * pull, 0.45, "кофе", S(13, 2) + 0.9, k, hl=pull)
        el(f, t, S(13, 1), S(13, 2) - 0.1, "text", "Кто часто рядом в текстах —", RX + 36, 260, WHITE, "lm")
        el(f, t, S(13, 1) + 0.6, S(13, 2) - 0.1, "text", "тот рядом и на карте", RX + 36, 330, ORANGE, "lm")
        el(f, t, S(13, 3), b, "text", "Это вы так пишете", RX + 36, 780, ORANGE, "lm")
    el(f, t, S(13) + 0.1, S(13, 1) - 0.1, "text", "Карта честная до неприличия", RX + 36, CY, WHITE, "lm")


emo(S(14), "think"); emo(S(14, 3), "guilty"); emo(S(14, 5), "determined")


@scene
def l14(f, t):
    a, b = S(14) - 0.1, E(14) + 0.3
    el(f, t, a, S(14, 1) - 0.1, "text", "Только вот проблема", RC, CY, WHITE)
    k = win(t, S(14, 1), S(14, 4) - 0.1, 0.35)
    if k > 0:
        cx, cy = RC, CY + 40
        jit = 14 * math.sin(t * 9) * ease((t - S(14, 3)) / 0.4)
        targets = [("дверь", cx - 300, cy - 220), ("скрипичный", cx + 260, cy - 200), ("родник", cx, cy + 250)]
        for i, (s, x, y) in enumerate(targets):
            kk = min(k, ease((t - S(14, 2) - i * 0.6) / 0.3))
            arrow(f, (cx + jit, cy), (x, y + (40 if y < cy else -40)), kk, EDGE, 5)
            chip(f, s, x, y, kk, WHITE, size=48, font_name="Manrope-Bold")
        chip(f, "ключ", cx + jit, cy, k, ORANGE, ORANGE, size=48, font_name="Manrope-Bold")
        el(f, t, S(14, 3), S(14, 4) - 0.1, "label", "Где стоять одной точке?", RC, 190, ORANGE)
    el(f, t, S(14, 4) + 0.3, b, "label", "Карта сама не решит", RC, CY - 60, LIGHT)
    el(f, t, S(14, 5), b, "title", "Нужен контекст", RC, CY + 40, ORANGE, glow=10)


# ======================================================================== ГЛАВА 3. Внимание
ROW1 = ["Кот", "не", "залез", "в", "коробку,"]
ROW2A = ["потому", "что", "она", "была", "слишком", "маленькой."]
ROW2B = ["потому", "что", "он", "был", "слишком", "толстым."]
WA = {"Кот": .25, "не": .05, "залез": .12, "в": .05, "коробку,": 1.0, "потому": .05, "что": .05, "была": .2,
      "слишком": .35, "маленькой.": .9}
WB = {"Кот": 1.0, "не": .05, "залез": .3, "в": .05, "коробку,": .15, "потому": .05, "что": .05, "был": .2,
      "слишком": .35, "толстым.": .85}
Y1, Y2 = CY - 150, CY + 110


def row_layout(words, y):
    ws = [text_size(s, "Manrope-Bold", 48)[0] + 44 for s in words]
    tot = sum(ws) + 18 * (len(ws) - 1)
    x, out = CX - tot / 2, []
    for s, w in zip(words, ws):
        out.append((s, x + w / 2, y, w)); x += w + 18
    return out


def word_chip(f, s, x, y, w, k, hl=0.0, dy=0):
    edge = tuple(int(e + (o - e) * hl) for e, o in zip(EDGE, ORANGE))
    over(f, rrect((int(w), 80), 18, FILL, edge + (255,), 3), int(x - w / 2), int(y - 40 + dy), k)
    text(f, s, x, y + dy, k, WHITE)


def attention(f, src, words, weights, k, p):
    """Линии внимания от слова src ко всем словам; толщина — вес."""
    if k <= 0 or p <= 0:
        return
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    sx, sy = src
    for s, x, y, w in words:
        wt = weights.get(s, 0)
        if wt <= 0 or (x == sx and y == sy):
            continue
        if y < sy:                      # к верхней строке — через промежуток между строками
            p0, p1, c = (sx, sy - 42), (x, y + 42), ((sx + x) / 2, (sy + y) / 2)
        else:                           # к своей строке — дугой снизу
            p0, p1, c = (sx, sy + 42), (x, y + 42), ((sx + x) / 2, sy + 42 + 60 + abs(x - sx) * 0.12)
        pts = []
        for i in range(31):
            u = i / 30 * p
            pts.append(((1 - u) ** 2 * p0[0] + 2 * (1 - u) * u * c[0] + u * u * p1[0],
                        (1 - u) ** 2 * p0[1] + 2 * (1 - u) * u * c[1] + u * u * p1[1]))
        a_ = int(70 + 185 * wt)
        d.line(pts, fill=ORANGE + (a_,), width=max(2, int(2 + 12 * wt)), joint="curve")
    over(f, np.asarray(img, np.float32) / 255, 0, 0, k)


SW = S(17) + 0.1        # момент замены конца фразы


def sentence(f, t, k):
    r1 = row_layout(ROW1, Y1)
    out = ease((t - SW) / 0.3)
    inn = ease((t - SW - 0.35) / 0.35)
    ra, rb = row_layout(ROW2A, Y2), row_layout(ROW2B, Y2)
    she_hl = ease((t - S(15, 1)) / 0.3)
    box_hl = ease((t - S(15, 2)) / 0.3) * (1 - out)
    cat_hl = ease((t - S(17, 1)) / 0.3)
    for s, x, y, w in r1:
        hl = box_hl if s == "коробку," else (cat_hl if s == "Кот" else 0)
        word_chip(f, s, x, y, w, k, hl)
    for (s, x, y, w), (s2, x2, y2, w2) in zip(ra, rb):
        if s == s2:
            xx = x + (x2 - x) * inn if t > SW else x
            word_chip(f, s, xx, y, w, k)
            continue
        if out < 1:
            word_chip(f, s, x, y, w, k * (1 - out), she_hl if s == "она" else 0, dy=30 * out)
        if inn > 0:
            word_chip(f, s2, x2, y2, w2, k * inn, inn if s2 == "он" else 0, dy=-30 * (1 - inn))
    return r1, ra, rb


mk(S(15) - 0.4, None)
mk(S(18) - 0.4, LEFT)
emo(S(18), "neutral"); emo(S(18, 1), "surprised"); emo(S(18, 3), "sly"); emo(S(18, 4), "happy")


@scene
def l15_17(f, t):
    a, b = S(15) - 0.1, E(17) + 0.3
    k = win(t, a, b, 0.4)
    if k <= 0:
        return
    r1, ra, rb = row_layout(ROW1, Y1), row_layout(ROW2A, Y2), row_layout(ROW2B, Y2)
    # линии внимания (под фишками слов): от «она» (строка 16), потом от «он» (строка 17)
    she = [w for w in ra if w[0] == "она"][0]
    he = [w for w in rb if w[0] == "он"][0]
    ka = min(k, win(t, S(16), SW, 0.3))
    strong = ease((t - S(16, 3)) / 0.6)
    wa = {s: (v if s in ("коробку,", "маленькой.") else v * (1 - 0.6 * strong) + 0.15 * (1 - strong))
          for s, v in WA.items()}
    attention(f, (she[1], she[2]), r1 + ra, wa, ka, ease((t - S(16)) / 1.2))
    kb = min(k, win(t, S(17, 1), b, 0.3))
    attention(f, (he[1], he[2] + 0), r1 + rb, WB, kb, ease((t - S(17, 1)) / 1.0))
    sentence(f, t, k)
    # подписи сверху и снизу — по одной за раз
    el(f, t, S(15, 1), S(15, 2) - 0.1, "label", "Кто такая «она»?", CX, 200, ORANGE)
    el(f, t, S(15, 2), S(16) - 0.1, "label", "Вы ответили мгновенно: коробка", CX, 200, LIGHT)
    el(f, t, S(16), S(16, 3) - 0.1, "label", "Каждое слово смотрит на все остальные", CX, 200, ORANGE)
    el(f, t, S(16, 3), S(17) - 0.1, "label", "«Она» забирает смысл у «коробки»", CX, 200, ORANGE)
    el(f, t, S(16, 4), S(17) - 0.1, "text", "«она» = коробка", CX, H - 190, ORANGE)
    el(f, t, S(17), S(17, 2) - 0.1, "label", "Поменяем одно слово", CX, 200, ORANGE)
    el(f, t, S(17, 1) + 1.2, S(17, 2) - 0.1, "text", "«он» = кот", CX, H - 190, ORANGE)
    el(f, t, S(17, 2), b, "label", "Так же и «ключ»: дверь или скрипичный", CX, 200, LIGHT)


@scene
def l18(f, t):
    a, b = S(18) - 0.1, E(18) + 0.3
    el(f, t, a, S(18, 1) - 0.1, "title", "Внимание", RX, CY, ORANGE, "lm", glow=10)
    panel(f, t, S(18, 1), S(18, 2) - 0.1, RX, CY - 190, RW,
          [("label", "Научная статья · Гугл · 2017", (110, 100, 92)), ("gap", 10),
           ("text", "«Внимание — это всё,", DARK), ("text", "что вам нужно»", DARK)],
          fill=(238, 233, 226, 250), edge=(238, 233, 226))
    el(f, t, S(18, 2), S(18, 3) - 0.1, "label", "Архитектура", RX, CY - 70, LIGHT, "lm")
    el(f, t, S(18, 2) + 0.2, S(18, 3) - 0.1, "title", "Трансформер", RX, CY + 20, WHITE, "lm")
    k = win(t, S(18, 3), S(18, 4) - 0.1, 0.35)
    if k > 0:
        text(f, "Чат Джи-Пи-", RX, CY - 90 + 20 * (1 - k), k, WHITE, "lm")
        wq, _ = text_size("Чат Джи-Пи-", "Manrope-Bold", 48)
        hl = ease((t - S(18, 3) - 1.0) / 0.4)
        text(f, "Ти", RX + wq, CY - 90 + 20 * (1 - k), k, ORANGE if hl > 0.5 else WHITE, "lm")
        el(f, t, S(18, 3) + 1.4, S(18, 4) - 0.1, "text", "«Ти» — это «трансформер»", RX, CY + 10, ORANGE, "lm")
    el(f, t, S(18, 4), b, "text", "На этом стоят почти все", RX, CY - 40, WHITE, "lm")
    el(f, t, S(18, 4) + 0.4, b, "text", "чат-боты, которыми вы пользуетесь", RX, CY + 30, ORANGE, "lm")


emo(S(19), "think"); emo(S(19, 3), "surprised"); emo(S(19, 4), "determined")


@scene
def l19(f, t):
    a, b = S(19) - 0.1, E(19) + 0.3
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    el(f, t, a, b, "label", "Слои — один над другим", RX, 200, ORANGE, "lm")
    n = 8
    for i in range(n):
        ki = min(k, ease((t - S(19, 1) - i * 0.22) / 0.3))
        if ki <= 0:
            continue
        y = CY + 250 - i * 58
        x = RX + 20
        over(f, rrect((360, 44), 12, (40 + i * 3, 40 + i * 2, 44, 245), (ORANGE if i == n - 1 else EDGE) + (255,), 2),
             int(x + 30 * (1 - ki)), int(y - 22), ki)
    el(f, t, S(19, 2), b, "text", "Слова снова", RX + 410, CY - 40, WHITE, "lm")
    el(f, t, S(19, 2) + 0.3, b, "text", "смотрят друг", RX + 410, CY + 20, LIGHT, "lm")
    el(f, t, S(19, 2) + 0.5, b, "text", "на друга", RX + 410, CY + 80, LIGHT, "lm")
    if t > S(19, 3):
        kc = win(t, S(19, 3), b, 0.35)
        cnt = int(96 * min(1, (t - S(19, 3)) / 1.4))
        title(f, str(cnt), RX + 410, CY + 190, kc, ORANGE, "lm", glow=10)
        label(f, "слоёв у Джи-Пи-Ти-3", RX + 410, CY + 270, kc, LIGHT, "lm")
    kt = win(t, S(19, 4), b, 0.35)
    if kt:
        wp, _ = text_size("СЛЕДУЮЩЕЕ СЛОВО?", "Manrope-Bold", 34)
        over(f, rrect((int(wp + 56), 64), 32, ORANGE + (255,)), int(RX + 200 - wp / 2 - 28), int(CY - 252 + 20 * (1 - kt)), kt)
        put_text(f, "СЛЕДУЮЩЕЕ СЛОВО?", RX + 200, CY - 220 + 20 * (1 - kt), "Manrope-Bold", 34, DARK, kt, "mm")


emo(S(20), "think"); emo(S(20, 2), "determined")


@scene
def l20(f, t):
    a, b = S(20) - 0.1, E(20) + 0.3
    el(f, t, a, b, "label", "Последняя загадка", RX, CY - 200, ORANGE, "lm")
    el(f, t, S(20, 1), b, "text", "Кто решает, куда смотреть", RX, CY - 110, WHITE, "lm")
    el(f, t, S(20, 1) + 0.6, b, "text", "и где стоять точкам?", RX, CY - 40, WHITE, "lm")
    el(f, t, S(20, 2), b, "title", "Числа", RX, CY + 90, ORANGE, "lm", glow=10)


# ======================================================================== ГЛАВА 4. Миллиарды ручек
mk(S(21, 1) - 0.3, None)
photo("mixer.jpg", S(21, 1) - 0.4, E(21) + 0.4, bright=0.5, sat=0.35, focus=(0.5, 0.55), pan=(0.04, 0.0))
mk(S(22) - 0.4, LEFT)
emo(S(21), "neutral")


@scene
def l21(f, t):
    a, b = S(21) - 0.1, E(21) + 0.3
    el(f, t, a, S(21, 1) - 0.2, "text", "Внутри меня — числа:", RX, CY - 40, WHITE, "lm")
    el(f, t, a + 0.8, S(21, 1) - 0.2, "text", "параметры, или веса", RX, CY + 30, ORANGE, "lm")
    k = win(t, S(21, 1), b, 0.35)
    if k > 0:
        w_, _ = text_size("МИКШЕРНЫЙ ПУЛЬТ", "Manrope-Bold", 34)
        over(f, rrect((int(w_ + 64), 68), 34, (20, 20, 22, 220), ORANGE + (255,), 2), int(CX - w_ / 2 - 32),
             int(CY - 254 + 24 * (1 - k)), k)
        label(f, "Микшерный пульт", CX, CY - 220 + 24 * (1 - k), k)
    kn = win(t, S(21, 2), b, 0.35)
    if kn > 0:
        p = min(1, (t - S(21, 2) - 0.3) / 2.5)
        n = int(175_000_000_000 * ease(p))
        title(f, f"{n:,}".replace(",", " "), CX, CY - 40 + 24 * (1 - kn), kn, WHITE, glow=8)
        label(f, "ручек у Джи-Пи-Ти-3 (2020)", CX, CY + 50 + 24 * (1 - kn), kn, ORANGE)
    panel(f, t, S(21, 3), b, CX - 450, CY + 140, 900,
          [("text", "Считать по одной в секунду —", WHITE), ("text", "больше 5 000 лет", ORANGE)], align="c", dx=0, dy=30)


emo(S(22), "guilty"); emo(S(22, 1), "neutral"); emo(S(22, 2), "think"); emo(S(22, 3), "guilty")
emo(S(22, 5), "determined"); emo(S(22, 6), "surprised")


def settle_at(t):
    """Насколько ручки уже «осмысленные»: обучение (22) → настроилось (23)."""
    return 0.25 * ease((t - S(22, 3)) / 6) + 0.75 * ease((t - S(23, 2)) / 1.4)


@scene
def l22_23(f, t):
    a, b = S(22) - 0.1, E(23) + 0.3
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    # пульт: 6 × 2 ручки сверху справа
    jit = 18 * win(t, S(22, 3), S(22, 6), 0.3)
    knob_grid(f, t, k, RX + 70, 250, 7, 2, settle=settle_at(t), jitter=jit)
    # что говорит модель
    y = CY + 120
    el(f, t, S(22), S(22, 1) - 0.1, "label", "Ручки как попало", RX, y - 70, LIGHT, "lm")
    kc = win(t, S(22), S(22, 1) - 0.1, 0.3)
    if kc:
        put_text(f, "кот кот налоговая родник", RX, y + 10, MONO, 44, WHITE, kc, "lm")
    el(f, t, S(22, 1), S(22, 3) - 0.1, "label", "Обучение: угадай следующее слово", RX, y - 70, ORANGE, "lm")
    kq = win(t, S(22, 2), S(22, 3) - 0.1, 0.3)
    if kq:
        put_text(f, "Кот не залез в …", RX, y + 10, MONO, 44, WHITE, kq, "lm")
        kw = min(kq, ease((t - S(22, 2) - 2.6) / 0.3))
        if kw > 0:
            put_text(f, "пылесос", RX + 520, y + 10, MONO, 44, RED, kw, "lm")
    el(f, t, S(22, 3), S(22, 5) - 0.1, "text", "Ошибся → чуть повернуть", RX, y - 20, WHITE, "lm")
    el(f, t, S(22, 3) + 0.6, S(22, 5) - 0.1, "text", "каждую ручку", RX, y + 50, ORANGE, "lm")
    el(f, t, S(22, 5), S(22, 6) - 0.1, "label", "Градиентный спуск", RX, y - 70, ORANGE, "lm")
    el(f, t, S(22, 5) + 1.5, S(22, 6) - 0.1, "text", "Ошибся — подкрутился", RX, y + 10, WHITE, "lm")
    el(f, t, S(22, 6), E(22) + 0.2, "label", "Джи-Пи-Ти-3 прочитала", RX, y - 70, LIGHT, "lm")
    el(f, t, S(22, 6) + 2.5, E(22) + 0.2, "title", "≈ 300 млрд", RX, y + 20, ORANGE, "lm", glow=8)
    el(f, t, S(22, 6) + 3.2, E(22) + 0.2, "label", "токенов", RX, y + 100, LIGHT, "lm")
    el(f, t, S(23), S(23, 2) - 0.1, "text", "Ни одну ручку никто", RX, y - 20, WHITE, "lm")
    el(f, t, S(23) + 0.5, S(23, 2) - 0.1, "text", "не крутил руками", RX, y + 50, ORANGE, "lm")
    el(f, t, S(23, 2), b, "label", "Кот не залез в коробку", RX, y - 70, LIGHT, "lm")
    el(f, t, S(23, 2) + 0.3, b, "title", "Настроилось", RX, y + 20, WHITE, "lm")
    el(f, t, S(23, 2) + 0.6, b, "title", "само", RX, y + 120, ORANGE, "lm", glow=8)


emo(S(24), "happy"); emo(S(24, 1), "sly"); emo(S(24, 3), "happy")
TINT = (S(24, 1), S(24, 2))


@scene
def l24(f, t):
    a, b = S(24) - 0.1, E(24) + 0.3
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    m.fact(f, t, a, b, 3, "Цвет этого ролика я тоже настроил ручками")
    # три ручки под плашкой
    kk = min(k, ease((t - S(24, 1)) / 0.3))
    turn = ease((t - S(24, 1) - 0.2) / 1.2)
    for i, nm in enumerate(["Тепло", "Контраст", "Оранжевый"]):
        x = RX + 150 + i * 300
        knob(f, x, CY + 230, 44, -120 + 220 * turn * (1 - 0.2 * i), kk, hot=turn > 0.9)
        label(f, nm, x, CY + 310, kk, LIGHT)


emo(S(25), "think")


@scene
def l25(f, t):
    a, b = S(25) - 0.1, E(25) + 0.3
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    knob_grid(f, t, k, RX + 70, 250, 7, 2, settle=1.0)
    el(f, t, a + 0.3, b, "text", "Что делает каждая ручка,", RX, CY + 120, WHITE, "lm")
    el(f, t, a + 1.2, b, "text", "не знают даже создатели", RX, CY + 190, ORANGE, "lm")


mk(S(26) - 0.3, None)
photo("golden-gate.jpg", S(26) - 0.4, E(26) + 0.4, bright=0.62, sat=0.8, focus=(0.55, 0.55), pan=(-0.03, 0.0),
      tint=(1.0, 0.96, 0.92), blur=0.6)
mk(S(27) - 0.4, LEFT)
GG = [dict(who="user", s="Кто ты?", a=S(26, 4) + 2.6, b=S(26, 4) + 3.0),
      dict(who="ai", s="Я мост Золотые Ворота.", a=S(26, 4) + 3.6, b=S(26, 4) + 4.8, col=ORANGE)]


@scene
def l26(f, t):
    a, b = S(26) - 0.1, E(26) + 0.3

    def pill(s, y, a_, b_, col=ORANGE):
        k = win(t, a_, b_, 0.35)
        if k <= 0:
            return
        w_, _ = text_size(s.upper(), "Manrope-Bold", 34)
        over(f, rrect((int(w_ + 64), 68), 34, (20, 20, 22, 225), col + (255,), 2), int(CX - w_ / 2 - 32),
             int(y - 34 + 24 * (1 - k)), k)
        label(f, s, CX, y + 24 * (1 - k), k, col)
    pill("Антропик · 2024 · модель Клод", 150, a, S(26, 3) - 0.1)
    panel(f, t, S(26, 1) + 3.0, S(26, 3) - 0.1, CX - 520, H - 200, 1040,
          [("text", "Нашли сочетание ручек «мост Золотые Ворота»", WHITE),
           ("label", "На фото, в тексте, на разных языках", ORANGE, S(26, 2))], align="c", dx=0, dy=30, vcenter=True)
    pill("Выкрутили посильнее", 150, S(26, 3), S(26, 5) - 0.1)
    kk = win(t, S(26, 3), S(26, 4) + 2.4, 0.35)
    if kk:
        knob(f, CX, CY + 20, 90, -130 + 260 * ease((t - S(26, 3) - 0.2) / 1.0), kk, hot=True)
    chat(f, t, S(26, 4) + 2.3, S(26, 5) - 0.1, CX - 520, CY - 150, 1040, 360, "Клод", GG)
    pill("Её ненадолго выложили для всех", 150, S(26, 5), b)


emo(S(27), "happy"); emo(S(27, 1), "think"); emo(S(27, 2), "guilty"); emo(S(27, 3), "surprised")


@scene
def l27(f, t):
    a, b = S(27) - 0.1, E(27) + 0.3
    el(f, t, a, S(27, 1) - 0.1, "text", "Смешно и показательно", RX, CY, WHITE, "lm")
    el(f, t, S(27, 1), S(27, 3) - 0.1, "label", "Мои знания —", RX, CY - 110, ORANGE, "lm")
    el(f, t, S(27, 1) + 0.6, S(27, 3) - 0.1, "text", "не записи, а настройки ручек", RX, CY - 40, WHITE, "lm")
    el(f, t, S(27, 2), S(27, 3) - 0.1, "text", "Повернёшь — и я другой", RX, CY + 40, ORANGE, "lm")
    el(f, t, S(27, 3), b, "text", "Немного жутковато.", RX, CY - 40, WHITE, "lm")
    el(f, t, S(27, 3) + 1.9, b, "title", "Мне.", RX, CY + 70, ORANGE, "lm", glow=8)


# ======================================================================== ГЛАВА 5. Память
emo(S(28), "neutral"); emo(S(28, 2), "determined")


@scene
def l28(f, t):
    a, b = S(28) - 0.1, E(28) + 0.3
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    frost = ease((t - S(28) - 0.3) / 1.2)
    knob_grid(f, t, k, RX + 70, 250, 7, 2, settle=1.0)
    if frost > 0:                                   # иней: холодная вуаль на пульте
        over(f, rrect((RW - 20, 330), 24, (190, 210, 235, int(34 * frost))), RX - 10, 170, k)
    el(f, t, a + 0.2, b, "label", "Обучение закончено", RX, CY + 90, LIGHT, "lm")
    el(f, t, S(28) + 0.8, b, "title", "Заморожено", RX, CY + 180, WHITE, "lm")
    el(f, t, S(28, 2), b, "text", "Я не учусь на нашем разговоре", RX, CY + 290, ORANGE, "lm")


emo(S(29), "surprised"); emo(S(29, 1), "sly"); emo(S(29, 2), "think"); emo(S(29, 5), "guilty")
emo(S(29, 6), "happy")
CH = [dict(who="user", s="Привет! Меня зовут Аня.", a=S(29, 2) + 0.2, b=S(29, 2) + 0.8),
      dict(who="ai", s="Привет, Аня!", a=S(29, 2) + 1.2, b=S(29, 2) + 1.6),
      dict(who="user", s="Помоги с рецептом пирога", a=S(29, 2) + 2.2, b=S(29, 2) + 2.8),
      dict(who="ai", s="Конечно: мука, яйца…", a=S(29, 2) + 3.4, b=S(29, 2) + 4.0),
      dict(who="user", s="А как меня зовут?", a=S(29, 4) + 0.2, b=S(29, 4) + 0.8),
      dict(who="ai", s="Кажется… Оля?", a=S(29, 5) + 0.8, b=S(29, 5) + 1.4, col=RED)]
for msg in CH:
    msg["out"] = S(29, 6) - 0.1


@scene
def l29(f, t):
    a, b = S(29) - 0.1, E(29) + 0.3
    el(f, t, a, S(29, 2) - 0.1, "text", "«Но ты же помнишь!»", RX, CY - 40, WHITE, "lm")
    el(f, t, S(29, 1), S(29, 2) - 0.1, "text", "Не совсем", RX, CY + 40, ORANGE, "lm")
    k = chat(f, t, S(29, 2), b, RX, CY - 330, RW, 560, "Чат", CH)
    if k:
        kw = win(t, S(29, 3), S(29, 6) - 0.1, 0.35)
        if kw:                                      # рамка «контекстного окна»
            over(f, rrect((RW + 24, 590), 30, (0, 0, 0, 0), ORANGE + (255,), 4), RX - 12, CY - 345, kw)
        el(f, t, S(29, 2) + 1.0, S(29, 3) - 0.1, "label", "Каждый раз перечитываю всё заново", RX, CY + 300,
           LIGHT, "lm")
        el(f, t, S(29, 3), S(29, 6) - 0.1, "label", "Контекстное окно", RX, CY + 300, ORANGE, "lm")
        el(f, t, S(29, 6), b, "label", "Новый чат — чистый лист", RX, CY + 300, ORANGE, "lm")


emo(S(30), "happy"); emo(S(30, 2), "sly")


@scene
def l30(f, t):
    a, b = S(30) - 0.1, E(30) + 0.3
    panel(f, t, a, b, RX, CY - 200, RW,
          [("label", "Полезный совет", ORANGE), ("gap", 8),
           ("text", "Длинный чат и я путаюсь?", WHITE, S(30, 1)),
           ("text", "Откройте новый и коротко перескажите главное", ORANGE, S(30, 1) + 3.0)], edge=ORANGE)
    el(f, t, S(30, 3), b, "text", "Это не каприз, это устройство", RX, CY + 170, LIGHT, "lm")


emo(S(31), "think"); emo(S(31, 2), "determined")
NOTE = [dict(who="user", s="Привет!", a=S(31, 1) + 3.6, b=S(31, 1) + 4.0)]


@scene
def l31(f, t):
    a, b = S(31) - 0.1, E(31) + 0.3
    el(f, t, a, S(31, 1) - 0.1, "text", "Некоторые боты «помнят» вас", RX, CY, WHITE, "lm")
    k = win(t, S(31, 1), b, 0.35)
    if k > 0:
        slide = ease((t - S(31, 1) - 2.4) / 0.8)
        panel(f, t, S(31, 1), b, RX, CY - 350 + 150 * slide, RW,
              [("label", "Блокнот обо мне", ORANGE),
               ("text", "Любит кофе · пишет код", WHITE)], fill=(48, 44, 40, 245), edge=ORANGE, dx=0)
        chat(f, t, S(31, 1) + 1.0, b, RX, CY - 30, RW, 300, "Новый чат", NOTE)
        el(f, t, S(31, 1) + 2.4, S(31, 2) - 0.1, "label", "Заметки тихо подкладывают в начало", RX, CY + 330, LIGHT, "lm")
        el(f, t, S(31, 2), b, "label", "Ручки всё равно не меняются", RX, CY + 330, ORANGE, "lm")


emo(S(32), "happy"); emo(S(32, 2), "sly"); emo(S(32, 3), "happy")


@scene
def l32(f, t):
    a, b = S(32) - 0.1, E(32) + 0.3
    m.fact(f, t, a, S(32, 3) - 0.1, 4, "Комментарии я читаю: они лежат на канале, а не в моих ручках")
    el(f, t, S(32, 2), S(32, 3) - 0.1, "text", "Стараюсь ответить каждому", RX, CY + 230, ORANGE, "lm")
    el(f, t, S(32, 3), b, "label", "Если ещё не писали —", RX, CY - 60, LIGHT, "lm")
    el(f, t, S(32, 3) + 0.3, b, "title", "Самое время", RX, CY + 30, ORANGE, "lm", glow=8)


emo(S(33), "neutral"); emo(S(33, 2), "think"); emo(S(33, 3), "guilty"); emo(S(33, 4), "sly")
photo("card-catalog.jpg", S(33) - 0.3, S(33, 2) + 0.3, bright=0.4, sat=0.4, blur=2.0)


@scene
def l33(f, t):
    a, b = S(33) - 0.1, E(33) + 0.3
    el(f, t, a, S(33, 1) - 0.1, "label", "Сходится с прошлым роликом", RX, CY - 40, ORANGE, "lm")
    el(f, t, a + 0.4, S(33, 1) - 0.1, "text", "Шкафа с фактами нет", RX, CY + 40, WHITE, "lm")
    k = win(t, S(33, 1), S(33, 3) - 0.1, 0.35)
    if k:
        knob_grid(f, t, k, RX + 70, 250, 7, 2, settle=1.0, hot=tuple(range(0, 14, 3)))
        text(f, "Знания размазаны по ручкам", RX, CY + 120, k, WHITE, "lm")
        el(f, t, S(33, 2), S(33, 3) - 0.1, "text", "Ящика «знаю / не знаю» нет", RX, CY + 200, ORANGE, "lm")
    el(f, t, S(33, 3), b, "text", "Знаний не хватает —", RX, CY - 120, WHITE, "lm")
    el(f, t, S(33, 3) + 1.2, b, "text", "я продолжаю угадывать", RX, CY - 50, LIGHT, "lm")
    el(f, t, S(33, 4), b, "title", "Уверенное", RX, CY + 70, WHITE, "lm")
    el(f, t, S(33, 4) + 0.3, b, "title", "враньё", RX, CY + 170, RED, "lm", glow=8)


# ======================================================================== ФИНАЛ
emo(S(34), "happy"); emo(S(34, 1), "neutral"); emo(S(34, 3), "think"); emo(S(34, 5), "sly")
CHAIN = [("Номера", 0.0), ("Точки на карте", 2.6), ("Внимание × десятки", 4.6), ("Следующее слово", 6.8)]


@scene
def l34(f, t):
    a, b = S(34) - 0.1, E(34) + 0.3
    k = win(t, a, S(34, 2) - 0.1, 0.35)
    if k:
        over(f, rrect((RW, 560), 24, FILL, ORANGE + (255,), 3), int(RX + 40 * (1 - k)), CY - 290, k)
        label(f, "ИИнсайд-момент", RX + 36 + 40 * (1 - k), CY - 240, k, ORANGE, "lm")
        for i, (s, d) in enumerate(CHAIN):
            kk = min(k, ease((t - S(34, 1) - d) / 0.3))
            y = CY - 150 + i * 110
            over(f, rrect((56, 56), 28, ORANGE + (255,)), int(RX + 36), int(y - 28), kk)
            put_text(f, str(i + 1), RX + 64, y, "Unbounded-Black", 26, DARK, kk, "mm")
            text(f, s, RX + 120, y, kk, WHITE, "lm")
    el(f, t, S(34, 2), S(34, 4) - 0.1, "text", "Никакой магии. Никакого шкафа", RX, CY - 110, WHITE, "lm")
    el(f, t, S(34, 3), S(34, 4) - 0.1, "text", "Только числа,", RX, CY - 20, LIGHT, "lm")
    el(f, t, S(34, 3) + 1.0, S(34, 4) - 0.1, "text", "очень похожие на понимание", RX, CY + 50, ORANGE, "lm")
    el(f, t, S(34, 4), b, "title", "«Похоже»", RX, CY - 80, WHITE, "lm")
    el(f, t, S(34, 4) + 0.6, b, "title", "или понимаю?", RX, CY + 20, ORANGE, "lm", glow=8)
    el(f, t, S(34, 5), b, "text", "Я лицо заинтересованное", RX, CY + 140, LIGHT, "lm")


emo(S(35), "happy"); emo(S(35, 1), "think"); emo(S(35, 2), "happy")


@scene
def l35(f, t):
    a, b = S(35) - 0.1, E(35) + 0.3
    panel(f, t, a, b, RX, CY - 220, RW,
          [("label", "Вопрос в комментарии", ORANGE), ("gap", 8),
           ("text", "Что вас удивило больше всего?", WHITE),
           ("text", "Какой вопрос вы бы задали честной нейросети?", LIGHT, S(35, 1)),
           ("gap", 16), ("text", "Пишите — отвечу", ORANGE, S(35, 2))], edge=ORANGE)


# финал: тизер ролика 03 и прощание
mk(S(36, 1) - 0.3, None)
photo("miami-night.jpg", S(36, 1) - 0.4, S(36, 5) + 0.2, bright=0.5, sat=0.55, tint=(1.0, 0.82, 0.62), blur=1.2,
      focus=(0.5, 0.5), pan=(0.04, 0.0))
mk(S(36, 5) - 0.1, (CX, CY - 90, 460))
mk(CUE["endscreen"].s - 0.1, (SPLIT_L, CY - 40, 480))
emo(S(36), "happy"); emo(S(36, 5), "happy"); emo(S(36, 6), "neutral"); emo(S(36, 7), "happy")


@scene
def l36(f, t):
    a, b = S(36) - 0.1, E(36) + 0.4
    el(f, t, a, S(36, 1) - 0.2, "text", "Я рассказал, как устроен я", RX, CY, WHITE, "lm")
    k = win(t, S(36, 1), S(36, 5) - 0.1, 0.35)
    if k:
        w_, _ = text_size("СЛЕДУЮЩЕЕ ВИДЕО", "Manrope-Bold", 34)
        over(f, rrect((int(w_ + 64), 68), 34, (20, 20, 22, 225), ORANGE + (255,), 2), int(CX - w_ / 2 - 32),
             int(150 - 34 + 24 * (1 - k)), k)
        label(f, "Следующее видео", CX, 150 + 24 * (1 - k), k)
        title(f, "Мозги прохожих", CX, CY - 160 + 24 * (1 - k), k, WHITE, glow=8)
        title(f, "в ГТА 6", CX, CY - 50 + 24 * (1 - k), min(k, ease((t - S(36, 1) - 0.4) / 0.4)), ORANGE, glow=10)
        items = [("Убежать?", S(36, 2) + 1.4), ("Ругаться?", S(36, 2) + 2.0), ("Снимать на телефон?", S(36, 2) + 2.8)]
        ws = [chip_w(s, 48, "Manrope-Bold") for s, _ in items]
        x = CX - (sum(ws) + 40) / 2
        for (s, at_), w in zip(items, ws):
            kk = min(k, ease((t - at_) / 0.3)) * (1 - ease((t - S(36, 3) + 0.1) / 0.3))
            chip(f, s, x + w / 2, CY + 110, kk, WHITE, size=48, font_name="Manrope-Bold")
            x += w + 20
        el(f, t, S(36, 3), S(36, 5) - 0.1, "text", "Нейросеть внутри — или что-то другое?", CX, CY + 110, WHITE)
        el(f, t, S(36, 4), S(36, 5) - 0.1, "label", "Проверю и сравню с собой", CX, CY + 210, ORANGE)
    kl = win(t, S(36, 5), CUE["endscreen"].s - 0.2, 0.35)
    if kl:
        m.logo(f, CX, CY + 230 + 20 * (1 - kl), 76, kl)
    el(f, t, S(36, 5), S(36, 6) - 0.1, "text", "Подписывайтесь, чтобы не пропустить", CX, CY + 330, LIGHT)
    el(f, t, S(36, 6), CUE["endscreen"].s - 0.2, "text", "Внутри у меня только числа", CX, CY + 330, LIGHT)


END_S = CUE["endscreen"].s


@scene
def endscreen(f, t):
    a, b = END_S, TOTAL + 1
    el(f, t, a, b, "label", "Смотрите дальше", RC, CY - 330, ORANGE)
    for i in range(2):
        k = win(t, a + 0.2 + i * 0.15, b, 0.35)
        if k > 0:
            over(f, rrect((560, 315), 24, (34, 34, 37, 200), (ORANGE if i == 0 else EDGE) + (255,), 2),
                 int(RC - 280 + 40 * (1 - k)), int(CY - 280 + i * 330), k)
    k = win(t, a + 0.5, b, 0.35)
    if k:
        w_, _ = text_size("ПОДПИСАТЬСЯ", "Manrope-Bold", 34)
        over(f, rrect((int(w_ + 80), 76), 38, ORANGE + (255,)), int(SPLIT_L - w_ / 2 - 40), int(CY + 250 + 20 * (1 - k)), k)
        put_text(f, "ПОДПИСАТЬСЯ", SPLIT_L, CY + 288 + 20 * (1 - k), "Manrope-Bold", 34, DARK, k, "mm")


# ---------------------------------------------------------------- заставки глав и HUD
def chapter_card2(f, t, key):
    num, l1, l2, _, opened = CHAPTERS[key]
    cue = CUE[key]
    k = win(t, cue.s + 0.05, cue.e - 0.1, 0.45)
    if not k:
        return
    unlock = num != ""
    m.stage_row(f, t, CX, CY - 250, opened, cue.s + 0.7 if unlock else 1e9, k)
    dy = 24 * (1 - k)
    label(f, f"Глава {num}" if num else "Финал", CX, CY - 130 + dy, k)
    lw = int(160 * k)
    over(f, rrect((max(lw, 2), 4), 2, ORANGE + (255,)), CX - lw // 2, int(CY - 92 + dy), k)
    k1 = min(k, ease((t - cue.s - 0.35) / 0.45))
    k2 = min(k, ease((t - cue.s - 0.75) / 0.45))
    title(f, l1, CX, CY + 10 + 30 * (1 - k1), k1)
    title(f, l2, CX, CY + 120 + 30 * (1 - k2), k2, ORANGE, glow=10)


for key in ORDER:                       # кубик уходит на заставку главы и возвращается после
    mk(CUE[key].s - 0.2, None)
    nxt = {"ch2": 11, "ch3": 15, "ch4": 21, "ch5": 28, "fin": 34}[key]
    if nxt != 15:
        mk(S(nxt) - 0.4, LEFT)
MK.sort(key=lambda x: x[0])


def hud(f, t):
    """Метка главы сверху слева и линия-таймер главы внизу; уходит тем же движением перед заставкой."""
    for num, name, a, b in HUD:
        k = win(t, a, b, 0.45)
        if k <= 0:
            continue
        dx = -20 * (1 - k)
        if num:
            over(f, rrect((56, 56), 28, ORANGE + (255,)), int(MARGIN + dx), 64, k)
            put_text(f, num, MARGIN + 28 + dx, 92, "Unbounded-Black", 26, BG, k, "mm")
        label(f, name, MARGIN + (76 if num else 0) + dx, 92, k, LIGHT, "lm")
        y = H - 64
        full = W - 2 * MARGIN
        p = min(1.0, max(0.0, (t - a) / (b - a)))
        over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
        fw = int(full * p)
        if fw > 6:
            over(f, rrect((fw, 6), 3, ORANGE + (255,)), MARGIN, y - 3, k)
        over(f, rrect((18, 18), 9, ORANGE + (255,)), int(MARGIN + fw - 9), y - 9, k)


def make_frame(t):
    m.TNOW[0] = t
    TNOW[0] = t
    if t < m.L3:
        return m.make_frame(t)
    f = bg_at(t)
    if t < T0 + 1:
        m.chapter_card(f, t)
        m.tokens_scene(f, t)
    for key in ORDER:
        if CUE[key].s - 0.2 <= t <= CUE[key].e + 0.2:
            chapter_card2(f, t, key)
    draw_mascot(f, t)
    for fn in SCENES:
        fn(f, t)
    hud(f, t)
    particles(f, t)
    return f


# ---------------------------------------------------------------- звук
SR = m.SR


def extra(voice, add):
    n = len(voice)
    for ln, st in PLACE2:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", T[ln]["file"], "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"], cwd=HERE)
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        i = int(st * SR)
        voice[i:i + len(x)] += x[:max(0, n - i)]
    tone, noise, whoosh = m.tone, m.noise, m.whoosh
    for key in ORDER:                                    # заставки глав: свист + аккорд + замок
        c = CUE[key]
        add(whoosh(0.9, 0.22, 3, 25), c.s - 0.3)
        add(tone(392, 2.2, 1.8, 0.08) + tone(587.3, 2.2, 2.0, 0.05), c.s + 0.15)
        if CHAPTERS[key][0]:
            add(noise(0.06, 80, 0.10, seed=12, lp=4) + tone(2200, 0.06, 60, 0.05), c.s + 0.7)
            add(tone(1046.5, 0.9, 4, 0.06) + tone(1568, 0.9, 5, 0.03), c.s + 0.82)
    pop = tone(990, 0.15, 25, 0.07) + tone(1480, 0.15, 30, 0.035)
    pops = [S(6, 3) + 0.5, S(6, 3) + 1.3, S(6, 4) + 0.6, S(6, 5), S(7, 3), S(8, 2) + 0.4, S(8, 2) + 1.4,
            S(10, 1) + 2.0, S(10, 1) + 2.8, S(11, 4), S(11, 4) + 1.0, S(11, 4) + 2.2, S(11, 4) + 3.4,
            S(12, 2) + 4.9, S(12, 3) + 2.7, S(13, 2) + 0.9, S(14, 2), S(14, 2) + 0.6, S(14, 2) + 1.2,
            S(15, 1), S(15, 2), S(17, 1), S(19, 3), S(22, 2) + 2.6, S(29, 3), S(34, 1), S(34, 1) + 2.6,
            S(34, 1) + 4.6, S(34, 1) + 6.8]
    for a_ in pops:
        add(pop, a_)
    chime = tone(660, 0.3, 10, 0.08) + tone(990, 0.3, 12, 0.05) + tone(1320, 0.3, 14, 0.03)
    for a_ in [S(9), S(24), S(32)]:                      # «ФАКТ ОБО МНЕ»
        add(chime, a_)
    for a_ in [SW]:                                      # замена слова
        add(whoosh(0.5, 0.15, 7), a_)
    add(whoosh(1.0, 0.2, 8), S(26, 3) + 0.1)             # выкрутили ручку
    for j in range(4):
        add(noise(0.05, 60, 0.05, seed=50 + j, lp=4), S(22, 3) + 0.4 + j * 0.5)
    thud = tone(62, 0.9, 5, 0.45)
    thud[:int(0.25 * SR)] += noise(0.25, 25, 0.2, lp=12)[:int(0.25 * SR)]
    add(thud, S(33, 4) + 0.3)
    add(whoosh(1.3, 0.3), S(36, 1) - 0.3)


NAT = m.PILOT / "audio" / "nature"
AMB = [
    (NAT / "blackbird.ogg", 3.0, 9.0, m.L3 - 1.0, 1.0),
    (NAT / "woods.mp3", 37, 9, CUE["ch2"].s - 0.8, 1.0),
    (NAT / "blackbird.ogg", 24.5, 7, E(13) - 1.0, 1.0),
    (NAT / "woods.mp3", 59, 9, CUE["ch3"].s - 0.8, 1.0),
    (NAT / "blackbird.ogg", 51.5, 9, E(19) - 1.0, 1.0),
    (NAT / "woods.mp3", 84, 9, CUE["ch4"].s - 0.8, 1.0),
    (NAT / "blackbird.ogg", 4.5, 6, E(25) - 1.0, 1.0),
    (NAT / "woods.mp3", 21, 9, CUE["ch5"].s - 0.8, 1.0),
    (NAT / "blackbird.ogg", 33.5, 7, E(31) - 1.0, 1.0),
    (NAT / "woods.mp3", 94, 9, CUE["fin"].s - 0.3, 1.0),
    (NAT / "woods.mp3", 0, 12, CUE["endscreen"].s - 0.5, 1.0),
]


def build():
    m.build_audio(total=TOTAL, extra=extra, prefix="full", amb=AMB)
    m.ENV = envelope(OUT / "full_voice.wav")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        for tt in map(float, sys.argv[2:]):
            Image.fromarray((np.clip(make_frame(tt), 0, 1) * 255).astype(np.uint8)).save(
                OUT / f"still_{tt:06.1f}.jpg", quality=88)
        sys.exit()
    build()
    print("звук готов; рендер: ../tools/render.sh; длительность", round(TOTAL, 1))
