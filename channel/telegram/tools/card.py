"""Карточка к посту в Telegram: заголовок слева, кубик справа.

python3 card.py "Заголовок поста" out.jpg [--emotion sly] [--color warm] [--label НОВОСТЬ]
"""
import argparse
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
FONTS = os.path.join(ROOT, "videos", "lib", "fonts")
MASCOT = os.path.join(ROOT, "mascot")

W, H = 1280, 720
BG = (20, 20, 22)          # #141416
PLATE = (34, 34, 40)
WHITE = (242, 244, 248)
ORANGE = (255, 140, 56)    # #FF8C38
CYAN = (34, 227, 196)      # #22E3C4
EMOTIONS = ("happy", "neutral", "sly", "surprised")


def font(name, size):
    return ImageFont.truetype(os.path.join(FONTS, name), size)


def wrap_px(draw, text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        cand = (cur + " " + word).strip()
        if cur and draw.textlength(cand, font=f) > max_w:
            lines.append(cur)
            cur = word
        else:
            cur = cand
    if cur:
        lines.append(cur)
    return lines


def fit_title(draw, text, max_w, max_h, max_size=88, lh_k=1.2):
    """Подбирает самый крупный кегль, при котором заголовок влезает в блок."""
    text = text.upper()
    for size in range(max_size, 35, -4):
        f = font("Unbounded-Black.ttf", size)
        lines = wrap_px(draw, text, f, max_w)
        line_h = int(size * lh_k)
        if (len(lines) * line_h <= max_h
                and all(draw.textlength(l, font=f) <= max_w for l in lines)):
            return f, lines, line_h
    f = font("Unbounded-Black.ttf", 36)
    return f, wrap_px(draw, text, f, max_w)[:8], 43


def make_card(title, out, emotion="neutral", color="cold", label="НОВОСТЬ"):
    if emotion not in EMOTIONS:
        emotion = "neutral"
    accent = ORANGE if color == "warm" else CYAN
    img = Image.new("RGB", (W, H), BG)

    # мягкое свечение за кубиком
    glow = Image.new("RGB", (W, H), BG)
    gd = ImageDraw.Draw(glow)
    gd.ellipse((760, 110, 1260, 610), fill=tuple(int(c * 0.35) for c in accent))
    img = Image.blend(img, glow.filter(ImageFilter.GaussianBlur(120)), 1.0)

    cube = Image.open(os.path.join(MASCOT, f"kubik-{color}-{emotion}.png")).convert("RGBA")
    bbox = cube.getbbox()
    if bbox:
        cube = cube.crop(bbox)
    scale = 560 / max(cube.size)
    cube = cube.resize((int(cube.width * scale), int(cube.height * scale)), Image.LANCZOS)
    img.paste(cube, (W - cube.width - 40, (H - cube.height) // 2 + 20), cube)

    d = ImageDraw.Draw(img)
    # метка рубрики
    lf = font("Manrope-Bold.ttf", 28)
    lw = d.textlength(label.upper(), font=lf)
    d.rounded_rectangle((64, 64, 64 + lw + 40, 64 + 52), radius=26, fill=accent)
    d.text((84, 90), label.upper(), font=lf, fill=BG, anchor="lm")

    # заголовок на плашке
    tf, lines, lh = fit_title(d, title, 640, 380)
    block_h = len(lines) * lh
    top = 150 + (440 - block_h) // 2
    d.rounded_rectangle((48, top - 32, 48 + 704, top + block_h + 24), radius=28,
                        fill=PLATE, outline=(60, 60, 70), width=2)
    for i, line in enumerate(lines):
        d.text((80, top + i * lh), line, font=tf, fill=WHITE)

    # подпись канала
    sf = font("Manrope-Bold.ttf", 26)
    d.text((64, H - 52), "ИИнсайд", font=sf, fill=accent, anchor="lm")
    d.text((64 + d.textlength("ИИнсайд  ", font=sf), H - 52), "· новости глазами ИИ",
           font=font("Manrope-Medium.ttf", 26), fill=(170, 172, 180), anchor="lm")

    img.save(out, "JPEG", quality=90)
    return out



# ---------------------------------------------------------------- стилизованная картинка под тему новости
# Тема задаёт палитру: фото перекрашивается в два цвета темы, поверх неоновая рамка, крупный заголовок
# и кубик. Без фото рисуется фон темы.
THEMES = {
    "vice":     ((40, 8, 60), (255, 80, 170), (255, 170, 90)),    # игры, GTA, неон, Майами
    "cyber":    ((4, 20, 30), (34, 227, 196), (120, 160, 255)),   # безопасность, взломы, утечки
    "space":    ((6, 8, 30), (120, 140, 255), (255, 200, 120)),   # космос, наука
    "hardware": ((18, 18, 22), (255, 140, 56), (230, 230, 240)),  # гаджеты, железо, чипы
    "ai":       ((14, 10, 40), (170, 110, 255), (34, 227, 196)),  # нейросети, модели
    "money":    ((8, 24, 14), (90, 230, 140), (240, 220, 120)),   # компании, сделки, деньги
    "fire":     ((36, 8, 6), (255, 90, 60), (255, 90, 60)),      # аварии, скандалы, громкие провалы
    "ice":      ((8, 20, 36), (120, 200, 255), (90, 200, 255)),  # приложения, сервисы, обновления
    "sunset":   ((34, 10, 30), (255, 120, 90), (255, 220, 120)),  # соцсети, люди, культура, кино
    "gold":     ((24, 18, 6), (240, 190, 60), (255, 200, 50)),   # Apple, премиум, рекорды
    "lime":     ((14, 22, 6), (190, 240, 60), (190, 240, 60)),   # Android, экология, наука о Земле
}


def _grade(photo, dark, mid, light):
    """Дуотон: тени в цвет dark, света в цвет light, середина через mid."""
    g = photo.convert("L")
    lut = []
    for c in range(3):
        row = []
        for v in range(256):
            t = v / 255
            if t < 0.5:
                a, b, u = dark[c], mid[c], t / 0.5
            else:
                a, b, u = mid[c], light[c], (t - 0.5) / 0.5
            row.append(int(a + (b - a) * u))
        lut.append(row)
    return Image.merge("RGB", [g.point(lut[c]) for c in range(3)])


SQ = 1080  # квадрат: лента новостей Telegram режет обложку в квадрат по центру


# Акцент для светлой (дневной) обложки: тёмные насыщенные версии цветов темы, читаются на молочном фоне
LIGHT_ACC = {
    "vice": (200, 30, 120), "cyber": (0, 140, 120), "space": (60, 70, 200), "hardware": (220, 90, 20),
    "ai": (120, 60, 220), "money": (20, 140, 70), "fire": (220, 50, 30), "ice": (20, 120, 210),
    "sunset": (225, 75, 60), "gold": (190, 130, 0), "lime": (90, 150, 0),
}
DAY_HOURS = range(7, 21)
# цветной фон карточки вместо молочного/синего (день, ночь); пятна даёт размытое фото поверх
BG_COLORS = {
    "orange": ((255, 150, 60), (130, 50, 10)),
    "pink": ((255, 170, 200), (110, 24, 60)),
    "mint": ((150, 230, 200), (10, 70, 56)),
    "sky": ((150, 205, 255), (14, 50, 100)),
}  # по Москве: 07:00–20:59 светлая обложка, иначе ночная


def ios_mesh(night=False, seed=7, palette="apple"):
    """Яркий размытый градиент из цветных пятен, как обои и промо iOS."""
    import random as _r
    rnd = _r.Random(seed)
    base = (26, 20, 70) if night else (60, 70, 200)
    if palette == "orange":
        base = (120, 30, 0) if night else (255, 100, 0)
    m = Image.new("RGB", (SQ, SQ), base)
    lay = Image.new("RGBA", (SQ, SQ), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    cols = [(255, 95, 140), (255, 160, 60), (120, 90, 255), (40, 170, 255), (255, 70, 200)]
    if palette == "orange":
        cols = [(255, 150, 0), (255, 60, 0), (255, 200, 0), (255, 40, 90), (255, 120, 0)]
    for i, c in enumerate(cols):
        r = rnd.randint(300, 460)
        x, y = rnd.randint(0, SQ), rnd.randint(0, SQ)
        ld.ellipse((x - r, y - r, x + r, y + r), fill=c + ((150 if night else 220),))
    lay = lay.filter(ImageFilter.GaussianBlur(150))
    m.paste(lay, (0, 0), lay)
    # лёгкое затемнение снизу под белый текст
    sh = Image.new("L", (SQ, SQ))
    sd = ImageDraw.Draw(sh)
    for y in range(SQ):
        sd.line([(0, y), (SQ, y)], fill=int(150 * max(0, (y - SQ * 0.45) / (SQ * 0.55))))
    return Image.composite(Image.new("RGB", (SQ, SQ), (10, 8, 30)), m, sh)


def is_night(now=None):
    import datetime as _dt
    now = now or _dt.datetime.now(_dt.timezone(_dt.timedelta(hours=3)))
    return now.hour not in DAY_HOURS


def make_styled(title, out, photo=None, theme="ai", emotion="sly", color="warm", label="НОВОСТЬ", night=None, layout="corner", bg_color=None, big=False, title_pos="bottom"):
    """Квадратная «карточка» 1080x1080 (стиль одобрен автором 2026-12-04, вариант 3):
    фото в скруглённой рамке сверху, крупный заголовок снизу, одно слово цветом темы.
    Днём (по Москве) молочный фон и чёрный текст, ночью тёмный фон и белый текст."""
    if night is None:
        night = is_night()
    dark, acc, acc2 = THEMES.get(theme, THEMES["ai"])
    if night:
        bg, ink, muted, accent, pill = (12, 24, 44), (245, 245, 248), (140, 155, 180), acc2, (12, 24, 44)
    else:
        bg, ink, muted, accent, pill = (245, 242, 235), (18, 18, 20), (110, 110, 115), LIGHT_ACC.get(theme, (220, 60, 40)), (245, 242, 235)
    if bg_color in BG_COLORS:
        bg = BG_COLORS[bg_color][1 if night else 0]
        pill = bg
    ios = bg_color in ("ios", "ios-orange")
    if ios:
        bg, ink, muted, accent, pill = (40, 30, 90), (255, 255, 255), (235, 235, 245), (255, 255, 255), (255, 255, 255)
    W = H = SQ
    img = Image.new("RGB", (W, H), bg)
    pw, ph = W - 120, 430  # фото поменьше, чтобы заголовок был крупнее в миниатюре ленты
    # раскладки «текст сверху»: крупный заголовок наверху, плашка с фото внизу и меньше
    if layout == "bottom":
        pw, ph = W - 120, 300
    elif layout == "corner":
        pw, ph = 480, 280
    text_top = layout in ("bottom", "corner")
    # «карточка» с крупным текстом: фото ниже ростом, заголовок до 220 px, плотное межстрочие
    if big and not text_top:
        pw, ph = W - 96, 340
    flip = big and not text_top and title_pos == "top"
    if photo:
        im = Image.open(photo).convert("RGB")
        # фон карточки — то же фото, сильно размытое и притушенное: не плоский цвет, но текст читается
        k0 = max(W / im.width, H / im.height)
        back = im.resize((int(im.width * k0 + 1), int(im.height * k0 + 1)), Image.LANCZOS)
        bx, by = (back.width - W) // 2, (back.height - H) // 2
        back = back.crop((bx, by, bx + W, by + H)).filter(ImageFilter.GaussianBlur(45))
        img = Image.blend(back, Image.new("RGB", (W, H), bg), (0.84 if bg_color in BG_COLORS else (0.66 if night else 0.72)))
        if ios:
            img = ios_mesh(night, palette="orange" if bg_color == "ios-orange" else "apple")
        if bg_color in BG_COLORS:
            # мягкие пятна-боке, как у размытого фото: светлые и тёмные круги, сильно размытые
            import random as _r
            rnd = _r.Random(title)
            spots = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            sd_ = ImageDraw.Draw(spots)
            for _ in range(9):
                r = rnd.randint(90, 230)
                x, y = rnd.randint(-60, W + 60), rnd.randint(-60, H + 60)
                lite = rnd.random() < 0.6
                col = (255, 235, 200, 90) if lite else (90, 30, 0, 70)
                sd_.ellipse((x - r, y - r, x + r, y + r), fill=col)
            spots = spots.filter(ImageFilter.GaussianBlur(60))
            img.paste(spots, (0, 0), spots)
        k = max(pw / im.width, ph / im.height)
        im = im.resize((int(im.width * k + 1), int(im.height * k + 1)), Image.LANCZOS)
        x0, y0 = (im.width - pw) // 2, (im.height - ph) // 2
        im = im.crop((x0, y0, x0 + pw, y0 + ph))
        if night:
            im = Image.blend(im, Image.new("RGB", im.size, (0, 0, 0)), 0.12)
    else:
        gd0 = ImageDraw.Draw(img)
        for y in range(H):
            t = y / H
            gd0.line([(0, y), (W, y)], fill=tuple(int(b * (1 - 0.18 * (1 - t)) + a * 0.18 * (1 - t)) for a, b in zip(accent, bg)))
        im = Image.new("RGB", (pw, ph), accent)
        gd = ImageDraw.Draw(im)
        for y in range(ph):
            t = y / ph
            gd.line([(0, y), (pw, y)], fill=tuple(int(c * (1 - 0.35 * t)) for c in accent))
    mask = Image.new("L", (pw, ph), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw, ph), radius=36, fill=255)
    if layout == "tilt":
        # фото «карточкой» под наклоном с тенью и цветной подложкой темы
        under = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(under).rounded_rectangle((70, 80, 70 + pw, 80 + ph), radius=36, fill=((255, 250, 240) if bg_color in BG_COLORS and not night else accent) + (255,))
        under = under.rotate(3.2, resample=Image.BICUBIC, center=(W // 2, 340))
        img.paste(under, (0, 0), under)
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((60, 75, 60 + pw, 75 + ph), radius=36, fill=(0, 0, 0, 120))
        sh = sh.filter(ImageFilter.GaussianBlur(22))
        img.paste(sh, (0, 0), sh)
        card_ = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        card_.paste(im, (60, 50), mask)
        card_ = card_.rotate(-1.8, resample=Image.BICUBIC, center=(W // 2, 310))
        img.paste(card_, (0, 0), card_)
    elif text_top and not photo:
        py = H - 110 - ph  # без фото плашку не рисуем, место отдаём кубику
    elif text_top:
        px = 60 if layout == "bottom" else W - 48 - pw
        py = H - 110 - ph
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(sh).rounded_rectangle((px, py + 14, px + pw, py + ph + 14), radius=36, fill=(0, 0, 0, 110))
        sh = sh.filter(ImageFilter.GaussianBlur(20))
        img.paste(sh, (0, 0), sh)
        img.paste(im, (px, py), mask)
    elif big:
        px, py = 48, (H - 124 - ph if flip else 48)
        img.paste(im, (px, py), mask)
    else:
        img.paste(im, (60, 60), mask)
    d = ImageDraw.Draw(img)
    if text_top:
        return _finish_top(img, d, title, out, layout, label, pill, ink, muted, accent, bg, ios, emotion, color, py, bool(photo))
    # метка в углу фото
    lf = font("Manrope-Bold.ttf", 28)
    lw = d.textlength(label.upper(), font=lf)
    lx, ly = (72, py + 24) if big else (84, 84)
    d.rounded_rectangle((lx, ly, lx + lw + 40, ly + 52), radius=26, fill=pill)
    d.text((lx + 20, ly + 26), label.upper(), font=lf, fill=(20, 20, 30) if ios else ink, anchor="lm")
    # заголовок: последнее слово цветом темы (marker — на цветной плашке, как маркером)
    tx = 60
    if big:
        tx = 46
        area = (H - 124 - ph - 30 - 40) if flip else (H - 48 - ph - 36 - 118)
        tf, lines, lh = fit_title(d, title, W - 92, area, max_size=230, lh_k=1.0)
        if flip:
            top = 40 + (area - len(lines) * lh) // 2
        else:
            bottom = H - 118
            top = bottom - len(lines) * lh
    else:
        tf, lines, lh = fit_title(d, title, W - 130, 470, max_size=150)
        bottom = H - 125
        top = bottom - len(lines) * lh
    # автор 2026-12-06: шрифт должен занимать всё свободное место, чтобы миниатюра читалась.
    # Ширину упирает самое длинное слово, поэтому буквы вытягиваем по высоте (до 1.7 раза).
    stretch = 1.0
    if big:
        stretch = max(1.0, min(1.7, (area - 30) / max(1, len(lines) * lh)))
    lay = Image.new("RGBA", (W, len(lines) * lh + 40), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    for i, line in enumerate(lines):
        y = 14 + i * lh
        last = i == len(lines) - 1
        if layout == "marker" and last:
            x0, y0, x1, y1 = ld.textbbox((tx, y), line, font=tf)
            ld.rounded_rectangle((x0 - 16, y0 - 12, x1 + 16, y1 + 12), radius=14, fill=accent + (255,))
            ld.text((tx, y), line, font=tf, fill=bg + (255,))
        else:
            ld.text((tx, y), line, font=tf, fill=(accent if last else ink) + (255,))
    if stretch > 1.0:
        lay = lay.resize((W, int(lay.height * stretch)), Image.LANCZOS)
        if flip:
            top = 40 + (area - int(len(lines) * lh * stretch)) // 2
        else:
            top = bottom - int(len(lines) * lh * stretch)
    img.paste(lay, (0, int(top - 14 * stretch)), lay)
    d = ImageDraw.Draw(img)
    # подпись и маленький кубик
    d.text((62, H - 52), "ИИнсайд · новости глазами ИИ", font=font("Manrope-Medium.ttf", 26), fill=muted, anchor="lm")
    # кубик не должен сливаться с фоном: тёплый фон → холодный кубик и наоборот
    warm_bg = bg[0] > bg[2] + 40
    ccol = "cold" if (warm_bg or ios) else ("warm" if bg[2] > bg[0] + 20 else color)
    cube = Image.open(os.path.join(MASCOT, f"kubik-{ccol}-{emotion if emotion in EMOTIONS else 'sly'}.png")).convert("RGBA")
    cube = cube.crop(cube.getbbox())
    sc = 84 / max(cube.size)
    cube = cube.resize((int(cube.width * sc), int(cube.height * sc)), Image.LANCZOS)
    cx, cy = W - cube.width - 60, H - cube.height - 22
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((cx - 22, cy - 18, cx + cube.width + 22, cy + cube.height + 22), fill=(0, 0, 0, 110))
    halo = halo.filter(ImageFilter.GaussianBlur(16))
    img.paste(halo, (0, 0), halo)
    img.paste(cube, (cx, cy), cube)
    img.save(out, "JPEG", quality=92)
    return out


def _finish_top(img, d, title, out, layout, label, pill, ink, muted, accent, bg, ios, emotion, color, photo_top, has_photo=True):
    """Текст сверху: метка, огромный заголовок на всю ширину, ниже плашка с фото."""
    W = H = SQ
    lf = font("Manrope-Bold.ttf", 30)
    lw = d.textlength(label.upper(), font=lf)
    d.rounded_rectangle((48, 44, 48 + lw + 44, 100), radius=28, fill=accent)
    d.text((70, 72), label.upper(), font=lf, fill=bg if not ios else (20, 20, 30), anchor="lm")
    area_top, area_bot = 124, photo_top - 28
    tf, lines, lh = fit_title(d, title, W - 96, area_bot - area_top, max_size=220, lh_k=1.04)
    top = area_top + (area_bot - area_top - len(lines) * lh) // 2
    for i, line in enumerate(lines):
        last = i == len(lines) - 1
        d.text((46, top + i * lh), line, font=tf, fill=accent if last else ink)
    # подпись и кубик
    lum = lambda c: 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    foot = muted if abs(lum(muted) - lum(bg)) > 90 else ink  # на цветном фоне серый не читается
    d.text((50, H - 56), "ИИнсайд · новости глазами ИИ", font=font("Manrope-Bold.ttf", 28), fill=foot, anchor="lm")
    warm_bg = bg[0] > bg[2] + 40
    ccol = "cold" if (warm_bg or ios) else ("warm" if bg[2] > bg[0] + 20 else color)
    cube = Image.open(os.path.join(MASCOT, f"kubik-{ccol}-{emotion if emotion in EMOTIONS else 'sly'}.png")).convert("RGBA")
    cube = cube.crop(cube.getbbox())
    if not has_photo:
        sc = 360 / max(cube.size)
        cube = cube.resize((int(cube.width * sc), int(cube.height * sc)), Image.LANCZOS)
        cx, cy = W - 60 - cube.width, H - 110 - cube.height
    elif layout == "corner":
        # кубик крупно слева от фото, «смотрит» на новость
        sc = 250 / max(cube.size)
        cube = cube.resize((int(cube.width * sc), int(cube.height * sc)), Image.LANCZOS)
        cx, cy = 48 + (W - 96 - 480 - 30 - cube.width) // 2, photo_top + (280 - cube.height) // 2
    else:
        sc = 84 / max(cube.size)
        cube = cube.resize((int(cube.width * sc), int(cube.height * sc)), Image.LANCZOS)
        cx, cy = W - cube.width - 60, H - cube.height - 18
    halo = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse((cx - 22, cy - 18, cx + cube.width + 22, cy + cube.height + 22), fill=(0, 0, 0, 90))
    halo = halo.filter(ImageFilter.GaussianBlur(18))
    img.paste(halo, (0, 0), halo)
    img.paste(cube, (cx, cy), cube)
    img.save(out, "JPEG", quality=92)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("title")
    p.add_argument("out")
    p.add_argument("--emotion", default="neutral", choices=EMOTIONS)
    p.add_argument("--color", default="cold", choices=("cold", "warm"))
    p.add_argument("--label", default="НОВОСТЬ")
    a = p.parse_args()
    make_card(a.title, a.out, a.emotion, a.color, a.label)
