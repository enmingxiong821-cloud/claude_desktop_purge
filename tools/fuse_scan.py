# -*- coding: utf-8 -*-
"""fuse_scan.py — read Electron fuse state from the Claude Desktop binary (read-only)

Electron fuses live right after the wire string:
    dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX
followed by: version(1) length(1) then one byte per fuse (0x30=disabled, 0x31=enabled).

Index 4 = EnableEmbeddedAsarIntegrityValidation — the switch ModelIDPatch flips.

usage: python fuse_scan.py [--exe <path>]
"""
import argparse
import os
import sys

WIRE = b"dL7pKGdnNz796PbbjQWNKmHXBZaB9tsX"
FUSE_NAMES = [
    "RunAsNode",
    "EnableCookieEncryption",
    "EnableNodeOptionsEnvironmentVariable",
    "EnableNodeCliInspectArguments",
    "EnableEmbeddedAsarIntegrityValidation",
    "OnlyLoadAppFromAsar",
    "LoadBrowserProcessSpecificV8Snapshot",
    "GrantFileProtocolExtraPrivileges",
]

CANDIDATES = [
    r"C:\Program Files\WindowsApps\Claude_6.28899.6.0_x64__pzs8sxrjxfjjc\app\Claude.exe",
]


def read_all(path, limit=600 * 1024 * 1024):
    size = os.path.getsize(path)
    with open(path, "rb") as f:
        return f.read(min(size, limit))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--exe", default="")
    a = ap.parse_args()
    exe = a.exe or next((c for c in CANDIDATES if os.path.isfile(c)), "")
    if not exe:
        print("claude.exe not found")
        return 2
    print("exe:", exe, "| size:", os.path.getsize(exe))
    blob = read_all(exe)
    idx = blob.find(WIRE)
    if idx < 0:
        print("fuse wire not found (packed or stripped?)")
        return 1
    ver = blob[idx + len(WIRE)]
    length = blob[idx + len(WIRE) + 1]
    start = idx + len(WIRE) + 2
    values = blob[start:start + length]
    print("wire at:", hex(idx), "| version:", ver, "| fuse count:", length)
    print()
    print("idx  name                                          state")
    for i in range(length):
        state = "enabled" if values[i] == 0x31 else ("disabled" if values[i] == 0x30 else hex(values[i]))
        name = FUSE_NAMES[i] if i < len(FUSE_NAMES) else "fuse_%d" % i
        print("%3d  %-44s %s" % (i, name, state))
    if length > 4:
        integ = "enabled" if values[4] == 0x31 else "disabled"
        print()
        print("=> asar integrity validation:", integ)
    return 0


if __name__ == "__main__":
    sys.exit(main())