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


def fit_title(draw, text, max_w, max_h):
    """Подбирает самый крупный кегль, при котором заголовок влезает в блок."""
    text = text.upper()
    for size in range(88, 35, -4):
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


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("title")
    p.add_argument("out")
    p.add_argument("--emotion", default="neutral", choices=EMOTIONS)
    p.add_argument("--color", default="cold", choices=("cold", "warm"))
    p.add_argument("--label", default="НОВОСТЬ")
    a = p.parse_args()
    make_card(a.title, a.out, a.emotion, a.color, a.label)
