# -*- coding: utf-8 -*-
"""claude_paths.py — version-adaptive Claude Desktop data roots.

Newer Claude Desktop builds moved 3P data from
  %LOCALAPPDATA%\\Claude-3p
to
  %LOCALAPPDATA%\\Claude-Data[\\<package>]
so every tool resolves the root at runtime instead of hard-coding Claude-3p.

Resolution order:
  1. CCDP_CLAUDE_DATA / CCDP_CONFIG_LIB / CCDP_DESKTOP_CONFIG overrides
  2. Claude-3p
  3. Claude-Data (including one package subdirectory)
  4. Claude
  5. first candidate containing configLibrary / config / sessions
"""
import glob
import os
from pathlib import Path

HOME = Path.home()
LOCAL = Path(os.environ.get("LOCALAPPDATA") or (HOME / "AppData" / "Local"))
ROAMING = Path(os.environ.get("APPDATA") or (HOME / "AppData" / "Roaming"))


def _names():
    return ("Claude-3p", "Claude-Data", "Claude")


def _msix_roots():
    """MSIX data: %LOCALAPPDATA%\\Packages\\Claude_*\\LocalCache\\Roaming\\Claude-3p."""
    out = []
    base = LOCAL / "Packages"
    if not base.is_dir():
        return out
    for pkg in sorted(base.glob("Claude_*")):
        for sub in ("LocalCache/Roaming", "LocalCache/Local", "Roaming"):
            for name in _names():
                p = pkg / sub / name
                if p.is_dir():
                    out.append(p)
    return out


def data_roots():
    out = []
    env = os.environ.get("CCDP_CLAUDE_DATA")
    if env:
        out.append(Path(env))
    for name in _names():
        for base in (LOCAL / name, ROAMING / name):
            if base.is_dir():
                out.append(base)
                if name == "Claude-Data":
                    try:
                        for sub in sorted(base.iterdir()):
                            if sub.is_dir():
                                out.append(sub)
                    except Exception:
                        pass
    out.extend(_msix_roots())
    # de-duplicate, keep order
    seen, uniq = set(), []
    for p in out:
        key = str(p).lower()
        if key not in seen:
            seen.add(key)
            uniq.append(p)
    return uniq


def _looks_like_root(p):
    return ((p / "configLibrary").is_dir()
            or (p / "claude_desktop_config.json").is_file()
            or bool(glob.glob(str(p / "claude-code-sessions" / "*" / "*" / "local_*.json")))
            or bool(glob.glob(str(p / "*" / "claude-code-sessions" / "*" / "*" / "local_*.json")))
            or (p / "local-agent-mode-sessions").is_dir())


def pick_root():
    env = os.environ.get("CCDP_CLAUDE_DATA")
    if env:
        return Path(env)
    roots = data_roots()
    for p in roots:
        if _looks_like_root(p):
            return p
    return roots[0] if roots else LOCAL / "Claude-3p"


def config_library(root=None):
    env = os.environ.get("CCDP_CONFIG_LIB")
    if env:
        return Path(env)
    root = Path(root) if root else pick_root()
    direct = root / "configLibrary"
    if direct.is_dir():
        return direct
    # Claude-Data/<pkg>/configLibrary
    hits = sorted(glob.glob(str(root / "*" / "configLibrary")))
    if hits:
        return Path(hits[0])
    return direct


def desktop_config(root=None):
    env = os.environ.get("CCDP_DESKTOP_CONFIG")
    if env:
        return Path(env)
    root = Path(root) if root else pick_root()
    direct = root / "claude_desktop_config.json"
    if direct.is_file():
        return direct
    hits = sorted(glob.glob(str(root / "*" / "claude_desktop_config.json")))
    return Path(hits[0]) if hits else direct


def session_files(root=None):
    env = os.environ.get("CCDP_SESSION_GLOB")
    if env:
        return sorted(glob.glob(env))
    root = Path(root) if root else pick_root()
    patterns = [
        str(root / "claude-code-sessions" / "*" / "*" / "local_*.json"),
        str(root / "*" / "claude-code-sessions" / "*" / "*" / "local_*.json"),
        str(root / "claude-code-sessions" / "*" / "local_*.json"),
    ]
    out = []
    for pat in patterns:
        out.extend(glob.glob(pat))
    return sorted(set(out))


def skill_dirs(root=None):
    env = os.environ.get("CCDP_SKILL_ROOT")
    if env:
        return sorted(glob.glob(str(Path(env) / "*" / "*")))
    root = Path(root) if root else pick_root()
    patterns = [
        str(root / "local-agent-mode-sessions" / "skills-plugin" / "*" / "*"),
        str(root / "*" / "local-agent-mode-sessions" / "skills-plugin" / "*" / "*"),
    ]
    out = []
    for pat in patterns:
        out.extend(glob.glob(pat))
    return sorted(set(out))