"""Post hoc: the fall and its two terms, equation (9) of the paper, repeated inside the development years. Asked for by
a sixteenth referee. No holdout flag and no gap flag is read: every flag passes through fit_model.flags(), which stops
the script if a row other than a development row reaches it, and the ratios file is read with a filter that
returns development rows only, so no holdout or gap row is ever loaded.
Nothing in test/ is run or imported.

    python devside_gap_terms.py     writes devside_gap_terms.csv (several minutes)

For each origin o in 2013 to 2016 the development years are split as the paper splits its two periods:
    origin years   2012 to o        (the analogue of the development years)
    skipped year   o + 1            (the analogue of 2019, used for nothing)
    later years    o + 2 to 2018    (the analogue of the holdout years)
and three accuracy ratios are computed, each with the published inputs and the whole pipeline (tables and logit):
    AR(cv_O; O)  the origin years, each scored by a fit on the other four of five parts of origin registrants
                 (the analogue of 0.745);
    AR(f_O; L)   the later years, scored by one fit on all origin firm-years (the analogue of the frozen fit's 0.654);
    AR(cv_L; L)  the later years, each scored by a fit on the other four of five parts of the registrants of the
                 later years alone (the analogue of the in-period holdout fits, 0.657).
The parts are dealt as fit_model.left_out deals them (seed 4). Then, as in equation (9),
    fall Gamma_o = AR(cv_O; O) - AR(f_O; L),  population term Pi_o = AR(cv_O; O) - AR(cv_L; L),
    re-estimation gain G_o = AR(cv_L; L) - AR(f_O; L),  so Gamma_o = Pi_o + G_o.
Intervals: 2,000 resamples of the registrants with a firm-year in the origin or the later years, drawn together so
that the terms are paired, each bringing all its firm-years, with the fits held fixed (the plan's seed), as for the
headline paired interval of the paper. The scoring horizon is 2 to 2018 - o years after the last origin year.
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


def put(origin, result, estimate, draws=None, note=""):
    row = {"origin": origin, "result": result, "estimate": estimate, "note": note}
    if draws is not None:
        v = np.asarray(draws, float)
        v = v[~np.isnan(v)]
        row.update(low=np.percentile(v, 2.5), high=np.percentile(v, 97.5), se=v.std(ddof=1), resamples=v.size)
    out.append(row)
    print(f"{origin:6} {result:70} {estimate:10.4f}" + (f"  ({row['low']:.4f} to {row['high']:.4f})" if draws is not None else ""), flush=True)


D = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"),
                    filters=[("split", "==", "development")]).reset_index(drop=True)   # only development rows are read
assert len(D) == 28093
D["obs_year"] = pd.to_numeric(D["obs_year"])
y_all = fm.flags(D).to_numpy()                                 # refuses any row that is not a development row

for o in (2013, 2014, 2015, 2016):
    io = D["obs_year"].between(2012, o).to_numpy()
    il = D["obs_year"].between(o + 2, 2018).to_numpy()
    O, L = D[io].reset_index(drop=True), D[il].reset_index(drop=True)
    yO, yL = y_all[io], y_all[il]
    tables, params, _, _ = fm.learn(O, INPUTS)                 # the analogue of the frozen fit
    z, _ = fm.score(L, tables, params)
    p_oot = np.asarray(fm.p_of(z), float)
    p_cvO = fm.left_out(O, INPUTS).to_numpy()                  # the analogue of 0.745
    p_cvL = fm.left_out(L, INPUTS).to_numpy()                  # the analogue of the in-period holdout fits
    lab = f"{o}"
    put(lab, "origin years", 0, note=f"2012 to {o}")
    put(lab, "later years", 0, note=f"{o + 2} to 2018")
    put(lab, "origin firm-years", len(O), note=f"{int(yO.sum())} default firm-years")
    put(lab, "origin default firm-years", int(yO.sum()))
    put(lab, "later firm-years", len(L), note=f"{int(yL.sum())} default firm-years")
    put(lab, "later default firm-years", int(yL.sum()))
    ciks = pd.Index(pd.unique(np.r_[O["cik"].to_numpy(), L["cik"].to_numpy()]))
    cO, cL = ciks.get_indexer(O["cik"]), ciks.get_indexer(L["cik"])
    G = ciks.size
    put(lab, "registrants with a firm-year in the origin or later years", G)
    rng = np.random.default_rng(SEED)
    B = np.full((REPS, 3), np.nan)
    for b in range(REPS):
        times = np.bincount(rng.integers(0, G, size=G), minlength=G)
        i = np.repeat(np.arange(cO.size), times[cO])
        j = np.repeat(np.arange(cL.size), times[cL])
        B[b] = accuracy_ratio(p_cvO[i], yO[i]), accuracy_ratio(p_oot[j], yL[j]), accuracy_ratio(p_cvL[j], yL[j])
    a_cvO, a_oot, a_cvL = accuracy_ratio(p_cvO, yO), accuracy_ratio(p_oot, yL), accuracy_ratio(p_cvL, yL)
    put(lab, "AR(cv_O; O): origin years, left-out fits on origin registrants", a_cvO, B[:, 0])
    put(lab, "AR(f_O; L): later years, one fit on all origin firm-years", a_oot, B[:, 1])
    put(lab, "AR(cv_L; L): later years, left-out fits on the later years alone", a_cvL, B[:, 2])
    put(lab, "fall: AR(cv_O; O) - AR(f_O; L)", a_cvO - a_oot, B[:, 0] - B[:, 1])
    put(lab, "population term: AR(cv_O; O) - AR(cv_L; L)", a_cvO - a_cvL, B[:, 0] - B[:, 2])
    put(lab, "re-estimation gain: AR(cv_L; L) - AR(f_O; L)", a_cvL - a_oot, B[:, 2] - B[:, 1])

pd.DataFrame(out).to_csv(os.path.join(HERE, "devside_gap_terms.csv"), index=False)
print("wrote devside_gap_terms.csv")
