"""Готовит слои маскота: кубик без глаз (база) + параметры глаз и антенны."""
import cv2, numpy as np, json, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[2]
SRC = ROOT / "design/mascot-concepts/concept3-holo-cube-4k.jpg"
OUT = pathlib.Path(__file__).resolve().parent / "rig"
OUT.mkdir(exist_ok=True)
S = 1200
x0, y0, x1, y1 = 250, 62, 3625, 3437
k = S / (x1 - x0)
im = cv2.resize(cv2.imread(str(SRC))[y0:y1, x0:x1], (S, S), interpolation=cv2.INTER_AREA)
g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
white = (g > 215).astype(np.uint8)
n, lab, st, c = cv2.connectedComponentsWithStats(white)
eyes = []
for i in range(1, n):
    x, y, w, h, a = st[i]
    if a > 15000 * k * k * 4 and 0.6 < w / h < 1.3 and y > 300:
        blob = (lab == i).astype(np.uint8) * 255
        cnts, _ = cv2.findContours(blob, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        (cx, cy), (ew, eh), ang = cv2.fitEllipse(max(cnts, key=cv2.contourArea))
        eyes.append(dict(cx=cx, cy=cy, w=ew, h=eh, angle=ang))
eyes.sort(key=lambda e: e["cx"])
mask = np.zeros((S, S), np.uint8)
for e in eyes:
    cv2.ellipse(mask, ((e["cx"], e["cy"]), (e["w"] + 34, e["h"] + 34), e["angle"]), 255, -1)
base = cv2.inpaint(im, mask, 25, cv2.INPAINT_TELEA)
# выравниваем яркость заплатки по кольцу вокруг неё
ring = cv2.dilate(mask, np.ones((41, 41), np.uint8)) & ~mask
for ch in range(3):
    want = im[..., ch][ring > 0].mean(); have = base[..., ch][mask > 0].mean()
    base[..., ch] = np.where(mask > 0, np.clip(base[..., ch] * (want / max(have, 1)), 0, 255), base[..., ch])
# на заплатку дорисовываем «нейросетку», как во всём кубике
rnd = np.random.default_rng(3)
tex = np.zeros_like(base, np.float32)
for e in eyes:
    pts = []
    while len(pts) < 9:
        u, v = rnd.uniform(-1, 1, 2)
        if u * u + v * v < 0.9:
            a = np.deg2rad(e["angle"]); rx, ry = (e["w"] + 30) / 2, (e["h"] + 30) / 2
            pts.append((e["cx"] + u * rx * np.cos(a) - v * ry * np.sin(a),
                        e["cy"] + u * rx * np.sin(a) + v * ry * np.cos(a)))
    for i, p in enumerate(pts):
        for q in pts[i + 1:]:
            d = np.hypot(p[0] - q[0], p[1] - q[1])
            if d < 150:
                cv2.line(tex, tuple(map(int, p)), tuple(map(int, q)), (150, 230, 120), 1, cv2.LINE_AA)
    for p in pts:
        cv2.circle(tex, tuple(map(int, p)), int(rnd.choice([2, 3, 4])), (230, 255, 200), -1, cv2.LINE_AA)
tex = tex * 0.55 + cv2.GaussianBlur(tex, (0, 0), 4) * 1.2
# лёгкое размытие заплатки, чтобы не было "швов"
soft = cv2.GaussianBlur(cv2.dilate(mask, np.ones((25, 25), np.uint8)), (0, 0), 14).astype(np.float32)[..., None] / 255
base = (base * (1 - soft) + cv2.GaussianBlur(base, (0, 0), 9) * soft).astype(np.uint8)
m3 = (cv2.GaussianBlur(mask, (0, 0), 6).astype(np.float32) / 255)[..., None]
base = np.clip(base + tex * m3 * 0.0, 0, 255).astype(np.uint8)  # сетка на заплатке выключена
# убираем «пол»-свечение под кубиком: тень рисуем сами
fl = np.ones((S, S), np.float32); fl[1075:] = 0
fl = cv2.GaussianBlur(fl, (0, 0), 12)[..., None]
base = (base * fl).astype(np.uint8); im_nofloor = (im * fl).astype(np.uint8)
cv2.imwrite(str(OUT / "cube_base.png"), base)
cv2.imwrite(str(OUT / "cube_nofloor.png"), im_nofloor)
cv2.imwrite(str(OUT / "cube_orig.png"), im)
# антенна: шарик (ярчайшее пятно в верхней трети)
gb = cv2.GaussianBlur(g, (0, 0), 3); gb[S // 3:] = 0
_, _, _, (ax, ay) = cv2.minMaxLoc(gb)
ant = dict(cx=float(ax), cy=float(ay), r=45.0)
json.dump(dict(size=S, eyes=eyes, antenna=ant), open(OUT / "rig.json", "w"), indent=1)
print(json.dumps(dict(eyes=eyes, antenna=ant), indent=1))
