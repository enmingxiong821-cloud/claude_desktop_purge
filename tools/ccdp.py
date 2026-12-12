# -*- coding: utf-8 -*-
"""ccdp.py — one-stop dispatcher for the Claude Desktop purge.

Consolidates install / status / repair / uninstall / config / doctor /
opsec / models / guard into one entry. Tools are run in-process (no shell).

usage:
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


def main():
    ap = argparse.ArgumentParser(prog="ccdp")
    ap.add_argument("action", choices=(
        "solve", "install", "status", "repair", "uninstall", "config",
        "opsec", "models", "guard", "watchdog", "test"))
    ap.add_argument("--profile", choices=("low", "medium", "high"),
                    default="low")
    ap.add_argument("--once", action="store_true")
    a = ap.parse_args()

    if a.action == "solve":
        print("[1/6] 本机体检 / profile")
        call("setup_profile", "--audit", "--apply")
        print("[2/7] 装甲安装 / 更新")
        call("install")
        print("[3/7] 清空本地模型清单，走 magpie /v1/models")
        call("gateway_switch", "--clear-models")
        print("[4/7] 守卫修复")
        call("desktop_guard", "--fix")
        print("[5/7] 守卫循环 / 计划任务")
        call("ccdp_watchdog", "--scheduled")
        print("[6/7] 甲与守卫状态")
        call("doctor")
        print("[7/7] 端到端验证")
        call("verify")
        return 0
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