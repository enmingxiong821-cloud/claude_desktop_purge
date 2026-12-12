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

:menu
cls
echo ============================================================
echo   Claude Desktop 全链破甲包 v1.22
echo   管理员：是    目录：%~dp0
echo ============================================================
echo   [1] 一键破甲 / 更新（五层 + 网关 + watchdog）
echo   [2] 状态 / 体检（29 项 doctor + guard）
echo   [3] 一键修复（guard --fix + verify）
echo   [4] 卸载（网关/五层/framing/persona/自启/中继）
echo   [5] OPSEC（low 检查 / 模板生成）
echo   [6] 环境体检 / 自动配置（按本机生成 profile）
echo   [0] 退出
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