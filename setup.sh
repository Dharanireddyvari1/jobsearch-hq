#!/usr/bin/env bash
# One-time setup for jobsearch-hq on your own computer. Safe to run again: it never overwrites your files.
set -euo pipefail
cd "$(dirname "$0")"

say() { printf '%s\n' "$*"; }
copy_once() {  # copy a template only if your own file does not exist yet
  if [ -e "$2" ]; then say "keep    $2 (already yours)"; else cp "$1" "$2"; say "created $2 from $1"; fi
}

say "== checks"
command -v python3 >/dev/null || { say "python3 is missing: install Python 3.9 or newer"; exit 1; }
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)' || { say "python3 is older than 3.9"; exit 1; }
say "ok      $(python3 --version)"
command -v curl >/dev/null && say "ok      curl" || say "warn    curl missing: H-1B lookups will not work"
command -v git  >/dev/null && say "ok      git"  || say "warn    git missing: GitHub and portfolio sync will not work"
command -v gh   >/dev/null && say "ok      gh"   || say "info    gh (GitHub CLI) not found: optional, used for repo descriptions"
command -v claude >/dev/null && say "ok      claude (Claude Code CLI)" || say "info    Claude Code CLI not found: use the desktop app, or install from https://claude.com/claude-code"

say "== your private files (all in .gitignore)"
copy_once CLAUDE.example.md CLAUDE.md
copy_once profile.example.md profile.md
copy_once config/rules.example.json config/rules.json
mkdir -p resume/builds runs/board_scans handoff data
[ -e resume/outcomes.csv ] || { echo "date,company,req,title,url,status" > resume/outcomes.csv; say "created resume/outcomes.csv"; }
[ -e handoff/changes_queue.md ] || { printf '# Changes queue\n\nItems for MAKE CHANGES (format: docs/CHANGES.md).\n' > handoff/changes_queue.md; say "created handoff/changes_queue.md"; }
[ -e handoff/changes_log.md ] || { printf '# Changes log\n\n' > handoff/changes_log.md; say "created handoff/changes_log.md"; }

say "== tool check"
python3 -I tools/joblayers.py -h >/dev/null && say "ok      tools/joblayers.py"
python3 -c 'import json; json.load(open("config/rules.json"))' && say "ok      config/rules.json is valid JSON"
for f in profile.md CLAUDE.md config/rules.json resume/outcomes.csv; do
  git check-ignore -q "$f" 2>/dev/null || { say "WARN    $f is NOT ignored by git: do not commit it"; continue; }
done
say "ok      private files are ignored by git"

say ""
say "Next:"
say "  1. Put your master resume in resume/ (e.g. resume/master.docx) and set its path in config/rules.json \"platforms\"."
say "  2. Fill in profile.md (Skill reality!), CLAUDE.md and config/rules.json, or open Claude Code here and say \"help me fill in my profile from my resume\"."
say "  3. Open Claude Code in this folder and use /resume <job link>, /match <job link>, /changes, or /run."
