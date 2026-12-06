"""Goodness of fit of the published logit (Table 4), on DEVELOPMENT rows only. No gap or test flag is read.

    python fit_stats.py            writes fit_stats.csv

The log-likelihood uses the in-sample probability of model/scored.parquet (column pd) and the development flags of
ratios/ratios.parquet. The null model has a constant only, the flagged share of the development rows. McFadden's
pseudo-R-squared is 1 - LL / LL0.
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
KEY = ["cik", "period_end"]
s = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=KEY + ["split", "pd"])
f = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=KEY + ["split", "default_flag"])
s = s[s["split"].eq("development")].merge(f[f["split"].eq("development")][KEY + ["default_flag"]], on=KEY, validate="one_to_one")
y, p = s["default_flag"].to_numpy(float), s["pd"].to_numpy(float)
ll = float(np.sum(y * np.log(p) + (1 - y) * np.log(1 - p)))
pbar = y.mean()
ll0 = float(np.sum(y * np.log(pbar) + (1 - y) * np.log(1 - pbar)))
k = 7
rows = [("development rows", len(y)), ("flagged rows", int(y.sum())), ("registrants", s["cik"].nunique()),
        ("log-likelihood", ll), ("log-likelihood, constant only", ll0), ("McFadden pseudo R-squared", 1 - ll / ll0),
        ("likelihood-ratio statistic, 6 degrees of freedom", 2 * (ll - ll0)), ("parameters", k), ("AIC", -2 * ll + 2 * k)]
out = pd.DataFrame(rows, columns=["result", "value"])
out.to_csv(os.path.join(HERE, "fit_stats.csv"), index=False)
print(out.to_string(index=False))
