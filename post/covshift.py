"""Post hoc: the accuracy ratio that covariate shift alone would produce, measured on development firm-years.
Asked for by an eleventh referee; the age covariate revised after a fifteenth and binned more finely after a sixteenth. No holdout flag and no gap flag is read.
The ratios file is read without its flag column; the flags are then read in a second call restricted to development
rows, and every flag that is used passes through fit_model.flags(), which stops the script if any other row reaches
it. The holdout rows enter only as covariates of a classifier of the period. Nothing in test/ is run or imported.

    python covshift.py              writes covshift.csv (about ten minutes)

The idea. If the holdout years differ from the development years only in the distribution of the covariates x, and
the chance of a default given x is the same in both, then the accuracy that a score would reach on the holdout
population can be computed on development firm-years, each weighted by the density ratio p_h(x) / p_d(x)
(Shimodaira, 2000; Sugiyama, Krauledat and Mueller, 2007). The density ratio comes from a classifier of the period
(Bickel, Brueckner and Scheffer, 2009): a logit of "holdout" against "development" on the pooled firm-years of both
periods, whose odds, times n_d / n_h, estimate the ratio. The score is the development left-out score, and the
flags are the development flags. The weighted accuracy ratio is then the accuracy ratio expected under covariate
shift alone, on the scale of the 0.745 of the paper.

Covariates of the classifier, all read without a flag: for each of the six inputs, its fifth among the development
firm-years that have a value, or a seventh class for a missing value (so the pattern of missing inputs enters);
the fifth of log total assets less lease liability among development firm-years; the industry division of the SIC
code; and the years since the registrant's CIK was assigned, in four bins (0 to 2, 3 to 5, 6 to 10, 11 or more;
registrant_age.py, accession edges). Until the sixteenth report the age was capped at 3 (0, 1, 2, 3 or more), a class
that held 95.6% of development and 93.8% of holdout firm-years; that version is kept below as a check. Until the
fifteenth report the last covariate was the years since the registrant's first firm-year in the sample, which the
sample's start in 2012 cut off: every firm-year of 2012 counted as a first one. A check replaces it with the years
since the registrant's first annual report in the panel, still truncated for registrants that first appear in 2009 to
2012 (registrant_age.py). The listing vintage is left out: no development firm-year has a CIK assigned in 2019 or
later, so it would separate the periods perfectly and give such firm-years no weight anywhere.

Intervals: (1) 2,000 resamples of development registrants with the classifier held fixed (the plan's seed);
(2) 200 resamples of registrants of both periods with the classifier refitted on each, which adds the error of the
estimated weights. The effective sample size is Kish's (Sum w)^2 / Sum w^2, over all development firm-years and over
the default firm-years among them. The inputs-only reweighting has the same interval (1) and effective sizes.
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

HERE = os.path.dirname(os.path.abspath(__file__))
REPS, SEED = 2000, 5                       # the plan's
REPS_REFIT = 200
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
ra = load_module("registrant_age", os.path.join(HERE, "registrant_age.py"))


def accuracy_ratio(risk, flag, w=None):
    """2 AUC - 1, ties counted one half; with weights, the weighted AUC (each pair weighted by w_i w_j)."""
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    w = np.ones_like(r) if w is None else np.asarray(w, float)
    u, inv = np.unique(r, return_inverse=True)
    w1 = np.bincount(inv, weights=w * f, minlength=u.size)
    w0 = np.bincount(inv, weights=w * (1 - f), minlength=u.size)
    W1, W0 = w1.sum(), w0.sum()
    if W1 == 0 or W0 == 0:
        return np.nan
    below = np.cumsum(w0) - w0
    return float(2 * (w1 * (below + 0.5 * w0)).sum() / (W1 * W0) - 1)


def kish(w):
    w = np.asarray(w, float)
    return float(w.sum() ** 2 / (w ** 2).sum())


out = []


def put(part, result, estimate, draws=None, note=""):
    row = {"part": part, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{part:12} {result:90} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


# ---- the rows. fit_model.load() blanks every flag outside the development years; the column then leaves the others ----
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")
import pyarrow.parquet as pq
R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
dev_rows = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev_rows, "cik"].values).all() and (F["period_end"].values == R.loc[dev_rows, "period_end"].values).all()
R[fm.OUTCOME] = np.nan
R.loc[dev_rows, fm.OUTCOME] = F[fm.OUTCOME].astype(float).values           # development flags only
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
assert R.loc[~R["split"].eq("development"), fm.OUTCOME].isna().all(), "a flag outside the development years was read"
R["pd_left_out"] = S["pd_left_out"].values
R["obs_year"] = pd.to_numeric(R["obs_year"])
A = ra.ages(R)                                                             # filing records only, no flag
R["age_bin"] = A["cik_age_bin"].values                                     # years since the CIK was assigned: 0-2, 3-5, 6-10, 11+
R["since_first"] = A["cik_age"].values                                     # check: the same, capped at 3 (until the sixteenth report)
R["report_age"] = A["report_age"].values                                   # check: years since the first annual report in the panel
D = R[R["split"].eq("development")].reset_index(drop=True)
H = R[R["split"].eq("test")].drop(columns=[fm.OUTCOME]).reset_index(drop=True)   # holdout: covariates only
assert len(D) == 28093 and len(H) == 23027 and fm.OUTCOME not in H.columns
y = fm.flags(D).to_numpy()                                                   # the only flags read: development
assert int(y.sum()) == 218

# ---- the classifier's covariates ------------------------------------------------------------------------------------------
division = lambda sic: pd.cut(pd.to_numeric(sic, errors="coerce"), [-1, 999, 1499, 1799, 3999, 4999, 5199, 5999, 8999, 9999],
                              labels=["agri", "mining", "construction", "manufacturing", "transport_util", "wholesale", "retail", "services", "public"]).astype(str)
cuts = {k: np.nanquantile(D[k].astype(float), [0.2, 0.4, 0.6, 0.8]) for k in INPUTS}
size_cuts = np.quantile(np.log(D["item_ta"].astype(float) - D["item_oll"].astype(float).fillna(0).clip(lower=0)).replace(-np.inf, np.nan).dropna(),
                        [0.2, 0.4, 0.6, 0.8])


def design(X, inputs=INPUTS, extra=True, age="age_bin"):
    cols = {}
    for k in inputs:
        v = X[k].astype(float)
        cols[k] = np.where(v.isna(), "missing", pd.Series(np.searchsorted(cuts[k], v.fillna(0), side="right")).astype(str))
    if extra:
        a = X["item_ta"].astype(float) - X["item_oll"].astype(float).fillna(0).clip(lower=0)
        cols["size"] = pd.Series(np.searchsorted(size_cuts, np.log(a.where(a > 0)).fillna(-99))).astype(str).to_numpy()
        cols["division"] = division(X["sic"]).to_numpy()
        cols["age"] = X[age].astype(str).to_numpy()
    return pd.DataFrame(cols)


def classifier(Xd, Xh):
    """Logit of holdout (1) against development (0) on dummies of the covariates; returns the fitted odds on Xd."""
    both = pd.concat([Xd, Xh], ignore_index=True)
    Z = pd.get_dummies(both, drop_first=True, dtype=float)
    Z = Z.loc[:, Z.iloc[: len(Xd)].sum() > 0]                                # a class with no development firm-year is dropped
    Z = sm.add_constant(Z, has_constant="add")
    t = np.r_[np.zeros(len(Xd)), np.ones(len(Xh))]
    fit = sm.Logit(t, Z).fit(disp=0, maxiter=200, method="lbfgs")
    p = np.asarray(fit.predict(Z))
    return p[: len(Xd)], p[len(Xd):], fit


def weights(pd_, n_d, n_h):
    w = pd_ / (1 - pd_) * n_d / n_h
    return w / w.mean()


Xd, Xh = design(D), design(H)
p_d, p_h, fit = classifier(Xd, Xh)
w = weights(p_d, len(D), len(H))
risk = D["pd_left_out"].to_numpy()
ar0, arw = accuracy_ratio(risk, y), accuracy_ratio(risk, y, w)
t_all = np.r_[np.zeros(len(D)), np.ones(len(H))]
put("check", "left-out accuracy ratio, development firm-years, unweighted (0.745 in the paper)", ar0)
put("classifier", "accuracy ratio of the period classifier (how well the covariates tell the periods apart)", accuracy_ratio(np.r_[p_d, p_h], t_all))
put("classifier", "covariate classes in the classifier (dummies, constant excluded)", fit.params.size - 1)
put("weights", "development firm-years", len(D))
put("weights", "effective sample size, all development firm-years (Kish)", kish(w))
put("weights", "effective sample size, development default firm-years (Kish)", kish(w[y == 1]))
put("weights", "default firm-years among development firm-years", int(y.sum()))
put("weights", "largest weight (mean 1)", float(w.max()))
put("weights", "99th percentile of the weights", float(np.percentile(w, 99)))
put("weights", "share of the total weight on the default firm-years, against their share of firm-years", float(w[y == 1].sum() / w.sum()), note=f"unweighted {y.mean():.5f}")
put("weights", "weighted default firm-years per 1,000 (development rate under the holdout covariate mix)", 1000 * float((w * y).sum() / w.sum()))
put("weights", "weighted mean left-out probability per 1,000", 1000 * float((w * risk).sum() / w.sum()))

# the headline of this script: the accuracy ratio expected under covariate shift alone
rng = np.random.default_rng(SEED)
codes, uniq = pd.factorize(D["cik"])
G = uniq.size
B = np.full((REPS, 2), np.nan)
for b in range(REPS):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    i = np.repeat(np.arange(codes.size), times[codes])
    B[b] = accuracy_ratio(risk[i], y[i]), accuracy_ratio(risk[i], y[i], w[i])
put("shift", "development left-out accuracy ratio, reweighted to the holdout covariate mix", arw, B[:, 1], note="classifier held fixed; development registrants resampled")
put("shift", "unweighted minus reweighted (the fall that covariate shift alone predicts)", ar0 - arw, B[:, 0] - B[:, 1], note="paired; classifier held fixed")

# trimmed weights, as a check on a few large weights
cap = np.percentile(w, 99)
wt = np.minimum(w, cap)
wt = wt / wt.mean()
put("shift", "reweighted accuracy ratio, weights capped at their 99th percentile", accuracy_ratio(risk, y, wt))
put("weights", "effective sample size of the default firm-years, capped weights (Kish)", kish(wt[y == 1]))

# the inputs-only reweighting, with the same interval and effective sizes as the headline (asked for by a fifteenth referee)
xd, xh = design(D, INPUTS, False), design(H, INPUTS, False)
a, _, _ = classifier(xd, xh)
wi = weights(a, len(D), len(H))
rng = np.random.default_rng(SEED)
BI = np.full((REPS, 2), np.nan)
for b in range(REPS):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    i = np.repeat(np.arange(codes.size), times[codes])
    BI[b] = accuracy_ratio(risk[i], y[i]), accuracy_ratio(risk[i], y[i], wi[i])
put("inputs only", "reweighted accuracy ratio, classifier on the six inputs and their missing classes only", accuracy_ratio(risk, y, wi), BI[:, 1], note="classifier held fixed")
put("inputs only", "unweighted minus reweighted, inputs only", ar0 - accuracy_ratio(risk, y, wi), BI[:, 0] - BI[:, 1], note="paired; classifier held fixed")
put("inputs only", "effective sample size, all development firm-years (Kish)", kish(wi))
put("inputs only", "effective sample size, development default firm-years (Kish)", kish(wi[y == 1]))

# which covariates carry the shift: the same reweighting with a classifier on fewer covariates
xd = pd.DataFrame({k: np.where(D[k].isna(), "missing", "value") for k in ["ni_change", "int_cover"]})
xh = pd.DataFrame({k: np.where(H[k].isna(), "missing", "value") for k in ["ni_change", "int_cover"]})
a, _, _ = classifier(xd, xh)
put("shift", "reweighted accuracy ratio, classifier on the missing classes of the change in net income and interest cover only", accuracy_ratio(risk, y, weights(a, len(D), len(H))))
for label, cols_ in [("the years since the CIK was assigned only", ["age"]), ("size and industry only", ["size", "division"]),
                     ("the six inputs, size and industry, no age", INPUTS + ["size", "division"])]:
    a, _, _ = classifier(design(D)[cols_], design(H)[cols_])
    put("shift", f"reweighted accuracy ratio, classifier on {label}", accuracy_ratio(risk, y, weights(a, len(D), len(H))))
for v in range(4):
    put("age", f"development share of firm-years {v}{' or more' if v == 3 else ''} years after the CIK was assigned", float((D["since_first"] == v).mean()))
    put("age", f"holdout share of firm-years {v}{' or more' if v == 3 else ''} years after the CIK was assigned (no flag)", float((H["since_first"] == v).mean()))
for v in ra.AGE_BINS:
    put("age bins", f"development share of firm-years {v} years after the CIK was assigned", float((D["age_bin"] == v).mean()))
    put("age bins", f"holdout share of firm-years {v} years after the CIK was assigned (no flag)", float((H["age_bin"] == v).mean()))
    put("age bins", f"development default firm-years {v} years after the CIK was assigned", int(y[(D["age_bin"] == v).to_numpy()].sum()))
put("age", "development share of first annual reports in the panel (years since it 0)", float((D["report_age"] == 0).mean()))
put("age", "holdout share of first annual reports in the panel (no flag)", float((H["report_age"] == 0).mean()))

# check: the age capped at 3, as until the sixteenth report
Xd3, Xh3 = design(D, age="since_first"), design(H, age="since_first")
a, _, _ = classifier(Xd3, Xh3)
w3 = weights(a, len(D), len(H))
rng = np.random.default_rng(SEED)
B3 = np.full((REPS, 2), np.nan)
for b in range(REPS):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    i = np.repeat(np.arange(codes.size), times[codes])
    B3[b] = accuracy_ratio(risk[i], y[i]), accuracy_ratio(risk[i], y[i], w3[i])
put("check cap", "reweighted accuracy ratio, age capped at 3 (until the sixteenth report)", accuracy_ratio(risk, y, w3), B3[:, 1], note="classifier held fixed")
put("check cap", "unweighted minus reweighted, age capped at 3", ar0 - accuracy_ratio(risk, y, w3), B3[:, 0] - B3[:, 1], note="paired; classifier held fixed")
put("check cap", "effective sample size, development default firm-years (Kish)", kish(w3[y == 1]))

# check: the age covariate measured from the first annual report in the panel instead of the CIK
Xd2, Xh2 = design(D, age="report_age"), design(H, age="report_age")
a, _, _ = classifier(Xd2, Xh2)
w2 = weights(a, len(D), len(H))
rng = np.random.default_rng(SEED)
B2 = np.full((REPS, 2), np.nan)
for b in range(REPS):
    times = np.bincount(rng.integers(0, G, size=G), minlength=G)
    i = np.repeat(np.arange(codes.size), times[codes])
    B2[b] = accuracy_ratio(risk[i], y[i]), accuracy_ratio(risk[i], y[i], w2[i])
put("check age", "reweighted accuracy ratio, age from the first annual report in the panel", accuracy_ratio(risk, y, w2), B2[:, 1], note="classifier held fixed")
put("check age", "unweighted minus reweighted, age from the first annual report in the panel", ar0 - accuracy_ratio(risk, y, w2), B2[:, 0] - B2[:, 1], note="paired; classifier held fixed")
put("check age", "effective sample size, development default firm-years (Kish)", kish(w2[y == 1]))

# the refitted classifier: registrants of both periods resampled, the weights re-estimated on each resample
rng = np.random.default_rng(SEED)
cd, ud = pd.factorize(D["cik"])
ch, uh = pd.factorize(H["cik"])
BR = np.full((REPS_REFIT, 2), np.nan)
for b in range(REPS_REFIT):
    td = np.bincount(rng.integers(0, ud.size, size=ud.size), minlength=ud.size)
    th = np.bincount(rng.integers(0, uh.size, size=uh.size), minlength=uh.size)
    i = np.repeat(np.arange(cd.size), td[cd])
    j = np.repeat(np.arange(ch.size), th[ch])
    try:
        a, _, _ = classifier(Xd.iloc[i].reset_index(drop=True), Xh.iloc[j].reset_index(drop=True))
    except Exception:
        continue
    ww = weights(a, i.size, j.size)
    BR[b] = accuracy_ratio(risk[i], y[i], ww), accuracy_ratio(risk[i], y[i]) - accuracy_ratio(risk[i], y[i], ww)
put("shift", "reweighted accuracy ratio, classifier refitted on each resample", arw, BR[:, 0], note=f"{REPS_REFIT} resamples of registrants of both periods")
put("shift", "unweighted minus reweighted, classifier refitted on each resample", ar0 - arw, BR[:, 1], note=f"{REPS_REFIT} resamples of registrants of both periods")

pd.DataFrame(out).to_csv(os.path.join(HERE, "covshift.csv"), index=False)
print("wrote covshift.csv")
