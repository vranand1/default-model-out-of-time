"""Post hoc, on development firm-years only: the development logit refitted on cross-fitted transforms, asked for by a
journal referee who noted that the coefficients of Table 3 multiply transforms estimated on the same 218 default flags
(an in-sample target encoding), whereas the holdout logit of Table IA.N2 multiplies transforms estimated on other
firm-years. The cross-fitted fit is the like-for-like development comparator of that holdout logit.

    python crossfit_dev.py        writes crossfit_dev.csv (under a minute)

Cross-fitting: the five parts of fit_model.left_out() are kept. For each part, the transform tables are estimated on the
other four parts and applied to that part's firm-years, so that no firm-year's transform value uses its own registrant's
flags. One logit is then fitted, by maximum likelihood with standard errors clustered by registrant, to the pooled
out-of-part transform values of all 28,093 development firm-years. The in-sample fit of Table 3 is refitted beside it as a
check. No holdout or gap row is kept; the comparison with the holdout coefficients that this fit would allow would need
the holdout outcomes again and is not made here (Table IA.C1).

What it reads: ratios/ratios.parquet without its flag column, then the flags in a second call restricted to development
rows (as interest_paid_dev.py does); the script stops if a flag outside the development years is read, and every flag
used passes through fit_model.flags(). Nothing in test/ is run, imported or opened.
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


def load_module(name, path):
    assert not os.path.realpath(path).startswith(TEST), "opens nothing in test/"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


assert not os.path.realpath(PATH).startswith(TEST), "opens nothing in test/"
fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))

# ---- development rows only; flags read in a call that returns development rows alone --------------------------------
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
y = fm.flags(D)
assert int(y.sum()) == 218 and D["cik"].nunique() == 6262

# ---- the in-sample fit of Table 3, as a check ---------------------------------------------------------------------------
_, p_in, cov_in, _ = fm.learn(D, INPUTS)
assert round(float(p_in["int_cover"]), 3) == 0.449 and round(float(p_in["leverage_xl"]), 3) == 0.669, "the fit of Table 3"

# ---- cross-fitted transforms over the five parts of fit_model.left_out() ------------------------------------------------
ciks = pd.Series(D["cik"].unique())
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
fold = D["cik"].map(pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())).to_numpy()
T = pd.DataFrame(np.nan, index=D.index, columns=INPUTS)
for f in range(fm.FOLDS):
    tr, te = fold != f, fold == f
    tables, _, _, _ = fm.learn(D[tr], INPUTS)
    for k in INPUTS:
        T.loc[te, k] = fm.apply_transform(tables[k], D.loc[te, k]).to_numpy()
assert not T.isna().any().any()
p_cf, cov_cf = fm.fit_logit(T, y, D["cik"])

out = []
for k in ["const"] + INPUTS:
    se_in, se_cf = float(np.sqrt(cov_in.loc[k, k])), float(np.sqrt(cov_cf.loc[k, k]))
    out.append({"term": k, "in_sample": float(p_in[k]), "in_sample_se": se_in, "cross_fitted": float(p_cf[k]),
                "cross_fitted_se": se_cf, "cross_fitted_minus_in_sample": float(p_cf[k] - p_in[k]),
                "ratio": float(p_cf[k] / p_in[k]) if k != "const" else np.nan})
    print(f"{k:12s} in-sample {p_in[k]: .3f} ({se_in:.3f})   cross-fitted {p_cf[k]: .3f} ({se_cf:.3f})")
assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"
pd.DataFrame(out).to_csv(os.path.join(HERE, "crossfit_dev.csv"), index=False)
print("wrote crossfit_dev.csv")
