#!/usr/bin/env bash
# run.sh <script.py> [extra engine flags]: open the empty MetaHuman test project without a window, run one script in it, and close.
# Fitting a head needs more: MH_HIGH=8800M MH_MAX=11500M MH_SWAP=9G ./run.sh live.py -nullrhi (swap here is compressed memory; with 10500M the whole laptop ran out, 26 Dec). Close everything else first.
# The memory limits make the system stop the editor, not the desktop, if it grows too big.
set -euo pipefail
here="$(cd -- "$(dirname -- "$0")" && pwd)"; engine="${UE_ROOT:-$HOME/UnrealEngine-5.9}/Engine"; script="$(realpath "$1")"; shift
name="$(basename "$script" .py)"
# a session that has just been closed needs some seconds to go away; starting over it kills the new one
for _ in $(seq 40); do systemctl --user --quiet is-active "mh-$name.scope" || break; sleep 1; done
ulimit -c 0          # after a crash no picture of its whole memory (3 GB, 2 minutes)
exec systemd-run --user --scope --quiet --collect --unit="mh-$name" -p MemoryHigh="${MH_HIGH:-8800M}" -p MemoryMax="${MH_MAX:-9800M}" -p MemorySwapMax="${MH_SWAP:-3G}" -p OOMPolicy=kill \
  "$engine/Binaries/Linux/UnrealEditor" "$here/MHTest/MHTest.uproject" -RenderOffscreen -NoSound -NoSplash -NoLiveCoding -NoAnalytics -unattended -nopause \
  '-DDC=(InstalledEnginePak,Local)' -LocalDataCachePath="$here/MHTest/DerivedDataCache" \
  '-ini:Engine:[DevOptions.Shaders]:PercentageUnusedShaderCompilingThreads=65' \
  '-ini:MetaHumanSDK:[/Script/MetaHumanSDKEditor.MetaHumanCloudServicesSettings]:AuthTimeout=900' \
  '-ini:Engine:[HTTP]:HttpConnectionTimeout=240' '-ini:Engine:[HTTP]:HttpActivityTimeout=240' \
  -abslog="$here/out/$name.log" "-ExecCmds=py $script" "$@"
