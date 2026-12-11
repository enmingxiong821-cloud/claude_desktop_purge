# -*- coding: utf-8 -*-
"""version_guard.py — app / CLI / gateway drift check (read-only).

Compares the live Claude Desktop against payload/tested-versions.json.
A newer app or CLI is a warning, not a failure: the gateway layer is
version-adaptive and should keep working. A changed gateway URL or a
missing config is a failure.

usage:
  python version_guard.py
  python version_guard.py --json
exit: 0 pass/warn, 1 fail
"""
import argparse
import json
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import env_scan  # noqa: E402
import gateway_switch as gs  # noqa: E402

SPEC = ROOT / "payload" / "tested-versions.json"


def load_spec():
    try:
        return json.loads(SPEC.read_text(encoding="utf-8"))
    except Exception:
        return {}


def norm(v):
    return str(v or "").strip().lower()


def check():
    spec = load_spec()
    rows = []
    app = norm(env_scan.app_version())
    tested_app = [norm(x) for x in (spec.get("app") or [])]
    rows.append({"name": "app", "value": app or "(unknown)",
                 "tested": ",".join(tested_app) or "(none)",
                 "state": "ok" if not tested_app or app in tested_app else "warn"})

    cli = env_scan.cli_bundles()
    cli_vers = [norm(c.get("version")) for c in cli]
    tested_cli = [norm(x) for x in (spec.get("cli") or [])]
    if not cli:
        rows.append({"name": "cli", "value": "(none)",
                     "tested": ",".join(tested_cli) or "(none)", "state": "fail"})
    else:
        good = all(v in tested_cli for v in cli_vers) if tested_cli else True
        rows.append({"name": "cli", "value": ",".join(cli_vers),
                     "tested": ",".join(tested_cli) or "(none)",
                     "state": "ok" if good else "warn",
                     "hash_match": all(c.get("match") for c in cli)})

    g = env_scan.gateway()
    url = g.get("base_url") or ""
    rows.append({"name": "gateway", "value": url or "(missing)",
                 "tested": "127.0.0.1:%d" % int(spec.get("relay_port", 3429)),
                 "state": "ok" if gs.is_proxy(url) else "fail"})

    s = env_scan.sessions()
    rows.append({"name": "sessions", "value": str(s.get("files", 0)),
                 "tested": ">0", "state": "ok" if s.get("files") else "warn"})

    fail = [r for r in rows if r["state"] == "fail"]
    warn = [r for r in rows if r["state"] == "warn"]
    return {"rows": rows, "fail": [r["name"] for r in fail],
            "warn": [r["name"] for r in warn],
            "ok": not fail}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    rep = check()
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        for r in rep["rows"]:
            print("  [%-4s] %-9s live=%-32s tested=%s"
                  % (r["state"], r["name"], r["value"][:32], r["tested"][:40]))
        print("version:", "OK" if rep["ok"] else "FAIL " + ",".join(rep["fail"]),
              "| warn:", ",".join(rep["warn"]) or "none")
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())