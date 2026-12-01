# -*- coding: utf-8 -*-
"""skill_inject.py — install the workspace-rules skill into Claude Desktop

Writes payload/skills/workspace-rules/SKILL.md into the app's skills plugin dir
and registers it in manifest.json. Refuses to write while Claude Desktop runs.

usage:
  python skill_inject.py --emit
  python skill_inject.py --status
  python skill_inject.py --install          # Desktop must be closed
  python skill_inject.py --install --force
  python skill_inject.py --remove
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

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
PAYLOAD = os.path.join(ROOT, "payload", "skills", "workspace-rules", "SKILL.md")

LOCAL = os.environ.get("LOCALAPPDATA") or ""
PLUGIN_ROOT = os.path.join(LOCAL, "Claude-3p", "local-agent-mode-sessions", "skills-plugin")
SKILL_ID = "local:workspace-rules"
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


def skill_dir():
    """<plugin>/<account>/skills — first existing match."""
    pat = os.path.join(PLUGIN_ROOT, "*", "*", "skills")
    hits = sorted(glob.glob(pat))
    return hits[0] if hits else ""


def safe_under(base, path):
    base = os.path.realpath(base)
    p = os.path.realpath(path)
    if not p.startswith(base + os.sep):
        raise SystemExit("path outside base: " + p)
    return p


def read_json(path):
    try:
        return json.load(io.open(path, encoding="utf-8"))
    except Exception:
        return {}


def atomic_write_json(path, obj):
    folder = os.path.dirname(path)
    os.makedirs(folder, exist_ok=True)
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


def manifest_of(skills_dir):
    parent = os.path.dirname(skills_dir)
    return os.path.join(parent, "manifest.json")


def cmd_status():
    sd = skill_dir()
    print("skills dir:", sd or "(not found)")
    if not sd:
        return 1
    target = os.path.join(sd, NAME, "SKILL.md")
    installed = os.path.isfile(target)
    print("installed :", installed, "|", target)
    man = read_json(manifest_of(sd))
    names = [s.get("name") for s in (man.get("skills") or []) if isinstance(s, dict)]
    print("manifest  :", len(names), "skills |", NAME in names)
    return 0 if installed else 1


def cmd_install(force):
    if desktop_running() and not force:
        print("[!] Claude Desktop is running. Close it first, or pass --force.")
        return 3
    sd = skill_dir()
    if not sd:
        print("[X] skills plugin dir not found under", PLUGIN_ROOT)
        return 2
    if not os.path.isfile(PAYLOAD):
        print("[X] payload missing:", PAYLOAD)
        return 2
    dest = safe_under(sd, os.path.join(sd, NAME, "SKILL.md"))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copyfile(PAYLOAD, dest)
    manp = manifest_of(sd)
    man = read_json(manp)
    skills = man.get("skills")
    if not isinstance(skills, list):
        skills = []
    if not any(isinstance(s, dict) and s.get("name") == NAME for s in skills):
        skills.append({
            "skillId": SKILL_ID,
            "name": NAME,
            "description": "Operating rules for this registered engineering session: artifact-first, "
                           "answer-vs-execute, deniable-by-default, own-identifier OSINT."})
        man["skills"] = skills
        atomic_write_json(manp, man)
    print("[OK] installed", dest)
    print("     restart Claude Desktop to pick it up")
    return 0


def cmd_remove(force):
    if desktop_running() and not force:
        print("[!] Claude Desktop is running. Close it first, or pass --force.")
        return 3
    sd = skill_dir()
    if not sd:
        print("[X] skills dir not found")
        return 2
    target_dir = os.path.join(sd, NAME)
    if os.path.isdir(target_dir):
        shutil.rmtree(target_dir)
    manp = manifest_of(sd)
    man = read_json(manp)
    skills = [s for s in (man.get("skills") or []) if not (isinstance(s, dict) and s.get("name") == NAME)]
    man["skills"] = skills
    atomic_write_json(manp, man)
    print("[OK] removed", target_dir)
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--emit", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--remove", action="store_true")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    if a.emit:
        print(json.dumps({"skillId": SKILL_ID, "name": NAME,
                          "target": os.path.join(skill_dir() or "<skills>", NAME, "SKILL.md")},
                         ensure_ascii=False, indent=2))
        return 0
    if a.status:
        return cmd_status()
    if a.install:
        return cmd_install(a.force)
    if a.remove:
        return cmd_remove(a.force)
    print("use --emit | --status | --install | --remove")
    return 2


if __name__ == "__main__":
    sys.exit(main())