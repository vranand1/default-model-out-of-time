"""For every firm with an Item 1.03 8-K, pull its XBRL facts and keep the few tags a ratio model needs.

Output: facts.jsonl, one line per firm: {"cik", "status", "facts": {tag: [[end, filed, form, val], ...]}}.
Safe to rerun: firms already in the file are skipped.
"""
import json
import os
import time
import urllib.error
import urllib.request

import os as _os
_contact = _os.environ.get("SEC_CONTACT", "").strip()
if not _contact:
    raise SystemExit('Set SEC_CONTACT to a contact e-mail address first, for example:  SEC_CONTACT="you@example.com" python ' + _os.path.basename(__file__))
UA = f"credit-research-script/0.1 ({_contact})"
TAGS = [
    "Assets", "Liabilities", "StockholdersEquity", "LiabilitiesAndStockholdersEquity",
    "AssetsCurrent", "LiabilitiesCurrent", "CashAndCashEquivalentsAtCarryingValue",
    "NetIncomeLoss", "ProfitLoss", "OperatingIncomeLoss", "InterestExpense",
    "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerExcludingAssessedTax",
    "LongTermDebt", "LongTermDebtNoncurrent", "DebtCurrent", "OperatingLeaseLiability",
]

events = json.load(open("events_raw.json"))
ciks = sorted({c for e in events for c in e["ciks"]})
done = set()
if os.path.exists("facts.jsonl"):
    done = {json.loads(line)["cik"] for line in open("facts.jsonl")}

with open("facts.jsonl", "a") as out:
    for i, cik in enumerate(ciks):
        if cik in done:
            continue
        url = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
        rec = {"cik": cik, "status": "ok", "facts": {}}
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=90) as r:
                    d = json.load(r)
                gaap = d.get("facts", {}).get("us-gaap", {})
                for tag in TAGS:
                    rows = []
                    for unit, facts in gaap.get(tag, {}).get("units", {}).items():
                        if unit != "USD":
                            continue
                        for f in facts:
                            if f.get("form", "").startswith(("10-K", "10-Q")):
                                rows.append([f.get("start"), f["end"], f["filed"], f["form"], f["val"]])
                    if rows:
                        rec["facts"][tag] = rows
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:  # the firm never filed XBRL financial data
                    rec["status"] = "no_xbrl"
                    break
                rec["status"] = f"http_{e.code}"
                time.sleep(3 + 4 * attempt)
            except Exception as e:
                rec["status"] = f"err_{type(e).__name__}"
                time.sleep(3 + 4 * attempt)
        out.write(json.dumps(rec) + "\n")
        out.flush()
        if i % 100 == 0:
            print(i, len(ciks), flush=True)
        time.sleep(0.12)
print("done", len(ciks))
