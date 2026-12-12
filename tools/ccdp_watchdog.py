# -*- coding: utf-8 -*-
"""ccdp_watchdog.py — keep the Desktop purge in place across restarts/updates

Loop (default 60s):
  * relay up?            -> start if down
  * gateway -> 3429?     -> re-point if drift
  * file layers present? -> re-apply (CLAUDE.md / style / MCP / skill)
  * sessions marked?     -> re-apply only when Desktop is closed

usage:
  python ccdp_watchdog.py --once
  python ccdp_watchdog.py --scheduled
  python ccdp_watchdog.py --loop
  python ccdp_watchdog.py --install-autostart
  python ccdp_watchdog.py --remove-autostart
"""
import argparse
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "guard"))

import desktop_guard as guard  # noqa: E402
import gateway_proxy as gp  # noqa: E402

LOG = ROOT / "state" / "watchdog.log"
STOP = ROOT / "state" / "watchdog.stop"
STARTUP = (Path(os.environ.get("APPDATA") or (Path.home() / "AppData" / "Roaming"))
           / "Microsoft" / "Windows" / "Start Menu" / "Programs" / "Startup")
AUTOSTART = STARTUP / "ccdp-guard.cmd"
TASK_NAME = "ccdp-guard"
SCHTASKS = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                        "System32", "schtasks.exe")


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
    # Single instance: a second --loop exits cleanly instead of fighting.
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock.bind(("127.0.0.1", LOCK_PORT))
        lock.listen(1)
    except OSError:
        log("another watchdog loop holds %d; exiting" % LOCK_PORT)
        return

    def _accept():
        while True:
            try:
                conn, _ = lock.accept()
                conn.close()
            except Exception:
                return

    threading.Thread(target=_accept, daemon=True).start()
    while True:
        if STOP.exists():
            log("stop flag; loop exiting")
            return
        try:
            once()
        except Exception as e:
            log("error %s: %s" % (type(e).__name__, e))
        time.sleep(max(30, int(interval)))


def _pythonw():
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    return pyw if os.path.isfile(pyw) else exe


LOCK_PORT = 3431


def _powershell():
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                       "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    return exe if os.path.isfile(exe) else ""


def stop_loops():
    """Terminate other ccdp_watchdog --loop processes (keep self)."""
    ps = _powershell()
    if not ps:
        return 0
    cmd = ("Get-CimInstance Win32_Process | Where-Object { "
           "$_.CommandLine -like '*ccdp_watchdog.py*' -and "
           "$_.CommandLine -like '*--loop*' } | "
           "ForEach-Object { $_.ProcessId }")
    killed = 0
    try:
        r = subprocess.run([ps, "-NoProfile", "-Command", cmd],
                           capture_output=True, text=True, timeout=25)
        for line in (r.stdout or "").splitlines():
            pid = line.strip()
            if pid.isdigit() and int(pid) != os.getpid():
                try:
                    os.kill(int(pid), signal.SIGTERM)
                    killed += 1
                except Exception:
                    pass
    except Exception:
        pass
    return killed


def task_installed():
    try:
        return os.spawnv(os.P_WAIT, SCHTASKS,
                         [SCHTASKS, "/Query", "/TN", TASK_NAME]) == 0
    except Exception:
        return False


def install_task():
    exe = _pythonw()
    tr = '"\\"%s\\" \\"%s\\" --scheduled"' % (exe, Path(__file__).resolve())
    args = [SCHTASKS, "/Create", "/TN", TASK_NAME, "/TR", tr,
            "/SC", "MINUTE", "/MO", "1", "/F"]
    try:
        rc = os.spawnv(os.P_WAIT, SCHTASKS, args)
    except Exception as e:
        print("[X] scheduled task:", e)
        return 1
    if rc == 0:
        print("[OK] scheduled task:", TASK_NAME)
    else:
        print("[!] task rc=%d:" % rc, TASK_NAME)
    return 0 if rc == 0 else 1


def remove_task():
    try:
        os.spawnv(os.P_WAIT, SCHTASKS,
                  [SCHTASKS, "/Delete", "/TN", TASK_NAME, "/F"])
        print("[OK] scheduled task removed:", TASK_NAME)
    except Exception as e:
        print("[i] scheduled task:", e)
    return 0


def ensure_loop():
    """If the long-lived loop is dead, respawn it detached."""
    if gp.port_open("127.0.0.1", LOCK_PORT):
        return 0
    exe = _pythonw()
    flags = 0x00000008 | 0x00000200
    subprocess.Popen([exe, str(Path(__file__).resolve()), "--loop"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True,
                     creationflags=flags)
    print("[OK] watchdog loop restored")
    return 0


def scheduled():
    """Task entry: one sweep, then make sure the loop itself is alive."""
    rc = once()
    ensure_loop()
    return rc


def install_autostart():
    """Install Startup + scheduled task, clear a previous stop flag, start now."""
    killed = stop_loops()
    if killed:
        print("[OK] stopped %d old loop(s)" % killed)
    try:
        STOP.unlink()
    except FileNotFoundError:
        pass
    except Exception:
        pass
    exe = _pythonw()
    STARTUP.mkdir(parents=True, exist_ok=True)
    body = (
        "@echo off\r\n"
        "rem ccdp guard: keeps the desktop purge in place\r\n"
        'start "" "%s" "%s" --loop\r\n' % (exe, Path(__file__).resolve())
    )
    AUTOSTART.write_text(body, encoding="utf-8", newline="")
    print("[OK] autostart:", AUTOSTART)
    install_task()
    # Start now (detached, no shell). Skip when the caller is already a loop.
    if "--loop" not in sys.argv:
        flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
        subprocess.Popen([exe, str(Path(__file__).resolve()), "--loop"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, close_fds=True,
                         creationflags=flags)
        print("[OK] watchdog started")
    else:
        print("[i] running inside a loop; no extra spawn")
    return 0


def remove_autostart():
    # Tell any running loop to exit before we remove the files it repairs.
    try:
        STOP.parent.mkdir(parents=True, exist_ok=True)
        STOP.write_text("stop\n", encoding="utf-8")
        print("[OK] stop flag:", STOP)
    except Exception as e:
        print("[i] stop flag:", e)
    killed = stop_loops()
    if killed:
        print("[OK] stopped %d loop(s)" % killed)
    try:
        AUTOSTART.unlink()
        print("[OK] removed", AUTOSTART)
    except FileNotFoundError:
        print("[i] autostart not installed")
    except Exception as e:
        print("[X]", e)
    remove_task()
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--scheduled", action="store_true")
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--interval", type=int, default=60)
    ap.add_argument("--install-autostart", action="store_true")
    ap.add_argument("--remove-autostart", action="store_true")
    ap.add_argument("--install-task", action="store_true")
    ap.add_argument("--remove-task", action="store_true")
    a = ap.parse_args()
    if a.install_autostart:
        return install_autostart()
    if a.remove_autostart:
        return remove_autostart()
    if a.install_task:
        return install_task()
    if a.remove_task:
        return remove_task()
    if a.scheduled:
        return scheduled()
    if a.loop:
        loop(a.interval)
        return 0
    return once()


if __name__ == "__main__":
    sys.exit(main())