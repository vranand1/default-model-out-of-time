"""Count bankruptcy events that an as-of estimation sample could actually use.

Event      first Item 1.03 8-K of a firm (a later one more than two years on starts a new event).
Statement  a fiscal year end with total assets reported in a 10-K filed within a year of that year end.
           Observation date = the earliest such filing date (the original 10-K, not a later comparative).
Usable     the event falls in (observation date, observation date + 365 days] for at least one statement.
"""
import collections
import json
import time
import urllib.request
from datetime import date, timedelta

import os as _os
_contact = _os.environ.get("SEC_CONTACT", "").strip()
if not _contact:
    raise SystemExit('Set SEC_CONTACT to a contact e-mail address first, for example:  SEC_CONTACT="you@example.com" python ' + _os.path.basename(__file__))
UA = f"credit-research-script/0.1 ({_contact})"
D = date.fromisoformat

# ---- events -----------------------------------------------------------------
raw = json.load(open("events_raw.json"))
by_cik = collections.defaultdict(list)
for e in raw:
    when = D(e["period_ending"]) if e.get("period_ending") else D(e["file_date"])
    filed = D(e["file_date"])
    if when > filed or (filed - when).days > 60:   # report date missing or implausible: use the filing date
        when = filed
    for c in e["ciks"]:
        by_cik[c].append((when, e["display_names"][0] if e["display_names"] else ""))

events = []  # (cik, event_date, name)
for c, lst in by_cik.items():
    lst.sort()
    last = None
    for when, name in lst:
        if last is None or (when - last).days > 730:
            events.append((c, when, name))
        last = when
print("Item 1.03 filings:", len(raw), "| firms:", len(by_cik), "| events:", len(events))

# ---- statements -------------------------------------------------------------
facts = {}
status = collections.Counter()
for line in open("facts.jsonl"):
    r = json.loads(line)
    facts[r["cik"]] = r
    status[r["status"]] += 1
print("firms by data status:", dict(status))


def annual_obs(rec, tag="Assets"):
    """{fiscal_year_end: (obs_date, value)} from 10-K filings only."""
    best = {}
    for start, end, filed, form, val in rec["facts"].get(tag, []):
        if not form.startswith("10-K"):
            continue
        end_d, filed_d = D(end), D(filed)
        if not (0 <= (filed_d - end_d).days <= 365):
            continue  # a comparative column in a later year's report, not the original statement
        if end not in best or filed_d < best[end][0]:
            best[end] = (filed_d, val)
    return best


def has_tag(rec, tags, end):
    return any(any(f[1] == end and f[3].startswith("10-K") for f in rec["facts"].get(t, [])) for t in tags)


def any_filing_before(rec, when, days=365):
    """Is there any 10-K or 10-Q balance sheet filed in the `days` before the event?"""
    for start, end, filed, form, val in rec["facts"].get("Assets", []):
        gap = (when - D(filed)).days
        if 0 < gap <= days and 0 <= (D(filed) - D(end)).days <= 365:
            return True
    return False


rows = []
for cik, when, name in events:
    rec = facts.get(cik)
    out = dict(cik=cik, event=when, name=name, xbrl=bool(rec and rec["status"] == "ok" and rec["facts"].get("Assets")),
               usable=False, usable_18m=False, any_q=False, rich=False, assets=None, obs=None, lookahead=False)
    if out["xbrl"]:
        obs = annual_obs(rec)
        flagged = [(f, end, v) for end, (f, v) in obs.items() if 0 < (when - f).days <= 365]
        loose = [(f, end, v) for end, (f, v) in obs.items() if 0 < (when - f).days <= 548]
        out["usable"], out["usable_18m"] = bool(flagged), bool(loose)
        out["any_q"] = any_filing_before(rec, when)
        if flagged:
            f, end, v = max(flagged)
            out["assets"], out["obs"] = v, f
            out["rich"] = (has_tag(rec, ["NetIncomeLoss", "ProfitLoss"], end)
                           and has_tag(rec, ["Liabilities", "StockholdersEquity", "LiabilitiesAndStockholdersEquity"], end))
        # the naive rule would flag a fiscal year that ended within a year before the event,
        # even when its statement was filed on or after the event
        out["lookahead"] = any(0 < (when - D(end)).days <= 365 and f >= when for end, (f, v) in obs.items())
    rows.append(out)

in_window = [r for r in rows if r["event"] >= date(2010, 1, 1)]
n = len(in_window)
print(f"\nevents from 2010 on: {n}")
print("  firm has any XBRL balance sheet      :", sum(r["xbrl"] for r in in_window))
print("  any 10-K/10-Q filed in prior 365 days:", sum(r["any_q"] for r in in_window))
print("  USABLE: 10-K filed in prior 365 days :", sum(r["usable"] for r in in_window))
print("  ... and income + liabilities reported:", sum(r["rich"] for r in in_window))
print("  10-K filed in prior 548 days         :", sum(r["usable_18m"] for r in in_window))
print("  naive rule would use a statement filed on/after the event:", sum(r["lookahead"] for r in in_window))

use = [r for r in in_window if r["usable"]]
bands = [(0, 1e7, "< $10M"), (1e7, 1e8, "$10M to $100M"), (1e8, 1e9, "$100M to $1B"), (1e9, 1e15, "> $1B")]
print("\nusable events by total assets on the last statement before the event:")
for lo, hi, lab in bands:
    print(f"  {lab:15s}", sum(lo <= (r['assets'] or 0) < hi for r in use))

print("\nby year:  events | usable | usable with assets >= $10M | by observation year (>= $10M)")
ev_y = collections.Counter(r["event"].year for r in in_window)
us_y = collections.Counter(r["event"].year for r in use)
big = [r for r in use if (r["assets"] or 0) >= 1e7]
big_y = collections.Counter(r["event"].year for r in big)
obs_y = collections.Counter(r["obs"].year for r in big)
for y in range(2010, 2027):
    print(f"  {y}  {ev_y[y]:4d} {us_y[y]:4d} {big_y[y]:4d} {obs_y[y]:4d}")
print("  total", n, len(use), len(big))

# ---- population: how many firms report an annual income figure in XBRL each year ----
pop = {}
for y in range(2010, 2026):
    url = f"https://data.sec.gov/api/xbrl/frames/us-gaap/Assets/USD/CY{y}Q4I.json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        pop[y] = json.load(urllib.request.urlopen(req, timeout=90))["pts"]
    except Exception as e:
        pop[y] = None
    time.sleep(0.15)
print("\nfirms reporting total assets near each calendar year end (all filer types):")
print(" ", pop)

json.dump([{k: (str(v) if isinstance(v, date) else v) for k, v in r.items()} for r in rows], open("events_scored.json", "w"))
json.dump({"filings": len(raw), "firms": len(by_cik), "events": len(events), "events_2010_on": n,
           "usable": len(use), "usable_ge_10m": len(big), "usable_rich": sum(r["rich"] for r in in_window),
           "lookahead_events": sum(r["lookahead"] for r in in_window),
           "usable_by_event_year": dict(us_y), "usable_ge_10m_by_obs_year": dict(obs_y), "population": pop},
          open("count_result.json", "w"), indent=1)
