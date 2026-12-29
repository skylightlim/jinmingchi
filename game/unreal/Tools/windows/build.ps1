# 编译、试玩、打包金明池争标（Windows，Unreal 5.9）。第一次用先照 SETUP.md 装好软件。
#   powershell -ExecutionPolicy Bypass -File C:\jmc\Tools\windows\build.ps1 -Play     编译好直接开游戏
#   powershell -ExecutionPolicy Bypass -File C:\jmc\Tools\windows\build.ps1           编译并打包，最后印出包在哪
# 哪一步出错就停在哪一步，印出错误那几行和日志的位置。还没有在真的 Windows 上跑过。
param(
    [switch]$Play,                                                             # 编译后开游戏，不打包
    [switch]$Import,                                                           # 先导入 Import\ 里的模型（要 JinMingChi-import.zip）
    [switch]$NoPackage,                                                        # 编译完（要的话再导入）就停，不打包：看看编不编得过
    [ValidateSet('Development', 'Shipping')][string]$Config = 'Development',   # Development 留着日志，好查错
    [int]$Jobs = 0,                                                            # 同时做几件；0 是按内存算，内存不够就写 2
    [string]$UE = '',                                                          # Unreal 5.9 的文件夹，自动找不到才要写
    [string]$Out = '',                                                         # 包放哪，不写就是 Saved\Package
    [string]$GameArgs = ''                                                     # -Play 时给游戏的选项，不带横线，如 "b=1 boats=2"
)
$ErrorActionPreference = 'Stop'; $GB = 1073741824
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).ProviderPath.TrimEnd('\')
$proj = Join-Path $root 'JinMingChi.uproject'; $logs = Join-Path $root 'Saved\Logs\windows'

function Fail([string]$why, [string]$log) {
    Write-Host ''; Write-Host "STOPPED: $why" -ForegroundColor Red
    if ($log -and (Test-Path -LiteralPath $log)) {
        $all = @(Get-Content -LiteralPath $log -Encoding UTF8)
        $hit = @($all | Where-Object { $_ -cmatch 'error [A-Z]+\d+|fatal error|[Ee]rror:|ERROR:|banned|heap space|paging file|ut of memory' } | Select-Object -Unique | Select-Object -First 12)
        if (-not $hit) { $hit = @($all | Select-Object -Last 12) }
        foreach ($l in $hit) { if ($l.Length -gt 300) { $l = $l.Substring(0, 300) }; Write-Host "   $l" }
        if (($hit -join ' ') -match 'C1060|C1076|C3859|heap space|paging file|ut of memory') { Write-Host '   The PC ran out of memory. Close other programs and run the same command with -Jobs 2 at the end.' -ForegroundColor Yellow }
        Write-Host "   Full log: $log"
    }
    exit 1
}
# 不接管输出：编译器和 Unreal 直接写在这个窗口里，日志由它们自己存，中文不会乱
function Step([string]$title, [string]$exe, [string]$line, [string]$log) {
    Write-Host ''; Write-Host "== $title" -ForegroundColor Cyan; Write-Host "   $exe $line" -ForegroundColor DarkGray
    if (-not (Test-Path -LiteralPath $exe)) { Fail "$exe is not there. Is Unreal 5.9 fully installed?" '' }
    $t = Get-Date; $i = New-Object System.Diagnostics.ProcessStartInfo
    $i.FileName = $exe; $i.Arguments = $line; $i.WorkingDirectory = $root; $i.UseShellExecute = $false
    # .bat 要交给 cmd。/s 让它只去掉最外面一对引号，里面带空格的路径不受影响
    if ($exe -like '*.bat') { $i.FileName = $env:ComSpec; $i.Arguments = '/d /s /c ""' + $exe + '" ' + $line + '"' }
    $p = [System.Diagnostics.Process]::Start($i); $p.WaitForExit()
    if ($p.ExitCode -ne 0) { Fail "$title failed (code $($p.ExitCode))." $log }
    Write-Host ('   done in {0:n1} minutes' -f ((Get-Date) - $t).TotalMinutes) -ForegroundColor Green
}

# ---------- 开工之前 ----------
if (-not (Test-Path -LiteralPath $proj)) { Fail "JinMingChi.uproject is not in $root. Unzip the whole folder again and keep its layout." '' }
if ($UE) { $UE = $UE.TrimEnd('\') } else { $u = @(& (Join-Path $PSScriptRoot 'check.ps1') -Unreal | Where-Object { $_.Short -eq '5.9' }); if ($u) { $UE = $u[0].Path } }
if (-not $UE) { Fail 'Unreal Engine 5.9 was not found. Install it (SETUP.md, step 7), or add -UE "D:\folder\UE_5.9" to the command.' '' }
if (Get-Process -Name 'UnrealEditor', 'UnrealEditor-Cmd' -ErrorAction SilentlyContinue) { Fail 'Unreal is still running. Close it (or finish the other build) and run this again.' '' }
if ($Import) { if (-not (Test-Path -LiteralPath (Join-Path $root 'Import\Mesh'))) { Fail 'Import\Mesh is missing. -Import needs the second zip, JinMingChi-import.zip (SETUP.md, step 3).' '' } }
elseif (-not (Test-Path -LiteralPath (Join-Path $root 'Content\Jmc\Mesh'))) { Fail 'Content\Jmc is missing, so the game would be empty. Unzip JinMingChi-windows.zip again, or make a new one on the Linux laptop.' '' }
if (-not $Out) { $Out = Join-Path $root 'Saved\Package' } elseif (-not [IO.Path]::IsPathRooted($Out)) { $Out = Join-Path $root $Out }
$Out = $Out.TrimEnd('\'); [void](New-Item -ItemType Directory -Force -Path $logs)

# 16 GB 内存：编译 4 个一起（一个最多要两三 GB），着色器 6 个一起（留 8 GB 给打包、2 GB 给系统）
$ram = [math]::Round((Get-CimInstance Win32_ComputerSystem).TotalPhysicalMemory / $GB); $cores = (Get-CimInstance Win32_Processor | Measure-Object NumberOfCores -Sum).Sum
$left = [math]::Max(1, $ram - 10); $shaders = $left
if ($Jobs -gt 0) { $shaders = $Jobs } else { $Jobs = [math]::Max(1, [math]::Min($cores, [math]::Round($ram / 4))) }
$each = ($left / $shaders).ToString('0.###', [Globalization.CultureInfo]::InvariantCulture); $s = '[DevOptions.Shaders]:'
$ini = "-ini:Engine:${s}bForceUseSCWMemoryPressureLimits=True,${s}CookerMemoryUsedInGB=8,${s}MemoryToLeaveForTheOSInGB=2,${s}MemoryUsedPerSCWProcessInGB=$each"
Write-Host "Unreal: $UE"; Write-Host "$ram GB of RAM, $cores cores: $Jobs compile jobs and up to $shaders shader jobs at a time."

$ddc = Join-Path $root 'DerivedDataCache\DDC.ddp'      # 引擎自己会去读，这里只说一声有没有
if (Test-Path -LiteralPath $ddc) { Write-Host ('Model cache: {0:n1} GB, so the models need no processing.' -f ((Get-Item -LiteralPath $ddc).Length / $GB)) } else { Write-Host 'No model cache (JinMingChi-cache.zip): the first start also processes every model, which can take an hour or more.' }
$batch = Join-Path $UE 'Engine\Build\BatchFiles'; $bin = Join-Path $UE 'Engine\Binaries\Win64'
function Build([string]$title, [string]$target, [string]$cfg) {
    $log = Join-Path $logs "$target.txt"
    # UBADisableRemote：编译器不对外开网络端口
    Step $title (Join-Path $batch 'Build.bat') "$target Win64 $cfg -Project=`"$proj`" -WaitMutex -MaxParallelActions=$Jobs -UBADisableRemote -Log=`"$log`"" $log
}

# ---------- 编译、导入、试玩 ----------
# 编译器只比钟点：解压出来的文件带着 Linux 上改它的时间，要是比这里上一次编译还早，就当没改过、不重编。落到这台机器上的时间更晚的，按那个算
@(Get-Item -LiteralPath $proj) + @(Get-ChildItem -LiteralPath (Join-Path $root 'Source'), (Join-Path $root 'Config') -Recurse -File) | Where-Object { $_.CreationTimeUtc -gt $_.LastWriteTimeUtc } | ForEach-Object { $_.LastWriteTimeUtc = $_.CreationTimeUtc }
Build 'Compile for the editor' 'JinMingChiEditor' 'Development'
if ($Import) {
    # 贴图已经在 Content\Jmc 里，原图不在包里，所以跳过贴图这一步。路径用正斜杠：反斜杠会被当成转义
    if (-not $env:JMC_ONLY) { $env:JMC_ONLY = 'mat,mesh,people' }
    # 命令行工具默认没有渲染器，5.9 里没有渲染器就编不了材质，所以两个开关都要
    $log = Join-Path $logs 'import.txt'
    Step 'Import the models' (Join-Path $bin 'UnrealEditor-Cmd.exe') ('"{0}" -run=pythonscript -script="{1}/Tools/import.py" -AllowCommandletRendering -RenderOffscreen -unattended {2} -abslog="{3}"' -f $proj, $root.Replace('\', '/'), $ini, $log) $log
}
if ($Play) {
    $log = Join-Path $logs 'play.txt'
    Write-Host ''; Write-Host 'Starting the game. The first start compiles shaders, so the window can stay black for a long time.'
    Write-Host 'Space starts a race against bots, 1 and 2 row, R resets, Alt+F4 quits.'
    $more = @($GameArgs -split '\s+' | Where-Object { $_ } | ForEach-Object { '-' + $_.TrimStart('-') }) -join ' '
    Step 'Play' (Join-Path $bin 'UnrealEditor.exe') ('"{0}" -game {1} -windowed -ResX=1920 -ResY=1080 -NoLiveCoding -NoAnalytics {2} {3} -abslog="{4}"' -f $proj, $more, '-ini:EditorPerProjectUserSettings:[/Script/ModelContextProtocol.ModelContextProtocolSettings]:bAutoStartServer=False', $ini, $log) $log
    exit 0
}
if ($NoPackage) { Write-Host ''; Write-Host 'Compiled. Nothing was packaged (-NoPackage).' -ForegroundColor Green; exit 0 }

# ---------- 打包 ----------
Build 'Compile the game' 'JinMingChi' $Config
$env:uebp_LogFolder = Join-Path $logs 'package'      # RunUAT 每次开工会清空这个文件夹
$line = 'BuildCookRun -project="{0}" -target=JinMingChi -platform=Win64 -clientconfig={1} -cook -stage -pak -iostore -compressed -zenstore -prereqs -package -archive -archivedirectory="{2}" -nop4 -utf8output -unattended {3}' -f $proj, $Config, $Out, $ini
if ($Config -eq 'Shipping') { $line += ' -nodebuginfo' }
Step 'Cook and package' (Join-Path $batch 'RunUAT.bat') $line (Join-Path $logs 'package\Log.txt')

# 路径里已经有 Windows 开头的文件夹时，RunUAT 不会再多建一层 Windows
$exe = @((Join-Path $Out 'Windows\JinMingChi.exe'), (Join-Path $Out 'JinMingChi.exe')) | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if (-not $exe) { Fail "packaging finished, but JinMingChi.exe is not under $Out." (Join-Path $logs 'package\Log.txt') }
$dir = Split-Path -Parent $exe; $size = (Get-ChildItem -LiteralPath $dir -Recurse -File | Measure-Object Length -Sum).Sum / $GB
Write-Host ''; Write-Host 'The packaged game is here:' -ForegroundColor Green
Write-Host "   $exe"
Write-Host ('   {0:n1} GB. Copy the whole folder {1} to the other PC, not just the .exe.' -f $size, $dir)
