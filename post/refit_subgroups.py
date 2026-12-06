"""Post hoc: intervals for the subgroup and mixture reweightings of Table 15 with the density-ratio classifiers refitted
on each resample. Asked for by an eighteenth referee: cohort_overlap.py and reweight_within_cross.py held their
classifiers fixed, so their intervals left out the error of the estimated weights, which covshift.py had added for the
pooled row only. No holdout flag and no gap flag is read: as in cohort_overlap.py, the ratios file is read without its
flag column, the flags are read in a second call restricted to development rows, and every flag that is used passes
through fit_model.flags(). Holdout firm-years enter only through their covariates. Nothing in test/ is run or imported.

    python refit_subgroups.py          writes refit_subgroups.csv (about half an hour on twelve cores; 2,000 resamples)

What is resampled. Each resample draws development registrants and holdout registrants with replacement, each bringing
all its firm-years, as the refitted rows of covshift.py do. On each resample every classifier is refitted on the drawn
firm-years, with the covariates of cohort_overlap.py (each input's fifth among the original development firm-years or
a missing class, the fifth of log assets less lease liability, the industry division, the registrant age in four bins):

    all holdout firm-years against development           the pooled row of Table 15 (as covshift.py, more resamples)
    the same on the six input classes only               the inputs-only row
    holdout registrants with no development firm-year    the row for that group, and the "new" term of the mixture
    holdout registrants with a development firm-year     the "old" term of the mixture
    the post-2018 cohort (CIK vintage 2019 or later)     the cohort row

A registrant's group and vintage are fixed attributes of the registrant, read from the full samples, so they do not
change from resample to resample; the mixture share pi is the drawn holdout share of the "new" group. The point
estimates are those of covshift.py, cohort_overlap.py and reweight_within_cross.py (checked below); only the intervals
are new. Intervals are 95% percentile intervals; differences are paired over the same resamples.
"""
import importlib.util
import os
import sys
from concurrent.futures import ProcessPoolExecutor

for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(v, "1")

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = int(os.environ.get("REFIT_REPS", 2000)), 5
WORKERS = 12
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
    if A == 0 or B == 0:
        return np.nan
    below = np.cumsum(b) - b
    return float((a * (below + 0.5 * b)).sum() / (A * B))


def ar_w(risk, flag, w):
    return 2 * auc_w(risk, flag, w, w) - 1


# ---- the rows, as cohort_overlap.py ---------------------------------------------------------------------------------------------
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")
R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
dev_rows = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev_rows, "cik"].values).all() and (F["period_end"].values == R.loc[dev_rows, "period_end"].values).all()
R[fm.OUTCOME] = np.nan
R.loc[dev_rows, fm.OUTCOME] = F[fm.OUTCOME].astype(float).values           # development flags only
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
assert R.loc[~R["split"].eq("development"), fm.OUTCOME].isna().all(), "a flag outside the development years was read"
R["pd_left_out"] = S["pd_left_out"].values
R["obs_year"] = pd.to_numeric(R["obs_year"])
R["age_bin"] = ra.ages(R)["cik_age_bin"].values
R["vintage"] = ra.vintage(R["cik"])
D = R[R["split"].eq("development")].reset_index(drop=True)
H = R[R["split"].eq("test")].drop(columns=[fm.OUTCOME]).reset_index(drop=True)   # holdout: covariates only
assert len(D) == 28093 and len(H) == 23027 and fm.OUTCOME not in H.columns
y = fm.flags(D).to_numpy()                                                   # the only flags read: development
assert int(y.sum()) == 218
risk = D["pd_left_out"].to_numpy()
new = (~H["cik"].isin(set(D["cik"]))).to_numpy()
cohort = H["vintage"].eq("2019 or later").to_numpy()
assert not (cohort & ~new).any()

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


Xd, Xh = design(D), design(H)
# one dummy matrix over both periods, so a resample only selects rows; classes are then dropped per resample
DUM = pd.get_dummies(pd.concat([Xd, Xh], ignore_index=True), drop_first=True, dtype=float)
INPUT_COLS = [c for c in DUM.columns if c.split("_")[0] in {"roa", "leverage", "ebitda", "int", "wc", "ni"}]
assert set(c.rsplit("_", 1)[0] for c in INPUT_COLS) == set(INPUTS)
Zd_all, Zh_all = DUM.iloc[: len(D)].to_numpy(), DUM.iloc[len(D):].to_numpy()
COLS = list(DUM.columns)
IN_IDX = np.array([COLS.index(c) for c in INPUT_COLS])


def ratio(Zd, Zo, maxiter=500):
    """Density ratio of the other group to development at each development row, scaled to mean 1. A class with no
    development row in the draw is dropped, as in cohort_overlap.py; so is a class absent from both groups."""
    keep = (Zd.sum(0) > 0) & (Zd.sum(0) < len(Zd))
    Z = np.vstack([Zd[:, keep], Zo[:, keep]])
    Z = np.column_stack([np.ones(len(Z)), Z])
    t = np.r_[np.zeros(len(Zd)), np.ones(len(Zo))]
    q = np.asarray(sm.Logit(t, Z).fit(disp=0, maxiter=maxiter, method="lbfgs").predict(Z))[: len(Zd)]
    w = q / (1 - q)
    return w / w.mean()


def stats(i, j):
    """Every quantity on one draw: i development rows, j holdout rows."""
    Zd, Zh = Zd_all[i], Zh_all[j]
    rr, yy = risk[i], y[i]
    nj, cj = new[j], cohort[j]
    w_all = ratio(Zd, Zh, 200)                                               # covshift.py used maxiter 200 for this one
    w_in = ratio(Zd[:, IN_IDX], Zh[:, IN_IDX], 200)
    r_new = ratio(Zd, Zh[nj])
    r_old = ratio(Zd, Zh[~nj])
    r_coh = ratio(Zd, Zh[cj])
    one = np.ones_like(rr)
    ar0 = ar_w(rr, yy, one)
    res = {"AR unweighted": ar0}
    for k, w in (("pooled", w_all), ("inputs only", w_in), ("no development firm-year", r_new), ("cohort", r_coh)):
        res[f"AR {k}"] = ar_w(rr, yy, w)
        res[f"fall {k}"] = ar0 - res[f"AR {k}"]
    pi = float(nj.mean())
    c = {"new": pi * r_new, "old": (1 - pi) * r_old}
    om = c["new"] + c["old"]
    S1, S0 = (om * yy).sum(), (om * (1 - yy)).sum()
    for g in ("new", "old"):
        for h in ("new", "old"):
            res[f"W {g} {h}"] = (c[g] * yy).sum() * (c[h] * (1 - yy)).sum() / (S1 * S0)
            res[f"AR {g} {h}"] = 2 * auc_w(rr, yy, c[g], c[h]) - 1
    res["AR mixture"] = 2 * auc_w(rr, yy, om, om) - 1
    res["fall mixture"] = ar0 - res["AR mixture"]
    cross = (res["W new old"] * res["AR new old"] + res["W old new"] * res["AR old new"]) / (res["W new old"] + res["W old new"])
    within = (res["W new new"] * res["AR new new"] + res["W old old"] * res["AR old old"]) / (res["W new new"] + res["W old old"])
    res["cross minus within"] = cross - within
    return res


cd, ud = pd.factorize(D["cik"])
ch, uh = pd.factorize(H["cik"])


def draw(b):
    rng = np.random.default_rng([SEED, b])
    td = np.bincount(rng.integers(0, ud.size, size=ud.size), minlength=ud.size)
    th = np.bincount(rng.integers(0, uh.size, size=uh.size), minlength=uh.size)
    i = np.repeat(np.arange(cd.size), td[cd])
    j = np.repeat(np.arange(ch.size), th[ch])
    try:
        return stats(i, j)
    except Exception as e:                                                     # a failed fit is left out, as in covshift.py
        print(f"resample {b} failed: {e}", file=sys.stderr, flush=True)
        return None


if __name__ == "__main__":
    est = stats(np.arange(len(D)), np.arange(len(H)))
    for k, v in est.items():
        print(f"{k:40} {v:.4f}", flush=True)
    # the point estimates must be those already printed from covshift.py, cohort_overlap.py and reweight_within_cross.py
    assert abs(est["AR unweighted"] - 0.7445032295223599) < 1e-9
    assert abs(est["AR no development firm-year"] - 0.6124815003781534) < 1e-6
    assert abs(est["AR cohort"] - 0.6008492306827407) < 1e-6
    assert abs(est["AR mixture"] - 0.7233144459546483) < 1e-6
    assert abs(est["AR pooled"] - 0.7432604945340024) < 1e-4
    assert abs(est["AR inputs only"] - 0.7206164) < 1e-4
    with ProcessPoolExecutor(WORKERS) as ex:
        draws = [d for d in ex.map(draw, range(REPS), chunksize=4) if d is not None]
    out = []
    for k, v in est.items():
        x = np.array([d[k] for d in draws], float)
        x = x[~np.isnan(x)]
        out.append({"result": k, "estimate": v, "low": np.percentile(x, 2.5), "high": np.percentile(x, 97.5),
                    "se": x.std(ddof=1), "resamples": x.size, "note": "classifiers refitted on each resample of registrants of both periods"})
        print(f"{k:40} {v:8.4f}  ({out[-1]['low']:.4f} to {out[-1]['high']:.4f})  se {out[-1]['se']:.4f}  n {x.size}", flush=True)
    pd.DataFrame(out).to_csv(os.path.join(HERE, "refit_subgroups.csv"), index=False)
    print("wrote refit_subgroups.csv")
