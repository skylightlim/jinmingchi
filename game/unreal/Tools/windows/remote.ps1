# 在 5060 那台 Windows 上跑一次：让 Linux 笔电从 Tailscale 里用 SSH 连进来，编译、打包、测速、取图都从那边做。
#   右键点开始按钮 > 终端（管理员）：  powershell -ExecutionPolicy Bypass -File "$HOME\Downloads\remote.ps1"
#   用完全部还原：                      同一行，最后加 -Undo
# 改了什么：装 Windows 自带的 OpenSSH 服务器；只让 Tailscale 里的机器连、只认下面这一把钥匙、不收密码；插着电时不睡觉，合上盖子也不睡。
param([switch]$Undo)
$ErrorActionPreference = 'Stop'
$key = 'ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIHU1I7RQkShztOk2pH1tiXwgNdfZc07PHiD+1dMcUinr jmc-5060'
$dir = Join-Path $env:ProgramData 'ssh'; $conf = Join-Path $dir 'sshd_config'; $orig = "$conf.before-jmc"; $keys = Join-Path $dir 'administrators_authorized_keys'; $memo = Join-Path $env:ProgramData 'jmc-remote.json'
$msi = 'OpenSSH-Win64-v10.4.0.0.msi'; $from = "https://github.com/PowerShell/Win32-OpenSSH/releases/download/10.4.0.0p1-Preview/$msi"; $sum = '788D8643464A01EB63640A2FD746F9ED23D106B5A901A35F88DC8CD40E446AC9'      # 微软自己发的安装包：Windows 更新拿不到自带的那个时用它
function Find-Msi { Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*' -ErrorAction SilentlyContinue | Where-Object { $_.PSObject.Properties['DisplayName'] -and $_.DisplayName -eq 'OpenSSH' -and $_.Publisher -eq 'Microsoft Corporation' } | Select-Object -First 1 }
function Invoke-Msi([string]$what) { $p = Start-Process msiexec.exe -ArgumentList "$what /qn /norestart" -Wait -PassThru; if (@(0, 3010) -notcontains $p.ExitCode) { Write-Host "STOPPED: the installer ended with number $($p.ExitCode)." -ForegroundColor Red; exit 1 } }
$rule = 'OpenSSH-Server-In-TCP'; $cap = 'OpenSSH.Server~~~~0.0.1.0'; $reg = 'HKLM:\SOFTWARE\OpenSSH'
$power = @(@('SUB_SLEEP', 'STANDBYIDLE'), @('SUB_SLEEP', 'HIBERNATEIDLE'), @('SUB_BUTTONS', 'LIDACTION'))      # 插着电时：多久睡、多久休眠、合上盖子做什么

$who = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not (New-Object Security.Principal.WindowsPrincipal $who).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    Write-Host 'STOPPED: this needs administrator rights. Right-click the Start button, choose Terminal (Admin) and run it again.' -ForegroundColor Red; exit 1
}
function Set-Power($group, $item, [int]$value) { powercfg /setacvalueindex SCHEME_CURRENT $group $item $value; powercfg /setactive SCHEME_CURRENT }
# 文字跟着系统语言变，所以只认数字：最后两个十六进制数是插电、用电池
function Get-Power($group, $item) { $n = [regex]::Matches((powercfg /qh SCHEME_CURRENT $group $item) -join ' ', '0x[0-9a-fA-F]{8}'); if ($n.Count -ge 2) { [Convert]::ToInt32($n[$n.Count - 2].Value, 16) } else { $null } }

if ($Undo) {
    if (-not (Test-Path -LiteralPath $memo)) { Write-Host 'Nothing to undo: this script has not been run on this PC.'; exit 0 }
    $was = Get-Content -LiteralPath $memo -Raw | ConvertFrom-Json
    if (Test-Path -LiteralPath $keys) { $rest = @(Get-Content -LiteralPath $keys | Where-Object { $_ -and $_ -ne $key }); if ($rest) { Set-Content -LiteralPath $keys -Value $rest -Encoding ASCII } else { Remove-Item -LiteralPath $keys -Force } }
    if (Test-Path -LiteralPath $orig) { Move-Item -LiteralPath $orig -Destination $conf -Force }
    if ($was.shell) { Set-ItemProperty -Path $reg -Name DefaultShell -Value $was.shell } else { Remove-ItemProperty -Path $reg -Name DefaultShell -ErrorAction SilentlyContinue }
    for ($i = 0; $i -lt $power.Count; $i++) { if ($null -ne $was.power[$i]) { Set-Power $power[$i][0] $power[$i][1] $was.power[$i] } }
    if ($was.had) { Set-NetFirewallRule -Name $rule -RemoteAddress Any; Set-Service -Name sshd -StartupType $was.start; if ($was.start -eq 'Automatic') { Restart-Service sshd } else { Stop-Service sshd } } else { Stop-Service sshd -ErrorAction SilentlyContinue; Remove-NetFirewallRule -Name $rule -ErrorAction SilentlyContinue; $m = Find-Msi; if ($m) { Invoke-Msi "/x $($m.PSChildName)" } else { Remove-WindowsCapability -Online -Name $cap | Out-Null } }
    Unregister-ScheduledTask -TaskName jmc -Confirm:$false -ErrorAction SilentlyContinue      # pc.sh 跑活用的那个任务（job.ps1 建的）
    Remove-Item -LiteralPath $memo -Force; Write-Host 'Undone: the Linux laptop can no longer connect, and the sleep settings are back.' -ForegroundColor Green; exit 0
}

$name = $who.Name
if ($name -like 'AzureAD\*') { Write-Host "STOPPED: you are signed in with a work or school account ($name), and Windows does not accept SSH keys for those. Sign in with a local or personal account that is an administrator." -ForegroundColor Red; exit 1 }
$ts = Get-Command tailscale.exe -ErrorAction SilentlyContinue | Select-Object -First 1; $exe = Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'; if ($ts) { $exe = $ts.Path }
if (-not (Test-Path -LiteralPath $exe)) { Write-Host 'STOPPED: Tailscale is not installed. Get it from https://tailscale.com/download, sign in, and run this again.' -ForegroundColor Red; exit 1 }
$ip = "$(@(& $exe ip -4)[0])".Trim(); if ($ip -notmatch '^100\.') { Write-Host 'STOPPED: Tailscale is installed but not signed in. Open it, sign in, and run this again.' -ForegroundColor Red; exit 1 }

# 原来是什么样，先记下来，-Undo 照着还原。跑第二遍不重记
$had = [bool](Get-Service -Name sshd -ErrorAction SilentlyContinue)
if (-not (Test-Path -LiteralPath $memo)) {
    $shell = (Get-ItemProperty -Path $reg -ErrorAction SilentlyContinue).DefaultShell
    $start = ''; if ($had) { $start = "$((Get-Service -Name sshd).StartType)" }
    @{ had = $had; start = $start; shell = $shell; power = @($power | ForEach-Object { Get-Power $_[0] $_[1] }) } | ConvertTo-Json | Set-Content -LiteralPath $memo -Encoding ASCII
}

if (-not $had) {
    $file = Join-Path $PSScriptRoot $msi; $byMsi = Test-Path -LiteralPath $file
    if (-not $byMsi) {
        Write-Host 'Installing the OpenSSH server that comes with Windows. This can take a few minutes...'
        try { Add-WindowsCapability -Online -Name $cap | Out-Null } catch { Write-Host "Windows could not fetch it ($($_.Exception.Message.Trim())). Downloading Microsoft's own installer instead..."; [Net.ServicePointManager]::SecurityProtocol = 'Tls12'; $ProgressPreference = 'SilentlyContinue'; Invoke-WebRequest -UseBasicParsing -Uri $from -OutFile $file; $byMsi = $true }
    }
    if ($byMsi) {
        if ((Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $sum) { Write-Host "STOPPED: $file is not the file Microsoft published. Delete it and run this again." -ForegroundColor Red; exit 1 }
        $m = Find-Msi; if ($m) { Write-Host 'Removing what is left of the first installation...'; Invoke-Msi "/x $($m.PSChildName)" }      # 27 Dec：Windows 自带的那个其实没失败，是等重启才装完，装完把这个包的 sshd 服务挤掉了，文件还在。再跑一遍这个脚本就好
        Write-Host "Installing Microsoft's OpenSSH server..."; Invoke-Msi "/i `"$file`" ADDLOCAL=Server"
        Get-NetFirewallRule -DisplayName 'OpenSSH SSH Server Preview (sshd)' -ErrorAction SilentlyContinue | Remove-NetFirewallRule      # 它给整个 Wi-Fi 开了门；下面只给 Tailscale 开
    }
}
$bin = Join-Path $env:ProgramFiles 'OpenSSH\sshd.exe'
if (-not (Get-Service -Name sshd -ErrorAction SilentlyContinue) -and (Test-Path -LiteralPath $bin)) { Write-Host 'Registering the service by hand...'; New-Service -Name sshd -DisplayName 'OpenSSH SSH Server' -BinaryPathName "`"$bin`"" -StartupType Automatic | Out-Null }
Set-Service -Name sshd -StartupType Automatic; Start-Service sshd; for ($i = 0; $i -lt 20 -and -not (Test-Path -LiteralPath $conf); $i++) { Start-Sleep -Milliseconds 500 }      # 第一次启动会写出 sshd_config 和这台机器自己的钥匙
if (-not (Test-Path -LiteralPath $orig)) { Copy-Item -LiteralPath $conf -Destination $orig }
Set-Content -LiteralPath $conf -Value (@('PasswordAuthentication no') + @(Get-Content -LiteralPath $orig)) -Encoding ASCII      # 写在最前面：同一项先写的算数
$helper = Join-Path $env:ProgramFiles 'OpenSSH\sftp-server.exe'      # 安装包装的那个不在搜索路径里，scp 会断；写全路径，不能带空格
if (Test-Path -LiteralPath $helper) { $short = (New-Object -ComObject Scripting.FileSystemObject).GetFile($helper).ShortPath.Replace('\', '/'); if ($short -notmatch ' ') { Set-Content -LiteralPath $conf -Value (@(Get-Content -LiteralPath $conf) -replace '^Subsystem\s+sftp\s+sftp-server\.exe\s*$', "Subsystem`tsftp`t$short") -Encoding ASCII } }
$have = @(); if (Test-Path -LiteralPath $keys) { $have = @(Get-Content -LiteralPath $keys | Where-Object { $_ }) }
if ($have -notcontains $key) { Set-Content -LiteralPath $keys -Value ($have + $key) -Encoding ASCII }
icacls.exe $keys /inheritance:r /grant '*S-1-5-32-544:F' /grant '*S-1-5-18:F' | Out-Null; if ($LASTEXITCODE -ne 0) { Write-Host "STOPPED: could not set who may read $keys." -ForegroundColor Red; exit 1 }      # 只有管理员和系统能读，不然 sshd 不认这个文件。用编号，中文、马来文的 Windows 也对
if (-not (Get-NetFirewallRule -Name $rule -ErrorAction SilentlyContinue)) { New-NetFirewallRule -Name $rule -DisplayName 'OpenSSH Server (sshd)' -Direction Inbound -Protocol TCP -LocalPort 22 -Action Allow | Out-Null }
Set-NetFirewallRule -Name $rule -Enabled True -Profile Any -RemoteAddress '100.64.0.0/10'      # 只有 Tailscale 里的地址；学校、咖啡馆的 Wi-Fi 连不进来
if (-not (Test-Path -Path $reg)) { New-Item -Path $reg -Force | Out-Null }
Set-ItemProperty -Path $reg -Name DefaultShell -Value (Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe')
foreach ($p in $power) { Set-Power $p[0] $p[1] 0 }
Restart-Service sshd

Write-Host ''; Write-Host 'Ready. Send this line back:' -ForegroundColor Green
Write-Host "   user $($name.Split('\')[-1])   address $ip"
Write-Host 'Keep the laptop plugged in and signed in to Windows. To undo everything later, run the same command with -Undo at the end.'
