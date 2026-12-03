#!/usr/bin/env python3
"""Show recent activity from your other job-search chats on this Mac.

Reads the local Claude desktop task logs and the Claude Code session logs for this
project folder, so one chat (RUN, RESUME, MAKE CHANGES) can see what the others did. Cloud chats on claude.ai are
not stored on this Mac, so they are not covered here.

Usage:
  python3 -I tools/recent_chats.py               # last 24 hours, all chats
  python3 -I tools/recent_chats.py -H 72         # wider window
  python3 -I tools/recent_chats.py -o RESUME -n 50
  python3 -I tools/recent_chats.py -x ce05be5a   # skip a session id prefix (your own)
"""
import argparse
import re
import glob
import json
import os
from datetime import datetime, timedelta, timezone

HOME = os.path.expanduser("~")
LOCAL_TASKS = os.path.join(HOME, "Library/Application Support/Claude/local-agent-mode-sessions")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CODE_LOGS = os.path.join(HOME, ".claude/projects", re.sub(r"[^A-Za-z0-9]", "-", ROOT))

# Optional names for local desktop tasks: config/rules.json "chat_names", e.g. {"local_fc23baeb": "JOBS (local task)"}.
try:
    with open(os.path.join(ROOT, "config", "rules.json")) as _f:
        NAMES = json.load(_f).get("chat_names", {})
except Exception:
    NAMES = {}


def parse_ts(value):
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    except ValueError:
        return None


def message_text(event):
    msg = event.get("message")
    content = msg.get("content") if isinstance(msg, dict) else None
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [c.get("text", "") for c in content if isinstance(c, dict) and c.get("type") == "text"]
        return " ".join(p for p in parts if p)
    return ""


def read_log(path, since):
    rows, last, first_user = [], None, None
    with open(path, encoding="utf-8", errors="ignore") as fh:
        for line in fh:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            kind = event.get("type")
            ts = parse_ts(event.get("timestamp"))
            if ts:
                last = ts
            if kind not in ("user", "assistant"):
                continue
            text = message_text(event).strip()
            if not text or text.startswith("<"):
                continue
            if kind == "user" and first_user is None:
                first_user = text
            if ts and ts >= since:
                rows.append((ts, kind, text))
    return rows, last, first_user


def sources(exclude):
    for path in glob.glob(os.path.join(LOCAL_TASKS, "*", "*", "local_*", "audit.jsonl")):
        sid = os.path.basename(os.path.dirname(path))
        yield sid, path, "local task"
    for path in glob.glob(os.path.join(CODE_LOGS, "*.jsonl")):
        sid = os.path.basename(path)[:-6]
        if exclude and sid.startswith(exclude):
            continue
        yield sid, path, "Code session"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("-H", "--hours", type=float, default=24)
    ap.add_argument("-n", "--last", type=int, default=25, help="max messages shown per chat")
    ap.add_argument("-c", "--chars", type=int, default=400, help="max characters per message")
    ap.add_argument("-o", "--only", default="", help="substring of a chat name or id")
    ap.add_argument("-x", "--exclude", default="", help="session id prefix to skip (your own session)")
    args = ap.parse_args()
    since = datetime.now(timezone.utc) - timedelta(hours=args.hours)

    found = []
    for sid, path, kind in sources(args.exclude):
        rows, last, first_user = read_log(path, since)
        name = NAMES.get(sid[:14]) or f"{kind}: {(first_user or '(no text)')[:60]}"
        if args.only and args.only.lower() not in (name + sid).lower():
            continue
        found.append((last or datetime.min.replace(tzinfo=timezone.utc), sid, name, rows))

    for last, sid, name, rows in sorted(found, reverse=True):
        if not rows:
            continue
        print(f"\n=== {name} [{sid[:14]}] last active {last:%Y-%m-%d %H:%M} UTC, {len(rows)} messages in window")
        for ts, kind, text in rows[-args.last:]:
            who = "YOU" if kind == "user" else "CLAUDE"
            text = " ".join(text.split())
            print(f"  {ts:%m-%d %H:%M} {who}: {text[:args.chars]}")
    quiet = [n for l, s, n, r in found if not r]
    if quiet:
        print(f"\n(no activity in the last {args.hours:g} h: {len(quiet)} other chats)")


if __name__ == "__main__":
    main()
