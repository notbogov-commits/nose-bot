"""Проверка наложений перед рендером: тексты, плашки и кубик не должны пересекаться.

    cd channel/videos/<ролик> && python3 ../tools/overlaps.py [шаг_сек=0.5] [процессов=4]

Перехватывает put_text / over / mascot_frame, собирает рамки элементов на каждом кадре
и печатает пары, которые пересекаются частично (вложенность «текст внутри плашки» — норма).
"""
import sys, pathlib
from multiprocessing import Pool
sys.path.insert(0, ".")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "lib"))
import engine as en  # noqa: E402
import build_full as bf  # noqa: E402
m = bf.m
W, H = en.W, en.H
REC = []
_put, _over, _mf = en.put_text, en.over, m.mascot_frame


def put_text(frame, s, x, y, fnt="Manrope-Bold", size=48, color=en.WHITE, k=1.0, anchor="lt", glow=0, stroke=0):
    r = _put(frame, s, x, y, fnt, size, color, k, anchor, glow, stroke)
    if r and k > 0.25:
        cw, ch = r
        ox = {"l": 0, "m": cw / 2, "r": cw}[anchor[0]]
        oy = {"t": 0, "m": ch / 2, "b": ch}[anchor[1]]
        REC.append(("текст", (x - ox, y - oy, x - ox + cw, y - oy + ch), s))
    return r


def over(dst, rgba, x, y, k=1.0):
    _over(dst, rgba, x, y, k)
    h, w = rgba.shape[:2]
    if k > 0.25 and 40 <= w < W * 0.9 and 40 <= h < H * 0.9:
        REC.append(("плашка", (x, y, x + w, y + h), f"{w}x{h}"))


def mascot_frame(frame, t, cx, cy, size, track, k=1.0, appear=None):
    _mf(frame, t, cx, cy, size, track, k, appear)
    if k > 0.25:
        s = size * 0.42
        REC.append(("кубик", (cx - s, cy - s, cx + s, cy + s), ""))


for mod in (m, bf):
    mod.put_text, mod.over = put_text, over
m.mascot_frame = mascot_frame


def inter(a, b, pad=4):
    return min(a[2], b[2]) - max(a[0], b[0]) > pad and min(a[3], b[3]) - max(a[1], b[1]) > pad


def inside(a, b, tol=6):
    return a[0] >= b[0] - tol and a[1] >= b[1] - tol and a[2] <= b[2] + tol and a[3] <= b[3] + tol


def check(t):
    REC.clear()
    bf.make_frame(t)
    els = list(REC)
    out = []
    for i in range(len(els)):
        for j in range(i + 1, len(els)):
            (ka, a, sa), (kb, b, sb) = els[i], els[j]
            if not inter(a, b):
                continue
            if ka == "кубик" or kb == "кубик":
                out.append((t, ka, sa, kb, sb))
            elif ka == "текст" and kb == "текст":
                out.append((t, ka, sa, kb, sb))
            elif not (inside(a, b) or inside(b, a)):
                out.append((t, ka, sa, kb, sb))
    return out


if __name__ == "__main__":
    step = float(sys.argv[1]) if len(sys.argv) > 1 else 0.5
    nproc = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    m.ENV = en.envelope(bf.OUT / "full_voice.wav")
    ts = [i * step for i in range(int(bf.TOTAL / step))]
    with Pool(nproc) as p:
        res = p.map(check, ts, chunksize=8)
    seen = {}
    for r in res:
        for t, ka, sa, kb, sb in r:
            key = (ka, sa, kb, sb)
            seen.setdefault(key, []).append(t)
    for (ka, sa, kb, sb), tl in sorted(seen.items(), key=lambda x: x[1][0]):
        print(f"{tl[0]:7.1f}–{tl[-1]:7.1f}  {ka} «{sa}»  ×  {kb} «{sb}»  ({len(tl)} кадр.)")
    print("наложений:", len(seen))
