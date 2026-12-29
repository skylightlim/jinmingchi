# 在 5060 上替 Linux 那边跑长活：开工、看进度、停下。pc.sh 会来叫，不用手动跑。
#   SSH 连进来的会话没有桌面：窗口开不出来，连接一断里面的程序也跟着停。所以把活交给「任务计划程序」，在登录着的那个人的桌面上跑。
#   输出和结束码写在 Saved\pc\，断了线再连上来，从断的地方接着看。
param(
    [string]$Start = '',      # 活的名字：build、shots……
    [string]$Line = '',       # 交给 cmd 的一行命令；.bat 前面要写 call，不然不会回来写结束码
    [switch]$Admin,           # 这个活要管理员权限（装 Visual Studio）
    [long]$Follow = -1,       # 从日志的第几个字节看起，一直看到干完
    [switch]$Stop
)
$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue'; $task = 'jmc'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..\..')).ProviderPath.TrimEnd('\'); $dir = Join-Path $root 'Saved\pc'
$cmd = Join-Path $dir 'job.cmd'; $log = Join-Path $dir 'log.txt'; $end = Join-Path $dir 'exit.txt'; $name = Join-Path $dir 'name.txt'
function Test-Busy { $t = Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue; return [bool]($t -and "$($t.State)" -eq 'Running') }
function Out([string]$s) { [Console]::Out.WriteLine($s); [Console]::Out.Flush() }

if ($Start) {
    if (Test-Busy) { Out "STOPPED: `"$(Get-Content -LiteralPath $name)`" is still running on the PC. pc.sh follow shows it, pc.sh stop ends it."; exit 4 }
    $me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
    if (-not (Get-Process -Name explorer -IncludeUserName -ErrorAction SilentlyContinue | Where-Object { $_.UserName -eq $me })) { Out "STOPPED: $me is not signed in at the PC, so there is no desktop to work on. Ask for that, then run this again."; exit 5 }
    [void](New-Item -ItemType Directory -Force -Path $dir); Remove-Item -LiteralPath $log, $end -Force -ErrorAction SilentlyContinue; Set-Content -LiteralPath $name -Value $Start -Encoding ASCII
    # 结束码要先写 > 再写 echo：写成 echo 1>文件，cmd 会把 1 当成「第一路输出」，文件里就没有数字了
    [IO.File]::WriteAllText($cmd, (@('@echo off', 'chcp 65001 >nul', "title JinMingChi: $Start", "echo The Linux laptop is using this PC: $Start", 'echo Please leave this window open. Closing it stops the work.', "cd /d `"$root`"",
        "$Line <nul >`"$log`" 2>&1", ">`"$end`" echo %ERRORLEVEL%") -join "`r`n") + "`r`n", (New-Object Text.UTF8Encoding $false))
    $level = 'Limited'; if ($Admin) { $level = 'Highest' }
    # 不写 Priority 就是 7，比普通程序低一等，测出来的帧率会偏低；不写电池那两项，拔了电源就不开工、开了的也会停
    Register-ScheduledTask -TaskName $task -Force -Action (New-ScheduledTaskAction -Execute $env:ComSpec -Argument "/d /c `"$cmd`"") -Principal (New-ScheduledTaskPrincipal -UserId $me -LogonType Interactive -RunLevel $level) `
        -Settings (New-ScheduledTaskSettingsSet -Priority 5 -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries) | Out-Null
    Start-ScheduledTask -TaskName $task
    for ($i = 0; $i -lt 60; $i++) { if (Test-Path -LiteralPath $log) { exit 0 }; Start-Sleep -Milliseconds 500 }
    Out ('STOPPED: Windows took the job but did not start it within 30 seconds (its code: 0x{0:X}). Is somebody signed in at the PC?' -f (Get-ScheduledTaskInfo -TaskName $task).LastTaskResult); exit 6
}

if ($Follow -ge 0) {
    # 每行「看到第几个字节 这一段的 base64」：文字编码、断在半行都不会弄错。最后一行 exit 结束码；窗口被关、电脑重启了就是 gone
    $at = $Follow; $buf = New-Object byte[] 30000; $n = 0; $gone = $false
    while ($true) {
        $code = ''; if (Test-Path -LiteralPath $end) { $code = "$(Get-Content -LiteralPath $end -TotalCount 1 -ErrorAction SilentlyContinue)".Trim() }      # 先看结束码再读日志，最后几行才不会漏
        if (Test-Path -LiteralPath $log) {
            $f = [IO.File]::Open($log, 'Open', 'Read', 'ReadWrite, Delete')
            try { [void]$f.Seek($at, 'Begin'); while (($k = $f.Read($buf, 0, $buf.Length)) -gt 0) { $at += $k; Out "$at $([Convert]::ToBase64String($buf, 0, $k))" } } finally { $f.Close() }
        }
        if ($code) { Out "exit $code"; exit 0 }
        if ($gone) { Out 'gone'; exit 0 }
        if ($n++ % 10 -eq 0) { Out '.'; $gone = -not (Test-Busy) }      # 没有新日志也报个平安：那头断了，这里一写就出错退出，不会一直挂着
        Start-Sleep -Milliseconds 500
    }
}

if ($Stop) {
    $all = @(Get-CimInstance Win32_Process -Filter "Name = 'cmd.exe'" | Where-Object { "$($_.CommandLine)".Contains($cmd) })
    if (-not $all) { Out 'Nothing is running on the PC.'; exit 0 }
    foreach ($p in $all) { taskkill.exe /PID $p.ProcessId /T /F | Out-Null }      # /T：连它开的编译器、游戏一起
    Out "Stopped: $(Get-Content -LiteralPath $name)."; exit 0
}
