"""Two of the comparisons that the paper first held back (now Internet Appendix IA.D), run after the owner's decision to read the holdout
outcomes again for them. Both are post hoc, and the paper prints each with those words. The data route is that of
holdout_inperiod_stops_bootstrap.py. No gap flag is read. Nothing in test/ is run or imported.

    python held_bc.py              writes held_bc.csv (several minutes)

(b) The coefficients of the in-period fit beside those of Table 4.
    b1. The full pipeline (tables and logit) fitted on all holdout firm-years: its coefficients beside the frozen
        ones. Each set multiplies its own transform, so the two are compared as shares of each input's own signal,
        not tested against each other.
    b2. The test of equality, on common inputs: both periods scored with the frozen development tables, stacked,
        and one logit fitted with every input interacted with a holdout indicator; the six interactions (and the
        seven, with the intercept's) tested jointly with a Wald test, standard errors clustered by registrant across
        both periods, because 71.1% of holdout firm-years come from registrants that also have development years.
    b3. The calibration slope (equation 14) of the in-period fits on the holdout firm-years, each holdout firm-year
        scored by the fit that left out its registrant (five parts, the plan's assignment): for the full pipeline,
        and for the logit alone refitted on the frozen tables. Beside them, the frozen fit's 0.793 and the
        development left-out slope.
(c) The re-estimation gain like for like. Each holdout part is scored by a fit on a random set of development
    registrants with as many firm-years as the in-period fit for that part had, and the five parts' scores are pooled
    as the in-period scores are. The like-for-like gain is the in-period accuracy ratio minus this one: the training
    size and the pooling are then the same on both sides. Twenty draws of the development registrants; the interval
    resamples holdout registrants 2,000 times (the plan's seed) with the scores of each draw held fixed. Familiarity
    (development fits that saw earlier years of holdout registrants) and later years scoring earlier ones remain.
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
DRAWS = 20                                 # development subsamples for (c)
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


def resample(codes, G, rng):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    return np.repeat(np.arange(codes.size), times[codes])


def calibration(p, y, cik):
    s = np.log(p / (1 - p))
    res = sm.Logit(np.asarray(y, float), sm.add_constant(s)).fit(disp=0, cov_type="cluster", cov_kwds={"groups": pd.factorize(cik)[0]})
    return res.params, res.bse


out = []


def put(part, result, estimate, draws=None, **extra):
    row = {"part": part, "result": result, "estimate": estimate}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    row.update(extra)
    out.append(row)
    print(f"{part:4} {result:100} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


def save():
    pd.DataFrame(out).to_csv(os.path.join(HERE, "held_bc.csv"), index=False)


# ---- the rows (as holdout_inperiod_stops_bootstrap.py) --------------------------------------------------------------------------------------------
R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
R = R[R["split"].isin(["development", "test"])].reset_index(drop=True)
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd", "pd_left_out"])
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
R["pd"], R["pd_left_out"] = S["pd"].values, S["pd_left_out"].values
y = R[fm.OUTCOME].astype(float).to_numpy()
dev, test = R["split"].eq("development").to_numpy(), R["split"].eq("test").to_numpy()
D, T = R[dev].reset_index(drop=True), R[test].reset_index(drop=True)
yD, yT = y[dev], y[test]
pT, pDlo = T["pd"].to_numpy(), D["pd_left_out"].to_numpy()
codesT, uniqT = pd.factorize(T["cik"])
ar_test = accuracy_ratio(pT, yT)
put("chk", "headline accuracy ratio, holdout (0.654 in the paper)", ar_test)
(a_pub, b_pub), (sa_pub, sb_pub) = calibration(pT, yT, T["cik"])
put("chk", "calibration slope, frozen fit on the holdout (0.793 in the paper)", b_pub, se=sb_pub)
Tcv = T.assign(split="development")              # the holdout rows, labelled so that the fitting functions take their flags

# ---- (b1) the in-period pipeline's coefficients beside the frozen ones ---------------------------------------------------
tabD, parD, covD, XD = fm.learn(D, INPUTS)
tabT, parT, covT, XT = fm.learn(Tcv, INPUTS)
for k in ["const"] + INPUTS:
    put("b1", f"coefficient {k}: frozen (development tables)", float(parD[k]), se=float(np.sqrt(covD.loc[k, k])))
    put("b1", f"coefficient {k}: in-period (holdout tables)", float(parT[k]), se=float(np.sqrt(covT.loc[k, k])))
save()

# ---- (b2) equality on common inputs: frozen tables, stacked, interacted ------------------------------------------------
_, XTd = fm.score(T, tabD, parD)                 # holdout rows through the development tables
XTd = XTd[INPUTS]
lgT = sm.Logit(yT, sm.add_constant(XTd.astype(float), has_constant="add")).fit(
    disp=0, cov_type="cluster", cov_kwds={"groups": codesT})
for k in ["const"] + INPUTS:
    put("b2", f"coefficient {k}: logit refitted on the holdout, development tables", float(lgT.params[k]), se=float(lgT.bse[k]))
Z = pd.concat([XD[INPUTS].astype(float), XTd.astype(float)], ignore_index=True)
h = np.r_[np.zeros(len(D)), np.ones(len(T))]
for k in INPUTS:
    Z[f"h_{k}"] = Z[k] * h
Z["h"] = h
Z = sm.add_constant(Z, has_constant="add")
cik_all = pd.concat([D["cik"], T["cik"]], ignore_index=True)
st = sm.Logit(np.r_[yD, yT], Z).fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": pd.factorize(cik_all)[0]})
inter = [f"h_{k}" for k in INPUTS]
for names, label in ((inter, "six slopes"), (inter + ["h"], "six slopes and the intercept")):
    w = st.wald_test(np.eye(len(Z.columns))[[list(Z.columns).index(n) for n in names]], scalar=True)
    put("b2", f"Wald test of equality, {label}: chi-squared", float(w.statistic), df=len(names), p=float(w.pvalue))
for k in INPUTS:
    put("b2", f"holdout minus development, coefficient {k} (stacked fit)", float(st.params[f"h_{k}"]), se=float(st.bse[f"h_{k}"]),
        p=float(st.pvalues[f"h_{k}"]))
# one number for the size of the change: the in-period linear score regressed on the frozen one, holdout rows
zD_on_T = XTd.to_numpy(float) @ parD[INPUTS].to_numpy(float)
zT_on_T = XTd.to_numpy(float) @ lgT.params[INPUTS].to_numpy(float)
put("b2", "slope of the refitted score on the frozen score, holdout rows (common tables)", float(np.polyfit(zD_on_T, zT_on_T, 1)[0]))
put("b2", "Pearson correlation, refitted and frozen scores, holdout rows", float(np.corrcoef(zD_on_T, zT_on_T)[0, 1]))
put("b2", "Spearman rank correlation, refitted and frozen scores, holdout rows", float(pd.Series(zD_on_T).corr(pd.Series(zT_on_T), method="spearman")))
save()

# ---- (b3) calibration slopes of the in-period fits, each holdout firm-year left out with its registrant -------------------
p_cv = fm.left_out(Tcv, INPUTS).to_numpy()       # full pipeline, five parts (the plan's assignment)
(a1, b1), (sa1, sb1) = calibration(p_cv, yT, T["cik"])
put("b3", "calibration slope, in-period pipeline, holdout left-out scores", b1, se=sb1, intercept=a1)
put("b3", "accuracy ratio, the same scores (0.657 in Table 12, Panel A)", accuracy_ratio(p_cv, yT))
ciks = pd.Series(T["cik"].unique())
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
fold_of = pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())
fold = T["cik"].map(fold_of).to_numpy()
p_lg = np.full(len(T), np.nan)
for f in range(fm.FOLDS):
    tr, te = fold != f, fold == f
    m = sm.Logit(yT[tr], sm.add_constant(XTd[tr].astype(float), has_constant="add")).fit(disp=0)
    p_lg[te] = m.predict(sm.add_constant(XTd[te].astype(float), has_constant="add"))
(a2, b2), (sa2, sb2) = calibration(p_lg, yT, T["cik"])
put("b3", "calibration slope, logit alone refitted on development tables, holdout left-out scores", b2, se=sb2, intercept=a2)
put("b3", "accuracy ratio, the same scores", accuracy_ratio(p_lg, yT))
(a3, b3), (sa3, sb3) = calibration(pDlo, yD, D["cik"])
put("b3", "calibration slope, development left-out scores (Table 8, Panel B)", b3, se=sb3)
rng = np.random.default_rng(SEED)
BB = np.full((REPS, 3), np.nan)
for r in range(REPS):
    i = resample(codesT, uniqT.size, rng)
    s_pub, s_cv, s_lg = (np.log(p[i] / (1 - p[i])) for p in (pT, p_cv, p_lg))
    for j, s in enumerate((s_pub, s_cv, s_lg)):
        try:
            BB[r, j] = sm.Logit(yT[i], sm.add_constant(s)).fit(disp=0).params[1]
        except Exception:
            pass
put("b3", "in-period pipeline slope minus frozen slope (paired)", b1 - b_pub, BB[:, 1] - BB[:, 0])
put("b3", "refitted-logit slope minus frozen slope (paired)", b2 - b_pub, BB[:, 2] - BB[:, 0])
save()

# ---- (c) the re-estimation gain like for like -------------------------------------------------------------------------------
ar_cv = accuracy_ratio(p_cv, yT)
target = [int((fold != f).sum()) for f in range(fm.FOLDS)]
put("c", "rows in each in-period training set (mean of five)", float(np.mean(target)))
cikD = pd.Series(D["cik"].unique())
rowsD = D.groupby("cik").size()
ARS, P, DRAW_LINES = [], [], []
for d in range(DRAWS):
    rng = np.random.default_rng(1000 + d)
    p_m = np.full(len(T), np.nan)
    flagged = []
    for f in range(fm.FOLDS):
        order_d = cikD.iloc[rng.permutation(len(cikD))]
        take = order_d[(rowsD.loc[order_d].cumsum() <= target[f]).to_numpy()]
        sub = D[D["cik"].isin(take)]
        flagged.append(float(yD[D["cik"].isin(take).to_numpy()].sum()))
        tab, par, _, _ = fm.learn(sub, INPUTS)
        z, _ = fm.score(T[fold == f], tab, par)
        p_m[fold == f] = fm.p_of(z)
    ARS.append(accuracy_ratio(p_m, yT))
    P.append(p_m)
    DRAW_LINES.append(f"  draw {d + 1}: development fits of {np.mean(target):.0f} rows, {np.mean(flagged):.0f} flagged; accuracy ratio {ARS[-1]:.4f}\n")
    print(DRAW_LINES[-1], end="", flush=True)
ARS = np.array(ARS)
with open(os.path.join(HERE, "held_bc_draws.txt"), "w") as fh:                  # the draws, as printed
    fh.writelines(DRAW_LINES)
put("c", "accuracy ratio, holdout parts scored by size-matched development fits, pooled (mean of draws)", float(ARS.mean()),
    sd_draws=float(ARS.std(ddof=1)), min_draw=float(ARS.min()), max_draw=float(ARS.max()))
put("c", "accuracy ratio, in-period fits (five parts, pooled)", ar_cv)
put("c", "accuracy ratio, frozen fit (all development rows, one fit)", ar_test)
rng = np.random.default_rng(SEED)
G = np.full((REPS, 2), np.nan)
for r in range(REPS):
    i = resample(codesT, uniqT.size, rng)
    a_cv = accuracy_ratio(p_cv[i], yT[i])
    G[r] = a_cv - np.mean([accuracy_ratio(p[i], yT[i]) for p in P[:5]]), a_cv - accuracy_ratio(pT[i], yT[i])
put("c", "re-estimation gain like for like: in-period minus size-matched development (paired; interval over first five draws)",
    float(ar_cv - ARS.mean()), G[:, 0])
put("c", "re-estimation gain as in equation (16): in-period minus frozen (paired)", float(ar_cv - ar_test), G[:, 1])
put("c", "frozen minus size-matched development: the two biases removed", float(ar_test - ARS.mean()))
save()
print("wrote held_bc.csv")
