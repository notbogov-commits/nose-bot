"""Лёгкие визуализации там, где нет кадров ГТА 6 (рисуем кодом, в стиле реконструкции из dogscene).

Каждая функция: (t, w, h, ...) → float RGB (h, w, 3).
"""
import math
import numpy as np
from PIL import Image, ImageDraw
import cv2
import engine as en
import dogscene as ds
from dogscene import SS, person, _bg, _lerp, _font, _e, RED, MAN

GUN = (40, 40, 48)
PASS_COLS = [(222, 228, 240), (255, 214, 170), (190, 210, 255), (240, 200, 230)]


def _canvas(w, h):
    img = Image.new("RGB", (w * SS, h * SS))
    return img, ImageDraw.Draw(img)


def _out(img, w, h):
    return np.asarray(img.resize((w, h), Image.LANCZOS), np.float32) / 255


def _bang(d, x, y, k, col=RED):
    if k > 0:
        d.text((x, y), "!", font=_font("Unbounded-Black", 40 * SS), fill=_lerp((0, 0, 0), col, k), anchor="mm")


# ---------------------------------------------------------------- улица: дробовик / за спиной / кошелёк
def street(t, w, h, mode, a, pal):
    """mode: gun (люди разбегаются), back (не замечают), wallet (отобрали кошелёк → нападает со спины)."""
    img, d = _canvas(w, h)
    W2 = w * SS
    gy = int(h * SS * 0.86)
    _bg(d, W2, h * SS, gy, 0.0, pal)
    acc = pal["acc"]
    u = t - a
    yx = W2 * 0.5
    sc = 0.95
    if mode in ("gun", "back"):
        starts = [0.12, 0.3, 0.72, 0.9]
        for i, sx in enumerate(starts):
            side = -1 if sx < 0.5 else 1
            walk = (math.sin(i * 2.1) * 0.03 + 0.02 * side * -1) * W2
            if mode == "gun":
                react = _e((u - 0.7 - i * 0.12) / 0.3)
                flee = max(0.0, u - 0.9 - i * 0.12) * 260 * SS
                x = sx * W2 + walk * min(u, 1.0) + side * flee
                face = side if react > 0.5 else -side
                person(d, x, gy, sc, PASS_COLS[i], face, u * 2 * math.pi * (2.4 if react > 0.5 else 1.1),
                       0.9 if react > 0.5 else 0.45)
                _bang(d, x, gy - 215 * SS * sc * ds.FS, react * (1 - _e((u - 2.6) / 0.4)))
            else:
                x = sx * W2 + (-side) * u * 60 * SS
                person(d, x, gy, sc, PASS_COLS[i], -side, u * 2 * math.pi * 1.1, 0.45)
        yh = person(d, yx, gy, 1.0, acc, 1, 0, 0)
        u_ = SS * ds.FS
        if mode == "gun":                                        # дробовик в руках
            d.line([(yx - 10 * u_, gy - 100 * u_), (yx + 70 * u_, gy - 112 * u_)], fill=GUN, width=int(10 * u_))
        else:                                                    # за спиной
            d.line([(yx - 30 * u_, gy - 150 * u_), (yx + 26 * u_, gy - 60 * u_)], fill=GUN, width=int(10 * u_))
    else:                                                        # кошелёк
        px = W2 * 0.62
        grab = _e((u - 0.6) / 0.4)
        turn = u > 1.6
        lunge = _e((u - 2.4) / 0.5)
        yxx = yx - (u - 1.6) * 40 * SS if turn else yx
        px2 = px - lunge * (px - yxx - 70 * SS)
        ph = person(d, px2, gy, 1.0, PASS_COLS[1], -1, u * 8 if lunge > 0 else 0, 0.6 * lunge)
        yh = person(d, yxx, gy, 1.0, acc, -1 if turn else 1, u * 6 if turn else 0, 0.4 if turn else 0)
        u_ = SS * ds.FS
        wx = px - 30 * u_ + (yxx + 30 * u_ - (px - 30 * u_)) * grab
        if turn:
            wx = yxx - 30 * u_
        d.rounded_rectangle([wx - 16 * u_, gy - 100 * u_, wx + 16 * u_, gy - 78 * u_], 4 * SS, fill=(120, 80, 50))
        _bang(d, px2, gy - 215 * u_, _e((u - 1.9) / 0.3))
    return _out(img, w, h)


# ---------------------------------------------------------------- машины с характером
CARS = [("Спешит", 1.0, (255, 120, 120)), ("Осторожничает", 0.35, (150, 220, 255)),
        ("Сбавляет у домов", 0.75, (255, 210, 120))]


def cars(t, w, h, a, pal):
    img, d = _canvas(w, h)
    W2, H2 = w * SS, h * SS
    bg, edge, acc = pal["bg"], pal["edge"], pal["acc"]
    for i in range(0, H2, 8):
        d.rectangle([0, i, W2, i + 8], fill=_lerp(bg, _lerp(pal["fill"][:3], edge, 0.3), i / H2))
    lanes = [H2 * 0.30, H2 * 0.58, H2 * 0.86]
    z0, z1 = W2 * 0.55, W2 * 0.85                         # жилой район (дома)
    for j in range(4):
        hx = z0 + j * (z1 - z0) / 4 + 10 * SS
        d.rectangle([hx, lanes[2] - 150 * SS, hx + 60 * SS, lanes[2] - 92 * SS], fill=_lerp(bg, edge, 0.6))
        d.polygon([(hx - 6 * SS, lanes[2] - 150 * SS), (hx + 30 * SS, lanes[2] - 178 * SS),
                   (hx + 66 * SS, lanes[2] - 150 * SS)], fill=_lerp(bg, edge, 0.8))
    for ly in lanes:
        d.line([(0, ly + 30 * SS), (W2, ly + 30 * SS)], fill=_lerp(edge, acc, 0.3), width=3 * SS)
    u = max(0.0, t - a)
    for i, ((name, v, col), ly) in enumerate(zip(CARS, lanes)):
        L = W2 + 240 * SS
        if i == 2:                                         # сбавляет в зоне домов: интеграл скорости
            pos, dt = 0.0, 1 / 30
            x_ = -120 * SS
            for _ in range(int(u * 30)):
                inz = z0 - 40 * SS < x_ < z1
                x_ += (v * 0.35 if inz else v) * 520 * SS * dt
                if x_ > W2 + 120 * SS:
                    x_ -= L
            x = x_
        else:
            x = (-120 * SS + u * v * 520 * SS) % L - 120 * SS
        cw, ch = 130 * SS, 46 * SS
        d.rounded_rectangle([x - cw / 2, ly - ch, x + cw / 2, ly], 12 * SS, fill=col)
        d.rounded_rectangle([x - cw / 4, ly - ch - 26 * SS, x + cw / 4, ly - ch + 4 * SS], 10 * SS, fill=col)
        for wx in (x - cw / 3, x + cw / 3):
            d.ellipse([wx - 14 * SS, ly - 14 * SS, wx + 14 * SS, ly + 14 * SS], fill=(20, 20, 26))
        if v > 0.9:
            for k in range(3):
                yy = ly - 12 * SS - k * 14 * SS
                d.line([(x - cw / 2 - 20 * SS - k * 8 * SS, yy), (x - cw / 2 - 60 * SS - k * 8 * SS, yy)],
                       fill=col, width=3 * SS)
        fnt = _font("Manrope-Bold", 34 * SS)
        tw = d.textlength(name, font=fnt)
        lx = 24 * SS
        d.rounded_rectangle([lx, ly - 118 * SS, lx + tw + 32 * SS, ly - 62 * SS], 12 * SS,
                            fill=pal["fill"][:3], outline=col, width=2 * SS)
        d.text((lx + 16 * SS, ly - 90 * SS), name, font=fnt, fill=(255, 255, 255), anchor="lm")
    return _out(img, w, h)


# ---------------------------------------------------------------- городок Стэнфорда: 25 персонажей
_RNG = np.random.default_rng(11)
HOMES = [(0.12, 0.25), (0.32, 0.2), (0.12, 0.72), (0.32, 0.78), (0.5, 0.5)]
CAFE = (0.8, 0.45)
AG = [(HOMES[i % 5][0] + _RNG.uniform(-0.07, 0.07), HOMES[i % 5][1] + _RNG.uniform(-0.09, 0.09),
       _RNG.uniform(0, 6.28), _RNG.uniform(0.4, 1.0)) for i in range(25)]
INV = _RNG.permutation(25)                             # порядок, в котором узнают о вечеринке
GOERS = set(int(i) for i in INV[:6])


def town(t, w, h, invite_at, party_at, pal):
    img, d = _canvas(w, h)
    W2, H2 = w * SS, h * SS
    bg, edge, acc = pal["bg"], pal["edge"], pal["acc"]
    d.rectangle([0, 0, W2, H2], fill=_lerp(bg, pal["fill"][:3], 0.5))
    for gx in range(0, W2, 60 * SS):
        d.line([(gx, 0), (gx, H2)], fill=_lerp(bg, edge, 0.25), width=SS)
    for gy in range(0, H2, 60 * SS):
        d.line([(0, gy), (W2, gy)], fill=_lerp(bg, edge, 0.25), width=SS)
    for hx, hy in HOMES:
        x, y = hx * W2, hy * H2
        d.rectangle([x - 44 * SS, y - 20 * SS, x + 44 * SS, y + 40 * SS], fill=_lerp(bg, edge, 0.7))
        d.polygon([(x - 54 * SS, y - 20 * SS), (x, y - 58 * SS), (x + 54 * SS, y - 20 * SS)], fill=_lerp(bg, edge, 0.9))
    cx, cy = CAFE[0] * W2, CAFE[1] * H2
    d.rounded_rectangle([cx - 110 * SS, cy - 70 * SS, cx + 110 * SS, cy + 70 * SS], 16 * SS,
                        fill=_lerp(bg, acc, 0.25), outline=acc, width=3 * SS)
    d.text((cx, cy), "Кафе", font=_font("Manrope-Bold", 34 * SS), fill=(255, 255, 255), anchor="mm")
    for i, (ax, ay, ph, sp) in enumerate(AG):
        x = ax * W2 + math.sin(t * sp + ph) * 34 * SS
        y = ay * H2 + math.cos(t * sp * 0.8 + ph) * 22 * SS
        rank = int(np.where(INV == i)[0][0])
        ti = invite_at + rank * 0.2
        inv = _e((t - ti) / 0.3)
        if i in GOERS:
            g = _e((t - party_at - 0.15 * rank) / 1.2)
            tx = cx - 70 * SS + (rank % 3) * 70 * SS
            ty = cy + 100 * SS + (rank // 3) * 40 * SS
            x, y = x + (tx - x) * g, y + (ty - y) * g
        col = _lerp((200, 210, 230), acc, inv)
        r = 11 * SS
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        if inv > 0.5:                                         # сердечко
            hs = 6 * SS
            hx, hy = x + 12 * SS, y - 16 * SS
            d.ellipse([hx - hs, hy - hs, hx, hy], fill=acc)
            d.ellipse([hx, hy - hs, hx + hs, hy], fill=acc)
            d.polygon([(hx - hs, hy - hs / 2), (hx + hs, hy - hs / 2), (hx, hy + hs)], fill=acc)
    return _out(img, w, h)


# ---------------------------------------------------------------- ПССР: нейросеть дорисовывает кадр
def upscale(img_rgb, t, a_wipe, w, h, acc):
    """img_rgb: float кадр (h, w, 3). Слева от шторки — кадр в низком разрешении, справа — чёткий."""
    small = cv2.resize(img_rgb, (w // 8, h // 8), interpolation=cv2.INTER_AREA)
    low = cv2.resize(small, (w, h), interpolation=cv2.INTER_NEAREST)
    p = _e((t - a_wipe) / 2.2)
    xw = int(w * (1 - p)) if p > 0 else w
    out = low.copy()
    if xw < w:
        out[:, xw:] = img_rgb[:, xw:]
        band = np.exp(-((np.arange(w) - xw) / 10.0) ** 2)[None, :, None]
        out = np.clip(1 - (1 - out) * (1 - band * np.array(acc, np.float32) / 255 * 0.9), 0, 1)
    return out
