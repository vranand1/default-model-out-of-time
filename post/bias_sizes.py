"""Post-hoc sizes, on development firm-years only, of three biases that Table 12 of the paper signs but does not size.
Asked for by a tenth referee. No holdout flag and no gap flag is read: every flag passes through fit_model.flags(),
which stops the script if a row other than a development row reaches it, and the holdout and gap rows are dropped
before any step. Nothing in test/ is run or imported. Each figure is a proxy measured inside 2012 to 2018 for a bias
of the holdout comparison, not a measurement of that bias.

    python bias_sizes.py            writes bias_sizes.csv (several minutes)

1. Pooling. The left-out accuracy ratio pools the scores of five fits, each with its own scale. Beside the pooled
   figure: the mean of the five accuracy ratios computed within each part, over the published assignment (seed 4)
   and ten others (seeds 101 to 110).
2. Training size. Each part scored by a fit on the other four parts (four fifths of the registrants) and by a fit
   on a random four fifths of those registrants (16/25), same parts, same seeds. The paired difference of the two
   pooled accuracy ratios is the cost of the smaller sample at this step; registrants resampled 2,000 times (the
   plan's seed) for the published assignment.
3. Familiarity. In the rolling origins of devside.py (fit on 2012 to o, leave out o + 1, score o + 2 to 2018), the
   scored firm-years split by whether their registrant has a firm-year in the fit years. For each group the out-of-
   time accuracy ratio minus the in-period (left-out) one; the difference between the groups, seen minus unseen, is
   the advantage a fit gains on registrants whose earlier years trained it, net of the groups' populations, which
   the left-out fits score alike because none of them saw the registrant.
"""
import importlib.util
import os

import numpy as np
import pandas as pd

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


out = []


def put(part, result, estimate, draws=None, note=""):
    row = {"part": part, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{part:12} {result:86} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


def paired_boot(cik, fns):
    codes, uniq = pd.factorize(cik)
    G = uniq.size
    rng = np.random.default_rng(SEED)
    B = np.full((REPS, len(fns)), np.nan)
    for b in range(REPS):
        times = np.bincount(rng.integers(0, G, size=G), minlength=G)
        idx = np.repeat(np.arange(codes.size), times[codes])
        B[b] = [f(idx) for f in fns]
    return B


R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
R["pd_left_out"] = S["pd_left_out"].values
D = R[R["split"].eq("development")].reset_index(drop=True)      # every other row is dropped here, before any step
del R, S
assert len(D) == 28093
y_all = fm.flags(D).to_numpy()                                 # refuses any row that is not a development row

# ---- 1 and 2. pooling and training size -------------------------------------------------------------------------------
ciks = pd.Series(D["cik"].unique())
rows = []
for seed in [fm.FOLD_SEED] + list(range(101, 111)):
    order = np.random.default_rng(seed).permutation(len(ciks))
    fold_of = pd.Series(np.arange(len(ciks)) % fm.FOLDS, index=ciks.iloc[order].to_numpy())
    fold = D["cik"].map(fold_of).to_numpy()
    p45 = np.full(len(D), np.nan)
    p1625 = np.full(len(D), np.nan)
    sub_rng = np.random.default_rng(1000 + seed)
    for f in range(fm.FOLDS):
        tr, te = D[fold != f], D[fold == f]
        tables, params, _, _ = fm.learn(tr, INPUTS)
        z, _ = fm.score(te, tables, params)
        p45[te.index] = fm.p_of(z)
        tr_ciks = tr["cik"].unique()
        keep = sub_rng.permutation(tr_ciks.size)[: int(round(0.8 * tr_ciks.size))]
        tr_small = tr[tr["cik"].isin(tr_ciks[keep])]
        tables, params, _, _ = fm.learn(tr_small, INPUTS)
        z, _ = fm.score(te, tables, params)
        p1625[te.index] = fm.p_of(z)
    per_fold = [accuracy_ratio(p45[fold == f], y_all[fold == f]) for f in range(fm.FOLDS)]
    rows.append(dict(seed=seed, pooled=accuracy_ratio(p45, y_all), fold_mean=float(np.mean(per_fold)),
                     pooled_1625=accuracy_ratio(p1625, y_all)))
    print(rows[-1], flush=True)
    if seed == fm.FOLD_SEED:
        pub = dict(p45=p45, p1625=p1625, fold=fold)
T = pd.DataFrame(rows)
assert abs(T.loc[0, "pooled"] - accuracy_ratio(D["pd_left_out"].to_numpy(), y_all)) < 1e-9, "the published assignment is not reproduced"

put("pooling", "pooled left-out accuracy ratio, published assignment", T.loc[0, "pooled"])
put("pooling", "mean of the five within-part accuracy ratios, published assignment", T.loc[0, "fold_mean"])
put("pooling", "pooled minus within-part mean, published assignment", T.loc[0, "pooled"] - T.loc[0, "fold_mean"])
d = T["pooled"] - T["fold_mean"]
put("pooling", "pooled minus within-part mean over 11 assignments: mean", d.mean())
put("pooling", "pooled minus within-part mean over 11 assignments: lowest", d.min())
put("pooling", "pooled minus within-part mean over 11 assignments: highest", d.max())

put("size", "pooled accuracy ratio, fits on 4/5 of registrants, published assignment", T.loc[0, "pooled"])
put("size", "pooled accuracy ratio, fits on 16/25 of registrants, published assignment", T.loc[0, "pooled_1625"])
B = paired_boot(D["cik"], [lambda i: accuracy_ratio(pub["p45"][i], y_all[i]) - accuracy_ratio(pub["p1625"][i], y_all[i])])
put("size", "4/5 minus 16/25, published assignment (paired)", T.loc[0, "pooled"] - T.loc[0, "pooled_1625"], B[:, 0])
s = T["pooled"] - T["pooled_1625"]
put("size", "4/5 minus 16/25 over 11 assignments: mean", s.mean())
put("size", "4/5 minus 16/25 over 11 assignments: standard deviation", s.std(ddof=1))
put("size", "4/5 minus 16/25 over 11 assignments: lowest", s.min())
put("size", "4/5 minus 16/25 over 11 assignments: highest", s.max())

# ---- 3. familiarity in the rolling origins ---------------------------------------------------------------------------
for o in (2013, 2014, 2015, 2016):
    fit_rows = D[D["obs_year"].between(2012, o)].reset_index(drop=True)
    ev = D["obs_year"].between(o + 2, 2018).to_numpy()
    E = D[ev].reset_index(drop=True)
    tables, params, _, _ = fm.learn(fit_rows, INPUTS)
    z, _ = fm.score(E, tables, params)
    p_oot = fm.p_of(z)
    p_in, y = E["pd_left_out"].to_numpy(), y_all[ev]
    seen = E["cik"].isin(set(fit_rows["cik"])).to_numpy()
    lab = f"origin {o}"
    put("familiar", f"{lab}: scored firm-years from registrants seen in the fit (share)", seen.mean(),
        note=f"{int(seen.sum())} of {seen.size}; default firm-years {int(y[seen].sum())} seen, {int(y[~seen].sum())} unseen")

    def gap(i, grp):
        j = i[grp[i]]
        return accuracy_ratio(p_oot[j], y[j]) - accuracy_ratio(p_in[j], y[j])

    full = np.arange(len(E))
    B = paired_boot(E["cik"], [lambda i: gap(i, seen), lambda i: gap(i, ~seen), lambda i: gap(i, seen) - gap(i, ~seen)])
    put("familiar", f"{lab}: out of time minus in period, seen registrants", gap(full, seen), B[:, 0])
    put("familiar", f"{lab}: out of time minus in period, unseen registrants", gap(full, ~seen), B[:, 1])
    put("familiar", f"{lab}: seen minus unseen (familiarity, net of population)", gap(full, seen) - gap(full, ~seen), B[:, 2])

pd.DataFrame(out).to_csv(os.path.join(HERE, "bias_sizes.csv"), index=False)
print("wrote bias_sizes.csv")
