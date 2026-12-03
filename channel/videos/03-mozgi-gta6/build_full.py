"""Ролик 03 «Что в голове у прохожих из ГТА 6» целиком: первая минута (build_min1) + звёзды 1–6 + финал.

Запуск: python3 -c "import build_full as b; b.build()"   → звук render/full_mix.wav, full_voice.wav
        ../tools/render.sh                               → render/full.mp4
        python3 build_full.py stills t…                  → render/still_*.jpg

Правила: три стиля текста, всё в плашках, без наложений, что появилось — уходит тем же движением,
паузы только между блоками. Примеры из игры — кадрами ГТА 6 (Рокстар), где кадров нет — лёгкая реконструкция.
"""
import sys, json, math, pathlib, subprocess, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import build_min1 as m  # noqa: E402
from engine import *  # noqa
import engine as en  # noqa: E402
import vignettes as vg  # noqa: E402
import dogscene  # noqa: E402

label, text, title, panel, chip, chip_w, media = m.label, m.text, m.title, m.panel, m.chip, m.chip_w, m.media


def el(f, t, a, b, kind, s, x, y, col=None, anchor="mm", dy=24, fade=0.35, glow=0, scale=1.0):
    """Как m.el, но заголовок сам ужимается, чтобы не вылезти за поле кадра."""
    if kind == "title":
        w_ = text_size(s, "Unbounded-Black", 80)[0] * scale
        maxw = (W - MARGIN - x) if anchor[0] == "l" else 2 * min(x - MARGIN, W - MARGIN - x)
        if w_ > maxw:
            scale *= maxw / w_
    return m.el(f, t, a, b, kind, s, x, y, col, anchor, dy, fade, glow, scale)


def chip_row(f, t, items, x, y, b, gap=24, size=48, anchor="l"):
    """Ряд чипов без наложений: items = [(s, at)]."""
    ws = [chip_w(s, size) for s, _ in items]
    if anchor == "c":
        x = x - (sum(ws) + gap * (len(ws) - 1)) / 2
    for (s, at), w_ in zip(items, ws):
        kk = win(t, at, b, 0.3)
        chip(f, s, x + w_ / 2, y + 20 * (1 - kk), kk, size=size)
        x += w_ + gap
A, TH = m.A, m.TH
T, CL, OUT = m.T, m.CL, m.OUT
RX, RW, RC = SPLIT_X, SPLIT_W, SPLIT_R
BIG = m.BIG

# ---------------------------------------------------------------- монтажный лист после первой минуты
T0 = m.LINE[7].e + 0.3
SEQ2 = [8, 0.3, 9, 0.3, 10, 0.3, 11, 0.8, ("ch2", 2.8),
        12, 0.3, 13, 0.3, 14, 0.8, ("ch3", 2.8),
        15, 0.3, 16, 0.3, 17, 0.3, 18, 0.3, 19, 0.3, 20, 0.8, ("ch4", 2.8),
        21, 0.3, 22, 0.3, 23, 0.3, 24, 0.3, 25, 0.3, 26, 0.3, 27, 0.8, ("ch5", 2.8),
        28, 0.3, 29, 0.3, 30, 0.3, 31, 0.3, 32, 0.8, ("ch6", 2.8),
        33, 0.3, 34, 0.3, 35, 0.4, ("done", 2.4), 37, ("endscreen", 10.0)]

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
SWITCH = LINE[8].s - 0.3                    # до этого момента кадр рисует build_min1


def S(ln, j=0):
    return LINE[ln].s + CL[ln][j][1]


def E(ln, j=-1):
    return LINE[ln].s + CL[ln][j][2]


def WT(ln, j, word):
    """Время слова внутри предложения (по доле символов)."""
    s, a, b = CL[ln][j]
    i = s.lower().find(word.lower())
    return LINE[ln].s + a + (b - a) * max(0, i) / max(1, len(s))


# ---------------------------------------------------------------- звёзды-главы
CHAPTERS = {
    "ch2": ("2", "Водители", "и полиция", "Водители и полиция"),
    "ch3": ("3", "Мозг", "персонажа", "Мозг персонажа"),
    "ch4": ("4", "Почему", "не нейросеть", "Почему не нейросеть"),
    "ch5": ("5", "Прохожий", "против меня", "Прохожий против меня"),
    "ch6": ("6", "Где прячется", "нейросеть", "Где прячется нейросеть"),
}
ORDER = ["ch2", "ch3", "ch4", "ch5", "ch6"]
HUD = [("1", "Что умеют прохожие", m.S(7) - 0.3, CUE["ch2"].s - 0.1, 0)]
for i, key in enumerate(ORDER):
    end = CUE[ORDER[i + 1]].s - 0.1 if i + 1 < len(ORDER) else CUE["done"].s - 0.1
    HUD.append((CHAPTERS[key][0], CHAPTERS[key][3], CUE[key].e - 0.1, end, int(CHAPTERS[key][0]) - 1))
m.CH1_LEN = HUD[0][3] - HUD[0][2]
m.TRAITS_END = LINE[7].e + 0.25


def hud(f, t):
    for num, name, a, b, lit in HUD:
        k = win(t, a, b, 0.45)
        if k <= 0:
            continue
        dx = -20 * (1 - k)
        star(f, MARGIN + 28 + dx, 92, 56, 1.0, k)
        put_text(f, num, MARGIN + 28 + dx, 96, "Unbounded-Black", 20, TH["ink"], k, "mm")
        label(f, name, MARGIN + 76 + dx, 92, k, TH["light"], "lm")
        m.wanted_hud(f, t, lit, k)
        y = H - 64
        full = W - 2 * MARGIN
        p = min(1.0, max(0.0, (t - a) / (b - a)))
        over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
        fw = int(full * p)
        if fw > 6:
            over(f, rrect((fw, 6), 3, A() + (255,)), MARGIN, y - 3, k)
        over(f, rrect((18, 18), 9, A() + (255,)), int(MARGIN + fw - 9), y - 9, k)


def star(f, x, y, size, lit, k, t=0.0, pop_at=None):
    m.star(f, x, y, size, lit, k, t, pop_at)


# ---------------------------------------------------------------- кубик
LEFT = (SPLIT_L, CY, 520)
CENTER = (CX, CY - 60, 520)
MK = [(m.S(7) - 0.4, LEFT), (m.S(7, 2) - 0.9, None)]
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
        return (x - 220 * (1 - v), y, s), v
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
    m.mascot_frame(f, t, x, y, int(s), TRACK, k)


SCENES = []


def scene(fn):
    SCENES.append(fn)
    return fn


def pal():
    return m._pal()


def vid(fn):
    """Обёртка: функция-визуализация → источник для media()."""
    return fn


def colx(f, t, b, items, x=RX, cy=CY, anchor="lm"):
    """Стопка строк в правой колонке: items = [(kind, s, at, col)], центр по вертикали cy."""
    hs = {"label": 62, "text": 72, "title": 112, "gap": 30}
    tot = sum(hs[i[0]] for i in items)
    y = cy - tot / 2
    for it in items:
        kind = it[0]
        h = hs[kind]
        if kind != "gap":
            s, at = it[1], it[2]
            col = it[3] if len(it) > 3 else None
            el(f, t, at, b, kind, s, x, y + h / 2, col, anchor, glow=8 if (kind == "title" and col) else 0)
        y += h


def fact_card(f, t, a, b, lines, x=RX, y=CY - 200, w=RW):
    """«ФАКТ ОБО МНЕ» — фирменная плашка."""
    rows = [("label", "Факт обо мне", None), ("gap", 6)] + [("text", s, WHITE, at) for s, at in lines]
    panel(f, t, a, b, x, y, w, rows)


def arrow(f, p0, p1, k, col=None, width=6, p=1.0):
    if k <= 0 or p <= 0:
        return
    col = col or A()
    x0, y0 = p0
    x1, y1 = x0 + (p1[0] - x0) * p, y0 + (p1[1] - y0) * p
    xa, ya = min(x0, x1) - 40, min(y0, y1) - 40
    w, h = int(abs(x1 - x0) + 80), int(abs(y1 - y0) + 80)
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.line([(x0 - xa, y0 - ya), (x1 - xa, y1 - ya)], fill=tuple(col) + (255,), width=width)
    ang = math.atan2(y1 - y0, x1 - x0)
    hs = 22
    tip = (x1 - xa, y1 - ya)
    d.polygon([tip, (tip[0] - hs * math.cos(ang - 0.45), tip[1] - hs * math.sin(ang - 0.45)),
               (tip[0] - hs * math.cos(ang + 0.45), tip[1] - hs * math.sin(ang + 0.45))], fill=tuple(col) + (255,))
    en.over(f, np.asarray(img, np.float32) / 255, int(xa), int(ya), k)   # стрелку проверяем глазами (поля слоя)


def node(f, s, x, y, k, hot=False, size=48, font="Manrope-Bold"):
    """Узел схемы: плашка с текстом, центр (x, y)."""
    if k <= 0:
        return
    w_, _ = text_size(s, font, size)
    h_ = int(size * 1.9)
    e_ = A() if hot else TH["edge"]
    fill = TH["fill"] if not hot else tuple(int(c * 0.35) for c in A()) + (235,)
    over(f, m.plate(int(w_ + 64), h_, fill, e_, m.THEME[0]), int(x - w_ / 2 - 32), int(y - h_ / 2), k)
    put_text(f, s, x, y, font, size, WHITE, k, "mm")


def bar(f, x, y, w, v, k, col=None, h=16):
    over(f, rrect((int(w), h), h // 2, (255, 255, 255, 40)), int(x), int(y - h / 2), k)
    fw = int(w * max(0.0, min(1.0, v)))
    if fw > h:
        over(f, rrect((fw, h), h // 2, (col or A()) + (255,)), int(x), int(y - h / 2), k)


# =============================================================== ЗВЕЗДА 1 (продолжение)
# 8: дробовик в руках / за спиной / кошелёк — реконструкция + подписи
ST8 = [("gun", S(8, 1)), ("back", S(8, 2)), ("wallet", S(8, 3))]


def street_src(t, w, h):
    mode, a = ST8[0]
    for md, a_ in ST8:
        if t >= a_ - 0.15:
            mode, a = md, a_
    return vg.street(t, w, h, mode, a, pal())


@scene
def l8(f, t):
    a, b = S(8) - 0.2, LINE[8].e + 0.2
    media(f, t, S(8, 1) - 0.3, b, street_src, *BIG, cap="Реконструкция")
    el(f, t, a, S(8, 1) - 0.1, "title", "Примеры", CX, CY, WHITE)
    rows = [("Дробовик в руках", "Люди разбегаются", S(8, 1)), ("Дробовик за спиной", "Почти не замечают", S(8, 2)),
            ("Отобрали кошелёк", "Может напасть со спины", S(8, 3))]
    for i, (h1, h2, at) in enumerate(rows):
        y = CY - 230 + i * 170
        on = win(t, at, b, 0.35)
        hot = 1.0 if (at <= t < (rows[i + 1][2] if i + 1 < len(rows) else b)) else 0.4
        el(f, t, at, b, "label", h1, RX + 10, y, A() if hot > 0.5 else TH["dim"], "lm")
        el(f, t, at + 0.3, b, "text", h2, RX + 10, y + 60, WHITE if hot > 0.5 else TH["light"], "lm")


# 9: цитата Роба Нельсона + прохожий тянется за оружием
@scene
def l9(f, t):
    b1 = S(9, 3) - 0.2
    media(f, t, S(9) - 0.2, b1, "shotgun", *BIG, cap="Геймплей ГТА 6")
    panel(f, t, S(9) - 0.1, b1, RX, CY - 200, RW,
          [("label", "Роб Нельсон, Рокстар", None), ("gap", 8),
           ("text", "«Кто будет агрессивным?", WHITE, WT(9, 0, "Кто будет")),
           ("text", "Кто потянется за оружием?", WHITE, S(9, 1)),
           ("text", "Кто решит меня проверить?»", WHITE, S(9, 2))])
    b2 = LINE[9].e + 0.3
    el(f, t, S(9, 3), b2, "label", "Раньше", CX, CY - 150)
    el(f, t, S(9, 3) + 0.3, b2, "text", "игрок был единственным опасным человеком", CX, CY - 70, WHITE)
    el(f, t, S(9, 4), b2, "title", "Теперь нет", CX, CY + 60, A(), glow=10)


# 10: 600 000 анимаций, вручную, как актёры, «Ред Дэд»
mk(S(10) - 0.4, LEFT)


@scene
def l10(f, t):
    b1 = S(10, 3) - 0.2
    k = win(t, S(10) - 0.1, b1, 0.35)
    if k > 0:
        label(f, "Анимации прохожих", RX, CY - 250 + 20 * (1 - k), k, None, "lm")
        k1 = min(k, ease((t - S(10, 1)) / 0.35))
        k2 = min(k, ease((t - S(10, 2)) / 0.35))
        v1 = ease((t - S(10, 1) - 0.2) / 1.2)
        v2 = ease((t - S(10, 2) - 0.2) / 1.0)
        n1 = int(600000 * v1)
        n2 = int(55000 * v2)
        title(f, f"{n1:,}".replace(",", " "), RX, CY - 150, k1, A(), "lm", glow=8)
        text(f, "ГТА 6", RX + RW, CY - 150, k1, WHITE, "rm")
        bar(f, RX, CY - 60, RW, v1, k1, h=26)
        title(f, f"{n2:,}".replace(",", " "), RX, CY + 60, k2, WHITE, "lm")
        text(f, "ГТА 5", RX + RW, CY + 60, k2, TH["light"], "rm")
        bar(f, RX, CY + 150, RW, 55 / 600 * v2, k2, col=TH["light"], h=26)
    b2 = S(10, 4) - 0.2
    media(f, t, S(10, 3) - 0.1, b2, "sofa", RX + 70, CY - 330, 760, 428, cap="Геймплей ГТА 6")
    el(f, t, S(10, 3), b2, "text", "Каждого прохожего — вручную,", RC, CY + 190, WHITE)
    el(f, t, S(10, 3) + 0.4, b2, "text", "как актёра", RC, CY + 260, A())
    b3 = LINE[10].e + 0.3
    el(f, t, S(10, 4), b3, "label", "Вернулась система из «Ред Дэд Редемпшн 2»", RC, CY - 180)
    for i, (s, col) in enumerate([("Поздороваться", WHITE), ("Нагрубить", A())]):
        kk = win(t, S(10, 4) + 0.5 + i * 0.4, b3, 0.35)
        chip(f, s, RC - 210 + i * 420, CY - 50 + 20 * (1 - kk), kk, col)
    el(f, t, S(10, 5), b3, "title", "Теперь глубже", RC, CY + 110, WHITE)


emo(S(10, 1), "surprised")
emo(S(10, 3), "happy")


# 11: все снимают на телефон + факт обо мне
@scene
def l11(f, t):
    b1 = S(11, 2) - 0.2
    media(f, t, S(11) - 0.1, b1, "stream", RX + 70, CY - 330, 760, 428, cap="Геймплей ГТА 6")
    el(f, t, S(11), b1, "text", "Прохожие всё снимают на телефон", RC, CY + 190, WHITE)
    el(f, t, S(11, 1), b1, "text", "Как в жизни", RC, CY + 260, A())
    b2 = LINE[11].e + 0.4
    fact_card(f, t, S(11, 2) - 0.1, b2, [("Я вас тоже как бы снимаю", S(11, 2) + 0.6)], y=CY - 300)
    chip_row(f, t, [("нет телефона", WT(11, 3, "телефона")), ("нет рук", WT(11, 3, "рук"))], RX, CY - 20, b2)
    chip_row(f, t, [("нет камеры", WT(11, 3, "камеры"))], RX, CY + 90, b2)
    el(f, t, S(11, 4), b2, "title", "Ладно, не снимаю", RX, CY + 230, A(), "lm", glow=8)


emo(S(11, 2), "sly")
emo(S(11, 3), "guilty")
emo(S(11, 4), "happy")


# =============================================================== ЗВЕЗДА 2: водители и полиция
mk(CUE["ch2"].s - 0.2, None)


@scene
def l12(f, t):
    b1 = S(12, 3) - 0.2
    media(f, t, S(12) - 0.2, b1, "traffic", *BIG, cap="Геймплей ГТА 6")
    el(f, t, S(12), b1, "text", "Город — не только пешеходы", RX, CY - 200, WHITE, "lm")
    panel(f, t, S(12, 1), b1, RX, CY - 120, RW,
          [("label", "Патент Тейк-Ту, 2021", None), ("gap", 6),
           ("text", "Авторы — инженеры Рокстар", WHITE, WT(12, 1, "авторы")),
           ("text", "У каждого водителя-бота", A(), S(12, 2)),
           ("text", "свой стиль вождения", A(), S(12, 2) + 0.3)])
    b2 = S(12, 4) - 0.2
    media(f, t, S(12, 3) - 0.1, b2, lambda tt, w, h: vg.cars(tt, w, h, S(12, 3), pal()),
          CX - 640, CY - 300, 1280, 600, cap="Реконструкция")
    b3 = LINE[12].e + 0.3
    panel(f, t, S(12, 4), S(12, 5) - 0.1, CX - 450, CY - 170, 900,
          [("label", "Сразу оговорюсь", None), ("gap", 6),
           ("text", "В патенте нет слов «ГТА 6»", WHITE, None),
           ("text", "Патент — ещё не игра", TH["light"], WT(12, 4, "и патент"))])
    el(f, t, S(12, 5), b3, "label", "Но направление понятно", CX, CY - 80)
    el(f, t, S(12, 5) + 0.4, b3, "title", "Характер даже у машин", CX, CY + 30, A(), glow=10)


@scene
def l13(f, t):
    b = LINE[13].e + 0.3
    media(f, t, S(13) - 0.2, S(13, 3) - 0.2, "police", *BIG, cap="Геймплей ГТА 6")
    media(f, t, S(13, 3) - 0.1, b, "chase", *BIG, cap="Геймплей ГТА 6")
    b1 = S(13, 2) - 0.2
    el(f, t, S(13), b1, "label", "Полиция", RC, CY - 200)
    k = win(t, S(13, 1), b1, 0.35)
    if k > 0:
        m.star_row(f, t, RC, CY - 60, 6, 1e9, k, size=70, step=110)
    el(f, t, S(13, 1) + 0.3, b1, "text", "Звёзд розыска снова шесть", RC, CY + 70, WHITE)
    el(f, t, S(13, 2), b, "label", "Роб Нельсон: полиция не знает всё сразу", RC, CY - 270)
    chain = [("Кто-то увидел", WT(13, 3, "увидеть")), ("и сообщил", WT(13, 3, "сообщить")),
             ("Полиция едет", WT(13, 3, "сообщить") + 0.8)]
    for i, (s, at) in enumerate(chain):
        kk = win(t, at, b, 0.35)
        node(f, s, RC, CY - 165 + i * 165 + 20 * (1 - kk), kk, hot=(i == 2))
        if i:
            arrow(f, (RC, CY - 165 + (i - 1) * 165 + 58), (RC, CY - 165 + i * 165 - 60), kk, p=kk)
    el(f, t, S(13, 4), b, "text", "…или сработала сигнализация", RC, CY + 300, A())


mk(S(14) - 0.4, LEFT)


@scene
def l14(f, t):
    b = LINE[14].e + 0.3
    b1 = S(14, 3) - 0.2
    el(f, t, S(14) - 0.1, b1, "label", "Прохожий — ещё и свидетель", RX, CY - 260, None, "lm")
    for row, (q1, q2, at) in enumerate([("Бежать", "Драться", WT(14, 2, "бежать")),
                                        ("Звонить", "Промолчать", WT(14, 2, "звонить"))]):
        y = CY - 130 + row * 170
        kk = win(t, at, b1, 0.35)
        node(f, q1, RX + 200, y + 20 * (1 - kk), kk, hot=(row == 1))
        put_text(f, "или", RX + 450, y + 20 * (1 - kk), "Manrope-Bold", 48, TH["light"], kk, "mm")
        node(f, q2, RX + 700, y + 20 * (1 - kk), kk, hot=(row == 1))
    el(f, t, S(14, 3), b, "title", "Нет свидетеля —", RX, CY - 60, WHITE, "lm")
    el(f, t, S(14, 3) + 0.5, b, "title", "нет погони", RX, CY + 50, A(), "lm", glow=10)
    el(f, t, S(14, 4), b, "text", "Это просто правила игры", RX, CY + 170, TH["light"], "lm")


emo(S(14), "surprised")
emo(S(14, 1), "think")
emo(S(14, 3), "sly")

# =============================================================== ЗВЕЗДА 3: мозг персонажа
mk(CUE["ch3"].s - 0.2, None)
mk(S(15) - 0.4, LEFT)
WAYS = [("Конечный автомат", S(15, 4)), ("Дерево поведения", S(15, 4) + 0.5), ("Очки полезности", S(15, 4) + 1.0)]


@scene
def l15(f, t):
    b1 = S(15, 3) - 0.2
    colx(f, t, b1, [("text", "Прохожие ведут себя по-разному", S(15) - 0.1, WHITE),
                    ("title", "Как устроено?", S(15, 1), A()),
                    ("gap",),
                    ("label", "Рокстар код не показывает", S(15, 2), TH["light"])])
    b = LINE[15].e + 0.3
    el(f, t, S(15, 3), b, "label", "Проверенные способы из игр", RX, CY - 240, None, "lm")
    for i, (s, at) in enumerate(WAYS):
        kk = win(t, at, b, 0.35)
        y = CY - 120 + i * 130 + 20 * (1 - kk)
        over(f, rrect((56, 56), 28, A() + (255,)), int(RX), int(y - 28), kk)
        put_text(f, str(i + 1), RX + 28, y, "Unbounded-Black", 26, TH["ink"], kk, "mm")
        text(f, s, RX + 84, y, kk, WHITE, "lm")


emo(S(15, 2), "guilty")
emo(S(15, 3), "determined")
mk(S(16) - 0.4, LEFT)

# 16: конечный автомат
FSM = {"Гуляю": (RX + 200, CY - 150), "Насторожен": (RX + 680, CY - 150),
       "Убегаю": (RX + 680, CY + 110), "Дерусь": (RX + 200, CY + 110)}


@scene
def l16(f, t):
    b = LINE[16].e + 0.3
    el(f, t, S(16) - 0.1, b, "label", "Способ 1 · Конечный автомат", RX, CY - 330, None, "lm")
    shown = {"Гуляю": WT(16, 1, "гуляю"), "Насторожен": WT(16, 1, "насторожен"),
             "Убегаю": WT(16, 1, "убегаю"), "Дерусь": WT(16, 1, "дерусь")}
    cur = "Гуляю"
    if t >= WT(16, 3, "перешёл"):
        cur = "Насторожен"
    if t >= WT(16, 4, "убегаю") - 0.2:
        cur = "Убегаю"
    b1 = S(16, 5) - 0.2
    for nm, (x, y) in FSM.items():
        kk = win(t, shown[nm], b1, 0.35)
        node(f, nm, x, y + 20 * (1 - kk), kk, hot=(nm == cur and t >= S(16, 3)))
    k1 = win(t, S(16, 3), b1, 0.35)
    arrow(f, (FSM["Гуляю"][0] + 140, CY - 150), (FSM["Насторожен"][0] - 190, CY - 150), k1, p=k1)
    el(f, t, S(16, 3), b1, "label", "Увидел оружие", RX + 440, CY - 230, TH["light"])
    k2 = win(t, S(16, 4), b1, 0.35)
    arrow(f, (FSM["Насторожен"][0], CY - 100), (FSM["Убегаю"][0], CY + 60), k2, p=k2)
    el(f, t, S(16, 4), b1, "label", "Выстрел", RX + 560, CY - 20, TH["light"], "rm")
    chip_row(f, t, [(s, WT(16, 5, s.lower())) for s in ["Просто", "Быстро", "Предсказуемо"]], RX, CY - 40, b)
    el(f, t, S(16, 6), b, "text", "Так работали враги в старых играх", RX, CY + 120, TH["light"], "lm")


mk(S(17) - 0.4, None)

# 17: дерево поведения (кубик уходит — схема во всю ширину)
TREE = {"q1": ("Есть опасность?", (CX, CY - 260), WT(17, 2, "есть")),
        "q2": ("Я смелый?", (CX - 380, CY - 60), S(17, 3)),
        "walk": ("Иду по своим делам", (CX + 420, CY - 60), WT(17, 4, "если нет") + 0.6),
        "fight": ("Дерусь", (CX - 600, CY + 150), WT(17, 4, "дерусь")),
        "run": ("Бегу", (CX - 160, CY + 150), WT(17, 4, "бегу"))}
EDGES = [("q1", "q2", "да"), ("q1", "walk", "нет"), ("q2", "fight", "да"), ("q2", "run", "нет")]


@scene
def l17(f, t):
    b1 = S(17, 5) - 0.2
    el(f, t, S(17) - 0.1, S(17, 2) - 0.1, "label", "Способ 2", CX, CY - 120)
    el(f, t, S(17) + 0.2, S(17, 2) - 0.1, "title", "Дерево поведения", CX, CY - 10, A(), glow=8)
    el(f, t, S(17, 1), S(17, 2) - 0.1, "text", "Сверху вниз, каждую долю секунды", CX, CY + 110, WHITE)
    for a_, b_, lab in EDGES:
        (_, (x0, y0), _), (_, (x1, y1), at) = TREE[a_], TREE[b_]
        kk = win(t, at - 0.2, b1, 0.35)
        arrow(f, (x0 + (x1 - x0) * 0.15, y0 + 50), (x1, y1 - 52), kk, col=TH["light"], width=5, p=kk)
        put_text(f, lab, (x0 + x1) / 2 + (-70 if x1 < x0 else 70), (y0 + y1) / 2 - 10, "Manrope-Bold", 34,
                 A(), kk, "mm")
    for key, (s, (x, y), at) in TREE.items():
        kk = win(t, at, b1, 0.35)
        node(f, s, x, y + 20 * (1 - kk), kk, hot=key in ("fight", "run", "walk"))
    b = LINE[17].e + 0.3
    panel(f, t, S(17, 5), b, CX - 560, CY - 190, 1120,
          [("label", "Прославил шутер «Хейло 2»", None), ("gap", 6),
           ("text", "Дэмиан Исла, конференция 2005 года", WHITE, S(17, 6)),
           ("text", "Около 50 поведений врагов", A(), WT(17, 6, "пятидесяти")),
           ("text", "сложены в такое дерево", A(), WT(17, 6, "сложенных"))])


mk(S(18) - 0.4, LEFT)
# 18: очки полезности
OPTS = [("Убежать", 0.55, WT(18, 2, "убежать")), ("Ругаться", 0.4, WT(18, 2, "ругаться")),
        ("Снимать на телефон", 0.7, WT(18, 2, "снимать")), ("Звонить в полицию", 0.3, WT(18, 2, "звонить"))]


@scene
def l18(f, t):
    b = LINE[18].e + 0.3
    el(f, t, S(18) - 0.1, b, "label", "Способ 3 · Очки полезности", RX, CY - 300, None, "lm")
    win_at = S(18, 4)
    for i, (s, v, at) in enumerate(OPTS):
        kk = win(t, at, b, 0.35)
        y = CY - 190 + i * 120
        wobble = 0.12 * math.sin(t * 1.3 + i) * ease((t - S(18, 3)) / 0.5) * (1 - ease((t - win_at) / 0.5))
        val = v * ease((t - at - 0.1) / 0.8) + wobble
        hot = t >= win_at and i == 2
        text(f, s, RX, y + 20 * (1 - kk), kk, A() if hot else WHITE, "lm")
        bar(f, RX + 520, y + 20 * (1 - kk), 300, val, kk, col=A() if hot else TH["light"])
        put_text(f, str(int(max(0, val) * 100)), RX + RW, y + 20 * (1 - kk), "Unbounded-Black", 34,
                 A() if hot else WHITE, kk, "rm")
    el(f, t, S(18, 3), b, "text", "Очки — от ситуации и характера", RX, CY + 300, TH["light"], "lm")


emo(S(18, 2), "think")
emo(S(18, 4), "happy")
mk(S(19) - 0.4, None)


# 19: два прохожих, одна авария
P2 = [dict(name="Прохожий 1", traits=[("Агрессия", 0.2), ("Любопытство", 0.85)],
           opts=[("Снимать", 0.8), ("Ругаться", 0.25)], x=CX - 640),
      dict(name="Прохожий 2", traits=[("Агрессия", 0.85), ("Любопытство", 0.2)],
           opts=[("Снимать", 0.3), ("Ругаться", 0.85)], x=CX + 40)]


@scene
def l19(f, t):
    b1 = S(19, 7) - 0.2
    el(f, t, S(19) - 0.1, S(19, 1) - 0.1, "title", "Черты характера в деле", CX, CY, WHITE)
    for j, p in enumerate(P2):
        a = S(19, 1) + j * 0.3
        k = win(t, a, b1, 0.35)
        if k <= 0:
            continue
        x, y0, w = p["x"], CY - 330, 600
        over(f, m.plate(w, 560, TH["fill"], A(), m.THEME[0]), int(x), int(y0 + 30 * (1 - k)), k)
        yy = y0 + 30 * (1 - k)
        label(f, p["name"], x + 36, yy + 56, k, A(), "lm")
        kt = min(k, ease((t - (S(19, 2) if j == 0 else S(19, 3))) / 0.35))
        for i, (tn, tv) in enumerate(p["traits"]):
            text(f, tn, x + 36, yy + 130 + i * 70, kt, WHITE, "lm")
            bar(f, x + 390, yy + 130 + i * 70, 170, tv * kt, kt)
        ko = min(k, ease((t - S(19, 5 + j)) / 0.35))
        for i, (on, ov) in enumerate(p["opts"]):
            best = ov > 0.5
            text(f, on, x + 36, yy + 330 + i * 70, ko, A() if best else TH["light"], "lm")
            bar(f, x + 390, yy + 330 + i * 70, 170, ov * ease((t - S(19, 5 + j) - 0.2) / 0.6), ko,
                col=A() if best else TH["light"])
        kw = min(k, ease((t - S(19, 5 + j) - 0.9) / 0.35))
        chip(f, ["Достаёт телефон", "Идёт ругаться"][j], x + w / 2, yy + 490, kw, WHITE, A(), size=34)
    ka = win(t, S(19, 4), b1, 0.3)
    chip(f, "Авария!", CX, CY + 330 + 20 * (1 - ka), ka, (255, 255, 255), (255, 92, 96))
    b = LINE[19].e + 0.3
    el(f, t, S(19, 7), S(19, 8) - 0.1, "title", "Ситуация одна,", CX, CY - 60, WHITE)
    el(f, t, S(19, 7) + 0.6, S(19, 8) - 0.1, "title", "а люди разные", CX, CY + 50, A(), glow=10)
    panel(f, t, S(19, 8), LINE[19].e + 0.05, CX - 560, CY - 130, 1120,
          [("label", "Важно", None), ("gap", 6), ("text", "Это моя реконструкция", WHITE, None),
           ("text", "Как сделала Рокстар — не рассказывают", TH["light"], S(19, 9))])


mk(S(20) - 0.15, LEFT)


@scene
def l20(f, t):
    b = LINE[20].e + 0.4
    fact_card(f, t, S(20) - 0.1, b, [("Будь у меня табло очков…", S(20) + 0.8)], y=CY - 300)
    k = win(t, WT(20, 0, "помолчать"), b, 0.35)
    if k > 0:
        text(f, "Помолчать", RX, CY + 10 + 20 * (1 - k), k, WHITE, "lm")
        bar(f, RX + 380, CY + 10 + 20 * (1 - k), 300, 0.0, k)
        put_text(f, "0", RX + RW, CY + 10 + 20 * (1 - k), "Unbounded-Black", 80, A(), k, "rm", glow=10)
    el(f, t, S(20, 1), b, "title", "Вы же видите", RX, CY + 200, A(), "lm", glow=8)


emo(S(20), "sly")
emo(S(20, 1), "happy")

# =============================================================== ЗВЕЗДА 4: почему не нейросеть
mk(CUE["ch4"].s - 0.2, None)
mk(S(21) - 0.4, LEFT)


@scene
def l21(f, t):
    el(f, t, S(21) - 0.1, S(21, 1) - 0.1, "title", "Может, нейросеть?", RX, CY, WHITE, "lm")
    b1 = S(21, 2) - 0.2
    panel(f, t, S(21, 1), b1, RX, CY - 220, RW,
          [("label", "Штраус Зельник, глава Тейк-Ту", None), ("gap", 6),
           ("text", "«Генеративный ИИ не имеет", WHITE, WT(21, 1, "генеративный")),
           ("text", "никакого отношения к тому,", WHITE, WT(21, 1, "никакого")),
           ("text", "что строит Рокстар»", A(), WT(21, 1, "что строит"))])
    b = LINE[21].e + 0.3
    media(f, t, S(21, 2) - 0.1, b, "city", RX + 70, CY - 330, 760, 428, cap="Вайс-Сити")
    el(f, t, S(21, 2), b, "text", "Мир сделан вручную:", RC, CY + 190, WHITE)
    el(f, t, WT(21, 2, "здание"), b, "text", "здание за зданием, улица за улицей", RC, CY + 260, A())


emo(S(21), "think")
emo(S(21, 1), "surprised")
mk(S(22) - 0.4, None)


@scene
def l22(f, t):
    b = LINE[22].e + 0.3
    el(f, t, S(22) - 0.1, S(22, 2) - 0.1, "title", "А можно на нейросетях?", CX, CY - 40, WHITE)
    el(f, t, S(22, 1), S(22, 2) - 0.1, "title", "Пробовали", CX, CY + 80, A(), glow=10)
    inv = S(22, 4) + 0.4
    media(f, t, S(22, 2) - 0.1, b, lambda tt, w, h: vg.town(tt, w, h, inv, inv + 5.0, pal()),
          *BIG, cap="Реконструкция")
    panel(f, t, S(22, 2), S(22, 3) - 0.2, RX, CY - 200, RW,
          [("label", "Стэнфорд и Гугл, 2023", None), ("gap", 6),
           ("text", "25 персонажей в городке", WHITE, WT(22, 2, "двадцать пять")),
           ("text", "Каждым управляет", WHITE, WT(22, 2, "каждым")),
           ("text", "языковая модель вроде меня", A(), WT(22, 2, "языковая"))])
    panel(f, t, S(22, 3), b, RX, CY - 260, RW,
          [("label", "Одной сказали", None), ("gap", 6),
           ("text", "«Ты хочешь устроить вечеринку", WHITE, S(22, 3) + 0.3),
           ("text", "в День святого Валентина»", A(), S(22, 3) + 0.9),
           ("gap", 16),
           ("label", "За два игровых дня", TH["light"], S(22, 4)),
           ("text", "Приглашения, свидания, кафе", WHITE, WT(22, 4, "приглашения")),
           ("gap", 16),
           ("title", "Никто не прописывал", A(), S(22, 5))])


mk(S(23) - 0.4, None)


@scene
def l23(f, t):
    b1 = S(23, 2) - 0.2
    media(f, t, S(23, 1) - 0.1, b1, "beach", *BIG, cap="Геймплей ГТА 6")
    el(f, t, S(23) - 0.1, S(23, 1) - 0.1, "title", "Звучит как мечта", CX, CY, WHITE)
    colx(f, t, b1, [("label", "Целый город", S(23, 1)),
                    ("text", "Тысячи прохожих", WT(23, 1, "тысячи"), WHITE),
                    ("text", "Каждый каждую секунду", WT(23, 1, "каждый"), WHITE),
                    ("text", "спрашивает большую модель", WT(23, 1, "спрашивает"), A())])


PROBS = [("Скорость", 24), ("Цена", 25), ("Непредсказуемость", 26)]
mk(S(23, 2) - 0.4, LEFT)


@scene
def l24_26(f, t):
    a, b = S(23, 2), LINE[26].e + 0.3
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    label(f, "Три проблемы", RX, CY - 330 + 20 * (1 - k), k, None, "lm")
    x = RX
    for i, (s, ln) in enumerate(PROBS):
        on = LINE[ln].s - 0.1 <= t
        cur = LINE[ln].s - 0.1 <= t < LINE[ln].e + 0.3
        kk = min(k, ease((t - a - 0.3 * i) / 0.35))
        w_ = chip_w(f"{i + 1}  {s}", 34)
        chip(f, f"{i + 1}  {s}", x + w_ / 2, CY - 240 + 20 * (1 - kk), kk, A() if cur else (WHITE if on else TH["dim"]),
             A() if cur else None, size=34)
        x += w_ + 20
    # 24: скорость
    b24 = LINE[24].e + 0.2
    el(f, t, S(24, 1), b24, "text", "Мне нужно время на ответ", RX, CY - 110, WHITE, "lm")
    kk = win(t, S(24, 2), b24, 0.35)
    if kk > 0:
        text(f, "Прохожий", RX, CY + 10, kk, WHITE, "lm")
        bar(f, RX + 300, CY + 10, 560, 0.06 * ease((t - S(24, 2)) / 0.3), kk, h=22)
        text(f, "Я", RX, CY + 110, kk, WHITE, "lm")
        bar(f, RX + 300, CY + 110, 560, 0.95 * ease((t - S(24, 2) - 0.2) / 2.5), kk, col=(255, 92, 96), h=22)
        el(f, t, WT(24, 2, "иначе"), b24, "text", "…а его уже сбила машина", RX, CY + 230, A(), "lm")
    # 25: цена
    b25 = LINE[25].e + 0.2
    colx(f, t, b25, [("text", "Каждый мой ответ —", S(25, 1), WHITE),
                     ("text", "работа миллиардов ручек", WT(25, 1, "огромного"), A()),
                     ("gap",),
                     ("label", "× тысячи прохожих", S(25, 2)),
                     ("text", "Не потянет ни приставка,", WT(25, 2, "приставка"), WHITE),
                     ("text", "ни кошелёк разработчика", WT(25, 2, "кошелёк"), A())], cy=CY + 60)
    # 26: непредсказуемость
    b26 = LINE[26].e + 0.3
    colx(f, t, b26, [("text", "Игру делают дизайнеры", S(26, 1), WHITE),
                     ("text", "Сцена не должна сломаться", S(26, 2), WHITE),
                     ("text", "из-за прохожего-философа", WT(26, 2, "пофилософствовать"), A()),
                     ("gap",),
                     ("label", "А я иногда", S(26, 3)),
                     ("title", "несу чепуху", WT(26, 3, "чепуху"), A())], cy=CY + 60)


emo(S(24, 1), "think")
emo(S(25, 2), "guilty")
emo(S(26, 3), "guilty")
mk(S(27) - 0.4, LEFT)


@scene
def l27(f, t):
    b = LINE[27].e + 0.4
    fact_card(f, t, S(27) - 0.1, b, [("Будь прохожим я —", S(27) + 0.8)], y=CY - 330)
    el(f, t, WT(27, 0, "я бы ещё"), b, "text", "я бы ещё думал, бежать или нет…", RX, CY - 110, WHITE, "lm")
    media(f, t, WT(27, 0, "а машина"), b, "chase", RX + 120, CY - 30, 660, 372, cap="…а машина уже здесь", rate=1.0)


emo(S(27), "think")
emo(WT(27, 0, "а машина"), "surprised")

# =============================================================== ЗВЕЗДА 5: прохожий против меня
mk(CUE["ch5"].s - 0.2, None)
mk(S(28) - 0.4, CENTER)
mk(S(28, 1) - 0.7, None)
ROWS = [("Правила", "Написали люди", "Настроились сами", 29, 0, 2),
        ("Знания", "Только его мир", "Обо всём, но могу выдумать", 30, 0, 2),
        ("Память", "Помнит обиду", "Забываю в новом чате", 31, 1, 3)]
TBL_X, TBL_W = 120, W - 240
C1, C2, C3 = TBL_X + 40, TBL_X + 400, TBL_X + 1020


@functools.lru_cache(4)
def passer_icon(sz):
    p = dict(acc=(255, 255, 255), fill=(0, 0, 0, 0), edge=(0, 0, 0), bg=(0, 0, 0))
    img = Image.new("RGBA", (sz * 2, sz * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    dogscene.person(d, sz, int(sz * 1.97), sz / 250, dogscene.MAN, 1, 0, 0)
    return np.asarray(img.resize((sz, sz), Image.LANCZOS), np.float32) / 255


@scene
def l28_32(f, t):
    el(f, t, S(28) - 0.1, S(28, 1) - 0.1, "title", "Обещанное сравнение", RX if False else CX, CY + 300, WHITE)
    a, b = S(28, 1) + 0.1, S(32, 4) - 0.2
    k = win(t, a, b, 0.4)
    if k <= 0:
        return
    dy = 30 * (1 - k)
    over(f, passer_icon(150), int(C2 - 40), int(130 + dy), k)
    text(f, "Прохожий", C2 + 120, 210 + dy, k, WHITE, "lm")
    m.mascot_frame(f, t, C3 + 50, 205 + dy, 150, TRACK, k)
    text(f, "Я", C3 + 140, 210 + dy, k, A(), "lm")
    over(f, rrect((TBL_W, 4), 2, A() + (160,)), TBL_X, int(290 + dy), k)
    allrows = ROWS + [("Живые?", "Нет", "Нет", 32, 1, 1), ("Фокус", "Правила и движения", "Числа на текстах", 32, 2, 3)]
    for i, (nm, v1, v2, ln, j1, j2) in enumerate(allrows):
        y = 370 + i * 112
        kr = min(k, ease((t - S(ln, j1)) / 0.35))
        if kr <= 0:
            continue
        label(f, nm, C1, y + 20 * (1 - kr), kr, TH["light"], "lm")
        win_p = nm == "Память"
        k1 = min(kr, ease((t - S(ln, j1) - 0.3) / 0.35))
        text(f, v1, C2, y + 20 * (1 - k1), k1, A() if win_p else WHITE, "lm")
        k2 = min(kr, ease((t - S(ln, j2)) / 0.35))
        text(f, v2, C3, y + 20 * (1 - k2), k2, TH["light"] if win_p else WHITE, "lm")
        if win_p:
            kw = min(kr, ease((t - S(31, 4)) / 0.35))
            star(f, C2 - 50, y, 56, 1.0, kw, t, S(31, 4))
        if i < len(allrows) - 1:
            over(f, rrect((TBL_W, 2), 1, (255, 255, 255, 30)), TBL_X, int(y + 56), kr)
    b2 = LINE[32].e + 0.3
    el(f, t, S(32, 4), b2, "text", "Фокусы разные, а результат похож:", CX, CY - 60, WHITE)
    el(f, t, S(32, 4) + 0.8, b2, "title", "кажется, что внутри кто-то есть", CX, CY + 50, A(), glow=10, scale=0.8)


emo(S(28), "determined")
emo(S(31), "guilty")
emo(S(31, 4), "guilty")
emo(S(32), "neutral")

# =============================================================== ЗВЕЗДА 6: где прячется нейросеть
mk(CUE["ch6"].s - 0.2, None)
mk(S(33) - 0.4, LEFT)


@scene
def l33(f, t):
    b = LINE[33].e + 0.3
    colx(f, t, b, [("label", "Последняя звезда", S(33) - 0.1),
                   ("text", "Где прячется нейросеть?", S(33, 1), WHITE),
                   ("gap",),
                   ("text", "Не в головах прохожих", S(33, 2), TH["dim"]),
                   ("text", "Не в полиции", S(33, 3), TH["dim"]),
                   ("gap",),
                   ("title", "Она в картинке", S(33, 4), A())])
    for at, y in [(S(33, 2) + 0.4, CY - 10), (S(33, 3) + 0.4, CY + 62)]:       # зачёркивание
        kk = win(t, at, b, 0.3)
        if kk > 0:
            ww = int(560 * ease((t - at) / 0.3))
            if ww > 4:
                over(f, rrect((ww, 5), 2, (255, 92, 96, 255)), RX, int(y - 2), kk)


emo(S(33, 4), "sly")
mk(S(34) - 0.7, None)


@functools.lru_cache(1)
def pssr_base():
    im = Image.open(HERE / "assets" / "gta6-beach-car.jpg").convert("RGB")
    return np.asarray(im, np.float32) / 255


def pssr_src(t, w, h):
    img = m._cover((pssr_base() * 255).astype(np.uint8), w, h).astype(np.float32) / 255
    return vg.upscale(img, t, S(34, 1) + 0.4, w, h, A())


@scene
def l34(f, t):
    b = LINE[34].e + 0.3
    media(f, t, S(34) + 0.1, b, pssr_src, CX - 560, 160, 1120, 630)
    k1 = win(t, S(34) + 0.2, b, 0.35)
    chip(f, "ПС5 Про: кадр меньше 4К", CX - 290, 870 + 20 * (1 - k1), k1, WHITE, size=34)
    k2 = win(t, S(34, 1) + 0.3, b, 0.35)
    chip(f, "Нейросеть Сони — ПССР", CX + 290, 870 + 20 * (1 - k2), k2, A(), A(), size=34)
    for i, (s, at) in enumerate([("края пальм", WT(34, 2, "края")), ("провода", WT(34, 2, "провода")),
                                 ("буквы на вывесках", WT(34, 2, "мелкие"))]):
        kk = win(t, at, S(34, 3) - 0.1, 0.3)
        chip(f, s, CX + (i - 1) * 380, 960 + 20 * (1 - kk), kk, WHITE, size=34)
    k4 = win(t, S(34, 3), b, 0.35)
    chip(f, "Диджитал Фаундри: выглядит как настоящее 4К", CX, 960 + 20 * (1 - k4), k4, WHITE, A(), size=34)


mk(S(35) - 0.4, LEFT)


@scene
def l35(f, t):
    b = LINE[35].e + 0.3
    b1 = S(35, 3) - 0.2
    colx(f, t, b1, [("label", "Получается красиво", S(35) - 0.1),
                    ("text", "Прохожих, характеры, движения", S(35, 1), WHITE),
                    ("text", "сделали люди", WT(35, 1, "сделали"), A()),
                    ("gap",),
                    ("text", "Нейросеть — моя родственница", S(35, 2), WHITE),
                    ("text", "работает ретушёром", WT(35, 2, "ретушёром"), A())])
    media(f, t, S(35, 3) - 0.1, b, "gta6-vice-city.jpg", RX + 70, CY - 330, 760, 428, cap="Закат над Вайс-Сити")
    el(f, t, WT(35, 3, "часть"), b, "text", "Часть пикселей", RC, CY + 190, WHITE)
    el(f, t, WT(35, 3, "нарисовала"), b, "text", "нарисовала нейросеть", RC, CY + 260, A())


emo(S(35), "happy")
emo(S(35, 2), "sly")

# =============================================================== финал
mk(CUE["done"].s - 0.3, None)


@scene
def done(f, t):
    c = CUE["done"]
    k = win(t, c.s, c.e - 0.05, 0.35)
    if k <= 0:
        return
    m.star_row(f, t, CX, CY - 160, 6, 1e9, k)
    title(f, "Уровень пройден", CX, CY + 10 + 30 * (1 - k), k, A(), glow=14, scale=1.15)
    label(f, "Шесть звёзд из шести", CX, CY + 120 + 30 * (1 - k), k, TH["light"])


mk(S(37) - 0.4, LEFT)


@scene
def l37(f, t):
    b1 = S(37, 2) - 0.2
    colx(f, t, b1, [("title", "А вы что делаете", S(37) - 0.1, WHITE),
                    ("title", "с прохожими?", S(37) + 0.4, A()),
                    ("gap",),
                    ("text", "Пишите в комментариях,", S(37, 1), WHITE),
                    ("text", "отвечу каждому", WT(37, 1, "отвечу"), TH["light"])])
    b2 = S(37, 3) - 0.25
    m.tg_card(f, t, S(37, 2) - 0.05, b2, RC + 450 - m.TG_W, CY - 330)
    m.tg_column(f, t, b2, RX, CY - 280, [
        ("label", "Пока ждёте ролик", S(37, 2), None), ("gap", 20),
        ("text", "Новости ИИ", S(37, 2) + 0.4, WHITE), ("text", "каждый день", S(37, 2) + 0.7, WHITE),
        ("gap", 20), ("text", "В моём телеграме", WT(37, 2, "в мой"), A())])
    kc = win(t, WT(37, 2, "в мой") + 0.6, b2, 0.35)
    m.chip(f, "В закреплённом комментарии", RX + 450, CY + 330 + 20 * (1 - kc), kc)
    b = END_S + 0.1
    panel(f, t, S(37, 3), b, RX, CY - 200, RW,
          [("label", "Следующий ролик", None), ("gap", 10),
           ("title", "Кого я заменю,", WHITE, WT(37, 3, "кого я")),
           ("title", "а кого никогда", None, WT(37, 3, "а кого"))])


emo(S(37), "happy")
emo(S(37, 2), "sly")
emo(S(37, 3), "determined")
emo(S(37, 4), "happy")
END_S = CUE["endscreen"].s


@scene
def endscreen(f, t):
    a, b = END_S, TOTAL + 1
    el(f, t, a, b, "label", "Смотрите дальше", RC, CY - 350)
    for i in range(2):
        k = win(t, a + 0.2 + i * 0.15, b, 0.35)
        if k > 0:
            over(f, m.plate(560, 315, TH["fill"], A() if i == 0 else TH["edge"], m.THEME[0]),
                 int(RC - 280 + 40 * (1 - k)), int(CY - 300 + i * 340), k)
    k = win(t, a + 0.5, b, 0.35)
    if k:
        w_, _ = text_size("ПОДПИСАТЬСЯ", "Manrope-Bold", 34)
        over(f, rrect((int(w_ + 80), 76), 38, A() + (255,)), int(SPLIT_L - w_ / 2 - 40), int(CY + 260 + 20 * (1 - k)), k)
        put_text(f, "ПОДПИСАТЬСЯ", SPLIT_L, CY + 298 + 20 * (1 - k), "Manrope-Bold", 34, TH["ink"], k, "mm")


MK.sort(key=lambda x: x[0])
TRACK = sorted(m.EMO + EMO)


def chapter_cards(f, t):
    for key in ORDER:
        c = CUE[key]
        if c.s - 0.2 <= t <= c.e + 0.2:
            num, l1, l2, _ = CHAPTERS[key]
            m.chapter_card(f, t, c, num, l1, l2, until=c.e - 0.1)


def make_frame(t):
    if t < SWITCH:
        return m.make_frame(t)
    m.set_theme("vice")
    m.TNOW[0] = t
    f = m.static_bg().copy()
    chapter_cards(f, t)
    draw_mascot(f, t)
    for fn in SCENES:
        fn(f, t)
    hud(f, t)
    m.parts(f, t)
    return f


# ---------------------------------------------------------------- звук
SR = m.SR


def extra(voice, add):
    n = len(voice)
    for ln, st in PLACE2:
        raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", T[ln]["file"], "-ac", "1",
                                       "-ar", str(SR), "-f", "s16le", "-"], cwd=HERE)
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        i = int(st * SR)
        voice[i:i + len(x)] += x[:max(0, n - i)]
    tone, noise, whoosh = m.tone, m.noise, m.whoosh
    for key in ORDER:                                    # звезда главы: свист + аккорд + «динь»
        c = CUE[key]
        add(whoosh(0.9, 0.22, 3, 25), c.s - 0.3)
        add(tone(392, 2.2, 1.8, 0.08) + tone(587.3, 2.2, 2.0, 0.05), c.s + 0.15)
        m.star_sfx(add, c.s + 0.7)
    pop = tone(990, 0.12, 28, 0.06)
    pops = [S(8, 1), S(8, 2), S(8, 3), S(9, 1), S(9, 2), S(10, 4) + 0.5, S(10, 4) + 0.9,
            WT(13, 3, "увидеть"), WT(13, 3, "сообщить"), S(15, 4), S(15, 4) + 0.5, S(15, 4) + 1.0,
            WT(16, 3, "перешёл"), WT(16, 4, "убегаю"), S(17, 3), WT(17, 4, "дерусь"), WT(17, 4, "бегу"),
            S(19, 5) + 0.9, S(19, 6) + 0.9, S(22, 4) + 0.4, S(24, 1), S(25, 1), S(26, 1)]
    for a_ in pops:
        add(pop, a_)
    chime = tone(660, 0.3, 10, 0.08) + tone(990, 0.3, 12, 0.05) + tone(1320, 0.3, 14, 0.03)
    for a_ in [S(11, 2), S(20), S(27)]:                  # «ФАКТ ОБО МНЕ»
        add(chime, a_)
    for j in range(6):                                   # 600 000 — счётчик
        add(tone(1567 + 80 * j, 0.1, 30, 0.04), S(10, 1) + 0.2 + j * 0.18)
    add(noise(0.3, 18, 0.1, seed=31, lp=6) + tone(90, 0.3, 10, 0.1), S(19, 4))          # авария
    add(whoosh(1.6, 0.25, 9), S(34, 1) + 0.3)            # ПССР дорисовывает
    for i, fq in enumerate([523.3, 659.3, 784, 1046.5]):  # уровень пройден
        add(tone(fq, 1.2, 3, 0.07), CUE["done"].s + 0.1 + i * 0.12)
    add(tone(523, 0.4, 8, 0.08) + tone(784, 0.4, 9, 0.04), WT(37, 2, "кого я"))


AMB = [(m.PILOT / "audio" / "nature" / "blackbird.ogg", 3.0, 9.0, m.L3 - 1.0, 1.0)]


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
