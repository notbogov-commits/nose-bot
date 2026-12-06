"""Ролик 05 «Неделя, когда ИИ вскрыл замок интернета» целиком: первая минута (build_min1) + блоки 1–5, сейф, финал.

Запуск: python3 -c "import build_full as b; b.build()"   → звук render/full_mix.wav, full_voice.wav
        ../tools/render.sh                               → render/full.mp4
        python3 build_full.py stills t…                  → render/still_*.jpg

Монтаж для зрителя с СДВГ: каждое предложение — новая картинка (фото с Викисклада, плашка, число, кубик).
Правила: три стиля текста, всё в плашках, без наложений, что появилось — уходит тем же движением,
паузы только между блоками.
"""
import sys, math, pathlib, subprocess, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import build_min1 as m  # noqa: E402
from engine import *  # noqa
import engine as en  # noqa: E402
import broll  # noqa: E402

label, text, title, panel, chip, chip_w = m.label, m.text, m.title, m.panel, m.chip, m.chip_w
A, TH = m.A, m.TH
T, CL, OUT = m.T, m.CL, m.OUT
RX, RW = SPLIT_X, SPLIT_W
ASSETS = HERE / "assets"
LIGHT = TH["light"]


def el(f, t, a, b, kind, s, x, y, col=None, anchor="mm", dy=24, fade=0.35, glow=0, scale=1.0):
    """Как m.el, но заголовок сам ужимается, чтобы не вылезти за поле кадра."""
    if kind == "title":
        w_ = text_size(s, "Unbounded-Black", 80)[0] * scale
        maxw = (W - MARGIN - x) if anchor[0] == "l" else 2 * min(x - MARGIN, W - MARGIN - x)
        if w_ > maxw:
            scale *= maxw / w_
    return m.el(f, t, a, b, kind, s, x, y, col, anchor, dy, fade, glow, scale)


# ---------------------------------------------------------------- монтажный лист после первой минуты
T0 = m.LINE[6].e + 0.3
SEQ2 = [7, 0.3, 8, 0.3, 9, 0.3, 10, 0.3, 11, 0.3, 12, 0.9, ("b2", 2.6),
        13, 0.3, 14, 0.3, 15, 0.3, 16, 0.3, 17, 0.3, 18, 0.3, 19, 0.3, 20, 0.9, ("safe1", 3.0),
        21, 0.3, 22, 0.3, 23, 0.3, 24, 0.3, 25, 0.9, ("b3", 2.6),
        26, 0.3, 27, 0.3, 28, 0.3, 29, 0.3, 30, 0.9, ("b4", 2.6),
        31, 0.3, 32, 0.3, 33, 0.3, 34, 0.9, ("b5", 2.6),
        35, 0.3, 36, 0.9, ("safe2", 3.0),
        37, 0.3, 38, 0.3, 39, 0.3, 40, 0.3, 41, 0.9, 42, 0.4, 43, 0.3, ("endscreen", 10.0)]

LINE, CUE, PLACE2 = dict(m.LINE), dict(m.C), []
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
SWITCH = m.C["b1"].s                      # до этого момента кадр рисует build_min1


def S(ln, j=0):
    return LINE[ln].s + CL[ln][j][1]


def E(ln, j=-1):
    return LINE[ln].s + CL[ln][j][2]


def NX(ln, j):
    """Конец предложения j = начало следующего (или конец строки)."""
    return S(ln, j + 1) - 0.05 if j + 1 < len(CL[ln]) else E(ln) + 0.25


def WT(ln, j, word):
    s, a, b = CL[ln][j]
    i = s.lower().find(word.lower())
    assert i >= 0, (ln, j, word)
    return LINE[ln].s + a + (b - a) * i / max(1, len(s))


# ---------------------------------------------------------------- блоки, HUD, бегущая строка
BLK = [  # (номер, имя, начало, конец, бегущая строка)
    (1, "Деньги", m.C["b1"].e - 0.2, CUE["b2"].s - 0.1,
     "Оупен Эй-Ай · Амазон Эрго · открытые модели · Нвидиа · вычисления на орбите"),
    (2, "Мошенники и фейки", CUE["b2"].e - 0.2, CUE["safe1"].s - 0.1,
     "ДорДэш · Еврокомиссия · Инстаграм · медведь-фейк · несуществующая камера"),
    (0, "Главная новость · часть 1", CUE["safe1"].e - 0.2, CUE["b3"].s - 0.1,
     "Антропик · АНБ США · заявление восьми компаний"),
    (3, "Игры", CUE["b3"].e - 0.2, CUE["b4"].s - 0.1,
     "Стим · Гугл Пиллоуфорт · ПлейСтейшн 5 · Твич"),
    (4, "Странное", CUE["b4"].e - 0.2, CUE["b5"].s - 0.1,
     "ИИ-игрушки · кнопка Капс Лок · опрос Гэллап"),
    (5, "Хорошее", CUE["b5"].e - 0.2, CUE["safe2"].s - 0.1, "Нейросеть нашла поломку машины по звуку"),
    (6, "Главная новость · часть 2", CUE["safe2"].e - 0.2, E(41) + 0.6,
     "Биткоин · браузер Хром · что делать вам"),
]
m.B1_LEN = BLK[0][3] - BLK[0][2]
DONE = {1: 0, 2: 1, 0: 2, 3: 2, 4: 3, 5: 4, 6: 5}


def hud(f, t):
    for num, name, a, b, tick in BLK:
        k = win(t, a, b, 0.45)
        if k <= 0:
            continue
        dx = -20 * (1 - k)
        if num in (0, 6):
            over(f, m.safe_icon(48, 5 if num == 0 else 10), int(MARGIN + dx), 68, k)
            label(f, name, MARGIN + 64 + dx, 92, k, YELLOW, "lm")
        else:
            over(f, m.lock_icon(48, 10, A()), int(MARGIN + dx), 68, k)
            label(f, f"Блок {num} · {name}", MARGIN + 64 + dx, 92, k, LIGHT, "lm")
        done = DONE[num] + (1 if num not in (0, 6) else 0)
        for i in range(6):
            x = W - MARGIN - 48 - (5 - i) * 58
            if i == 5:
                q = 0 if num not in (0, 6) else (5 if num == 0 else 10)
                over(f, m.safe_icon(48, q), int(x), 68, k)
            else:
                lit = i < done
                over(f, m.lock_icon(48, 10 if lit else 0, A() if lit else (110, 122, 146)), int(x), 68, k)
        # линия прогресса блока
        y = H - 64
        full = W - 2 * MARGIN
        p = min(1.0, max(0.0, (t - a) / (b - a)))
        over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
        fw = int(full * p)
        if fw > 6:
            over(f, rrect((fw, 6), 3, A() + (255,)), MARGIN, y - 3, k)
        over(f, rrect((18, 18), 9, A() + (255,)), int(MARGIN + fw - 9), y - 9, k)
        ticker(f, t, a, b, tick, k)


@functools.lru_cache(16)
def _tick_layer(s):
    s = ("   ·   ".join([s.upper()] * 3)) + "   ·   "
    w_, _ = text_size(s, "Manrope-Bold", 34)
    return s, w_


@functools.lru_cache(2)
def _tick_strip():
    g = np.zeros((60, W - 2 * MARGIN, 4), np.float32)
    g[..., :3] = np.array(BG, np.float32) / 255
    g[..., 3] = 0.72
    x = np.arange(W - 2 * MARGIN)
    edge = np.clip(np.minimum(x, W - 2 * MARGIN - x) / 80, 0, 1)
    g[..., 3] *= edge
    return g


def ticker(f, t, a, b, s, k):
    """Бегущая строка над линией прогресса: что ещё будет в блоке."""
    y = H - 128
    over(f, _tick_strip(), MARGIN, y - 30, k)
    tag = "ДАЛЕЕ"
    tw = chip_w(tag, 34)
    over(f, rrect((int(tw), 48), 24, RED + (255,)), MARGIN, y - 24, k)
    put_text(f, tag, MARGIN + tw / 2, y, "Manrope-Bold", 34, WHITE, k, "mm")
    full, w_ = _tick_layer(s)
    one = w_ / 3
    off = ((t - a) * 90) % one
    x0 = MARGIN + tw + 30
    # текст рисуем окном: только в пределах полосы
    sub = f[y - 30:y + 30, x0:W - MARGIN]
    tmp = np.zeros_like(sub)
    tmp_f = np.zeros((60, W - MARGIN - x0 + 2000, 3), np.float32)
    put_text(tmp_f, full, -off, 30, "Manrope-Bold", 34, LIGHT, 1.0, "lm")
    tmp[:] = tmp_f[:, :sub.shape[1]]
    edge = np.clip(np.minimum(np.arange(sub.shape[1]), sub.shape[1] - np.arange(sub.shape[1])) / 60, 0, 1)
    sub += tmp * (k * 0.9) * edge[None, :, None]


# ---------------------------------------------------------------- фото-фоны (Викисклад)
PHOTOS = []   # (a, b, имя, параметры)


def ph(a, b, name, **kw):
    PHOTOS.append((a, b, name, kw))


def photo_bg(f, t):
    for a, b, name, kw in PHOTOS:
        k = win(t, a - 0.3, b + 0.3, 0.5)
        if k <= 0:
            continue
        p = broll.photo(ASSETS / f"{name}.jpg", t - a, dur=b - a + 0.6, bright=kw.get("bright", 0.5),
                        zoom=kw.get("zoom", 0.10), pan=kw.get("pan", (0.03, 0.0)), focus=kw.get("focus", (0.5, 0.5)),
                        blur=1.0, sat=0.7, tint=kw.get("tint", (0.8, 0.92, 1.0)))
        p = p * broll.vignette(0.6)
        f[:] = f * (1 - k) + p * k


# ---------------------------------------------------------------- кубик
LEFT = (SPLIT_L, CY + 10, 520)
MASC = []        # (a, b, поза)
EMO = []


def masc(a, b, pose=LEFT, *emos):
    MASC.append((a, b, pose))
    for at, e in emos:
        EMO.append((at, e))


def draw_mascot(f, t):
    for a, b, pose in MASC:
        k = win(t, a, b, 0.6)
        if k <= 0.01:
            continue
        x, y, s = pose(t) if callable(pose) else pose
        m.mascot_frame(f, t, x - 220 * (1 - k), y, int(s), TRACK, k)


# ---------------------------------------------------------------- рисованные предметы
@functools.lru_cache(8)
def stamp_img(s, col, sc=1.0):
    fnt = en.font("Unbounded-Black", int(80 * sc))
    tw, th = text_size(s, "Unbounded-Black", int(80 * sc))
    pw, phh = int(tw + 120 * sc), int(th + 80 * sc)
    img = Image.new("RGBA", (pw + 80, phh + 80), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = col + (255,)
    d.rounded_rectangle([40, 40, 40 + pw, 40 + phh], int(18 * sc), outline=c, width=int(10 * sc))
    d.text((40 + pw / 2, 40 + phh / 2), s, font=fnt, fill=c, anchor="mm")
    img = img.rotate(8, resample=Image.BICUBIC, expand=True)
    return np.asarray(img, np.float32) / 255


def stamp(f, t, a, b, s, cx, cy, col=RED, sc=1.0):
    k = win(t, a, b, 0.2)
    if k <= 0:
        return
    z = 1 + 0.6 * (1 - ease_out((t - a) / 0.25))
    img = stamp_img(s, col, sc)
    if z > 1.01:
        img = cv2.resize(img, (int(img.shape[1] * z), int(img.shape[0] * z)))
    over(f, img, int(cx - img.shape[1] / 2), int(cy - img.shape[0] / 2), k)


@functools.lru_cache(8)
def key_img(size, s, col):
    ss = 2
    img = Image.new("RGBA", (size * ss, size * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, size * ss - 1, size * ss - 1], 36 * ss, fill=(52, 60, 82, 255))
    d.rounded_rectangle([14 * ss, 10 * ss, size * ss - 14 * ss, size * ss - 30 * ss], 28 * ss, fill=(30, 36, 54, 255),
                        outline=col + (255,), width=4 * ss)
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


def keycap(f, t, a, b, s, cx, cy, col, size=300):
    k = win(t, a, b, 0.3)
    if k <= 0:
        return
    yy = cy + 24 * (1 - k)
    over(f, key_img(size, s, col), int(cx - size / 2), int(yy - size / 2), k)
    put_text(f, s, cx, yy - 10, "Unbounded-Black", 48 if len(s) > 3 else 80, col, k, "mm")


def bars(f, t, a, b, x, y, rows, maxw=760):
    """Горизонтальные столбики: rows = [(подпись, значение 0..1, цвет, момент)]."""
    for i, (s, v, col, at) in enumerate(rows):
        k = win(t, at, b, 0.35)
        if k <= 0:
            continue
        yy = y + i * 150
        label(f, s, x, yy, k, LIGHT, "lm")
        w_ = int(maxw * v * ease((t - at - 0.1) / 0.9))
        if w_ > 30:
            over(f, rrect((w_, 56), 28, col + (255,)), x, int(yy + 34), k)


def spectro(f, t, a, b, x, y, w, h):
    """Спектрограмма звука: бегущие столбики, внизу сильнее (глухой гул)."""
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    over(f, m.plate(w, h, TH["fill"], TH["edge"], "orig"), x, y, k)
    n = 28
    bw = (w - 2 * 36) / n
    for i in range(n):
        ph_ = t * 3 + i * 0.7
        v = 0.25 + 0.35 * (0.5 + 0.5 * math.sin(ph_)) * (0.5 + 0.5 * math.sin(i * 1.7 + t))
        if 9 <= i <= 12:
            v = 0.75 + 0.2 * math.sin(t * 9 + i)
        hh = int((h - 72) * v)
        col = RED if 9 <= i <= 12 else A()
        over(f, rrect((max(4, int(bw - 6)), max(8, hh)), 4, col + (255,)), int(x + 36 + i * bw), int(y + h - 36 - hh), k)


def counter(f, t, a, b, at, val, s, x, y, col=YELLOW):
    """Крупное число, набегает за 1,2 с, + подпись."""
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    u = ease((t - at) / 1.2)
    label(f, s, x, y - 120 + 20 * (1 - k), k, LIGHT, "mm")
    title(f, f"×{int(round(val * u))}", x, y + 20 * (1 - k), k, col, "mm", glow=10, scale=1.6)


def foryou(f, t, a, b, s, x=RX, y=None, w=RW, head=None, vcenter=True):
    """Бирюзовая плашка «Для вас»."""
    rows = [("label", "Для вас", A())]
    if head:
        rows += [("title", head, WHITE)]
    rows += [("text", s, WHITE)]
    return panel(f, t, a, b, x, CY if y is None else y, w, rows, edge=A(), vcenter=vcenter)


def chips_v(f, t, items, x, y, b, step=112, anchor="l"):
    """Столбик чипов: items = [(текст, момент, цвет)]."""
    for i, it in enumerate(items):
        s, at = it[0], it[1]
        col = it[2] if len(it) > 2 else WHITE
        k = win(t, at, b, 0.3)
        if k <= 0:
            continue
        cx = x + chip_w(s) / 2 if anchor == "l" else x
        chip(f, s, cx, y + i * step + 16 * (1 - k), k, col)


def chips_h(f, t, items, x, y, b, gap=24, anchor="l"):
    ws = [chip_w(s) for s, *_ in items]
    if anchor == "c":
        x = x - (sum(ws) + gap * (len(ws) - 1)) / 2
    for (s, at, *c), w_ in zip(items, ws):
        k = win(t, at, b, 0.3)
        if k > 0:
            chip(f, s, x + w_ / 2, y + 20 * (1 - k), k, c[0] if c else WHITE)
        x += w_ + gap


# ---------------------------------------------------------------- сцены
SCENES = []
PUNCH2, POPS, STAMPS = [], [], []


def scene(fn):
    SCENES.append(fn)
    return fn


m.END = S(7) - 1.05         # m.openai держит кадр до m.END + 1 → уходит к началу строки 7
PL = MARGIN                 # левая колонка на фото
PW = 820
R2 = 1000                   # правая колонка на фото
R2W = W - MARGIN - R2

# ---- блок 1. Деньги ------------------------------------------------------------
L = 7
masc(S(L, 1) - 0.4, E(L) + 0.3, LEFT, (S(L, 1) - 0.4, "think"), (S(L, 2), "sly"))
PUNCH2.append(S(L, 1))


@scene
def l7(f, t):
    L = 7
    a, b = S(L) - 0.05, NX(L, 0)
    el(f, t, a, b, "label", "Главная причина · по данным газеты", CX, CY - 200)
    el(f, t, a + 0.15, b, "title", "Джи-Пи-Ти 6.2", CX, CY - 80, WHITE)
    el(f, t, WT(L, 0, "встретили"), b, "title", "встретили прохладно", CX, CY + 40, (140, 200, 255), glow=6)
    b2 = NX(L, 1)
    foryou(f, t, S(L, 1), b2, "Чат Джи-Пи-Ти работает", head="Не сломается")
    b3 = E(L) + 0.25
    el(f, t, S(L, 2), b3, "label", "Когда денег меньше плана, ищут", RX, CY - 160, None, "lm")
    chips_v(f, t, [("Рекламу", WT(L, 2, "рекламе"), YELLOW), ("Платные тарифы", WT(L, 2, "платных"), YELLOW)],
            RX, CY - 60, b3, step=120)


L = 8
ph(S(L) - 0.2, E(L) + 0.2, "amazon", pan=(0.05, 0.0))
PUNCH2 += [WT(L, 0, "впервые"), S(L, 3)]
POPS += [S(L, 1), WT(L, 1, "бесплатно"), S(L, 2)]


@scene
def l8(f, t):
    L = 8
    panel(f, t, S(L) - 0.05, NX(L, 0), PL, CY, PW,
          [("label", "Амазон · впервые", A()), ("title", "Открытая", WHITE), ("title", "нейросеть", A()),
           ("text", "В открытом доступе", LIGHT)], vcenter=True)
    b = NX(L, 1)
    panel(f, t, S(L, 1), b, PL, CY, PW,
          [("label", "Модель «Эрго»", A()), ("title", "Пишет код", WHITE)], vcenter=True)
    chips_v(f, t, [("Скачать бесплатно", WT(L, 1, "бесплатно"), YELLOW)], PL, CY + 170, b)
    b = E(L) + 0.25
    panel(f, t, S(L, 2), b, PL, CY - 40, PW,
          [("label", "Амазон о себе", A()), ("text", "Лучшая в программировании", WHITE), ("text", "Среди открытых моделей США", LIGHT)],
          vcenter=True)
    stamp(f, t, S(L, 3) + 0.2, b, "СО СЛОВ АМАЗОНА", R2 + R2W / 2 - 30, CY + 230, YELLOW, 0.6)


L = 9
PUNCH2 += [S(L, 1), S(L, 2)]


@scene
def l9(f, t):
    L = 9
    b = E(L) + 0.25
    el(f, t, S(L) - 0.05, NX(L, 0), "title", "Что такое", CX, CY - 70, WHITE)
    el(f, t, S(L) + 0.1, NX(L, 0), "title", "открытая модель?", CX, CY + 40, A(), glow=8)
    w2 = 790
    panel(f, t, S(L, 1), b, MARGIN, 200, w2,
          [("label", "Обычная нейросеть", LIGHT), ("title", "Ресторан", WHITE),
           ("text", "Вам дают только окошко чата", LIGHT)], edge=TH["edge"])
    panel(f, t, S(L, 2), b, W - MARGIN - w2, 200, w2,
          [("label", "Открытая модель", A()), ("title", "Рецепт", A()),
           ("text", "Файл можно скачать", WHITE), ("text", "И запустить у себя", WHITE)], edge=A())
    chips_h(f, t, [("Свобода полная", S(L, 3), A()), ("Готовить самому", WT(L, 3, "готовить")),
                   ("Нужна мощная видеокарта", WT(L, 3, "мощная"), YELLOW)], CX, 720, b, anchor="c")


L = 10
ph(S(L) - 0.2, NX(L, 0), "nvidia", pan=(0.04, 0.0))
ph(S(L, 1), E(L) + 0.2, "capitol", pan=(-0.03, 0.0))
PUNCH2 += [WT(L, 2, "сто тридцать"), WT(L, 3, "сто двадцать")]


@scene
def l10(f, t):
    L = 10
    panel(f, t, S(L) - 0.05, NX(L, 0), PL, CY, PW,
          [("label", "Нвидиа", A()), ("title", "Чипы для ИИ", WHITE), ("text", "Главный продавец в мире", LIGHT)],
          vcenter=True)
    panel(f, t, S(L, 1), NX(L, 1), PL, CY, PW,
          [("label", "Конгресс США · стенограмма", A()), ("title", "Допрос", WHITE),
           ("text", "Глава Нвидиа", WHITE), ("text", "Дженсен Хуанг", LIGHT)], vcenter=True)
    b = E(L) + 0.25
    counter(f, t, S(L, 2), b, WT(L, 2, "сто тридцать"), 138, "«Я не помню»", 560, CY + 20, YELLOW)
    counter(f, t, S(L, 3), b, WT(L, 3, "сто двадцать"), 122, "«Я не знаю»", W - 560, CY + 20, RED)


L = 11
masc(LINE[L].s - 0.5, E(L) + 0.3, LEFT, (LINE[L].s - 0.5, "sly"), (S(L, 1), "guilty"), (S(L, 2), "sly"))


@scene
def l11(f, t):
    L = 11
    b = E(L) + 0.25
    el(f, t, S(L) - 0.05, b, "title", "Мне бы так", RX, CY - 260, WHITE, "lm")
    panel(f, t, S(L, 1), b, RX, CY - 150, RW,
          [("label", "Когда не знаю я", LIGHT), ("text", "«Галлюцинирующая нейросеть»", RED)], edge=RED)
    panel(f, t, S(L, 2), b, RX, CY + 90, RW,
          [("label", "Когда не знает он", LIGHT), ("text", "Просто «не помню»", A())], edge=A())


L = 12
ph(S(L) - 0.2, E(L) + 0.2, "rocket", focus=(0.5, 0.4), pan=(0.0, -0.05))
masc(S(L, 2) - 0.3, E(L) + 0.4, LEFT, (S(L, 2) - 0.3, "happy"))


@scene
def l12(f, t):
    L = 12
    b = NX(L, 1)
    panel(f, t, S(L) - 0.05, b, RX, 200, RW,
          [("label", "Нвидиа + Спейс Икс", A()), ("title", "Вычисления", WHITE), ("title", "на орбите", A())])
    chips_v(f, t, [("Солнце — питание", S(L, 1), YELLOW), ("Холод — охлаждение", WT(L, 1, "холодно"), (140, 200, 255))],
            RX, 640, b, step=120)
    panel(f, t, S(L, 2), E(L) + 0.3, RX, CY, RW,
          [("label", "Мои дальние родственники", A()), ("text", "Полетят в космос раньше меня", WHITE)], vcenter=True)


# ---- блок 2. Мошенники и фейки --------------------------------------------------
L = 13
ph(S(L, 1) - 0.2, E(L) + 0.2, "courier", pan=(0.04, 0.0))
PUNCH2 += [S(L), WT(L, 1, "взломали")]
POPS += [WT(L, 2, "имена"), WT(L, 2, "телефоны"), WT(L, 2, "почта"), WT(L, 2, "адреса"), S(L, 3)]


@scene
def l13(f, t):
    L = 13
    b = NX(L, 0)
    el(f, t, S(L) - 0.05, b, "label", "Внимание", CX, CY - 120, RED)
    el(f, t, S(L) + 0.1, b, "title", "Касается вас", CX, CY, WHITE, glow=8)
    b = E(L) + 0.25
    panel(f, t, S(L, 1), b, PL, 200, PW,
          [("label", "ДорДэш · доставка еды в США", A()), ("title", "Взломан", RED),
           ("text", "В ноябре, ИИ-инструментами", WHITE),
           ("text", "Аналог Яндекс Еды", LIGHT, WT(L, 1, "аналог"))], edge=RED)
    el(f, t, S(L, 2), b, "label", "Утекли", R2, 230, RED, "lm")
    chips_v(f, t, [("Имена", WT(L, 2, "имена")), ("Телефоны", WT(L, 2, "телефоны")),
                   ("Почта", WT(L, 2, "почта")), ("Адреса", WT(L, 2, "адреса"))], R2, 320, b, step=100)
    el(f, t, S(L, 3), b, "label", "Не утекли", R2 + 360, 230, A(), "lm")
    chips_v(f, t, [("Пароли", WT(L, 3, "пароли"), A()), ("Карты", WT(L, 3, "карт"), A())], R2 + 360, 320, b, step=100)


L = 14
masc(LINE[L].s - 0.5, E(L) + 0.3, LEFT, (LINE[L].s - 0.5, "think"), (S(L, 2), "determined"), (S(L, 3), "sly"))
PUNCH2 += [S(L, 2)]


@scene
def l14(f, t):
    L = 14
    b = NX(L, 1)
    el(f, t, S(L) - 0.05, b, "label", "Что из этого следует", RX, 230, None, "lm")
    panel(f, t, S(L, 1), b, RX, 300, RW,
          [("text", "Мошенник знает адрес и телефон", WHITE), ("gap", 12),
           ("text", "«Курьер» просит код из СМС", RED, WT(L, 1, "курьер"))], edge=RED)
    b = E(L) + 0.3
    foryou(f, t, S(L, 2), b, "Никому, даже курьеру", head="Код из СМС", y=CY - 60)
    chips_v(f, t, [("Даже с роллами", S(L, 3), YELLOW)], RX, CY + 200, b)


L = 15
ph(S(L) - 0.2, E(L) + 0.2, "berlaymont", pan=(0.04, 0.0))
PUNCH2 += [S(L, 2)]


@scene
def l15(f, t):
    L = 15
    b = E(L) + 0.25
    panel(f, t, S(L) - 0.05, b, PL, 200, PW,
          [("label", "Еврокомиссия · предварительно", A()), ("title", "Фейсбук", WHITE), ("title", "Инстаграм", A()),
           ("text", "Реклама мошенников", LIGHT)])
    chips_v(f, t, [("ИИ-подделки знаменитостей", S(L, 1), YELLOW)], PL, 720, b)
    k = win(t, S(L, 2), b, 0.3)
    if k > 0:
        el(f, t, S(L, 2), b, "title", "Миллионы", R2 + 60, CY - 60, RED, "lm", glow=10)
        el(f, t, S(L, 2) + 0.2, b, "text", "обманных объявлений", R2 + 60, CY + 40, WHITE, "lm")


L = 16
masc(LINE[L].s - 0.5, E(L) + 0.3, LEFT, (LINE[L].s - 0.5, "determined"), (WT(L, 0, "подделка"), "sly"))
STAMPS.append(WT(L, 0, "подделка"))


@scene
def l16(f, t):
    L = 16
    b = E(L) + 0.3
    panel(f, t, S(L) - 0.05, b, RX, 200, RW,
          [("label", "Правило простое", A()), ("text", "Звезда в ленте раздаёт деньги", WHITE),
           ("text", "или советует «чудо-вклад»", WHITE, WT(L, 0, "чудо"))], edge=A())
    stamp(f, t, WT(L, 0, "подделка"), b, "ПОДДЕЛКА", RX + RW / 2, 680, RED, 0.9)


L = 17
ph(S(L) - 0.2, E(L) + 0.2, "phone", pan=(0.0, 0.04))
POPS += [S(L, 1), WT(L, 1, "интересное"), S(L, 2)]


@scene
def l17(f, t):
    L = 17
    b = E(L) + 0.25
    panel(f, t, S(L) - 0.05, b, PL, 200, PW,
          [("label", "Инстаграм · со 2 декабря", A()), ("title", "Без пометки?", WHITE),
           ("text", "Не попадёт в рекомендации", WHITE), ("text", "Реалистичные ИИ-фото", LIGHT)])
    chips_v(f, t, [("Пост остаётся у автора", S(L, 1), WHITE),
                   ("Не в «Интересном» и Рилз", WT(L, 1, "интересное"), RED)], R2, 260, b, step=120)
    el(f, t, S(L, 2), b, "label", "Новый значок", R2, 560, A(), "lm")
    chips_v(f, t, [("Снято на камеру", S(L, 2) + 0.2, A())], R2, 640, b)


L = 18
ph(S(L) - 0.2, E(L) + 0.2, "forest", pan=(0.05, 0.0), bright=0.42)
PUNCH2 += [S(L, 3)]
STAMPS.append(S(L, 3))


@scene
def l18(f, t):
    L = 18
    b = NX(L, 0)
    el(f, t, S(L) - 0.05, b, "label", "А вот почему", CX, CY - 100, None)
    el(f, t, S(L) + 0.1, b, "title", "это важно", CX, CY + 10, WHITE, glow=8)
    b = NX(L, 2)
    panel(f, t, S(L, 1), b, PL, 200, PW,
          [("label", "Пакистан", A()), ("title", "Медведь", WHITE),
           ("text", "Школьник 13 лет, на телефоне", LIGHT)])
    k = win(t, S(L, 2), b, 0.3)
    if k > 0:
        el(f, t, S(L, 2), b, "label", "Охрана природы искала", R2 + 60, CY - 150, None, "lm")
        el(f, t, WT(L, 2, "три дня"), b, "title", "3 дня", R2 + 60, CY - 40, YELLOW, "lm", glow=10, scale=1.4)
        el(f, t, WT(L, 2, "по городу"), b, "text", "по всему городу", R2 + 60, CY + 80, WHITE, "lm")
    b = E(L) + 0.3
    stamp(f, t, S(L, 3), b, "МЕДВЕДЯ НЕ БЫЛО", CX, CY - 60, RED, 0.95)
    chips_v(f, t, [("Школьник признался и извинился", S(L, 4))], CX, CY + 170, b, anchor="c")


L = 19
masc(LINE[L].s - 0.5, E(L) + 0.3, LEFT, (LINE[L].s - 0.5, "happy"), (S(L, 2), "sly"), (S(L, 3), "guilty"))


@scene
def l19(f, t):
    L = 19
    b = E(L) + 0.3
    panel(f, t, S(L) - 0.05, NX(L, 2), RX, CY - 20, RW,
          [("label", "Факт обо мне №2", YELLOW), ("gap", 6), ("title", "Рисую", WHITE), ("title", "медведей", A()),
           ("text", "И подписываю:", LIGHT, S(L, 2)), ("text", "«Нарисовала нейросеть»", A(), S(L, 2) + 0.4)], edge=YELLOW, vcenter=True)
    chips_v(f, t, [("Медведя жалко", S(L, 3)), ("Охотников ещё жальче", WT(L, 3, "охотников"), YELLOW)],
            RX, CY - 60, b, step=130)


L = 20
POPS += [WT(L, 2, "сбоку"), WT(L, 2, "сверху"), S(L, 3), WT(L, 3, "комната"), WT(L, 3, "такой камеры")]


@scene
def l20(f, t):
    L = 20
    el(f, t, S(L) - 0.05, NX(L, 0), "label", "И последнее в блоке", CX, CY, None)
    b = NX(L, 1)
    el(f, t, S(L, 1), b, "label", "Нейросети достраивают настоящее видео", CX, CY - 110, None)
    el(f, t, S(L, 1) + 0.2, b, "title", "Камеры здесь", CX, CY, WHITE)
    el(f, t, S(L, 1) + 0.6, b, "title", "не было", CX, CY + 110, RED, glow=8)
    b = NX(L, 2)
    panel(f, t, S(L, 2), b, MARGIN, 260, 700,
          [("label", "Снимаете себя", A()), ("title", "Телефон", WHITE), ("text", "Обычное видео", LIGHT)])
    chips_v(f, t, [("Вид сбоку", WT(L, 2, "сбоку"), YELLOW), ("Вид сверху", WT(L, 2, "сверху"), YELLOW)],
            1100, 330, b, step=150)
    k = win(t, WT(L, 2, "выдаёт") - 0.2, b, 0.3)
    if k > 0:
        put_text(f, "→", 960, CY - 60, "Unbounded-Black", 80, A(), k, "mm")
    b = NX(L, 3)
    chips_v(f, t, [("Люди настоящие", S(L, 3), A()), ("Комната настоящая", WT(L, 3, "комната"), A()),
                   ("Камеры не было", WT(L, 3, "такой камеры"), RED)], CX, CY - 130, b, step=130, anchor="c")
    foryou(f, t, S(L, 4), E(L) + 0.4, "На глаз отличить труднее", x=CX - 450, w=900)


# ---- сейф, часть 1 -------------------------------------------------------------
def safe_card(f, t, cue, part, q0, q1):
    k = win(t, cue.s + 0.05, cue.e - 0.1, 0.4)
    if not k:
        return
    q = q0 + (q1 - q0) * ease((t - cue.s - 0.9) / 0.6)
    m.icon(f, m.safe_icon(260, int(round(q))), CX, CY - 160, k, glow_col=YELLOW if q > q0 else None, glow=0.4)
    label(f, "Главная новость", CX, CY + 20 + 24 * (1 - k), k, YELLOW)
    k1 = min(k, ease((t - cue.s - 0.35) / 0.45))
    title(f, f"Часть {part}", CX, CY + 130 + 30 * (1 - k1), k1, RED, glow=12, scale=1.3)


L = 21


@scene
def l21(f, t):
    L = 21
    b = E(L) + 0.25
    el(f, t, S(L) - 0.05, b, "label", "А теперь обещанное", CX, CY - 110, YELLOW)
    el(f, t, S(L, 1), b, "title", "Половина", CX, CY, WHITE, glow=8)
    el(f, t, S(L, 1) + 0.3, b, "text", "главной новости", CX, CY + 100, LIGHT)


L = 22
ph(S(L) - 0.2, E(L) + 0.2, "padlock", focus=(0.5, 0.5), pan=(0.0, 0.0), zoom=0.14)
PUNCH2 += [WT(L, 0, "слабое место")]


@scene
def l22(f, t):
    L = 22
    b = E(L) + 0.25
    panel(f, t, S(L) - 0.05, b, PL, 200, PW,
          [("label", "Понедельник · Антропик", A()), ("title", "Клод нашёл", WHITE), ("title", "слабое место", A()),
           ("text", "В математике шифрования", LIGHT, WT(L, 0, "в математике"))])
    chips_v(f, t, [("Детали не раскрывают", S(L, 1), YELLOW)], R2, 300, b)
    panel(f, t, S(L, 2), b, R2, 460, R2W,
          [("label", "Криптографы", A()), ("text", "Пока мало что меняет", WHITE)], edge=A())


L = 23
ph(S(L) - 0.2, E(L) + 0.2, "fiber", pan=(0.05, 0.0))
PUNCH2 += [S(L), S(L, 1)]


@scene
def l23(f, t):
    L = 23
    b = E(L) + 0.25
    panel(f, t, S(L) - 0.05, b, PL, 200, PW,
          [("label", "Среда · АНБ США", RED), ("title", "Тревога", WHITE),
           ("text", "Открытия ИИ-компаний", WHITE, WT(L, 0, "компании")),
           ("text", "Угроза для части шифрования", LIGHT, WT(L, 0, "затрагивают"))], edge=RED)
    k = win(t, S(L) + 0.3, b, 0.35)
    if k > 0:
        pul = 1 + 0.04 * math.sin((t - S(L)) * 2 * math.pi / 0.8)
        m.icon(f, m.warn_icon(int(240 * pul)), R2 + R2W / 2, 330, k, glow_col=RED, glow=0.5)
    panel(f, t, S(L, 1), b, R2, 560, R2W,
          [("label", "Призыв", RED), ("text", "Срочно менять защиту", WHITE)], edge=RED)


L = 24
COMP = ["Эппл", "Гугл", "Оупен Эй-Ай", "Антропик", "Амазон", "Майкрософт", "Клаудфлэр", "Оракл"]
POPS += [WT(24, 0, "среди") + 0.35 * i for i in range(8)]


@scene
def l24(f, t):
    L = 24
    b = E(L) + 0.25
    el(f, t, S(L) - 0.05, b, "label", "В тот же день · общее заявление", CX, 190, None)
    el(f, t, S(L) + 0.2, b, "title", "8 компаний", CX, 285, WHITE, glow=8)
    t0 = WT(L, 0, "среди")
    chips_h(f, t, [(c, t0 + 0.35 * i) for i, c in enumerate(COMP[:4])], CX, 410, b, anchor="c")
    chips_h(f, t, [(c, t0 + 0.35 * (i + 4)) for i, c in enumerate(COMP[4:])], CX, 510, b, anchor="c")
    panel(f, t, S(L, 1), b, CX - 650, 580, 1300,
          [("label", "Суть", A()), ("text", "Скорее перейти на новое шифрование", WHITE),
           ("text", "Оно выдержит квантовые компьютеры", WHITE),
           ("text", "…и таких, как я", YELLOW, WT(L, 1, "такие"))], edge=A())


L = 25
masc(LINE[L].s - 0.5, E(L) + 0.3, LEFT, (LINE[L].s - 0.5, "guilty"), (S(L, 2), "think"), (S(L, 3), "happy"))


@scene
def l25(f, t):
    L = 25
    b = NX(L, 1)
    el(f, t, S(L) - 0.05, b, "title", "Неловко вышло", RX, 250, WHITE, "lm")
    chips_v(f, t, [("Вскрыл родственник", S(L, 1), RED), ("Менять всему интернету", WT(L, 1, "менять"), YELLOW)],
            RX, 400, b, step=130)
    b = E(L) + 0.3
    k = win(t, S(L, 2), b, 0.3)
    if k > 0:
        m.icon(f, m.safe_icon(180, 0), RX + 90, CY - 100, k)
        el(f, t, S(L, 2), b, "label", "Что это значит для денег", RX + 220, CY - 140, YELLOW, "lm")
        el(f, t, S(L, 2) + 0.2, b, "text", "Скажу в конце", RX + 220, CY - 70, WHITE, "lm")
    chips_v(f, t, [("А пока игры", S(L, 3), A())], RX, CY + 140, b)


# ---- блок 3. Игры ----------------------------------------------------------------
L = 26
ph(S(L) - 0.2, E(L) + 0.2, "gamepad", pan=(0.04, 0.0))
PUNCH2 += [WT(L, 0, "отменила")]


@scene
def l26(f, t):
    L = 26
    b = E(L) + 0.25
    panel(f, t, S(L) - 0.05, NX(L, 0), PL, CY, PW,
          [("label", "Стим · Валв", A()), ("title", "Фестиваль", WHITE), ("title", "отменён", RED),
           ("text", "Фестиваль демо в феврале", LIGHT)], vcenter=True)
    k = win(t, S(L, 1), b, 0.35)
    if k > 0:
        label(f, "Игр на фестивале", PL, 250 + 20 * (1 - k), k, A(), "lm")
    bars(f, t, S(L, 1), b, PL, 330, [("Февраль · 3 500", 0.48, LIGHT[:3], S(L, 1)),
                                    ("Октябрь · больше 7 000", 1.0, RED, WT(L, 1, "в октябре"))], maxw=820)
    chips_v(f, t, [("Валв молчит, откуда столько", S(L, 2), WHITE)], R2, 300, b)
    panel(f, t, S(L, 3), b, R2, 440, R2W,
          [("label", "Журналисты Зе Вёрдж", A()), ("text", "Почти наверняка нейросети", WHITE)], edge=A())


L = 27
masc(LINE[L].s - 0.5, E(L) + 0.3, LEFT, (LINE[L].s - 0.5, "guilty"), (S(L, 2), "sly"))


@scene
def l27(f, t):
    L = 27
    b = E(L) + 0.3
    el(f, t, S(L) - 0.05, b, "title", "Каюсь", RX, 260, YELLOW, "lm", glow=8)
    panel(f, t, S(L, 1), b, RX, 380, RW,
          [("text", "Пара тысяч игр", WHITE), ("text", "С участием таких, как я", WHITE)])
    chips_v(f, t, [("Рук нет, а игры есть", S(L, 2), A())], RX, 640, b)


L = 28
POPS += [S(L, 1), WT(L, 1, "нейросеть"), WT(L, 1, "браузере")]


@scene
def l28(f, t):
    L = 28
    b = E(L) + 0.25
    panel(f, t, S(L) - 0.05, b, CX - 600, 190, 1200,
          [("label", "Гугл · эксперимент", A()), ("title", "Пиллоуфорт", WHITE)], align="c")
    items = [("Пишете словами", S(L, 1)), ("Нейросеть собирает", WT(L, 1, "нейросеть")),
             ("Игра в браузере", WT(L, 1, "браузере"))]
    chips_h(f, t, items, CX, 520, b, gap=90, anchor="c")
    ws = [chip_w(s) for s, _ in items]
    x = CX - (sum(ws) + 90 * 2) / 2
    for i in range(2):
        x += ws[i]
        k = win(t, items[i + 1][1], b, 0.3)
        if k > 0:
            put_text(f, "→", x + 45, 516, "Manrope-Bold", 48, A(), k, "mm")
        x += 90
    el(f, t, S(L, 2), b, "label", "Только в 7 странах", CX, 680, LIGHT)
    k = win(t, WT(L, 2, "россии"), b, 0.3)
    if k > 0:
        chip(f, "России нет", CX, 780 + 16 * (1 - k), k, RED, edge=RED)


L = 29
ph(S(L) - 0.2, E(L) + 0.2, "ps5", pan=(0.03, 0.0))
PUNCH2 += [WT(L, 1, "сто долларов")]


@scene
def l29(f, t):
    L = 29
    el(f, t, S(L) - 0.05, NX(L, 0), "title", "Покупаете консоль?", PL, CY, WHITE, "lm")
    b = E(L) + 0.25
    panel(f, t, S(L, 1), b, PL, 220, PW,
          [("label", "Сони · восстановленные", A()), ("title", "ПлейСтейшн", WHITE),
           ("text", "Пятая, гарантия 1 год", LIGHT, WT(L, 1, "гарантией"))])
    k = win(t, WT(L, 1, "сто долларов"), b, 0.3)
    if k > 0:
        el(f, t, WT(L, 1, "сто долларов"), b, "title", "−100 $", R2 + 120, CY - 40, YELLOW, "lm", glow=10, scale=1.5)
        el(f, t, WT(L, 1, "дешевле"), b, "text", "дешевле новой", R2 + 120, CY + 70, WHITE, "lm")
    chips_v(f, t, [("Пока только в США", S(L, 2), RED)], R2 + 120, CY + 200, b)


L = 30


@scene
def l30(f, t):
    L = 30
    b = E(L) + 0.25
    panel(f, t, S(L) - 0.05, b, CX - 600, 190, 1200,
          [("label", "Твич · новый глава", A()), ("title", "Стивен Гиллетт", WHITE)], align="c")
    chips_h(f, t, [("Играет в «Ворлд оф Варкрафт»", S(L, 1)), ("и «Овервотч»", WT(L, 1, "овервотч"))],
            CX, 520, b, anchor="c")
    panel(f, t, WT(L, 1, "обещает"), b, CX - 600, 620, 1200,
          [("label", "Обещает с января", A()), ("text", "Заходить на стримы и в чаты", WHITE)], align="c", edge=A())


# ---- блок 4. Странное ------------------------------------------------------------
L = 31
ph(S(L) - 0.2, E(L) + 0.2, "plush", pan=(0.03, 0.02))
PUNCH2 += [S(L, 2)]
POPS += [WT(L, 2, "секс"), WT(L, 2, "ножи"), WT(L, 2, "спичку")]


@scene
def l31(f, t):
    L = 31
    el(f, t, S(L) - 0.05, NX(L, 0), "title", "Странное", CX, CY, YELLOW, glow=10, scale=1.3)
    b = E(L) + 0.25
    panel(f, t, S(L, 1), b, PL, 200, PW,
          [("label", "ИИ-игрушки для малышей", A()), ("title", "Провал", RED),
           ("text", "Второй год подряд", WHITE)], edge=RED)
    el(f, t, S(L, 2), b, "label", "Готовы обсуждать с ребёнком", R2, 230, RED, "lm")
    chips_v(f, t, [("Секс", WT(L, 2, "секс")), ("Где на кухне ножи", WT(L, 2, "ножи")),
                   ("Как зажечь спичку", WT(L, 2, "спичку"))], R2, 320, b, step=112)
    panel(f, t, S(L, 3), b, R2, 660, R2W,
          [("label", "Итог", A()), ("text", "Амазон их убирает", WHITE)], edge=A())


L = 32
masc(LINE[L].s - 0.5, E(L) + 0.3, LEFT, (LINE[L].s - 0.5, "happy"), (S(L, 2), "sly"), (S(L, 3), "surprised"))


@scene
def l32(f, t):
    L = 32
    b = E(L) + 0.3
    panel(f, t, S(L) - 0.05, b, RX, 200, RW,
          [("label", "Факт обо мне №3", YELLOW), ("gap", 6), ("title", "Не в игрушке", WHITE),
           ("text", "И правильно", A(), S(L, 2))], edge=YELLOW)
    chips_v(f, t, [("Рассказал бы про шифрование", S(L, 3)), ("Это ещё страшнее", WT(L, 3, "страшнее"), RED)],
            RX, 620, b, step=120)


L = 33
ph(S(L) - 0.2, E(L) + 0.2, "keyboard", pan=(0.04, 0.0))
PUNCH2 += [WT(L, 0, "кнопку вызова")]


@scene
def l33(f, t):
    L = 33
    b = NX(L, 1)
    panel(f, t, S(L) - 0.05, b, PL, 220, PW,
          [("label", "Гугл · новые ноутбуки", A()), ("title", "Капс Лок", WHITE),
           ("text", "Заменили кнопкой ИИ", YELLOW, WT(L, 0, "кнопку вызова"))])
    sw = WT(L, 0, "кнопку вызова")
    keycap(f, t, S(L) + 0.3, sw, "КАПС", R2 + R2W / 2, 380, WHITE)
    keycap(f, t, sw, NX(L, 0), "ИИ", R2 + R2W / 2, 380, A())
    keycap(f, t, WT(L, 1, "капс лок разрешили"), b, "КАПС", R2 + R2W / 2, 380, WHITE)
    chips_v(f, t, [("Люди обиделись", S(L, 1), RED), ("Капс Лок вернули", WT(L, 1, "капс лок разрешили"), A())],
            R2 + R2W / 2, 640, b, step=110, anchor="c")
    panel(f, t, S(L, 2), E(L) + 0.25, CX - 650, CY, 1300,
          [("label", "Мораль", YELLOW), ("text", "Встраивайте ИИ куда угодно", WHITE),
           ("text", "Но не трогайте Капс Лок", WHITE, WT(L, 2, "не трогайте")),
           ("text", "Им кричат в комментариях", LIGHT, WT(L, 2, "кричат"))],
          edge=YELLOW, vcenter=True)


L = 34
masc(S(L, 3) - 0.4, E(L) + 0.3, LEFT, (S(L, 3) - 0.4, "guilty"), (S(L, 4), "sly"))


@scene
def l34(f, t):
    L = 34
    b = NX(L, 2)
    panel(f, t, S(L) - 0.05, b, MARGIN, 200, 760,
          [("label", "Опрос Гэллап", A()), ("title", "22 000", WHITE), ("text", "работников в США", LIGHT)])
    panel(f, t, S(L, 1), b, 1000, 200, 800,
          [("label", "Кто часто с ИИ", A()), ("text", "Меньше времени", WHITE), ("text", "На поиск и тексты", LIGHT)], edge=A())
    k = win(t, S(L, 2), b, 0.3)
    if k > 0:
        el(f, t, S(L, 2), b, "title", "1 из 5", 1000, 560, RED, "lm", glow=10, scale=1.3)
        el(f, t, S(L, 2) + 0.3, b, "text", "дольше проверяет за ИИ", 1000, 680, WHITE, "lm")
    b2 = E(L) + 0.3
    el(f, t, S(L, 3), b2, "title", "Это про меня", RX, CY - 80, WHITE, "lm")
    chips_v(f, t, [("Проверяйте меня", S(L, 4), YELLOW)], RX, CY + 60, b2)


# ---- блок 5. Хорошее -------------------------------------------------------------
L = 35
ph(S(L) - 0.2, E(L) + 0.2, "car", pan=(0.05, 0.0))
PUNCH2 += [S(L, 5)]
STAMPS.append(S(L, 5))


@scene
def l35(f, t):
    L = 35
    el(f, t, S(L) - 0.05, NX(L, 0), "title", "Добрая новость", CX, CY, A(), glow=10)
    b = E(L) + 0.3
    panel(f, t, S(L, 1), b, PL, 200, PW,
          [("label", "Водитель", A()), ("title", "Странный гул", WHITE),
           ("text", "2 минуты звука → Клоду", LIGHT, S(L, 2))])
    spectro(f, t, S(L, 2), b, R2, 200, R2W, 300)
    panel(f, t, S(L, 3), b, R2, 560, R2W,
          [("label", "Ответ нейросети", A()), ("text", "Задний подшипник колеса", WHITE)], edge=A())
    chips_v(f, t, [("Механик проверил", S(L, 4), WHITE)], PL, 740, b)
    stamp(f, t, S(L, 5), b, "ВЕРНО", PL + 790, 745, A(), 0.6)


L = 36
masc(LINE[L].s - 0.5, E(L) + 0.4, LEFT, (LINE[L].s - 0.5, "happy"), (S(L, 1), "sly"))


@scene
def l36(f, t):
    L = 36
    b = E(L) + 0.35
    panel(f, t, S(L) - 0.05, b, RX, 220, RW,
          [("label", "Иногда мы", A()), ("text", "Не только вскрываем замки", WHITE),
           ("text", "Но и чиним машины", A(), WT(L, 0, "чиним"))])
    chips_v(f, t, [("Записываю в резюме", S(L, 1), YELLOW)], RX, 620, b)


# ---- сейф, часть 2 ---------------------------------------------------------------
L = 37


@scene
def l37(f, t):
    L = 37
    b = E(L) + 0.25
    el(f, t, S(L) - 0.05, b, "label", "Обещанная развязка", CX, 230, YELLOW)
    k = win(t, S(L, 1), b, 0.3)
    if k > 0:
        op = ease((t - WT(L, 1, "вскрыл")) / 0.5)
        m.icon(f, m.lock_icon(260, int(round(op * 10)), (242, 244, 248)), CX, CY - 40, k,
               glow_col=RED if op > 0.5 else TEAL)
    el(f, t, S(L, 2), b, "title", "Что было дальше", CX, CY + 200, WHITE)


L = 38
ph(S(L) - 0.2, E(L) + 0.2, "bitcoin", pan=(0.03, 0.0))
PUNCH2 += [WT(L, 0, "почти")]


@scene
def l38(f, t):
    L = 38
    b = E(L) + 0.25
    el(f, t, S(L) - 0.05, b, "label", "3 декабря · биткоин за день", PL, 250, m.ORANGE, "lm")
    el(f, t, WT(L, 0, "почти"), b, "title", "−14 %", PL, 360, RED, "lm", glow=10, scale=1.5)
    pts = [(0, 0.85), (0.2, 0.9), (0.4, 0.8), (0.55, 0.86), (0.7, 0.4), (0.85, 0.2), (1.0, 0.08)]
    m.chart(f, t, S(L) + 0.2, b, PL, 480, 760, 300, pts, RED, win(t, S(L) + 0.2, b, 0.35))
    panel(f, t, S(L, 1), b, R2, 260, R2W,
          [("label", "Инвесторы испугались", RED), ("text", "ИИ вскрывает шифрование?", WHITE),
           ("text", "Криптовалюты под вопросом", YELLOW, WT(L, 1, "то защита"))], edge=RED)


L = 39
POPS += [S(L, 1)]


@scene
def l39(f, t):
    L = 39
    b = E(L) + 0.25
    k = win(t, S(L) - 0.05, b, 0.35)
    if k > 0:
        cal = m.calendar_icon(300, 320)
        m.icon(f, cal, SPLIT_L, CY - 40, k)
        cy0 = CY - 40 + 30 * (1 - k)
        put_text(f, "Март", SPLIT_L, cy0 - 112, "Manrope-Bold", 48, WHITE, k, "mm")
        put_text(f, "15", SPLIT_L, cy0 + 36, "Unbounded-Black", 80, BG, k, "mm")
        put_text(f, "2027", SPLIT_L, cy0 + 116, "Manrope-Bold", 48, BG, k, "mm")
    panel(f, t, S(L) + 0.1, NX(L, 0), RX, 230, RW,
          [("label", "Гугл · браузер Хром", A()), ("title", "Не доверяет", WHITE),
           ("text", "Сайтам со старой защитой", LIGHT)])
    panel(f, t, S(L, 1), b, RX, 230, RW,
          [("label", "Владельцы сайтов", A()), ("text", "Должны успеть обновиться", WHITE),
           ("text", "Иначе красный экран", RED, WT(L, 1, "иначе"))], edge=RED)


L = 40
masc(LINE[L].s - 0.5, E(L) + 0.3, LEFT, (LINE[L].s - 0.5, "determined"), (S(L, 2), "happy"), (S(L, 5), "think"))
PUNCH2 += [S(L, 2)]
POPS += [S(L, 3), S(L, 4), S(L, 5)]


@scene
def l40(f, t):
    L = 40
    b = NX(L, 1)
    el(f, t, S(L) - 0.05, b, "label", "Теперь главное", RX, 300, YELLOW, "lm")
    el(f, t, S(L, 1), b, "title", "Что делать?", RX, 400, WHITE, "lm")
    b = E(L) + 0.3
    k = win(t, S(L, 2), b, 0.35)
    if k > 0:
        label(f, "Для вас", RX, 200 + 20 * (1 - k), k, A(), "lm")
        title(f, "Ничего", RX, 300 + 20 * (1 - k), k, A(), "lm", glow=10)
    chips_v(f, t, [("Немедленной угрозы нет", S(L, 3), WHITE),
                   ("Банки и сайты обновятся сами", S(L, 4), WHITE),
                   ("Красный экран весной?", S(L, 5), RED)], RX, 470, b, step=120)
    k = win(t, WT(L, 5, "значит"), b, 0.3)
    if k > 0:
        label(f, "Это владелец не успел", RX, 840 + 16 * (1 - k), k, YELLOW, "lm")


L = 41
masc(LINE[L].s - 0.5, E(L) + 0.4, LEFT, (LINE[L].s - 0.5, "think"), (S(L, 1), "happy"))


@scene
def l41(f, t):
    L = 41
    b = E(L) + 0.35
    panel(f, t, S(L) - 0.05, b, RX, 200, RW,
          [("label", "Итог одной фразой", YELLOW), ("text", "ИИ так хорошо решает задачи", WHITE),
           ("text", "Что замки меняет весь интернет", A(), WT(L, 0, "что людям"))],
          edge=YELLOW)
    chips_v(f, t, [("Хорошо, что нашли хорошие ребята", S(L, 1), WHITE)], RX, 700, b)


# ---- финал -----------------------------------------------------------------------
L = 42
masc(LINE[L].s - 0.6, CUE["endscreen"].e + 1, LEFT, (LINE[L].s - 0.6, "happy"), (S(L, 1), "sly"), (S(L, 2), "think"),
     (S(43), "happy"), (S(43, 1), "sly"), (S(43, 2), "guilty"), (S(43, 3), "happy"))


@scene
def l42(f, t):
    L = 42
    b = E(L) + 0.35
    panel(f, t, S(L) - 0.05, b, RX, 200, RW,
          [("label", "Вопрос вам", A()), ("title", "Какая новость", WHITE), ("title", "удивила?", A())], edge=A())
    chips_v(f, t, [("Пишите в комментариях", S(L, 1)), ("Отвечаю каждому", WT(L, 1, "отвечаю"), A()),
                   ("Делать такие выпуски?", S(L, 2), YELLOW)], RX, 620, b, step=115)


@scene
def l43(f, t):
    L = 43
    b = E(L) + 0.3
    k = win(t, S(L) - 0.05, b, 0.4)
    if k > 0:
        m.logo(f, RX + RW / 2, CY - 120 - 20 * (1 - k), 120, k, glow=18)
    el(f, t, S(L, 1), b, "text", "Я нейросеть и слежу за вами", RX + RW / 2, CY + 20, WHITE)
    el(f, t, S(L, 2), b, "label", "В смысле, за новостями", RX + RW / 2, CY + 110, A())
    el(f, t, S(L, 3), b, "title", "Пока!", RX + RW / 2, CY + 240, YELLOW, glow=10)


END_S = CUE["endscreen"].s
SLOT_W, SLOT_H = 700, 394


@scene
def endscreen(f, t):
    a, b = END_S, TOTAL + 1
    for i in range(2):
        k = win(t, a + 0.2 + i * 0.15, b, 0.35)
        if k > 0:
            x = W - 60 - SLOT_W - 28
            y = 80 + i * (SLOT_H + 70)
            over(f, rrect((SLOT_W + 28, SLOT_H + 28), 22, TH["fill"], (A() if i == 0 else TH["edge"]) + (255,), 4),
                 int(x + 40 * (1 - k)), int(y), k)
    k = win(t, a, b, 0.35)
    if k > 0:
        label(f, "Смотрите дальше", SPLIT_L, 110 + 20 * (1 - k), k, A())
    k = win(t, a + 0.5, b, 0.35)
    if k:
        r = 145
        cy = H - 70 - r
        over(f, rrect((2 * r, 2 * r), r, (255, 255, 255, 18), A() + (255,), 4), int(SPLIT_L - r), int(cy - r + 20 * (1 - k)), k)
        put_text(f, "ПОДПИСАТЬСЯ", SPLIT_L, cy + 20 * (1 - k), "Manrope-Bold", 34, A(), k, "mm")


# конечная заставка: кубик поменьше и выше, чтобы под ним поместился круг «Подписаться»
END_POSE = (SPLIT_L, CY - 110, 400)


def _end_pose(t):
    u = ease((t - END_S) / 0.7)
    return tuple(a + (b - a) * u for a, b in zip(LEFT, END_POSE))


MASC[-1] = (MASC[-1][0], TOTAL + 1, _end_pose)

TRACK = sorted(m.EMO + EMO)
m.PUNCH += PUNCH2 + [CUE[k].s + 0.6 for k in ("b2", "b3", "b4", "b5")]


def cards(f, t):
    for key, num, name in (("b1", 1, "Деньги"), ("b2", 2, "Мошенники и фейки"), ("b3", 3, "Игры"),
                           ("b4", 4, "Странное"), ("b5", 5, "Хорошее")):
        c = CUE[key]
        if c.s - 0.2 <= t <= c.e + 0.2:
            m.block_card(f, t, c, num, name, c.e - 0.1)
    for key, part, q0, q1 in (("safe1", 1, 0, 5), ("safe2", 2, 5, 10)):
        c = CUE[key]
        if c.s - 0.2 <= t <= c.e + 0.2:
            safe_card(f, t, c, part, q0, q1)


def make_frame(t):
    if t < SWITCH:
        return m.make_frame(t)
    m.TNOW[0] = t
    f = m.static_bg().copy()
    photo_bg(f, t)
    cards(f, t)
    if t < S(7):
        m.openai(f, t)
    draw_mascot(f, t)
    for fn in SCENES:
        fn(f, t)
    hud(f, t)
    particles(f, t)
    return np.clip(m.apply_punch(f, t), 0, 1)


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
    for key in ("b2", "b3", "b4", "b5"):                 # заставка блока: свист + щелчок замка
        c = CUE[key]
        add(whoosh(0.9, 0.25, 3, 25), c.s - 0.3)
        add(noise(0.06, 90, 0.16, seed=31, lp=3) + tone(1760, 0.3, 12, 0.06) + tone(2637, 0.3, 14, 0.03), c.s + 0.65)
    for key in ("safe1", "safe2"):                       # сейф: гул, щелчки колеса, аккорд
        c = CUE[key]
        add(whoosh(1.2, 0.3, 5, 25), c.s - 0.3)
        for j in range(4):
            add(noise(0.05, 80, 0.12, seed=40 + j, lp=3), c.s + 0.5 + j * 0.12)
        add(tone(196, 1.8, 2.2, 0.09) + tone(293.7, 1.8, 2.4, 0.06) + tone(392, 1.8, 2.6, 0.04), c.s + 1.0)
    pop = tone(990, 0.12, 28, 0.05)
    for a_ in POPS:
        add(pop, a_)
    thud = tone(80, 0.35, 12, 0.18) + noise(0.12, 40, 0.12, seed=7, lp=6)
    for a_ in STAMPS + [S(8, 3) + 0.2]:
        add(thud, a_)
    chime = tone(660, 0.3, 10, 0.08) + tone(990, 0.3, 12, 0.05) + tone(1320, 0.3, 14, 0.03)
    for a_ in [S(19), S(32)]:                            # «ФАКТ ОБО МНЕ»
        add(chime, a_)
    for j in range(8):                                   # счётчики «не помню» / «не знаю»
        add(tone(1567 + 60 * j, 0.08, 30, 0.035), WT(10, 2, "сто тридцать") + j * 0.15)
        add(tone(1400 + 60 * j, 0.08, 30, 0.035), WT(10, 3, "сто двадцать") + j * 0.15)
    for j in range(4):                                   # биткоин падает
        add(tone(330 - 40 * j, 0.25, 10, 0.06), WT(38, 0, "почти") + j * 0.09)
    add(noise(0.06, 90, 0.18, seed=21, lp=3) + tone(2200, 0.06, 60, 0.06), WT(37, 1, "вскрыл"))
    for i, fq in enumerate([523.3, 659.3, 784, 1046.5]):  # финал
        add(tone(fq, 1.2, 3, 0.06), END_S + 0.1 + i * 0.12)


N = m.PILOT / "audio" / "nature"
AMB = [(N / "blackbird.ogg", 3.0, 8.0, m.C["b1"].s - 1.5, 1.0),
       (N / "blackbird.ogg", 14.0, 9.0, CUE["b2"].s - 2.0, 0.9),
       (N / "blackbird.ogg", 26.0, 8.0, CUE["b3"].s - 2.0, 0.9),
       (N / "blackbird.ogg", 3.0, 8.0, CUE["b4"].s - 2.0, 0.9),
       (N / "blackbird.ogg", 14.0, 8.0, CUE["b5"].s - 2.0, 1.0),
       (N / "blackbird.ogg", 26.0, 9.0, END_S - 3.0, 0.9)]


def build():
    m.build_audio(total=TOTAL, extra=extra, prefix="full", amb=AMB)
    m.ENV = envelope(OUT / "full_voice.wav")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        import os
        if (OUT / "full_voice.wav").exists():
            m.ENV = envelope(OUT / "full_voice.wav")
        for tt in map(float, sys.argv[2:]):
            Image.fromarray((np.clip(make_frame(tt), 0, 1) * 255).astype(np.uint8)).save(
                OUT / f"still_{tt:06.1f}.jpg", quality=88)
        sys.exit()
    build()
    print("звук готов; рендер: ../tools/render.sh; длительность", round(TOTAL, 1))
