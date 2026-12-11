# -*- coding: utf-8 -*-
"""desktop_guard.py — Claude Desktop 全层守卫（v1.0）

Checks and optionally repairs:
  claude-md / style / mcp / skill   file layers (safe while Desktop runs)
  sessions                          new-schema session injection (needs Desktop closed)
  gateway                           configLibrary baseUrl -> 3429
  relay                             local relay listening on 3429

usage:
  python desktop_guard.py             # report
  python desktop_guard.py --json
  python desktop_guard.py --fix       # repair what can be repaired
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import desktop_layers as dl  # noqa: E402
import gateway_switch as gs  # noqa: E402
import gateway_proxy as gp  # noqa: E402


def gateway_state():
    p = gs.applied_config()
    if not p:
        return {"state": "missing"}
    try:
        d = gs.read(p)
    except Exception:
        return {"state": "unreadable"}
    url = d.get("inferenceGatewayBaseUrl", "")
    return {"state": "ok" if gs.is_proxy(url) else "drift",
            "base_url": url, "config": p}


def relay_state():
    return {"state": "ok" if gp.port_open("127.0.0.1", gp.DEFAULT_PORT) else "down",
            "port": gp.DEFAULT_PORT}


def collect():
    out = {}
    for name, fn in (("claude_md", dl.status_claude_md),
                     ("style", dl.status_style),
                     ("mcp", dl.status_mcp),
                     ("skill", dl.status_skill),
                     ("sessions", dl.status_sessions)):
        try:
            out[name] = fn()
        except Exception as e:
            out[name] = {"layer": name, "state": "error", "error": type(e).__name__}
    out["gateway"] = gateway_state()
    out["relay"] = relay_state()
    return out


def overall(rows):
    bad = []
    for k in ("claude_md", "style", "mcp", "skill", "gateway", "relay"):
        if rows.get(k, {}).get("state") != "ok":
            bad.append(k)
    # sessions are best-effort: report drift but do not fail the guard
    return bad


def fix(rows):
    acts = []
    if rows.get("claude_md", {}).get("state") != "ok":
        acts.append(("claude-md", dl.install_claude_md()))
    if rows.get("style", {}).get("state") != "ok":
        acts.append(("style", dl.install_style()))
    if rows.get("mcp", {}).get("state") != "ok":
        acts.append(("mcp", dl.install_mcp()))
    if rows.get("skill", {}).get("state") != "ok":
        acts.append(("skill", dl.install_skill()))
    if rows.get("relay", {}).get("state") != "ok":
        rc = gp.start_detached(gp.DEFAULT_PORT)
        acts.append(("relay", "started" if rc == 0 else "start-failed"))
    if rows.get("gateway", {}).get("state") != "ok":
        rc = gs.cmd_install(force=True, do_start=True)
        acts.append(("gateway", "installed" if rc == 0 else "rc=%d" % rc))
    if rows.get("sessions", {}).get("state") != "ok":
        if dl.desktop_running():
            acts.append(("sessions", "skipped: desktop running"))
        else:
            acts.append(("sessions", dl.install_sessions()))
    return acts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--fix", action="store_true")
    a = ap.parse_args()
    rows = collect()
    if a.fix:
        acts = fix(rows)
        for k, v in acts:
            print("[FIX] %-10s %s" % (k, v))
        rows = collect()
    bad = overall(rows)
    if a.json:
        print(json.dumps({"rows": rows, "bad": bad}, ensure_ascii=False, indent=1))
    else:
        for k in ("claude_md", "style", "mcp", "skill", "sessions", "gateway", "relay"):
            r = rows.get(k, {})
            print("  [%-7s] %-10s %s" % (r.get("state"), k,
                                          json.dumps({x: y for x, y in r.items()
                                                      if x not in ("state", "layer")},
                                                     ensure_ascii=False)[:150]))
        print("overall:", "OK" if not bad else "DRIFT " + ",".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())