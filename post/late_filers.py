"""Post hoc: how the cost of fiscal-year-end dating scales with the late-filer share, measured on development data.
Asked for by an eleventh referee. No holdout flag and no gap flag is read: both ratios files are read through
fit_model.load(), which blanks every flag outside the development years, only development rows are kept (every one
filed by 31 December 2018), and every flag passes through fit_model.flags(). Nothing in test/ is run or imported.

    python late_filers.py           writes late_filers.csv (about three minutes)

The mechanism (Section 8 of the paper). Under fiscal-year-end dating a report is kept, and flagged, if its fiscal year
ends before a default although it is filed after it; filing-date dating removes it. Call such reports late filers,
and let s be their share of the default firm-years of the year-end sample. With the non-defaults fixed, the AUC of
the year-end sample is exactly (1 - s) AUC_c + s AUC_L, where AUC_c belongs to the other default firm-years and AUC_L
to the late filers, each against the same non-defaults. So

    cost(s) = [AR_c - AR_F] + s (AR_L - AR_c),                                                                 (L1)

with AR_F the accuracy ratio of the filing-date sample. The slope AR_L - AR_c is how much more highly the late filers
rank than the other defaults; the intercept collects the other differences between the two samples (flags of the
common reports, the few reports only one dating holds).

Here: the development firm-years of both datings, each scored by the filing-date left-out fit of its registrant's
part (the five parts of model/fit_model.py, refitted here; a registrant with no filing-date firm-year is scored by the
fit on all development firm-years). The late filers are the default firm-years that only the year-end sample holds.
The script reports the terms of (L1) with intervals over 2,000 resamples of registrants (the plan's seed), and
simulates the cost at late-filer shares from 0 to 0.30 by drawing late filers with replacement into the year-end
sample with its other firm-years held fixed (500 draws at each share).
"""
import importlib.util
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5
SIM = 500
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


out = []


def put(part, result, estimate, draws=None, note=""):
    row = {"part": part, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{part:10} {result:90} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


F = fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
Y = fm.load(os.path.join(HERE, "..", "ratios", "naive_ratios.parquet"))
F = F[F["split"].eq("development")].reset_index(drop=True)
Y = Y[Y["split"].eq("development")].reset_index(drop=True)
assert len(F) == 28093 and pd.to_datetime(Y["filed"]).max() <= pd.Timestamp("2018-12-31")
yF, yY = fm.flags(F).to_numpy(), fm.flags(Y).to_numpy()

# ---- scores: the filing-date left-out fits, as fit_model.left_out deals the parts ------------------------------------------
ciks = pd.Series(F["cik"].unique())
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
fold_of = pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())
fF, fY = F["cik"].map(fold_of), Y["cik"].map(fold_of)
pF, pY = np.full(len(F), np.nan), np.full(len(Y), np.nan)
for f in range(fm.FOLDS):
    tables, params, _, _ = fm.learn(F[fF != f], INPUTS)
    pF[(fF == f).to_numpy()] = fm.p_of(fm.score(F[fF == f], tables, params)[0])
    m = (fY == f).to_numpy()
    if m.any():
        pY[m] = fm.p_of(fm.score(Y[m], tables, params)[0])
if np.isnan(pY).any():
    tables, params, _, _ = fm.learn(F, INPUTS)
    m = np.isnan(pY)
    pY[m] = fm.p_of(fm.score(Y[m], tables, params)[0])
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["split", "pd_left_out"])
assert np.allclose(pF, S.loc[S["split"].eq("development"), "pd_left_out"].to_numpy()), "the left-out scores are not reproduced"

# ---- the two samples and the late filers -------------------------------------------------------------------------------------
only_Y = ~Y["accn"].isin(set(F["accn"])).to_numpy()
late = only_Y & (yY == 1)
put("samples", "development firm-years, filing-date dating", len(F), note=f"default firm-years {int(yF.sum())}")
put("samples", "development firm-years, fiscal-year-end dating", len(Y), note=f"default firm-years {int(yY.sum())}")
put("samples", "reports only the year-end sample holds", int(only_Y.sum()))
put("samples", "of which default firm-years: the late filers", int(late.sum()))
lagL = (pd.to_datetime(Y["filed"]) - pd.to_datetime(Y["period_end"])).dt.days.to_numpy()
put("samples", "late filers: median days from fiscal year end to filing", float(np.median(lagL[late])))
put("samples", "other default firm-years of the year-end sample: median days from fiscal year end to filing", float(np.median(lagL[(yY == 1) & ~late])))
s_d = late.sum() / yY.sum()
put("share", "late-filer share of the year-end default firm-years, development", float(s_d))

# ---- the terms of (L1), with registrants resampled -------------------------------------------------------------------------
nonL = ~late
def terms(iF, iY):
    yy, pp, ll = yY[iY], pY[iY], late[iY]
    arY, arF = accuracy_ratio(pp, yy), accuracy_ratio(pF[iF], yF[iF])
    arc = accuracy_ratio(pp[~ll], yy[~ll])
    m = ll | (yy == 0)
    arl = accuracy_ratio(pp[m], ll[m].astype(float))
    return arY - arF, arc - arF, arl - arc, arY, arF, arc, arl


est = terms(np.arange(len(F)), np.arange(len(Y)))
codes_all, uniq = pd.factorize(pd.concat([F["cik"], Y["cik"]], ignore_index=True))
cF, cY = codes_all[: len(F)], codes_all[len(F):]
G = uniq.size
rng = np.random.default_rng(SEED)
B = np.full((REPS, 7), np.nan)
for b in range(REPS):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    iF = np.repeat(np.arange(len(F)), times[cF])
    iY = np.repeat(np.arange(len(Y)), times[cY])
    B[b] = terms(iF, iY)
names = ["cost on development firm-years: year-end sample minus filing-date sample, filing-date left-out fits",
         "intercept of (L1): other default firm-years of the year-end sample minus the filing-date sample",
         "slope of (L1): late filers minus the other default firm-years (AR_L - AR_c)",
         "accuracy ratio, year-end sample", "accuracy ratio, filing-date sample",
         "accuracy ratio, year-end sample without the late filers (AR_c)",
         "accuracy ratio of the late filers against the non-defaults of the year-end sample (AR_L)"]
for k, n in enumerate(names):
    put("terms", n, est[k], B[:, k])
for s in (0.137,):
    put("terms", f"slope times the holdout late-filer share {s} (the holdout's step 1 was 0.024)", s * est[2], s * B[:, 2])

# ---- the cost simulated at other late-filer shares ---------------------------------------------------------------------------
rng = np.random.default_rng(SEED)
base_idx = np.flatnonzero(nonL)
late_idx = np.flatnonzero(late)
n1c = int(yY[nonL].sum())
arF = est[4]
for s in (0.0, 0.05, 0.10, 0.137, 0.20, 0.30):
    k = int(round(s * n1c / (1 - s)))
    v = np.full(SIM, np.nan)
    for b in range(SIM):
        i = np.r_[base_idx, rng.choice(late_idx, size=k, replace=True)] if k else base_idx
        v[b] = accuracy_ratio(pY[i], yY[i]) - arF
    put("simulated", f"cost at a late-filer share of {s:.3f} ({k} late filers among {n1c + k} default firm-years)", float(np.mean(v)), v,
        note="interval: 2.5th to 97.5th percentile over draws of the late filers; registrants not resampled")

pd.DataFrame(out).to_csv(os.path.join(HERE, "late_filers.csv"), index=False)
print("wrote late_filers.csv")
