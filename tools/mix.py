"""Source mix for the daily top 50: how many rows each job source gets.

The percentages live in config/rules.json "source_mix". A source with fewer good postings than its share leaves
empty slots; those go to the next best Match % from any source. The list is shown ranked by Match %.

    python3 -I tools/mix.py add --role python --batch rows.json   # add postings found in the chat, then re-pick
    python3 -I tools/mix.py pick --role python                    # re-pick today's top 50 from the pool

rows.json is a list of objects: src (ZipRecruiter, Indeed, Hiring Cafe, Google Jobs, Handshake, ...), url, title,
company, loc, posted (YYYY-MM-DD), and text (the full posting text; if missing, the url is fetched) or text_file.
Each one is gated and scored exactly like daily.py.
"""
import argparse
import json
import os
import sys
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import joblayers as jl  # noqa: E402

DEFAULT_MIX = {"LinkedIn": 20, "ZipRecruiter": 10, "Hiring Cafe": 10, "Indeed": 10, "Google Jobs": 10,
               "Handshake": 10, "Company site": 10, "Built In": 10, "YC/Wellfound": 10}
GROUPS = {"YC": "YC/Wellfound", "Wellfound": "YC/Wellfound"}


def load_mix():
    m = jl.RULES.get("source_mix") or DEFAULT_MIX
    return {k: v for k, v in m.items() if not k.startswith("_")}


def group(src):
    return GROUPS.get(src, src)


def quotas(top, mix):
    """Whole rows per source: largest remainder, so they add up to top (when the percentages add up to 100)."""
    total = sum(mix.values()) or 1
    raw = {g: top * p / total for g, p in mix.items()}
    q = {g: int(v) for g, v in raw.items()}
    for g in sorted(raw, key=lambda g: -(raw[g] - q[g]))[: top - sum(q.values())]:
        q[g] += 1
    return q


def pick(pool, top, mix):
    """Best rows per source up to its quota, then empty slots to the best of the rest; ranked by Match %."""
    rows = sorted(pool, key=lambda r: -r["fit"])
    q = quotas(top, mix)
    took, used = [], {g: 0 for g in q}
    for r in rows:
        g = group(r["src"])
        if g in q and used[g] < q[g]:
            used[g] += 1
            took.append(r)
    left = [r for r in rows if r not in took]
    took += left[: max(0, top - len(took))]
    return sorted(took, key=lambda r: -r["fit"])


def counts(rows):
    out = {}
    for r in rows:
        g = group(r["src"])
        out[g] = out.get(g, 0) + 1
    return out


def _role(key):
    import daily
    for r in daily.load_roles():
        if r["key"] == key:
            return r
    sys.exit("unknown role %r (config/rules.json roles)" % key)


def _repick(role, top, h1b=True):
    import daily
    day = datetime.now().strftime("%Y-%m-%d")
    pool = jl._load(daily.pool_path(role["key"], day), [])
    old = os.path.join(daily.HQ, "runs", day, role["key"] + ".json")
    if not pool and os.path.exists(old):  # a list written before pools existed: start the pool from it
        pool = daily.save_pool(role["key"], jl._load(old, []), day)
    rows = pick(pool, top, load_mix())
    if h1b:
        cache = jl._load(jl.H1B_CACHE, {})
        for r in rows:
            if r.get("h1b") is None and r.get("company"):
                try:
                    jl.h1b_lookup(r["company"], cache)
                except Exception:
                    pass
                r["h1b"] = (cache.get(r["company"].strip().lower()) or {}).get("n")
        jl._save(jl.H1B_CACHE, cache)
    out = os.path.join(daily.HQ, "runs", day)
    os.makedirs(out, exist_ok=True)
    daily.write_role(out, role, rows, day, top)
    c = counts(rows)
    print("runs/%s/%s.md: %d rows from a pool of %d. Mix: %s" % (
        day, role["key"], len(rows), len(pool),
        ", ".join("%s %d/%d" % (g, c.get(g, 0), n) for g, n in quotas(top, load_mix()).items())))


def cmd_add(a):
    import daily
    role = _role(a.role)
    items = json.load(open(a.batch, encoding="utf-8"))
    resumes = {role["key"]: daily.resume_text(role)}
    max_years = int(jl.RULES.get("max_years_required", 5))
    keep, skipped = [], {}
    for it in items:
        text = it.get("text")
        if not text and it.get("text_file"):
            text = open(it["text_file"], encoding="utf-8").read()
        meta = {}
        if not text and it.get("url"):
            try:
                r = jl.fetch_posting(it["url"])
                text = r.get("text") or ""
                meta = {k: r.get(k) for k in ("location", "posted", "company", "open", "applicants")}
            except Exception:
                text = ""
        c = {"src": it["src"], "url": it["url"], "title": it.get("title", ""), "company": it.get("company", ""),
             "loc": it.get("loc", ""), "posted": it.get("posted", ""), "roles": [role["key"]], "text": text or "",
             "meta": meta}
        why, rows = daily.gate_score(c, resumes, max_years)
        if why:
            skipped[why] = skipped.get(why, 0) + 1
            print("skip  %-12s %s | %s: %s" % (it["src"], c["company"], c["title"], why))
            continue
        row = rows[role["key"]]
        print("keep  %-12s %3d%% %s | %s" % (it["src"], row["fit"], c["company"], c["title"]))
        keep.append(daily.slim(row))
    day = datetime.now().strftime("%Y-%m-%d")
    old = os.path.join(daily.HQ, "runs", day, role["key"] + ".json")
    if not os.path.exists(daily.pool_path(role["key"], day)) and os.path.exists(old):
        daily.save_pool(role["key"], jl._load(old, []), day)  # seed from the morning list before adding, or it is lost
    daily.save_pool(role["key"], keep)
    print("added %d, skipped %d (%s)" % (len(keep), sum(skipped.values()),
                                       ", ".join("%s %d" % kv for kv in skipped.items()) or "none"))
    _repick(role, a.top, not a.no_h1b)


def cmd_pick(a):
    _repick(_role(a.role), a.top, not a.no_h1b)


def main():
    for st in (sys.stdout, sys.stderr):
        try:
            st.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn in (("add", cmd_add), ("pick", cmd_pick)):
        s = sub.add_parser(name)
        s.add_argument("--role", required=True)
        s.add_argument("--top", type=int, default=50)
        s.add_argument("--no-h1b", action="store_true")
        if name == "add":
            s.add_argument("--batch", required=True, help="JSON list of postings found in the chat")
        s.set_defaults(fn=fn)
    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
