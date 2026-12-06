"""Post hoc analysis, approved by the author after the holdout evaluation: row (g) of Table IA.C1 (Internet Appendix
IA.C), the pooled holdout accuracy ratio split into pairs within and across the two registrant groups of Table 3, to
show whether the weaker group ranks badly among itself or against the other group (Section 7.2).

    python holdout_posthoc_g_pairs.py           writes holdout_posthoc_g_pairs.csv (about a minute)

What it reads: the holdout default flags of ratios/ratios.parquet (development and holdout rows only, as
holdout_inperiod_stops_bootstrap.py and holdout_groups_lags_benchmarks.py load them; no gap flag is read; the
development rows are used only for their registrant identifiers, which define the two groups), and the 2012-2018 fit's
probabilities of model/scored.parquet. Nothing in test/ is run, imported or opened.

Method. A holdout pair is a default firm-year and a non-default firm-year. With groups A (registrants with a
development firm-year) and B (registrants with none), the pairs fall into four kinds, A-A, B-B, A defaults against B
non-defaults and B defaults against A non-defaults; the pooled accuracy ratio of equation (13) is exactly the average of
the four kinds' accuracy ratios weighted by their shares of the n1 * n0 pairs, as in Table IA.L1 for the development
reweighting. Intervals are 95% percentile intervals over 2,000 resamples of holdout registrants with the plan's seed (5);
a registrant keeps its group in every resample, and differences are paired over the same resamples. The Monte Carlo
error of each interval end and of each bootstrap standard error is the standard deviation of that quantity over 1,000
resamples of the 2,000 draws.
"""
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
MC_REPS = 1000
TEST = os.path.realpath(os.path.join(HERE, "..", "test")) + os.sep


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


def resample(codes, G, rng):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    return np.repeat(np.arange(codes.size), times[codes])


def mc_error(v):
    rng = np.random.default_rng([SEED, 1])
    B = np.array([(np.percentile(w, 2.5), np.percentile(w, 97.5), w.std(ddof=1))
                  for w in (v[rng.integers(0, v.size, v.size)] for _ in range(MC_REPS))])
    return B.std(axis=0, ddof=1)


out = []


def put(result, estimate, draws=None, **extra):
    row = {"item": "(g)", "result": result, "estimate": estimate}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        m = mc_error(v)
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size,
                   mc_se_low=m[0], mc_se_high=m[1], mc_se_se=m[2])
    row.update(extra)
    out.append(row)
    print(f"{result:78} {estimate:9.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f}; se {row['se']:.4f}; MC {m[0]:.4f}, {m[1]:.4f})" if draws is not None else ""), flush=True)


# ---- the rows (as holdout_groups_lags_benchmarks.py) --------------------------------------------------------------------
R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=["cik", "period_end", "split", "default_flag"])
R = R[R["split"].isin(["development", "test"])].reset_index(drop=True)
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd"])
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
dev, test = R["split"].eq("development").to_numpy(), R["split"].eq("test").to_numpy()
T = R[test].reset_index(drop=True)
y = T["default_flag"].astype(float).to_numpy()
p = S.loc[test, "pd"].to_numpy(float)
A = T["cik"].isin(set(R.loc[dev, "cik"])).to_numpy()          # registrants with a development firm-year
codes, uniq = pd.factorize(T["cik"])
assert (y.size, y.sum(), uniq.size) == (23027, 219, 5250), "the headline row of Table 3"
assert (A.sum(), y[A].sum(), T.loc[A, "cik"].nunique()) == (16382, 133, 3267), "the second row of Table 3"
assert ((~A).sum(), y[~A].sum(), T.loc[~A, "cik"].nunique()) == (6645, 86, 1983), "the third row of Table 3"
put("holdout firm-years, group A (with a development firm-year)", int(A.sum()), flagged=int(y[A].sum()))
put("holdout firm-years, group B (no development firm-year)", int((~A).sum()), flagged=int(y[~A].sum()))


def pair_ar(pp, yy, dg, ng):
    """Accuracy ratio over pairs of a default of group mask dg and a non-default of group mask ng."""
    d, n = pp[(yy == 1) & dg], pp[(yy == 0) & ng]
    return accuracy_ratio(np.r_[d, n], np.r_[np.ones(d.size), np.zeros(n.size)])


def readings(pp, yy, a):
    b = ~a
    n1a, n1b = (yy[a] == 1).sum(), (yy[b] == 1).sum()
    n0a, n0b = (yy[a] == 0).sum(), (yy[b] == 0).sum()
    tot = (n1a + n1b) * (n0a + n0b)
    w = np.array([n1a * n0a, n1b * n0b, n1a * n0b, n1b * n0a]) / tot
    ar = np.array([pair_ar(pp, yy, a, a), pair_ar(pp, yy, b, b), pair_ar(pp, yy, a, b), pair_ar(pp, yy, b, a)])
    within = (w[0] * ar[0] + w[1] * ar[1]) / (w[0] + w[1])
    cross = (w[2] * ar[2] + w[3] * ar[3]) / (w[2] + w[3])
    pooled = accuracy_ratio(pp, yy)
    return np.r_[ar, w, within, cross, cross - within, ar[1] - ar[0], ar[3] - ar[0], ar[2] - ar[0], ar[3] - ar[2], pooled,
                 (w * ar).sum() - pooled, w[1] * (ar[1] - ar[0]), w[3] * (ar[3] - ar[0]), w[2] * (ar[2] - ar[0]), pooled - ar[0]]


NAMES = ["accuracy ratio, pairs within group A",
         "accuracy ratio, pairs within group B",
         "accuracy ratio, defaults of A against non-defaults of B",
         "accuracy ratio, defaults of B against non-defaults of A",
         "share of the pairs, within A", "share of the pairs, within B",
         "share of the pairs, defaults of A against non-defaults of B", "share of the pairs, defaults of B against non-defaults of A",
         "accuracy ratio, all within-group pairs", "accuracy ratio, all cross-group pairs",
         "cross-group pairs minus within-group pairs",
         "within B minus within A (minus the 0.201 of Table 3)",
         "defaults of B against non-defaults of A, minus within A",
         "defaults of A against non-defaults of B, minus within A",
         "defaults of B against non-defaults of A, minus defaults of A against non-defaults of B",
         "pooled accuracy ratio (0.654 in Table 3)",
         "check: the share-weighted four kinds less the pooled accuracy ratio (zero)",
         "pooled minus within A, part from pairs within B (share times difference)",
         "pooled minus within A, part from defaults of B against non-defaults of A",
         "pooled minus within A, part from defaults of A against non-defaults of B",
         "pooled minus within A (the three parts above summed)"]
est = readings(p, y, A)
assert abs(est[16]) < 1e-12, "the four kinds of pairs must average to the pooled accuracy ratio"
assert round(est[15], 3) == 0.654 and round(est[0], 3) == 0.713 and round(est[1], 3) == 0.512, "Table 3"
rng = np.random.default_rng(SEED)
B = np.full((REPS, len(NAMES)), np.nan)
for b in range(REPS):
    i = resample(codes, uniq.size, rng)
    B[b] = readings(p[i], y[i], A[i])
for k, n in enumerate(NAMES):
    put(n, est[k], None if k in (4, 5, 6, 7, 16) else B[:, k])
assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"
pd.DataFrame(out).to_csv(os.path.join(HERE, "holdout_posthoc_g_pairs.csv"), index=False)
print("wrote holdout_posthoc_g_pairs.csv")
