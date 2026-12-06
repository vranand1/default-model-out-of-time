"""Post hoc analysis, approved by the author after the holdout evaluation: row (n) of Table IA.C1 (Internet Appendix
IA.C; the row was (q) before the table was relettered), registrants that entered through a special-purpose acquisition
company (de-SPACs), with the holdout accuracy ratio with and without them and their part in the difference of 0.201
between the two registrant groups of Table 3 (Section 7.2).

    python fetch_despac.py                       fetches the EDGAR submissions files first (approved by the author)
    python holdout_posthoc_q_despac_edgar.py     writes holdout_posthoc_q_despac_edgar.csv (about two minutes)

holdout_posthoc_q_despac.py showed that no data on disk flags de-SPACs reliably and stopped before any accuracy ratio.
The author then approved fetching the EDGAR submissions file of every holdout registrant (fetch_despac.py), which
gives each registrant's former names and every filing it made, with the items of each 8-K.

The flag, fixed before any default flag is read (the order of this script):
  broad   an 8-K or 8-K/A reporting Item 5.06 (change in shell company status) filed on or after 1 January 2015.
          A SPAC files it when its merger closes; so does any other shell that acquires an operating business.
  narrow  (the main flag) broad, and in addition either a former name of the SPAC kind (ACQUISITION, ACQ, MERGER,
          SPAC or BLANK CHECK as a word) or a Form 425 (merger communications, which a SPAC's merger produces and an
          ordinary reverse merger into a shell usually does not) filed in the two years up to the first such 8-K.
A flagged registrant's holdout firm-years are all set aside, before and after the merger alike.

What it reads: the holdout default flags of ratios/ratios.parquet (development and holdout rows only, as
holdout_posthoc_g_pairs.py loads them; no gap flag is read; development rows are used only for their registrant
identifiers, which define the two groups), the 2012-2018 fit's probabilities of model/scored.parquet, and
despac/submissions/<cik>.json. Nothing in test/ is run, imported or opened.

Intervals are 95% percentile intervals over 2,000 resamples of holdout registrants with the plan's seed (5), as in
holdout_posthoc_g_pairs.py; a registrant keeps its group and its flag in every resample, and differences are paired
over the same resamples.
"""
import glob
import json
import os
import re
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(HERE, "..")
REPS, SEED = 2000, 5
TEST = os.path.realpath(os.path.join(UP, "test")) + os.sep
SPAC_NAME = re.compile(r"\b(ACQUISITION|ACQ|MERGER|SPAC|BLANK CHECK)\b", re.I)
FROM = pd.Timestamp("2015-01-01")

out = []


def put(result, estimate, draws=None, **extra):
    row = {"item": "(n)", "result": result, "estimate": estimate}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    row.update(extra)
    out.append(row)
    print(f"{result:96} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


# ---- 1. the flag, from the submissions files alone (no default flag is loaded yet) ----------------------------------
S = pd.read_parquet(os.path.join(UP, "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd"])
assert "default_flag" not in S.columns
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
hold = sorted(S.loc[S["split"].eq("test"), "cik"].astype(int).unique())
files = {int(os.path.basename(f)[:10]): f for f in glob.glob(os.path.join(UP, "despac", "submissions", "*.json"))}
missing = [c for c in hold if c not in files]
assert not missing, f"{len(missing)} holdout registrants not yet fetched: run fetch_despac.py"
broad, narrow, by_name, by_425, found = set(), set(), set(), set(), 0
for c in hold:
    d = json.load(open(files[c]))
    found += bool(d["found"])
    f = pd.DataFrame(d["filings"], columns=["form", "filingDate", "items"])
    if f.empty:
        continue
    f["date"] = pd.to_datetime(f["filingDate"], errors="coerce")
    e = f[f["form"].isin(["8-K", "8-K/A"]) & f["items"].fillna("").str.contains(r"\b5\.06\b") & (f["date"] >= FROM)]
    if e.empty:
        continue
    broad.add(c)
    first = e["date"].min()
    name_hit = any(SPAC_NAME.search(x.get("name", "")) for x in d.get("formerNames", []))
    f425 = f[(f["form"] == "425") & (f["date"] <= first) & (f["date"] >= first - pd.Timedelta(days=730))]
    if name_hit:
        by_name.add(c)
    if not f425.empty:
        by_425.add(c)
    if name_hit or not f425.empty:
        narrow.add(c)
put("holdout registrants with a submissions file found on EDGAR", found)
put("broad flag: an 8-K with Item 5.06 filed from 2015", len(broad))
put("of which with a former name of the SPAC kind", len(by_name))
put("of which with a Form 425 in the two years up to the first such 8-K", len(by_425))
put("narrow flag (main): Item 5.06 and a SPAC name or a Form 425", len(narrow))

# ---- 2. the holdout rows (as holdout_posthoc_g_pairs.py) --------------------------------------------------------------
R = pd.read_parquet(os.path.join(UP, "ratios", "ratios.parquet"), columns=["cik", "period_end", "split", "default_flag"])
R = R[R["split"].isin(["development", "test"])].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
dev, test = R["split"].eq("development").to_numpy(), R["split"].eq("test").to_numpy()
T = R[test].reset_index(drop=True)
y = T["default_flag"].astype(float).to_numpy()
p = S.loc[test, "pd"].to_numpy(float)
A = T["cik"].isin(set(R.loc[dev, "cik"])).to_numpy()
cik = T["cik"].astype(int).to_numpy()
codes, uniq = pd.factorize(T["cik"])
assert (y.size, y.sum(), uniq.size) == (23027, 219, 5250), "the headline row of Table 3"


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


def resample(rng):
    times = np.bincount(rng.integers(0, uniq.size, size=uniq.size), minlength=uniq.size)
    return np.repeat(np.arange(codes.size), times[codes])


for label, flagset in (("narrow", narrow), ("broad", broad)):
    D = np.isin(cik, list(flagset))
    for g, m in (("group A", A), ("group B", ~A)):
        put(f"{label}: flagged holdout registrants, {g}", int(len(set(cik[D & m]))), firm_years=int((D & m).sum()), defaults=int(y[D & m].sum()))

    def readings(pp, yy, aa, dd):
        k = ~dd
        allg = [accuracy_ratio(pp, yy), accuracy_ratio(pp[aa], yy[aa]), accuracy_ratio(pp[~aa], yy[~aa])]
        keep = [accuracy_ratio(pp[k], yy[k]), accuracy_ratio(pp[k & aa], yy[k & aa]), accuracy_ratio(pp[k & ~aa], yy[k & ~aa])]
        gap_all, gap_keep = allg[1] - allg[2], keep[1] - keep[2]
        return np.r_[allg, keep, keep[0] - allg[0], gap_all, gap_keep, gap_keep - gap_all, accuracy_ratio(pp[dd], yy[dd])]

    NAMES = ["pooled accuracy ratio, all (0.654 in Table 3)", "group A, all (0.713)", "group B, all (0.512)",
             "pooled accuracy ratio, without flagged registrants", "group A, without flagged", "group B, without flagged",
             "pooled: without flagged minus all", "group A minus group B, all (0.201 in Table 3)",
             "group A minus group B, without flagged", "change in the difference between the groups (without minus all)",
             "accuracy ratio among the flagged registrants' firm-years alone"]
    est = readings(p, y, A, D)
    rng = np.random.default_rng(SEED)
    B = np.full((REPS, len(NAMES)), np.nan)
    for b in range(REPS):
        i = resample(rng)
        B[b] = readings(p[i], y[i], A[i], D[i])
    for k, n in enumerate(NAMES):
        put(f"{label}: {n}", est[k], B[:, k])
    put(f"{label}: share of the difference between the groups that the flagged registrants account for", 1 - est[8] / est[7])

assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"
pd.DataFrame(out).to_csv(os.path.join(HERE, "holdout_posthoc_q_despac_edgar.csv"), index=False)
print("wrote holdout_posthoc_q_despac_edgar.csv")
