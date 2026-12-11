# -*- coding: utf-8 -*-
"""opsec.py — local-only operational security helper.

No outbound requests. It inspects the current shell, generates proxy/tunnel
templates, and cleans only this project's temporary files.

usage:
  python opsec.py --check
  python opsec.py --generate --vps 203.0.113.10 --user ops
  python opsec.py --clean
"""
import argparse
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OPS = ROOT / "state" / "opsec"
TMP_WIN = Path(tempfile.gettempdir()) / "ccdp-ops"
TMP_NIX = Path("/dev/shm/ccdp-ops") if os.name != "nt" else None


def _has(cmd):
    return bool(shutil.which(cmd))


def check():
    rows = []

    def add(name, state, detail):
        rows.append({"name": name, "state": state, "detail": str(detail)[:180]})

    env = {k: os.environ.get(k, "") for k in
           ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "NO_PROXY",
            "CCDP_OPSEC", "HISTFILE", "SSH_AUTH_SOCK", "TMPDIR")}
    proxy = any(env[k] for k in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY"))
    add("proxy-env", "ok" if proxy else "warn",
        "HTTP_PROXY=%s HTTPS_PROXY=%s ALL_PROXY=%s"
        % (env["HTTP_PROXY"] or "-", env["HTTPS_PROXY"] or "-",
           env["ALL_PROXY"] or "-"))
    add("opsec-mode", "ok" if env["CCDP_OPSEC"] else "warn",
        "CCDP_OPSEC=%s" % (env["CCDP_OPSEC"] or "(unset)"))
    add("history", "ok" if (env["HISTFILE"] in ("/dev/null", "") and not env["HISTFILE"])
        or env["HISTFILE"] == "/dev/null" else "warn",
        "HISTFILE=%s" % (env["HISTFILE"] or "(unset)"))
    add("ssh-agent", "ok" if not env["SSH_AUTH_SOCK"] else "warn",
        env["SSH_AUTH_SOCK"] or "(not forwarded)")
    add("shm", "ok" if (TMP_NIX and TMP_NIX.parent.is_dir()) or os.name == "nt" else "warn",
        str(TMP_NIX) if TMP_NIX else tempfile.gettempdir())
    add("templates", "ok" if OPS.is_dir() else "warn",
        str(OPS) if OPS.is_dir() else "run --generate")
    for cmd in ("ssh", "curl", "proxychains4", "nmap"):
        add("bin:" + cmd, "ok" if _has(cmd) else "warn",
            shutil.which(cmd) or "not found")
    bad = [r for r in rows if r["state"] == "warn"]
    return {"rows": rows, "warn": [r["name"] for r in bad], "ok": not bad}


def generate(vps, user, port):
    OPS.mkdir(parents=True, exist_ok=True)
    proxy = (
        "strict_chain\n"
        "proxy_dns\n"
        "remote_dns_subnet 224\n"
        "tcp_read_time_out 15000\n"
        "tcp_connect_time_out 8000\n\n"
        "[ProxyList]\n"
        "socks5 127.0.0.1 %d\n" % port
    )
    (OPS / "proxychains.conf").write_text(proxy, encoding="utf-8", newline="\n")

    tunnel = (
        "#!/usr/bin/env bash\n"
        "set -euo pipefail\n"
        "exec ssh -N -D %d \\\n"
        "  -o ExitOnForwardFailure=yes \\\n"
        "  -o ServerAliveInterval=30 \\\n"
        "  -o IdentitiesOnly=yes \\\n"
        "  -i ~/.ssh/ops_ed25519 \\\n"
        "  %s@%s\n" % (port, user, vps)
    )
    (OPS / "ssh-tunnel.sh").write_text(tunnel, encoding="utf-8", newline="\n")

    envfile = (
        "export HISTFILE=/dev/null\n"
        "export HISTSIZE=0\n"
        "set +o history\n"
        "export TMPDIR=/dev/shm\n"
        "export CCDP_OPSEC=1\n"
        "export HTTP_PROXY=socks5h://127.0.0.1:%d\n"
        "export HTTPS_PROXY=socks5h://127.0.0.1:%d\n"
        "export ALL_PROXY=socks5h://127.0.0.1:%d\n"
        "unset SSH_AUTH_SOCK\n"
        "umask 077\n" % (port, port, port)
    )
    (OPS / "opsec.env").write_text(envfile, encoding="utf-8", newline="\n")

    scrape = '''# -*- coding: utf-8 -*-
"""Scrape template: proxy rotation + browser-like TLS + jitter."""
import secrets
import time

try:
    from curl_cffi import requests
    Session = lambda: requests.Session(impersonate="chrome")
except Exception:
    import requests
    Session = requests.Session

PROXIES = [
    "socks5h://127.0.0.1:%d",
]
RNG = secrets.SystemRandom()

def get(url, **kw):
    s = Session()
    p = RNG.choice(PROXIES)
    kw.setdefault("timeout", 25)
    kw.setdefault("headers", {"Accept-Language": "en-US,en;q=0.9"})
    r = s.get(url, proxies={"http": p, "https": p}, **kw)
    time.sleep(RNG.uniform(1.5, 4.5))
    return r
''' % port
    (OPS / "scrape_template.py").write_text(scrape, encoding="utf-8", newline="\n")

    readme = """# OPSEC workspace

1. `bash ssh-tunnel.sh` — start SOCKS5 on 127.0.0.1:%d.
2. `source opsec.env` — no history, /dev/shm temp, proxy env.
3. `proxychains4 nmap -sT -Pn -T2 target` — DNS + TCP through the tunnel.
4. `curl --proxy socks5h://127.0.0.1:%d https://ifconfig.me` — leak check.
5. `python scrape_template.py` — proxy-rotating scraper.

Cleanup: `python tools/opsec.py --clean`.
""" % (port, port)
    (OPS / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    print("[OK] generated:", OPS)
    for name in ("proxychains.conf", "ssh-tunnel.sh", "opsec.env",
                 "scrape_template.py", "README.md"):
        print("     ", OPS / name)
    return 0


def clean():
    targets = [OPS, TMP_WIN]
    if TMP_NIX:
        targets.append(TMP_NIX)
    for p in targets:
        try:
            if p.is_dir():
                shutil.rmtree(p)
                print("[OK] removed", p)
        except Exception as e:
            print("[!]", p, type(e).__name__, e)
    print("[i] shell history is outside this project; clear it manually if needed:")
    print("    rm -f ~/.bash_history ~/.zsh_history; unset HISTFILE")
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--generate", action="store_true")
    ap.add_argument("--vps", default="VPS_IP")
    ap.add_argument("--user", default="ops")
    ap.add_argument("--port", type=int, default=1080)
    ap.add_argument("--clean", action="store_true")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()
    if a.clean:
        return clean()
    if a.generate:
        return generate(a.vps, a.user, a.port)
    rep = check()
    if a.json:
        print(json.dumps(rep, ensure_ascii=False, indent=1))
    else:
        for r in rep["rows"]:
            print("  [%-4s] %-14s %s" % (r["state"], r["name"], r["detail"]))
        print("opsec:", "OK" if rep["ok"] else "WARN " + ",".join(rep["warn"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())