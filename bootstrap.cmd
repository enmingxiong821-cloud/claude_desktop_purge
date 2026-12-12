@echo off
setlocal
cd /d "%~dp0"

net session >nul 2>&1
if not "%errorlevel%"=="0" (
  wscript //nologo "%~dp0_elevate.vbs" "%~f0" "%*"
  exit /b
)

rem bootstrap.cmd ¡ª double-click entry: download/refresh repo, then install.
set "PS=%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe"
if not exist "%PS%" set "PS=powershell"
"%PS%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0bootstrap.ps1" %*
set "RC=%ERRORLEVEL%"
if not "%RC%"=="0" (
  echo.
  echo [!] bootstrap failed with code %RC%
  pause
)
if "%RC%"=="0" pause
endlocal & exit /b %RC%