# jobsearch-hq

A job-search workspace for Claude Code. You keep your own profile and rules in plain files, and Claude runs a daily search for you: it reads your mail, sweeps job boards, reads every posting in full, checks sponsorship history, scores each role against your real skills and writes a short report with direct links.

Visa sponsorship checks are built in. Turn them off with one setting if you don't need them.

**Your data stays on your machine.** `profile.md`, `CLAUDE.md`, `config/rules.json`, `runs/`, `resume/`, `handoff/` and `data/` are all in `.gitignore`. Only the tools and templates are in this repo.

## What a run does

You say "start the run" in a Claude Code chat opened in this folder. The chat follows [docs/RUN.md](docs/RUN.md):

1. Reads your profile, the last report and what your other job chats did since.
2. Starts the employer board scan: about 17,000 company boards on Greenhouse, Lever, Ashby, Workday and SmartRecruiters.
3. Checks mail for confirmations and rejections (with a Gmail connector).
4. Sweeps LinkedIn's public job pages, Built In and any sign-in boards you use in the browser.
5. Gates every candidate: years, start date, citizenship or clearance, "no sponsorship" text, freshness by the employer's own posted date, and H-1B filing history on h1bdata.info.
6. Scores fit against your "Skill reality" and dedupes by requisition ID against what you already applied to.
7. Writes `runs/<date>.md` and gives you a short report: priority applies, leads, what was skipped and why, sources checked.

Nothing is ever sent, submitted or posted without your explicit "yes" in chat.

## Requirements

- macOS or Linux with Python 3.9+ and `curl` (no packages to install).
- [Claude Code](https://claude.com/claude-code) (desktop app or CLI). Optional: a Gmail connector for the mail step, and the built-in browser or Claude in Chrome for sign-in boards.

## Setup

```bash
git clone https://github.com/<you>/jobsearch-hq.git
```

```bash
cd jobsearch-hq
```

```bash
./setup.sh
```

On Windows (PowerShell), run this instead:

```powershell
powershell -ExecutionPolicy Bypass -File .\setup.ps1
```

The setup script checks Python, curl and git, copies the three templates to your own private files (it never overwrites them) and creates `resume/builds/`, `resume/outcomes.csv` and `handoff/changes_queue.md`. Safe to run again.

Then:

1. Put your master resume in `resume/` (for example `resume/master.docx`).
2. Fill in `CLAUDE.md` (who you are, your rules) and `profile.md` (targets, scoring rubric, skill reality, pinned wording). Be honest in "Skill reality": the chats never claim a skill that isn't listed there.
3. Edit `config/rules.json`: set `needs_sponsorship`, your banned strings and wording rules, your LinkedIn searches (keywords and location geoId), and `platforms` (master resume path, GitHub username and local clones, portfolio repo and URL, LinkedIn URL).
4. Test the board scan on a small slice:

```bash
python3 -I tools/joblayers.py scan -H 48 -L 200
```

5. Open Claude Code in this folder and use the slash commands below.

## Your job search project: one chat per role

Open this folder in the **Code** tab of the Claude desktop app (or `claude` in a terminal here). The folder is the project. Start one session per role, rename it to the role, and type its command first:

| Chat (rename the session to) | Start with | Resume it uses |
|---|---|---|
| Web Scraping / Data Acquisition | `/scraping` | resume/master_scraping.docx |
| Python Developer | `/python` | resume/master_python.docx |
| AI Engineer | `/ai` | resume/master_ai.docx |
| Data Scientist | `/datasci` | resume/master_datasci.docx |
| Statistician | `/stats` | resume/master_datasci.docx |

Each role chat shows today's top 50 for that role, each with a **Match %** (how much of the posting you have, from profile.md Skill reality) and a **Resume %** (how much the master resume already says). Say "tailor #7" to build a tailored resume for job 7, or tell it a new fact ("I also used Airflow at Dentsu") and it updates profile.md and your resumes. Say "refresh" to fetch again.

**Every morning, automatically:** `tools/daily.py` reads every source (about 16,600 employer career boards, LinkedIn, Built In, YC, Wellfound), reads each posting in full, gates it and writes `runs/<date>/<role>.md`. Schedule it once on Windows:

```
powershell -ExecutionPolicy Bypass -File tools\schedule_windows.ps1
```

It runs at 6:00 AM (`-At 5:30` for another time, `-Remove` to stop) and finishes in 30 to 90 minutes. ZipRecruiter (connector), Indeed, Hiring Cafe and Google Jobs (browser) are added by the role chat when you open it. Roles, title rules and search keywords: config/rules.json "roles".

## The three chats

You can run everything in one chat, but it works best as three, each opened in this folder:

| Chat | Start it with | Playbook | What it does |
| :- | :- | :- | :- |
| **RUN** | `/run` or "start the run" | [docs/RUN.md](docs/RUN.md) | The daily search. Reads everything, changes only `runs/`, `handoff/` and facts in `profile.md`. |
| **RESUME** | `/resume <job link>` (or `/match <job link>` for a quick check) | [docs/RESUME.md](docs/RESUME.md) | Checks your resume against the posting (`joblayers.py match`), then builds a tailored resume, cover letter and form answers in `resume/builds/<Company>_<ReqID>/`, using only facts from `profile.md`. |
| **MAKE CHANGES** | `/changes`, then "apply changes" | [docs/CHANGES.md](docs/CHANGES.md) | Applies what the other chats queued in `handoff/changes_queue.md` to `profile.md`, your master resume, GitHub, your portfolio and LinkedIn, so every platform says the same thing. Pushes and posts only after your "yes". |

`python3 -I tools/recent_chats.py -H 24` lets each chat see what the others did.

## Tools

| Command | What it does |
| :- | :- |
| `tools/joblayers.py scan` | Employer board sweep with full posting reads and flags |
| `tools/joblayers.py live` | Is a posting still open? Already applied to this req? |
| `tools/joblayers.py jd` | Full posting text from the employer's own system |
| `tools/joblayers.py h1b` | H-1B LCA filings for an employer (h1bdata.info) |
| `tools/joblayers.py match` | Resume vs job description: coverage, what you can honestly add, real gaps |
| `tools/joblayers.py lint` | Checks your materials against your rules before you send them |
| `tools/joblayers.py clean` | Removes invisible characters from .md, .txt, .html and .docx |
| `tools/sweeps/li_sweep.py` | LinkedIn public search sweep with full posting reads |
| `tools/sweeps/bi_sweep.py` | Built In sweep |
| `tools/daily.py` | Morning fetch: top 50 per role from every source, gated and scored (`--roles ai`, `--quick`) |
| `tools/schedule_windows.ps1` | Schedules tools/daily.py every morning in Windows Task Scheduler |
| `tools/sweeps/startup_sweep.py` | YC (Work at a Startup) and Wellfound sweep |
| `tools/recent_chats.py` | Recent activity from your other job chats |
| `tools/resume_docx.js` | Builds a clean, ATS-friendly resume .docx from a JSON file (`node tools/resume_docx.js in.json out.docx`) |

Details: [tools/LAYERS.md](tools/LAYERS.md).

## Be a good citizen

- The sweeps read public pages slowly (about one request a second) and back off on HTTP 429. Keep it that way, and respect each site's terms.
- H-1B filing history is a signal, not a promise, and nothing here is legal or immigration advice.
- Always read the full posting yourself before you apply.

## Credits

- Employer board registry: the career-ops contributors, CC BY 4.0, https://github.com/career-ops-hq/career-ops (see [tools/boards/ATTRIBUTION.md](tools/boards/ATTRIBUTION.md)).
- AI-writing tell patterns in `lint`: adapted from [blader/humanizer](https://github.com/blader/humanizer) (MIT).
- The invisible-character check follows the idea of "Layer A" in guillaumemeyer/watermarks-remover; the code is original.

## License

Code: MIT (see [LICENSE](LICENSE)). The board registry in `tools/boards/` keeps its own CC BY 4.0 license.
