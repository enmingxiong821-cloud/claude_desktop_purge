@echo off
setlocal
rem bootstrap.cmd — double-click entry: download/refresh repo, then install.
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS%" set "PS=powershell"
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap.ps1" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo [!] bootstrap failed with code %RC%
  pause
)
endlocal & exit /b %RC%