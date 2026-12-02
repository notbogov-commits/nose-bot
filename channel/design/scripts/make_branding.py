"""Аватар (2000x2000) и симметричная шапка (2560x1440) канала ИИнсайд.

Запуск: python3 make_branding.py <папка_со_шрифтами>
Нужны шрифты Unbounded Black и Manrope Bold (Google Fonts).
Исходник маскота: mascot-concepts/concept3-holo-cube-4k.jpg (3840x3840).
"""
import math, random, sys, pathlib
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

ROOT = pathlib.Path(__file__).resolve().parents[1]
FONTS = pathlib.Path(sys.argv[1])
MASCOT = ROOT / "mascot-concepts" / "concept3-holo-cube-4k.jpg"
OUT = ROOT / "channel-art"
OUT.mkdir(exist_ok=True)

BG = (11, 15, 26)
TEAL = (34, 227, 196)
VIOLET = (124, 92, 255)
WHITE = (242, 244, 248)
YELLOW = (255, 210, 63)


def font(name, size):
    for f in FONTS.glob("*.ttf"):
        if " ".join(ImageFont.truetype(str(f), 10).getname()) == name:
            return ImageFont.truetype(str(f), size)
    raise SystemExit(f"нет шрифта {name}")


def network(w, h, n, seed, alpha, line_w, node_scale):
    """Светящиеся нейросвязи на чёрном (для сложения с фоном)."""
    rnd = random.Random(seed)
    layer = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(layer)
    pts = [(rnd.uniform(0, w), rnd.uniform(0, h)) for _ in range(n)]
    maxd = (w * h / n) ** 0.5 * 1.6
    for i, a in enumerate(pts):
        for b in pts[i + 1:]:
            dist = math.dist(a, b)
            if dist < maxd:
                k = (1 - dist / maxd) * 0.55 * alpha
                col = TEAL if rnd.random() < 0.75 else VIOLET
                d.line([a, b], fill=tuple(int(c * k) for c in col), width=line_w)
    for p in pts:
        col = TEAL if rnd.random() < 0.8 else VIOLET
        r = rnd.choice([3, 4, 5, 7]) * node_scale
        d.ellipse([p[0] - r, p[1] - r, p[0] + r, p[1] + r],
                  fill=tuple(int(c * alpha) for c in col))
    return ImageChops.add(layer, layer.filter(ImageFilter.GaussianBlur(6 * node_scale)))


def radial(w, h, cx, cy, radius, color, strength):
    g = Image.new("L", (w, h), 0)
    ImageDraw.Draw(g).ellipse([cx - radius, cy - radius, cx + radius, cy + radius], fill=255)
    g = g.filter(ImageFilter.GaussianBlur(radius * 0.6)).point(lambda v: int(v * strength))
    return Image.composite(Image.new("RGB", (w, h), color), Image.new("RGB", (w, h)), g)


def clean(img):
    """Убирает собственный фон картинки маскота, чтобы не было видно квадрата."""
    w, h = img.size
    corners = [img.getpixel(p) for p in [(5, 5), (w - 6, 5), (5, h - 6), (w - 6, h - 6)]]
    bgc = tuple(max(c[i] for c in corners) + 6 for i in range(3))
    out = ImageChops.subtract(img, Image.new("RGB", img.size, bgc))
    fade = Image.new("L", img.size, 0)
    ImageDraw.Draw(fade).ellipse([w * 0.04, 0, w * 0.96, h * 0.98], fill=255)
    fade = fade.filter(ImageFilter.GaussianBlur(w * 0.06))
    return Image.composite(out, Image.new("RGB", img.size), fade)


def screen(dst, src, pos):
    box = (pos[0], pos[1], pos[0] + src.width, pos[1] + src.height)
    dst.paste(ImageChops.screen(dst.crop(box), src), box[:2])


mascot = Image.open(MASCOT).convert("RGB")
mascot_sq = mascot.crop((250, 62, 3625, 3437))  # кубик с антенной по центру
mascot_clean = clean(mascot_sq)

# ---------------- Аватар 2000x2000 ----------------
A = 2000
av = Image.new("RGB", (A, A), BG)
av = ImageChops.add(av, network(A, A, 40, 7, 0.35, 5, 2.5))
av = ImageChops.add(av, radial(A, A, A // 2, int(A * 0.525), int(A * 0.41), TEAL, 0.18))
screen(av, mascot_sq.resize((A, A), Image.LANCZOS), (0, 0))
av.save(OUT / "avatar-2000.jpg", quality=95)

# ---------------- Шапка 2560x1440 (симметричная) ----------------
W, H = 2560, 1440
SAFE = (507, 508, 2053, 931)  # 1546x423: видно на всех устройствах
CX = W // 2

# фон: левая половина сети + её зеркало = идеальная симметрия
half = network(W // 2, H, 85, 42, 0.55, 2, 1)
net = Image.new("RGB", (W, H))
net.paste(half, (0, 0))
net.paste(half.transpose(Image.FLIP_LEFT_RIGHT), (W // 2, 0))
bn = ImageChops.add(Image.new("RGB", (W, H), BG), net)

# спокойная зона под текстом
calm = Image.new("L", (W, H), 0)
ImageDraw.Draw(calm).rounded_rectangle(
    [SAFE[0] - 60, SAFE[1] - 70, SAFE[2] + 60, SAFE[3] + 70], 220, fill=200)
calm = calm.filter(ImageFilter.GaussianBlur(110))
bn = Image.composite(Image.new("RGB", (W, H), BG), bn, calm)
bn = ImageChops.add(bn, radial(W, H, CX, 560, 300, TEAL, 0.16))
bn = ImageChops.add(bn, radial(W, H, CX, 760, 620, VIOLET, 0.07))

d = ImageDraw.Draw(bn)
fl = font("Unbounded Black", 124)
fs = font("Manrope Bold", 40)
fp = font("Manrope Bold", 28)

# размеры элементов стопки
MS = 190  # маскот
lb = d.textbbox((0, 0), "ИИнсайд", font=fl)
sb = d.textbbox((0, 0), "Нейросети изнутри — без хайпа и без воды", font=fs)
pills = [("Разборы", TEAL), ("Эксперименты", VIOLET), ("Сравнения", YELLOW)]
PH, PPAD, PGAP = 46, 22, 16
G1, G2, G3 = 4, 18, 22
mascot_vis = int(MS * 0.80)  # видимая высота кубика внутри кадра маскота
stack_h = mascot_vis + G1 + (lb[3] - lb[1]) + G2 + (sb[3] - sb[1]) + G3 + PH
y = (SAFE[1] + SAFE[3]) // 2 - stack_h // 2

# маскот по центру
m = clean(mascot_sq).resize((MS, MS), Image.LANCZOS)
screen(bn, m, (CX - MS // 2, y - int(MS * 0.08)))
y += mascot_vis + G1

# логотип: «ИИ» бирюзовые со свечением, «нсайд» белые
ii_w = d.textlength("ИИ", font=fl)
logo_w = lb[2] - lb[0]
lx = CX - logo_w / 2 - lb[0]
ly = y - lb[1]
glow = Image.new("RGB", (W, H))
ImageDraw.Draw(glow).text((lx, ly), "ИИ", font=fl, fill=TEAL)
bn = ImageChops.add(bn, glow.filter(ImageFilter.GaussianBlur(16)).point(lambda v: int(v * 0.8)))
d = ImageDraw.Draw(bn)
d.text((lx, ly), "ИИ", font=fl, fill=TEAL)
d.text((lx + ii_w, ly), "нсайд", font=fl, fill=WHITE)
y += (lb[3] - lb[1]) + G2

# слоган
sw = sb[2] - sb[0]
d.text((CX - sw / 2 - sb[0], y - sb[1]), "Нейросети изнутри — без хайпа и без воды",
       font=fs, fill=WHITE)
y += (sb[3] - sb[1]) + G3

# рубрики
widths = [d.textlength(t, font=fp) + 2 * PPAD for t, _ in pills]
x = CX - (sum(widths) + PGAP * (len(pills) - 1)) / 2
for (label, col), w in zip(pills, widths):
    d.rounded_rectangle([x, y, x + w, y + PH], PH // 2, outline=col, width=3)
    tb = d.textbbox((0, 0), label, font=fp)
    d.text((x + (w - (tb[2] - tb[0])) / 2 - tb[0], y + (PH - (tb[3] - tb[1])) / 2 - tb[1]),
           label, font=fp, fill=col)
    x += w + PGAP
bottom = y + PH

bn.save(OUT / "banner-2560x1440.jpg", quality=95)

# проверки
top = (SAFE[1] + SAFE[3]) // 2 - stack_h // 2
assert top >= SAFE[1] and bottom <= SAFE[3], (top, bottom)
assert lx + lb[0] >= SAFE[0] and lx + lb[2] <= SAFE[2]
print(f"стопка: y {top}..{bottom} (зона {SAFE[1]}..{SAFE[3]}), логотип {int(logo_w)}px")

# превью для проверки (не загружать на YouTube)
PRE = ROOT / "previews"
PRE.mkdir(exist_ok=True)
bn.crop(SAFE).save(PRE / "banner-on-phone.jpg", quality=88)
bn.crop((0, SAFE[1], W, SAFE[3])).save(PRE / "banner-on-desktop.jpg", quality=88)
