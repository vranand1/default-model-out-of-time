"""Act 3: line items, ratios and three traps, on the Act 2 sample.

    cd ratios && python build_ratios.py

Reads   ../sample/sample.parquet, ../sample/naive_sample.parquet   the two Act 2 samples
        ../panel/data/panel.parquet                                  the statement panel (for each row's previous fiscal year)
Writes  ratios.parquet, naive_ratios.parquet   the sample rows, the line items, the ratios and the split
                                               (each ratio twice: raw_<name> as computed, <name> after the cut-offs)
        coverage.csv, cut_offs.csv, traps.csv, deciles.csv, leases.csv, fig_deciles.png

How the script is laid out. The loading, the split, the cut-offs, the tables and the figure below are plumbing.
The DECISIONS and the three functions marked CORE hold the modelling choices of Act 3. Section numbers quoted
beside each part refer to working notes that are not part of this repository.

The test sample is sealed (lesson section 3.6). Every table that uses the default flag is computed on development
rows only. Nothing here prints a default flag of a gap-year or test row.
"""
import numpy as np
import pandas as pd

# ---- decisions (lesson section 3.10) -------------------------------------------------------------------------
DECISIONS = {
    "dev_last_year": 2018,      # Decision 1: last observation year of the development sample
    "test_first_year": 2020,    # Decision 1: first observation year of the test sample; the years in between are the gap
                                #   (at least one year: lesson section 3.6). Gap = 2019. Development rows all predate
                                #   Topic 842; fiscal 2019 calendar-year reports (filed early 2020) are test rows.
    "ratios": ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "neg_equity", "ni_change"],
                                # Decision 3: names of the ratios that go forward to Act 4 (columns that ratios() returns)
    "also_show": ["roe", "debt_ebitda", "leverage"],
                                # ratios computed only to count a trap: never go forward. `leverage` is as reported
                                #   (the lease table reads it); `leverage_xl` takes operating leases out (Decision 4)
    "require": [],              # Decision 5: ratios that must be present for a row to stay; [] keeps every row
    "clip_quantiles": (0.01, 0.99),
                                # Decision 5: cut-offs from development rows only. Indicators (neg_equity, 12.2% of
                                #   rows) and the bounded ratios in [-1, 1] are unaffected in practice
    "figure": ("roe", "roa"),   # two ratio names for the figure: the sign trap and its repair
}
NEEDED_ITEMS = ["ta", "tl", "eq", "ni", "ebit", "da", "intexp", "debt", "oll"]   # line_items() must return at least these


# ---- CORE 1 (lesson 3.5 and 3.9): from tags to line items ---------------------------------------------------
def _col(rows, tag):
    """One tag as floats; a tag the panel does not hold is an all-empty column (never a zero)."""
    if tag in rows.columns:
        return pd.to_numeric(rows[tag], errors="coerce").astype(float)
    return pd.Series(np.nan, index=rows.index, dtype=float)


def first_of(rows, tags):
    """Synonym tags (lesson 3.5): the first non-empty value in the stated order; empty where all are empty.
    Never adds them. A reported 0 is a figure and is returned."""
    out = pd.Series(np.nan, index=rows.index, dtype=float)
    for t in tags:
        out = out.fillna(_col(rows, t))
    return out


def sum_parts(rows, parts):
    """A total built from its parts (lesson 3.5): an empty part counts as 0 if at least one part has a figure;
    empty if every part is empty."""
    return pd.concat([_col(rows, t) for t in parts], axis=1).sum(axis=1, min_count=1)


def line_items(rows: pd.DataFrame) -> pd.DataFrame:
    """Return one row per input row, with the input's index, holding the line items in US dollars.

    It has at least these columns (NaN where the report gives no figure):
      ta total assets | tl total liabilities | eq stockholders' equity | ni net income | ebit operating profit
      da depreciation and amortisation | intexp interest expense | debt borrowings | oll operating lease liability
    It adds the others that the ratios need (cash, current assets, current liabilities, retained earnings, revenue).

    `rows` has the 39 statement columns of the panel, named by their tag (the table in lesson section 3.5 lists them).
    Where two tags can hold the same line item, Decision 2 below says which one is read first.
    This function is called on the whole statement panel, so it uses neither the default flag nor the filing date.

    Decision 2, as implemented:
      ta      Assets.
      tl      Liabilities where reported; else derived as LiabilitiesAndStockholdersEquity minus total equity
              (the NCI-inclusive tag), and minus the parent's equity only where total equity is empty (ASC 810).
              A reported 0 against a derived figure above 1% of assets is treated as a wrong tag (lesson 3.8).
              A derived figure includes temporary equity (ASC 480-10-S99-3A): deliberate, and flagged by tl_derived.
      eq, ni  Parent pair first (StockholdersEquity, NetIncomeLoss), group pair as fallback. eq_src and ni_src
              record which pair each came from (0 parent, 1 group) so that ROE is computed only on a matching pair.
      ebit    OperatingIncomeLoss; else pre-tax income plus interest expense (lesson 3.5), flagged by ebit_sub.
      da      DepreciationDepletionAndAmortization, then DepreciationAndAmortization (synonyms).
      intexp  InterestExpense, InterestAndDebtExpense, InterestExpenseDebt (synonyms; expense only).
              InterestPaidNet is a different quantity (cash paid; differs under accrual or paid-in-kind interest)
              and is kept apart as intpaid, used only to describe the missing groups.
      debt    The combined tag; else long-term debt (LongTermDebt, or its non-current plus current parts) plus
              ShortTermBorrowings; where neither LongTermDebt nor its current part is tagged, the non-current part
              plus DebtCurrent (which already includes short-term borrowings, so the two are not added).
      oll     OperatingLeaseLiability; else its non-current plus current parts. oll_cur is the current part.
    Empty stays empty throughout: no tag is read as zero.
    """
    c = lambda t: _col(rows, t)
    out = pd.DataFrame(index=rows.index)
    out["ta"] = c("Assets")

    eq_parent = c("StockholdersEquity")
    eq_total = c("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")
    tle = c("LiabilitiesAndStockholdersEquity")
    tl_rep = c("Liabilities")
    tl_der = tle - eq_total.fillna(eq_parent)
    bad_zero = (tl_rep == 0) & (tl_der > 0.01 * out["ta"])
    use_der = tl_rep.isna() | bad_zero
    out["tl"] = tl_rep.where(~use_der, tl_der)
    out["tl_derived"] = (use_der & tl_der.notna()).astype(float)

    ni_parent, ni_group = c("NetIncomeLoss"), c("ProfitLoss")
    out["eq"] = eq_parent.fillna(eq_total)
    out["eq_src"] = np.where(eq_parent.notna(), 0.0, np.where(eq_total.notna(), 1.0, np.nan))
    out["ni"] = ni_parent.fillna(ni_group)
    out["ni_src"] = np.where(ni_parent.notna(), 0.0, np.where(ni_group.notna(), 1.0, np.nan))

    out["intexp"] = first_of(rows, ["InterestExpense", "InterestAndDebtExpense", "InterestExpenseDebt"])
    out["intpaid"] = c("InterestPaidNet")
    op = c("OperatingIncomeLoss")
    pretax = c("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest")
    out["ebit"] = op.fillna(pretax + out["intexp"])
    out["ebit_sub"] = (op.isna() & out["ebit"].notna()).astype(float)
    out["da"] = first_of(rows, ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization"])

    lt_total = c("LongTermDebt").fillna(sum_parts(rows, ["LongTermDebtNoncurrent", "LongTermDebtCurrent"]))
    has_lt_current = c("LongTermDebt").notna() | c("LongTermDebtCurrent").notna()
    with_current = pd.concat([lt_total, c("ShortTermBorrowings")], axis=1).sum(axis=1, min_count=1)
    st = first_of(rows, ["DebtCurrent", "ShortTermBorrowings"])
    noncurrent_only = pd.concat([c("LongTermDebtNoncurrent"), st], axis=1).sum(axis=1, min_count=1)
    out["debt"] = c("DebtLongtermAndShorttermCombinedAmount").fillna(
        with_current.where(has_lt_current, noncurrent_only))

    out["oll"] = c("OperatingLeaseLiability").fillna(
        sum_parts(rows, ["OperatingLeaseLiabilityNoncurrent", "OperatingLeaseLiabilityCurrent"]))
    out["oll_cur"] = c("OperatingLeaseLiabilityCurrent")

    out["ca"], out["cl"] = c("AssetsCurrent"), c("LiabilitiesCurrent")
    out["cash"] = first_of(rows, ["CashAndCashEquivalentsAtCarryingValue",
                                  "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents"])
    out["re"] = c("RetainedEarningsAccumulatedDeficit")
    out["rev"] = first_of(rows, ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                                 "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax"])
    return out


# ---- CORE 2 (lesson 3.6, 3.7 and 3.10): from line items to ratios ------------------------------------------
def _div(n, d):
    """n / d where d > 0; empty wherever d is zero, negative or empty (lesson P7(c))."""
    return n.div(d.where(d > 0))


def _bounded(top, bottom):
    """top / (bottom + |top|) for bottom >= 0: a strictly increasing function of top / bottom when bottom > 0,
    continuous through top = 0, and +1 / -1 (the limits) when bottom = 0. Ohlson (1980) bounds his change in net
    income the same way. Empty where bottom is negative or empty, or where both are 0."""
    return _div(top, (bottom + top.abs()).where(bottom >= 0))


def ratios(items: pd.DataFrame, prev: pd.DataFrame) -> pd.DataFrame:
    """Return one row per input row, with the input's index, holding the ratios (NaN where one cannot be computed).

    `items` is what line_items() returned. `prev` has the same columns and the same index: it holds the same
    registrant's previous fiscal year as first reported, or NaN where the panel has no row 330 to 400 days earlier.
    `prev` serves the growth and change ratios (lesson section 3.5, "Fiscal years, and the previous year").

    One column is called `leverage`: the lease table reads it. Every name in DECISIONS["ratios"],
    DECISIONS["also_show"], DECISIONS["require"] and DECISIONS["figure"] is a column here.
    Decision 3 fixes what each ratio returns when its denominator is zero or negative, and Decision 4 the treatment
    of operating leases. A yes-or-no indicator may be True/False or 1/0. No cut-off is applied here: the plumbing
    takes the cut-offs from development rows. A division by zero gives an infinite value; the plumbing counts those,
    prints the count, and then treats them as missing.

    Decision 3 (repair per ratio, lesson 3.7) and Decision 4 (leases), as implemented:
      roa          ni / (ta - oll)                    repair 1: positive denominator
      leverage_xl  (tl - oll) / (ta - oll)            leases taken out (Decision 4); empty oll read as 0
      ebitda_debt  EBITDA / (debt + |EBITDA|)          repair 2 (turned over), bounded to [-1, 1]; debt 0 -> +/-1
      int_cover    ebit / (intexp + |ebit|)            repair 2, bounded to [-1, 1]; no interest -> +/-1
      wc_ta        (ca - (cl - oll_cur)) / (ta - oll)  repair 1; current lease liability taken out
      neg_equity   1 if eq <= 0, 0 if eq > 0           repair 3 (Ohlson's indicator beside the ratio)
      ni_change    (ni - ni_prev) / (|ni| + |ni_prev|)  Ohlson (1980): denominator cannot change sign
    Shown only to count a trap (never forward): roe = ni / eq on a matching pair with no repair,
    debt_ebitda = debt / EBITDA with no repair, leverage = tl / ta as reported.
    """
    i, p = items, prev
    oll = i["oll"].fillna(0)                       # Decision 4: an empty lease tag is read as no lease
    ta_xl = i["ta"] - oll
    ebitda = i["ebit"] + i["da"]
    r = pd.DataFrame(index=i.index)
    r["leverage"] = _div(i["tl"], i["ta"])
    r["leverage_xl"] = _div(i["tl"] - oll, ta_xl)
    r["roa"] = _div(i["ni"], ta_xl)
    r["ebitda_debt"] = _bounded(ebitda, i["debt"])
    r["int_cover"] = _bounded(i["ebit"], i["intexp"])
    r["wc_ta"] = _div(i["ca"] - (i["cl"] - i["oll_cur"].fillna(0)), ta_xl)
    r["neg_equity"] = (i["eq"] <= 0).astype(float).where(i["eq"].notna())
    r["ni_change"] = _div(i["ni"] - p["ni"], i["ni"].abs() + p["ni"].abs())
    same_pair = i["eq_src"] == i["ni_src"]
    r["roe"] = i["ni"].div(i["eq"].where((i["eq"] != 0) & same_pair))
    r["debt_ebitda"] = i["debt"].div(ebitda.where(ebitda != 0))
    return r


# ---- CORE 3 (lesson 3.6 and 3.14): the groups that are counted --------------------------------------------
def traps(items: pd.DataFrame, ratio: pd.DataFrame) -> dict:
    """Return a dict {group name: True/False Series over the rows}. A row may sit in several groups.

    These are the groups of the traps table: the four combinations of the sign of equity and the sign of
    net income, bands of debt to EBITDA with non-positive EBITDA as its own band, and rows where interest expense
    or borrowings are missing. The plumbing counts each group on the whole sample, and its flagged rows on
    development rows only. The definition is in the name: the names become the first column of the table.
    """
    i, r = items, ratio
    eq, ni = i["eq"], i["ni"]
    ebitda = i["ebit"] + i["da"]
    no_debt_tag = i["debt"].isna()
    any_interest = i["intexp"].notna() | i["intpaid"].notna()
    g = {
        # sign trap: the four cells of the sign figure (both figures present)
        "sign: equity > 0, net income > 0": (eq > 0) & (ni > 0),
        "sign: equity > 0, net income <= 0": (eq > 0) & (ni <= 0),
        "sign: equity <= 0, net income > 0": (eq <= 0) & (ni > 0),
        "sign: equity <= 0, net income <= 0": (eq <= 0) & (ni <= 0),
        "sign: equity or net income missing": eq.isna() | ni.isna(),
        # sign trap in debt / EBITDA: non-positive EBITDA as its own band
        "debt/EBITDA: EBITDA <= 0, borrowings > 0": (ebitda <= 0) & (i["debt"] > 0),
        "debt/EBITDA: 0 to 4": (ebitda > 0) & (r["debt_ebitda"] >= 0) & (r["debt_ebitda"] <= 4),
        "debt/EBITDA: over 4 to 6": (ebitda > 0) & (r["debt_ebitda"] > 4) & (r["debt_ebitda"] <= 6),
        "debt/EBITDA: over 6": (ebitda > 0) & (r["debt_ebitda"] > 6),
        # missing trap
        "missing: no borrowings tag": no_debt_tag,
        "missing: no borrowings tag, interest reported (4 tags)": no_debt_tag & any_interest,
        "missing: no borrowings tag, no interest tag": no_debt_tag & ~any_interest,
        "missing: no interest expense tag (3 expense tags)": i["intexp"].isna(),
        "missing: EBITDA cannot be built": ebitda.isna(),
        # line items and extremes
        "total liabilities derived (no usable Liabilities tag)": i["tl_derived"] == 1,
        "leverage as reported > 1": r["leverage"] > 1,
        "total assets under USD 10 million": i["ta"] < 10_000_000,
    }
    return {k: v.fillna(False).astype(bool) for k, v in g.items()}


# ---- plumbing ------------------------------------------------------------------------------------------------
def key(df):
    return df["cik"].astype(str) + "|" + df["period_end"].dt.strftime("%Y-%m-%d")


def checked(df, index, what, needed=()):
    if not isinstance(df, pd.DataFrame) or len(df) != len(index) or not df.index.equals(index):
        raise SystemExit(f"{what} must return a DataFrame with one row per input row and the input's index.")
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise SystemExit(f"{what} must return these columns as well: {', '.join(missing)}")
    try:
        return df.astype(float)                   # True/False indicators become 1.0/0.0
    except (TypeError, ValueError):
        raise SystemExit(f"{what} must return numbers only (True/False is allowed).")


def rate(n, d):
    return round(1000 * n / d, 1) if d else np.nan


def build(sample, panel, items_all, ratio_all, label):
    d = DECISIONS
    k = key(sample)
    items = items_all.reindex(k).set_axis(sample.index)
    raw = ratio_all.reindex(k).set_axis(sample.index)
    split = pd.Series(np.where(sample["obs_year"] <= d["dev_last_year"], "development",
                               np.where(sample["obs_year"] >= d["test_first_year"], "test", "gap")), index=sample.index)
    keep = raw[list(d["require"])].notna().all(axis=1) if d["require"] else pd.Series(True, index=sample.index)
    dev = (split == "development")
    print(f"\n[{label}] rows {len(sample):,} | required ratios present in {int(keep.sum()):,} | rows removed {int((~keep).sum()):,} "
          f"(development rows removed {int((~keep & dev).sum()):,}, of which flagged {int(sample.loc[~keep & dev, 'default_flag'].sum())})")
    sample, items, raw, split = sample[keep], items[keep], raw[keep], split[keep]
    dev = (split == "development")
    lo_q, hi_q = d["clip_quantiles"]
    cuts = pd.DataFrame({"low": raw.loc[dev, d["ratios"]].quantile(lo_q), "high": raw.loc[dev, d["ratios"]].quantile(hi_q),
                         "rows_below": 0, "rows_above": 0})
    few = [c for c in d["ratios"] if raw.loc[dev, c].nunique() <= 10]       # an indicator or a banded ratio is never capped:
    cuts.loc[few, ["low", "high"]] = [-np.inf, np.inf]                      #   a cap would erase an indicator that is rarely 1
    clipped = raw[d["ratios"]].clip(cuts["low"], cuts["high"], axis=1)
    cuts["rows_below"] = (raw[d["ratios"]] < cuts["low"]).sum()
    cuts["rows_above"] = (raw[d["ratios"]] > cuts["high"]).sum()
    out = pd.concat([sample, items.add_prefix("item_"), raw.add_prefix("raw_"), clipped], axis=1)
    out["split"] = split
    return out, items, raw, split, cuts


def decile_table(raw, flag, names):
    rows = []
    for c in names:
        x = raw[c].replace([np.inf, -np.inf], np.nan)
        ok = x.notna()
        few = x[ok].nunique() <= 10                # an indicator or a banded ratio: one group per value, not tenths
        g = x[ok].rank(method="dense").astype(int) - 1 if few else pd.qcut(x[ok], 10, labels=False, duplicates="drop")
        for b, idx in x[ok].groupby(g).groups.items():
            rows.append((c, f"={x[idx].min():g}" if few else f"{int(b) + 1}", x[idx].min(), x[idx].max(), len(idx), int(flag[idx].sum()), rate(flag[idx].sum(), len(idx))))
        rows.append((c, "missing", np.nan, np.nan, int((~ok).sum()), int(flag[~ok].sum()), rate(flag[~ok].sum(), (~ok).sum())))
    return pd.DataFrame(rows, columns=["ratio", "group", "lowest", "highest", "rows", "flagged_rows", "per_1000"])


def lease_table(panel, items_all, prev_all, ratio_all, prev_ratio, in_sample):
    fy = panel["period_end"].dt.year - (panel["period_end"].dt.month <= 5)       # fiscal years ending by May belong to the year before
    oll = items_all["oll"].fillna(0)
    t = pd.DataFrame({"fiscal_year": fy, "has_lease": oll > 0, "lease_to_assets": oll / items_all["ta"].where(items_all["ta"] > 0),
                      # first time: a lease liability above 1% of total assets, after none or under 1% the year before
                      "first_time": (oll > 0.01 * items_all["ta"]) & ~(prev_all["oll"].fillna(0) > 0.01 * prev_all["ta"]),
                      "change": ratio_all["leverage"] - prev_ratio["leverage"]})
    t = t[in_sample & prev_all["ta"].notna() & t["fiscal_year"].between(2016, 2023)]
    rows = []
    for y, g in t.groupby("fiscal_year"):
        f, o = g[g["first_time"]], g[~g["first_time"]]
        rows.append((y, len(g), round(100 * g["has_lease"].mean(), 1), len(f), round(f["change"].median(), 4), round(o["change"].median(), 4),
                     round(f["lease_to_assets"].median(), 4), round(100 * (f["lease_to_assets"] > 0.10).mean(), 1), round(100 * (f["lease_to_assets"] > 0.20).mean(), 1)))
    return pd.DataFrame(rows, columns=["fiscal_year", "rows", "pct_with_lease", "first_time", "d_leverage_first_time", "d_leverage_others",
                                       "lease_to_assets_first_time", "pct_over_10", "pct_over_20"])


def figure(dec, names, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ink, grid, surface, blue = "#52514e", "#e6e2d8", "#fcfcfb", "#2a78d6"
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 3.9), sharey=True, facecolor=surface)
    for ax, c in zip(axes, names):
        t = dec[(dec["ratio"] == c) & (dec["group"] != "missing")]
        ax.set_facecolor(surface)
        bars = ax.bar(t["group"], t["per_1000"], color=blue, width=0.72)
        for b, v in zip(bars, t["per_1000"]):
            ax.text(b.get_x() + b.get_width() / 2, v, f"{v:.1f}", ha="center", va="bottom", fontsize=8.5, color=ink)
        ax.set_title(c, loc="left", fontsize=11.5, fontweight="bold")
        ax.set_xlabel("tenth of development rows, lowest value to highest", color=ink)
        ax.grid(axis="y", color=grid, linewidth=0.6)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(grid)
        ax.tick_params(colors=ink)
    axes[0].set_ylabel("flagged rows per 1,000 rows", color=ink)
    fig.savefig(path, dpi=170, bbox_inches="tight", pad_inches=0.18, facecolor=surface)
    plt.close(fig)


def main():
    d = DECISIONS
    unset = [k for k, v in d.items() if v is None]
    if unset:
        raise SystemExit("Set these DECISIONS first (lesson section 3.10): " + ", ".join(unset))
    if d["test_first_year"] - d["dev_last_year"] < 2:
        raise SystemExit("Leave a gap of at least one observation year between dev_last_year and test_first_year (lesson section 3.6).")
    stray = [c for c in d["figure"] if c not in list(d["ratios"]) + list(d["also_show"])]
    if stray:
        raise SystemExit("Each ratio under 'figure' must also be listed under 'ratios' or 'also_show': " + ", ".join(stray))
    panel = pd.read_parquet("../panel/data/panel.parquet").sort_values(["cik", "period_end"]).reset_index(drop=True)
    sample = pd.read_parquet("../sample/sample.parquet")
    naive = pd.read_parquet("../sample/naive_sample.parquet")
    assert key(panel).is_unique

    items_all = checked(line_items(panel), panel.index, "line_items", NEEDED_ITEMS)
    gap = (panel["period_end"] - panel.groupby("cik")["period_end"].shift(1)).dt.days
    prev_all = items_all.groupby(panel["cik"]).shift(1).where(gap.between(330, 400))
    names = list(dict.fromkeys(list(d["ratios"]) + list(d["also_show"]) + list(d["require"]) + list(d["figure"]) + ["leverage"]))
    ratio_all = checked(ratios(items_all, prev_all), panel.index, "ratios", names)
    infinite = np.isinf(ratio_all).sum()
    if infinite.sum():
        print("infinite values (a division by zero), now treated as missing, over the whole statement panel: "
              + ", ".join(f"{c} {int(v):,}" for c, v in infinite.items() if v))
    ratio_all = ratio_all.replace([np.inf, -np.inf], np.nan)
    prev_ratio = ratio_all.groupby(panel["cik"]).shift(1).where(gap.between(330, 400))
    k = key(panel)
    items_k, ratio_k = items_all.set_axis(k), ratio_all.set_axis(k)

    out, items, raw, split, cuts = build(sample, panel, items_k, ratio_k, "as-of sample")
    dev = split == "development"
    flag = out["default_flag"].astype(bool)
    print("\nthe split (rows; flagged rows are shown for the development sample only):")
    for name in ("development", "gap", "test"):
        m = split == name
        years = out.loc[m, "obs_year"]
        shown = f"{int(flag[m].sum())} flagged, {rate(flag[m].sum(), m.sum())} per 1,000" if name == "development" else "flags sealed"
        print(f"  {name:12s} {int(m.sum()):6,} rows  observation years {years.min() if m.any() else '-'} to {years.max() if m.any() else '-'}  {shown}")

    cov = pd.DataFrame({"present_pct": pd.concat([items.add_prefix("item_"), raw.add_prefix("ratio_")], axis=1).notna().mean().mul(100).round(1)})
    print("\ncoverage: share of sample rows where each line item and ratio is present (%)")
    line = [f"{n} {v:.1f}" for n, v in cov["present_pct"].items()]
    for i in range(0, len(line), 6):
        print("  " + " | ".join(line[i:i + 6]))
    print("\ncut-offs from development rows, and rows of the whole sample outside them:\n" + cuts.round(4).to_string())

    groups = traps(items, raw)
    rows = []
    for name, m in groups.items():
        if not isinstance(m, pd.Series) or not m.index.equals(items.index):
            raise SystemExit(f"traps group '{name}' must be a True/False Series over the rows, with their index.")
        m = m.fillna(False).astype(bool)
        rows.append((name, int(m.sum()), round(100 * m.mean(), 1), int((m & dev).sum()), int(flag[m & dev].sum()), rate(flag[m & dev].sum(), (m & dev).sum())))
    tr = pd.DataFrame(rows, columns=["group", "rows_whole_sample", "pct_of_sample", "development_rows", "development_flagged_rows", "per_1000"])
    base = rate(flag[dev].sum(), dev.sum())
    print(f"\nyour groups (development sample: {int(flag[dev].sum())} flagged rows in {int(dev.sum()):,}, {base} per 1,000):\n" + tr.to_string(index=False))

    shown = list(dict.fromkeys(list(d["ratios"]) + list(d["also_show"])))
    dec = decile_table(raw[dev], flag[dev], shown)
    print("\nflagged rows per 1,000 by tenth of each ratio, lowest value to highest (development rows; last entry: missing)")
    for c in shown:
        t = dec[dec["ratio"] == c]
        body = "  ".join(f"{v:5.1f}" for v in t["per_1000"][:-1])
        if t["group"].iloc[0].startswith("="):       # few distinct values: show each value with its rate
            body = "  ".join(f"[{g[1:]}] {v:.1f}" for g, v in zip(t["group"][:-1], t["per_1000"][:-1]))
        print(f"  {c:14s} {body}   | missing: {t['rows'].iloc[-1]:,} rows, {t['per_1000'].iloc[-1]} per 1,000")

    in_sample = k.isin(set(key(out))).to_numpy()
    leases = lease_table(panel, items_all, prev_all, ratio_all, prev_ratio, in_sample)
    print("\noperating leases, by fiscal year: sample rows that have a previous fiscal year (no default flag used).\n"
          "first_time = rows with a lease liability above 1% of total assets, after none or under 1% the year before;\n"
          "d_leverage = median change in your leverage from the previous year;\n"
          "lease_to_assets = median lease liability over total assets among first-time rows;\n"
          "pct_over_10, pct_over_20 = share of first-time rows with a lease liability above 10% and 20% of total assets\n"
          + leases.to_string(index=False))

    nout, *_ , ncuts = build(naive, panel, items_k, ratio_k, "naive sample")
    out.to_parquet("ratios.parquet", index=False)
    nout.to_parquet("naive_ratios.parquet", index=False)
    cov.to_csv("coverage.csv")
    cuts.to_csv("cut_offs.csv")
    tr.to_csv("traps.csv", index=False)
    dec.to_csv("deciles.csv", index=False)
    leases.to_csv("leases.csv", index=False)
    figure(dec, list(d["figure"]), "fig_deciles.png")
    print("\nwrote ratios.parquet, naive_ratios.parquet, coverage.csv, cut_offs.csv, traps.csv, deciles.csv, leases.csv, fig_deciles.png")


if __name__ == "__main__":
    main()
