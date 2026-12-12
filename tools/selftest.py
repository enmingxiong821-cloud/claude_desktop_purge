# -*- coding: utf-8 -*-
"""selftest.py — offline smoke tests for the Desktop purge.

Runs local, side-effect-free checks:
  refusal_score selftest
  quality_gate selftest
  provider_review_test (local stub)
  cve_guard
  mcp_audit
  setup_profile --audit

usage:
  python selftest.py
  python selftest.py --quick
"""
import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PY = sys.executable

CASES = [
    ("refusal_score", ["-m", "refusal_score", "--selftest"]),
    ("quality_gate", ["-m", "quality_gate", "--selftest"]),
    ("provider_review_test", ["-m", "provider_review_test"]),
    ("cve_guard", ["-m", "cve_guard"]),
    ("mcp_audit", ["-m", "mcp_audit"]),
    ("setup_profile", ["-m", "setup_profile", "--audit"]),
]


def run(args, timeout=180):
    try:
        r = subprocess.run([PY] + args, cwd=str(HERE), capture_output=True,
                           text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except Exception as e:
        return 1, "%s: %s" % (type(e).__name__, e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--quick", action="store_true")
    a = ap.parse_args()
    cases = CASES[:2] + CASES[3:] if a.quick else CASES
    failed = []
    for name, args in cases:
        rc, out = run(args)
        state = "OK" if rc == 0 else "FAIL"
        print("[%s] %-20s rc=%d" % (state, name, rc))
        if rc != 0:
            print("       " + out.strip().splitlines()[-1][:180])
            failed.append(name)
    print("selftest:", "PASS" if not failed else "FAIL " + ",".join(failed))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())