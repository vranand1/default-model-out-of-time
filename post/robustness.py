"""Two robustness checks of the paper, on DEVELOPMENT rows only. No gap or test flag is read.

    python robustness.py           writes robustness.csv (about 10 to 20 minutes)

1. A bootstrap of the whole pipeline. Its coefficient spreads are NOT used in the paper: a coefficient on a transform
   refitted in each resample is a different quantity from the published one (see se_diagnosis.py). The clustered standard errors of
   model/fit_model.py treat each transform table as known. Here the whole pipeline of that script (the transform
   tables and the logit, its function `learn`) is refitted on each of B resamples of registrants, drawn with
   replacement from the development registrants; a registrant drawn twice brings its rows twice. The standard error
   of a coefficient is the standard deviation of its B estimates. Seed and B are fixed below.
2. A re-estimated benchmark (Section 4.2). A logit on the four ratios of Altman's Z'' (the items of `benchmark` in
   model/fit_model.py, lease-adjusted as there), fitted on the development rows that have a Z''. Each ratio is capped
   at the 1st and 99th percentiles of the rows a fit receives. Its accuracy ratio is scored on left-out rows, with
   the five parts of registrants that model/fit_model.py uses for the model's 0.745 (`left_out`: FOLDS, FOLD_SEED),
   and beside it the model's left-out probabilities and the published Z'' on the same rows.
Both use the functions of model/fit_model.py, loaded from that file, so the pipeline is the same one.
"""
import importlib.util
import os
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
B, SEED = 1000, 11

spec = importlib.util.spec_from_file_location("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
fm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fm)

df = fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet"))     # load() blanks every gap and test flag
D = df[df["split"].eq("development")].reset_index(drop=True)
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]   # the six inputs of the fitted model
rows = []

# ---- 1. the bootstrap of the whole pipeline --------------------------------------------------------------------------
_, params, cov, _ = fm.learn(D, INPUTS)
se_cluster = pd.Series(np.sqrt(np.diag(np.asarray(cov))), index=params.index)
ciks = D["cik"].unique()
by_cik = {c: ix for c, ix in D.groupby("cik").indices.items()}
rng = np.random.default_rng(SEED)
draws, failed, t0 = [], 0, time.time()
for b in range(B):
    pick = rng.choice(ciks, size=len(ciks), replace=True)
    idx = np.concatenate([by_cik[c] for c in pick])
    R = D.iloc[idx].reset_index(drop=True)
    R["cik"] = np.repeat(np.arange(len(pick)), [len(by_cik[c]) for c in pick])   # a registrant drawn twice is two clusters
    try:
        _, pb, _, _ = fm.learn(R, INPUTS)
        draws.append(pb)
    except SystemExit:
        failed += 1
    if b % 100 == 99:
        print(f"  {b + 1} resamples, {time.time() - t0:.0f} s", flush=True)
draws = pd.DataFrame(draws)
se_boot = draws.std(ddof=1)
for term in params.index:
    rows.append((f"bootstrap of the whole pipeline: standard error of {term}", round(float(se_boot[term]), 3),
                 f"clustered standard error {se_cluster[term]:.3f}; ratio {se_boot[term] / se_cluster[term]:.2f}"))
rows.append(("bootstrap of the whole pipeline: resamples used", len(draws), f"{failed} failed; seed {SEED}"))
ratio = (se_boot / se_cluster).drop("const")
rows.append(("bootstrap over clustered standard error, six inputs: lowest ratio", round(float(ratio.min()), 2), str(ratio.idxmin())))
rows.append(("bootstrap over clustered standard error, six inputs: highest ratio", round(float(ratio.max()), 2), str(ratio.idxmax())))

# ---- 2. the re-estimated benchmark, left-out -----------------------------------------------------------------------
it = fm.items_of(D)
col = lambda n: pd.to_numeric(it[n], errors="coerce").astype(float)
oll, oll_cur = col("oll").fillna(0.0), col("oll_cur").fillna(0.0)
ta, tl, cl = col("ta") - oll, col("tl") - oll, col("cl") - oll_cur
ta, tl = ta.where(ta > 0), tl.where(tl > 0)
X = pd.DataFrame({"x1": (col("ca") - cl) / ta, "x2": col("re") / ta, "x3": col("ebit") / ta, "x4": col("eq") / tl})
X = X.replace([np.inf, -np.inf], np.nan)
zpub = fm.benchmark(it)
has = X.notna().all(axis=1) & zpub.notna()
assert int(has.sum()) == 23635, int(has.sum())                          # the rows of results_rehearsal.csv with a Z''
y = fm.flags(D)

import statsmodels.api as sm
ciks_all = pd.Series(D["cik"].unique())
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks_all))
fold_of = pd.Series(np.arange(len(ciks_all)) % fm.FOLDS, index=ciks_all.iloc[order].to_numpy())
fold = D["cik"].map(fold_of)
p_alt = pd.Series(np.nan, index=D.index)
for f in range(fm.FOLDS):
    tr, te = has & (fold != f), has & (fold == f)
    lo, hi = X[tr].quantile(0.01), X[tr].quantile(0.99)
    Xt = sm.add_constant(X[tr].clip(lo, hi, axis=1))
    res = sm.Logit(y[tr], Xt).fit(disp=0, maxiter=200)
    p_alt[te] = res.predict(sm.add_constant(X[te].clip(lo, hi, axis=1), has_constant="add"))
model_lo = fm.left_out(D, INPUTS)                                       # the model's own left-out probabilities
ar = lambda r, m: 2 * fm.auc(r[m], y[m]) - 1
rows.append(("development rows with a Z''", int(has.sum()), f"{int(y[has].sum())} flagged"))
rows.append(("left-out accuracy ratio on those rows: the model", round(ar(model_lo, has), 3), "five parts of registrants, as fit_model.py"))
rows.append(("left-out accuracy ratio on those rows: a logit re-estimated on the four Z'' ratios", round(ar(p_alt, has), 3), "same five parts; ratios capped at the 1st and 99th percentiles of each fit's rows"))
rows.append(("accuracy ratio on those rows: Z'' with its published coefficients", round(ar(-zpub, has), 3), "no estimation"))

a_model, a_refit, a_pub = ar(model_lo, has), ar(p_alt, has), ar(-zpub, has)
rows.append(("the model's left-out accuracy ratio minus the re-estimated Z'' logit's", round(a_model - a_refit, 3), "the part of the gap that re-estimation does not close"))
rows.append(("the re-estimated Z'' logit's left-out accuracy ratio minus the published Z''", round(a_refit - a_pub, 3), "the part of the gap that re-estimation closes"))
out = pd.DataFrame(rows, columns=["count", "value", "note"])
out.to_csv(os.path.join(HERE, "robustness.csv"), index=False)
print(out.to_string(index=False))
