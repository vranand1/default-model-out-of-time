"""Fetch the later tagged filings that the first reading never saw.

A candidate event is a registrant's FIRST tagged filing. When that first filing turned out not to be the
registrant's own proceeding (a subsidiary only, a related party, no event, unclear), a later tagged
filing by the same registrant within 730 days may be the registrant's own petition. This script fetches
the Item 1.03 section of every such later filing so that it can be read against the codebook.

sec.gov's file server wants a contact address from automated clients. Set it yourself before running:

    SEC_CONTACT="you@example.com" python fetch_later.py

Output: sections_later.json (same fields as sections.json, plus first_id = the candidate event it follows).
"""
import collections
import html
import json
import os
import re
import sys
import time
import urllib.request
from datetime import date

contact = os.environ.get("SEC_CONTACT", "").strip()
if "@" not in contact:
    sys.exit('Set SEC_CONTACT to a contact email first, for example:\n  SEC_CONTACT="you@example.com" python fetch_later.py')
UA = f"credit-research-script/0.1 ({contact})"
D = date.fromisoformat

raw = json.load(open("events_raw.json"))
by_cik = collections.defaultdict(list)
for r in raw:
    for c in r["ciks"]:
        by_cik[c].append(r)
todo = []
for e in json.load(open("events_clean.json")):
    if e["is_default"]:
        continue
    first = D(e["file_date"])
    for r in sorted(by_cik[e["cik"]], key=lambda r: r["file_date"]):
        if r["adsh"] != e["adsh"] and 0 < (D(r["file_date"]) - first).days <= 730:
            todo.append(dict(id=f"{e['cik']}_{r['file_date']}_later", first_id=e["id"], cik=e["cik"], name=e["name"], adsh=r["adsh"],
                             file_date=r["file_date"], report_date=r.get("period_ending"), first_debtor=e["debtor"]))
seen, uniq = set(), []
for t in todo:
    if (t["cik"], t["adsh"]) not in seen:
        seen.add((t["cik"], t["adsh"]))
        uniq.append(t)
print("later filings to fetch:", len(uniq), "| registrants:", len({t["cik"] for t in uniq}))

HEAD = re.compile(r"Item\s*1\.03\.?\s*(?:[-–—:.]\s*)?Bankruptcy", re.I)
ANY = re.compile(r"Item\s*1\.03", re.I)
KEY = re.compile(r"voluntary petition|involuntary petition|petition for|Chapter\s*(?:11|7|15)|receiver|liquidat", re.I)


def section(t: str) -> str:            # identical to fetch_sections.py, so readers see the same kind of excerpt
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    t = re.sub(r"\s+", " ", t)
    cut = re.search(r"\bSIGNATURES?\b\s+Pursuant", t)
    body = t[: cut.start()] if cut else t
    m = HEAD.search(body)
    if m:
        main = body[m.start(): m.start() + 1500]
    else:
        m = ANY.search(body)
        i = m.start() if m else 0
        main = body[max(0, i - 400): i + 1100]
    extra = ""
    if "incorporated" in main[:500].lower() or not KEY.search(main):
        k = KEY.search(body)
        if k:
            extra = " [ELSEWHERE IN THE FILING] " + body[max(0, k.start() - 250): k.start() + 650]
    return main + extra


out = []
for i, t in enumerate(uniq):
    url = f"https://www.sec.gov/Archives/edgar/data/{int(t['cik'])}/{t['adsh'].replace('-', '')}/{t['adsh']}.txt"
    text = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-160000"})
            text = section(urllib.request.urlopen(req, timeout=60).read().decode("latin-1"))
            break
        except Exception as ex:
            text = f"FETCH FAILED {ex}"
            time.sleep(3 + 4 * attempt)
    out.append(dict(t, text=text))
    print(i + 1, len(uniq), t["name"][:40], "ok" if not text.startswith("FETCH FAILED") else text[:60], flush=True)
    time.sleep(0.3)
json.dump(out, open("sections_later.json", "w"), indent=1)
print("fetched", len(out), "| failed", sum(r["text"].startswith("FETCH FAILED") for r in out))
