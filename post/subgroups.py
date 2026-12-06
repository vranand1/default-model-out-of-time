"""Post hoc: the development left-out accuracy ratio by subgroup. Asked for by an eleventh referee; the age splits
revised after a fifteenth. No holdout flag and no gap flag is read: the ratios file is read without its flag column,
the flags are read in a second call restricted to development rows, the analysis keeps development firm-years only,
and every flag passes through fit_model.flags(). Nothing in test/ is run or imported.

    python subgroups.py             writes subgroups.csv (about two minutes)

Four splits of development firm-years, each scored by the fit that left out its registrant:
  1. new registrants, whose CIK was assigned in the filing year or one of the two before (registrant_age.py), against
     the rest. Until the fifteenth report this split was a registrant's first firm-year in the sample of 2012 on,
     which counted every firm-year of 2012 as a first one;
  2. the firm-years filed 2013 to 2018 only: a registrant's first annual report in the panel against its later ones.
     Machine-readable figures were required of every filer by then, so a first report in the panel filed in 2013 or
     later is a first annual report (registrant_age.py); the reports of 2012 are left out because that cannot be told;
  3. inside against outside the missing group of the change in net income;
  4. inside against outside the missing group of interest cover.
For each: the accuracy ratio within each subgroup, and their paired difference, with 95% percentile intervals over
2,000 resamples of development registrants (the plan's seed). Within a missing group the transform of that input is
constant, so the ranking there rests on the other five inputs.

What the splits are for. The holdout years hold more of each group the model may rank worse: first firm-years of
new registrants, and firm-years with interest cover missing. If those groups are ranked worse already in the
development years, part of the out-of-time fall is a change of mix that a development-side measurement predicts.
"""
import importlib.util
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
ra = load_module("registrant_age", os.path.join(HERE, "registrant_age.py"))


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


out = []


def put(part, result, estimate, draws=None, note=""):
    row = {"part": part, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{part:14} {result:84} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")
R = pd.read_parquet(PATH, columns=["cik", "period_end", "split", "obs_year", "accn", "ni_change", "int_cover"])
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
R["pd_left_out"] = S["pd_left_out"].values
R["obs_year"] = pd.to_numeric(R["obs_year"])
A = ra.ages(R)                                                              # filing records only, no flag
R["new_registrant"] = (R["obs_year"] - A["cik_year"]).le(2).values
R["first_report"] = ra.first_report_flag(R)                                 # one per registrant at most
D = R[R["split"].eq("development")].reset_index(drop=True)
assert len(D) == 28093 and (F["cik"].values == D["cik"].values).all() and (F["period_end"].values == D["period_end"].values).all()
D[fm.OUTCOME] = F[fm.OUTCOME].astype(float).values                          # development flags only
y = fm.flags(D).to_numpy()
risk = D["pd_left_out"].to_numpy()
put("check", "left-out accuracy ratio, all development firm-years (0.745 in the paper)", accuracy_ratio(risk, y))

late = D["obs_year"].ge(2013).to_numpy()                                    # split 2 is read on 2013 to 2018 only
splits = {
    "new registrant": (D["new_registrant"].to_numpy(), "new registrant (CIK assigned in the filing year or the two before)", "older registrants"),
    "first report": (np.where(late, D["first_report"].to_numpy(), np.nan), "first annual report in the panel, filed 2013-2018", "later annual reports, filed 2013-2018"),
    "change in NI": (D["ni_change"].isna().to_numpy(), "change in net income missing", "change in net income present"),
    "interest cover": (D["int_cover"].isna().to_numpy(), "interest cover missing", "interest cover present"),
}
put("counts", "development registrants", D["cik"].nunique())
put("counts", "development firm-years that are a registrant's first annual report in the panel (one per registrant at most)", int(D["first_report"].sum()))
put("counts", "development firm-years filed in 2012", int(D["obs_year"].eq(2012).sum()))
put("counts", "development firm-years filed 2013-2018", int(late.sum()))
codes, uniq = pd.factorize(D["cik"])
G = uniq.size
rng = np.random.default_rng(SEED)
B = {k: np.full((REPS, 2), np.nan) for k in splits}
in1 = {k: np.asarray(m, float) == 1 for k, (m, _, _) in splits.items()}      # inside the subgroup
in0 = {k: np.asarray(m, float) == 0 for k, (m, _, _) in splits.items()}      # outside it, within the split
for b in range(REPS):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    i = np.repeat(np.arange(codes.size), times[codes])
    for k, (m, _, _) in splits.items():
        mi, ni = in1[k][i], in0[k][i]
        B[k][b] = accuracy_ratio(risk[i][mi], y[i][mi]), accuracy_ratio(risk[i][ni], y[i][ni])
for k, (m0, a, c) in splits.items():
    m, nm = in1[k], in0[k]
    put(k, f"{a}: firm-years", int(m.sum()), note=f"default firm-years {int(y[m].sum())}")
    put(k, f"{c}: firm-years", int(nm.sum()), note=f"default firm-years {int(y[nm].sum())}")
    put(k, f"{a}: default firm-years", int(y[m].sum()))
    put(k, f"{c}: default firm-years", int(y[nm].sum()))
    put(k, f"{a}: default firm-years per 1,000", 1000 * float(y[m].mean()))
    put(k, f"{c}: default firm-years per 1,000", 1000 * float(y[nm].mean()))
    e1, e0 = accuracy_ratio(risk[m], y[m]), accuracy_ratio(risk[nm], y[nm])
    put(k, f"{a}: left-out accuracy ratio", e1, B[k][:, 0])
    put(k, f"{c}: left-out accuracy ratio", e0, B[k][:, 1])
    put(k, f"{a} minus {c} (paired)", e1 - e0, B[k][:, 0] - B[k][:, 1])

pd.DataFrame(out).to_csv(os.path.join(HERE, "subgroups.csv"), index=False)
print("wrote subgroups.csv")
