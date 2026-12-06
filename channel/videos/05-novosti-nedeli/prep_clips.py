"""Режет все строки озвучки на предложения (по паузам), подрезает тишину по краям → audio/clips.json."""
import json, sys, pathlib, subprocess
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from engine import silences
import re


def phrase_times(text, path, dur):
    """Предложения → начала. Паузы сопоставляем границам монотонно (динамика), чтобы две границы не сели на одну паузу."""
    parts = [p for p in re.split(r"(?<=[.!?»])\s+(?=[А-ЯЁA-Z«])", text) if p.strip()]
    sil = []
    for a, b in silences(path, d=0.12):
        if sil and a - sil[-1][1] < 0.12:
            sil[-1] = (sil[-1][0], b)
        else:
            sil.append((a, b))
    gaps = [(a + b) / 2 for a, b in sil if 0.15 < a < dur - 0.15]
    tot = sum(len(p) for p in parts)
    guess, acc = [], 0
    for p in parts[:-1]:
        acc += len(p); guess.append(dur * acc / tot)
    n, G = len(guess), len(gaps)
    if n == 0:
        return [(parts[0], 0.0)]
    # D[i][j]: лучшие первые i границ, использовано не больше j пауз; граница может остаться на оценке (штраф 1.2)
    INF = 1e9
    D = [[INF] * (G + 1) for _ in range(n + 1)]
    P = [[None] * (G + 1) for _ in range(n + 1)]
    for j in range(G + 1):
        D[0][j] = 0
    for i in range(1, n + 1):
        for j in range(0, G + 1):
            best, ch = D[i - 1][j] + 1.2, ("guess", j)
            if j > 0 and D[i][j - 1] < best:
                best, ch = D[i][j - 1], ("skip", j - 1)
            if j > 0 and D[i - 1][j - 1] + abs(gaps[j - 1] - guess[i - 1]) < best:
                best, ch = D[i - 1][j - 1] + abs(gaps[j - 1] - guess[i - 1]), ("gap", j - 1)
            D[i][j], P[i][j] = best, ch
    res, i, j = [], n, G
    while i > 0:
        kind, jj = P[i][j]
        if kind == "skip":
            j = jj; continue
        res.append(gaps[jj] if kind == "gap" else guess[i - 1]); i -= 1; j = jj
    res = res[::-1]
    return list(zip(parts, [0.0] + [FIX.get((path.name, i), r) for i, r in enumerate(res)]))


FIX = {("line-25.mp3", 2): 8.3}   # короткая фраза «А пока игры»: пауза 8.3 проверена по огибающей

T = json.load(open(HERE / "audio" / "timings.json"))
SR = 16000
out = {}
for ln in range(0, len(T)):
    path = HERE / T[ln]["file"]
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "s16le", "-"])
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    dur = len(x) / SR
    ph = phrase_times(T[ln]["text"], path, dur)
    hop = 160
    e = np.array([np.abs(x[i:i + hop]).max() for i in range(0, len(x) - hop, hop)])
    res = []
    for j, (txt, st) in enumerate(ph):
        en = ph[j + 1][1] if j + 1 < len(ph) else dur
        a, b = int(st * 100), int(en * 100)
        on = np.where(e[a:b] > 0.03)[0]
        if len(on) == 0:
            s0, s1 = st, en
        else:
            s0 = max(st, (a + on[0]) / 100 - 0.06)
            s1 = min(en, (a + on[-1]) / 100 + 0.10)
        res.append([txt, round(s0, 2), round(s1, 2)])
    out[ln] = res
json.dump(out, open(HERE / "audio" / "clips.json", "w"), ensure_ascii=False, indent=1)
for ln, r in out.items():
    print(ln, [(round(b - a, 1), t[:40]) for t, a, b in r])
