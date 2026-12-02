#!/usr/bin/env python3
# Soft dust motes floating slowly back and forth (seamless 24s loop). RGBA raw frames -> stdout.
import numpy as np, sys
W, H, FPS, SEC = 1920, 1080, 30, 24
rng = np.random.default_rng(11)
N = 34
bx, by = rng.uniform(0, W, N), rng.uniform(0, H, N)
# integer cycles per loop => seamless
fx1, fy1 = rng.integers(1, 3, N), rng.integers(1, 3, N)
ax, ay = rng.uniform(40, 160, N), rng.uniform(30, 120, N)
px, py, pa = rng.uniform(0, 6.28, (3, N))
size = np.where(rng.random(N) < 0.2, rng.uniform(7, 13, N), rng.uniform(1.6, 3.8, N))
alpha = np.where(size > 6, rng.uniform(0.05, 0.10, N), rng.uniform(0.14, 0.32, N))
fa = rng.integers(1, 4, N)
R = 30
yy, xx = np.mgrid[-R:R + 1, -R:R + 1]
for f in range(FPS * SEC):
    t = f / (FPS * SEC) * 2 * np.pi
    a = np.zeros((H, W), np.float32)
    for i in range(N):
        x = bx[i] + ax[i] * np.sin(fx1[i] * t + px[i])
        y = by[i] + ay[i] * np.sin(fy1[i] * t + py[i])
        tw = 0.55 + 0.45 * np.sin(fa[i] * t + pa[i])          # slow twinkle
        s = size[i]
        blob = np.exp(-(xx ** 2 + yy ** 2) / (2 * s * s)) * alpha[i] * tw
        xi, yi = int(x) - R, int(y) - R
        x0, y0 = max(xi, 0), max(yi, 0); x1, y1 = min(xi + 2 * R + 1, W), min(yi + 2 * R + 1, H)
        if x1 <= x0 or y1 <= y0: continue
        a[y0:y1, x0:x1] += blob[y0 - yi:y1 - yi, x0 - xi:x1 - xi]
    rgba = np.empty((H, W, 4), np.uint8)
    rgba[..., 0], rgba[..., 1], rgba[..., 2] = 245, 240, 228
    rgba[..., 3] = (np.clip(a, 0, 1) * 255).astype(np.uint8)
    sys.stdout.buffer.write(rgba.tobytes())
