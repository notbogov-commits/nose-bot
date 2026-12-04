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


def fit_title(draw, text, max_w, max_h, max_size=88):
    """Подбирает самый крупный кегль, при котором заголовок влезает в блок."""
    text = text.upper()
    for size in range(max_size, 35, -4):
        f = font("Unbounded-Black.ttf", size)
        lines = wrap_px(draw, text, f, max_w)
        line_h = int(size * 1.2)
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


def make_styled(title, out, photo=None, theme="ai", emotion="sly", color="warm", label="НОВОСТЬ"):
    """Квадратная обложка 1080x1080: целиком видна и в канале, и в миниатюре ленты новостей."""
    dark, acc, acc2 = THEMES.get(theme, THEMES["ai"])
    W = H = SQ
    if photo:
        im = Image.open(photo).convert("RGB")
        k = max(W / im.width, H / im.height)
        im = im.resize((int(im.width * k + 1), int(im.height * k + 1)), Image.LANCZOS)
        x0, y0 = (im.width - W) // 2, (im.height - H) // 2
        im = im.crop((x0, y0, x0 + W, y0 + H))
        duo = _grade(im, dark, acc, (255, 245, 250))
        img = Image.blend(im, duo, 0.72)
    else:
        img = Image.new("RGB", (W, H), dark)
        gd = ImageDraw.Draw(img)
        grid = tuple(int(c * 0.25 + d * 0.75) for c, d in zip(acc, dark))
        for i in range(0, W, 72):
            gd.line([(i, 0), (i, H)], fill=grid, width=1)
            gd.line([(0, i), (W, i)], fill=grid, width=1)
    # затемнение сверху вниз под заголовок
    shade = Image.new("L", (W, H))
    sd = ImageDraw.Draw(shade)
    for y in range(H):
        sd.line([(0, y), (W, y)], fill=int(225 * max(0.0, 1 - y / (H * 0.85)) ** 1.1))
    img = Image.composite(Image.new("RGB", (W, H), dark), img, shade)
    # свечение и кубик справа снизу
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse((640, 640, 1140, 1140), fill=acc + (150,))
    glow = glow.filter(ImageFilter.GaussianBlur(90))
    img.paste(glow, (0, 0), glow)
    cube = Image.open(os.path.join(MASCOT, f"kubik-{color}-{emotion if emotion in EMOTIONS else 'sly'}.png")).convert("RGBA")
    cube = cube.crop(cube.getbbox())
    sc = 300 / max(cube.size)
    cube = cube.resize((int(cube.width * sc), int(cube.height * sc)), Image.LANCZOS)
    img.paste(cube, (W - cube.width - 50, H - cube.height - 50), cube)
    d = ImageDraw.Draw(img)
    # неоновые уголки рамки
    L, th, m = 80, 7, 28
    for (x, y, sx, sy) in [(m, m, 1, 1), (W - m, m, -1, 1), (m, H - m, 1, -1), (W - m, H - m, -1, -1)]:
        d.line([(x, y), (x + sx * L, y)], fill=acc, width=th)
        d.line([(x, y), (x, y + sy * L)], fill=acc, width=th)
    # метка
    lf = font("Manrope-Bold.ttf", 34)
    lw = d.textlength(label.upper(), font=lf)
    d.rounded_rectangle((72, 76, 72 + lw + 52, 76 + 64), radius=32, fill=acc)
    d.text((98, 108), label.upper(), font=lf, fill=dark, anchor="lm")
    # заголовок: очень крупно, чтобы читался в маленькой миниатюре ленты
    tf, lines, lh = fit_title(d, title, W - 150, 560, max_size=150)
    top = 175 + (580 - len(lines) * lh) // 2
    for i, line in enumerate(lines):
        y = top + i * lh
        d.text((78, y + 5), line, font=tf, fill=(0, 0, 0))
        d.text((72, y), line, font=tf, fill=WHITE if i < len(lines) - 1 else acc2)
    sf = font("Manrope-Bold.ttf", 30)
    d.text((74, H - 140), "ИИнсайд", font=sf, fill=acc, anchor="lm")
    d.text((74, H - 100), "новости глазами ИИ", font=font("Manrope-Medium.ttf", 28), fill=(220, 220, 230), anchor="lm")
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
