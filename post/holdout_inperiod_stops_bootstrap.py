"""Readings asked for by a fourth referee, all made after the opening, on rows whose flags the test script had already
read. No gap flag is read. Nothing in test/ is run or imported.

    python holdout_inperiod_stops_bootstrap.py             writes holdout_inperiod_stops_bootstrap.csv and paper/figures/fig-cap.png (about 15 minutes)

Every reading here is post hoc, and the paper prints each with those words. The data route is that of holdout_groups_lags_benchmarks.py.

 1. In-period cross-validation on the test rows: the same pipeline (tables and logit) fitted in five parts of the test
    registrants, each part scored by the fit on the other four, so that the test years are scored by a model of their
    own years. Compared with the published scores on the same resamples.
 2. The clock against practitioners' lags, paired: the year-end rows minus the rows dated 3 and 6 months after the year
    end, with the published filing-date fit, and how many lagged rows were filed after their clock date and after
    their registrant's default event.
 3. Recall bracketing. (a) How the model ranks the last annual reports of registrants that then stop filing annual
    reports for at least 12 or 24 months with no default event. (b) The accuracy ratio when such a stop counts as a
    default. Deregistrations (Form 15) and late-filing notices (Form 12b-25) are not on disk, so the stop in the
    annual-report panel stands in for them; that is a proxy, not the outcome the referee named. (c) Right censoring:
    events were read to 19 November 2026, so the last test rows have the shortest margin for a late report.
 4. Probability scores on the test rows: the Brier score with its decomposition into reliability, resolution and
    uncertainty over the ten calibration bands, and the log score, each beside a forecast of the development rate.
 5. Inference. (a) The whole pipeline refitted on 1,000 resamples of registrants, and the correlation of the left-out
    development and the test accuracy ratios across them. (b) The same with the years resampled as well, in both
    periods: registrants and years drawn independently, a row kept as often as both its registrant and its year are
    drawn.
 6. The cumulative accuracy profile of the left-out development scores and of the test scores (a figure).
"""
import importlib.util
import os
import time

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
B_REFIT = 1000                             # resamples for the refitted pipeline
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
END = pd.Timestamp("2026-11-19")           # the date the events and the panel were read to


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
bs = load_module("build_sample", os.path.join(HERE, "..", "sample", "build_sample.py"))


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


out = []


def put(part, result, estimate, draws=None, **extra):
    row = {"part": part, "result": result, "estimate": estimate}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    row.update(extra)
    out.append(row)
    print(f"{part:10} {result:90} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


def save():
    pd.DataFrame(out).to_csv(os.path.join(HERE, "holdout_inperiod_stops_bootstrap.csv"), index=False)


# ---- the rows ------------------------------------------------------------------------------------------------------------
R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"))      # flags kept, as in holdout_groups_lags_benchmarks.py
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
ar_test, ar_dev = accuracy_ratio(pT, yT), accuracy_ratio(pDlo, yD)
put("check", "headline accuracy ratio, test rows (0.654 in the paper)", ar_test)
put("check", "left-out accuracy ratio, development rows (0.745 in the paper)", ar_dev)

# ---- 1. in-period cross-validation on the test rows ----------------------------------------------------------------------
Tcv = T.assign(split="development")              # the test rows, labelled so that the fitting functions will take their flags
p_cv = fm.left_out(Tcv, INPUTS).to_numpy()
rng = np.random.default_rng(SEED)
B = np.full((REPS, 2), np.nan)
for b in range(REPS):
    i = resample(codesT, uniqT.size, rng)
    B[b] = accuracy_ratio(p_cv[i], yT[i]), accuracy_ratio(pT[i], yT[i])
put("cv", "test accuracy ratio, five-part cross-validation on the test rows (in period)", accuracy_ratio(p_cv, yT), B[:, 0])
put("cv", "test accuracy ratio, published scores (fitted on the development rows)", ar_test, B[:, 1])
put("cv", "in period minus published (paired)", accuracy_ratio(p_cv, yT) - ar_test, B[:, 0] - B[:, 1])
put("cv", "left-out development minus in-period test (development held at its estimate)", ar_dev - accuracy_ratio(p_cv, yT), ar_dev - B[:, 0])
save()

# ---- 2. the clock against lags, paired ------------------------------------------------------------------------------------
here = os.getcwd()
os.chdir(os.path.join(HERE, "..", "sample"))
panel, events, second, aside = bs.load()
os.chdir(here)
N = pd.read_parquet(os.path.join(HERE, "..", "ratios", "naive_ratios.parquet"))
U = pd.concat([T.drop(columns=["pd", "pd_left_out"]), N[N["split"].eq("test")]], ignore_index=True).drop_duplicates("accn").reset_index(drop=True)
tables, params, _, _ = fm.learn(D, INPUTS)
zU, _ = fm.score(U, tables, params)
pU = fm.p_of(zU)
d = bs.DECISIONS


def sample_at(clock):
    keep = (~bs.near_event(clock, U["cik"], events, 0, d["post_event_days"])
            & ~bs.near_event(clock, U["cik"], aside, 365, d["set_aside_after_days"])
            & ~bs.near_event(clock, U["cik"], second, *bs.SECOND_WINDOW)).to_numpy()
    flag = bs.default_flag(clock, U["cik"], events).to_numpy().astype(float)
    return keep, flag


clocks = {"filing date": U["filed"], "fiscal year end": U["period_end"],
          "3 months after the fiscal year end": U["period_end"] + pd.DateOffset(months=3),
          "6 months after the fiscal year end": U["period_end"] + pd.DateOffset(months=6)}
built = {n: sample_at(c) for n, c in clocks.items()}
assert built["filing date"][0].sum() == 23027 and built["filing date"][1][built["filing date"][0]].sum() == 219
filed = pd.to_datetime(U["filed"])
for n, c in clocks.items():
    keep, flag = built[n]
    late = (filed > pd.to_datetime(c)).to_numpy()
    # flagged at the clock with the event on or before the filing date: the report was filed after the default
    ev = events[["cik", "event"]]
    m = pd.DataFrame({"cik": U["cik"].to_numpy(), "clock": pd.to_datetime(c).to_numpy(), "filed": filed.to_numpy(), "_pos": np.arange(len(U))}).merge(ev, on="cik")
    hit = m[((m["event"] - m["clock"]).dt.days > 0) & ((m["event"] - m["clock"]).dt.days <= 365) & (m["event"] <= m["filed"])]
    after_default = np.zeros(len(U), bool)
    after_default[hit["_pos"].unique()] = True
    put("lags", f"rows dated at the {n}", int(keep.sum()), flagged=int(flag[keep].sum()))
    put("lags", f"rows dated at the {n}: filed after that date", int((keep & late).sum()))
    put("lags", f"rows dated at the {n}: flagged, and filed on or after the default event", int((keep & after_default & (flag == 1)).sum()))
uc, uu = pd.factorize(U["cik"])
names = list(built)
base = {n: accuracy_ratio(pU[built[n][0]], built[n][1][built[n][0]]) for n in names}
rng = np.random.default_rng(SEED)
L = {n: np.full(REPS, np.nan) for n in names}
for b in range(REPS):
    i = resample(uc, uu.size, rng)
    for n in names:
        keep, flag = built[n]
        L[n][b] = accuracy_ratio(pU[i][keep[i]], flag[i][keep[i]])
for k in ("3 months after the fiscal year end", "6 months after the fiscal year end"):
    put("lags", f"fiscal year end minus {k} (published filing-date fit, paired)", base["fiscal year end"] - base[k], L["fiscal year end"] - L[k])
save()

# ---- 3. recall bracketing ------------------------------------------------------------------------------------------------
panel["cikn"] = panel["cik"].astype(int)
last = panel.groupby("cikn")["filed"].max()
T["cikn"] = T["cik"].astype(int)
is_last = (pd.to_datetime(T["filed"]).values == T["cikn"].map(last).values)
silence = (END - pd.to_datetime(T["filed"])).dt.days.to_numpy()
pct = pd.Series(pT).rank(pct=True).to_numpy()                                   # the row's place in the test ranking
for months, days in ((12, 365), (24, 730)):
    stop = is_last & (silence >= days) & (yT == 0)
    eligible = silence >= days                                                 # rows with at least that long to show a stop
    other = eligible & (yT == 0) & ~stop
    put("recall", f"last reports followed by at least {months} months with no annual report and no default event", int(stop.sum()))
    put("recall", f"those reports: median place in the test ranking (per cent of rows below)", 100 * float(np.median(pct[stop])))
    put("recall", f"those reports: share in the riskiest fifth of test rows (per cent)", 100 * float((pct[stop] > 0.8).mean()))
    put("recall", f"accuracy ratio, those reports against other unflagged rows with as long a margin", accuracy_ratio(np.r_[pT[stop], pT[other]], np.r_[np.ones(stop.sum()), np.zeros(other.sum())]))
    y_alt = np.where(stop, 1.0, yT)
    rng = np.random.default_rng(SEED)
    BA = np.full((REPS, 2), np.nan)
    for b in range(REPS):
        i = resample(codesT, uniqT.size, rng)
        k = eligible[i]
        BA[b] = accuracy_ratio(pT[i][k], yT[i][k]), accuracy_ratio(pT[i][k], y_alt[i][k])
    put("recall", f"accuracy ratio, rows with at least {months} months of margin, defaults only", accuracy_ratio(pT[eligible], yT[eligible]), BA[:, 0], rows=int(eligible.sum()), flagged=int(yT[eligible].sum()))
    put("recall", f"accuracy ratio, the same rows, a stop of {months} months counted as a default", accuracy_ratio(pT[eligible], y_alt[eligible]), BA[:, 1], flagged=int(y_alt[eligible].sum()))
put("recall", "deregistrations and late-filing notices on disk", 0, note="not on disk; the stop in the annual-report panel is used as a proxy")
filed_T = pd.to_datetime(T["filed"])
for cut in ("2025-05-19", "2025-08-19"):
    early = (filed_T <= pd.Timestamp(cut)).to_numpy()
    put("censor", f"test rows filed after {cut}: observed over predicted flagged rows", float(yT[~early].sum() / pT[~early].sum()), rows=int((~early).sum()), flagged=int(yT[~early].sum()))
    put("censor", f"test rows filed on or before {cut}: observed over predicted flagged rows", float(yT[early].sum() / pT[early].sum()))
    put("censor", f"accuracy ratio, test rows filed on or before {cut}", accuracy_ratio(pT[early], yT[early]))
save()

# ---- 4. probability scores on the test rows ------------------------------------------------------------------------------
base_dev = yD.mean()
brier = float(np.mean((pT - yT) ** 2))
brier0 = float(np.mean((base_dev - yT) ** 2))
cuts = np.quantile(D["pd"], np.linspace(0.1, 0.9, 9))
band = np.searchsorted(cuts, pT, side="left")
ybar = yT.mean()
rel = res = 0.0
for g in np.unique(band):
    k = band == g
    rel += k.sum() * (pT[k].mean() - yT[k].mean()) ** 2
    res += k.sum() * (yT[k].mean() - ybar) ** 2
rel, res, unc = rel / yT.size, res / yT.size, ybar * (1 - ybar)
put("scores", "Brier score, test rows (times 1,000)", 1000 * brier)
put("scores", "Brier score, a forecast of the development rate, test rows (times 1,000)", 1000 * brier0)
put("scores", "Brier skill score against the development rate (per cent)", 100 * (1 - brier / brier0))
put("scores", "reliability over the ten bands (times 1,000)", 1000 * rel)
put("scores", "resolution over the ten bands (times 1,000)", 1000 * res)
put("scores", "uncertainty (times 1,000)", 1000 * unc)
logs = float(-np.mean(yT * np.log(pT) + (1 - yT) * np.log(1 - pT)))
logs0 = float(-np.mean(yT * np.log(base_dev) + (1 - yT) * np.log(1 - base_dev)))
put("scores", "log score, test rows", logs)
put("scores", "log score, a forecast of the development rate, test rows", logs0)
put("scores", "log score: reduction from the development rate (per cent)", 100 * (1 - logs / logs0))
save()

# ---- 6. the cumulative accuracy profile (a figure) ----------------------------------------------------------------------
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def cap(p, f):
    o = np.argsort(-p, kind="mergesort")
    return np.r_[0, np.arange(1, p.size + 1) / p.size], np.r_[0, np.cumsum(f[o]) / f.sum()]


fig, ax = plt.subplots(figsize=(5.2, 4.2), dpi=200)
ax.plot([0, 1], [0, 1], color="#999999", lw=0.8, ls="--")
x, c = cap(pDlo, yD)
ax.plot(x, c, color="#555555", lw=1.4, label=f"Development rows, left out (AR {ar_dev:.3f})")
x, c = cap(pT, yT)
ax.plot(x, c, color="#2f5d9e", lw=1.4, label=f"Test rows (AR {ar_test:.3f})")
ax.set_xlabel("Share of rows, riskiest first")
ax.set_ylabel("Share of flagged rows captured")
ax.set_xlim(0, 1)
ax.set_ylim(0, 1.01)
for s_ in ("top", "right"):
    ax.spines[s_].set_visible(False)
ax.legend(frameon=False, loc="lower right", fontsize=8)
fig.tight_layout()
fig.savefig(os.path.join(HERE, "..", "paper", "figures", "fig-cap.png"))

# ---- 5. inference: refitted pipeline, and registrants and years together ---------------------------------------------------
codes, uniq = pd.factorize(R["cik"])
rows_of = [np.flatnonzero(codes == g) for g in range(uniq.size)]
years = R["obs_year"].to_numpy()
dev_years, test_years = np.unique(years[dev]), np.unique(years[test])


def refit(i, label):
    X = R.iloc[i].reset_index(drop=True)
    X["cik"] = label
    dv = X["split"].eq("development").to_numpy()
    Xd, Xt = X[dv].reset_index(drop=True), X[~dv].reset_index(drop=True)
    tb, pa, _, _ = fm.learn(Xd, INPUTS)
    zt, _ = fm.score(Xt, tb, pa)
    lo_ = fm.left_out(Xd, INPUTS)
    return accuracy_ratio(lo_, Xd[fm.OUTCOME]), accuracy_ratio(fm.p_of(zt), y[i][~dv])


for mode in ("registrants", "registrants and years"):
    rng = np.random.default_rng(SEED)
    F, t0 = [], time.time()
    for b in range(B_REFIT):
        draws = rng.integers(0, uniq.size, size=uniq.size)
        i = np.concatenate([rows_of[g] for g in draws])
        lab = np.repeat(np.arange(draws.size), [rows_of[g].size for g in draws]).astype(str)
        if mode == "registrants and years":
            times = dict(zip(dev_years, np.bincount(rng.integers(0, dev_years.size, dev_years.size), minlength=dev_years.size)))
            times.update(zip(test_years, np.bincount(rng.integers(0, test_years.size, test_years.size), minlength=test_years.size)))
            rep = np.array([times[t] for t in years[i]])
            i, lab = np.repeat(i, rep), np.repeat(lab, rep)
            lab = np.char.add(lab, np.char.add("_", np.concatenate([np.arange(r) for r in rep]).astype(str))) if rep.size else lab
        try:
            F.append(refit(i, lab))
        except SystemExit:
            F.append((np.nan, np.nan))
        if b % 100 == 99:
            print(f"  {mode}: refit {b + 1} of {B_REFIT}, {time.time() - t0:.0f} s", flush=True)
    F = np.array(F)
    ok = ~np.isnan(F).any(axis=1)
    put("refit", f"{mode}: test accuracy ratio, pipeline refitted", ar_test, F[:, 1])
    put("refit", f"{mode}: left-out development accuracy ratio, pipeline refitted", ar_dev, F[:, 0])
    put("refit", f"{mode}: fall from 0.745, pipeline refitted", ar_dev - ar_test, F[:, 0] - F[:, 1])
    put("refit", f"{mode}: correlation of the development and test accuracy ratios across resamples", float(np.corrcoef(F[ok, 0], F[ok, 1])[0, 1]))
    save()

print("wrote holdout_inperiod_stops_bootstrap.csv")
