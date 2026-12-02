#!/usr/bin/env python3
"""Зеркальный маскот с прозрачностью.

Ваш «Основной зеркальный» лежит на Диске как mp4 на чёрном фоне (без альфы).
Картинку берём из него, а альфу — из отражённой основной GIF (геометрия совпадает кадр в кадр).

usage: mirror_alpha.py <Основной.gif> <Основной_зеркальный.mp4> <out.mov>
"""
import glob, os, subprocess, sys, tempfile
import numpy as np
from PIL import Image

gif, mp4, out = sys.argv[1:4]
d = tempfile.mkdtemp()
subprocess.run(["ffmpeg", "-v", "error", "-i", gif, "-vsync", "0", f"{d}/g_%03d.png"], check=True)
subprocess.run(["ffmpeg", "-v", "error", "-i", mp4, "-vsync", "0", f"{d}/u_%03d.png"], check=True)
G, U = sorted(glob.glob(f"{d}/g_*.png")), sorted(glob.glob(f"{d}/u_*.png"))
flipped = [np.asarray(Image.open(p).convert("RGBA").transpose(Image.FLIP_LEFT_RIGHT)).astype(float) for p in G]
luma = lambda a: 0.299 * a[..., 0] + 0.587 * a[..., 1] + 0.114 * a[..., 2]
for i, up in enumerate(U):
    u = np.asarray(Image.open(up).convert("RGB")).astype(float)
    cands = [j for j in (i - 1, i) if 0 <= j < len(flipped)]
    j = min(cands, key=lambda j: np.abs(luma(u)[flipped[j][..., 3] > 128] - luma(flipped[j])[flipped[j][..., 3] > 128]).mean())
    Image.fromarray(np.dstack([u.astype(np.uint8), flipped[j][..., 3].astype(np.uint8)]), "RGBA").save(f"{d}/k_{i + 1:03d}.png")
subprocess.run(["ffmpeg", "-v", "error", "-y", "-framerate", "100/3", "-i", f"{d}/k_%03d.png",
                "-c:v", "qtrle", "-pix_fmt", "argb", out], check=True)
print("ok", out)
