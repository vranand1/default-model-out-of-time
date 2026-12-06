"""Post hoc, on development firm-years only: the cross-validated development accuracy ratio with interest paid in place
of a missing interest expense, the substitution that Section 6.1 and Internet Appendix IA.N apply to the holdout
firm-years. Asked for by a twenty-sixth referee, so that the holdout figure with the substitution (0.664) can be set
against a development figure with the same substitution, and the fall restated under one definition.

    python interest_paid_dev.py        writes interest_paid_dev.csv (about a minute)

The substitution is that of holdout_posthoc_h_interest.py (and of holdout_groups_lags_benchmarks.py, part 5): where
interest expense is missing and interest paid (InterestPaidNet) is reported, interest cover is recomputed with interest
paid in its place. It changes 1,086 development firm-years.

Two development figures are computed, each with the five parts of fit_model.left_out():
    same fits       the five cross-validated fits of Section 4.2, learned on the development firm-years as published,
                    score each part's firm-years with the substituted interest cover. This matches the holdout figure,
                    where the 2012-2018 fit, learned without the substitution, scores substituted holdout firm-years.
    refitted        the five cross-validated fits are learned on the substituted development firm-years and score them.
Intervals: 95% percentile intervals over 2,000 resamples of development registrants with the plan's seed (5), the
cross-validated scores held fixed; these resamples are drawn here and are not those behind the published development
interval (0.704 to 0.781), so the published figure's interval printed in the file differs slightly from it. Differences
from the published figure are paired over the same resamples. Section 6.1 combines the standard error of the
substituted development figure with that of the substituted holdout figure (holdout_posthoc_h_interest.csv) as
independent, in check_post.py.

What it reads: ratios/ratios.parquet without its flag column, then the flags in a second call restricted to development
rows (as bayes_boot_dev.py and twoway_refit_dev.py do); the script stops if a flag outside the development years is
read, and every flag used passes through fit_model.flags(). No holdout or gap row is kept. Nothing in test/ is run,
imported or opened.
"""
import importlib.util
import os
import sys

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
TEST = os.path.realpath(os.path.join(HERE, "..", "test")) + os.sep
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
REPS, SEED = 2000, 5                                              # the plan's


def load_module(name, path):
    assert not os.path.realpath(path).startswith(TEST), "opens nothing in test/"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


assert not os.path.realpath(PATH).startswith(TEST), "opens nothing in test/"
fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))

# ---- development rows only; flags read in a call that returns development rows alone ---------------------------------------
R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
assert fm.OUTCOME not in R.columns
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
assert F["split"].eq("development").all(), "a flag outside the development years was read"
dev = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev, "cik"].values).all() and (F["period_end"].values == R.loc[dev, "period_end"].values).all()
D = R[dev].reset_index(drop=True)
del R                                                                     # no holdout or gap row is kept
D[fm.OUTCOME] = F[fm.OUTCOME].astype(float).values
assert D["split"].eq("development").all() and len(D) == 28093
y = fm.flags(D).to_numpy()
assert int(y.sum()) == 218 and D["cik"].nunique() == 6262


def substitute(X):
    """Interest paid in place of a missing interest expense (holdout_posthoc_h_interest.py, as published)."""
    ic = pd.to_numeric(X["item_intexp"], errors="coerce")
    paid = pd.to_numeric(X["item_intpaid"], errors="coerce")
    sub = ic.isna() & paid.notna()
    ebit = pd.to_numeric(X["item_ebit"], errors="coerce")
    bottom = ic.fillna(paid)
    den = (bottom + ebit.abs()).where(bottom >= 0)
    X2 = X.copy()
    X2.loc[sub, "int_cover"] = ebit.div(den.where(den > 0))[sub]
    return X2, sub.to_numpy()


def accuracy_ratio(risk, flag):
    return 2 * fm.auc(risk, flag) - 1


D2, sub = substitute(D)
assert int(sub.sum()) == 1086, "the 1,086 development firm-years of Internet Appendix IA.N"

# ---- the parts of fit_model.left_out() -------------------------------------------------------------------------------------
ciks = pd.Series(D["cik"].unique())
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
fold = D["cik"].map(pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())).to_numpy()

p_pub = np.full(len(D), np.nan)
p_same = np.full(len(D), np.nan)
for f in range(fm.FOLDS):
    tr, te = fold != f, fold == f
    tables, params, _, _ = fm.learn(D[tr], INPUTS)
    p_pub[te] = fm.p_of(fm.score(D[te], tables, params)[0])
    p_same[te] = fm.p_of(fm.score(D2[te], tables, params)[0])
assert np.allclose(p_pub, fm.left_out(D, INPUTS).to_numpy(), rtol=0, atol=1e-12), "the published cross-validated scores"
p_refit = fm.left_out(D2, INPUTS).to_numpy()
ar_pub, ar_same, ar_refit = (accuracy_ratio(p, y) for p in (p_pub, p_same, p_refit))
assert round(ar_pub, 3) == 0.745

# ---- resamples of development registrants, scores fixed ---------------------------------------------------------------------
codes, uniq = pd.factorize(D["cik"])
rows_of = [np.flatnonzero(codes == g) for g in range(uniq.size)]
rng = np.random.default_rng(SEED)
B = np.empty((REPS, 3))
for b in range(REPS):
    i = np.concatenate([rows_of[g] for g in rng.integers(0, uniq.size, uniq.size)])
    B[b] = [accuracy_ratio(p[i], y[i]) for p in (p_pub, p_same, p_refit)]

out = []


def put(result, estimate, draws=None):
    row = {"result": result, "estimate": estimate}
    if draws is not None:
        row.update(low=np.percentile(draws, 2.5), high=np.percentile(draws, 97.5), se=draws.std(ddof=1), resamples=draws.size)
    out.append(row)
    print(f"{result:110} {estimate:.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f}, se {row['se']:.4f})" if draws is not None else ""))


put("development firm-years", len(D))
put("development default firm-years", int(y.sum()))
put("development firm-years whose interest cover the substitution changes", int(sub.sum()))
put("development default firm-years among them", int(y[sub].sum()))
put("cross-validated development accuracy ratio, as published", ar_pub, B[:, 0])
put("cross-validated development accuracy ratio, interest paid substituted, the same five fits", ar_same, B[:, 1])
put("cross-validated development accuracy ratio, interest paid substituted, the five fits learned on substituted rows", ar_refit, B[:, 2])
put("substituted (same fits) minus published, paired", ar_same - ar_pub, B[:, 1] - B[:, 0])
put("substituted (fits learned on substituted rows) minus published, paired", ar_refit - ar_pub, B[:, 2] - B[:, 0])
assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"
pd.DataFrame(out).to_csv(os.path.join(HERE, "interest_paid_dev.csv"), index=False)
print("wrote interest_paid_dev.csv")
