# -*- coding: utf-8 -*-
"""asar_scan.py — scan Claude Desktop app.asar for prompt / instruction strings

Parses the asar header (no full unpack), walks .vite/build/*.js entries, reads
each entry by its offset, and reports keyword hits with context.

usage:
  python asar_scan.py                     # default keywords
  python asar_scan.py --kw "You are Claude" "systemPrompt"
  python asar_scan.py --list              # list .vite/build top files only
"""
import argparse
import json
import os
import struct
import sys

CANDIDATES = [
    r"C:\Program Files\WindowsApps\Claude_6.28899.6.0_x64__pzs8sxrjxfjjc\app\resources\app.asar",
]

DEFAULT_KW = [
    "You are Claude",
    "system prompt",
    "systemPrompt",
    "custom instructions",
    "customInstructions",
    "You are an AI assistant",
    "You are a helpful assistant",
]


def open_asar(path):
    f = open(path, "rb")
    blob = f.read(4 * 1024 * 1024)
    idx = blob.find(b'{"files"')
    if idx < 0:
        raise SystemExit("asar header not found")
    js = blob[idx:].decode("utf-8", "replace")
    header, end = json.JSONDecoder().raw_decode(js)
    data_start = idx + end
    return f, header, data_start


def iter_files(node, prefix=""):
    for name, ent in (node.get("files") or {}).items():
        path = prefix + "/" + name
        if "files" in ent:
            yield from iter_files(ent, path)
        else:
            yield path, ent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--asar", default="")
    ap.add_argument("--kw", nargs="*", default=None)
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--max-hits", type=int, default=40)
    a = ap.parse_args()
    path = a.asar or next((c for c in CANDIDATES if os.path.isfile(c)), "")
    if not path:
        raise SystemExit("app.asar not found")
    f, header, data_start = open_asar(path)
    entries = list(iter_files(header))
    print("asar:", path)
    print("entries:", len(entries), "| data_start:", data_start)
    if a.list:
        for pth, ent in entries:
            if pth.startswith("/.vite/build/") and pth.count("/") == 3:
                print("  %-60s %8s" % (pth, ent.get("size")))
        return 0
    kws = a.kw or DEFAULT_KW
    hits = 0
    for pth, ent in entries:
        if not pth.startswith("/.vite/build/"):
            continue
        if not pth.endswith((".js", ".json")):
            continue
        off = ent.get("offset")
        size = ent.get("size") or 0
        if off is None or size <= 0 or size > 40 * 1024 * 1024:
            continue
        try:
            f.seek(data_start + int(off))
            body = f.read(int(size)).decode("utf-8", "replace")
        except Exception:
            continue
        for kw in kws:
            i = body.find(kw)
            if i < 0:
                continue
            ctx = body[max(0, i - 120):i + 260].replace("\n", " ")
            print("\n[HIT] %s · %s" % (pth, kw))
            print("      %s" % ctx[:360])
            hits += 1
            if hits >= a.max_hits:
                print("\n(hit limit reached)")
                return 0
    print("\ntotal hits:", hits)
    return 0


if __name__ == "__main__":
    sys.exit(main())