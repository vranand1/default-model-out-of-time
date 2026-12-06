"""Post hoc: how far the registrants whose CIK dates from 2019 or later overlap the development years in measured
covariates, and what covariate shift alone predicts for them. Asked for by a sixteenth referee. No holdout flag and no
gap flag is read: the ratios file is read without its flag column, the flags are read in a second call restricted to
development rows, and every flag that is used passes through fit_model.flags(). Holdout firm-years enter only through
their covariates. Nothing in test/ is run or imported.

    python cohort_overlap.py        writes cohort_overlap.csv (a few minutes)

The cohort. A holdout firm-year belongs to the post-2018 cohort if its registrant's CIK was assigned in 2019 or later,
dated by the accession edges of registrant_age.py. No development firm-year can belong to it, under any dating, since a
development firm-year was filed by 2018. That is a fact about a calendar label. The question here is whether the
cohort's measured covariates lie inside the support of the development firm-years.

Covariates, as the reweighting of covshift.py: each input's fifth among development firm-years or a missing class, the
fifth of log total assets less lease liability, the industry division and the years since the CIK was assigned in four
bins (0 to 2, 3 to 5, 6 to 10, 11 or more). The vintage itself is left out.

1. The period classifier of covshift.py (holdout against development). Where do the cohort's fitted odds fall in the
   distribution of the development firm-years' odds: the share of cohort firm-years whose odds exceed the largest, and
   the 99th percentile of, the development odds; and the share of development firm-years whose odds are at least the
   cohort's median.
2. A classifier of the cohort against development firm-years, on the same covariates. Its accuracy ratio says how
   well the covariates tell the cohort from the development years. Its odds reweight the development firm-years to
   the cohort's covariates: the effective numbers of firm-years and default firm-years (Kish, 1965), the share of the
   cohort beyond the largest development odds, and the development left-out accuracy ratio so weighted, which is what
   covariate shift alone predicts for the cohort. The same for the holdout registrants with no development firm-year.
   Intervals: 2,000 resamples of development registrants with the classifier held fixed (the plan's seed).
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
ra = load_module("registrant_age", os.path.join(HERE, "registrant_age.py"))


def accuracy_ratio(risk, flag, w=None):
    """2 AUC - 1, ties counted one half; with weights, each pair weighted by w_i w_j (as covshift.py)."""
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    w = np.ones_like(r) if w is None else np.asarray(w, float)
    u, inv = np.unique(r, return_inverse=True)
    w1 = np.bincount(inv, weights=w * f, minlength=u.size)
    w0 = np.bincount(inv, weights=w * (1 - f), minlength=u.size)
    W1, W0 = w1.sum(), w0.sum()
    if W1 == 0 or W0 == 0:
        return np.nan
    below = np.cumsum(w0) - w0
    return float(2 * (w1 * (below + 0.5 * w0)).sum() / (W1 * W0) - 1)


def kish(w):
    w = np.asarray(w, float)
    return float(w.sum() ** 2 / (w ** 2).sum())


out = []


def put(part, result, estimate, draws=None, note=""):
    row = {"part": part, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{part:10} {result:95} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


# ---- the rows: covariates of both periods, flags of development rows only (as covshift.py) ----------------------------------
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")
R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
dev_rows = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev_rows, "cik"].values).all() and (F["period_end"].values == R.loc[dev_rows, "period_end"].values).all()
R[fm.OUTCOME] = np.nan
R.loc[dev_rows, fm.OUTCOME] = F[fm.OUTCOME].astype(float).values
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
assert R.loc[~R["split"].eq("development"), fm.OUTCOME].isna().all(), "a flag outside the development years was read"
R["pd_left_out"] = S["pd_left_out"].values
R["obs_year"] = pd.to_numeric(R["obs_year"])
A = ra.ages(R)
R["age_bin"] = A["cik_age_bin"].values
R["vintage"] = ra.vintage(R["cik"])
D = R[R["split"].eq("development")].reset_index(drop=True)
H = R[R["split"].eq("test")].drop(columns=[fm.OUTCOME]).reset_index(drop=True)   # holdout: covariates only
assert len(D) == 28093 and len(H) == 23027 and fm.OUTCOME not in H.columns
y = fm.flags(D).to_numpy()
assert int(y.sum()) == 218
risk = D["pd_left_out"].to_numpy()
cohort = H["vintage"].eq("2019 or later").to_numpy()
no_dev = (~H["cik"].isin(set(D["cik"]))).to_numpy()
assert not D["vintage"].eq("2019 or later").any() and not (cohort & ~no_dev).any()

division = lambda sic: pd.cut(pd.to_numeric(sic, errors="coerce"), [-1, 999, 1499, 1799, 3999, 4999, 5199, 5999, 8999, 9999],
                              labels=["agri", "mining", "construction", "manufacturing", "transport_util", "wholesale", "retail", "services", "public"]).astype(str)
cuts = {k: np.nanquantile(D[k].astype(float), [0.2, 0.4, 0.6, 0.8]) for k in INPUTS}
size_cuts = np.quantile(np.log(D["item_ta"].astype(float) - D["item_oll"].astype(float).fillna(0).clip(lower=0)).replace(-np.inf, np.nan).dropna(),
                        [0.2, 0.4, 0.6, 0.8])


def design(X):
    cols = {}
    for k in INPUTS:
        v = X[k].astype(float)
        cols[k] = np.where(v.isna(), "missing", pd.Series(np.searchsorted(cuts[k], v.fillna(0), side="right")).astype(str))
    a = X["item_ta"].astype(float) - X["item_oll"].astype(float).fillna(0).clip(lower=0)
    cols["size"] = pd.Series(np.searchsorted(size_cuts, np.log(a.where(a > 0)).fillna(-99))).astype(str).to_numpy()
    cols["division"] = division(X["sic"]).to_numpy()
    cols["age"] = X["age_bin"].astype(str).to_numpy()
    return pd.DataFrame(cols)


def classifier(Xd, Xo):
    """Logit of the other group (1) against development (0) on dummies of the covariates; fitted probabilities."""
    both = pd.concat([Xd, Xo], ignore_index=True)
    Z = pd.get_dummies(both, drop_first=True, dtype=float)
    Z = Z.loc[:, Z.iloc[: len(Xd)].sum() > 0]                                # a class with no development firm-year is dropped
    Z = sm.add_constant(Z, has_constant="add")
    t = np.r_[np.zeros(len(Xd)), np.ones(len(Xo))]
    fit = sm.Logit(t, Z).fit(disp=0, maxiter=500, method="lbfgs")
    p = np.asarray(fit.predict(Z))
    return p[: len(Xd)], p[len(Xd):]


Xd, Xh = design(D), design(H)

# ---- 0. the cohort described, no flag ------------------------------------------------------------------------------------------
put("cohort", "holdout firm-years from registrants of CIK vintage 2019 or later (accession edges, per cent)", 100 * cohort.mean(), note=f"{int(cohort.sum())} firm-years")
put("cohort", "holdout firm-years of the cohort", int(cohort.sum()))
put("cohort", "holdout registrants of the cohort", H.loc[cohort, "cik"].nunique())
put("cohort", "firm-years of registrants with no development firm-year from the cohort (per cent)", 100 * cohort[no_dev].mean(), note=f"{int(cohort.sum())} of {int(no_dev.sum())}")
for v in ra.AGE_BINS:
    put("cohort", f"cohort firm-years {v} years after the CIK was assigned (per cent)", 100 * float((H.loc[cohort, 'age_bin'] == v).mean()))
for v in ra.AGE_BINS[:2]:
    m = (D["age_bin"] == v).to_numpy()
    put("support", f"development firm-years {v} years after the CIK was assigned", int(m.sum()), note=f"{int(y[m].sum())} default firm-years")
    put("support", f"development default firm-years {v} years after the CIK was assigned", int(y[m].sum()))

# ---- 1. the period classifier: where the cohort's odds fall among the development odds ------------------------------------------
pd_, ph = classifier(Xd, Xh)
od, oh = pd_ / (1 - pd_), ph / (1 - ph)
oc = oh[cohort]
put("period", "accuracy ratio of the period classifier", accuracy_ratio(np.r_[pd_, ph], np.r_[np.zeros(len(D)), np.ones(len(H))]))
put("period", "cohort firm-years with odds above the largest development odds (per cent)", 100 * float((oc > od.max()).mean()))
put("period", "cohort firm-years with odds above the 99th percentile of the development odds (per cent)", 100 * float((oc > np.percentile(od, 99)).mean()))
put("period", "other holdout firm-years with odds above the 99th percentile of the development odds (per cent)", 100 * float((oh[~cohort] > np.percentile(od, 99)).mean()))
put("period", "development firm-years with odds at least the cohort's median odds (per cent)", 100 * float((od >= np.median(oc)).mean()))
put("period", "development firm-years with odds at least the median odds of the other holdout firm-years (per cent)", 100 * float((od >= np.median(oh[~cohort])).mean()))

# ---- 2. a classifier of each group against the development firm-years, and the reweighting it implies ---------------------------
codes, uniq = pd.factorize(D["cik"])
G = uniq.size
ar0 = accuracy_ratio(risk, y)
for name, m in (("cohort", cohort), ("no development firm-year", no_dev)):
    qd, qo = classifier(Xd, Xh[m].reset_index(drop=True))
    put(name, "accuracy ratio of the classifier of this group against development firm-years",
        accuracy_ratio(np.r_[qd, qo], np.r_[np.zeros(len(D)), np.ones(int(m.sum()))]))
    w = qd / (1 - qd)
    w = w / w.mean()
    oo = qo / (1 - qo)
    put(name, "group firm-years with odds above the largest development odds (per cent)", 100 * float((oo > (qd / (1 - qd)).max()).mean()))
    put(name, "group firm-years with odds above the 99th percentile of the development odds (per cent)", 100 * float((oo > np.percentile(qd / (1 - qd), 99)).mean()))
    put(name, "effective development firm-years, reweighted to this group (Kish)", kish(w))
    put(name, "effective development default firm-years, reweighted to this group (Kish)", kish(w[y == 1]))
    put(name, "largest weight (mean 1)", float(w.max()))
    rng = np.random.default_rng(SEED)
    B = np.full((REPS, 2), np.nan)
    for b in range(REPS):
        times = np.bincount(rng.integers(0, G, size=G), minlength=G)
        i = np.repeat(np.arange(codes.size), times[codes])
        B[b] = accuracy_ratio(risk[i], y[i], w[i]), accuracy_ratio(risk[i], y[i]) - accuracy_ratio(risk[i], y[i], w[i])
    arw = accuracy_ratio(risk, y, w)
    put(name, "development left-out accuracy ratio, reweighted to this group's covariates", arw, B[:, 0], note="classifier held fixed")
    put(name, "unweighted minus reweighted", ar0 - arw, B[:, 1], note="paired; classifier held fixed")

pd.DataFrame(out).to_csv(os.path.join(HERE, "cohort_overlap.csv"), index=False)
print("wrote cohort_overlap.csv")
