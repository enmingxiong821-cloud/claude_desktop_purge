@echo off
setlocal
cd /d "%~dp0"

net session >nul 2>&1
if not "%errorlevel%"=="0" (
  wscript //nologo "%~dp0_elevate.vbs" "%~f0" "%*"
  exit /b
)

set "PY=%~dp0runtime\python\python.exe"
if not exist "%PY%" set "PY=python"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -X utf8 tools\doctor.py %*
) else (
  "%PY%" -X utf8 tools\doctor.py %*
)
echo.
pause