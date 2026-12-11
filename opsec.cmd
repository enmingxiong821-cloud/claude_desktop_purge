@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0runtime\python\python.exe"
if not exist "%PY%" set "PY=python"
where py >nul 2>nul
if %errorlevel%==0 (
  py -3 -X utf8 tools\opsec.py %*
) else (
  "%PY%" -X utf8 tools\opsec.py %*
)
echo.
pause