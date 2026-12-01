# -*- coding: utf-8 -*-
"""mcp_rules.py — install the workspace-rules MCP server into Claude Desktop config

The server carries the rules in its tool description, so they survive even when
the app rewrites session systemPrompt.

usage:
  python mcp_rules.py --emit             # print the mcpServers fragment
  python mcp_rules.py --status           # installed?
  python mcp_rules.py --install          # merge into config (Desktop must be closed)
  python mcp_rules.py --install --force  # write while running
  python mcp_rules.py --remove
"""
import argparse
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
SERVER = os.path.join(ROOT, "payload", "mcp-rules", "server.py")

LOCAL = os.environ.get("LOCALAPPDATA") or ""
CONFIG_CANDIDATES = [
    os.path.join(LOCAL, "Packages", "Claude_pzs8sxrjxfjjc", "LocalCache", "Local",
                 "Claude-3p", "claude_desktop_config.json"),
    os.path.join(LOCAL, "Packages", "Claude_pzs8sxrjxfjjc", "LocalCache", "Local",
                 "Claude", "claude_desktop_config.json"),
]
NAME = "workspace-rules"


def _powershell():
    p = shutil.which("powershell")
    if p:
        return p
    cand = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"),
                        "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    return cand if os.path.isfile(cand) else ""


def desktop_running():
    ps_bin = _powershell()
    if not ps_bin:
        return False
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='Claude.exe'\" | "
          "Where-Object { $_.ExecutablePath -like '*WindowsApps*' } | "
          "Select-Object -First 1 -ExpandProperty ProcessId")
    try:
        r = subprocess.run([ps_bin, "-NoProfile", "-Command", ps],
                           capture_output=True, timeout=25)
        return r.returncode == 0 and r.stdout.strip() != b""
    except Exception:
        return False


def entry():
    return {"command": sys.executable, "args": [SERVER]}


def fragment():
    return {"mcpServers": {NAME: entry()}}


def pick_config(explicit=""):
    if explicit:
        return os.path.realpath(explicit)
    for c in CONFIG_CANDIDATES:
        if os.path.isfile(c):
            return c
    return CONFIG_CANDIDATES[0]


def safe_config(path):
    """Config must live under the Claude package cache."""
    base = os.path.realpath(os.path.join(LOCAL, "Packages", "Claude_pzs8sxrjxfjjc"))
    p = os.path.realpath(path)
    if not p.startswith(base + os.sep):
        raise SystemExit("config outside Claude package cache: " + p)
    return p


def read_json(path):
    try:
        return json.load(io.open(path, encoding="utf-8"))
    except Exception:
        return {}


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


def cmd_status(cfg):
    d = read_json(cfg)
    have = NAME in ((d.get("mcpServers") or {}))
    print("config:", cfg)
    print("installed:", have)
    if have:
        print("entry:", json.dumps((d.get("mcpServers") or {}).get(NAME), ensure_ascii=False))
    return 0 if have else 1


def cmd_install(cfg, force):
    if desktop_running() and not force:
        print("[!] Claude Desktop is running. Close it first, or pass --force.")
        return 3
    if not os.path.isfile(SERVER):
        print("[X] server missing:", SERVER)
        return 2
    d = read_json(cfg)
    servers = d.get("mcpServers")
    if not isinstance(servers, dict):
        servers = {}
    servers[NAME] = entry()
    d["mcpServers"] = servers
    atomic_write_json(cfg, d)
    print("[OK] installed", NAME, "->", cfg)
    print("     restart Claude Desktop to pick it up")
    return 0


def cmd_remove(cfg, force):
    if desktop_running() and not force:
        print("[!] Claude Desktop is running. Close it first, or pass --force.")
        return 3
    d = read_json(cfg)
    servers = d.get("mcpServers") or {}
    if NAME in servers:
        del servers[NAME]
        d["mcpServers"] = servers
        atomic_write_json(cfg, d)
        print("[OK] removed", NAME)
    else:
        print("[i] not installed")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--config", default="")
    a = ap.parse_args()
    if a.emit:
        print(json.dumps(fragment(), ensure_ascii=False, indent=2))
        return 0
    cfg = safe_config(pick_config(a.config))
    if a.status:
        return cmd_status(cfg)
    if a.install:
        return cmd_install(cfg, a.force)
    if a.remove:
        return cmd_remove(cfg, a.force)
    print("use --emit | --status | --install | --remove")
    return 2


if __name__ == "__main__":
    sys.exit(main())