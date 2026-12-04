#!/usr/bin/env python3
"""Startup boards sweep: Y Combinator (Work at a Startup) and Wellfound.

    python3 -I tools/sweeps/startup_sweep.py <out.md>

Reads the public role pages (no sign-in), keeps titles that pass the
title_include / title_exclude rules in config/rules.json, posted within
30 days and not outside the US, and writes a
markdown table with direct links. YC shows the visa policy per job, so
"US citizen only" and "will not sponsor" style rows are marked GATE.
Pages to read come from rules.json "startup_pages" or the defaults below.
"""
import html
import json
import os
import re
import sys
import time
import urllib.request

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import joblayers as jl  # noqa: E402

MAX_AGE = 30  # days, CLAUDE.md rule 8
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
DEFAULT_PAGES = [
    "https://www.ycombinator.com/jobs/role/software-engineer",
    "https://www.ycombinator.com/jobs/role/software-engineer/remote",
    "https://www.ycombinator.com/jobs/role/data-science",
    "https://www.ycombinator.com/jobs/role/data-science/remote",
    "https://wellfound.com/role/l/python-developer/united-states",
    "https://wellfound.com/role/r/python-developer",
    "https://wellfound.com/role/r/data-scientist",
    "https://wellfound.com/role/r/machine-learning-engineer",
    "https://wellfound.com/role/r/data-engineer",
    "https://wellfound.com/role/r/backend-engineer",
    "https://wellfound.com/role/r/artificial-intelligence-engineer",
]


def get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def yc(page):
    m = re.search(r'data-page="([^"]*)"', page)
    if not m:
        return []
    out = []
    for j in json.loads(html.unescape(m.group(1)))["props"].get("jobPostings") or []:
        out.append({
            "src": "YC", "title": j.get("title", ""), "company": j.get("companyName", ""),
            "loc": j.get("location") or "", "pay": j.get("salaryRange") or "",
            "exp": j.get("minExperience") or "", "visa": j.get("visa") or "",
            "age": j.get("createdAt") or "", "url": "https://www.ycombinator.com" + j.get("url", ""),
        })
    return out


def wellfound(page):
    m = re.search(r'__NEXT_DATA__"[^>]*>(.*?)</script>', page, re.S)
    if not m:
        return []
    st = json.loads(m.group(1))["props"]["pageProps"].get("apolloState", {}).get("data", {})
    out = []
    for k, s in st.items():
        if not k.startswith("StartupResult:"):
            continue
        for ref in s.get("highlightedJobListings") or []:
            j = st.get(ref.get("__ref", ""), {})
            if not j:
                continue
            age = ""
            if j.get("liveStartAt"):
                age = "%d days" % max(0, (time.time() - j["liveStartAt"]) // 86400)
            yrs = j.get("yearsExperienceMin")
            out.append({
                "src": "Wellfound", "title": j.get("title", ""), "company": s.get("name", ""),
                "loc": ", ".join(j.get("locationNames") or []) + (" (remote ok)" if j.get("remote") else ""),
                "pay": j.get("compensation") or "", "exp": ("%s+ years" % yrs) if yrs is not None else "",
                "visa": "", "age": age,
                "url": "https://wellfound.com/jobs/%s-%s" % (j.get("id"), j.get("slug", "")),
            })
    return out


def age_days(a):
    """'26 days' -> 26, 'about 2 months' -> 60, 'about 3 hours' -> 0; unknown -> 0."""
    m = re.search(r"(\d+)\s*(hour|day|week|month|year)", a or "")
    if not m:
        return 30 if re.search(r"\b(a|an) (month)\b", a or "") else 0
    n, u = int(m.group(1)), m.group(2)
    return n * {"hour": 0, "day": 1, "week": 7, "month": 30, "year": 365}[u]


NON_US = re.compile(r"\b(India|Pune|Mumbai|Bangalore|Bengaluru|Delhi|Kolkata|Ahmedabad|Hyderabad|Chennai|Paris|London|"
                    r"Barcelona|Toronto|Canada|Australia|Singapore|Hong Kong|Chernivtsi|S\u00e3o Paulo|Dubai)\b", re.I)


def gate(j):
    v = j["visa"].lower()
    if "citizen" in v and "visa" not in v:
        return "GATE: " + j["visa"]
    if "will not sponsor" in v or "no sponsor" in v:
        return "GATE: " + j["visa"]
    return ""


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    pages = jl.RULES.get("startup_pages") or DEFAULT_PAGES
    seen, rows = set(), []
    for p in pages:
        try:
            body = get(p)
        except Exception as e:  # keep going on a blocked page
            print("  skip %s (%s)" % (p, e))
            continue
        found = yc(body) if "ycombinator.com" in p else wellfound(body)
        print("  %-70s %d jobs" % (p, len(found)))
        for j in found:
            if j["url"] in seen:
                continue
            seen.add(j["url"])
            if not jl.TITLE_IN.search(j["title"]) or jl.TITLE_OUT.search(j["title"]):
                continue
            if age_days(j["age"]) > MAX_AGE:
                continue
            if NON_US.search(j["loc"]) and not re.search(r"United States|\bUS\b|, [A-Z]{2}\b", j["loc"]):
                continue
            rows.append(j)
        time.sleep(1.5)
    with open(sys.argv[1], "w", encoding="utf-8") as f:
        f.write("# Startup boards sweep (YC + Wellfound), %s\n\n" % time.strftime("%Y-%m-%d"))
        f.write("| Source | Title | Company | Location | Pay | Exp | Visa | Age | Link |\n|---|---|---|---|---|---|---|---|---|\n")
        for j in rows:
            f.write("| **[%s]** | %s | %s | %s | %s | %s | %s | %s | %s |\n" % (
                j["src"], j["title"], j["company"], j["loc"], j["pay"], j["exp"],
                gate(j) or j["visa"], j["age"], j["url"]))
    print("%d candidates after title filter -> %s" % (len(rows), sys.argv[1]))


if __name__ == "__main__":
    main()
