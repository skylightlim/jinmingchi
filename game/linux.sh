#!/usr/bin/env bash
# game/linux.sh: the game on the owner's own Linux laptop (GTX 1650, 4 GB), with the light setting JmcLight (unreal/Config/DefaultDeviceProfiles.ini). A project of its own in game/linux: code and settings are links to unreal/,
# the finished models are copies from the 5060, so nothing in metahuman/MHTest (the masters here) is touched.
#   fetch      brings the finished models from the 5060: only what is new or different
#   build      compiles the code here (half a minute)
#   play [options]   opens it full screen, with sound     hold Esc two seconds to quit, M sound off, - and = darker and brighter
#   shots '<list>' [options]   pictures without a window and without sound, into game/out/here
#   icon       "Dragon Boat" in the start menu
me="$(realpath "$0")"; set -euo pipefail; cd "$(dirname "$(realpath "$0")")"; e="${UE_ROOT:-$HOME/UnrealEngine-5.9}/Engine"; p="$PWD/linux"
setup() { mkdir -p "$p/Content/Data"; for x in Config Source Binaries Intermediate JinMingChi.uproject; do [ -e "$p/$x" ] || ln -s "../unreal/$x" "$p/$x"; done; for x in art audio fonts scene.json venue.json; do ln -sfn "../../../unreal/Content/Data/$x" "$p/Content/Data/$x"; done; }
run() { ulimit -c 0; for _ in $(seq 1 40); do systemctl --user is-active -q jmc-game.scope || break; sleep .5; done
  exec systemd-run --user --scope --quiet --collect --unit=jmc-game -p MemoryHigh=8500M -p MemoryMax=10000M -p MemorySwapMax=4G -p OOMPolicy=kill "$e/Binaries/Linux/UnrealEditor" "$p/JinMingChi.uproject" "${MAP:-/Game/Game/Lake}?game=/Script/JinMingChi.JmcGameMode" "$@" \
    -game -DeviceProfile=JmcLight -NoSplash -NoLiveCoding -NoAnalytics -unattended '-DDC=(InstalledEnginePak,Local)' -LocalDataCachePath="$PWD/../metahuman/MHTest/DerivedDataCache" '-ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=65' -abslog="$PWD/out/here/game.log"; }
what=${1:-help}; shift || true
case $what in
  fetch) setup; read -r _ user _ at < "$HOME/.config/jmc/pc"; o=(-F none -i "$HOME/.ssh/jmc5060" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o UserKnownHostsFile="$HOME/.config/jmc/known_hosts"); far=C:/jmc/metahuman/MHTest/Content; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
    dirs="Bank Boat Built Chime City Clothes Crew Game Lake Motion Moving Track Water Data/cast.json Data/chime.json"
    list="\$ProgressPreference='SilentlyContinue'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; Set-Location $far; foreach (\$d in '$dirs'.Split(' ')) { if (Test-Path \$d) { Get-ChildItem \$d -Recurse -File | % { '{0} {1}' -f \$_.Length, (Resolve-Path -Relative \$_.FullName).Substring(2).Replace('\\','/') } } }"      # encoded: the shell over there is PowerShell too and would fill in the variables
    ssh "${o[@]}" "$user@$at" "powershell -NoProfile -NonInteractive -OutputFormat Text -EncodedCommand $(printf '%s' "$list" | iconv -t UTF-16LE | base64 -w0)" | tr -d '\r' | grep -E '^[0-9]+ [A-Z]' | sort > "$t/there" || true
    [ -s "$t/there" ] || { echo "the 5060 does not answer"; exit 1; }
    (cd "$p/Content"; find $dirs -type f -printf '%s %p\n' 2>/dev/null || true) | sort > "$t/here"; comm -23 "$t/there" "$t/here" | cut -d' ' -f2- > "$t/need"
    echo "$(wc -l < "$t/need") of $(wc -l < "$t/there") files to fetch, $(comm -23 "$t/there" "$t/here" | awk '{s += $1} END {printf "%.0f", s / 1e6}') MB"
    # the most visible things first; a file only moves into Content when it is whole, so the game can be started while this runs
    rank() { while read -r f; do case $f in Data/*|Water/*|Track/*) n=0;; Crew/*|Moving/*) n=1;; Built/Common/*) n=2;; Built/Bo/*|Built/Kelvin/*) n=3;; Lake/*) n=4;; Built/Mix*) n=5;; *) n=6;; esac; printf '%s\t%s\n' $n "$f"; done | sort -s -n -k1,1 | cut -f2-; }
    in="$p/incoming"; rm -rf "$in"; mkdir -p "$in"/{0,1,2,3}
    whole() { [ -f "$in/$1/$2" ] && grep -qxF "$(stat -c %s "$in/$1/$2") $2" "$t/there" && mkdir -p "$p/Content/$(dirname "$2")" && mv -f "$in/$1/$2" "$p/Content/$2"; }
    rank < "$t/need" > "$t/first"; split -n r/4 -d -a 1 "$t/first" "$t/part"
    for k in 0 1 2 3; do [ -s "$t/part$k" ] || continue; (ssh "${o[@]}" "$user@$at" "cmd /c \"%SystemRoot%\\System32\\tar.exe -cf - -C C:\\jmc\\metahuman\\MHTest\\Content -T -\"" < "$t/part$k" | stdbuf -oL tar -xmvf - -C "$in/$k" | { was=; while read -r f; do [ -z "$was" ] || whole $k "$was" || true; was=$f; done; [ -z "$was" ] || whole $k "$was" || true; }) & done; wait; rm -rf "$in"
    (cd "$p/Content"; find $dirs -type f -printf '%s %p\n' 2>/dev/null || true) | sort > "$t/here"; echo "still missing: $(comm -23 "$t/there" "$t/here" | wc -l)";;
  build) nice -n 10 systemd-run --user --scope --quiet --collect --unit=jmc-build -p MemoryHigh=5000M -p MemoryMax=6500M "$e/Build/BatchFiles/Linux/Build.sh" JinMingChiEditor Linux Development -Project="$PWD/unreal/JinMingChi.uproject" -MaxParallelActions=4 -NoHotReload 2>&1 | grep -E " error|Result|Total time";;
  play) setup; [ -e "$p/Content/Game/Lake.umap" ] || { echo "the models are not here yet: game/linux.sh fetch"; exit 1; }; pgrep -f "UnrealEditor.*JinMingChi.*-RenderOffscreen" >/dev/null && systemctl --user stop jmc-game.scope || true      # the owner goes before a test
    run "$@" -ResX=1920 -ResY=1080 -fullscreen;;
  shots) setup; l=$1; shift; mkdir -p out/here; rm -f out/here/[0-9]*_*.png; run "$@" -RenderOffscreen -windowed -ResX=1920 -ResY=1080 -ForceRes -NoSound -jmcout="$PWD/out/here" "-jmcshoot=$l";;
  icon) f="$HOME/.local/share/applications/dragon-boat.desktop"; printf '[Desktop Entry]\nType=Application\nName=Dragon Boat\nComment=金明池争标\nExec=%s play\nTerminal=false\nCategories=Game;\n' "$PWD/linux.sh" > "$f"; echo "$f";;
  *) sed -n "2,8p" "$me" | cut -c3-;;
esac
