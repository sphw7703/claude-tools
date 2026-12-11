#!/usr/bin/env python3
"""Write the leader/worker reporting rule into a project's CLAUDE.md.

    org.py rules <CLAUDE.md> --leader <session-id> [--done WORD]
    org.py doctor

The rule sits between two markers, so a rerun replaces it instead of adding a second copy.
Prints JSON; exit 0 on success, 1 on bad input.
"""
import argparse
import json
import re
import sys
from pathlib import Path

BEGIN = "<!-- session-org:begin -->"
END = "<!-- session-org:end -->"

TEMPLATE = """{begin}
## Leader and worker sessions
- Leader session: `{leader}`. It takes the user's instructions and hands each one to the worker session that owns that area.
- Every other session is a worker. When a worker finishes a task:
  1. It sends its full report to the leader with `SendMessage` (`to`: the leader id above): files changed, test results, what was not checked.
  2. Its own last reply in its session (wrap-up recap included) is the single word `{done}`.
- The leader is exempt: it reports results to the user in full.
{end}"""

ID = re.compile(r"^[A-Za-z0-9_-]{6,80}$")


def block(leader, done):
    return TEMPLATE.format(begin=BEGIN, end=END, leader=leader, done=done)


def apply(text, leader, done):
    """Return text with the rule block inserted or replaced, keeping the file's line endings."""
    nl = "\r\n" if "\r\n" in text else "\n"
    new = block(leader, done).replace("\n", nl)
    pat = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.S)
    if pat.search(text):
        return pat.sub(lambda _: new, text, count=1), "replaced"
    sep = "" if not text or text.endswith(nl * 2) else (nl if text.endswith(nl) else nl + nl)
    return text + sep + new + nl, "added"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("rules")
    r.add_argument("path")
    r.add_argument("--leader", required=True)
    r.add_argument("--done", default="Done")
    sub.add_parser("doctor")
    a = ap.parse_args(argv)

    if a.cmd == "doctor":
        print(json.dumps({"ok": True, "python": sys.version.split()[0]}))
        return 0
    if not ID.match(a.leader):
        print(json.dumps({"ok": False, "error": "leader id looks wrong"}))
        return 1
    p = Path(a.path)
    old = p.read_text(encoding="utf-8") if p.exists() else ""
    new, action = apply(old, a.leader, a.done.strip() or "Done")
    p.write_bytes(new.encode("utf-8"))
    print(json.dumps({"ok": True, "path": str(p), "action": action}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
