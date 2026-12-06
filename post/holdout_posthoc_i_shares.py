"""Post hoc analysis, approved by the author after the holdout evaluation: row (i) of Table IA.C1 (Internet Appendix
IA.C), intervals for the holdout shares of Table 5, the precision of the shares a lender would capture.

    python holdout_posthoc_i_shares.py          writes holdout_posthoc_i_shares.csv (about a minute)

What it reads: the holdout default flags of ratios/ratios.parquet (development and holdout rows only, as
holdout_inperiod_stops_bootstrap.py and holdout_groups_lags_benchmarks.py load them; no gap flag is read), and the
2012-2018 fit's probabilities and the published Z'' of model/scored.parquet. Nothing in test/ is run, imported or
opened, and no other file is read.

Method. On the 21,098 holdout firm-years with a Z'' (205 default firm-years), the share of default firm-years in the
riskiest tenth and fifth by the model (the 2012-2018 fit) and by Z'' (ranked by -Z''), computed by fit_model.capture as
Table 5 is (firm-years tied on a score are shared across the boundary), and the model minus Z''. Intervals are 95%
percentile intervals over 2,000 resamples of holdout registrants, each bringing all its firm-years, with the plan's seed
(5), the resampling of holdout_groups_lags_benchmarks.py. The Monte Carlo error of each interval end and of each
bootstrap standard error is the standard deviation of that quantity over 1,000 resamples of the 2,000 draws.
"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
MC_REPS = 1000                             # resamples of the draws for the Monte Carlo error
TEST = os.path.realpath(os.path.join(HERE, "..", "test")) + os.sep


def load_module(name, path):
    assert not os.path.realpath(path).startswith(TEST), "opens nothing in test/"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))


def resample(codes, G, rng):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    return np.repeat(np.arange(codes.size), times[codes])


def mc_error(v):
    """Monte Carlo standard errors of the 2.5th and 97.5th percentiles and of the standard deviation of the draws."""
    rng = np.random.default_rng([SEED, 1])
    B = np.array([(np.percentile(w, 2.5), np.percentile(w, 97.5), w.std(ddof=1))
                  for w in (v[rng.integers(0, v.size, v.size)] for _ in range(MC_REPS))])
    return B.std(axis=0, ddof=1)


out = []


def put(result, estimate, draws=None, **extra):
    row = {"item": "(i)", "result": result, "estimate": estimate}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        m = mc_error(v)
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size,
                   mc_se_low=m[0], mc_se_high=m[1], mc_se_se=m[2])
    row.update(extra)
    out.append(row)
    print(f"{result:60} {estimate:9.3f}" + (f"  ({row['low']:.2f} to {row['high']:.2f}; se {row['se']:.2f}; MC {m[0]:.2f}, {m[1]:.2f})" if draws is not None else ""), flush=True)


# ---- the rows (as holdout_inperiod_stops_bootstrap.py) ------------------------------------------------------------------
R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=["cik", "period_end", "split", "default_flag"])
R = R[R["split"].isin(["development", "test"])].reset_index(drop=True)
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd", "benchmark"])
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
test = R["split"].eq("test").to_numpy()
y_all = R.loc[test, "default_flag"].astype(float).to_numpy()
assert y_all.size == 23027 and y_all.sum() == 219, "the holdout firm-years and default firm-years of Table 3"
p_all, z_all = S.loc[test, "pd"].to_numpy(float), S.loc[test, "benchmark"].to_numpy(float)
cik_all = R.loc[test, "cik"].to_numpy()
has = np.isfinite(z_all)
p, z, y, cik = p_all[has], z_all[has], y_all[has], cik_all[has]
assert y.size == 21098 and y.sum() == 205, "the holdout firm-years with a Z'' of Table 5"
codes, uniq = pd.factorize(pd.Series(cik))
assert uniq.size == 4897, "the registrants of the Z'' rows of Table 3"
put("holdout firm-years with a Z''", y.size)
put("default firm-years among them", y.sum())
put("registrants among them", uniq.size)


def shares(i):
    t10m, t5m, _ = fm.capture(p[i], y[i])
    t10z, t5z, _ = fm.capture(-z[i], y[i])
    return np.array([t10m, t5m, t10z, t5z, t10m - t10z, t5m - t5z])


names = ["model, riskiest tenth (per cent)", "model, riskiest fifth (per cent)", "Z'', riskiest tenth (per cent)",
         "Z'', riskiest fifth (per cent)", "model minus Z'', riskiest tenth (points)", "model minus Z'', riskiest fifth (points)"]
est = shares(np.arange(y.size))
for k, printed in enumerate([43.4, 71.7, 25.4, 46.8]):
    assert round(est[k], 1) == printed, f"Table 5 prints {printed}; the estimate is {est[k]:.3f}"
rng = np.random.default_rng(SEED)
B = np.full((REPS, len(names)), np.nan)
for b in range(REPS):
    B[b] = shares(resample(codes, uniq.size, rng))
for k, n in enumerate(names):
    put(n, est[k], B[:, k])
assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"
pd.DataFrame(out).to_csv(os.path.join(HERE, "holdout_posthoc_i_shares.csv"), index=False)
print("wrote holdout_posthoc_i_shares.csv")
