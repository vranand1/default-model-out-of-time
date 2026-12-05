"""Act 4: transforms, a logit and a benchmark, on the Act 3 ratios.

    cd model && python fit_model.py
    (or: ... fit_model.py PATH/TO/ratios.parquet PATH/TO/naive_ratios.parquet, if Act 3 wrote them elsewhere)

Reads   ../ratios/ratios.parquet         the Act 3 as-of sample: line items (item_*), ratios after the cut-offs, split
        ../ratios/naive_ratios.parquet   the same for the naive sample (for Act 5)
        ../panel/data/panel.parquet      only the cover-page columns (public float, shares outstanding), and only if
                                         ratios.parquet does not already carry them
Writes  scored.parquet, scored_naive.parquet, transforms.csv, coefficients.csv, order_test.csv, sorting.csv,
        fig_transforms.png

The CONFIG at the top holds the four decisions of lesson section 4.10. The four functions marked CORE are
fit_transform, apply_transform, fit_logit and benchmark (lesson section 4.14, Part B). Everything below
"# ---- plumbing" loads, loops, prints and writes.

The seal (lesson sections 3.6 and 4.6). The default flag is read for development rows only. On loading, the flag
of every gap and test row is removed from memory before anything else runs, so no table, coefficient, printout or
choice can depend on it. Gap and test rows are scored from their ratios alone and written to scored.parquet with an
empty flag; Act 5 joins their flags from ../ratios/ratios.parquet. OPEN_TEST_FLAGS stays False until Act 5.
"""
import numpy as np
import pandas as pd

# ---- decisions (lesson section 4.10) ---------------------------------------------------------------------------
CONFIG = {
    # Decision 1: the inputs. All seven Act 3 ratios enter (218 flagged rows / 8 coefficients = 27 per coefficient).
    "inputs": ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "neg_equity", "ni_change"],
    #   Rule fixed before the first run: if a coefficient of either member of an overlapping pair is not above
    #   zero, drop the first-named member and refit once. neg_equity duplicates leverage_xl above 1 (3,061 of
    #   3,229 rows); ebitda_debt shares operating profit with int_cover and is missing in 55% of rows.
    "if_not_positive_drop": {"neg_equity": "leverage_xl", "ebitda_debt": "int_cover"},
    # Decision 2: the transform. Five groups of equal size (fewer for a ratio with fewer distinct values), 200 prior
    #   rows, and a missing value gets the missing group's value, or 0.0 (average risk) where the development rows
    #   had no missing group (apply_transform).
    "groups": 5,
    "prior_rows": 200,
    "missing_unseen": 0.0,
    # Decision 3: the fit. Maximum likelihood; standard errors clustered by registrant (cik), the unit treated
    #   as independent.
    "cluster": "cik",
    # Decision 4: the benchmark, fixed before the first run. Altman's Z'' (book equity, no revenue, no market value)
    #   with the published coefficients unchanged; the name below is printed in the post.
    "benchmark": "Altman Z\u2033 (book-equity form, published coefficients)",
    "benchmark_form": "Z''",
}

# Published coefficients (Altman 1968; Altman 2000 prints all three forms). Never edited: the script stops if they are.
ALTMAN = {
    "Z":   {"x1": 1.2,   "x2": 1.4,   "x3": 3.3,   "x4": 0.6,   "x5": 1.0,   "x4_top": "market value"},
    "Z'":  {"x1": 0.717, "x2": 0.847, "x3": 3.107, "x4": 0.420, "x5": 0.998, "x4_top": "book equity"},
    "Z''": {"x1": 6.56,  "x2": 3.26,  "x3": 6.72,  "x4": 1.05,  "x5": 0.0,   "x4_top": "book equity"},
}
_ALTMAN_FINGERPRINT = (1.2, 1.4, 3.3, 0.6, 1.0, 0.717, 0.847, 3.107, 0.42, 0.998, 6.56, 3.26, 6.72, 1.05, 0.0)
OPEN_TEST_FLAGS = False        # the seal: True only in Act 5
FOLDS, FOLD_SEED = 5, 4        # left-out scoring: registrants dealt into five parts in a fixed random order


# ---- CORE 1 (lesson 4.5, 4.9, P3, P4): the table of one ratio ------------------------------------------------
def _logodds(p):
    return np.log(p / (1.0 - p))


def fit_transform(x: pd.Series, y: pd.Series, groups: int, prior_rows: float) -> pd.DataFrame:
    """The transform table of one ratio, learned from the rows it receives (development rows only).

    Returns columns low, high, rows, flagged, value: one row per group from the lowest values to the highest, then
    the missing group (empty low and high), present only if some received row has the ratio missing.
      groups     equal-count groups by pd.qcut(..., duplicates="drop"), so groups whose edges coincide merge
                 (lesson 4.5, "many rows share one value"); a ratio with no more distinct values than `groups`
                 gets one group per value (an indicator: two groups)
      low, high  the smallest and largest received value in the group (apply_transform cuts halfway between)
      value      ln odds(shrunk rate) - ln odds(base rate), shrunk rate = (flagged + m * base) / (rows + m)
                 with m = prior_rows and base = the flagged share of the rows received (never typed in)
    With prior_rows = 0 a group with no flagged row (or no unflagged row) has no finite value: the script stops.
    """
    x = pd.to_numeric(x, errors="coerce").astype(float)
    y = pd.Series(np.asarray(y, dtype=float), index=x.index)
    if len(x) == 0 or y.isna().any():
        raise SystemExit("fit_transform needs rows and a flag on every row it receives.")
    base = y.mean()
    if not 0.0 < base < 1.0:
        raise SystemExit(f"fit_transform: the base rate is {base}; it must lie strictly between 0 and 1.")
    ok = x.notna()
    xo, yo = x[ok], y[ok]
    if xo.nunique() <= groups:
        g = xo.rank(method="dense").astype(int) - 1                  # one group per distinct value
    else:
        g = pd.qcut(xo, groups, labels=False, duplicates="drop")      # right-closed, equal count; ties merge
    t = (pd.DataFrame({"x": xo, "y": yo, "g": g}).groupby("g", sort=True)
           .agg(low=("x", "min"), high=("x", "max"), rows=("y", "size"), flagged=("y", "sum"))
           .reset_index(drop=True))
    if (~ok).any():
        t = pd.concat([t, pd.DataFrame({"low": [np.nan], "high": [np.nan], "rows": [int((~ok).sum())],
                                        "flagged": [float(y[~ok].sum())]})], ignore_index=True)
    m = float(prior_rows)
    rate = (t["flagged"] + m * base) / (t["rows"] + m)
    if not ((rate > 0) & (rate < 1)).all():
        bad = t.index[~((rate > 0) & (rate < 1))].tolist()
        raise SystemExit(f"fit_transform: group(s) {bad} have no finite value with prior_rows = {prior_rows} "
                         "(a group with no flagged row, or no unflagged row). Use prior rows above 0 or fewer groups.")
    t["value"] = _logodds(rate) - _logodds(base)
    t["rows"] = t["rows"].astype(int)
    t["flagged"] = t["flagged"].astype(int)
    return t[["low", "high", "rows", "flagged", "value"]]


# ---- CORE 2 (lesson 4.5, P7): any value to its group's value -----------------------------------------------------
def apply_transform(table: pd.DataFrame, x: pd.Series) -> pd.Series:
    """Give each value of the ratio its group's transform value, for rows of any split.

    Cuts lie halfway between one group's highest development value and the next group's lowest; a value equal to
    a cut goes to the lower group (right-closed, as pd.qcut); values beyond the ends get the end groups' values;
    a missing value gets the missing group's value, or CONFIG["missing_unseen"] (0.0, average risk) when the table
    has no missing group. The output never holds an empty value.
    """
    grp = table[table["low"].notna()]
    vals = grp["value"].to_numpy(float)
    cuts = (grp["high"].to_numpy(float)[:-1] + grp["low"].to_numpy(float)[1:]) / 2
    miss = table.loc[table["low"].isna(), "value"]
    miss_val = float(miss.iloc[0]) if len(miss) else float(CONFIG["missing_unseen"])
    xv = pd.to_numeric(x, errors="coerce").to_numpy(float)
    idx = np.searchsorted(cuts, xv, side="left")
    out = np.where(np.isnan(xv), miss_val, vals[np.clip(idx, 0, len(vals) - 1)])
    return pd.Series(out, index=x.index, name=getattr(x, "name", None))


# ---- CORE 3 (lesson 4.7, P1, P2, P5): maximum likelihood with clustered standard errors -------------------------
def fit_logit(T: pd.DataFrame, y: pd.Series, cik: pd.Series):
    """Logit of the flag on the transformed inputs, development rows only.

    Returns (params, cov): coefficients with "const" first, and their covariance matrix clustered by registrant
    (Liang and Zeger 1986; statsmodels applies the small-sample factor G/(G-1) * (N-1)/(N-K)). Clustering changes
    the standard errors, never the coefficients.
    """
    import statsmodels.api as sm
    X = sm.add_constant(T.astype(float), has_constant="add")
    codes = pd.factorize(cik)[0]
    res = sm.Logit(np.asarray(y, dtype=float), X).fit(disp=0, maxiter=200, cov_type="cluster",
                                                      cov_kwds={"groups": codes})
    if not res.mle_retvals.get("converged", True):
        raise SystemExit("fit_logit: maximum likelihood did not converge.")
    return res.params, res.cov_params()


# ---- CORE 4 (lesson 4.9, 4.10, P6): the benchmark, published coefficients -----------------------------------------
def benchmark(items: pd.DataFrame) -> pd.Series:
    """Altman's score in the form fixed in CONFIG, from Act 3 line items under their own names. Higher = safer.

    X1 = (ca - cl) / ta     X2 = re / ta     X3 = ebit / ta     X4 = eq / tl  (Z: public float / tl)     X5 = rev / ta
    Substitutions, stated in the post: operating profit (ebit, with Act 3's pre-tax-plus-interest fallback) for
    Altman's earnings before interest and taxes; for Z only, the public float for the market value of all shares.
    Operating lease liabilities are taken out of ta, tl and cl as in Act 3 Decision 4 (the coefficients were
    estimated on balance sheets without them; development rows hold none, so they are unchanged).
    Empty where an item it needs is empty or where ta or tl is not above zero: such a row has no score, and the
    model is compared with the benchmark only on rows that have one.
    """
    form = CONFIG["benchmark_form"]
    c = ALTMAN[form]
    col = lambda n: pd.to_numeric(items[n], errors="coerce").astype(float) if n in items.columns \
        else pd.Series(np.nan, index=items.index)
    oll, oll_cur = col("oll").fillna(0.0), col("oll_cur").fillna(0.0)
    ta, tl, cl = col("ta") - oll, col("tl") - oll, col("cl") - oll_cur
    ta, tl = ta.where(ta > 0), tl.where(tl > 0)
    x1 = (col("ca") - cl) / ta
    x2 = col("re") / ta
    x3 = col("ebit") / ta
    x4 = (col("eq") if c["x4_top"] == "book equity" else col("public_float")) / tl
    z = c["x1"] * x1 + c["x2"] * x2 + c["x3"] * x3 + c["x4"] * x4
    if c["x5"]:
        z = z + c["x5"] * (col("rev") / ta)
    return z.replace([np.inf, -np.inf], np.nan).rename("benchmark")


# ---- plumbing ----------------------------------------------------------------------------------------------------
OUTCOME = "default_flag"
ITEMS = ["ta", "tl", "eq", "ni", "ebit", "da", "intexp", "debt", "oll", "oll_cur", "ca", "cl", "cash", "re", "rev"]


class SealBroken(SystemExit):
    pass


def check_config():
    flat = tuple(float(ALTMAN[f][k]) for f in ("Z", "Z'", "Z''") for k in ("x1", "x2", "x3", "x4", "x5"))
    if flat != _ALTMAN_FINGERPRINT:
        raise SystemExit("The published Altman coefficients have been edited. The benchmark may not be refitted or changed.")
    if CONFIG["benchmark_form"] not in ALTMAN:
        raise SystemExit("CONFIG['benchmark_form'] must be one of Z, Z', Z''.")
    if OPEN_TEST_FLAGS:
        raise SealBroken("OPEN_TEST_FLAGS is True. The test years are opened in Act 5, not in this script.")
    if not (isinstance(CONFIG["groups"], int) and CONFIG["groups"] >= 2):
        raise SystemExit("CONFIG['groups'] must be a whole number of at least 2.")
    if CONFIG["prior_rows"] < 0:
        raise SystemExit("CONFIG['prior_rows'] cannot be negative.")
    if len(set(CONFIG["inputs"])) != len(CONFIG["inputs"]) or not CONFIG["inputs"]:
        raise SystemExit("CONFIG['inputs'] must name each input once.")


def load(path, panel_path=None):
    """Read an Act 3 output and seal it: the flag survives only on development rows."""
    df = pd.read_parquet(path).reset_index(drop=True)
    need = ["cik", "period_end", "split", OUTCOME] + list(CONFIG["inputs"])
    lost = [c for c in need if c not in df.columns]
    if lost:
        raise SystemExit(f"{path} lacks these columns: {', '.join(lost)}. Run Act 3's build_ratios.py first.")
    if not set(df["split"].unique()) <= {"development", "gap", "test"}:
        raise SystemExit("split must hold only development, gap and test.")
    dev = df["split"].eq("development")
    df[OUTCOME] = df[OUTCOME].astype(float).where(dev)          # THE SEAL: gap and test flags leave memory here
    for c in ("public_float", "shares_outstanding"):
        if c not in df.columns:
            df[c] = np.nan
    if panel_path is not None and df["public_float"].isna().all():
        df = _cover_page(df, panel_path)
    return df


def _cover_page(df, panel_path):
    """Public float and shares outstanding from the panel's cover-page columns, if it has them (only Z uses them)."""
    try:
        import pyarrow.parquet as pq
        names = set(pq.read_schema(panel_path).names)
        pick = {"public_float": ["EntityPublicFloat", "dei:EntityPublicFloat", "public_float"],
                "shares_outstanding": ["EntityCommonStockSharesOutstanding", "dei:EntityCommonStockSharesOutstanding",
                                       "shares_outstanding"]}
        cols = {k: next((t for t in v if t in names), None) for k, v in pick.items()}
        use = [t for t in cols.values() if t]
        if not use:
            return df
        p = pd.read_parquet(panel_path, columns=["cik", "period_end"] + use).drop_duplicates(["cik", "period_end"])
        p = p.rename(columns={v: k for k, v in cols.items() if v})
        df = df.drop(columns=[k for k, v in cols.items() if v]).merge(p, on=["cik", "period_end"], how="left")
        for c in ("public_float", "shares_outstanding"):
            if c not in df.columns:
                df[c] = np.nan
    except Exception as e:                                       # the chosen form (Z'') does not need them
        print(f"(cover page not read: {e})")
    return df


def flags(rows):
    """The only way the script reads the flag: refuses any row that is not a development row."""
    if not rows["split"].eq("development").all():
        raise SealBroken("A gap or test row reached a step that reads the default flag. Nothing was printed.")
    y = rows[OUTCOME]
    if y.isna().any():
        raise SystemExit("A development row has no default flag.")
    return y.astype(float)


def items_of(df):
    out = pd.DataFrame(index=df.index)
    for n in ITEMS:
        out[n] = df[f"item_{n}"] if f"item_{n}" in df.columns else (df[n] if n in df.columns else np.nan)
    out["public_float"], out["shares_outstanding"] = df["public_float"], df["shares_outstanding"]
    return out


def learn(rows, inputs):
    """Tables and logit from development rows; returns (tables, params, cov, T)."""
    y = flags(rows)
    tables = {k: fit_transform(rows[k], y, CONFIG["groups"], CONFIG["prior_rows"]) for k in inputs}
    T = pd.DataFrame({k: apply_transform(tables[k], rows[k]) for k in inputs}, index=rows.index)
    params, cov = fit_logit(T, y, rows[CONFIG["cluster"]])
    return tables, params, cov, T


def score(rows, tables, params):
    T = pd.DataFrame({k: apply_transform(tables[k], rows[k]) for k in tables}, index=rows.index)
    if T.isna().any().any():
        raise SystemExit("apply_transform returned an empty value: the scoring step needs a value on every row.")
    z = params["const"] + T[list(tables)].to_numpy(float) @ params[list(tables)].to_numpy(float)
    return pd.Series(z, index=rows.index), T


def p_of(z):
    return 1.0 / (1.0 + np.exp(-np.asarray(z, dtype=float)))


def bins_shared(risk, y, bins):
    """Rows and flagged rows per equal-count bin of `risk` (lowest first). Rows with the same score are shared
    evenly across a bin boundary, so the file order of tied rows cannot move a figure."""
    r = np.asarray(risk, float)
    yv = np.asarray(y, float)
    o = np.argsort(r, kind="mergesort")
    r, yv = r[o], yv[o]
    n = len(r)
    _, start, cnt = np.unique(r, return_index=True, return_counts=True)
    f = np.add.reduceat(yv, start)
    end = start + cnt
    edges = np.arange(bins + 1) * n / bins
    out = []
    for k in range(bins):
        ov = np.clip(np.minimum(end, edges[k + 1]) - np.maximum(start, edges[k]), 0, None)
        out.append((k + 1, ov.sum(), (f * ov / cnt).sum()))
    t = pd.DataFrame(out, columns=["tenth" if bins == 10 else "bin", "rows", "flagged"])
    t["per_1000"] = 1000 * t["flagged"] / t["rows"]
    return t


def auc(risk, y):
    """Area under the ROC curve (ties count one half): the chance a flagged row outranks an unflagged one."""
    rk = pd.Series(np.asarray(risk, float)).rank(method="average").to_numpy()
    yv = np.asarray(y, float)
    n1, n0 = yv.sum(), (1 - yv).sum()
    return float((rk[yv == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))


def capture(risk, y):
    t10, t5 = bins_shared(risk, y, 10), bins_shared(risk, y, 5)
    tot = float(np.sum(y))
    return 100 * t10["flagged"].iloc[-1] / tot, 100 * t5["flagged"].iloc[-1] / tot, auc(risk, y)


def left_out(rows, inputs):
    """Every development row scored by a fit (tables and logit) that saw no row of its registrant."""
    ciks = pd.Series(rows["cik"].unique())
    order = np.random.default_rng(FOLD_SEED).permutation(len(ciks))
    fold_of = pd.Series(np.arange(len(ciks)) % FOLDS, index=ciks.iloc[order].to_numpy())
    fold = rows["cik"].map(fold_of)
    out = pd.Series(np.nan, index=rows.index)
    for f in range(FOLDS):
        tr, te = rows[fold != f], rows[fold == f]
        tables, params, _, _ = learn(tr, inputs)
        z, _ = score(te, tables, params)
        out[te.index] = p_of(z)
    return out


def vif(T):
    c = np.corrcoef(T.to_numpy(float), rowvar=False)
    return pd.Series(np.diag(np.linalg.pinv(c)), index=T.columns)


def plain_se(T, y):
    import statsmodels.api as sm
    X = sm.add_constant(T.astype(float), has_constant="add")
    return np.sqrt(np.diag(sm.Logit(np.asarray(y, float), X).fit(disp=0, maxiter=200).cov_params()))


def coef_table(params, cov, T, y):
    se = np.sqrt(np.diag(cov))
    t = pd.DataFrame({"coefficient": params.to_numpy(), "se_clustered": se, "se_plain": plain_se(T, y)},
                     index=params.index)
    t["z"] = t["coefficient"] / t["se_clustered"]
    t["odds_multiplier"] = np.exp(t["coefficient"])
    t["se_ratio_clustered_to_plain"] = t["se_clustered"] / t["se_plain"]
    t["vif"] = pd.concat([pd.Series({"const": np.nan}), vif(T)])
    return t


def figure(tables, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    k = len(tables)
    fig, axes = plt.subplots(1, k, figsize=(2.6 * k, 2.8), sharey=True)
    axes = np.atleast_1d(axes)
    for ax, (name, t) in zip(axes, tables.items()):
        g = t[t["low"].notna()]
        ax.step(range(1, len(g) + 1), g["value"], where="mid", color="#1f4e79")
        ax.plot(range(1, len(g) + 1), g["value"], "o", color="#1f4e79", ms=3)
        if t["low"].isna().any():
            ax.plot([len(g) + 1], t.loc[t["low"].isna(), "value"], "s", color="#b03a2e", ms=4)
        ax.axhline(0, color="grey", lw=0.6)
        ax.set_title(name, fontsize=8)
        ax.set_xlabel("group (square: missing)", fontsize=7)
        ax.tick_params(labelsize=7)
    axes[0].set_ylabel("transform value (log-odds vs base)", fontsize=7)
    fig.tight_layout()
    fig.savefig(path, dpi=160)
    plt.close(fig)


def fit_sample(df, label, verbose=True):
    """The whole design on one sample: returns (scored frame, final inputs, tables, coefficient table, order tables)."""
    dev = df["split"].eq("development")
    D = df[dev]
    y = flags(D)
    inputs = list(CONFIG["inputs"])
    tables, params, cov, T = learn(D, inputs)
    dropped = []
    for drop, partner in CONFIG["if_not_positive_drop"].items():
        if drop in inputs and partner in inputs and (params[drop] <= 0 or params[partner] <= 0):
            inputs.remove(drop)
            dropped.append((drop, partner))
    if dropped:
        tables, params, cov, T = learn(D, inputs)
    p = print if verbose else (lambda *a, **k: None)
    K = len(inputs) + 1
    p(f"\n[{label}] development sample: {len(D):,} rows | {int(y.sum())} flagged ({1000 * y.mean():.2f} per 1,000) | "
      f"{D['cik'].nunique():,} registrants | base log-odds {_logodds(y.mean()):.3f} | "
      f"flagged rows per coefficient {y.sum() / K:.1f} ({K} coefficients)")
    p(f"  gap and test rows: {int((~dev).sum()):,}, scored from their ratios only; flags sealed")
    for d_, q in dropped:
        p(f"  rule applied: '{d_}' dropped because '{d_}' or '{q}' had a coefficient not above zero; refitted")
    p("\ntransforms: value of each group, lowest ratio to highest, then missing (rows / flagged)")
    for k, t in tables.items():
        body = "  ".join(f"{v:+.3f}" for v in t.loc[t["low"].notna(), "value"])
        mtxt = (f" | missing {t.loc[t['low'].isna(), 'value'].iloc[0]:+.3f} ({int(t.loc[t['low'].isna(), 'rows'].iloc[0]):,}"
                f" / {int(t.loc[t['low'].isna(), 'flagged'].iloc[0])})") if t["low"].isna().any() \
            else f" | no missing group: missing gets {CONFIG['missing_unseen']}"
        p(f"  {k:12s} {body}{mtxt}")
    p("\ncorrelation between the transformed inputs (development rows)\n" + T.corr().round(2).to_string())
    ct = coef_table(params, cov, T, y)
    p(f"\nlogit (standard errors clustered by {CONFIG['cluster']}; {D[CONFIG['cluster']].nunique():,} clusters)\n"
      + ct.round(4).to_string())
    bad = [k for k in inputs if params[k] <= 0]
    if bad:
        p(f"  NOTE: coefficient not above zero for {', '.join(bad)}: a warning, not a finding (lesson 4.6)")
    z, _ = score(D, tables, params)
    pin = pd.Series(p_of(z), index=D.index)
    p(f"\nscore equation: predicted flagged rows {pin.sum():.2f} against observed {int(y.sum())}")
    plo = left_out(D, inputs)
    zall, Tall = score(df, tables, params)
    out = df.copy()
    out["score"] = zall
    out["pd"] = p_of(zall)
    out["pd_left_out"] = plo.reindex(df.index)
    for k in inputs:
        out[f"T_{k}"] = Tall[k]
    out["benchmark"] = benchmark(items_of(df))
    ot_in, ot_lo = bins_shared(pin, y, 10), bins_shared(plo[D.index], y, 10)
    p("\norder test, model in-sample: flagged rows per 1,000 in each tenth of development rows, lowest pd first\n  "
      + "  ".join(f"{v:5.1f}" for v in ot_in["per_1000"]))
    p("order test, model left-out (every registrant scored by a fit that never saw it)\n  "
      + "  ".join(f"{v:5.1f}" for v in ot_lo["per_1000"]))
    b = out.loc[D.index, "benchmark"]
    has = b.notna()
    ot_b = bins_shared(-b[has], y[has], 10)                    # higher Z is safer: turned over before ranking
    p(f"order test, benchmark {CONFIG['benchmark']} on the {int(has.sum()):,} development rows where it can be computed "
      f"({int(y[has].sum())} flagged; {int((~has).sum()):,} rows without a score, {int(y[~has].sum())} flagged)\n  "
      + "  ".join(f"{v:5.1f}" for v in ot_b["per_1000"]))
    sort = pd.DataFrame([("model, in-sample",) + capture(pin[has], y[has]),
                         ("model, left-out",) + capture(plo[D.index][has], y[has]),
                         (f"benchmark, {CONFIG['benchmark_form']}",) + capture(-b[has], y[has])],
                        columns=["scorer", "pct_flagged_in_riskiest_tenth", "pct_flagged_in_riskiest_fifth", "auc"])
    sort.insert(1, "common_rows", int(has.sum()))
    sort.insert(2, "common_flagged", int(y[has].sum()))
    allrows = pd.DataFrame([("model, in-sample, all development rows", len(D), int(y.sum())) + capture(pin, y),
                            ("model, left-out, all development rows", len(D), int(y.sum())) + capture(plo[D.index], y)],
                           columns=["scorer", "common_rows", "common_flagged", "pct_flagged_in_riskiest_tenth",
                                    "pct_flagged_in_riskiest_fifth", "auc"])
    sort = pd.concat([sort, allrows], ignore_index=True)
    p("\nsorting on the rows where the benchmark can be computed (and, last two lines, on all development rows)\n"
      + sort.round(3).to_string(index=False))
    ot = pd.concat([ot_in.assign(scorer="model, in-sample"), ot_lo.assign(scorer="model, left-out"),
                    ot_b.assign(scorer=f"benchmark {CONFIG['benchmark_form']}, rows with a score")], ignore_index=True)
    return out, inputs, tables, params, ct, ot, sort


def lookups(out):
    """The check rows of lesson section 4.9 (development rows; no flag printed)."""
    if "name" not in out.columns:
        return
    nm = out["name"].astype(str).str.lower()
    fy = pd.to_datetime(out["period_end"]).dt.year
    for who, year in (("windstream", 2017), ("autozone", 2018)):
        r = out[nm.str.contains(who) & (fy == year)]
        for _, row in r.iterrows():
            print(f"  check {who} fiscal {year}: leverage_xl {row.get('leverage_xl', np.nan):.3f} "
                  f"T_leverage_xl {row.get('T_leverage_xl', np.nan):+.3f} benchmark {row['benchmark']:.3f}")


def main(ratios_path="../ratios/ratios.parquet", naive_path="../ratios/naive_ratios.parquet",
         panel_path="../panel/data/panel.parquet", outdir="."):
    import os
    check_config()
    panel_path = panel_path if panel_path and os.path.exists(panel_path) else None
    df = load(ratios_path, panel_path)
    out, inputs, tables, params, ct, ot, sort = fit_sample(df, "as-of sample")
    print("\nchecks of lesson section 4.9 (if the sample carries registrant names)")
    lookups(out)
    out["pd_naive_model"] = np.nan
    if naive_path and os.path.exists(naive_path):
        nd = load(naive_path, panel_path)
        nout, ninputs, ntables, nparams, *_ = fit_sample(nd, "naive sample", verbose=False)
        nz, _ = score(df, ntables, nparams)                      # naive fit applied to the as-of rows, for Act 5
        out["pd_naive_model"] = p_of(nz)
        nout.to_parquet(os.path.join(outdir, "scored_naive.parquet"), index=False)
        print(f"\n[naive sample] fitted on its own development rows with inputs {ninputs}; written to scored_naive.parquet")
    tr = pd.concat([t.assign(input=k, group=[str(i + 1) for i in range(int(t["low"].notna().sum()))]
                             + (["missing"] if t["low"].isna().any() else []))
                    for k, t in tables.items()], ignore_index=True)
    out.to_parquet(os.path.join(outdir, "scored.parquet"), index=False)
    tr[["input", "group", "low", "high", "rows", "flagged", "value"]].to_csv(os.path.join(outdir, "transforms.csv"), index=False)
    ct.to_csv(os.path.join(outdir, "coefficients.csv"), index_label="term")
    ot.to_csv(os.path.join(outdir, "order_test.csv"), index=False)
    sort.to_csv(os.path.join(outdir, "sorting.csv"), index=False)
    figure(tables, os.path.join(outdir, "fig_transforms.png"))
    print(f"\ninputs in the final model: {inputs}")
    print("wrote scored.parquet, scored_naive.parquet, transforms.csv, coefficients.csv, order_test.csv, sorting.csv, "
          "fig_transforms.png")
    return out


if __name__ == "__main__":
    import sys
    main(*sys.argv[1:3])                  # optional: paths to ratios.parquet and naive_ratios.parquet
