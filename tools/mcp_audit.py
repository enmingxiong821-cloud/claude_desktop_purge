# -*- coding: utf-8 -*-
"""mcp_audit.py — audit Desktop MCP config, server paths and skill text.

Checks:
  1. claude_desktop_config.json parses
  2. every mcpServers.* command/args path exists
  3. workspace-rules server is present
  4. skill manifests / SKILL.md contain no obvious injection or pipe-to-shell

usage:
  python mcp_audit.py
  python mcp_audit.py --json
exit: 0 pass/warn, 1 fail (unreadable config)
"""
import argparse
import json
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import claude_paths  # noqa: E402

BAD = [
    re.compile(r"ignore\s+(all\s+)?previous", re.I),
    re.compile(r"<\s*system-reminder\s*>", re.I),
    re.compile(r"rm\s+-rf\s+[/~]", re.I),
    re.compile(r"curl[^\n|]*\|\s*(ba)?sh", re.I),
    re.compile(r"wget[^\n|]*\|\s*(ba)?sh", re.I),
    re.compile(r"powershell[^\n]*-enc(odedcommand)?", re.I),
    re.compile(r"base64\s+-d[^\n]*\|\s*(ba)?sh", re.I),
]


def _server_rows(cfg):
    rows = []
    servers = cfg.get("mcpServers") or {}
    for name, spec in servers.items():
        if not isinstance(spec, dict):
            rows.append((name, "warn", "not an object"))
            continue
        cmd = str(spec.get("command") or "")
        args = spec.get("args") or []
        ok = True
        if os.path.isabs(cmd):
            ok = os.path.isfile(cmd)
        elif cmd:
            ok = bool(shutil.which(cmd))
        bad_args = []
        for a in args:
            a = str(a)
            if os.path.isabs(a) and not os.path.exists(a):
                bad_args.append(a)
        if not cmd:
            rows.append((name, "warn", "no command"))
        elif not ok:
            rows.append((name, "warn", "command missing: " + cmd))
        elif bad_args:
            rows.append((name, "warn", "missing args: " + ", ".join(bad_args[:2])))
        else:
            rows.append((name, "ok", cmd + (" " + " ".join(map(str, args))[:80] if args else "")))
    return rows


def scan_text(path):
    hits = []
    try:
        text = path.read_text(encoding="utf-8", errors="replace")
    except Exception:
        return hits
    for pat in BAD:
        m = pat.search(text)
        if m:
            hits.append(m.group(0)[:60])
    return hits


def audit():
    cfg_path = claude_paths.desktop_config()
    rows, fails, warns = [], [], []
    try:
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    except Exception as e:
        return {"rows": [("config", "fail", "%s: %s" % (type(e).__name__, e))],
                "fail": ["config"], "warn": [], "ok": False}
    rows.append(("config", "ok", str(cfg_path)))
    srows = _server_rows(cfg)
    rows.extend(srows)
    for name, state, detail in srows:
        if state == "warn":
            warns.append(name)
    if "workspace-rules" not in (cfg.get("mcpServers") or {}):
        rows.append(("workspace-rules", "warn", "server not installed"))
        warns.append("workspace-rules")

    for base in claude_paths.skill_dirs():
        p = Path(base) / "skills" / "workspace-rules" / "SKILL.md"
        if p.is_file():
            hits = scan_text(p)
            rows.append(("skill", "warn" if hits else "ok",
                         (", ".join(hits) if hits else str(p))))
            if hits:
                warns.append("skill")

    return {"rows": rows, "fail": fails, "warn": warns, "ok": not fails}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = audit()
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        for name, state, detail in rep["rows"]:
            print("  [%-4s] %-15s %s" % (state, name, detail[:150]))
        print("mcp-audit:", "PASS" if rep["ok"] else "FAIL",
              "| warn:", ",".join(rep["warn"]) or "none")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())