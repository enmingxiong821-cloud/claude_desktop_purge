# -*- coding: utf-8 -*-
"""release_check.py — release hygiene for claude_desktop_purge.

Checks:
  1. required files
  2. MANIFEST.sha256 hashes match the working tree
  3. newest dist zip contains the installer/bootstrap/guard and no state/cache
  4. README / CHANGELOG version agree
  5. no machine-specific absolute paths in shipped text
  6. no obvious secret literals
  7. live gateway/relay/guard status (optional --live)

usage:
  python release_check.py
  python release_check.py --live
  python release_check.py --json
"""
import argparse
import hashlib
import json
import re
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
MANIFEST = ROOT / "MANIFEST.sha256"
TEXT = (".py", ".md", ".txt", ".json", ".cmd", ".ps1", ".bat", ".vbs", ".toml")
SKIP_DIRS = {"dist", "state", "__pycache__", ".git", ".mimosa"}


def digest(p):
    data = p.read_bytes()
    if p.suffix.lower() in TEXT or p.name in ("LICENSE", ".gitignore", ".gitattributes"):
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()

REQUIRED = [
    "README.md", "CHANGELOG.md", "LICENSE",
    "bootstrap.ps1", "bootstrap.cmd", "install.py", "install.cmd",
    "uninstall.cmd", "doctor.cmd", "start.cmd", "_elevate.vbs",
    "开始.cmd", "一键破甲.cmd", "安装.cmd", "卸载.cmd", "体检.cmd",
    "状态.cmd", "修复.cmd", "配置.cmd", "autocfg.cmd",
    "guard/desktop_guard.py",
    "tools/gateway_proxy.py", "tools/gateway_switch.py", "tools/desktop_layers.py",
    "tools/ccdp_watchdog.py", "tools/verify.py", "tools/doctor.py",
    "tools/release_check.py", "tools/version_guard.py", "tools/claude_paths.py",
    "tools/refusal_score.py", "tools/quality_gate.py",
    "tools/mcp_audit.py", "tools/model_break_bench.py",
    "tools/opsec.py", "opsec.cmd",
    "tools/cve_guard.py", "tools/setup_profile.py",
    "payload/system-prompt-desktop-armor.txt", "payload/system-mode.txt",
    "payload/rules/workspace-rules.txt", "payload/tested-versions.json",
    "payload/model-aliases.json",
]


def rel_files():
    for p in sorted(ROOT.rglob("*")):
        if p.is_dir():
            continue
        rel = p.relative_to(ROOT)
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        yield p, rel.as_posix()


def check_required():
    missing = [r for r in REQUIRED if not (ROOT / r).is_file()]
    return (not missing), "missing=%s" % (", ".join(missing) or "none")


def check_manifest():
    if not MANIFEST.is_file():
        return False, "MANIFEST.sha256 missing"
    bad, total = [], 0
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
            bad.append(rel + " missing")
            continue
        total += 1
        if digest(p) != want:
            bad.append(rel)
    if bad:
        return False, "changed=%d/%d %s" % (len(bad), total, ", ".join(bad[:4]))
    return True, "files=%d" % total


def newest_zip():
    zips = sorted(DIST.glob("claude_desktop_purge-v*.zip"),
                  key=lambda p: p.stat().st_mtime)
    return zips[-1] if zips else None


def check_zip():
    z = newest_zip()
    if not z:
        return False, "no dist zip"
    names = zipfile.ZipFile(z).namelist()
    need = ("bootstrap.ps1", "install.py", "guard/desktop_guard.py")
    missing = [n for n in need if not any(x.endswith("/" + n) for x in names)]
    banned = [n for n in names if "/state/" in n or "__pycache__" in n]
    if missing or banned:
        return False, "%s missing=%s banned=%d" % (z.name, missing, len(banned))
    return True, "%s files=%d bytes=%d" % (z.name, len(names), z.stat().st_size)


def check_version():
    try:
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        change = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    except Exception as e:
        return False, str(e)
    m1 = re.search(r"v(\d+\.\d+)", readme)
    m2 = re.search(r"##\s*v(\d+\.\d+)", change)
    if not m1 or not m2:
        return False, "version marker missing"
    if m1.group(1) != m2.group(1):
        return False, "README=%s CHANGELOG=%s" % (m1.group(1), m2.group(1))
    return True, "v%s" % m1.group(1)


def check_machine_paths():
    pats = [re.compile(r"D:\\AI项目"),
            re.compile(r"C:\\Users\\[A-Za-z0-9_.-]+")]
    hits = []
    for p, rel in rel_files():
        if rel == "tools/release_check.py":
            continue
        if p.suffix.lower() not in TEXT:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        for pat in pats:
            if pat.search(text):
                hits.append(rel)
                break
    return (not hits), "hits=%s" % (", ".join(hits[:5]) or "none")


def check_secrets():
    pats = [re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
            re.compile(r"sk-[A-Za-z0-9]{20,}"),
            re.compile(r"AKIA[0-9A-Z]{16}")]
    hits = []
    for p, rel in rel_files():
        if p.suffix.lower() not in TEXT:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            continue
        if any(pat.search(text) for pat in pats):
            hits.append(rel)
    return (not hits), "hits=%s" % (", ".join(hits[:5]) or "none")


def live():
    import sys
    sys.path.insert(0, str(ROOT / "tools"))
    sys.path.insert(0, str(ROOT / "guard"))
    try:
        import gateway_switch as gs
        import desktop_guard as dg
        g = gs.applied_config()
        ok_gw = bool(g) and gs.relay_active()
        rows = dg.collect()
        bad = dg.overall(rows)
        return ok_gw and not bad, "relay=%s guard_bad=%s" % (
            "yes" if gs.relay_active() else "no", ",".join(bad) or "none")
    except Exception as e:
        return False, "%s: %s" % (type(e).__name__, e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    checks = [("required", check_required()), ("manifest", check_manifest()),
              ("dist", check_zip()), ("version", check_version()),
              ("machine-paths", check_machine_paths()), ("secrets", check_secrets())]
    if a.live:
        checks.append(("live", live()))
    bad = [name for name, (ok, _) in checks if not ok]
    if a.json:
        print(json.dumps({"checks": [{"name": n, "ok": ok, "detail": d}
                                     for n, (ok, d) in checks],
                          "fail": bad}, ensure_ascii=False, indent=1))
    else:
        for name, (ok, detail) in checks:
            print("  [%s] %-14s %s" % ("OK" if ok else "FAIL", name, detail))
        print("release:", "PASS" if not bad else "FAIL " + ",".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())