"""Readings asked for by a seventh referee that need no default flag of a holdout firm-year.

    python populations_and_stops.py             writes populations_and_stops.csv (under a minute)

No default flag is read for any row: the flag column of ratios/ratios.parquet and model/scored.parquet is left out
when the files are read, and the script stops if it is present. No gap-year row is used. Nothing in test/ is run or
imported. Every reading is a description of the inputs, the scores and the filing records.

 1. The two populations compared (Table 14 of the paper): firm-years, registrants, size, CIK vintage and the years
    since the CIK was assigned (both dated by the accession edges of registrant_age.py), industry
    division, the share of holdout firm-years from registrants with no development firm-year, the share missing and
    the median of each input, the mean fitted probability, and the population stability index of the score over the
    ten calibration bands.
 2. Registrants that stop filing, in both periods: the last annual report of a registrant in the panel, followed by at
    least 24 months with no annual report up to 19 November 2026. A stop is defined from the filing records alone,
    so it includes the few last reports that a default event follows. Rates by observation year and by group, the
    share of stops in the riskiest fifth of each period's scores, and the accuracy ratio of the score for a stop.
 3. The candidate events that were never read, counted from the event pull and the statements on disk.
"""
import collections
import importlib.util
import json
import os
from datetime import date

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(HERE, "..")
END = pd.Timestamp("2026-11-19")
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
_spec = importlib.util.spec_from_file_location("registrant_age", os.path.join(HERE, "registrant_age.py"))
ra = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ra)
# CIK vintages dated by the accession edges of registrant_age.py (after a sixteenth referee; until then by the sparser
# panel edges 1,512,574, 1,603,969 and 1,734,713, which date a CIK up to about a year late)
EDGES = ra.accession_edges()
VINTAGE_EDGES = {"by 2011": int(EDGES[2011]), "2012 to 2014": int(EDGES[2014]), "2015 to 2018": int(EDGES[2018])}
DIVISIONS = ([-1, 999, 1499, 1799, 3999, 4999, 5199, 5999, 8999, 9999],
             ["agriculture", "mining", "construction", "manufacturing", "transport and utilities", "wholesale", "retail", "services", "public administration"])

out = []


def put(part, result, development=np.nan, holdout=np.nan, note=""):
    out.append({"part": part, "result": result, "development": development, "holdout": holdout, "note": note})
    print(f"{part:12} {result:75} {development:12.4f} {holdout:12.4f} {note}")


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


# ---- the rows, with no flag ------------------------------------------------------------------------------------------------
cols = ["cik", "period_end", "filed", "split", "obs_year", "sic", "item_ta"] + INPUTS
S = pd.read_parquet(os.path.join(UP, "model", "scored.parquet"), columns=cols + ["pd", "pd_left_out"])
assert "default_flag" not in S.columns
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
dev = S["split"].eq("development").to_numpy()
D, T = S[dev].reset_index(drop=True), S[~dev].reset_index(drop=True)
assert len(D) == 28093 and len(T) == 23027
for X in (D, T):
    cik = X["cik"].astype(int)
    X["vintage"] = np.select([cik <= v for v in VINTAGE_EDGES.values()], list(VINTAGE_EDGES), "2019 or later")
    X["division"] = pd.cut(pd.to_numeric(X["sic"], errors="coerce"), DIVISIONS[0], labels=DIVISIONS[1]).astype(str)

# ---- 1. the two populations ------------------------------------------------------------------------------------------------
put("populations", "firm-years", len(D), len(T))
put("populations", "registrants", D["cik"].nunique(), T["cik"].nunique())
put("populations", "median total assets less lease liability (USD millions)", D["item_ta"].median() / 1e6, T["item_ta"].median() / 1e6)
fifth = np.quantile(np.log(D["item_ta"]), 0.2)
put("populations", "share in the smallest development fifth of assets (per cent)", 100 * (np.log(D["item_ta"]) <= fifth).mean(), 100 * (np.log(T["item_ta"]) <= fifth).mean())
for v in list(VINTAGE_EDGES) + ["2019 or later"]:
    put("populations", f"share from registrants of CIK vintage {v} (per cent)", 100 * (D["vintage"] == v).mean(), 100 * (T["vintage"] == v).mean())
for X in (D, T):
    X["age_bin"] = ra.ages(X)["cik_age_bin"].to_numpy()       # years since the CIK was assigned, accession edges, four bins
for v in ra.AGE_BINS:
    put("populations", f"share of firm-years {v} years after the CIK was assigned (per cent)", 100 * (D["age_bin"] == v).mean(), 100 * (T["age_bin"] == v).mean())
put("populations", "share from registrants with no development firm-year (per cent)", 0.0, 100 * (~T["cik"].isin(set(D["cik"]))).mean())
for g in ["manufacturing", "services", "mining", "transport and utilities", "retail", "wholesale"]:
    put("populations", f"share in industry division {g} (per cent)", 100 * (D["division"] == g).mean(), 100 * (T["division"] == g).mean())
put("populations", "share in the other divisions (per cent)",
    100 * (~D["division"].isin(["manufacturing", "services", "mining", "transport and utilities", "retail", "wholesale"])).mean(),
    100 * (~T["division"].isin(["manufacturing", "services", "mining", "transport and utilities", "retail", "wholesale"])).mean())
for j in INPUTS:
    put("populations", f"{j}: share missing (per cent)", 100 * D[j].isna().mean(), 100 * T[j].isna().mean())
for j in INPUTS:
    put("populations", f"{j}: median", D[j].median(), T[j].median())
put("populations", "mean fitted probability, frozen fit (per 1,000)", 1000 * D["pd"].mean(), 1000 * T["pd"].mean())
cuts = np.quantile(D["pd"], np.linspace(0.1, 0.9, 9))
bd = np.bincount(np.searchsorted(cuts, D["pd"], side="left"), minlength=10) / len(D)
bt = np.bincount(np.searchsorted(cuts, T["pd"], side="left"), minlength=10) / len(T)
psi = float(np.sum((bt - bd) * np.log(bt / bd)))
put("populations", "population stability index of the score, ten calibration bands", np.nan, psi, "the plan of 30 November 2026 quotes 0.035")
for k in range(10):
    put("populations", f"share in calibration band {k + 1} (per cent)", 100 * bd[k], 100 * bt[k])

# ---- 2. registrants that stop filing ---------------------------------------------------------------------------------------
panel = pd.read_parquet(os.path.join(UP, "panel", "data", "panel.parquet"), columns=["cik", "filed"])
last = panel.assign(c=panel["cik"].astype(int)).groupby("c")["filed"].max()
for X, risk in ((D, "pd_left_out"), (T, "pd")):
    filed = pd.to_datetime(X["filed"])
    X["silence"] = (END - filed).dt.days
    X["is_last"] = filed.values == pd.to_datetime(X["cik"].astype(int).map(last)).values
    X["eligible"] = X["silence"] >= 730
    X["stop"] = X["is_last"] & X["eligible"]
    X["pct"] = X[risk].rank(pct=True)          # place in the period's own ranking: left-out scores in development, published in the holdout
put("stops", "firm-years with at least 24 months of margin", int(D["eligible"].sum()), int(T["eligible"].sum()))
put("stops", "stops: last annual report, then at least 24 months with none", int(D["stop"].sum()), int(T["stop"].sum()))
put("stops", "stop rate, firm-years with margin (per cent)", 100 * D.loc[D["eligible"], "stop"].mean(), 100 * T.loc[T["eligible"], "stop"].mean())
for yr in range(2012, 2025):
    X = D if yr <= 2018 else T
    k = X["eligible"] & X["obs_year"].eq(yr)
    if k.sum():
        put("stops", f"stop rate, observation year {yr} (per cent)", *((100 * X.loc[k, 'stop'].mean(), np.nan) if yr <= 2018 else (np.nan, 100 * X.loc[k, 'stop'].mean())), note=f"{int(k.sum())} firm-years")
has_dev = T["cik"].isin(set(D["cik"]))
for name, m in (("with a development firm-year", has_dev), ("with no development firm-year", ~has_dev)):
    k = T["eligible"] & m
    put("stops", f"holdout stop rate, registrants {name} (per cent)", np.nan, 100 * T.loc[k, "stop"].mean(), note=f"{int(k.sum())} firm-years")
for v in list(VINTAGE_EDGES) + ["2019 or later"]:
    kd, kt = D["eligible"] & D["vintage"].eq(v), T["eligible"] & T["vintage"].eq(v)
    put("stops", f"stop rate, CIK vintage {v} (per cent)", 100 * D.loc[kd, "stop"].mean() if kd.sum() else np.nan, 100 * T.loc[kt, "stop"].mean())
for X in (D, T):
    X["_s"] = X["stop"].astype(float)
put("stops", "share of stops in the riskiest fifth of the period's firm-years (per cent)",
    100 * (D.loc[D["stop"], "pct"] > 0.8).mean(), 100 * (T.loc[T["stop"], "pct"] > 0.8).mean())
put("stops", "median place of a stop in the period's ranking (per cent below)", 100 * D.loc[D["stop"], "pct"].median(), 100 * T.loc[T["stop"], "pct"].median())
put("stops", "accuracy ratio of the score for a stop, firm-years with margin",
    accuracy_ratio(D.loc[D["eligible"], "pd_left_out"], D.loc[D["eligible"], "_s"]), accuracy_ratio(T.loc[T["eligible"], "pd"], T.loc[T["eligible"], "_s"]),
    "left-out scores in development, published scores in the holdout")
put("stops", "accuracy ratio of the published score for a stop, development firm-years (in sample)", accuracy_ratio(D["pd"], D["_s"]), np.nan)

# ---- 3. candidate events never read ----------------------------------------------------------------------------------------
F = os.path.join(UP, "feasibility")
status = {}
for line in open(os.path.join(F, "facts.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    status[r["cik"]] = "statements" if (r["status"] == "ok" and r["facts"].get("Assets")) else ("statements, no total assets" if r["status"] == "ok" else "no machine-readable statements")
raw = json.load(open(os.path.join(F, "events_raw.json"), encoding="utf-8"))
by = collections.defaultdict(list)
for e in raw:                                    # the grouping of feasibility/fetch_sections.py
    when = date.fromisoformat(e["period_ending"]) if e.get("period_ending") else date.fromisoformat(e["file_date"])
    filed = date.fromisoformat(e["file_date"])
    if when > filed or (filed - when).days > 60:
        when = filed
    for c in e["ciks"]:
        by[c].append(when)
count, years, unread_ciks = collections.Counter(), collections.Counter(), set()
for c, lst in by.items():
    lst.sort()
    prev = None
    for when in lst:
        if (prev is None or (when - prev).days > 730) and when >= date(2010, 1, 1):
            count[status[c]] += 1
            if status[c] != "statements":
                years[when.year] += 1
                unread_ciks.add(c)
        prev = when
put("unread", "candidate events from 2010, all", np.nan, sum(count.values()))
for k, n in sorted(count.items()):
    put("unread", f"candidate events from 2010: registrant with {k}", np.nan, n)
put("unread", "candidate events from 2010 not read: no statement that reports total assets", np.nan, sum(years.values()))
put("unread", "unread candidate events: latest event year", np.nan, max(years))
put("unread", "unread candidate events dated 2020 or later", np.nan, sum(n for y, n in years.items() if y >= 2020))
panel_ciks = set(panel["cik"].astype(int))
put("unread", "registrants of unread candidate events with a firm-year in the statement panel", np.nan, len({int(c) for c in unread_ciks} & panel_ciks))

pd.DataFrame(out).to_csv(os.path.join(HERE, "populations_and_stops.csv"), index=False)
print("wrote populations_and_stops.csv")
