# RESUME playbook

What the RESUME chat does when you paste a job link (or say "build for <link>"). It builds one tailored resume, cover letter and form answers for one posting, using only facts from `profile.md`. It never applies for you.

## 1. Load state
- Read `CLAUDE.md`, `profile.md` (Skill reality and Pinned wording above all) and `config/rules.json` "platforms" > "resumes": one master resume per target track (for example web scraping / data acquisition, Python developer, AI engineer, data scientist).
- `python3 -I tools/recent_chats.py -H 24` to see what RUN and MAKE CHANGES did.

## 2. Is it worth building?
- `python3 -I tools/joblayers.py live <posting url>`: still open? `DUPLICATE?` means you already applied to or built this req. Stop and say so.
- Pick the folder name: `resume/builds/<Company>_<ReqID>/`.
- `python3 -I tools/joblayers.py jd <employer url> -o resume/builds/<Company>_<ReqID>/jd_source.md`. Prefer the employer's own page over a LinkedIn copy. Say plainly if the posting could not be read in full.
- Gates from `profile.md` (years, sponsorship, citizenship or clearance, start date). A failed gate ends the build: report the gate, add the role to "Dead on a gate" through `handoff/changes_queue.md`.

## 3. Pick the track, then check that master resume against the posting
- Pick the track from the posting's title and duties, using each track's "signals". Then run `match` against every track's master and compare coverage:
  `python3 -I tools/joblayers.py match resume/<track master> resume/builds/<Company>_<ReqID>/jd_source.md`
- Say which track you picked and why in one line (e.g. "AI engineer: 60% of duties are LLM and RAG work; coverage ai 58%, python 41%, scraping 22%"). Hybrid postings (a scraping role that feeds an LLM pipeline) start from the closest master and borrow real bullets from the others.
- Save the chosen track's report: `... match resume/<track master> ... -o resume/builds/<Company>_<ReqID>/match_before.md`
- Read the posting in full as well. Coverage counts words; fit comes from the duties.
- Score fit with the rubric in `profile.md` and say the score before writing anything.
- Show me the "Ask me first" list and wait for my answers. A "yes" from me is a new fact: queue it for `profile.md` Skill reality in `handoff/changes_queue.md` (MAKE CHANGES applies it everywhere).

## 4. Build
In `resume/builds/<Company>_<ReqID>/`:
- `resume.json` and `resume.docx` (copy the track's `resume/src/master_<track>.json`, edit it, then `node tools/resume_docx.js resume/builds/<Company>_<ReqID>/resume.json resume/builds/<Company>_<ReqID>/resume.docx`): reorder and reword real bullets toward the posting's duties and terms. Use the posting's own words for skills I really have. Never add a "Does not have" item, a tool not in Skill reality, a title I never held or a number I did not give.
- `cover_letter.md` if the posting asks for one: short, specific to the company, no AI-writing tells.
- `answers.md`: form answers (work authorization exactly as in `profile.md`, salary, start date, "why us").
- `notes.md`: track, fit score, odds, what changed versus the master and why.

## 5. Check before handing over
- `python3 -I tools/joblayers.py match resume/builds/<Company>_<ReqID>/resume.docx resume/builds/<Company>_<ReqID>/jd_source.md -o resume/builds/<Company>_<ReqID>/match_after.md`: coverage up, no FAIL, nothing under "Real gaps" added.
- `python3 -I tools/joblayers.py lint resume/builds/<Company>_<ReqID>/*.md` (and the .docx): no FAIL.
- Report: fit score, coverage before and after, the honest gaps, files built, the apply link.

## 6. After I apply
When I say "applied", add a line to `resume/outcomes.csv` (`date,company,req,title,url,status`) and queue the ACTIVE tracker line for `profile.md` in `handoff/changes_queue.md`.

## When a bullet is better than the master
If a reworded bullet is truer or stronger than the master resume's, do not edit the master here. Queue it in `handoff/changes_queue.md` so MAKE CHANGES updates the master resume, LinkedIn, GitHub and the portfolio together.
