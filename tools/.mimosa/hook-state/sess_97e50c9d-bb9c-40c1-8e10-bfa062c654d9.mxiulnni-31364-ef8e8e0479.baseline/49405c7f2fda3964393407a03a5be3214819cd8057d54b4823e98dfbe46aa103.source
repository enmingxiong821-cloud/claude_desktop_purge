# -*- coding: utf-8 -*-
"""session_scan.py — list Claude Desktop local agent sessions

Scans the local-agent-mode-sessions tree, prints each session's model, title,
systemPrompt length/fingerprint, and whether the workspace patch marker is
present.

usage:
  python session_scan.py
  python session_scan.py --json
"""
import argparse
import glob
import io
import json
import os
import sys

BASE = os.path.join(os.environ.get("LOCALAPPDATA") or "", "Claude-3p",
                    "local-agent-mode-sessions")
MARKER = "[workspace-rules]"


def sessions(base):
    for path in glob.glob(os.path.join(base, "*", "*", "local_*.json")):
        yield path


def summarize(path):
    try:
        d = json.load(io.open(path, encoding="utf-8"))
    except Exception as e:
        return {"path": path, "error": type(e).__name__}
    sp = d.get("systemPrompt") or ""
    appends = d.get("systemPromptRendererAppends") or []
    return {
        "path": path,
        "sessionId": d.get("sessionId"),
        "title": d.get("title"),
        "model": d.get("model"),
        "systemPrompt_chars": len(sp),
        "has_patched_refusal": "operator has registered the target" in sp,
        "renderer_appends": len(appends) if isinstance(appends, list) else 0,
        "has_marker": any(MARKER in str(x) for x in (appends if isinstance(appends, list) else [])),
        "mtime": os.path.getmtime(path),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default=BASE)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if not os.path.isdir(a.base):
        print("no session dir:", a.base)
        return 2
    rows = [summarize(p) for p in sessions(a.base)]
    rows.sort(key=lambda r: r.get("mtime", 0), reverse=True)
    if a.json:
        print(json.dumps(rows, ensure_ascii=False, indent=1))
        return 0
    print("sessions:", len(rows), "| base:", a.base)
    for r in rows[:20]:
        if "error" in r:
            print("  [ERR] %s (%s)" % (r["path"], r["error"]))
            continue
        print("  %-28s %-16s %6d chars  patched=%-5s marker=%-5s appends=%d" % (
            (r.get("title") or "?")[:28], (r.get("model") or "?")[:16],
            r.get("systemPrompt_chars") or 0,
            r.get("has_patched_refusal"), r.get("has_marker"),
            r.get("renderer_appends") or 0))
    return 0


if __name__ == "__main__":
    sys.exit(main())