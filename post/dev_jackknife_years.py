"""Post hoc, development firm-years only: a leave-one-year-out jackknife of the cross-validated development accuracy
ratio, with the whole pipeline refitted, as a check on the year component of the interval for the fall of the fitting
procedure (Section 7.1 and Internet Appendix IA.E.1), beside the crossed bootstrap.

No holdout flag and no gap flag is read: as in dev_refit_years.py, the ratios file is read without its flag column, the
flags are read in a second call restricted to development rows, the script stops if any flag read belongs to another
split, and every flag that is used passes through fit_model.flags(). Only development rows are kept. Nothing in test/ is
run or imported.

    python dev_jackknife_years.py      writes dev_jackknife_years.csv

For each development year g of 2012 to 2018, the firm-years of g are dropped and the five cross-validated fits are
refitted on the other six years, with every registrant kept in the fold that Section 4.2 assigned it (the folds of the
full development sample, so that only the years change). The jackknife standard error over the G = 7 years is
sqrt((G - 1)/G * sum_g (theta_(g) - theta_bar)^2), the cluster jackknife with years as clusters.
"""
import importlib.util
import os

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

HERE = os.path.dirname(os.path.abspath(__file__))
INPUTS = ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
PATH = os.path.join(HERE, "..", "ratios", "ratios.parquet")
assert os.sep + "test" + os.sep not in os.path.realpath(PATH), "opens nothing in test/"


def load_module(name, path):
    assert os.sep + "test" + os.sep not in os.path.realpath(path), "imports nothing from test/"
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))

R = pd.read_parquet(PATH, columns=[c for c in pq.read_schema(PATH).names if c != fm.OUTCOME])
assert fm.OUTCOME not in R.columns
F = pd.read_parquet(PATH, columns=["cik", "period_end", "split", fm.OUTCOME], filters=[("split", "==", "development")])
assert F["split"].eq("development").all(), "a flag outside the development years was read"
dev = R["split"].eq("development").to_numpy()
assert (F["cik"].values == R.loc[dev, "cik"].values).all() and (F["period_end"].values == R.loc[dev, "period_end"].values).all()
D = R[dev].reset_index(drop=True)
del R
D[fm.OUTCOME] = F[fm.OUTCOME].astype(float).values
D["obs_year"] = pd.to_numeric(D["obs_year"])
assert D["split"].eq("development").all() and len(D) == 28093
y = fm.flags(D).to_numpy()
assert int(y.sum()) == 218
YEARS = list(range(2012, 2019))

ciks = pd.Series(D["cik"].unique())                                      # the folds of Section 4.2, as fit_model.left_out draws them
order = np.random.default_rng(fm.FOLD_SEED).permutation(len(ciks))
FOLD_OF = pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


def cv_ar(rows):
    fold = rows["cik"].map(FOLD_OF)
    out = pd.Series(np.nan, index=rows.index)
    for f in range(fm.FOLDS):
        tr, te = rows[fold != f], rows[fold == f]
        tables, params, _, _ = fm.learn(tr, INPUTS)
        z, _ = fm.score(te, tables, params)
        out[te.index] = fm.p_of(z)
    return accuracy_ratio(out.to_numpy(), fm.flags(rows).to_numpy())


if __name__ == "__main__":
    full = cv_ar(D)
    assert abs(full - 0.7445032295223599) < 1e-9, "the cross-validated accuracy ratio differs from the paper's 0.745"
    out = [{"result": "cross-validated development accuracy ratio, all seven years", "estimate": full}]
    theta = []
    for g in YEARS:
        rows = D[D["obs_year"] != g].reset_index(drop=True)
        a = cv_ar(rows)
        theta.append(a)
        out.append({"result": f"cross-validated development accuracy ratio without {g}, pipeline refitted",
                    "estimate": a, "note": f"{int(fm.flags(rows).sum())} default firm-years"})
        print(f"without {g}: {a:.4f}", flush=True)
    th = np.array(theta)
    G = len(YEARS)
    se = float(np.sqrt((G - 1) / G * ((th - th.mean()) ** 2).sum()))
    out.append({"result": "jackknife standard error over the seven development years, pipeline refitted", "estimate": se})
    out.append({"result": "jackknife variance over the seven development years", "estimate": se ** 2})
    out.append({"result": "lowest and highest accuracy ratio with one year left out", "estimate": th.min(), "note": f"{th.max():.6f}"})
    out.append({"result": "highest accuracy ratio with one year left out", "estimate": th.max()})
    pd.DataFrame(out).to_csv(os.path.join(HERE, "dev_jackknife_years.csv"), index=False)
    print(f"jackknife se {se:.5f}; wrote dev_jackknife_years.csv")
