"""Аватар (2000x2000) и симметричная шапка (2560x1440) канала ИИнсайд.

Запуск: python3 make_branding.py <папка_со_шрифтами>
Нужны шрифты Unbounded Black и Manrope Bold (Google Fonts).
Исходник маскота: mascot-concepts/concept3-holo-cube-4k.jpg (3840x3840).
"""
import math, os, random, sys, pathlib
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

ROOT = pathlib.Path(__file__).resolve().parents[1]
FONTS = pathlib.Path(sys.argv[1])
MASCOT = ROOT / "mascot-concepts" / "concept3-holo-cube-4k.jpg"
OUT = pathlib.Path(os.environ.get("BANNER_OUT", ROOT / "channel-art"))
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


def network(w, h, n, seed, alpha, line_w, node_scale, xmax=None):
    """Светящиеся нейросвязи на чёрном (для сложения с фоном)."""
    rnd = random.Random(seed)
    layer = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(layer)
    pts = [(rnd.uniform(0, xmax or w), rnd.uniform(0, h)) for _ in range(n)]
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

# ---------------- Шапка 2560x1440 ----------------
# Зоны по шаблону YouTube (PSD): ТВ 2560x1440, ПК 2560x423,
# планшет 1855x423, безопасная зона (ПК и телефон) 1546x423 — всё по центру.
W, H = 2560, 1440
SAFE = (507, 508, 2053, 931)
CX, CY = W // 2, (SAFE[1] + SAFE[3]) // 2
TAGLINE = "Нейросети изнутри — без хайпа и воды"
LOGO_A, LOGO_B = "ИИ", "нсайд"

# фон: глубокий синий + едва заметная симметричная сеть по краям
half = network(W // 2, H, 60, 42, 0.30, 2, 1, xmax=W // 2 - 80)
net = Image.new("RGB", (W, H))
net.paste(half, (0, 0))
net.paste(half.transpose(Image.FLIP_LEFT_RIGHT), (W // 2, 0))
calm = Image.new("L", (W, H), 0)  # центр полностью чистый
ImageDraw.Draw(calm).rounded_rectangle([SAFE[0] - 40, SAFE[1] - 120, SAFE[2] + 40, SAFE[3] + 120],
                                       260, fill=255)
calm = calm.filter(ImageFilter.GaussianBlur(160))
net = Image.composite(Image.new("RGB", (W, H)), net, calm)
bn = ImageChops.add(Image.new("RGB", (W, H), BG), net)
bn = ImageChops.add(bn, radial(W, H, CX, CY, 700, VIOLET, 0.06))

# элементы
d = ImageDraw.Draw(bn)
K = 0.88 if os.environ.get("POROG", "eyebrow") == "pill" else 1.0   # группа меньше, если значок снизу
fl = font("Unbounded Black", round(168 * K))
fs = font("Manrope Bold", round(46 * K))
lb = d.textbbox((0, 0), LOGO_A + LOGO_B, font=fl)
sb = d.textbbox((0, 0), TAGLINE, font=fs)
logo_w, logo_h = lb[2] - lb[0], lb[3] - lb[1]
tag_w, tag_h = sb[2] - sb[0], sb[3] - sb[1]
GAP_T = round(34 * K)                      # между названием и слоганом
text_w = max(logo_w, tag_w)
text_h = logo_h + GAP_T + tag_h
# значок «от создателей ПОРОГ»: аватар (голова с красным глазом) в красном кольце + подпись
# POROG = eyebrow (капсула над названием) | tag (строка над названием, без капсулы) | pill (капсула по центру снизу) | off
POROG = os.environ.get("POROG", "eyebrow")
GREY = (150, 160, 182)
RED = (255, 77, 109)


def porog_badge(pill):
    """Значок как RGBA-картинка: [аватар] ОТ СОЗДАТЕЛЕЙ  ПОРОГ, при pill — в стеклянной капсуле."""
    SS = 3                                              # рисуем крупно, потом уменьшаем (ровные края)
    PH, AV = 58, 42                                     # высота капсулы, диаметр аватара
    fb = font("Manrope Bold", 22 * SS)
    fp = font("Unbounded Black", 24 * SS)
    tmp = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    wb, wp = tmp.textlength("ОТ СОЗДАТЕЛЕЙ", font=fb), tmp.textlength("ПОРОГ", font=fp)
    pl = (PH - AV) // 2 if pill else 0
    pr = 24 if pill else 0
    w = int((pl + AV + 14 + pr) * SS + wb + 12 * SS + wp)
    h = PH * SS
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d_ = ImageDraw.Draw(im)
    if pill:
        d_.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=(255, 255, 255, 14),
                             outline=(255, 255, 255, 46), width=2 * SS)
    src = Image.open(ROOT.parent / "videos/01-uverenno-vrut/assets/porog-avatar.png").convert("RGBA")
    src = src.crop((150, 70, 470, 390))                 # голова и глаз: читается даже в 40 px
    A = AV * SS
    src = src.resize((A, A), Image.LANCZOS)
    mk = Image.new("L", (A, A), 0)
    ImageDraw.Draw(mk).ellipse([0, 0, A - 1, A - 1], fill=255)
    src.putalpha(mk)
    ax, ay = pl * SS, (h - A) // 2
    im.alpha_composite(src, (ax, ay))
    d_.ellipse([ax, ay, ax + A - 1, ay + A - 1], outline=RED + (230,), width=2 * SS)
    x = ax + A + 14 * SS
    d_.text((x, h // 2), "ОТ СОЗДАТЕЛЕЙ", font=fb, fill=GREY + (255,), anchor="lm")
    d_.text((x + wb + 12 * SS, h // 2 + SS), "ПОРОГ", font=fp, fill=RED + (255,), anchor="lm")
    return im.resize((w // SS, h // SS), Image.LANCZOS)


badge = porog_badge(POROG in ("eyebrow", "pill")) if POROG != "off" else None
GAP_E = 26                      # от значка до названия / до группы
if POROG in ("eyebrow", "tag"):
    text_h += badge.height + GAP_E
shift = (badge.height + GAP_E) // 2 if POROG == "pill" else 0
CYG = CY - shift                # центр группы «маскот + текст»

# маскот: точные границы видимой части, чтобы центрировать по факту, а не по кадру
MS = round(360 * K)
m = clean(mascot_sq).resize((MS, MS), Image.LANCZOS)
mb = m.convert("L").point(lambda v: 255 if v > 40 else 0).getbbox()
m_w, m_h = mb[2] - mb[0], mb[3] - mb[1]
GAP_M = round(70 * K)                      # между маскотом и текстом

group_w = m_w + GAP_M + text_w
gx = CX - group_w // 2          # группа по центру по горизонтали

# свечение за маскотом
mcx = gx + m_w // 2
bn = ImageChops.add(bn, radial(W, H, mcx, CYG, 260, TEAL, 0.16))
screen(bn, m, (gx - mb[0], CYG - m_h // 2 - mb[1]))

# текстовый блок по центру по вертикали
tx = gx + m_w + GAP_M
ty = CYG - text_h // 2
ty_logo = ty + (badge.height + GAP_E if POROG in ("eyebrow", "tag") else 0)
lx, ly = tx - lb[0], ty_logo - lb[1]
ii_w = d.textlength(LOGO_A, font=fl)
glow = Image.new("RGB", (W, H))
ImageDraw.Draw(glow).text((lx, ly), LOGO_A, font=fl, fill=TEAL)
bn = ImageChops.add(bn, glow.filter(ImageFilter.GaussianBlur(18)).point(lambda v: int(v * 0.7)))
d = ImageDraw.Draw(bn)
d.text((lx, ly), LOGO_A, font=fl, fill=TEAL)
d.text((lx + ii_w, ly), LOGO_B, font=fl, fill=WHITE)
d.text((tx - sb[0], ty_logo + logo_h + GAP_T - sb[1]), TAGLINE, font=fs, fill=(200, 208, 222))

group_bottom = max(CYG + m_h // 2, ty + text_h)
if badge is not None:
    if POROG in ("eyebrow", "tag"):
        bx, by = tx, ty                                  # по левому краю текста, над названием
    else:
        bx, by = CX - badge.width // 2, group_bottom + GAP_E
        group_bottom = by + badge.height
    bn = bn.convert("RGBA")
    bn.alpha_composite(badge, (int(bx), int(by)))
    bn = bn.convert("RGB")

bn.save(OUT / "banner-2560x1440.jpg", quality=95)

# проверки: всё внутри безопасной зоны и с полями
left, right = gx, gx + group_w
top = min(CYG - m_h // 2, ty)
bottom = group_bottom
assert SAFE[0] < left and right < SAFE[2] and SAFE[1] < top and bottom < SAFE[3]
print(f"группа x {left}..{right} (поля {left - SAFE[0]} / {SAFE[2] - right}), "
      f"y {top}..{bottom} (поля {top - SAFE[1]} / {SAFE[3] - bottom})")

# превью для проверки (на YouTube не загружать)
PRE = OUT / "previews" if "BANNER_OUT" in os.environ else ROOT / "previews"
PRE.mkdir(exist_ok=True)
bn.crop(SAFE).save(PRE / "banner-on-phone.jpg", quality=88)
bn.crop((0, SAFE[1], W, SAFE[3])).save(PRE / "banner-on-desktop.jpg", quality=88)
tpl = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else None
if tpl and tpl.exists():  # наложение шаблона зон из PSD
    t = Image.open(tpl).convert("RGB").resize((W, H))
    Image.blend(bn, t, 0.45).save(PRE / "banner-with-zones.jpg", quality=85)
