"""Readings asked for by a third referee, all made after the opening, on rows whose flags the test script had already
read. No gap flag is read. Nothing in test/ is run or imported.

    python holdout_groups_lags_benchmarks.py             writes holdout_groups_lags_benchmarks.csv (about 40 minutes; the refitted pipeline takes most of it)

Every reading here is post hoc, and the paper prints each with those words. The data route is that of
after_opening.py: the scored rows of model/, the inputs and flags of ratios/, the event lists of sample/ (loaded from
sample/build_sample.py, which is not run), and the fitting functions of model/fit_model.py (loaded, not run). The
accuracy ratio and the resample of registrants are copies of CORE 1 and CORE 2 of test/run_test.py; the seed and the
number of resamples are the plan's, except where a step refits the whole pipeline (B_REFIT, stated below).

 1. Composition. (a) Test rows reweighted to the development mix of listing vintage, size and industry. Age since the
    first annual report cannot be measured, because the panel's machine-readable reports begin in 2009 to 2011; the
    SEC assigns central index keys (CIK) in sequence, so the CIK dates a registrant's first registration, and it is
    used as the listing vintage. (b) The fall for registrants with rows in both periods. (c) Test accuracy by
    development row and vintage. (d) The difference between registrants with and without a development row.
 2. The clock against practitioners' lags: each report dated 3, 4 or 6 months after its fiscal year end.
 3. Inference. (a) The whole pipeline (tables, logit and the five left-out fits) refitted on each resample of
    registrants. (b) Resampling the six test years, and leaving one year out.
 4. Benchmarks re-estimated on the development rows and scored on the test rows: a logit on the four ratios of Z'',
    an accounting-only form of Ohlson's (1980) O-score and an accounting-only logit in the spirit of Shumway (2001)
    and Campbell, Hilscher and Szilagyi (2008), whose market variables the filings do not hold.
 5. Interest cover in 2025: the headline without 2025, and with interest paid in place of a missing interest expense.
"""
import importlib.util
import os
import time

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
B_REFIT = 200                              # resamples for the refitted pipeline: each needs six fits of about 1.4 s
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
LAGS = [3, 4, 6]                           # months after the fiscal year end
VINTAGE_EDGES = {"by 2011": 1512574, "2012 to 2014": 1603969, "2015 to 2018": 1734713}   # the highest CIK filing in the panel by that year's end


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
bs = load_module("build_sample", os.path.join(HERE, "..", "sample", "build_sample.py"))


def accuracy_ratio(risk, flag, w=None):
    """2 AUC - 1, ties counted one half; with weights, a weighted AUC. nan with no flagged or no unflagged row."""
    r = np.asarray(risk, float)
    f = np.asarray(flag, float)
    if w is None:
        n1 = f.sum()
        n0 = f.size - n1
        if n1 == 0 or n0 == 0:
            return np.nan
        ranks = pd.Series(r).rank(method="average").to_numpy()
        return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)
    w = np.asarray(w, float)
    u, inv = np.unique(r, return_inverse=True)
    w1 = np.bincount(inv, weights=w * f, minlength=u.size)
    w0 = np.bincount(inv, weights=w * (1 - f), minlength=u.size)
    W1, W0 = w1.sum(), w0.sum()
    if W1 == 0 or W0 == 0:
        return np.nan
    below = np.cumsum(w0) - w0
    return float(2 * (w1 * (below + 0.5 * w0)).sum() / (W1 * W0) - 1)


def resample(codes, G, rng):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    return np.repeat(np.arange(codes.size), times[codes])


def summary(v):
    v = np.asarray(v, float)
    v = v[~np.isnan(v)]
    return {"low": np.percentile(v, 2.5), "high": np.percentile(v, 97.5), "se": v.std(ddof=1), "resamples": v.size}


out = []


def put(part, result, estimate, draws=None, **extra):
    row = {"part": part, "result": result, "estimate": estimate}
    if draws is not None:
        row.update(summary(draws))
    row.update(extra)
    out.append(row)
    print(f"{part:12} {result:80} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


# ---- the rows: development and test, with their flags (the gap's flag is never read) ----------------------------------
R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
R = R[R["split"].isin(["development", "test"])].reset_index(drop=True)
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd", "pd_left_out", "benchmark"])
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
R["pd"], R["pd_left_out"], R["zpub"] = S["pd"].values, S["pd_left_out"].values, S["benchmark"].values
R["y"] = R["default_flag"].astype(float)
dev, test = R["split"].eq("development").to_numpy(), R["split"].eq("test").to_numpy()
y = R["y"].to_numpy()
cik_int = R["cik"].astype(int).to_numpy()
R["vintage"] = np.select([cik_int <= v for v in VINTAGE_EDGES.values()], list(VINTAGE_EDGES), "2019 or later")
D, T = R[dev].reset_index(drop=True), R[test].reset_index(drop=True)
yT = T["y"].to_numpy()
codesT, uniqT = pd.factorize(T["cik"])
ar_test = accuracy_ratio(T["pd"], yT)
ar_dev = accuracy_ratio(D["pd_left_out"], D["y"])
put("check", "headline accuracy ratio, test rows (0.654 in the paper)", ar_test)
put("check", "left-out accuracy ratio, development rows (0.745 in the paper)", ar_dev)

# ---- 1. composition ---------------------------------------------------------------------------------------------------
# (a) cells of vintage x size fifth x industry division; a test row's weight is its cell's development share over its test share
size_cuts = np.quantile(np.log(D["item_ta"]), [0.2, 0.4, 0.6, 0.8])
division = lambda sic: pd.cut(pd.to_numeric(sic, errors="coerce"), [-1, 999, 1499, 1799, 3999, 4999, 5199, 5999, 8999, 9999],
                              labels=["agri", "mining", "construction", "manufacturing", "transport_util", "wholesale", "retail", "services", "public"]).astype(str)
for X in (D, T):
    X["cell"] = X["vintage"] + "|" + np.searchsorted(size_cuts, np.log(X["item_ta"])).astype(str) + "|" + division(X["sic"])
dshare = D["cell"].value_counts(normalize=True)
tshare = T["cell"].value_counts(normalize=True)
wT = (T["cell"].map(dshare).fillna(0) / T["cell"].map(tshare)).to_numpy()
put("composition", "test rows in cells that hold no development row (share)", float((wT == 0).mean()))
put("composition", "development rows in cells that hold no test row (share)", float(D["cell"].map(tshare).isna().mean()))
put("composition", "test rows from registrants of vintage 2019 or later (share)", float((T["vintage"] == "2019 or later").mean()))
put("composition", "development rows from registrants of vintage 2015 to 2018 (share)", float((D["vintage"] == "2015 to 2018").mean()))
put("composition", "test rows from registrants of vintage 2015 or later (share)", float(T["vintage"].isin(["2015 to 2018", "2019 or later"]).mean()))
rng = np.random.default_rng(SEED)
Bw = np.full((REPS, 2), np.nan)
for b in range(REPS):
    i = resample(codesT, len(uniqT), rng)
    Bw[b] = accuracy_ratio(T["pd"].to_numpy()[i], yT[i]), accuracy_ratio(T["pd"].to_numpy()[i], yT[i], wT[i])
ar_w = accuracy_ratio(T["pd"], yT, wT)
put("composition", "test accuracy ratio reweighted to the development mix", ar_w, Bw[:, 1])
put("composition", "reweighted minus unweighted, test rows", ar_w - ar_test, Bw[:, 1] - Bw[:, 0])
put("composition", "fall from 0.745 to the reweighted test accuracy ratio (development held at its estimate)", ar_dev - ar_w, ar_dev - Bw[:, 1])

# (b) the fall for registrants with rows in both periods, paired over those registrants
both = sorted(set(D["cik"]) & set(T["cik"]))
P = R[R["cik"].isin(both)].reset_index(drop=True)
P["risk"] = np.where(P["split"].eq("development"), P["pd_left_out"], P["pd"])
pdev = P["split"].eq("development").to_numpy()
pc, pu = pd.factorize(P["cik"])
e = (accuracy_ratio(P["risk"][pdev], P["y"][pdev]), accuracy_ratio(P["risk"][~pdev], P["y"][~pdev]))
rng = np.random.default_rng(SEED)
Bb = np.full((REPS, 2), np.nan)
rk, yy = P["risk"].to_numpy(), P["y"].to_numpy()
for b in range(REPS):
    i = resample(pc, len(pu), rng)
    d = pdev[i]
    Bb[b] = accuracy_ratio(rk[i][d], yy[i][d]), accuracy_ratio(rk[i][~d], yy[i][~d])
put("shared", "registrants with rows in both periods", len(both))
put("shared", "their development rows", int(pdev.sum()), flagged=int(yy[pdev].sum()))
put("shared", "their test rows", int((~pdev).sum()), flagged=int(yy[~pdev].sum()))
put("shared", "left-out development accuracy ratio, shared registrants", e[0], Bb[:, 0])
put("shared", "test accuracy ratio, shared registrants", e[1], Bb[:, 1])
put("shared", "fall, shared registrants (paired)", e[0] - e[1], Bb[:, 0] - Bb[:, 1])

# (c) test accuracy by development row and vintage; (d) the difference for the two disjoint groups
has_dev = T["cik"].isin(set(D["cik"])).to_numpy()
old = T["vintage"].isin(["by 2011", "2012 to 2014", "2015 to 2018"]).to_numpy()
groups = {"with a development row": has_dev, "no development row": ~has_dev,
          "no development row, vintage by 2018": (~has_dev) & old, "no development row, vintage 2019 or later": (~has_dev) & (~old),
          "with a development row, vintage by 2011": has_dev & (T["vintage"] == "by 2011").to_numpy(),
          "with a development row, vintage 2012 to 2018": has_dev & T["vintage"].isin(["2012 to 2014", "2015 to 2018"]).to_numpy()}
rng = np.random.default_rng(SEED)
pT = T["pd"].to_numpy()
G = {k: np.full(REPS, np.nan) for k in groups}
for b in range(REPS):
    i = resample(codesT, len(uniqT), rng)
    for k, m in groups.items():
        G[k][b] = accuracy_ratio(pT[i][m[i]], yT[i][m[i]])
for k, m in groups.items():
    put("vintage", f"test accuracy ratio, {k}", accuracy_ratio(pT[m], yT[m]), G[k], rows=int(m.sum()), flagged=int(yT[m].sum()))
put("vintage", "with minus without a development row (bootstrap difference)",
    accuracy_ratio(pT[has_dev], yT[has_dev]) - accuracy_ratio(pT[~has_dev], yT[~has_dev]),
    G["with a development row"] - G["no development row"])

# ---- 2. the clock against practitioners' lags ---------------------------------------------------------------------------
here = os.getcwd()
os.chdir(os.path.join(HERE, "..", "sample"))
_, events, second, aside = bs.load()
os.chdir(here)
N = pd.read_parquet(os.path.join(HERE, "..", "ratios", "naive_ratios.parquet"))
U = pd.concat([R[test].drop(columns=["y", "pd", "pd_left_out", "zpub", "vintage"]), N[N["split"].eq("test")]], ignore_index=True)
U = U.drop_duplicates("accn").reset_index(drop=True)                        # every report that either clock puts in the test years
tables, params, _, _ = fm.learn(fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet")).query("split == 'development'").reset_index(drop=True), INPUTS)
zU, _ = fm.score(U, tables, params)
U["p"] = fm.p_of(zU)
d = bs.DECISIONS


def sample_at(clock):
    keep = (~bs.near_event(clock, U["cik"], events, 0, d["post_event_days"])
            & ~bs.near_event(clock, U["cik"], aside, 365, d["set_aside_after_days"])
            & ~bs.near_event(clock, U["cik"], second, *bs.SECOND_WINDOW)).to_numpy()
    flag = bs.default_flag(clock, U["cik"], events).to_numpy().astype(float)
    return keep, flag


clocks = {"filing date (as-of)": U["filed"], "fiscal year end (naive)": U["period_end"]}
for k in LAGS:
    clocks[f"{k} months after the fiscal year end"] = U["period_end"] + pd.DateOffset(months=k)
built = {name: sample_at(c) for name, c in clocks.items()}
asof_keep = built["filing date (as-of)"][0]
assert asof_keep.sum() == 23027 and built["filing date (as-of)"][1][asof_keep].sum() == 219, "the as-of test rows are not reproduced"
for name, (keep, flag) in built.items():
    put("lags", f"test reports, {name}", int(keep.sum()), flagged=int(flag[keep].sum()))
uc, uu = pd.factorize(U["cik"])
pU = U["p"].to_numpy()
names = list(built)
base = {n: accuracy_ratio(pU[built[n][0]], built[n][1][built[n][0]]) for n in names}
rng = np.random.default_rng(SEED)
L = {n: np.full(REPS, np.nan) for n in names}
for b in range(REPS):
    i = resample(uc, len(uu), rng)
    for n in names:
        keep, flag = built[n]
        L[n][b] = accuracy_ratio(pU[i][keep[i]], flag[i][keep[i]])
for n in names:
    put("lags", f"published as-of fit, accuracy ratio on the test rows dated at the {n}", base[n], L[n])
for n in names[1:]:
    put("lags", f"cost against the filing date: {n} minus filing date (published as-of fit)", base[n] - base[names[0]], L[n] - L[names[0]])

# ---- 3. inference ------------------------------------------------------------------------------------------------------
# (b) the six test years: resampled with replacement, and left out one at a time (the development figure held fixed)
years = T["obs_year"].to_numpy()
yrs = np.unique(years)
idx_of = {t: np.flatnonzero(years == t) for t in yrs}
rng = np.random.default_rng(SEED)
BY = np.full(REPS, np.nan)
for b in range(REPS):
    pick = rng.choice(yrs, size=yrs.size, replace=True)
    i = np.concatenate([idx_of[t] for t in pick])
    BY[b] = accuracy_ratio(pT[i], yT[i])
put("years", "test accuracy ratio, resampling the six years", ar_test, BY)
put("years", "fall from 0.745, resampling the six years (development held at its estimate)", ar_dev - ar_test, ar_dev - BY)
jack = np.array([accuracy_ratio(pT[years != t], yT[years != t]) for t in yrs])
for t, a in zip(yrs, jack):
    put("years", f"test accuracy ratio without {t}", a)
se_jack = float(np.sqrt((yrs.size - 1) / yrs.size * ((jack - jack.mean()) ** 2).sum()))
put("years", "leave-one-year-out standard error of the test accuracy ratio (jackknife)", se_jack)
put("years", "fall from 0.745 minus 1.96 jackknife standard errors", ar_dev - ar_test - 1.96 * se_jack)
put("years", "fall from 0.745 plus 1.96 jackknife standard errors", ar_dev - ar_test + 1.96 * se_jack)

# ---- 4. benchmarks re-estimated on the development rows -------------------------------------------------------------------
def items(X):
    it = fm.items_of(X)
    col = lambda n: pd.to_numeric(it[n], errors="coerce").astype(float)
    oll, oll_cur = col("oll").fillna(0.0), col("oll_cur").fillna(0.0)
    A, Dl, C = col("ta") - oll, col("tl") - oll, col("cl") - oll_cur
    A = A.where(A > 0)
    cfo = pd.to_numeric(X["NetCashProvidedByUsedInOperatingActivities"], errors="coerce")
    ni = col("ni")
    chg = pd.to_numeric(X["raw_ni_change"], errors="coerce")
    f = pd.DataFrame(index=X.index)
    f["z_x1"], f["z_x2"], f["z_x3"], f["z_x4"] = (col("ca") - C) / A, col("re") / A, col("ebit") / A, col("eq") / Dl.where(Dl > 0)
    f["o_size"], f["o_tlta"], f["o_wcta"] = np.log(A), Dl / A, (col("ca") - C) / A
    f["o_clca"] = C / col("ca").where(col("ca") > 0)
    f["o_oeneg"] = (Dl > A).astype(float).where(Dl.notna() & A.notna())
    f["o_nita"] = ni / A
    f["o_futl"] = cfo / Dl.where(Dl > 0)
    f["o_intwo"] = ((ni < 0) & (chg > -1)).astype(float).where(ni.notna() & chg.notna())   # a loss in both years
    f["o_chin"] = chg
    f["s_nita"], f["s_tlta"], f["s_cashta"], f["s_size"] = ni / A, Dl / A, col("cash") / A, np.log(A)
    return f.replace([np.inf, -np.inf], np.nan)


FORMS = {"logit on the four ratios of Z''": ["z_x1", "z_x2", "z_x3", "z_x4"],
         "O-score, accounting-only, re-estimated": ["o_size", "o_tlta", "o_wcta", "o_clca", "o_oeneg", "o_nita", "o_futl", "o_intwo", "o_chin"],
         "accounting-only hazard logit (NI/A, D/A, cash/A, log A)": ["s_nita", "s_tlta", "s_cashta", "s_size"]}
FD, FT = items(D), items(T)
binary = {"o_oeneg", "o_intwo"}
risks, masks = {}, {}
for name, cols in FORMS.items():
    hd, ht = FD[cols].notna().all(axis=1), FT[cols].notna().all(axis=1)
    cont = [c for c in cols if c not in binary]
    lo, hi = FD.loc[hd, cont].quantile(0.01), FD.loc[hd, cont].quantile(0.99)
    prep = lambda F, m: sm.add_constant(F.loc[m, cols].assign(**{c: F.loc[m, c].clip(lo[c], hi[c]) for c in cont}), has_constant="add")
    fit = sm.Logit(D.loc[hd, "y"], prep(FD, hd)).fit(disp=0, maxiter=300)
    r = pd.Series(np.nan, index=T.index)
    r[ht] = fit.predict(prep(FT, ht))
    risks[name], masks[name] = r.to_numpy(), ht.to_numpy()
    put("benchmarks", f"{name}: development rows used (flagged)", int(hd.sum()), flagged=int(D.loc[hd, "y"].sum()))
risks["Z'' with its published coefficients"] = -T["zpub"].to_numpy()
masks["Z'' with its published coefficients"] = T["zpub"].notna().to_numpy()
rng = np.random.default_rng(SEED)
BB = {n: np.full((REPS, 2), np.nan) for n in risks}
for b in range(REPS):
    i = resample(codesT, len(uniqT), rng)
    for n in risks:
        m = masks[n][i]
        BB[n][b] = accuracy_ratio(pT[i][m], yT[i][m]), accuracy_ratio(risks[n][i][m], yT[i][m])
for n in risks:
    m = masks[n]
    a_model, a_bench = accuracy_ratio(pT[m], yT[m]), accuracy_ratio(risks[n][m], yT[m])
    put("benchmarks", f"{n}: test rows with a score", int(m.sum()), flagged=int(yT[m].sum()))
    put("benchmarks", f"{n}: the model's test accuracy ratio on those rows", a_model, BB[n][:, 0])
    put("benchmarks", f"{n}: its test accuracy ratio", a_bench, BB[n][:, 1])
    put("benchmarks", f"{n}: the model minus it (paired)", a_model - a_bench, BB[n][:, 0] - BB[n][:, 1])

# ---- 5. interest cover in 2025 ----------------------------------------------------------------------------------------
no25 = years != 2025
rng = np.random.default_rng(SEED)
B5 = np.full((REPS, 3), np.nan)
ic = pd.to_numeric(T["item_intexp"], errors="coerce")
paid = pd.to_numeric(T["item_intpaid"], errors="coerce")
sub = ic.isna() & paid.notna()
ebit = pd.to_numeric(T["item_ebit"], errors="coerce")
bottom = ic.fillna(paid)
den = (bottom + ebit.abs()).where(bottom >= 0)
T2 = T.copy()
T2.loc[sub, "int_cover"] = ebit.div(den.where(den > 0))[sub]             # only the rows with no interest expense change
z2, _ = fm.score(T2, tables, params)
p2 = fm.p_of(z2)
for b in range(REPS):
    i = resample(codesT, len(uniqT), rng)
    k = no25[i]
    B5[b] = accuracy_ratio(pT[i][k], yT[i][k]), accuracy_ratio(p2[i], yT[i]), accuracy_ratio(p2[i][~k], yT[i][~k])
put("interest", "test rows with no interest expense but interest paid, all years", int(sub.sum()))
put("interest", "of which in 2025", int((sub & (years == 2025)).sum()))
put("interest", "share of 2025 rows with interest cover after the substitution", float(T2.loc[years == 2025, "int_cover"].notna().mean()))
put("interest", "test accuracy ratio without 2025", accuracy_ratio(pT[no25], yT[no25]), B5[:, 0], rows=int(no25.sum()), flagged=int(yT[no25].sum()))
put("interest", "test accuracy ratio, interest paid in place of a missing interest expense", accuracy_ratio(p2, yT), B5[:, 1])
put("interest", "accuracy ratio of 2025, interest paid in place of a missing interest expense", accuracy_ratio(p2[~no25], yT[~no25]), B5[:, 2])
put("interest", "accuracy ratio of 2025, as published", accuracy_ratio(pT[~no25], yT[~no25]))

pd.DataFrame(out).to_csv(os.path.join(HERE, "holdout_groups_lags_benchmarks.csv"), index=False)       # written now, so the long step below cannot lose these

# ---- 3(a). the whole pipeline refitted on each resample of registrants ----------------------------------------------------
Dfm = fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
Dfm = Dfm[Dfm["split"].isin(["development", "test"])].reset_index(drop=True)
assert (Dfm["cik"].values == R["cik"].values).all()
codes, uniq = pd.factorize(Dfm["cik"])
rows_of = [np.flatnonzero(codes == g) for g in range(len(uniq))]
rng = np.random.default_rng(SEED)
F, t0 = [], time.time()
for b in range(B_REFIT):
    draws = rng.integers(0, len(uniq), size=len(uniq))
    i = np.concatenate([rows_of[g] for g in draws])
    X = Dfm.iloc[i].reset_index(drop=True)
    X["cik"] = np.repeat(np.arange(draws.size), [rows_of[g].size for g in draws]).astype(str)   # a registrant drawn twice is two registrants
    dv = X["split"].eq("development").to_numpy()
    Xd, Xt = X[dv].reset_index(drop=True), X[~dv].reset_index(drop=True)
    yt = y[i][~dv]
    try:
        tb, pa, _, _ = fm.learn(Xd, INPUTS)
        zt, _ = fm.score(Xt, tb, pa)
        lo_ = fm.left_out(Xd, INPUTS)
        F.append((accuracy_ratio(lo_, Xd[fm.OUTCOME]), accuracy_ratio(fm.p_of(zt), yt)))
    except SystemExit:
        F.append((np.nan, np.nan))
    if b % 20 == 19:
        print(f"  refit {b + 1} of {B_REFIT}, {time.time() - t0:.0f} s", flush=True)
F = np.array(F)
put("refit", "test accuracy ratio, whole pipeline refitted on each resample", ar_test, F[:, 1])
put("refit", "left-out development accuracy ratio, whole pipeline refitted on each resample", ar_dev, F[:, 0])
put("refit", "fall from 0.745, whole pipeline refitted on each resample", ar_dev - ar_test, F[:, 0] - F[:, 1])

pd.DataFrame(out).to_csv(os.path.join(HERE, "holdout_groups_lags_benchmarks.csv"), index=False)
print("wrote holdout_groups_lags_benchmarks.csv")
