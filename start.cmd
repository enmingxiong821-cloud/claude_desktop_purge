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
echo   Claude Desktop purge v1.27 (admin menu)
echo ============================================================
echo   [1] one-click solve (check + armor + guard + self-test)
echo   [2] status / self-test
echo   [3] repair
echo   [4] uninstall
echo   [5] OPSEC
echo   [6] model test
echo   [0] exit
echo ============================================================
set /p CHOICE=Choose 1-6, 0 to exit: 
if "%CHOICE%"=="0" goto end
if "%CHOICE%"=="6" goto models
if "%CHOICE%"=="5" goto opsec
if "%CHOICE%"=="4" goto uninstall
if "%CHOICE%"=="3" goto repair
if "%CHOICE%"=="2" goto status
if "%CHOICE%"=="1" goto solve
goto menu

:runpy
set "PY=%~dp0runtime\python\python.exe"
if not exist "%PY%" set "PY="
if not defined PY (
  where py >nul 2>nul
  if %errorlevel%==0 (
    py -3 -X utf8 tools\ccdp.py %1
  ) else (
    python -X utf8 tools\ccdp.py %1
  )
) else (
  "%PY%" -X utf8 tools\ccdp.py %1
)
goto menu

:solve
call :runpy solve
goto menu

:status
call :runpy status
goto menu

:repair
call :runpy repair
goto menu

:uninstall
call :runpy uninstall
goto menu

:opsec
call :runpy opsec --profile low
goto menu

:models
call :runpy models
goto menu

:end
endlocal
exit /b 0