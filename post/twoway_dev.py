"""Post hoc: the crossed registrant-by-year resampling of the primary interval, set beside two-way clustering, on
development firm-years only. Asked for by a twenty-third referee.

Registrants span years, so resampling registrants and years together (dev_refit_years.py and the holdout side of
holdout_inperiod_stops_bootstrap.py: a firm-year is kept as often as its registrant is drawn times as often as its
year is drawn) is a crossed design, the pigeonhole bootstrap of Owen (2007). Its variance counts the firm-year part
more than once, so the year part that the paper takes as the difference of two bootstrap variances, registrants and
years less registrants alone, also holds firm-year noise. Two-way clustering (Cameron, Gelbach and Miller, 2011)
instead adds the registrant and the year variances and subtracts the firm-year one. This script runs all four
resampling designs on the development firm-years with their cross-validated scores held fixed, where each is cheap,
so that the two year parts can be compared on the same data.

No holdout flag and no gap flag is read: as in zpp_dev.py, the ratios file is read without its flag column, the flags
are read in a second call restricted to development rows, and every flag used passes through fit_model.flags(). The
scores are read from model/scored.parquet without its flag column. Nothing in test/ is run or imported.

    python twoway_dev.py            writes twoway_dev.csv (about a minute)

Designs, 2,000 resamples each with the plan's seed, the accuracy ratio of the 28,093 development firm-years ranked by
their cross-validated scores:
    firm-years               firm-years drawn independently with replacement
    registrants              registrants drawn with replacement, each bringing all its firm-years
    years                    the seven development years drawn with replacement, each bringing all its firm-years
    registrants and years    both, crossed: a firm-year kept (registrant draws) times (year draws) times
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
assert fm.OUTCOME not in R.columns
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
assert F["split"].eq("development").all(), "a flag outside the development years was read"
dev = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev, "cik"].values).all() and (F["period_end"].values == R.loc[dev, "period_end"].values).all()
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()

D = F.reset_index(drop=True)
y = fm.flags(D).to_numpy()                                               # refuses any row that is not a development row
assert y.size == 28093 and int(y.sum()) == 218
p = S.loc[dev, "pd_left_out"].to_numpy(float)
year = pd.to_numeric(R.loc[dev, "obs_year"]).to_numpy().astype(int)
del R
YEARS = np.arange(2012, 2019)
assert set(np.unique(year)) == set(YEARS)
year_idx = year - 2012
codes, uniq = pd.factorize(D["cik"])


def ar(rep):
    """The accuracy ratio with firm-year i counted rep[i] times (ties count one half)."""
    i = np.repeat(np.arange(y.size), rep)
    return 2 * fm.auc(p[i], y[i]) - 1


est = ar(np.ones(y.size, dtype=int))
assert abs(est - 0.7445032295223599) < 1e-9, "the cross-validated accuracy ratio differs from the paper's 0.745"

rng = np.random.default_rng(SEED)
draws = {k: np.empty(REPS) for k in ("firm-years", "registrants", "years", "registrants and years")}
for b in range(REPS):
    reg = np.bincount(rng.integers(0, uniq.size, size=uniq.size), minlength=uniq.size)[codes]
    yr = np.bincount(rng.integers(0, YEARS.size, size=YEARS.size), minlength=YEARS.size)[year_idx]
    fy = np.bincount(rng.integers(0, y.size, size=y.size), minlength=y.size)
    draws["firm-years"][b] = ar(fy)
    draws["registrants"][b] = ar(reg)
    draws["years"][b] = ar(yr)
    draws["registrants and years"][b] = ar(reg * yr)

v = {k: float(np.var(d, ddof=1)) for k, d in draws.items()}
rows = [{"result": "development firm-years", "estimate": int(y.size)},
        {"result": "default firm-years among them", "estimate": int(y.sum())},
        {"result": "cross-validated accuracy ratio, scores fixed", "estimate": est}]
for k in draws:
    rows.append({"result": f"standard error, {k} resampled", "estimate": float(np.sqrt(v[k])), "resamples": REPS})
for k in draws:
    rows.append({"result": f"variance, {k} resampled", "estimate": v[k], "resamples": REPS})
pig = v["registrants and years"] - v["registrants"]                        # the paper's split of the crossed design
cgm = v["years"] - v["firm-years"]                                         # the year part of two-way clustering
rows += [
    {"result": "year part, crossed design: registrants and years less registrants alone", "estimate": pig},
    {"result": "year part, two-way clustering: years less firm-years", "estimate": cgm},
    {"result": "two-way clustered variance: registrants plus years less firm-years", "estimate": v["registrants"] + cgm},
    {"result": "two-way clustered standard error", "estimate": float(np.sqrt(v["registrants"] + cgm))},
    {"result": "crossed design less (registrants plus years plus firm-years), the excess the pigeonhole bootstrap is expected to show near zero",
     "estimate": v["registrants and years"] - v["registrants"] - v["years"] - v["firm-years"]},
    {"result": "year part, two-way clustering over year part, crossed design", "estimate": cgm / pig},
]
pd.DataFrame(rows).to_csv(os.path.join(HERE, "twoway_dev.csv"), index=False)
for r in rows:
    print(f"{r['result'][:100]:100} {r['estimate']:.6g}")
print("wrote twoway_dev.csv")
