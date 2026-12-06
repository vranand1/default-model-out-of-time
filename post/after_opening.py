"""Two readings made after the opening, on rows whose flags the test script had already read. No gap flag is read.

    python after_opening.py        writes after_opening.csv (a few minutes)

Neither reading was in the plan of 30 November 2026, and the paper prints each with the words "after the opening".
They use only files that existed at the opening: the scored rows of model/ and the flags of ratios/. Nothing in
test/ is run or imported; the accuracy ratio and the resample of registrants below are copies of CORE 1 and CORE 2
of test/run_test.py, and the seed and the number of resamples are the plan's.

1. A paired interval for the fall from development to test. The 0.745 of the development rows (left-out
   probabilities, pd_left_out) and the 0.654 of the test rows (probability of the published fit, pd) are recomputed
   on the same resample of registrants, drawn from every registrant with a development or a test row, so the
   registrants the two samples share travel together and the interval of the difference counts their correlation.
2. The cost of the naive clock, split into its sources. Reported minus delivered (0.025) compares the naive fit on
   its own test rows (scored_naive, naive flags) with the naive fit on the as-of test rows (pd_naive_model, as-of
   flags). The two row sets differ in which reports they hold, in the flag a common report carries and, through the
   prior-year figure, in a few scores. Reports are matched by their accession number. The difference is walked from
   reported to delivered one change at a time:
       R0 reported: naive rows, naive flags, naive scores
       R1 the reports in both test sets only               (R0 - R1: reports that only the naive clock puts in the test years)
       R2 as R1, with the as-of flags                       (R1 - R2: flags that change on a common report)
       R3 as R2, with the scores of the as-of rows          (R2 - R3: scores that change on a common report)
       R4 delivered: all as-of rows                         (R3 - R4: reports that only the as-of clock puts in the test years)
   The four steps add to R0 - R4. Each step's interval comes from the same resamples of registrants. The order of
   the steps is a choice; the reverse order of the two row steps is also printed.
"""
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
KEY = ["cik", "period_end"]


def accuracy_ratio(risk, flag):
    """2 AUC - 1 with average ranks (a copy of CORE 1 of test/run_test.py); nan with no flagged or no unflagged row."""
    r = np.asarray(risk, float)
    f = np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    if n1 == 0 or n0 == 0:
        return np.nan
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


def resample(codes, G, rng):
    """Row positions of one resample of G registrants (a copy of CORE 2 of test/run_test.py)."""
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    return np.repeat(np.arange(codes.size), times[codes])


def rows(scored, flags, splits, cols):
    """The rows of the named splits with their flag joined from the ratios file; the gap's flag is never read."""
    s = pd.read_parquet(os.path.join(HERE, "..", "model", scored), columns=KEY + ["accn", "split"] + cols)
    f = pd.read_parquet(os.path.join(HERE, "..", "ratios", flags), columns=KEY + ["split", "default_flag"])
    f = f[f["split"].isin(splits)]
    s = s[s["split"].isin(splits)].merge(f[KEY + ["default_flag"]], on=KEY, how="left", validate="one_to_one")
    assert s["default_flag"].notna().all()
    s["y"] = s["default_flag"].astype(float)
    return s.reset_index(drop=True)


out = []

# ---- 1. the paired fall ---------------------------------------------------------------------------------------------
P = rows("scored.parquet", "ratios.parquet", ["development", "test"], ["pd", "pd_left_out"])
P["risk"] = np.where(P["split"].eq("development"), P["pd_left_out"], P["pd"]).astype(float)
dev = P["split"].eq("development").to_numpy()
y, risk = P["y"].to_numpy(), P["risk"].to_numpy()
codes, uniq = pd.factorize(P["cik"])
shared = len(set(P.loc[dev, "cik"]) & set(P.loc[~dev, "cik"]))
est = (accuracy_ratio(risk[dev], y[dev]), accuracy_ratio(risk[~dev], y[~dev]))
rng = np.random.default_rng(SEED)
B = np.full((REPS, 2), np.nan)
for b in range(REPS):
    i = resample(codes, len(uniq), rng)
    d = dev[i]
    B[b] = accuracy_ratio(risk[i][d], y[i][d]), accuracy_ratio(risk[i][~d], y[i][~d])
diff = B[:, 0] - B[:, 1]
se_dev, se_test, se_diff = B[:, 0].std(ddof=1), B[:, 1].std(ddof=1), diff.std(ddof=1)
corr = np.corrcoef(B[:, 0], B[:, 1])[0, 1]
for name, e, v in (("development, left-out", est[0], B[:, 0]), ("test", est[1], B[:, 1]), ("fall: development minus test", est[0] - est[1], diff)):
    out.append({"part": "paired fall", "result": name, "estimate": e, "low": np.percentile(v, 2.5), "high": np.percentile(v, 97.5), "se": v.std(ddof=1)})
out.append({"part": "paired fall", "result": "z of the fall, paired", "estimate": (est[0] - est[1]) / se_diff})
out.append({"part": "paired fall", "result": "correlation of the two accuracy ratios over resamples", "estimate": corr})
out.append({"part": "paired fall", "result": "registrants with a development and a test row", "estimate": shared})
out.append({"part": "paired fall", "result": "registrants in the union", "estimate": len(uniq)})

# ---- 2. the cost of the naive clock, by source ----------------------------------------------------------------------
N = rows("scored_naive.parquet", "naive_ratios.parquet", ["test"], ["pd"])
A = rows("scored.parquet", "ratios.parquet", ["test"], ["pd_naive_model"])
assert N["accn"].is_unique and A["accn"].is_unique
common = set(N["accn"]) & set(A["accn"])
N["common"], A["common"] = N["accn"].isin(common), A["accn"].isin(common)
M = N[N["common"]].merge(A.loc[A["common"], ["accn", "y", "pd_naive_model"]], on="accn", suffixes=("_n", "_a"))
counts = {
    "test reports, naive clock": len(N), "flagged, naive clock": int(N["y"].sum()),
    "test reports, as-of clock": len(A), "flagged, as-of clock": int(A["y"].sum()),
    "reports in both": len(M),
    "reports only with the naive clock": int((~N["common"]).sum()), "of which flagged (naive flag)": int(N.loc[~N["common"], "y"].sum()),
    "reports only with the as-of clock": int((~A["common"]).sum()), "of which flagged (as-of flag)": int(A.loc[~A["common"], "y"].sum()),
    "common reports flagged by both clocks": int(((M["y_n"] == 1) & (M["y_a"] == 1)).sum()),
    "common reports flagged by the naive clock only": int(((M["y_n"] == 1) & (M["y_a"] == 0)).sum()),
    "common reports flagged by the as-of clock only": int(((M["y_n"] == 0) & (M["y_a"] == 1)).sum()),
    "common reports whose score differs": int((~np.isclose(M["pd"], M["pd_naive_model"], rtol=0, atol=1e-12)).sum()),
}
for k, v in counts.items():
    out.append({"part": "clock counts", "result": k, "estimate": v})

# One stacked frame: naive rows (all), then as-of rows (all); the common reports carry both flags and both scores.
an = A.set_index("accn")
N["y_a"] = N["accn"].map(an["y"])
N["p_a"] = N["accn"].map(an["pd_naive_model"])
S = pd.concat([N.assign(kind="naive")[["cik", "kind", "common", "y", "pd", "y_a", "p_a"]],
               A.assign(kind="asof").rename(columns={"pd_naive_model": "pd"})[["cik", "kind", "common", "y", "pd"]]], ignore_index=True)
nv, cm = S["kind"].eq("naive").to_numpy(), S["common"].to_numpy()
yy, pp, ya, pa = (S[c].to_numpy(float) for c in ("y", "pd", "y_a", "p_a"))


def walk(i):
    n, c = nv[i], cm[i]
    nc = n & c                                                   # the common reports, taken once (from the naive side)
    r0 = accuracy_ratio(pp[i][n], yy[i][n])
    r1 = accuracy_ratio(pp[i][nc], yy[i][nc])
    r2 = accuracy_ratio(pp[i][nc], ya[i][nc])
    r3 = accuracy_ratio(pa[i][nc], ya[i][nc])
    r4 = accuracy_ratio(pp[i][~n], yy[i][~n])
    # reverse order of the two row steps: add the as-of-only reports first, then drop the naive-only ones
    asof_only = (~n) & (~c)
    mix_s = np.r_[pp[i][n], pp[i][asof_only]]                    # naive scores on naive rows plus as-of-only rows
    mix_y = np.r_[yy[i][n], yy[i][asof_only]]
    r1b = accuracy_ratio(mix_s, mix_y)
    return [r0, r1, r2, r3, r4, r1b]


codes, uniq = pd.factorize(S["cik"])
base = walk(np.arange(len(S)))
rng = np.random.default_rng(SEED)
W = np.array([walk(resample(codes, len(uniq), rng)) for _ in range(REPS)])
steps = {
    "reported (R0)": (base[0], W[:, 0]),
    "delivered (R4)": (base[4], W[:, 4]),
    "reported minus delivered": (base[0] - base[4], W[:, 0] - W[:, 4]),
    "step 1: reports only with the naive clock (R0 - R1)": (base[0] - base[1], W[:, 0] - W[:, 1]),
    "step 2: flags that change on common reports (R1 - R2)": (base[1] - base[2], W[:, 1] - W[:, 2]),
    "step 3: scores that change on common reports (R2 - R3)": (base[2] - base[3], W[:, 2] - W[:, 3]),
    "step 4: reports only with the as-of clock (R3 - R4)": (base[3] - base[4], W[:, 3] - W[:, 4]),
    "reverse order: as-of-only reports added first (R0 - R1b)": (base[0] - base[5], W[:, 0] - W[:, 5]),
}
for k, (e, v) in steps.items():
    v = v[~np.isnan(v)]
    out.append({"part": "clock walk", "result": k, "estimate": e, "low": np.percentile(v, 2.5), "high": np.percentile(v, 97.5), "se": v.std(ddof=1)})

# Why the naive clock alone holds some reports: each is tested against the event filters of sample/build_sample.py
# under the filing-date clock (its own default event 0 to 730 days before the filing, a set-aside event, a second
# registrant's event). The function and the event lists are loaded from that file, which is not run.
import importlib.util
spec = importlib.util.spec_from_file_location("build_sample", os.path.join(HERE, "..", "sample", "build_sample.py"))
bs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bs)
here = os.getcwd()
os.chdir(os.path.join(HERE, "..", "sample"))                     # load() reads its files relative to that folder
_, events, second, aside = bs.load()
os.chdir(here)
filed = pd.read_parquet(os.path.join(HERE, "..", "model", "scored_naive.parquet"), columns=["accn", "split", "filed"])
filed = filed[filed["split"].eq("test")].set_index("accn")["filed"]
only = N.loc[~N["common"], ["cik", "accn", "y"]].reset_index(drop=True)
only["filed"] = only["accn"].map(filed).to_numpy()
own = bs.near_event(only["filed"], only["cik"], events, 0, 730).to_numpy()
ev = events.merge(only[["cik", "accn", "filed"]], on="cik")
ev["days"] = (ev["filed"] - ev["event"]).dt.days
after = ev[ev["days"].between(0, 730)].groupby("accn")["days"].min()
out += [{"part": "clock counts", "result": "naive-only reports filed 0 to 730 days after their own default event", "estimate": int(own.sum())},
        {"part": "clock counts", "result": "of which flagged by the naive clock", "estimate": int(only.loc[own, "y"].sum())},
        {"part": "clock counts", "result": "median days from the default event to the filing, those reports", "estimate": float(after.median())},
        {"part": "clock counts", "result": "longest days from the default event to the filing, those reports", "estimate": float(after.max())},
        {"part": "clock counts", "result": "naive-only reports near a set-aside or a second registrant's event",
         "estimate": int((bs.near_event(only["filed"], only["cik"], aside, 365, 730) | bs.near_event(only["filed"], only["cik"], second, *bs.SECOND_WINDOW)).sum())}]

# ---- 3. the dispersion of the six yearly counts, with the divisor that suits each comparison -------------------------
by = pd.read_csv(os.path.join(HERE, "..", "test", "by_year.csv"))           # an output of the opening; nothing is run
T = len(by)
pearson_model = float(((by["flagged"] - by["predicted"]) ** 2 / by["predicted"]).sum())
flat = by["rows"] * by["flagged"].sum() / by["rows"].sum()
pearson_flat = float(((by["flagged"] - flat) ** 2 / flat).sum())
out += [{"part": "dispersion", "result": "Pearson sum around the model's predictions", "estimate": pearson_model},
        {"part": "dispersion", "result": "dispersion around the model's predictions, divisor T (nothing fitted to these years)", "estimate": pearson_model / T},
        {"part": "dispersion", "result": "dispersion around the model's predictions, divisor T - 1", "estimate": pearson_model / (T - 1)},
        {"part": "dispersion", "result": "Pearson sum around a flat rate", "estimate": pearson_flat},
        {"part": "dispersion", "result": "dispersion around a flat rate, divisor T - 1 (one rate fitted to these years)", "estimate": pearson_flat / (T - 1)},
        {"part": "dispersion", "result": "share of the flat-rate dispersion left by the model, like for like", "estimate": (pearson_model / T) / (pearson_flat / (T - 1))},
        {"part": "dispersion", "result": "standard deviation of the level at the flat-rate dispersion and the realised E", "estimate": float(np.sqrt(pearson_flat / (T - 1) / by["predicted"].sum()))}]

res = pd.DataFrame(out)
res.to_csv(os.path.join(HERE, "after_opening.csv"), index=False)
with pd.option_context("display.width", 200, "display.max_colwidth", 70):
    print(res.to_string(index=False))
