@echo off
rem Frame rate test for the RTX 5060. Usage:  measure.bat C:\jmc\Saved\Package\Windows\JinMingChi.exe C:\jmc\Saved\speed
rem Every run visits the same seven places. Results: OUT\<run>\report.txt. Takes about 25 minutes; don't use the PC meanwhile.
if "%~2"=="" (echo Usage: measure.bat path\to\JinMingChi.exe output\folder& pause& exit /b 1)
set G=%~1
if exist "%G%" goto there
echo "%G%" is not there. Package the game first: build.ps1
pause
exit /b 1
:there
set OUT=%~2
set BAD=0
set B=r.VSync=0,t.MaxFPS=0,r.DynamicRes.OperationMode=0,r.ScreenPercentage=75
set S=-RenderOffscreen -unattended -NoSound -ResX=1920 -ResY=1080 -boats=3 -broker=ws://127.0.0.1:9 -jmcsettle=8 -jmcshoot=reveal,market,crowd,go,8,chase,crew:0
rem The first run only builds shaders. Ignore its numbers.
call :run warmup "-dpcvars=%B%"
call :run 0_base "-dpcvars=%B%"
call :run 1_res58 "-dpcvars=%B%,r.ScreenPercentage=58"
call :run 2_lamps2 "-dpcvars=%B%,r.MegaLights.NumSamplesPerPixel=2"
call :run 3_moon_megalights "-dpcvars=%B%,r.MegaLights.DirectionalLights=1"
call :run 4_people_not_traced "-dpcvars=%B%,r.RayTracing.Geometry.SkeletalMeshes=0"
call :run 5_indirect_low "-dpcvars=%B%,r.Lumen.FinalGatherMethod=0"
call :run 6_no_reflections "-dpcvars=%B%,r.Lumen.Reflections.Allow=0"
rem Keep the quotes: without them "call" cuts the word at the = sign and the profile name gets lost.
call :run 7_high "-dpcvars=%B%" "-DeviceProfile=JmcHigh"
type "%OUT%\0_base\report.txt"
echo Send the whole folder %OUT% back.
if not %BAD%==0 echo %BAD% run(s) ended without a report. The game stopped early there.
pause
exit /b %BAD%

:run
echo %TIME%  %~1
if exist "%OUT%\%~1\report.txt" del "%OUT%\%~1\report.txt"
start /wait "" "%G%" %S% %2 %3 -jmcout="%OUT%\%~1"
if not exist "%OUT%\%~1\report.txt" set /a BAD+=1
exit /b 0
