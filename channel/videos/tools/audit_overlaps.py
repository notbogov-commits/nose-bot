"""Проверка: текст поверх текста и текст поперёк плашек. Запуск из папки ролика: python3 ../tools/audit_overlaps.py
«плашка NxM» часто ложная (свечение заголовков, кубик) — такие кадры смотреть глазами."""
import sys, numpy as np
sys.path.insert(0, '.'); sys.path.insert(0, '../lib')
import build_full as bf, build_min1 as m, engine
from multiprocessing import Pool
orig = engine.put_text
BOX = []
def pt(frame, text, x, y, fnt="Manrope-Bold", size=48, color=(1,1,1), k=1.0, anchor="lt", glow=0, stroke=0):
    r = orig(frame, text, x, y, fnt, size, color, k, anchor, glow, stroke)
    if r and k > 0.2 and text.strip():
        cw, ch = r
        ox = {"l": 0, "m": cw / 2, "r": cw}[anchor[0]]; oy = {"t": 0, "m": ch / 2, "b": ch}[anchor[1]]
        BOX.append((x - ox, y - oy, x - ox + cw, y - oy + ch, text[:32]))
    return r
orig_over = engine.over
PAN = []
def ov(dst, src, x, y, k=1.0):
    h, w = src.shape[:2]
    if k > 0.5 and 120 < w < 1800 and 50 < h < 1000 and src.shape[2] == 4 and src[h // 2, w // 2, 3] > 0.5:
        PAN.append((x, y, x + w, y + h))
    return orig_over(dst, src, x, y, k)
for mod in (engine, bf, m):
    mod.put_text = pt
    mod.over = ov
def run(ts):
    out = {}
    for t in ts:
        BOX.clear(); PAN.clear()
        bf.make_frame(t)
        bx = list(BOX)
        for a in bx:                                     # текст пересекает край плашки
            for p in PAN:
                ix = min(a[2], p[2]) - max(a[0], p[0]); iy = min(a[3], p[3]) - max(a[1], p[1])
                inside = a[0] >= p[0] - 2 and a[2] <= p[2] + 2 and a[1] >= p[1] - 2 and a[3] <= p[3] + 2
                if ix > 6 and iy > 6 and not inside:
                    out.setdefault((a[4], f"плашка {p[2]-p[0]}x{p[3]-p[1]}"), t)
        for i in range(len(bx)):
            for j in range(i + 1, len(bx)):
                a, b = bx[i], bx[j]
                ix = min(a[2], b[2]) - max(a[0], b[0]); iy = min(a[3], b[3]) - max(a[1], b[1])
                if ix > 6 and iy > 6 and a[4] != b[4]:
                    key = (a[4], b[4])
                    out.setdefault(key, t)
    return out
if __name__ == "__main__":
    ts = list(np.arange(0, bf.TOTAL, 0.25))
    res = {}
    with Pool(4) as p:
        for d in p.map(run, [ts[i::4] for i in range(4)]):
            for kk, v in d.items():
                res[kk] = min(v, res.get(kk, 1e9))
    for kk, t in sorted(res.items(), key=lambda x: x[1]):
        print(f"{t:7.2f}  {kk[0]!r}  ×  {kk[1]!r}")
