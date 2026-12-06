"""Post hoc: the published Z'' score on the development firm-years, asked for by a nineteenth referee, who wanted the
benchmarks' development and holdout accuracy ratios set beside the model's. Z'' has published coefficients and is
fitted on no year of this sample, so its fall from the development to the holdout firm-years cannot come from an aged
fit. Its holdout accuracy ratio is already in holdout_groups_lags_benchmarks.csv; this script gives the development
side only.

No holdout flag and no gap flag is read: as in refit_subgroups.py, the ratios file is read without its flag column,
the flags are read in a second call restricted to development rows, and every flag used passes through
fit_model.flags(). The scores are read from model/scored.parquet without its flag column. Nothing in test/ is run or
imported.

    python zpp_dev.py            writes zpp_dev.csv (under a minute)

On the 23,635 development firm-years with a Z'' (195 default firm-years): the accuracy ratio of Z'' (firm-years
ranked by -Z''), that of the model's left-out scores on the same firm-years, and the model minus Z'', with 95%
percentile intervals over 2,000 resamples of development registrants (the plan's seed).
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))

R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
dev = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev, "cik"].values).all() and (F["period_end"].values == R.loc[dev, "period_end"].values).all()
assert F["split"].eq("development").all(), "a flag outside the development years was read"
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out", "benchmark"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()

D = F.reset_index(drop=True)
y = fm.flags(D).to_numpy()
assert y.size == 28093 and int(y.sum()) == 218
p = S.loc[dev, "pd_left_out"].to_numpy(float)
z = S.loc[dev, "benchmark"].to_numpy(float)
has = np.isfinite(z)
cik, y, p, z = D["cik"].to_numpy()[has], y[has], p[has], z[has]
assert y.size == 23635 and int(y.sum()) == 195


def ars(idx):
    am, az = 2 * fm.auc(p[idx], y[idx]) - 1, 2 * fm.auc(-z[idx], y[idx]) - 1
    return np.array([am, az, am - az])


names = ["the model's left-out accuracy ratio, development firm-years with a Z''",
         "Z'' with its published coefficients: accuracy ratio, development firm-years with a Z''",
         "the model minus Z'', development firm-years with a Z'' (paired)"]
est = ars(np.arange(y.size))
assert abs(est[0] - 0.7562805198214755) < 1e-9, "the model's accuracy ratio on these rows differs from dev_first_fit_benchmarks_dispersion.csv"
codes, uniq = pd.factorize(pd.Series(cik))
groups = [np.flatnonzero(codes == g) for g in range(len(uniq))]
rng = np.random.default_rng(SEED)
draws = np.array([ars(np.concatenate([groups[g] for g in rng.integers(0, len(groups), len(groups))])) for _ in range(REPS)])
rows = [{"result": "development firm-years with a Z''", "estimate": int(y.size)},
        {"result": "default firm-years among them", "estimate": int(y.sum())}]
for k, n in enumerate(names):
    rows.append({"result": n, "estimate": est[k], "low": np.percentile(draws[:, k], 2.5), "high": np.percentile(draws[:, k], 97.5),
                 "se": draws[:, k].std(ddof=1), "resamples": REPS})
    print(f"{n:90} {est[k]:.4f}  ({rows[-1]['low']:.4f} to {rows[-1]['high']:.4f})")
pd.DataFrame(rows).to_csv(os.path.join(HERE, "zpp_dev.csv"), index=False)
print("wrote zpp_dev.csv")
