#!/usr/bin/env python3
"""Итоговая звуковая цепочка шаблона ПОРОГ (проверено на ролике «Айсберг знаков зодиака»).

usage:
  audio_build.py voice  <voice.wav> <cuts.json> <out.wav> [--cut A B] [--intro 8] [--gap 3]
  audio_build.py music  <track.mp3> <trim_end_sec> <out_loop.wav> <min_len_sec>

voice: обработка голоса -> де-эссер -> (вырезка оговорки) -> паузы 3 с на стыках блоков -> тишина под интро.
       cuts.json — список точек тишины перед началом каждого блока (секунды исходной озвучки).
music: трек обрезается до места, где он сам затухает, и склеивается в петлю с перетеканием 10 с.
ВАЖНО: тишину под интро добавлять ТОЛЬКО через adelay (склейка с anullsrc давала шипение).
"""
import json, re, subprocess, sys

VOICE_CHAIN = ("highpass=f=70:poles=2,afftdn=nr=6:nf=-60,"
               "equalizer=f=110:t=q:w=0.9:g=3.5,equalizer=f=300:t=q:w=1.2:g=-2.5,"
               "equalizer=f=3500:t=q:w=1.0:g=2.5,highshelf=f=10000:g=2,"
               "deesser=i=0.35:m=0.5:f=0.5,"
               "acompressor=threshold=-22dB:ratio=3:attack=8:release=120:makeup=2")

def run(a): subprocess.run(a, check=True)

def voice(src, cuts_path, out, cut=None, intro=8.0, gap=3.0):
    # 1) обработка + двухпроходная нормализация в ЛИНЕЙНОМ режиме (без «подкачки» пауз)
    run(["ffmpeg", "-v", "error", "-y", "-i", src, "-af", VOICE_CHAIN, "-ar", "48000", "_pre.wav"])
    j = subprocess.run(["ffmpeg", "-hide_banner", "-i", "_pre.wav", "-af",
                        "loudnorm=I=-15:TP=-1.5:LRA=7:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    g = lambda k: re.search(rf'"{k}" : "(-?[0-9.]+)"', j).group(1)
    run(["ffmpeg", "-v", "error", "-y", "-i", "_pre.wav", "-af",
         f"loudnorm=I=-15:TP=-1.5:LRA=7:measured_I={g('input_i')}:measured_TP={g('input_tp')}:"
         f"measured_LRA={g('input_lra')}:measured_thresh={g('input_thresh')}:linear=true", "-ar", "48000", "_norm.wav"])
    # 2) де-эссер: верх >5 кГц сжимается только на «с/ш»
    run(["ffmpeg", "-v", "error", "-y", "-i", "_norm.wav", "-filter_complex",
         "[0]acrossover=split=5000[lo][hi];[hi]acompressor=threshold=-36dB:ratio=4:attack=0.5:release=60:knee=3[hc];"
         "[lo][hc]amix=inputs=2:normalize=0", "-c:a", "pcm_s24le", "-ar", "48000", "_deess.wav"])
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
    fc.append("".join(ins) + f"concat=n={len(ins)}:v=0:a=1,adelay={ms}|{ms}[o]")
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
        intro = float(a[a.index("--intro") + 1]) if "--intro" in a else 8.0
        gap = float(a[a.index("--gap") + 1]) if "--gap" in a else 3.0
        voice(a[2], a[3], a[4], cut, intro, gap)
    else:
        music(a[2], a[3], a[4], a[5])
