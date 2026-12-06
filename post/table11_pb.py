"""The independence range of Table 11 as an exact Poisson-binomial range (added after the fourteenth report).

    python table11_pb.py        writes table11_pb.csv

Reads   ../model/scored.parquet, three columns only: obs_year, split and pd (the fitted probability of the frozen fit).
        No default flag is read.
Writes  table11_pb.csv  for each holdout observation year: firm-years, the sum of the fitted probabilities, and the
        2.5th and 97.5th percentiles of the number of default firm-years if each firm-year defaulted independently with
        its own fitted probability (the Poisson-binomial distribution, computed exactly by convolution); beside them the
        binomial range with the year's mean probability, as the test script computed it.
"""
import csv
import os

import numpy as np
import pandas as pd
from scipy.stats import binom

HERE = os.path.dirname(os.path.abspath(__file__))
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["obs_year", "split", "pd"])
H = S[S["split"].eq("test")]


def pb_pmf(p):
    """Exact Poisson-binomial probabilities of 0..n successes, by sequential convolution."""
    f = np.zeros(len(p) + 1)
    f[0] = 1.0
    for k, q in enumerate(p, 1):
        f[1:k + 1] = f[1:k + 1] * (1 - q) + f[0:k] * q
        f[0] *= 1 - q
    return f


def quantile(pmf, q):
    """The smallest count c with P(X <= c) >= q, the convention of scipy's binomial ppf."""
    return int(np.searchsorted(np.cumsum(pmf), q - 1e-12))


rows = []
for year, g in H.groupby("obs_year"):
    p = g["pd"].to_numpy(float)
    f = pb_pmf(p)
    rows.append({"obs_year": int(year), "rows": len(p), "expected": p.sum(),
                 "pb_low": quantile(f, 0.025), "pb_high": quantile(f, 0.975), "pb_sd": float(np.sqrt((p * (1 - p)).sum())),
                 "binom_low": int(binom.ppf(0.025, len(p), p.mean())), "binom_high": int(binom.ppf(0.975, len(p), p.mean()))})
with open(os.path.join(HERE, "table11_pb.csv"), "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print(pd.DataFrame(rows).to_string(index=False))
