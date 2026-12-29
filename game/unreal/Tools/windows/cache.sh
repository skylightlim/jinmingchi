#!/usr/bin/env bash
# 在这台 Linux 上跑：全部导入完以后，把算好的模型和贴图装进 DerivedDataCache/DDC.ddp，pack.sh 会把它单独打成 JinMingChi-cache.zip。
# 编辑器、导入、游戏都要先关掉（内存不够两份）。UE=<引擎的文件夹>，CACHE=<本机的缓存文件夹>
set -euo pipefail; cd -- "$(dirname -- "$0")/../.."; P=$PWD UE=${UE:-$HOME/UnrealEngine-5.9} CACHE=${CACHE:-$PWD/DerivedDataCache} L=$PWD/Saved/Logs/cache.log; ulimit -c 0; mkdir -p Saved/Logs
rm -f DerivedDataCache/DDC.ddp DerivedDataCache/DDC.ddp.*      # 上次的、半路停掉留下的
nice -n 3 "$UE/Engine/Binaries/Linux/UnrealEditor-Cmd" "$P/JinMingChi.uproject" -run=pythonscript -script="$P/Tools/windows/cache.py" -nullrhi -unattended -nosound -NoSplash -NoCrashDialog -NoAnalytics -NoLiveCoding -NoSourceControl -DisableAllPythonPipInstall \
  '-DDC=(WriteProjectPak,InstalledEnginePak,Local)' -LocalDataCachePath="$CACHE" -DisablePlugins=ModelContextProtocol -abslog="$L" > /dev/null 2>&1 || { grep -a "Error\|Fatal" "$L" | tail -5; exit 1; }
grep -a "\[jmc\]" "$L" | tail -5 | cut -c1-240; du -h DerivedDataCache/DDC.ddp
