"""Post hoc: in the rolling origins inside 2012 to 2018, the fall of the logit re-estimated on the four ratios of Z''
against the fall of Z'' with its published coefficients, on the same firm-years, asked for by a twenty-second referee.
The two scores use the same four ratios, so a difference between their falls concerns the weights fitted on the
origin years, not the ratios. Also, with no data read, the fall of Z'' that a binormal model implies if the holdout
years shrink every score's separation in the same proportion as the model's (part 2).

No holdout flag and no gap flag is read: as in zpp_dev.py and refit_subgroups.py, the ratios file is read without its
flag column, the flags are read in a second call restricted to development rows, the script stops if any flag read
belongs to another split, and every flag that is used passes through fit_model.flags(). Only development rows are kept.
The published Z'' is read from model/scored.parquet without its flag column. Nothing in test/ is run or imported.

    python dev_zpp_origins.py          writes dev_zpp_origins.csv (a few minutes)

1. For each origin o in 2013 to 2016, as in devside_gap_terms.py: origin years 2012 to o, year o + 1 skipped, later
   years o + 2 to 2018. On the firm-years with a Z'' in each window:
     the logit on the four ratios of Z'' (the specification of dev_first_fit_benchmarks_dispersion.py, inputs capped
     at the 1st and 99th percentiles of the firm-years it is fitted on): the origin years scored by five
     cross-validated fits on the origin registrants (parts dealt as fit_model.left_out deals them, seed 4), and the
     later years scored by one fit on all origin firm-years with a Z'';
     Z'' with its published coefficients, which is fitted on nothing, on the same firm-years;
     the model (whole pipeline), cross-validated on the origin years and fitted on all origin firm-years, on the same
     firm-years, as in devside_gap_terms.py.
   Each fall is the origin accuracy ratio less the later one. Intervals: 2,000 resamples of the registrants with a
   firm-year in either window, drawn together so that every fall and difference is paired, the fits held fixed (the
   plan's seed), as in devside_gap_terms.py.
2. Binormal arithmetic on accuracy ratios printed in Table 11 (no file read): with equal variances, AR = 2 Phi(d / sqrt 2) - 1.
   If the holdout years multiply the separation d of every score by the factor that takes the model from its
   development to its holdout accuracy ratio on the firm-years with a Z'' (0.756 to 0.653), or the factor that takes
   the re-estimated logit on Z'''s ratios from 0.679 to 0.587, the implied holdout accuracy ratio of Z'' and its fall
   from 0.606 follow.
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
import statsmodels.api as sm
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
ZCOLS = ["z_x1", "z_x2", "z_x3", "z_x4"]
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


assert os.sep + "test" + os.sep not in os.path.realpath(PATH), "opens nothing in test/"
fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))

R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
assert fm.OUTCOME not in R.columns
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
assert F["split"].eq("development").all(), "a flag outside the development years was read"
dev = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev, "cik"].values).all() and (F["period_end"].values == R.loc[dev, "period_end"].values).all()
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "benchmark"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
D = R[dev].reset_index(drop=True)
zpub = S.loc[dev, "benchmark"].to_numpy(float)
del R, S                                                                 # no holdout or gap row is kept
D[fm.OUTCOME] = F[fm.OUTCOME].astype(float).values
D["obs_year"] = pd.to_numeric(D["obs_year"])
assert D["split"].eq("development").all() and len(D) == 28093
y_all = fm.flags(D).to_numpy()                                           # refuses any row that is not a development row
assert int(y_all.sum()) == 218


def zratios(X):
    """The four ratios of Z'', as dev_first_fit_benchmarks_dispersion.py builds them."""
    it = fm.items_of(X)
    col = lambda n: pd.to_numeric(it[n], errors="coerce").astype(float)
    oll, oll_cur = col("oll").fillna(0.0), col("oll_cur").fillna(0.0)
    A, Dl, C = col("ta") - oll, col("tl") - oll, col("cl") - oll_cur
    A = A.where(A > 0)
    f = pd.DataFrame(index=X.index)
    f["z_x1"], f["z_x2"], f["z_x3"], f["z_x4"] = (col("ca") - C) / A, col("re") / A, col("ebit") / A, col("eq") / Dl.where(Dl > 0)
    return f.replace([np.inf, -np.inf], np.nan)


Z = zratios(D)
has = Z[ZCOLS].notna().all(axis=1).to_numpy()
assert (has == np.isfinite(zpub)).all(), "Z'' and its four ratios exist on the same firm-years"
assert int(has.sum()) == 23635 and int(y_all[has].sum()) == 195


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


def logit_fit(Xtr, ytr):
    lo, hi = Xtr.quantile(0.01), Xtr.quantile(0.99)
    prep = lambda X: sm.add_constant(X.clip(lo, hi, axis=1), has_constant="add")
    fit = sm.Logit(ytr, prep(Xtr)).fit(disp=0, maxiter=300)
    return lambda X: np.asarray(fit.predict(prep(X)), float)


out = []


def put(origin, result, estimate, draws=None, note=""):
    row = {"origin": origin, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{origin:6} {result:78} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


# ---- 1. rolling origins ---------------------------------------------------------------------------------------------------------
for o in (2013, 2014, 2015, 2016):
    io = D["obs_year"].between(2012, o).to_numpy()
    il = D["obs_year"].between(o + 2, 2018).to_numpy()
    O, L = D[io].reset_index(drop=True), D[il].reset_index(drop=True)
    yO, yL = y_all[io], y_all[il]
    # the model, as devside_gap_terms.py
    tables, params, _, _ = fm.learn(O, INPUTS)
    zL, _ = fm.score(L, tables, params)
    m_oot = np.asarray(fm.p_of(zL), float)
    m_cvO = fm.left_out(O, INPUTS).to_numpy()
    # the logit on the four ratios of Z'': parts dealt over origin registrants as fit_model.left_out deals them
    ZO, ZL, hO, hL = Z[io].reset_index(drop=True), Z[il].reset_index(drop=True), has[io], has[il]
    ciks = pd.Series(O["cik"].unique())
    order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
    fold = O["cik"].map(pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())).to_numpy()
    l_cvO = np.full(len(O), np.nan)
    for f_ in range(fm.FOLDS):
        tr, te = hO & (fold != f_), hO & (fold == f_)
        l_cvO[te] = logit_fit(ZO.loc[tr, ZCOLS], yO[tr])(ZO.loc[te, ZCOLS])
    l_oot = np.full(len(L), np.nan)
    l_oot[hL] = logit_fit(ZO.loc[hO, ZCOLS], yO[hO])(ZL.loc[hL, ZCOLS])
    z_O, z_L = -zpub[io], -zpub[il]                                      # ranked by -Z''
    # restrict to the firm-years with a Z''
    keepO, keepL = np.flatnonzero(hO), np.flatnonzero(hL)
    lab = f"{o}"
    put(lab, "origin firm-years with a Z''", keepO.size, note=f"{int(yO[keepO].sum())} default firm-years")
    put(lab, "later firm-years with a Z''", keepL.size, note=f"{int(yL[keepL].sum())} default firm-years")
    put(lab, "origin default firm-years with a Z''", int(yO[keepO].sum()))
    put(lab, "later default firm-years with a Z''", int(yL[keepL].sum()))
    cik_all = pd.Index(pd.unique(np.r_[O["cik"].to_numpy()[keepO], L["cik"].to_numpy()[keepL]]))
    cO, cL = cik_all.get_indexer(O["cik"].to_numpy()[keepO]), cik_all.get_indexer(L["cik"].to_numpy()[keepL])
    G = cik_all.size

    def stats(i, j):
        a = keepO[i]
        b = keepL[j]
        lf = accuracy_ratio(l_cvO[a], yO[a]) - accuracy_ratio(l_oot[b], yL[b])
        zf = accuracy_ratio(z_O[a], yO[a]) - accuracy_ratio(z_L[b], yL[b])
        mf = accuracy_ratio(m_cvO[a], yO[a]) - accuracy_ratio(m_oot[b], yL[b])
        return np.array([accuracy_ratio(l_cvO[a], yO[a]), accuracy_ratio(l_oot[b], yL[b]), accuracy_ratio(z_O[a], yO[a]),
                         accuracy_ratio(z_L[b], yL[b]), accuracy_ratio(m_cvO[a], yO[a]), accuracy_ratio(m_oot[b], yL[b]),
                         lf, zf, mf, lf - zf, mf - zf])

    est = stats(np.arange(keepO.size), np.arange(keepL.size))
    rng = np.random.default_rng(SEED)
    B = np.full((REPS, est.size), np.nan)
    for r_ in range(REPS):
        times = np.bincount(rng.integers(0, G, size=G), minlength=G)
        B[r_] = stats(np.repeat(np.arange(cO.size), times[cO]), np.repeat(np.arange(cL.size), times[cL]))
    names = ["logit on the four ratios of Z'': origin years, cross-validated", "logit on the four ratios of Z'': later years, one fit on the origin years",
             "Z'' published: origin years", "Z'' published: later years",
             "the model: origin years, cross-validated", "the model: later years, one fit on the origin years",
             "fall of the logit on the four ratios of Z''", "fall of Z'' published", "fall of the model",
             "fall of the logit minus fall of Z'' published (paired)", "fall of the model minus fall of Z'' published (paired)"]
    for k, n in enumerate(names):
        put(lab, n, est[k], B[:, k])

# ---- 2. binormal arithmetic on printed accuracy ratios (no file read) -------------------------------------------------------------
d_of = lambda ar: np.sqrt(2) * norm.ppf((1 + ar) / 2)                     # separation of an equal-variance binormal score
ar_of = lambda d: 2 * norm.cdf(d / np.sqrt(2)) - 1
for ref, (a_dev, a_hold) in {"the model on the firm-years with a Z'' (0.756 to 0.653)": (0.756, 0.653),
                             "the logit on the four ratios of Z'' (0.679 to 0.587)": (0.679, 0.587)}.items():
    k = d_of(a_hold) / d_of(a_dev)
    ar_h = ar_of(k * d_of(0.606))
    put("binormal", f"shrink factor of the separation, {ref}", k)
    put("binormal", f"implied holdout accuracy ratio of Z'' published, {ref}", ar_h)
    put("binormal", f"implied fall of Z'' published from 0.606, {ref}", 0.606 - ar_h)

pd.DataFrame(out).to_csv(os.path.join(HERE, "dev_zpp_origins.csv"), index=False)
print("wrote dev_zpp_origins.csv")
