# Шаблон монтажа ПОРОГ

Утверждённый стиль описан в [STYLE.md](STYLE.md), он обязателен для следующих роликов.

## Что лежит здесь

- `scripts/engine.py` — движок сборки: кадры, переходы, названия, вставки, маскот, зерно, пыль, сведение звука.
- `scripts/audio_build.py` — итоговая цепочка обработки голоса и петля музыки.
- `scripts/mirror_alpha.py` — прозрачный фон для зеркального маскота с Диска.
- `scripts/dust.py` — генератор пылинок (`dust.mov`).
- `scripts/transcribe.py` — распознавание озвучки с пословной разметкой (faster-whisper medium).
- `scripts/fetch2.py`, `scripts/sheet.py`, `scripts/review.py` — поиск картинок, контактные листы, сверка кадров с текстом.
- `example/edl_zodiac.py` — полная раскладка эталонного ролика, образец для следующих.

## Что нужно положить рядом с `engine.py` перед сборкой

- `TNR.ttf` — Times New Roman с кириллицей.
- `dust.mov` — создаётся командой `python3 dust.py | ffmpeg -f rawvideo -pix_fmt rgba -s 1920x1080 -r 30 -i - -c:v qtrle dust.mov`.
- Маскот (`Основной.GIF`, зеркальный `.mov` из `mirror_alpha.py`), фон для маскота, озвучка и музыка — с Диска.

Сборка: `python3 engine.py edl.json render/ final.mp4`.
