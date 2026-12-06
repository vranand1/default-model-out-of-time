"""Post hoc: intervals for the development shares of Table 8, asked for by a thirteenth referee. No holdout flag and no
gap flag is read: the ratios file is read through fit_model.load(), which blanks every flag outside the development
years, and every flag passes through fit_model.flags(), which refuses any other row. The scores are read from
model/scored.parquet without its flag column. Nothing in test/ is run or imported.

    python table8_dev.py            writes table8_dev.csv (about a minute)

On the 23,635 development firm-years with a Z'' (195 default firm-years), each scored by the fit that left out its
registrant: the share of default firm-years in the riskiest tenth and fifth by the model and by Z'' (ranked by -Z''),
and the model minus Z'', with 95% percentile intervals over 2,000 resamples of development registrants (the plan's
seed). The holdout shares of Table 8 come from the frozen output of the holdout evaluation; their intervals would need
a new read of the holdout outcomes and are not computed here.
"""
import importlib.util
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))

R = fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out", "benchmark"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
dev = R["split"].eq("development").to_numpy()
D = R[dev].reset_index(drop=True)
y = fm.flags(D).to_numpy()
p = S.loc[dev, "pd_left_out"].to_numpy(float)
z = S.loc[dev, "benchmark"].to_numpy(float)
has = np.isfinite(z)
cik, y, p, z = D["cik"].to_numpy()[has], y[has], p[has], z[has]


def shares(idx):
    t10m, t5m, _ = fm.capture(p[idx], y[idx])
    t10z, t5z, _ = fm.capture(-z[idx], y[idx])
    return np.array([t10m, t5m, t10z, t5z, t10m - t10z, t5m - t5z])


names = ["model, riskiest tenth (per cent)", "model, riskiest fifth (per cent)", "Z'', riskiest tenth (per cent)",
         "Z'', riskiest fifth (per cent)", "model minus Z'', riskiest tenth (points)", "model minus Z'', riskiest fifth (points)"]
est = shares(np.arange(y.size))
codes, uniq = pd.factorize(pd.Series(cik))
groups = [np.flatnonzero(codes == g) for g in range(len(uniq))]
rng = np.random.default_rng(SEED)
draws = []
for _ in range(REPS):
    idx = np.concatenate([groups[g] for g in rng.integers(0, len(groups), len(groups))])
    draws.append(shares(idx))
draws = np.array(draws)
rows = [{"result": "development firm-years with a Z''", "estimate": int(y.size)},
        {"result": "default firm-years among them", "estimate": int(y.sum())}]
for k, n in enumerate(names):
    rows.append({"result": n, "estimate": est[k], "low": np.percentile(draws[:, k], 2.5), "high": np.percentile(draws[:, k], 97.5),
                 "se": draws[:, k].std(ddof=1), "resamples": REPS})
    print(f"{n:46} {est[k]:7.2f}  ({rows[-1]['low']:.2f} to {rows[-1]['high']:.2f})")
pd.DataFrame(rows).to_csv(os.path.join(HERE, "table8_dev.csv"), index=False)
print("wrote table8_dev.csv")
