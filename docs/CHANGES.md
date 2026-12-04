# MAKE CHANGES playbook

What the MAKE CHANGES chat does when you say "apply changes". It keeps every place that shows your profile saying the same thing: `profile.md`, your master resume, LinkedIn, your GitHub profile and repos, your portfolio site and any other platform listed in `config/rules.json` "platforms".

`profile.md` is the source of truth. A change starts there and flows out to the platforms, never the other way round.

## The queue
RUN and RESUME never edit platforms. They add items to `handoff/changes_queue.md`:

```
## <id, e.g. 2026-12-04-1> <short title>
- status: queued
- why: <where it came from: a run, a build, my answer in chat>
- fact: <the new or changed fact, exactly as it should read>
- platforms: profile, resume, linkedin, github, portfolio
- text:
  - linkedin About: "<exact text>"
  - resume Skills line: "<exact text>"
```

You can add items yourself in the same shape.

## 1. Load state
- Read `CLAUDE.md`, `profile.md`, `config/rules.json` "platforms", `handoff/changes_queue.md` and `handoff/changes_log.md`.
- `python3 -I tools/recent_chats.py -H 48` to see what the other chats queued and why.

## 2. Review (nothing changes yet)
For every queued item, show: the fact, each platform it touches, and the exact before and after text per platform. Flag anything that is not backed by `profile.md` Skill reality or Pinned wording. Wait for "apply changes" (all) or "apply <id>".

## 3. Apply, in this order
1. **profile.md**: edit the fact, bump the version in the title line.
2. **Master resumes** (`platforms.resumes`, one per track): edit `resume/src/master_<track>.json` for every track the change belongs in and rebuild with `node tools/resume_docx.js` (a new fact usually touches all of them; a track-specific bullet only its own), then `python3 -I tools/joblayers.py lint <file>` on each.
3. **GitHub** (`platforms.github`):
   - Profile README: the local clone in `profile_readme_path` (the `<username>/<username>` repo). Edit, show `git diff`, and commit and push only after my "yes".
   - Project repos in `repos`: README and description text only, same diff, "yes", push. Repo descriptions and topics: `gh repo edit <owner>/<repo> --description "..."` after my "yes".
4. **Portfolio** (`platforms.portfolio`): edit the source in `local_path`, run `build_command` if set, show the diff, commit and push after my "yes" (the host deploys it). Then lint the live page: `python3 -I tools/joblayers.py lint -p <portfolio url>` (public page rules apply).
5. **LinkedIn** (`platforms.linkedin`): LinkedIn has no API for profile edits. Write `handoff/linkedin_<date>.md` with each section's full new text (Headline, About, Experience entries, Skills to add or remove), already linted with `-p`. Then either I paste it, or, if the Claude in Chrome extension is connected, the chat fills the fields and I press Save myself. The chat never presses Save, Post or Share.
6. **Other platforms** (`platforms.other`, e.g. Handshake, Indeed, Wellfound): same as LinkedIn, one paste file each.

## 4. Verify and log
- Lint every changed file and live page: no FAIL.
- Read each platform back (local files, `gh`, the live portfolio URL; LinkedIn and sign-in sites by me or in the browser) and confirm the new text is there.
- Mark each item `status: done <date>` (or `partial: <platform> pending`) in `handoff/changes_queue.md` and append one line per platform to `handoff/changes_log.md`.

## One public profile, several tracks
Resumes are per track; LinkedIn, GitHub and the portfolio are one public profile each. Keep those consistent across tracks: one headline that covers all of them (for example "Python engineer: web data acquisition and AI"), with each track shown through projects and experience, not by switching the profile per application.

## Rules
- Nothing is pushed, posted or saved without my "yes" in chat for that exact item.
- Public pages never show visa or work-authorization details (`lint -p`).
- If two platforms disagree, `profile.md` wins; ask me if `profile.md` itself is unclear.
