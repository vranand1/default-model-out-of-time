"""Checks asked for by a fifth referee that read development rows only, or no flag at all. No test flag is read, no gap
flag is read, and nothing in test/ is run or imported (two of its frozen output files are read as text).

    python dev_first_fit_benchmarks_dispersion.py             writes dev_first_fit_benchmarks_dispersion.csv and leases_all.csv (a few minutes)

1. The first fit, on the seven inputs fixed before it, which the plan's rule cut to six: every coefficient, development
   rows only (model/fit_model.py, its own functions; the module blanks gap and test flags when it loads the rows).
2. The three benchmarks of holdout_groups_lags_benchmarks.py re-estimated and scored on development rows left out, with the five parts of
   registrants that give the paper's 0.745, beside the model's left-out probabilities on the same rows, and on the
   rows where all of them exist. Their specification is that of holdout_groups_lags_benchmarks.py, copied here.
3. The dispersion of the yearly counts by equation (12), with the divisor stated: the seven development years around
   the left-out predictions (test/by_year_rehearsal.csv) and the six test years around the predictions
   (test/by_year.csv), both frozen files whose counts the paper already prints.
4. The share of sample rows carrying an operating lease liability, by fiscal year, 2016 to 2024 (no flag read).
5. The share of rows removed at each step of the sample waterfall (counts already printed in Table 2).
6. The registrants behind each group of test rows in Table 6, and the overlap of registrants between the periods
   (no flag read).
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import scipy.stats as sps
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))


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
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


out = []


def put(part, result, estimate, note=""):
    out.append({"part": part, "result": result, "estimate": estimate, "note": note})


# ---- the development rows (fm.load blanks every gap and test flag) ---------------------------------------------------------
ALL = fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
D = ALL[ALL["split"].eq("development")]
y = fm.flags(D)

# ---- 1. the first fit, seven inputs ------------------------------------------------------------------------------------------
inputs7 = list(fm.CONFIG["inputs"])
tables, params, cov, T = fm.learn(D, inputs7)
se = np.sqrt(np.diag(cov))
for k, name in enumerate(params.index):
    put("first fit", f"{name}: coefficient", float(params.iloc[k]))
    put("first fit", f"{name}: clustered standard error", float(se[k]))
    put("first fit", f"{name}: odds multiplier", float(np.exp(params.iloc[k])))
X = sm.add_constant(T.astype(float), has_constant="add")
res = sm.Logit(np.asarray(y, float), X).fit(disp=0, maxiter=200)
put("first fit", "log-likelihood", float(res.llf))
put("first fit", "Akaike information criterion", float(res.aic))

# ---- 2. the re-estimated benchmarks on development rows left out ------------------------------------------------------------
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
    f["o_intwo"] = ((ni < 0) & (chg > -1)).astype(float).where(ni.notna() & chg.notna())
    f["o_chin"] = chg
    f["s_nita"], f["s_tlta"], f["s_cashta"], f["s_size"] = ni / A, Dl / A, col("cash") / A, np.log(A)
    return f.replace([np.inf, -np.inf], np.nan)


FORMS = {"logit on the four ratios of Z''": ["z_x1", "z_x2", "z_x3", "z_x4"],
         "O-score": ["o_size", "o_tlta", "o_wcta", "o_clca", "o_oeneg", "o_nita", "o_futl", "o_intwo", "o_chin"],
         "accounting hazard logit": ["s_nita", "s_tlta", "s_cashta", "s_size"]}
binary = {"o_oeneg", "o_intwo"}
F = items(D)
ciks = pd.Series(D["cik"].unique())                      # the five parts of fm.left_out, dealt in the same order
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
fold = D["cik"].map(pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())).to_numpy()
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out", "benchmark"])
S = S[S["split"].eq("development")]
assert (S["cik"].values == D["cik"].values).all() and (S["period_end"].values == D["period_end"].values).all()
p_model, z_pub = S["pd_left_out"].to_numpy(), -S["benchmark"].to_numpy()
yv = y.to_numpy()
risk = {}
for name, cols in FORMS.items():
    have = F[cols].notna().all(axis=1).to_numpy()
    cont = [c for c in cols if c not in binary]
    r = np.full(len(D), np.nan)
    for f_ in range(fm.FOLDS):
        tr, te = have & (fold != f_), have & (fold == f_)
        lo, hi = F.loc[tr, cont].quantile(0.01), F.loc[tr, cont].quantile(0.99)
        prep = lambda m: sm.add_constant(F.loc[m, cols].assign(**{c: F.loc[m, c].clip(lo[c], hi[c]) for c in cont}), has_constant="add")
        fit = sm.Logit(yv[tr], prep(tr)).fit(disp=0, maxiter=300)
        r[te] = fit.predict(prep(te))
    risk[name] = r
    m = ~np.isnan(r)
    put("benchmarks, development", f"{name}: development rows with a score", int(m.sum()), f"{int(yv[m].sum())} flagged")
    put("benchmarks, development", f"{name}: left-out accuracy ratio", accuracy_ratio(r[m], yv[m]))
    put("benchmarks, development", f"{name}: the model's left-out accuracy ratio on those rows", accuracy_ratio(p_model[m], yv[m]))
risk["Z'' with its published coefficients"] = z_pub
common = np.all([~np.isnan(v) for v in risk.values()], axis=0)
put("benchmarks, development", "rows where every benchmark has a score", int(common.sum()), f"{int(yv[common].sum())} flagged")
put("benchmarks, development", "the model on those rows: left-out accuracy ratio", accuracy_ratio(p_model[common], yv[common]))
for name, r in risk.items():
    put("benchmarks, development", f"{name} on those rows: accuracy ratio", accuracy_ratio(r[common], yv[common]))

# ---- 3. the dispersion of the yearly counts, divisor stated -------------------------------------------------------------------
for label, file, k in [("development years, around the left-out predictions", "by_year_rehearsal.csv", 0),
                       ("test years, around the predictions", "by_year.csv", 0)]:
    b = pd.read_csv(os.path.join(HERE, "..", "test", file))
    chi = float((((b["flagged"] - b["predicted"]) ** 2) / b["predicted"]).sum())
    n = len(b)
    put("dispersion", f"{label}: years", n)
    put("dispersion", f"{label}: chi-square sum", chi)
    put("dispersion", f"{label}: dispersion, divisor T - {k}", chi / (n - k))
    put("dispersion", f"{label}: dispersion, divisor T - 1", chi / (n - 1))
    put("dispersion", f"{label}: 95% range, divisor T, chi-square with T df: low", chi / sps.chi2.ppf(0.975, n))
    put("dispersion", f"{label}: 95% range, divisor T, chi-square with T df: high", chi / sps.chi2.ppf(0.025, n))

# ---- 4. operating leases by fiscal year, all sample rows (no flag read) --------------------------------------------------------
L = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=["period_end", "item_oll"])
fy = L["period_end"].dt.year - (L["period_end"].dt.month <= 5)
t = pd.DataFrame({"fiscal_year": fy, "has": pd.to_numeric(L["item_oll"], errors="coerce").fillna(0) > 0})
t = t[t["fiscal_year"].between(2016, 2024)].groupby("fiscal_year")["has"].agg(["size", "mean"]).reset_index()
t.columns = ["fiscal_year", "rows", "share_with_lease"]
t["pct_with_lease"] = (100 * t["share_with_lease"]).round(1)
t.to_csv(os.path.join(HERE, "leases_all.csv"), index=False)
for _, r in t.iterrows():
    put("leases", f"fiscal {int(r['fiscal_year'])}: rows", int(r["rows"]))
    put("leases", f"fiscal {int(r['fiscal_year'])}: share with an operating lease liability (per cent)", float(r["pct_with_lease"]))

# ---- 5. the waterfall: share of rows removed at each step (the counts of Table 2) ------------------------------------------------
steps = [93789, 88314, 86021, 85732, 85702, 85673, 85275, 64379, 55333, 54810]
for a, b in zip(steps[:-1], steps[1:]):
    put("waterfall", f"rows {a} to {b}: removed", a - b)
    put("waterfall", f"rows {a} to {b}: share removed (per cent)", 100 * (a - b) / a)

# ---- 6. registrants behind each group of test rows in Table 6 (no flag read) ---------------------------------------------------
Q = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "split", "benchmark"])
Qt = Q[Q["split"].eq("test")]
put("registrants", "test rows: registrants", Qt["cik"].nunique())
put("registrants", "test rows with a Z'' score: rows", int(Qt["benchmark"].notna().sum()))
put("registrants", "test rows with a Z'' score: registrants", Qt.loc[Qt["benchmark"].notna(), "cik"].nunique())
dev_ciks = set(Q.loc[Q["split"].eq("development"), "cik"])
put("registrants", "test registrants with a development row", int(Qt["cik"].drop_duplicates().isin(dev_ciks).sum()))
put("registrants", "test registrants with no development row", int((~Qt["cik"].drop_duplicates().isin(dev_ciks)).sum()))
put("registrants", "test rows of registrants with a development row (per cent)", 100 * Qt["cik"].isin(dev_ciks).mean())
put("registrants", "test registrants with a development row (per cent)", 100 * Qt["cik"].drop_duplicates().isin(dev_ciks).mean())

pd.DataFrame(out).to_csv(os.path.join(HERE, "dev_first_fit_benchmarks_dispersion.csv"), index=False)
print(pd.DataFrame(out).to_string())
