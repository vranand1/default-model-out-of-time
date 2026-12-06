"""Checks asked for by a fourth referee that read development rows only, or no flag at all. No test flag is read,
no gap flag is read, and nothing in test/ is run or imported (two of its frozen output files are read as text).

    python devcheck.py             writes devcheck.csv (a few minutes)

1. A pseudo out-of-time test inside the development years: the pipeline (tables and logit, the published inputs) is
   fitted on observation years 2012 to 2015 and scored on 2017 and 2018, with 2016 left out as 2019 is left out of
   the paper's test. The same rows are also scored by the paper's left-out fits (in period), and the two accuracy
   ratios are compared on the same resamples of registrants. The calibration slope of the out-of-time scores is given.
2. Brier and log scores of the left-out probabilities on the development rows, beside those of a flat rate.
3. The calibration fit of the left-out probabilities on the development rows, with its clustered standard errors.
4. The highest probability the fitted model can give (no flag read).
5. The spread of the yearly accuracy ratios: development years (test/by_year_rehearsal.csv) and test years
   (test/by_year.csv), read from those frozen files.
6. The share of rows with interest cover missing, by observation year (no flag read).
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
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


def calibration(p, y, cik):
    s = np.log(p / (1 - p))
    res = sm.Logit(np.asarray(y, float), sm.add_constant(s)).fit(disp=0, cov_type="cluster", cov_kwds={"groups": pd.factorize(cik)[0]})
    return res.params, res.bse


out = []


def put(part, result, estimate, draws=None, note=""):
    row = {"part": part, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{part:12} {result:85} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
R["pd"], R["pd_left_out"] = S["pd"].values, S["pd_left_out"].values
D = R[R["split"].eq("development")].reset_index(drop=True)
D["y"] = D["default_flag"].astype(float)

# ---- 1. pseudo out-of-time inside the development years --------------------------------------------------------------
fit_rows = D[D["obs_year"].between(2012, 2015)].reset_index(drop=True)
eval_rows = D[D["obs_year"].between(2017, 2018)].reset_index(drop=True)
tables, params, cov, _ = fm.learn(fit_rows, INPUTS)
z, _ = fm.score(eval_rows, tables, params)
p_oot = fm.p_of(z)
y_ev, p_in = eval_rows["y"].to_numpy(), eval_rows["pd_left_out"].to_numpy()
put("pseudo", "fit rows, 2012 to 2015", len(fit_rows), note=f"{int(fit_rows['y'].sum())} flagged")
put("pseudo", "evaluation rows, 2017 and 2018", len(eval_rows), note=f"{int(y_ev.sum())} flagged")
put("pseudo", "flagged evaluation rows", int(y_ev.sum()))
ar_oot, ar_in = accuracy_ratio(p_oot, y_ev), accuracy_ratio(p_in, y_ev)
codes, uniq = pd.factorize(eval_rows["cik"])
G = uniq.size
rng = np.random.default_rng(SEED)
B = np.full((REPS, 2), np.nan)
for b in range(REPS):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    idx = np.repeat(np.arange(codes.size), times[codes])
    B[b] = accuracy_ratio(p_in[idx], y_ev[idx]), accuracy_ratio(p_oot[idx], y_ev[idx])
put("pseudo", "accuracy ratio on 2017 and 2018, the paper's left-out fits (in period)", ar_in, B[:, 0])
put("pseudo", "accuracy ratio on 2017 and 2018, fitted on 2012 to 2015 (out of time)", ar_oot, B[:, 1])
put("pseudo", "in period minus out of time (paired)", ar_in - ar_oot, B[:, 0] - B[:, 1])
(a, b_), (sa, sb) = calibration(p_oot, y_ev, eval_rows["cik"])
put("pseudo", "calibration intercept, out-of-time scores", a, note=f"standard error {sa:.3f}")
put("pseudo", "calibration slope, out-of-time scores", b_, note=f"standard error {sb:.3f}")
put("pseudo", "calibration slope, out-of-time scores: standard error", sb)
put("pseudo", "observed over predicted, out-of-time scores", y_ev.sum() / p_oot.sum())

# ---- 2. Brier and log scores on the development rows -----------------------------------------------------------------
p, y = D["pd_left_out"].to_numpy(), D["y"].to_numpy()
flat = np.full_like(p, y.mean())
brier, brier0 = float(np.mean((p - y) ** 2)), float(np.mean((flat - y) ** 2))
logs = float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
logs0 = float(-np.mean(y * np.log(flat) + (1 - y) * np.log(1 - flat)))
put("scores", "Brier score, left-out probabilities, development rows (times 1,000)", 1000 * brier)
put("scores", "Brier score, flat rate, development rows (times 1,000)", 1000 * brier0)
put("scores", "Brier skill score (per cent)", 100 * (1 - brier / brier0))
put("scores", "log score, left-out probabilities, development rows", logs)
put("scores", "log score, flat rate, development rows", logs0)
put("scores", "log score: reduction from the flat rate (per cent)", 100 * (1 - logs / logs0))

# ---- 3. calibration of the left-out probabilities on the development rows --------------------------------------------
(a, b_), (sa, sb) = calibration(p, y, D["cik"])
put("devcal", "calibration intercept, left-out probabilities", a)
put("devcal", "calibration intercept: clustered standard error", sa)
put("devcal", "calibration slope, left-out probabilities", b_)
put("devcal", "calibration slope: clustered standard error", sb)

# ---- 4. the highest probability ---------------------------------------------------------------------------------------
T = pd.read_csv(os.path.join(HERE, "..", "model", "transforms.csv"))
C = pd.read_csv(os.path.join(HERE, "..", "model", "coefficients.csv"))
put("ceiling", "highest fitted probability on any row of the sample (per cent)", 100 * float(S["pd"].max()))
put("ceiling", "rows of the sample at that probability", int((S["pd"] >= S["pd"].max() - 1e-12).sum()))
put("ceiling", "development rows above 5 per cent (share, per cent)", 100 * float((D["pd"] > 0.05).mean()))

# ---- 5. spread of the yearly accuracy ratios ---------------------------------------------------------------------------
for name, f in (("development years", "by_year_rehearsal.csv"), ("test years", "by_year.csv")):
    ar = pd.read_csv(os.path.join(HERE, "..", "test", f))["accuracy_ratio"]
    put("years", f"yearly accuracy ratio, {name}: lowest", float(ar.min()))
    put("years", f"yearly accuracy ratio, {name}: highest", float(ar.max()))
    put("years", f"yearly accuracy ratio, {name}: standard deviation", float(ar.std(ddof=1)))

# ---- 6. interest cover missing by year ---------------------------------------------------------------------------------
miss = 100 * R.groupby("obs_year")["int_cover"].apply(lambda s: s.isna().mean())
for lo, hi in ((2012, 2018), (2020, 2024)):
    put("missing", f"interest cover missing, lowest share in {lo} to {hi} (per cent)", round(float(miss.loc[lo:hi].min()), 1))
    put("missing", f"interest cover missing, highest share in {lo} to {hi} (per cent)", round(float(miss.loc[lo:hi].max()), 1))

pd.DataFrame(out).to_csv(os.path.join(HERE, "devcheck.csv"), index=False)
print("wrote devcheck.csv")
