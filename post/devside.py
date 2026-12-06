"""Two post-hoc checks asked for by a ninth referee, on development firm-years only. No holdout flag and no gap flag
is read: every flag passes through fit_model.flags(), which stops the script if a row other than a development row
reaches it, and the holdout and gap rows are dropped before any step. Nothing in test/ is run or imported.

    python devside.py              writes devside.csv (several minutes)

1. Rolling-origin pseudo out-of-time tests inside 2012 to 2018. For each origin o, the pipeline (tables and logit, the
   published inputs) is fitted on observation years 2012 to o, year o + 1 is left out as 2019 is left out of the
   paper's test, and years o + 2 to 2018 are scored. The same firm-years are also scored by the paper's left-out fits
   (in period), and the two accuracy ratios are compared on the same resamples of registrants (2,000, the plan's seed).
   The origin o = 2015 with scoring years 2017 and 2018 is the check already in devcheck.csv.
2. The left-out accuracy ratio of the development firm-years (0.745 with the published assignment, seed 4) repeated
   over 25 other random assignments of registrants to the five parts, seeds 101 to 125, each part scored by a fit on
   the other four, tables included.
"""
import importlib.util
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))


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
    print(f"{part:10} {result:80} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
R["pd_left_out"] = S["pd_left_out"].values
D = R[R["split"].eq("development")].reset_index(drop=True)      # every other row is dropped here, before any step
del R, S
assert len(D) == 28093
y_all = fm.flags(D).to_numpy()                                 # refuses any row that is not a development row

# ---- 1. rolling origins -----------------------------------------------------------------------------------------------
for o in (2013, 2014, 2015, 2016):
    fit_rows = D[D["obs_year"].between(2012, o)].reset_index(drop=True)
    ev = D["obs_year"].between(o + 2, 2018).to_numpy()
    eval_rows = D[ev].reset_index(drop=True)
    tables, params, _, _ = fm.learn(fit_rows, INPUTS)
    z, _ = fm.score(eval_rows, tables, params)
    p_oot = fm.p_of(z)
    y_ev, p_in = y_all[ev], eval_rows["pd_left_out"].to_numpy()
    lab = f"origin {o}: fitted 2012 to {o}, scored {o + 2} to 2018"
    put("rolling", f"{lab}: fit firm-years", len(fit_rows), note=f"{int(fm.flags(fit_rows).sum())} default firm-years")
    put("rolling", f"{lab}: scored firm-years", len(eval_rows), note=f"{int(y_ev.sum())} default firm-years")
    put("rolling", f"{lab}: scored default firm-years", int(y_ev.sum()))
    codes, uniq = pd.factorize(eval_rows["cik"])
    G = uniq.size
    rng = np.random.default_rng(SEED)
    B = np.full((REPS, 2), np.nan)
    for b in range(REPS):
        times = np.bincount(rng.integers(0, G, size=G), minlength=G)
        idx = np.repeat(np.arange(codes.size), times[codes])
        B[b] = accuracy_ratio(p_in[idx], y_ev[idx]), accuracy_ratio(p_oot[idx], y_ev[idx])
    ar_in, ar_oot = accuracy_ratio(p_in, y_ev), accuracy_ratio(p_oot, y_ev)
    put("rolling", f"{lab}: accuracy ratio, left-out fits (in period)", ar_in, B[:, 0])
    put("rolling", f"{lab}: accuracy ratio, out of time", ar_oot, B[:, 1])
    put("rolling", f"{lab}: out of time minus in period (paired)", ar_oot - ar_in, B[:, 1] - B[:, 0])

# ---- 2. the left-out accuracy ratio over other assignments of registrants to parts ------------------------------------
ciks = pd.Series(D["cik"].unique())
ars = []
for seed in range(101, 126):
    order = np.random.default_rng(seed).permutation(len(ciks))
    fold_of = pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())
    fold = D["cik"].map(fold_of)
    p = pd.Series(np.nan, index=D.index)
    for f in range(fm.FOLDS):
        tr, te = D[fold != f], D[fold == f]
        tables, params, _, _ = fm.learn(tr, INPUTS)
        z, _ = fm.score(te, tables, params)
        p[te.index] = fm.p_of(z)
    ars.append(accuracy_ratio(p.to_numpy(), y_all))
    print(f"seed {seed}: {ars[-1]:.4f}", flush=True)
ars = np.array(ars)
put("folds", "left-out accuracy ratio, published assignment (seed 4)", accuracy_ratio(D["pd_left_out"].to_numpy(), y_all))
put("folds", "left-out accuracy ratio over 25 assignments: mean", ars.mean())
put("folds", "left-out accuracy ratio over 25 assignments: standard deviation", ars.std(ddof=1))
put("folds", "left-out accuracy ratio over 25 assignments: lowest", ars.min())
put("folds", "left-out accuracy ratio over 25 assignments: highest", ars.max())

pd.DataFrame(out).to_csv(os.path.join(HERE, "devside.csv"), index=False)
print("wrote devside.csv")
