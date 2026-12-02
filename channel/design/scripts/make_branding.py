"""Собирает аватар и баннер канала ИИнсайд из концепта маскота №3.

Запуск: python3 make_branding.py <папка_со_шрифтами>
Шрифты: Unbounded Black, Manrope Medium/Bold (Google Fonts).
"""
import math, random, sys, pathlib
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

ROOT = pathlib.Path(__file__).resolve().parents[1]
FONTS = pathlib.Path(sys.argv[1])
MASCOT = ROOT / "mascot-concepts" / "concept3-holo-cube.jpg"
OUT = ROOT / "channel-art"; OUT.mkdir(exist_ok=True)

BG = (11, 15, 26); TEAL = (34, 227, 196); VIOLET = (124, 92, 255)
WHITE = (242, 244, 248); YELLOW = (255, 210, 63); GRAY = (150, 160, 185)

def font(name, size):
    for f in FONTS.glob("*.ttf"):
        if " ".join(ImageFont.truetype(str(f), 10).getname()) == name:
            return ImageFont.truetype(str(f), size)
    raise SystemExit(f"нет шрифта {name}")

def network(w, h, n, seed, alpha=1.0, avoid=None):
    """Фон из светящихся нейросвязей."""
    rnd = random.Random(seed)
    layer = Image.new("RGB", (w, h), (0, 0, 0))
    d = ImageDraw.Draw(layer)
    pts = [(rnd.uniform(0, w), rnd.uniform(0, h)) for _ in range(n)]
    maxd = (w * h / n) ** 0.5 * 1.6
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            dist = math.dist(a, b)
            if dist < maxd:
                k = (1 - dist / maxd) * 0.55 * alpha
                col = TEAL if rnd.random() < 0.75 else VIOLET
                d.line([a, b], fill=tuple(int(c * k) for c in col), width=2)
    for p in pts:
        col = TEAL if rnd.random() < 0.8 else VIOLET
        r = rnd.choice([3, 4, 5, 7])
        d.ellipse([p[0]-r, p[1]-r, p[0]+r, p[1]+r], fill=tuple(int(c*alpha) for c in col))
    glow = layer.filter(ImageFilter.GaussianBlur(6))
    return ImageChops.add(layer, glow)

def radial(w, h, cx, cy, radius, color, strength):
    """Мягкое цветное свечение."""
    g = Image.new("L", (w, h), 0)
    ImageDraw.Draw(g).ellipse([cx-radius, cy-radius, cx+radius, cy+radius], fill=255)
    g = g.filter(ImageFilter.GaussianBlur(radius * 0.6))
    col = Image.new("RGB", (w, h), color)
    return Image.composite(col, Image.new("RGB", (w, h), (0, 0, 0)), g.point(lambda v: int(v * strength)))

def base(w, h, seed, n, net_alpha):
    img = Image.new("RGB", (w, h), BG)
    img = ImageChops.add(img, network(w, h, n, seed, net_alpha))
    return img

def screen(dst, src, pos):
    """Накладывает светящийся маскот (тёмный фон исчезает)."""
    region = dst.crop((pos[0], pos[1], pos[0]+src.width, pos[1]+src.height))
    dst.paste(ImageChops.screen(region, src), pos)

mascot = Image.open(MASCOT).convert("RGB")
# кадр вокруг кубика с антенной
mascot_sq = mascot.crop((100, 25, 1450, 1375))

def clean(img):
    """Убирает собственный фон картинки: вычитаем цвет фона и гасим края,
    чтобы при наложении не было видно квадрата."""
    w, h = img.size
    corners = [img.getpixel(p) for p in [(5, 5), (w-6, 5), (5, h-6), (w-6, h-6)]]
    bgc = tuple(max(c[i] for c in corners) + 6 for i in range(3))
    out = ImageChops.subtract(img, Image.new("RGB", img.size, bgc))
    fade = Image.new("L", img.size, 0)
    ImageDraw.Draw(fade).ellipse([w*0.04, h*0.0, w*0.96, h*0.98], fill=255)
    fade = fade.filter(ImageFilter.GaussianBlur(w * 0.06))
    return Image.composite(out, Image.new("RGB", img.size, (0, 0, 0)), fade)

mascot_clean = clean(mascot_sq)

# ---------- Аватар 800x800 ----------
av = base(800, 800, 7, 40, 0.35)
av = ImageChops.add(av, radial(800, 800, 400, 420, 330, TEAL, 0.18))
m = mascot_sq.resize((800, 800), Image.LANCZOS)
screen(av, m, (0, 0))
av.save(OUT / "avatar-800.png")

# превью: круг в маленьком размере, как в ленте
prev = Image.new("RGB", (360, 120), (255, 255, 255))
for i, s in enumerate([98, 48, 24]):
    a = av.resize((s, s), Image.LANCZOS)
    mask = Image.new("L", (s, s), 0); ImageDraw.Draw(mask).ellipse([0, 0, s-1, s-1], fill=255)
    prev.paste(a, (10 + i * 120, 60 - s // 2), mask)
prev.save(OUT / "avatar-preview-sizes.png")

# ---------- Баннер 2560x1440 ----------
W, H = 2560, 1440
SAFE = (507, 508, 2053, 931)  # 1546x423 по центру, видно на всех устройствах
bn = base(W, H, 42, 170, 0.55)
# затемняем середину, чтобы текст читался
calm = Image.new("L", (W, H), 0)
ImageDraw.Draw(calm).rounded_rectangle([SAFE[0]-120, SAFE[1]-80, SAFE[2]+120, SAFE[3]+80], 200, fill=170)
calm = calm.filter(ImageFilter.GaussianBlur(90))
bn = Image.composite(Image.new("RGB", (W, H), BG), bn, calm)
bn = ImageChops.add(bn, radial(W, H, 760, 720, 330, TEAL, 0.20))
bn = ImageChops.add(bn, radial(W, H, 1500, 700, 520, VIOLET, 0.10))

# маскот слева в безопасной зоне
ms = 470
m = mascot_clean.resize((ms, ms), Image.LANCZOS)
screen(bn, m, (SAFE[0] + 20, (SAFE[1] + SAFE[3]) // 2 - ms // 2 - 5))

# логотип «ИИнсайд»
d = ImageDraw.Draw(bn)
fl = font("Unbounded Black", 150)
x0 = SAFE[0] + 20 + ms + 40
y0 = SAFE[1] + 55
ii_w = d.textlength("ИИ", font=fl)
# свечение под «ИИ»
glow = Image.new("RGB", (W, H), (0, 0, 0))
ImageDraw.Draw(glow).text((x0, y0), "ИИ", font=fl, fill=TEAL)
bn = ImageChops.add(bn, glow.filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.8)))
d = ImageDraw.Draw(bn)
d.text((x0, y0), "ИИ", font=fl, fill=TEAL)
d.text((x0 + ii_w, y0), "нсайд", font=fl, fill=WHITE)
logo_w = ii_w + d.textlength("нсайд", font=fl)

# слоган
fs = font("Manrope Bold", 46)
d.text((x0 + 6, y0 + 205), "Нейросети изнутри — без хайпа и без воды", font=fs, fill=WHITE)

# рубрики-плашки
fp = font("Manrope Bold", 32)
x = x0 + 6; y = y0 + 285
for label, col in [("Разборы", TEAL), ("Эксперименты", VIOLET), ("Сравнения", YELLOW)]:
    tw = d.textlength(label, font=fp)
    d.rounded_rectangle([x, y, x + tw + 44, y + 54], 27, outline=col, width=3)
    d.text((x + 22, y + 8), label, font=fp, fill=col)
    x += tw + 44 + 18

# справа за пределами безопасной зоны (видно на ПК и ТВ)
fr = font("Manrope Bold", 36)
for i, line in enumerate(["Новые ролики", "каждую неделю"]):
    tw = d.textlength(line, font=fr)
    d.text((W - 90 - tw, 760 + i * 48), line, font=fr, fill=GRAY)

bn.save(OUT / "banner-2560x1440.jpg", quality=92)

# превью: что видно на телефоне (безопасная зона) и на ПК (2560x423 по центру)
bn.crop(SAFE).save(OUT / "banner-preview-mobile.jpg", quality=88)
bn.crop((0, 508, 2560, 931)).resize((1280, 212)).save(OUT / "banner-preview-desktop.jpg", quality=88)

# водяной знак 150x150
wm = av.resize((150, 150), Image.LANCZOS); wm.save(OUT / "watermark-150.png")
print("готово:", *sorted(p.name for p in OUT.iterdir()))
print("ширина логотипа", int(logo_w), "конец текста", int(x0 + logo_w), "граница", SAFE[2])
