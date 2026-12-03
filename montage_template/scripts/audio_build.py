#!/usr/bin/env python3
"""Итоговая звуковая цепочка шаблона ПОРОГ (проверено на ролике «Айсберг знаков зодиака»).

usage:
  audio_build.py voice  <voice.wav> <cuts.json> <out.wav> [--cut A B] [--intro 0] [--gap 3]
  audio_build.py music  <track.mp3> <trim_end_sec> <out_loop.wav> <min_len_sec>

voice: эквалайзер под эталон -> компрессия -> согласные -> громкость -> (вырезка оговорки) -> паузы 3 с на стыках блоков -> тишина под интро.
       cuts.json — список точек тишины перед началом каждого блока (секунды исходной озвучки).
music: трек обрезается до места, где он сам затухает, и склеивается в петлю с перетеканием 10 с.
ВАЖНО: тишину под интро добавлять ТОЛЬКО через adelay (склейка с anullsrc давала шипение).
"""
import json, re, subprocess, sys

import os
# Утверждено автором после «Айсберга сновидений» («сейчас идеально звучит»), заменяет вариант E.
# 1) эквалайзер-подгонка под эталон автора (assets/voice_eq_ir.wav, сделан scripts/voice_match.py 0.85):
#    меньше середины 0.7–4.5 кГц, больше тела 150–400 Гц и воздуха 5–12 кГц;
# 2) мягкая компрессия 2:1; 3) параллельная подтяжка тихих согласных 1.1–5.5 кГц на −15 дБ (иначе пропадает «х»);
# БЕЗ шумодава (afftdn съедал «х» на ~18 дБ) и без де-эссера.
IR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "voice_eq_ir.wav")
VOICE_GRAPH = ("[0]aresample=48000:resampler=soxr:precision=28,aformat=sample_fmts=fltp:channel_layouts=mono[s];"
               "[s][1]afir=gtype=none[x];"
               "[x]volume=1.1dB,acompressor=threshold=-20dB:ratio=2:attack=12:release=200:knee=8:makeup=1.5,asplit[m][p];"
               "[p]highpass=f=1100:poles=2,lowpass=f=5500:poles=2,"
               "acompressor=threshold=-45dB:ratio=6:attack=1:release=60:knee=4:makeup=8,volume=-15dB[pc];"
               "[m][pc]amix=inputs=2:normalize=0")
def run(a): subprocess.run(a, check=True)

def voice(src, cuts_path, out, cut=None, intro=0.0, gap=3.0):
    # 1) эквалайзер + компрессия + согласные (32-бит float)
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-i", IR, "-filter_complex", VOICE_GRAPH, "-c:a", "pcm_f32le", "_pre.wav"])
    # 2) громкость до −15.2 LUFS усилением + мягкий лимитер (−1.5 дБ)
    j = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", "_pre.wav", "-af", "ebur128", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    gain = -15.2 - float(re.findall(r"I:\s+(-?[0-9.]+) LUFS", j)[-1])
    run(["ffmpeg", "-v", "error", "-y", "-i", "_pre.wav", "-af",
         f"volume={gain}dB,alimiter=limit=0.84:attack=3:release=60:level=false", "-c:a", "pcm_s24le", "-ar", "48000", "_deess.wav"])
    srcw, cuts = "_deess.wav", json.load(open(cuts_path))
    # 3) вырезка оговорки строго по паузам (A,B — секунды исходника; проверять по энергии, не задевать слова)
    if cut:
        a, b = cut
        run(["ffmpeg", "-v", "error", "-y", "-i", srcw, "-filter_complex",
             f"[0]atrim=end={a},asetpts=PTS-STARTPTS[x];[0]atrim=start={b},asetpts=PTS-STARTPTS[y];[x][y]acrossfade=d=0.01",
             "-c:a", "pcm_s24le", "-ar", "48000", "_cut.wav"])
        srcw = "_cut.wav"; cuts = [c - (b - a) if c >= b else c for c in cuts]
    # 4) паузы на стыках блоков + 5) задержка под интро
    pts = [0] + cuts; fc, ins = [], []
    for i, a in enumerate(pts):
        b = pts[i + 1] if i + 1 < len(pts) else None
        fc.append(f"[0:a]atrim=start={a}" + (f":end={b}" if b else "") + f",asetpts=PTS-STARTPTS[s{i}]"); ins.append(f"[s{i}]")
        if b: fc.append(f"aevalsrc=0|0:d={gap}:s=48000[z{i}]"); ins.append(f"[z{i}]")
    ms = int(intro * 1000)
    fc.append("".join(ins) + f"concat=n={len(ins)}:v=0:a=1" + (f",adelay={ms}|{ms}" if ms else "") + "[o]")
    run(["ffmpeg", "-v", "error", "-y", "-i", srcw, "-filter_complex", ";".join(fc), "-map", "[o]",
         "-c:a", "pcm_s24le", "-ar", "48000", "-ac", "2", out])

def music(track, trim_end, out, min_len):
    run(["ffmpeg", "-v", "error", "-y", "-i", track, "-t", str(trim_end), "-ar", "48000", "-ac", "2", "_m1.wav"])
    n = max(2, int(float(min_len) // (float(trim_end) - 10)) + 1)
    ins = sum([["-i", "_m1.wav"] for _ in range(n)], [])
    fc, prev = [], "[0]"
    for i in range(1, n):
        lab = f"[c{i}]" if i < n - 1 else ""
        fc.append(f"{prev}[{i}]acrossfade=d=10:c1=qsin:c2=qsin{lab}"); prev = f"[c{i}]"
    run(["ffmpeg", "-v", "error", "-y", *ins, "-filter_complex", ";".join(fc), out])

if __name__ == "__main__":
    a = sys.argv
    if a[1] == "voice":
        cut = [float(a[a.index("--cut") + 1]), float(a[a.index("--cut") + 2])] if "--cut" in a else None
        intro = float(a[a.index("--intro") + 1]) if "--intro" in a else 0.0
        gap = float(a[a.index("--gap") + 1]) if "--gap" in a else 3.0
        voice(a[2], a[3], a[4], cut, intro, gap)
    else:
        music(a[2], a[3], a[4], a[5])
