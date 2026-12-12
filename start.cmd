@echo off
setlocal
cd /d "%~dp0"

if not "%CCDP_ELEVATE%"=="0" (
  net session >nul 2>&1
  if not "%errorlevel%"=="0" (
    wscript //nologo "%~dp0_elevate.vbs" "%~f0"
    exit /b
  )
)

:menu
cls
echo ============================================================
echo   Claude Desktop purge v1.22 (admin menu)
echo ============================================================
echo   [1] install / update
echo   [2] status / doctor
echo   [3] repair
echo   [4] uninstall
echo   [5] OPSEC
echo   [6] detect machine + apply profile
echo   [0] exit
echo ============================================================
set /p CHOICE=Choose 1-6, 0 to exit: 
if "%CHOICE%"=="0" goto end
if "%CHOICE%"=="6" goto autosetup
if "%CHOICE%"=="5" goto opsec
if "%CHOICE%"=="4" goto uninstall
if "%CHOICE%"=="3" goto repair
if "%CHOICE%"=="2" goto status
if "%CHOICE%"=="1" goto install
goto menu

:install
call "%~dp0install.cmd"
goto menu

:status
call "%~dp0doctor.cmd"
goto menu

:repair
call "%~dp0install.cmd" --repair
goto menu

:uninstall
call "%~dp0uninstall.cmd"
goto menu

:autosetup
call "%~dp0autocfg.cmd"
goto menu

:opsec
call "%~dp0opsec.cmd" --check --profile low
goto menu

:end
endlocal
exit /b 0
