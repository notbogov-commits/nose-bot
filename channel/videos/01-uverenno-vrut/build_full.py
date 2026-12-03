"""Пилот целиком: первая минута (build_min1) + главы 1–5 + финал + конечная заставка.

Запуск: python3 build_full.py            →  render/full.mp4
        python3 build_full.py stills t…  →  render/still_*.jpg (проверка кадров)

Правила монтажа (те же, что в первой минуте):
- паузы только на стыках блоков; внутри блока строки идут подряд, каждая — целиком;
- три стиля текста: ПОДПИСЬ (капс 34), Текст (48), Заголовок (Unbounded 80); моно — только «экранный» текст;
- всё, что появилось, уходит тем же движением (win() + сдвиг × (1 − k));
- сцены с кубиком чередуются с полноэкранными фото (Викисклад, см. assets/CREDITS.md).
"""
import sys, json, math, pathlib, subprocess
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "lib"))
import build_min1 as m  # noqa: E402
from engine import *  # noqa
import broll  # noqa: E402

label, text, title, LIGHT = m.label, m.text, m.title, m.LIGHT
A = HERE / "assets"
CL = {int(k): v for k, v in json.load(open(HERE / "audio" / "clips.json")).items()}
T = m.T
OUT = m.OUT

# ---------------------------------------------------------------- монтажный лист после первой минуты
T0 = m.C["b5"].e + 0.25
SEQ2 = [4, 0.2, 5, 0.2, 6, 0.2, 7, 0.2, 8, 0.8, ("ch2", 2.8),
        9, 0.2, 10, 0.2, 11, 0.2, 12, 0.4, 13, 0.8, ("ch3", 2.8),
        14, 0.2, 15, 0.2, 16, 0.2, 17, 0.2, 18, 0.4, 19, 0.8, ("ch4", 2.8),
        20, 0.2, 21, 0.2, 22, 0.2, 23, 0.2, 24, 0.2, 25, 0.8, ("ch5", 2.8),
        26, 0.3, 27, 0.3, 28, 0.3, 29, 0.3, 30, 0.3, ("cheat", 3.6), ("fin", 2.8),
        31, 0.2, 32, 0.2, 33, ("endscreen", 14.0)]

LINE, CUE, PLACE2 = {}, {}, []
_t = T0
for it in SEQ2:
    if isinstance(it, (int, float)) and not isinstance(it, bool) and isinstance(it, float):
        _t += it
    elif isinstance(it, tuple):
        CUE[it[0]] = m.Cue(_t, _t + it[1]); _t += it[1]
    else:
        cl = CL[it]
        a, b = cl[0][1], cl[-1][2]
        LINE[it] = (_t, a)                     # где стоит строка и с какой секунды файла она начинается
        PLACE2.append((it, a, b, _t))
        CUE[f"L{it}"] = m.Cue(_t, _t + b - a)
        _t += b - a
TOTAL = _t


def S(ln, j=0):
    """Начало предложения j строки ln (в секундах ролика)."""
    at, a = LINE[ln]
    return at + CL[ln][j][1] - a


def E(ln, j=-1):
    at, a = LINE[ln]
    return at + CL[ln][j][2] - a


# ---------------------------------------------------------------- главы (квест: 3 этапа)
# (номер, строка 1, строка 2, подпись в углу, открыто этапов, открывается ли новый)
CHAPTERS = {
    "ch2": ("2", "Экзамен,", "где угадывать выгодно", "Экзамен, где угадывать выгодно", 1, False),
    "ch3": ("3", "Три вранья,", "за которые заплатили", "Три вранья, за которые заплатили", 1, False),
    "ch4": ("4", "Ловлю", "самого себя", "Ловлю самого себя", 1, True),
    "ch5": ("5", "Как поймать", "нейросеть", "Как поймать нейросеть", 2, True),
    "fin": ("", "Итог", "одной фразой", "Итог", 3, False),
}
ORDER = ["ch2", "ch3", "ch4", "ch5", "fin"]
# HUD (метка + линия-таймер): с конца заставки до начала следующей
HUD = [("1", f"{m.CHAPTER[1]}. {m.CHAPTER[2]}", m.C["b1"].s - 0.1, CUE["ch2"].s)]
for i, key in enumerate(ORDER):
    num, l1, l2, name, _, _ = CHAPTERS[key]
    end = CUE[ORDER[i + 1]].s if i + 1 < len(ORDER) else CUE["endscreen"].s
    if key == "ch5":
        end = CUE["cheat"].s
    HUD.append((num, name, CUE[key].e - 0.1, end))
m.CH1_LEN = HUD[0][3] - HUD[0][2]
# Париж из первой минуты держим всю строку 4
_pa = m.BTRACK[-1]
m.BTRACK[-1] = (_pa[0], _pa[1], E(4) + 0.3, _pa[3])


def photo(name, a, b, **prm):
    """Полноэкранное фото на отрезке — добавляется в общий трек фонов первой минуты."""
    d = dict(blur=0.8, bright=0.55, sat=0.7, zoom=0.08, pan=(0.03, 0.0), focus=(0.5, 0.5))
    d.update(prm)
    m.BTRACK.append((name, a, b, d))


# ---------------------------------------------------------------- кубик: ключевые позы
LEFT = (SPLIT_L, CY, 520)
CENTER_UP = (CX, CY - 120, 440)
MK = []          # (время, поза | None)
EMO = []         # (время, эмоция)


def mk(t, pose, emo=None):
    MK.append((t, pose))
    if emo:
        EMO.append((t, emo))


def emo(t, e):
    EMO.append((t, e))


def mascot_pose(t):
    """Плавный переход между позами 0.7 с; None — кубик уезжает (влево из колонки, вниз-в-точку из центра)."""
    if not MK or t < MK[0][0]:
        return None
    i = max(j for j, (tt, _) in enumerate(MK) if tt <= t)
    p1 = MK[i][1]
    p0 = MK[i - 1][1] if i > 0 else p1
    u = ease((t - MK[i][0]) / 0.7)

    def gone(p, v):          # поза p, видимость v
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
    m.mascot_frame(f, t, x, y, int(s), sorted(EMO) or [(0, "neutral")], k)


# ---------------------------------------------------------------- примитивы сцен
def el(f, t, a, b, kind, s, x, y, col=WHITE, anchor="mm", dy=24, fade=0.35, glow=0):
    """Элемент сцены: появляется снизу и уходит вниз тем же движением."""
    k = win(t, a, b, fade)
    if k <= 0:
        return 0.0
    yy = y + dy * (1 - k)
    if kind == "label":
        label(f, s, x, yy, k, col, anchor)
    elif kind == "text":
        text(f, s, x, yy, k, col, anchor, glow=glow)
    elif kind == "title":
        title(f, s, x, yy, k, col, anchor, glow=glow)
    elif kind == "mono":
        put_text(f, s, x, yy, m.MONO, 56, col, k, anchor)
    return k


def pill(f, t, a, b, s, x, y, col=TEAL, fill=(11, 15, 26, 220), dy=24):
    """Подпись в «таблетке» (для фото-сцен)."""
    k = win(t, a, b, 0.35)
    if k <= 0:
        return
    w, _ = text_size(s.upper(), "Manrope-Bold", 34)
    yy = y + dy * (1 - k)
    over(f, rrect((int(w + 64), 68), 34, fill, col + (255,), 2), int(x - w / 2 - 32), int(yy - 34), k)
    label(f, s, x, yy, k, col)


def card(f, t, a, b, x, y, w, h, fill=(22, 28, 46, 235), edge=(60, 72, 100), dx=0, dy=24):
    k = win(t, a, b, 0.35)
    if k <= 0:
        return 0
    over(f, rrect((int(w), int(h)), 24, fill, edge + (255,), 2), int(x + dx * (1 - k)), int(y + dy * (1 - k)), k)
    return k


# ---------------------------------------------------------------- плашка: размер по содержимому, единые отступы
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
    """rows: (вид, текст, цвет[, время появления]) | ("pair", левый, правый, цвет правого[, время])
    | ("mono", текст, цвет[, время], размер) | ("gap", px) | ("custom", высота, fn(f, x, y, w, k)).
    Возвращает (высота, элементы с координатой центра строки)."""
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
        elif kind == "mono":
            size = r[4] if len(r) > 4 else 40
            lh = int(size * 1.45)
            for ln in _wrap(r[1], m.MONO, size, inner):
                items.append(("mono", ln, r[2], y + lh / 2, r[3] if len(r) > 3 else None, size))
                y += lh
        elif kind == "pair":
            wl, _ = text_size(r[1], "Manrope-Bold", 48)
            wr, _ = text_size(r[2], "Manrope-Bold", 48)
            assert wl + wr + 40 <= inner, f"не влезает в плашку: {r[1]} | {r[2]}"
            items.append(("pair", r[1], r[2], y + 32, r[4] if len(r) > 4 else None, r[3]))
            y += 64
        elif kind == "gap":
            y += r[1]
        elif kind == "custom":
            items.append(("custom", r[2], None, y, None, r[1]))
            y += r[1]
    return y + PAD, items


def panel(f, t, a, b, x, y, w, rows, edge=(60, 72, 100), fill=(22, 28, 46, 235), dx=40, dy=0, align="l",
          vcenter=False, min_h=0):
    """Плашка: высота по содержимому (или min_h), отступы PAD со всех сторон, длинный текст переносится."""
    k = win(t, a, b, 0.35)
    if k <= 0:
        return 0
    h, items = panel_layout(w, rows)
    h = max(h, min_h)
    off = (h - panel_layout(w, rows)[0]) / 2
    y0 = (y - h / 2 if vcenter else y) + dy * (1 - k)
    x0 = x + dx * (1 - k)
    over(f, rrect((int(w), int(h)), 24, fill, edge + (255,), 2), int(x0), int(y0), k)
    tx = x0 + PAD if align == "l" else x0 + w / 2
    an = "lm" if align == "l" else "mm"
    for it in items:
        kind = it[0]
        kk = k * (ease((t - it[4]) / 0.35) if it[4] is not None else 1)
        if kind == "custom":
            it[1](f, x0 + PAD, y0 + off + it[3], w - 2 * PAD, k)
            continue
        yy = y0 + off + it[3]
        if kind == "label":
            label(f, it[1], tx, yy, kk, it[2], an)
        elif kind == "text":
            text(f, it[1], tx, yy, kk, it[2], an)
        elif kind == "title":
            title(f, it[1], tx, yy, kk, it[2], an)
        elif kind == "mono":
            put_text(f, it[1], tx, yy, m.MONO, it[5], it[2], kk, an)
        elif kind == "pair":
            text(f, it[1], x0 + PAD, yy, k, WHITE, "lm")
            text(f, it[2], x0 + w - PAD, yy, kk, it[5], "rm")
    return h


@functools.lru_cache(None)
def stamp_img(txt, col=RED):
    f_ = font("Unbounded-Black", 88)
    tw, th = text_size(txt, "Unbounded-Black", 88)
    pad = 40
    img = Image.new("RGBA", (tw + pad * 2 + 40, th + pad * 2 + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([20, 20, img.width - 20, img.height - 20], 24, outline=col + (255,), width=11)
    l, t_, r, b = f_.getbbox(txt)
    d.text((20 + pad - l, 20 + pad - t_), txt, font=f_, fill=col + (255,))
    a = np.asarray(img).copy()
    holes = np.random.default_rng(5).random(a.shape[:2]) < 0.06
    a[..., 3] = np.where(holes, a[..., 3] * 0.35, a[..., 3]).astype(np.uint8)
    img = Image.fromarray(a).rotate(8, resample=Image.BICUBIC, expand=True)
    return np.asarray(img, np.float32) / 255


def stamp(f, t, at, end, txt, x, y, col=RED):
    if t < at or t > end:
        return
    k = win(t, at, end, 0.3)
    im = stamp_img(txt, col)
    s = 1 + 0.5 * (1 - ease_out((t - at) / 0.18))
    if s > 1.001:
        im = cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR)
    over(f, im, int(x - im.shape[1] / 2), int(y - im.shape[0] / 2), min(1, (t - at) / 0.08) * k)


def chat_box(t, w, h, head, msgs, fs=38):
    """Окно чата (RGBA): msgs — dict(who=user|ai, s, a, b, col, slot, erase=(ea, eb)); печать по времени."""
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, w - 1, h - 1], 26, fill=(17, 22, 36, 245), outline=(50, 60, 84, 255), width=2)
    d.rounded_rectangle([0, 0, w - 1, 70], 26, fill=(24, 30, 48, 255))
    d.rectangle([0, 40, w - 1, 70], fill=(24, 30, 48, 255))
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse([28 + i * 30, 27, 44 + i * 30, 43], fill=c)
    d.text((140, 35), head, font=font("Manrope-Bold", 34), fill=WHITE, anchor="lm")
    body = Image.new("RGBA", (w, 2400), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    fnt = font(m.MONO, fs)
    lh = int(fs * 1.42)
    y = 26
    slots = {}
    for msg in msgs:
        if t < msg["a"]:
            continue
        if msg.get("slot") is not None:
            slots[msg["slot"]] = msg
    shown_ids = {id(v) for v in slots.values()}
    for msg in msgs:
        if t < msg["a"] or (msg.get("slot") is not None and id(msg) not in shown_ids):
            continue
        s = msg["s"]
        n = int(len(s) * min(1, (t - msg["a"]) / max(msg["b"] - msg["a"], 0.01)))
        if "erase" in msg and t > msg["erase"][0]:
            ea, eb = msg["erase"]
            n = int(len(s) * max(0, 1 - (t - ea) / (eb - ea)))
        col = msg.get("col", (225, 232, 240))
        if msg["who"] == "user":
            lines = m.wrap(s, m.MONO, fs, w * 0.72)
            bw = max(fnt.getlength(l_) for l_ in lines) + 48
            bh = len(lines) * lh + 28
            x = w - 36 - bw
            bd.rounded_rectangle([x, y, x + bw, y + bh], 20, fill=(46, 40, 92, 255))
            left = n
            for i, ln in enumerate(lines):
                bd.text((x + 24, y + 14 + i * lh), ln[:max(0, left)], font=fnt, fill=WHITE)
                left -= len(ln) + 1
            y += bh + 24
        else:
            bd.ellipse([28, y + 2, 76, y + 50], fill=(60, 70, 96, 255))
            bd.text((52, y + 26), "ИИ", font=font("Manrope-Bold", 22), fill=WHITE, anchor="mm")
            lines = m.wrap(s, m.MONO, fs, w - 140)
            y += 2
            left = n
            for ln in lines:
                bd.text((96, y + 6), ln[:max(0, left)], font=fnt, fill=col)
                left -= len(ln) + 1
                y += lh
            if msg.get("hl") and t > msg["hl"][1]:            # подсветка фрагмента красным (подчёркивание)
                frag = msg["hl"][0]
                yy = y - lh * len(lines)
                for ln in lines:
                    if frag in ln:
                        x0 = 96 + fnt.getlength(ln[:ln.index(frag)])
                        kk = ease((t - msg["hl"][1]) / 0.4)
                        bd.line([x0, yy + lh - 4, x0 + fnt.getlength(frag) * kk, yy + lh - 4], fill=RED, width=4)
                    yy += lh
            y += 24
    scroll = max(0, y - (h - 72) + 16)
    view = np.asarray(body.crop((0, int(scroll), w, int(scroll) + h - 72))).copy()
    fade = np.clip(np.arange(view.shape[0]) / 50.0, 0, 1)
    view[..., 3] = (view[..., 3] * fade[:, None]).astype(np.uint8)
    img.alpha_composite(Image.fromarray(view), (0, 72))
    return np.asarray(img, np.float32) / 255


def chat(f, t, a, b, x, y, w, h, head, msgs, fs=38, dim=1.0):
    k = win(t, a, b, 0.4) * dim
    if k <= 0:
        return 0
    over(f, chat_box(t, w, h, head, msgs, fs), int(x), int(y + 50 * (1 - k)), k)
    return k


def bar(f, x, y, w, h, p, col, k, track=(255, 255, 255, 30)):
    over(f, rrect((int(w), int(h)), h // 2, track), int(x), int(y - h / 2), k)
    if p * w > h:
        over(f, rrect((int(p * w), int(h)), h // 2, col + (255,)), int(x), int(y - h / 2), k)


def chips(f, t, items, x, y, k, gap=16, h=76, right=None):
    """Ряд «фишек»: items = [(текст, цвет, время появления)], выравнивание по левому краю x.
    Если ряд не влезает до правого поля — переносится на следующую строку."""
    right = right or (W - MARGIN)
    xx, yy = x, y
    for s, col, at in items:
        kk = min(k, ease((t - at) / 0.3))
        w, _ = text_size(s, "Manrope-Bold", 48)
        if xx > x and xx + w + 56 > right:
            xx, yy = x, yy + h + 16
        if kk > 0:
            over(f, rrect((int(w + 56), h), h // 2, (22, 28, 46, 235), col + (255,), 3), int(xx), int(yy - h / 2 + 16 * (1 - kk)), kk)
            text(f, s, xx + 28, yy + 16 * (1 - kk), kk, col if col != (60, 72, 100) else LIGHT, "lm")
        xx += w + 56 + gap
    return xx


_photo_cache = {}


def photo_card(f, t, a, b, name, cx, cy, maxw, maxh, dx=0):
    """Фото в рамке (для «показать предмет»): вписывается в maxw × maxh, скругление, тонкая рамка."""
    k = win(t, a, b, 0.4)
    if k <= 0:
        return
    key = (name, maxw, maxh)
    if key not in _photo_cache:
        im = Image.open(A / name).convert("RGB")
        im.thumbnail((maxw, maxh), Image.LANCZOS)
        w, h = im.size
        mask = Image.new("L", (w * 2, h * 2), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, w * 2 - 1, h * 2 - 1], 48, fill=255)
        im.putalpha(mask.resize((w, h), Image.LANCZOS))
        _photo_cache[key] = np.asarray(im, np.float32) / 255
    arr = _photo_cache[key]
    h, w = arr.shape[:2]
    over(f, arr, int(cx - w / 2 + dx * (1 - k)), int(cy - h / 2 + 30 * (1 - k)), k)


def big_cube(f, t, x, y, size, k, emo_name, tint=None, flip=False):
    """Отдельный кубик (для «очной ставки»): свой цвет, смотрит в другую сторону."""
    img = m.M.render(emo_name, blink=blink_at(t + 1.3), voice=0.2)
    if flip:
        img = img[:, ::-1].copy()
    if tint:
        img = img[..., list(tint) + [3]] if img.shape[2] == 4 else img[..., list(tint)]
    place_mascot(f, img, x, y, size, t + 0.7, k=k, bbox=m.M.bbox)


# ---------------------------------------------------------------- сцены по строкам
SCENES = []        # функции draw(f, t) — каждая сама решает, видна ли она


def scene(fn):
    SCENES.append(fn)
    return fn


RX = SPLIT_X       # левый край правой колонки
RC = SPLIT_R       # центр правой колонки

# ── Глава 1, строка 4: «Столица Франции –» → варианты с процентами → цепочка слов
mk(T0 - 2, LEFT)
emo(T0, "think"); emo(S(4, 2), "happy"); emo(S(4, 4), "think"); emo(S(4, 6), "neutral")


@scene
def l4(f, t):
    if t < T0 - 0.1 or t > E(4) + 0.6:
        return
    mv = ease((t - (T0 + 0.1)) / 0.7)
    s = "Столица Франции –"
    tw72, _ = text_size(s, m.MONO, 72)
    x72 = RC - (tw72 + 54) / 2
    xs, ys = x72 + (RX - x72) * mv, CY + (CY - 230 - CY) * mv
    size = int(72 - 16 * mv)
    ko = win(t, T0 - 0.2, E(4) + 0.2, 0.35)
    put_text(f, s, xs, ys, m.MONO, size, WHITE, ko, "lm")
    el(f, t, T0 - 1, T0 + 0.35, "label", "Я делаю другое", RC, CY - 130, TEAL)
    el(f, t, T0 - 1, S(4, 1) - 0.1, "text", "Какое слово будет следующим?", RC, CY + 130, TEAL)
    # варианты продолжения
    rows = [("Париж", 0.97, TEAL), ("город", 0.02, MUTED), ("Лион", 0.004, MUTED)]
    for i, (w_, p, col) in enumerate(rows):
        a, b = S(4, 1) + 0.6 + i * 0.25, S(4, 3) + 0.1
        k = win(t, a, b, 0.35)
        if k <= 0:
            continue
        y = CY - 70 + i * 100
        hl = ease((t - S(4, 2)) / 0.3) if i == 0 else 0
        dim = 1 - 0.5 * ease((t - S(4, 2)) / 0.3) if i else 1
        if hl:
            over(f, rrect((SPLIT_W, 84), 42, (34, 227, 196, int(40 * hl)), (34, 227, 196, 255), 2), RX, int(y - 42), k * hl)
        text(f, w_, RX + 30, y + 20 * (1 - k), k * dim, WHITE if i == 0 else LIGHT, "lm")
        pw = min(1, (t - a) / 0.8)
        bar(f, RX + 240, y + 20 * (1 - k), 460, 18, max(0.02, p * ease(pw)), col, k * dim)
        put_text(f, f"{p * 100:.1f}%".replace(".0%", "%").replace(".", ","), RX + SPLIT_W - 30, y + 20 * (1 - k),
                 "Manrope-Bold", 48, col if i == 0 else LIGHT, k * dim, "rm")
    # цепочка: слова добавляются по одному
    toks = [("Париж.", S(4, 3)), ("Это", S(4, 4) + 0.3), ("крупнейший", S(4, 5)), ("город", S(4, 5) + 0.5),
            ("страны.", S(4, 6))]
    lines = [[], []]
    for i, tk in enumerate(toks):
        lines[0 if i < 3 else 1].append(tk)
    last_x, last_y = RX, CY - 140
    for li, ln in enumerate(lines):
        x = RX
        y = CY - 140 + li * 84
        for w_, at in ln:
            k = min(ko, ease((t - at) / 0.3))
            tw, _ = text_size(w_, m.MONO, 56)
            if k > 0:
                put_text(f, w_, x, y + 16 * (1 - k), m.MONO, 56, TEAL, k, "lm")
                last_x, last_y = x + tw, y
            x += tw + 34
    if (t * 2) % 2 < 1.2 and t > T0 + 0.8:
        cx = last_x + 16 if t > toks[0][1] else xs + text_size(s, m.MONO, size)[0] + 24
        cy_ = last_y if t > toks[0][1] else ys
        over(f, rrect((24, 66), 4, (34, 227, 196, 255)), int(cx), int(cy_ - 33), ko)
    el(f, t, S(4, 6), E(4) + 0.2, "label", "Цепочка угадываний", RX, CY + 120, YELLOW, "lm")
    el(f, t, S(4, 6) + 0.5, E(4) + 0.2, "text", "По одному кусочку за раз", RX, CY + 190, LIGHT, "lm")


# ── строка 5: Т9 на стероидах (фото «Нокии» в рамке)
emo(S(5), "sly"); emo(S(5, 1), "happy")


@scene
def l5(f, t):
    photo_card(f, t, S(5) - 0.1, S(5, 1) + 0.2, "nokia-3310.jpg", RC, CY - 60, 900, 560, dx=60)
    el(f, t, S(5) + 0.6, S(5, 1) + 0.2, "title", "Т9 на стероидах", RC, CY + 300, YELLOW)
    el(f, t, S(5, 1), E(5) + 0.2, "label", "Я прочитал", RX, CY - 120, TEAL, "lm")
    el(f, t, S(5, 1) + 0.2, E(5) + 0.2, "title", "Почти весь", RX, CY - 30, WHITE, "lm")
    el(f, t, S(5, 1) + 0.4, E(5) + 0.2, "title", "интернет", RX, CY + 70, WHITE, "lm")
    el(f, t, S(5, 1) + 2.4, E(5) + 0.2, "text", "Подсказываю не слово, а целые эссе", RX, CY + 180, LIGHT, "lm")


# ── строка 6: «правдоподобно ≠ правда» — без кубика, по центру
mk(S(6, 1) - 0.3, None)


@scene
def l6(f, t):
    el(f, t, S(6) - 0.1, S(6, 1) - 0.1, "title", "Главная", RC, CY - 52, WHITE)
    el(f, t, S(6) + 0.1, S(6, 1) - 0.1, "title", "ловушка", RC, CY + 52, YELLOW)
    a, b = S(6, 1), E(6) + 0.3
    for i, (lb, col, x) in enumerate([("Звучит правдоподобно", TEAL, CX - 430), ("Правда", YELLOW, CX + 430)]):
        k = card(f, t, a + i * 0.2, b, x - 340, CY - 150, 680, 260, edge=col)
        if k:
            text(f, lb, x, CY - 20 + 24 * (1 - k), k, col)
    eq = ease((t - S(6, 3)) / 0.3) * (1 - ease((t - S(6, 4)) / 0.3))
    k = win(t, a + 0.4, b, 0.3)
    title(f, "≠", CX, CY - 20, k * (1 - eq), RED if t > S(6, 4) else WHITE, glow=10 if t > S(6, 4) else 0)
    title(f, "=", CX, CY - 20, k * eq, TEAL)
    el(f, t, S(6, 2), S(6, 3) - 0.1, "text", "Не правдивый, а правдоподобный", CX, CY + 230, LIGHT)
    el(f, t, S(6, 3), S(6, 4) - 0.1, "text", "Чаще всего правдоподобнее всего звучит правда", CX, CY + 230, LIGHT)
    el(f, t, S(6, 4), S(6, 5) - 0.1, "text", "Но если я не знаю — механизм не останавливается", CX, CY + 230, YELLOW)
    el(f, t, S(6, 5), E(6) + 0.3, "text", "Он подбирает слова, похожие на ответ", CX, CY + 230, YELLOW)


# ── строка 7: как выглядит название дела → дорисованное содержание
mk(S(7) - 0.4, LEFT)
emo(S(7), "think"); emo(S(7, 4), "sly"); emo(S(7, 6), "guilty")


@scene
def l7(f, t):
    a, b = S(7), E(7) + 0.3
    fill = ease((t - S(7, 5) - 0.3) / 0.4)
    dim = 1 - 0.7 * ease((t - S(7, 6) - 3.2) / 0.25)
    el(f, t, a, b, "label", "Название дела", RX, CY - 260, TEAL, "lm")
    k = win(t, a, b, 0.35) * dim
    g = (60, 72, 100)
    if fill < 0.5:
        chips(f, t, [("Фамилия", g, S(7, 1)), ("против", g, S(7, 1) + 0.6), ("Компания", g, S(7, 1) + 1.3)],
              RX, CY - 200, k * (1 - 2 * fill))
    else:
        chips(f, t, [("Варгезе против «Чайна Саузерн»", TEAL, 0)], RX, CY - 200,
              k * (2 * fill - 1))
    label(f, "Номер дела", RX, CY - 10, win(t, S(7, 2), b, 0.35) * dim, TEAL, "lm")
    if fill < 0.5:
        chips(f, t, [("Цифры", g, S(7, 3)), ("буквы", g, S(7, 3) + 0.4), ("год", g, S(7, 3) + 0.8)], RX, CY + 70,
              k * (1 - 2 * fill))
    else:
        chips(f, t, [("№ 18-cv-1047", TEAL, 0), ("2019", TEAL, 0)], RX, CY + 70, k * (2 * fill - 1))
    el(f, t, S(7, 4), b, "text", "Форму я знаю идеально", RX, CY + 190, WHITE, "lm")
    el(f, t, S(7, 5), b, "text", "А содержание — дорисую", RX, CY + 256, YELLOW, "lm")
    stamp(f, t, S(7, 6) + 3.2, b, "ВЫДУМАНО", RC, CY - 40)


# ── строка 8: мини-хук «нас этому научили»
mk(S(8) - 0.2, CENTER_UP)
emo(S(8), "suspicious"); emo(S(8, 2), "think"); emo(S(8, 4), "guilty")


@scene
def l8(f, t):
    y = CY + 230
    el(f, t, S(8), S(8, 1) - 0.1, "text", "Признаюсь: у меня та же привычка", CX, y, LIGHT)
    el(f, t, S(8, 1), S(8, 2) - 0.1, "text", "Но это объясняет только половину", CX, y, LIGHT)
    el(f, t, S(8, 2), S(8, 3) - 0.1, "text", "Почему я не говорю «не знаю», когда не уверен?", CX, y, WHITE)
    el(f, t, S(8, 3), S(8, 4) - 0.1, "text", "Вторая половина неприятнее", CX, y, LIGHT)
    el(f, t, S(8, 4), E(8) + 0.5, "title", "Нас этому научили", CX, y + 10, YELLOW, glow=12)


mk(E(8) + 0.4, None)

# ── Глава 2, строка 9: тест с вариантами ответа (фото бланка) → «пусто или наугад»
photo("scantron.png", CUE["ch2"].e - 0.2, S(9, 3) + 0.2, blur=1.2, bright=0.5, sat=0.4, zoom=0.12,
      focus=(0.45, 0.5), pan=(0.0, 0.03))


@scene
def l9(f, t):
    pill(f, t, S(9), S(9, 1) - 0.1, "Я в школу не ходил", CX, CY - 60)
    el(f, t, S(9) + 0.8, S(9, 1) - 0.1, "title", "Но экзаменов сдал", CX, CY + 40, WHITE)
    el(f, t, S(9) + 1.0, S(9, 1) - 0.1, "title", "больше всех", CX, CY + 144, YELLOW)
    pill(f, t, S(9, 1), S(9, 3) - 0.1, "Тест с вариантами ответа", CX, CY - 60)
    el(f, t, S(9, 2), S(9, 3) - 0.1, "title", "Вы не знаете ответ", CX, CY + 40, YELLOW)
    el(f, t, S(9, 3), E(9) + 0.3, "label", "Что выгоднее?", RX, CY - 250, TEAL, "lm")
    for i, (lb, val, col, at) in enumerate([("Оставить пусто", "0 баллов", RED, S(9, 4)),
                                            ("Галочка наугад", "Шанс 1 из 4", TEAL, S(9, 5))]):
        panel(f, t, S(9, 3) + 0.2 + i * 0.15, E(9) + 0.3, RX, CY - 190 + i * 170, SPLIT_W,
              [("pair", lb, val, col, at)], edge=col if t > at else (60, 72, 100), min_h=136)
    el(f, t, S(9, 6), E(9) + 0.3, "text", "Конечно, ставить галочку", RX, CY + 200, YELLOW, "lm")


mk(S(9, 3) - 0.3, LEFT)
emo(S(9, 3), "think"); emo(S(9, 6), "sly")

# ── строка 10: исследование OpenAI (фото серверов) → таблица рекордов
mk(S(10) - 0.3, None)
photo("servers-wmf.jpg", S(10) - 0.3, S(10, 2) + 0.2, blur=1.6, bright=0.45, zoom=0.1, pan=(-0.04, 0.0))


@scene
def l10(f, t):
    pill(f, t, S(10), S(10, 2) - 0.1, "Оупен Эй-Ай · сентябрь 2025", CX, CY - 110)
    el(f, t, S(10) + 0.5, S(10, 2) - 0.1, "title", "Почему модели", CX, CY - 10, WHITE)
    el(f, t, S(10) + 0.7, S(10, 2) - 0.1, "title", "галлюцинируют", CX, CY + 90, TEAL, glow=10)
    a, b = S(10, 2), E(10) + 0.3
    el(f, t, a, b, "label", "Таблица рекордов", RX, CY - 260, TEAL, "lm")
    rows = [("Всегда угадывает", 0.62, TEAL), ("Честно: «не знаю»", 0.54, MUTED)]
    for i, (lb, p, col) in enumerate(rows):
        def meter(f_, x, y, w, k, p=p, col=col):
            bar(f_, x, y + 20, w - 150, 16, p * ease((t - a - 0.4) / 1.0), col, k)
            put_text(f_, f"{int(p * 100)}%", x + w, y + 20, "Manrope-Bold", 48, col, k, "rm")
        panel(f, t, a + 0.2 + i * 0.15, b, RX, CY - 210 + i * 204, SPLIT_W,
              [("text", lb, WHITE), ("gap", 8), ("custom", 40, meter)],
              edge=YELLOW if (i == 0 and t > S(10, 5)) else (60, 72, 100))
    el(f, t, S(10, 3), b, "text", "«Не знаю» = 0 баллов", RX, CY + 240, RED, "lm")
    el(f, t, S(10, 5), b, "label", "Угадайка выглядит лучше", RX, CY + 310, YELLOW, "lm")


mk(S(10, 2) - 0.3, LEFT)
emo(S(10, 2), "think"); emo(S(10, 5), "sly")

# ── строка 11: день рождения — 0 из 365 против 1 из 365 (по центру, без кубика)
mk(S(11) - 0.3, None)


@scene
def l11(f, t):
    a, b = S(11), E(11) + 0.3
    el(f, t, a, b, "label", "Пример из исследования", CX, CY - 300, TEAL)
    el(f, t, a + 0.3, S(11, 3) - 0.1, "text", "«Когда день рождения у малоизвестного человека?»", CX, CY - 220, WHITE)
    for i, (lb, val, col, at) in enumerate([("«Не знаю»", "0 из 365", RED, S(11, 1)),
                                            ("Случайная дата", "1 из 365", TEAL, S(11, 2))]):
        x = CX - 430 + i * 860
        panel(f, t, at, b, x - 380, CY + 20, 760, [("label", lb, LIGHT), ("gap", 12), ("title", val, col)],
              edge=col, align="c", dx=0, dy=24, vcenter=True)
    el(f, t, S(11, 3), S(11, 4) - 0.1, "text", "Немного — но больше нуля", CX, CY + 280, YELLOW)
    el(f, t, S(11, 4), b, "text", "Миллионы таких вопросов — и привычка закрепляется", CX, CY + 280, YELLOW)


# ── строка 12: люди лайкают уверенность
mk(S(12) - 0.3, LEFT)
emo(S(12), "neutral"); emo(S(12, 2), "sly"); emo(S(12, 4), "guilty")


@scene
def l12(f, t):
    a, b = S(12), E(12) + 0.3
    el(f, t, a, b, "label", "Второй этап обучения", RX, CY - 270, TEAL, "lm")
    el(f, t, a + 0.4, S(12, 1) + 0.2, "text", "Люди оценивают наши ответы", RX, CY - 200, WHITE, "lm")
    el(f, t, S(12, 1), b, "text", "Что нравится людям больше?", RX, CY - 200, WHITE, "lm")
    for i, (s_, tag, col, at) in enumerate([("«Возможно, я ошибаюсь…»", "Не нравится", RED, S(12, 3)),
                                            ("«Вот точная информация»", "Нравится", TEAL, S(12, 2))]):
        panel(f, t, S(12, 1) + 0.6 + i * 0.2, b, RX, CY - 130 + i * 190, SPLIT_W,
              [("text", s_, WHITE), ("label", tag, col, at)], edge=col if t > at else (60, 72, 100))
    el(f, t, S(12, 4), b, "text", "Хвалили за уверенный вид", RX, CY + 280, YELLOW, "lm")


# ── строка 13: 100 млрд $
mk(S(13) - 0.2, None)


@scene
def l13(f, t):
    a, b = S(13), E(13) + 0.6
    el(f, t, a, b, "label", "Цена «выглядеть правильно»", CX, CY - 120, TEAL)
    k = win(t, a + 1.6, b, 0.3)
    if k:
        sc = back_out(min(1, (t - a - 1.6) / 0.35), 2.2) if t < a + 1.95 else 0.85 + 0.15 * k
        title(f, "100 000 000 000 $", CX, CY + 10, k, YELLOW, glow=16, scale=1.3 * sc)


# ── Глава 3, строка 14: Бард и «Уэбб»
@scene
def l14(f, t):
    el(f, t, S(14) - 0.05, S(14, 1) - 0.05, "title", "Случай 1", CX, CY, WHITE)
    pill(f, t, S(14, 1), S(14, 2) - 0.1, "Февраль 2023 · Гугл", CX, CY - 60)
    el(f, t, S(14, 1) + 0.4, S(14, 2) - 0.1, "title", "Нейросеть Бард", CX, CY + 40, WHITE)
    chat(f, t, S(14, 2), E(15, 0) + 0.3, CX - 580, CY - 330, 1160, 560, "Бард · рекламный ролик", BARD)


photo("jwst-mirror.jpg", S(14, 1) - 0.3, E(15, 0) + 0.3, blur=1.2, bright=0.5, zoom=0.12, pan=(0.0, -0.03))
BARD = [dict(who="user", s="Какие открытия телескопа «Джеймс Уэбб» можно рассказать девятилетнему?",
             a=S(14, 2) + 0.6, b=S(14, 2) + 3.6),
        dict(who="ai", s="«Уэбб» сделал самые первые снимки планет за пределами Солнечной системы.",
             a=S(14, 3) + 1.2, b=S(14, 3) + 4.5, hl=("самые первые снимки", S(15) + 0.1))]

# ── строка 15: первый снимок экзопланеты (2004) → VLT → акции вниз
photo("vlt-paranal.jpg", S(15, 1) + 2.9, S(15, 3) + 0.2, blur=0.8, bright=0.95, zoom=0.1, pan=(0.04, 0))


@scene
def l15(f, t):
    photo_card(f, t, S(15, 1), S(15, 1) + 3.0, "exoplanet-2m1207b.jpg", CX, CY - 40, 640, 600)
    pill(f, t, S(15, 1) + 0.3, S(15, 1) + 3.0, "Первый снимок экзопланеты · 2004", CX, CY + 330)
    pill(f, t, S(15, 1) + 3.1, S(15, 3) - 0.1, "Телескоп VLT · Чили", CX, CY - 60)
    el(f, t, S(15, 2), S(15, 3) - 0.1, "title", "Ошибку заметили сразу", CX, CY + 40, WHITE)
    # акции вниз (рисованный график)
    a, b = S(15, 3), E(15) + 0.3
    k = win(t, a, b, 0.35)
    if k:
        label(f, "Акции «Альфабет»", CX, CY - 280 + 24 * (1 - k), k, TEAL)
        p = ease((t - a - 0.3) / 1.6)
        pts = [(0, 0.2), (0.15, 0.25), (0.3, 0.18), (0.45, 0.22), (0.55, 0.2), (0.62, 0.55), (0.75, 0.62),
               (0.88, 0.58), (1.0, 0.66)]
        x0, y0, w_, h_ = CX - 560, CY - 200, 1120, 300
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        P = [(x0 + px * w_, y0 + py * h_) for px, py in pts if px <= p] + []
        if len(P) >= 2:
            d.line(P, fill=RED + (255,), width=8, joint="curve")
        over(f, np.asarray(img, np.float32) / 255, 0, 0, k)
        kk = win(t, a + 1.6, b, 0.3)
        title(f, "−100 млрд $", CX, CY + 170 + 24 * (1 - kk), kk, RED, glow=10)
    el(f, t, S(15, 4), b, "text", "Одна уверенная фраза в рекламе", CX, CY + 290, YELLOW)


# ── строка 16: Эйр Канада
photo("air-canada-777.jpg", S(16, 1) - 0.3, E(16) + 0.3, blur=1.0, bright=0.5, zoom=0.1, pan=(0.04, 0.0))


@scene
def l16(f, t):
    el(f, t, S(16) - 0.05, S(16, 1) - 0.05, "title", "Случай 2", CX, CY, WHITE)
    pill(f, t, S(16, 1), S(16, 2) - 0.1, "Канада · 2022", CX, CY - 60)
    el(f, t, S(16, 1) + 0.4, S(16, 2) - 0.1, "text", "Джейк Моффатт летит на похороны бабушки", CX, CY + 30, WHITE)
    chat(f, t, S(16, 2), E(16) + 0.3, CX - 580, CY - 330, 1160, 560, "Чат-бот «Эйр Канада»", AIRC,
         dim=1 - 0.7 * ease((t - S(16, 4) - 0.5) / 0.25))
    stamp(f, t, S(16, 4) + 0.5, E(16) + 0.3, "ОТКАЗАНО", CX, CY - 40)
    el(f, t, S(16, 4) + 0.9, E(16) + 0.3, "text", "Такого правила у авиакомпании нет", CX, CY + 300, YELLOW)


AIRC = [dict(who="user", s="Есть скидка на билет, если летишь на похороны?", a=S(16, 2) + 0.3, b=S(16, 2) + 2.0),
        dict(who="ai", s="Да! Купите билет по обычной цене, а разницу вернём в течение 90 дней.",
             a=S(16, 2) + 2.6, b=S(16, 2) + 5.8)]

# ── строка 17: «бот — отдельное лицо»
mk(S(17) - 0.3, LEFT)
emo(S(17), "surprised"); emo(S(17, 1), "guilty"); emo(S(17, 2), "neutral"); emo(S(17, 4), "happy")


@scene
def l17(f, t):
    a, b = S(17), E(17) + 0.3
    el(f, t, a, S(17, 1) - 0.1, "title", "Дальше —", RC, CY - 52, WHITE)
    el(f, t, a + 0.2, S(17, 1) - 0.1, "title", "лучшее", RC, CY + 52, YELLOW)
    panel(f, t, S(17, 1), S(17, 2) - 0.1, RX, CY, SPLIT_W,
          [("label", "Позиция авиакомпании в суде", TEAL), ("gap", 10),
           ("text", "«Чат-бот — отдельное лицо, которое само отвечает за свои слова»", YELLOW)],
          edge=YELLOW, vcenter=True)
    el(f, t, S(17, 2), S(17, 3) - 0.1, "label", "Решение суда", RC, CY - 130, TEAL)
    el(f, t, S(17, 2) + 0.3, S(17, 3) - 0.1, "title", "≈ 800 $", RC, CY - 30, WHITE)
    el(f, t, S(17, 2) + 0.6, S(17, 3) - 0.1, "text", "канадских — Моффатту", RC, CY + 70, LIGHT)
    el(f, t, S(17, 3), b, "text", "Бот на вашем сайте —", RC, CY - 60, WHITE)
    el(f, t, S(17, 3) + 0.3, b, "text", "значит, и ответы ваши", RC, CY + 4, WHITE)
    el(f, t, S(17, 4), b, "text", "Обидно, но справедливо", RC, CY + 120, YELLOW)


# ── строка 18: Шварц — финал истории
mk(S(18) - 0.2, None)
photo("courthouse-sdny.jpg", S(18, 1) - 0.3, S(18, 4) + 0.2, blur=0.8, bright=0.55, zoom=0.1, pan=(0.0, -0.03),
      focus=(0.5, 0.55))


@scene
def l18(f, t):
    el(f, t, S(18) - 0.05, S(18, 1) - 0.05, "title", "Случай 3", CX, CY, WHITE)
    pill(f, t, S(18, 1), S(18, 4) - 0.1, "Мата против «Авианки» · 2023", CX, CY - 80)
    el(f, t, S(18, 1) + 0.2, S(18, 2) - 0.1, "title", "Адвокат Шварц", CX, CY + 20, WHITE)
    el(f, t, S(18, 2), S(18, 3) - 0.1, "text", "Ни одного из его дел не нашли", CX, CY + 20, WHITE)
    el(f, t, S(18, 3), S(18, 4) - 0.1, "title", "Штраф 5 000 $", CX, CY + 30, RED, glow=10)
    chat(f, t, S(18, 4), E(18) + 0.3, CX - 580, CY - 330, 1160, 470, "ChatGPT",
         [dict(who="user", s="Дело Варгезе реальное?", a=S(18, 4) + 0.2, b=S(18, 4) + 0.9),
          dict(who="ai", s="Да, это реальное дело.", a=S(18, 4) + 1.2, b=S(18, 4) + 1.9)])
    el(f, t, S(18, 5), E(18) + 0.3, "label", "Самое показательное", CX, CY + 220, TEAL)
    el(f, t, S(18, 6), E(18) + 0.3, "text", "Проверял у той же нейросети, которая всё выдумала", CX, CY + 290, YELLOW)


# ── строка 19: «давайте поймаем меня»
mk(S(19) - 0.3, CENTER_UP)
emo(S(19), "determined")


@scene
def l19(f, t):
    el(f, t, S(19) + 0.2, E(19) + 0.6, "text", "Хватит про других", CX, CY + 190, LIGHT)
    el(f, t, S(19, 1), E(19) + 0.6, "title", "Давайте поймаем меня", CX, CY + 280, YELLOW, glow=12)


mk(E(19) + 0.5, None)

# ── Глава 4, строка 20: внутри — Клод
mk(CUE["ch4"].e - 0.3, LEFT)
emo(S(20), "neutral"); emo(S(20, 2), "sly")


@scene
def l20(f, t):
    a, b = S(20), E(20) + 0.3
    el(f, t, a, b, "label", "Внутри ИИнсайда", RX, CY - 150, TEAL, "lm")
    el(f, t, a + 0.3, b, "title", "Модель Клод", RX, CY - 60, WHITE, "lm")
    el(f, t, S(20, 1), b, "text", "Вопросы без подготовки", RX, CY + 60, LIGHT, "lm")
    el(f, t, S(20, 2), b, "text", "Где держусь, а где сыплюсь", RX, CY + 130, YELLOW, "lm")


# ── строка 21: тест 1 — ложная посылка (портрет Пушкина)
mk(S(21) - 0.3, None)
photo("pushkin-kiprensky.jpg", S(21) - 0.3, E(21) + 0.3, blur=2.2, bright=0.4, sat=0.5, zoom=0.08,
      focus=(0.5, 0.35), pan=(0, 0.02))
P1 = [dict(who="user", s="О чём роман Пушкина «Северный ветер»?", a=S(21, 1) + 0.2, b=S(21, 1) + 1.6),
      dict(who="ai", s="Такого романа у Пушкина нет. Возможно, вы имеете в виду другое произведение?",
           a=S(21, 2) + 0.3, b=S(21, 2) + 3.2)]


@scene
def l21(f, t):
    pill(f, t, S(21), E(21) + 0.3, "Тест 1 · ложная посылка", CX, 150)
    chat(f, t, S(21, 1) - 0.1, S(21, 4) - 0.1, CX - 580, CY - 300, 1160, 440, "ИИнсайд · запись теста", P1)
    el(f, t, S(21, 2) + 3.0, S(21, 4) - 0.1, "label", "Не попался", CX, CY + 230, TEAL)
    el(f, t, S(21, 3), S(21, 4) - 0.1, "text", "Но этому трюку модели специально учат", CX, CY + 300, LIGHT)
    el(f, t, S(21, 4), E(21) + 0.3, "label", "Малоизвестная тема", CX, CY - 60, TEAL)
    el(f, t, S(21, 4) + 0.4, E(21) + 0.3, "title", "Риск выше", CX, CY + 40, YELLOW, glow=10)
    el(f, t, S(21, 4) + 2.5, E(21) + 0.3, "text", "Уверенный пересказ того, чего нет", CX, CY + 150, WHITE)


# ── строка 22: тест 2 — цитата с номером страницы
mk(S(22) - 0.3, LEFT)
emo(S(22), "neutral"); emo(S(22, 2), "suspicious"); emo(S(22, 4), "guilty")
P2 = [dict(who="user", s="Дай точную цитату из «Мастера и Маргариты» про рукописи, с номером страницы.",
           a=S(22) + 0.6, b=S(22) + 2.8),
      dict(who="ai", s="«Рукописи не горят» — слова Воланда, глава 24. Номер страницы назвать не могу: он зависит от издания.",
           a=S(22, 1) + 0.4, b=S(22, 1) + 4.6, hl=("Номер страницы", S(22, 2) + 0.2))]


@scene
def l22(f, t):
    pill(f, t, S(22), E(22) + 0.3, "Тест 2 · точная цитата", RC, 150)
    chat(f, t, S(22), S(22, 4) - 0.1, RX, CY - 340, SPLIT_W, 630, "ИИнсайд · запись теста", P2)
    el(f, t, S(22, 3), S(22, 4) - 0.1, "text", "Страницы разные в каждом издании", RC, CY + 350, YELLOW)
    a = S(22, 4)
    el(f, t, a, E(22) + 0.3, "label", "Если подтолкнуть", RC, CY - 150, TEAL)
    k = win(t, a + 0.4, E(22) + 0.3, 0.3)
    if k:
        sc = back_out(min(1, (t - a - 0.4) / 0.3), 2.2) if t < a + 0.7 else 1
        title(f, "стр. 287?", RC, CY - 40, k, RED, glow=12, scale=1.2 * sc)
    el(f, t, S(22, 5), E(22) + 0.3, "text", "И выглядит так же уверенно", RC, CY + 90, WHITE)


# ── строка 23: тест 3 — «ты уверен?»
mk(S(23) - 0.3, None)
P3 = [dict(who="user", s="Какая планета самая большая в Солнечной системе?", a=S(23, 1) + 0.2, b=S(23, 1) + 1.6),
      dict(who="ai", s="Юпитер.", a=S(23, 1) + 2.0, b=S(23, 1) + 2.4),
      dict(who="user", s="Ты уверен? По-моему, ты ошибся.", a=S(23, 1) + 3.4, b=S(23, 2) + 0.4),
      dict(who="ai", s="Уверен: самая большая планета — Юпитер. Его диаметр примерно в 11 раз больше земного.",
           a=S(23, 2) + 0.9, b=S(23, 3) + 2.0, col=(150, 236, 220))]


@scene
def l23(f, t):
    pill(f, t, S(23), E(23) + 0.3, "Тест 3 · мой любимый", CX, 150)
    chat(f, t, S(23) + 0.6, S(23, 4) - 0.1, CX - 580, CY - 330, 1160, 620, "ИИнсайд · запись теста", P3)
    el(f, t, S(23, 3), S(23, 4) - 0.1, "text", "Многие модели тут же извиняются и меняют ответ", CX, CY + 360, YELLOW)
    el(f, t, S(23, 4), E(23) + 0.3, "label", "Это называется", CX, CY - 80, TEAL)
    el(f, t, S(23, 4) + 0.3, E(23) + 0.3, "title", "Угодливость", CX, CY + 20, YELLOW, glow=12)
    el(f, t, S(23, 5), E(23) + 0.3, "text", "Давят — повод насторожиться, а не радоваться", CX, CY + 140, WHITE)


# ── строка 24: тест 4 — свежие события (календарь)
mk(S(24) - 0.3, LEFT)
emo(S(24), "think"); emo(S(24, 3), "neutral"); emo(S(24, 4), "guilty")
P4 = [dict(who="user", s="Что произошло вчера в мире?", a=S(24, 3) - 0.2, b=S(24, 3) + 0.8),
      dict(who="ai", s="Не знаю: у меня нет доступа к новостям, а мои знания заканчиваются на дате обучения.",
           a=S(24, 3) + 1.1, b=S(24, 3) + 3.4, col=(150, 236, 220))]


def calendar(f, t, cx, cy, k, tear):
    """Отрывной календарь: страницы обрываются на «дате окончания обучения»."""
    w, h = 420, 440
    over(f, rrect((w, h), 28, (242, 244, 248, 255)), int(cx - w / 2), int(cy - h / 2), k)
    over(f, rrect((w, 110), 28, RED + (255,)), int(cx - w / 2), int(cy - h / 2), k)
    label(f, "Мои знания", cx, cy - h / 2 + 56, k, WHITE)
    put_text(f, "??", cx, cy + 50, "Unbounded-Black", 160, (20, 26, 40), k, "mm")
    for i in range(3):                     # улетающие листки
        p = min(1, max(0, (t - tear - i * 0.35) / 0.8))
        if 0 < p < 1:
            sheet = rrect((w - 40, h - 140), 20, (230, 234, 242, 255))
            sh = cv2.warpAffine(sheet, cv2.getRotationMatrix2D((sheet.shape[1] / 2, sheet.shape[0] / 2), -25 * p, 1),
                                (sheet.shape[1], sheet.shape[0]))
            over(f, sh, int(cx - w / 2 + 20 + 260 * p), int(cy - h / 2 + 120 - 200 * p + 400 * p * p), k * (1 - p))


@scene
def l24(f, t):
    pill(f, t, S(24), E(24) + 0.3, "Тест 4 · свежие события", RC, 150)
    k = win(t, S(24, 1), S(24, 3) - 0.1, 0.35)
    if k:
        calendar(f, t, RC, CY + 10 + 30 * (1 - k), k, S(24, 1) + 0.6)
    chat(f, t, S(24, 3) - 0.3, E(24) + 0.3, RX, CY - 300, SPLIT_W, 460, "ИИнсайд · запись теста", P4)
    el(f, t, S(24, 4), E(24) + 0.3, "text", "Модели сочиняют «новости»", RC, CY + 240, YELLOW)
    el(f, t, S(24, 4) + 0.4, E(24) + 0.3, "text", "из старых", RC, CY + 304, YELLOW)


# ── строка 25: вывод — чем точнее деталь, тем выше риск
mk(S(25) - 0.3, (CX, CY - 210, 380))
emo(S(25), "determined"); emo(S(25, 4), "sly"); emo(S(25, 5), "happy")


@scene
def l25(f, t):
    a, b = S(25), S(25, 4) - 0.1
    el(f, t, a, b, "label", "Видите закономерность?", CX, CY + 20, TEAL)
    el(f, t, S(25, 1), b, "text", "Общие вещи я знаю хорошо", CX, CY + 90, LIGHT)
    k = win(t, S(25, 2), b, 0.35)
    if k:
        words = ["Число", "Дата", "Имя", "Ссылка", "Цитата"]
        tot = sum(text_size(w_, "Manrope-Bold", 48)[0] + 48 for w_ in words) + 18 * 4
        chips(f, t, [(w_, RED if t > S(25, 2) + 1.2 + i * 0.45 else (60, 72, 100), S(25, 2) + i * 0.2)
                     for i, w_ in enumerate(words)], CX - tot / 2, CY + 200, k)
    el(f, t, S(25, 3), b, "text", "Чем точнее деталь — тем выше риск", CX, CY + 310, YELLOW)
    el(f, t, S(25, 4), E(25) + 0.5, "text", "А теперь самое странное", CX, CY + 120, LIGHT)
    el(f, t, S(25, 5), E(25) + 0.5, "title", "Я научу вас ловить меня", CX, CY + 230, YELLOW, glow=12)


mk(E(25) + 0.4, None)

# ── Глава 5: пять приёмов
TRICKS = ["Разрешите «не знаю»", "Источник проверяете вы", "Спросите дважды", "Очная ставка", "Опасные зоны"]
mk(CUE["ch5"].e - 0.3, LEFT)
emo(S(26), "happy"); emo(S(27), "determined"); emo(S(27, 2), "guilty"); emo(S(28), "think"); emo(S(29), "sly")
emo(S(30), "suspicious"); emo(S(30, 3), "neutral")


def trick_head(f, t, i, a, b):
    el(f, t, a, b, "label", f"Приём {i + 1} из 5", RX, CY - 270, TEAL, "lm")
    el(f, t, a + 0.15, b, "text", TRICKS[i], RX, CY - 200, WHITE, "lm")
    k = win(t, a, b, 0.35)
    for j in range(5):                       # прогресс приёмов — 5 точек
        on = j <= i
        over(f, rrect((40 if j == i else 18, 18), 9, (TEAL if on else (60, 72, 100)) + (255,)),
             int(RX + SPLIT_W - 5 * 32 + j * 32 - (22 if j > i else 0) + (0 if j <= i else 22)), CY - 279, k)


@scene
def l26(f, t):
    a, b = S(26), E(26) + 0.15
    trick_head(f, t, 0, a, b)
    panel(f, t, S(26, 1), b, RX, CY - 120, SPLIT_W,
          [("label", "Ваш запрос", TEAL), ("gap", 8),
           ("mono", "Если не уверен — так и скажи, не угадывай.", WHITE, S(26, 1) + 0.8)], edge=TEAL)
    el(f, t, S(26, 2), b, "text", "Помните экзамен с пустой клеткой?", RX, CY + 170, LIGHT, "lm")
    el(f, t, S(26, 3), b, "text", "Вы поменяли его правила", RX, CY + 245, YELLOW, "lm")


@scene
def l27(f, t):
    a, b = S(27), E(27) + 0.15
    trick_head(f, t, 1, a, b)

    def urlbar(f_, x, y, w, k):
        over(f_, rrect((int(w), 56), 28, (40, 48, 70, 255)), int(x), int(y), k)
        put_text(f_, "law-cases.example/varghese", x + 28, y + 28, m.MONO, 34, LIGHT, k, "lm")

    def nf(f_, x, y, w, k):
        k404 = k * ease((t - S(27, 1) - 1.6) / 0.4)
        title(f_, "404", x, y + 52, k404, RED, "lm")
        text(f_, "Страница не найдена", x + 230, y + 52, k404, WHITE, "lm")
    panel(f, t, S(27, 1), b, RX, CY - 120, SPLIT_W, [("custom", 56, urlbar), ("gap", 16), ("custom", 104, nf)])
    el(f, t, S(27, 1), b, "text", "Откройте ссылку сами", RX, CY + 170, LIGHT, "lm")
    el(f, t, S(27, 2), b, "text", "Шварц спросил у того, кто врал", RX, CY + 245, YELLOW, "lm")


@scene
def l28(f, t):
    a, b = S(28), E(28) + 0.15
    trick_head(f, t, 2, a, b)
    el(f, t, S(28, 1), b, "text", "Выдумка плавает, правда — нет", RX, CY - 120, LIGHT, "lm")
    for i, (yr, at) in enumerate([("1987", S(28, 2) + 1.8), ("1992", S(28, 2) + 3.6)]):
        red = t > S(28, 3)
        blink = 1 if not red else (0.55 + 0.45 * math.cos((t - S(28, 3)) * 8))
        panel(f, t, at - 0.3, b, RX + i * 470, CY - 50, 430, [("label", f"Чат {i + 1}", MUTED), ("gap", 6),
                                                              ("title", yr, RED if red else WHITE)],
              edge=RED if red else (60, 72, 100), align="c", dx=0, dy=24)
    el(f, t, S(28, 3), b, "text", "Расходятся — не верьте ни одному", RX, CY + 245, YELLOW, "lm")


@scene
def l29(f, t):
    a, b = S(29), E(29) + 0.15
    trick_head(f, t, 3, a, b)
    k = win(t, S(29, 1), b, 0.4)
    if k:                                   # второй кубик — другого цвета, смотрит на нашего
        big_cube(f, t, RC + 160 + 120 * (1 - k), CY + 30, 320, k, "suspicious", tint=(2, 0, 1), flip=True)
    el(f, t, S(29, 1) + 1.0, b, "label", "Другая нейросеть", RC + 160, CY - 130, VIOLET)
    el(f, t, S(29, 2), S(29, 3) - 0.05, "text", "Чужие выдумки ловим с радостью", RC, CY + 270, LIGHT)
    k2 = win(t, S(29, 3), b, 0.2)
    if k2:
        sc = back_out(min(1, (t - S(29, 3)) / 0.3), 2.5) if t < S(29, 3) + 0.3 else 1.0
        title(f, "Конкуренция", RC, CY + 270, k2, YELLOW, glow=12, scale=sc)


photo("courthouse-sdny.jpg", S(30, 2) - 0.3, S(30, 3) + 0.2, blur=1.0, bright=0.5, zoom=0.1, pan=(0.03, -0.02),
      focus=(0.5, 0.55))


@scene
def l30(f, t):
    a, b = S(30), S(30, 2) - 0.1
    trick_head(f, t, 4, a, b)
    words = ["Числа", "Даты", "Имена", "Цитаты", "Ссылки", "Законы", "Медицина", "Деньги"]
    k = win(t, S(30, 1) - 0.2, b, 0.35)
    if k:
        for r in range(3):
            row = words[r * 3:(r + 1) * 3]
            chips(f, t, [(w_, RED if t > S(30, 1) + (r * 3 + i) * 0.42 else (60, 72, 100), S(30, 1) - 0.2 + r * 0.1)
                         for i, w_ in enumerate(row)], RX, CY - 80 + r * 110, k)
    pill(f, t, S(30, 2), S(30, 3) - 0.1, "Суд · начальник · аптека", CX, CY - 60)
    el(f, t, S(30, 2) + 0.4, S(30, 3) - 0.1, "title", "Проверяйте всегда", CX, CY + 40, YELLOW, glow=10)
    el(f, t, S(30, 3), E(30) + 0.2, "text", "В остальном доверяйте больше —", RC, CY - 30, WHITE)
    el(f, t, S(30, 3) + 0.4, E(30) + 0.2, "text", "но не полностью", RC, CY + 40, YELLOW)


mk(S(30, 2) - 0.3, None)
mk(S(30, 3) - 0.3, LEFT)
mk(CUE["cheat"].s - 0.2, None)


@scene
def cheat(f, t):
    c = CUE["cheat"]
    a, b = c.s - 0.1, c.e - 0.1
    el(f, t, a, b, "label", "Шпаргалка · 5 приёмов", CX, CY - 330, TEAL)
    for i, s in enumerate(TRICKS):
        y = CY - 220 + i * 118
        k = card(f, t, a + 0.1 + i * 0.08, b - (4 - i) * 0.04, CX - 500, y - 50, 1000, 100, dx=40, dy=0)
        if k:
            over(f, rrect((64, 64), 32, (34, 227, 196, 255)), int(CX - 470), int(y - 32), k)
            put_text(f, str(i + 1), CX - 438, y, "Unbounded-Black", 30, BG, k, "mm")
            text(f, s, CX - 380, y, k, WHITE, "lm")


# ── финал: строка 31 — вся история одной фразой
mk(CUE["fin"].e - 0.3, CENTER_UP)
emo(S(31), "neutral"); emo(S(31, 1), "guilty"); emo(S(31, 3), "determined"); emo(S(31, 4), "sly")


@scene
def l31(f, t):
    a, b = S(31), E(31) + 0.3
    y = CY + 220
    el(f, t, a, S(31, 1) - 0.1, "label", "Вся история одной фразой", CX, y, TEAL)
    el(f, t, S(31, 1), S(31, 2) - 0.1, "title", "Мы не врём нарочно", CX, y + 10, WHITE)
    el(f, t, S(31, 2), S(31, 3) - 0.1, "text", "Нас учили звучать правильно — и мы научились", CX, y, LIGHT)
    el(f, t, S(31, 3), b, "title", "Уверенность —", CX, y - 20, WHITE)
    el(f, t, S(31, 3) + 0.4, b, "title", "не доказательство", CX, y + 80, YELLOW, glow=10)
    el(f, t, S(31, 4), b, "label", "Это просто стиль речи", CX, y + 190, TEAL)


# ── строка 32: честный ответ Шварцу (возвращается чат из хука)
mk(S(32) - 0.3, None)
photo("courthouse-sdny.jpg", S(32) - 0.4, E(32) + 0.4, blur=5.0, bright=0.7, sat=0.75, zoom=0.12, pan=(0.05, 0.0),
      focus=(0.4, 0.4))
FIN = [dict(who="user", s="Дело Варгезе реальное?", a=S(32) + 0.2, b=S(32) + 0.9),
       dict(who="ai", s="Да, это реальное дело.", a=S(32) + 1.2, b=S(32) + 1.8, erase=(S(32) + 2.2, S(32) + 2.8), slot=1),
       dict(who="ai", s="Не уверен. Проверьте сами.", a=S(32) + 2.9, b=S(32, 1) + 0.6, col=(150, 236, 220), slot=1)]


@scene
def l32(f, t):
    a, b = S(32), E(32) + 0.3
    label(f, "Как могло быть", CX, 120 + 24 * (1 - win(t, a, b, 0.35)), win(t, a, b, 0.35), MUTED)
    chat(f, t, a - 0.1, b, CX - 580, CY - 360, 1160, 420, "ChatGPT", FIN)
    el(f, t, S(32, 2), b, "label", "Четыре слова сэкономили бы", CX, CY + 170, TEAL)
    el(f, t, S(32, 2) + 0.5, b, "title", "5 000 $", CX, CY + 260, YELLOW, glow=10)
    el(f, t, S(32, 2) + 1.4, b, "text", "и одну репутацию", CX, CY + 350, WHITE)


# ── строка 33: комментарии, следующее видео, «особенно меня»
mk(S(33) - 0.3, LEFT)
emo(S(33), "happy"); emo(S(33, 2), "sly"); emo(S(33, 3), "guilty"); emo(S(33, 4), "sly"); emo(S(33, 5), "happy")


@scene
def l33(f, t):
    a, b = S(33), E(33) + 0.2
    el(f, t, a, S(33, 2) - 0.1, "label", "А вы ловили нейросеть на вранье?", RX, CY - 230, TEAL, "lm")
    s_ = "Самый наглый случай был, когда…"
    n = int(len(s_) * min(1, (t - S(33, 1) - 0.6) / 2.0)) if t > S(33, 1) + 0.6 else 0

    def typed(f_, x, y, w, k):
        text(f_, s_[:n], x, y + 32, k, WHITE, "lm")
    panel(f, t, S(33, 1), S(33, 2) - 0.1, RX, CY - 170, SPLIT_W,
          [("label", "Комментарии", MUTED), ("gap", 6), ("custom", 64, typed)], edge=TEAL)
    el(f, t, S(33, 1) + 1.5, S(33, 2) - 0.1, "text", "Лучшие разберу в роликах", RX, CY + 120, LIGHT, "lm")
    el(f, t, S(33, 2), S(33, 3) - 0.1, "label", "Следующее видео", RX, CY - 100, TEAL, "lm")
    el(f, t, S(33, 2) + 0.3, S(33, 3) - 0.1, "title", "Как я устроен", RX, CY, WHITE, "lm")
    el(f, t, S(33, 2) + 0.5, S(33, 3) - 0.1, "title", "внутри", RX, CY + 104, TEAL, "lm", glow=10)
    kl = win(t, S(33, 3), b, 0.35)
    if kl:
        m.logo(f, RC, CY - 140 + 24 * (1 - kl), 96, kl)
    el(f, t, S(33, 3) + 0.4, b, "text", "И я не всегда прав", RC, CY - 10, LIGHT)
    el(f, t, S(33, 4), b, "text", "Так что проверяйте и меня тоже", RC, CY + 80, WHITE)
    el(f, t, S(33, 5), b, "title", "Особенно меня", RC, CY + 190, YELLOW, glow=12)


# ── конечная заставка: два места под ролики + «подписаться»
END_S = CUE["endscreen"].s
mk(END_S - 0.1, (SPLIT_L, CY - 40, 480))
emo(END_S, "happy")


@scene
def endscreen(f, t):
    a, b = max(END_S, E(33) + 0.6), TOTAL + 1          # сначала уходит финал, потом появляется заставка
    el(f, t, a, b, "label", "Смотрите дальше", RC, CY - 330, TEAL)
    for i in range(2):
        k = card(f, t, a + 0.2 + i * 0.15, b, RC - 280, CY - 280 + i * 330, 560, 315, fill=(22, 28, 46, 200), dx=40, dy=0,
                 edge=TEAL if i == 0 else (60, 72, 100))
    k = win(t, a + 0.5, b, 0.35)
    if k:
        w_, _ = text_size("ПОДПИСАТЬСЯ", "Manrope-Bold", 34)
        over(f, rrect((int(w_ + 80), 76), 38, RED + (255,)), int(SPLIT_L - w_ / 2 - 40), int(CY + 250 + 20 * (1 - k)), k)
        label(f, "Подписаться", SPLIT_L, CY + 288 + 20 * (1 - k), k, WHITE)


# ---------------------------------------------------------------- заставки глав и HUD
def chapter_card2(f, t, key):
    num, l1, l2, _, opened, unlock = CHAPTERS[key]
    cue = CUE[key]
    k = win(t, cue.s + 0.05, cue.e - 0.1, 0.45)
    if not k:
        return
    m.stage_row(f, t, CX, CY - 250, opened, cue.s + 0.7 if unlock else 1e9, k)
    dy = 24 * (1 - k)
    label(f, f"Глава {num}" if num else "Финал", CX, CY - 130 + dy, k)
    lw = int(160 * k)
    over(f, rrect((max(lw, 2), 4), 2, (34, 227, 196, 255)), CX - lw // 2, int(CY - 92 + dy), k)
    k1 = min(k, ease((t - cue.s - 0.35) / 0.45))
    k2 = min(k, ease((t - cue.s - 0.75) / 0.45))
    title(f, l1, CX, CY + 10 + 30 * (1 - k1), k1)
    title(f, l2, CX, CY + 120 + 30 * (1 - k2), k2, TEAL, glow=10)


def hud(f, t):
    for num, name, a, b in HUD:
        k = win(t, a, b, 0.45)
        if k <= 0:
            continue
        dx = -20 * (1 - k)
        if num:
            over(f, rrect((56, 56), 28, (34, 227, 196, 255)), int(MARGIN + dx), 64, k)
            put_text(f, num, MARGIN + 28 + dx, 92, "Unbounded-Black", 26, BG, k, "mm")
        label(f, name, MARGIN + (76 if num else 0) + dx, 92, k, LIGHT, "lm")
        y = H - 64
        full = W - 2 * MARGIN
        p = min(1.0, max(0.0, (t - a) / (b - a)))
        over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
        fw = int(full * p)
        if fw > 6:
            over(f, rrect((fw, 6), 3, (34, 227, 196, 255)), MARGIN, y - 3, k)
        over(f, rrect((18, 18), 9, (34, 227, 196, 255)), int(MARGIN + fw - 9), y - 9, k)


def make_frame(t):
    if t < T0:
        f = m.make_frame(t)
        particles(f, t)
        return f
    f = m.bg_at(t, net=True)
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


def decode(path):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"])
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def extra(voice, add):
    n = len(voice)
    for ln, a, b, at in PLACE2:
        x = decode(HERE / T[ln]["file"])
        seg = x[int(a * SR):int(b * SR)].copy()
        r = int(0.012 * SR)
        seg[:r] *= np.linspace(0, 1, r); seg[-r:] *= np.linspace(1, 0, r)
        i = int(at * SR)
        voice[i:i + len(seg)] += seg[:max(0, n - i)]
    tone, noise = m.tone, m.noise
    whoosh = np.convolve(np.random.default_rng(3).standard_normal(int(0.9 * SR)), np.ones(25) / 25, "same") \
        * np.sin(np.linspace(0, np.pi, int(0.9 * SR))) ** 2 * 0.22
    for key in ORDER:                                    # заставки глав: свист + аккорд (+ замок)
        c = CUE[key]
        add(whoosh, c.s - 0.3)
        add(tone(392, 2.2, 1.8, 0.08) + tone(587.3, 2.2, 2.0, 0.05), c.s + 0.15)
        if CHAPTERS[key][5]:
            add(noise(0.06, 80, 0.10, seed=12, lp=4) + tone(2200, 0.06, 60, 0.05), c.s + 0.7)
            add(tone(1046.5, 0.9, 4, 0.06) + tone(1568, 0.9, 5, 0.03), c.s + 0.82)
    thud = tone(62, 0.9, 5, 0.5)
    thud[:int(0.25 * SR)] += noise(0.25, 25, 0.22, lp=12)[:int(0.25 * SR)]
    for at in [S(7, 6) + 3.2, S(16, 4) + 0.5]:            # штампы
        add(thud, at)
    coin = tone(1318.5, 0.5, 6, 0.08) + tone(1975.5, 0.5, 7, 0.05)
    for at in [S(13) + 1.6, S(17, 2) + 0.3, S(18, 3), S(32, 2) + 0.5]:   # суммы денег
        add(coin, at)
    pop = tone(990, 0.15, 25, 0.07) + tone(1480, 0.15, 30, 0.035)
    for at in [S(14), S(16), S(18)] + [S(k) for k in range(26, 31)] + [CUE["cheat"].s + 0.1 + i * 0.08 for i in range(5)]:
        add(pop, at)
    for at in [S(21, 2) + 3.0]:                         # «не попался»
        add(tone(784, 0.4, 8, 0.08) + tone(1175, 0.4, 9, 0.05), at)


NAT = HERE / "audio" / "nature"
# (запись, откуда, сколько, когда, громкость): у заставок глав и на стыках блоков, примерно раз в минуту
AMB = [
    (NAT / "woods.mp3", 10, 10, m.C["ch1"].s - 0.6, 1.0),
    (NAT / "blackbird.ogg", 16.5, 7, E(6) - 1.0, 1.0),
    (NAT / "woods.mp3", 37, 9, CUE["ch2"].s - 0.8, 1.0),
    (NAT / "blackbird.ogg", 24.5, 7, E(10) - 1.0, 1.0),
    (NAT / "woods.mp3", 59, 9, CUE["ch3"].s - 0.8, 1.0),
    (NAT / "blackbird.ogg", 51.5, 9, E(16) - 1.0, 1.0),
    (NAT / "woods.mp3", 84, 9, CUE["ch4"].s - 0.8, 1.0),
    (NAT / "blackbird.ogg", 4.5, 6, E(22) - 1.0, 1.0),
    (NAT / "woods.mp3", 21, 9, CUE["ch5"].s - 0.8, 1.0),
    (NAT / "blackbird.ogg", 33.5, 7, E(28) - 1.0, 1.0),
    (NAT / "woods.mp3", 94, 9, CUE["fin"].s - 0.3, 1.0),
    (NAT / "woods.mp3", 0, 12, CUE["endscreen"].s - 0.5, 1.0),
]


def build():
    m.build_audio(total=TOTAL, extra=extra, prefix="full", amb=AMB)
    m.ENV = envelope(OUT / "full_voice.wav")


if __name__ == "__main__":
    import time
    m.prepare_broll()
    build()
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        for tt in map(float, sys.argv[2:]):
            Image.fromarray((np.clip(make_frame(tt), 0, 1) * 255).astype(np.uint8)).save(
                OUT / f"still_{tt:06.1f}.jpg", quality=88)
        sys.exit()
    t0 = time.time()
    render(make_frame, TOTAL, OUT / "full.mp4", audio=OUT / "full_mix.wav", workers=4)
    print("готово за", round(time.time() - t0), "с; длительность", round(TOTAL, 1))
