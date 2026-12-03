"""Реконструкция сцены «мужчина с собакой» (кадров в открытом доступе нет — рисуем кодом).

render(t, w, h, beats, pal) → float RGB (h, w, 3).
beats: t0 (появление), walk (вы дошли), look, angry, release, run — абсолютные времена.
pal: acc, fill, edge, bg — цвета темы.
"""
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import engine as en

SS = 2
FS = 1.25                       # общий масштаб фигур
DOG = (214, 168, 118)
MAN = (222, 228, 240)
RED = (255, 92, 96)


def _e(x):
    return en.ease(x)


def _lerp(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


def _cap(d, p, q, wd, col):
    d.line([p, q], fill=col, width=int(wd))
    for c in (p, q):
        d.ellipse([c[0] - wd / 2, c[1] - wd / 2, c[0] + wd / 2, c[1] + wd / 2], fill=col)


def person(d, x, gy, s, col, face, phase, amp, head=None):
    u = SS * s * FS
    hip = (x, gy - 62 * u)
    for sg in (1, -1):
        a = sg * math.sin(phase) * amp
        _cap(d, hip, (x + math.sin(a) * 60 * u, hip[1] + math.cos(a) * 60 * u), 15 * u, col)
    d.rounded_rectangle([x - 23 * u, gy - 142 * u, x + 23 * u, gy - 52 * u], int(20 * u), fill=col)
    sh = (x, gy - 128 * u)
    for sg in (1, -1):
        a = -sg * math.sin(phase) * amp * 0.9
        _cap(d, sh, (x + math.sin(a) * 54 * u, sh[1] + math.cos(a) * 54 * u), 12 * u, col)
    hx, hy, r = x + face * 3 * u, gy - 168 * u, 25 * u
    d.ellipse([hx - r, hy - r, hx + r, hy + r], fill=head or col)
    ex = hx + face * 11 * u
    d.ellipse([ex - 4.5 * u, hy - 6 * u, ex + 4.5 * u, hy + 3 * u], fill=(16, 20, 32))
    return (hx, hy)


def dog(d, x, gy, face, phase, amp, col, tail_up=0.0):
    u = SS * FS
    by = gy - 44 * u
    d.ellipse([x - 40 * u, by - 17 * u, x + 40 * u, by + 17 * u], fill=col)
    for i, lx in enumerate((-26, -14, 16, 28)):
        a = math.sin(phase + i * 1.6) * amp
        p = (x + lx * u, by + 6 * u)
        _cap(d, p, (p[0] + math.sin(a) * 34 * u, p[1] + math.cos(a) * 34 * u), 9 * u, col)
    nx, ny = x + face * 40 * u, by - 14 * u
    _cap(d, (x + face * 26 * u, by - 4 * u), (nx, ny), 18 * u, col)
    hx, hy = nx + face * 8 * u, ny - 10 * u
    d.ellipse([hx - 16 * u, hy - 15 * u, hx + 16 * u, hy + 15 * u], fill=col)
    d.ellipse([hx + face * 10 * u - 11 * u, hy - 2 * u, hx + face * 10 * u + 13 * u, hy + 11 * u], fill=col)
    d.polygon([(hx - face * 6 * u, hy - 10 * u), (hx - face * 16 * u, hy - 30 * u), (hx + face * 2 * u, hy - 14 * u)],
              fill=_lerp(col, (60, 40, 30), 0.35))
    ex = hx + face * 6 * u
    d.ellipse([ex - 3.5 * u, hy - 6 * u, ex + 3.5 * u, hy + 1 * u], fill=(16, 20, 32))
    tx, ty = x - face * 38 * u, by - 6 * u
    ang = 0.9 + 0.7 * tail_up + 0.25 * math.sin(phase * 2)
    _cap(d, (tx, ty), (tx - face * math.cos(ang) * 28 * u, ty - math.sin(ang) * 28 * u), 7 * u, col)
    return (hx + face * 22 * u, hy + 3 * u), (x + face * 30 * u, by - 12 * u)


_FONT = {}


def _font(name, size):
    if (name, size) not in _FONT:
        _FONT[name, size] = en.font(name, size)
    return _FONT[name, size]


def _bg(d, w, h, gy, off, pal):
    bg, fill, edge, acc = pal["bg"], pal["fill"][:3], pal["edge"], pal["acc"]
    for i in range(0, h, 8):
        d.rectangle([0, i, w, i + 8], fill=_lerp(bg, _lerp(fill, edge, 0.35), i / h))
    # дома (параллакс 0.5)
    rng = np.random.default_rng(3)
    blds = [(int(rng.integers(90, 170)), int(rng.integers(150, 330))) for _ in range(12)]
    period = sum(b[0] + 14 * SS for b in blds)
    x = -((-off * 0.5) % period) - period
    while x < w:
        for i, (bw, bh) in enumerate(blds):
            bw *= SS / 2 * 1.4
            bh *= SS / 2 * 1.4
            if x + bw > 0 and x < w:
                d.rectangle([x, gy - bh, x + bw, gy], fill=_lerp(bg, edge, 0.45))
                for wy in range(int(gy - bh + 18 * SS), int(gy - 20 * SS), int(26 * SS)):
                    for wx in range(int(x + 14 * SS), int(x + bw - 18 * SS), int(24 * SS)):
                        if (wx * 7 + wy * 3 + i) % 5 < 2:
                            d.rectangle([wx, wy, wx + 9 * SS, wy + 12 * SS], fill=_lerp(edge, acc, 0.35))
            x += bw + 14 * SS
    d.rectangle([0, gy, w, h], fill=_lerp(bg, fill, 0.6))
    d.line([(0, gy), (w, gy)], fill=_lerp(edge, acc, 0.4), width=3 * SS)
    step = 120 * SS
    x = (off % step) - step
    while x < w:
        d.line([(x, gy + 34 * SS), (x + 50 * SS, gy + 34 * SS)], fill=edge, width=4 * SS)
        x += step


def render(t, w, h, beats, pal):
    W2, H2 = w * SS, h * SS
    img = Image.new("RGB", (W2, H2))
    d = ImageDraw.Draw(img)
    b = beats
    gy = int(H2 * 0.84)
    run = t - b["run"]
    off = max(0.0, run) * 300 * SS                  # мир уезжает вправо — вы бежите влево
    _bg(d, W2, H2, gy, off, pal)
    acc = pal["acc"]

    # вы
    kw = _e((t - b["t0"]) / max(0.1, b["walk"] - b["t0"]))
    if run < 0:
        yx = (-80 + 310 * kw) * SS
        yface, yph, yamp = 1, t * 2 * math.pi * 1.1, 0.55 * (1 - _e((t - b["walk"]) / 0.4)) if t > b["walk"] - 0.4 else 0.55
        if t > b["walk"]:
            yamp = 0.55 * max(0.0, 1 - (t - b["walk"]) / 0.4)
    else:
        yx = (230 - 90 * _e(run / 0.7)) * SS
        yface, yph, yamp = -1, t * 2 * math.pi * 2.3, 0.95 * _e(run / 0.3)
    # мужчина
    mx = 640 * SS + off
    ang = _e((t - b["angry"]) / 0.4)
    # собака
    r0 = b["release"] + 0.35
    dx0 = 500 * SS + off
    if t < r0:
        dxx, dph, damp = dx0, 0.0, 0.0
    else:
        chase = dx0 - (t - r0) * 420 * SS
        stop = yx + 190 * SS + (14 * SS * math.sin(t * 3.0) if run > 0 else 0)
        dxx = max(chase, stop)
        moving = chase > stop - 1 or run > 0
        dph, damp = t * 2 * math.pi * 2.6, (0.8 if moving else 0.0)
    # поводок (до того как его отпустили)
    hand = (mx - 30 * SS * FS, gy - 92 * SS * 1.12 * FS)
    kr = _e((t - b["release"]) / 0.4)
    # взгляд
    kl = en.win(t, b["look"], b["release"] + 0.3, 0.3)

    head_m = _lerp(MAN, RED, 0.75 * ang)
    mh = person(d, mx, gy, 1.12, MAN, -1, 0, 0, head=head_m)
    dog_ = dog(d, dxx, gy, -1, dph, damp, DOG, tail_up=_e((t - b["angry"]) / 0.4))
    collar = dog_[1]
    if kr < 1:
        tip = (collar[0] + (hand[0] - 8 * SS - collar[0]) * kr, collar[1] + (hand[1] + 70 * SS - collar[1]) * kr)
        d.line([hand, tip], fill=_lerp(acc, (255, 255, 255), 0.3), width=3 * SS)
    else:
        d.line([hand, (hand[0] - 8 * SS, hand[1] + 70 * SS)], fill=_lerp(acc, (255, 255, 255), 0.3), width=3 * SS)
    yh = person(d, yx, gy, 1.0, acc, yface, yph, yamp)

    if kl > 0:                                     # пунктир взгляда
        n = 14
        for i in range(n):
            if i % 2:
                continue
            p = (yh[0] + (mh[0] - yh[0]) * i / n, yh[1] + (mh[1] - yh[1]) * i / n)
            q = (yh[0] + (mh[0] - yh[0]) * (i + 1) / n, yh[1] + (mh[1] - yh[1]) * (i + 1) / n)
            d.line([p, q], fill=_lerp((0, 0, 0), acc, kl), width=4 * SS)
    if ang > 0 and mx < W2 + 60 * SS:              # «!» над головой
        k = ang * (1 - _e((t - b["run"] - 1.0) / 0.4))
        if k > 0:
            fnt = _font("Unbounded-Black", 46 * SS)
            d.text((mh[0] + 52 * SS * FS, mh[1] - 22 * SS * FS), "!", font=fnt, fill=_lerp((0, 0, 0), RED, k), anchor="mm")
    if t > b["angry"] + 0.3:                       # лай
        m_ = dog_[0]
        fl = (math.sin(t * 14) > -0.2)
        if fl:
            for i in range(3):
                rr = (12 + 10 * i) * SS
                d.arc([m_[0] - rr, m_[1] - rr, m_[0] + rr, m_[1] + rr], 140, 220, fill=DOG, width=3 * SS)
    if run > 0:                                    # линии скорости
        kk = _e(run / 0.4)
        for i, yy in enumerate((-210, -155, -100)):
            ln = (40 + 20 * math.sin(t * 9 + i)) * SS
            x0 = yx + 55 * SS
            d.line([(x0, gy + yy * SS), (x0 + ln * kk, gy + yy * SS)], fill=acc, width=4 * SS)
    out = img.resize((w, h), Image.LANCZOS)
    return np.asarray(out, np.float32) / 255


def render_q(t, w, h, a, pal):
    """Крупно: мужчина с собакой и светящийся «?» в голове."""
    W2, H2 = w * SS, h * SS
    img = Image.new("RGB", (W2, H2))
    d = ImageDraw.Draw(img)
    gy = int(H2 * 0.9)
    _bg(d, W2, H2, gy, 0.0, pal)
    acc = pal["acc"]
    mx = W2 * 0.74
    mh = person(d, mx, gy, 1.1, MAN, -1, 0, 0)
    dg = dog(d, W2 * 0.5, gy, 1, t * 3, 0.0, DOG, tail_up=0.5 + 0.5 * math.sin(t * 6))
    hand = (mx - 46 * SS * FS, gy - 92 * SS * 1.1 * FS)
    d.line([hand, dg[1]], fill=_lerp(acc, (255, 255, 255), 0.3), width=3 * SS)
    k = _e((t - a) / 0.5)
    if k > 0:
        cx, cy, r = mh[0], mh[1], 26 * SS * 1.55
        pulse = 1 + 0.06 * math.sin(t * 5)
        for i in range(6, 0, -1):
            rr = r * (1 + i * 0.22) * pulse
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=_lerp((0, 0, 0), acc, k * (0.5 - i * 0.07)),
                      width=3 * SS)
        fnt = _font("Unbounded-Black", int(40 * SS * 1.3))
        d.text((cx, cy + 2 * SS), "?", font=fnt, fill=_lerp(MAN, acc, k), anchor="mm")
    out = img.resize((w, h), Image.LANCZOS)
    return np.asarray(out, np.float32) / 255
