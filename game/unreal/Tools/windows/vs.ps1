# 装 Visual Studio Community 2026 和 Unreal 5.9 要的零件，全程不用人点。已经有 2026 的话只补缺的零件。会下载好多 GB：先得到主人同意再跑。
#   从 Linux：pc.sh vs --yes      在这台上手动：管理员终端里 powershell -ExecutionPolicy Bypass -File C:\jmc\Tools\windows\vs.ps1
#   零件照引擎自己的名单 Engine\Config\Windows\Windows_SDK.json；14.50 要点名，2026 默认装的 14.51 引擎不肯用。
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'      # 开着进度条，5.1 的下载会慢很多
if (-not (New-Object Security.Principal.WindowsPrincipal ([Security.Principal.WindowsIdentity]::GetCurrent())).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) { Write-Host 'STOPPED: this needs administrator rights. Right-click the Start button, choose Terminal (Admin) and run it again.'; exit 1 }
$parts = 'Microsoft.VisualStudio.Workload.NativeDesktop', 'Microsoft.VisualStudio.Workload.NativeGame', 'Microsoft.VisualStudio.Workload.ManagedDesktop', 'Microsoft.VisualStudio.Component.VC.14.50.18.0.x86.x64', 'Microsoft.VisualStudio.Component.VC.14.50.18.0.ATL',
    'Microsoft.VisualStudio.Component.VC.DiagnosticTools', 'Microsoft.VisualStudio.Component.VC.ASAN', 'Microsoft.VisualStudio.Component.Windows11SDK.26100', 'Microsoft.Net.Component.4.8.SDK', 'Component.Unreal.Ide', 'Component.Unreal.Debugger'
$exe = Join-Path $env:TEMP 'vs_community.exe'; $line = ''
$where = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
if (Test-Path -LiteralPath $where) { $have = @(& $where -products Microsoft.VisualStudio.Product.Community -version '[18.0,19.0)' -property installationPath)[0]; if ($have) { $line = "modify --installPath `"$have`" "; Write-Host "Visual Studio 2026 is already in $have. Adding what is missing." } }
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
Invoke-WebRequest -UseBasicParsing -Uri 'https://aka.ms/vs/stable/vs_community.exe' -OutFile $exe
$sig = Get-AuthenticodeSignature -LiteralPath $exe; if ("$($sig.Status)" -ne 'Valid' -or $sig.SignerCertificate.Subject -notmatch 'O=Microsoft Corporation') { Write-Host 'STOPPED: the downloaded installer is not signed by Microsoft.'; exit 1 }
$line += '--passive --wait --norestart ' + (@($parts | ForEach-Object { "--add $_" }) -join ' ')
Write-Host 'Installing Visual Studio. This downloads many gigabytes and can take an hour or more. Its own window shows how far it is.'
$t = Get-Date; $p = Start-Process -FilePath $exe -ArgumentList $line -PassThru; $null = $p.Handle      # 先碰一下 Handle，不然 5.1 事后读不到结束码
while (-not $p.WaitForExit(300000)) { Write-Host ('   {0:n0} minutes...' -f ((Get-Date) - $t).TotalMinutes) }
if ($p.ExitCode -eq 0) { Write-Host 'Visual Studio is ready.'; exit 0 }
if (3010, 1641 -contains $p.ExitCode) { Write-Host 'Visual Studio is ready, but Windows wants a restart first. Somebody has to sign in at the PC afterwards.'; exit 0 }
Write-Host "STOPPED: the Visual Studio installer gave up with code $($p.ExitCode). Its last errors:"
Get-ChildItem -Path $env:TEMP -Filter 'dd_*.log' | Where-Object { $_.LastWriteTime -gt $t } | ForEach-Object { Select-String -LiteralPath $_.FullName -Pattern 'Error' -CaseSensitive } | Select-Object -Last 8 | ForEach-Object { $s = $_.Line; if ($s.Length -gt 300) { $s = $s.Substring(0, 300) }; Write-Host "   $s" }
Write-Host 'The codes are explained under "Error codes" in https://learn.microsoft.com/visualstudio/install/use-command-line-parameters-to-install-visual-studio'; exit 1
