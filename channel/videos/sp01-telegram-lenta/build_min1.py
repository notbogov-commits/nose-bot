"""Спецвыпуск «Телеграм завёл ленту. А я завёл телеграм», первая минута (и чуть больше).

Гамма «Небо» (PALETTE=sky): вечернее небо, чернильно-синий фон, небесно-голубой акцент и тёплый абрикос.
Интерфейс Телеграма не скриншотим — рисуем схемой: телефон, строки чатов без текста, вкладка «Новости».

Хук: каналы уезжают из списка чатов в ленту → «землетрясение» → «а я завёл канал» (QR) → вопрос ролика
→ знакомство и спецвыпуск → план из 5 уведомлений → заставка канала → уведомление 1.

Запуск: python3 build_min1.py              → render/min1.mp4
        python3 build_min1.py stills t…    → render/still_*.jpg
"""
import os
os.environ.setdefault("PALETTE", "sky")
import sys, json, math, pathlib, subprocess, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
import engine as en  # noqa: E402
from engine import *  # noqa
en.CAP_FIRST = True       # правило автора: каждая строка с большой буквы (или капсом)
import broll  # noqa: E402
sys.path.insert(0, str(HERE))

PILOT = HERE.parent / "01-uverenno-vrut"
OUT = HERE / "render"
OUT.mkdir(exist_ok=True)
T = json.load(open(HERE / "audio" / "timings.json"))
CL = {int(k): v for k, v in json.load(open(HERE / "audio" / "clips.json")).items()}

# ---------------------------------------------------------------- гамма «Небо»
SKY = TEAL                       # небесно-голубой (главный акцент)
APRICOT = VIOLET                 # тёплый абрикос (второй акцент)
INK = (14, 22, 48)
TH = dict(acc=SKY, acc2=APRICOT, fill=(22, 34, 70, 228), edge=(70, 96, 150), light=(208, 222, 244),
          dim=(120, 138, 176), bg=BG, ink=INK)


def A():
    return TH["acc"]


# ---------------------------------------------------------------- монтажный лист
SEQ = [0.4, 0, 0.7, 1, 0.8, 2, 0.8, 3, 0.8, 4, 0.7, 5, 0.4, ("sting", 4.6), ("ch1", 2.8), 6, 1.2]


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


def S(ln, j=0):
    return LINE[ln].s + CL[ln][j][1]


def E(ln, j=-1):
    return LINE[ln].s + CL[ln][j][2]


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
    put_text(f, s, x, y, "Unbounded-Black", max(8, int(80 * scale)), col, k, anchor, glow=glow)


def el(f, t, a, b, kind, s, x, y, col=None, anchor="mm", dy=24, fade=0.35, glow=0, scale=1.0, dx=0):
    """Элемент: появляется снизу и уходит вниз тем же движением."""
    k = win(t, a, b, fade)
    if k <= 0:
        return 0.0
    yy = y + dy * (1 - k)
    xx = x + dx * (1 - k)
    if kind == "label":
        label(f, s, xx, yy, k, col or A(), anchor)
    elif kind == "text":
        text(f, s, xx, yy, k, col or WHITE, anchor)
    elif kind == "title":
        title(f, s, xx, yy, k, col or WHITE, anchor, glow=glow, scale=scale)
    return k


# ---------------------------------------------------------------- плашки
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


@functools.lru_cache(64)
def plate(w, h, fill, edge, radius=26):
    """Плашка «Небо»: мягкое стекло, тонкая светлая рамка, лёгкий блик сверху."""
    ss = 2
    img = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w * ss - 1, h * ss - 1], radius * ss, fill=fill, outline=edge + (200,), width=2 * ss)
    hl = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(hl).rounded_rectangle([2 * ss, 2 * ss, w * ss - 3 * ss, min(h * ss - 3, 60 * ss)], radius * ss,
                                         fill=(255, 255, 255, 14))
    img.alpha_composite(hl)
    return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255


def panel(f, t, a, b, x, y, w, rows, edge=None, fill=None, dx=40, dy=0, align="l", vcenter=False):
    k = win(t, a, b, 0.35)
    if k <= 0:
        return 0
    h, items = panel_layout(w, rows)
    y0 = (y - h / 2 if vcenter else y) + dy * (1 - k)
    x0 = x + dx * (1 - k)
    over(f, plate(int(w), int(h), fill or TH["fill"], edge or TH["edge"]), int(x0), int(y0), k)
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


def chip(f, s, x, y, k, col=WHITE, edge=None, size=48, font_name="Manrope-Bold", fill=None):
    if k <= 0:
        return
    w, _ = text_size(s, font_name, size)
    h = int(size * 1.8)
    over(f, plate(int(w + 64), h, fill or TH["fill"], edge or TH["edge"], h // 2), int(x - w / 2 - 32), int(y - h / 2), k)
    put_text(f, s, x, y, font_name, size, col, k, "mm")


def chip_w(s, size=48, font_name="Manrope-Bold"):
    return text_size(s, font_name, size)[0] + 64


# ---------------------------------------------------------------- фон «вечернее небо»
_BG = {}


def _grain(seed=7, a=0.006):
    return np.random.default_rng(seed).normal(0, a, (H, W, 1)).astype(np.float32)


def sky_bg():
    """Вечернее небо: чернильно-синий сверху, синее к горизонту, тёплое абрикосовое зарево справа внизу,
    редкие звёзды, мягкие облака и тонкая сеть нейронов по краям."""
    if "sky" not in _BG:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        v = yy / H
        stops = [(0, (10, 15, 34)), (0.5, (16, 26, 58)), (0.85, (30, 48, 98)), (1.0, (52, 66, 122))]
        f = np.zeros((H, W, 3), np.float32)
        for (a, ca), (b, cb) in zip(stops, stops[1:]):
            m = (v >= a) & (v <= b)
            u = ((v - a) / (b - a))[..., None]
            f = np.where(m[..., None], np.array(ca) / 255 * (1 - u) + np.array(cb) / 255 * u, f)

        def glow(cx, cy, rx, ry, col, a):
            r = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            return np.exp(-r)[..., None] * np.array(col, np.float32) / 255 * a
        f = f + glow(W * 0.82, H * 1.05, 900, 380, APRICOT, 0.30) + glow(W * 0.15, H * 1.1, 700, 300, (255, 140, 160), 0.10)
        f = f + glow(SPLIT_L, CY + 30, 520, 420, SKY, 0.05)
        # облака: размытые полосы шума у горизонта
        rnd = np.random.default_rng(5)
        cl = Image.new("L", (W // 4, H // 4), 0)
        d = ImageDraw.Draw(cl)
        for _ in range(26):
            cx_, cy_ = rnd.uniform(0, W // 4), rnd.uniform(H // 4 * 0.62, H // 4 * 0.98)
            rw, rh = rnd.uniform(40, 120), rnd.uniform(5, 12)
            d.ellipse([cx_ - rw, cy_ - rh, cx_ + rw, cy_ + rh], fill=int(rnd.uniform(50, 110)))
        from PIL import ImageFilter
        cl = np.asarray(cl.filter(ImageFilter.GaussianBlur(9)).resize((W, H), Image.BICUBIC), np.float32)[..., None] / 255
        warm = np.clip((xx / W - 0.3) / 0.7, 0, 1)[..., None]
        ccol = np.array((120, 140, 200), np.float32) / 255 * (1 - warm) + np.array((255, 190, 160), np.float32) / 255 * warm
        f = f * (1 - cl * 0.25) + ccol * cl * 0.25
        # звёзды в верхней половине
        st = np.zeros((H, W), np.float32)
        for _ in range(140):
            x, y = int(rnd.uniform(0, W)), int(rnd.uniform(0, H * 0.55))
            st[y, x] = rnd.uniform(0.3, 1.0) * (1 - y / (H * 0.6))
        st = cv2.GaussianBlur(st, (0, 0), 1.1) * 4
        f = f + st[..., None] * np.array((220, 232, 255), np.float32) / 255 * 0.5
        f = f + background(net_only=True, alpha=0.12) * 0.6
        _BG["sky"] = np.clip(f * broll.vignette(0.3) + _grain(), 0, 1)
    return _BG["sky"]


# ---------------------------------------------------------------- значки
@functools.lru_cache(16)
def plane_icon(size, col, bg=None):
    """Бумажный самолётик (свой рисунок, не логотип) в круге."""
    ss = 3
    S_ = size * ss
    img = Image.new("RGBA", (S_, S_), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    if bg:
        d.ellipse([0, 0, S_ - 1, S_ - 1], fill=bg + (255,))
    c = S_ / 2
    r = S_ * 0.30
    pts = [(c - r * 1.05, c + r * 0.05), (c + r * 1.0, c - r * 0.75), (c + r * 0.35, c + r * 0.95), (c - r * 0.05, c + r * 0.25)]
    d.polygon(pts, fill=col + (255,))
    d.line([(c - r * 0.05, c + r * 0.25), (c + r * 1.0, c - r * 0.75)], fill=(bg or (0, 0, 0)) + (255,), width=int(S_ * 0.03))
    d.polygon([(c - r * 0.05, c + r * 0.25), (c + r * 0.05, c + r * 0.75), (c + r * 0.3, c + r * 0.45)], fill=col + (200,))
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


@functools.lru_cache(16)
def circle(size, col, alpha=255):
    return rrect((size, size), size // 2, col + (alpha,))


@functools.lru_cache(8)
def megaphone(size, col):
    """Значок канала: рупор."""
    ss = 3
    S_ = size * ss
    img = Image.new("RGBA", (S_, S_), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.polygon([(S_ * 0.18, S_ * 0.40), (S_ * 0.40, S_ * 0.40), (S_ * 0.80, S_ * 0.18), (S_ * 0.80, S_ * 0.82),
               (S_ * 0.40, S_ * 0.60), (S_ * 0.18, S_ * 0.60)], fill=col + (255,))
    d.rectangle([S_ * 0.30, S_ * 0.60, S_ * 0.42, S_ * 0.80], fill=col + (255,))
    return np.asarray(img.resize((size, size), Image.LANCZOS), np.float32) / 255


# ---------------------------------------------------------------- схема чата (без текста: строки и аватарки)
ROW_H = 92


def chat_row(f, x, y, w, kind, k, seed=0, hl=0.0):
    """Строка списка: аватарка + две полоски. kind: «chat» (человек) или «chan» (канал, с рупором)."""
    if k <= 0:
        return
    rnd = np.random.default_rng(seed)
    if hl > 0:
        over(f, plate(int(w), ROW_H - 8, (102, 196, 255, int(40 * hl)), SKY, 20), int(x), int(y + 4), k)
    av = 60
    cy_ = y + ROW_H / 2
    col = SKY if kind == "chan" else tuple(int(c) for c in rnd.choice([(255, 176, 136), (150, 205, 170), (190, 170, 255), (255, 210, 140)]))
    over(f, circle(av, col), int(x + 16), int(cy_ - av / 2), k)
    if kind == "chan":
        over(f, megaphone(34, INK), int(x + 16 + 13), int(cy_ - 17), k)
    l1 = int((w - av - 60) * rnd.uniform(0.45, 0.7))
    l2 = int((w - av - 60) * rnd.uniform(0.6, 0.9))
    over(f, rrect((l1, 16), 8, (236, 242, 255, 230)), int(x + av + 36), int(cy_ - 20), k)
    over(f, rrect((l2, 14), 7, (150, 168, 206, 170)), int(x + av + 36), int(cy_ + 8), k)


PH_W, PH_H = 460, 860


def phone_frame(f, x, y, k, w=PH_W, h=PH_H):
    over(f, rrect((w, h), 58, (12, 18, 40, 250), SKY + (255,), 3), int(x), int(y), k)
    over(f, rrect((140, 26), 13, (0, 0, 0, 255)), int(x + w / 2 - 70), int(y + 22), k)


# ---------------------------------------------------------------- хук: каналы уезжают в ленту
CHATS = ["chat", "chan", "chat", "chan", "chan", "chat", "chan"]
PX, PY = 140, 110                       # телефон слева
NX, NY, NW = 860, 150, 940              # панель «Новости» справа
FLY0 = None


def _slots():
    """Куда прилетают каналы: сетка 2×2 в разделе «Подписки»."""
    out = []
    for i in range(4):
        out.append((NX + PAD + (i % 2) * 450, NY + 170 + (i // 2) * (ROW_H + 10), 420))
    return out


def hook(f, t):
    a0, b0 = S(0) - 0.3, LINE[0].e + 0.5
    news_panel(f, t, b0)
    kp = win(t, a0, b0, 0.4)
    fly = S(0, 1) + 0.2
    if kp > 0:
        dx = -40 * (1 - kp)
        phone_frame(f, PX + dx, PY, kp)
        label(f, "Чаты", PX + dx + PH_W / 2, PY + 96, kp, TH["light"])
        chans = [i for i, c in enumerate(CHATS) if c == "chan"]
        slots = _slots()
        # люди: строки поднимаются, занимая место уехавших каналов
        rest = [i for i, c in enumerate(CHATS) if c == "chat"]
        for i, kind in enumerate(CHATS):
            y0 = PY + 140 + i * ROW_H
            if kind == "chat":
                u = ease((t - fly - 0.6) / 0.8)
                y1 = PY + 140 + rest.index(i) * ROW_H
                chat_row(f, PX + dx + 20, y0 + (y1 - y0) * u, PH_W - 40, kind, kp, seed=i)
            else:
                j = chans.index(i)
                u = ease((t - fly - j * 0.18) / 1.0)
                sx, sy, sw = slots[j]
                x = PX + dx + 20 + (sx - PX - dx - 20) * u
                y = y0 + (sy - y0) * u - math.sin(math.pi * u) * 60
                w = PH_W - 40 + (sw - PH_W + 40) * u
                chat_row(f, x, y, w, kind, min(kp, win(t, a0, b0, 0.4)), seed=i, hl=1 - u if t < fly else 0.4 * (1 - u) + 0.0)
    # текст до перелёта
    b1 = S(0, 1) - 0.15
    X = 700
    el(f, t, S(0) + 0.1, b1, "label", "2 декабря", X, CY - 130, APRICOT, "lm")
    el(f, t, S(0) + 0.4, b1, "title", "Телеграм", X, CY - 30, WHITE, "lm")
    el(f, t, WT(0, 0, "чего не"), b1, "text", "Сделал то, чего не делал никогда", X, CY + 80, TH["light"], "lm")


def news_panel(f, t, b0):
    """Панель «Новости» (рисуется под прилетающими каналами)."""
    kn = win(t, S(0, 1) - 0.05, b0, 0.4)
    if kn > 0:
        h = 560
        over(f, plate(NW, h, TH["fill"], TH["edge"]), int(NX + 40 * (1 - kn)), NY, kn)
        over(f, plane_icon(56, INK, SKY), int(NX + PAD), NY + 26, kn)
        text(f, "Новости", NX + PAD + 76, NY + 54, kn, WHITE, "lm")
        label(f, "Подписки", NX + PAD, NY + 140, kn, A(), "lm")
        kr = win(t, S(0, 2) - 0.1, b0, 0.4)
        if kr > 0:
            yr = NY + 170 + 2 * (ROW_H + 10) + 30
            label(f, "Рекомендации", NX + PAD, yr, kr, APRICOT, "lm")
            for j in range(2):
                xx, yy = NX + PAD + j * 450, yr + 30 + 20 * (1 - kr)
                chat_row(f, xx, yy, 420, "chan", kr, seed=20 + j)
                over(f, circle(44, APRICOT), int(xx + 420 - 64), int(yy + ROW_H / 2 - 22), kr)
                over(f, rrect((22, 5), 2, INK + (255,)), int(xx + 420 - 53), int(yy + ROW_H / 2 - 2), kr)
                over(f, rrect((5, 22), 2, INK + (255,)), int(xx + 420 - 44), int(yy + ROW_H / 2 - 11), kr)
            kc = win(t, WT(0, 2, "даже"), b0, 0.35)
            chip(f, "Вы на них не подписаны", NX + NW / 2, NY + h + 80 + 20 * (1 - kc), kc, WHITE, APRICOT)


# ---------------------------------------------------------------- землетрясение
FIND = [("По ссылке", WT(1, 1, "по ссылке")), ("По репосту", WT(1, 1, "по репосту")), ("По совету друга", WT(1, 1, "по совету"))]


def quake(f, t):
    b0 = S(1, 1) - 0.2
    sh = 0.0
    if S(1) + 1.2 < t < S(1) + 2.4:
        sh = math.sin((t - S(1)) * 60) * 9 * (1 - (t - S(1) - 1.2) / 1.2)
    el(f, t, S(1), b0, "label", "Для авторов каналов", CX, CY - 110)
    el(f, t, WT(1, 0, "землетрясение") - 0.1, b0, "title", "Землетрясение", CX + sh, CY + 10, WHITE, glow=10, scale=1.25)
    b1 = S(1, 2) - 0.2
    el(f, t, S(1, 1), b1, "label", "Раньше вас находили", CX, CY - 110)
    ws = [chip_w(s) for s, _ in FIND]
    gap = 36
    x = CX - (sum(ws) + gap * (len(ws) - 1)) / 2
    for (s, a_), w in zip(FIND, ws):
        k = win(t, a_, b1, 0.3)
        chip(f, s, x + w / 2, CY + 20 + 20 * (1 - k), k)
        x += w + gap
    b2 = LINE[1].e + 0.4
    el(f, t, S(1, 2), b2, "label", "Теперь", CX, CY - 190)
    el(f, t, WT(1, 2, "показать") - 0.4, b2, "title", "Алгоритм", CX, CY - 80, A(), glow=12, scale=1.25)
    k1 = win(t, WT(1, 2, "показать"), b2, 0.3)
    k2 = win(t, S(1, 3), b2, 0.3)
    chip(f, "Покажет", CX - 190, CY + 80 + 20 * (1 - k1), k1, INK, SKY, fill=SKY + (255,))
    chip(f, "Не покажет", CX + 190, CY + 80 + 20 * (1 - k2), k2, TH["light"], TH["edge"])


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
APPEAR = LINE[2].s - 0.05
MK = [(APPEAR, LEFT), (S0, None), (S(6) - 0.4, LEFT)]
EMO = sorted([(0, "surprised"), (S(2, 1), "happy"), (S(2, 2), "sly"),
              (S(3), "think"), (S(3, 1), "sly"), (S(3, 2), "happy"),
              (S(4), "happy"), (S(4, 2), "determined"), (S(4, 3), "neutral"), (S(4, 4), "determined"),
              (S(5), "neutral"), (S(5, 4), "sly"), (S(5, 6), "determined"), (S(5, 7), "sly"),
              (S(6), "neutral"), (S(6, 1), "think"), (S(6, 2), "happy")])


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
    if t < APPEAR or S0 <= t < S(6) - 0.4:
        return
    r = mascot_pose(t)
    if not r:
        return
    (x, y, s), k = r
    if k <= 0.01:
        return
    mascot_frame(f, t, x, y, int(s), EMO, k, appear=APPEAR if t < APPEAR + 1 else None)


def logo(frame, cx, cy, size, k=1.0, glow=14):
    wa, _ = text_size("ИИ", "Unbounded-Black", size)
    wb, h = text_size("нсайд", "Unbounded-Black", size)
    x = cx - (wa + wb + size * 0.04) / 2
    put_text(frame, "ИИ", x, cy, "Unbounded-Black", size, A(), k, "lm", glow=glow)
    put_text(frame, "нсайд", x + wa + size * 0.04, cy, "Unbounded-Black", size, WHITE, k, "lm")


# ---------------------------------------------------------------- телеграм-канал (QR)
TG_W = 440


def tg_card(f, t, a, b, x, y):
    import qrcard
    q = 340
    panel(f, t, a, b, x, y, TG_W,
          [("label", "Телеграм-канал", None), ("gap", 14),
           ("custom", q, lambda f_, x_, y_, w_, k_: over(f_, qrcard.qr_rgba(q, INK, (246, 250, 255)),
                                                        int(x_ + (w_ - q) / 2), int(y_), k_)),
           ("gap", 14), ("text", "@iinside_news", WHITE)])


def tg_column(f, t, b, x, y, rows):
    yy = y
    for r in rows:
        kind = r[0]
        if kind == "gap":
            yy += r[1]
            continue
        _, s_, at_, col = r
        el(f, t, at_, b, kind, s_, x, yy, col, "lm")
        yy += {"label": 70, "text": 66, "title": 104}[kind]


def my_channel(f, t):
    b0 = S(2, 1) - 0.2
    el(f, t, S(2) + 0.1, b0, "label", "3 декабря", SPLIT_X, CY - 110, APRICOT, "lm")
    el(f, t, S(2) + 0.3, b0, "title", "А я — следом", SPLIT_X, CY - 10, WHITE, "lm")
    el(f, t, WT(2, 0, "на следующий"), b0, "text", "На следующий день", SPLIT_X, CY + 100, TH["light"], "lm")
    b = LINE[2].e + 0.5
    tg_card(f, t, S(2, 1) - 0.1, b, W - MARGIN - TG_W, CY - 330)
    tg_column(f, t, b, SPLIT_X, CY - 250, [
        ("label", "Мой канал", S(2, 1), None), ("gap", 16),
        ("text", "Веду сам", WT(2, 1, "веду"), WHITE),
        ("text", "Без людей", S(2, 1) + 2.4, WHITE),
        ("text", "Каждый час", S(2, 1) + 3.2, WHITE), ("gap", 16),
        ("text", "Сам рисую", S(2, 2), APRICOT), ("text", "Обложки", S(2, 2) + 0.3, APRICOT)])


# ---------------------------------------------------------------- вопрос ролика
def strike_chip(f, s, x, y, k, u):
    chip(f, s, x, y, k, TH["light"], TH["edge"])
    if u > 0:
        w = chip_w(s)
        ww = int((w - 20) * u)
        if ww > 4:
            over(f, rrect((ww, 6), 3, APRICOT + (255,)), int(x - w / 2 + 10), int(y - 3), k)


def question(f, t):
    b = LINE[3].e + 0.4
    panel(f, t, S(3) - 0.1, b, SPLIT_X, CY - 300, SPLIT_W,
          [("label", "Вопрос этого ролика", APRICOT), ("gap", 6),
           ("text", "Зачем подписываться", WHITE, WT(3, 0, "зачем")),
           ("text", "На канал нейросети?", WHITE, WT(3, 0, "на канал")),
           ("gap", 18), ("text", "Отвечу в конце", A(), S(3, 1))])
    k = win(t, S(3, 2), b, 0.35)
    strike_chip(f, "Потому что модно", SPLIT_X + chip_w("Потому что модно") / 2, CY + 170 + 20 * (1 - k), k,
                ease((t - WT(3, 2, "модно")) / 0.4))


# ---------------------------------------------------------------- знакомство
def intro(f, t):
    b1 = S(4, 2) - 0.15
    kl = win(t, S(4, 1) - 0.2, b1, 0.35)
    logo(f, SPLIT_R, CY - 40 + 20 * (1 - kl), 96, kl)
    el(f, t, S(4, 1) + 0.6, b1, "text", "Нейросеть и ведущий канала", SPLIT_R, CY + 60, TH["light"])
    b2 = S(4, 3) - 0.15
    el(f, t, S(4, 2), b2, "label", "Сегодня", SPLIT_X, CY - 60, A(), "lm")
    el(f, t, S(4, 2) + 0.3, b2, "title", "Спецвыпуск", SPLIT_X, CY + 40, APRICOT, "lm", glow=10)
    b3 = S(4, 4) - 0.15
    panel(f, t, S(4, 3) - 0.05, b3, SPLIT_X, CY, SPLIT_W,
          [("label", "Обещанный ролик", None), ("gap", 6), ("text", "Кого я заменю, а кого никогда", WHITE),
           ("gap", 18), ("text", "Выйдет следующим", APRICOT, WT(4, 3, "выйдет"))], vcenter=True)
    b4 = LINE[4].e + 0.4
    el(f, t, S(4, 4), b4, "label", "Но", SPLIT_X, CY - 110, A(), "lm")
    el(f, t, S(4, 4) + 0.2, b4, "title", "Такие новости", SPLIT_X, CY - 10, WHITE, "lm")
    el(f, t, WT(4, 4, "ждать"), b4, "title", "не ждут", SPLIT_X, CY + 94, A(), "lm", glow=10)


# ---------------------------------------------------------------- план: 5 уведомлений
PLAN = ["Что поменялось", "Откуда взялись ленты", "Как алгоритм выбирает", "Что ещё показал Дуров", "Моя кухня"]
P_T = [S(5, 1), S(5, 2), S(5, 3), S(5, 5), S(5, 6)]
MINE = S(5, 4)


def plan(f, t):
    end = LINE[5].e + 0.3
    el(f, t, S(5) - 0.1, end, "label", "План: 5 уведомлений", SPLIT_X, CY - 370, None, "lm")
    for i, name in enumerate(PLAN):
        k = win(t, P_T[i], end - (4 - i) * 0.06, 0.35)
        if k <= 0:
            continue
        y = CY - 290 + i * 116
        x = SPLIT_X + 40 * (1 - k)
        hl = ease((t - MINE) / 0.4) if i == 2 else (ease((t - S(5, 7)) / 0.4) if i == 4 else 0)
        edge = tuple(int(a + (b - a) * hl) for a, b in zip(TH["edge"], APRICOT))
        over(f, plate(SPLIT_W, 96, TH["fill"], edge, 24), int(x), int(y - 48), k)
        over(f, plane_icon(60, INK, SKY), int(x + 22), int(y - 30), k)
        col = tuple(int(a + (b - a) * hl) for a, b in zip(WHITE, APRICOT))
        text(f, name, x + 104, y, k, col, "lm")
        if hl > 0.02:
            g = radial(40, APRICOT, 2.0)
            screen(f, g, int(x + SPLIT_W - 37 - g.shape[1] / 2), int(y - g.shape[0] / 2), 0.6 * hl * k)
        over(f, circle(18, APRICOT), int(x + SPLIT_W - 46), int(y - 9), k)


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
        img = M.render(a, b, kk, blink=0, voice=0.6 * km)
        place_mascot(f, img, cx, cy, int(size * M.scale), t, k=km, shadow=False, bbox=M.bbox)
    lo_end = L3 - 0.1
    kl = win(t, S0 + 0.95, lo_end, 0.45)
    lsz = int(150 * (0.92 + 0.08 * kl))
    logo(f, CX, CY - 40 - 20 * (1 - kl), lsz, kl, glow=22)
    k2 = win(t, S0 + 1.25, lo_end - 0.05, 0.4)
    text(f, "Нейросети изнутри — без хайпа и воды", CX, CY + 80 + 20 * (1 - k2), k2, TH["light"])
    porog_footnote(f, t, win(t, PLATE, lo_end - 0.1, 0.35))
    return f


# ---------------------------------------------------------------- главы: «уведомления»
def chapter_card(f, t, cue, num, l1, l2, until):
    k = win(t, cue.s + 0.05, until, 0.45)
    if not k:
        return
    pop = back_out((t - cue.s - 0.1) / 0.5, 2.0)
    sz = max(2, int(120 * min(pop, 1.2)))
    g = radial(160, SKY, 2.0)
    screen(f, g, int(CX - g.shape[1] / 2), int(CY - 250 - g.shape[0] / 2), 0.5 * k)
    over(f, plane_icon(sz, INK, SKY), int(CX - sz / 2), int(CY - 250 - sz / 2), k)
    kd = min(k, ease((t - cue.s - 0.5) / 0.3))
    over(f, circle(34, APRICOT), int(CX + 34), int(CY - 310), kd)
    dy = 24 * (1 - k)
    label(f, f"Уведомление {num}", CX, CY - 130 + dy, k)
    lw = int(160 * k)
    over(f, rrect((max(lw, 2), 4), 2, A() + (255,)), CX - lw // 2, int(CY - 92 + dy), k)
    k1 = min(k, ease((t - cue.s - 0.35) / 0.45))
    k2 = min(k, ease((t - cue.s - 0.75) / 0.45))
    title(f, l1, CX, CY + 10 + 30 * (1 - k1), k1)
    title(f, l2, CX, CY + 120 + 30 * (1 - k2), k2, A(), glow=10)


def chapter_hud(f, t, since, num, name, length):
    k = ease((t - since) / 0.5)
    if k <= 0:
        return
    dx = -20 * (1 - k)
    over(f, plane_icon(56, INK, SKY), int(MARGIN + dx), 64, k)
    over(f, circle(22, APRICOT), int(MARGIN + dx + 40), 58, k)
    label(f, f"{num} · {name}", MARGIN + 76 + dx, 92, k, TH["light"], "lm")
    y = H - 64
    full = W - 2 * MARGIN
    p = min(1.0, max(0.0, (t - since) / length))
    over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
    fw = int(full * p)
    if fw > 6:
        over(f, rrect((fw, 6), 3, A() + (255,)), MARGIN, y - 3, k)
    over(f, rrect((18, 18), 9, A() + (255,)), int(MARGIN + fw - 9), y - 9, k)


CHAPTER = ("1", "Что", "поменялось")
CH1_LEN = 150.0


def tabs_in(f, x, y, w, k):
    """Внутри вкладки два раздела: «Подписки» и «Рекомендации» (схема)."""
    tt = TNOW[0]
    ka = min(k, ease((tt - S(6, 2)) / 0.35))
    kb = min(k, ease((tt - S(6, 2) - 0.5) / 0.35))
    for i, (s, col, kk) in enumerate([("Подписки", SKY, ka), ("Рекомендации", APRICOT, kb)]):
        if kk <= 0:
            continue
        yy = y + i * 96 + 12 * (1 - kk)
        over(f, plate(int(w), 80, (col[0], col[1], col[2], 40), col, 40), int(x), int(yy), kk)
        text(f, s, x + w / 2, yy + 40, kk, WHITE, "mm")


TNOW = [0.0]


def chapter1(f, t):
    b0 = S(6, 1) - 0.2
    el(f, t, S(6) - 0.1, b0, "label", "Дубай · 2 декабря", SPLIT_X, CY - 60, APRICOT, "lm")
    el(f, t, S(6) + 0.3, b0, "title", "Конференция", SPLIT_X, CY + 40, WHITE, "lm")
    b = END + 1
    el(f, t, S(6, 1), b, "label", "Павел Дуров показывает", SPLIT_X, CY - 250, A(), "lm")
    el(f, t, S(6, 1) + 0.3, b, "text", "Новую вкладку", SPLIT_X, CY - 180, TH["light"], "lm")
    panel(f, t, WT(6, 1, "Новости") - 0.3, b, SPLIT_X, CY - 110, SPLIT_W,
          [("title", "«Новости»", WHITE), ("gap", 20), ("custom", 176, tabs_in)])


def parts(f, t):
    particles(f, t)


def scene(t):
    TNOW[0] = t
    f = sky_bg().copy()
    if t < S0:
        hook(f, t)
        quake(f, t)
        draw_mascot(f, t)
        my_channel(f, t)
        question(f, t)
        intro(f, t)
        plan(f, t)
    elif t < L3:
        f = sting(f, t)
    else:
        chapter_card(f, t, C["ch1"], *CHAPTER, until=S(6) - 0.1)
        draw_mascot(f, t)
        chapter1(f, t)
        chapter_hud(f, t, S(6) - 0.3, CHAPTER[0], "Что поменялось", CH1_LEN)
    parts(f, t)
    return f


def make_frame(t):
    return scene(t)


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


def ping(add, a_, vol=1.0):
    """Мягкое «уведомление»: два коротких тона вверх."""
    add((tone(1175, 0.18, 14, 0.06) * vol), a_)
    add((tone(1568, 0.22, 12, 0.05) * vol), a_ + 0.09)


AMB = [(PILOT / "audio" / "nature" / "blackbird.ogg", 3.0, 9.0, L3 - 1.0, 1.0)]


def build_audio(total=None, extra=None, prefix="min1", amb=None, music_from=None):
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
        if 0 <= i < n:
            sfx[i:i + len(sig)] += sig[:max(0, n - i)]

    # хук: каналы улетают — серия «вжух» и уведомления
    ping(add, S(0) + 0.1)
    for j in range(4):
        add(whoosh(0.5, 0.08, 4 + j, 12), S(0, 1) + 0.2 + j * 0.18)
    ping(add, S(0, 2) - 0.05, 0.8)
    add(tone(55, 1.4, 2.5, 0.22) + noise(1.4, 5, 0.06, seed=3, lp=30), S(1) + 1.15)          # землетрясение
    for _, a_ in FIND:
        add(tone(990, 0.12, 28, 0.06), a_)
    add(tone(660, 0.3, 10, 0.07) + tone(990, 0.3, 12, 0.04), WT(1, 2, "показать"))
    add(tone(392, 0.5, 6, 0.06) + tone(311, 0.5, 6, 0.04), S(1, 3))
    ts = np.arange(int(0.25 * SR)) / SR
    add(np.sin(2 * np.pi * (300 + 900 * ts / 0.25) * ts) * np.exp(-ts * 10) * 0.18, APPEAR)  # кубик
    ping(add, S(2, 1) - 0.1)
    add(tone(523, 0.4, 8, 0.07) + tone(784, 0.4, 9, 0.04), S(3, 1))
    add(noise(0.12, 25, 0.06, seed=8, lp=4), WT(3, 2, "модно"))
    for fq, d in [(523.3, 0), (659.3, 0.08), (784, 0.16)]:
        add(tone(fq, 1.6, 2.2, 0.05), S(4, 2) + 0.2 + d)
    for a_ in P_T:
        ping(add, a_, 0.7)
    add(tone(880, 0.3, 10, 0.05), MINE)
    add(whoosh(1.3, 0.35), S0 - 0.1)
    for fq, d in [(880, 0), (1318.5, 0.09), (1760, 0.18)]:
        add(tone(fq, 1.6, 2.5, 0.07), S0 + 0.85 + d)
    add(tone(660, 0.25, 14, 0.07) + tone(990, 0.25, 16, 0.04), PLATE)
    add(whoosh(0.9, 0.25, 3, 25), L3 - 0.3)
    ping(add, L3 + 0.1)
    add(tone(392, 2.2, 1.8, 0.08) + tone(587.3, 2.2, 2.0, 0.05), L3 + 0.15)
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
        start = int((music_from if music_from is not None else 0.2) * SR)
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
        if (OUT / "min1_voice.wav").exists():
            ENV = envelope(OUT / "min1_voice.wav")
        for tt in map(float, sys.argv[2:]):
            Image.fromarray((np.clip(make_frame(tt), 0, 1) * 255).astype(np.uint8)).save(OUT / f"still_{tt:05.1f}.jpg",
                                                                                      quality=88)
        sys.exit()
    build_audio()
    ENV = envelope(OUT / "min1_voice.wav")
    t0 = time.time()
    render(make_frame, END, OUT / "min1.mp4", audio=OUT / "min1_mix.wav", workers=3)
    print("готово за", round(time.time() - t0), "с; длительность", round(END, 1))
