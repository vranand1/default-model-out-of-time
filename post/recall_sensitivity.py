"""Post hoc: how the accuracy ratio depends on the recall of the default list and on where the missed defaults rank.
Asked for by an eleventh referee. No data file is read: every input is an aggregate the paper already prints (the
accuracy ratios 0.745 and 0.654, and the 219 default firm-years among the 23,027 holdout firm-years). Nothing in test/
is run or imported, and no flag of any period is read.

    python recall_sensitivity.py    writes recall_sensitivity.csv (seconds)

Notation. A list with recall rho holds n1 of the n1 / rho true default firm-years; the other m = n1 (1 - rho) / rho
are counted among the n0 non-defaults. For a score r: A_LN is the chance that a listed default outranks a true
non-default, s the chance that a listed default outranks a missed one, and q the chance that a missed default
outranks a true non-default. AR = 2 AUC - 1 throughout.

1. The accuracy ratio measured against the list. Counting the m missed defaults as non-defaults changes it by
       AR_list - AR_LN = 2 (m / n0) (s - A_LN),                                                          (R1)
   which is at most 2 m / n0 in size. With n0 = 22,808, the measured holdout figure moves by little unless m runs
   to hundreds of missed defaults ranked above the listed ones.
2. The accuracy ratio against the true defaults is a recall-weighted mean,
       AR_true = rho AR_LN + (1 - rho) AR_M,   AR_M = 2 q - 1,                                             (R2)
   so it can lie far from the measured figure when recall is low and the missed defaults rank unlike the listed.
3. Selection by score. If the chance that a default reaches the list depends on its score, the listed defaults are
   a tilted sample and the measured accuracy ratio moves even though (R1) is small. In an equal-variance binormal
   model (non-default scores N(0, 1), true default scores N(delta, 1), delta set so that the true accuracy ratio is
   the development figure, 0.745), the list catches a default of score z with chance 1 / (1 + exp(-(a - gamma z))).
   For each overall recall rho, the script finds the gradient gamma that brings the measured holdout accuracy ratio
   from 0.745 to 0.654, with a set by rho, and reports the recall of a default one standard deviation riskier than
   the average default against one one standard deviation safer. The missed defaults are counted among the
   non-defaults, as in (R1).
4. The threshold (added after a fifteenth referee, whose reading of the coarse grid 0.95, 0.9, 0.8, 0.7, 0.5 was that
   it overstated the bound). The grid is refined between 0.8 and 0.7, and the script solves for the highest recall at
   which the steepest gradient searched (gamma = 6) still brings the measured figure down to 0.654, and for the same
   recall in the limit of a hard cut (gamma = 60: every default above a score missed, every one below it listed).
"""
import os

import numpy as np
import pandas as pd
from scipy.optimize import brentq
from scipy.stats import norm

HERE = os.path.dirname(os.path.abspath(__file__))
N1, N = 219, 23027
N0 = N - N1
AR_DEV, AR_HOLD = 0.745, 0.654

out = []


def put(part, result, estimate, note=""):
    out.append({"part": part, "result": result, "estimate": estimate, "note": note})
    print(f"{part:10} {result:92} {estimate:10.4f}  {note}", flush=True)


# ---- 1. the list-measured accuracy ratio and missed defaults counted as non-defaults -----------------------------------
A_obs = (1 + AR_HOLD) / 2
for m in (50, 100, 219, 500, 1000):
    for s in (0.0, 0.25, 0.5):
        A_LN = (N0 * A_obs - m * s) / (N0 - m)                     # consistent with the measured 0.654
        put("list", f"measured minus clean accuracy ratio: {m} missed defaults, s = {s}", 2 * (m / N0) * (s - A_LN))
for s in (0.0, 0.25):
    f = lambda m: 2 * (m / N0) * (((N0 * A_obs - m * s) / (N0 - m)) - s) - (AR_DEV - AR_HOLD)
    m_need = brentq(f, 1, N0 / 2)
    put("list", f"missed defaults needed for (R1) alone to lower the measured figure by 0.090, s = {s}", m_need,
        note=f"recall {N1 / (N1 + m_need):.3f}")

# ---- 2. the accuracy ratio against the true defaults ------------------------------------------------------------------
for rho in (0.9, 0.8, 0.7, 0.5):
    for ar_m in (0.0, 0.3, AR_HOLD, 0.8):
        put("true", f"true accuracy ratio: recall {rho}, missed defaults ranked with AR_M = {ar_m}", rho * AR_HOLD + (1 - rho) * ar_m)

# ---- 3. selection by score in a binormal model ---------------------------------------------------------------------------
delta = np.sqrt(2) * norm.ppf((1 + AR_DEV) / 2)
z = np.linspace(-8, 12, 40001)
dz = z[1] - z[0]
f0, f1 = norm.pdf(z), norm.pdf(z - delta)
F0 = norm.cdf(z)


def measured_ar(a, gamma, rho_target=None):
    pi = 0.5 * (1 + np.tanh(0.5 * (a - gamma * z)))               # the logistic function, written to avoid overflow
    lab = f1 * pi
    rho = lab.sum() * dz
    lab = lab / rho
    miss = f1 * (1 - pi)
    miss = miss / miss.sum() / dz if (1 - rho) > 1e-12 else np.zeros_like(z)
    n_true = N1 / rho
    m = n_true - N1
    # the non-default pool: N0 - m true non-defaults (dilution ignored for the true count) and m missed defaults
    w_true = max(N0 - m, 1) / N0
    Fmiss = np.cumsum(miss) * dz
    Fpool = w_true * F0 + (1 - w_true) * Fmiss
    auc = (lab * Fpool).sum() * dz
    return 2 * auc - 1, rho


def a_for(rho, gamma):
    b = 40 * max(1.0, gamma / 6)                                   # the bracket widens with the gradient
    return brentq(lambda a: measured_ar(a, gamma)[1] - rho, -b, b)


put("binormal", "delta: separation of default and non-default scores for a true accuracy ratio of 0.745", delta)
for rho in (0.95, 0.9, 0.85, 0.8, 0.775, 0.75, 0.725, 0.7, 0.5):
    a0 = a_for(rho, 0.0)
    put("binormal", f"measured accuracy ratio, recall {rho}, no selection by score (gamma = 0)", measured_ar(a0, 0.0)[0])
    put("binormal", f"measured accuracy ratio, recall {rho}, steepest selection searched (gamma = 6: the riskiest defaults missed first)",
        measured_ar(a_for(rho, 6.0), 6.0)[0])
    try:
        g = brentq(lambda g: measured_ar(a_for(rho, g), g)[0] - AR_HOLD, 0.0, 6.0)
    except ValueError:
        put("binormal", f"gradient gamma that lowers the measured figure to 0.654, recall {rho}", np.nan, note="none in 0 to 6")
        continue
    a = a_for(rho, g)
    hi = 1 / (1 + np.exp(-(a - g * (delta + 1))))
    lo = 1 / (1 + np.exp(-(a - g * (delta - 1))))
    put("binormal", f"gradient gamma that lowers the measured figure to 0.654, recall {rho}", g)
    put("binormal", f"recall of a default 1 sd riskier than the average default, recall {rho}", hi)
    put("binormal", f"recall of a default 1 sd safer than the average default, recall {rho}", lo)
    put("binormal", f"ratio of the two, recall {rho}", hi / lo)

# ---- 4. the highest recall at which a gradient can explain the fall --------------------------------------------------
for g_max in (6.0, 60.0):
    r_star = brentq(lambda r: measured_ar(a_for(r, g_max), g_max)[0] - AR_HOLD, 0.55, 0.95)
    put("threshold", f"highest recall at which gamma = {g_max:g} lowers the measured figure to 0.654", r_star,
        note=f"share of true defaults missed {1 - r_star:.3f}")

pd.DataFrame(out).to_csv(os.path.join(HERE, "recall_sensitivity.csv"), index=False)
print("wrote recall_sensitivity.csv")
