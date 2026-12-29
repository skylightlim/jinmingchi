#!/usr/bin/env bash
# art.sh <folder of art.py's pictures> [night picture]: small WebP files for the phone page -> game/phone/art/, places of the hinges -> art/sizes.json
set -euo pipefail; f=$(realpath "$1"); cd "$(dirname "$(realpath "$0")")"; mkdir -p art
q() { magick "$f/$1.png" -resize "$2" -quality "$3" -define webp:alpha-quality=88 -define webp:method=6 "art/$1.webp"; }
q paddle x1500 82; q drum 900x 80; q bell x440 84; q canopy 720x 82; q heart x1000 82; q pole x640 82; for t in red green gold; do [ -f "$f/$t.png" ] && q $t 860x 80; done
[ -n "${2:-}" ] && magick "$2" -resize 900x -quality 72 -define webp:method=6 art/night.webp
for i in 0 1 2 3 4 5; do ffmpeg -hide_banner -loglevel error -y -i ../../chime/out/sound/bell_$i.wav -t 3 -af 'afade=t=out:st=2.2:d=0.8' -ac 1 -ar 32000 -b:a 48k art/bell_$i.mp3; done          # rung by touching the chime
cp "$f/sizes.json" art/sizes.json; ls -la art | awk '{s += $5; print $5, $9} END {print s, "bytes together"}'
