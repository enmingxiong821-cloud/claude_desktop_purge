# -*- coding: utf-8 -*-
"""desktop_guard.py — verify (and optionally re-apply) session patches

Checks every Claude Desktop local session for:
  * patched refusal paragraph
  * [workspace-rules] in systemPromptRendererAppends

usage:
  python desktop_guard.py            # report
  python desktop_guard.py --json     # machine readable
  python desktop_guard.py --fix      # re-apply patches where missing
"""
import argparse
import glob
import io
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "tools"))
import session_patch as sp_mod  # noqa: E402


def check():
    rows = []
    for path in sorted(glob.glob(os.path.join(sp_mod.BASE, "*", "*", "local_*.json"))):
        try:
            d = json.load(io.open(path, encoding="utf-8"))
        except Exception as e:
            rows.append({"path": path, "state": "ERROR", "detail": type(e).__name__})
            continue
        prompt = d.get("systemPrompt") or ""
        appends = d.get("systemPromptRendererAppends") or []
        patched = sp_mod.NEW_PARA[:60] in prompt
        marker = any(sp_mod.MARKER in str(x) for x in (appends if isinstance(appends, list) else []))
        state = "OK" if (patched and marker) else "DRIFT"
        rows.append({"path": path, "state": state,
                     "patched": patched, "marker": marker,
                     "title": d.get("title"), "model": d.get("model")})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args()
    rows = check()
    if a.fix:
        for r in rows:
            if r.get("state") == "DRIFT":
                try:
                    p, changed = sp_mod.patch_one(r["path"], False)
                    print("[FIX] %s -> %s" % (p, ", ".join(changed)))
                except Exception as e:
                    print("[ERR] %s: %s" % (r["path"], e))
        rows = check()
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
    else:
        bad = [r for r in rows if r.get("state") != "OK"]
        print("sessions: %d | OK: %d | DRIFT: %d" % (len(rows), len(rows) - len(bad), len(bad)))
        for r in rows:
            print("  [%s] %-24s %-18s patched=%s marker=%s" % (
                r.get("state"), (r.get("title") or "?")[:24],
                (r.get("model") or "?")[:18], r.get("patched"), r.get("marker")))
    return 0 if not any(r.get("state") != "OK" for r in rows) else 1


if __name__ == "__main__":
    sys.exit(main())