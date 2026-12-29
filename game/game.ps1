# game.ps1: on the 5060, sent and called by game/on5060.sh. C:\jmc\game is the game's project; its Content is a link to C:\jmc\metahuman\MHTest\Content (one set of files for the jobs and the game).
#   -Icon: puts "Dragon Boat" on the desktop; a double click there is -Play: the game full screen, with a message instead when another Unreal is still open. Quit: hold Esc for two seconds.
#   -Real with -Icon or -Play: the same with a real drum, "Dragon Boat (real drum)"; the microphone listens for its hits.
#   -Exe with -Run, -Icon or -Play: the finished program from -Package instead of the editor's: "Dragon Boat (program)". The folder Package\Windows can be copied to any Windows computer with a good graphics card.
#   -Compile: build the module.   -Run "<options>": the game in the editor's program, on the signed-in desktop, by the Task Scheduler.   -Stop: end the game this script started.
#   -Package [-Step program|cook|pack]: the game as a program of its own in C:\jmc\game\Package, without the editor. One step after the other by the Task Scheduler; what each says is in Saved\package.txt, the end of it is 'packaged' or 'STOPPED'.
param([switch]$Package, [string]$Step = 'program,cook,pack', [switch]$PackageGo, [switch]$Compile, [switch]$Icon, [switch]$Play, [switch]$Real, [switch]$Exe, [switch]$Go, [string]$Run = '', [switch]$Stop, [int]$Jobs = 4)
$ErrorActionPreference = 'Stop'; $here = $PSScriptRoot; $mh = 'C:\jmc\metahuman'; $name = 'jmc-game'; $eng = "$env:USERPROFILE\Epic Games\UE_5.9\Engine"; $ue = "$eng\Binaries\Win64\UnrealEditor.exe"; $own = "$here\Package\Windows\JinMingChi\Binaries\Win64\JinMingChi.exe"; $open = 'UnrealEditor', 'UnrealEditor-Cmd', 'JinMingChi'
if ($Exe -and -not (Test-Path $own)) { 'STOPPED: there is no finished program yet (-Package)'; exit 4 }
[void](New-Item -ItemType Directory -Force "$here\Saved")
if (-not (Test-Path "$here\Content")) { [void](New-Item -ItemType Junction -Path "$here\Content" -Target "$mh\MHTest\Content") }
if ($Stop) { if (Test-Path "$here\Saved\game.pid") { $p = Get-Process -Id (Get-Content "$here\Saved\game.pid") -ErrorAction SilentlyContinue; if ($p -and $p.Name -in 'UnrealEditor', 'JinMingChi') { Stop-Process -Id $p.Id -Force; 'stopped' } }; exit 0 }
if ($Compile) { if (Get-Process -Name UnrealEditor -ErrorAction SilentlyContinue) { 'STOPPED: an Unreal is open there, the memory is not enough for both'; exit 4 }; $ErrorActionPreference = 'Continue'; & "$eng\Build\BatchFiles\Build.bat" JinMingChiEditor Win64 Development "-Project=$here\JinMingChi.uproject" -WaitMutex -NoHotReloadFromIDE "-MaxParallelActions=$Jobs" 2>&1 | ForEach-Object { "$_" } | Set-Content "$here\Saved\compile.txt"; $c = $LASTEXITCODE; Get-Content "$here\Saved\compile.txt" | Where-Object { $_ -match 'error|warning C|Result:|Total execution|ERROR' } | Select-Object -First 25; exit $c }
if ($Package) {
    if ($Step -match 'cook' -and (Get-Process -Name UnrealEditor* -ErrorAction SilentlyContinue)) { 'STOPPED: an Unreal is open there, the memory is not enough for both'; exit 4 }
    Set-Content "$here\Saved\package.txt" "start $(Get-Date -Format HH:mm:ss) $Step"
    Register-ScheduledTask -TaskName 'jmc-package' -Force -Action (New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\game.ps1`" -PackageGo -Step $Step -Jobs $Jobs") -Principal (New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited) -Settings (New-ScheduledTaskSettingsSet -Priority 6 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)) | Out-Null
    Start-ScheduledTask -TaskName 'jmc-package'; 'started'; exit 0
}
if ($PackageGo) {
    # cook keeps its files in the Zen store under this folder; pack must be told, or it starts another, empty store in AppData (30 Dec)
    [Environment]::SetEnvironmentVariable('UE-LocalDataCachePath', "$mh\MHTest\DerivedDataCache", 'Process')
    $ErrorActionPreference = 'Continue'; $f = $here.Replace('\', '/'); $say = { param($t) Add-Content "$here\Saved\package.txt" $t }
    $do = [ordered]@{
        program = { & "$eng\Build\BatchFiles\Build.bat" JinMingChi Win64 Development "-Project=$here\JinMingChi.uproject" -WaitMutex -UBADisableRemote "-MaxParallelActions=$Jobs" }
        cook    = { & "$eng\Binaries\Win64\UnrealEditor-Cmd.exe" "$f/JinMingChi.uproject" -run=cook -targetplatform=Windows -unversioned -iterate -unattended -NoAnalytics "-DDC=(InstalledEnginePak,Local)" "-LocalDataCachePath=$($mh.Replace('\', '/'))/MHTest/DerivedDataCache" "-abslog=$f/Saved/cook.log" }
        pack    = { & "$eng\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$here\JinMingChi.uproject" -platform=Win64 -clientconfig=Development -skipbuild -nocompileeditor -skipcook -stage -pak -iostore -package -archive "-archivedirectory=$here\Package" -unattended -utf8output }
    }
    foreach ($k in $Step.Split(',')) {
        & $do[$k] 2>&1 | ForEach-Object { "$_" } | Set-Content "$here\Saved\package-$k.txt"; $c = $LASTEXITCODE; & $say "$k ended $(Get-Date -Format HH:mm:ss) with code $c"
        if ($c -ne 0) { Get-Content "$here\Saved\package-$k.txt" | Where-Object { $_ -cmatch 'error|Error:|ERROR|Fatal|memory' } | Select-Object -Unique -Last 14 | ForEach-Object { & $say $_.Substring(0, [Math]::Min(400, $_.Length)) }; & $say 'STOPPED'; exit $c }
    }
    & $say 'packaged'; exit 0
}
if ($Run) {
    if (Get-Process -Name $open -ErrorAction SilentlyContinue) { 'STOPPED: an Unreal is already open there'; exit 4 }
    Remove-Item "$here\Saved\exit.txt" -Force -ErrorAction SilentlyContinue; Set-Content "$here\Saved\options.txt" $Run
    Register-ScheduledTask -TaskName $name -Force -Action (New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\game.ps1`" -Go$(if ($Exe) { ' -Exe' })") -Principal (New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited) -Settings (New-ScheduledTaskSettingsSet -Priority 5 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)) | Out-Null
    Start-ScheduledTask -TaskName $name; 'started'; exit 0
}
if ($Icon) {
    $n = 'Dragon Boat' + $(if ($Exe) { ' (program)' }) + $(if ($Real) { ' (real drum)' }); $more = $(if ($Real) { ' -Real' }) + $(if ($Exe) { ' -Exe' })
    $w = New-Object -ComObject WScript.Shell; $l = $w.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) "$n.lnk"))
    $l.TargetPath = "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe"; $l.Arguments = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File `"$here\game.ps1`" -Play$more"; $l.WorkingDirectory = $here; $l.IconLocation = "$ue,0"; $l.Save(); $l.FullName; exit 0
}
if ($Play) {          # -handleensurepercent=0: a warning of the engine must never stop the game in front of visitors (it froze the finished program on 30 Dec); test runs keep them
    if (Get-Process -Name $open -ErrorAction SilentlyContinue) { [void](New-Object -ComObject WScript.Shell).Popup('Another Unreal is still open on this laptop (the game itself, or a job of Claude). Close it, or wait until it is done, then try again.', 0, 'Dragon Boat', 48); exit 4 }
    Remove-Item "$here\Saved\exit.txt" -Force -ErrorAction SilentlyContinue; Set-Content "$here\Saved\options.txt" ('-fullscreen -ResX=1920 -ResY=1200 -handleensurepercent=0' + $(if ($Real) { ' -drum=real' })); $Go = $true
}
if ($Go) {
    $f = $here.Replace('\', '/'); $o = Get-Content "$here\Saved\options.txt"
    if ($Exe) { $p = Start-Process -FilePath $own -PassThru -ArgumentList "-NoSplash -unattended -abslog=`"$f/Saved/game.log`" $o" }
    else { $p = Start-Process -FilePath $ue -PassThru -ArgumentList "`"$f/JinMingChi.uproject`" -game -NoSplash -NoLiveCoding -NoAnalytics -unattended -DDC=(InstalledEnginePak,Local) -LocalDataCachePath=`"$mh/MHTest/DerivedDataCache`" -abslog=`"$f/Saved/game.log`" $o" }
    $null = $p.Handle; Set-Content "$here\Saved\game.pid" $p.Id; $p.WaitForExit(); Set-Content "$here\Saved\exit.txt" $p.ExitCode
}
