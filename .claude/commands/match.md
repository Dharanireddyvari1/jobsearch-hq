---
description: Quick resume vs job description check (no build)
argument-hint: <posting url or file> [resume file]
---
Run `python3 -I tools/joblayers.py match <resume> <posting>` for: $ARGUMENTS
If no resume file was given, run it against every track master in config/rules.json "platforms" > "resumes", say which track fits this posting best and why, then report on that one. Read the posting in full as well, then give me: fit score by the profile.md rubric, coverage, what I can honestly add, what to ask me about, and the real gaps. Change no files.
