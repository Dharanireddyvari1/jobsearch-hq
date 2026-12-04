#!/usr/bin/env python3
"""Morning fetch: up to 50 best-matching jobs for each of your roles, from every source.

    python3 -I tools/daily.py                      # all roles, full run (30 to 90 minutes, mostly employer boards)
    python3 -I tools/daily.py --roles ai,python    # only some roles
    python3 -I tools/daily.py --quick              # skip the employer board scan (about 10 minutes)

Sources: employer career boards (Greenhouse, Lever, Ashby, Workday, SmartRecruiters; ~16,600 boards),
LinkedIn (public guest pages), Built In, YC Work at a Startup and Wellfound. ZipRecruiter, Indeed,
Hiring Cafe and Google Jobs need the role chat (connector or browser); see .claude/commands/<role>.md.

Every posting is read in full, then gated (says no sponsorship, citizenship or clearance, too many years,
outside the US, older than 30 days) and scored against your profile:
  Match %  = how much of what the posting asks for you have (profile.md Skill reality, required terms weigh most),
             minus 6 points per year asked above 3.
  Resume % = how much of it the role's master resume already says (the gap a tailored resume closes).
Writes runs/<date>/<role>.md (top 50 per role), runs/<date>/<role>.json and runs/<date>/index.md.
Roles come from config/rules.json "roles" (falls back to config/rules.example.json).
"""
import argparse
import json
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
HQ = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "sweeps"))
import joblayers as jl  # noqa: E402
import mix  # noqa: E402

CACHE = os.path.join(HQ, "data", "posting_cache.json")
MAX_AGE_DAYS = 30


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def load_roles():
    roles = jl.RULES.get("roles")
    if not roles:
        try:
            roles = json.load(open(os.path.join(HQ, "config", "rules.example.json"), encoding="utf-8")).get("roles")
        except Exception:
            roles = None
    if not roles:
        sys.exit("No roles: add a \"roles\" list to config/rules.json (see config/rules.example.json).")
    out = []
    for r in roles:
        r = dict(r)
        r["rx_in"] = re.compile(r["title_include"], re.I)
        r["rx_out"] = re.compile(r["title_exclude"], re.I) if r.get("title_exclude") else None
        out.append(r)
    return out


def role_of(title, roles):
    """Roles whose title rules this title passes (the global title_exclude applies to all)."""
    if jl.TITLE_OUT.search(title or ""):
        return []
    return [r["key"] for r in roles if r["rx_in"].search(title or "") and not (r["rx_out"] and r["rx_out"].search(title))]


def resume_text(role):
    for path in [role.get("resume"), "resume/master_%s.docx" % role.get("resume_track", role["key"]),
                 "resume/src/master_%s.json" % role.get("resume_track", role["key"])]:
        if path and os.path.exists(os.path.join(HQ, path)):
            p = os.path.join(HQ, path)
            if p.endswith(".json"):
                return json.dumps(json.load(open(p, encoding="utf-8")))
            return jl.doc_text(p)
    log("  no resume found for role %s; Resume %% will be 0" % role["key"])
    return ""


# ----------------------------------------------------------------------------- sources

def from_boards(roles, hours):
    log("employer boards: reading (Workday is slow on purpose to avoid rate limits)")
    a = argparse.Namespace(ats="greenhouse,lever,ashby,workday,smartrecruiters", hours=hours, only=None, retry=False,
                           full=False, limit=0, workers=0)
    found, stats, skipped = jl.read_boards(a)
    out = []
    for p in found:
        keys = role_of(p["title"], roles)
        if not keys or jl.BAD_CO.search(p["company"]):
            continue
        us = jl.us_status(p["loc"], *p["locs"])
        if p["ats"] == "smartrecruiters" and p["extra"].get("country"):
            us = "us" if p["extra"]["country"].lower() == "us" else "no"
        if us == "no":
            continue
        out.append({"src": "Company site", "title": p["title"], "company": p["company"], "loc": p["loc"],
                    "posted": p["posted"].strftime("%Y-%m-%d") if p.get("posted") else "", "url": p["url"],
                    "roles": keys, "_board": p, "req": str(p["extra"].get("req") or "")})
    log("employer boards: %d postings in window, %d with your titles" % (len(found), len(out)))
    return out, stats


def board_text(c):
    text, locs = jl.posting_text(c["_board"])
    p = c["_board"]
    if p["ats"] == "workday" and locs and locs[0] and "united states" not in locs[0].lower():
        return None
    c["req"] = c["req"] or str(p["extra"].get("req") or "")
    return text


def from_linkedin(roles, seconds, pages):
    out, seen = [], set()
    for r in roles:
        for kw in r.get("searches", []):
            for start in range(0, pages * 10, 10):
                url = ("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords=%s&geoId=103644278"
                       "&f_E=2%%2C3%%2C4&f_TPR=r%d&start=%d" % (jl.urllib.parse.quote(kw), seconds, start))
                s, b = jl.http(url, accept="text/html", tries=2, timeout=25)
                time.sleep(1.2)
                if s != 200:
                    break
                lis = re.split(r"<li>", b.decode("utf-8", "replace"))[1:]
                got = 0
                for li in lis:
                    m = re.search(r"jobPosting:(\d+)", li)
                    if not m:
                        continue
                    got += 1
                    if m.group(1) in seen:
                        continue
                    seen.add(m.group(1))
                    g = lambda rx: jl.html_text((re.search(rx, li, re.S) or [None, ""])[1])
                    title, comp = g(r'base-search-card__title[^>]*>(.*?)</h3>'), g(r'base-search-card__subtitle[^>]*>(.*?)</h4>')
                    keys = role_of(title, roles)
                    if not keys or jl.BAD_CO.search(comp) or LURE.search(comp):
                        continue
                    dt = (re.search(r'datetime="([\d-]+)"', li) or [None, ""])[1]
                    out.append({"src": "LinkedIn", "title": title, "company": comp,
                                "loc": g(r'job-search-card__location[^>]*>(.*?)</span>'), "posted": dt,
                                "url": "https://www.linkedin.com/jobs/view/%s/" % m.group(1), "roles": keys, "req": m.group(1)})
                if got < 5:
                    break
        log("linkedin: %s searched, %d with your titles so far" % (r["key"], len(out)))
    return out


def from_builtin(roles, days):
    out, seen = [], set()
    for r in roles:
        for kw in r.get("searches", []):
            for page in (1, 2, 3):
                s, b = jl.http("https://builtin.com/jobs?search=%s&daysSinceUpdated=%d&page=%d"
                               % (jl.urllib.parse.quote_plus(kw), days, page), accept="text/html")
                time.sleep(0.6)
                if s != 200:
                    break
                blocks = re.split(r'data-id="job-card"', b.decode("utf-8", "replace"))[1:]
                for bl in blocks:
                    href = re.search(r'href="(/job/[^"]+/(\d+))"', bl)
                    if not href or href.group(2) in seen:
                        continue
                    seen.add(href.group(2))
                    title = jl.html_text((re.search(r'data-id="job-card-title"[^>]*>(.*?)</a>', bl, re.S) or [None, ""])[1])
                    comp = jl.html_text((re.search(r'data-id="company-title"[^>]*>(.*?)</a>', bl, re.S) or [None, ""])[1])
                    keys = role_of(title, roles)
                    if keys and not jl.BAD_CO.search(comp):
                        out.append({"src": "Built In", "title": title, "company": comp, "loc": "", "posted": "",
                                    "url": "https://builtin.com" + href.group(1), "roles": keys, "req": href.group(2)})
                if len(blocks) < 20:
                    break
    log("built in: %d with your titles" % len(out))
    return out


def from_startups(roles):
    import startup_sweep as ss
    out = []
    pages = jl.RULES.get("startup_pages") or ss.DEFAULT_PAGES
    for p in pages:
        try:
            body = ss.get(p)
        except Exception:
            continue
        for j in (ss.yc(body) if "ycombinator.com" in p else ss.wellfound(body)):
            keys = role_of(j["title"], roles)
            if not keys or ss.age_days(j["age"]) > MAX_AGE_DAYS:
                continue
            if ss.NON_US.search(j["loc"]) and not re.search(r"United States|\bUS\b|, [A-Z]{2}\b", j["loc"]):
                continue
            out.append({"src": j["src"], "title": j["title"], "company": j["company"], "loc": j["loc"],
                        "posted": j["age"] + " ago", "url": j["url"], "roles": keys, "req": "", "visa": j["visa"],
                        "pay_hint": j["pay"]})
        time.sleep(1.5)
    log("yc + wellfound: %d with your titles" % len(out))
    return out


LURE = re.compile(r"jobot|cybercoders|robert half|insight global|teksystems|randstad|adecco|kforce|apex systems|"
                  r"jobs via dice|lensa|actalent|aerotek|collabera|revature|smoothstack|synergisticit|fdm group|jobright|"
                  r"dataannotation|outlier|mercor|alignerr|turing|micro1|braintrust", re.I)


# ----------------------------------------------------------------------------- main

def key_of(c):
    return (jl.norm(c["company"]), jl.norm(re.sub(r"\(.*?\)|-.*$", "", c["title"])))


def gate_score(c, resumes, max_years):
    """Gate one posting (needs c["text"]) and score it for each of its roles that is in resumes.
    Returns (reason it was dropped or None, {role key: row})."""
    m = c.get("meta") or {}
    c["loc"] = c.get("loc") or m.get("location") or ""
    c["company"] = c.get("company") or m.get("company") or ""
    c["posted"] = c.get("posted") or (m.get("posted") or "")[:16]
    if m.get("applicants"):
        c["applicants"] = m["applicants"]
    why = c.get("drop")
    t = c.get("text") or ""
    an = jl.analyze(t)
    if not why and len(t) < 400:
        why = "posting text could not be read"
    if not why and an["sponsor_no"] and jl.NEEDS_SPONSOR:
        why = "says no sponsorship"
    if not why and (an["citizen"] or re.search(r"citizen only|citizens only", c.get("visa", ""), re.I)):
        why = "citizenship, clearance or export control"
    if not why and an["years_min"] is not None and an["years_min"] >= max_years:
        why = "%d+ years" % an["years_min"]
    if not why and jl.us_status(c["loc"]) == "no":
        why = "outside the US"
    if not why and too_old(c["posted"]):
        why = "older than %d days" % MAX_AGE_DAYS
    if why:
        return why, {}
    out = {}
    for k in c["roles"]:
        if k not in resumes:
            continue
        f = jl.fit_score(resumes[k], t)
        out[k] = dict(c, fit=f["fit"], resume=f["resume"], a=an,
                      add=[r[2] for r in f["rows"] if not r[4] and r[5] in ("strong", "working") and r[2].lower() not in jl.SOFT_TERMS][:4],
                      gaps=[r[2] for r in f["rows"] if not r[4] and (r[5] == "does not have" or (r[5] == "unlisted" and r[2].lower() not in jl.SOFT_TERMS)) and r[0] >= 2][:4])
    return None, out


def too_old(posted):
    """True only when the posted date reads as a date more than MAX_AGE_DAYS ago."""
    mt = re.match(r"(\d{4}-\d{2}-\d{2})", str(posted or ""))
    if not mt:
        return False
    try:
        d = datetime.strptime(mt.group(1), "%Y-%m-%d").date()
    except ValueError:
        return False
    return (datetime.now().date() - d).days > MAX_AGE_DAYS


def slim(x):
    """A row as it is kept on disk: no posting text."""
    y = {k: v for k, v in x.items() if k not in ("text", "_board", "a", "meta")}
    if "a" in x:
        y["years"] = x["a"]["years_min"]
    return y


def pool_path(role, day=None):
    return os.path.join(HQ, "runs", day or datetime.now().strftime("%Y-%m-%d"), role + "_pool.json")


def save_pool(role, rows, day=None):
    """Merge rows into the day's pool for a role (same company + title: the newer row wins) and return the pool."""
    p = pool_path(role, day)
    old = jl._load(p, []) if os.path.exists(p) else []
    by = {key_of(r): r for r in old}
    for r in rows:
        by[key_of(r)] = r
    pool = sorted(by.values(), key=lambda r: -r["fit"])
    os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump(pool, open(p, "w", encoding="utf-8"), indent=1)
    return pool


def main():
    for st in (sys.stdout, sys.stderr):  # Windows consoles and log files default to cp1252
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--roles", default="", help="comma list of role keys (default: all)")
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--days", type=int, default=7, help="look-back window for boards, LinkedIn and Built In")
    ap.add_argument("--quick", action="store_true", help="skip the employer board scan")
    ap.add_argument("--li-pages", type=int, default=10, help="LinkedIn result pages per search (10 cards each)")
    ap.add_argument("--no-h1b", action="store_true")
    a = ap.parse_args()

    roles = load_roles()
    if a.roles:
        want = {x.strip() for x in a.roles.split(",")}
        roles = [r for r in roles if r["key"] in want]
    log("roles: " + ", ".join("%s (%s)" % (r["key"], r["label"]) for r in roles))
    max_years = int(jl.RULES.get("max_years_required", 5))

    cands, board_stats = [], None
    if not a.quick:
        b, board_stats = from_boards(roles, a.days * 24)
        cands += b
    cands += from_linkedin(roles, a.days * 86400, a.li_pages)
    cands += from_builtin(roles, min(a.days, 7))
    cands += from_startups(roles)

    # one row per company + title; the employer's own page wins over a copy
    rank = {"Company site": 0, "YC": 1, "Wellfound": 1, "Built In": 2, "LinkedIn": 3}
    by = {}
    for c in sorted(cands, key=lambda c: rank.get(c["src"], 9)):
        k = key_of(c)
        if k in by:
            by[k]["roles"] = sorted(set(by[k]["roles"]) | set(c["roles"]))
            by[k].setdefault("also", []).append(c["src"])
            continue
        by[k] = c
    cands = list(by.values())
    log("%d unique postings to read" % len(cands))

    # full text, cached between runs
    cache = jl._load(CACHE, {})
    today = datetime.now(timezone.utc).date().isoformat()

    def read(c):
        hit = cache.get(c["url"])
        if hit and hit.get("text"):
            c.update(text=hit["text"], meta=hit.get("meta", {}))
            return
        try:
            if c["src"] == "Company site":
                t = board_text(c)
                meta = {}
                if t is None:
                    c["text"], c["drop"] = "", "outside the US"
                    return
            else:
                r = jl.fetch_posting(c["url"])
                t = r["text"]
                meta = {k: r.get(k) for k in ("location", "posted", "company", "open", "applicants")}
                if r.get("open") is False:
                    c["drop"] = "closed"
            c["text"], c["meta"] = t or "", meta
            if t:
                cache[c["url"]] = {"text": t, "meta": meta, "d": today}
        except Exception as e:
            c["text"], c["meta"] = "", {}

    slow = [c for c in cands if c["src"] in ("LinkedIn", "Built In")]
    fast = [c for c in cands if c not in slow]
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(read, fast))
    for i, c in enumerate(slow):
        read(c)
        if c["url"] not in cache:
            time.sleep(1.0)
        if i % 50 == 0:
            log("  read %d/%d LinkedIn and Built In postings" % (i + 1, len(slow)))
    # keep the cache small: last 21 days
    cache = {u: v for u, v in cache.items() if v.get("d", today) >= (datetime.now(timezone.utc).date().fromordinal(
        datetime.now(timezone.utc).date().toordinal() - 21)).isoformat()}
    jl._save(CACHE, cache)

    # gate and score
    resumes = {r["key"]: resume_text(r) for r in roles}
    skipped = {}
    lists = {r["key"]: [] for r in roles}
    for c in cands:
        why, rows = gate_score(c, resumes, max_years)
        if why:
            skipped[why] = skipped.get(why, 0) + 1
            continue
        for k, row in rows.items():
            lists[k].append(row)

    # every gated, scored posting goes to the day's pool; the top N is picked from the pool by source mix
    pools = {}
    for k in lists:
        pools[k] = save_pool(k, [slim(x) for x in lists[k]])
        lists[k] = mix.pick(pools[k], a.top, mix.load_mix())

    # H-1B history for what made the lists
    if not a.no_h1b:
        h1b = jl._load(jl.H1B_CACHE, {})
        names = sorted({r["company"] for rows in lists.values() for r in rows if r["company"]})
        log("h1b: %d employers" % len(names))
        for nm in names:
            if nm.strip().lower() not in h1b:
                time.sleep(1.5)
            try:
                jl.h1b_lookup(nm, h1b)
            except Exception:
                pass
        jl._save(jl.H1B_CACHE, h1b)
        for rows in lists.values():
            for r in rows:
                h = h1b.get(r["company"].strip().lower())
                r["h1b"] = (h or {}).get("n")

    write(lists, roles, skipped, board_stats, a)


def cell(s, n=60):
    s = " ".join(str(s or "").replace("|", "/").split())
    return s if len(s) <= n else s[: n - 1] + "…"


def write_role(out, r, rows, day, top=50):
    """Write runs/<day>/<role>.md and .json for one role's picked rows."""
    counts = mix.counts(rows)
    lines = ["# %s: top %d, %s" % (r["label"], len(rows), day), "",
             "Match %% = how much of the posting you have (profile.md Skill reality). Resume %% = how much your "
             "%s master already says. Add = skills you have that the resume should show for this posting. "
             "Gap = asked for and not in your profile." % r["key"], "",
             "Source mix (config/rules.json \"source_mix\"; empty slots go to the next best Match %): "
             + ", ".join("%s %d/%d" % (g, counts.get(g, 0), q) for g, q in mix.quotas(top, mix.load_mix()).items())
             + "".join(", %s %d" % (g, n) for g, n in counts.items() if g not in mix.load_mix()), "",
             "| # | Match | Resume | Role | Company | Location | Posted | Years | H-1B | Add to resume | Gap | Link |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for i, x in enumerate(rows, 1):
        yrs = x.get("years")
        h = x.get("h1b")
        lines.append("| %d | **%d%%** | %d%% | %s | %s | %s | %s | %s | %s | %s | %s | **[%s]** %s |" % (
            i, x["fit"], x["resume"], cell(x["title"], 70), cell(x["company"], 40), cell(x["loc"], 40),
            cell(x.get("posted"), 16), "%d+" % yrs if yrs is not None else "-",
            ("0, check E-Verify" if h == 0 else h if h is not None else "-"),
            cell(", ".join(x.get("add") or []), 50) or "-", cell(", ".join(x.get("gaps") or []), 50) or "-", x["src"], x["url"]))
    lines += ["", "Full pool (every gated posting, all sources): runs/%s/%s_pool.json" % (day, r["key"]),
              "To tailor: open the %s chat and say \"tailor #N\"." % r["label"]]
    open(os.path.join(out, r["key"] + ".md"), "w", encoding="utf-8").write("\n".join(lines) + "\n")
    json.dump(rows, open(os.path.join(out, r["key"] + ".json"), "w", encoding="utf-8"), indent=1)


def write(lists, roles, skipped, board_stats, a):
    day = datetime.now().strftime("%Y-%m-%d")
    out = os.path.join(HQ, "runs", day)
    os.makedirs(out, exist_ok=True)
    index = ["# Morning jobs %s" % day, "",
             "Top %d per role, picked by source mix (config/rules.json \"source_mix\"), then ranked by Match %%. Gated already: no-sponsorship text, citizenship or clearance, %s+ years, outside the US, older than %d days."
             % (a.top, jl.RULES.get("max_years_required", 5), MAX_AGE_DAYS), "",
             "| Role | Jobs | 75+ | 65 to 74 | File |", "|---|---|---|---|---|"]
    for r in roles:
        rows = lists[r["key"]]
        write_role(out, r, rows, day, a.top)
        index.append("| %s | %d | %d | %d | runs/%s/%s.md |" % (r["label"], len(rows), sum(1 for x in rows if x["fit"] >= 75),
                                                               sum(1 for x in rows if 65 <= x["fit"] < 75), day, r["key"]))
    index += ["", "Skipped at the gate: " + (", ".join("%s %d" % kv for kv in sorted(skipped.items(), key=lambda kv: -kv[1])) or "none"),
              "Sources: employer boards%s, LinkedIn, Built In, YC, Wellfound. ZipRecruiter, Indeed, Hiring Cafe, Google Jobs and Handshake: added in the role chat with tools/mix.py add."
              % (" (skipped: --quick)" if a.quick else ""), ""]
    if board_stats:
        index.append("Boards read: " + "; ".join("%s %d (%d failed)" % (k, v["boards"], v["fail"]) for k, v in board_stats.items()))
    open(os.path.join(out, "index.md"), "w", encoding="utf-8").write("\n".join(index) + "\n")
    log("wrote " + os.path.join(out, "index.md"))
    print("\n".join(index))


if __name__ == "__main__":
    main()
