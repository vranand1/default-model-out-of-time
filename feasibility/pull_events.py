"""Pull every 8-K tagged Item 1.03 (bankruptcy or receivership) from SEC full-text search.

Output: events_raw.json, one record per main 8-K document tagged 1.03.
The client name is generic on purpose: no personal contact detail is sent.
"""
import json
import time
import urllib.parse
import urllib.request
from datetime import date

import os as _os
_contact = _os.environ.get("SEC_CONTACT", "").strip()
if not _contact:
    raise SystemExit('Set SEC_CONTACT to a contact e-mail address first, for example:  SEC_CONTACT="you@example.com" python ' + _os.path.basename(__file__))
UA = f"credit-research-script/0.1 ({_contact})"
BASE = "https://efts.sec.gov/LATEST/search-index"
START_YEAR, END = 2009, date(2026, 11, 19)


def get(params: dict) -> dict:
    url = BASE + "?" + urllib.parse.urlencode(params)
    for attempt in range(5):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as r:
                return json.load(r)
        except Exception as e:  # network hiccup or throttle: back off and retry
            time.sleep(2 + 3 * attempt)
            last = e
    raise last


def quarters():
    for y in range(START_YEAR, END.year + 1):
        for a, b in (("01-01", "03-31"), ("04-01", "06-30"), ("07-01", "09-30"), ("10-01", "12-31")):
            if date.fromisoformat(f"{y}-{a}") <= END:
                yield f"{y}-{a}", f"{y}-{b}"


out, log = [], []
for s, e in quarters():
    frm, total, kept = 0, None, 0
    while total is None or frm < total:
        d = get({"q": '"Item 1.03"', "forms": "8-K", "dateRange": "custom", "startdt": s, "enddt": e, "from": frm})
        total = d["hits"]["total"]["value"]
        hits = d["hits"]["hits"]
        if not hits:
            break
        for h in hits:
            x = h["_source"]
            if x.get("file_type") in ("8-K", "8-K/A") and "1.03" in (x.get("items") or []):
                out.append({k: x.get(k) for k in ("adsh", "ciks", "display_names", "file_date", "form", "items", "sics", "period_ending")})
                kept += 1
        frm += len(hits)
        time.sleep(0.15)
    log.append((s, total, kept))
    print(s, "docs", total, "tagged 1.03", kept, flush=True)

json.dump(out, open("events_raw.json", "w"))
print("total tagged filings", len(out))
