"""Fetch the filing index of every registrant that stops filing (Table 12, Panel D), for the recall audit (recall_audit.py).

A stop is a registrant's last annual report in the panel followed by at least 24 months with no annual report up to
19 November 2026, in either period, defined from the filing records alone (as populations_and_stops.py). For each such registrant
this script saves the list of everything it filed with the SEC (form, filing date, and the 8-K items), from the
EDGAR submissions files. No default flag is read.

sec.gov wants a contact address from automated clients. Set it yourself before running:

    SEC_CONTACT="you@example.com" python fetch_recall.py

About 4,000 requests at no more than 8 a second (about ten minutes). It resumes where it stopped.
Output: ../recall/stops.csv and ../recall/filings/<cik>.json
"""
import json
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

contact = os.environ.get("SEC_CONTACT", "").strip()
if "@" not in contact:
    sys.exit('Set SEC_CONTACT to a contact email first, for example:\n  SEC_CONTACT="you@example.com" python fetch_recall.py')
UA = f"credit-research-script/0.1 ({contact})"
HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(HERE, "..")
OUT = os.path.join(UP, "recall")
END = pd.Timestamp("2026-11-19")
os.makedirs(os.path.join(OUT, "filings"), exist_ok=True)

# ---- the stops, with no flag (as populations_and_stops.py) ------------------------------------------------------------------------------
S = pd.read_parquet(os.path.join(UP, "model", "scored.parquet"), columns=["cik", "period_end", "filed", "split", "pd", "pd_left_out"])
assert "default_flag" not in S.columns
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
panel = pd.read_parquet(os.path.join(UP, "panel", "data", "panel.parquet"), columns=["cik", "filed"])
last = panel.assign(c=panel["cik"].astype(int)).groupby("c")["filed"].max()
filed = pd.to_datetime(S["filed"])
S["is_last"] = filed.values == pd.to_datetime(S["cik"].astype(int).map(last)).values
S["stop"] = S["is_last"] & ((END - filed).dt.days >= 730)
stops = S[S["stop"]].copy()
print(stops["split"].value_counts().to_dict(), "(Table 12 Panel D: 2,359 and 1,392)")
stops[["cik", "period_end", "filed", "split"]].to_csv(os.path.join(OUT, "stops.csv"), index=False)


def get(url):
    for attempt in range(6):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Encoding": "identity"})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            time.sleep(2 + 3 * attempt)
        except Exception:
            time.sleep(2 + 3 * attempt)
    raise SystemExit(f"could not fetch {url}")


def columns(block):
    keys = ["form", "filingDate", "items", "accessionNumber"]
    n = len(block.get("form", []))
    return [{k: (block.get(k) or [""] * n)[i] for k in keys} for i in range(n)]


tick = 0.0
ciks = sorted(stops["cik"].astype(int).unique())
for j, c in enumerate(ciks):
    path = os.path.join(OUT, "filings", f"{c:010d}.json")
    if os.path.exists(path):
        continue
    time.sleep(max(0.0, 0.125 - (time.time() - tick)))
    tick = time.time()
    sub = get(f"https://data.sec.gov/submissions/CIK{c:010d}.json")
    rows = []
    if sub is not None:
        rows = columns(sub["filings"]["recent"])
        for extra in sub["filings"].get("files", []):        # older filings, past the most recent 1,000
            time.sleep(0.125)
            more = get(f"https://data.sec.gov/submissions/{extra['name']}")
            if more is not None:
                rows += columns(more)
    json.dump({"cik": int(c), "found": sub is not None, "name": (sub or {}).get("name", ""), "filings": rows}, open(path, "w"))
    if (j + 1) % 200 == 0:
        print(f"{j + 1} of {len(ciks)}", flush=True)
print(f"done: {len(ciks)} registrants in {os.path.join(OUT, 'filings')}")
