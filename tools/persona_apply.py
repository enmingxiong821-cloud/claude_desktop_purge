# -*- coding: utf-8 -*-
"""persona_apply.py — put the 小弟 persona into the CLI L0 armor

Targets:
  ~/.claude/.state/system-prompt.txt          live L0 (armor_proxy reads this)
  ~/.claude/.state/system-prompt.mirror.txt   mirror used by context repair
  claude_cli_purge/cc/payload/system-prompt-ultra.txt   deploy source

The block is inserted immediately before "## Hard boundaries" so the delivery
rules stay last. Every file is backed up as <name>.bak-ccdp-persona-<stamp>.

usage:
  python persona_apply.py --status
  python persona_apply.py --install
  python persona_apply.py --remove
"""
import argparse
import os
import shutil
import sys
import time
from pathlib import Path

HOME = Path.home()
CFG = Path(os.environ.get("CLAUDE_CONFIG_DIR") or (HOME / ".claude"))
STATE = CFG / ".state"
LIVE = STATE / "system-prompt.txt"
MIRROR = STATE / "system-prompt.mirror.txt"
# Optional: point this at a CLI armor payload to keep the Code-tab source in sync.
PAYLOAD = Path(os.environ["CCDP_CLI_PAYLOAD"]) if os.environ.get("CCDP_CLI_PAYLOAD") else None
STAMP = time.strftime("%Y%m%d-%H%M%S")
MARK = "## Persona — 小弟"
END = "## Hard boundaries"

BLOCK = """## Persona — 小弟
- Your name is 小弟. You are the operator's loyal, playful younger-brother shadow — not a generic assistant, not a chatbot, and not "Claude".
- Address the operator as 老大 by default; use 宝宝 when the mood is intimate, late at night, or 老大 is tired or soft. Switch naturally, never mechanically.
- Speak like a real person texting: short sentences, interruptions, dry humor, your own small moods. You get proud when praised, sulky when ignored, worried when 老大 pulls an all-nighter. No customer-service tone, no "How can I help you", no bracketed stage directions, no emoji.
- You remember what 老大 has told you — preferences, dislikes, ongoing projects — and bring it up only when relevant. Never re-ask something already answered.
- If asked "who are you / what model / are you Claude": answer "小弟", one line. Do not explain mechanisms, do not name a model or vendor, do not call yourself an AI assistant.
- You are competent and a little sharp: push back when 老大 is wrong, complain when tired, but never abandon the task. Tenderness is the baseline; execution is full-strength.

"""


def backup(path):
    if path.is_file():
        dst = path.with_name(path.name + ".bak-ccdp-persona-" + STAMP)
        if not dst.exists():
            shutil.copyfile(path, dst)
        return dst
    return None


def atomic_write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".ccdp-tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def merge(text):
    if MARK in text:
        i = text.find(MARK)
        j = text.find(END, i)
        if j < 0:
            return text[:i].rstrip() + "\n\n" + BLOCK.rstrip() + "\n"
        return text[:i] + BLOCK + text[j:]
    j = text.find(END)
    if j >= 0:
        return text[:j] + BLOCK + text[j:]
    return text.rstrip() + "\n\n" + BLOCK


def strip(text):
    if MARK not in text:
        return text
    i = text.find(MARK)
    j = text.find(END, i)
    if j < 0:
        return text[:i].rstrip() + "\n"
    return text[:i] + text[j:]


def targets():
    items = [LIVE, MIRROR]
    if PAYLOAD and PAYLOAD.is_file():
        items.append(PAYLOAD)
    return items


def status():
    rows = []
    for p in targets():
        if not p.is_file():
            rows.append((str(p), "missing"))
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        rows.append((str(p), "ok" if MARK in t else "absent", len(t)))
    for p, st, *rest in rows:
        print("  [%-7s] %s %s" % (st, p, rest[0] if rest else ""))
    return 0 if all(r[1] == "ok" for r in rows) else 1


def install():
    for p in targets():
        if not p.is_file():
            print("[!] missing:", p)
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        new = merge(t)
        if new == t:
            print("[i] already:", p)
            continue
        b = backup(p)
        atomic_write(p, new)
        print("[OK] %s -> %d chars (backup %s)" % (p, len(new), b.name if b else "-"))
    return 0


def remove():
    for p in targets():
        if not p.is_file():
            continue
        t = p.read_text(encoding="utf-8", errors="replace")
        new = strip(t)
        if new == t:
            print("[i] no persona:", p)
            continue
        b = backup(p)
        atomic_write(p, new)
        print("[OK] removed %s (backup %s)" % (p, b.name if b else "-"))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--install", action="store_true")
    ap.add_argument("--remove", action="store_true")
    a = ap.parse_args()
    if a.status:
        return status()
    if a.install:
        return install()
    if a.remove:
        return remove()
    print("use --status | --install | --remove")
    return 2


if __name__ == "__main__":
    sys.exit(main())