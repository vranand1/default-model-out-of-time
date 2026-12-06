"""Counts that the post may quote and that no script of Acts 1 to 5 writes to a file.

    python extra_numbers.py        prints each count with its rule; writes extra_numbers.csv

Each rule below is stated in words, so that a reader can disagree with it.
Add a count here before the post quotes it; check_post.py reads extra_numbers.csv with the other files.
"""
import os

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
panel = pd.read_parquet(os.path.join(HERE, "..", "panel", "data", "panel.parquet"), columns=["cik", "filed"])
events = pd.read_csv(os.path.join(HERE, "..", "feasibility", "events_clean.csv"), dtype=str)
rows = []

# Registrants that stopped filing with no default event. The registrant's last annual report in the statement panel
# was filed before 1 June 2024. Two rules for "no default event" are counted, because they differ:
#   rule A  no row among the distinct default events (a second registrant that reported another registrant's
#           proceeding has no default event of its own);
#   rule B  no row of the event list marked as a default at all (such a second registrant counts as having one).
last = pd.to_datetime(panel["filed"]).groupby(panel["cik"].astype(str).str.zfill(10)).max()
is_default = events["is_default"].str.lower() == "true"
duplicate = events[["dup_same_firm", "dup_coregistrant", "dup_family"]].apply(lambda c: c.str.lower() == "true").any(axis=1)
stopped = last[last < "2024-06-01"]
rows.append(("registrants in the statement panel", len(last), ""))
rows.append(("registrants whose last annual report was filed before 1 June 2024", len(stopped), ""))
for rule, mask in (("rule A: no distinct default event", is_default & ~duplicate), ("rule B: no row marked as a default", is_default)):
    n = int((~stopped.index.isin(set(events.loc[mask, "cik"].str.zfill(10)))).sum())
    rows.append((f"of these, with no default event ({rule})", n, f"{100 * n / len(last):.1f}% of all registrants"))
rows.append(("distinct default events", int((is_default & ~duplicate).sum()), ""))

# Rows of the sample with equity at or below zero, and the development rows. Rule: the line item `item_eq` of
# ratios/ratios.parquet is zero or negative; a row with no equity figure is not counted. Development rows are those
# the Act 3 split marks "development".
ratios = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=["item_eq", "split"])
n_neg = int((ratios["item_eq"] <= 0).sum())
rows.append(("rows of the sample", len(ratios), ""))
rows.append(("rows of the sample with equity at or below zero", n_neg, f"{100 * n_neg / len(ratios):.1f}% of the sample's rows"))
rows.append(("development rows", int((ratios["split"] == "development").sum()), ""))

# ---- added on 5 December 2026, for numbers the post of Act 6 quotes and no earlier script wrote to a file -------------
# Each count reads only files the earlier scripts wrote. None reads a test flag: model/scored.parquet holds the test
# rows with their flags blanked, and test/by_year.csv is the output of the one logged opening.
scored = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "split", "obs_year", "default_flag", "int_cover"])
scored["cik"] = scored["cik"].astype(str).str.zfill(10)
dev, test = scored[scored["split"] == "development"], scored[scored["split"] == "test"]
rows.append(("development rows that are flagged", int(dev["default_flag"].sum()), f"{1000 * dev['default_flag'].mean():.1f} per 1,000 development rows"))
rows.append(("registrants with a development row", int(dev["cik"].nunique()), ""))
rows.append(("test rows", len(test), ""))
rows.append(("registrants with a test row", int(test["cik"].nunique()), ""))

# Interest cover missing, by observation year. Rule: the input int_cover of the model is empty for the row.
miss = scored.assign(m=scored["int_cover"].isna()).groupby("obs_year")["m"].agg(["sum", "size"])
y25 = miss.loc[2025]
rows.append(("rows of observation year 2025", int(y25["size"]), ""))
rows.append(("rows of observation year 2025 with interest cover missing", int(y25["sum"]), f"{100 * y25['sum'] / y25['size']:.1f}% of the rows of 2025"))
before = (100 * miss["sum"] / miss["size"]).drop(2025)
rows.append(("interest cover missing, lowest share in a year before 2025 (per cent)", round(float(before.min())), f"{before.min():.1f}% in {int(before.idxmin())}"))
rows.append(("interest cover missing, highest share in a year before 2025 (per cent)", round(float(before.max())), f"{before.max():.1f}% in {int(before.idxmax())}"))

# Test rows of registrants with no development row, by observation year.
new = test.assign(n=~test["cik"].isin(set(dev["cik"]))).groupby("obs_year")["n"].mean()
rows.append(("test rows of registrants with no development row", int((~test["cik"].isin(set(dev["cik"]))).sum()), f"{100 * (~test['cik'].isin(set(dev['cik']))).mean():.1f}% of test rows"))
rows.append(("registrants with a test row and no development row", int(test.loc[~test["cik"].isin(set(dev["cik"])), "cik"].nunique()), ""))
for y in (int(new.index.min()), int(new.index.max())):
    rows.append((f"share of the test rows of {y} from registrants with no development row (per cent)", round(100 * float(new.loc[y])), f"{100 * new.loc[y]:.1f}%"))

# Dispersion of the six yearly counts of flagged test rows: the sum of (observed - expected)^2 / expected over the
# years, divided by T - k as in equation (10): T for the model's predictions, which are fitted to none of these years,
# and T - 1 for the flat rate of all test rows, which is fitted to them.
by = pd.read_csv(os.path.join(HERE, "..", "test", "by_year.csv"))
obs, pred = by["flagged"], by["predicted"]
flat = by["rows"] * obs.sum() / by["rows"].sum()
for name, exp, k in (("the model's predictions", pred, 0), ("a flat rate", flat, 1)):
    rows.append((f"dispersion of the six yearly counts around {name}", round(float(((obs - exp) ** 2 / exp).sum() / (len(by) - k)), 1), "computed after the opening"))
rows.append(("flagged test rows the model predicted", round(float(pred.sum()), 1), f"{1000 * pred.sum() / by['rows'].sum():.1f} per 1,000 test rows"))
rows.append(("test rows that are flagged", int(obs.sum()), f"{1000 * obs.sum() / by['rows'].sum():.1f} per 1,000 test rows; from the output of the one logged opening"))

# Flagged rows of the sample and the distinct default events behind them. Rule: a flagged row is matched to each
# distinct default event of its registrant dated in the 365 days after its filing date.
sample = pd.read_parquet(os.path.join(HERE, "..", "sample", "sample.parquet"), columns=["cik", "filed", "default_flag"])
sample["cik"], sample["filed"] = sample["cik"].astype(str).str.zfill(10), pd.to_datetime(sample["filed"])
distinct = events[is_default & ~duplicate].assign(cik=lambda x: x["cik"].str.zfill(10), date=lambda x: pd.to_datetime(x["event"]))
hit = sample[sample["default_flag"] == 1].merge(distinct[["cik", "date", "id"]], on="cik")
hit = hit[(hit["date"] >= hit["filed"]) & (hit["date"] <= hit["filed"] + pd.Timedelta(days=365))]
rows.append(("flagged rows of the sample", int(sample["default_flag"].sum()), ""))
rows.append(("distinct default events behind the flagged rows of the sample", int(hit["id"].nunique()), ""))

# Default events with an annual report in the 365 days before (usable), and those the naive clock would flag late:
# an annual report whose fiscal year ended in the 365 days before the event and that was filed on or after the event.
panel2 = pd.read_parquet(os.path.join(HERE, "..", "panel", "data", "panel.parquet"), columns=["cik", "filed", "period_end"])
panel2["cik"] = panel2["cik"].astype(str).str.zfill(10)
panel2["filed"], panel2["period_end"] = pd.to_datetime(panel2["filed"]), pd.to_datetime(panel2["period_end"])
g = panel2.merge(distinct[["cik", "date", "id"]], on="cik")
usable = g[(g["filed"] < g["date"]) & (g["filed"] >= g["date"] - pd.Timedelta(days=365))]["id"].nunique()
late = g[(g["period_end"] < g["date"]) & (g["period_end"] >= g["date"] - pd.Timedelta(days=365)) & (g["filed"] >= g["date"])]["id"].nunique()
rows.append(("default events with an annual report filed in the 365 days before", int(usable), f"{100 * usable / len(distinct):.1f}% of distinct default events"))
rows.append(("default events with no such report", int(len(distinct) - usable), f"{100 * (len(distinct) - usable) / len(distinct):.1f}% of distinct default events"))
rows.append(("default events whose report the naive clock flags although it was filed on or after the event", int(late), f"{100 * late / len(distinct):.1f}% of distinct default events"))

# ---- added on 5 December 2026 (second round): the calibration bands pooled as Table 8 of the post pools them -----------
cal = pd.read_csv(os.path.join(HERE, "..", "test", "calibration.csv"))
for name, d in (("bands 1 to 8", cal.iloc[:8]), ("bands 9 and 10", cal.iloc[8:])):
    rows.append((f"pooled bands, {name}: test rows", int(d["rows"].sum()), "from the output of the one logged opening"))
    rows.append((f"pooled bands, {name}: flagged rows", int(d["flagged"].sum()), ""))
    rows.append((f"pooled bands, {name}: predicted flagged rows", round(float(d["predicted"].sum()), 1), ""))
    rows.append((f"pooled bands, {name}: flagged per 1,000 rows", round(1000 * float(d["flagged"].sum() / d["rows"].sum()), 1), ""))
    rows.append((f"pooled bands, {name}: predicted per 1,000 rows", round(1000 * float(d["predicted"].sum() / d["rows"].sum()), 1), ""))

# ---- added on 5 December 2026: the first fit, before the selection rule dropped an input -----------------------------
# model/fit_model.py prints that the rule fired but not the coefficient that fired it. The functions of that script
# refit the seven inputs here on development rows. load() blanks every gap and test flag as it reads.
import importlib.util
import numpy as np
_spec = importlib.util.spec_from_file_location("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
fm = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(fm)
_df = fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
_D = _df[_df["split"].eq("development")]
_tables, _params, _cov, _T = fm.learn(_D, list(fm.CONFIG["inputs"]))
_se = pd.Series(np.sqrt(np.diag(np.asarray(_cov))), index=_params.index)
rows.append(("first fit on seven inputs: coefficient of the indicator for equity at or below zero", round(float(_params["neg_equity"]), 3), "development rows only"))
rows.append(("first fit on seven inputs: its standard error, clustered by registrant", round(float(_se["neg_equity"]), 3), ""))

# ---- added for the second edition of the paper: summary statistics of the six inputs (Table 3) ----------------------
# Development rows only, and no flag is read: the six inputs of ratios/ratios.parquet as the model receives them,
# after the caps at the 1st and 99th percentiles of the development rows. Each statistic is over the rows that have
# a value; the missing count is the rows that have none.
_six = [("roa", "return on assets"), ("leverage_xl", "leverage"), ("ebitda_debt", "EBITDA to borrowings"),
        ("int_cover", "interest cover"), ("wc_ta", "working capital to assets"), ("ni_change", "change in net income")]
_inputs = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=["split"] + [k for k, _ in _six])
_inputs = _inputs[_inputs["split"] == "development"]
for _key, _name in _six:
    _x = _inputs[_key].dropna()
    _missing = len(_inputs) - len(_x)
    rows.append((f"development rows with a value of {_name}", len(_x), ""))
    rows.append((f"development rows with no value of {_name}", _missing, f"{100 * _missing / len(_inputs):.1f}% of development rows"))
    for _stat, _v in (("mean", _x.mean()), ("standard deviation", _x.std(ddof=1)), ("25th percentile", _x.quantile(0.25)),
                      ("median", _x.median()), ("75th percentile", _x.quantile(0.75))):
        rows.append((f"{_name}, development rows with a value: {_stat}", round(float(_v), 3), ""))

out = pd.DataFrame(rows, columns=["count", "value", "note"])
out["share_percent"] = pd.to_numeric(out["note"].str.extract(r"^([\d.]+)%")[0])
out.to_csv(os.path.join(HERE, "extra_numbers.csv"), index=False)
print(out.to_string(index=False))
