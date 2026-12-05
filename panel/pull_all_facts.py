"""Pull annual-report facts for every registrant in data/filers.json from SEC's data API.

For each firm: its XBRL facts (kept: the tags below, annual-report forms only, with the filing id of
every filing that reported them) and, if it ever filed an annual report, its industry code and state.
Output: data/facts_10k.jsonl, one line per firm. Safe to rerun: firms already written are skipped.
"""
import json
import os
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import os as _os
_contact = _os.environ.get("SEC_CONTACT", "").strip()
if not _contact:
    raise SystemExit('Set SEC_CONTACT to a contact e-mail address first, for example:  SEC_CONTACT="you@example.com" python ' + _os.path.basename(__file__))
UA = f"credit-research-script/0.1 ({_contact})"
RATE = 6.0                      # requests per second across all threads (SEC's stated limit is 10)
TAGS = [
    # balance sheet
    "Assets", "AssetsCurrent", "Liabilities", "LiabilitiesCurrent", "StockholdersEquity",
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "LiabilitiesAndStockholdersEquity",
    "CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    "RetainedEarningsAccumulatedDeficit", "AccountsReceivableNetCurrent", "InventoryNet", "AccountsPayableCurrent",
    "LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings",
    "DebtLongtermAndShorttermCombinedAmount", "OperatingLeaseLiability", "OperatingLeaseLiabilityNoncurrent",
    "OperatingLeaseLiabilityCurrent",
    # income statement
    "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenueFromContractWithCustomerIncludingAssessedTax", "NetIncomeLoss", "ProfitLoss", "OperatingIncomeLoss",
    "InterestExpense", "InterestExpenseDebt", "InterestAndDebtExpense", "IncomeTaxExpenseBenefit",
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
    # cash flow
    "NetCashProvidedByUsedInOperatingActivities", "InterestPaidNet", "PaymentsToAcquirePropertyPlantAndEquipment",
]
DEI = {"EntityPublicFloat": "USD", "EntityCommonStockSharesOutstanding": "shares"}
SUB_KEYS = ["sic", "sicDescription", "stateOfIncorporation", "fiscalYearEnd", "category", "entityType", "tickers", "exchanges"]

lock = threading.Lock()
next_slot = [time.time()]
pause_until = [0.0]


def get(url):
    """One rate-limited GET. Returns (status, parsed json or None)."""
    for attempt in range(5):
        with lock:
            now = time.time()
            slot = max(next_slot[0], now, pause_until[0])
            next_slot[0] = slot + 1.0 / RATE
        time.sleep(max(0.0, slot - time.time()))
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "gzip"})
            with urllib.request.urlopen(req, timeout=120) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    import gzip
                    raw = gzip.decompress(raw)
            return "ok", json.loads(raw)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return "404", None
            if e.code in (403, 429):                  # asked to slow down: everyone waits
                with lock:
                    pause_until[0] = time.time() + 120 * (attempt + 1)
            status = f"http_{e.code}"
        except Exception as e:
            status = f"err_{type(e).__name__}"
        time.sleep(2 + 3 * attempt)
    return status, None


def annual(form):
    return form.startswith("10-K")


def one(cik):
    rec = {"cik": cik, "status": "ok", "name": None, "facts": {}, "dei": {}, "sub": {}}
    st, d = get(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json")
    if d is None:
        rec["status"] = "no_xbrl" if st == "404" else st
        return rec
    rec["name"] = d.get("entityName")
    gaap = d.get("facts", {}).get("us-gaap", {})
    for tag in TAGS:
        rows = [[f.get("start"), f["end"], f["filed"], f["form"], f["accn"], f["val"]]
                for f in gaap.get(tag, {}).get("units", {}).get("USD", []) if annual(f.get("form", ""))]
        if rows:
            rec["facts"][tag] = rows
    for tag, unit in DEI.items():
        rows = [[f["end"], f["filed"], f["form"], f["accn"], f["val"]]
                for f in d.get("facts", {}).get("dei", {}).get(tag, {}).get("units", {}).get(unit, []) if annual(f.get("form", ""))]
        if rows:
            rec["dei"][tag] = rows
    if "Assets" not in rec["facts"]:
        rec["status"] = "no_annual_report"
        return rec
    st, s = get(f"https://data.sec.gov/submissions/CIK{cik}.json")
    if s is None:
        rec["sub_status"] = st
    else:
        rec["sub"] = {k: s.get(k) for k in SUB_KEYS}
    return rec


ciks = json.load(open("data/filers.json"))
path = "data/facts_10k.jsonl"
done = set()
if os.path.exists(path):
    for line in open(path):
        r = json.loads(line)
        if r["status"] in ("ok", "no_xbrl", "no_annual_report"):
            done.add(r["cik"])
todo = [c for c in ciks if c not in done]
print("registrants", len(ciks), "| already done", len(done), "| to do", len(todo), flush=True)
t0 = time.time()
with open(path, "a") as out, ThreadPoolExecutor(8) as pool:
    for i, rec in enumerate(pool.map(one, todo), 1):
        out.write(json.dumps(rec) + "\n")
        if i % 250 == 0:
            out.flush()
            print(i, len(todo), f"{time.time() - t0:.0f}s", flush=True)
print("done", len(todo), f"{time.time() - t0:.0f}s")
