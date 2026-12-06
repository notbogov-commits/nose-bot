"""Режет audio/raw/full.mp3 на строки по timings.json (full_start, duration), обработка «вариант B»,
обновляет длительности в timings.json. Затем: python3 prep_clips.py"""
import json, subprocess, pathlib
HERE = pathlib.Path(__file__).resolve().parent
T = json.load(open(HERE / "audio" / "timings.json"))
(HERE / "audio" / "lines").mkdir(exist_ok=True)
for t in T:
    out = HERE / t["file"]
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-ss", str(t["full_start"]), "-t", str(t.get("raw_duration", t["duration"])),
                    "-i", str(HERE / "audio" / "raw" / "full.mp3"),
                    "-af", "asetrate=44100*1.15,aresample=44100,atempo=0.92", "-c:a", "libmp3lame", "-q:a", "2", str(out)], check=True)
    t.setdefault("raw_duration", t["duration"])
    t["duration"] = round(float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                                                         "-of", "csv=p=0", str(out)])), 3)
json.dump(T, open(HERE / "audio" / "timings.json", "w"), ensure_ascii=False, indent=1)
print(sum(t["duration"] for t in T))
