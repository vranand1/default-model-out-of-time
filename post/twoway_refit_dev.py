"""Post hoc: the two remaining resampling designs of two-way clustering for the refitted development side of the fall,
on development firm-years only. Asked for by a twenty-fourth referee.

dev_refit_years.py refits the pipeline on development resamples of registrants, and of registrants and years crossed.
The crossed design counts the firm-year variance more than once, so its year part (registrants and years less
registrants alone) holds firm-year noise as well as year variance. twoway_dev.py measured the four designs with the
cross-validated scores held fixed. This script measures the two designs that dev_refit_years.py did not run, years
alone and firm-years alone, with the pipeline refitted on every resample, so that the year part of the refitted
development accuracy ratio can be split as two-way clustering splits it (Cameron, Gelbach and Miller, 2011):

    crossed year part      = (registrants and years) - (registrants)       about the year variance plus the firm-year variance
    year variance          = (years)
    two-way year component = (years) - (firm-years)

No holdout flag and no gap flag is read: as in dev_refit_years.py and twoway_dev.py, the ratios file is read without
its flag column, the flags are read in a second call restricted to development rows, the script stops if any flag
read belongs to another split, and every flag that is used passes through fit_model.flags(). Only development rows are
kept for the refits. Nothing in test/ is run or imported. The registrant and crossed variances are read from
dev_refit_years.csv, a saved output of development firm-years only.

    python twoway_refit_dev.py          writes twoway_refit_dev.csv (a few minutes; 12 workers)

Designs, REPS resamples each with the plan's seed (resample b uses the generator seeded with [5, b, k], k = 1 for
years and 2 for firm-years):

    years         the seven development years drawn with replacement, each bringing all its firm-years
    firm-years    the 28,093 development firm-years drawn independently with replacement

On each resample fit_model.left_out() refits the transform tables and the logit on four of five parts and scores the
fifth, the parts assigned by ORIGINAL registrant, as in dev_refit_years.py, so no copy of a firm-year helps score
another. The approximate 95% interval of the two-way year component treats the year variance, an average over seven
years, as a variance estimate with six degrees of freedom (the chi-squared interval behind the Satterthwaite step of
the paper's primary interval), multiplied by 7/6 as the paper's year parts are, and the firm-year variance, from
28,093 firm-years, as exact.
"""
import importlib.util
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(v, "1")

import numpy as np
import pandas as pd
import pyarrow.parquet as pq
from scipy.stats import chi2

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = int(os.environ.get("TWOWAY_REFIT_REPS", 2000)), 5          # SEED is the plan's
WORKERS = 12
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")
DESIGNS = {"years": 1, "firm-years": 2}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


assert os.sep + "test" + os.sep not in os.path.realpath(PATH), "opens nothing in test/"
fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))

# ---- the rows: development only, flags read in a call that returns development rows alone ----------------------------------
R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
assert fm.OUTCOME not in R.columns
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
assert F["split"].eq("development").all(), "a flag outside the development years was read"
dev = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev, "cik"].values).all() and (F["period_end"].values == R.loc[dev, "period_end"].values).all()
D = R[dev].reset_index(drop=True)
del R                                                                    # no holdout or gap row is kept
D[fm.OUTCOME] = F[fm.OUTCOME].astype(float).values
D["obs_year"] = pd.to_numeric(D["obs_year"])
assert D["split"].eq("development").all() and len(D) == 28093
y = fm.flags(D).to_numpy()                                               # refuses any row that is not a development row
assert int(y.sum()) == 218
YEARS = np.arange(2012, 2019)
assert set(D["obs_year"].unique()) == set(YEARS)
year_idx = (D["obs_year"].to_numpy() - 2012).astype(int)


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


def cv_ar(i):
    """The cross-validated accuracy ratio of the rows i (with repeats), the pipeline refitted, parts by original registrant."""
    X = D.iloc[i].reset_index(drop=True)                                 # keeps each copy's original CIK
    p = fm.left_out(X, INPUTS)
    return accuracy_ratio(p.to_numpy(), fm.flags(X).to_numpy())


def draw(job):
    mode, b = job
    rng = np.random.default_rng([SEED, b, DESIGNS[mode]])
    if mode == "years":
        rep = np.bincount(rng.integers(0, YEARS.size, size=YEARS.size), minlength=YEARS.size)[year_idx]
    else:
        rep = np.bincount(rng.integers(0, y.size, size=y.size), minlength=y.size)
    i = np.repeat(np.arange(y.size), rep)
    try:
        return mode, b, cv_ar(i)
    except (SystemExit, Exception) as e:                                 # a fit that fails is left out and counted
        print(f"{mode} resample {b} failed: {e}", file=sys.stderr, flush=True)
        return mode, b, np.nan


if __name__ == "__main__":
    t0 = time.time()
    est = accuracy_ratio(fm.left_out(D, INPUTS).to_numpy(), y)
    assert abs(est - 0.7445032295223599) < 1e-9, "the cross-validated accuracy ratio differs from the paper's 0.745"
    prev = pd.read_csv(os.path.join(HERE, "dev_refit_years.csv")).set_index("result")
    se_r = float(prev.loc["registrants: cross-validated development accuracy ratio, pipeline refitted, parts by original registrant", "se"])
    se_ry = float(prev.loc["registrants and years: cross-validated development accuracy ratio, pipeline refitted, parts by original registrant", "se"])
    jobs = [(m, b) for m in DESIGNS for b in range(REPS)]
    res = {m: np.full(REPS, np.nan) for m in DESIGNS}
    with ProcessPoolExecutor(WORKERS) as ex:
        for k, (m, b, a) in enumerate(ex.map(draw, jobs, chunksize=2)):
            res[m][b] = a
            if k % 200 == 199:
                print(f"  {k + 1} of {len(jobs)} resamples, {time.time() - t0:.0f} s", flush=True)
    out = [{"result": "cross-validated development accuracy ratio, point estimate", "estimate": est}]
    var = {"registrants": se_r ** 2, "registrants and years": se_ry ** 2}
    for m, x in res.items():
        ok = x[~np.isnan(x)]
        var[m] = ok.var(ddof=1)
        out.append({"result": f"{m}: cross-validated development accuracy ratio, pipeline refitted, parts by original registrant",
                    "estimate": est, "low": np.percentile(ok, 2.5), "high": np.percentile(ok, 97.5), "se": float(np.sqrt(var[m])),
                    "resamples": ok.size, "failed": int(np.isnan(x).sum())})
        print(f"{m:12} se {np.sqrt(var[m]):.5f}  ({out[-1]['low']:.4f} to {out[-1]['high']:.4f})  n {ok.size}", flush=True)
    G = YEARS.size
    crossed = var["registrants and years"] - var["registrants"]
    twoway = var["years"] - var["firm-years"]
    twoway_c = G / (G - 1) * var["years"] - var["firm-years"]
    lo = (G - 1) * G / (G - 1) * var["years"] / chi2.ppf(0.975, G - 1) - var["firm-years"]
    hi = (G - 1) * G / (G - 1) * var["years"] / chi2.ppf(0.025, G - 1) - var["firm-years"]
    out += [
        {"result": "variance, registrants resampled (dev_refit_years.csv)", "estimate": var["registrants"]},
        {"result": "variance, registrants and years resampled (dev_refit_years.csv)", "estimate": var["registrants and years"]},
        {"result": "variance, years resampled", "estimate": var["years"]},
        {"result": "variance, firm-years resampled", "estimate": var["firm-years"]},
        {"result": "year part, crossed design: registrants and years less registrants alone", "estimate": crossed},
        {"result": "crossed year part less the firm-year variance", "estimate": crossed - var["firm-years"]},
        {"result": "crossed design less (registrants plus years plus firm-years)", "estimate": var["registrants and years"] - var["registrants"] - var["years"] - var["firm-years"]},
        {"result": "two-way year component: years less firm-years", "estimate": twoway},
        {"result": "two-way year component, years multiplied by 7/6", "estimate": twoway_c},
        {"result": "two-way year component, years multiplied by 7/6: approximate 95% interval, low end (chi-squared, 6 df)", "estimate": lo},
        {"result": "two-way year component, years multiplied by 7/6: approximate 95% interval, high end (chi-squared, 6 df)", "estimate": hi},
        {"result": "years in the development period", "estimate": int(G)},
        {"result": "run time, seconds", "estimate": round(time.time() - t0)},
        {"result": "resamples per design", "estimate": REPS},
    ]
    pd.DataFrame(out).to_csv(os.path.join(HERE, "twoway_refit_dev.csv"), index=False)
    for r in out:
        print(f"{r['result'][:100]:100} {r['estimate']:.6g}")
    print(f"wrote twoway_refit_dev.csv in {time.time() - t0:.0f} s")
