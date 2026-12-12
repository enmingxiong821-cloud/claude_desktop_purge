# -*- coding: utf-8 -*-
"""doctor.py — one-shot Claude Desktop purge health check.

Read-only. Exit 0 when there is no hard failure; warnings are allowed.

usage:
  python doctor.py
  python doctor.py --json
  python doctor.py --full       # include manifest hash details
"""
import argparse
import hashlib
import http.client
import json
import os
import socket
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT / "guard"))

import claude_paths  # noqa: E402
import env_scan  # noqa: E402
import gateway_switch as gs  # noqa: E402
import desktop_guard  # noqa: E402
import version_guard  # noqa: E402
import mcp_audit  # noqa: E402
import model_ladder as ml  # noqa: E402
import cve_guard  # noqa: E402
import setup_profile  # noqa: E402

STATE = ROOT / "state"
MANIFEST = ROOT / "MANIFEST.sha256"
BOOT_REPO = Path(os.environ.get("LOCALAPPDATA") or "") / "ccdp" / "repo"
BOOT_PY = Path(os.environ.get("LOCALAPPDATA") or "") / "ccdp" / "runtime" / "python" / "python.exe"
SCHTASKS = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                        "System32", "schtasks.exe")
TEXT_SUFFIX = (".py", ".md", ".txt", ".json", ".cmd", ".ps1", ".bat",
               ".vbs", ".toml", ".sh", ".html", ".css", ".js", ".yml",
               ".yaml", ".xml", ".svg")


def _digest(p):
    data = p.read_bytes()
    if p.suffix.lower() in TEXT_SUFFIX or p.name in ("LICENSE", ".gitignore", ".gitattributes"):
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def _port(port):
    s = socket.socket()
    s.settimeout(0.4)
    try:
        return s.connect_ex(("127.0.0.1", int(port))) == 0
    except Exception:
        return False
    finally:
        s.close()


def _task_ready():
    try:
        r = subprocess.run([SCHTASKS, "/Query", "/TN", "ccdp-guard"],
                           capture_output=True, timeout=20)
        return r.returncode == 0
    except Exception:
        return False


def _policy_state():
    """Newer Desktop honors HKCU\\SOFTWARE\\Policies\\Claude over configLibrary."""
    ps = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                      "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.isfile(ps):
        return "warn", "powershell missing"
    cmd = ("if (Test-Path 'HKCU:\\SOFTWARE\\Policies\\Claude') { "
           "(Get-ItemProperty 'HKCU:\\SOFTWARE\\Policies\\Claude').PSObject."
           "Properties.Name -join ',' }")
    try:
        r = subprocess.run([ps, "-NoProfile", "-Command", cmd],
                           capture_output=True, text=True, timeout=20)
        vals = (r.stdout or "").strip()
        if vals:
            return "warn", "managed policy present: " + vals[:120]
        return "ok", "no managed policy"
    except Exception as e:
        return "warn", "%s: %s" % (type(e).__name__, e)


def _models_api():
    try:
        c = http.client.HTTPConnection("127.0.0.1", gs.PROXY_PORT, timeout=5)
        c.request("GET", "/v1/models")
        r = c.getresponse()
        d = json.loads(r.read().decode("utf-8"))
        c.close()
        ids = [str(x.get("id") or "") for x in (d.get("data") or [])
               if isinstance(x, dict)]
        claude = [x for x in ids if "claude" in x.lower() or
                  x.split("-")[0] in ("sonnet", "opus", "haiku")]
        return ("ok" if r.status == 200 and claude else "warn",
                "status=%s ids=%s" % (r.status, ",".join(ids[:4]) or "none"))
    except Exception as e:
        return "warn", "%s: %s" % (type(e).__name__, e)


def _writable(p):
    try:
        p.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=str(p), delete=True):
            return True
    except Exception:
        return False


def manifest_state(full=False):
    if not MANIFEST.is_file():
        return "fail", "MANIFEST.sha256 missing"
    bad = []
    total = 0
    for line in MANIFEST.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = line.split("  ", 1)
        if len(parts) != 2:
            bad.append("bad-line")
            continue
        want, rel = parts
        p = ROOT / rel
        if not p.is_file():
            bad.append(rel + " (missing)")
            continue
        h = _digest(p)
        total += 1
        if h != want:
            bad.append(rel)
    if bad:
        head = ", ".join(bad[:3])
        return "warn", "changed=%d/%d %s" % (len(bad), total, head)
    return "ok", "files=%d" % total


def check():
    rows = []

    def add(name, state, detail=""):
        rows.append({"name": name, "state": state, "detail": str(detail)[:220]})

    v = sys.version_info
    add("python", "ok" if (v.major, v.minor) >= (3, 9) else "fail",
        "%d.%d.%d %s" % (v.major, v.minor, v.micro, sys.executable))

    loc = ""
    try:
        import asar_patch
        loc = asar_patch.install_dir() or ""
    except Exception:
        pass
    add("claude-install", "ok" if loc else "warn", loc or "not found (MSIX not installed?)")

    data = claude_paths.pick_root()
    add("claude-data", "ok" if data.is_dir() else "warn", data)

    ps, pd = _policy_state()
    add("managed-policy", ps, pd)

    g = env_scan.gateway()
    add("gateway", "ok" if gs.is_proxy(g.get("base_url", "")) else "fail",
        g.get("base_url") or "(missing)")

    add("relay", "ok" if _port(gs.PROXY_PORT) else "fail",
        "127.0.0.1:%d" % gs.PROXY_PORT)
    try:
        ap = desktop_guard.armor_probe()
        add("armor-probe", ap.get("state", "warn"),
            json.dumps(ap, ensure_ascii=False)[:180])
    except Exception as e:
        add("armor-probe", "warn", "%s: %s" % (type(e).__name__, e))
    ms, md = _models_api()
    add("models-api", ms, md)
    add("watchdog-lock", "ok" if _port(3431) else "warn",
        "127.0.0.1:3431 %s" % ("in use (loop running)" if _port(3431) else "free"))

    add("startup", "ok" if os.path.isfile(desktop_guard.STARTUP) else "warn",
        desktop_guard.STARTUP)
    add("scheduled-task", "ok" if _task_ready() else "warn",
        "ccdp-guard")

    add("state-writable", "ok" if _writable(STATE) else "fail", STATE)

    boot = "repo=%s runtime=%s" % (BOOT_REPO.is_dir(), BOOT_PY.is_file())
    add("bootstrap", "ok" if BOOT_REPO.is_dir() else "warn", boot)

    try:
        pf = json.loads((STATE / "profile.json").read_text(encoding="utf-8"))
        models = pf.get("upstream_models") or []
        add("profile", "ok" if pf else "warn",
            "data=%s models=%d" % (pf.get("claude_data", "?"), len(models)))
    except Exception as e:
        add("profile", "warn", "%s: %s" % (type(e).__name__, e))

    try:
        vg = version_guard.check()
        add("versions", "ok" if vg["ok"] else "fail",
            "warn=%s" % (",".join(vg["warn"]) or "none"))
    except Exception as e:
        add("versions", "warn", "%s: %s" % (type(e).__name__, e))

    try:
        raw = ml.override_model()
        resolved = ml.resolve_model(raw)
        add("model-route", "ok" if "deepseek" in resolved.lower() else "warn",
            "%s -> %s" % (raw or "(unset)", resolved or "(unset)"))
    except Exception as e:
        add("model-route", "warn", "%s: %s" % (type(e).__name__, e))

    try:
        cg = cve_guard.check()
        add("cve", "ok" if cg["ok"] else "fail",
            "affected=%s" % (",".join(cg["fail"]) or "none"))
    except Exception as e:
        add("cve", "warn", "%s: %s" % (type(e).__name__, e))

    try:
        ma = mcp_audit.audit()
        add("mcp-audit", "ok" if ma["ok"] else "fail",
            "warn=%s" % (",".join(ma["warn"]) or "none"))
    except Exception as e:
        add("mcp-audit", "warn", "%s: %s" % (type(e).__name__, e))

    try:
        guard = desktop_guard.collect()
        bad = desktop_guard.overall(guard)
        add("guard", "ok" if not bad else "fail",
            "11 layers; bad=%s" % (",".join(bad) or "none"))
        for key in ("armor", "framing", "persona", "watchdog", "claude_md",
                    "style", "mcp", "skill", "sessions", "gateway", "relay"):
            add("layer:" + key, guard.get(key, {}).get("state", "?"),
                json.dumps({k: v for k, v in guard.get(key, {}).items()
                            if k not in ("state", "layer")}, ensure_ascii=False)[:160])
    except Exception as e:
        add("guard", "fail", "%s: %s" % (type(e).__name__, e))

    ms, md = manifest_state()
    add("manifest", ms, md)

    fail = [r for r in rows if r["state"] == "fail"]
    warn = [r for r in rows if r["state"] == "warn"]
    return {"rows": rows, "fail": [r["name"] for r in fail],
            "warn": [r["name"] for r in warn], "ok": not fail}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    rep = check()
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        for r in rep["rows"]:
            print("  [%-4s] %-18s %s" % (r["state"], r["name"], r["detail"]))
        print("doctor:", "PASS" if rep["ok"] else "FAIL " + ",".join(rep["fail"]),
              "| warn:", ",".join(rep["warn"]) or "none")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())