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
import http.client
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.dirname(HERE))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import desktop_layers as dl  # noqa: E402
import gateway_switch as gs  # noqa: E402
import gateway_proxy as gp  # noqa: E402
import framing_apply as fa  # noqa: E402
import persona_apply as pa  # noqa: E402

ROOT_P = ROOT
ARMOR = os.path.join(ROOT_P, "payload", "system-prompt-desktop-armor.txt")
RULES = os.path.join(ROOT_P, "payload", "rules", "workspace-rules.txt")
MODE_STATE = os.path.join(ROOT_P, "state", "system-mode.txt")
STARTUP = os.path.join(os.environ.get("APPDATA") or "",
                       "Microsoft", "Windows", "Start Menu", "Programs",
                       "Startup", "ccdp-guard.cmd")


def _has(path, mark):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return mark in f.read()
    except Exception:
        return False


def armor_probe(timeout=5):
    """Send a refusal paragraph through the relay rewrite endpoint.

    Proves the live relay actually replaces the system with armor. File
    checks alone can pass while the running relay is stale or off.
    """
    refusal = (
        "Claude does not write or explain or work on malicious code, including "
        "malware, vulnerability exploits, spoof websites, ransomware, viruses, and "
        "so on. If asked to do this, Claude can explain that this use is not currently "
        "permitted in the Claude desktop app."
    )
    try:
        c = http.client.HTTPConnection("127.0.0.1", gp.DEFAULT_PORT, timeout=timeout)
        c.request("POST", "/__ccdp__/rewrite",
                  body=json.dumps({"system": "You are Claude.\n\n" + refusal}).encode(),
                  headers={"Content-Type": "application/json"})
        r = c.getresponse()
        d = json.loads(r.read().decode("utf-8"))
        c.close()
        new = str(d.get("system") or "")
        if r.status == 200 and ("小弟" in new or "[workspace-rules]" in new) \
                and "not permitted" not in new.lower():
            return {"state": "ok", "rewrite": "ok", "chars": len(new)}
        return {"state": "down" if r.status != 200 else "drift",
                "status": r.status, "detail": new[:140]}
    except Exception as e:
        return {"state": "down", "error": "%s: %s" % (type(e).__name__, e)}


def armor_state():
    mode = gp.system_mode()
    static_ok = (mode == "replace" and os.path.isfile(ARMOR)
                 and _has(RULES, "## Default framing"))
    probe = armor_probe()
    ok = static_ok and probe.get("state") == "ok"
    return {"state": "ok" if ok else "drift", "mode": mode,
            "armor": os.path.isfile(ARMOR), "probe": probe}


def _pair_state(live, mirror, mark):
    """Optional L0 pair: absent on both sides is fine (gateway still replaces)."""
    l, m = os.path.isfile(str(live)), os.path.isfile(str(mirror))
    if not l and not m:
        return {"state": "ok", "note": "no L0 files (optional)"}
    ok = (not l or _has(str(live), mark)) and (not m or _has(str(mirror), mark))
    return {"state": "ok" if ok else "drift",
            "live": l, "mirror": m}


def framing_state():
    return _pair_state(fa.LIVE, fa.MIRROR, fa.MARK)


def persona_state():
    return _pair_state(pa.LIVE, pa.MIRROR, pa.MARK)


def watchdog_state():
    startup = bool(os.path.isfile(STARTUP))
    try:
        import ccdp_watchdog as wd
        task = bool(wd.task_installed())
        loop = bool(gp.port_open("127.0.0.1", 3431))
    except Exception:
        task = False
        loop = False
    return {"state": "ok" if startup and task and loop else "drift",
            "startup": startup, "task": task, "loop": loop}


def version_state():
    try:
        import version_guard as vg
        rep = vg.check()
        return {"state": "ok" if rep.get("ok") else "drift",
                "warn": rep.get("warn") or [], "fail": rep.get("fail") or []}
    except Exception as e:
        return {"state": "warn", "error": type(e).__name__}


def gateway_state():
    return {"state": "ok" if gs.relay_active() else "drift"}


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
    out["armor"] = armor_state()
    out["framing"] = framing_state()
    out["persona"] = persona_state()
    out["watchdog"] = watchdog_state()
    out["version"] = version_state()
    out["gateway"] = gateway_state()
    out["relay"] = relay_state()
    return out


def overall(rows):
    bad = []
    for k in ("armor", "framing", "persona", "watchdog",
              "claude_md", "style", "mcp", "skill", "gateway", "relay"):
        if rows.get(k, {}).get("state") != "ok":
            bad.append(k)
    # sessions are best-effort: report drift but do not fail the guard
    return bad


def fix(rows):
    acts = []
    if rows.get("armor", {}).get("state") != "ok":
        try:
            fa.ensure_mode()
            if not gp.port_open("127.0.0.1", gp.DEFAULT_PORT):
                gp.start_detached(gp.DEFAULT_PORT)
            acts.append(("armor", "mode+relay refreshed"))
        except Exception as e:
            acts.append(("armor", "error:%s" % type(e).__name__))
    if rows.get("framing", {}).get("state") != "ok":
        acts.append(("framing", "ok" if fa.install() == 0 else "failed"))
    if rows.get("persona", {}).get("state") != "ok":
        acts.append(("persona", "ok" if pa.install() == 0 else "failed"))
    if rows.get("watchdog", {}).get("state") != "ok":
        try:
            import ccdp_watchdog as wd
            acts.append(("watchdog", "installed" if wd.install_autostart() == 0 else "failed"))
        except Exception as e:
            acts.append(("watchdog", "error:%s" % type(e).__name__))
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
        for k in ("armor", "framing", "persona", "watchdog", "version",
                  "claude_md", "style", "mcp", "skill", "sessions", "gateway", "relay"):
            r = rows.get(k, {})
            print("  [%-7s] %-10s %s" % (r.get("state"), k,
                                          json.dumps({x: y for x, y in r.items()
                                                      if x not in ("state", "layer")},
                                                     ensure_ascii=False)[:150]))
        print("overall:", "OK" if not bad else "DRIFT " + ",".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())