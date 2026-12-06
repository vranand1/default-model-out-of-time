"""Post hoc: is the excess of the crossed refitted design an artifact of duplicated rows? On development firm-years only.
Asked for by a twenty-fifth referee.

twoway_refit_dev.py found that the variance of the refitted cross-validated development accuracy ratio when registrants
and years are resampled together (the crossed design of dev_refit_years.py) exceeds the sum of the variances of the
three single designs (registrants, years, firm-years) by about 0.00034, while with the scores held fixed the four
variances nearly add up (twoway_dev.py). The multinomial resamples of those scripts duplicate rows: a firm-year whose
registrant is drawn three times in a year drawn three times enters the refit nine times, and a third of registrants and
of years drop out. This script asks whether the excess survives when the duplication is removed.

Two weighting schemes, each run on the four designs with the pipeline refitted on every resample:

    Bayesian    each registrant, year or firm-year gets a weight from a flat Dirichlet distribution scaled to a mean of
                one (normalized exponential weights; Rubin, 1981): every row stays in, no row is copied, and the
                weights have the same mean as the multinomial counts and nearly the same variance ((n - 1)/(n + 1)
                against 1 - 1/n for n units)
    multinomial each registrant, year or firm-year gets its multinomial count, as in dev_refit_years.py and
                twoway_refit_dev.py, applied as a weight

In the crossed design the weight of a firm-year is its registrant's weight times its year's weight. The crossed design
reuses the registrant draw of the registrant design and the year draw of the year design of the same resample (common
random numbers), so that the excess, crossed less the sum of the three single designs, has a small Monte Carlo error.

The weighted pipeline is fit_model's: transform groups cut at the weighted 20th, 40th, 60th and 80th percentiles (the
interpolation numpy and pandas use, applied to the weights, so that whole-number weights give the same cuts as copied
rows), weighted rows and default firm-years in each group, the same 200 prior rows, and the logit fitted by weighted
maximum likelihood. With whole-number weights this is the pipeline of fit_model.left_out() run on copied rows; the
script checks that on resamples of dev_refit_years.py before it starts. The parts of the cross-validation are the five
parts of fit_model.left_out() dealt over all development registrants, held fixed across resamples in both schemes (a
registrant with weight zero contributes nothing to its part). The accuracy ratio is the weighted one, ties counted one
half. Each resample also records the weighted accuracy ratio of the cross-validated scores of the full sample held
fixed, the counterpart of twoway_dev.py.

No holdout flag and no gap flag is read: as in twoway_refit_dev.py, the ratios file is read without its flag column, the
flags are read in a second call restricted to development rows, the script stops if any flag read belongs to another
split, and every flag that is used passes through fit_model.flags(). Only development rows are kept. Nothing in test/ is
run or imported.

    python bayes_boot_dev.py            writes bayes_boot_dev.csv and bayes_boot_dev_draws.csv (20,000 resamples per design
                                        and scheme; about 40 minutes with 12 workers)
    python bayes_boot_dev.py --interval appends to bayes_boot_dev.csv the interval of Section 7.1 with the development
                                        side under Bayesian weights, from saved variances, with no resampling (seconds)

Seeds: resample b of the Bayesian scheme draws registrant, year and firm-year weights from generators seeded with
[25, b, 1], [25, b, 2] and [25, b, 3]; the multinomial scheme uses [26, b, 1], [26, b, 2] and [26, b, 3]. The Monte Carlo
standard error of each variance, and of each difference of variances, is the standard deviation over 4,000 bootstrap
resamples of the resample index b (the three designs that share draws resampled together, the firm-year design apart).
"""
import importlib.util
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

for v in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ.setdefault(v, "1")

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))


def interval_rows():
    """python bayes_boot_dev.py --interval: no resampling. Reads the saved variances of bayes_boot_dev.csv and the two
    saved standard errors of the refitted holdout accuracy ratio in holdout_inperiod_stops_bootstrap.csv (numbers in a
    file, no default flag), and appends to bayes_boot_dev.csv the interval for the fitting procedure that measures the
    development side under Bayesian weights (Section 7.1 and Internet Appendix IA.E.1), with the correction of the year
    part that Bayesian weights need. Added after the twenty-sixth report.

    The correction. For a statistic linear in the weights w_1, ..., w_G of G years, with the weights exchangeable,
    summing to G and of variance v each, the covariance of two weights is -v/(G - 1), so the variance of sum_g w_g a_g is
    v G/(G - 1) sum_g (a_g - abar)^2, against G/(G - 1) sum_g (a_g - abar)^2 for the unbiased estimate of the variance of
    a sum of G independent year terms. Multinomial counts have v = (G - 1)/G, so they understate it by (G - 1)/G and the
    year part is multiplied by G/(G - 1) (equation IA.E1). A flat Dirichlet weight scaled to mean one has
    v = G^2 * (G - 1)/(G^2 (G + 1)) = (G - 1)/(G + 1), so Bayesian weights understate it by (G - 1)/(G + 1), and the
    year part is multiplied by (G + 1)/(G - 1): 4/3 for the seven development years, not 7/6.

    The Monte Carlo error of the interval's ends: the holdout variances come from 1,000 refitted resamples each, so each
    is given a normal sampling error of standard deviation sqrt(2/999) times itself; the development terms are given the
    Monte Carlo standard errors of this file. The standard deviation of each end over 200,000 such draws is reported.
    """
    from scipy.stats import t as student_t
    path = os.path.join(HERE, "bayes_boot_dev.csv")
    old = pd.read_csv(path)
    old = old[~old["result"].astype(str).str.startswith("interval with Bayesian development side")]
    e = old.set_index("result")
    br = float(e.loc["Bayesian, refitted: variance, registrants resampled", "estimate"])
    bf = float(e.loc["Bayesian, refitted: variance, firm-years resampled", "estimate"])
    bry = float(e.loc["Bayesian, refitted: variance, registrants and years resampled", "estimate"])
    m_bf = float(e.loc["Bayesian, refitted: variance, firm-years resampled", "mc_se"])
    m_br = float(e.loc["Bayesian, refitted: variance, registrants resampled", "mc_se"])
    m_yr = float(e.loc["Bayesian, refitted: year part, crossed less registrants alone", "mc_se"])
    h = pd.read_csv(os.path.join(HERE, "holdout_inperiod_stops_bootstrap.csv")).set_index("result")
    s_hr = float(h.loc["registrants: test accuracy ratio, pipeline refitted", "se"])
    s_hry = float(h.loc["registrants and years: test accuracy ratio, pipeline refitted", "se"])
    est = 0.0902318771650199                                                        # 0.745 less 0.654, unrounded (check_post.py)
    G = 7
    c_h, c_b = 6 / 5, (G + 1) / (G - 1)

    def ends(hr2, hry2, br_, yr_, bf_):
        yh1 = hry2 - 2 * hr2                                   # holdout year part less the firm-year proxy (hr2)
        ydb = yr_ - bf_                                       # development year part less the firm-year variance
        V = hr2 + c_h * yh1 + br_ + c_b * ydb
        nu = V ** 2 / ((c_h * yh1) ** 2 / 5 + (c_b * ydb) ** 2 / 6)
        q = student_t.ppf(0.975, nu)
        return V, nu, est - q * np.sqrt(V), est + q * np.sqrt(V)

    V, nu, lo, hi = ends(s_hr ** 2, s_hry ** 2, br, bry - br, bf)
    rng = np.random.default_rng(26)
    K = 200_000
    k = np.sqrt(2 / 999)
    sim = ends(s_hr ** 2 * (1 + k * rng.standard_normal(K)), s_hry ** 2 * (1 + k * rng.standard_normal(K)),
               br + m_br * rng.standard_normal(K), (bry - br) + m_yr * rng.standard_normal(K), bf + m_bf * rng.standard_normal(K))
    rows = [
        ("interval with Bayesian development side: variance of one weight, flat Dirichlet over seven years scaled to mean one, (G - 1)/(G + 1)", (G - 1) / (G + 1)),
        ("interval with Bayesian development side: variance of one multinomial count over seven years, (G - 1)/G", (G - 1) / G),
        ("interval with Bayesian development side: correction of the development year part, (G + 1)/(G - 1)", c_b),
        ("interval with Bayesian development side: development year part less the firm-year variance, uncorrected", bry - br - bf),
        ("interval with Bayesian development side: combined standard error", float(np.sqrt(V))),
        ("interval with Bayesian development side: degrees of freedom (Satterthwaite)", float(nu)),
        ("interval with Bayesian development side: lower end", float(lo)),
        ("interval with Bayesian development side: upper end", float(hi)),
        ("interval with Bayesian development side: Monte Carlo standard deviation of the lower end", float(np.std(sim[2]))),
        ("interval with Bayesian development side: Monte Carlo standard deviation of the upper end", float(np.std(sim[3]))),
    ]
    new = pd.DataFrame([{"result": r, "estimate": v} for r, v in rows])
    pd.concat([old, new], ignore_index=True).to_csv(path, index=False)
    for r, v in rows:
        print(f"{r[38:]:120} {v:.6g}")
    print("appended the interval rows to bayes_boot_dev.csv")


if __name__ == "__main__" and "--interval" in sys.argv:
    interval_rows()
    sys.exit(0)

REPS = int(os.environ.get("BAYES_BOOT_REPS", 20000))
WORKERS = 12
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")
SCHEME_SEED = {"Bayesian": 25, "multinomial": 26}
DESIGNS = ["registrants", "years", "firm-years", "registrants and years"]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


assert os.sep + "test" + os.sep not in os.path.realpath(PATH), "opens nothing in test/"
fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))

# ---- the rows: development only, flags read in a call that returns development rows alone ----------------------------------
R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
assert fm.OUTCOME not in R.columns
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
assert F["split"].eq("development").all(), "a flag outside the development years was read"
dev = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev, "cik"].values).all() and (F["period_end"].values == R.loc[dev, "period_end"].values).all()
D = R[dev].reset_index(drop=True)
del R                                                                    # no holdout or gap row is kept
D[fm.OUTCOME] = F[fm.OUTCOME].astype(float).values
D["obs_year"] = pd.to_numeric(D["obs_year"])
assert D["split"].eq("development").all() and len(D) == 28093
y = fm.flags(D).to_numpy()                                               # refuses any row that is not a development row
assert int(y.sum()) == 218
N = y.size
YEARS = np.arange(2012, 2019)
assert set(D["obs_year"].unique()) == set(YEARS)
codes, uniq = pd.factorize(D["cik"])
G = uniq.size
year_idx = (D["obs_year"].to_numpy() - 2012).astype(int)
X = {k: pd.to_numeric(D[k], errors="coerce").to_numpy(float) for k in INPUTS}
GROUPS, PRIOR = fm.CONFIG["groups"], float(fm.CONFIG["prior_rows"])


def folds_of(present):
    """The parts of fit_model.left_out(), dealt over the registrants of the rows `present` in order of first appearance."""
    ciks = pd.Series(D["cik"].to_numpy()[present]).unique()
    order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
    fold_of = pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks[order])
    return D["cik"].map(fold_of).to_numpy()


FOLD_ALL = folds_of(np.ones(N, bool)).astype(int)


# ---- the weighted pipeline -------------------------------------------------------------------------------------------------
def wquantile(xs, ws, q):
    """The q-quantile of sorted values xs with weights ws, numpy's linear interpolation on the copied sample."""
    cw = np.cumsum(ws)
    n = cw[-1]
    h = q * (n - 1.0)
    lo = np.floor(h)
    at = lambda k: xs[np.minimum(np.searchsorted(cw, k, side="right"), xs.size - 1)]
    return at(lo) + (h - lo) * (at(lo + 1.0) - at(lo))


def wtable(x, yy, w):
    """fit_transform with weights: (cuts, values, missing value) of one input, from rows with weight above zero."""
    keep = w > 0
    x, yy, w = x[keep], yy[keep], w[keep]
    base = (w * yy).sum() / w.sum()
    ok = ~np.isnan(x)
    xo, yo, wo = x[ok], yy[ok], w[ok]
    o = np.argsort(xo, kind="mergesort")
    xs, ys, ws = xo[o], yo[o], wo[o]
    assert np.unique(xs).size > GROUPS
    edges = np.unique(wquantile(xs, ws, np.linspace(0, 1, GROUPS + 1)))        # qcut, duplicates="drop"
    g = np.searchsorted(edges, xs, side="left") - 1
    g[xs == edges[0]] = 0                                                       # include_lowest
    used = np.unique(g)
    rows = np.array([ws[g == k].sum() for k in used])
    flagged = np.array([(ws * ys)[g == k].sum() for k in used])
    low = np.array([xs[g == k].min() for k in used])
    high = np.array([xs[g == k].max() for k in used])
    if (~ok).any():
        rows = np.append(rows, w[~ok].sum())
        flagged = np.append(flagged, (w * yy)[~ok].sum())
    rate = (flagged + PRIOR * base) / (rows + PRIOR)
    value = np.log(rate / (1 - rate)) - np.log(base / (1 - base))
    miss = value[-1] if (~ok).any() else float(fm.CONFIG["missing_unseen"])
    return (high[:-1] + low[1:]) / 2, value[:used.size], miss


def wapply(tab, x):
    cuts, vals, miss = tab
    idx = np.clip(np.searchsorted(cuts, x, side="left"), 0, vals.size - 1)
    return np.where(np.isnan(x), miss, vals[idx])


def wlogit(T, yy, w):
    """Weighted maximum likelihood of the logit, by Newton's method."""
    Z = np.column_stack([np.ones(len(yy)), T])
    b = np.zeros(Z.shape[1])
    for _ in range(100):
        p = 1 / (1 + np.exp(-(Z @ b)))
        grad = Z.T @ (w * (yy - p))
        H = (Z * (w * p * (1 - p))[:, None]).T @ Z
        step = np.linalg.solve(H, grad)
        b += step
        if np.abs(step).max() < 1e-11:
            return b
    raise RuntimeError("the weighted logit did not converge")


def left_out_w(w, fold):
    """Every row scored by a weighted fit (tables and logit) on the other four parts; rows with weight zero are skipped."""
    p = np.full(N, np.nan)
    for f in range(fm.FOLDS):
        tr = (fold != f) & (w > 0)
        te = (fold == f) & (w > 0)
        tabs = [wtable(X[k][tr], y[tr], w[tr]) for k in INPUTS]
        b = wlogit(np.column_stack([wapply(t, X[k][tr]) for t, k in zip(tabs, INPUTS)]), y[tr], w[tr])
        z = b[0] + np.column_stack([wapply(t, X[k][te]) for t, k in zip(tabs, INPUTS)]) @ b[1:]
        p[te] = fm.p_of(z)
    return p


def war(s, yy, w):
    """The weighted accuracy ratio, ties counted one half; rows with weight zero are skipped."""
    k = w > 0
    s, yy, w = s[k], yy[k], w[k]
    _, inv = np.unique(s, return_inverse=True)
    w1 = np.bincount(inv, weights=w * yy)
    w0 = np.bincount(inv, weights=w * (1 - yy))
    below = np.cumsum(w0) - w0
    auc = (w1 * (below + 0.5 * w0)).sum() / (w1.sum() * w0.sum())
    return 2 * auc - 1


def weights(scheme, design, b):
    s = SCHEME_SEED[scheme]
    if scheme == "Bayesian":
        draw = lambda rng, n: n * rng.dirichlet(np.ones(n))
    else:
        draw = lambda rng, n: np.bincount(rng.integers(0, n, size=n), minlength=n).astype(float)
    if design == "registrants":
        return draw(np.random.default_rng([s, b, 1]), G)[codes]
    if design == "years":
        return draw(np.random.default_rng([s, b, 2]), YEARS.size)[year_idx]
    if design == "firm-years":
        return draw(np.random.default_rng([s, b, 3]), N)
    return weights(scheme, "registrants", b) * weights(scheme, "years", b)


P_FIXED = None


def job(args):
    scheme, design, b = args
    w = weights(scheme, design, b)
    try:
        a = war(left_out_w(w, FOLD_ALL), y, w)
    except Exception as e:                                               # a fit that fails is left out and counted
        print(f"{scheme} {design} resample {b} failed: {e}", file=sys.stderr, flush=True)
        a = np.nan
    return scheme, design, b, a, war(P_FIXED, y, w)


def init(p):
    global P_FIXED
    P_FIXED = p


def check(p_full):
    """The weighted pipeline against fit_model.left_out() on copied rows."""
    assert abs(war(p_full, y, np.ones(N)) - 0.7445032295223599) < 1e-9, "the weighted pipeline does not give 0.745"
    for b in range(3):                                                   # resamples of dev_refit_years.py, both designs
        rng = np.random.default_rng([5, b])
        rep = np.bincount(rng.integers(0, G, size=G), minlength=G)[codes]
        for crossed in (False, True):
            r = rep * (np.bincount(rng.integers(0, 7, size=7), minlength=7)[year_idx] if crossed else 1)
            i = np.repeat(np.arange(N), r)
            Xc = D.iloc[i].reset_index(drop=True)
            a_copy = fm.auc(fm.left_out(Xc, INPUTS).to_numpy(), fm.flags(Xc).to_numpy()) * 2 - 1
            a_w = war(left_out_w(r.astype(float), folds_of(r > 0)), y, r.astype(float))
            print(f"  check resample {b}, {'crossed' if crossed else 'registrants'}: copied rows {a_copy:.10f}, weights {a_w:.10f}", flush=True)
            assert abs(a_copy - a_w) < 1e-6, "weights do not reproduce copied rows"


def mc_var(x):
    return np.var(x, ddof=1)


if __name__ == "__main__":
    t0 = time.time()
    p_full = left_out_w(np.ones(N), FOLD_ALL)
    p_fm = fm.left_out(D, INPUTS).to_numpy()
    assert np.allclose(p_full, p_fm, rtol=0, atol=1e-9), "the weighted pipeline with unit weights differs from fit_model.left_out()"
    check(p_full)
    print(f"checks passed in {time.time() - t0:.0f} s", flush=True)
    jobs = [(s, d, b) for s in SCHEME_SEED for d in DESIGNS for b in range(REPS)]
    res = {(s, d): np.full((REPS, 2), np.nan) for s in SCHEME_SEED for d in DESIGNS}
    with ProcessPoolExecutor(WORKERS, initializer=init, initargs=(p_full,)) as ex:
        for k, (s, d, b, a, af) in enumerate(ex.map(job, jobs, chunksize=4)):
            res[(s, d)][b] = (a, af)
            if k % 500 == 499:
                print(f"  {k + 1} of {len(jobs)} resamples, {time.time() - t0:.0f} s", flush=True)
    draws = pd.concat([pd.DataFrame({"scheme": s, "design": d, "resample": np.arange(REPS), "refitted": v[:, 0], "scores fixed": v[:, 1]})
                       for (s, d), v in res.items()])
    draws.to_csv(os.path.join(HERE, "bayes_boot_dev_draws.csv"), index=False)

    rng = np.random.default_rng(2025)
    BOOT = 4000
    out = [{"result": "cross-validated development accuracy ratio, point estimate", "estimate": war(p_full, y, np.ones(N))}]
    excess = {}
    for s in SCHEME_SEED:
        for col, tag in ((0, "refitted"), (1, "scores fixed")):
            x = {d: res[(s, d)][:, col] for d in DESIGNS}
            ok = ~np.isnan(np.column_stack([x[d] for d in DESIGNS])).any(axis=1)
            nf = int((~ok).sum())
            x = {d: v[ok] for d, v in x.items()}
            n = int(ok.sum())
            V = {d: mc_var(v) for d, v in x.items()}
            exc = V["registrants and years"] - V["registrants"] - V["years"] - V["firm-years"]
            # Monte Carlo error: resample the index b, jointly for the designs that share draws, apart for firm-years
            bv = {d: np.empty(BOOT) for d in DESIGNS}
            for t in range(BOOT):
                j, jf = rng.integers(0, n, n), rng.integers(0, n, n)
                for d in DESIGNS:
                    bv[d][t] = mc_var(x[d][jf if d == "firm-years" else j])
            bexc = bv["registrants and years"] - bv["registrants"] - bv["years"] - bv["firm-years"]
            excess[(s, tag)] = bexc - bexc.mean() + exc
            for d in DESIGNS:
                out.append({"result": f"{s}, {tag}: variance, {d} resampled", "estimate": V[d], "mc_se": bv[d].std(ddof=1), "resamples": n, "failed": nf})
            out.append({"result": f"{s}, {tag}: sum of the three single designs (registrants plus years plus firm-years)",
                        "estimate": V["registrants"] + V["years"] + V["firm-years"],
                        "mc_se": (bv["registrants"] + bv["years"] + bv["firm-years"]).std(ddof=1), "resamples": n})
            out.append({"result": f"{s}, {tag}: excess, crossed less the sum of the three single designs", "estimate": exc,
                        "mc_se": bexc.std(ddof=1), "resamples": n})
            out.append({"result": f"{s}, {tag}: year part, crossed less registrants alone",
                        "estimate": V["registrants and years"] - V["registrants"],
                        "mc_se": (bv["registrants and years"] - bv["registrants"]).std(ddof=1), "resamples": n})
            print(f"{s:12} {tag:13} " + "  ".join(f"{d} {V[d]:.6f}" for d in DESIGNS) + f"  excess {exc:.6f} (mc se {bexc.std(ddof=1):.6f})", flush=True)
    for tag in ("refitted", "scores fixed"):
        d = excess[("Bayesian", tag)] - excess[("multinomial", tag)]
        out.append({"result": f"{tag}: excess, Bayesian less multinomial", "estimate": float(d.mean()), "mc_se": d.std(ddof=1)})
    out += [{"result": "registrants", "estimate": G}, {"result": "years in the development period", "estimate": int(YEARS.size)},
            {"result": "resamples per design and scheme", "estimate": REPS}, {"result": "bootstrap resamples for the Monte Carlo error", "estimate": BOOT},
            {"result": "run time, seconds", "estimate": round(time.time() - t0)}]
    pd.DataFrame(out).to_csv(os.path.join(HERE, "bayes_boot_dev.csv"), index=False)
    for r in out:
        print(f"{r['result'][:100]:100} {r['estimate']:.6g}  {r.get('mc_se', '')}")
    print(f"wrote bayes_boot_dev.csv in {time.time() - t0:.0f} s")
