# -*- coding: utf-8 -*-
"""probe_env.py — Claude Desktop environment probe

Finds the install (MSIX / exe), reads the app.asar header (no unpacking the
100MB archive), lists top-level entries, and locates config directories.

usage: python probe_env.py [--json]
"""
import glob
import io
import json
import os
import struct
import sys
from pathlib import Path

HOME = Path.home()
APPDATA = Path(os.environ.get("APPDATA") or (HOME / "AppData" / "Roaming"))
LOCALAPPDATA = Path(os.environ.get("LOCALAPPDATA") or (HOME / "AppData" / "Local"))
PROGRAM_FILES = Path(os.environ.get("ProgramFiles") or r"C:\Program Files")

INSTALL_CANDIDATES = []
for pat in (str(PROGRAM_FILES / "WindowsApps" / "Claude_*"),
            str(LOCALAPPDATA / "AnthropicClaude" / "app-*"),
            str(LOCALAPPDATA / "Programs" / "claude*")):
    INSTALL_CANDIDATES.extend(glob.glob(pat))

CONFIG_CANDIDATES = [
    APPDATA / "Claude" / "claude_desktop_config.json",
    APPDATA / "Claude" / "config.json",
    LOCALAPPDATA / "Packages" / "Claude_pzs8sxrjxfjjc" / "LocalCache" / "Roaming" / "Claude" / "claude_desktop_config.json",
    LOCALAPPDATA / "Packages" / "Claude_pzs8sxrjxfjjc" / "LocalCache" / "Roaming" / "Claude" / "config.json",
]


def find_asar(install: Path):
    for rel in ("app/resources/app.asar", "resources/app.asar"):
        p = install / rel
        if p.is_file():
            return p
    return None


def read_asar_header(path: Path, max_header=32 * 1024 * 1024):
    """Return (header_dict, header_size) from an asar file."""
    with open(path, "rb") as f:
        raw = f.read(16)
        if len(raw) < 16:
            return None, 0
        # asar: 4-byte uint32 (size of pickle payload) + 4-byte uint32 (json length) + json
        _first, _second = struct.unpack("<II", raw[:8])
        size = struct.unpack("<I", raw[4:8])[0]
        if size < 8 or size > max_header:
            return None, size
        f.seek(8)
        blob = f.read(size)
    try:
        return json.loads(blob.decode("utf-8", "replace")), size
    except Exception:
        return None, size


def top_entries(header):
    files = (header or {}).get("files") or {}
    return sorted(files.keys())


def main():
    as_json = "--json" in sys.argv
    out = {"installs": [], "configs": [], "asar": None}
    for inst in INSTALL_CANDIDATES:
        p = Path(inst)
        if not p.is_dir():
            continue
        entry = {"path": str(p), "exe": None, "asar": None}
        for exe in ("app/Claude.exe", "Claude.exe"):
            if (p / exe).is_file():
                entry["exe"] = str(p / exe)
                break
        asar = find_asar(p)
        if asar:
            entry["asar"] = str(asar)
            entry["asar_size"] = asar.stat().st_size
            hdr, hsize = read_asar_header(asar)
            entry["asar_header_size"] = hsize
            entry["asar_top"] = top_entries(hdr)[:40]
            if hdr and not out["asar"]:
                out["asar"] = {"path": str(asar), "header_size": hsize,
                               "top": top_entries(hdr)[:40]}
        out["installs"].append(entry)
    for c in CONFIG_CANDIDATES:
        out["configs"].append({"path": str(c), "exists": c.is_file(),
                               "size": c.stat().st_size if c.is_file() else 0})
    if as_json:
        print(json.dumps(out, ensure_ascii=False, indent=1))
        return 0
    print("installs:", len(out["installs"]))
    for e in out["installs"]:
        print("  ", e["path"])
        print("     exe :", e.get("exe"))
        print("     asar:", e.get("asar"), e.get("asar_size"), "bytes, header",
              e.get("asar_header_size"))
        print("     top :", ", ".join(e.get("asar_top") or [])[:300])
    print("configs:")
    for c in out["configs"]:
        print("  %-6s %s" % ("OK" if c["exists"] else "miss", c["path"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())