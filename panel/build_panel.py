"""Build the all-firm annual panel from data/facts_10k.jsonl.

One row = one firm's fiscal year, as its first annual report stated it.
  period_end   the balance-sheet date of that annual report
  filed        the date that report reached the SEC  (the earliest date anyone could have used the row)
  values       taken only from that first report, so later restatements never enter

Deliberately not in this file: any default flag, any ratio, any sample filter. Those are modelling choices.
Outputs: data/panel.parquet, data/panel_summary.json
"""
import collections
import json
import sys
from datetime import date

import pandas as pd

D = date.fromisoformat
SRC = sys.argv[1] if len(sys.argv) > 1 else "data/facts_10k.jsonl"
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/panel.parquet"

INSTANT = ["Assets", "AssetsCurrent", "Liabilities", "LiabilitiesCurrent", "StockholdersEquity",
           "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "LiabilitiesAndStockholdersEquity",
           "CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
           "RetainedEarningsAccumulatedDeficit", "AccountsReceivableNetCurrent", "InventoryNet", "AccountsPayableCurrent",
           "LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings",
           "DebtLongtermAndShorttermCombinedAmount", "OperatingLeaseLiability", "OperatingLeaseLiabilityNoncurrent",
           "OperatingLeaseLiabilityCurrent"]
FLOW = ["Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerExcludingAssessedTax",
        "RevenueFromContractWithCustomerIncludingAssessedTax", "NetIncomeLoss", "ProfitLoss", "OperatingIncomeLoss",
        "InterestExpense", "InterestExpenseDebt", "InterestAndDebtExpense", "IncomeTaxExpenseBenefit",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
        "NetCashProvidedByUsedInOperatingActivities", "InterestPaidNet", "PaymentsToAcquirePropertyPlantAndEquipment"]
FULL_YEAR = (330, 380)          # days; a 52- or 53-week year falls inside, a transition period does not

rows, status = [], collections.Counter()
skipped = collections.Counter()
for line in open(SRC):
    try:
        rec = json.loads(line)
    except json.JSONDecodeError:          # the last line of a file still being written
        continue
    status[rec["status"]] += 1
    if rec["status"] != "ok":
        continue
    facts = rec["facts"]
    # every annual-report filing of this firm: its form, filing date and balance-sheet date
    filing = {}
    for start, end, filed, form, accn, val in facts["Assets"]:
        f = filing.setdefault(accn, {"form": form, "filed": filed, "period_end": end})
        if end > f["period_end"]:
            f["period_end"] = end
    # the first report for each balance-sheet date
    first = {}
    for accn, f in filing.items():
        lag = (D(f["filed"]) - D(f["period_end"])).days
        if not 0 <= lag <= 365:
            skipped["filed more than a year after period end, or before it"] += 1
            continue
        cur = first.get(f["period_end"])
        if cur is None or (f["filed"], accn) < (cur["filed"], cur["accn"]):
            first[f["period_end"]] = dict(f, accn=accn, lag_days=lag)
    # total assets as each later annual report restated it
    assets_by_end = collections.defaultdict(set)
    for start, end, filed, form, accn, val in facts["Assets"]:
        assets_by_end[end].add(val)
    index = collections.defaultdict(dict)       # (accn, tag) -> {(start, end): val}
    for tag in INSTANT + FLOW:
        for start, end, filed, form, accn, val in facts.get(tag, []):
            index[(accn, tag)][(start, end)] = val
    dei = collections.defaultdict(dict)
    for tag, lst in rec.get("dei", {}).items():
        for end, filed, form, accn, val in lst:
            if accn not in dei[tag] or end > dei[tag][accn][0]:
                dei[tag][accn] = (end, val)
    sub = rec.get("sub") or {}
    for period_end, f in first.items():
        accn = f["accn"]
        row = {"cik": rec["cik"], "name": rec["name"], "sic": sub.get("sic") or None,
               "sic_description": sub.get("sicDescription") or None, "state_inc": sub.get("stateOfIncorporation") or None,
               "period_end": period_end, "filed": f["filed"], "lag_days": f["lag_days"], "form": f["form"], "accn": accn,
               "n_annual_filings_for_period": sum(1 for g in filing.values() if g["period_end"] == period_end),
               "assets_changed_later": len(assets_by_end[period_end]) > 1}
        for tag in INSTANT:
            row[tag] = next((v for (s, e), v in index[(accn, tag)].items() if e == period_end), None)
        flow_days = None
        for tag in FLOW:
            val = None
            for (s, e), v in index[(accn, tag)].items():
                if e != period_end or not s:
                    continue
                days = (D(e) - D(s)).days
                if FULL_YEAR[0] <= days <= FULL_YEAR[1]:
                    val, flow_days = v, days
            row[tag] = val
        row["flow_days"] = flow_days                # None = no full-year income figure (often a transition period)
        row["public_float"] = dei["EntityPublicFloat"].get(accn, (None, None))[1]
        row["public_float_date"] = dei["EntityPublicFloat"].get(accn, (None, None))[0]
        row["shares_outstanding"] = dei["EntityCommonStockSharesOutstanding"].get(accn, (None, None))[1]
        rows.append(row)

df = pd.DataFrame(rows)
for c in ("period_end", "filed", "public_float_date"):
    df[c] = pd.to_datetime(df[c], errors="coerce")
num = INSTANT + FLOW + ["public_float", "shares_outstanding"]
df[num] = df[num].apply(pd.to_numeric, errors="coerce").astype("float64")
df = df.sort_values(["cik", "period_end"]).reset_index(drop=True)
df.to_parquet(OUT, index=False)

by_year = df.groupby(df["filed"].dt.year).agg(rows=("cik", "size"), firms=("cik", "nunique"))
cover = (df[num].notna().mean() * 100).round(1).sort_values(ascending=False)
summary = {
    "source_status": dict(status), "filings_skipped": dict(skipped),
    "rows": int(len(df)), "firms": int(df["cik"].nunique()),
    "rows_by_filing_year": {int(k): int(v) for k, v in by_year["rows"].items()},
    "firms_by_filing_year": {int(k): int(v) for k, v in by_year["firms"].items()},
    "lag_days_quantiles": {str(q): float(df["lag_days"].quantile(q)) for q in (0.05, 0.25, 0.5, 0.75, 0.95, 0.99)},
    "share_assets_changed_later_pct": round(float(df["assets_changed_later"].mean() * 100), 2),
    "share_no_full_year_income_pct": round(float(df["flow_days"].isna().mean() * 100), 2),
    "share_no_sic_pct": round(float(df["sic"].isna().mean() * 100), 2),
    "coverage_pct": {k: float(v) for k, v in cover.items()},
}
json.dump(summary, open(OUT.replace(".parquet", "_summary.json"), "w"), indent=1)
print("source:", dict(status))
print("rows", len(df), "| firms", df["cik"].nunique(), "| filings skipped", dict(skipped))
print(by_year.to_string())
print("lag days:", summary["lag_days_quantiles"])
print("assets changed in a later report:", summary["share_assets_changed_later_pct"], "%")
print("coverage %:\n", cover.to_string())
