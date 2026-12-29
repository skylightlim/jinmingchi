#!/usr/bin/env bash
# pc.sh、job.ps1、pack.sh --list 的测试：假的 ssh 和 scp，加一台假的 Windows（临时文件夹 + PowerShell 7）。不上网，不碰真的工程，一分钟左右。
#   PWSH=<pwsh 在哪> Tools/windows/pc_test.sh
# 它只证明这几个脚本自己的道理对不对；任务计划程序、cmd、PowerShell 5.1 真正的脾气，要到那台机器上才知道。
set -uo pipefail
PWSH=${PWSH:-$(command -v pwsh || true)}; [ -x "$PWSH" ] || { echo "Set PWSH to where PowerShell 7 is."; exit 1; }
src=$(cd -- "$(dirname -- "$0")" && pwd); T=$(mktemp -d); H=$T/here; P=$T/pc; bad=0 code=0
export T PWSH HOME=$T/home JMC_WAIT=0.2 JMC_BATCH=3000 PATH=$T/bin:$PATH; unset JMC_PC
trap '[ ! -s "$T/pid" ] || kill -- -"$(cat "$T/pid")" 2> /dev/null; rm -rf "$T"' EXIT
mkdir -p "$T"/{bin,home/.config/jmc,pc,win/System32} "$H"/{Config,Source,Content/Data,Content/Jmc/Tex,Content/Jmc/Mesh,Import,Tools/windows}

# ---------- 假的工程 ----------
echo '{}' > "$H/JinMingChi.uproject"; echo a > "$H/Config/a.ini"; echo cpp > "$H/Source/A.cpp"; echo '{}' > "$H/Content/Data/x.json"; echo '{}' > "$H/Import/done.json"; echo py | tee "$H/Tools/import.py" > "$H/Tools/materials.py"
for i in 1 2 3 4 5; do head -c 2000 /dev/urandom > "$H/Content/Jmc/Mesh/m$i.uasset"; done; echo t > "$H/Content/Jmc/Tex/t t.uasset"
cp "$src/pc.sh" "$src/pack.sh" "$H/Tools/windows/"; sed "s/\[Security.Principal.WindowsIdentity\]::GetCurrent().Name/'PC\\\\Some Body'/" "$src/job.ps1" > "$H/Tools/windows/job.ps1"
echo 'Write-Host "To do: 真的要装"; exit 1' > "$H/Tools/windows/check.ps1"
cat > "$H/Tools/windows/build.ps1" <<'EOT'
param([switch]$Play, [switch]$Import, [switch]$NoPackage, [string]$Config = '', [string]$GameArgs = '')
Write-Host "Play=$Play Import=$Import NoPackage=$NoPackage Config=$Config GameArgs=[$GameArgs]"
foreach ($i in 1..600) { Write-Host "第 $i 行 compiling something long enough to fill the log a little"; if ($i % 100 -eq 0) { Start-Sleep -Milliseconds 300 } }
if ($GameArgs -match 'jmcout=(\S+)') { [void](New-Item -ItemType Directory -Force $Matches[1]); Set-Content "$($Matches[1])/01_go.png" 1; Set-Content "$($Matches[1])/report.txt" 'report: 60 fps' }
while (Test-Path "$env:T/hold") { Start-Sleep -Milliseconds 200 }
EOT
find "$H" -type f -exec touch -d '2026-12-01' {} +

# ---------- 假的 ssh、scp、cmd、Windows ----------
cat > "$T/bin/ssh" <<'EOT'
#!/usr/bin/env bash
set -o pipefail; echo ssh >> "$T/calls"; [ ! -e "$T/asleep" ] || { echo 'ssh: connect to host pc port 22: Connection timed out' >&2; exit 255; }
b=${!#}; b=${b#*-EncodedCommand }; f=$(mktemp "$T/cmd.XXXXXX.ps1")
{ cat "$T/mock.ps1"; base64 -d <<< "${b%%;*}" | iconv -f UTF-16LE -t UTF-8 | sed -E 's#\\([A-Za-z])#/\1#g' | sed "s#C:/jmc#$T/pc#g"; } > "$f"
if [ -s "$T/cut" ] && grep -q -- ' -Follow ' "$f"; then n=$(head -1 "$T/cut"); sed -i 1d "$T/cut"; "$PWSH" -NoProfile -File "$f" 2> /dev/null | sed -u 's/$/\r/' | head -c "$n"; exit 255; fi      # 看到一半断线
"$PWSH" -NoProfile -File "$f" | sed -u 's/$/\r/'
EOT
cat > "$T/bin/scp" <<'EOT'
#!/usr/bin/env bash
echo scp >> "$T/calls"; n=$(cat "$T/drops" 2> /dev/null || echo 0); if [ -e "$T/asleep" ] || [ "$n" -gt 0 ]; then echo $((n - 1)) > "$T/drops"; echo 'scp: Connection closed' >&2; exit 255; fi
a=("${@: -2}"); a=("${a[@]/#192.0.2.9:\/C:\/jmc/$T/pc}"); case ${a[0]} in *'/*') cp -r "${a[0]%\*}." "${a[1]}";; *) cp -r "${a[@]}";; esac
EOT
cat > "$T/bin/cmd" <<'EOT'
#!/usr/bin/env bash
exec > /dev/null 2>&1 < /dev/null; echo $$ > "$T/pid"; call() { "$@"; }; rd() { rm -rf "$3"; }; powershell() { "$PWSH" -NoProfile -File "${@:5}"; }
. <(tr -d '\r' < "$T/pc/Saved/pc/job.cmd" | grep -E '^(call|rd|powershell|>)' | sed 's/<nul/<\/dev\/null/; s/2>nul/2>\/dev\/null/; s/ & /; /; s/%ERRORLEVEL%/$(e=$?; cat "$T\/code" || echo $e)/')
EOT
printf '#!/usr/bin/env bash\nexec bsdtar "${@//\\\\//}"\n' > "$T/win/System32/tar.exe"; printf '#!/usr/bin/env bash\nfor r in 0_base 7_high; do mkdir -p "$2/$r"; echo "$r: 61 fps" > "$2/$r/report.txt"; done\n' > "$H/Tools/windows/measure.bat"
chmod +x "$T"/bin/* "$T/win/System32/tar.exe" "$H/Tools/windows/measure.bat"
cat > "$T/mock.ps1" <<'EOT'
$fake = $env:T; $env:SystemRoot = "$fake/win"; $env:ComSpec = 'cmd.exe'
function Alive { return (Test-Path "$fake/pid") -and (Test-Path "/proc/$(Get-Content "$fake/pid")") }
function Get-ScheduledTask { [CmdletBinding()] param($TaskName) if (Alive) { [pscustomobject]@{ State = 'Running' } } }
function New-ScheduledTaskAction { param($Execute, $Argument) $Argument }
function New-ScheduledTaskPrincipal { param($UserId, $LogonType, $RunLevel) "$UserId $LogonType $RunLevel" }
function New-ScheduledTaskSettingsSet { param($Priority, [switch]$AllowStartIfOnBatteries, [switch]$DontStopIfGoingOnBatteries) $Priority }
function Register-ScheduledTask { param($TaskName, [switch]$Force, $Action, $Principal, $Settings) Set-Content "$fake/task" "$Principal $Settings $Action" }
function Start-ScheduledTask { param($TaskName) setsid --fork "$fake/bin/cmd" }
function Get-Process { [CmdletBinding()] param([string[]]$Name, [switch]$IncludeUserName) if ($Name -contains 'explorer') { if (-not (Test-Path "$fake/signedout")) { [pscustomobject]@{ UserName = 'PC\Some Body' } } } elseif (Test-Path "$fake/editor") { [pscustomobject]@{ ProcessName = 'UnrealEditor' } } }
function Get-CimInstance { param($Class, $Filter) if (Alive) { [pscustomobject]@{ ProcessId = Get-Content "$fake/pid"; CommandLine = "cmd.exe /d /c `"$fake/pc/Saved/pc/job.cmd`"" } } }
function taskkill.exe { /usr/bin/kill -- "-$($args[1])" }
EOT

pc() { : > "$T/calls"; "$H/Tools/windows/pc.sh" "$@" > "$T/out" 2>&1; code=$?; }
ok() { if eval "$2"; then echo "ok    $1"; else bad=1; echo "FAIL  $1   (exit $code)"; tail -12 "$T/out" | cut -c1-240 | sed 's/^/      | /'; fi; }
has() { grep -qF -- "$1" "$T/out"; }
same() { diff <(cd "$H" && Tools/windows/pack.sh --list | tr '\n' '\0' | xargs -0 md5sum) <(cd "$P" && find . -type f ! -path './Saved/*' ! -name foreign | sed 's#^\./##' | LC_ALL=${LC_ALL:-} sort | tr '\n' '\0' | xargs -0 md5sum) > /dev/null; }

pc check;                                   ok 'no settings: says what to put where' '[ $code = 1 ] && has "user <name>" && [ ! -s "$T/calls" ]'
printf '   user Some Body   address 192.0.2.9\r\n' > "$HOME/.config/jmc/pc"
touch "$T/asleep"; pc check;                ok 'PC asleep: says so, 255' '[ $code = 255 ] && has "No connection to the PC"'; rm "$T/asleep"
touch "$T/signedout"; pc check;             ok 'nobody signed in: 5' '[ $code = 5 ] && has "is not signed in"'; rm "$T/signedout"
pc check;                                   ok 'check: code of the job, Chinese text, note about unsent files' '[ $code = 1 ] && has "To do: 真的要装" && has "files are not on the PC yet" && [ ! -e "$P/Source" ]'
                                            ok 'job runs on the desktop, not as administrator' 'grep -q "^PC.Some Body Interactive Limited 5 " "$T/task"'
echo mine > "$P/foreign"; touch "$T/editor"; pc send; ok 'game or editor open there: refused' '[ $code = 4 ] && has "UnrealEditor is open"'; rm "$T/editor"
echo 2 > "$T/drops"; pc send;               ok 'first send in several parts, two drops on the way' '[ $code = 0 ] && same && [ $(grep -c ^Sending "$T/out") -gt 2 ]'; rm -f "$T/drops"
                                            ok 'files carry the time they arrived, not the old one' '[ "$P/Source/A.cpp" -nt "$T/task" ]'
pc send;                                    ok 'nothing changed: nothing sent, no connection' '[ $code = 0 ] && has "Nothing changed" && [ ! -s "$T/calls" ]'
echo new > "$H/Source/A.cpp"; rm "$H/Content/Jmc/Mesh/m1.uasset"
pc send;                                    ok 'one changed, one deleted here: only these two' '[ $code = 0 ] && has "Sending 1 files" && has "Deleted there: 1" && same && [ ! -e "$P/Content/Jmc/Mesh/m1.uasset" ] && [ -e "$P/foreign" ]'
for i in 6 7 8; do head -c 2000 /dev/urandom > "$H/Content/Jmc/Mesh/m$i.uasset"; done; sed -i 's/^echo scp/[ "$(grep -c scp "$T\/calls")" -lt 1 ] || echo 9 > "$T\/drops"; echo scp/' "$T/bin/scp"
pc send; a=$code; sed -i 's/^\[ "$(grep.*; echo scp >>/echo scp >>/' "$T/bin/scp"; rm -f "$T/drops"; pc send
                                            ok 'connection gone for good in the middle: 255, the next send goes on from there' '[ $a = 255 ] && [ $code = 0 ] && same && has "Sent: 2 files"'
echo x > "$H/Content/Data/WIFI_QR.json"; pc send; ok 'forbidden name: nothing leaves' '[ $code = 1 ] && has "must not leave this laptop" && [ ! -s "$T/calls" ]'; rm "$H/Content/Data/WIFI_QR.json"
pc build -Config Shipping;                  ok 'build: options arrive, whole log, 0' '[ $code = 0 ] && has "NoPackage=False Config=Shipping" && diff <(grep -v "^Started on" "$T/out") "$P/Saved/pc/log.txt" > /dev/null'
printf '3000\n9000\n1\n' > "$T/cut"; pc compile; ok 'three drops while watching: no line lost or doubled' '[ $code = 0 ] && has "NoPackage=True" && has "The connection dropped" && diff <(grep -Ev "^(Started on|The connection)" "$T/out") "$P/Saved/pc/log.txt" > /dev/null'
echo 3 > "$T/code"; pc compile;             ok 'job fails: its code comes back' '[ $code = 3 ] && has "ended with code 3"'
echo -1073741819 > "$T/code"; pc play;      ok 'game crashes: never turns into 0' '[ $code = 1 ] && has "code -1073741819"'; rm "$T/code"
pc shots "$T/pics" reveal,crew:0 ResX=1280; ok 'shots: options in order, pictures and report here' '[ $code = 0 ] && has "GameArgs=[ResX=1280 RenderOffscreen" && has "jmcshoot=reveal,crew:0]" && has "report: 60 fps" && [ -s "$T/pics/01_go.png" ]'
pc shots "$T/pics" 'a%b';                   ok 'shots: a sign that Windows misreads is refused' '[ $code = 1 ] && [ ! -s "$T/calls" ]'
pc measure "$T/speed";                      ok 'measure: reports here' '[ $code = 0 ] && has "7_high: 61 fps" && [ -s "$T/speed/0_base/report.txt" ]'
touch "$T/hold"; timeout -s INT 6 "$H/Tools/windows/pc.sh" compile > "$T/out" 2>&1; code=$?
                                            ok 'Ctrl-C: the job stays' 'has "Not looking any more" && kill -0 "$(cat "$T/pid")"'
pc check;                                   ok 'busy: a second job is refused' '[ $code = 4 ] && has "\"compile\" is still running"'
echo b > "$H/Config/a.ini"; pc send;        ok 'busy: sending is refused' '[ $code = 4 ] && has "still running"'
"$H/Tools/windows/pc.sh" follow > "$T/follow" 2>&1 & w=$!; sleep 3; pc stop; ok 'stop' '[ $code = 0 ] && has "Stopped: compile."'
wait $w; code=$?; cp "$T/follow" "$T/out";  ok 'follow: whole log again, then says the job left no result' '[ $code = 1 ] && has "第 600 行" && has "left no result"'; rm "$T/hold"
pc stop;                                    ok 'stop with nothing running' '[ $code = 0 ] && has "Nothing is running"'
pc run 'Get-Content Config/a.ini';          ok 'run: starts in C:\jmc' '[ $code = 0 ] && [ "$(cat "$T/out")" = a ]'
pc run 'bash -c "exit 7"';                  ok 'run: code of the program' '[ $code = 7 ]'
pc run 'Get-Item nowhere';                  ok 'run: an error is not 0' '[ $code = 1 ]'
cd "$T"; pc get 'Saved\pc\log.txt' got;      ok 'get: into a folder next to where you are' '[ $code = 0 ] && [ -s "$T/got/log.txt" ]'
rm -rf "$P"; mkdir "$P"; pc compile;        ok 'C:\jmc deleted there: says what to do' '[ $code = 7 ] && has "pc.sh send --all"'
pc send --all;                              ok 'and send --all brings everything' '[ $code = 0 ] && same'
pc vs;                                      ok 'vs asks first' '[ $code = 1 ] && has "vs --yes" && [ ! -s "$T/calls" ]'
ok 'no leftovers in ~/.cache' '[ -z "$(ls "$HOME/.cache")" ]'
[ $bad = 0 ] && echo 'All good.'; exit $bad
