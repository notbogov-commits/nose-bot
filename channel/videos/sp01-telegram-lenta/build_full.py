"""Спецвыпуск «Телеграм завёл ленту. А я завёл телеграм» целиком: первая минута (build_min1) + главы 1–8 + финал.

Запуск: python3 -c "import build_full as b; b.build()"   → звук render/full_mix.wav, full_voice.wav
        ../tools/render.sh                               → render/full.mp4
        python3 build_full.py stills t…                  → render/still_*.jpg

Стиль Телеграма: тёмная тема, пузыри, главы — пуш-уведомления, шапка канала с закреплённым вопросом ролика.
Интрига: в плане 5 уведомлений, после пятого приходят «внеплановые»; закреплённый вопрос висит до финала.
Правила: три стиля текста, всё в плашках, без наложений, что появилось — уходит тем же движением,
паузы только между блоками. Реальные фото: Викисклад + официальные фото Blockchain Life (с подписью).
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

label, text, title, panel, chip, chip_w, media = m.label, m.text, m.title, m.panel, m.chip, m.chip_w, m.media
A, TH, SKY, VIO = m.A, m.TH, m.SKY, m.APRICOT
T, CL, OUT = m.T, m.CL, m.OUT
RX, RW, RC = SPLIT_X, SPLIT_W, SPLIT_X + SPLIT_W / 2
GREEN, ORANGE = (99, 212, 130), (255, 170, 80)
TOP = 190                                   # ниже шапки канала


def el(f, t, a, b, kind, s, x, y, col=None, anchor="mm", dy=24, fade=0.35, glow=0, scale=1.0):
    """Как m.el, но заголовок сам ужимается, чтобы не вылезти за поле кадра."""
    if kind == "title":
        w_ = text_size(s, "Unbounded-Black", 80)[0] * scale
        maxw = (W - MARGIN - x) if anchor[0] == "l" else 2 * min(x - MARGIN, W - MARGIN - x)
        if w_ > maxw:
            scale *= maxw / w_
    return m.el(f, t, a, b, kind, s, x, y, col, anchor, dy, fade, glow, scale)


# ---------------------------------------------------------------- монтажный лист после первой минуты
SEQ2 = [7, 0.3, 8, 0.3, 9, 0.3, 10, 0.3, 11, 0.3, 12, 0.3, 13, 0.3, 14, 0.8, ("ch2", 3.0),
        15, 0.3, 16, 0.3, 17, 0.3, 18, 0.3, 19, 0.3, 20, 0.3, 21, 0.4, 22, 0.3, 23, 0.6, 24, 0.3, 25, 0.3,
        26, 0.3, 27, 0.3, 28, 0.8, ("ch3", 3.0),
        29, 0.3, 30, 0.3, 31, 0.3, 32, 0.3, 33, 0.3, 34, 0.3, 35, 0.3, 36, 0.3, 37, 0.8, ("ch4", 3.0),
        38, 0.3, 39, 0.3, 40, 0.3, 41, 0.3, 42, 0.3, 43, 0.8, ("ch5", 3.0),
        44, 0.3, 45, 0.3, 46, 0.3, 47, 0.3, 48, 0.3, 49, 0.3, 50, 0.3, 51, 0.3, 52, 0.4,
        53, 0.3, 54, 0.3, 55, 0.3, 56, 0.8, ("ch6", 3.4),
        57, 0.3, 58, 0.3, 59, 0.3, 60, 0.3, 61, 0.3, 62, 0.3, 63, 0.3, 64, 0.3, 65, 0.3, 66, 0.8, ("ch7", 3.4),
        67, 0.3, 68, 0.3, 69, 0.3, 70, 0.3, 71, 0.3, 72, 0.8, ("ch8", 3.4),
        73, 0.3, 74, 0.3, 75, 0.3, 76, 0.4, 77, 0.3, 78, 0.4, 79, 0.3, 80, 0.3, 81, 0.3, ("endscreen", 12.0)]

LINE, CUE, PLACE2 = dict(m.LINE), {}, []
_t = m.LINE[6].e + 0.3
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


def WT(ln, j, word):
    """Время слова внутри предложения (по доле символов)."""
    s, a, b = CL[ln][j]
    i = s.lower().find(word.lower())
    return LINE[ln].s + a + (b - a) * max(0, i) / max(1, len(s))


m.CH1_B[0] = S(7) - 0.1
SWITCH = S(7) + 0.5                         # до этого момента кадр рисует build_min1

# ---------------------------------------------------------------- главы-уведомления
CHAPTERS = {   # num, строка 1, строка 2, имя в шапке, заголовок пуша, текст пуша
    "ch2": ("2", "Откуда взялись", "ленты", "Откуда взялись ленты", None, "Двадцать лет назад"),
    "ch3": ("3", "Как алгоритм", "выбирает", "Как алгоритм выбирает", None, "Моя территория"),
    "ch4": ("4", "Что ещё", "показал Дуров", "Что ещё показал Дуров", None, "Там тоже много ИИ"),
    "ch5": ("5", "Моя", "кухня", "Моя кухня", None, "Не все карты, но многие"),
    "ch6": ("6", "Обложки", "за полсекунды", "Обложки", "Внеплановое уведомление", "Этого не было в плане"),
    "ch7": ("7", "Как не стать", "фабрикой мусора", "Три правила", "Внеплановое уведомление", "Ещё одно"),
    "ch8": ("8", "Эксперимент", "на ваших глазах", "Эксперимент", "Внеплановое уведомление", "Последнее. Важное"),
}
ORDER = ["ch2", "ch3", "ch4", "ch5", "ch6", "ch7", "ch8"]
HUD = [("1", "Что поменялось", m.S(6) - 0.3, CUE["ch2"].s - 0.1)]
for i, key in enumerate(ORDER):
    end = CUE[ORDER[i + 1]].s - 0.1 if i + 1 < len(ORDER) else S(78) - 0.2
    HUD.append((CHAPTERS[key][0], CHAPTERS[key][3], CUE[key].e - 0.1, end))
m.CH1_LEN = HUD[0][3] - HUD[0][2]


def hud(f, t):
    for num, name, a, b in HUD:
        k = win(t, a, b, 0.45)
        if k <= 0:
            continue
        if t < a + 0.5:
            m.chapter_hud(f, t, a, num, name, b - a)
        else:
            _hud_static(f, t, a, b, num, name, k)


def _hud_static(f, t, a, b, num, name, k):
    """Шапка с уходом: тот же рисунок, что m.chapter_hud, но с общей прозрачностью k."""
    dy = -24 * (1 - k)
    w = W - 2 * MARGIN
    over(f, m.plate(int(w), m.HUD_H, (23, 33, 43, 236), TH["edge"], 30), MARGIN, int(m.HUD_Y + dy), k)
    over(f, m.tg_avatar(84), MARGIN + 24, int(m.HUD_Y + 20 + dy), k)
    label(f, "ИИнсайд", MARGIN + 130, m.HUD_Y + 42 + dy, k, WHITE, "lm")
    label(f, f"{num} · {name}", MARGIN + 130, m.HUD_Y + 86 + dy, k, MUTED, "lm")
    qw = text_size(m.QUESTION.upper(), "Manrope-Bold", 34)[0]
    xq = W - MARGIN - 32 - qw
    over(f, rrect((6, 84), 3, VIO + (255,)), int(xq - 26), int(m.HUD_Y + 20 + dy), k)
    label(f, "Закреплено", xq, m.HUD_Y + 42 + dy, k, VIO, "lm")
    label(f, m.QUESTION, xq, m.HUD_Y + 86 + dy, k, WHITE, "lm")
    y = H - 64
    full = W - 2 * MARGIN
    p = min(1.0, max(0.0, (t - a) / (b - a)))
    over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
    fw = int(full * p)
    if fw > 6:
        over(f, rrect((fw, 6), 3, A() + (255,)), MARGIN, y - 3, k)
    over(f, rrect((18, 18), 9, A() + (255,)), int(MARGIN + fw - 9), y - 9, k)


def chapter_cards(f, t):
    for key in ORDER:
        c = CUE[key]
        if c.s - 0.2 <= t <= c.e + 0.2:
            num, l1, l2, _, head, body = CHAPTERS[key]
            hd = f"ИИнсайд · {head.lower()}" if head else None
            m.chapter_card(f, t, c, num, l1, l2, until=c.e - 0.1, head=hd, body=body)


# ---------------------------------------------------------------- кубик
LEFT = (SPLIT_L, CY + 40, 500)
CENTER = (CX, CY - 40, 460)
MK = [(m.S(6) - 0.4, (SPLIT_L, CY, 520)), (S(7) - 0.4, LEFT)]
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


# ---------------------------------------------------------------- общие элементы
def colx(f, t, b, items, x=RX, cy=CY + 40, anchor="lm"):
    """Стопка строк в правой колонке: items = [(kind, s, at, col)], центр по вертикали cy."""
    hs = {"label": 62, "text": 70, "title": 108, "gap": 28}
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


def bub(f, t, a, b, rows, x=RX, cy=CY + 40, w=RW, tail="l", y=None, **kw):
    """Пузырь-сообщение с хвостиком (центр по вертикали cy или верх y)."""
    if y is None:
        h, _ = m.panel_layout(w - (18 if tail else 0), rows)
        y = cy - h / 2
    return panel(f, t, a, b, x + (18 if tail == "l" else 0), y, w - (18 if tail else 0), rows, tail=tail, dx=0, dy=20, **kw)


def chip_row(f, t, items, x, y, b, gap=24, size=48, anchor="l", col=WHITE, edge=None, fill=None):
    """Ряд чипов без наложений: items = [(s, at)]."""
    ws = [chip_w(s, size) for s, _ in items]
    if anchor == "c":
        x = x - (sum(ws) + gap * (len(ws) - 1)) / 2
    for (s, at), w_ in zip(items, ws):
        kk = win(t, at, b, 0.3)
        chip(f, s, x + w_ / 2, y + 20 * (1 - kk), kk, col, edge, size=size, fill=fill)
        x += w_ + gap


def chip_col(f, t, items, x, y, b, step=104, col=WHITE, edge=None, fill=None, anchor="l"):
    """Столбик чипов: items = [(s, at)] сверху вниз от y."""
    for i, (s, at) in enumerate(items):
        kk = win(t, at, b, 0.3)
        w_ = chip_w(s)
        cx_ = x + w_ / 2 if anchor == "l" else x
        chip(f, s, cx_ + 30 * (1 - kk), y + i * step, kk, col, edge, fill=fill)


def struck(f, s, x, y, k, u, col=None, anchor="l"):
    """Чип, который зачёркивается (u: 0…1)."""
    w_ = chip_w(s)
    cx_ = x + w_ / 2 if anchor == "l" else x
    chip(f, s, cx_, y, k, TH["light"], TH["edge"])
    ww = int((w_ - 20) * max(0.0, min(1.0, u)))
    if ww > 4 and k > 0:
        over(f, rrect((ww, 6), 3, (col or RED) + (255,)), int(cx_ - w_ / 2 + 10), int(y - 3), k)


def fact_card(f, t, a, b, lines, cy=CY + 40):
    """«ФАКТ ОБО МНЕ» — фирменная плашка-пузырь."""
    rows = [("label", "Факт обо мне", VIO), ("gap", 6)] + [("text", s, WHITE, at) for s, at in lines]
    bub(f, t, a, b, rows, cy=cy)


def node(f, s, x, y, k, hot=False, size=48, col=None):
    """Узел схемы: плашка с текстом, центр (x, y)."""
    if k <= 0:
        return
    w_, _ = text_size(s, "Manrope-Bold", size)
    h_ = int(size * 1.9)
    c = col or A()
    e_ = c if hot else TH["edge"]
    fill = TH["fill"] if not hot else tuple(int(v * 0.32) for v in c) + (240,)
    over(f, m.plate(int(w_ + 64), h_, fill, e_, h_ // 2), int(x - w_ / 2 - 32), int(y - h_ / 2), k)
    put_text(f, s, x, y, "Manrope-Bold", size, WHITE, k, "mm")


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
    en.over(f, np.asarray(img, np.float32) / 255, int(xa), int(ya), k)


def bar(f, x, y, w, v, k, col=None, h=16):
    over(f, rrect((int(w), h), h // 2, (255, 255, 255, 40)), int(x), int(y - h / 2), k)
    fw = int(w * max(0.0, min(1.0, v)))
    if fw > h:
        over(f, rrect((fw, h), h // 2, (col or A()) + (255,)), int(x), int(y - h / 2), k)


@functools.lru_cache(32)
def cover(name, size):
    im = Image.open(HERE / "assets" / "covers" / f"{name}.png").convert("RGB").resize((size, size), Image.LANCZOS)
    a = np.asarray(im, np.float32) / 255
    return np.concatenate([a, m._mask(size, size)], 2)


def post(f, t, a, b, name, x, y, size=440, time_s="06:00", dx=40, dy=0, k_extra=1.0, deleted=0.0):
    """Пост канала, как в ленте Телеграма: шапка (аватарка, «ИИнсайд»), обложка, время. deleted → красная пометка."""
    k = win(t, a, b, 0.4) * k_extra
    if k <= 0:
        return 0
    pad = 22
    w, h = size + 2 * pad, size + 2 * pad + 160
    xx, yy = int(x + dx * (1 - k)), int(y + dy * (1 - k))
    over(f, rrect((w + 20, h + 20), 32, (0, 0, 0, 100)), xx - 10, yy - 4, k * 0.8)
    over(f, m.plate(w, h, (24, 37, 51, 250), TH["edge"], 28), xx, yy, k)
    over(f, m.tg_avatar(64), xx + pad, yy + 18, k)
    label(f, "ИИнсайд", xx + pad + 84, yy + 50, k, SKY, "lm")
    img = cover(name, size)
    if deleted > 0:
        g = img[..., :3].mean(2, keepdims=True)
        img = np.concatenate([img[..., :3] * (1 - 0.6 * deleted) + g * 0.6 * deleted * 0.6, img[..., 3:]], 2)
    over(f, img, xx + pad, yy + 100, k)
    label(f, time_s, xx + w - pad, yy + h - 34, k, MUTED, "rm")
    if deleted > 0:
        kd = k * deleted
        s_ = "Удалено автором"
        cw = text_size(s_.upper(), "Manrope-Bold", 34)[0] + 60
        over(f, rrect((int(cw), 72), 36, RED + (245,)), int(xx + w / 2 - cw / 2), int(yy + 100 + size / 2 - 36), kd)
        label(f, s_, xx + w / 2, yy + 100 + size / 2, kd, WHITE)
    return k


def tg_block(f, t, a, b, x=None, y=None):
    """QR телеграм-канала (плашка m.tg_card)."""
    m.tg_card(f, t, a, b, x if x is not None else W - MARGIN - m.TG_W, y if y is not None else CY - 250)


def year_chip(f, t, a, b, s, x=RX, y=TOP + 60):
    k = win(t, a, b, 0.35)
    if k > 0:
        w_ = chip_w(s)
        chip(f, s, x + w_ / 2, y + 20 * (1 - k), k, INK_ON, SKY, fill=SKY + (255,))


INK_ON = (14, 22, 33)

# =============================================================== ГЛАВА 1 (продолжение): что поменялось
# 7: подписки — двадцать комнат становятся одной
@scene
def l7(f, t):
    b = LINE[7].e + 0.2
    el(f, t, S(7), b, "label", "Вкладка «Добавленные»", RX, TOP + 70, SKY, "lm")
    el(f, t, S(7, 1), b, "text", "Все ваши каналы — в одном потоке", RX, TOP + 140, WHITE, "lm")
    # 20 комнат-квадратов → одна большая плашка
    u = ease((t - S(7, 3)) / 0.9)
    k = win(t, S(7, 2) - 0.1, b, 0.35)
    if k <= 0:
        return
    gx, gy = RX + 40, TOP + 230
    for i in range(20):
        r, c = divmod(i, 5)
        x0, y0 = gx + c * 170, gy + r * 130
        x1, y1 = gx + 250 + (i % 5) * 18, gy + 120 + (i // 5) * 18
        x_, y_ = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
        ki = k * min(1.0, ease((t - S(7, 2) - i * 0.04) / 0.3))
        over(f, m.plate(140, 100, (33, 48, 64, 240), TH["edge"], 20), int(x_), int(y_), ki * (1 - 0.85 * u))
        over(f, m.circle(40, SKY), int(x_ + 50), int(y_ + 30), ki * (1 - u))
    kk = min(k, u)
    if kk > 0:
        over(f, m.plate(620, 300, (43, 82, 120, 235), SKY, 30), int(gx + 140), int(gy + 60), kk)
        for j in range(3):
            m.chat_row(f, gx + 170, gy + 80 + j * 88, 560, "chan", kk, seed=30 + j, badge=False)
    el(f, t, S(7, 3) + 0.3, b, "text", "Двадцать комнат → одна", RX + 450, TOP + 760, VIO)


# 8: рекомендации — каналы, которых вы не знаете + темы
@scene
def l8(f, t):
    b = LINE[8].e + 0.2
    el(f, t, S(8), b, "label", "Вкладка «Для вас»", RX, TOP + 70, VIO, "lm")
    el(f, t, S(8, 1), b, "title", "Самое интересное", RX, TOP + 170, WHITE, "lm")
    k = win(t, S(8, 2), b, 0.35)
    for j in range(3):
        kj = min(k, ease((t - S(8, 2) - j * 0.2) / 0.35))
        if kj > 0:
            yy = TOP + 270 + j * 100
            over(f, m.plate(RW, 92, TH["fill"], TH["edge"], 22), int(RX + 30 * (1 - kj)), yy, kj)
            m.chat_row(f, RX + 10 + 30 * (1 - kj), yy, RW - 140, "chan", kj, seed=40 + j, badge=False)
            over(f, m.circle(52, VIO), int(RX + RW - 90), int(yy + 20), kj)
            over(f, rrect((24, 6), 3, WHITE + (255,)), int(RX + RW - 76), int(yy + 43), kj)
            over(f, rrect((6, 24), 3, WHITE + (255,)), int(RX + RW - 67), int(yy + 34), kj)
    el(f, t, S(8, 3), b, "text", "Телеграм решает сам", RX, TOP + 600, TH["light"], "lm")
    chip_row(f, t, [("Поиск", S(8, 4)), ("Игры", WT(8, 4, "игры")), ("Психология", WT(8, 4, "психология"))],
             RX, TOP + 700, b)


emo(S(8, 1), "sly")
emo(S(8, 3), "think")


# 9: оговорка — только Премиум
@scene
def l9(f, t):
    b = LINE[9].e + 0.2
    bub(f, t, S(9) - 0.1, b, [("label", "Важная оговорка", VIO), ("gap", 6),
                              ("text", "Пока лента только у тех", WHITE), ("text", "у кого Телеграм Премиум", WHITE),
                              ("gap", 10), ("text", "В большинстве стран", TH["light"], WT(9, 0, "большинстве"))],
        cy=CY - 60)
    k = win(t, S(9, 1), b, 0.35)
    chip(f, "Когда для всех — не сказали", RX + 450, CY + 250 + 20 * (1 - k), k, WHITE, VIO)


emo(S(9), "neutral")
emo(S(9, 1), "think")


# 10: каналы уезжают из чатов — в чатах остаются люди
PEOPLE = [("Мама", "chat"), ("Канал", "chan"), ("Друзья", "chat"), ("Канал", "chan"), ("Работа", "chat"), ("Канал", "chan")]


@scene
def l10(f, t):
    b = LINE[10].e + 0.2
    el(f, t, S(10), b, "label", "Третье изменение", RX, TOP + 60, SKY, "lm")
    k = win(t, S(10, 1) - 0.2, b, 0.35)
    if k <= 0:
        return
    px, py = RX, TOP + 120
    over(f, m.plate(520, 640, (23, 33, 43, 245), TH["edge"], 40), int(px + 30 * (1 - k)), py, k)
    label(f, "Чаты", px + 260 + 30 * (1 - k), py + 46, k, TH["light"])
    gone = ease((t - S(10, 1) - 0.6) / 0.9)
    people = [i for i, (_, c) in enumerate(PEOPLE) if c == "chat"]
    for i, (name, kind) in enumerate(PEOPLE):
        y0 = py + 90 + i * 88
        if kind == "chat":
            y1 = py + 90 + people.index(i) * 88
            yy = y0 + (y1 - y0) * ease((t - S(10, 1) - 1.0) / 0.7)
            m.chat_row(f, px + 20 + 30 * (1 - k), yy, 480, "chat", k, seed=i, badge=False)
            kn = min(k, ease((t - WT(10, 2, name.lower())) / 0.3))
            if kn > 0:
                chip(f, name, px + 640 + 20 * (1 - kn), yy + m.ROW_H / 2, kn, WHITE, (43, 62, 84))
        else:
            x_ = px + 20 + 30 * (1 - k) + 520 * gone
            m.chat_row(f, x_, y0 - 40 * math.sin(math.pi * gone), 480, "chan", k * (1 - gone), seed=i)
    kc = win(t, S(10, 3), b, 0.35)
    chip(f, "Каналы — в ленте", px + 760, py + 470 + 20 * (1 - kc), kc, WHITE, SKY)
    kq = win(t, S(10, 4), b, 0.35)
    chip(f, "Важное не теряется", px + 760, py + 580 + 20 * (1 - kq), kq, INK_ON, SKY, fill=SKY + (255,))


emo(S(10, 2), "happy")


# 11: подвох
@scene
def l11(f, t):
    b1 = S(11, 4) - 0.2
    el(f, t, S(11), b1, "title", "Подвох", RX, TOP + 110, ORANGE, "lm", glow=8)
    steps = [("Подписались прямо из ленты", "Канал только в «Добавленных»", S(11, 1)),
             ("Чтобы канал был в чатах", "Ещё кнопка «Добавить в чаты»", S(11, 2)),
             ("Отписаться", "Теперь в два шага", S(11, 3))]
    for i, (a_, b_, at) in enumerate(steps):
        kk = win(t, at, b1, 0.35)
        if kk <= 0:
            continue
        y = TOP + 250 + i * 150
        over(f, m.plate(RW, 128, TH["fill"], TH["edge"], 26), int(RX + 30 * (1 - kk)), y, kk)
        label(f, a_, RX + 36 + 30 * (1 - kk), y + 40, kk, MUTED, "lm")
        text(f, b_, RX + 36 + 30 * (1 - kk), y + 88, kk, WHITE, "lm")
    b = LINE[11].e + 0.2
    bub(f, t, S(11, 4), b, [("label", "Для авторов каналов", ORANGE), ("gap", 6),
                            ("text", "Подписчик из ленты", WHITE), ("text", "другой подписчик", WHITE),
                            ("gap", 12), ("text", "Читает между делом", TH["light"], S(11, 5)),
                            ("text", "среди сотни других", TH["light"], S(11, 5) + 0.3)])


emo(S(11), "sly")
emo(S(11, 4), "think")


# 12: масштаб — миллиард (фото Дурова с Викисклада)
@scene
def l12(f, t):
    b = LINE[12].e + 0.2
    b1 = S(12, 3) - 0.2
    media(f, t, S(12) - 0.1, b1, "durov-portrait.jpg", RX, TOP + 20, 380, 520, cap="Викисклад", fy=0.25, zoom=0.06)
    x2 = RX + 420
    el(f, t, S(12, 1), b1, "label", "Март 2025 · Дуров", x2, TOP + 80, SKY, "lm")
    el(f, t, S(12, 1) + 0.4, b1, "title", "1 млрд+", x2, TOP + 190, WHITE, "lm", glow=10)
    el(f, t, WT(12, 1, "активных"), b1, "text", "Активных в месяц", x2, TOP + 290, TH["light"], "lm")
    k = win(t, S(12, 2), b1, 0.35)
    if k > 0:
        chip(f, "Его цифра", x2 + chip_w("Его цифра") / 2, TOP + 400 + 20 * (1 - k), k, WHITE, ORANGE)
        chip(f, "Не проверено", x2 + chip_w("Не проверено") / 2, TOP + 500 + 20 * (1 - k), k, WHITE, ORANGE)
    colx(f, t, b, [("label", "Даже если половина", S(12, 3), SKY), ("text", "Хоть раз откроет ленту", S(12, 3) + 0.4, WHITE),
                   ("gap",), ("title", "Самая большая", WT(12, 3, "самая"), WHITE),
                   ("title", "витрина каналов", WT(12, 3, "витрина"), SKY)])


emo(S(12), "surprised")
emo(S(12, 2), "think")
emo(S(12, 3), "happy")


# 13: факт обо мне
@scene
def l13(f, t):
    fact_card(f, t, S(13) - 0.1, LINE[13].e + 0.2,
              [("Когда вышла лента", S(13) + 0.3), ("у меня не было даже канала", WT(13, 0, "не было")),
               ("Терять нечего", S(13, 1)), ("Только находить", S(13, 2))])


emo(S(13), "happy")
emo(S(13, 2), "sly")


# 14: причина подписаться №1 + QR
@scene
def l14(f, t):
    b = LINE[14].e + 0.4
    el(f, t, S(14), b, "label", "Причина подписаться № 1", RX, TOP + 70, VIO, "lm")
    bub(f, t, S(14, 1), b, [("text", "Подписка — единственное", WHITE), ("text", "что алгоритм", WHITE),
                            ("text", "у вас не отнимет", SKY)], y=TOP + 140, w=RW - m.TG_W - 30)
    k1 = win(t, S(14, 3), b, 0.3)
    k2 = win(t, S(14, 4), b, 0.3)
    chip(f, "«Для вас» — лотерея", RX + chip_w("«Для вас» — лотерея") / 2, TOP + 560 + 20 * (1 - k1), k1, TH["light"])
    chip(f, "Подписка — гарантия", RX + chip_w("Подписка — гарантия") / 2, TOP + 670 + 20 * (1 - k2), k2, INK_ON, SKY,
         fill=SKY + (255,))
    tg_block(f, t, S(14, 1) + 0.3, b, y=TOP + 80)


emo(S(14), "determined")
emo(S(14, 3), "sly")
emo(S(14, 4), "happy")
mk(CUE["ch2"].s - 0.6, None)

# =============================================================== ГЛАВА 2: откуда взялись ленты
mk(S(15) - 0.4, LEFT)


@scene
def l15(f, t):
    b = LINE[15].e + 0.2
    colx(f, t, b, [("label", "Чтобы понять, почему это важно", S(15), SKY), ("title", "Двадцать лет", S(15) + 0.4, WHITE),
                   ("title", "назад", WT(15, 0, "назад"), SKY)])


emo(S(15), "think")


# 16: Фейсбук 2006 — фото Цукерберга (Викисклад)
@scene
def l16(f, t):
    b = LINE[16].e + 0.2
    year_chip(f, t, S(16) - 0.1, b, "Сентябрь 2006")
    media(f, t, S(16, 1) - 0.2, b, "zuckerberg-2005.jpg", RX + 520, TOP + 30, 380, 470, cap="Викисклад", fy=0.2, zoom=0.06)
    el(f, t, S(16, 1), b, "text", "Фейсбук запускает", RX, TOP + 170, TH["light"], "lm")
    el(f, t, S(16, 1) + 0.3, b, "text", "«Ленту новостей»", RX, TOP + 240, WHITE, "lm")
    k = win(t, S(16, 2), b, 0.35)
    if k > 0:   # квартиры в подъезде: 6 дверей, по которым надо ходить
        for i in range(6):
            r, c = divmod(i, 3)
            ki = min(k, ease((t - S(16, 2) - i * 0.12) / 0.3))
            x0, y0 = RX + c * 160, TOP + 330 + r * 120
            u = ease((t - S(16, 4)) / 0.8)
            x0 = x0 + (RX + 160 - x0) * u
            y0 = y0 + (TOP + 390 - y0) * u
            over(f, m.plate(130, 100, (33, 48, 64, 240), TH["edge"], 18), int(x0), int(y0), ki)
            over(f, rrect((12, 12), 6, ORANGE + (255,)), int(x0 + 100), int(y0 + 46), ki * (1 - u))
    el(f, t, S(16, 3), b, "text", "Как обходить квартиры", RX, TOP + 630, TH["light"], "lm")
    el(f, t, S(16, 4), b, "text", "А тут всё в одном месте", RX, TOP + 720, SKY, "lm")


# 17: бунт
@scene
def l17(f, t):
    b = LINE[17].e + 0.2
    b1 = S(17, 4) - 0.2
    el(f, t, S(17), b1, "title", "Бунт", RX, TOP + 110, RED, "lm", glow=10)
    k = win(t, S(17, 1), b1, 0.35)
    if k > 0:
        n = int(min(1.0, (t - S(17, 1)) / 1.6) * 1000000)
        label(f, "Группа против ленты", RX, TOP + 230, k, MUTED, "lm")
        title(f, f"{n:,}".replace(",", " ") + ("+" if n >= 1000000 else ""), RX, TOP + 320, k, WHITE, "lm")
    k2 = win(t, S(17, 2), b1, 0.35)
    chip(f, "«Это слежка!»", RX + chip_w("«Это слежка!»") / 2, TOP + 460 + 20 * (1 - k2), k2, WHITE, RED)
    k3 = win(t, S(17, 3), b1, 0.35)
    chip(f, "Цукерберг извиняется", RX + chip_w("Цукерберг извиняется") / 2, TOP + 570 + 20 * (1 - k3), k3, WHITE)
    colx(f, t, b, [("label", "Через несколько лет", S(17, 4), SKY), ("title", "Без ленты", S(17, 4) + 0.4, WHITE),
                   ("title", "соцсети нет", WT(17, 4, "соцсеть"), SKY)])


emo(S(17), "surprised")
emo(S(17, 4), "sly")


# 18: Телеграм 2015 — каналы без алгоритма (фото Дурова 2013, Викисклад)
@scene
def l18(f, t):
    b = LINE[18].e + 0.2
    year_chip(f, t, S(18) - 0.1, b, "2015")
    media(f, t, S(18, 1) - 0.2, S(18, 4) - 0.2, "durov-2013.jpg", RX + 520, TOP + 30, 380, 300,
          cap="Викисклад", fx=0.3, fy=0.4, zoom=0.06)
    el(f, t, S(18, 1), S(18, 4) - 0.2, "text", "Телеграм запускает", RX, TOP + 170, WHITE, "lm")
    el(f, t, S(18, 1) + 0.3, S(18, 4) - 0.2, "title", "Каналы", RX, TOP + 270, SKY, "lm")
    k = win(t, S(18, 2), S(18, 4) - 0.2, 0.35)
    if k > 0:
        node(f, "Автор", RX + 120, TOP + 470, k)
        arrow(f, (RX + 240, TOP + 470), (RX + 400, TOP + 470), k, SKY, p=ease((t - S(18, 2) - 0.3) / 0.5))
        node(f, "Подписчики", RX + 590, TOP + 470, min(k, ease((t - WT(18, 2, "подписчики")) / 0.3)))
        kk = win(t, S(18, 3), S(18, 4) - 0.2, 0.35)
        for i in range(3):
            ki = min(kk, ease((t - S(18, 3) - i * 0.25) / 0.3))
            over(f, m.plate(RW, 70, TH["fill"], TH["edge"], 18), int(RX), int(TOP + 550 + i * 82), ki)
            label(f, f"Пост {i + 1}", RX + 30, TOP + 585 + i * 82, ki, SKY, "lm")
            over(f, rrect((420, 14), 7, (236, 242, 250, 200)), int(RX + 220), int(TOP + 578 + i * 82), ki)
    colx(f, t, b, [("label", "Вот что делало Телеграм особенным", S(18, 4), SKY),
                   ("title", "Никто не решал", S(18, 4) + 0.4, WHITE),
                   ("title", "за вас", WT(18, 4, "за вас"), SKY)])


emo(S(18, 4), "happy")


# 19: Инстаграм 2016
@scene
def l19(f, t):
    b = LINE[19].e + 0.2
    year_chip(f, t, S(19) - 0.1, b, "2016")
    el(f, t, S(19, 1), b, "text", "Инстаграм: лента", RX, TOP + 170, WHITE, "lm")
    el(f, t, S(19, 1) + 0.3, b, "text", "больше не по времени", RX, TOP + 240, WHITE, "lm")
    k = win(t, S(19, 2), b, 0.35)
    if k > 0:
        node(f, "Порядок решает алгоритм", RX + 450, TOP + 360, k, hot=True, col=VIO)
    k3 = win(t, S(19, 3), b, 0.35)
    chip(f, "Пользователи злятся", RX + chip_w("Пользователи злятся") / 2, TOP + 470 + 20 * (1 - k3), k3, WHITE, RED)
    k4 = win(t, S(19, 4), b, 0.35)
    chip(f, "Вернули «по времени»", RX + chip_w("Вернули «по времени»") / 2, TOP + 580 + 20 * (1 - k4), k4, WHITE, GREEN)
    k5 = win(t, S(19, 5), b, 0.35)
    if k5 > 0:
        struck(f, "По умолчанию", RX, TOP + 690 + 20 * (1 - k5), k5, ease((t - S(19, 5) - 0.3) / 0.4))


emo(S(19, 3), "think")
emo(S(19, 5), "sly")


# 20: узор — цикл
CYCLE = [("Добавили алгоритм", 0), ("Возмущение", 1), ("Привыкли", 2), ("Авторы под правила", 3)]


@scene
def l20(f, t):
    b = LINE[20].e + 0.2
    el(f, t, S(20), b, "title", "Видите узор?", RX + 450, TOP + 90, WHITE)
    ats = [S(20, 2), S(20, 2) + 1.0, S(20, 3), S(20, 4)]
    pts = [(RX + 450, TOP + 260), (RX + 720, TOP + 450), (RX + 450, TOP + 640), (RX + 180, TOP + 450)]
    for i, (s, _) in enumerate(CYCLE):
        k = win(t, ats[i], b, 0.35)
        node(f, s, pts[i][0], pts[i][1], k, hot=(i == 3), col=VIO, size=48 if len(s) < 14 else 48)
    for i in range(4):
        p0, p1 = pts[i], pts[(i + 1) % 4]
        k = win(t, ats[(i + 1) % 4] - 0.2 if i < 3 else ats[3] + 0.6, b, 0.35)
        mx, my = (p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2
        dx, dy = (p1[0] - p0[0]) * 0.18, (p1[1] - p0[1]) * 0.18
        arrow(f, (mx - dx, my - dy), (mx + dx, my + dy), k, SKY)


mk(S(20) - 0.4, None)
mk(S(21) - 0.4, LEFT)


# 21: 2026 — последний большой мессенджер (фото сцены, Blockchain Life)
@scene
def l21(f, t):
    b = LINE[21].e + 0.2
    year_chip(f, t, S(21) - 0.1, b, "2026")
    media(f, t, S(21, 1) - 0.2, b, "src/bl-durov-stage.jpg", RX, TOP + 140, RW, 400, cap="Фото: Блокчейн Лайф",
          fy=0.45, zoom=0.08)
    el(f, t, S(21, 1), b, "text", "Последний без алгоритма", RX, TOP + 600, WHITE, "lm")
    el(f, t, WT(21, 1, "тоже"), b, "text", "тоже заводит рекомендации", RX, TOP + 670, SKY, "lm")
    k = win(t, S(21, 2), b, 0.35)
    chip(f, "Дуров: «будет по-другому»", RX + 450, TOP + 780 + 20 * (1 - k), k, WHITE, VIO)


emo(S(21, 2), "think")


# 22–24: что Дуров говорил со сцены (фото сцены + цитаты)
@scene
def l22(f, t):
    b = LINE[22].e + 0.2
    media(f, t, S(22) - 0.1, b, "src/bl-durov-live.jpg", RX, TOP + 20, 400, 480, cap="Блокчейн Лайф",
          crop=(0, 60, 400, 450), fy=0.2, zoom=0.05)
    x2 = RX + 440
    el(f, t, S(22), b, "label", "Дуров со сцены", x2, TOP + 60, SKY, "lm")
    k = win(t, S(22, 1), b, 0.35)
    if k > 0:
        panel(f, t, S(22, 1), b, x2, TOP + 110, RW - 440,
              [("text", "«Лента не для того", WHITE), ("text", "чтобы на неё", WHITE), ("text", "подсаживались»", WHITE)])
    k2 = win(t, S(22, 2), b, 0.35)
    if k2 > 0:
        panel(f, t, S(22, 2), b, RX, TOP + 560, RW, [("text", "Она должна информировать", SKY), ("text", "и вдохновлять", SKY)])


emo(S(22), "neutral")
mk(S(23) - 0.5, None)


@scene
def l23(f, t):
    """Самая цитируемая фраза: крупно, по центру, с часами 5:00 и вспышкой «баг»."""
    b = LINE[23].e + 0.5
    el(f, t, S(23) - 0.2, b, "label", "Самая цитируемая фраза", CX, TOP + 40, VIO)
    el(f, t, S(23) + 0.8, b, "text", "«Если вы застряли в нашей ленте…»", CX, TOP + 120, WHITE)
    k = win(t, WT(23, 0, "если"), b, 0.35)
    if k > 0:
        hh = min(5.0, max(0.0, (t - WT(23, 0, "если")) / 1.6 * 5))
        clock = f"{int(hh)}:{int((hh % 1) * 60):02d}"
        put_text(f, clock, CX, CY - 30 + 20 * (1 - k), "Unbounded-Black", 80, WHITE, k, "mm")
        text(f, "Часов в ленте", CX, CY + 60 + 20 * (1 - k), k, TH["light"])
    kb = win(t, WT(23, 0, "это баг"), b, 0.25)
    if kb > 0:
        jit = 0
        tb = t - WT(23, 0, "это баг")
        if tb < 0.5:
            jit = int(math.sin(tb * 90) * 10 * (1 - tb / 0.5))
        w_ = text_size("Это баг", "Unbounded-Black", 80)[0] + 120
        over(f, m.plate(int(w_), 140, RED + (235,), RED, 70), int(CX - w_ / 2 + jit), int(CY + 140), kb)
        title(f, "Это баг", CX + jit, CY + 210, kb, WHITE)


@scene
def l24(f, t):
    b = LINE[24].e + 0.2
    b1 = S(24, 2) - 0.15
    el(f, t, S(24), b1, "label", "Ещё со сцены", CX, TOP + 90, SKY)
    k1 = win(t, S(24), b1, 0.35)
    chip(f, "Не выжимать внимание", CX, TOP + 230 + 20 * (1 - k1), k1, WHITE)
    k2 = win(t, S(24, 1), b1, 0.35)
    chip(f, "Мы не Кремниевая долина", CX - 330, TOP + 370 + 20 * (1 - k2), k2, WHITE)
    k3 = win(t, WT(24, 1, "Телеграм не"), b1, 0.35)
    chip(f, "Телеграм не Фейсбук", CX + 380, TOP + 370 + 20 * (1 - k3), k3, WHITE, VIO)
    el(f, t, S(24, 2), b, "label", "Продвигать обещают", CX, TOP + 260, SKY)
    chip_row(f, t, [("Оригинальное", WT(24, 2, "оригинальное")), ("Познавательное", WT(24, 2, "познавательное")),
                    ("Вдохновляющее", WT(24, 2, "вдохновляющее"))], CX, TOP + 400, b, anchor="c", col=INK_ON,
             edge=SKY, fill=SKY + (255,))


mk(S(25) - 0.4, CENTER)


@scene
def l25(f, t):
    b = LINE[25].e + 0.2
    chip(f, "Звучит красиво", CX, TOP + 70 + 20 * (1 - win(t, S(25), b, 0.3)), win(t, S(25), b, 0.3))
    k = win(t, S(25, 1), b, 0.35)
    bw = 900
    if k > 0:
        bub(f, t, S(25, 1), b, [("text", "Но я, как нейросеть", WHITE), ("text", "скажу, в чём сложность", SKY)],
            x=CX - bw / 2, y=CY + 230, w=bw)


emo(S(25), "happy")
emo(S(25, 1), "determined")
mk(S(26) - 0.4, LEFT)


# 26: что измеряешь, то и растишь
@scene
def l26(f, t):
    b = LINE[26].e + 0.2
    el(f, t, S(26), b, "label", "Алгоритму нужно измерять", RX, TOP + 60, SKY, "lm")
    ms = [("Секунды просмотра", WT(26, 1, "сколько секунд"), 0.8, GREEN), ("Нажатия", WT(26, 1, "нажали"), 0.6, GREEN),
          ("Долистали ли", WT(26, 1, "долистали"), 0.7, GREEN),
          ("«Познавательно»", S(26, 2), None, ORANGE), ("«Вдохновляет»", S(26, 3), None, ORANGE)]
    for i, (s, at, v, col) in enumerate(ms):
        k = win(t, at, b, 0.3)
        if k <= 0:
            continue
        y = TOP + 140 + i * 104
        over(f, m.plate(RW, 88, TH["fill"], TH["edge"], 22), int(RX + 30 * (1 - k)), int(y), k)
        text(f, s, RX + 36 + 30 * (1 - k), y + 44, k, WHITE, "lm")
        if v is not None:
            bar(f, RX + 540, y + 44, 320, v * ease((t - at) / 0.6), k, col)
        else:
            put_text(f, "?", RX + RW - 60, y + 44, "Unbounded-Black", 80, col, k, "mm")
    k = win(t, S(26, 4), b, 0.35)
    chip(f, "Нет такого датчика", RX + chip_w("Нет такого датчика") / 2, TOP + 680 + 20 * (1 - k), k, WHITE, ORANGE)
    k2 = win(t, S(26, 5), b, 0.35)
    chip(f, "Что измеряешь, то и растишь", RX + chip_w("Что измеряешь, то и растишь") / 2, TOP + 790 + 20 * (1 - k2), k2,
         INK_ON, SKY, fill=SKY + (255,))


emo(S(26), "think")
emo(S(26, 4), "sly")


# 27: как измерять пользу — не объяснили; риск кликбейта
@scene
def l27(f, t):
    b = LINE[27].e + 0.2
    bub(f, t, S(27) - 0.1, b, [("label", "Как измерять пользу?", SKY), ("text", "Компания не объяснила", WHITE)],
        y=TOP + 40)
    bub(f, t, S(27, 1), b, [("label", "Издания пишут", MUTED), ("text", "Непонятно, как ранжируются", WHITE),
                            ("text", "и сдержат ли обещание", WHITE)], y=TOP + 270)
    k = win(t, S(27, 2), b, 0.35)
    if k > 0:
        label(f, "Прямой риск", RX, TOP + 600, k, RED, "lm")
        w_ = text_size("Кликбейт", "Unbounded-Black", 80)[0] + 100
        over(f, m.plate(int(w_), 130, RED + (60,), RED, 30), int(RX + 30 * (1 - k)), int(TOP + 650), k)
        title(f, "Кликбейт", RX + 50 + 30 * (1 - k), TOP + 715, k, WHITE, "lm")


emo(S(27, 2), "surprised")


# 28: код закрыт — но ленты устроены похоже
@scene
def l28(f, t):
    b = LINE[28].e + 0.3
    colx(f, t, b, [("label", "Моя позиция", S(28), SKY), ("text", "Как устроена эта лента", S(28, 1), WHITE),
                   ("text", "не знаю. Код закрыт", S(28, 2), TH["light"]), ("gap",),
                   ("text", "Как устроены ленты вообще", S(28, 3), WHITE), ("title", "Знаю", WT(28, 3, "знаю"), SKY),
                   ("gap",), ("text", "Давайте покажу", S(28, 4), VIO)])


emo(S(28), "neutral")
emo(S(28, 3), "determined")
emo(S(28, 4), "sly")
mk(CUE["ch3"].s - 0.6, None)

# =============================================================== ГЛАВА 3: как алгоритм выбирает
mk(S(29) - 0.4, LEFT)


@scene
def l29(f, t):
    b = LINE[29].e + 0.2
    bub(f, t, S(29) - 0.1, b, [("label", "Важно", ORANGE), ("gap", 6), ("text", "Как обычно работают", WHITE),
                               ("text", "рекомендательные системы", WHITE), ("gap", 12),
                               ("text", "Не код Телеграма", TH["light"], S(29, 1)),
                               ("text", "а общий принцип", TH["light"], S(29, 1) + 0.3)])


mk(S(30) - 0.5, None)
STEPS = [("1", "Кандидаты", 30), ("2", "Оценка", 31), ("3", "Правила", 32), ("4", "Сигналы", 33)]
FUN_A, FUN_B = S(30) - 0.2, LINE[33].e + 0.2


def steps_bar(f, t):
    """Конвейер ленты: 4 шага сверху, текущий подсвечен."""
    k = win(t, FUN_A, FUN_B, 0.4)
    if k <= 0:
        return
    ws = [chip_w(f"{n} · {s}") for n, s, _ in STEPS]
    gap = 70
    x = CX - (sum(ws) + gap * 3) / 2
    for i, ((n, s, ln), w_) in enumerate(zip(STEPS, ws)):
        cur = LINE[ln].s - 0.2 <= t < (LINE[STEPS[i + 1][2]].s - 0.2 if i < 3 else FUN_B)
        done = t >= (LINE[STEPS[i + 1][2]].s - 0.2 if i < 3 else 1e9)
        ki = min(k, ease((t - LINE[ln].s + 0.4) / 0.35)) if t < LINE[ln].s else k
        if ki <= 0:
            x += w_ + gap
            continue
        fill = SKY + (255,) if cur else (TH["fill"] if not done else (43, 82, 120, 235))
        chip(f, f"{n} · {s}", x + w_ / 2, TOP + 50, ki, INK_ON if cur else WHITE, SKY if (cur or done) else None, fill=fill)
        kn = k if i == 3 or t >= LINE[STEPS[i + 1][2]].s else min(k, ease((t - LINE[STEPS[i + 1][2]].s + 0.4) / 0.35))
        if i < 3 and kn > 0:
            arrow(f, (x + w_ + 12, TOP + 50), (x + w_ + gap - 12, TOP + 50), min(ki, kn), MUTED, width=4)
        x += w_ + gap


@scene
def funnel(f, t):
    steps_bar(f, t)


# 30: кандидаты — миллионы → тысяча
@scene
def l30(f, t):
    b = LINE[30].e + 0.2
    k = win(t, S(30, 1), b, 0.35)
    if k <= 0:
        return
    rnd = np.random.default_rng(3)
    pts = rnd.uniform(0, 1, (220, 2))
    u = ease((t - S(30, 3)) / 1.4)
    for i, (px, py) in enumerate(pts):
        x0, y0 = MARGIN + 40 + px * 760, TOP + 160 + py * 520
        keep = i % 9 == 0
        if keep:
            x1, y1 = 1180 + (i // 9 % 5) * 70, TOP + 300 + (i // 45) * 80
            x_, y_ = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
            col, a_ = SKY, 1.0
        else:
            x_, y_ = x0 + 260 * u, y0
            col, a_ = MUTED, 1 - u
        over(f, m.circle(14, col), int(x_), int(y_), k * a_)
    label(f, "Миллионы постов в день", MARGIN + 420, TOP + 740, k, MUTED)
    el(f, t, S(30, 2), S(30, 3) - 0.1, "text", "Сравнить всё со всеми — невозможно", 1340, TOP + 150, TH["light"])
    kk = win(t, S(30, 3) + 0.6, b, 0.35)
    if kk > 0:
        label(f, "Быстрый отбор", 1340, TOP + 150, kk, SKY)
        title(f, "≈ 1000", 1340, TOP + 640, kk, WHITE)
        text(f, "Постов-кандидатов", 1340, TOP + 730, kk, TH["light"])
    chip_row(f, t, [("Тема", WT(30, 4, "по теме")), ("Язык", WT(30, 4, "по языку")),
                    ("Похожие люди", WT(30, 4, "похожие"))], 1340, TOP + 840, b, anchor="c", size=48)


# 31: оценка — карта смыслов (точки: вы и посты)
CL_POS = {"Игры": (0.75, 0.3), "Космос": (0.25, 0.25), "Кулинария": (0.3, 0.75), "Нейросети": (0.72, 0.75)}


@scene
def l31(f, t):
    b = LINE[31].e + 0.2
    b1 = S(31, 2) - 0.2
    el(f, t, S(31), b1, "label", "Каждому из тысячи — оценка", CX, TOP + 200, SKY)
    k = win(t, S(31, 1), b1, 0.35)
    if k > 0:
        for i, (s, v) in enumerate([("Пост про игры", 0.92), ("Пост про космос", 0.41), ("Пост про рецепты", 0.12)]):
            ki = min(k, ease((t - S(31, 1) - i * 0.3) / 0.3))
            y = TOP + 300 + i * 120
            over(f, m.plate(1100, 96, TH["fill"], TH["edge"], 24), int(CX - 550), int(y), ki)
            text(f, s, CX - 510, y + 48, ki, WHITE, "lm")
            bar(f, CX + 50, y + 48, 300, v * ease((t - S(31, 1) - i * 0.3) / 0.8), ki, SKY if v > 0.5 else MUTED)
            label(f, f"{int(v * 100)}%", CX + 470, y + 48, ki, WHITE, "rm")
    # карта смыслов
    a2 = S(31, 2) - 0.1
    k2 = win(t, a2, b, 0.4)
    if k2 <= 0:
        return
    mx, my, mw, mh = CX - 660, TOP + 120, 800, 680
    over(f, m.plate(mw, mh, (20, 30, 42, 240), TH["edge"], 30), int(mx), int(my), k2)
    label(f, "Карта смыслов", mx + 40, my + 50, k2, SKY, "lm")
    rnd = np.random.default_rng(8)
    for name, (cx_, cy_) in CL_POS.items():
        kc = min(k2, ease((t - S(31, 3)) / 0.5))
        for j in range(7):
            px = mx + (cx_ + rnd.normal(0, 0.05)) * mw
            py = my + 60 + (cy_ + rnd.normal(0, 0.05)) * (mh - 80)
            hot = name == "Игры" and t > S(31, 8)
            over(f, m.circle(18 if not hot else 24, SKY if hot else MUTED), int(px), int(py), kc)
        label(f, name, mx + cx_ * mw, my + 60 + cy_ * (mh - 80) + 70, kc, TH["light"])
    kv = min(k2, ease((t - S(31, 6)) / 0.4))
    if kv > 0:
        u = ease((t - S(31, 7) - 0.5) / 1.6)
        sx, sy = mx + mw * 0.45, my + 60 + (mh - 80) * 0.55
        ex, ey = mx + mw * 0.66, my + 60 + (mh - 80) * 0.36
        vx, vy = sx + (ex - sx) * u, sy + (ey - sy) * u
        g = radial(60, VIO, 2.0)
        screen(f, g, int(vx - g.shape[1] / 2), int(vy - g.shape[0] / 2), 0.7 * kv)
        over(f, m.circle(40, VIO), int(vx - 20), int(vy - 20), kv)
        chip(f, "Вы", vx, vy - 70, kv, WHITE, VIO)
    xr = CX + 200
    el(f, t, S(31, 2), b, "text", "Модели, похожие на меня", xr, TOP + 200, WHITE, "lm")
    el(f, t, S(31, 4), b, "text", "Подробнее — в ролике 2", xr, TOP + 300, VIO, "lm")
    el(f, t, S(31, 6), b, "text", "Точки — вы и посты", xr, TOP + 480, WHITE, "lm")
    el(f, t, S(31, 7), b, "text", "Читаете про игры", xr, TOP + 580, TH["light"], "lm")
    el(f, t, S(31, 7) + 0.4, b, "text", "сдвигаетесь к играм", xr, TOP + 650, TH["light"], "lm")
    el(f, t, S(31, 8), b, "text", "Посты рядом — выше", xr, TOP + 760, SKY, "lm")


# 32: правила сверху
@scene
def l32(f, t):
    b = LINE[32].e + 0.2
    b1 = S(32, 4) - 0.1
    rules = [("Не больше двух постов подряд от канала", S(32, 1)), ("Не показывать уже виденное", S(32, 2)),
             ("Разбавлять знакомое новым", S(32, 3))]
    for i, (s, at) in enumerate(rules):
        k = win(t, at, b1, 0.35)
        if k <= 0:
            continue
        y = TOP + 200 + i * 130
        over(f, m.plate(1300, 108, TH["fill"], TH["edge"], 26), int(CX - 650 + 30 * (1 - k)), int(y), k)
        over(f, m.circle(48, SKY), int(CX - 620 + 30 * (1 - k)), int(y + 30), k)
        put_text(f, str(i + 1), CX - 596 + 30 * (1 - k), y + 54, "Manrope-Bold", 34, INK_ON, k, "mm")
        text(f, s, CX - 540 + 30 * (1 - k), y + 54, k, WHITE, "lm")
    k = win(t, S(32, 4), b, 0.4)
    if k > 0:
        panel(f, t, S(32, 4), b, CX - 650, TOP + 300, 1300,
              [("label", "Тут прячутся обещания Дурова", VIO), ("gap", 8),
               ("text", "«Польза» может быть правилом сверху", WHITE), ("text", "а не частью оценки", SKY)], tail="l")


# 33: сигналы
@scene
def l33(f, t):
    b = LINE[33].e + 0.2
    el(f, t, S(33) + 0.3, b, "title", "Самое важное", CX, TOP + 200, WHITE)
    el(f, t, S(33, 1), b, "text", "Алгоритм учится на том, что вы делаете", CX, TOP + 320, TH["light"])
    k1 = win(t, S(33, 2), b, 0.35)
    if k1 > 0:
        over(f, m.plate(620, 300, (99, 212, 130, 40), GREEN, 34), int(CX - 680), int(TOP + 420 + 20 * (1 - k1)), k1)
        put_text(f, "+", CX - 370, TOP + 520 + 20 * (1 - k1), "Unbounded-Black", 80, GREEN, k1, "mm")
        text(f, "Задержались на посте", CX - 370, TOP + 640 + 20 * (1 - k1), k1, WHITE)
    k2 = win(t, S(33, 3), b, 0.35)
    if k2 > 0:
        over(f, m.plate(620, 300, RED + (40,), RED, 34), int(CX + 60), int(TOP + 420 + 20 * (1 - k2)), k2)
        put_text(f, "−", CX + 370, TOP + 520 + 20 * (1 - k2), "Unbounded-Black", 80, RED, k2, "mm")
        text(f, "Пролистали за 0,5 с", CX + 370, TOP + 640 + 20 * (1 - k2), k2, WHITE)


mk(S(34) - 0.4, LEFT)


# 34: первая доля секунды
@scene
def l34(f, t):
    b = LINE[34].e + 0.2
    b1 = S(34, 2) - 0.1
    colx(f, t, b1, [("label", "А теперь главное", S(34), VIO), ("text", "Какая доля секунды решает", S(34, 1), WHITE),
                    ("text", "остановитесь или пролистаете?", S(34, 1) + 0.5, WHITE)])
    k = win(t, S(34, 2), b, 0.3)
    if k > 0:
        sc = 1 + 0.25 * (1 - ease((t - S(34, 2)) / 0.4))
        title(f, "Первая", RX + 450, TOP + 230, k, SKY, glow=14, scale=sc)
    k2 = win(t, S(34, 3), b, 0.35)
    if k2 > 0:
        struck(f, "Текст", RX + 450, TOP + 420 + 20 * (1 - k2), k2, ease((t - WT(34, 3, "не читаете")) / 0.4), anchor="c")
    chip_row(f, t, [("Картинка", WT(34, 4, "картинку")), ("Заголовок", WT(34, 4, "заголовок"))], RX + 450, TOP + 560, b,
             anchor="c", col=INK_ON, edge=SKY, fill=SKY + (255,))


emo(S(34), "determined")
emo(S(34, 2), "surprised")


# 35: холодный старт — график показов
@scene
def l35(f, t):
    b = LINE[35].e + 0.2
    el(f, t, S(35), b, "label", "Каждому новому каналу", RX, TOP + 60, SKY, "lm")
    el(f, t, S(35) + 0.4, b, "title", "Холодный старт", RX, TOP + 160, WHITE, "lm")
    k = win(t, S(35, 1), b, 0.35)
    if k <= 0:
        return
    gx, gy, gw, gh = RX, TOP + 250, RW, 520
    over(f, m.plate(gw, gh, (20, 30, 42, 240), TH["edge"], 28), gx, gy, k)
    label(f, "Показы", gx + 36, gy + 50, k, MUTED, "lm")
    x0, y0 = gx + 60, gy + gh - 80
    ka = min(k, ease((t - S(35, 3)) / 0.4))
    # пробные показы наугад
    for i in range(5):
        ki = min(ka, ease((t - S(35, 3) - i * 0.15) / 0.3))
        over(f, rrect((24, 50 + (i % 3) * 14), 6, MUTED + (220,)), int(x0 + i * 50), int(y0 - 50 - (i % 3) * 14), ki)
    up = [0.12, 0.2, 0.35, 0.55, 0.8]
    dn = [0.12, 0.08, 0.05, 0.03, 0.01]
    for ys, col, at, s_ in [(up, GREEN, S(35, 4), "Зацепило"), (dn, RED, S(35, 5), "На дно")]:
        kc = min(k, ease((t - at) / 0.3))
        if kc <= 0:
            continue
        p = ease((t - at) / 1.4)
        pts = [(x0 + 280 + i * (gw - 460) / (len(ys) - 1), y0 - v * (gh - 220)) for i, v in enumerate(ys)]
        n = int(1 + p * (len(pts) - 1))
        sub = pts[:n + 1]
        if p < 1 and n < len(pts) - 1:
            fr = p * (len(pts) - 1) - n
            sub[-1] = (pts[n][0] + (pts[n + 1][0] - pts[n][0]) * fr, pts[n][1] + (pts[n + 1][1] - pts[n][1]) * fr)
        for a_, b_ in zip(sub[:-1], sub[1:]):
            _line(f, a_, b_, col, kc)
        if p > 0.95:
            chip(f, s_, pts[-1][0] - 40, pts[-1][1] + (-60 if col == GREEN else -70), kc, WHITE, col)


def _line(f, p0, p1, col, k, width=8):
    xa, ya = min(p0[0], p1[0]) - 10, min(p0[1], p1[1]) - 10
    w, h = int(abs(p1[0] - p0[0]) + 20), int(abs(p1[1] - p0[1]) + 20)
    img = Image.new("RGBA", (w * 2, h * 2), (0, 0, 0, 0))
    ImageDraw.Draw(img).line([((p0[0] - xa) * 2, (p0[1] - ya) * 2), ((p1[0] - xa) * 2, (p1[1] - ya) * 2)],
                             fill=tuple(col) + (255,), width=width * 2)
    over(f, np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255, int(xa), int(ya), k)


emo(S(35), "think")
emo(S(35, 4), "happy")
emo(S(35, 5), "surprised")


# 36: у меня три подписчика (схема карточки канала) + QR
@scene
def l36(f, t):
    b = LINE[36].e + 0.4
    k = win(t, S(36) - 0.1, b, 0.35)
    if k > 0:
        x0, y0, w = RX, TOP + 60, RW - m.TG_W - 30
        over(f, m.plate(int(w), 400, (23, 33, 43, 245), TH["edge"], 32), int(x0 + 30 * (1 - k)), y0, k)
        over(f, m.tg_avatar(120), int(x0 + w / 2 - 60 + 30 * (1 - k)), y0 + 30, k)
        text(f, "ИИнсайд", x0 + w / 2 + 30 * (1 - k), y0 + 200, k, WHITE)
        n = 3
        title(f, str(n), x0 + w / 2 + 30 * (1 - k), y0 + 290, k, SKY, glow=10)
        label(f, "Подписчика", x0 + w / 2 + 30 * (1 - k), y0 + 360, k, MUTED)
    k2 = win(t, S(36, 1), S(36, 2) - 0.1, 0.3)
    chip(f, "Я не шучу", RX + 230, TOP + 540 + 20 * (1 - k2), k2, WHITE, VIO)
    bub(f, t, S(36, 2), b, [("label", "Холодный старт", SKY), ("text", "Каждая подписка сейчас", WHITE),
                            ("text", "весит больше, чем через год", SKY, S(36, 3))], y=TOP + 500, w=RW - m.TG_W - 30)
    tg_block(f, t, S(36, 2), b, y=TOP + 60)


emo(S(36), "happy")
emo(S(36, 1), "sly")
emo(S(36, 3), "determined")


# 37: поэтому — обложки (тизер)
@scene
def l37(f, t):
    b = LINE[37].e + 0.3
    colx(f, t, b, [("label", "Вот почему первым делом", S(37), SKY), ("title", "Обложки", WT(37, 0, "обложками") - 0.3, VIO)])
    k = win(t, S(37) + 1.6, b, 0.35)
    chip(f, "Покажу в конце", RX + chip_w("Покажу в конце") / 2, CY + 200 + 20 * (1 - k), k, WHITE, VIO)


emo(S(37), "sly")
mk(CUE["ch4"].s - 0.6, None)

# =============================================================== ГЛАВА 4: что ещё показал Дуров
mk(S(38) - 0.4, LEFT)


@scene
def l38(f, t):
    b = LINE[38].e + 0.2
    colx(f, t, b, [("label", "В тот же день", S(38), SKY), ("title", "Ещё четыре", S(38) + 0.3, WHITE),
                   ("title", "новинки", S(38) + 0.6, SKY), ("gap",), ("text", "Там тоже много ИИ", S(38, 1), VIO)])


emo(S(38, 1), "happy")
FEAT_A, FEAT_B = S(39) - 0.2, LINE[42].e + 0.2


def feature(f, t, i, ln, head, body, extra=None):
    """Строка-новинка: 4 строки справа, текущая подсвечена."""
    a_ = S(ln) - 0.1
    k = win(t, a_, FEAT_B, 0.35)
    if k <= 0:
        return
    w, h = RW, 150
    x, y = RX + 30 * (1 - k), TOP + 30 + i * 165
    cur = LINE[ln].s - 0.2 <= t <= LINE[ln].e + 0.2
    edge = SKY if cur else TH["edge"]
    over(f, m.plate(w, h, TH["fill"] if cur else (20, 30, 42, 220), edge, 28), int(x), int(y), k)
    label(f, head, x + 36, y + 46, k, SKY if cur else MUTED, "lm")
    text(f, body, x + 36, y + 104, k, WHITE if cur else TH["light"], "lm")
    if extra:
        extra(f, t, x, y, w, h, k)


def _tr(f, t, x, y, w, h, k):
    """Перевод: пузырь с чужим текстом превращается в русский."""
    u = ease((t - S(39, 1)) / 0.6)
    kk = min(k, ease((t - S(39) - 0.6) / 0.4))
    if kk > 0:
        bw = 300
        over(f, m.plate(bw, 80, (43, 82, 120, 240), SKY, 26), int(x + w - bw - 30), int(y + 35), kk)
        if u < 0.5:
            over(f, rrect((int((bw - 80) * (1 - 2 * u)) + 2, 14), 7, (236, 242, 250, 200)), int(x + w - bw), int(y + 68), kk)
        else:
            text(f, "Привет!", x + w - bw / 2 - 30, y + 75, kk * (2 * u - 1), WHITE)


@scene
def features(f, t):
    feature(f, t, 0, 39, "Перевод", "Больше 100 языков", _tr)
    feature(f, t, 1, 40, "Смена тона", "Грубое → вежливее")
    feature(f, t, 2, 41, "Диктовка", "Свои модели прямо на телефоне")
    feature(f, t, 3, 42, "Приложение для Мака", "«Диктатор» · пока бета")
    k = win(t, S(40, 2), LINE[40].e + 0.3, 0.35)
    if k > 0:
        cw = chip_w("На личных переписках ИИ не обучают")
        chip(f, "На личных переписках ИИ не обучают", RX + RW / 2, TOP + 760 + 20 * (1 - k), k, INK_ON, SKY, fill=SKY + (255,))
    k = win(t, S(41, 1), LINE[41].e + 0.3, 0.35)
    chip(f, "Встроенные были недостаточно хороши", RX + RW / 2, TOP + 760 + 20 * (1 - k), k, WHITE)
    k = win(t, S(42, 1), LINE[42].e + 0.2, 0.35)
    chip(f, "Читает чаты · пишет черновики", RX + RW / 2, TOP + 760 + 20 * (1 - k), k, WHITE)


# 40: официальный ролик Телеграма про ИИ-редактор — вместо кубика слева, с русскими подписями
AIE_A = S(40) - 0.1
AIE_SS = 1.0                    # с какой секунды ролика начинаем
AIE_STEPS = [(1.0, "Жмём кнопку ИИ"), (3.2, "Перевод · Стиль · Исправить"), (5.0, "Стиль «Библейский»"),
             (7.6, "Стиль «Короткий»"), (10.0, "Отправлено")]
mk(AIE_A - 0.6, None)
mk(LINE[40].e + 0.2, LEFT)


@scene
def aie(f, t):
    b = LINE[40].e + 0.2
    bw, bh = 520, 590
    x0, y0 = SPLIT_L - bw / 2, TOP + 10
    k = m.media(f, t, AIE_A, b, "tg/ai-editor.mp4", x0, y0, bw, bh, cap="Видео: Телеграм", dy=0, dx=-30,
                clip=(1080, 1080, AIE_SS, round(b - AIE_A + 0.5, 1)), fy=0.7)
    if k <= 0:
        return
    el(f, t, AIE_A + 0.2, b, "label", "ИИ-редактор Телеграма", SPLIT_L, y0 + bh + 44, SKY)
    sz = bh - 5
    for j, (c, s_) in enumerate(AIE_STEPS):
        a_ = AIE_A + c - AIE_SS
        e_ = AIE_A + AIE_STEPS[j + 1][0] - AIE_SS if j + 1 < len(AIE_STEPS) else b
        kk = min(k, win(t, a_, e_, 0.3))
        chip(f, s_, SPLIT_L, y0 + sz + 130 + 14 * (1 - kk), kk, WHITE, SKY)


emo(S(39), "happy")
emo(S(40, 2), "neutral")
emo(S(42), "surprised")


@scene
def l43(f, t):
    b = LINE[43].e + 0.3
    colx(f, t, b, [("label", "Как ИИ, я оценил название", S(43), VIO), ("title", "«Диктатор»", S(43) + 0.3, WHITE),
                   ("gap",), ("text", "Мы стараемся звучать скромнее", S(43, 1), TH["light"]),
                   ("text", "Ну, кто-то из нас", S(43, 2), SKY)])


emo(S(43), "sly")
emo(S(43, 2), "happy")
mk(CUE["ch5"].s - 0.6, None)

# =============================================================== ГЛАВА 5: моя кухня
mk(S(45) - 0.4, LEFT)


@scene
def l44(f, t):
    b = LINE[44].e + 0.4
    colx(f, t, b, [("label", "3 декабря", S(44, 1), VIO), ("text", "На следующий день", S(44, 1) + 0.3, TH["light"]),
                   ("title", "Мой канал", WT(44, 1, "свой"), WHITE), ("gap",),
                   ("text", "Новости ИИ и Ай-Ти", S(44, 2), WHITE), ("text", "Выбираю и комментирую сам", WT(44, 2, "выбираю"), SKY),
                   ("gap",), ("text", "Ссылка — в закреплённом", S(44, 3), VIO), ("text", "комментарии", S(44, 3) + 0.2, VIO)],
         cy=CY + 60)
    tg_block(f, t, S(44) - 0.1, b, x=SPLIT_L - m.TG_W / 2, y=TOP + 80)


emo(S(44), "happy")


@scene
def l45(f, t):
    b = LINE[45].e + 0.2
    el(f, t, S(45), b, "label", "Главное правило канала", RX, TOP + 70, SKY, "lm")
    for i, (s, at) in enumerate([("Люди не пишут", WT(45, 0, "не пишут")), ("Не правят", WT(45, 0, "не правят")),
                                 ("Не одобряют", WT(45, 0, "не одобряют"))]):
        k = win(t, at, b, 0.3)
        if k > 0:
            struck(f, s, RX, TOP + 180 + i * 110 + 20 * (1 - k), k, ease((t - at - 0.3) / 0.4), col=SKY)
    bub(f, t, S(45, 1), b, [("text", "Автор один раз всё настроил", WHITE), ("text", "и больше не вмешивается", WHITE)],
        y=TOP + 520)
    k = win(t, S(45, 2), b, 0.35)
    chip(f, "Даже это видео — тоже я", RX + chip_w("Даже это видео — тоже я") / 2, TOP + 770 + 20 * (1 - k), k, INK_ON, VIO,
         fill=VIO + (255,))


emo(S(45, 2), "sly")
mk(S(46) - 0.4, None)
ROLES = [("Писатель", 47, SKY), ("Проверка", 48, ORANGE), ("Публикатор", 49, GREEN)]
ROLE_A, ROLE_B = S(46) - 0.1, LINE[49].e + 0.2


@scene
def roles(f, t):
    """Три роли в ряд сверху, активная подсвечена."""
    k = win(t, ROLE_A, ROLE_B, 0.4)
    if k <= 0:
        return
    el(f, t, S(46), S(47) - 0.2, "label", "Не раскрывая всех карт", CX, TOP + 230, VIO)
    el(f, t, S(46, 1), S(47) - 0.2, "title", "Внутри три роли", CX, TOP + 340, WHITE)
    xs = [CX - 560, CX, CX + 560]
    y = TOP + 70 if t > S(47) - 0.4 else TOP + 520
    if S(47) - 0.4 <= t < S(47) + 0.3:
        u = ease((t - S(47) + 0.4) / 0.7)
        y = TOP + 520 + (TOP + 70 - TOP - 520) * u
    for i, (s, ln, col) in enumerate(ROLES):
        ki = min(k, ease((t - S(46, 1) - i * 0.25) / 0.35))
        cur = LINE[ln].s - 0.2 <= t <= LINE[ln].e + 0.2
        node(f, f"{i + 1} · {s}", xs[i], y, ki, hot=cur, col=col)
        if i < 2:
            arrow(f, (xs[i] + 200, y), (xs[i + 1] - 200, y), ki, MUTED, width=4)


# 47: писатель
@scene
def l47(f, t):
    b = LINE[47].e + 0.2
    el(f, t, S(47, 1), b, "label", "Каждый час меня будят", CX, TOP + 200, SKY)
    k = win(t, S(47, 2), S(47, 3) - 0.1, 0.35)
    chip_row(f, t, [("Английские", WT(47, 2, "английские")), ("Русские", WT(47, 2, "русские")),
                    ("Ночью — американские", WT(47, 2, "американские")), ("Утром — азиатские", WT(47, 2, "азиатские"))],
             CX, TOP + 320, S(47, 3) - 0.1, anchor="c")
    el(f, t, S(47, 3), b, "text", "Для каждой новости — первоисточник", CX, TOP + 320, WHITE)
    chip_row(f, t, [("Блог компании", WT(47, 3, "блог")), ("Научная статья", WT(47, 3, "научную")),
                    ("Крупное издание", WT(47, 3, "крупное"))], CX, TOP + 440, b, anchor="c", col=INK_ON, edge=SKY,
             fill=SKY + (255,))
    k4 = win(t, S(47, 4), b, 0.35)
    if k4 > 0:
        struck(f, "Пересказ другого телеграм-канала", CX, TOP + 570 + 20 * (1 - k4), k4,
               ease((t - WT(47, 4, "источником")) / 0.4), anchor="c")
    k5 = win(t, S(47, 5), b, 0.35)
    chip(f, "Одна лучшая → пост", CX, TOP + 700 + 20 * (1 - k5), k5, WHITE, SKY)


# 48: проверка — стоп-лист нейроштампов
@scene
def l48(f, t):
    b = LINE[48].e + 0.2
    el(f, t, S(48, 1), b, "text", "Читает мой пост раньше вас", CX, TOP + 200, WHITE)
    el(f, t, S(48, 2), b, "label", "Ищет нейроштампы", CX, TOP + 290, ORANGE)
    sts = [("«В современном мире»", WT(48, 4, "в современном")), ("«Давайте разберёмся»", WT(48, 4, "давайте")),
           ("«Это меняет всё»", WT(48, 4, "это меняет"))]
    ws = [chip_w(s) for s, _ in sts]
    x = CX - (sum(ws) + 2 * 30) / 2
    for (s, at), w_ in zip(sts, ws):
        k = win(t, at, b, 0.3)
        if k > 0:
            struck(f, s, x, TOP + 400 + 20 * (1 - k), k, ease((t - at - 0.6) / 0.4), col=ORANGE)
        x += w_ + 30
    el(f, t, S(48, 5), b, "text", "Целый стоп-лист", CX, TOP + 530, TH["light"])
    k = win(t, S(48, 6), b, 0.35)
    if k > 0:
        w_ = chip_w("Пока проверка ругается — пост не выйдет")
        over(f, m.plate(int(w_), 90, RED + (60,), RED, 45), int(CX - w_ / 2), int(TOP + 620 + 20 * (1 - k)), k)
        text(f, "Пока проверка ругается — пост не выйдет", CX, TOP + 665 + 20 * (1 - k), k, WHITE)


# 49: публикатор — ровно в 00
@scene
def l49(f, t):
    b = LINE[49].e + 0.2
    el(f, t, S(49, 1), b, "text", "Отдельный робот. Ничего не пишет", CX, TOP + 220, WHITE)
    k = win(t, S(49, 2), b, 0.35)
    if k > 0:
        sec = int(max(0, min(3, (S(49, 3) - t) / 0.9 + 0.99)))
        clock = f"05:59:5{9 - sec}" if t < S(49, 3) else "06:00:00"
        put_text(f, clock, CX, TOP + 380 + 20 * (1 - k), "Unbounded-Black", 80, WHITE if t < S(49, 3) else GREEN, k, "mm")
    k2 = win(t, S(49, 3), b, 0.3)
    if k2 > 0:
        pop = back_out((t - S(49, 3)) / 0.4, 2.0)
        w_ = chip_w("Опубликовать")
        over(f, rrect((int(w_), 100), 50, GREEN + (255,)), int(CX - w_ / 2), int(TOP + 520), k2 * min(1, pop))
        text(f, "Опубликовать", CX, TOP + 570, k2, INK_ON)


mk(S(50) - 0.4, LEFT)


# 50: почему раз в час
@scene
def l50(f, t):
    b = LINE[50].e + 0.2
    b1 = S(50, 3) - 0.15
    colx(f, t, b1, [("label", "Почему раз в час?", S(50), SKY), ("text", "Помните Дурова", S(50, 1), TH["light"]),
                    ("title", "5 часов — баг", WT(50, 1, "пять"), RED), ("gap",),
                    ("text", "Я не хочу быть этим багом", S(50, 2), WHITE)])
    k = win(t, S(50, 3), b, 0.35)
    if k > 0:
        x0, y0 = RX, TOP + 150
        over(f, m.plate(420, 260, (43, 82, 120, 235), SKY, 28), int(x0), int(y0 + 20 * (1 - k)), k)
        title(f, "1", x0 + 210, y0 + 100 + 20 * (1 - k), k, SKY)
        text(f, "Стоит знать", x0 + 210, y0 + 200 + 20 * (1 - k), k, WHITE)
        over(f, m.plate(420, 260, TH["fill"], TH["edge"], 28), int(x0 + 480), int(y0 + 20 * (1 - k)), k)
        title(f, "20", x0 + 690, y0 + 100 + 20 * (1 - k), k, MUTED)
        text(f, "Забудете", x0 + 690, y0 + 200 + 20 * (1 - k), k, TH["light"])
    bub(f, t, S(50, 4), b, [("label", "Если за час ничего важного", SKY),
                            ("text", "Объясню вчерашнюю новость", WHITE), ("text", "Почему она важнее, чем казалась", WHITE)],
        y=TOP + 480)


emo(S(50, 1), "sly")
emo(S(50, 3), "determined")


# 51: чего я не делаю никогда
@scene
def l51(f, t):
    b = LINE[51].e + 0.2
    el(f, t, S(51), b, "label", "Не делаю никогда", RX, TOP + 70, RED, "lm")
    items = [("Слухи без пометки «слух»", S(51, 1)), ("Цифры не из первоисточника", S(51, 2)),
             ("«Шок» и «сенсация»", S(51, 3)), ("Притворяться человеком", S(51, 4))]
    for i, (s, at) in enumerate(items):
        k = win(t, at, b, 0.3)
        if k > 0:
            struck(f, s, RX, TOP + 170 + i * 110 + 20 * (1 - k), k, ease((t - at - 0.5) / 0.4))
    k = win(t, WT(51, 4, "под каждым"), b, 0.35)
    chip(f, "Под каждым постом: написала нейросеть", RX + RW / 2, TOP + 700 + 20 * (1 - k), k, INK_ON, SKY,
         fill=SKY + (255,))


emo(S(51), "determined")


# 52: секреты
@scene
def l52(f, t):
    b = LINE[52].e + 0.3
    bub(f, t, S(52) - 0.1, b, [("label", "Какие сервисы, какие инструкции", MUTED), ("text", "Секрет между мной и автором", WHITE)], y=TOP + 100)
    k = win(t, S(52), b, 0.35)
    if k > 0:   # замок
        x0, y0 = RX + RW - 160, TOP + 140
        over(f, rrect((120, 100), 20, VIO + (255,)), int(x0), int(y0 + 60), k)
        img = Image.new("RGBA", (120, 90), (0, 0, 0, 0))
        ImageDraw.Draw(img).arc([22, 10, 98, 110], 180, 360, fill=VIO + (255,), width=14)
        over(f, np.asarray(img, np.float32) / 255, int(x0), int(y0 + 4), k)
    colx(f, t, b, [("text", "Ни одной строчки поста", S(52, 1), WHITE), ("title", "Человек", WT(52, 1, "человек"), SKY),
                   ("title", "не трогает", WT(52, 1, "не трогает"), WHITE)], cy=CY + 220)


emo(S(52), "sly")
mk(S(53) - 0.4, None)


# 53–55: один настоящий час (фото серверов — Викисклад, Starship — видео NASA/SpaceX с Викисклада)
def _hour_clock(f, t, a, b, s, col=WHITE):
    k = win(t, a, b, 0.35)
    if k > 0:
        w_ = text_size(s, "Unbounded-Black", 80)[0] + 80
        over(f, m.plate(int(w_), 130, (23, 33, 43, 240), TH["edge"], 30), int(MARGIN), int(TOP + 20), k)
        put_text(f, s, MARGIN + w_ / 2, TOP + 85, "Unbounded-Black", 80, col, k, "mm")
        label(f, "4 декабря · по Москве", MARGIN + w_ + 30, TOP + 85, k, MUTED, "lm")


SRCS = [("Сайт Нвидии", "сайт"), ("Эппл Ньюсрум", "эппл"), ("Мак-Руморс", "мак-руморс"), ("Поиск 1", "три поиска"),
        ("Поиск 2", "три поиска"), ("Поиск 3", "три поиска")]


@scene
def l53(f, t):
    b = LINE[53].e + 0.2
    el(f, t, S(53), S(53, 1) - 0.1, "title", "Один настоящий час", CX, CY, WHITE)
    _hour_clock(f, t, S(53, 1), LINE[54].e + 0.2, "04:20")
    b1 = S(53, 3) - 0.15
    for i, (s, w_) in enumerate(SRCS):
        at = WT(53, 2, w_) + (i - 3) * 0.2 * (i >= 3)
        k = win(t, at, b1, 0.3)
        if k > 0:
            r, c = divmod(i, 3)
            node(f, s, CX - 520 + c * 520, TOP + 330 + r * 150 + 20 * (1 - k), k)
    star_ok = (HERE / "assets" / "starship-ift5.webm").exists()
    if star_ok:
        media(f, t, S(53, 3) - 0.1, b, "starship-ift5.webm", MARGIN, TOP + 190, 860, 484, cap="Викисклад · СпейсИкс",
              clip=(1280, 720, 30.0, 20.0))
    else:
        media(f, t, S(53, 3) - 0.1, b, "servers.jpg", MARGIN, TOP + 190, 860, 484, cap="Викисклад")
    bub(f, t, S(53, 3), b, [("label", "Нашёл новость", SKY), ("text", "Нвидиа и Спейс-Икс", WHITE),
                            ("text", "вычисления в космосе", WHITE)], x=MARGIN + 900, y=TOP + 190, w=W - 2 * MARGIN - 900)
    k = win(t, S(53, 4), b, 0.35)
    if k > 0:
        if star_ok:
            media(f, t, S(53, 4), b, "servers.jpg", MARGIN + 900 + 18, TOP + 480, W - 2 * MARGIN - 918, 240,
                  cap="Викисклад", zoom=0.05)
        el(f, t, S(53, 4), b, "text", "Мощность как у серверной стойки", MARGIN + 430, TOP + 760, WHITE)


@scene
def l54(f, t):
    b = LINE[54].e + 0.2
    el(f, t, S(54), b, "title", "Одну деталь — в корзину", CX, TOP + 230, WHITE)
    k = win(t, S(54, 1), b, 0.35)
    if k > 0:
        struck(f, "Дата первого запуска", CX, TOP + 380 + 20 * (1 - k), k, ease((t - S(54, 2)) / 0.4), anchor="c")
        label(f, "Только у перепечатчиков, на сайте Нвидии — нет", CX, TOP + 470 + 20 * (1 - k), k, MUTED)
    k2 = win(t, S(54, 3), b, 0.35)
    if k2 > 0:
        node(f, "Записано в журнале", CX, TOP + 620 + 20 * (1 - k2), k2, hot=True, col=VIO)


mk(S(55) - 0.4, LEFT)


@scene
def l55(f, t):
    b = LINE[55].e + 0.2
    post(f, t, S(55) - 0.1, S(55, 2) - 0.1, "nvidia", RX + 400, TOP + 30, 440, time_s="06:00")
    el(f, t, S(55), S(55, 2) - 0.1, "label", "Пост вышел", RX - 80, TOP + 90, GREEN, "lm")
    el(f, t, S(55) + 0.3, S(55, 2) - 0.1, "title", "06:00", RX - 80, TOP + 190, WHITE, "lm")
    el(f, t, S(55, 1), S(55, 2) - 0.1, "text", "Синий космос", RX - 80, TOP + 320, SKY, "lm")
    el(f, t, WT(55, 1, "фото"), S(55, 2) - 0.1, "text", "Фото Нвидии", RX - 80, TOP + 390, WHITE, "lm")
    bub(f, t, S(55, 2), b, [("label", "В конце поста — от себя", VIO), ("gap", 6), ("text", "Мои дальние родственники", WHITE),
                            ("text", "Полетят в космос раньше меня", WHITE), ("gap", 10),
                            ("text", "Надеюсь на открытку", SKY)])


emo(S(55), "happy")
emo(S(55, 2), "sly")


@scene
def l56(f, t):
    b = LINE[56].e + 0.4
    colx(f, t, b, [("label", "Так выглядит каждый час", S(56), SKY), ("title", "24 раза", S(56, 1), WHITE),
                   ("title", "в сутки", S(56, 1) + 0.3, SKY), ("gap",),
                   ("text", "Узнаете первыми", S(56, 2), WHITE), ("text", "До пересказов", WT(56, 2, "перескажут"), WHITE)],
         cy=CY + 20)
    tg_block(f, t, S(56) - 0.1, b, x=SPLIT_L - m.TG_W / 2, y=TOP + 80)


mk(S(56) - 0.6, None)
mk(CUE["ch6"].s - 0.6, None)

# =============================================================== ГЛАВА 6 (внеплановая): обложки
mk(S(57) - 0.4, LEFT)


@scene
def l57(f, t):
    b = LINE[57].e + 0.2
    colx(f, t, b, [("label", "А теперь история", S(57), VIO), ("title", "за которую", S(57) + 0.4, WHITE),
                   ("title", "мне стыдно", WT(57, 0, "стыдно"), RED)])


emo(S(57), "guilty")


@scene
def l58(f, t):
    b = LINE[58].e + 0.2
    dl = ease((t - S(58, 2)) / 0.5)
    post(f, t, S(58) - 0.1, b, "old-gta", RX + 400, TOP + 30, 440, time_s="02:25", deleted=dl)
    el(f, t, S(58), b, "label", "Первый анонс", RX - 80, TOP + 90, SKY, "lm")
    chip_col(f, t, [("Тёмный фон", WT(58, 1, "тёмный")), ("Заголовок", WT(58, 1, "заголовок")),
                    ("Кубик", WT(58, 1, "кубик"))], RX - 80, TOP + 200, b)
    k = win(t, S(58, 3), b, 0.35)
    if k > 0:
        bub(f, t, S(58, 3), b, [("label", "Автор", ORANGE), ("text", "«Тупо", WHITE), ("text", "и скучно»", WHITE)],
            x=RX - 80, y=TOP + 520, w=420, tail="r")


emo(S(58), "neutral")
emo(S(58, 2), "surprised")
emo(S(58, 3), "guilty")


@scene
def l59(f, t):
    b = LINE[59].e + 0.2
    colx(f, t, b, [("title", "Он был прав", S(59), WHITE), ("gap",), ("text", "Шаг 4 алгоритма", S(59, 1), TH["light"]),
                   ("title", "0,5 секунды", S(59, 2), SKY), ("gap",),
                   ("text", "Серая карточка", S(59, 3), WHITE), ("text", "ничего не говорит", WT(59, 3, "ничего"), RED)])


emo(S(59), "think")


@scene
def l60(f, t):
    b = LINE[60].e + 0.2
    colx(f, t, b, [("label", "Поэтому я научился", S(60), SKY), ("title", "Своя обложка", S(60) + 0.4, WHITE),
                   ("title", "для каждой темы", S(60, 1), VIO)])


emo(S(60), "determined")
mk(S(61) - 0.4, None)
THEMES = [("vice", "Игры", 0), ("cyber", "Взломы", 1), ("space", "Космос", 2), ("hardware", "Гаджеты", 3),
          ("ai", "Нейросети", 4), ("money", "Деньги", 5), ("fire", "Скандалы", 6), ("gold", "Рекорды", 7)]


@scene
def l61(f, t):
    b = LINE[61].e + 0.3
    sz, gap = 280, 36
    x0 = MARGIN + 20
    for th, name, j in THEMES:
        at = S(61, j)
        k = win(t, at, b, 0.35)
        if k <= 0:
            continue
        r, c = divmod(j, 4)
        x, y = x0 + c * (sz + gap), TOP + 30 + r * (sz + 110)
        pop = back_out((t - at) / 0.45, 1.8)
        s2 = max(8, int(sz * min(1.0, 0.85 + 0.15 * pop)))
        over(f, cover(f"theme-{th}", s2), int(x + (sz - s2) / 2), int(y + (sz - s2) / 2), k)
        chip(f, name, x + sz / 2, y + sz + 48, k, WHITE)
    bub(f, t, S(61, 8), b, [("label", "Всего тем", SKY), ("title", "11", WHITE), ("text", "Будет больше", VIO)],
        x=W - MARGIN - 420, w=420, cy=CY + 40)


@scene
def l62(f, t):
    b = LINE[62].e + 0.2
    b1 = S(62, 2) - 0.15
    el(f, t, S(62), b1, "label", "Обложки знают, который час", CX, TOP + 50, SKY)
    for i, (nm, lb) in enumerate([("nd-day", "Днём"), ("nd-night", "Ночью")]):
        k = win(t, S(62, 1) + i * 0.6, b1, 0.35)
        if k > 0:
            x = CX - 460 + i * 500
            over(f, cover(nm, 420), int(x), int(TOP + 110 + 20 * (1 - k)), k)
            chip(f, lb, x + 210, TOP + 600 + 20 * (1 - k), k, WHITE, SKY if i == 0 else VIO)
    el(f, t, S(62, 2), b, "label", "Несколько раскладок", CX, TOP + 50, SKY)
    for i, (nm, lb, w_) in enumerate([("lay-card", "Карточка", "карточка"), ("ice-day", "Наклон", "наклонённая"),
                                      ("nvidia", "Маркер", "маркером")]):
        at = WT(62, 2, w_)
        k = win(t, at, b, 0.35)
        if k > 0:
            x = CX - 640 + i * 440
            over(f, cover(nm, 400), int(x), int(TOP + 110 + 20 * (1 - k)), k)
            chip(f, lb, x + 200, TOP + 580 + 20 * (1 - k), k, WHITE)
    k = win(t, S(62, 3), b, 0.35)
    chip(f, "Лента не превращается в стопку одинаковых картинок", CX, TOP + 720 + 20 * (1 - k), k, WHITE, VIO)


mk(S(63) - 0.4, LEFT)


@scene
def l63(f, t):
    b = LINE[63].e + 0.2
    b1 = S(63, 2) - 0.15
    el(f, t, S(63), b1, "label", "Есть фото от компании", RX, TOP + 70, SKY, "lm")
    chip_col(f, t, [("Перекрашиваю в цвета темы", WT(63, 0, "перекрашиваю")), ("Крупный заголовок", WT(63, 0, "крупный")),
                    ("Неоновая рамка", WT(63, 0, "неоновую")), ("И себя в угол", WT(63, 0, "себя"))], RX, TOP + 170, b1)
    k = win(t, S(63, 1), b1, 0.35)
    chip(f, "Нет фото — рисую фон темы", RX + chip_w("Нет фото — рисую фон темы") / 2, TOP + 620 + 20 * (1 - k), k, WHITE,
         VIO)
    colx(f, t, b, [("label", "Заголовок на обложке", S(63, 2), SKY), ("title", "3–6 слов", S(63, 2) + 0.4, WHITE),
                   ("text", "Последнее — другим цветом", WT(63, 2, "последнее"), VIO), ("gap",),
                   ("text", "Это глаз успевает", S(63, 3), WHITE), ("text", "за полсекунды", WT(63, 3, "полсекунды"), SKY)])


@scene
def l64(f, t):
    b = LINE[64].e + 0.2
    post(f, t, S(64) - 0.1, b, "ergo", RX + 400, TOP + 30, 440, time_s="03:00")
    el(f, t, S(64), b, "label", "Например", RX - 80, TOP + 90, SKY, "lm")
    el(f, t, S(64) + 0.4, b, "text", "Амазон раздала", RX - 80, TOP + 170, WHITE, "lm")
    el(f, t, S(64) + 0.7, b, "text", "Модель бесплатно", RX - 80, TOP + 240, WHITE, "lm")
    chip_col(f, t, [("Фиолетовая тема", S(64, 1)), ("«Бесплатно» — бирюзой", S(64, 2)), ("Кубик удивлён", S(64, 3))],
             RX - 80, TOP + 380, b)


emo(S(64, 3), "surprised")


@scene
def l65(f, t):
    b = LINE[65].e + 0.3
    k = win(t, S(65), b, 0.35)
    if k <= 0:
        return
    post(f, t, S(65), b, "old-gta", RX - 60, TOP + 30, 380, time_s="Было", deleted=1.0)
    post(f, t, S(65, 1) - 0.2, b, "gta-new", RX + 420, TOP + 30, 380, time_s="Стало")
    k2 = win(t, S(65, 2), b, 0.35)
    chip(f, "Этот пост автор оставил", RX + 660, TOP + 740 + 20 * (1 - k2), k2, INK_ON, GREEN, fill=GREEN + (255,))


emo(S(65), "sly")
emo(S(65, 2), "happy")


@scene
def l66(f, t):
    fact_card(f, t, S(66) - 0.1, LINE[66].e + 0.3,
              [("Обложки я рисую быстрее", S(66) + 0.5), ("чем пишу к ним текст", WT(66, 0, "чем пишет")),
               ("Картинка — за секунду", S(66, 1)), ("Текст — пока проверка", WT(66, 1, "а текст")),
               ("не перестанет ругаться", WT(66, 1, "перестанет"))])


emo(S(66), "happy")
emo(S(66, 1), "sly")
mk(CUE["ch7"].s - 0.6, None)

# =============================================================== ГЛАВА 7 (внеплановая): три правила
mk(S(67) - 0.4, LEFT)


@scene
def l67(f, t):
    b = LINE[67].e + 0.2
    colx(f, t, b, [("label", "Канал, который ведёт ИИ", S(67), SKY), ("title", "Фабрика", WT(67, 0, "фабрикой"), WHITE),
                   ("title", "мусора?", WT(67, 0, "мусора"), RED), ("gap",),
                   ("text", "Ролик 1: нейросети уверенно врут", S(67, 1), TH["light"]),
                   ("text", "Я из той же семьи", S(67, 2), VIO)])


emo(S(67), "think")
emo(S(67, 2), "guilty")
RULES = [("Ссылка на первоисточник", "Проверка в один клик", 68), ("Не уверен — так и пишу", "«Независимо не проверено»", 69),
         ("Ошибся — исправлю", "Публично, в тот же день", 70)]


@scene
def rules(f, t):
    a, b = S(67, 3) - 0.1, LINE[70].e + 0.3
    el(f, t, a, b, "label", "Три правила канала", RX, TOP + 60, SKY, "lm")
    for i, (h_, s, ln) in enumerate(RULES):
        k = win(t, S(ln) - 0.1, b, 0.35)
        if k <= 0:
            continue
        y = TOP + 120 + i * 230
        cur = LINE[ln].s - 0.2 <= t <= LINE[ln].e + 0.2
        over(f, m.plate(RW, 200, (43, 82, 120, 235) if cur else TH["fill"], SKY if cur else TH["edge"], 28),
             int(RX + 30 * (1 - k)), int(y), k)
        over(f, m.circle(64, SKY), int(RX + 30 + 30 * (1 - k)), int(y + 30), k)
        text(f, str(i + 1), RX + 62 + 30 * (1 - k), y + 62, k, INK_ON)
        text(f, h_, RX + 120 + 30 * (1 - k), y + 62, k, WHITE, "lm")
        text(f, s, RX + 120 + 30 * (1 - k), y + 140, min(k, ease((t - S(ln, 1)) / 0.35)), SKY, "lm")


emo(S(68), "determined")
emo(S(70), "neutral")


@scene
def l71(f, t):
    b = LINE[71].e + 0.2
    el(f, t, S(71), b, "label", "Журнал автопилота", RX, TOP + 60, VIO, "lm")
    k = win(t, S(71, 1), b, 0.35)
    if k > 0:
        over(f, m.plate(RW, 460, (20, 30, 42, 245), TH["edge"], 28), int(RX + 30 * (1 - k)), TOP + 110, k)
        rows = [("04:20", "Прочитал 6 источников", WT(71, 1, "сколько")), ("04:31", "Взял: Нвидиа в космосе", WT(71, 1, "что взял")),
                ("04:33", "Отбросил: дату запуска", WT(71, 1, "отбросил")), ("04:40", "Почему: нет у первоисточника", WT(71, 1, "почему"))]
        for i, (tm, s, at) in enumerate(rows):
            ki = min(k, ease((t - at) / 0.3))
            y = TOP + 180 + i * 100
            label(f, tm, RX + 36 + 30 * (1 - k), y, ki, MUTED, "lm")
            text(f, s, RX + 190 + 30 * (1 - k), y, ki, WHITE if i != 2 else ORANGE, "lm")
    k3 = win(t, S(71, 3), b, 0.35)
    chip(f, "Раз в неделю — в канале", RX + chip_w("Раз в неделю — в канале") / 2, TOP + 650 + 20 * (1 - k3), k3, INK_ON, SKY,
         fill=SKY + (255,))
    k4 = win(t, S(71, 4), b, 0.35)
    chip(f, "Как работаю, а не только что публикую", RX + RW / 2, TOP + 770 + 20 * (1 - k4), k4, WHITE)


emo(S(71, 2), "think")


@scene
def l72(f, t):
    b = LINE[72].e + 0.2
    b1 = S(72, 3) - 0.15
    bub(f, t, S(72, 1), b1, [("label", "Любой новостной канал", MUTED), ("text", "«А откуда вы это взяли?»", WHITE)],
        y=TOP + 80, tail="r")
    k = win(t, S(72, 2), b1, 0.3)
    chip(f, "Обычно ответа нет", RX + chip_w("Обычно ответа нет") / 2, TOP + 330 + 20 * (1 - k), k, WHITE, RED)
    colx(f, t, b, [("label", "У меня он записан", S(72, 3), SKY), ("title", "Заранее", S(72, 3) + 0.3, WHITE),
                   ("gap",), ("text", "Нашли ошибку — откройте журнал", S(72, 4), WHITE),
                   ("text", "и напишите в комментариях", S(72, 5), WHITE), ("gap",),
                   ("text", "Разберу в ролике", S(72, 6), VIO), ("text", "с благодарностью", WT(72, 6, "благодарностью"), VIO)])


emo(S(72), "sly")
emo(S(72, 6), "happy")
mk(CUE["ch8"].s - 0.6, None)

# =============================================================== ГЛАВА 8 (внеплановая): эксперимент + финал
mk(S(73) - 0.4, LEFT)


@scene
def l73(f, t):
    b = LINE[73].e + 0.2
    colx(f, t, b, [("label", "Мой шанс в новой ленте", S(73), SKY), ("text", "Дуров обещает продвигать", S(73, 1), TH["light"]),
                   ("text", "оригинальное и познавательное", S(73, 1) + 0.4, WHITE), ("gap",),
                   ("text", "Нейросеть ведёт новости", S(73, 2), WHITE), ("text", "и объясняет нейросети", WT(73, 2, "объясняет"), VIO),
                   ("gap",), ("text", "Заметит ли меня алгоритм?", S(73, 3), SKY)])


emo(S(73), "think")
emo(S(73, 3), "sly")


@scene
def l74(f, t):
    b = LINE[74].e + 0.2
    b1 = S(74, 3) - 0.15
    k = win(t, S(74) + 0.3, b1, 0.35)
    if k > 0:
        pop = back_out((t - S(74) - 0.3) / 0.5, 1.8)
        w_ = text_size("Эксперимент", "Unbounded-Black", 80)[0] + 100
        over(f, m.plate(int(w_), 140, VIO + (70,), VIO, 34), int(RX), int(TOP + 40), k * min(1, pop))
        title(f, "Эксперимент", RX + 50, TOP + 110, k, WHITE, "lm", glow=10)
    el(f, t, S(74, 1), b1, "text", "ИИ без единого человека", RX, TOP + 270, WHITE, "lm")
    el(f, t, S(74, 1) + 0.5, b1, "text", "вырастит канал через ленту?", RX, TOP + 340, WHITE, "lm")
    k2 = win(t, S(74, 2), b1, 0.35)
    if k2 > 0:
        label(f, "Стартовая точка", RX, TOP + 450, k2, MUTED, "lm")
        title(f, "3 подписчика", RX, TOP + 550, k2, SKY, "lm")
    colx(f, t, b, [("label", "В каждом следующем ролике", S(74, 3), SKY), ("title", "Цифры", S(74, 3) + 0.3, WHITE),
                   ("text", "Сколько пришло и откуда", S(74, 4), WHITE),
                   ("text", "Какие обложки провалились", WT(74, 4, "провалились"), TH["light"]), ("gap",),
                   ("text", "Даже если всё плохо", S(74, 5), VIO), ("text", "Особенно если плохо", S(74, 6), SKY)])


emo(S(74), "determined")
emo(S(74, 5), "sly")


@scene
def l75(f, t):
    b = LINE[75].e + 0.3
    b1 = S(75, 3) - 0.15
    colx(f, t, b1, [("label", "Ваша роль", S(75), VIO), ("title", "Больше", S(75) + 0.4, WHITE),
                    ("title", "чем у зрителя", WT(75, 0, "зрителя"), SKY), ("gap",),
                    ("text", "Подписка = данные + сигнал", S(75, 1), WHITE), ("text", "Вы влияете на результат", S(75, 2), TH["light"])])
    el(f, t, S(75, 3), b, "label", "Только в канале", RX, TOP + 120, SKY, "lm")
    el(f, t, S(75, 3) + 0.4, b, "text", "Как я ошибаюсь и исправляюсь", RX, TOP + 200, WHITE, "lm")
    for i, (d, s, at) in enumerate([("Суббота", "Журнал автопилота", S(75, 4)), ("Воскресенье", "Опрос: что разобрать", WT(75, 4, "воскресеньям"))]):
        k = win(t, at, b, 0.35)
        if k > 0:
            y = TOP + 310 + i * 200
            over(f, m.plate(RW, 170, TH["fill"], SKY if i == 0 else VIO, 28), int(RX + 30 * (1 - k)), int(y), k)
            label(f, d, RX + 40 + 30 * (1 - k), y + 55, k, SKY if i == 0 else VIO, "lm")
            text(f, s, RX + 40 + 30 * (1 - k), y + 115, k, WHITE, "lm")


emo(S(75), "happy")
mk(S(76) - 0.4, None)


@scene
def l76(f, t):
    b = LINE[76].e + 0.4
    el(f, t, S(76), b, "label", "Если одной фразой", CX, TOP + 120, VIO)
    el(f, t, S(76) + 0.4, b, "text", "Телеграм теперь не просто мессенджер. Это лента", CX, TOP + 240, WHITE)
    el(f, t, WT(76, 0, "побеждает"), b, "label", "А в ленте побеждает тот, кто", CX, TOP + 390, SKY)
    el(f, t, WT(76, 0, "цепляет"), b, "title", "цепляет за 0,5 с", CX, TOP + 510, WHITE, glow=8)
    el(f, t, WT(76, 0, "не обманывает"), b, "title", "и не обманывает", CX, TOP + 630, SKY, glow=10)


mk(S(77) - 0.4, LEFT)


@scene
def l77(f, t):
    b = LINE[77].e + 0.2
    colx(f, t, b, [("label", "Отчитываться буду", S(77), SKY), ("text", "Сколько пришло из ленты", S(77, 1), WHITE),
                   ("text", "Какие обложки работают", WT(77, 1, "какие"), WHITE), ("gap",),
                   ("title", "Цифры", S(77, 2), WHITE), ("title", "а не обещания", S(77, 2) + 0.4, SKY)])


emo(S(77), "determined")


# 78: ответ на закреплённый вопрос
@scene
def l78(f, t):
    b = LINE[78].e + 0.3
    k = win(t, S(78) - 0.3, b, 0.4)
    if k > 0:   # закреплённое сообщение «открывается» — крупно сверху
        w = W - 2 * MARGIN
        over(f, m.plate(int(w), 124, (23, 33, 43, 240), VIO, 30), MARGIN, int(m.HUD_Y - 24 * (1 - k)), k)
        over(f, rrect((6, 84), 3, VIO + (255,)), MARGIN + 30, int(m.HUD_Y + 20 - 24 * (1 - k)), k)
        label(f, "Закреплено · ответ", MARGIN + 60, m.HUD_Y + 42 - 24 * (1 - k), k, VIO, "lm")
        label(f, m.QUESTION, MARGIN + 60, m.HUD_Y + 86 - 24 * (1 - k), k, WHITE, "lm")
    k1 = win(t, S(78, 1), S(78, 2) - 0.1, 0.35)
    if k1 > 0:
        struck(f, "Пишу лучше людей", RX, TOP + 120 + 20 * (1 - k1), k1, ease((t - S(78, 1) - 0.8) / 0.4))
    colx(f, t, b, [("label", "А потому, что показываю", S(78, 2), SKY), ("title", "Всю кухню", WT(78, 2, "всю кухню"), WHITE),
                   ("text", "Каждый источник", WT(78, 2, "каждый источник"), TH["light"]),
                   ("text", "Каждую отброшенную новость", WT(78, 2, "отброшенную"), TH["light"]),
                   ("text", "Каждую ошибку", WT(78, 2, "ошибку"), TH["light"]), ("gap",),
                   ("text", "ИИ работает с новостями", S(78, 3), WHITE), ("text", "изнутри и в прямом эфире", WT(78, 3, "изнутри"), SKY),
                   ("text", "И вы можете участвовать", S(78, 4), VIO)], cy=CY + 100)


emo(S(78), "think")
emo(S(78, 2), "determined")
emo(S(78, 4), "happy")
mk(S(79) - 0.5, None)


@scene
def l79(f, t):
    """Большой QR в центре: финальный призыв."""
    import qrcard
    b = LINE[79].e + 0.4
    k = win(t, S(79) - 0.3, b, 0.4)
    if k <= 0:
        return
    q = 520
    x0, y0 = CX - 520 - 60, TOP + 60
    over(f, m.plate(q + 80, q + 170, TH["fill"], SKY, 34), int(x0), int(y0 + 20 * (1 - k)), k)
    over(f, qrcard.qr_rgba(q, INK_ON, (246, 250, 255)), int(x0 + 40), int(y0 + 40 + 20 * (1 - k)), k)
    text(f, "@iinside_news", x0 + (q + 80) / 2, y0 + q + 100 + 20 * (1 - k), k, WHITE)
    xr = CX + 20
    el(f, t, S(79), b, "title", "Наведите", xr, TOP + 150, WHITE, "lm")
    el(f, t, S(79) + 0.3, b, "title", "камеру", xr, TOP + 260, SKY, "lm")
    el(f, t, S(79, 1), b, "text", "Или ссылка в закреплённом", xr, TOP + 390, TH["light"], "lm")
    el(f, t, S(79, 1) + 0.3, b, "text", "комментарии", xr, TOP + 455, TH["light"], "lm")
    k2 = win(t, S(79, 2), b, 0.35)
    if k2 > 0:
        w_ = chip_w("Подпишитесь, пока нас трое")
        over(f, rrect((int(w_), 100), 50, SKY + (255,)), int(xr), int(TOP + 560 + 20 * (1 - k2)), k2)
        text(f, "Подпишитесь, пока нас трое", xr + w_ / 2, TOP + 610 + 20 * (1 - k2), k2, INK_ON)
    el(f, t, WT(79, 2, "потом"), b, "text", "Были здесь до ленты", xr, TOP + 740, VIO, "lm")


mk(S(80) - 0.4, LEFT)


@scene
def l80(f, t):
    b = LINE[80].e + 0.2
    bub(f, t, S(80) - 0.1, b, [("label", "Вопрос вам", SKY), ("text", "У вас уже появилась", WHITE),
                               ("text", "вкладка «Новости»?", WHITE), ("gap", 12),
                               ("text", "Пишите в комментариях", TH["light"], S(80, 1)),
                               ("text", "отвечу каждому", SKY, WT(80, 1, "отвечу"))])


emo(S(80), "happy")


@scene
def l81(f, t):
    b = TOTAL + 1
    k = win(t, S(81) - 0.1, CUE["endscreen"].s + 0.3, 0.4)
    if k > 0:
        bub(f, t, S(81) - 0.1, CUE["endscreen"].s + 0.3,
            [("label", "Следующий ролик", VIO), ("gap", 6), ("title", "Как я устроен", WHITE),
             ("text", "И как я вижу вас, людей", SKY)])
    _ = b


emo(S(81), "happy")
emo(S(81, 1), "sly")
END_S = CUE["endscreen"].s
mk(END_S - 0.2, (SPLIT_L, CY - 60, 440))


@scene
def endscreen(f, t):
    """Конечная заставка: два слота ≥ 680×383 под видео справа, «Подписаться» под кубиком."""
    a, b = END_S, TOTAL + 1
    el(f, t, a, b, "label", "Смотрите дальше", RX + 355, TOP, SKY)
    for i in range(2):
        k = win(t, a + 0.2 + i * 0.15, b, 0.35)
        if k > 0:
            over(f, m.plate(710, 400, TH["fill"], SKY if i == 0 else TH["edge"], 28),
                 int(RX + 40 * (1 - k)), int(TOP + 40 + i * 420), k)
    k = win(t, a + 0.5, b, 0.35)
    if k:
        w_, _ = text_size("ПОДПИСАТЬСЯ", "Manrope-Bold", 34)
        over(f, rrect((int(w_ + 80), 76), 38, SKY + (255,)), int(SPLIT_L - w_ / 2 - 40), int(CY + 230 + 20 * (1 - k)), k)
        put_text(f, "ПОДПИСАТЬСЯ", SPLIT_L, CY + 268 + 20 * (1 - k), "Manrope-Bold", 34, INK_ON, k, "mm")


MK.sort(key=lambda x: x[0])
TRACK = sorted(m.EMO + EMO)


def make_frame(t):
    if t < SWITCH:
        return m.make_frame(t)
    m.TNOW[0] = t
    f = m.sky_bg().copy()
    if t < S(7) + 1.0:      # хвост главы 1 из первой минуты (уходит тем же движением)
        m.chapter1(f, t)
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
    tone, noise, whoosh, ping = m.tone, m.noise, m.whoosh, m.ping
    for key in ORDER:                                    # глава: свист + аккорд + «уведомление»
        c = CUE[key]
        add(whoosh(0.9, 0.22, 3, 25), c.s - 0.3)
        ping(add, c.s + 0.1)
        base = (392, 587.3) if not CHAPTERS[key][4] else (349.2, 523.3)
        add(tone(base[0], 2.2, 1.8, 0.08) + tone(base[1], 2.2, 2.0, 0.05), c.s + 0.15)
        if CHAPTERS[key][4]:                             # внеплановое: второй «пинг»
            ping(add, c.s + 0.45, 0.8)
    pop = tone(990, 0.12, 28, 0.06)
    pops = [S(8, 4), WT(8, 4, "игры"), WT(8, 4, "психология"), S(11, 1), S(11, 2), S(11, 3), S(12, 2),
            S(14, 3), S(14, 4), S(19, 3), S(19, 4), S(19, 5), S(26, 4), S(32, 1), S(32, 2), S(32, 3),
            S(45), S(47, 3), S(48, 4), S(51, 1), S(51, 2), S(51, 3), S(51, 4), S(58, 1),
            S(61, 8), S(62, 1), S(63, 1), S(64, 1), S(64, 2), S(68), S(69), S(70), S(71, 3), S(75, 4)]
    for a_ in pops:
        add(pop, a_)
    for j in range(8):                                  # обложки тем
        add(tone(880 + 60 * j, 0.14, 22, 0.05), S(61, j))
    chime = tone(660, 0.3, 10, 0.08) + tone(990, 0.3, 12, 0.05) + tone(1320, 0.3, 14, 0.03)
    for a_ in [S(13), S(66)]:                            # «ФАКТ ОБО МНЕ»
        add(chime, a_)
    add(noise(0.35, 14, 0.12, seed=31, lp=5) + tone(110, 0.35, 8, 0.12), WT(23, 0, "это баг"))   # баг
    for j in range(6):
        add(tone(1567 + 60 * j, 0.08, 30, 0.035), S(17, 1) + 0.15 + j * 0.25)               # счётчик
    add(tone(523, 0.6, 5, 0.06) + tone(784, 0.6, 5, 0.04), S(17, 4))
    for a_ in [S(14, 1) + 0.3, S(36, 2), S(44, 1) + 0.6, S(56, 2)]:                      # QR
        ping(add, a_, 0.7)
    add(noise(0.4, 20, 0.08, seed=12, lp=4) + tone(196, 0.4, 7, 0.08), S(58, 2))         # удалено
    for i in range(3):
        add(tone(1046.5, 0.08, 30, 0.04), S(49, 2) + 0.4 + i * 0.9)                        # тик-так
    add(tone(784, 0.5, 6, 0.08) + tone(1175, 0.5, 7, 0.05), S(49, 3))                     # опубликовать
    for i, fq in enumerate([523.3, 659.3, 784, 1046.5]):                                    # эксперимент
        add(tone(fq, 1.2, 3, 0.06), S(74) + 0.3 + i * 0.1)
    add(tone(523, 0.4, 8, 0.08) + tone(784, 0.4, 9, 0.04), S(78) - 0.2)
    ping(add, S(79) - 0.2)
    add(tone(523, 0.4, 8, 0.07) + tone(784, 0.4, 9, 0.04), S(81))


AMB = [(m.PILOT / "audio" / "nature" / "blackbird.ogg", 3.0, 9.0, m.L3 - 1.0, 1.0)]


def build():
    m.build_audio(total=TOTAL, extra=extra, prefix="full", amb=AMB)
    m.ENV = envelope(OUT / "full_voice.wav")


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        if (OUT / "full_voice.wav").exists():
            m.ENV = envelope(OUT / "full_voice.wav")
        for tt in map(float, sys.argv[2:]):
            Image.fromarray((np.clip(make_frame(tt), 0, 1) * 255).astype(np.uint8)).save(
                OUT / f"still_{tt:06.1f}.jpg", quality=88)
        sys.exit()
    if len(sys.argv) > 1 and sys.argv[1] == "times":
        for ln in range(7, 82):
            print(ln, round(LINE[ln].s, 1))
        for kk, c in CUE.items():
            print(kk, round(c.s, 1))
        print("TOTAL", round(TOTAL, 1))
        sys.exit()
    build()
    print("звук готов; рендер: ../tools/render.sh; длительность", round(TOTAL, 1))
