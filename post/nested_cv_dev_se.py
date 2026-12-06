"""Post hoc: the standard error of the development left-out accuracy ratio by nested cross-validation. Asked for by a
seventeenth referee. Development firm-years only: the ratios file is read with a filter on the development split, and
every flag passes through fit_model.flags(), which stops the script if any other row reaches it. No holdout or gap row
is read, and nothing in test/ is run or imported.

    python nested_cv_dev_se.py      writes nested_cv_dev_se.csv (a few minutes)

Why. The interval of the development figure, 0.745, resamples registrants with the left-out scores held fixed. Each
left-out fit was trained on the other firm-years of the same sample, so the scored firm-years are not independent of
the fits, and Bates, Hastie and Tibshirani (2024) show that the naive interval of a cross-validated estimate can
under-cover. Their nested cross-validation estimates the mean squared error of the cross-validated estimate directly.

The algorithm (their Algorithm 1, with the accuracy ratio in place of a mean loss). For each of REPS repetitions, the
development registrants are dealt at random into K = 5 parts. For each part k:
    a_in   the inner cross-validated accuracy ratio: the four other parts are each scored by a fit (tables and logit) on
           the remaining three, and the four sets of scores are pooled, as the paper pools its left-out scores;
    a_out  the accuracy ratio on part k of one fit on all four other parts;
    v_k    the sampling variance of a_out, from RESAMPLES resamples of the registrants of part k with the scores fixed.
The estimate of the mean squared error is  MSE = mean_k (a_in - a_out)^2 - mean_k v_k,  over all REPS x K parts, and
the standard error of a five-part cross-validated estimate on the full sample is  sqrt((K - 1) / K) sqrt(MSE), the
factor scaling a variance of order 1/n from four fifths of the sample to all of it. As the authors recommend, the
estimate is also reported bounded below by the naive standard error and above by sqrt(K) times it. The naive standard
error is that of the paper (registrants resampled 2,000 times, scores fixed), read from after_opening.csv.

A fit here is the paper's pipeline (fit_model.fit_transform for each input, then the logit by maximum likelihood); the
clustered covariance, which changes no coefficient, is not computed, for speed.
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
K, REPS, RESAMPLES, SEED0 = 5, 200, 200, 1701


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


def fit_score(train, test):
    """The pipeline fitted on `train` (development rows), linear scores of `test`."""
    y = fm.flags(train)
    tables = {k: fm.fit_transform(train[k], y, fm.CONFIG["groups"], fm.CONFIG["prior_rows"]) for k in INPUTS}
    T = pd.DataFrame({k: fm.apply_transform(tables[k], train[k]) for k in INPUTS}, index=train.index)
    X = sm.add_constant(T.astype(float), has_constant="add")
    res = sm.Logit(y.to_numpy(float), X).fit(disp=0, maxiter=200)
    z, _ = fm.score(test, tables, res.params)
    return z.to_numpy()


out = []


def put(part, result, estimate, note=""):
    out.append({"part": part, "result": result, "estimate": estimate, "note": note})
    print(f"{part:8} {result:95} {estimate:10.5f}  {note}", flush=True)


D = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), filters=[("split", "==", "development")]).reset_index(drop=True)
assert len(D) == 28093 and D["split"].eq("development").all()
y_all = fm.flags(D).to_numpy()                                   # refuses any row that is not a development row
assert int(y_all.sum()) == 218

# check: the paper's own left-out fits are reproduced by this fitting function
ciks = pd.Series(D["cik"].unique())
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
fold_pub = D["cik"].map(pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())).to_numpy()
z_pub = np.full(len(D), np.nan)
for f in range(fm.FOLDS):
    z_pub[fold_pub == f] = fit_score(D[fold_pub != f], D[fold_pub == f])
ar_cv = accuracy_ratio(z_pub, y_all)
put("check", "development left-out accuracy ratio, published assignment, refitted here", ar_cv)

a_in_all, a_out_all, v_all, rep_of = [], [], [], []
for rep in range(REPS):
    rng = np.random.default_rng(SEED0 + rep)
    o = rng.permutation(len(ciks))
    fold = D["cik"].map(pd.Series(np.arange(len(ciks)) % K, index=ciks.iloc[o].to_numpy())).to_numpy()
    for k in range(K):
        inner = np.flatnonzero(fold != k)
        outer = np.flatnonzero(fold == k)
        z_in = np.full(inner.size, np.nan)
        for j in [f for f in range(K) if f != k]:
            te = fold[inner] == j
            z_in[te] = fit_score(D.iloc[inner[~te]], D.iloc[inner[te]])
        a_in = accuracy_ratio(z_in, y_all[inner])
        z_out = fit_score(D.iloc[inner], D.iloc[outer])
        y_out = y_all[outer]
        a_out = accuracy_ratio(z_out, y_out)
        codes, uniq = pd.factorize(D["cik"].to_numpy()[outer])
        G = uniq.size
        draws = np.empty(RESAMPLES)
        for b in range(RESAMPLES):
            times = np.bincount(rng.integers(0, G, size=G), minlength=G)
            idx = np.repeat(np.arange(codes.size), times[codes])
            draws[b] = accuracy_ratio(z_out[idx], y_out[idx])
        a_in_all.append(a_in); a_out_all.append(a_out); v_all.append(np.nanvar(draws, ddof=1)); rep_of.append(rep)
    print(f"repetition {rep + 1} of {REPS} done", flush=True)

a_in_all, a_out_all, v_all, rep_of = map(np.asarray, (a_in_all, a_out_all, v_all, rep_of))
sq = (a_in_all - a_out_all) ** 2
mse = sq.mean() - v_all.mean()
se_naive = float(pd.read_csv(os.path.join(HERE, "after_opening.csv")).query("result == 'development, left-out'")["se"].iloc[0])
se_ncv = np.sqrt((K - 1) / K * max(mse, 0.0))
se_bounded = min(max(se_ncv, se_naive), np.sqrt(K) * se_naive)
# Monte Carlo error of the estimate: the spread of the per-repetition estimates
per_rep = np.array([np.sqrt((K - 1) / K * max(sq[rep_of == r].mean() - v_all[rep_of == r].mean(), 0.0)) for r in range(REPS)])
mse_rep = np.array([sq[rep_of == r].mean() - v_all[rep_of == r].mean() for r in range(REPS)])
mse_mc = mse_rep.std(ddof=1) / np.sqrt(REPS)
ncv_mean = a_in_all.mean()
bias = (1 + (K - 2) / K) * (ncv_mean - ar_cv)

put("ncv", "repetitions", REPS)
put("ncv", "parts in all (repetitions times five)", sq.size)
put("ncv", "mean of (inner cross-validated minus outer accuracy ratio) squared", sq.mean())
put("ncv", "mean sampling variance of the outer accuracy ratio", v_all.mean())
put("ncv", "estimated mean squared error of a cross-validated accuracy ratio on four fifths of the sample", mse)
put("ncv", "Monte Carlo standard error of that estimate, over repetitions", mse_mc)
put("ncv", "naive standard error: registrants resampled, scores fixed (after_opening.csv)", se_naive)
put("ncv", "nested cross-validation standard error, full sample: sqrt((K - 1) / K) sqrt(MSE)", se_ncv)
put("ncv", "the same, bounded by the naive standard error and sqrt(K) times it", se_bounded)
put("ncv", "ratio of the nested to the naive standard error", se_ncv / se_naive)
put("ncv", "mean inner cross-validated accuracy ratio (four fifths of the sample)", ncv_mean)
put("ncv", "mean outer accuracy ratio of one part", a_out_all.mean())
put("ncv", "bias estimate of Bates, Hastie and Tibshirani: (1 + (K - 2)/K) (nested mean - cross-validated)", bias)
put("ncv", "lowest per-repetition standard error", per_rep.min())
put("ncv", "highest per-repetition standard error", per_rep.max())

pd.DataFrame(out).to_csv(os.path.join(HERE, "nested_cv_dev_se.csv"), index=False)
print("wrote nested_cv_dev_se.csv")
