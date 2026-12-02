"""Пилот, первая минута (хук → знакомство → заставка → начало блока 1).

Запуск: python3 build_min1.py  →  render/min1.mp4
"""
import sys, json, math, pathlib, subprocess, textwrap
import numpy as np
import cv2
from PIL import Image, ImageDraw

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from engine import *  # noqa

OUT = HERE / "render"
OUT.mkdir(exist_ok=True)
T = json.load(open(HERE / "audio" / "timings.json"))

STING = 3.0                                     # заставка между знакомством и блоком 1
L3 = T[3]["start"] + STING                     # 57.33: начало блока 1
END = L3 + T[3]["duration"] + 1.6
L2 = T[2]["start"]                              # 25.84: кубик в кадре
S0 = T[3]["start"]                              # 54.33: заставка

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
    for x in T[:4]:
        start = x["start"] + (STING if x["index"] >= 3 else 0)
        raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", x["file"], "-ac", "1", "-ar", str(SR),
                                       "-f", "s16le", "-"], cwd=HERE)
        a = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
        i = int(start * SR)
        voice[i:i + len(a)] += a[:n - i]
    sfx = np.zeros(n)

    def add(sig, at):
        i = int(at * SR)
        sfx[i:i + len(sig)] += sig[:max(0, n - i)]

    # гул под хуком
    t = np.arange(int(23.3 * SR)) / SR
    drone = (np.sin(2 * np.pi * 55 * t) * 0.5 + np.sin(2 * np.pi * 82.4 * t) * 0.3 +
             np.sin(2 * np.pi * 110.3 * t) * 0.12) * (0.75 + 0.25 * np.sin(2 * np.pi * t / 6))
    env = np.minimum(1, t / 2.0) * np.minimum(1, (23.3 - t) / 0.05)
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
    for at in [L3 + 4.4, L3 + 7.9]:
        add(tone(990, 0.15, 25, 0.07), at)
    for at in [L3 + 6.0, L3 + 10.9]:
        add(noise(0.1, 35, 0.12, seed=77, lp=8) + tone(180, 0.1, 30, 0.2), at)
    mix = voice * 1.0 + sfx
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
MSGS = [  # (кто, текст, начало, конец печати)
    ("user", "Найди судебную практику: иски к авиакомпаниям за травмы пассажиров.", 6.6, 9.4),
    ("ai", "Вот подходящие дела:", 10.3, 10.9),
    ("user", "Дело Варгезе реальное?", 16.75, 17.95),
    ("ai", "Да, это реальное дело.", 18.5, 19.4),
    ("ai2", "Его можно найти в авторитетных юридических базах.", 19.8, 21.6),
]
CASE_T = [10.95 + i * 0.58 for i in range(6)]
STAMP = 23.25
TYPING = [(a, b, len(s)) for _, s, a, b in MSGS]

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


E2 = [(0, "surprised"), (L2 + 1.9, "guilty"), (L2 + 5.0, "neutral"), (L2 + 6.6, "sly"),
      (L2 + 10.1, "neutral"), (L2 + 12.9, "determined"), (L2 + 15.2, "sly"), (L2 + 18.4, "surprised"),
      (L2 + 19.6, "guilty"), (L2 + 21.6, "happy"), (L2 + 22.7, "think"), (L2 + 25.3, "sly")]
E3 = [(0, "neutral"), (L3 + 3.9, "neutral"), (L3 + 7.3, "think"), (L3 + 11.9, "determined"),
      (L3 + 13.0, "think")]

LIST = [("почему мы врём", L2 + 10.13), ("ловлю на этом себя", L2 + 12.89),
        ("5 приёмов, как нас поймать", L2 + 15.2)]
LIST_T = [x[1] for x in LIST] + [L2 + 18.4]
PUNCH = L2 + 8.74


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
def make_frame(t):
    """Сетка: центр кадра (CX, CY) или раскладка «маскот слева (SPLIT_L) + колонка справа (SPLIT_X..)»."""
    global STAMP_IMG
    if t < L2:
        # хук: почти чёрный фон, только документ; всё по центру
        f = np.zeros((H, W, 3), np.float32) + np.array(BG, np.float32) / 255 * 0.6
        up = ease(max(0, t - 2.0) / 0.6)
        put_text(f, "Нью-Йорк, весна 2023", CX, CY - 30 * (1 - up) - 110 * up, "Manrope-Bold",
                 int(50 - 14 * up), MUTED, win(t, 0.1, 6.2, 0.6), "mm")
        kn = win(t, 2.3, 6.3, 0.5)
        put_text(f, "Стивен Шварц", CX, CY, "Unbounded-Black", 92, WHITE, kn, "mm")
        put_text(f, "адвокат · готовит документ для федерального суда", CX, CY + 95, "Manrope-Medium", 38,
                 (190, 198, 214), kn, "mm")
        if t >= 6.3:
            kc = ease_out((t - 6.3) / 0.5)
            dim = 1 - 0.55 * ease(max(0, t - 24.9) / 0.5)
            over(f, chat(t), CX0, int(CY0 + (1 - kc) * 60), kc * dim)
            if t >= STAMP:
                if STAMP_IMG is None:
                    STAMP_IMG = stamp_layer()
                s = 1 + 0.6 * (1 - ease_out((t - STAMP) / 0.18))
                im = STAMP_IMG if s == 1 else cv2.resize(STAMP_IMG, None, fx=s, fy=s, interpolation=cv2.INTER_LINEAR)
                over(f, im, int(CX - im.shape[1] / 2), int(CY - im.shape[0] / 2), min(1, (t - STAMP) / 0.08))
            if STAMP <= t < STAMP + 0.25:
                sh = int(14 * (1 - (t - STAMP) / 0.25) * math.sin(t * 90))
                f = np.roll(f, sh, axis=1)
        return f
    f = background().copy()
    if t < S0:
        # знакомство: сначала кубик по центру с логотипом, потом раскладка «кубик + колонка»
        move = ease((t - (L2 + 4.6)) / 0.8)
        cx = CX + (SPLIT_L - CX) * move
        cy = (CY - 70) + 70 * move
        size = int(600 - 80 * move)
        fade_out = 1 - ease((t - (S0 - 0.3)) / 0.3)
        mascot_frame(f, t, cx, cy, size, E2, fade_out, appear=L2 - 0.05)
        logo(f, CX, CY + 300, 76, win(t, L2 + 0.6, L2 + 4.4, 0.3))
        put_text(f, "и я тоже нейросеть", CX, CY + 370, "Manrope-Bold", 34, MUTED,
                 win(t, L2 + 1.9, L2 + 4.4, 0.3), "mm")
        # «сдам своих»: колонка справа, по центру по вертикали
        kp = win(t, PUNCH, L2 + 9.95, 0.12)
        if kp:
            sc = back_out((t - PUNCH) / 0.3, 2.5)
            put_text(f, "СДАМ СВОИХ", SPLIT_X, CY, "Unbounded-Black", int(94 * sc), YELLOW, kp, "lm", glow=16)
        # план ролика: три строки, блок отцентрован по CY
        rows_end = L2 + 22.5
        step = 130
        for i, (txt, at) in enumerate(LIST):
            k = win(t, at, rows_end, 0.3)
            if not k:
                continue
            y = CY + (i - 1) * step
            dx = 30 * (1 - ease_out((t - at) / 0.4))
            over(f, rrect((72, 72), 36, (34, 227, 196, 255)), int(SPLIT_X + dx), int(y - 36), k)
            put_text(f, str(i + 1), SPLIT_X + dx + 36, y, "Unbounded-Black", 34, BG, k, "mm")
            put_text(f, txt, SPLIT_X + dx + 108, y, "Manrope-Bold", 50, WHITE, k, "lm")
        kx = win(t, L2 + 18.4, rows_end, 0.2)
        put_text(f, "…включая меня", SPLIT_X + 108, CY + step + 62, "Manrope-Bold", 40, YELLOW, kx, "lm")
        # продолжение истории Шварца: карточка во всю ширину колонки
        kg = win(t, L2 + 22.75, S0 - 0.2, 0.4)
        if kg:
            over(f, rrect((SPLIT_W, 120), 22, (24, 30, 48, 235), (70, 84, 116, 255), 2), SPLIT_X, CY - 60, kg)
            put_text(f, "Дело Варгезе реальное?", SPLIT_X + 40, CY, MONO, 36, WHITE, kg, "lm")
            put_text(f, "чем всё закончилось – дальше в ролике", SPLIT_X, CY + 110, "Manrope-Medium", 34, MUTED,
                     win(t, L2 + 25.3, S0 - 0.2, 0.3), "lm")
        return f
    if t < L3:
        # заставка: ныряем в сеть, логотип по центру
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
    # блок 1: заголовок главы по центру, затем «кубик слева + колонка справа»
    kt = win(t, L3 + 0.1, L3 + 3.6, 0.35)
    put_text(f, "ГЛАВА 1", CX, CY - 110, "Manrope-Bold", 34, TEAL, kt, "mm")
    put_text(f, "Я не ищу ответ.", CX, CY - 20, "Unbounded-Black", 76, WHITE, kt, "mm")
    put_text(f, "Я его дописываю", CX, CY + 80, "Unbounded-Black", 76, TEAL, kt, "mm", glow=10)
    km = ease((t - (L3 + 3.3)) / 0.5)
    mascot_frame(f, t, SPLIT_L, CY, 520, E3, km)
    kd = win(t, L3 + 3.96, L3 + 7.2, 0.3)
    if kd:
        db_icon(f, SPLIT_R, CY - 35, kd, max(0, (t - (L3 + 6.0)) / 0.35))
    kc = win(t, L3 + 7.34, L3 + 11.8, 0.3)
    if kc:
        drawer(f, SPLIT_R, CY + 10, kc, max(0, (t - (L3 + 8.6)) / 0.4), max(0, (t - (L3 + 10.9)) / 0.35))
    kg = win(t, L3 + 11.99, END + 1, 0.3)
    if kg:
        put_text(f, "Я делаю другое:", SPLIT_R, CY - 120, "Manrope-Bold", 44, MUTED, kg, "mm")
        kq = win(t, L3 + 12.99, END + 1, 0.3)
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
