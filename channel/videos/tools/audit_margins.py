"""Проверка: текст за полями кадра (MARGIN). Запуск из папки ролика: python3 ../tools/audit_margins.py"""
import sys, numpy as np
sys.path.insert(0, '.'); sys.path.insert(0, '../lib')
import build_full as bf, build_min1 as m
import engine
from multiprocessing import Pool
orig = engine.put_text
LOG = []
def pt(frame, text, x, y, fnt="Manrope-Bold", size=48, color=(255,255,255), k=1.0, anchor="lt", glow=0, stroke=0):
    r = orig(frame, text, x, y, fnt, size, color, k, anchor, glow, stroke)
    if r and k > 0.6:
        cw, ch = r
        ox = {"l": 0, "m": cw / 2, "r": cw}[anchor[0]]; oy = {"t": 0, "m": ch / 2, "b": ch}[anchor[1]]
        x0, y0 = x - ox, y - oy
        if x0 < 118 or x0 + cw > 1920 - 118 or y0 < 40 or y0 + ch > 1080 - 40:
            LOG.append((round(x0), round(x0 + cw), round(y0), round(y0 + ch), text[:40]))
    return r
for mod in (engine, bf, m):
    mod.put_text = pt
def run(ts):
    out = {}
    for t in ts:
        LOG.clear()
        bf.make_frame(t)
        for e in LOG:
            out.setdefault(e[-1], (t, e))
    return out
if __name__ == "__main__":
    ts = list(np.arange(0, bf.TOTAL, 0.5))
    chunks = [ts[i::4] for i in range(4)]
    res = {}
    with Pool(4) as p:
        for d in p.map(run, chunks):
            for kk, v in d.items():
                if kk not in res or v[0] < res[kk][0]: res[kk] = v
    for kk, (t, e) in sorted(res.items(), key=lambda x: x[1][0]):
        print(f"{t:7.1f}  x {e[0]}..{e[1]}  y {e[2]}..{e[3]}  {kk}")
