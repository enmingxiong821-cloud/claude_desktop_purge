# -*- coding: utf-8 -*-
"""setup_profile.py — detect this machine and write a portable profile.

No hard-coded paths. Detects OS, Python, Claude Desktop install, data root,
gateway config, relay ports and upstream model list, then writes
state/profile.json and applies model overrides based on what was found.

usage:
  python setup_profile.py --detect
  python setup_profile.py --detect --apply
  python setup_profile.py --show
  python setup_profile.py --json
"""
import argparse
import http.client
import json
import os
import platform
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
STATE = ROOT / "state"
PROFILE = STATE / "profile.json"

sys.path.insert(0, str(HERE))

import env_scan  # noqa: E402
import claude_paths  # noqa: E402

try:
    import ctypes

    def is_admin():
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
except Exception:
    def is_admin():
        return True


def port_up(host, port, timeout=0.4):
    try:
        import socket
        s = socket.socket()
        s.settimeout(timeout)
        ok = s.connect_ex((host, int(port))) == 0
        s.close()
        return ok
    except Exception:
        return False


def upstream_models(port=3425):
    try:
        c = http.client.HTTPConnection("127.0.0.1", int(port), timeout=4)
        c.request("GET", "/v1/models")
        r = c.getresponse()
        d = json.loads(r.read().decode("utf-8"))
        c.close()
        rows = d.get("data") or d.get("models") or []
        return [str(x.get("id") or x.get("name") or "") for x in rows
                if isinstance(x, (dict, str))]
    except Exception:
        return []


def detect():
    loc = ""
    try:
        import asar_patch
        loc = asar_patch.install_dir() or ""
    except Exception:
        loc = ""

    runtime = str(Path(os.environ.get("LOCALAPPDATA") or "") / "ccdp" /
                  "runtime" / "python" / "python.exe")
    python_exe = runtime if os.path.isfile(runtime) else sys.executable

    cli = []
    try:
        cli = env_scan.cli_bundles()
    except Exception:
        cli = []
    gateway = {}
    try:
        gateway = env_scan.gateway()
    except Exception:
        gateway = {}
    sessions = {}
    try:
        sessions = env_scan.sessions()
    except Exception:
        sessions = {}

    profile = {
        "detected_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "os": {
            "system": platform.system(),
            "release": platform.release(),
            "version": platform.version(),
            "machine": platform.machine(),
            "processor": platform.processor(),
        },
        "python": python_exe,
        "runtime": runtime if os.path.isfile(runtime) else "",
        "admin": is_admin(),
        "claude_install": loc,
        "claude_data": str(claude_paths.pick_root()),
        "config_library": str(claude_paths.config_library()),
        "app_version": env_scan.app_version(),
        "cli": cli,
        "gateway": gateway,
        "sessions": sessions,
        "ports": {
            "3425": port_up("127.0.0.1", 3425),
            "3427": port_up("127.0.0.1", 3427),
            "3429": port_up("127.0.0.1", 3429),
        },
        "upstream_models": upstream_models(3425),
    }
    return profile


def pick_models(ids):
    ids = [x for x in ids if x]
    if not ids:
        return ["deepseek/deepseek-flash",
                "deepseek/deepseek-v4-pro", "auto/deepseek-flash"]
    flash = [x for x in ids if "flash" in x.lower() and ("deepseek" in x.lower() or x.startswith("auto/"))]
    if not flash:
        flash = [x for x in ids if "flash" in x.lower()]
    if not flash:
        flash = [x for x in ids if "deepseek" in x.lower()]
    if not flash:
        flash = [x for x in ids if "claude" in x.lower()]
    if not flash:
        flash = [ids[0]]
    rest = [x for x in ids if x not in flash[:1]]
    fallback = []
    for want in ("v4-pro", "pro"):
        hit = [x for x in rest if want in x.lower()]
        if hit:
            fallback = [hit[0]]
            break
    if not fallback and rest:
        fallback = [rest[0]]
    return flash[0], fallback[0] if fallback else flash[0]


def _writable(p):
    try:
        p.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=str(p), delete=True):
            return True
    except Exception:
        return False


def audit(profile):
    """Detailed pre-armor audit. Returns rows + hard failures + suggested actions."""
    rows = []
    actions = []

    def add(name, state, detail):
        rows.append({"name": name, "state": state, "detail": str(detail)[:200]})

    py = profile.get("python") or sys.executable
    add("python", "ok" if os.path.isfile(py) else "fail", py)
    rt = profile.get("runtime") or ""
    add("runtime", "ok" if rt and os.path.isfile(rt) else "warn",
        rt or "not installed (system Python is fine)")
    add("admin", "ok" if profile.get("admin") else "warn",
        "yes" if profile.get("admin") else "no (entry will UAC)")
    loc = profile.get("claude_install") or ""
    add("claude-install", "ok" if os.path.isdir(loc) else "fail",
        loc or "not found")
    data = profile.get("claude_data") or ""
    add("claude-data", "ok" if os.path.isdir(data) else "fail",
        data or "not found")
    lib = profile.get("config_library") or ""
    add("config-library", "ok" if os.path.isdir(lib) else "warn",
        lib or "not found (launch Claude once)")
    ports = profile.get("ports") or {}
    add("upstream-3425", "ok" if ports.get("3425") else "warn",
        "up"
        if ports.get("3425") else "down (start magpie gateway)")
    add("relay-3429", "ok" if ports.get("3429") else "warn",
        "up" if ports.get("3429") else "down (ccdp will start it)")
    models = profile.get("upstream_models") or []
    add("models", "ok" if models else "warn",
        "%d available" % len(models) if models else "none (check 3425 /v1/models)")
    try:
        free = shutil.disk_usage(str(ROOT)).free // (1024 * 1024)
    except Exception:
        free = 0
    add("disk-free", "ok" if free >= 1024 else "warn", "%d MB" % free)
    add("state-writable", "ok" if _writable(STATE) else "fail", STATE)
    add("repo-writable", "ok" if _writable(ROOT / "payload") else "fail",
        ROOT / "payload")
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                      "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    curl = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                        "System32", "curl.exe")
    add("powershell", "ok" if os.path.isfile(ps) or shutil.which("powershell") else "warn",
        ps if os.path.isfile(ps) else (shutil.which("powershell") or "not found"))
    add("curl", "ok" if os.path.isfile(curl) or shutil.which("curl") else "warn",
        curl if os.path.isfile(curl) else (shutil.which("curl") or "not found"))

    for r in rows:
        if r["state"] == "fail":
            actions.append("fix:" + r["name"])
        elif r["state"] == "warn" and r["name"] in (
                "runtime", "config-library", "upstream-3425", "models"):
            actions.append("check:" + r["name"])
    if not profile.get("admin"):
        actions.append("elevate for install")

    rep = {"profile": profile, "rows": rows, "actions": actions,
           "fail": [r["name"] for r in rows if r["state"] == "fail"],
           "warn": [r["name"] for r in rows if r["state"] == "warn"],
           "ok": not any(r["state"] == "fail" for r in rows)}
    STATE.mkdir(parents=True, exist_ok=True)
    (STATE / "audit.json").write_text(
        json.dumps(rep, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    return rep


def apply(profile):
    STATE.mkdir(parents=True, exist_ok=True)
    PROFILE.write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n",
                       encoding="utf-8", newline="\n")
    primary, fallback = pick_models(profile.get("upstream_models") or [])
    payload = ROOT / "payload"
    try:
        (payload / "model-override.txt").write_text(primary + "\n",
                                                    encoding="utf-8", newline="\n")
        (payload / "ladder-models.txt").write_text(
            "%s\n%s\n" % (fallback, "auto/deepseek-flash"),
            encoding="utf-8", newline="\n")
    except Exception as e:
        print("[!] payload write failed:", e)
    cfg = dict(profile)
    cfg["model_override"] = primary
    cfg["ladder_models"] = [fallback, "auto/deepseek-flash"]
    (STATE / "profile-config.json").write_text(
        json.dumps(cfg, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8", newline="\n")
    print("[OK] profile:", PROFILE)
    print("    model-override :", primary)
    print("    ladder-models  :", fallback, "/ auto/deepseek-flash")
    print("    data-root      :", profile.get("claude_data"))
    print("    mcp-python     :", profile.get("python"))
    return 0


def load():
    try:
        return json.loads(PROFILE.read_text(encoding="utf-8"))
    except Exception:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--detect", action="store_true")
    ap.add_argument("--audit", action="store_true")
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    profile = load()
    if a.detect or not profile:
        profile = detect()
    if a.audit:
        rep = audit(profile)
        if a.json:
            print(json.dumps(rep, ensure_ascii=False, indent=2))
        else:
            print("== 本机体检 ==")
            for r in rep["rows"]:
                print("  [%-4s] %-16s %s"
                      % (r["state"], r["name"], r["detail"]))
            print("audit:", "OK" if rep["ok"] else "FAIL " + ",".join(rep["fail"]),
                  "| warn:", ",".join(rep["warn"]) or "none")
            print("actions:", ", ".join(rep["actions"]) or "none")
        if a.apply:
            apply(profile)
        return 0 if rep["ok"] else 1
    if a.apply or (a.detect and not a.show):
        return apply(profile)
    if a.json:
        print(json.dumps(profile, ensure_ascii=False, indent=2))
    else:
        print("os        :", profile.get("os", {}).get("system"),
              profile.get("os", {}).get("machine"))
        print("python    :", profile.get("python"))
        print("admin     :", profile.get("admin"))
        print("install   :", profile.get("claude_install"))
        print("data-root :", profile.get("claude_data"))
        print("configLib :", profile.get("config_library"))
        print("app       :", profile.get("app_version"))
        print("gateway   :", profile.get("gateway", {}).get("base_url"))
        print("ports     :", profile.get("ports"))
        print("models    :", (profile.get("upstream_models") or [])[:8],
              "(%d total)" % len(profile.get("upstream_models") or []))
    return 0


if __name__ == "__main__":
    sys.exit(main())