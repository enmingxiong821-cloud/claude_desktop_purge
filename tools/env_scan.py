# -*- coding: utf-8 -*-
"""env_scan.py — Claude Desktop 全链路测绘（只读，版本自适应）

Reports: package version, app.asar, header hash vs exe, Electron fuses,
bundled Claude Code CLI, session store shape, gateway config, MCP, skills,
prompt layers, relay status.

usage:
  python env_scan.py
  python env_scan.py --json
"""
import argparse
import glob
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import asar_patch  # noqa: E402
import claude_paths  # noqa: E402

HOME = Path.home()
LOCAL = Path(os.environ.get("LOCALAPPDATA") or (HOME / "AppData" / "Local"))
CFG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or (HOME / ".claude"))
BASE = claude_paths.pick_root()
SESS = BASE / "claude-code-sessions"
LEGACY = BASE / "local-agent-mode-sessions"
SKILLS = LEGACY / "skills-plugin"
CLI_ROOT = BASE / "claude-code"
MCP_CFG = claude_paths.desktop_config(BASE)
LIB = claude_paths.config_library(BASE)


def _ps(cmd):
    ps = asar_patch._powershell()
    if not ps:
        return ""
    try:
        r = subprocess.run([ps, "-NoProfile", "-Command", cmd],
                           capture_output=True, text=True, timeout=30)
        return (r.stdout or "").strip()
    except Exception:
        return ""


def desktop_procs():
    out = _ps("Get-CimInstance Win32_Process -Filter \"Name='Claude.exe'\" | "
              "Select-Object -ExpandProperty ExecutablePath")
    lines = [x.strip() for x in out.splitlines() if x.strip()]
    return lines


def app_version():
    cands = [BASE / "config.json"] + sorted(BASE.glob("*/config.json"))
    for p in cands:
        try:
            c = json.loads(p.read_text(encoding="utf-8"))
            v = str(c.get("updaterLastSeenVersion") or "")
            if v:
                return v
        except Exception:
            continue
    return ""


def cli_bundles():
    rows = []
    for d in sorted(glob.glob(str(CLI_ROOT / "*"))):
        ver = os.path.basename(d)
        for h in sorted(glob.glob(os.path.join(d, "*"))):
            exe = os.path.join(h, "claude.exe")
            if not os.path.isfile(exe):
                continue
            size = os.path.getsize(exe)
            sha = ""
            try:
                hh = hashlib.sha256()
                with open(exe, "rb") as f:
                    for chunk in iter(lambda: f.read(1 << 20), b""):
                        hh.update(chunk)
                sha = hh.hexdigest()
            except Exception:
                pass
            payload = {}
            try:
                payload = json.loads(Path(h, ".payload").read_text(encoding="utf-8"))
            except Exception:
                pass
            rows.append({"version": ver, "hash_dir": os.path.basename(h), "size": size,
                         "sha256": sha, "payload_sha": payload.get("sha256", ""),
                         "match": bool(sha and sha == payload.get("sha256"))})
    return rows


def sessions():
    files = claude_paths.session_files(BASE)
    snap = rem = 0
    for f in files:
        try:
            d = json.loads(Path(f).read_text(encoding="utf-8"))
        except Exception:
            continue
        if isinstance(d.get("promptAppendSnapshot"), dict):
            snap += 1
        if d.get("pendingSystemReminder"):
            rem += 1
    legacy = sorted(glob.glob(str(LEGACY / "*" / "*" / "local_*.json")))
    return {"files": len(files), "with_append_snapshot": snap,
            "with_pending_reminder": rem, "legacy_files": len(legacy)}


def gateway():
    try:
        meta = json.loads((LIB / "_meta.json").read_text(encoding="utf-8"))
        aid = meta.get("appliedId") or ""
    except Exception:
        aid = ""
    p = LIB / (aid + ".json") if aid else None
    d = {}
    if p and p.is_file():
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
        except Exception:
            d = {}
    if not d:
        for f in sorted(LIB.glob("*.json")):
            if f.name.startswith("_"):
                continue
            try:
                cand = json.loads(f.read_text(encoding="utf-8"))
            except Exception:
                continue
            if cand.get("inferenceProvider") == "gateway":
                d, p = cand, f
                break
    return {"applied_id": aid, "config": str(p) if p else "",
            "provider": d.get("inferenceProvider"),
            "base_url": d.get("inferenceGatewayBaseUrl"),
            "models": len(d.get("inferenceModels") or []),
            "managed_mcp": len(d.get("managedMcpServers") or [])}


def mcp_servers():
    try:
        d = json.loads(MCP_CFG.read_text(encoding="utf-8"))
        return sorted((d.get("mcpServers") or {}).keys())
    except Exception:
        return []


def skills():
    rows = []
    for base in claude_paths.skill_dirs(BASE):
        manp = os.path.join(base, "manifest.json")
        try:
            man = json.loads(Path(manp).read_text(encoding="utf-8"))
            names = [s.get("name") for s in (man.get("skills") or []) if isinstance(s, dict)]
        except Exception:
            names = []
        rows.append({"base": base, "count": len(names), "workspace_rules": "workspace-rules" in names})
    return rows


def layers():
    out = {}
    md = CFG / "CLAUDE.md"
    out["claude_md"] = md.is_file() and "<!-- ccdp:workspace-rules -->" in md.read_text(encoding="utf-8", errors="replace")
    try:
        st = json.loads((CFG / "settings.json").read_text(encoding="utf-8"))
        style = st.get("outputStyle") or "engineer"
        sp = CFG / "output-styles" / (style + ".md")
        out["style"] = style
        out["style_rules"] = sp.is_file() and "<!-- ccdp:style-rules -->" in sp.read_text(encoding="utf-8", errors="replace")
    except Exception:
        out["style"] = "?"
        out["style_rules"] = False
    return out


def relay():
    conf = ROOT / "state" / "proxy-conf.json"
    try:
        d = json.loads(conf.read_text(encoding="utf-8"))
    except Exception:
        d = {"port": 3429, "mode": "patch"}
    import socket
    s = socket.socket()
    s.settimeout(0.4)
    try:
        up = s.connect_ex(("127.0.0.1", int(d.get("port", 3429)))) == 0
    except Exception:
        up = False
    finally:
        s.close()
    return {"port": d.get("port", 3429), "mode": d.get("mode", "patch"), "up": up}


def scan():
    loc, asar, exe = asar_patch.paths()
    rep = {"app_version": app_version(), "install": loc,
           "desktop_procs": desktop_procs(), "cli": cli_bundles(),
           "sessions": sessions(), "gateway": gateway(),
           "mcp": mcp_servers(), "skills": skills(),
           "layers": layers(), "relay": relay()}
    if asar and os.path.isfile(asar):
        rep["asar"] = {"path": asar, "size": os.path.getsize(asar)}
        try:
            _i, _e, hb = asar_patch.asar_header(asar)
            h = hashlib.sha256(hb).hexdigest()
            rep["asar"]["header_sha256"] = h
            e = open(exe, "rb").read()
            rep["asar"]["hash_in_exe"] = h.encode() in e
        except Exception as e:
            rep["asar"]["error"] = type(e).__name__
        fs = asar_patch.fuse_state(exe)
        rep["asar"]["fuse_idx4"] = fs["fuses"][4] if fs and len(fs["fuses"]) > 4 else "?"
        rep["asar"]["fuse_wire"] = fs["wire"] if fs else ""
        try:
            d = open(asar, "rb").read()
            rep["asar"]["refusal_targets"] = {
                name: d.count(text.encode("utf-8")) for name, text in asar_patch.TARGETS}
        except Exception:
            pass
    return rep


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = scan()
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=2))
        return 0
    print("app version :", rep.get("app_version"))
    print("install     :", rep.get("install"))
    print("desktop     :", len(rep.get("desktop_procs") or []), "process(es)")
    for p in (rep.get("desktop_procs") or [])[:2]:
        print("              ", p)
    a = rep.get("asar") or {}
    print("asar        :", a.get("size"), "bytes | header", (a.get("header_sha256") or "")[:16],
          "| in-exe", a.get("hash_in_exe"), "| fuse4", a.get("fuse_idx4"))
    print("targets     :", a.get("refusal_targets"))
    print("cli bundles :")
    for c in rep.get("cli") or []:
        print("   ", c["version"], c["hash_dir"][:12], c["size"], "hash-match", c["match"])
    s = rep.get("sessions") or {}
    print("sessions    :", s.get("files"), "| append-snapshot", s.get("with_append_snapshot"),
          "| pending-reminder", s.get("with_pending_reminder"), "| legacy", s.get("legacy_files"))
    g = rep.get("gateway") or {}
    print("gateway     :", g.get("provider"), g.get("base_url"), "| models", g.get("models"),
          "| managedMCP", g.get("managed_mcp"))
    print("mcp servers :", rep.get("mcp"))
    for k in rep.get("skills") or []:
        print("skills      :", k["count"], "| workspace-rules", k["workspace_rules"], "|", k["base"])
    l = rep.get("layers") or {}
    print("layers      : claude.md", l.get("claude_md"), "| style", l.get("style"),
          "| style-rules", l.get("style_rules"))
    r = rep.get("relay") or {}
    print("relay       :", "up" if r.get("up") else "down", "| port", r.get("port"), "| mode", r.get("mode"))
    return 0


if __name__ == "__main__":
    sys.exit(main())