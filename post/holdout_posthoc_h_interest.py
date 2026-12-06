"""Post hoc analysis, approved by the author after the holdout evaluation: row (h) of Table IA.C1 (Internet Appendix
IA.C), the logit refitted without 2025, and with interest paid in place of a missing interest expense, to show whether
the coefficient of interest cover changed or the break in interest tagging of 2025 moved it (Internet Appendix IA.N).

    python holdout_posthoc_h_interest.py        writes holdout_posthoc_h_interest.csv (a few minutes)

What it reads: the inputs, line items and default flags of ratios/ratios.parquet (development and holdout rows only, as
holdout_inperiod_stops_bootstrap.py, holdout_groups_lags_benchmarks.py and held_bc.py load them; no gap flag is read),
the 2012-2018 fit's probabilities of model/scored.parquet, and the fitting functions of model/fit_model.py (loaded, not
run). Nothing in test/ is run, imported or opened.

Method. As in Table IA.N2 (held_bc.py, part b2), the holdout firm-years are put through the transform tables of the
2012-2018 fit and the logit alone is refitted on them, with standard errors clustered by registrant as in Table 2; the
difference from the 2012-2018 coefficients, its standard error and the joint Wald test come from one logit stacked over
both periods with every term interacted with a holdout indicator, clustered by registrant across both periods. This is
done on all holdout years (the published refit, reproduced), without 2025, with interest paid (InterestPaidNet) in place
of a missing interest expense (the substitution of holdout_groups_lags_benchmarks.py, part 5, which changes only rows
with no interest expense and an interest paid), and with both; the substitution is also applied to the development rows
as a sensitivity, with the development tables unchanged. For the accuracy ratios, each variant's holdout firm-years are
scored by the 2012-2018 fit (with the substituted interest cover where it applies) and by the logit alone refitted
cross-validated in the plan's five parts of holdout registrants (held_bc.py, part b3); intervals are 95% percentile
intervals over 2,000 resamples of holdout registrants with the plan's seed (5), differences paired. The Monte Carlo error
of each interval end and bootstrap standard error is the standard deviation over 1,000 resamples of the 2,000 draws.
The all-years refit's cross-validated accuracy ratio (0.656) is reproduced as a check only, with no interval, which is
row (p) of Table IA.C1 and not approved here.
"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
MC_REPS = 1000
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
TEST = os.path.realpath(os.path.join(HERE, "..", "test")) + os.sep


def load_module(name, path):
    assert not os.path.realpath(path).startswith(TEST), "opens nothing in test/"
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


def resample(codes, G, rng):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    return np.repeat(np.arange(codes.size), times[codes])


def mc_error(v):
    rng = np.random.default_rng([SEED, 1])
    B = np.array([(np.percentile(w, 2.5), np.percentile(w, 97.5), w.std(ddof=1))
                  for w in (v[rng.integers(0, v.size, v.size)] for _ in range(MC_REPS))])
    return B.std(axis=0, ddof=1)


out = []


def put(part, result, estimate, draws=None, **extra):
    row = {"item": "(h)", "part": part, "result": result, "estimate": estimate}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        m = mc_error(v)
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size,
                   mc_se_low=m[0], mc_se_high=m[1], mc_se_se=m[2])
    row.update(extra)
    out.append(row)
    tail = f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else (f"  se {extra['se']:.4f}" if "se" in extra else "")
    print(f"{part:6} {result:96} {estimate:10.4f}{tail}", flush=True)


def save():
    pd.DataFrame(out).to_csv(os.path.join(HERE, "holdout_posthoc_h_interest.csv"), index=False)


# ---- the rows (as held_bc.py) -----------------------------------------------------------------------------------------
R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
R = R[R["split"].isin(["development", "test"])].reset_index(drop=True)
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd"])
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
R["pd"] = S["pd"].values
y = R[fm.OUTCOME].astype(float).to_numpy()
dev, test = R["split"].eq("development").to_numpy(), R["split"].eq("test").to_numpy()
D, T = R[dev].reset_index(drop=True), R[test].reset_index(drop=True)
yD, yT = y[dev], y[test]
pT = T["pd"].to_numpy()
codesT, uniqT = pd.factorize(T["cik"])
years = T["obs_year"].to_numpy()
no25 = years != 2025
assert (len(D), yD.sum(), D["cik"].nunique()) == (28093, 218, 6262), "the development firm-years of Table 2"
assert (len(T), yT.sum(), uniqT.size) == (23027, 219, 5250), "the holdout firm-years of Table 3"
assert ((years == 2025).sum(), yT[years == 2025].sum()) == (3522, 21), "2025 in Table 7"
assert (no25.sum(), yT[no25].sum()) == (19505, 198), "the holdout years 2020 to 2024 of Table 7"
assert round(accuracy_ratio(pT, yT), 3) == 0.654


def substitute(X):
    """Interest paid in place of a missing interest expense (holdout_groups_lags_benchmarks.py, part 5)."""
    ic = pd.to_numeric(X["item_intexp"], errors="coerce")
    paid = pd.to_numeric(X["item_intpaid"], errors="coerce")
    sub = ic.isna() & paid.notna()
    ebit = pd.to_numeric(X["item_ebit"], errors="coerce")
    bottom = ic.fillna(paid)
    den = (bottom + ebit.abs()).where(bottom >= 0)
    X2 = X.copy()
    X2.loc[sub, "int_cover"] = ebit.div(den.where(den > 0))[sub]
    return X2, sub.to_numpy()


T2, subT = substitute(T)
D2, subD = substitute(D)
put("data", "share of 2025 holdout firm-years with interest cover missing, as published (70.6% in IA.N)", 100 * float(T.loc[years == 2025, "int_cover"].isna().mean()))
put("data", "share of 2025 holdout firm-years with an interest cover after the substitution (73.8% in IA.N)", 100 * float(T2.loc[years == 2025, "int_cover"].notna().mean()))
put("data", "holdout firm-years whose interest cover the substitution changes", int(subT.sum()), of_2025=int((subT & ~no25).sum()))
put("data", "development firm-years whose interest cover the substitution would change", int(subD.sum()))
assert round(100 * float(T.loc[years == 2025, "int_cover"].isna().mean()), 1) == 70.6
assert round(100 * float(T2.loc[years == 2025, "int_cover"].notna().mean()), 1) == 73.8

# ---- the 2012-2018 fit (Table 2) --------------------------------------------------------------------------------------
tabD, parD, covD, XD = fm.learn(D, INPUTS)
seD = np.sqrt(np.diag(covD))
assert round(float(parD["int_cover"]), 3) == 0.449 and round(float(np.sqrt(covD.loc["int_cover", "int_cover"])), 3) == 0.098, "Table 2"
TERMS = ["const"] + INPUTS
for k, s in zip(TERMS, seD):
    put("table2", f"2012-2018 fit, coefficient {k}", float(parD[k]), se=float(s))
XD2 = fm.score(D2, tabD, parD)[1][INPUTS]             # development rows with the substitution, the same tables


def clustered_logit(yv, X, groups):
    res = sm.Logit(np.asarray(yv, float), sm.add_constant(X.astype(float), has_constant="add")).fit(
        disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": pd.factorize(groups)[0]})
    assert res.mle_retvals.get("converged", True)
    return res


VARIANTS = {"all holdout years (Table IA.N2)": (np.ones(len(T), bool), False, False),
            "without 2025": (no25, False, False),
            "all years, interest paid in place of a missing interest expense": (np.ones(len(T), bool), True, False),
            "without 2025, interest paid in place of a missing interest expense": (no25, True, False),
            "all years, interest paid, development rows substituted too": (np.ones(len(T), bool), True, True),
            "without 2025, interest paid, development rows substituted too": (no25, True, True)}
XT_of = {}
for name, (m, sub_h, sub_d) in VARIANTS.items():
    Th = (T2 if sub_h else T)[m].reset_index(drop=True)
    XTv = fm.score(Th, tabD, parD)[1][INPUTS]
    XT_of[name] = XTv
    yh = yT[m]
    lg = clustered_logit(yh, XTv, Th["cik"])
    put(name[:6], f"{name}: holdout firm-years (default firm-years)", int(m.sum()), flagged=int(yh.sum()), registrants=int(Th["cik"].nunique()))
    if sub_d:
        lgd = clustered_logit(yD, XD2, D["cik"])
        for k in TERMS:
            put(name[:6], f"{name}: development logit, coefficient {k} (development rows substituted)", float(lgd.params[k]), se=float(lgd.bse[k]))
    for k in TERMS:
        put(name[:6], f"{name}: holdout logit, coefficient {k}", float(lg.params[k]), se=float(lg.bse[k]))
    Xd = XD2 if sub_d else XD[INPUTS]
    Z = pd.concat([Xd.astype(float), XTv.astype(float)], ignore_index=True)
    h = np.r_[np.zeros(len(D)), np.ones(len(XTv))]
    for k in INPUTS:
        Z[f"h_{k}"] = Z[k] * h
    Z["h"] = h
    Z = sm.add_constant(Z, has_constant="add")
    groups = pd.concat([D["cik"], Th["cik"]], ignore_index=True)
    st = sm.Logit(np.r_[yD, yh], Z).fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": pd.factorize(groups)[0]})
    for k in INPUTS:
        put(name[:6], f"{name}: holdout minus development, coefficient {k} (stacked fit)", float(st.params[f"h_{k}"]),
            se=float(st.bse[f"h_{k}"]), p=float(st.pvalues[f"h_{k}"]))
    inter = [f"h_{k}" for k in INPUTS]
    w = st.wald_test(np.eye(len(Z.columns))[[list(Z.columns).index(n) for n in inter]], scalar=True)
    put(name[:6], f"{name}: Wald test, six coefficients equal, chi-squared (6 df)", float(w.statistic), df=6, p=float(w.pvalue))
    zf_in, zr_in = XTv.to_numpy(float) @ parD[INPUTS].to_numpy(float), XTv.to_numpy(float) @ lg.params[INPUTS].to_numpy(float)
    corr = float(np.corrcoef(zf_in, zr_in)[0, 1])
    put(name[:6], f"{name}: Pearson correlation of the refitted (all these firm-years) and 2012-2018 linear scores", corr)
    if name.startswith("all holdout years"):
        assert round(corr, 3) == 0.970, "IA.N"
        assert round(float(lg.params["int_cover"]), 3) == 0.058, "Table IA.N2"
        assert round(float(st.params["h_int_cover"]), 3) == -0.391 and round(float(st.bse["h_int_cover"]), 3) == 0.137, "Table IA.N2"
        assert round(float(w.statistic), 1) == 17.4, "Table IA.N2"
save()

# ---- accuracy ratios: the 2012-2018 fit and the logit alone refitted cross-validated, on each variant's rows ---------------
ciks = pd.Series(T["cik"].unique())
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
fold_of = pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())   # the plan's assignment (held_bc.py)
fold = T["cik"].map(fold_of).to_numpy()
p2 = fm.p_of(fm.score(T2, tabD, parD)[0])                 # the 2012-2018 fit with the substituted interest cover


def cv_logit(m, Xv):
    """The logit alone on the 2012-2018 transforms, refitted in the plan's five parts of holdout registrants."""
    f, yy = fold[m], yT[m]
    pv = np.full(m.sum(), np.nan)
    for k in range(fm.FOLDS):
        tr, te = f != k, f == k
        res = sm.Logit(yy[tr], sm.add_constant(Xv[tr].astype(float), has_constant="add")).fit(disp=0, maxiter=200)
        pv[te] = res.predict(sm.add_constant(Xv[te].astype(float), has_constant="add"))
    return pv


AR_VARIANTS = ["all holdout years (Table IA.N2)", "without 2025", "all years, interest paid in place of a missing interest expense",
               "without 2025, interest paid in place of a missing interest expense"]
frozen, refit, masks = {}, {}, {}
for name in AR_VARIANTS:
    m, sub_h, _ = VARIANTS[name]
    masks[name] = m
    frozen[name] = (p2 if sub_h else pT)[m]
    refit[name] = cv_logit(m, XT_of[name].to_numpy(float))
    a_f, a_r = accuracy_ratio(frozen[name], yT[m]), accuracy_ratio(refit[name], yT[m])
    if name.startswith("all holdout years"):
        assert round(a_r, 3) == 0.656 and round(a_f, 3) == 0.654, "Table IA.N1"
        put("ar", f"{name}: 2012-2018 fit, accuracy ratio (check, no interval)", a_f)
        put("ar", f"{name}: logit alone refitted, cross-validated, accuracy ratio (check, no interval: row (p))", a_r)
rng = np.random.default_rng(SEED)
names_b = AR_VARIANTS[1:]
B = {n: np.full((REPS, 2), np.nan) for n in names_b}
for b in range(REPS):
    i = resample(codesT, uniqT.size, rng)
    for n in names_b:
        m = masks[n]
        pos = np.cumsum(m) - 1                                # the row's place among the variant's rows
        j = i[m[i]]
        B[n][b] = accuracy_ratio(frozen[n][pos[j]], yT[j]), accuracy_ratio(refit[n][pos[j]], yT[j])
for n in names_b:
    m = masks[n]
    a_f, a_r = accuracy_ratio(frozen[n], yT[m]), accuracy_ratio(refit[n], yT[m])
    put("ar", f"{n}: 2012-2018 fit, accuracy ratio", a_f, B[n][:, 0])
    put("ar", f"{n}: logit alone refitted on these firm-years, cross-validated, accuracy ratio", a_r, B[n][:, 1])
    put("ar", f"{n}: refitted minus 2012-2018 fit (paired)", a_r - a_f, B[n][:, 1] - B[n][:, 0])
assert round(accuracy_ratio(frozen["without 2025"], yT[no25]), 3) == 0.646, "IA.N"
assert round(accuracy_ratio(frozen[AR_VARIANTS[2]], yT), 3) == 0.664, "IA.N"
assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"
save()
print("wrote holdout_posthoc_h_interest.csv")
