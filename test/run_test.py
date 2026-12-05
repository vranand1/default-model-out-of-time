"""Act 5: the test. The sealed years are opened once, under a plan fixed in advance.

    python run_test.py            rehearsal: every table on DEVELOPMENT rows, left-out probabilities
    python run_test.py --open     the test: reads the flags of the test years; adds a line to opening_log.csv

Reads   ../model/scored.parquet, ../model/scored_naive.parquet     the Act 4 output (scores, probabilities, benchmark)
        ../ratios/ratios.parquet, ../ratios/naive_ratios.parquet   four columns only: cik, period_end, split, default_flag
Writes  results.csv, calibration.csv, by_year.csv, fig_test.png, and the suffix _rehearsal on each in a rehearsal;
        with --open also opening_log.csv, one line per opening

How the script is laid out. The loading, the seal, the loop over resamples, the tables and the figure below are
plumbing. The PLAN and the four functions marked CORE are the test itself, and the opening log fingerprints both.
Section numbers quoted beside each part refer to working notes that are not part of this repository.

The seal (lesson section 5.6). A rehearsal reads the default flag of development rows only. With --open the flag of
test rows is read as well. The flag of a gap row is never read: the gap is used for nothing.
"""
import hashlib
import inspect
import json
import os
import sys
import warnings
from datetime import datetime

import numpy as np
import pandas as pd

# ---- the plan (lesson section 5.10), fixed before the first --open -------------------------------------------------
PLAN = {
    # Decision 1: the headline, and the cuts the section shows whatever they turn out to be.
    "headline": "model, all rows",
    "secondary": ["by year", "new registrants", "lease step"],
    # Decision 2: the interval. Registrants are resampled (the unit called independent since Act 4).
    "reps": 2000,
    "seed": 5,
    "confidence": 0.95,
    # Decision 3: the level. Ten bands cut at the tenths of the development rows' in-sample probability; the level
    #    holds if observed / predicted flagged rows over all test rows lies in [0.5, 1.5]. Fixed knowing that the
    #    test years hold 219 flagged rows (Act 2), from the flat-rate dispersion of the test years (12.2).
    "bands": 10,
    "level_holds": (0.5, 1.5),
    # Decision 4: the cost of the naive clock.
    "cost": "reported minus delivered",
}


# ---- CORE 1 (lesson 5.4, 5.7, P1): the accuracy ratio ------------------------------------------------------------
def accuracy_ratio(risk, flag) -> float:
    """Accuracy ratio 2 * AUC - 1 of a risk (higher = riskier) against a 0/1 flag, a tie counting one half.
    AUC = (R1 - n1 (n1 + 1) / 2) / (n1 n0), with R1 the sum of the flagged rows' ranks when every row is ranked
    lowest risk first and tied rows get the average of the ranks they occupy (Mann-Whitney; lesson 5.7). Average
    ranks make a tie count one half with no special case, so the result does not depend on the order of the rows.
    Returns nan when the rows hold no flagged row or no unflagged row: the accuracy ratio does not exist there, and
    the script leaves that resample out for that result. Raises ValueError for a missing risk, a flag other than
    0/1, or arrays of different lengths. Uses ranks, not a loop over pairs: it is called tens of thousands of times.
    """
    r = np.asarray(risk, dtype=float).ravel()
    f = np.asarray(flag).ravel()
    if r.shape != f.shape:
        raise ValueError(f"accuracy_ratio: risk has {r.size} rows and flag {f.size}.")
    if np.isnan(r).any():
        raise ValueError("accuracy_ratio: a risk is missing; pass only the rows the scorer scores.")
    f = f.astype(float)
    if not ((f == 0) | (f == 1)).all():
        raise ValueError("accuracy_ratio: every flag must be 0 or 1.")
    n1 = float(f.sum())
    n0 = float(f.size) - n1
    if n1 == 0 or n0 == 0:
        return float("nan")
    ranks = pd.Series(r).rank(method="average").to_numpy()
    auc = (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
    return float(2.0 * auc - 1.0)


# ---- CORE 2 (lesson 5.7, P4): one resample of registrants ---------------------------------------------------------
def resample(cik, rng) -> np.ndarray:
    """Row positions of one resample of registrants (lesson 5.7, steps 1-2).
    Draws G registrants with replacement from the G registrants present, every draw from `rng` (a
    numpy.random.Generator), so the seed in PLAN fixes the result. Returns the whole-number positions (0 to n-1)
    of every row of every registrant drawn, once for each time it was drawn: a registrant's rows travel together,
    and a registrant drawn twice counts twice. Positions come out in ascending order. Raises ValueError if any row
    has no registrant.
    """
    codes, uniques = pd.factorize(pd.Series(np.asarray(cik, dtype=object).ravel()))
    if (codes < 0).any():
        raise ValueError("resample: a row has no registrant.")
    G = len(uniques)
    if G == 0:
        return np.empty(0, dtype=np.int64)
    draws = rng.integers(0, G, size=G)                  # the only random numbers used
    times = np.bincount(draws, minlength=G)             # how often each registrant was drawn
    return np.repeat(np.arange(codes.size, dtype=np.int64), times[codes])


# ---- CORE 3 (lesson 5.6, 5.8, P6): the calibration table -----------------------------------------------------------
def calibration_table(prob, flag, limits) -> pd.DataFrame:
    """Rows, flagged rows and predicted flagged rows in each band of predicted probability.
    limits  the band limits, increasing: the inner cut points (k limits give k + 1 bands; the first band starts at
            0 and the last ends at 1). Full edges starting at or below 0 and ending at or above 1 are accepted too.
    A row whose probability equals a band limit goes to the lower band, so band k holds low < p <= high (the first
    band also holds p = 0). A band with no rows is kept, with 0 rows, 0 flagged and 0.0 predicted.
    Returns one row per band, lowest first, with the columns low, high, rows, flagged and predicted
    (predicted = the sum of the probabilities in the band, the flagged rows the model expects there).
    flag may be None (only the predicted side, which needs no flag): flagged is then empty.
    """
    p = np.asarray(prob, dtype=float).ravel()
    if np.isnan(p).any() or (p < 0).any() or (p > 1).any():
        raise ValueError("calibration_table: every probability must lie between 0 and 1.")
    lim = np.asarray(limits, dtype=float).ravel()
    if np.isnan(lim).any() or (lim.size > 1 and not (np.diff(lim) > 0).all()):
        raise ValueError("calibration_table: band limits must be strictly increasing numbers.")
    if lim.size >= 2 and lim[0] <= 0 and lim[-1] >= 1:          # full edges given: keep only the inner cuts
        inner, low0, high_last = lim[1:-1], float(max(lim[0], 0.0)), float(min(lim[-1], 1.0))
    else:
        inner, low0, high_last = lim, 0.0, 1.0
    band = np.searchsorted(inner, p, side="left")             # p == limit -> the lower band
    k = inner.size + 1
    out = pd.DataFrame({
        "low": np.concatenate([[low0], inner]),
        "high": np.concatenate([inner, [high_last]]),
        "rows": np.bincount(band, minlength=k).astype(np.int64),
    })
    if flag is None:
        out["flagged"] = np.nan
    else:
        f = np.asarray(flag).ravel().astype(float)
        if f.shape != p.shape:
            raise ValueError(f"calibration_table: prob has {p.size} rows and flag {f.size}.")
        if not ((f == 0) | (f == 1)).all():
            raise ValueError("calibration_table: every flag must be 0 or 1.")
        out["flagged"] = np.bincount(band, weights=f, minlength=k).round().astype(np.int64)
    out["predicted"] = np.bincount(band, weights=p, minlength=k)
    return out[["low", "high", "rows", "flagged", "predicted"]]


# ---- CORE 4 (lesson 5.7, P6): the calibration fit -------------------------------------------------------------------
def calibration_fit(score, flag, cik):
    """The calibration fit ln[P(y=1)/P(y=0)] = a + b z (Cox 1958; course calibration regression), z the model's score.
    Maximum likelihood logit of the flag on a constant and the score, with standard errors clustered by registrant
    (the section 4.14 call; statsmodels applies the factor G/(G-1) * (N-1)/(N-K)). Right probabilities give a = 0
    and b = 1; on the rows the model was fitted to, the score equations force exactly that, so the fit says
    something only on left-out or test rows. Inputs are read by position, not by index.
    Returns four numbers: (constant, slope, standard error of the constant, standard error of the slope).
    Raises ValueError when the fit cannot exist: a missing or infinite score, no flagged or no unflagged row, a
    row with no registrant, perfect separation, or a fit that does not converge.
    """
    import warnings
    import statsmodels.api as sm
    z = np.asarray(score, dtype=float).ravel()
    y = np.asarray(flag).ravel().astype(float)
    g = np.asarray(cik, dtype=object).ravel()
    if not (z.size == y.size == g.size):
        raise ValueError(f"calibration_fit: score {z.size}, flag {y.size} and registrant {g.size} rows differ.")
    if not np.isfinite(z).all():
        raise ValueError("calibration_fit: every score must be a finite number.")
    if not ((y == 0) | (y == 1)).all():
        raise ValueError("calibration_fit: every flag must be 0 or 1.")
    if y.sum() == 0 or y.sum() == y.size:
        raise ValueError("calibration_fit: needs both flagged and unflagged rows.")
    codes = pd.factorize(pd.Series(g))[0]
    if (codes < 0).any():
        raise ValueError("calibration_fit: a row has no registrant.")
    X = sm.add_constant(pd.DataFrame({"score": z}), has_constant="add")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", category=sm.tools.sm_exceptions.PerfectSeparationWarning)
            warnings.simplefilter("ignore", category=sm.tools.sm_exceptions.ConvergenceWarning)
            res = sm.Logit(y, X).fit(disp=0, maxiter=200, cov_type="cluster", cov_kwds={"groups": codes})
    except (sm.tools.sm_exceptions.PerfectSeparationWarning, sm.tools.sm_exceptions.PerfectSeparationError,
            np.linalg.LinAlgError) as e:
        raise ValueError(f"calibration_fit: the fit does not exist on these rows ({type(e).__name__}).") from e
    if not res.mle_retvals.get("converged", True):
        raise ValueError("calibration_fit: maximum likelihood did not converge.")
    se = np.sqrt(np.diag(np.asarray(res.cov_params(), dtype=float)))
    a, b = float(res.params["const"]), float(res.params["score"])
    return a, b, float(se[0]), float(se[1])


# ---- plumbing ---------------------------------------------------------------------------------------------------------
OPEN = "--open" in sys.argv
TAG = "" if OPEN else "_rehearsal"
KEY = ["cik", "period_end"]


def stop(msg):
    raise SystemExit(msg)


def fingerprint(text):
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def check_plan():
    unset = [k for k, v in PLAN.items() if v is None]
    if unset:
        stop("Set these entries of PLAN first (lesson section 5.10): " + ", ".join(unset))
    cuts = ("by year", "new registrants", "lease step")
    if not isinstance(PLAN["secondary"], (list, tuple)) or any(c not in cuts for c in PLAN["secondary"]):
        stop('PLAN["secondary"] must be a list drawn from "by year", "new registrants", "lease step" ([] for none).')
    if not (isinstance(PLAN["reps"], int) and PLAN["reps"] >= 200):
        stop("PLAN['reps'] must be a whole number of at least 200.")
    if not 0.5 < PLAN["confidence"] < 1:
        stop("PLAN['confidence'] must lie between 0.5 and 1, for example 0.95.")
    if not (isinstance(PLAN["bands"], int) and 2 <= PLAN["bands"] <= 20):
        stop("PLAN['bands'] must be a whole number from 2 to 20.")
    lo, hi = PLAN["level_holds"]
    if not 0 < lo < 1 < hi:
        stop("PLAN['level_holds'] must be (low, high) with low below 1 and high above 1.")
    if PLAN["cost"] not in ("reported minus delivered", "naive fit minus as-of fit"):
        stop('PLAN["cost"] must be "reported minus delivered" or "naive fit minus as-of fit".')


def read(scored_path, flag_path, split, prob):
    """The rows of one split, with their flag joined from the Act 3 file. The flag of no other split is read."""
    import pyarrow.parquet as pq
    s = pd.read_parquet(scored_path, columns=[n for n in pq.read_schema(scored_path).names if n != "default_flag"])
    f = pd.read_parquet(flag_path, columns=KEY + ["split", "default_flag"], filters=[("split", "==", split)])   # other splits' flags are not read
    s = s[s["split"] == split].merge(f[KEY + ["default_flag"]], on=KEY, how="left", validate="one_to_one")
    if s["default_flag"].isna().any():
        stop(f"{int(s['default_flag'].isna().sum())} {split} rows of {scored_path} have no flag in {flag_path}.")
    s["y"] = s["default_flag"].astype(float)
    s["p"] = s[prob].astype(float)
    if s["p"].isna().any():
        stop(f"{scored_path}: column {prob} has empty values on {split} rows.")
    return s.reset_index(drop=True)


def plain_z2(s):
    """Altman's Z'' from the Act 3 line items with nothing taken out: the benchmark without the lease step."""
    it = lambda n: s[f"item_{n}"].astype(float)
    ta, tl = it("ta").where(it("ta") > 0), it("tl").where(it("tl") > 0)
    z = 6.56 * (it("ca") - it("cl")) / ta + 3.26 * it("re") / ta + 6.72 * it("ebit") / ta + 1.05 * it("eq") / tl
    return z.replace([np.inf, -np.inf], np.nan)


def self_checks():
    """Small known answers, so that a slip in one of the four functions stops the script before any result is printed."""
    a = accuracy_ratio(np.array([10, 9, 8, 7, 6, 5, 4, 3, 2, 1.0]), np.array([1, 0, 1, 0, 0, 0, 0, 0, 0, 0.0]))
    if abs(a - 0.875) > 1e-9:
        stop(f"accuracy_ratio: the ten rows of course section 7.2 should give 0.875, not {a}.")
    if abs(accuracy_ratio(np.array([1.0, 1.0]), np.array([0.0, 1.0]))) > 1e-9:
        stop("accuracy_ratio: one flagged and one unflagged row with the same risk should give 0 (a tie counts one half).")
    if abs(accuracy_ratio(np.array([1, 2, 3, 4.0]), np.array([1, 1, 0, 0.0])) + 1) > 1e-9:
        stop("accuracy_ratio: when every flagged row has the lower risk the result should be -1.")
    cik = pd.Series(["a", "a", "b", "c", "c", "c"])
    where, twice = {"a": [0, 1], "b": [2], "c": [3, 4, 5]}, False
    for seed in range(40):
        idx = np.asarray(resample(cik, np.random.default_rng(seed)))
        if idx.ndim != 1 or not np.issubdtype(idx.dtype, np.integer) or idx.min() < 0 or idx.max() > 5:
            stop("resample must return whole-number row positions between 0 and len(cik) - 1.")
        times = np.bincount(idx, minlength=6)
        per = [times[pos] for pos in where.values()]
        if any(len(set(t_.tolist())) != 1 for t_ in per):
            stop("resample: every row of a registrant drawn must come back, once for each time the registrant was drawn.")
        if sum(int(t_[0]) for t_ in per) != 3:
            stop("resample: draw as many registrants as there are (three in the check), with replacement.")
        twice = twice or any(t_[0] > 1 for t_ in per)
    if not twice:
        stop("resample: in 40 resamples of three registrants none was drawn twice. Draw WITH replacement.")
    t = calibration_table(np.array([0.1, 0.2, 0.2, 0.9]), np.array([0, 0, 1, 1.0]), np.array([0, 0.2, 0.5, 1.0]))
    if list(t.columns) != ["low", "high", "rows", "flagged", "predicted"] or len(t) != 3:
        stop("calibration_table must return the columns low, high, rows, flagged, predicted, one row per band.")
    if list(t["rows"]) != [3, 0, 1] or list(t["flagged"]) != [1, 0, 1] or abs(t["predicted"].iloc[0] - 0.5) > 1e-9:
        stop("calibration_table: a row whose p equals an edge belongs to the lower band, and an empty band is kept.\n"
             "p = 0.1, 0.2, 0.2, 0.9 with edges 0, 0.2, 0.5, 1 should give rows 3, 0, 1.")
    g = np.random.default_rng(7)
    z = g.normal(-2.5, 1.5, 20000)
    yy = (g.random(20000) < 1 / (1 + np.exp(-(0.5 + 0.8 * z)))).astype(float)
    out = calibration_fit(z, yy, pd.Series(np.arange(20000)))
    if len(out) != 4 or not all(np.isfinite(float(v)) for v in out) or not (0.7 < out[1] < 0.9 and 0.2 < out[0] < 0.8 and out[2] > 0 and out[3] > 0):
        stop("calibration_fit: on 20,000 made-up rows whose true constant is 0.5 and slope 0.8 it should return about\n"
             f"(0.5, 0.8, a standard error, a standard error); it returned {tuple(round(float(v), 3) for v in out)}.")


def band_edges(dev_p, bands):
    e = np.unique(np.quantile(dev_p, np.linspace(0, 1, bands + 1)))
    e[0], e[-1] = 0.0, 1.0
    return e


def shared_slices(risk, y, cuts):
    """Rows and flagged rows between each pair of `cuts` (shares of rows, lowest risk first). Rows with the same risk
    are shared evenly across a cut, so the order of tied rows in the file cannot move a figure."""
    t = pd.DataFrame({"s": np.asarray(risk, float), "y": np.asarray(y, float)}).groupby("s").agg(n=("y", "size"), f=("y", "sum")).sort_index()
    n, f = t["n"].to_numpy(float), t["f"].to_numpy(float)
    hi = n.cumsum()
    lo = hi - n
    out = []
    for a, b in zip(cuts[:-1], cuts[1:]):
        part = np.clip(np.minimum(hi, b * hi[-1]) - np.maximum(lo, a * hi[-1]), 0, None)
        out.append((part.sum(), (part / n * f).sum()))
    return out


def capture(risk, y, share):
    return 100 * shared_slices(risk, y, [0.0, 1 - share, 1.0])[1][1] / float(np.sum(y))


def cap_curve(risk, y):
    o = np.argsort(-np.asarray(risk, float), kind="mergesort")
    yy = np.asarray(y, float)[o]
    return np.r_[0, np.arange(1, len(yy) + 1) / len(yy)], np.r_[0, yy.cumsum() / yy.sum()]


def log_opening():
    """One line per opening, written BEFORE any test flag is read, so that no look can go unrecorded."""
    log = "opening_log.csv"
    fp = {"plan": fingerprint(json.dumps(PLAN, sort_keys=True)),
          "functions": fingerprint("".join(inspect.getsource(f) for f in (accuracy_ratio, resample, calibration_table, calibration_fit))),
          "script": fingerprint(open(os.path.abspath(__file__)).read())}
    old = pd.read_csv(log, dtype=str) if os.path.exists(log) else pd.DataFrame(columns=["opening", "when", "plan", "functions", "script"])
    row = {"opening": str(len(old) + 1), "when": datetime.now().isoformat(timespec="seconds"), **fp}
    pd.concat([old, pd.DataFrame([row])], ignore_index=True).to_csv(log, index=False)
    print(f"opening number {row['opening']} of the test years (opening_log.csv). Your section must say how many times they were opened.")
    if len(old) and any((old[k] != v).any() for k, v in fp.items()):
        print("NOTE: the plan, one of your four functions or the script differs from an earlier opening. A result chosen after a\n"
              "      look is no longer a test. Say in your section what changed and why.")


def development_dispersion():
    """How much more the yearly counts of flagged rows vary than independent rows would, on the development years
    (left-out probabilities; development flags only). Returns (dispersion, years)."""
    d = read("../model/scored.parquet", "../ratios/ratios.parquet", "development", "pd_left_out")
    t = d.groupby("obs_year").agg(o=("y", "sum"), e=("p", "sum"))
    return float((((t["o"] - t["e"]) ** 2) / t["e"]).sum() / (len(t) - 1)), len(t)


def main():
    warnings.filterwarnings("ignore", category=RuntimeWarning)       # a result with no value in a rehearsal is left empty
    check_plan()
    self_checks()
    print("THE TEST: flags of the test years are read" if OPEN else "REHEARSAL on development rows (left-out probabilities); the test years stay sealed")
    print(f"plan: {json.dumps(PLAN)}")
    if OPEN:
        log_opening()
    split = "test" if OPEN else "development"
    prob = "pd" if OPEN else "pd_left_out"
    A = read("../model/scored.parquet", "../ratios/ratios.parquet", split, prob)
    N = read("../model/scored_naive.parquet", "../ratios/naive_ratios.parquet", split, prob)
    dev_all = pd.read_parquet("../model/scored.parquet", columns=["cik", "split", "pd"])
    dev_all = dev_all[dev_all["split"] == "development"]
    edges = band_edges(dev_all["pd"].to_numpy(float), PLAN["bands"])
    conf = PLAN["confidence"]
    q = [100 * (1 - conf) / 2, 100 * (1 + conf) / 2]

    A["bench"] = -A["benchmark"].astype(float)                     # published score: higher is safer, so turn it over
    A["bench_plain"] = -plain_z2(A)
    A["p_naive_fit"] = A["pd_naive_model"].astype(float)
    A["seen"] = A["cik"].isin(dev_all["cik"])
    has, both = A["bench"].notna().to_numpy(), (A["bench"].notna() & A["bench_plain"].notna()).to_numpy()
    seen = A["seen"].to_numpy()
    years = sorted(A["obs_year"].unique())

    print(f"\n1. the rows scored: {len(A):,} rows, {int(A['y'].sum())} flagged ({1000 * A['y'].mean():.2f} per 1,000), {A['cik'].nunique():,} registrants, "
          f"{A.loc[A['y'] == 1, 'cik'].nunique()} with a flagged row\n   naive sample, same years: {len(N):,} rows, {int(N['y'].sum())} flagged")

    # ---- every result is a function of one set of rows of the stacked frame (as-of rows, then naive rows)
    nA, nN = len(A), len(N)
    pad = lambda a, fill: np.r_[a, np.full(nN, fill)]
    cik = pd.concat([A["cik"], N["cik"]], ignore_index=True)
    S = {"y": np.r_[A["y"].to_numpy(), N["y"].to_numpy()], "p": np.r_[A["p"].to_numpy(), N["p"].to_numpy()],
         "bench": pad(A["bench"].to_numpy(), np.nan), "bench_plain": pad(A["bench_plain"].to_numpy(), np.nan),
         "p_naive_fit": pad(A["p_naive_fit"].to_numpy(), np.nan), "year": pad(A["obs_year"].to_numpy(), -1),
         "asof": pad(np.ones(nA, bool), False), "naive": np.r_[np.zeros(nA, bool), np.ones(nN, bool)],
         "has": pad(has, False), "both": pad(both, False), "seen": pad(seen, False), "unseen": pad(~seen, False)}

    def ar(rows, risk, year=None):
        def stat(sub):
            m = sub[rows] if year is None else sub[rows] & (sub["year"] == year)
            yy, rr = sub["y"][m], sub[risk][m]
            return float(accuracy_ratio(rr, yy)) if 0 < yy.sum() < len(yy) else np.nan
        return stat

    def ratio(sub):
        return sub["y"][sub["asof"]].sum() / sub["p"][sub["asof"]].sum()

    stats = {"model, all rows": ar("asof", "p"),
             "model, rows with a benchmark score": ar("has", "p"),
             "benchmark, rows with a benchmark score": ar("has", "bench"),
             "benchmark with the lease step, rows with both": ar("both", "bench"),
             "benchmark without the lease step, rows with both": ar("both", "bench_plain"),
             "naive fit on its own rows (reported)": ar("naive", "p"),
             "naive fit on the as-of rows (delivered)": ar("asof", "p_naive_fit"),
             "observed / predicted flagged rows": ratio}
    where = {"model, all rows": "asof", "model, rows with a benchmark score": "has", "benchmark, rows with a benchmark score": "has",
             "benchmark with the lease step, rows with both": "both", "benchmark without the lease step, rows with both": "both",
             "naive fit on its own rows (reported)": "naive", "naive fit on the as-of rows (delivered)": "asof",
             "observed / predicted flagged rows": "asof"}
    stats["model, registrants with a development row"] = ar("seen", "p"); where["model, registrants with a development row"] = "seen"
    stats["model, registrants with no development row"] = ar("unseen", "p"); where["model, registrants with no development row"] = "unseen"
    for yv in years:
        stats[f"model, observation year {yv}"] = ar("asof", "p", yv)
    diffs = {"model minus benchmark": ("model, rows with a benchmark score", "benchmark, rows with a benchmark score"),
             "reported minus delivered": ("naive fit on its own rows (reported)", "naive fit on the as-of rows (delivered)"),
             "naive fit minus as-of fit": ("naive fit on the as-of rows (delivered)", "model, all rows"),
             "lease step: with minus without": ("benchmark with the lease step, rows with both", "benchmark without the lease step, rows with both")}
    if PLAN["headline"] not in stats and PLAN["headline"] not in diffs:
        stop("PLAN['headline'] must be one of these names:\n  " + "\n  ".join(list(stats) + list(diffs)))

    est = {k: f(S) for k, f in stats.items()}
    rng = np.random.default_rng(PLAN["seed"])
    D = np.full((PLAN["reps"], len(stats)), np.nan)
    for b in range(PLAN["reps"]):
        i = np.asarray(resample(cik, rng))
        sub = {k: v[i] for k, v in S.items()}
        for j, f in enumerate(stats.values()):
            D[b, j] = f(sub)
    D = pd.DataFrame(D, columns=list(stats))
    for k, (a, b) in diffs.items():
        est[k] = est[a] - est[b]
        D[k] = D[a] - D[b]

    def counts(k):
        m = (S["asof"] & (S["year"] == int(k.split()[-1]))) if k.startswith("model, observation year") else S[where[k]]
        return int(m.sum()), int(S["y"][m].sum())

    res = pd.DataFrame([{"result": k, "rows": counts(k)[0], "flagged": counts(k)[1], "estimate": est[k],
                         "low": np.nanpercentile(D[k], q[0]), "high": np.nanpercentile(D[k], q[1]), "se": np.nanstd(D[k], ddof=1),
                         "resamples_used": int(D[k].notna().sum())} for k in stats])
    res = pd.concat([res, pd.DataFrame([{"result": k, "estimate": est[k], "low": np.nanpercentile(D[k], q[0]), "high": np.nanpercentile(D[k], q[1]),
                                         "se": np.nanstd(D[k], ddof=1), "resamples_used": int(D[k].notna().sum())} for k in diffs])], ignore_index=True)
    whole = lambda v: "" if pd.isna(v) else f"{int(v):,}"
    def show(names, counts_too=True):
        t = res[res["result"].isin(names)]
        return (t if counts_too else t.drop(columns=["rows", "flagged"])).to_string(index=False, float_format=lambda v: f"{v:.3f}", formatters={"rows": whole, "flagged": whole})
    main_names = [k for k in stats if not k.startswith("model, observation year") and k != "observed / predicted flagged rows" and "registrants with" not in k]
    if not OPEN:
        res = res[~res["result"].str.contains("registrants with")].reset_index(drop=True)
    print(f"\n2. accuracy ratios, with {int(100 * conf)}% intervals from {PLAN['reps']:,} resamples (seed {PLAN['seed']})\n" + show(main_names))
    print("\n3. differences, each computed on the same resamples\n" + show(list(diffs), counts_too=False))
    if not OPEN:
        print("   In a rehearsal the lines about the naive fit use rows that fit has seen, and only 16 development rows have a lease\n"
              "   liability, so the two benchmark lines agree. These lines show that the code runs and nothing more.")
    print(f"\n   headline, fixed in the plan: {PLAN['headline']}")
    print(f"   cuts the plan says your section will show whatever they are: {', '.join(PLAN['secondary']) or 'none'}")
    print(f"   cost of the naive clock, as the plan names it: {PLAN['cost']}")
    yy, pp = A["y"].to_numpy(), A["p"].to_numpy()
    print(f"\n4. share of flagged rows in the riskiest tenth and fifth of the {int(has.sum()):,} rows with a benchmark score ({int(yy[has].sum())} flagged; "
          f"{int((~has).sum()):,} rows have none, {int(yy[~has].sum())} flagged)")
    for name, rr in (("model", pp[has]), ("benchmark", A["bench"].to_numpy()[has])):
        print(f"   {name:10s} riskiest tenth {capture(rr, yy[has], 0.10):5.1f}%   riskiest fifth {capture(rr, yy[has], 0.20):5.1f}%")

    lv = res[res["result"] == "observed / predicted flagged rows"].iloc[0]
    lo, hi = PLAN["level_holds"]
    verdict = "inside" if lo <= lv["estimate"] <= hi else "OUTSIDE"
    print(f"\n5. the level: predicted {pp.sum():.1f} flagged rows, observed {int(yy.sum())}; observed / predicted {lv['estimate']:.3f} "
          f"({int(100 * conf)}% interval {lv['low']:.3f} to {lv['high']:.3f})\n   the plan calls the level held between {lo} and {hi}: the ratio is {verdict} that range")
    from scipy import stats as sps
    phi, ny = development_dispersion()
    half = 1.96 * np.sqrt(phi / pp.sum())
    print(f"   That interval resamples registrants and holds the years fixed, so it is too narrow to judge the level by (lesson 5.7).\n"
          f"   Dispersion on the {ny} development years: {phi:.2f} (a 95% range for it: {phi * (ny - 1) / sps.chi2.ppf(0.975, ny - 1):.1f} to "
          f"{phi * (ny - 1) / sps.chi2.ppf(0.025, ny - 1):.1f}). With {phi:.2f}, a right model's level on these rows would\n"
          f"   fall between {1 - half:.2f} and {1 + half:.2f} in 95% of periods of this length.")

    cal = calibration_table(pp, yy, edges)
    if int(cal["rows"].sum()) != len(pp) or abs(cal["flagged"].sum() - yy.sum()) > 1e-9 or abs(cal["predicted"].sum() - pp.sum()) > 1e-6:
        stop("calibration_table: the bands must hold every row once (rows, flagged rows and predicted flagged rows must add up).")
    cal["observed_per_1000"] = (1000 * cal["flagged"] / cal["rows"]).where(cal["rows"] > 0)
    cal["predicted_per_1000"] = (1000 * cal["predicted"] / cal["rows"]).where(cal["rows"] > 0)
    c0, c1, s0, s1 = calibration_fit(np.log(pp / (1 - pp)), yy, A["cik"])
    shown = cal.assign(band=range(1, len(cal) + 1), from_per_1000=1000 * cal["low"], to_per_1000=1000 * cal["high"])
    print(f"\n6. calibration by band ({len(cal)} bands cut at equal counts of development rows; a band holds probabilities above 'from' and up to 'to')\n"
          + shown[["band", "from_per_1000", "to_per_1000", "rows", "flagged", "predicted", "observed_per_1000", "predicted_per_1000"]].to_string(
              index=False, float_format=lambda v: f"{v:.2f}", formatters={"flagged": whole}))
    print(f"   calibration fit: constant {c0:.3f} (standard error {s0:.3f}), slope {c1:.3f} (standard error {s1:.3f}); right probabilities give 0 and 1")

    by = A.groupby("obs_year").agg(rows=("y", "size"), flagged=("y", "sum"), predicted=("p", "sum")).reset_index()
    by["observed_over_predicted"] = by["flagged"] / by["predicted"]
    by["range_low"] = [sps.binom.ppf(0.025, int(n_), p_ / n_) for n_, p_ in zip(by["rows"], by["predicted"])]
    by["range_high"] = [sps.binom.ppf(0.975, int(n_), p_ / n_) for n_, p_ in zip(by["rows"], by["predicted"])]
    by["outside_range"] = (by["flagged"] < by["range_low"]) | (by["flagged"] > by["range_high"])
    yr = res[res["result"].str.startswith("model, observation year")]
    yr = yr.set_index(yr["result"].str.split().str[-1].astype(int))
    by["accuracy_ratio"] = by["obs_year"].map(yr["estimate"]); by["ar_low"] = by["obs_year"].map(yr["low"]); by["ar_high"] = by["obs_year"].map(yr["high"])
    by["resamples_used"] = by["obs_year"].map(yr["resamples_used"])
    print("\n7. by observation year. range_low and range_high: the independence range, where the count of flagged rows would fall\n   95% of the time if the model were right and rows defaulted independently\n"
          + by.to_string(index=False, float_format=lambda v: f"{v:.3f}", formatters={"rows": whole, "flagged": whole, "range_low": whole, "range_high": whole, "predicted": lambda v: f"{v:.1f}"}))
    print("   A year with few flagged rows can come up with none in a resample; resamples_used says how many gave an accuracy ratio.")
    if OPEN:
        print("\n8. registrants the model has and has not seen\n" + show(["model, registrants with a development row", "model, registrants with no development row"]))
    else:
        print("\n8. (registrants with and without a development row: printed only with --open; every development row has one)")

    res.to_csv(f"results{TAG}.csv", index=False)
    cal.to_csv(f"calibration{TAG}.csv", index=False)
    by.to_csv(f"by_year{TAG}.csv", index=False)

    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, grid, surface, blue, orange, muted = "#52514e", "#e6e2d8", "#fcfcfb", "#2a78d6", "#eb6834", "#8a877f"
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(10.4, 4.3), facecolor=surface)
    for ax in (a1, a2):
        ax.set_facecolor(surface); ax.grid(color=grid, linewidth=0.6); ax.set_axisbelow(True); ax.tick_params(colors=ink, labelsize=8.5)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)
        for sp in ("left", "bottom"):
            ax.spines[sp].set_color(grid)
    x, c = cap_curve(pp[has], yy[has]); a1.plot(100 * x, 100 * c, color=blue, linewidth=2, label="model")
    x, c = cap_curve(A["bench"].to_numpy()[has], yy[has]); a1.plot(100 * x, 100 * c, color=orange, linewidth=2, label="benchmark")
    a1.plot([0, 100], [0, 100], color=muted, linewidth=1, linestyle=(0, (4, 3)), label="no ranking")
    a1.set_xlabel("share of rows, riskiest first (%)", color=ink, fontsize=9); a1.set_ylabel("share of flagged rows found (%)", color=ink, fontsize=9)
    a1.set_title("Ranking, rows with a benchmark score", loc="left", fontsize=10.5, fontweight="bold"); a1.legend(frameon=False, fontsize=8.5, loc="lower right")
    k = cal[(cal["rows"] > 0)]
    lim = [0.05, max(100.0, 1.3 * k["predicted_per_1000"].max())]
    a2.plot(lim, lim, color=muted, linewidth=1, linestyle=(0, (4, 3)))
    a2.scatter(k["predicted_per_1000"], k["observed_per_1000"].clip(lower=lim[0]), s=42, color=blue, zorder=3)
    a2.set_xscale("log"); a2.set_yscale("log"); a2.set_xlim(lim); a2.set_ylim(lim)
    a2.set_xlabel("predicted, flagged rows per 1,000", color=ink, fontsize=9); a2.set_ylabel("observed, flagged rows per 1,000", color=ink, fontsize=9)
    a2.set_title("Level, by band (a band with no flagged row sits on the floor)", loc="left", fontsize=10.5, fontweight="bold")
    fig.tight_layout(); fig.savefig(f"fig_test{TAG}.png", dpi=170, bbox_inches="tight", pad_inches=0.18, facecolor=surface); plt.close(fig)
    print(f"\nwrote results{TAG}.csv, calibration{TAG}.csv, by_year{TAG}.csv, fig_test{TAG}.png" + (", opening_log.csv" if OPEN else ""))


if __name__ == "__main__":
    main()
