#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""install.py — Claude Desktop purge, one-click portable installer

No hard-coded user paths and no shell. Everything is resolved from:
  * this file's directory (the repo),
  * %LOCALAPPDATA% / %USERPROFILE% / %APPDATA%,
  * Get-AppxPackage for the Claude install (via asar_patch.install_dir).

Usage:
  python install.py              # install / refresh
  python install.py --dry-run    # inspect only
  python install.py --uninstall  # rollback
  python install.py --no-autostart
"""
import argparse
import ctypes
import os
import runpy
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TOOLS = ROOT / "tools"
sys.path.insert(0, str(TOOLS))
PORT = 3429


def is_admin():
    if os.name != "nt":
        return True
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def elevate():
    """Relaunch this installer with UAC; returns True when a child was launched."""
    if os.name != "nt" or is_admin():
        return False
    argv = [sys.executable, str(Path(__file__).resolve())] + sys.argv[1:]
    params = subprocess.list2cmdline(argv)
    try:
        rc = ctypes.windll.shell32.ShellExecuteW(
            None, "runas", sys.executable, params, str(ROOT), 1)
        if rc <= 32:
            print("[X] UAC cancelled or launch failed (code %s)" % rc)
            return False
        return True
    except Exception as e:
        print("[X] elevate failed:", e)
        return False


def run(mod, *args, critical=True):
    """Run a tool module in-process; no subprocess, no shell."""
    old_argv = sys.argv[:]
    old_cwd = os.getcwd()
    sys.argv = [mod] + [str(a) for a in args]
    print("\n[>] %s %s" % (mod, " ".join(str(a) for a in args)))
    rc = 0
    try:
        os.chdir(str(TOOLS))
        runpy.run_module(mod, run_name="__main__", alter_sys=True)
    except SystemExit as e:
        rc = int(e.code) if isinstance(e.code, int) else 0
    except Exception as e:
        print("[X] %s: %s: %s" % (mod, type(e).__name__, e))
        rc = 1
    finally:
        os.chdir(old_cwd)
        sys.argv = old_argv
    if rc != 0 and critical:
        print("[!] %s rc=%d" % (mod, rc))
    return rc


def check_python():
    v = sys.version_info
    print("[i] Python %d.%d.%d" % (v.major, v.minor, v.micro))
    if (v.major, v.minor) < (3, 9):
        print("[X] Python 3.9+ required")
        return 1
    return 0


def detect_claude():
    try:
        import asar_patch
        return asar_patch.install_dir() or ""
    except Exception:
        return ""


def detect_claude_data():
    try:
        import claude_paths
        root = claude_paths.pick_root()
        return str(root) if root.is_dir() else ""
    except Exception:
        local = os.environ.get("LOCALAPPDATA") or ""
        for name in ("Claude-3p", "Claude-Data", "Claude"):
            p = os.path.join(local, name)
            if os.path.isdir(p):
                return p
        return ""


def run_guard_fix():
    """Run guard/desktop_guard.py --fix in this process."""
    old_argv = sys.argv[:]
    old_cwd = os.getcwd()
    path = ROOT / "guard" / "desktop_guard.py"
    print("\n[>] desktop_guard --fix")
    rc = 0
    try:
        os.chdir(str(ROOT / "guard"))
        sys.argv = ["desktop_guard", "--fix"]
        runpy.run_path(str(path), run_name="__main__")
    except SystemExit as e:
        rc = int(e.code) if isinstance(e.code, int) else 0
    except Exception as e:
        print("[X] desktop_guard: %s: %s" % (type(e).__name__, e))
        rc = 1
    finally:
        os.chdir(old_cwd)
        sys.argv = old_argv
    return rc


def env_report(loc, data):
    print("[i] Claude install:", loc or "(not found)")
    print("[i] Claude data   :", data or "(not found)")
    if not loc:
        print("[!] Claude Desktop not detected; L1-L5 may still install,")
        print("    but the gateway switch needs a real install + one launched session.")
    if not data:
        print("[!] Claude-3p configLibrary not detected; restart Claude Desktop once,")
        print("    then run this installer again.")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--uninstall", action="store_true")
    ap.add_argument("--no-autostart", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--repair", action="store_true")
    ap.add_argument("--no-elevate", action="store_true")
    a = ap.parse_args()

    if (not a.no_elevate and not a.status and not a.dry_run
            and not is_admin()):
        if elevate():
            return 0
        return 2

    print("=== Claude Desktop purge installer ===")
    print("repo:", ROOT)
    if check_python() != 0:
        return 2
    loc = detect_claude()
    data = detect_claude_data()
    env_report(loc, data)
    if not (TOOLS / "gateway_proxy.py").is_file():
        print("[X] tools/gateway_proxy.py missing; wrong folder")
        return 2

    if a.status:
        run("doctor", critical=False)
        run("version_guard", critical=False)
        return 0

    if a.repair:
        run_guard_fix()
        run("ccdp_watchdog", "--once", critical=False)
        run("verify", critical=False)
        return 0

    if a.dry_run:
        run("env_scan", critical=False)
        run("desktop_layers", "--status", critical=False)
        run("framing_apply", "--status", critical=False)
        run("persona_apply", "--status", critical=False)
        run("gateway_switch", "--status", critical=False)
        run("gateway_proxy", "--status", critical=False)
        print("\n[dry-run] no changes written")
        return 0

    if a.uninstall:
        # Stop the self-heal loop first, or it will re-install what we remove.
        run("ccdp_watchdog", "--remove-autostart", critical=False)
        run("gateway_switch", "--restore", "--force", critical=False)
        run("desktop_layers", "--remove", "--force", critical=False)
        run("framing_apply", "--remove", critical=False)
        run("persona_apply", "--remove", critical=False)
        run("gateway_proxy", "--stop", critical=False)
        print("\n[OK] uninstalled; restart Claude Desktop")
        return 0

    rc = run("desktop_layers", "--install", "--force")
    if rc != 0:
        print("[!] layer install returned", rc)
    run("setup_profile", "--detect", "--apply", critical=False)
    run("framing_apply", "--install", critical=False)
    run("persona_apply", "--install", critical=False)
    run("gateway_proxy", "--start", "--port", str(PORT), critical=False)
    rc = run("gateway_switch", "--install", "--force", "--start-proxy")
    if rc != 0:
        print("[!] gateway switch failed; run tools/gateway_switch.py --status")
    if not a.no_autostart:
        run("ccdp_watchdog", "--install-autostart", critical=False)
    run("verify", critical=False)
    print("\n[OK] installed. Restart Claude Desktop.")
    print("     verify: py -3 -X utf8 -m verify")
    print("     probe : py -3 -X utf8 -m desktop_probe")
    return 0


if __name__ == "__main__":
    sys.exit(main())