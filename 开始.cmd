@echo off
setlocal
cd /d "%~dp0"

rem 管理员权限（测试可设 CCDP_ELEVATE=0 跳过提权）
if not "%CCDP_ELEVATE%"=="0" (
  net session >nul 2>&1
  if not "%errorlevel%"=="0" (
    wscript //nologo "%~dp0_elevate.vbs" "%~f0"
    exit /b
  )
)

rem 首次无 Python：自动走 bootstrap 下载 runtime
if exist "%LOCALAPPDATA%\ccdp\runtime\python\python.exe" goto menu
if exist "%~dp0runtime\python\python.exe" goto menu
where py >nul 2>nul && goto menu
where python >nul 2>nul && goto menu
echo [i] 未检测到 Python，启动 bootstrap 安装便携 runtime...
call "%~dp0bootstrap.cmd"
exit /b

:menu
cls
echo ============================================================
echo   Claude Desktop 全链破甲包 v1.34
echo   管理员：是    目录：%~dp0
echo ============================================================
echo   [1] 一键解决（探测 + 层 + 装甲 + 网关 + 中继
echo       + 守卫 + 看门狗 + OPSEC + 自检 + 验证）
echo   [2] 状态 / 自检
echo   [3] 一键修复
echo   [4] 卸载
echo   [5] OPSEC
echo   [6] 模型测试
echo   [0] 退出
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
set "PY=%LOCALAPPDATA%\ccdp\runtime\python\python.exe"
if not exist "%PY%" set "PY=%~dp0runtime\python\python.exe"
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
echo.
pause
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
