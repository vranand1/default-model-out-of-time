"""Post hoc: the reweighted development accuracy ratio split into pairs within and across the two registrant groups of
Table 5. Asked for by a seventeenth referee, to test on development data why the pooled reweighting predicts no fall
while the reweighting to registrants with no development firm-year predicts one. No holdout flag and no gap flag is
read: as in cohort_overlap.py, the ratios file is read without its flag column, the flags are read in a second call
restricted to development rows, and every flag that is used passes through fit_model.flags(). Holdout firm-years enter
only through their covariates. Nothing in test/ is run or imported.

    python reweight_within_cross.py     writes reweight_within_cross.csv (a few minutes)

The holdout covariate distribution is a mixture of its two groups: p_h(x) = pi p_new(x) + (1 - pi) p_old(x), with
"new" the registrants with no development firm-year, "old" the rest and pi = 6,645 / 23,027 their share of holdout
firm-years. A classifier of each group against the development firm-years, on the covariates of cohort_overlap.py,
gives each development firm-year i two density ratios, r_new(i) and r_old(i), each scaled to mean 1 over development
firm-years. The mixture weight is omega(i) = pi r_new(i) + (1 - pi) r_old(i). Weighting each pair of a default i and a
non-default j by omega(i) omega(j), the weighted AUC splits exactly into four terms,

    AUC = sum over g, g' in {new, old} of  W(g, g') AUC(g, g'),
    W(g, g') = pi_g pi_g' (sum of r_g over defaults) (sum of r_g' over non-defaults) / ((sum of omega over defaults) (sum of omega over non-defaults)),

where AUC(g, g') weights each default by r_g and each non-default by r_g'. AUC(new, new) is the prediction for the
ranking within the new group (the 0.612 of Table 15, up to the classifier), AUC(old, old) within the old group, and the
two cross terms rank defaults of one group against non-defaults of the other, as the pooled holdout figure does. The
weights W show how much of the pooled figure each kind of pair carries. Intervals: 2,000 resamples of development
registrants with the classifiers held fixed (the plan's seed).
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
ra = load_module("registrant_age", os.path.join(HERE, "registrant_age.py"))


def auc_w(risk, flag, w1, w0):
    """Weighted AUC: each default weighted by w1, each non-default by w0, ties counted one half."""
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    u, inv = np.unique(r, return_inverse=True)
    a = np.bincount(inv, weights=w1 * f, minlength=u.size)
    b = np.bincount(inv, weights=w0 * (1 - f), minlength=u.size)
    A, B = a.sum(), b.sum()
    below = np.cumsum(b) - b
    return float((a * (below + 0.5 * b)).sum() / (A * B))


out = []


def put(part, result, estimate, draws=None, note=""):
    row = {"part": part, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{part:8} {result:90} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


# ---- the rows, as cohort_overlap.py ---------------------------------------------------------------------------------------------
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
R["age_bin"] = ra.ages(R)["cik_age_bin"].values
D = R[R["split"].eq("development")].reset_index(drop=True)
H = R[R["split"].eq("test")].drop(columns=[fm.OUTCOME]).reset_index(drop=True)   # holdout: covariates only
assert len(D) == 28093 and len(H) == 23027 and fm.OUTCOME not in H.columns
y = fm.flags(D).to_numpy()
assert int(y.sum()) == 218
risk = D["pd_left_out"].to_numpy()
new = (~H["cik"].isin(set(D["cik"]))).to_numpy()
pi_new = float(new.mean())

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


def ratio(Xd, Xo):
    """Density ratio of the other group to development, at each development firm-year, scaled to mean 1."""
    both = pd.concat([Xd, Xo], ignore_index=True)
    Z = pd.get_dummies(both, drop_first=True, dtype=float)
    Z = Z.loc[:, Z.iloc[: len(Xd)].sum() > 0]
    Z = sm.add_constant(Z, has_constant="add")
    t = np.r_[np.zeros(len(Xd)), np.ones(len(Xo))]
    q = np.asarray(sm.Logit(t, Z).fit(disp=0, maxiter=500, method="lbfgs").predict(Z))[: len(Xd)]
    w = q / (1 - q)
    return w / w.mean()


Xd, Xh = design(D), design(H)
r_new = ratio(Xd, Xh[new].reset_index(drop=True))
r_old = ratio(Xd, Xh[~new].reset_index(drop=True))
put("setup", "share of holdout firm-years from registrants with no development firm-year, pi", pi_new)


def split(i=None):
    rr, yy, rn, ro = (risk, y, r_new, r_old) if i is None else (risk[i], y[i], r_new[i], r_old[i])
    c = {"new": pi_new * rn, "old": (1 - pi_new) * ro}
    om = c["new"] + c["old"]
    S1, S0 = (om * yy).sum(), (om * (1 - yy)).sum()
    res = {}
    for g in ("new", "old"):
        for h in ("new", "old"):
            res[f"W {g} {h}"] = (c[g] * yy).sum() * (c[h] * (1 - yy)).sum() / (S1 * S0)
            res[f"AR {g} {h}"] = 2 * auc_w(rr, yy, c[g], c[h]) - 1
    res["AR mixture"] = 2 * auc_w(rr, yy, om, om) - 1
    res["AR unweighted"] = 2 * auc_w(rr, yy, np.ones_like(rr), np.ones_like(rr)) - 1
    res["fall predicted, mixture"] = res["AR unweighted"] - res["AR mixture"]
    res["AR cross, weighted mean"] = (res["W new old"] * res["AR new old"] + res["W old new"] * res["AR old new"]) / (res["W new old"] + res["W old new"])
    res["AR within, weighted mean"] = (res["W new new"] * res["AR new new"] + res["W old old"] * res["AR old old"]) / (res["W new new"] + res["W old old"])
    res["cross minus within"] = res["AR cross, weighted mean"] - res["AR within, weighted mean"]
    res["cross pairs' share of the weight"] = res["W new old"] + res["W old new"]
    return res


est = split()
codes, uniq = pd.factorize(D["cik"])
G = uniq.size
rng = np.random.default_rng(SEED)
draws = {k: [] for k in est}
for b in range(REPS):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    i = np.repeat(np.arange(codes.size), times[codes])
    s = split(i)
    for k in est:
        draws[k].append(s[k])
labels = {
    "AR new new": "accuracy ratio, defaults and non-defaults both weighted to the new group (within new)",
    "AR old old": "accuracy ratio, both weighted to the old group (within old)",
    "AR new old": "accuracy ratio, defaults weighted to the new group, non-defaults to the old (cross)",
    "AR old new": "accuracy ratio, defaults weighted to the old group, non-defaults to the new (cross)",
    "W new new": "share of the pair weight, within new",
    "W old old": "share of the pair weight, within old",
    "W new old": "share of the pair weight, new defaults against old non-defaults",
    "W old new": "share of the pair weight, old defaults against new non-defaults",
    "AR mixture": "accuracy ratio reweighted to the holdout mixture of the two groups",
    "AR unweighted": "accuracy ratio, unweighted",
    "fall predicted, mixture": "unweighted minus mixture-reweighted: the fall predicted",
    "AR within, weighted mean": "accuracy ratio of the within pairs, weighted mean of the two",
    "AR cross, weighted mean": "accuracy ratio of the cross pairs, weighted mean of the two",
    "cross minus within": "cross pairs minus within pairs",
    "cross pairs' share of the weight": "share of the pair weight carried by cross pairs",
}
for k, lab in labels.items():
    put("split", lab, est[k], draws[k], note="classifiers held fixed")

pd.DataFrame(out).to_csv(os.path.join(HERE, "reweight_within_cross.csv"), index=False)
print("wrote reweight_within_cross.csv")
