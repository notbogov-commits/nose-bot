#!/bin/bash
# Полный рендер ролика кусками по 490 кадров (4 процесса), склейка со звуком и сжатие < 100 МБ для GitHub.
#   cd channel/videos/<ролик> && python3 -c "import build_full as b; b.build()"   # сначала звук (render/full_mix.wav)
#   ../tools/render.sh                       # готовые куски в render/_parts пропускаются — можно докатывать
#   CRF=23 ../tools/render.sh                # качество итогового сжатия (21–23)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
N=$(python3 -c "import sys;sys.path.insert(0,'.');import build_full as b;print(int(b.TOTAL*30))")
STEP=490
mkdir -p render/_parts; rm -f render/_parts/*.part.mp4
for ((a=0; a<N; a+=STEP)); do b=$((a+STEP)); ((b>N)) && b=$N; printf "k%05d %d %d\n" $a $a $b; done |
  xargs -P 4 -L 1 bash -c '[ -f render/_parts/$0.mp4 ] || { python3 '"$HERE"'/chunk.py $1 $2 render/_parts/$0.part.mp4 >/dev/null && mv render/_parts/$0.part.mp4 render/_parts/$0.mp4; }'
for ((a=0; a<N; a+=STEP)); do c=$(printf "k%05d" $a); [ -f render/_parts/$c.mp4 ] || { echo "нет куска $c"; exit 1; }; echo "file '$c.mp4'"; done > render/_parts/list.txt
ffmpeg -y -v error -f concat -safe 0 -i render/_parts/list.txt -i render/full_mix.wav -c:a aac -b:a 192k -shortest -c:v copy render/full_raw.mp4
ffmpeg -y -v error -i render/full_raw.mp4 -c:v libx264 -preset slow -crf ${CRF:-23} -pix_fmt yuv420p -c:a copy -movflags +faststart render/full.mp4
rm -f render/full_raw.mp4
ls -la render/full.mp4; ffprobe -v error -show_entries format=duration -of csv=p=0 render/full.mp4
