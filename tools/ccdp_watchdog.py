# -*- coding: utf-8 -*-
"""ccdp_watchdog.py — keep the Desktop purge in place across restarts/updates

Loop (default 300s):
  * relay up?            -> start if down
  * gateway -> 3429?     -> re-point if drift
  * file layers present? -> re-apply (CLAUDE.md / style / MCP / skill)
  * sessions marked?     -> re-apply only when Desktop is closed

usage:
  python ccdp_watchdog.py --once
  python ccdp_watchdog.py --loop
  python ccdp_watchdog.py --install-autostart
  python ccdp_watchdog.py --remove-autostart
"""
import argparse
import os
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "guard"))

import desktop_guard as guard  # noqa: E402
import gateway_proxy as gp  # noqa: E402

LOG = ROOT / "state" / "watchdog.log"
STARTUP = (Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
           / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup")
AUTOSTART = STARTUP / "ccdp-guard.cmd"


def log(msg):
    try:
        LOG.parent.mkdir(parents=True, exist_ok=True)
        with open(LOG, "a", encoding="utf-8") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%dT%H:%M:%S"), msg))
    except Exception:
        pass


def once():
    rows = guard.collect()
    bad = guard.overall(rows)
    if bad:
        acts = guard.fix(rows)
        for k, v in acts:
            log("fix %s %s" % (k, v))
        rows = guard.collect()
        bad = guard.overall(rows)
    log("sweep %s%s" % ("OK" if not bad else "DRIFT " + ",".join(bad),
                        "" if not bad else " (sessions may need Desktop closed)"))
    return 0 if not bad else 1


def loop(interval):
    while True:
        try:
            once()
        except Exception as e:
            log("error %s: %s" % (type(e).__name__, e))
        time.sleep(max(30, int(interval)))


def install_autostart():
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.isfile(pyw):
        exe = pyw
    STARTUP.mkdir(parents=True, exist_ok=True)
    body = (
        "@echo off\r\n"
        "rem ccdp guard: keeps the desktop purge in place\r\n"
        'start "" "%s" "%s" --loop\r\n' % (exe, Path(__file__).resolve())
    )
    AUTOSTART.write_text(body, encoding="utf-8", newline="")
    print("[OK] autostart:", AUTOSTART)
    # start now (detached, no shell)
    os.spawnv(os.P_NOWAIT, exe, [exe, str(Path(__file__).resolve()), "--loop"])
    print("[OK] watchdog started")
    return 0


def remove_autostart():
    try:
        AUTOSTART.unlink()
        print("[OK] removed", AUTOSTART)
    except FileNotFoundError:
        print("[i] not installed")
    except Exception as e:
        print("[X]", e)
        return 1
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=300)
    ap.add_argument("--install-autostart", action="store_true")
    ap.add_argument("--remove-autostart", action="store_true")
    a = ap.parse_args()
    if a.install_autostart:
        return install_autostart()
    if a.remove_autostart:
        return remove_autostart()
    if a.loop:
        loop(a.interval)
        return 0
    return once()


if __name__ == "__main__":
    sys.exit(main())