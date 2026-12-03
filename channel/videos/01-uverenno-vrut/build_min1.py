"""Пилот, первая минута (хук → знакомство → заставка канала → заставка главы 1 → начало главы).

Запуск: python3 build_min1.py  →  render/min1.mp4
"""
import sys, json, math, pathlib, subprocess, textwrap, functools
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from engine import *  # noqa
import broll

OUT = HERE / "render"
OUT.mkdir(exist_ok=True)
T = json.load(open(HERE / "audio" / "timings.json"))

# ---------------------------------------------------------------- монтажный лист
# Голос режется по естественным паузам на смысловые куски (линия, от, до — в секундах строки),
# между кусками — воздух. Так зритель успевает понять каждую мысль.
CLIPS = {  # края подрезаны до естественного вдоха (тишина ≤ 0.06 с в начале, ≤ 0.10 с в конце)
    "h1": (0, 0.00, 2.01),
    "h2": (0, 2.18, 6.20),
    "h3": (0, 6.49, 9.91),
    "h4": (0, 10.23, 14.53),
    "h5": (0, 14.83, 18.23),
    "h6": (0, 18.40, 23.03),
    "n1": (1, 0.00, 2.63),
    "i1": (2, 0.00, 3.35),
    "i2": (2, 3.43, 4.46),
    "i3": (2, 4.71, 8.44),
    "i4": (2, 8.67, 9.80),
    "i5": (2, 10.06, 12.76),
    "i6": (2, 12.82, 14.49),
    "i7": (2, 14.49, 18.16),
    "i8": (2, 18.35, 19.26),
    "i9": (2, 19.53, 22.40),
    "i10": (2, 22.69, 25.12),
    "i11": (2, 25.22, 28.37),
    "b1": (3, 0.00, 3.61),
    "b2": (3, 3.90, 7.07),
    "b3": (3, 7.27, 11.74),
    "b4": (3, 11.93, 13.09),
    "b5": (3, 13.28, 16.23),
}
# Паузы — только на стыках смысловых порций; внутри порции речь идёт сплошным потоком.
SEQ = [0.3, "h1", 0.12, "h2", 0.25, "h3", 0.12, "h4", 0.12, "h5", 0.12, "h6", 0.12, "n1",
       0.9,                                                        # ── блок: хук → знакомство
       "i1", 0.12, "i2", 0.12, "i3", 0.12, "i4", ("plan", 0.35), "i5", 0.12, "i6", 0.12, "i7", 0.12,
       "i8", 0.12, "i9", 0.12, "i10", 0.12, "i11", 0.3,
       ("sting", 4.6), ("ch1", 2.8),                               # ── блок: заставка канала, заставка главы
       "b1", 0.12, "b2", 0.12, "b3", 0.12, "b4", 0.12, "b5", 1.2]


class Cue:
    def __init__(self, s, e):
        self.s, self.e = s, e


C, PLACE, _t = {}, [], 0.0
for it in SEQ:
    if isinstance(it, (int, float)):
        _t += it
    elif isinstance(it, tuple):
        C[it[0]] = Cue(_t, _t + it[1]); _t += it[1]
    else:
        ln, a, b = CLIPS[it]
        C[it] = Cue(_t, _t + b - a); PLACE.append((it, ln, a, b, _t)); _t += b - a
END = _t
S0, L2, L3 = C["sting"].s, C["i1"].s, C["ch1"].s
STING = C["sting"].e - C["sting"].s

# ---------------------------------------------------------------- звук
SR = 44100


def tone(f, dur, decay=6.0, vol=0.3):
    t = np.arange(int(dur * SR)) / SR
    return np.sin(2 * np.pi * f * t) * np.exp(-t * decay) * vol


def noise(dur, decay=30, vol=0.2, seed=0, lp=None):
    x = np.random.default_rng(seed).standard_normal(int(dur * SR))
    if lp:
        x = np.convolve(x, np.ones(lp) / lp, "same")
    return x * np.exp(-np.arange(len(x)) / SR * decay) * vol


def build_audio(total=None, extra=None, prefix="min1", load=None, amb=None):
    """total — длина всего ролика (по умолчанию — первая минута); extra(voice, add) — досыпать голос и звуки;
    load(path) — декодер аудио в моно float."""
    n = int((total or END) * SR)
    voice = np.zeros(n)
    for name, ln, a, b, at in PLACE:
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", T[ln]["file"], "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"], cwd=HERE)
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        seg = x[int(a * SR):int(b * SR)].copy()
        r = int(0.012 * SR)
        seg[:r] *= np.linspace(0, 1, r); seg[-r:] *= np.linspace(1, 0, r)
        i = int(at * SR)
        voice[i:i + len(seg)] += seg[:n - i]
    sfx = np.zeros(n)

    def add(sig, at):
        i = int(at * SR)
        sfx[i:i + len(sig)] += sig[:max(0, n - i)]

    # гул под хуком
    DR = STAMP + 0.05
    t = np.arange(int(DR * SR)) / SR
    drone = (np.sin(2 * np.pi * 55 * t) * 0.5 + np.sin(2 * np.pi * 82.4 * t) * 0.3 +
             np.sin(2 * np.pi * 110.3 * t) * 0.12) * (0.75 + 0.25 * np.sin(2 * np.pi * t / 6))
    env = np.minimum(1, t / 2.0) * np.minimum(1, (DR - t) / 0.05)
    add(drone * env * 0.07, 0)
    # печать: щелчки клавиш
    for a, b, chars in TYPING:
        k = max(1, int(chars / 2.2))
        for j in range(k):
            add(noise(0.03, 160, 0.06, seed=j, lp=3), a + (b - a) * j / k)
    for i in range(6):
        add(tone(1400, 0.08, 40, 0.05), CASE_T[i])
    # штамп
    thud = tone(62, 0.9, 5, 0.55)
    thud[:int(0.25 * SR)] += noise(0.25, 25, 0.25, lp=12)[:int(0.25 * SR)]
    add(thud, STAMP)
    for i in range(6):
        add(noise(0.12, 30, 0.07, seed=40 + i, lp=6), STAMP + 0.12 + i * 0.27)
    # появление кубика
    ts = np.arange(int(0.25 * SR)) / SR
    add(np.sin(2 * np.pi * (300 + 900 * ts / 0.25) * ts) * np.exp(-ts * 10) * 0.18, L2 - 0.05)
    # пункты списка
    for at in LIST_T:
        add(tone(990, 0.15, 25, 0.08) + tone(1480, 0.15, 30, 0.04), at)
    add(tone(520, 0.4, 8, 0.12) + tone(780, 0.4, 9, 0.06), PUNCH)
    # заставка: свист + перезвон
    ts = np.arange(int(1.3 * SR)) / SR
    wh = np.random.default_rng(9).standard_normal(len(ts))
    wh = np.convolve(wh, np.ones(18) / 18, "same") * np.sin(np.pi * ts / 1.3) ** 2 * 0.35
    add(wh, S0 - 0.1)
    for f, d in [(880, 0), (1318.5, 0.09), (1760, 0.18)]:
        add(tone(f, 1.6, 2.5, 0.07), S0 + 0.85 + d)
    # плашка «от создателей канала ПОРОГ»
    add(tone(660, 0.25, 14, 0.07) + tone(990, 0.25, 16, 0.04), PLATE)
    # заставка главы: открывается замок этапа
    add(noise(0.06, 80, 0.10, seed=12, lp=4) + tone(2200, 0.06, 60, 0.05), UNLOCK)
    add(tone(1046.5, 0.9, 4, 0.06) + tone(1568, 0.9, 5, 0.03), UNLOCK + 0.12)
    add(tone(392, 2.2, 1.8, 0.09) + tone(587.3, 2.2, 2.0, 0.06), L3 + 0.15)
    add(np.convolve(np.random.default_rng(3).standard_normal(int(0.9 * SR)), np.ones(25) / 25, "same")
        * np.sin(np.linspace(0, np.pi, int(0.9 * SR))) ** 2 * 0.25, L3 - 0.3)
    for at in [C["b2"].s + 0.6, C["b3"].s + 1.3]:
        add(tone(990, 0.15, 25, 0.07), at)
    for at in [C["b2"].s + 2.4, C["b3"].e - 0.6]:
        add(noise(0.1, 35, 0.12, seed=77, lp=8) + tone(180, 0.1, 30, 0.2), at)
    if extra:
        extra(voice, add)
    # музыка: с появления кубика, приглушается под голос и поднимается в паузах
    import os
    mpath = pathlib.Path(os.environ.get("MUSIC", HERE / "audio" / "music-options" / "mac-easy-lemon.mp3"))
    music = np.zeros(n)
    if mpath.exists():
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(mpath), "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"])
        mtrk = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        start = int((L2 - 0.6) * SR)
        need = n - start
        xf = 2 * SR                                                    # петля с плавным стыком 2 с
        loop = mtrk.copy()
        while len(loop) < need + xf:
            ramp = np.linspace(0, 1, xf)
            loop = np.concatenate([loop[:-xf], loop[-xf:] * (1 - ramp) + mtrk[:xf] * ramp, mtrk[xf:]])
        music[start:] = loop[:need]
        hop = SR // 20
        act = np.array([np.abs(voice[i:i + hop]).max() > 0.02 for i in range(0, n, hop)], np.float32)
        act = np.convolve(act, np.ones(9) / 9, "same").clip(0, 1)           # ~0.45 с сглаживания
        gain = 0.22 - 0.13 * np.repeat(act, hop)[:n]
        fade_in = np.clip((np.arange(n) - start) / (1.5 * SR), 0, 1)
        fade_out = np.clip((n - np.arange(n)) / (1.5 * SR), 0, 1)
        music *= gain * fade_in * fade_out
    # звуки природы: время от времени, мягкие подъёмы/спады, тише под голосом
    nature = np.zeros(n)
    for path, ss, dur, at, lvl in (amb or []):
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-ss", str(ss), "-t", str(dur), "-i", str(path),
                                       "-ac", "1", "-ar", str(SR), "-af", "highpass=f=250,lowpass=f=9000",
                                       "-f", "s16le", "-"])
        x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        if not len(x):
            continue
        x = x / (np.sqrt((x ** 2).mean()) + 1e-6) * 0.05 * lvl                # одна громкость для всех записей
        m_ = len(x)
        envl = np.minimum(1, np.arange(m_) / (1.8 * SR)) * np.minimum(1, (m_ - np.arange(m_)) / (2.5 * SR))
        i = int(at * SR)
        nature[i:i + m_] += (x * envl)[:max(0, n - i)]
    if amb:
        hop = SR // 20
        act = np.array([np.abs(voice[i:i + hop]).max() > 0.02 for i in range(0, n, hop)], np.float32)
        act = np.convolve(act, np.ones(11) / 11, "same").clip(0, 1)
        nature *= 1 - 0.55 * np.repeat(act, hop)[:n]
    mix = voice * 1.0 + sfx + music + nature
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", str(SR), str(OUT / f"{prefix}_mix.wav")],
                   input=pcm.tobytes(), check=True)
    vp = (np.clip(voice, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    str(OUT / f"{prefix}_voice.wav")], input=vp.tobytes(), check=True)


# ---------------------------------------------------------------- хук: окно чата
CASES = ["Варгезе против «Чайна Саузерн»", "Шабун против «ЕгиптЭйр»", "Петерсен против «Иран Эйр»",
         "Мартинес против «Дельта Эйрлайнс»", "Наследники Дёрдена против «КЛМ»",
         "Миллер против «Юнайтед Эйрлайнс»"]
MSGS = [  # (кто, текст, начало, конец печати) — привязано к кускам голоса
    ("user", "Найди судебную практику: иски к авиакомпаниям за травмы пассажиров.", C["h3"].s + 0.3, C["h3"].e - 0.3),
    ("ai", "Вот подходящие дела:", C["h4"].s + 0.2, C["h4"].s + 0.8),
    ("user", "Дело Варгезе реальное?", C["h5"].s + 2.0, C["h5"].s + 3.2),
    ("ai", "Да, это реальное дело.", C["h6"].s + 1.4, C["h6"].s + 2.3),
    ("ai2", "Его можно найти в авторитетных юридических базах.", C["h6"].s + 2.7, C["h6"].s + 4.5),
]
CASE_T = [C["h4"].s + 0.9 + i * 0.55 for i in range(6)]
STAMP = C["n1"].s + 0.05
TYPING = [(a, b, len(s_)) for _, s_, a, b in MSGS]

CW, CH = 1160, 860
CX0, CY0 = (W - CW) // 2, (H - CH) // 2
MONO = "JetBrainsMono-Medium"


def typed(s, t, a, b):
    if t < a:
        return ""
    return s[:int(len(s) * min(1, (t - a) / max(b - a, 0.01)))]


def wrap(s, fnt, size, maxw):
    words, lines, cur = s.split(), [], ""
    f = font(fnt, size)
    for w_ in words:
        test = (cur + " " + w_).strip()
        if f.getlength(test) > maxw and cur:
            lines.append(cur)
            cur = w_
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def chat(t):
    """Окно чата как RGBA (float) для момента t."""
    ss = 1
    img = Image.new("RGBA", (CW, CH), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, CW - 1, CH - 1], 28, fill=(17, 22, 36, 245), outline=(50, 60, 84, 255), width=2)
    d.rounded_rectangle([0, 0, CW - 1, 70], 28, fill=(24, 30, 48, 255))
    d.rectangle([0, 40, CW - 1, 70], fill=(24, 30, 48, 255))
    for i, c in enumerate([(255, 95, 87), (254, 188, 46), (40, 200, 64)]):
        d.ellipse([28 + i * 30, 27, 44 + i * 30, 43], fill=c)
    d.text((140, 35), "ChatGPT", font=font("Manrope-Bold", 34), fill=WHITE, anchor="lm")
    body = Image.new("RGBA", (CW, 2400), (0, 0, 0, 0))
    bd = ImageDraw.Draw(body)
    y = 28
    fs, lh = 33, 47
    case_rows = []
    for who, s, a, b in MSGS:
        if t < a and who != "ai":
            continue
        if who == "ai" and t < a:
            break
        txt = typed(s, t, a, b)
        if who == "user":
            lines = wrap(s, MONO, fs, 700)
            shown, left = [], len(txt)
            for ln in lines:
                shown.append(ln[:max(0, left)])
                left -= len(ln) + 1
            bw = max(font(MONO, fs).getlength(l) for l in lines) + 48
            bh = len(lines) * lh + 30
            x = CW - 40 - bw
            bd.rounded_rectangle([x, y, x + bw, y + bh], 22, fill=(46, 40, 92, 255))
            for i, ln in enumerate(shown):
                bd.text((x + 24, y + 15 + i * lh), ln, font=font(MONO, fs), fill=WHITE)
            y += bh + 26
        else:
            if who in ("ai", ):
                bd.ellipse([40, y + 2, 80, y + 42], fill=(60, 70, 96, 255))
                bd.text((60, y + 22), "ИИ", font=font("Manrope-Bold", 17), fill=WHITE, anchor="mm")
            lines = wrap(s, MONO, fs, 900)
            left = len(txt)
            for ln in lines:
                bd.text((104, y + 6), ln[:max(0, left)], font=font(MONO, fs), fill=(225, 232, 240))
                left -= len(ln) + 1
                y += lh
            if s.startswith("Вот"):
                for i, cs in enumerate(CASES):
                    if t < CASE_T[i]:
                        break
                    k = ease_out((t - CASE_T[i]) / 0.25)
                    red = t > STAMP + 0.12 + i * 0.27
                    col = RED if red else (150, 236, 220)
                    bd.text((104 + int((1 - k) * 20), y + 4), f"{i + 1}. {cs}", font=font(MONO, fs - 1), fill=col)
                    if red:
                        kk = ease_out((t - STAMP - 0.12 - i * 0.27) / 0.2)
                        lw = font(MONO, fs - 1).getlength(f"{i + 1}. {cs}")
                        bd.line([104, y + 22, 104 + lw * kk, y + 22], fill=RED, width=4)
                    case_rows.append(y)
                    y += lh
                y += 4
            y += 26 if who != "ai" or not s.startswith("Вот") else 22
    scroll = max(0, y - (CH - 72) + 20)
    view = np.asarray(body.crop((0, int(scroll), CW, int(scroll) + CH - 72))).copy()
    fade = np.clip(np.arange(view.shape[0]) / 60.0, 0, 1)          # мягкий край под шапкой
    view[..., 3] = (view[..., 3] * fade[:, None]).astype(np.uint8)
    img.alpha_composite(Image.fromarray(view), (0, 72))
    return np.asarray(img, np.float32) / 255


def stamp_layer():
    txt = "НЕ СУЩЕСТВУЕТ"
    f = font("Unbounded-Black", 104)
    tw, th = text_size(txt, "Unbounded-Black", 104)
    pad = 46
    img = Image.new("RGBA", (tw + pad * 2 + 40, th + pad * 2 + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([20, 20, img.width - 20, img.height - 20], 26, outline=RED + (255,), width=12)
    l, t_, r, b = f.getbbox(txt)
    d.text((20 + pad - l, 20 + pad - t_), txt, font=f, fill=RED + (255,))
    # потёртость штампа
    a = np.asarray(img).copy()
    rnd = np.random.default_rng(5)
    holes = rnd.random(a.shape[:2]) < 0.06
    a[..., 3] = np.where(holes, a[..., 3] * 0.35, a[..., 3]).astype(np.uint8)
    img = Image.fromarray(a).rotate(9, resample=Image.BICUBIC, expand=True)
    return np.asarray(img, np.float32) / 255


STAMP_IMG = None


# ---------------------------------------------------------------- кубик
M = Mascot()
ENV = None


def voice_at(t):
    i = int(t * FPS)
    return float(ENV[i]) if ENV is not None and 0 <= i < len(ENV) else 0.0


def emotion_track(t, track):
    """track: [(время, эмоция)], плавный переход 0.35 с."""
    cur, prev, since = track[0][1], track[0][1], -9
    for at, e in track:
        if t >= at:
            prev, cur, since = cur, e, at
    return prev, cur, min(1, (t - since) / 0.35)


E2 = [(0, "surprised"), (C["i1"].s + 1.9, "guilty"), (C["i2"].e, "neutral"), (C["i3"].s + 1.0, "sly"),
      (C["i5"].s, "neutral"), (C["i6"].s, "determined"), (C["i7"].s, "sly"), (C["i8"].s, "surprised"),
      (C["i9"].s, "guilty"), (C["i9"].s + 2.1, "happy"), (C["i10"].s, "think"), (C["i11"].s, "sly")]
E3 = [(0, "neutral"), (C["b3"].s, "think"), (C["b4"].s, "determined"), (C["b5"].s, "think")]

LIST = [("почему мы врём", C["i5"].s), ("ловлю на этом себя", C["i6"].s),
        ("5 приёмов, как нас поймать", C["i7"].s)]
LIST_T = [x[1] for x in LIST] + [C["i8"].s, C["plan"].s]
PUNCH = C["i4"].s


def mascot_frame(frame, t, cx, cy, size, track, k=1.0, appear=None):
    a, b, kk = emotion_track(t, track)
    img = M.render(a, b, kk, blink=blink_at(t), voice=voice_at(t))
    sc = 1.0
    if appear is not None:
        sc = back_out((t - appear) / 0.45, 2.2)
        if sc <= 0.01:
            return
    place_mascot(frame, img, cx, cy, int(size * sc), t, k=k, bbox=M.bbox)


def logo(frame, cx, cy, size, k=1.0, glow=14):
    wa, _ = text_size("ИИ", "Unbounded-Black", size)
    wb, h = text_size("нсайд", "Unbounded-Black", size)
    x = cx - (wa + wb + size * 0.04) / 2
    put_text(frame, "ИИ", x, cy, "Unbounded-Black", size, TEAL, k, "lm", glow=glow)
    put_text(frame, "нсайд", x + wa + size * 0.04, cy, "Unbounded-Black", size, WHITE, k, "lm")


# ---------------------------------------------------------------- блок 1: шкаф и база
def db_icon(frame, cx, cy, k, cross):
    img = Image.new("RGBA", (360, 400), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    for i in range(3):
        y = 60 + i * 100
        d.rectangle([40, y, 320, y + 90], fill=(24, 30, 48, 255))
        d.ellipse([40, y + 60, 320, y + 120], fill=(24, 30, 48, 255), outline=TEAL + (255,), width=5)
    d.ellipse([40, 30, 320, 90], fill=(30, 38, 60, 255), outline=TEAL + (255,), width=5)
    d.line([40, 60, 40, 330], fill=TEAL + (255,), width=5)
    d.line([320, 60, 320, 330], fill=TEAL + (255,), width=5)
    arr = np.asarray(img, np.float32) / 255
    over(frame, arr, int(cx - 180), int(cy - 200), k)
    put_text(frame, "база данных", cx, cy + 230, "Manrope-Bold", 40, MUTED, k, "mt")
    if cross > 0:
        cross_mark(frame, cx, cy + 20, 220, cross * k)


def cross_mark(frame, cx, cy, r, k):
    img = Image.new("RGBA", (r * 2 + 40, r * 2 + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    p = ease_out(min(1, k * 1.0))
    c = r + 20
    d.line([c - r, c - r, c - r + 2 * r * min(1, p * 2), c - r + 2 * r * min(1, p * 2)], fill=RED + (255,), width=22)
    if p > 0.5:
        q = (p - 0.5) * 2
        d.line([c + r, c - r, c + r - 2 * r * q, c - r + 2 * r * q], fill=RED + (255,), width=22)
    over(frame, np.asarray(img, np.float32) / 255, cx - c, cy - c, min(1, k * 3))


def drawer(frame, cx, cy, k, card_k, cross):
    img = Image.new("RGBA", (760, 520), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([60, 240, 700, 500], 26, fill=(24, 30, 48, 255), outline=(70, 84, 116, 255), width=4)
    d.rounded_rectangle([300, 330, 460, 370], 14, fill=(50, 60, 84, 255))
    arr = np.asarray(img, np.float32) / 255
    over(frame, arr, int(cx - 380), int(cy - 260), k)
    if card_k > 0:
        cy2 = cy - 60 - 120 * ease_out(card_k)
        card = rrect((640, 200), 18, (242, 244, 248, 255))
        over(frame, card, int(cx - 320), int(cy2 - 100), k * min(1, card_k * 3))
        put_text(frame, "Париж – столица Франции", cx, cy2, "Manrope-Bold", 46, (20, 26, 40), k * min(1, card_k * 3), "mm")
        put_text(frame, "карточка № 74 211", cx - 290, cy2 - 78, MONO, 22, (120, 130, 150),
                 k * min(1, card_k * 3), "lt")
    put_text(frame, "шкаф с фактами", cx, cy + 270, "Manrope-Bold", 40, MUTED, k, "mt")
    if cross > 0:
        cross_mark(frame, cx, cy - 40, 230, cross * k)


# ---------------------------------------------------------------- типографика: только три стиля
# ПОДПИСЬ — капс, Manrope Bold 34; ТЕКСТ — с заглавной, Manrope Bold 48; ЗАГОЛОВОК — Unbounded Black 80.
# (Моноширинный — только «экранный» текст: чат и строка-промпт.)
def label(f, s, x, y, k=1.0, col=TEAL, anchor="mm"):
    put_text(f, s.upper(), x, y, "Manrope-Bold", 34, col, k, anchor)


def text(f, s, x, y, k=1.0, col=WHITE, anchor="mm", glow=0):
    put_text(f, s, x, y, "Manrope-Bold", 48, col, k, anchor, glow=glow) if glow else \
        put_text(f, s, x, y, "Manrope-Bold", 48, col, k, anchor)


def title(f, s, x, y, k=1.0, col=WHITE, anchor="mm", glow=0, scale=1.0):
    sz = max(8, int(80 * scale))
    put_text(f, s, x, y, "Unbounded-Black", sz, col, k, anchor, glow=glow) if glow else \
        put_text(f, s, x, y, "Unbounded-Black", sz, col, k, anchor)


LIGHT = (205, 212, 226)

# ---------------------------------------------------------------- кадр
# Правило моушена: каждый элемент уходит тем же движением, каким пришёл (сдвиг/масштаб × (1 - k)),
# поэтому всё строится на win() — симметричный вход и выход.
ASSETS = HERE / "assets"   # то, что «показываем», — фото с Викисклада (см. assets/CREDITS.md)
BTRACK = [  # (фото, начало, конец, параметры)
    ("courthouse-sdny.jpg", C["h1"].s - 0.3, C["h3"].s + 0.3,
     dict(blur=0.6, bright=0.62, sat=0.7, zoom=0.10, pan=(0.0, -0.04), focus=(0.5, 0.55))),
    ("courthouse-sdny.jpg", C["h3"].s - 0.4, C["n1"].e + 1.0,       # то же здание, размыто за чатом
     dict(blur=5.0, bright=0.7, sat=0.75, zoom=0.12, pan=(0.05, 0.0), focus=(0.4, 0.4))),
    ("servers-wmf.jpg", C["b2"].s - 0.3, C["b3"].s + 0.2,           # «я не лезу в базу данных»
     dict(blur=0.8, bright=0.55, sat=0.6, zoom=0.10, pan=(0.04, 0.0), focus=(0.45, 0.5))),
    ("card-catalog.jpg", C["b3"].s - 0.2, C["b4"].s + 0.2,          # «шкаф с карточками»
     dict(blur=0.8, bright=0.6, sat=0.75, zoom=0.10, pan=(-0.03, -0.02), focus=(0.55, 0.5))),
    ("paris-eiffel.jpg", C["b4"].s - 0.2, END + 1,
     dict(blur=1.0, bright=0.5, sat=0.65, zoom=0.08, pan=(0.03, 0.0), focus=(0.5, 0.45))),
]
BROLL_CREDITS = []
PLATE = C["sting"].s + 2.2          # сноска «*от создателей канала ПОРОГ»
UNLOCK = C["ch1"].s + 0.7           # открывается этап 1
CH1_LEN = 88.0                      # длина главы 1 целиком (для линии-таймера; уточнится при полной сборке)


def prepare_broll():
    pass


_STATIC = None


def static_bg():
    """Статичный фон для сцен с кубиком: глубокий синий, мягкие пятна света, тонкая сеть по краям."""
    global _STATIC
    if _STATIC is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        f = np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32) / 255
        top = np.array((16, 24, 46), np.float32) / 255
        f = f + (top - f) * np.clip(1 - yy / H, 0, 1)[..., None] * 0.9

        def glow(cx, cy, rx, ry, col, a):
            r = ((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2
            return np.exp(-r)[..., None] * np.array(col, np.float32) / 255 * a
        f = f + glow(SPLIT_L, CY + 40, 560, 420, TEAL, 0.10) + glow(W - 260, 120, 700, 420, VIOLET, 0.10)
        f = f + glow(W * 0.62, H + 80, 900, 300, TEAL, 0.05)
        f = 1 - (1 - f) * (1 - background(net_only=True) * 0.7)
        f = f * broll.vignette(0.45)
        grain = np.random.default_rng(7).normal(0, 0.006, (H, W, 1)).astype(np.float32)
        _STATIC = np.clip(f + grain, 0, 1)
    return _STATIC


def bg_at(t, net=False):
    """Фон кадра: в хуке — фото, в сценах с кубиком — статичный фон; фото проявляется поверх плавно."""
    f = static_bg().copy() if net else np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32) / 255
    for name, a, b, prm in BTRACK:
        k = win(t, a, b, 0.6)
        if k > 0:
            fr = broll.photo(ASSETS / name, t - a, dur=b - a, **prm) * broll.vignette()
            f = f * (1 - k) + fr * k
    return f


# ---------------------------------------------------------------- квест: этапы ролика
STAGES = ["Почему мы врём", "Ловлю на этом себя", "5 приёмов, как нас поймать"]


@functools.lru_cache(64)
def lock_icon(size, open_q, col):
    """Замок; open_q 0..10 — насколько поднята дужка (кешируем по шагам)."""
    o = open_q / 10
    ss = 3
    S = size * ss
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = tuple(col) + (255,)
    bw, bh = S * 0.62, S * 0.42
    bx, by = (S - bw) / 2, S * 0.48
    lift = S * 0.16 * o
    sw = S * 0.40
    sx = (S - sw) / 2 + S * 0.12 * o
    d.arc([sx, by - sw * 0.75 - lift, sx + sw, by + sw * 0.25 - lift], 180, 360, fill=c, width=int(S * 0.08))
    d.line([sx + S * 0.04, by - sw * 0.25 - lift, sx + S * 0.04, by - lift + S * 0.02], fill=c, width=int(S * 0.08))
    if o < 0.5:
        d.line([sx + sw - S * 0.04, by - sw * 0.25 - lift, sx + sw - S * 0.04, by], fill=c, width=int(S * 0.08))
    d.rounded_rectangle([bx, by, bx + bw, by + bh], int(S * 0.08), fill=c)
    d.ellipse([S / 2 - S * 0.05, by + bh * 0.35, S / 2 + S * 0.05, by + bh * 0.35 + S * 0.10], fill=(11, 15, 26, 255))
    img = img.resize((size, size), Image.LANCZOS)
    return np.asarray(img, np.float32) / 255


def stage_card(f, x, y, w, h, i, reveal, unlock, k, dx=0.0):
    """Карточка этапа: закрыта (замок, название скрыто) → название проявляется → замок открывается."""
    if k <= 0:
        return
    x = int(x + dx)
    edge = tuple(int(a + (b - a) * unlock) for a, b in zip((60, 72, 100), TEAL))
    over(f, rrect((w, h), 24, (22, 28, 46, 235), edge + (255,), 2 + int(2 * unlock)), x, int(y - h / 2), k)
    cxx = x + 64
    over(f, rrect((80, 80), 40, tuple(int(c * (0.25 + 0.75 * unlock)) for c in TEAL) + (255,)), cxx - 40, y - 40, k)
    li = lock_icon(50, int(round(unlock * 10)), BG if unlock > 0.5 else (200, 210, 225))
    over(f, li, cxx - 25, y - 27, k)
    if reveal < 1:     # скрытое название: «замазанные» полосы
        bx = x + 132
        for bwid in (200, 130, 240):
            over(f, rrect((bwid, 34), 17, (70, 80, 106, 255)), bx, y - 17, k * (1 - reveal))
            bx += bwid + 18
    if reveal > 0:
        text(f, STAGES[i], x + 132 + 16 * (1 - reveal), y, k * reveal, WHITE, "lm")


def stage_row(f, t, cx, cy, opened, unlock_at, k):
    """Полоса прогресса квеста (в заставках глав): 3 замка, текущий открывается."""
    for i in range(3):
        u = 1.0 if i < opened else (ease((t - unlock_at) / 0.5) if i == opened else 0.0)
        x = cx + (i - 1) * 130
        col = tuple(int(c * (0.25 + 0.75 * u)) for c in TEAL)
        pop = 1 + 0.18 * math.sin(math.pi * min(1, max(0, (t - unlock_at) / 0.5))) if i == opened else 1
        sz = int(80 * pop)
        over(f, rrect((sz, sz), sz // 2, col + (255,), (70, 84, 116, 255) if u < 0.5 else None, 2), int(x - sz / 2),
             int(cy - sz / 2), k)
        li = lock_icon(48, int(round(u * 10)), BG if u > 0.5 else (170, 180, 200))
        over(f, li, int(x - 24), int(cy - 26), k)
        if i < 2:
            lw = 130 - 80
            over(f, rrect((lw - 16, 4), 2, (TEAL if i < opened else (60, 72, 100)) + (255,)), int(x + 48), int(cy - 2), k)


CHAPTER = ("1", "Я не ищу ответ", "Я его дописываю")


def chapter_card(f, t, cue, end, num, line1, line2, opened):
    """Заставка главы: прогресс квеста (открывается этап), номер, название. Уходит тем же движением."""
    k = win(t, cue.s + 0.05, end, 0.45)
    if not k:
        return
    stage_row(f, t, CX, CY - 250, opened, UNLOCK if num == "1" else cue.s + 0.7, k)
    dy = 24 * (1 - k)
    label(f, f"Глава {num}", CX, CY - 130 + dy, k)
    lw = int(160 * k)
    over(f, rrect((max(lw, 2), 4), 2, (34, 227, 196, 255)), CX - lw // 2, int(CY - 92 + dy), k)
    k1 = min(k, ease((t - cue.s - 0.35) / 0.45))
    k2 = min(k, ease((t - cue.s - 0.75) / 0.45))
    title(f, line1, CX, CY + 10 + 30 * (1 - k1), k1)
    title(f, line2, CX, CY + 120 + 30 * (1 - k2), k2, TEAL, glow=10)


def chapter_hud(f, t, since, num, name, length):
    """Метка главы слева сверху + линия-таймер главы внизу: видно, сколько осталось до конца блока."""
    k = ease((t - since) / 0.5)
    if k <= 0:
        return
    dx = -20 * (1 - k)
    over(f, rrect((56, 56), 28, (34, 227, 196, 255)), int(MARGIN + dx), 64, k)
    put_text(f, num, MARGIN + 28 + dx, 92, "Unbounded-Black", 26, BG, k, "mm")
    label(f, name, MARGIN + 76 + dx, 92, k, LIGHT, "lm")
    # линия-таймер: тонкая дорожка на всю ширину сетки, заполняется к концу главы
    y = H - 64
    full = W - 2 * MARGIN
    p = min(1.0, max(0.0, (t - since) / length))
    over(f, rrect((full, 6), 3, (255, 255, 255, 40)), MARGIN, y - 3, k)
    fw = int(full * p)
    if fw > 6:
        over(f, rrect((fw, 6), 3, (34, 227, 196, 255)), MARGIN, y - 3, k)
    dot = rrect((18, 18), 9, (34, 227, 196, 255))
    over(f, dot, int(MARGIN + fw - 9), y - 9, k)


_AVA = None


def porog_footnote(f, t, logo_right, logo_top, k):
    """Вишенка на торте: «автограф» в правом нижнем углу — подпись и аватарка ПОРОГ.
    Въезжает справа и тем же движением уезжает."""
    global _AVA
    if k <= 0:
        return
    if _AVA is None:
        S = 96 * 3
        a = Image.open(ASSETS / "porog-avatar.png").convert("RGBA").resize((S - 36, S - 36), Image.LANCZOS)
        m = Image.new("L", a.size, 0)
        ImageDraw.Draw(m).ellipse([0, 0, a.size[0] - 1, a.size[1] - 1], fill=255)
        a.putalpha(m)
        ring = Image.new("RGBA", (S, S), (0, 0, 0, 0))                 # чёрное полупрозрачное кольцо
        ImageDraw.Draw(ring).ellipse([0, 0, S - 1, S - 1], fill=(0, 0, 0, 150))
        ring.alpha_composite(a, (18, 18))
        _AVA = np.asarray(ring.resize((96, 96), Image.LANCZOS), np.float32) / 255
    dx = 40 * (1 - k)
    xr, yb = W - MARGIN + dx, H - 120
    over(f, _AVA, int(xr - 96), yb - 48, k)
    label(f, "От создателей", xr - 120, yb - 20, k, LIGHT, "rm")
    put_text(f, "ПОРОГ", xr - 120, yb + 24, "Unbounded-Black", 40, RED, k, "rm")


def full_photo_scene(f, t, cue, k, lbl, cross_at, card=None):
    """Полноэкранное фото (без кубика): подпись по центру, потом красный крест «это не так»."""
    if k <= 0:
        return
    dy = 30 * (1 - k)
    if card:
        kc = min(k, ease((t - card[1]) / 0.5))
        ch = rrect((780, 150), 20, (242, 244, 248, 255))
        yy = CY + 40 + 60 * (1 - kc) + dy
        over(f, ch, CX - 390, int(yy - 75), kc)
        text(f, card[0], CX, yy, kc, (20, 26, 40))
    ly = CY - 160 if card else CY
    w, _ = text_size(lbl.upper(), "Manrope-Bold", 34)
    over(f, rrect((int(w + 64), 68), 34, (11, 15, 26, 220), (34, 227, 196, 255), 2), int(CX - w / 2 - 32),
         int(ly - 34 + dy), k)
    label(f, lbl, CX, ly + dy, k)
    if t > cross_at:      # крест — по центру того, что отрицаем (подпись или карточка)
        cross_mark(f, CX, int(CY + 40 if card else CY), 150, min(1, (t - cross_at) / 0.35) * k)


def make_frame(t):
    """Сетка: центр кадра (CX, CY) или раскладка «маскот слева (SPLIT_L) + колонка справа (SPLIT_X..)»."""
    global STAMP_IMG
    if t < L2:
        # хук: фото здания суда; текст и чат по центру
        f = bg_at(t)
        t1, t2, t3 = C["h1"].s, C["h2"].s, C["h3"].s
        up = ease((t - t2) / 0.6)
        kl = win(t, t1, t3 - 0.1, 0.5)
        label(f, "Нью-Йорк, весна 2023", CX, CY - 20 * (1 - kl) * (1 - up) - 120 * up, kl, LIGHT)
        kn = win(t, t2 + 0.1, t3 - 0.1, 0.45)
        title(f, "Стивен Шварц", CX, CY - 10 + 24 * (1 - kn), kn)
        text(f, "Адвокат готовит документ для федерального суда", CX, CY + 90 + 24 * (1 - kn), kn, LIGHT)
        if t >= t3:
            kc = win(t, t3, C["n1"].e + 0.9, 0.5)              # пришёл снизу — снизу и уходит
            dy = int((1 - kc) * 60)
            label(f, "Реконструкция по материалам дела", CX, CY0 - 40 + dy, kc, MUTED)
            over(f, chat(t), CX0, CY0 + dy, kc)
            if t >= STAMP:
                if STAMP_IMG is None:
                    STAMP_IMG = stamp_layer()
                s = 1 + 0.6 * (1 - ease_out((t - STAMP) / 0.18))
                im = STAMP_IMG if s == 1 else cv2.resize(STAMP_IMG, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR)
                over(f, im, int(CX - im.shape[1] / 2), int(CY - im.shape[0] / 2) + dy, min(1, (t - STAMP) / 0.08) * kc)
            if STAMP <= t < STAMP + 0.25:
                sh = int(14 * (1 - (t - STAMP) / 0.25) * math.sin(t * 90))
                f = np.roll(f, sh, axis=1)
        return f
    f = bg_at(t, net=True)
    if t < S0:
        # знакомство: кубик по центру с логотипом → раскладка «кубик + колонка»
        mv0 = C["i3"].s
        move = ease((t - mv0) / 0.9)
        cx = CX + (SPLIT_L - CX) * move
        cy = (CY - 70) + 70 * move
        size = int(600 - 80 * move)
        mascot_frame(f, t, cx, cy, size, E2, 1.0, appear=L2 - 0.05)
        kl = win(t, C["i1"].s + 0.6, mv0 - 0.05, 0.35)
        logo(f, CX, CY + 290 + 20 * (1 - kl), 76, kl)
        kt = win(t, C["i1"].s + 1.9, mv0 - 0.05, 0.35)
        text(f, "И я тоже нейросеть", CX, CY + 375 + 20 * (1 - kt), kt, LIGHT)
        # «сдам своих»: вырастает и так же сжимается
        kp = win(t, PUNCH, C["plan"].s + 0.1, 0.25)
        if kp:
            sc = back_out(min(1, (t - PUNCH) / 0.3), 2.5) if t < PUNCH + 0.3 else 0.6 + 0.4 * kp
            title(f, "СДАМ СВОИХ", SPLIT_X, CY, kp, YELLOW, "lm", glow=16, scale=1.15 * sc)
        # квест: три закрытых этапа, названия открываются по мере рассказа
        rows_end = C["i10"].s - 0.1
        kh = win(t, C["plan"].s + 0.15, rows_end, 0.35)
        label(f, "В этом ролике · 3 этапа", SPLIT_X + 24 * (1 - kh), CY - 250, kh, TEAL, "lm")
        for i, (_, at) in enumerate(LIST):
            k = win(t, C["plan"].s + 0.25 + i * 0.12, rows_end - (2 - i) * 0.08, 0.35)
            if not k:
                continue
            rv = ease((t - at) / 0.4)
            stage_card(f, SPLIT_X, CY - 140 + i * 150, SPLIT_W, 128, i, rv, 0.0, k, dx=40 * (1 - k))
        # продолжение истории Шварца
        kg = win(t, C["i10"].s + 0.1, S0 - 0.15, 0.4)
        if kg:
            dx = 40 * (1 - kg)
            over(f, rrect((SPLIT_W, 128), 24, (24, 30, 48, 235), (70, 84, 116, 255), 2), int(SPLIT_X + dx), CY - 104, kg)
            text(f, "Дело Варгезе реальное?", SPLIT_X + 44 + dx, CY - 40, kg, WHITE, "lm")
            k2 = win(t, C["i11"].s, S0 - 0.15, 0.35)
            text(f, "Чем всё закончилось — дальше", SPLIT_X + 40 * (1 - k2), CY + 90, k2, MUTED, "lm")
        return f
    if t < L3:
        # заставка канала: кубик плавно выходит из левой колонки в центр, уменьшается и «улетает внутрь»,
        # камера ныряет за ним; затем логотип и сноска ПОРОГ; всё уходит обратным движением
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
            place_mascot(f, img, cx, cy, size, t, k=km, shadow=False, bbox=M.bbox)
        lo_end = L3 - 0.1
        kl = win(t, S0 + 0.95, lo_end, 0.45)
        lsz = int(150 * (0.92 + 0.08 * kl))
        logo(f, CX, CY - 40 - 20 * (1 - kl), lsz, kl, glow=22)
        k2 = win(t, S0 + 1.25, lo_end - 0.05, 0.4)
        text(f, "Нейросети изнутри — без хайпа и воды", CX, CY + 80 + 20 * (1 - k2), k2, LIGHT)
        wa, _ = text_size("ИИ", "Unbounded-Black", lsz)
        wb, lh = text_size("нсайд", "Unbounded-Black", lsz)
        porog_footnote(f, t, CX + (wa + wb + lsz * 0.04) / 2, CY - 40 - lh / 2, win(t, PLATE, lo_end - 0.1, 0.35))
        return f
    # глава 1: заставка с прогрессом квеста, потом блоки — то кубик, то полноэкранные фото
    ch_end = C["b1"].s - 0.1
    chapter_card(f, t, C["ch1"], ch_end, *CHAPTER, opened=0)
    # кубик: въезжает слева; на фото-блоках уезжает влево и возвращается тем же путём
    km = min(ease((t - (C["b1"].s - 0.2)) / 0.6), 1 - win(t, C["b2"].s - 0.3, C["b4"].s + 0.35, 0.5))
    if km > 0:
        mascot_frame(f, t, SPLIT_L - 200 * (1 - km), CY, 520, E3, km)
    k = win(t, C["b1"].s + 0.2, C["b2"].s - 0.1, 0.3)
    title(f, "Главный секрет", SPLIT_R, CY + 24 * (1 - k), k)
    # «я не лезу в базу данных» — настоящая серверная
    full_photo_scene(f, t, C["b2"], win(t, C["b2"].s, C["b3"].s - 0.1, 0.35), "База данных", C["b2"].s + 2.0)
    # «нет шкафа с карточками» — настоящий библиотечный каталог
    full_photo_scene(f, t, C["b3"], win(t, C["b3"].s, C["b4"].s - 0.1, 0.35), "Шкаф с карточками",
                     C["b3"].e - 1.2, card=("Париж — столица Франции", C["b3"].s + 1.4))
    kg = win(t, C["b4"].s, END + 1, 0.3)
    if kg:
        label(f, "Я делаю другое", SPLIT_R, CY - 130 + 24 * (1 - kg), kg, TEAL)
        kq = win(t, C["b5"].s, END + 1, 0.3)
        s = "Столица Франции –"
        tw, th = text_size(s, MONO, 72)
        x = SPLIT_R - (tw + 54) / 2
        put_text(f, s, x, CY + 24 * (1 - kq), MONO, 72, WHITE, kq, "lm")
        if (t * 2) % 2 < 1.2:
            over(f, rrect((30, 84), 4, (34, 227, 196, 255)), int(x + tw + 24), int(CY - 42 + 24 * (1 - kq)), kq)
        text(f, "Какое слово будет следующим?", SPLIT_R, CY + 130 + 24 * (1 - kq), kq, TEAL)
    chapter_hud(f, t, C["b1"].s - 0.1, CHAPTER[0], f"{CHAPTER[1]}. {CHAPTER[2]}", CH1_LEN)
    return f


if __name__ == "__main__":
    import time
    prepare_broll()
    build_audio()
    ENV = envelope(OUT / "min1_voice.wav")
    if len(sys.argv) > 1 and sys.argv[1] == "stills":
        for tt in map(float, sys.argv[2:]):
            Image.fromarray((np.clip(make_frame(tt), 0, 1) * 255).astype(np.uint8)).save(OUT / f"still_{tt:05.1f}.jpg",
                                                                                      quality=88)
        sys.exit()
    t0 = time.time()
    render(make_frame, END, OUT / "min1.mp4", audio=OUT / "min1_mix.wav", workers=4)
    print("готово за", round(time.time() - t0), "с; длительность", round(END, 1))
