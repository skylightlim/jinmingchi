#!/bin/sh
# record.sh: builds record.cpp with the game's code (build folder water/out/build) and records a stretch of a race into water/out: field.bin (height, slopes, foam), drops.bin, race.json
cd "$(dirname "$0")" && mkdir -p out/build && C=../game/unreal/Source/JinMingChi/Core
ls $C/*.cpp record.cpp | xargs -P 8 -I{} sh -c 'o=out/build/$(basename {} .cpp).o; [ "$o" -nt {} ] && [ -z "$(find '$C' -name "*.h" -newer "$o")" ] || g++ -std=c++20 -O2 -I'$C' -c {} -o "$o"' && g++ out/build/*.o -o out/build/record -pthread && out/build/record "${1:-4}" "${2:-240}" "${3:-2}" out
