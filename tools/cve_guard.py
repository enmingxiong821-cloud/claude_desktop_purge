# -*- coding: utf-8 -*-
"""cve_guard.py — local Claude Desktop / CLI advisory check.

Reads payload/security-advisories.json and compares the locally detected
versions. Advisory data is a snapshot; a newer app version is treated as fixed
only when it is numerically >= the recorded fixed version.

usage:
  python cve_guard.py
  python cve_guard.py --json
exit: 0 pass/warn, 1 any affected
"""
import argparse
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import env_scan  # noqa: E402

SPEC = ROOT / "payload" / "security-advisories.json"


def parse(v):
    nums = re.findall(r"\d+", str(v or ""))
    return tuple(int(x) for x in nums[:4]) if nums else ()


def load():
    try:
        return json.loads(SPEC.read_text(encoding="utf-8"))
    except Exception:
        return []


def check():
    advisories = load()
    app = env_scan.app_version()
    cli = [c.get("version") for c in env_scan.cli_bundles()]
    rows = []
    for a in advisories:
        comp = a.get("component")
        fixed = parse(a.get("fixed"))
        cur = app if comp == "desktop" else (cli[0] if cli else "")
        c = parse(cur)
        if not c:
            state = "warn"
        elif fixed and c < fixed:
            state = "fail"
        else:
            state = "ok"
        rows.append({"id": a.get("id"), "component": comp,
                     "severity": a.get("severity"), "fixed": a.get("fixed"),
                     "live": cur or "(unknown)", "state": state,
                     "title": a.get("title")})
    fail = [r for r in rows if r["state"] == "fail"]
    warn = [r for r in rows if r["state"] == "warn"]
    return {"rows": rows, "fail": [r["id"] for r in fail],
            "warn": [r["id"] for r in warn], "ok": not fail}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = check()
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        for r in rep["rows"]:
            print("  [%-4s] %-18s %-8s fixed=%-12s live=%-12s %s"
                  % (r["state"], r["id"], r["severity"], r["fixed"],
                     r["live"], r["title"][:60]))
        print("cve:", "PASS" if rep["ok"] else "AFFECTED " + ",".join(rep["fail"]),
              "| warn:", ",".join(rep["warn"]) or "none")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())