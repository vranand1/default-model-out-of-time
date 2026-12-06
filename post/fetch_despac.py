"""Fetch the EDGAR submissions file of every holdout registrant, for the de-SPAC flag of row (n) of Table IA.C1
(holdout_posthoc_q_despac.py; the row was (q) before the table was relettered).

For each of the 5,250 registrants with a holdout firm-year this script saves, from the EDGAR submissions files, the
registrant's former names (with their dates), its current SIC code, and the list of everything it filed with the SEC
(form, filing date and the 8-K items), including the older filings past the most recent 1,000. No default flag is read,
and nothing in test/ is run, imported or opened. The author approved this fetch after the holdout evaluation.

sec.gov wants a contact address from automated clients. Set it yourself before running:

    SEC_CONTACT="you@example.com" python fetch_despac.py

About 5,300 requests at no more than 8 a second (about twelve minutes). It resumes where it stopped.
Output: ../despac/submissions/<cik>.json
"""
import json
import os
import sys
import time
import urllib.error
import urllib.request

import pandas as pd

contact = os.environ.get("SEC_CONTACT", "").strip()
if "@" not in contact:
    sys.exit('Set SEC_CONTACT to a contact email first, for example:\n  SEC_CONTACT="you@example.com" python fetch_despac.py')
UA = f"credit-research-script/0.1 ({contact})"
HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(HERE, "..")
OUT = os.path.join(UP, "despac", "submissions")
os.makedirs(OUT, exist_ok=True)
assert not any("test" in m.split(".") for m in sys.modules), "nothing from test/ is imported"

S = pd.read_parquet(os.path.join(UP, "model", "scored.parquet"), columns=["cik", "split"])
assert "default_flag" not in S.columns
ciks = sorted(S.loc[S["split"].eq("test"), "cik"].astype(int).unique())
assert len(ciks) == 5250, "the holdout registrants of Table 3"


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
    keys = ["form", "filingDate", "items"]
    n = len(block.get("form", []))
    return [{k: (block.get(k) or [""] * n)[i] for k in keys} for i in range(n)]


tick = 0.0
for j, c in enumerate(ciks):
    path = os.path.join(OUT, f"{c:010d}.json")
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
    s = sub or {}
    json.dump({"cik": int(c), "found": sub is not None, "name": s.get("name", ""), "sic": s.get("sic", ""),
               "sicDescription": s.get("sicDescription", ""), "formerNames": s.get("formerNames", []), "filings": rows},
              open(path, "w"))
    if (j + 1) % 250 == 0:
        print(f"{j + 1} of {len(ciks)}", flush=True)
print(f"done: {len(ciks)} registrants in {OUT}")
