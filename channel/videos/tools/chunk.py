"""Рендер одного куска ролика в отдельном процессе (память освобождается после выхода).

    python3 ../tools/chunk.py <первый кадр> <последний кадр> <out.mp4>      (запускать из папки ролика)
"""
import sys, pathlib
sys.path.insert(0, ".")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "lib"))
import build_full as bf, engine  # noqa: E402

a, b, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
bf.m.prepare_broll()
bf.m.ENV = engine.envelope(bf.OUT / "full_voice.wav")   # громкость голоса → огонёк антенны (без этого он не мигает!)
engine._render_chunk(bf.make_frame, a, b, out)
print("ok", out)
