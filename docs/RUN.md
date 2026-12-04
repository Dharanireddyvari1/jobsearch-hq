# RUN playbook

What the RUN chat does when you say "start the run". RUN reads everything and changes nothing except files in `runs/` and `handoff/` (plus facts in `profile.md`, with a version bump).

## 1. Load state
- Read `CLAUDE.md`, `profile.md` and the newest file in `runs/`.
- `python3 -I tools/recent_chats.py -H 24` to see what the RESUME and MAKE CHANGES chats did since the last run (builds, applications, decisions). `profile.md` wins conflicts.

## 2. Start the employer board scan (background, about 10 minutes)
- `python3 -I tools/joblayers.py scan -H 24` on weekdays, `-H 48` on weekends.
- Check the "Boards read" line. If Workday shows many failures (HTTP 429), reread them later, slowly: `python3 -I tools/joblayers.py scan -H 30 -A workday -R -W 3`. Wait an hour or more after a 429 before retrying.

## 3. Mail
- With a Gmail connector: search mail since the last run. Log confirmations ("Thank you for applying") and rejections against the req number in `profile.md` ACTIVE. "Thanks for starting your application" is not a submission.
- Ignore whatever categories `CLAUDE.md` says to ignore (bank, card, medical, promotions).

## 4. Sweeps
- Fastest: `python3 -I tools/daily.py` does steps 2 and 4 for every role (boards, LinkedIn, Built In, YC, Wellfound) and writes runs/<date>/<role>.md, top 50 each, scored. Then add the connector and browser sources below.
- LinkedIn: `python3 -I tools/sweeps/li_sweep.py <seconds since last run> <scratch folder>`, then read `li_res.json`. It reads every new posting in full and flags years, sponsorship, citizenship and start-date text.
- Built In: `python3 -I tools/sweeps/bi_sweep.py 1 <scratch>/bi.md`.
- YC (Work at a Startup) and Wellfound: `python3 -I tools/sweeps/startup_sweep.py <scratch>/startup.md`. Public pages, no sign-in; keeps your titles, last 30 days, US only. YC's "US citizen/visa only" means "already authorized, no sponsorship": OPT holders can apply; note it.
- ZipRecruiter: with the ZipRecruiter connector, call `search_jobs` once per track keyword (remote, plus Denver / Fort Collins within 75 miles; junior and mid; last 14 days). Unconnected it returns 5 rows per call, so run several focused searches. Follow the redirect to the employer's page before scoring.
- Indeed, Hiring Cafe and Google Jobs block automated reads. Use them only in a browser you control (Claude in Chrome on your computer): search each track keyword, last 7 days, newest first, and copy the links into the candidate list. If no browser is available, list them under Sources checked as "browser needed".
- Sign-in boards (Handshake, Career Hound, and so on): in the browser, newest first. You sign in once; the chat never types passwords.
- Any state or company boards you listed in `profile.md` SOURCES.

## 5. Gate every candidate (before scoring)
- Read the full posting on the employer's own page when possible. Search the whole text for sponsor, visa, authoriz and citizen; the no-sponsorship line is usually the last sentence.
- Years required, start date (kill anything after your cutoff), current-enrollment or graduation-year requirements, citizenship or clearance.
- Freshness: use the employer's own posted date. Aggregators relist old reqs as "new" (a req posted 57 days earlier showed as posted today).
- Sponsorship history: `python3 -I tools/joblayers.py h1b "<employer>"`. Name matches are loose: read the filing names, and try the legal name, parent and subsidiaries ("The Depository Trust & Clearing Corporation", not "DTCC"). A similar name can be a different company.
- Dedupe by req ID: `python3 -I tools/joblayers.py live -f runs/<this run>.md` prints `DUPLICATE?` when a req, LinkedIn ID or employer already appears in `profile.md`, `resume/outcomes.csv` or `resume/builds/`.

## 6. Score
- Use the rubric in `profile.md`. Score fit from the full posting, then state the odds separately.
- **OPT runway tier** (optional): 0 H-1B filings is not an automatic skip when fit is 72+, the posting is clean, the job is W-2, 20+ hours and related to your degree, and the employer is enrolled in E-Verify. At most 2 per run, below roles with H-1B history.
- E-Verify check: open https://www.e-verify.gov/e-verify-employer-search, set Date Enrolled to the last 30 years, type the legal name in Business Name and press Enter. Read the rows' Account Status: "Terminated" does not count.

## 7. Me-audit
Before writing the report, recheck: every priority read in full on the employer's page, the posted date is the employer's, the H-1B entity is the right company, no duplicate req, and every link still opens (a LinkedIn copy can close while the employer's page is still open: link the employer's page).

## 8. Write `runs/<date>.md` and report
Sections: Bottom line · Priority applies · [OPT runway] · Other leads · Skipped (highlights) · Mail · Sources checked (every source, including "0 applicable" and "sign-in needed") · Me-audit · Changes queued · Watch list.

Then lint it: `python3 -I tools/joblayers.py lint runs/<date>.md` must show no FAIL.

If there is no priority apply, the run is mail only.
