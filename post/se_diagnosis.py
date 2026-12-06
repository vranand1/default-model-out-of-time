"""Why the bootstrap of the whole pipeline gives smaller standard errors than the clustered ones (Table 4), and a
measure of sampling variation that can be compared across resamples. DEVELOPMENT rows only; no gap or test flag is read.

    python se_diagnosis.py         writes se_diagnosis.csv (about two minutes)

The resamples are the same B draws of registrants as robustness.py (same seed). On each resample two fits are made:
  fixed     the logit alone, refitted on the transform values of the published tables (model/fit_model.py, `learn`
            on all development rows), which is the setting the clustered standard errors describe;
  pipeline  the transform tables and the logit refitted together, as in robustness.py.
Three quantities are compared:
  1. the coefficients beta_j;
  2. the spread of each input's contribution to the log-odds between fixed positions,
        Delta_j = beta_j * [ w_j(x_j,hi) - w_j(x_j,lo) ],
     where x_j,lo and x_j,hi are the medians of the lowest and highest published groups of input j and w_j is the
     transform of that fit (the published one for `fixed`, the resample's own for `pipeline`);
  3. the fitted log-odds s_i of every development row, scored by the resample's fit; for each row the standard
     deviation over resamples, summarized by its median over rows.
Quantities 2 and 3 have the same meaning in every resample, whichever tables the fit uses; the coefficient does not.
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
B, SEED = 1000, 11                                                       # as robustness.py

spec = importlib.util.spec_from_file_location("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
fm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fm)
df = fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet"))      # load() blanks every gap and test flag
D = df[df["split"].eq("development")].reset_index(drop=True)
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
y = fm.flags(D).to_numpy(float)

tables0, params0, cov0, T0 = fm.learn(D, INPUTS)
se_cl = pd.Series(np.sqrt(np.diag(np.asarray(cov0))), index=params0.index)
X0 = sm.add_constant(T0.astype(float), has_constant="add").to_numpy(float)
pos = {}                                                                 # medians of the lowest and highest groups
for k in INPUTS:
    x = pd.to_numeric(D[k], errors="coerce")
    g = tables0[k][tables0[k]["low"].notna()]
    lo = x[(x >= g["low"].iloc[0]) & (x <= g["high"].iloc[0])].median()
    hi = x[(x >= g["low"].iloc[-1]) & (x <= g["high"].iloc[-1])].median()
    pos[k] = pd.Series([lo, hi])
w_at = lambda tabs, k: fm.apply_transform(tabs[k], pos[k]).to_numpy(float)

ciks = D["cik"].unique()
by_cik = {c: ix for c, ix in D.groupby("cik").indices.items()}
rng = np.random.default_rng(SEED)
bf, bp, df_, dp, spread = [], [], [], [], []
n = len(D); s1f = np.zeros(n); s2f = np.zeros(n); s1p = np.zeros(n); s2p = np.zeros(n); used = 0
for b in range(B):
    pick = rng.choice(ciks, size=len(ciks), replace=True)
    idx = np.concatenate([by_cik[c] for c in pick])
    R = D.iloc[idx].reset_index(drop=True)
    R["cik"] = np.repeat(np.arange(len(pick)), [len(by_cik[c]) for c in pick])
    try:
        tb, pb, _, _ = fm.learn(R, INPUTS)
    except SystemExit:
        continue
    used += 1
    f = sm.Logit(y[idx], X0[idx]).fit(disp=0, maxiter=200).params        # fixed tables, logit alone
    pf = pd.Series(f, index=params0.index)
    bf.append(pf); bp.append(pb)
    df_.append({k: pf[k] * np.diff(w_at(tables0, k))[0] for k in INPUTS})
    dp.append({k: pb[k] * np.diff(w_at(tb, k))[0] for k in INPUTS})
    spread.append({k: np.diff(w_at(tb, k))[0] for k in INPUTS})
    zf = X0 @ f
    zp, _ = fm.score(D, tb, pb)
    zp = zp.to_numpy(float)
    s1f += zf; s2f += zf ** 2; s1p += zp; s2p += zp ** 2
bf, bp, df_, dp, spread = map(pd.DataFrame, (bf, bp, df_, dp, spread))
sdf = np.sqrt((s2f - s1f ** 2 / used) / (used - 1)); sdp = np.sqrt((s2p - s1p ** 2 / used) / (used - 1))

rows = [("resamples used, of B", used, f"seed {SEED}, as robustness.py")]
for k in params0.index:
    rows.append((f"coefficient of {k}: standard error, clustered", round(float(se_cl[k]), 3), "model/fit_model.py"))
    rows.append((f"coefficient of {k}: bootstrap standard deviation, tables fixed", round(float(bf[k].std()), 3), ""))
    rows.append((f"coefficient of {k}: bootstrap standard deviation, pipeline", round(float(bp[k].std()), 3), ""))
    rows.append((f"coefficient of {k}: published estimate", round(float(params0[k]), 3), ""))
    rows.append((f"coefficient of {k}: bootstrap mean, pipeline", round(float(bp[k].mean()), 3), ""))
r_fix = (bf[INPUTS].std() / se_cl[INPUTS])
rows.append(("tables fixed over clustered, six inputs: lowest ratio", round(float(r_fix.min()), 2), str(r_fix.idxmin())))
rows.append(("tables fixed over clustered, six inputs: highest ratio", round(float(r_fix.max()), 2), str(r_fix.idxmax())))
cor = [float(np.corrcoef(bp[k], spread[k])[0, 1]) for k in INPUTS]
rows.append(("pipeline: correlation over resamples of beta_j with its own transform spread, six inputs: lowest", round(min(cor), 2), ""))
rows.append(("pipeline: correlation over resamples of beta_j with its own transform spread, six inputs: highest", round(max(cor), 2), ""))
for k in INPUTS:
    rows.append((f"spread Delta of {k}: published", round(float(params0[k] * np.diff(w_at(tables0, k))[0]), 3), "beta * (w at highest-group median - w at lowest-group median)"))
    rows.append((f"spread Delta of {k}: bootstrap standard deviation, tables fixed", round(float(df_[k].std()), 3), ""))
    rows.append((f"spread Delta of {k}: bootstrap standard deviation, pipeline", round(float(dp[k].std()), 3), ""))
r_d = dp.std() / df_.std()
rows.append(("spread Delta, pipeline over tables fixed, six inputs: lowest ratio", round(float(r_d.min()), 2), str(r_d.idxmin())))
rows.append(("spread Delta, pipeline over tables fixed, six inputs: highest ratio", round(float(r_d.max()), 2), str(r_d.idxmax())))
rows.append(("fitted log-odds of a development row: median over rows of its bootstrap standard deviation, tables fixed", round(float(np.median(sdf)), 3), ""))
rows.append(("fitted log-odds of a development row: median over rows of its bootstrap standard deviation, pipeline", round(float(np.median(sdp)), 3), ""))
ratio_rows = sdp / sdf
rows.append(("fitted log-odds: pipeline over tables fixed, median over rows", round(float(np.median(ratio_rows)), 2), ""))
rows.append(("fitted log-odds: share of rows where pipeline exceeds tables fixed, percent", round(100 * float((ratio_rows > 1).mean()), 1), ""))
out = pd.DataFrame(rows, columns=["count", "value", "note"])
out.to_csv(os.path.join(HERE, "se_diagnosis.csv"), index=False)
with pd.option_context("display.max_colwidth", 120, "display.width", 250):
    print(out.to_string(index=False))
