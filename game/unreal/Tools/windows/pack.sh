#!/usr/bin/env bash
# 在这台 Linux 上跑：把 Windows 要的东西装成 zip，解开是 jmc/ 文件夹。接下来照 SETUP.md 做。
#   Tools/windows/pack.sh            工程 + 导入好的 Content/Jmc；还有模型没导入时，自动多出第二个 zip（Import/ 里的原始模型）
#   Tools/windows/pack.sh --import   不管导没导完，第二个 zip 都要
#   每次还有一个小的 JinMingChi-booth.zip：展位笔电用的启动器和手机网页
#   先跑过 Tools/windows/cache.sh 的话，再多一个 JinMingChi-cache.zip：这里算好的模型数据，Windows 那台少等一个小时、少用几个 GB 内存
#   Tools/windows/pack.sh --list     不打包，只列出第一个 zip 会装的文件（加 --import 连第二个的）：pc.sh 照这个名单往那边送
#   JMC_PACK_DIR=<文件夹>            zip 放哪（不写就是 Saved/windows，不进仓库）
set -euo pipefail
cd -- "$(dirname -- "$0")/../.."
root=$PWD out=${JMC_PACK_DIR:-$PWD/Saved/windows} import=0 left=0 list=0
for a in "$@"; do case $a in --import) import=1;; --list) list=1;; *) sed -n '2,8s/^# *//p' "$0"; exit 1;; esac; done
[ -d Content/Jmc/Tex ] || { echo "Stopped: Content/Jmc/Tex is not there. Run Tools/import.py on this laptop first: the textures can only be imported here." >&2; exit 1; }
# 只装点名的东西；装完再查一遍，名字不该有的一个都不许在里面
want=(JinMingChi.uproject Config Source Content/Data Content/Jmc Tools/import.py Tools/materials.py Tools/windows) raw=(Import/Mesh Import/People Import/Tex Import/done.json) ddc=DerivedDataCache/DDC.ddp
never='(^|/)(references|showcase|handoff|agents|Tests|Saved|Intermediate|Binaries|DerivedDataCache|__pycache__|\.git|\.vs|\.vscode)(/|$)|\.blend[0-9]*$|\.(so|pyc|pem|key)$|(^|/)(WIFI_QR|REALISM_PLAN|thingstodo|\.env)'
named() { grep -v '^\(jmc/\)\?DerivedDataCache/\(DDC\.ddp\)\?$' | grep -Ei "$never"; }      # 从名单里挑出不许离开这台的；挑得到就是出事了
paths() { grep -RlIE '/home/[a-z]' "$@" --include='*.ini' --include='*.json' --include='*.py' --include='*.ps1' --include='*.uproject' --include='*.cs' --include='*.cpp' --include='*.h'; }
if [ $list = 1 ]; then
    if [ $import = 1 ]; then want+=("${raw[@]}"); fi
    if [ $ddc -nt Import/done.json ]; then want+=($ddc); fi
    all=$(find -L "${want[@]}" -type f ! -path '*/__pycache__/*' ! -name '*.pyc' ! -name .DS_Store | sort)
    if named <<< "$all" >&2; then echo "Stopped: the files above must not leave this laptop." >&2; exit 1; fi
    if paths "${want[@]}" >&2; then echo "Stopped: the files above contain a path from this laptop." >&2; exit 1; fi
    printf '%s\n' "$all"; exit 0
fi
mkdir -p "$out"; out=$(cd "$out" && pwd); stage=$(mktemp -d "$out/.stage.XXXXXX"); trap 'rm -rf "$stage"' EXIT
stop() { echo "Stopped: $1 $zip was removed." >&2; rm -f "$zip"; exit 1; }
pack() {   # pack <zip> <压缩 1-9> <路径…>：用链接凑成 jmc/ 再打包，不用先复制一份
    local level=$2 p; zip="$out/$1"; shift 2; rm -rf "$stage/jmc" "$zip"; mkdir -p "$stage/jmc"
    for p in "$@"; do mkdir -p "$stage/jmc/$(dirname "$p")"; ln -s "$root/$p" "$stage/jmc/$p"; done
    (cd "$stage" && zip -qr "-$level" "$zip" jmc -x '*/__pycache__/*' '*.pyc' '*/.DS_Store')
    if unzip -Z1 "$zip" | named; then stop "the files above must not leave this laptop."; fi
    if paths "$stage/jmc/"; then stop "the files above contain a path from this laptop."; fi
    echo "$zip"; echo "  $(du -h --apparent-size "$zip" | cut -f1), $(unzip -Z1 "$zip" | grep -vc '/$') files"
}

# 导入了几个、是不是最新的：指纹用导入脚本自己的 sha()，对着它的账本 Import/done.json 查。模型重做过、忘了再导入的，这里会说
state=$(PYTHONDONTWRITEBYTECODE=1 python3 - <<'PY'
import ast, hashlib, json, os, re, sys
sys.path.insert(0, 'Tools'); import materials as M
src = open('Tools/import.py').read(); ns = dict(hashlib=hashlib, os=os, VERSION=int(re.search(r"ROOT, VERSION = '/Game/Jmc', (\d+)", src)[1]))
exec(compile(ast.Module([n for n in ast.parse(src).body if isinstance(n, ast.FunctionDef) and n.name == 'sha'], []), 'import.py', 'exec'), ns); sha = ns['sha']; log = json.load(open('Import/done.json'))
def show(kind, marks): old = [n for n, m in marks.items() if log.get(f'/Game/Jmc/{kind}/{n}') != m or not os.path.exists(f'Content/Jmc/{kind}/{n}.uasset')]; print(kind, len(marks) - len(old), len(marks), ', '.join(old[:8]) + (f' and {len(old) - 8} more' if len(old) > 8 else ''), sep='|')
names = lambda k: sorted(f[:-4] for f in os.listdir('Import/' + k) if f.endswith('.glb'))
show('Mesh', {n: sha(f'Import/Mesh/{n}.glb', [M.slot(n, s[2:])[0] for s in json.load(open(f'Import/Mesh/{n}.json'))['mats']]) for n in names('Mesh')})
P = names('People'); body = lambda n: '_'.join(n.split('_')[:2]) if n.startswith('Crowd_') else n.split('_')[0]; B = {b: sha(f'Import/People/{b}.glb') for b in map(body, P)}
show('People', {n: B[n] if n in B else sha(f'Import/People/{n}.glb', B[body(n)]) for n in P})
PY
)
while IFS='|' read -r k n all old; do echo "Content/Jmc/$k: $n of $all imported and up to date"; [ -z "$old" ] || { left=1; echo "  missing or changed since: $old"; }; done <<< "$state"
if [ Tools/materials.py -nt Import/done.json ]; then echo "Tools/materials.py was edited after the last import. If that changed a material, import it first (JMC_ONLY=mat), or the zip has the old one."; fi
pack JinMingChi-windows.zip 6 "${want[@]}"
if [ $((import + left)) -gt 0 ]; then pack JinMingChi-import.zip 1 "${raw[@]}"; fi
rm -f "$out/JinMingChi-cache.zip"
if [ -f $ddc ] && [ $ddc -nt Import/done.json ]; then pack JinMingChi-cache.zip 0 $ddc      # 里面已经压过，再压也小不了
elif [ -f $ddc ]; then echo "DerivedDataCache/DDC.ddp is older than the last import, so it was left out. Run Tools/windows/cache.sh first."; fi
# 展位笔电要的：启动器、手机网页、中转。打包好的游戏（Windows 那个文件夹）到时放进 booth/unreal/Packaged
web=$(dirname "$root") b=$stage/booth; zip="$out/JinMingChi-booth.zip"; rm -rf "$b" "$zip"; mkdir -p "$b/tools" "$b/unreal/Tools/booth" "$b/unreal/Packaged"
for p in package.json row.html phone.css src vendor fonts tools/booth.mjs tools/relay.mjs; do ln -s "$web/$p" "$b/$p"; done
for p in start.mjs start.cmd OPERATOR.md; do ln -s "$root/Tools/booth/$p" "$b/unreal/Tools/booth/$p"; done
# 有人直接在压缩包里双击：Windows 只把这一个文件解到临时目录，窗口一闪就没了。先看看旁边的东西在不在
printf '@echo off\r\nif not exist "%%~dp0unreal\\Tools\\booth\\start.mjs" goto zip\r\ncall "%%~dp0unreal\\Tools\\booth\\start.cmd" %%*\r\nexit /b\r\n:zip\r\necho.\r\necho   This file cannot run inside the zip. Close this window, right-click the zip file,\r\necho   choose Extract All, and start it again from the new folder.\r\necho.\r\npause\r\n' > "$b/Start the booth.cmd"
printf 'Copy the folder "Windows" (the packaged game) into this folder.\r\n' > "$b/unreal/Packaged/Put the game here.txt"
(cd "$stage" && zip -qr -6 "$zip" booth -x '*/.DS_Store')
if unzip -Z1 "$zip" | named; then stop "the files above must not leave this laptop."; fi
echo "$zip"; echo "  $(du -h --apparent-size "$zip" | cut -f1), for the booth laptop"
if [ $left = 1 ]; then echo "Some models are not imported yet, so take BOTH zips and add -Import in step 9 of SETUP.md."; else echo "Every model is imported, so JinMingChi-windows.zip is enough."; fi
echo "Next: Tools/windows/SETUP.md, step 2 (it is inside the zip too)."
