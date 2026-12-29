#!/usr/bin/env bash
# on5060.sh <job in jobs/> : one job in Unreal on the 5060 (heads.ps1 there). Sends the scripts and out/<job>.json, starts the editor, hands over the job and the word to quit. Everything there is in C:\jmc\metahuman.
# on5060.sh blender lake/land.py [-- its words] : runs that script in Blender there (C:\jmc\lake); sends the folder's .py and .json first. files / bring <paths from the project's folder> : takes files there / back, same places.
# on5060.sh send : the approved models the game needs (out/needs.txt, written by jobs/stage.py with "needs": true), only what is missing or different there; they wait in C:\jmc\metahuman\incoming. on5060.sh settle : puts them into the project, when no editor is open.
# on5060.sh look : what it says right now.   on5060.sh stop : end that editor.   The men themselves (Content/Crew, 57 MB) went over once, 27 Dec. Epic's data answers the 5060 100 times faster than this laptop.
set -euo pipefail; cd "$(dirname "$(realpath "$0")")"
read -r _ user _ at < "$HOME/.config/jmc/pc"; o=(-F none -i "$HOME/.ssh/jmc5060" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10 -o UserKnownHostsFile="$HOME/.config/jmc/known_hosts"); there=C:/jmc/metahuman
r() { ssh "${o[@]}" "$user@$at" "$1" | tr -d '\r'; }; ps() { r "powershell -NoProfile -ExecutionPolicy Bypass -File $there/heads.ps1 $1"; }
case $1 in
    stop) ps -Stop;;
    look) r "Get-Content $there/out/live.log -Encoding UTF8 -ErrorAction SilentlyContinue | Select-String '\[mh|Traceback|Critical error|Fatal error|MetaHuman.*Error:' | Select-Object -Last 14 | % { \$_.Line }; if (Test-Path $there/out/exit.txt) { 'editor closed, code ' + (Get-Content $there/out/exit.txt) }" | sed 's/.*Warning: \[mh/[mh/' | cut -c1-300;;
    send) c="$PWD/MHTest/Content"; t=$(mktemp -d); trap 'rm -rf "$t"' EXIT
       have() { r "\$ProgressPreference='SilentlyContinue'; foreach (\$b in '$there/MHTest/Content','$there/incoming') { if (Test-Path \$b) { \$n = (Resolve-Path \$b).Path.Length + 1; Get-ChildItem \$b -Recurse -File | Get-FileHash -Algorithm MD5 | % { \$_.Hash.ToLower() + '  ' + \$_.Path.Substring(\$n).Replace('\\','/') } } }" | sort -u > "$t/there"; (cd "$c"; xargs -a "$c/../../out/needs.txt" -d '\n' md5sum) | sort -u > "$t/here"; comm -23 "$t/here" "$t/there" | cut -c35- > "$t/miss"; }
       have; echo "$(wc -l < "$t/miss") of $(wc -l < "$t/here") files to send"
       (cd "$c"; xargs -r -a "$t/miss" -d '\n' du -k) | sort -rn | awk -F'\t' -v d="$t" '{ if (s + $1 > 30000 || !n) { n++; s = 0 } s += $1; print $2 > (d "/part" sprintf("%03d", n)) }'
       r "New-Item -ItemType Directory -Force $there/incoming | Out-Null"
       one() { for i in 1 2 3; do tar -C "$2" -cf - -T "$1" | ssh "${o[@]}" -o ServerAliveInterval=15 "$user@$at" 'cmd /c "%SystemRoot%\System32\tar.exe -xmf - -C C:\jmc\metahuman\incoming"' && { echo "${1##*/} $(date +%H:%M:%S)"; return; }; sleep 5; done; echo "${1##*/} failed"; }
       n=0; for p in "$t"/part*; do [ -e "$p" ] || break; one "$p" "$c" & n=$((n + 1)); ((n % 3)) || wait -n || true; while (($(jobs -rp | wc -l) >= 3)); do wait -n || true; done; done; wait
       have; echo "still missing: $(wc -l < "$t/miss")"; head -5 "$t/miss";;
    settle) r "if (Get-Process UnrealEditor* -ErrorAction SilentlyContinue) { 'an editor is open' } elseif (Test-Path $there/incoming) { robocopy $there/incoming $there/MHTest/Content /E /MOVE /NFL /NDL /NJH /NJS /NP | Out-Null; 'in place: ' + (Get-ChildItem $there/MHTest/Content -Recurse -File).Count + ' files' }";;
    blender) p=${2:?which script, e.g. lake/land.py}; shift 2; d=${p%%/*}; [ -n "${NOSEND:-}" ] || tar -C .. -cf - $(cd ..; ls "$d"/*.py "$d"/*.json 2>/dev/null) | ssh "${o[@]}" "$user@$at" "cmd /c \"%SystemRoot%\\System32\\tar.exe -xmf - -C C:\\jmc\""; r "Set-Location C:/jmc; \$env:PYTHONUTF8 = 1; \$env:PYTHONPATH = 'C:/jmc/apps/py'; & C:/jmc/apps/blender-5.3.0-windows-x64/blender.exe -b -noaudio --factory-startup --python-use-system-env -P $p $* 2>&1 | Where-Object { \$_ -notmatch '^\s*\$|Blender 5|quit|FBX' }";;
    files) shift; tar -C .. -cf - "$@" | ssh "${o[@]}" "$user@$at" "cmd /c \"%SystemRoot%\\System32\\tar.exe -xmf - -C C:\\jmc\"";;
    bring) shift; ssh "${o[@]}" "$user@$at" "cmd /c \"%SystemRoot%\\System32\\tar.exe -cf - -C C:\\jmc $*\"" | tar -C .. -xmf -;;
    *) j=$1; [ -f "jobs/$j.py" ] || { echo "no job $j"; exit 1; }
       t=$(mktemp -d); trap 'rm -rf "$t"' EXIT; tar -cf "$t/job.tar" live.py mhlib.py heads.ps1 jobs/*.py MHTest/MHTest.uproject MHTest/Config $( [ -f "out/$j.json" ] && echo "out/$j.json" )
       scp -q "${o[@]}" "$t/job.tar" "$user@$at:/$there/job.tar"; r "Set-Location $there; & \"\$env:SystemRoot\System32\tar.exe\" -xmf job.tar; Remove-Item job.tar"
       ps -Start; r "for (\$i = 0; \$i -lt 5; \$i++) { Start-Sleep 1 }; Copy-Item $there/jobs/$j.py $there/out/job.tmp; Move-Item -Force $there/out/job.tmp $there/out/job.py";;
esac
