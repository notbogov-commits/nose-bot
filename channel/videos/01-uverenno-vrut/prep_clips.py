"""Режет строки озвучки 4–33 на предложения (по паузам), подрезает тишину по краям → audio/clips.json."""
import json, sys, pathlib, subprocess
import numpy as np
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "lib"))
from engine import phrase_times

T = json.load(open(HERE / "audio" / "timings.json"))
SR = 16000
out = {}
for ln in range(4, len(T)):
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
            continue
        s0 = max(st, (a + on[0]) / 100 - 0.06)
        s1 = min(en, (a + on[-1]) / 100 + 0.10)
        res.append([txt, round(s0, 2), round(s1, 2)])
    out[ln] = res
json.dump(out, open(HERE / "audio" / "clips.json", "w"), ensure_ascii=False, indent=1)
for ln, r in out.items():
    print(ln, [(round(b - a, 1), t[:40]) for t, a, b in r])
