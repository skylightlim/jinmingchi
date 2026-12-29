Set-Location C:\jmc\clothes
$vc = (Get-ChildItem "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat").FullName
cmd /c "`"$vc`" >nul 2>&1 && cl /nologo /O2 /arch:AVX2 /fp:precise /LD cloth_step.c /Fecloth_step.dll /link /EXPORT:run" 
Get-Item cloth_step.dll | ForEach-Object { $_.Name + " " + $_.Length }
