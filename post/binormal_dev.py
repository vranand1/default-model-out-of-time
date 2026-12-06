"""Post hoc: a binormal ROC curve fitted to the development left-out scores, and the recall bound of Section 7.3 rerun
with the estimated ratio of standard deviations. Asked for by a seventeenth referee. Development firm-years only: the
flags are read with a filter on the development split and pass through fit_model.flags(), which stops the script if any
other row reaches it. No holdout or gap flag is read, and nothing in test/ is run or imported.

    python binormal_dev.py          writes binormal_dev.csv (a minute or two)

1. The binormal fit (Dorfman and Alf, 1969). The binormal model says that some increasing transform of the score is
   normal in both classes: N(0, 1) for non-defaults and N(mu, sigma^2) for defaults. The ROC curve is then
   TPR = Phi((mu + Phi^-1(FPR)) / sigma), and the area under it is Phi(mu / sqrt(1 + sigma^2)). The left-out linear
   scores of the 28,093 development firm-years are cut into C = 20 groups of equal count, and mu, sigma and the 19
   limits are estimated by maximum likelihood from the counts of defaults and non-defaults in each group. The fit is
   repeated with sigma = 1 (equal variances), and the two are compared by a likelihood ratio, which treats firm-years
   as independent. An interval for sigma comes from 500 resamples of development registrants, the groups held fixed.
   The shares of default firm-years in the riskiest tenth and fifth that each fit implies are set beside the observed
   shares.
2. The bound rerun. recall_sensitivity.py assumes sigma = 1 and sets the separation so that the true accuracy ratio is
   0.745. Here the default scores are N(delta, sigma^2) with sigma estimated in step 1 and delta = sqrt(1 + sigma^2)
   Phi^-1((1 + 0.745) / 2), which keeps the true accuracy ratio at 0.745. Everything else is as in that script: the list
   catches a default of score z with chance 1 / (1 + exp(-(a - gamma z))), a is set by the overall recall, missed
   defaults are counted among the 22,808 holdout non-defaults, and the highest recall at which gamma = 6, or a hard cut
   (gamma = 60), lowers the measured figure to 0.654 is solved for. It is also run at the ends of the interval of sigma.
"""
import importlib.util
import os

import numpy as np
import pandas as pd
from scipy.optimize import brentq, minimize
from scipy.stats import chi2, norm

HERE = os.path.dirname(os.path.abspath(__file__))
C, BOOT, SEED = 20, 500, 5
N1, N = 219, 23027
N0 = N - N1
AR_DEV, AR_HOLD = 0.745, 0.654


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
out = []


def put(part, result, estimate, note=""):
    out.append({"part": part, "result": result, "estimate": estimate, "note": note})
    print(f"{part:10} {result:100} {estimate:10.4f}  {note}", flush=True)


# ---- the development rows, their flags and left-out scores ------------------------------------------------------------
F = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=["cik", "period_end", "split", fm.OUTCOME],
                    filters=[("split", "==", "development")]).reset_index(drop=True)
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"],
                    filters=[("split", "==", "development")]).reset_index(drop=True)
assert len(F) == len(S) == 28093 and (F["cik"].values == S["cik"].values).all() and (F["period_end"].values == S["period_end"].values).all()
y = fm.flags(F).to_numpy()
assert int(y.sum()) == 218
p = S["pd_left_out"].to_numpy(float)
score = np.log(p / (1 - p))
edges = np.unique(np.quantile(score, np.linspace(0, 1, C + 1)[1:-1]))
cat = np.searchsorted(edges, score, side="right")
nc = edges.size + 1


def counts(idx=None):
    c, yy = (cat, y) if idx is None else (cat[idx], y[idx])
    return np.bincount(c, weights=1 - yy, minlength=nc), np.bincount(c, weights=yy, minlength=nc)


def negll(theta, n0, n1, equal):
    t = np.cumsum(np.r_[theta[0], np.exp(theta[1: nc - 1])])
    mu = theta[nc - 1]
    sig = 1.0 if equal else np.exp(theta[nc])
    T = np.r_[-np.inf, t, np.inf]
    p0 = np.clip(np.diff(norm.cdf(T)), 1e-300, None)
    p1 = np.clip(np.diff(norm.cdf((T - mu) / sig)), 1e-300, None)
    return -(n0 @ np.log(p0) + n1 @ np.log(p1))


def fit(n0, n1, equal=False):
    cdf0 = np.clip(np.cumsum(n0)[:-1] / n0.sum(), 1e-4, 1 - 1e-4)
    t0 = norm.ppf(cdf0)
    t0 = np.maximum.accumulate(t0 + np.arange(t0.size) * 1e-6)
    th = np.r_[t0[0], np.log(np.maximum(np.diff(t0), 1e-4)), 1.6] if equal else np.r_[t0[0], np.log(np.maximum(np.diff(t0), 1e-4)), 1.6, 0.0]
    r = minimize(negll, th, args=(n0, n1, equal), method="BFGS", options={"maxiter": 5000, "gtol": 1e-7})
    r = minimize(negll, r.x, args=(n0, n1, equal), method="Nelder-Mead", options={"maxiter": 20000, "xatol": 1e-8, "fatol": 1e-10}) if not r.success else r
    mu = r.x[nc - 1]
    sig = 1.0 if equal else float(np.exp(r.x[nc]))
    return mu, sig, r.fun


def capture(mu, sig, share, prev=218 / 28093):
    """Share of default firm-years in the riskiest `share` of firm-years under a binormal model with prevalence prev."""
    t = brentq(lambda t: (1 - prev) * norm.sf(t) + prev * norm.sf((t - mu) / sig) - share, -10, 20)
    return norm.sf((t - mu) / sig)


n0, n1 = counts()
mu, sig, ll = fit(n0, n1)
mu_e, _, ll_e = fit(n0, n1, equal=True)
lr = 2 * (ll_e - ll)
put("binormal", "groups of equal count used for the fit", nc)
put("binormal", "mean of default scores, non-default scores N(0, 1): mu", mu)
put("binormal", "standard deviation of default scores relative to non-default scores: sigma", sig)
put("binormal", "binormal slope b = 1 / sigma", 1 / sig)
put("binormal", "accuracy ratio implied by the fit", 2 * norm.cdf(mu / np.sqrt(1 + sig ** 2)) - 1)
put("binormal", "equal-variance fit: mu", mu_e)
put("binormal", "accuracy ratio implied by the equal-variance fit", 2 * norm.cdf(mu_e / np.sqrt(2)) - 1)
put("binormal", "likelihood ratio, sigma free against sigma = 1 (firm-years treated as independent)", lr, note=f"p = {chi2.sf(lr, 1):.3g}")
put("binormal", "p-value of that likelihood ratio, chi-squared with 1 df", chi2.sf(lr, 1))
emp_ar = 2 * fm.auc(score, y) - 1
put("binormal", "empirical left-out accuracy ratio, all development firm-years", emp_ar)
c10, c5, _ = fm.capture(score, y)
put("capture", "observed share of default firm-years in the riskiest tenth, all development firm-years (per cent)", c10)
put("capture", "observed share of default firm-years in the riskiest fifth, all development firm-years (per cent)", c5)
delta1 = np.sqrt(2) * norm.ppf((1 + AR_DEV) / 2)
for lab, (m_, s_) in (("equal variances, delta = 1.610", (delta1, 1.0)), ("fitted binormal", (mu, sig))):
    put("capture", f"implied share in the riskiest tenth, {lab} (per cent)", 100 * capture(m_, s_, 0.1))
    put("capture", f"implied share in the riskiest fifth, {lab} (per cent)", 100 * capture(m_, s_, 0.2))

codes, uniq = pd.factorize(F["cik"])
G = uniq.size
rng = np.random.default_rng(SEED)
sigs = []
for b in range(BOOT):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    idx = np.repeat(np.arange(codes.size), times[codes])
    sigs.append(fit(*counts(idx))[1])
sigs = np.asarray(sigs)
lo, hi = np.percentile(sigs, [2.5, 97.5])
put("binormal", "sigma: 95% percentile interval, low end (registrants resampled, groups fixed)", lo)
put("binormal", "sigma: 95% percentile interval, high end", hi)
put("binormal", "sigma: bootstrap standard error", sigs.std(ddof=1))
put("binormal", "share of resamples with sigma above 1 (per cent)", 100 * float((sigs > 1).mean()))

# ---- 2. the recall bound with the estimated sigma ------------------------------------------------------------------------
z = np.linspace(-10, 14, 48001)
dz = z[1] - z[0]
f0, F0 = norm.pdf(z), norm.cdf(z)


def bound(sig_d):
    delta = np.sqrt(1 + sig_d ** 2) * norm.ppf((1 + AR_DEV) / 2)
    f1 = norm.pdf((z - delta) / sig_d) / sig_d

    def measured_ar(a, gamma):
        pi = 0.5 * (1 + np.tanh(0.5 * (a - gamma * z)))
        lab = f1 * pi
        rho = lab.sum() * dz
        lab = lab / rho
        miss = f1 * (1 - pi)
        miss = miss / miss.sum() / dz if (1 - rho) > 1e-12 else np.zeros_like(z)
        m = N1 / rho - N1
        w_true = max(N0 - m, 1) / N0
        Fpool = w_true * F0 + (1 - w_true) * np.cumsum(miss) * dz
        return 2 * (lab * Fpool).sum() * dz - 1, rho

    def a_for(rho, gamma):
        b = 40 * max(1.0, gamma / 6)
        return brentq(lambda a: measured_ar(a, gamma)[1] - rho, -b, b)

    res = {"delta": delta}
    for rho in (0.8, 0.75):
        res[f"gamma6_at_{rho}"] = measured_ar(a_for(rho, 6.0), 6.0)[0]
    for g_max in (6.0, 60.0):
        res[f"threshold_{g_max:g}"] = brentq(lambda r: measured_ar(a_for(r, g_max), g_max)[0] - AR_HOLD, 0.4, 0.97)
    try:
        g = brentq(lambda g: measured_ar(a_for(0.7, g), g)[0] - AR_HOLD, 0.0, 6.0)
        a = a_for(0.7, g)
        res["gamma_at_0.7"] = g
        res["recall_riskier_at_0.7"] = 1 / (1 + np.exp(-(a - g * (delta + sig_d))))
        res["recall_safer_at_0.7"] = 1 / (1 + np.exp(-(a - g * (delta - sig_d))))
    except ValueError:
        res["gamma_at_0.7"] = np.nan
    return res


for lab, s_ in (("sigma = 1 (as recall_sensitivity.py)", 1.0), ("fitted sigma", sig), ("sigma at the low end of its interval", lo),
                ("sigma at the high end of its interval", hi)):
    r = bound(s_)
    put("bound", f"{lab}: sigma used", s_)
    put("bound", f"{lab}: separation delta for a true accuracy ratio of 0.745", r["delta"])
    put("bound", f"{lab}: measured accuracy ratio at recall 0.8, gamma = 6", r["gamma6_at_0.8"])
    put("bound", f"{lab}: measured accuracy ratio at recall 0.75, gamma = 6", r["gamma6_at_0.75"])
    put("bound", f"{lab}: highest recall at which gamma = 6 lowers the measured figure to 0.654", r["threshold_6"])
    put("bound", f"{lab}: highest recall at which a hard cut (gamma = 60) lowers it to 0.654", r["threshold_60"])
    if not np.isnan(r.get("gamma_at_0.7", np.nan)):
        put("bound", f"{lab}: gradient gamma at recall 0.7", r["gamma_at_0.7"])
        put("bound", f"{lab}: recall of a default one standard deviation riskier than the average default, recall 0.7", r["recall_riskier_at_0.7"])
        put("bound", f"{lab}: recall of a default one standard deviation safer than the average default, recall 0.7", r["recall_safer_at_0.7"])

pd.DataFrame(out).to_csv(os.path.join(HERE, "binormal_dev.csv"), index=False)
print("wrote binormal_dev.csv")
