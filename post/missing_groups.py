"""The firm-years in each missing group, by period and type of registrant (item (j) of the paper's limitations), read
without any default flag.

    python missing_groups.py       writes missing_groups.csv (under a minute)

No default flag is read for any row: model/scored.parquet is read with a list of columns that leaves the flag out,
and the script stops if the flag is present. No gap-year row is used. Nothing in test/ is run or imported.

For each of the six inputs, the share of firm-years in its missing group is given for the development firm-years and
the holdout firm-years, and within each period by type of registrant: a registrant's first annual report in the panel
against its later ones; in the holdout years, registrants with and without a development firm-year; and CIK vintage.
For the two missing groups the paper names (the change in net income and interest cover), the composition of the
group itself is also given: the share of its firm-years that are a registrant's first annual report in the panel, that
are such a first report filed in 2009 to 2012 (when machine-readable figures were being phased in, so the previous
year's report may exist without them), that come from new registrants (CIK assigned in the filing year or the two
before), from registrants with no development firm-year, and from registrants of CIK vintage 2019 or later.

After a fifteenth referee, a "first" firm-year is a registrant's first annual report in the panel (from 2009, before
any sample filter; registrant_age.py), at most one per registrant. Until then it was the registrant's earliest
firm-year in the sample of 2012 on, which counted every first report of 2012 as a first one.
"""
import importlib.util
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(HERE, "..")
_spec = importlib.util.spec_from_file_location("registrant_age", os.path.join(HERE, "registrant_age.py"))
ra = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(ra)
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
_E = ra.accession_edges()                            # accession edges, as populations_and_stops.py (after a sixteenth referee)
VINTAGE_EDGES = {"by 2011": int(_E[2011]), "2012 to 2014": int(_E[2014]), "2015 to 2018": int(_E[2018])}

cols = ["cik", "period_end", "filed", "split", "obs_year", "accn"] + INPUTS
S = pd.read_parquet(os.path.join(UP, "model", "scored.parquet"), columns=cols)
assert "default_flag" not in S.columns
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
S["first"] = ra.first_report_flag(S)                   # the registrant's first annual report in the panel, if in the sample
A = ra.ages(S)
S["phase_in_first"] = S["first"] & (A["first_report_year"] <= 2012).to_numpy()
S["new_registrant"] = (pd.to_numeric(S["obs_year"]) - A["cik_year"]).le(2).to_numpy()
cik = S["cik"].astype(int)
S["vintage"] = np.select([cik <= v for v in VINTAGE_EDGES.values()], list(VINTAGE_EDGES), "2019 or later")
dev_ciks = set(S.loc[S["split"].eq("development"), "cik"])
S["has_dev"] = S["cik"].isin(dev_ciks)
D, T = S[S["split"].eq("development")], S[S["split"].eq("test")]
assert len(D) == 28093 and len(T) == 23027

out = []


def put(part, result, development=np.nan, holdout=np.nan, note=""):
    out.append({"part": part, "result": result, "development": development, "holdout": holdout, "note": note})
    print(f"{part:12} {result:80} {development:9.2f} {holdout:9.2f} {note}")


pct = lambda s: 100 * float(s.mean()) if len(s) else np.nan
for k in INPUTS:
    put("missing", f"{k}: share missing, all firm-years (per cent)", pct(D[k].isna()), pct(T[k].isna()))
    put("missing", f"{k}: share missing, first firm-year of a registrant (per cent)", pct(D.loc[D["first"], k].isna()), pct(T.loc[T["first"], k].isna()))
    put("missing", f"{k}: share missing, later firm-years (per cent)", pct(D.loc[~D["first"], k].isna()), pct(T.loc[~T["first"], k].isna()))
    put("missing", f"{k}: share missing, holdout registrants with a development firm-year (per cent)", np.nan, pct(T.loc[T["has_dev"], k].isna()))
    put("missing", f"{k}: share missing, holdout registrants with no development firm-year (per cent)", np.nan, pct(T.loc[~T["has_dev"], k].isna()))
    for v in list(VINTAGE_EDGES) + ["2019 or later"]:
        put("missing", f"{k}: share missing, CIK vintage {v} (per cent)", pct(D.loc[D["vintage"].eq(v), k].isna()), pct(T.loc[T["vintage"].eq(v), k].isna()))

put("first", "share of firm-years that are a registrant's first annual report in the panel (per cent)", pct(D["first"]), pct(T["first"]))
put("first", "firm-years that are a registrant's first annual report in the panel", int(D["first"].sum()), int(T["first"].sum()))
put("first", "registrants", D["cik"].nunique(), T["cik"].nunique())
put("first", "development firm-years filed in 2012, and among them first annual reports in the panel", int(D["obs_year"].astype(int).eq(2012).sum()),
    int((D["first"] & D["obs_year"].astype(int).eq(2012)).sum()), note="holdout column: first reports of 2012")
put("first", "share of firm-years from new registrants, CIK assigned in the filing year or the two before (per cent)", pct(D["new_registrant"]), pct(T["new_registrant"]))
for k in ("ni_change", "int_cover"):
    md, mt = D[D[k].isna()], T[T[k].isna()]
    put("group", f"{k}: firm-years in the missing group", len(md), len(mt))
    put("group", f"{k}: missing group, share that are a registrant's first annual report in the panel (per cent)", pct(md["first"]), pct(mt["first"]))
    put("group", f"{k}: missing group, share that are a first annual report in the panel filed 2009-2012 (per cent)", pct(md["phase_in_first"]), pct(mt["phase_in_first"]))
    put("group", f"{k}: missing group, share from new registrants, CIK assigned in the filing year or the two before (per cent)", pct(md["new_registrant"]), pct(mt["new_registrant"]))
    put("group", f"{k}: missing group, first annual reports in the panel filed 2009-2012: firm-years", int(md["phase_in_first"].sum()), int(mt["phase_in_first"].sum()))
    put("group", f"{k}: missing group, first annual reports in the panel filed 2009-2012: share from new registrants (per cent)",
        pct(md.loc[md["phase_in_first"], "new_registrant"]), pct(mt.loc[mt["phase_in_first"], "new_registrant"]))
    put("group", f"{k}: missing group, share from registrants with no development firm-year (per cent)", np.nan, pct(~mt["has_dev"]))
    put("group", f"{k}: missing group, share from CIK vintage 2019 or later (per cent)", pct(md["vintage"].eq("2019 or later")), pct(mt["vintage"].eq("2019 or later")))
    for yr in range(2020, 2026):
        put("group", f"{k}: share missing, holdout year {yr} (per cent)", np.nan, pct(T.loc[T["obs_year"].eq(yr), k].isna()))

pd.DataFrame(out).to_csv(os.path.join(HERE, "missing_groups.csv"), index=False)
print("wrote missing_groups.csv")
