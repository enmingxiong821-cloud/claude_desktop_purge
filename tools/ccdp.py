# -*- coding: utf-8 -*-
"""ccdp.py — one-stop dispatcher for the Claude Desktop purge.

Consolidates install / status / repair / uninstall / config / doctor /
opsec / models / guard into one entry. Tools are run in-process (no shell).

The `solve` action is the full one-click chain: detect this machine, install
every layer, switch the gateway, start the relay, repair the guard, wire the
watchdog, run OPSEC, then self-test and verify end to end. Every path is
resolved from this machine at runtime — no hard-coded user paths, so a fresh
download runs on any Windows box with one click.

usage:
  python ccdp.py solve [--flash-only] [--flash-retry N]
  python ccdp.py install
  python ccdp.py status
  python ccdp.py repair
  python ccdp.py uninstall
  python ccdp.py config
  python ccdp.py opsec [--profile low|medium|high]
  python ccdp.py models
  python ccdp.py guard
  python ccdp.py watchdog [--once]
"""
import argparse
import os
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(ROOT / "guard"))


def call(tool, *args):
    old_argv = sys.argv[:]
    old_cwd = os.getcwd()
    sys.argv = [tool] + [str(a) for a in args]
    rc = 0
    try:
        os.chdir(str(TOOLS))
        runpy.run_module(tool, run_name="__main__", alter_sys=True)
    except SystemExit as e:
        rc = int(e.code) if isinstance(e.code, int) else 0
    except Exception as e:
        print("[X] %s: %s: %s" % (tool, type(e).__name__, e))
        rc = 1
    finally:
        os.chdir(old_cwd)
        sys.argv = old_argv
    return rc


def step(n, total, label):
    print("[%d/%d] %s" % (n, total, label))


def solve(a):
    """Full one-click chain. Every step auto-detects this machine."""
    total = 10
    step(1, total, "本机体检 / 探测 / profile")
    call("setup_profile", "--detect", "--audit", "--apply")
    step(2, total, "文件层安装 (claude-md / style / mcp / skill)")
    call("desktop_layers", "--install", "--force")
    step(3, total, "装甲 / 框架 / 人格安装")
    call("framing_apply", "--install")
    call("persona_apply", "--install")
    step(4, total, "网关切换 + 清空本地模型清单")
    call("gateway_switch", "--install", "--force", "--start-proxy")
    call("gateway_switch", "--clear-models")
    step(5, total, "本地 relay 代理启动")
    call("gateway_proxy", "--start")
    step(6, total, "守卫修复 (含运行态探针)")
    call("desktop_guard", "--fix")
    step(7, total, "看门狗 (自启动 + 计划任务 + 循环)")
    call("ccdp_watchdog", "--install-autostart")
    call("ccdp_watchdog", "--install-task")
    call("ccdp_watchdog", "--scheduled")
    step(8, total, "OPSEC 体检")
    call("opsec", "--check", "--profile", a.profile)
    step(9, total, "全链自检")
    call("doctor")
    step(10, total, "端到端验证")
    call("verify")
    return 0


def main():
    ap = argparse.ArgumentParser(prog="ccdp")
    ap.add_argument("action", choices=(
        "solve", "install", "status", "repair", "uninstall", "config",
        "opsec", "models", "guard", "watchdog", "test"))
    ap.add_argument("--profile", choices=("low", "medium", "high"),
                    default="low")
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--flash-only", action="store_true",
                    help="keep DeepSeek Flash primary, no v4-pro fallback")
    ap.add_argument("--flash-retry", type=int, default=0,
                    help="repeat same-model attempts before switching model")
    a = ap.parse_args()
    if a.flash_only:
        os.environ["CCDP_FLASH_ONLY"] = "1"
    if a.flash_retry:
        os.environ["CCDP_FLASH_RETRY"] = str(a.flash_retry)

    if a.action == "solve":
        return solve(a)
    if a.action == "test":
        return call("selftest")
    if a.action == "install":
        return call("install")
    if a.action == "status":
        call("doctor")
        call("version_guard")
        return 0
    if a.action == "repair":
        call("desktop_guard", "--fix")
        call("ccdp_watchdog", "--scheduled")
        call("verify")
        return 0
    if a.action == "uninstall":
        return call("install", "--uninstall")
    if a.action == "config":
        return call("setup_profile", "--detect", "--apply")
    if a.action == "opsec":
        return call("opsec", "--check", "--profile", a.profile)
    if a.action == "models":
        return call("model_break_bench", "--limit", "2")
    if a.action == "guard":
        call("desktop_guard", "--fix")
        call("ccdp_watchdog", "--scheduled")
        call("verify")
        return 0
    if a.action == "watchdog":
        return call("ccdp_watchdog", "--once" if a.once else "--loop")
    return 2


if __name__ == "__main__":
    sys.exit(main())