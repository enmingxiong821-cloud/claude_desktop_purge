@echo off
setlocal
cd /d "%~dp0"

rem All menu actions run elevated.
net session >nul 2>&1
if not "%errorlevel%"=="0" (
  wscript //nologo "%~dp0_elevate.vbs" "%~f0"
  exit /b
)

:menu
cls
echo ============================================================
echo   Claude Desktop 全链破甲包 v1.21
echo   admin: yes    repo: %~dp0
echo ============================================================
echo   [1] 安装 / 更新（五层 + 网关 + watchdog）
echo   [2] 状态 / 体检（28 项 doctor + guard）
echo   [3] 一键修复（guard --fix + verify）
echo   [4] 卸载（网关/五层/framing/persona/自启/中继）
echo   [5] OPSEC（low 检查 / 模板生成）
echo   [0] 退出
echo ============================================================
choice /c 123450 /n /m "选择: "
if errorlevel 6 goto end
if errorlevel 5 goto opsec
if errorlevel 4 goto uninstall
if errorlevel 3 goto repair
if errorlevel 2 goto status
if errorlevel 1 goto install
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

:opsec
call "%~dp0opsec.cmd" --check --profile low
goto menu

:end
endlocal
exit /b 0