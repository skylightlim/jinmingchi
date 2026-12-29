# 只看不改：这台 Windows 能不能编译、运行、打包金明池争标（Unreal 5.9）。
#   powershell -ExecutionPolicy Bypass -File C:\jmc\Tools\windows\check.ps1
# 每行最后是结论：fine 够、too small 不够、missing 没有。查不出来就写 could not check。
# 不装东西，不改设置。dxdiag 会在临时文件夹写一个文件，读完就删。
# 还没有在真的 Windows 上跑过。
param([switch]$Unreal)      # build.ps1 用：只交出装好的 Unreal，不检查别的
$ErrorActionPreference = 'Stop'; $GB = 1073741824
$todo = New-Object System.Collections.ArrayList

function Say([string]$what, [string]$found, [string]$verdict, [string]$fix) {
    $colour = 'Yellow'; if ($verdict -eq 'fine') { $colour = 'Green' }
    Write-Host ('{0,-20}{1}   ' -f $what, $found) -NoNewline; Write-Host $verdict -ForegroundColor $colour
    if ($verdict -ne 'fine' -and $fix) { [void]$todo.Add("${what}: $fix") }
}
function Grade([bool]$ok, [string]$no) { if ($ok) { 'fine' } else { $no } }
function Skip([string]$what, $err) { Say $what ('(' + $err.Exception.Message + ')') 'could not check' '' }

# 装好的 Unreal：注册表、两代启动器各自的清单、常见的文件夹，都看一遍；文件真的在才算数
function Find-Unreal {
    $dirs = @()
    foreach ($k in 'HKLM:\SOFTWARE\EpicGames\Unreal Engine', 'HKLM:\SOFTWARE\WOW6432Node\EpicGames\Unreal Engine') {
        foreach ($s in @(Get-ChildItem $k -ErrorAction SilentlyContinue)) { $dirs += (Get-ItemProperty $s.PSPath -ErrorAction SilentlyContinue).InstalledDirectory }
    }
    $b = Get-Item 'HKCU:\SOFTWARE\Epic Games\Unreal Engine\Builds' -ErrorAction SilentlyContinue
    if ($b) { foreach ($n in $b.GetValueNames()) { $dirs += [string]$b.GetValue($n) } }
    $list = "$env:ProgramData\Epic\UnrealEngineLauncher\LauncherInstalled.dat"      # 旧启动器：一个 JSON
    if (Test-Path -LiteralPath $list) {
        try { foreach ($i in (Get-Content -LiteralPath $list -Raw -Encoding UTF8 | ConvertFrom-Json).InstallationList) { if ($i.AppName -like 'UE_*') { $dirs += $i.InstallLocation } } } catch { }
    }
    foreach ($list in "$env:LOCALAPPDATA\com.epicgames.eglv2\installations.jsonl", "$env:LOCALAPPDATA\com.epicgames.eglv2\installations.jsonl.prev") {      # 新启动器：一行一个 JSON
        if (-not (Test-Path -LiteralPath $list)) { continue }
        foreach ($l in @(Get-Content -LiteralPath $list -Encoding UTF8)) { try { $i = $l | ConvertFrom-Json; if ($i.artifactId -like 'UE_*' -and $i.complete) { $dirs += $i.dir } } catch { } }
    }
    foreach ($d in [IO.DriveInfo]::GetDrives()) {
        if ($d.DriveType -ne 'Fixed') { continue }
        foreach ($p in 'Program Files\Epic Games', 'Epic Games', 'Epic', 'Unreal', '') {
            foreach ($u in @(Get-ChildItem -Path ($d.Name + $p) -Filter 'UE_*' -Directory -ErrorAction SilentlyContinue)) { $dirs += $u.FullName }
        }
    }
    $seen = @{}
    foreach ($d in $dirs) {
        if (-not $d) { continue }
        $d = $d.Replace('/', '\').TrimEnd('\'); $f = "$d\Engine\Build\Build.version"
        if ($seen[$d] -or -not (Test-Path -LiteralPath $f) -or -not (Test-Path -LiteralPath "$d\Engine\Binaries\Win64\UnrealEditor.exe")) { continue }
        $seen[$d] = $true; $v = Get-Content -LiteralPath $f -Raw | ConvertFrom-Json
        New-Object psobject -Property @{ Path = $d; Short = '{0}.{1}' -f $v.MajorVersion, $v.MinorVersion; Full = '{0}.{1}.{2}' -f $v.MajorVersion, $v.MinorVersion, $v.PatchVersion }
    }
}
if ($Unreal) { Find-Unreal; return }

function Find-VisualStudio {
    $w = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
    if (-not (Test-Path -LiteralPath $w)) { return }
    $old = [Console]::OutputEncoding; try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }      # 从 SSH 进来时没有控制台，这一句会出错；不能因此说没装 Visual Studio
    $json = (& $w -products '*' '-format' 'json' '-utf8') -join "`n"; try { [Console]::OutputEncoding = $old } catch { }
    $all = $json | ConvertFrom-Json; foreach ($v in $all) { $v }
}
# dxdiag 的文字报告会跟着系统语言变，XML 的字段名不会
function Read-DxDiag {
    $file = Join-Path $env:TEMP "jmc-dxdiag-$PID.xml"
    try {
        $p = Start-Process -FilePath dxdiag.exe -ArgumentList "/x `"$file`"" -PassThru
        $end = (Get-Date).AddSeconds(120)
        while ((Get-Date) -lt $end) {
            Start-Sleep -Seconds 2
            if (Test-Path -LiteralPath $file) { try { $x = New-Object System.Xml.XmlDocument; $x.Load($file); return $x } catch { } }
        }
    } finally { try { if (-not $p.HasExited) { $p.Kill() } } catch { }; Remove-Item -LiteralPath $file -Force -ErrorAction SilentlyContinue }
}

Write-Host ''; Write-Host 'Checking this PC for Unreal 5.9. The graphics part can take a minute.'; Write-Host ''
$ue = @(); $vs = @()
try { $ue = @(Find-Unreal) } catch { Skip 'Unreal search' $_ }
try { $vs = @(Find-VisualStudio) } catch { Skip 'VS search' $_ }

# ---------- Windows ----------
try {
    $os = Get-CimInstance Win32_OperatingSystem; $cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
    $build = [int]$os.BuildNumber; $is64 = [Environment]::Is64BitOperatingSystem; $bits = '32-bit'; if ($is64) { $bits = '64-bit' }
    Say 'Windows' "$($os.Caption) $($cv.DisplayVersion), build $build, $bits (needs 64-bit, build 19045 or newer)" (Grade ($build -ge 19045 -and $is64) 'too small') 'run Windows Update until it is Windows 10 22H2 or Windows 11.'
} catch { Skip 'Windows' $_ }

# ---------- 显卡 ----------
# NVIDIA 自己的 nvidia-smi 最准；Windows 报的 AdapterRAM 最多只到 4 GB，不能用
$card = ''; $vram = 0.0; $driver = ''; $dev = @()
try { $dx = Read-DxDiag; if ($dx) { $dev = @($dx.DxDiag.DisplayDevices.DisplayDevice | Where-Object { $_ }) } } catch { }
try {
    $smi = Get-Command nvidia-smi.exe -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($smi) {
        $p = "$(@(& $smi.Path '--query-gpu=name,memory.total,driver_version' '--format=csv,noheader,nounits')[0])" -split '\s*,\s*'
        if ($p.Count -ge 3) { $card = $p[0]; $vram = [double]$p[1] / 1024; $driver = $p[2] }
    }
} catch { }
try {
    if (-not $card) {
        foreach ($d in $dev) {
            $mb = 0; if ("$($d.DedicatedMemory)" -match '(\d+)') { $mb = [int]$Matches[1] }
            if (-not $card -or $mb / 1024 -gt $vram) { $card = "$($d.CardName)"; $vram = $mb / 1024; $driver = "$($d.DriverVersion)" }
        }
        # Windows 写成 32.0.15.9186，NVIDIA 叫 591.86：取最后五位数字
        if ($card -match 'NVIDIA' -and $driver -match '\.') { $n = $driver -replace '\D', ''; if ($n.Length -ge 5) { $n = $n.Substring($n.Length - 5); $driver = $n.Substring(0, 3) + '.' + $n.Substring(3) } }
    }
    if (-not $card) { $card = (@(Get-CimInstance Win32_VideoController | ForEach-Object { $_.Name }) -join ' + ') }
    if ($vram -gt 0) { Say 'Graphics card' ('{0}, {1:n1} GB of video memory (needs 8)' -f $card, $vram) (Grade ($vram -ge 7.5) 'too small') 'this card cannot show the full look. Use the RTX 5060 machine.' }
    elseif ($card) { Say 'Graphics card' "$card, video memory unknown" 'could not check' 'install the NVIDIA driver (SETUP.md, step 4) and run this again.' }
    else { Say 'Graphics card' 'none found' 'missing' 'install the graphics driver (SETUP.md, step 4).' }
    if ($card -match 'NVIDIA' -and $driver -match '^\d+\.\d+') { Say 'Graphics driver' "$driver (Unreal 5.9 suggests 591.86 or newer)" (Grade ([version]$Matches[0] -ge [version]'591.86') 'too small') 'install the newest NVIDIA driver (SETUP.md, step 4), then restart.' }
    elseif ($driver) { Say 'Graphics driver' "$driver (not an NVIDIA card, so no number to compare with)" 'could not check' 'install the newest driver from the maker of the card.' }
    else { Say 'Graphics driver' 'no maker driver found' 'missing' 'install the newest NVIDIA driver (SETUP.md, step 4), then restart.' }
    # DirectX 的 12_2 这一级规定要有光线追踪
    $levels = @($dev | ForEach-Object { $_.FeatureLevels }) -join ','
    if ($levels -match '12_2') { Say 'Ray tracing' 'DirectX feature level 12_2' 'fine' }
    elseif ($card -match 'RTX') { Say 'Ray tracing' 'RTX card (dxdiag did not confirm it in this session)' 'fine' }
    else { Say 'Ray tracing' 'no DirectX feature level 12_2' 'missing' 'needs an RTX card. Without it the lanterns and reflections look simpler.' }
} catch { Skip 'Graphics' $_ }

# ---------- 内存 ----------
$ram = 0
try {
    $cs = Get-CimInstance Win32_ComputerSystem
    $ram = [math]::Round((Get-CimInstance Win32_PhysicalMemory -ErrorAction SilentlyContinue | Measure-Object Capacity -Sum).Sum / $GB); if ($ram -lt 1) { $ram = [math]::Round($cs.TotalPhysicalMemory / $GB) }
    Say 'RAM' "$ram GB (needs 16; Epic recommends 32)" (Grade ($ram -ge 16) 'too small') 'use a PC with 16 GB or more.'
} catch { Skip 'RAM' $_ }
try {
    # 交给 Windows 管时，最大是内存的 3 倍，且不超过所在盘的八分之一（微软的说法）
    $now = [math]::Round((@(Get-CimInstance Win32_PageFileUsage) | Measure-Object AllocatedBaseSize -Sum).Sum / 1024); $set = @(Get-CimInstance Win32_PageFileSetting)
    $auto = $cs.AutomaticManagedPagefile -or @($set | Where-Object { $_.MaximumSize -eq 0 }).Count -gt 0
    if ($auto) {
        $c = Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='$env:SystemDrive'"
        $most = [math]::Floor([math]::Min([math]::Min(3 * $ram, $c.Size / 8 / $GB), $now + $c.FreeSpace / $GB)); $how = "$now GB now, Windows can grow it to $most GB"
    } else { $most = [math]::Round(($set | Measure-Object MaximumSize -Sum).Sum / 1024); $how = "set by hand, at most $most GB" }
    $want = [math]::Max(8, 48 - $ram)
    Say 'Page file' "$how (needs $want GB)" (Grade ($most -ge $want) 'too small') 'make it bigger (SETUP.md, step 5).'
} catch { Skip 'Page file' $_ }

# ---------- 硬盘 ----------
try {
    $have59 = @($ue | Where-Object { $_.Short -eq '5.9' }); $need = 70; if (-not $have59) { $need += 90 }; if (-not $vs) { $need += 40 }
    $room = $false
    foreach ($d in @(Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3')) {
        $free = [math]::Floor($d.FreeSpace / $GB); if ($free -ge $need) { $room = $true }
        Say "Drive $($d.DeviceID)" ('{0} GB free of {1} GB (needs {2}, on one drive)' -f $free, [math]::Round($d.Size / $GB), $need) (Grade ($free -ge $need) 'too small')
    }
    if (-not $room) { [void]$todo.Add("Disk: free up space until one drive has $need GB (SETUP.md, step 2). On separate drives, allow 90 for Unreal, 40 for Visual Studio and 70 for the rest.") }
} catch { Skip 'Drives' $_ }

# ---------- Unreal、Visual Studio ----------
try {
    $other = @($ue | Where-Object { $_.Short -ne '5.9' } | ForEach-Object { $_.Full }) -join ', '; if ($other) { $other = " (also here: $other)" }
    if ($have59) { Say 'Unreal Engine 5.9' "$($have59[0].Full) in $($have59[0].Path)$other" 'fine' }
    else { Say 'Unreal Engine 5.9' "not found$other" 'missing' 'install it with the Epic Games Launcher (SETUP.md, step 7).' }
} catch { Skip 'Unreal Engine 5.9' $_ }
$vsfix = 'run pc.sh vs --yes on the Linux laptop, or vs.ps1 here (SETUP.md, step 6).'
try {
    $good = @($vs | Where-Object { [version]$_.installationVersion -ge [version]'17.14' }); $names = @($vs | ForEach-Object { "$($_.displayName) $($_.installationVersion)" }) -join ', '
    if (-not $vs) { Say 'Visual Studio' 'not found' 'missing' $vsfix } else { Say 'Visual Studio' "$names (needs 2026, or 2022 17.14)" (Grade ($good.Count -gt 0) 'too small') $vsfix }
    # 5.9 不肯用 14.51（编译器有错），而 2026 默认装的正是它；要另外装 14.50。版本号照引擎的办法从 cl.exe 上读
    $cl = @(); foreach ($v in $good) {
        foreach ($t in @(Get-ChildItem -Path (Join-Path $v.installationPath 'VC\Tools\MSVC') -Directory -ErrorAction SilentlyContinue)) {
            $f = Join-Path $t.FullName 'bin\Hostx64\x64\cl.exe'
            if ((Test-Path -LiteralPath $f) -and (Get-Item -LiteralPath $f).VersionInfo.ProductVersion -match '^\d+\.\d+\.\d+') { $cl += [version]$Matches[0] }
        }
    }
    $use = @($cl | Where-Object { ($_ -ge [version]'14.50.35723' -and $_ -lt [version]'14.51') -or ($_ -ge [version]'14.44.35211' -and $_ -lt [version]'14.45') })
    if ($use) { Say 'C++ compiler' "MSVC $($use -join ', ')" 'fine' }
    elseif ($cl) { Say 'C++ compiler' "MSVC $($cl -join ', '), but Unreal 5.9 wants 14.50.35723 or newer, and not 14.51" 'missing' $vsfix }
    else { Say 'C++ compiler' 'none found' 'missing' $vsfix }
} catch { Skip 'Visual Studio' $_ }
try {
    $sdk = @()
    foreach ($k in 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows Kits\Installed Roots', 'HKLM:\SOFTWARE\Microsoft\Windows Kits\Installed Roots') {
        $r = (Get-ItemProperty $k -ErrorAction SilentlyContinue).KitsRoot10; if (-not $r) { continue }
        foreach ($i in @(Get-ChildItem -Path (Join-Path $r 'Include') -Directory -ErrorAction SilentlyContinue)) { if ($i.Name -match '^10(\.\d+){3}$' -and (Test-Path -LiteralPath (Join-Path $i.FullName 'um\windows.h'))) { $sdk += [version]$i.Name } }
    }
    $sdk = @($sdk | Sort-Object -Unique); $ok = @($sdk | Where-Object { $_ -ge [version]'10.0.22621.0' })
    if ($sdk) { Say 'Windows SDK' "$($sdk -join ', ') (needs 10.0.22621 or newer)" (Grade ($ok.Count -gt 0) 'too small') $vsfix } else { Say 'Windows SDK' 'not found' 'missing' $vsfix }
    $net = @(Get-ChildItem 'HKLM:\SOFTWARE\WOW6432Node\Microsoft\Microsoft SDKs\NETFXSDK', 'HKLM:\SOFTWARE\Microsoft\Microsoft SDKs\NETFXSDK' -ErrorAction SilentlyContinue | ForEach-Object { $_.PSChildName } | Where-Object { $_ -match '^\d+(\.\d+)+$' -and [version]$_ -ge [version]'4.6' } | Sort-Object -Unique)
    if ($net) { Say '.NET Framework SDK' "$($net -join ', ') (needs 4.6 or newer)" 'fine' } else { Say '.NET Framework SDK' 'not found' 'missing' $vsfix }
} catch { Skip 'Windows SDK' $_ }

Write-Host ''
if ($todo.Count -eq 0) { Write-Host 'Everything is fine. Next: pc.sh play on the Linux laptop, or build.ps1 -Play here (SETUP.md, step 9).' -ForegroundColor Green }
else { Write-Host 'To do:' -ForegroundColor Yellow; foreach ($t in $todo) { Write-Host "  - $t" }; exit 1 }
