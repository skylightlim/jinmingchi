@echo off
rem Double-click this file on the booth laptop. OPERATOR.md says what you should see.
title Dragon boat booth
chcp 65001 >nul
cd /d "%~dp0"

rem THE ONE SETTING: where the packaged game is (the folder with JinMingChi.exe in it).
rem Not needed if that folder lies in unreal\Packaged, next to this file, or next to the project folder.
rem Otherwise delete the word "rem" in the next line and write the right folder:
rem set "BOOTH_GAME=D:\Games\Windows"

rem node.exe and cloudflared.exe may simply lie next to this file. If not, the installed ones are used.
set "PATH=%~dp0;%PATH%;%ProgramFiles%\nodejs;%ProgramFiles%\cloudflared;%ProgramFiles(x86)%\cloudflared"

if not exist "%~dp0start.mjs" goto nofiles
where node >nul 2>nul
if errorlevel 1 goto nonode

rem Game options can be added at the end of the next line, for example -boats=3 or -demo=60
:again
node "%~dp0start.mjs" %*
if %errorlevel% equ 0 exit /b 0
if %errorlevel% equ 3 goto wait
echo.
echo   The launcher stopped unexpectedly. Starting it again in 5 seconds.
timeout /t 5 /nobreak >nul
goto again

:nofiles
echo.
echo   MISSING  start.mjs should be next to this file. Unzip or copy the whole project folder, not only this file.
goto wait

:nonode
echo.
echo   MISSING  Node.js, the program that runs the booth.
echo   Install the LTS version from https://nodejs.org and start this again,
echo   or copy node.exe into the folder this file is in.

:wait
echo.
pause
exit /b 1
