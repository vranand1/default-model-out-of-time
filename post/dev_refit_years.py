"""Post hoc: the variance of the development side of the fall when development registrants and years are resampled
and the whole pipeline is refitted, asked for by a twenty-second referee. The primary interval for the fall of the
fitting procedure used, for its development side, the standard error of resampling development registrants with the
cross-validated scores held fixed (0.0196): no year was resampled and nothing was refitted. This script supplies the
missing part from development firm-years alone.

No holdout flag and no gap flag is read: as in zpp_dev.py and refit_subgroups.py, the ratios file is read without its
flag column, the flags are read in a second call restricted to development rows, the script stops if any flag read
belongs to another split, and every flag that is used passes through fit_model.flags(). Only development rows are
kept for the refits. Nothing in test/ is run or imported.

    python dev_refit_years.py          writes dev_refit_years.csv (see the run time printed at the end; 12 workers)

What is resampled. Two designs, each with REPS resamples and the plan's seed (resample b uses the generator seeded
with [5, b]):

    registrants              development registrants drawn with replacement, each bringing all its firm-years
    registrants and years    the same, and the seven development years drawn with replacement as well; a firm-year is
                             kept as often as its registrant is drawn times as often as its year is drawn

On each resample the cross-validated accuracy ratio is recomputed from scratch: fit_model.left_out() refits the
transform tables and the logit on four of five parts and scores the fifth. The parts are assigned by ORIGINAL
registrant (every copy of a registrant, from a repeated registrant draw or a repeated year, keeps the registrant's CIK
and so falls in the same part), so no copy of a firm-year can help score another copy, and the development side does
not leak as it did in the joint bootstrap of holdout_inperiod_stops_bootstrap.py. The standard deviation of the
recomputed accuracy ratios over the resamples estimates the standard error of the development accuracy ratio, 0.745,
under each design; the difference of the two variances is the part due to the years.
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

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = int(os.environ.get("DEV_REFIT_REPS", 2000)), 5          # SEED is the plan's
WORKERS = 12
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")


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

codes, uniq = pd.factorize(D["cik"])
rows_of = [np.flatnonzero(codes == g) for g in range(uniq.size)]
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
    rng = np.random.default_rng([SEED, b])
    times = np.bincount(rng.integers(0, uniq.size, size=uniq.size), minlength=uniq.size)
    rep = times[codes]
    if mode == "registrants and years":
        yt = np.bincount(rng.integers(0, YEARS.size, size=YEARS.size), minlength=YEARS.size)
        rep = rep * yt[year_idx]
    i = np.repeat(np.arange(codes.size), rep)
    try:
        return mode, b, cv_ar(i)
    except (SystemExit, Exception) as e:                                 # a fit that fails is left out and counted
        print(f"{mode} resample {b} failed: {e}", file=sys.stderr, flush=True)
        return mode, b, np.nan


if __name__ == "__main__":
    t0 = time.time()
    est = accuracy_ratio(fm.left_out(D, INPUTS).to_numpy(), y)
    assert abs(est - 0.7445032295223599) < 1e-9, "the cross-validated accuracy ratio differs from the paper's 0.745"
    print(f"cross-validated development accuracy ratio {est:.4f}", flush=True)
    jobs = [(m, b) for m in ("registrants", "registrants and years") for b in range(REPS)]
    res = {"registrants": np.full(REPS, np.nan), "registrants and years": np.full(REPS, np.nan)}
    with ProcessPoolExecutor(WORKERS) as ex:
        for k, (m, b, a) in enumerate(ex.map(draw, jobs, chunksize=2)):
            res[m][b] = a
            if k % 100 == 99:
                print(f"  {k + 1} of {len(jobs)} resamples, {time.time() - t0:.0f} s", flush=True)
    out = [{"result": "cross-validated development accuracy ratio, point estimate", "estimate": est}]
    se = {}
    for m, x in res.items():
        ok = x[~np.isnan(x)]
        se[m] = ok.std(ddof=1)
        out.append({"result": f"{m}: cross-validated development accuracy ratio, pipeline refitted, parts by original registrant",
                    "estimate": est, "low": np.percentile(ok, 2.5), "high": np.percentile(ok, 97.5), "se": se[m],
                    "resamples": ok.size, "failed": int(np.isnan(x).sum())})
        print(f"{m:25} se {se[m]:.5f}  ({out[-1]['low']:.4f} to {out[-1]['high']:.4f})  n {ok.size}", flush=True)
    vy = se["registrants and years"] ** 2 - se["registrants"] ** 2
    out.append({"result": "year part of the variance: registrants and years minus registrants alone", "estimate": vy})
    out.append({"result": "years in the development period", "estimate": int(YEARS.size)})
    out.append({"result": "run time, seconds", "estimate": round(time.time() - t0)})
    out.append({"result": "resamples per design", "estimate": REPS})
    pd.DataFrame(out).to_csv(os.path.join(HERE, "dev_refit_years.csv"), index=False)
    print(f"year part {vy:.6f}; wrote dev_refit_years.csv in {time.time() - t0:.0f} s")
