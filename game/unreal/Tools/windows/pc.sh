#!/usr/bin/env bash
# 从这台 Linux 上使唤 5060 那台 Windows：送改动、编译、打包、拍照、测帧率、取文件。走 Tailscale 里的 SSH，那边照 SETUP.md 开好一次就行；用法见 usage。
#   那台的用户名和地址放在 ~/.config/jmc/pc（remote.ps1 最后印的那一行），钥匙是 ~/.ssh/jmc5060：都不进工程文件夹。
#   费时间的活由那边的 job.ps1 跑在登录着的桌面上，断线不会停；这里只是跟着看日志，断了自己再连。
#   改过这几个脚本就跑一遍 pc_test.sh：假的 ssh，不用真的 Windows。
set -euo pipefail; shopt -s lastpipe
from=$PWD; cd -- "$(dirname -- "$0")/../.."
usage() { cat <<'EOT'
Runs the RTX 5060 laptop from here. It has to be on, signed in to Windows and connected to Tailscale (SETUP.md).
  pc.sh check                           what is installed there and what is missing
  pc.sh vs --yes                        install Visual Studio there: many GB, so ask the owner of the PC first
  pc.sh send [--all] [--import]         send what changed since the last time; --import adds the raw models in Import/
  pc.sh compile                         only compile: does the code build on Windows?
  pc.sh import                          compile, then import the raw models there (after: pc.sh send --import)
  pc.sh play [game options]             compile, then open the game on the PC's own screen
  pc.sh build [options of build.ps1]    compile and package the game into C:\jmc\Saved\Package
  pc.sh shots <folder here> '<list>' [game options]     take pictures there and bring them here; <list> as for -jmcshoot=
  pc.sh measure [folder here]           frame rate test of the packaged game, about 25 minutes; brings the reports here
  pc.sh follow                          look at the running (or last) job again
  pc.sh stop                            end the running job
  pc.sh run '<PowerShell>'              run something there, starting in C:\jmc
  pc.sh get <path there> <folder here>  a path without a drive letter starts in C:\jmc
Game options go without the dash: ResX=1280 ResY=720 DeviceProfile=JmcHigh
Ctrl-C only stops looking. The job goes on there.
EOT
}
die() { [ -z "$1" ] || echo "$1" >&2; exit "${2:-1}"; }
what=${1:-help}; shift || true
case $what in check|vs|send|compile|import|play|build|shots|measure|follow|stop|run|get) ;; *) usage; [ "$what" = help ] && exit 0; exit 1;; esac

# ---------- 连接 ----------
conf=${JMC_PC:-$HOME/.config/jmc} wait=${JMC_WAIT:-5} sent=$conf/sent result=0 tmp='' line=''      # JMC_PC、JMC_WAIT、JMC_BATCH 只给测试用
if [ -f "$conf/pc" ]; then line=$(tr -d '\r' < "$conf/pc"); fi
[[ $line =~ user\ +(.*[^\ ])\ +address\ +([^[:space:]]+) ]] || die "Put the line that remote.ps1 printed on the PC into $conf/pc. It looks like this:  user <name>   address <100.x.y.z>"
addr=${BASH_REMATCH[2]} opt=(-F none -i "$HOME/.ssh/jmc5060" -o IdentitiesOnly=yes -o BatchMode=yes -o ConnectTimeout=10 -o ServerAliveInterval=15 -o ServerAliveCountMax=3
    -o StrictHostKeyChecking=accept-new -o "UserKnownHostsFile=\"$conf/known_hosts\"" -o "User=\"${BASH_REMATCH[1]}\"")
asleep='No connection to the PC. It has to be on, awake, signed in to Windows and connected to Tailscale.'
remote() {   # remote '<PowerShell 5.1>'：在那边跑，输出和结束码原样回来；255 是没连上
    local b; b=$(printf '%s' "\$ProgressPreference = 'SilentlyContinue'; try { [Console]::OutputEncoding = New-Object Text.UTF8Encoding \$false } catch { }"$'\n'"$1" | iconv -t UTF-16LE | base64 -w0)
    [ ${#b} -lt 30000 ] || die "That is too long for one Windows command line. Put it into a .ps1 file in Tools/windows and run the file."
    ssh -nT "${opt[@]}" "$addr" "powershell -NoProfile -NonInteractive -ExecutionPolicy Bypass -OutputFormat Text -EncodedCommand $b; exit \$LASTEXITCODE"
}
ask() { local r=0; remote "$1" || r=$?; [ $r != 255 ] || die "$asleep" 255; return $r; }
steady() {   # steady <命令…>：没连上（255）就歇一下再来，一共五次；别的错照样交回去
    local i r; for i in 1 2 3 4 5; do r=0; "$@" || r=$?; [ $r = 255 ] || return $r; if [ $i != 5 ]; then echo "No connection. Trying again..." >&2; sleep "$wait"; fi; done; die "$asleep" 255
}
here() { case $1 in /*) echo "$1";; *) echo "$from/$1";; esac; }      # 这边的文件夹：从敲命令的地方算，不是工程文件夹
fetch() { local p=${1//\\//}; case $p in [A-Za-z]:*) p=/$p;; *) p=/C:/jmc/$p;; esac; mkdir -p "$2"; steady scp -r "${opt[@]}" "$addr:$p" "$2"; }

# ---------- 送文件 ----------
forget() { awk 'FILENAME == ARGV[1] { x[$0]; next } { n = $0; sub(/^[^ ]+ [^ ]+ /, "", n) } !(n in x)' "$1" "$sent" > "$sent.new"; mv "$sent.new" "$sent"; }      # 名单上的从清单里划掉
send() {   # send [tools] [--all] [--import]：和清单 $sent（每个文件上次送走时的大小、时间）比，只送不一样的。tools：每个活开工前只送 Tools/windows
    local a b n r tools='' all='' import='' full='$true'
    for a in "$@"; do case $a in tools) tools=1 full='$false';; --all) all=1;; --import) import=--import;; *) usage; exit 1;; esac; done
    pick() { if [ "$tools" ]; then grep -E '(^| )Tools/windows/' || true; else cat; fi; }
    exec 9> "$conf/lock"; flock -n 9 || die "Another pc.sh is sending files right now. Wait for it, then run this again."
    if [ -z "$tmp" ]; then mkdir -p "$HOME/.cache"; tmp=$(mktemp -d "$HOME/.cache/jmc.XXXXXX"); trap 'rm -rf "$tmp"' EXIT; fi      # 不放 /tmp：那里是内存
    if [ "$tools" ] && [ ! -d Content/Jmc/Tex ]; then find Tools/windows -type f | LC_ALL=C sort > "$tmp/list"; else Tools/windows/pack.sh --list $import > "$tmp/list" || exit 1; fi      # 新工程还没有游戏内容：小工具照样先送过去
    touch "$sent"; tr '\n' '\0' < "$tmp/list" | xargs -0 stat -L -c '%s %.9Y %n' > "$tmp/now"      # 先记时间再读内容：送的时候又改了的，下次会再送
    if [ "$all" ]; then cp "$tmp/now" "$tmp/diff"; else grep -vxFf "$sent" "$tmp/now" > "$tmp/diff" || true; fi
    while read -r _ _ a; do [ -e "$a" ] || echo "$a"; done < "$sent" > "$tmp/lost"      # 只有自己送过、这里又没有了的，才去那边删
    pick < "$tmp/diff" > "$tmp/new"; pick < "$tmp/lost" > "$tmp/gone"
    if [ "$tools" ]; then n=$(grep -vc ' Tools/windows/' "$tmp/diff" || true); [ "$n" = 0 ] || echo "Note: $n files are not on the PC yet, or changed here since. pc.sh send takes them there."; fi
    if [ ! -s "$tmp/new" ] && [ ! -s "$tmp/gone" ]; then [ "$tools" ] || echo "Nothing changed since the last time."; exec 9>&-; return 0; fi
    r=$(ask '$ErrorActionPreference = "Stop"; $t = Get-ScheduledTask -TaskName jmc -ErrorAction SilentlyContinue; if ($t -and "$($t.State)" -eq "Running") { "STOPPED: a job is still running on the PC. pc.sh follow shows it, pc.sh stop ends it."; exit 4 }
        $p = @(Get-Process -Name UnrealEditor*, JinMingChi* -ErrorAction SilentlyContinue); if ('"$full"' -and $p) { "STOPPED: $($p[0].ProcessName) is open on the PC and holds on to files. Close it there first."; exit 4 }
        [void](New-Item -ItemType Directory -Force -Path C:\jmc\Saved\pc); if (Test-Path -LiteralPath C:\jmc\Tools\windows\job.ps1) { "ok" } else { "empty" }' | tr -d '\r') || { n=$?; die "$r" $n; }
    if [ "$r" = empty ]; then : > "$sent"; : > "$tmp/gone"; pick < "$tmp/now" > "$tmp/new"; fi      # 那边是空的（第一次，或者删掉重来）：清单不算数了
    if [ -s "$tmp/gone" ]; then      # 先删再送：Windows 不分大小写，改了大小写的文件反过来做会把新的删掉
        steady scp "${opt[@]}" "$tmp/gone" "$addr:/C:/jmc/Saved/pc/gone.txt" || die "Could not copy to the PC (the reason is above)."
        steady remote '$ErrorActionPreference = "Stop"; foreach ($n in [IO.File]::ReadAllLines("C:\jmc\Saved\pc\gone.txt")) { if ($n -and $n -notmatch "\.\.|:") { $f = Join-Path "C:\jmc" $n; if (Test-Path -LiteralPath $f) { Remove-Item -LiteralPath $f -Force } } }' || die "The PC could not delete a file (the reason is above)."
        echo "Deleted there: $(wc -l < "$tmp/gone") files that are gone here."; forget "$tmp/gone"
    fi
    awk -v p="$tmp/part" -v max="${JMC_BATCH:-200000000}" '!n || s + $1 > max { n++; s = 0 } { s += $1; print > (sprintf("%s.%03d", p, n)) }' "$tmp/new"      # 一趟 200 MB 左右：断了只重来这一趟
    for b in "$tmp"/part.*; do
        [ -f "$b" ] || break
        cut -d' ' -f3- "$b" > "$tmp/names"; nice -n 10 tar -h --format=posix --verbatim-files-from -cf "$tmp/batch.tar" -T "$tmp/names" || die "Stopped: a file changed while it was being read. Is an import running here? Wait for it, then send again; what went over already is remembered."
        echo "Sending $(wc -l < "$b") files, $(du -h --apparent-size "$tmp/batch.tar" | cut -f1)..."
        steady scp -C "${opt[@]}" "$tmp/batch.tar" "$addr:/C:/jmc/Saved/pc/batch.tar" || die "Could not copy to the PC (the reason is above)."
        # -m：时间写成送到的那一刻。编译器只比时间，带着 Linux 上的旧时间过去会被当成没改过
        steady remote '$ErrorActionPreference = "Stop"; Set-Location C:\jmc; & "$env:SystemRoot\System32\tar.exe" -xmf Saved\pc\batch.tar; if ($LASTEXITCODE) { exit 8 }; Remove-Item -LiteralPath Saved\pc\batch.tar' || die "The PC could not unpack the files (the reason is above)."
        forget "$tmp/names"; cat "$b" >> "$sent"; rm -f "$b" "$tmp/batch.tar"
    done
    [ "$tools" ] || echo "Sent: $(wc -l < "$tmp/new") files."; exec 9>&-
}

# ---------- 跑活 ----------
follow() {   # 跟着日志看到活干完，结束码放进 result
    local at=0 code='' l r miss=0
    trap 'echo; echo "Not looking any more. The job goes on there: pc.sh follow shows it again, pc.sh stop ends it."; exit 130' INT
    while [ -z "$code" ]; do
        set +e
        remote "& C:\\jmc\\Tools\\windows\\job.ps1 -Follow $at; exit \$LASTEXITCODE" | while IFS= read -r l; do
            l=${l%$'\r'} miss=0
            case $l in .) ;; gone) code=gone;; exit\ *) code=${l#exit };; [0-9]*\ *) base64 -d <<< "${l#* }" && at=${l%% *};; *) echo "$l";; esac
        done
        r=${PIPESTATUS[0]}; set -e
        if [ "$code" ]; then break; fi
        if [ $r != 0 ] && [ $r != 255 ]; then die "Could not read the log on the PC (the reason is above)."; fi
        miss=$((miss + 1)); if [ $miss = 1 ]; then echo "The connection dropped. The job goes on there; trying again..." >&2; fi
        [ $miss -lt 60 ] || die "$asleep The job may still be running: pc.sh follow shows it." 255
        sleep "$wait"
    done
    trap - INT
    case $code in
        0) result=0;;
        gone) result=1; echo "The job left no result: its window was closed, somebody signed out, or the PC restarted." >&2;;
        *) result=1; [ "$what$code" = check1 ] || echo "The job on the PC ended with code $code." >&2; if [[ $code =~ ^[0-9]{1,3}$ ]] && [ "$code" -le 255 ]; then result=$code; fi;;      # 崩溃码很大或是负数，直接交出去会绕回 0
    esac
}
job() {   # job <名字> <-Admin 或空> <一行 cmd>
    send tools
    ask "if (-not (Test-Path -LiteralPath C:\\jmc\\Tools\\windows\\job.ps1)) { 'STOPPED: C:\\jmc is gone from the PC. Run: pc.sh send --all'; exit 7 }; & C:\\jmc\\Tools\\windows\\job.ps1 -Start '$1' $2 -Line '${3//\'/\'\'}'; exit \$LASTEXITCODE" || exit $?
    echo "Started on the PC: $1. Ctrl-C only stops looking."; follow
}
plain() { local a; for a in "$@"; do case $a in *[\"%$'\n']*|*\\) die "Windows would read this wrongly: $a   (no \" and no %, and no \\ at the end)";; esac; done; }
game() { local a; plain "$@"; for a in "$@"; do case $a in *[[:space:]]*) die "A game option cannot have a space in it: $a";; esac; done; }
script() { local a; printf 'powershell -NoProfile -ExecutionPolicy Bypass -File "C:\\jmc\\Tools\\windows\\%s"' "$1"; shift; for a in "$@"; do printf ' "%s"' "$a"; done; }      # 拼出 cmd 那一行

case $what in
    check) job check '' "$(script check.ps1)";;
    vs) [ "${1:-}" = --yes ] || die "This downloads and installs many gigabytes on the PC. Ask its owner first, then run: pc.sh vs --yes"; job vs -Admin "$(script vs.ps1)";;
    send) send "$@";;
    compile) job compile '' "$(script build.ps1 -NoPackage)";;
    import) job import '' "$(script build.ps1 -Import -NoPackage)";;
    build) plain "$@"; job build '' "$(script build.ps1 "$@")";;
    play) game "$@"; job play '' "$(script build.ps1 -Play ${1:+-GameArgs "$*"})";;
    shots)
        [ $# -ge 2 ] || { usage; exit 1; }
        to=$(here "$1") list=$2; shift 2; game "$list" "$@"      # 自己写的选项放前面：同一个选项写两次，Unreal 只认前一个
        job shots '' "rd /s /q \"C:\\jmc\\Saved\\pc\\shots\" 2>nul & $(script build.ps1 -Play -GameArgs "$* RenderOffscreen unattended NoSound b=3 broker=ws://127.0.0.1:9 jmcsettle=2.5 jmcout=C:/jmc/Saved/pc/shots jmcshoot=$list")"
        fetch 'Saved/pc/shots/*' "$to" || die "There are no pictures. What the game said: pc.sh get Saved/Logs/windows/play.txt ." $((result ? result : 1))
        if command -v magick > /dev/null; then magick montage "$to"/[0-9]*.png -tile 3x -geometry 640x360+2+2 "$to/sheet.jpg" 2> /dev/null || true; fi
        cat "$to/report.txt" 2> /dev/null || echo "There is no report.txt, so the game stopped early: pc.sh get Saved/Logs/windows/play.txt ." >&2; echo "Pictures: $to";;
    measure)
        to=$PWD/Saved/speed/$(date +%m%d-%H%M); [ -z "${1:-}" ] || to=$(here "$1")
        job measure '' 'call "C:\jmc\Tools\windows\measure.bat" "C:\jmc\Saved\Package\Windows\JinMingChi.exe" "C:\jmc\Saved\speed"'
        fetch 'Saved/speed/*' "$to" || die "There are no reports." $((result ? result : 1))
        for f in "$to"/*/report.txt; do echo "== $(basename "$(dirname "$f")")"; cat "$f"; done; echo "Reports: $to";;
    follow) follow;;
    stop) ask '& C:\jmc\Tools\windows\job.ps1 -Stop; exit $LASTEXITCODE' | tr -d '\r';;
    run) [ $# -ge 1 ] || { usage; exit 1; }
        ask "Set-Location C:\\jmc -ErrorAction SilentlyContinue"$'\n'"$*"$'\n''if (-not $?) { if ($LASTEXITCODE) { exit $LASTEXITCODE } else { exit 1 } }' | sed -u 's/\r$//';;
    get) [ $# = 2 ] || { usage; exit 1; }; fetch "$1" "$(here "$2")";;
esac
exit $result
