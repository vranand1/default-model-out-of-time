"""Apply the reading labels to the event list, then recount usable events.

Inputs   sections.json (events read), labels/batch_*.json (one label per event), facts.jsonl (statements)
         sections_later.json + labels/later.json (later tagged filings in the same two-year cluster, read on
         22 Nov 2026 because the first filing of a cluster can be about a subsidiary and a later one about
         the registrant itself)
Outputs  events_clean.json, events_clean.csv, count_clean.json

The default definition is DEFAULT_IF plus RULES. They hold the decisions made on 23 Nov 2026 (lesson section 1.10).
To see what a different definition costs without touching the main outputs, put it in a file and pass it:
    python clean_events.py decisions_as_read.json      (the list as the readers' codebook gave it, before the
                                                        decisions: writes events_clean_as_read.json, count_clean_as_read.json)
"""
import collections
import csv
import glob
import json
import sys
from datetime import date, timedelta

D = date.fromisoformat

# ---- the default definition ---------------------------------------------------
DEFAULT_IF = {"debtor": {"registrant"},
              "proceeding": {"chapter11", "chapter7", "chapter15_or_foreign", "receivership", "assignment_or_liquidation"}}

# intention_only        a filing that reports only an intention or an authorisation to file:
#                         "count" it as the start, or treat it as "not_an_event" and look for the petition in a later filing
# later_stage_old_start  a later-stage filing whose stated start date is more than ten years before it:
#                         fall back to the "report_date", or use the date as "stated"
# later_stage_no_start   a later-stage filing that states no start date: date the event at the "report_date",
#                         or "set_aside" (not an event, and the firm's reports are not to be scored as survivors)
# subsidiary_only        a filing where only a subsidiary is the debtor: "never" the registrant's event, or its event
#                         "if_assets_fall" by subsidiary_fall_threshold or more between the last annual report before
#                         the subsidiary's petition and the first one after it (consolidated total assets)
# subsidiary_untestable  no annual report on one side of the petition, so the fall cannot be measured:
#                         leave the registrant a "survivor", or "set_aside"
# involuntary_petition   a petition filed against the registrant with no chapter stated (stored proceeding "unclear"):
#                         "as_labelled", or "count" from the day it was filed
# scheme_outside_insolvency  a creditor-voted scheme with no insolvency proceeding opened: "count" or "not_an_event"
RULES = {"intention_only": "not_an_event", "later_stage_old_start": "stated", "later_stage_no_start": "set_aside",
         "subsidiary_only": "if_assets_fall", "subsidiary_fall_threshold": 0.8, "subsidiary_untestable": "set_aside",
         "involuntary_petition": "count", "scheme_outside_insolvency": "not_an_event"}
SUFFIX = ""
if len(sys.argv) > 1:
    dec = json.load(open(sys.argv[1]))
    DEFAULT_IF = {k: set(v) for k, v in dec["DEFAULT_IF"].items()}
    RULES.update(dec["RULES"])
    SUFFIX = "_" + dec["name"]
    print(f"decisions from {sys.argv[1]}: {RULES} | proceedings counted: {sorted(DEFAULT_IF['proceeding'])}")

ALLOWED = {"debtor": {"registrant", "subsidiary_only", "affiliate_only", "not_an_event", "unclear"},
           "proceeding": {"chapter11", "chapter7", "chapter15_or_foreign", "receivership", "assignment_or_liquidation", "none", "unclear"},
           "stage": {"commencement", "later_stage", "unclear"}}

secs = {s["id"]: s for s in json.load(open("sections.json"))}
labels = {}
for path in sorted(glob.glob("labels/batch_[0-9][0-9].json")):
    for lab in json.load(open(path)):
        labels[lab["id"]] = lab
source = {i: "reader" for i in labels}
for lab in json.load(open("labels/batch_11.json")):
    source[lab["id"]] = "hand"
for lab in json.load(open("hand_overrides.json")):   # events a reader marked unclear, resolved from a wider excerpt
    if lab["id"] in labels:
        labels[lab["id"]] = lab
        source[lab["id"]] = "hand"
missing = sorted(set(secs) - set(labels))
bad = [(i, k, l.get(k)) for i, l in labels.items() for k in ALLOWED if l.get(k) not in ALLOWED[k]]
print(f"events read {len(secs)} | labelled {len(labels)} | missing {len(missing)} | values outside the codebook {len(bad)}")
if bad:
    print("  examples:", bad[:5])

# ---- statements -----------------------------------------------------------------
facts = {}
for line in open("facts.jsonl"):
    r = json.loads(line)
    facts[r["cik"]] = r


def annual_obs(rec):
    best = {}
    for start, end, filed, form, val in rec["facts"].get("Assets", []):
        if not form.startswith("10-K"):
            continue
        end_d, filed_d = D(end), D(filed)
        if not (0 <= (filed_d - end_d).days <= 365):
            continue
        if end not in best or filed_d < best[end][0]:
            best[end] = (filed_d, val)
    return best


def parse(s):
    try:
        return D(s) if s else None
    except Exception:
        return None


involuntary = {l["id"] for l in json.load(open("labels/involuntary.json"))}     # hand-read on 23 Nov 2026
scheme_only = {l["id"] for l in json.load(open("labels/scheme.json"))}
old_dates_checked = {l["id"] for l in json.load(open("labels/old_dates_checked.json"))}


def counted_proceeding(lab):
    if RULES["scheme_outside_insolvency"] == "not_an_event" and lab.get("id") in scheme_only:
        return False
    if RULES["involuntary_petition"] == "count" and lab.get("id") in involuntary:
        return True
    return lab.get("proceeding") in DEFAULT_IF["proceeding"]


def is_default(lab):
    return lab.get("debtor") in DEFAULT_IF["debtor"] and counted_proceeding(lab)


def event_date(lab, filed, orig):
    """The stated start date when it can be trusted, else the report date. Returns (event, used_start_date)."""
    pet = parse(lab.get("petition_date"))
    # trust a stated start date only if it is on or before the filing and not absurdly old
    old_ok = (filed - pet).days <= 3650 if pet else False
    if RULES["later_stage_old_start"] == "stated" and lab.get("stage") == "later_stage":
        old_ok = lab.get("id") in old_dates_checked or old_ok      # an old date counts once it is checked by hand
    use_pet = pet is not None and pet <= filed + timedelta(days=5) and old_ok
    # an 8-K that reports the start is due within four business days of it, so a start date
    # long before such a filing is a typing error in the filing (wrong year), not a late notice
    if use_pet and lab.get("stage") == "commencement" and (filed - pet).days > 45:
        use_pet = False
    return (pet if use_pet else orig), use_pet


def why_set_aside(r):
    """A registrant's own proceeding that the rules decline to date or to count. Not an event, but not a survivor either."""
    if r["debtor"] == "subsidiary_only" and RULES["subsidiary_only"] == "if_assets_fall":
        untestable = counted_proceeding(r) and r["asset_fall"] is None and RULES["subsidiary_untestable"] == "set_aside"
        return "subsidiary only, size cannot be tested" if untestable else ""
    if r["debtor"] not in DEFAULT_IF["debtor"]:
        return ""
    if not counted_proceeding(r):
        unclear = r["proceeding"] == "unclear" and r["id"] not in scheme_only
        return "proceeding unclear" if unclear else ""
    if RULES["intention_only"] == "not_an_event" and r["intention_only"]:
        return "intention only"
    if RULES["later_stage_no_start"] == "set_aside" and r["date_uncertain"]:
        return "later stage, no start date"
    return ""


intention = {l["id"] for l in json.load(open("labels/intention.json"))}   # six filings (seven registrants), hand-read on 23 Nov 2026

# ---- corrected event date -------------------------------------------------------
rows = []
for i, s in secs.items():
    lab = labels.get(i, {})
    filed = D(s["file_date"])
    orig = D(s["event_date"])
    event, use_pet = event_date(lab, filed, orig)
    rows.append(dict(id=i, cik=s["cik"], name=s["name"], adsh=s["adsh"], file_date=s["file_date"], sic=s["sic"],
                     event_orig=orig, event=event, moved_days=(orig - event).days,
                     debtor=lab.get("debtor"), proceeding=lab.get("proceeding"), stage=lab.get("stage"),
                     evidence=lab.get("evidence"), label_source=source.get(i),
                     date_uncertain=(lab.get("stage") == "later_stage" and not use_pet), intention_only=i in intention))


def asset_fall(r):
    """Fall in consolidated total assets from the last annual report before the event to the first one after it."""
    rec = facts.get(r["cik"])
    obs = {D(end): v for end, (f, v) in annual_obs(rec).items()} if rec else {}
    before = max([e for e in obs if e < r["event"]], default=None)
    after = min([e for e in obs if e > r["event"]], default=None)
    if before is None or after is None or (after - r["event"]).days > 730 or not obs[before]:
        return None
    return round(1 - obs[after] / obs[before], 4)


for r in rows:
    r["asset_fall"] = asset_fall(r) if r["debtor"] == "subsidiary_only" else None
    r["via_subsidiary"] = (RULES["subsidiary_only"] == "if_assets_fall" and r["debtor"] == "subsidiary_only"
                           and counted_proceeding(r) and r["asset_fall"] is not None
                           and r["asset_fall"] >= RULES["subsidiary_fall_threshold"])
    r["set_aside"] = why_set_aside(r)
    r["is_default"] = (is_default(r) or r["via_subsidiary"]) and not r["set_aside"]
    r["recovered"] = False

# ---- the registrant's own event, found in a later filing of the same cluster ------------------
# A candidate event is the FIRST tagged filing of a two-year cluster. If that filing is not a default
# (a subsidiary only, a related party, no event, unclear) but a later filing in the cluster is, add ONE
# row for the cluster: the default with the earliest event date.
later_labels = {lab["adsh"]: lab for lab in json.load(open("labels/later.json"))}
first_row = {r["id"]: r for r in rows}
best_later = {}
later_secs = json.load(open("sections_later.json"))
n_later = len(later_secs)
if RULES["intention_only"] == "not_an_event":      # the petition that followed an announced intention
    later_secs += json.load(open("sections_later_intention.json"))
    later_labels.update({lab["adsh"]: lab for lab in json.load(open("labels/later_intention.json"))})
for s in later_secs:
    lab = later_labels[s["adsh"]]
    head = first_row[s["first_id"]]
    if head["is_default"] or not is_default(lab):
        continue
    filed = D(s["file_date"])
    rep = parse(s.get("report_date"))
    orig = rep if rep and rep <= filed and (filed - rep).days <= 60 else filed
    event, use_pet = event_date(lab, filed, orig)
    if RULES["later_stage_no_start"] == "set_aside" and lab["stage"] == "later_stage" and not use_pet:
        continue                                   # an undated later-stage filing cannot date the event
    row = dict(id=s["id"], cik=s["cik"], name=s["name"], adsh=s["adsh"], file_date=s["file_date"], sic=head["sic"],
               event_orig=orig, event=event, moved_days=(orig - event).days,
               debtor=lab["debtor"], proceeding=lab["proceeding"], stage=lab["stage"],
               evidence=lab["evidence"], label_source="hand",
               date_uncertain=(lab["stage"] == "later_stage" and not use_pet), intention_only=False, set_aside="",
               asset_fall=None, via_subsidiary=False,
               is_default=True, recovered=True)
    if s["first_id"] not in best_later or event < best_later[s["first_id"]]["event"]:
        best_later[s["first_id"]] = row
rows.extend(best_later.values())
for first_id in best_later:                        # the event was found, so nothing is left to set aside
    first_row[first_id]["set_aside"] = ""
# Two more cases where the event is known after all, so nothing is set aside:
#   another registrant in the same filing has a trusted start date (same petition): take that date
#   the same firm has a counted event within 400 days (same bankruptcy)
for r in [r for r in rows if r["set_aside"]]:
    dated = [o for o in rows if o["adsh"] == r["adsh"] and o["is_default"] and not o["date_uncertain"]]
    if r["set_aside"] == "later stage, no start date" and dated:
        r.update(event=dated[0]["event"], date_uncertain=False, set_aside="", is_default=True)
        r["moved_days"] = (r["event_orig"] - r["event"]).days
    elif any(o["cik"] == r["cik"] and o["is_default"] and abs((o["event"] - r["event"]).days) <= 400 for o in rows):
        r["set_aside"] = ""
print(f"later filings read {n_later} | clusters where a later filing is the registrant's own event: {len(best_later)}")

# ---- one event per bankruptcy -------------------------------------------------------
# (a) same firm: a later-stage filing whose stated start date matches an event already held
by_cik = collections.defaultdict(list)
for r in rows:
    if r["is_default"]:
        by_cik[r["cik"]].append(r)
for c, lst in by_cik.items():
    lst.sort(key=lambda r: r["event"])
    keep = None
    for r in lst:
        r["dup_same_firm"] = keep is not None and (r["event"] - keep["event"]).days <= 400
        if not r["dup_same_firm"]:
            keep = r


def assets_before(r):
    rec = facts.get(r["cik"])
    if not rec:
        return None
    cand = [(f, v) for end, (f, v) in annual_obs(rec).items() if f < r["event"]]
    return max(cand)[1] if cand else None


# (b) several registrants in one filing (a parent and its subsidiaries that also report): keep the largest
by_adsh = collections.defaultdict(list)
for r in rows:
    if r["is_default"] and not r.get("dup_same_firm"):
        by_adsh[r["adsh"]].append(r)
for a, lst in by_adsh.items():
    if len(lst) > 1:
        lst.sort(key=lambda r: -(assets_before(r) or 0))
        for r in lst[1:]:
            r["dup_coregistrant"] = True

# (c) a parent and a subsidiary (or sibling funds) that report separately and failed together.
#     Found by listing events that share a date and reading the names; the first name in each pair is kept.
FAMILIES = [("AMR CORP", "AMERICAN AIRLINES INC"), ("EDISON MISSION ENERGY", "MIDWEST GENERATION"),
            ("WESTMORELAND COAL", "Westmoreland Resource"), ("ROCKIES REGION 2007", "Rockies Region 2006"),
            ("Alta Mesa Resources", "Alta Mesa Holdings"), ("GPB Holdings II", "GPB Automotive"),
            ("Fat Brands", "Twin Hospitality"), ("QVC Group", "QVC INC"), ("Linn Energy", "LinnCo"),
            ("DEX ONE", "DEX MEDIA")]
live = [r for r in rows if r["is_default"] and not r.get("dup_same_firm") and not r.get("dup_coregistrant")]
for keep_name, drop_name in FAMILIES:
    for k in [r for r in live if r["name"].lower().startswith(keep_name.lower())]:
        for d in [r for r in live if r["name"].lower().startswith(drop_name.lower())]:
            if abs((k["event"] - d["event"]).days) <= 3:
                d["dup_family"] = True

# ---- usable under the as-of rule ------------------------------------------------------
for r in rows:
    r.setdefault("dup_same_firm", False)
    r.setdefault("dup_coregistrant", False)
    r.setdefault("dup_family", False)
    r["usable"], r["obs"], r["assets"], r["lookahead"] = False, None, None, False
    rec = facts.get(r["cik"])
    if not rec:
        continue
    obs = annual_obs(rec)
    flagged = [(f, end, v) for end, (f, v) in obs.items() if 0 < (r["event"] - f).days <= 365]
    if flagged:
        f, end, v = max(flagged)
        r["usable"], r["obs"], r["assets"] = True, f, v
    r["lookahead"] = any(0 < (r["event"] - D(end)).days <= 365 and f >= r["event"] for end, (f, v) in obs.items())

# ---- report ---------------------------------------------------------------------------
n = sum(not r["recovered"] for r in rows)
c_debtor = collections.Counter(r["debtor"] for r in rows if not r["recovered"])
c_proc = collections.Counter(r["proceeding"] for r in rows if r["is_default"])
c_stage = collections.Counter(r["stage"] for r in rows if r["is_default"])
kept = [r for r in rows if r["is_default"] and not r["dup_same_firm"] and not r["dup_coregistrant"] and not r["dup_family"]]
use = [r for r in kept if r["usable"]]
print("\nwho the debtor is:", dict(c_debtor))
print("proceeding (defaults only):", dict(c_proc))
print("stage of the first tagged filing (defaults only):", dict(c_stage))
moved = [r for r in rows if r["is_default"] and r["moved_days"] > 30]
print(f"\nevents read                                   {n}")
print(f"  default in the first tagged filing           {sum(r['is_default'] and not r['recovered'] for r in rows)}")
print(f"    of which a subsidiary that was substantially all of the registrant: {sum(r['via_subsidiary'] for r in rows)}")
print(f"  plus default found in a later filing         +{sum(r['recovered'] for r in rows)}")
print(f"  minus same firm, same bankruptcy             -{sum(r['dup_same_firm'] for r in rows)}")
print(f"  minus co-registrant in the same filing       -{sum(r['dup_coregistrant'] for r in rows)}")
print(f"  minus parent/subsidiary reporting separately -{sum(r['dup_family'] for r in rows)}")
print(f"  = distinct default events                    {len(kept)}")
print(f"  event date moved earlier by more than 30 days {len(moved)} (median {sorted(r['moved_days'] for r in moved)[len(moved)//2] if moved else 0} days)")
print(f"  later-stage filing with no start date stated {sum(r['date_uncertain'] for r in kept)}")
print(f"  USABLE (10-K filed in the prior 365 days)    {len(use)}")
print(f"  usable, date uncertain                       {sum(r['date_uncertain'] for r in use)}")
print(f"  naive rule would use a statement filed on/after the event: {sum(r['lookahead'] for r in kept)}")
aside = [r for r in rows if r["set_aside"]]
print(f"  set aside (the registrant's own proceeding, not counted and not a survivor): {len(aside)}, of which {sum(r['usable'] for r in aside)} have a 10-K in the prior 365 days")
print("    ", dict(collections.Counter(r["set_aside"] for r in aside)))
for r in aside:
    if not r["set_aside"].startswith("subsidiary"):
        print(f"     {r['set_aside']:28s} {r['name'][:40]:40s} {r['event']}  10-K in prior year: {r['usable']}")
bands = [(0, 1e7, "< $10M"), (1e7, 1e8, "$10M to $100M"), (1e8, 1e9, "$100M to $1B"), (1e9, 1e15, "> $1B")]
print("\nusable by total assets:", {lab: sum(lo <= (r["assets"] or 0) < hi for r in use) for lo, hi, lab in bands})
oy = collections.Counter(r["obs"].year for r in use)
ey = collections.Counter(r["event"].year for r in kept)
print("year: distinct events | usable by observation year")
for y in range(2009, 2027):
    print(f"  {y} {ey[y]:4d} {oy[y]:4d}")
dev = sum(v for k, v in oy.items() if k <= 2019)
test = sum(v for k, v in oy.items() if 2021 <= k <= 2025)
print(f"usable, observed 2019 or earlier: {dev} | observed 2021 to 2025: {test}")

# same-date events of different firms: possible parent and subsidiary pairs to check by eye
by_date = collections.defaultdict(list)
for r in use:
    by_date[r["event"]].append(r)
pairs = {d: v for d, v in by_date.items() if len(v) > 1}
print(f"\nusable events sharing a date with another firm: {sum(len(v) for v in pairs.values())} in {len(pairs)} groups")
for d, v in sorted(pairs.items()):
    print("  ", d, " | ".join(f"{r['name'][:38]} (${(r['assets'] or 0)/1e6:,.0f}M)" for r in v))

out = [{k: (str(v) if isinstance(v, date) else v) for k, v in r.items()} for r in rows]
json.dump(out, open(f"events_clean{SUFFIX}.json", "w"), indent=1)
with open(f"events_clean{SUFFIX}.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0].keys()))
    w.writeheader()
    w.writerows(out)
json.dump({"events_read": n, "debtor": dict(c_debtor), "proceeding_defaults": dict(c_proc), "stage_defaults": dict(c_stage),
           "defaults_first_filing": sum(r["is_default"] and not r["recovered"] for r in rows),
           "later_filings_read": n_later, "defaults_recovered_from_later_filing": sum(r["recovered"] for r in rows),
           "defaults": sum(r["is_default"] for r in rows), "dup_same_firm": sum(r["dup_same_firm"] for r in rows),
           "dup_coregistrant": sum(r["dup_coregistrant"] for r in rows), "dup_family": sum(r["dup_family"] for r in rows),
           "label_source": dict(collections.Counter(r["label_source"] for r in rows)), "distinct_defaults": len(kept),
           "date_moved_gt30d": len(moved), "date_uncertain": sum(r["date_uncertain"] for r in kept),
           "usable": len(use), "usable_date_uncertain": sum(r["date_uncertain"] for r in use),
           "lookahead_events": sum(r["lookahead"] for r in kept),
           "usable_by_obs_year": {str(k): v for k, v in sorted(oy.items())}, "usable_dev_le_2019": dev, "usable_test_2021_2025": test,
           "same_date_groups": len(pairs), "rules": RULES, "proceedings_counted": sorted(DEFAULT_IF["proceeding"]),
           "set_aside": dict(collections.Counter(r["set_aside"] for r in aside)),
           "set_aside_with_10k_in_prior_year": sum(r["usable"] for r in aside)}, open(f"count_clean{SUFFIX}.json", "w"), indent=1)
