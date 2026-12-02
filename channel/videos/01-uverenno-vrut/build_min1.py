"""Пилот, первая минута (хук → знакомство → заставка канала → заставка главы 1 → начало главы).

Запуск: python3 build_min1.py  →  render/min1.mp4
"""
import sys, json, math, pathlib, subprocess, textwrap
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
CLIPS = {
    "h1": (0, 0.00, 2.09), "h2": (0, 2.09, 6.25), "h3": (0, 6.25, 10.05), "h4": (0, 10.05, 14.66),
    "h5": (0, 14.66, 18.30), "h6": (0, 18.30, 23.12),
    "n1": (1, 0.00, 2.72),
    "i1": (2, 0.00, 3.37), "i2": (2, 3.37, 4.56), "i3": (2, 4.56, 8.56), "i4": (2, 8.56, 9.92),
    "i5": (2, 9.92, 12.77), "i6": (2, 12.77, 14.49), "i7": (2, 14.49, 18.22), "i8": (2, 18.22, 19.37),
    "i9": (2, 19.37, 22.52), "i10": (2, 22.52, 25.14), "i11": (2, 25.14, 28.50),
    "b1": (3, 0.00, 3.74), "b2": (3, 3.74, 7.21), "b3": (3, 7.21, 11.83), "b4": (3, 11.83, 13.17),
    "b5": (3, 13.17, 16.33),
}
SEQ = [0.3, "h1", 0.5, "h2", 0.6, "h3", 0.3, "h4", 0.8, "h5", 0.4, "h6", 1.0, "n1", 1.6,
       "i1", 0.5, "i2", 0.6, "i3", 0.15, "i4", 1.3, ("plan", 1.4), "i5", 0.5, "i6", 0.5, "i7", 0.6,
       "i8", 0.4, "i9", 0.9, "i10", 0.3, "i11", 0.8, ("sting", 3.0), ("ch1", 3.2),
       "b1", 0.5, "b2", 0.6, "b3", 0.6, "b4", 0.25, "b5", 1.8]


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


def build_audio():
    n = int(END * SR)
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
    # заставка главы
    add(tone(392, 2.2, 1.8, 0.09) + tone(587.3, 2.2, 2.0, 0.06), L3 + 0.15)
    add(np.convolve(np.random.default_rng(3).standard_normal(int(0.9 * SR)), np.ones(25) / 25, "same")
        * np.sin(np.linspace(0, np.pi, int(0.9 * SR))) ** 2 * 0.25, L3 - 0.3)
    for at in [C["b2"].s + 0.6, C["b3"].s + 1.3]:
        add(tone(990, 0.15, 25, 0.07), at)
    for at in [C["b2"].s + 2.4, C["b3"].e - 0.6]:
        add(noise(0.1, 35, 0.12, seed=77, lp=8) + tone(180, 0.1, 30, 0.2), at)
    # музыка: с появления кубика, приглушается под голос и поднимается в паузах
    import os
    mpath = pathlib.Path(os.environ.get("MUSIC", HERE / "audio" / "music.mp3"))
    music = np.zeros(n)
    if mpath.exists():
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(mpath), "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"])
        mtrk = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        start = int((L2 - 0.6) * SR)
        need = n - start
        reps = int(np.ceil(need / len(mtrk))) + 1
        music[start:] = np.tile(mtrk, reps)[:need]
        hop = SR // 20
        act = np.array([np.abs(voice[i:i + hop]).max() > 0.02 for i in range(0, n, hop)], np.float32)
        act = np.convolve(act, np.ones(9) / 9, "same").clip(0, 1)           # ~0.45 с сглаживания
        gain = 0.30 - 0.17 * np.repeat(act, hop)[:n]
        fade_in = np.clip((np.arange(n) - start) / (1.5 * SR), 0, 1)
        fade_out = np.clip((n - np.arange(n)) / (1.5 * SR), 0, 1)
        music *= gain * fade_in * fade_out
    mix = voice * 1.0 + sfx + music
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    wav = OUT / "min1_mix_raw.wav"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    "-af", "loudnorm=I=-15:TP=-1.5:LRA=11", "-ar", str(SR), str(OUT / "min1_mix.wav")],
                   input=pcm.tobytes(), check=True)
    vp = (np.clip(voice, -1, 1) * 32767).astype(np.int16)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
                    str(OUT / "min1_voice.wav")], input=vp.tobytes(), check=True)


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
    d.text((140, 20), "ChatGPT", font=font("Manrope-Bold", 28), fill=WHITE)
    d.text((CW - 28, 24), "реконструкция по материалам дела", font=font("Manrope-Medium", 22),
           fill=MUTED, anchor="ra")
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


# ---------------------------------------------------------------- кадр
# ---------------------------------------------------------------- живые фоны (Pexels, размыты и тонированы)
BROLL_DIR = pathlib.Path("/tmp/claude-0/-home-user-nose-bot/dac26346-182f-5f4f-a242-22f76b8f7678/scratchpad/broll")
BROLL_SRC = {  # стоки только как размытый фон: имя: (файл, с какой секунды, сколько секунд)
    "particles": ("particles.mp4", 20, 60),
}
ASSETS = HERE / "assets"   # то, что «показываем», — фото с Викисклада (см. assets/CREDITS.md)
BTRACK = [  # (источник, начало, конец, параметры); "wiki:файл" — фото
    ("wiki:courthouse-sdny.jpg", C["h1"].s - 0.3, C["h3"].s + 0.3,
     dict(blur=0.6, bright=0.62, sat=0.7, zoom=0.10, pan=(0.0, -0.04), focus=(0.5, 0.55))),
    ("wiki:courthouse-sdny.jpg", C["h3"].s - 0.4, C["n1"].e + 1.4,       # то же здание, но размыто за чатом
     dict(blur=5.0, bright=0.7, sat=0.75, zoom=0.12, pan=(0.05, 0.0), focus=(0.4, 0.4))),
    ("particles", L2 - 0.4, C["b4"].s + 0.3, dict(blur=1.0, bright=0.55, speed=0.35, sat=0.8,
                                                  tint=(0.45, 0.85, 1.0), zoom=0.0)),
    ("wiki:paris-eiffel.jpg", C["b4"].s - 0.2, END + 1,
     dict(blur=1.0, bright=0.5, sat=0.65, zoom=0.08, pan=(0.03, 0.0), focus=(0.5, 0.45))),
]
BROLL_CREDITS = [
    "StefWithAnF – https://www.pexels.com/video/close-up-of-falling-glitters-in-liquid-3967095/",
]


def prepare_broll():
    for name, (fn, st, du) in BROLL_SRC.items():
        broll.prepare(name, BROLL_DIR / fn, st, du)


def bg_at(t, net=False):
    """Фон кадра: тёмная база + живое видео с плавными переходами (+ нейросеть поверх в сценах с кубиком)."""
    f = np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32) / 255
    for name, a, b, prm in BTRACK:
        k = win(t, a, b, 0.6)
        if k > 0:
            if name.startswith("wiki:"):
                fr = broll.photo(ASSETS / name[5:], t - a, dur=b - a, **prm)
            else:
                fr = broll.frame(name, t - a, dur=b - a, **prm)
            f = f * (1 - k) + np.maximum(fr, f) * k
    f = f * broll.vignette()
    if net:
        n = background(net_only=True)
        f = 1 - (1 - f) * (1 - n * 0.8)
    return f


CHAPTER = ("1", "Я не ищу ответ", "Я его дописываю")


def chapter_card(f, t, cue, num, line1, line2):
    """Отдельная пауза-заставка главы: номер, название, тонкая линия. Всё по центру."""
    k = win(t, cue.s + 0.05, cue.e, 0.4)
    if not k:
        return
    p = ease_out((t - cue.s) / 0.8)
    put_text(f, f"ГЛАВА {num}", CX, CY - 150, "Manrope-Bold", 36, TEAL, k, "mm")
    lw = int(160 * p)
    over(f, rrect((max(lw, 2), 4), 2, (34, 227, 196, 255)), CX - lw // 2, CY - 108, k)
    put_text(f, line1, CX, CY - 20, "Unbounded-Black", 80, WHITE, k * ease((t - cue.s - 0.25) / 0.4), "mm")
    put_text(f, line2, CX, CY + 90, "Unbounded-Black", 80, TEAL, k * ease((t - cue.s - 0.7) / 0.4), "mm", glow=10)


def corner_label(f, t, since, num, title):
    """Постоянная метка главы в левом верхнем углу (по полю сетки)."""
    k = ease((t - since) / 0.5)
    if k <= 0:
        return
    over(f, rrect((56, 56), 28, (34, 227, 196, 255)), MARGIN, 64, k)
    put_text(f, num, MARGIN + 28, 92, "Unbounded-Black", 26, BG, k, "mm")
    put_text(f, title, MARGIN + 76, 92, "Manrope-Bold", 30, (200, 208, 222), k, "lm")


def make_frame(t):
    """Сетка: центр кадра (CX, CY) или раскладка «маскот слева (SPLIT_L) + колонка справа (SPLIT_X..)»."""
    global STAMP_IMG
    if t < L2:
        # хук: живой фон (здание суда / ноутбук), текст и документ по центру
        f = bg_at(t)
        t1, t2, t3 = C["h1"].s, C["h2"].s, C["h3"].s
        up = ease((t - t2) / 0.6)
        put_text(f, "Нью-Йорк, весна 2023", CX, CY - 30 * (1 - up) - 110 * up, "Manrope-Bold",
                 int(50 - 14 * up), MUTED, win(t, t1, t3 - 0.1, 0.5), "mm")
        kn = win(t, t2 + 0.1, t3 - 0.1, 0.45)
        put_text(f, "Стивен Шварц", CX, CY, "Unbounded-Black", 92, WHITE, kn, "mm")
        put_text(f, "адвокат · готовит документ для федерального суда", CX, CY + 95, "Manrope-Medium", 38,
                 (190, 198, 214), kn, "mm")
        if t >= t3:
            kc = ease_out((t - t3) / 0.5)
            out = 1 - ease((t - (C["n1"].e + 0.9)) / 0.6)            # уходим в чёрное перед кубиком
            over(f, chat(t), CX0, int(CY0 + (1 - kc) * 60), kc * out * (1 - 0.45 * ease((t - C["n1"].e) / 0.4)))
            if t >= STAMP:
                if STAMP_IMG is None:
                    STAMP_IMG = stamp_layer()
                s = 1 + 0.6 * (1 - ease_out((t - STAMP) / 0.18))
                im = STAMP_IMG if s == 1 else cv2.resize(STAMP_IMG, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR)
                over(f, im, int(CX - im.shape[1] / 2), int(CY - im.shape[0] / 2), min(1, (t - STAMP) / 0.08) * out)
            if STAMP <= t < STAMP + 0.25:
                sh = int(14 * (1 - (t - STAMP) / 0.25) * math.sin(t * 90))
                f = np.roll(f, sh, axis=1)
        return f
    f = bg_at(t, net=True)
    if t < S0:
        # знакомство: кубик по центру с логотипом → раскладка «кубик + колонка»
        mv0 = C["i3"].s
        move = ease((t - mv0) / 0.8)
        cx = CX + (SPLIT_L - CX) * move
        cy = (CY - 70) + 70 * move
        size = int(600 - 80 * move)
        fade_out = 1 - ease((t - (S0 - 0.3)) / 0.3)
        mascot_frame(f, t, cx, cy, size, E2, fade_out, appear=L2 - 0.05)
        logo(f, CX, CY + 300, 76, win(t, C["i1"].s + 0.6, mv0 - 0.1, 0.3))
        put_text(f, "и я тоже нейросеть", CX, CY + 370, "Manrope-Bold", 34, MUTED,
                 win(t, C["i1"].s + 1.9, mv0 - 0.1, 0.3), "mm")
        # «сдам своих»: держим всю паузу после фразы
        kp = win(t, PUNCH, C["plan"].s - 0.1, 0.15)
        if kp:
            sc = back_out((t - PUNCH) / 0.3, 2.5)
            put_text(f, "СДАМ СВОИХ", SPLIT_X, CY, "Unbounded-Black", int(94 * sc), YELLOW, kp, "lm", glow=16)
        # план ролика: заголовок в паузе, затем пункты по одному
        rows_end = C["i10"].s - 0.2
        kh = win(t, C["plan"].s, rows_end, 0.35)
        put_text(f, "В ЭТОМ РОЛИКЕ", SPLIT_X, CY - 230, "Manrope-Bold", 34, TEAL, kh, "lm")
        step = 130
        for i, (txt, at) in enumerate(LIST):
            k = win(t, at, rows_end, 0.3)
            if not k:
                continue
            y = CY - 100 + i * step
            dx = 30 * (1 - ease_out((t - at) / 0.4))
            over(f, rrect((72, 72), 36, (34, 227, 196, 255)), int(SPLIT_X + dx), int(y - 36), k)
            put_text(f, str(i + 1), SPLIT_X + dx + 36, y, "Unbounded-Black", 34, BG, k, "mm")
            put_text(f, txt, SPLIT_X + dx + 108, y, "Manrope-Bold", 50, WHITE, k, "lm")
        kx = win(t, C["i8"].s, rows_end, 0.2)
        put_text(f, "…включая меня", SPLIT_X + 108, CY - 100 + 2 * step + 62, "Manrope-Bold", 40, YELLOW, kx, "lm")
        # продолжение истории Шварца
        kg = win(t, C["i10"].s + 0.1, S0 - 0.2, 0.4)
        if kg:
            over(f, rrect((SPLIT_W, 120), 22, (24, 30, 48, 235), (70, 84, 116, 255), 2), SPLIT_X, CY - 60, kg)
            put_text(f, "Дело Варгезе реальное?", SPLIT_X + 40, CY, MONO, 36, WHITE, kg, "lm")
            put_text(f, "чем всё закончилось – дальше в ролике", SPLIT_X, CY + 110, "Manrope-Medium", 34, MUTED,
                     win(t, C["i11"].s, S0 - 0.2, 0.3), "lm")
        return f
    if t < L3:
        # заставка канала: ныряем в сеть, логотип по центру
        p = (t - S0) / STING
        z = 1 + 0.9 * ease(p)
        crop = f[int(H / 2 - H / 2 / z):int(H / 2 + H / 2 / z), int(W / 2 - W / 2 / z):int(W / 2 + W / 2 / z)]
        f = cv2.resize(crop, (W, H), interpolation=cv2.INTER_LINEAR)
        if p < 0.3:
            k = 1 - ease(p / 0.3)
            img = M.render("happy", blink=0, voice=0.6)
            place_mascot(f, img, CX, CY, int(520 * (0.2 + 0.8 * k)), t, k=k, shadow=False, bbox=M.bbox)
        kl = win(t, S0 + 0.8, L3 - 0.15, 0.35)
        sc = 0.94 + 0.06 * ease((t - S0 - 0.8) / 1.5)
        logo(f, CX, CY - 40, int(150 * sc), kl, glow=22)
        put_text(f, "Нейросети изнутри – без хайпа и воды", CX, CY + 80, "Manrope-Bold", 40, (200, 208, 222),
                 win(t, S0 + 1.1, L3 - 0.15, 0.35), "mm")
        return f
    # глава 1: отдельная заставка-пауза, потом «кубик слева + колонка справа»
    chapter_card(f, t, C["ch1"], *CHAPTER)
    corner_label(f, t, C["b1"].s - 0.2, CHAPTER[0], f"{CHAPTER[1]}. {CHAPTER[2]}")
    km = ease((t - (C["b1"].s - 0.3)) / 0.5)
    mascot_frame(f, t, SPLIT_L, CY, 520, E3, km)
    put_text(f, "Главный секрет", SPLIT_R, CY, "Unbounded-Black", 64, WHITE, win(t, C["b1"].s + 0.2, C["b2"].s - 0.1, 0.3), "mm")
    kd = win(t, C["b2"].s, C["b3"].s - 0.1, 0.3)
    if kd:
        db_icon(f, SPLIT_R, CY - 35, kd, max(0, (t - (C["b2"].s + 2.4)) / 0.35))
    kc = win(t, C["b3"].s, C["b4"].s - 0.1, 0.3)
    if kc:
        drawer(f, SPLIT_R, CY + 10, kc, max(0, (t - (C["b3"].s + 1.3)) / 0.4), max(0, (t - (C["b3"].e - 0.6)) / 0.35))
    kg = win(t, C["b4"].s, END + 1, 0.3)
    if kg:
        put_text(f, "Я делаю другое:", SPLIT_R, CY - 120, "Manrope-Bold", 44, MUTED, kg, "mm")
        kq = win(t, C["b5"].s, END + 1, 0.3)
        s = "Столица Франции –"
        tw, th = text_size(s, MONO, 72)
        x = SPLIT_R - (tw + 54) / 2
        put_text(f, s, x, CY, MONO, 72, WHITE, kq, "lm")
        if (t * 2) % 2 < 1.2:
            over(f, rrect((30, 84), 4, (34, 227, 196, 255)), int(x + tw + 24), CY - 42, kq)
        put_text(f, "какое слово будет следующим?", SPLIT_R, CY + 120, "Manrope-Medium", 40, TEAL, kq, "mm")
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
