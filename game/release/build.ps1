# Run inside the extracted release kit on the Windows build laptop.
# The project in this directory is disposable. Only junctions point to the model library.
param([switch]$Schedule, [int]$Jobs = 3)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$engine = "$env:USERPROFILE\Epic Games\UE_5.9\Engine"
$mh = 'C:\jmc\metahuman\MHTest'
$project = "$root\JinMingChi.uproject"
$status = "$root\status.txt"
$sha = (Get-Content "$root\commit.txt" -Raw).Trim()
if ($sha -notmatch '^[a-f0-9]{40}$') { throw 'Invalid release kit' }
if ($root -match '\s' -or $root.Length -gt 53) { throw 'Extract to a short path without spaces under C:\jmc' }
Set-Location $root

function Check-Idle {
    if (Get-Process -Name 'UnrealEditor*','JinMingChi*','ShaderCompileWorker*','UnrealBuildTool*' -ErrorAction SilentlyContinue) {
        throw 'Unreal is busy. Leave the running session alone and try later.'
    }
    if ((Get-ScheduledTask -TaskName 'jmc-package' -ErrorAction SilentlyContinue).State -eq 'Running') {
        throw 'Another package is in progress'
    }
}

if (Test-Path $status) { throw 'Use a fresh release folder' }
if ($Schedule) {
    Check-Idle
    $name = 'jmc-release'
    if ((Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue).State -eq 'Running') {
        throw 'A release build is still running'
    }
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $root\build.ps1 -Jobs $Jobs"
    $principal = New-ScheduledTaskPrincipal -UserId ([Security.Principal.WindowsIdentity]::GetCurrent().Name) -LogonType Interactive -RunLevel Limited
    $settings = New-ScheduledTaskSettingsSet -Priority 6 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 4)
    Register-ScheduledTask -TaskName $name -Action $action -Principal $principal -Settings $settings -Force | Out-Null
    Start-ScheduledTask -TaskName $name
    exit 0
}

function Step($name, [scriptblock]$command) {
    Check-Idle
    Set-Content $status $name -Encoding ascii
    Write-Host "Running $name"
    # Native compiler tools also send normal progress to stderr in Windows PowerShell.
    $ErrorActionPreference = 'Continue'
    $global:LASTEXITCODE = 1
    & $command 2>&1 | ForEach-Object { "$_" } | Set-Content "$root\$name.log"
    if ($LASTEXITCODE -ne 0) { throw "See $name.log (exit $LASTEXITCODE)" }
}

try {
    Check-Idle
    Set-Content $status 'preflight' -Encoding ascii
    if (-not (Get-CimInstance Win32_VideoController | Where-Object { $_.Name -match 'RTX 5060' })) {
        throw 'This kit needs the RTX 5060 build machine'
    }
    foreach ($path in @("$engine\Build\BatchFiles\RunUAT.bat", "$mh\Content\Game\Lake.umap", "$mh\Content\City")) {
        if (-not (Test-Path $path)) { throw "Missing $path" }
    }
    if ((Get-PSDrive -Name (Get-Item $root).PSDrive.Name).Free -lt (18 * [int64]1024 * 1024 * 1024)) { throw 'Less than 18 GB of free space' }
    foreach ($folder in 'Bank','Boat','Built','Chime','City','Clothes','Crew','Game','Lake','Motion','Moving','Track','Water') {
        New-Item -ItemType Junction -Path "$root\Content\$folder" -Target "$mh\Content\$folder" | Out-Null
    }
    foreach ($data in 'cast.json','chime.json') {
        Copy-Item "$mh\Content\Data\$data" "$root\Content\Data\$data"
    }

    [Environment]::SetEnvironmentVariable('UE-LocalDataCachePath', "$mh\DerivedDataCache", 'Process')
    $f = $root.Replace('\','/')
    $cache = $mh.Replace('\','/') + '/DerivedDataCache'
    Step editor { & "$engine\Build\BatchFiles\Build.bat" JinMingChiEditor Win64 Development "-Project=$project" -WaitMutex -NoHotReloadFromIDE -UBADisableRemote "-MaxParallelActions=$Jobs" }
    Step program { & "$engine\Build\BatchFiles\Build.bat" JinMingChi Win64 Shipping "-Project=$project" -WaitMutex -UBADisableRemote "-MaxParallelActions=$Jobs" }
    Step cook { & "$engine\Binaries\Win64\UnrealEditor-Cmd.exe" "$f/JinMingChi.uproject" '-run=cook' '-targetplatform=Windows' -unversioned -nosound -unattended -NoAnalytics "-DDC=(InstalledEnginePak,Local)" "-LocalDataCachePath=$cache" }
    Step archive { & "$engine\Build\BatchFiles\RunUAT.bat" BuildCookRun "-project=$project" '-platform=Win64' '-clientconfig=Shipping' -skipbuild -nocompileeditor -skipcook -stage -pak -iostore -compressed -nodebuginfo -prereqs -package -archive "-archivedirectory=$root\Package" -unattended '-utf8output' }

    Check-Idle
    Set-Content $status 'testing' -Encoding ascii
    $game = "$root\Package\Windows"
    $exe = "$game\JinMingChi\Binaries\Win64\JinMingChi-Win64-Shipping.exe"
    if (!(Test-Path "$game\JinMingChi.exe") -or !(Test-Path $exe)) { throw 'Missing game executable' }
    New-Item -ItemType Directory "$root\Check" | Out-Null
    $options = "-windowed -ResX=1920 -ResY=1080 -nosound -unattended -NoSplash -NoAnalytics -RenderOffscreen -b=3 -broker=ws://127.0.0.1:1 -jmcshoot=start,market,go,5,crowd,wide -jmcout=$f/Check"
    $proc = Start-Process -FilePath $exe -WorkingDirectory (Split-Path $exe) -ArgumentList $options -PassThru
    $null = $proc.Handle
    if (-not $proc.WaitForExit(600000)) { $proc.Kill(); throw 'Silent game check timed out' }
    if ($proc.ExitCode -ne 0) { throw "Game exited with code $($proc.ExitCode)" }
    $report = Get-Content "$root\Check\report.txt" -Raw -Encoding UTF8
    if ($report -notmatch 'every model is there' -or $report -notmatch 'RTX 5060') { throw 'Check the GPU and missing models in Check\report.txt' }
    foreach ($view in 'start','market','crowd','wide') {
        if (!(Get-ChildItem "$root\Check\*_$view*.png" | Where-Object { $_.Length -gt 10000 })) { throw "Missing $view picture" }
    }
    Set-Content $status "passed $sha" -Encoding ascii
    Write-Host "Checked game in $game"
} catch {
    Set-Content $status "failed $($_.Exception.Message)" -Encoding ascii
    throw
}
