# heads.ps1: on the 5060, started and watched from the other laptop by on5060.sh. Opens the MetaHuman project without a window and carries out out\job.py, like run.sh does on Linux.
#   -Start: hand it to the Task Scheduler, which runs it on the signed-in desktop (Epic's sign-in page must open in a browser there). Own task name, so it does not wait for pc.sh's jobs.
#   -Stop: end the editor that this script started.
param([switch]$Start, [switch]$Stop)
$ErrorActionPreference = 'Stop'; $here = $PSScriptRoot; $out = "$here\out"; $name = 'jmc-heads'; $ue = "$env:USERPROFILE\Epic Games\UE_5.9\Engine\Binaries\Win64\UnrealEditor.exe"
if ($Stop) { if (Test-Path "$out\editor.pid") { $p = Get-Process -Id (Get-Content "$out\editor.pid") -ErrorAction SilentlyContinue; if ($p -and $p.Name -eq 'UnrealEditor') { Stop-Process -Id $p.Id -Force; 'stopped' } }; exit 0 }
if ($Start) {
    $t = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue; if ($t -and "$($t.State)" -eq 'Running') { 'STOPPED: it is already running there'; exit 4 }
    if (Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue) { 'STOPPED: an Unreal editor is already open there'; exit 4 }
    Remove-Item "$out\live.log", "$out\job.done", "$out\job.py", "$out\exit.txt" -Force -ErrorAction SilentlyContinue
    Register-ScheduledTask -TaskName $name -Force -Action (New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\heads.ps1`"") -Principal (New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited) -Settings (New-ScheduledTaskSettingsSet -Priority 5 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries) | Out-Null
    Start-ScheduledTask -TaskName $name; 'started'; exit 0
}
$f = $here.Replace('\', '/')
$p = Start-Process -FilePath $ue -PassThru -ArgumentList "`"$f/MHTest/MHTest.uproject`" -RenderOffscreen -NoSound -NoSplash -NoLiveCoding -NoAnalytics -unattended -nopause -DDC=(InstalledEnginePak,Local) -LocalDataCachePath=`"$f/MHTest/DerivedDataCache`" -ini:MetaHumanSDK:[/Script/MetaHumanSDKEditor.MetaHumanCloudServicesSettings]:AuthTimeout=900 -ini:Engine:[HTTP]:HttpConnectionTimeout=240 -ini:Engine:[HTTP]:HttpActivityTimeout=240 -abslog=`"$f/out/live.log`" -ExecCmds=`"py $f/live.py`""
$null = $p.Handle; Set-Content "$out\editor.pid" $p.Id; while (-not $p.WaitForExit(2000)) { if ((Test-Path "$out\job.done") -and -not (Test-Path "$out\job.py")) { [IO.File]::WriteAllText("$out\job.py", 'quit') } }      # one job, then close
Set-Content "$out\exit.txt" $p.ExitCode
