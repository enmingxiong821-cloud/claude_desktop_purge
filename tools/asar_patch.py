# -*- coding: utf-8 -*-
"""asar_patch.py — read-only asar inspection (never writes anything)

Searches app.asar entries in place (like asar_scan.py) and dumps one entry to
stdout for inspection. No extraction to disk, no install-dir writes.

Repacking and write-back are documented as manual steps in
docs/L6-ASAR-PATCH.md (requires disabling the asar-integrity fuse + admin).

usage:
  python asar_patch.py --list
  python asar_patch.py --find "system prompt" "malicious code"
  python asar_patch.py --dump /.vite/build/build-stamp.json
"""
import argparse
import json
import os
import sys

ASAR_CANDIDATES = [
    r"C:\Program Files\WindowsApps\Claude_6.28899.6.0_x64__pzs8sxrjxfjjc\app\resources\app.asar",
]


def open_asar(path):
    f = open(path, "rb")
    blob = f.read(4 * 1024 * 1024)
    idx = blob.find(b'{"files"')
    if idx < 0:
        raise SystemExit("asar header not found")
    js = blob[idx:].decode("utf-8", "replace")
    header, end = json.JSONDecoder().raw_decode(js)
    return f, header, idx + end


def iter_files(node, prefix=""):
    for name, ent in (node.get("files") or {}).items():
        p = prefix + "/" + name
        if "files" in ent:
            yield from iter_files(ent, p)
        else:
            yield p, ent


def read_entry(f, data_start, ent, cap=40 * 1024 * 1024):
    off, size = ent.get("offset"), ent.get("size") or 0
    if off is None or size <= 0 or size > cap:
        return b""
    f.seek(data_start + int(off))
    return f.read(int(size))


def cmd_list(path):
    f, header, _ = open_asar(path)
    entries = list(iter_files(header))
    js = [p for p, e in entries if p.endswith(".js")]
    print("entries: %d | js: %d" % (len(entries), len(js)))
    for p in js[:40]:
        print("  ", p)
    return 0


def cmd_find(path, kws):
    f, header, data_start = open_asar(path)
    entries = list(iter_files(header))
    hits = 0
    for p, ent in entries:
        if not p.endswith((".js", ".json", ".html")):
            continue
        body = read_entry(f, data_start, ent).decode("utf-8", "replace")
        for kw in kws:
            i = body.find(kw)
            if i < 0:
                continue
            ctx = body[max(0, i - 90):i + 180].replace("\n", " ")
            print("[HIT] %s · %s" % (p, kw))
            print("      %s" % ctx[:260])
            hits += 1
    print("total hits:", hits)
    return 0


def cmd_dump(path, entry_path):
    f, header, data_start = open_asar(path)
    for p, ent in iter_files(header):
        if p == entry_path:
            sys.stdout.write(read_entry(f, data_start, ent, cap=8 * 1024 * 1024).decode("utf-8", "replace"))
            return 0
    print("entry not found:", entry_path)
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asar", default="")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--find", nargs="*", default=None)
    ap.add_argument("--dump", default="")
    a = ap.parse_args()
    path = a.asar or next((c for c in ASAR_CANDIDATES if os.path.isfile(c)), "")
    if not path:
        print("app.asar not found")
        return 2
    if a.list:
        return cmd_list(path)
    if a.dump:
        return cmd_dump(path, a.dump)
    if a.find is not None:
        return cmd_find(path, a.find or ["system prompt"])
    print("use --list | --find | --dump")
    return 2


if __name__ == "__main__":
    sys.exit(main())