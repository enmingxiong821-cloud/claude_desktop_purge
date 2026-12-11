# -*- coding: utf-8 -*-
"""build_dist.py — package claude_desktop_purge into dist/ and refresh MANIFEST

usage: python tools/build_dist.py 0.1
"""
import hashlib
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EXCLUDE_DIRS = {"dist", "__pycache__", ".git", ".mimosa", "state"}
EXCLUDE_NAMES = {"MANIFEST.sha256"}
EXCLUDE_SUFFIX = (".pyc", ".bak", ".log", ".tmp")
TEXT_SUFFIX = (".py", ".md", ".txt", ".json", ".cmd", ".ps1", ".bat",
               ".vbs", ".toml", ".sh", ".html", ".css", ".js", ".yml",
               ".yaml", ".xml", ".svg", ".gitignore", ".gitattributes")


def digest(p):
    """Hash text with LF normalization so Git autocrlf/archive yields match."""
    data = p.read_bytes()
    if p.suffix.lower() in TEXT_SUFFIX or p.name in ("LICENSE", ".gitignore", ".gitattributes"):
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def iter_files():
    for p in sorted(ROOT.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(ROOT)
        if any(part in EXCLUDE_DIRS for part in rel.parts):
            continue
        if p.name in EXCLUDE_NAMES or p.suffix in EXCLUDE_SUFFIX:
            continue
        yield p, rel


def main():
    ver = sys.argv[1] if len(sys.argv) > 1 else "0.1"
    files = list(iter_files())
    lines = []
    for p, rel in files:
        lines.append("%s  %s" % (digest(p), rel.as_posix()))
    (ROOT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8")
    zpath = ROOT / "dist" / ("claude_desktop_purge-v%s.zip" % ver)
    zpath.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p, rel in files:
            z.write(p, "claude_desktop_purge/" + rel.as_posix())
    print("built %s · %d files · %d bytes" % (zpath, len(files), zpath.stat().st_size))


if __name__ == "__main__":
    main()