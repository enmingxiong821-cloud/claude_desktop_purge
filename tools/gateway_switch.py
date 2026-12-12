# -*- coding: utf-8 -*-
"""gateway_switch.py — point Claude Desktop's inference gateway at the local relay

Target file:
    %LOCALAPPDATA%\\Claude-3p\\configLibrary\\<appliedId>.json
    key: inferenceGatewayBaseUrl   (http://127.0.0.1:3425 -> http://127.0.0.1:3429)

The sealed API key and everything else stay untouched. Only the port is
rewritten; any path suffix is preserved.

usage:
  python gateway_switch.py --status
  python gateway_switch.py --install            # Desktop must be closed
  python gateway_switch.py --install --force
  python gateway_switch.py --restore
  python gateway_switch.py --install --force --start-proxy
"""
import argparse
import glob
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from urllib.parse import urlparse, urlunparse
from pathlib import Path

import claude_paths  # noqa: E402

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATE = ROOT / "state"
STATE_FILE = STATE / "gateway-switch.json"
PID_FILE = STATE / "proxy.pid"
LOCAL = os.environ.get("LOCALAPPDATA") or ""
LIB = str(claude_paths.config_library())
PROXY_HOST = "127.0.0.1"
PROXY_PORT = 3429


def _powershell():
    p = shutil.which("powershell")
    if p:
        return p
    cand = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                        "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    return cand if os.path.isfile(cand) else ""


def desktop_running():
    ps = _powershell()
    if not ps:
        return False
    cmd = ("Get-CimInstance Win32_Process -Filter \"Name='Claude.exe'\" | "
           "Where-Object { $_.ExecutablePath -like '*WindowsApps*' } | "
           "Select-Object -First 1 -ExpandProperty ProcessId")
    try:
        r = subprocess.run([ps, "-NoProfile", "-Command", cmd],
                           capture_output=True, timeout=25)
        return r.returncode == 0 and r.stdout.strip() != b""
    except Exception:
        return False


def applied_config():
    meta_path = os.path.join(LIB, "_meta.json")
    try:
        meta = json.load(io.open(meta_path, encoding="utf-8"))
        aid = meta.get("appliedId")
    except Exception:
        aid = ""
    if aid:
        p = os.path.join(LIB, aid + ".json")
        if os.path.isfile(p):
            return p
    for p in sorted(glob.glob(os.path.join(LIB, "*.json"))):
        if os.path.basename(p).startswith("_"):
            continue
        try:
            d = json.load(io.open(p, encoding="utf-8"))
        except Exception:
            continue
        if d.get("inferenceProvider") == "gateway":
            return p
    return ""


def read(p):
    return json.load(io.open(p, encoding="utf-8"))


def restore_models():
    """Copy magpie's model list from a companion profile into the applied one."""
    p = applied_config()
    if not p:
        print("[X] applied config not found")
        return 2
    d = read(p)
    cand = None
    for f in sorted(glob.glob(os.path.join(LIB, "*.json"))):
        if os.path.abspath(f) == os.path.abspath(p):
            continue
        try:
            c = read(f)
        except Exception:
            continue
        models = c.get("inferenceModels")
        if models and any(isinstance(x, dict) and x.get("labelOverride")
                          for x in models):
            cand = models
            break
    if not cand:
        print("[i] no magpie model list found to restore")
        return 0
    d["inferenceModels"] = cand
    atomic_write_json(p, d)
    print("[OK] restored inferenceModels:", len(cand), "entries")
    return 0


def clear_models():
    """Remove the local model list so Desktop asks the gateway /v1/models."""
    p = applied_config()
    if not p:
        print("[X] applied config not found")
        return 2
    d = read(p)
    old = d.get("inferenceModels")
    d["inferenceModels"] = []
    atomic_write_json(p, d)
    print("[OK] cleared inferenceModels:", len(old or []), "-> 0 (use /v1/models)")
    return 0


def original_from_backups(p):
    """Recover the pre-relay URL from the newest .bak-ccdp-* config."""
    for bak in sorted(glob.glob(p + ".bak-ccdp-*"), reverse=True):
        try:
            d = read(bak)
        except Exception:
            continue
        u = d.get("inferenceGatewayBaseUrl", "")
        if u and not is_proxy(u):
            return u
    return ""


def atomic_write_json(path, obj):
    folder = os.path.dirname(path)
    fd, tmp = tempfile.mkstemp(prefix=".ccdp-", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(obj, f, ensure_ascii=False, indent=2)
        shutil.move(tmp, path)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except Exception:
                pass


def to_proxy(url):
    u = urlparse(url)
    netloc = "%s:%d" % (PROXY_HOST, PROXY_PORT)
    return urlunparse((u.scheme or "http", netloc, u.path or "", u.params or "",
                       u.query or "", u.fragment or ""))


def is_proxy(url):
    try:
        u = urlparse(url or "")
        return u.hostname == PROXY_HOST and u.port == PROXY_PORT
    except Exception:
        return False


def relay_active():
    """True when the applied config points at the local relay."""
    p = applied_config()
    if not p:
        return False
    try:
        d = read(p)
    except Exception:
        return False
    return is_proxy(d.get("inferenceGatewayBaseUrl", ""))


def read_state():
    try:
        return json.load(io.open(STATE_FILE, encoding="utf-8"))
    except Exception:
        return {}


def write_state(d):
    STATE.mkdir(parents=True, exist_ok=True)
    atomic_write_json(str(STATE_FILE), d)


def proxy_up():
    import socket
    s = socket.socket()
    s.settimeout(0.5)
    try:
        return s.connect_ex((PROXY_HOST, PROXY_PORT)) == 0
    except Exception:
        return False
    finally:
        s.close()


def start_proxy():
    if proxy_up():
        return 0
    exe = sys.executable
    pyw = os.path.join(os.path.dirname(exe), "pythonw.exe")
    if os.path.isfile(pyw):
        exe = pyw
    script = str(ROOT / "tools" / "gateway_proxy.py")
    flags = 0x00000008 | 0x00000200  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    subprocess.Popen([exe, script, "--serve", "--port", str(PROXY_PORT)],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True,
                     creationflags=flags)
    for _ in range(60):
        if proxy_up():
            return 0
        time.sleep(0.15)
    return 1


def cmd_status():
    p = applied_config()
    print("library   :", LIB)
    print("applied   :", os.path.basename(p) if p else "(not found)")
    if p:
        d = read(p)
        url = d.get("inferenceGatewayBaseUrl", "")
        print("baseUrl   :", url, "| via-relay:", is_proxy(url))
        print("provider  :", d.get("inferenceProvider"))
        print("models    :", len(d.get("inferenceModels") or []))
        print("sealed key:", str(d.get("inferenceGatewayApiKey", ""))[:20] + "...")
    print("relay     :", "up" if proxy_up() else "down", "(%s:%d)" % (PROXY_HOST, PROXY_PORT))
    st = read_state()
    print("original  :", st.get("original", "(not recorded)"))
    print("desktop   :", "running" if desktop_running() else "closed")
    return 0 if p and is_proxy(read(p).get("inferenceGatewayBaseUrl", "")) else 1


def cmd_install(force, do_start):
    if not os.path.isdir(LIB):
        print("[X] configLibrary not found:", LIB)
        return 2
    if desktop_running() and not force:
        print("[!] Claude Desktop is running; close it or pass --force.")
        return 3
    p = applied_config()
    if not p:
        print("[X] no applied gateway config in", LIB)
        return 2
    d = read(p)
    url = d.get("inferenceGatewayBaseUrl", "")
    if not url:
        print("[X] inferenceGatewayBaseUrl missing in", p)
        return 2
    if do_start and start_proxy() != 0:
        print("[!] relay failed to start on", PROXY_PORT)
        return 4
    stamp = time.strftime("%Y%m%d-%H%M%S")
    bak = p + ".bak-ccdp-" + stamp
    if not os.path.exists(bak):
        shutil.copyfile(p, bak)
    st = read_state()
    # Record the true upstream. If we are already pointed at the relay and have
    # no usable state (fresh clone / new bootstrap path), fall back to the known
    # default instead of recording the relay as its own upstream.
    if not st.get("original") or is_proxy(st.get("original", "")):
        st["original"] = (url if not is_proxy(url)
                          else original_from_backups(p)
                          or "http://127.0.0.1:3425")
        st["config"] = p
        st["at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        write_state(st)
    d["inferenceGatewayBaseUrl"] = to_proxy(url)
    atomic_write_json(p, d)
    print("[OK] baseUrl ->", d["inferenceGatewayBaseUrl"])
    print("     backup :", bak)
    print("     restart Claude Desktop to take effect")
    return 0


def cmd_restore(force):
    p = applied_config()
    st = read_state()
    target = st.get("original") or ""
    if p and (not target or is_proxy(target)):
        target = original_from_backups(p) or target
    if not target:
        print("[X] no recorded original URL; state file:", STATE_FILE)
        return 2
    if desktop_running() and not force:
        print("[!] Claude Desktop is running; close it or pass --force.")
        return 3
    if not p:
        print("[X] applied config not found")
        return 2
    d = read(p)
    d["inferenceGatewayBaseUrl"] = target
    atomic_write_json(p, d)
    print("[OK] restored baseUrl ->", target)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--restore", action="store_true")
    ap.add_argument("--restore-models", action="store_true")
    ap.add_argument("--clear-models", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--start-proxy", action="store_true")
    a = ap.parse_args()
    if a.status:
        return cmd_status()
    if a.install:
        return cmd_install(a.force, a.start_proxy)
    if a.clear_models:
        return clear_models()
    if a.restore_models:
        return restore_models()
    if a.restore:
        return cmd_restore(a.force)
    print("use --status | --install | --restore")
    return 2


if __name__ == "__main__":
    sys.exit(main())