#!/usr/bin/env bash
# game/here.sh '<list for -jmcshoot>' [options]: the game on this laptop without a window, pictures into game/out/here. Without the lake's map (it is on the 5060): MAP=/Engine/Maps/Entry
set -euo pipefail; cd "$(dirname "$(realpath "$0")")"; e="${UE_ROOT:-$HOME/UnrealEngine-5.9}/Engine"; l=$1; shift; mkdir -p out/here; rm -f out/here/[0-9]*_*.png; for i in $(seq 1 40); do systemctl --user is-active -q jmc-game.scope || break; sleep .5; done; ulimit -c 0
exec systemd-run --user --scope --quiet --collect --unit=jmc-game -p MemoryHigh=7000M -p MemoryMax=8500M -p MemorySwapMax=3G -p OOMPolicy=kill \
  "$e/Binaries/Linux/UnrealEditor" "$PWD/unreal/JinMingChi.uproject" "${MAP:-/Game/Game/Lake}?game=/Script/JinMingChi.JmcGameMode" "$@" -game -RenderOffscreen -windowed -ResX=1280 -ResY=720 -NoSound -NoSplash -NoLiveCoding -NoAnalytics -unattended \
  '-DDC=(InstalledEnginePak,Local)' -LocalDataCachePath="$PWD/../metahuman/MHTest/DerivedDataCache" '-ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=65' -abslog="$PWD/out/here/game.log" -jmcout="$PWD/out/here" "-jmcshoot=$l"
