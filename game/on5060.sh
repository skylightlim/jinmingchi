#!/usr/bin/env bash
# game/on5060.sh: the game itself on the 5060 (game.ps1 there), in C:\jmc\game. Its models come from metahuman/on5060.sh (jobs lake, stage).
#   send                         code, settings, sounds, fonts that changed
#   compile [jobs]               build there, prints the errors
#   shots '<list>' [options]     pictures and frame rates: <list> as in JmcShoot.h, for example 'start,wide:1,go,4,drum:0'; then: fetch
#                                always silent (-nosound): the owner sits next to that laptop (29 Dec)
#   play [options]               open it on the 5060's own screen     options: -ResX=1920 -boats=3 ...
#   icon [real]                  "Dragon Boat" on its desktop, to start the game by hand; real: the one that listens to a real drum
#   package [steps]            the game as a program of its own (Package there): program,cook,pack or only some; packlook: how it goes
#   EXE=1 before shots, play or icon: the finished program (package) instead of the editor's
#   look | stop | fetch [folder]   what the log says; end it; bring Saved/Shots here (default game/out/shots)
set -euo pipefail; cd "$(dirname "$(realpath "$0")")"
read -r _ user _ at < "$HOME/.config/jmc/pc"; o=(-F none -i "$HOME/.ssh/jmc5060" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10 -o UserKnownHostsFile="$HOME/.config/jmc/known_hosts"); there=C:/jmc/game
r() { ssh "${o[@]}" "$user@$at" "$1" | tr -d '\r'; }; ps() { r "powershell -NoProfile -ExecutionPolicy Bypass -File $there/game.ps1 $1"; }; x=${EXE:+ -Exe}
what=${1:-help}; shift || true
case $what in
    send) r "New-Item -ItemType Directory -Force $there, C:/jmc/metahuman/MHTest/Content/Data | Out-Null"
        { cat game.ps1 | sha1sum; (cd unreal; find JinMingChi.uproject Config Source Content/Data -type f ! -name cast.json ! -name chime.json -print0 | sort -z | xargs -0 sha1sum); } > /tmp/jmc-now.$$; touch "$HOME/.config/jmc/game-sent"
        grep -vxFf "$HOME/.config/jmc/game-sent" /tmp/jmc-now.$$ | cut -c43- | grep -v '^-$' > /tmp/jmc-new.$$ || true; echo "$(wc -l < /tmp/jmc-new.$$) files"
        tar --transform 's,^Content/Data,../metahuman/MHTest/Content/Data,' -cf - -C "$PWD" game.ps1 -C unreal -T /tmp/jmc-new.$$ | ssh "${o[@]}" "$user@$at" 'cmd /c "%SystemRoot%\System32\tar.exe -xmPf - -C C:\jmc\game"' && cp /tmp/jmc-now.$$ "$HOME/.config/jmc/game-sent"; rm -f /tmp/jmc-n*.$$;;
    compile) ps "-Compile -Jobs ${1:-4}";;
    shots) l=$1; shift; ps "-Run '-windowed -ResX=1920 -ResY=1080 -RenderOffscreen -nosound -jmcshoot=$l $*'$x";;
    play) ps "-Run '-ResX=1920 -ResY=1080 $*'$x";;
    icon) ps "-Icon${1:+ -Real}$x";;
    package) ps "-Package -Jobs ${2:-3}${1:+ -Step $1}";;
    packlook) r "Get-Content $there/Saved/package.txt; Get-ChildItem $there/Saved/package-*.txt | Sort-Object LastWriteTime | Select-Object -Last 1 | % { \$_.Name; Get-Content \$_.FullName -Tail 4 }" | cut -c1-300;;
    stop) ps -Stop;;
    look) r "Get-Content $there/Saved/game.log -Encoding UTF8 -ErrorAction SilentlyContinue | Select-String '\[jmc\]|Fatal|Critical|LogOutputDevice: Error|Ensure' | Select-Object -Last 20 | % { \$_.Line }; if (Test-Path $there/Saved/exit.txt) { 'closed, code ' + (Get-Content $there/Saved/exit.txt) } elseif ((Test-Path $there/Saved/game.pid) -and (Get-Item $there/Saved/game.pid).LastWriteTime -gt (Get-Item $there/Saved/options.txt).LastWriteTime -and -not (Get-Process -Id (Get-Content $there/Saved/game.pid) -ErrorAction SilentlyContinue)) { 'closed, no code: its helper window was closed there' }" | cut -c1-300;;
    fetch) d=${1:-out/shots}; mkdir -p "$d"; ssh "${o[@]}" "$user@$at" 'cmd /c "%SystemRoot%\System32\tar.exe -cf - -C C:\jmc\game\Saved\Shots ."' | tar -xf - -C "$d"; ls "$d" | tail -40;;
    *) sed -n '2,12p' "$0" | cut -c3-;;
esac
