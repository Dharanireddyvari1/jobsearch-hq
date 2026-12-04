#!/usr/bin/env python3
"""Built In sweep for one run. Usage: python3 -I tools/sweeps/bi_sweep.py <days 1|3|7> <out.md>
Sites come from config/rules.json "builtin_sites" (default: builtin.com; regional sites such as builtincolorado.com work too).
Newest cards for your searches (builtin_searches, else the linkedin_searches keywords); full JD via the posting page; flags; H-1B lookup.
Seen IDs: runs/*.md, profile.md, data/builtin_seen.txt and this project's Claude Code transcripts; appends new IDs."""
import importlib.util, os, re, sys, time, glob
HQ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # repo root
spec = importlib.util.spec_from_file_location("jl", os.path.join(HQ, "tools/joblayers.py"))
jl = importlib.util.module_from_spec(spec); spec.loader.exec_module(jl)
DAYS = int(sys.argv[1]); OUT = sys.argv[2]
SEENF = os.path.join(HQ, "data/builtin_seen.txt"); os.makedirs(os.path.dirname(SEENF), exist_ok=True)
rx = re.compile(r"builtin\w*\.com/job/[^/\s\"\\]+/(\d{7,9})")
seen = set()
for s in glob.glob(os.path.join(HQ, "runs/*.md")) + [os.path.join(HQ, "profile.md"), SEENF]:
    try: seen |= set(rx.findall(open(s, errors="replace").read()))
    except Exception: pass
try: seen |= set(open(SEENF).read().split())
except Exception: pass
for t in glob.glob(os.path.join(os.path.expanduser("~/.claude/projects"), re.sub(r"[^A-Za-z0-9]", "-", HQ), "*.jsonl")):
    with open(t, errors="replace") as f:
        for line in f: seen |= set(rx.findall(line))
print("seen builtin ids", len(seen), flush=True)
cards = {}
for base in jl.RULES.get("builtin_sites") or ["https://builtin.com"]:
    # Searches: config/rules.json "builtin_searches", else the keywords of "linkedin_searches", else the analyst defaults.
    kws = jl.RULES.get("builtin_searches") or [x[0] for x in jl.RULES.get("linkedin_searches", [])]
    paths = (["/jobs?search=%s&daysSinceUpdated=%d" % (jl.urllib.parse.quote_plus(k), DAYS) for k in kws] if kws else
             ["/jobs/entry-level?daysSinceUpdated=%d&search=analyst" % DAYS, "/jobs/data-analytics/entry-level?daysSinceUpdated=%d" % DAYS,
              "/jobs/operations/entry-level?daysSinceUpdated=%d" % DAYS, "/jobs/finance/entry-level?daysSinceUpdated=%d" % DAYS])
    for path in paths:
        for page in range(1, 9):
            s, b = jl.http("%s%s&page=%d" % (base, path, page), accept="text/html")
            if s != 200: break
            pg = b.decode("utf-8", "replace")
            blocks = re.split(r'data-id="job-card"', pg)[1:]
            if not blocks: break
            for bl in blocks:
                href = (re.search(r'href="(/job/[^"]+/(\d+))"', bl) or [None, "", ""])
                if not href[0]: continue
                txt = jl.html_text(bl)
                lines = [l.strip() for l in txt.split("\n") if l.strip()]
                when = next((l for l in lines if re.search(r"(minute|hour|day|week|month)s? ago|yesterday|today", l, re.I)), "")
                title = jl.html_text((re.search(r'data-id="job-card-title"[^>]*>(.*?)</a>', bl, re.S) or [None, ""])[1]) or (lines[1] if len(lines) > 1 else "")
                comp = jl.html_text((re.search(r'data-id="company-title"[^>]*>(.*?)</a>', bl, re.S) or [None, ""])[1]) or (lines[0] if lines else "")
                cards.setdefault(href[2], {"id": href[2], "url": base + href[1], "title": title, "company": comp, "when": re.sub(r"\s*Saved$", "", when),
                                           "site": "Built In" if base.rstrip("/").endswith("builtin.com") else "Built In " + re.sub(r"^https?://(www\.)?builtin|\.com/?$", "", base).title()})
            time.sleep(0.6)
            if len(blocks) < 20: break
    print(base, "cards so far", len(cards), flush=True)
keep, drop = [], {"title": 0, "company": 0, "seen": 0}
for c in cards.values():
    if not jl.TITLE_IN.search(c["title"]) or jl.TITLE_OUT.search(c["title"]): drop["title"] += 1; continue
    if jl.BAD_CO.search(c["company"]): drop["company"] += 1; continue
    if c["id"] in seen: drop["seen"] += 1; continue
    keep.append(c)
print("recent cards %d, new after filters %d, dropped %s" % (len(cards), len(keep), drop), flush=True)
cache = jl._load(jl.H1B_CACHE, {})
for c in keep:
    r = jl.fetch_posting(c["url"])
    c["a"] = jl.analyze(r["text"]); c["loc"] = r["location"]; c["n"] = len(r["text"]); c["company"] = r["company"] or c["company"]
    c["v"], c["why"] = jl.verdict(c["a"])
    time.sleep(0.6)
for nm in sorted({c["company"] for c in keep if c["v"] == "check"}):
    if nm.strip().lower() not in cache: time.sleep(1.5)
    jl.h1b_lookup(nm, cache)
jl._save(jl.H1B_CACHE, cache)
with open(OUT, "w") as f:
    for c in sorted(keep, key=lambda c: c["v"]):
        h = cache.get(c["company"].strip().lower()); a = c["a"]
        f.write("[%s] %s | %s | %s | %s | %s | %s | yrs %s | %s | %s | %s\n    TOP: %s\n    YRS: %s\n    VISA: %s | NO: %s | CIT: %s | CAMPUS: %s\n" % (
            c["v"], c["site"], c["company"], c["title"], c["loc"], c["when"], c["url"], a["years_min"], "; ".join(a["pay"]),
            jl.h1b_line(h) if h else "not looked up", c["why"], a["top"][:200], " | ".join(a["years"])[:220], " | ".join(a["sponsor_any"])[:200],
            " | ".join(a["sponsor_no"])[:160], " | ".join(a["citizen"])[:140], " | ".join(a["campus"])[:160]))
with open(SEENF, "a") as f:
    f.write("\n".join(sorted(cards)) + "\n")
print("done", len(keep), flush=True)
