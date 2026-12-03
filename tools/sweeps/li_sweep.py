#!/usr/bin/env python3
"""LinkedIn guest sweep for one run. Usage: python3 -I tools/sweeps/li_sweep.py <seconds_window> <outdir>
Searches come from config/rules.json "linkedin_searches" (keywords, LinkedIn geoId, experience filter).
Seen IDs: runs/*.md, profile.md, resume/outcomes.csv, data/linkedin_seen.txt and this project's Claude Code transcripts.
Appends every card ID it saw to data/linkedin_seen.txt. Uses LinkedIn's public guest pages only; keep the pace slow."""
import importlib.util, json, os, re, sys, time, glob
HQ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))  # repo root
spec = importlib.util.spec_from_file_location("jl", os.path.join(HQ, "tools/joblayers.py"))
jl = importlib.util.module_from_spec(spec); spec.loader.exec_module(jl)
WIN = int(sys.argv[1]); OUT = sys.argv[2]; os.makedirs(OUT, exist_ok=True)
SEENF = os.path.join(HQ, "data/linkedin_seen.txt"); os.makedirs(os.path.dirname(SEENF), exist_ok=True)
US = "103644278"  # LinkedIn geoId for the United States
# Each search: [keywords, geoId, experience filter]. f_E: 1 internship, 2 entry level, 3 associate, 4 mid-senior.
Q = [tuple(x) for x in jl.RULES.get("linkedin_searches", [])] or [
    ("business analyst", US, "2"), ("data analyst", US, "2"), ("operations analyst", US, "2"),
    ("business intelligence analyst", US, "2"), ("business systems analyst", US, "2"), ("supply chain analyst", US, "2"),
    ("reporting analyst", US, "2")]
LURE = re.compile(r"veriffy|torentify|talemexa|burjline|kleinmetaal|swooped|agilegrid|aston carter|varmoda|stefanini|magnum opus|arrow search|"
                  r"right executive|jobot|cybercoders|robert half|insight global|teksystems|randstad|adecco|kforce|apex systems|motion recruitment|"
                  r"beacon hill|jobs via dice|lensa|actalent|aerotek|collabera|hirequest|staffmark|kelly services|manpower|experis|yoh|"
                  r"diverse lynx|cognizant|tata consultancy|infosys|wipro|hcl|capgemini|accenture federal|revature|smoothstack|synergisticit|"
                  r"fdm group|mthree|clearance|jobright|dataannotation|outlier|mercor|crossing hurdles|alignerr|turing|micro1|braintrust", re.I)
seen = set()
for s in glob.glob(os.path.join(HQ, "runs/*.md")) + [os.path.join(HQ, "profile.md"), os.path.join(HQ, "resume/outcomes.csv"), SEENF]:
    try: seen |= set(re.findall(r"(?<!\d)(4\d{9})(?!\d)", open(s, errors="replace").read()))
    except Exception: pass
for t in glob.glob(os.path.join(os.path.expanduser("~/.claude/projects"), re.sub(r"[^A-Za-z0-9]", "-", HQ), "*.jsonl")):
    with open(t, errors="replace") as f:
        for line in f: seen |= set(re.findall(r"(?<!\d)(4\d{9})(?!\d)", line))
print("seen ids", len(seen), flush=True)
last = [0.0]
def get(url, accept="text/html"):
    s, b = 0, b""
    for i in range(6):
        w = 1.1 - (time.time() - last[0])
        if w > 0: time.sleep(w)
        last[0] = time.time()
        s, b = jl.http(url, accept=accept, tries=1, timeout=25)
        if s == 429 or s == 0 or s >= 500:
            time.sleep(6 + 4 * i); continue
        return s, b
    return s, b
cards = {}
for kw, geo, exp in Q:
    n0 = len(cards)
    for start in range(0, 1000, 10):
        url = ("https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords=%s&geoId=%s&f_E=%s&f_TPR=r%d&start=%d"
               % (kw.replace(" ", "%20"), geo, exp, WIN, start))
        s, b = get(url)
        if s != 200: print("  stop", kw, start, s, flush=True); break
        page = b.decode("utf-8", "replace")
        lis = re.split(r"<li>", page)[1:]
        if not lis: break
        got = 0
        for li in lis:
            m = re.search(r"jobPosting:(\d+)", li)
            if not m: continue
            got += 1
            g = lambda rx: jl.html_text((re.search(rx, li, re.S) or [None, ""])[1])
            cards.setdefault(m.group(1), {"id": m.group(1), "title": g(r'base-search-card__title[^>]*>(.*?)</h3>'),
                "company": g(r'base-search-card__subtitle[^>]*>(.*?)</h4>'), "loc": g(r'job-search-card__location[^>]*>(.*?)</span>'),
                "when": g(r'<time[^>]*>(.*?)</time>'), "q": kw})
        if got < 5: break
    print("  %-30s +%d (total %d)" % (kw, len(cards) - n0, len(cards)), flush=True)
keep, drop = [], {"title": 0, "company": 0, "seen": 0}
for c in cards.values():
    if not jl.TITLE_IN.search(c["title"]) or jl.TITLE_OUT.search(c["title"]): drop["title"] += 1; continue
    if jl.BAD_CO.search(c["company"]) or LURE.search(c["company"]): drop["company"] += 1; continue
    if c["id"] in seen: drop["seen"] += 1; continue
    keep.append(c)
print("cards %d, new after filters %d, dropped %s" % (len(cards), len(keep), drop), flush=True)
res = []
for i, c in enumerate(keep):
    r = jl.fetch_posting("https://www.linkedin.com/jobs/view/%s/" % c["id"])
    if not r["text"]:
        time.sleep(5); r = jl.fetch_posting("https://www.linkedin.com/jobs/view/%s/" % c["id"])
    a = jl.analyze(r["text"])
    c.update(applicants=r.get("applicants", ""), open=r["open"], n=len(r["text"]), a=a, text=r["text"])
    c["v"], c["why"] = jl.verdict(a)
    res.append(c)
    if i % 10 == 0: print("  JD %d/%d" % (i + 1, len(keep)), flush=True)
    time.sleep(1.2)
cache = jl._load(jl.H1B_CACHE, {})
for nm in sorted({c["company"] for c in res if c["v"] == "check"}):
    if nm.strip().lower() not in cache: time.sleep(1.5)
    jl.h1b_lookup(nm, cache)
jl._save(jl.H1B_CACHE, cache)
for c in res:
    h = cache.get(c["company"].strip().lower())
    c["h1b"] = jl.h1b_line(h) if h else "not looked up"
    if h and h.get("n") == 0 and c["v"] == "check": c["v"], c["why"] = "skip?", "0 LCAs under this name"
json.dump(res, open(os.path.join(OUT, "li_res.json"), "w"))
with open(SEENF, "a") as f:
    f.write("\n".join(sorted(cards)) + "\n")
order = {"check": 0, "skip?": 1, "skip": 2}
print("done", {k: sum(1 for c in res if c["v"] == k) for k in order}, flush=True)
