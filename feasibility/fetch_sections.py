"""Fetch the Item 1.03 section of the first tagged 8-K of every event whose firm has XBRL statements.

A late petition date can turn an unusable event into a usable one, so this covers every event with
statement data (not only the 641 that looked usable on the uncorrected dates).

Output: sections.json, a list of {id, cik, name, adsh, file_date, report_date, event_date, sic, text}.
Safe to rerun: events already fetched are kept.
"""
import collections
import html
import json
import os
import re
import time
import urllib.request
from datetime import date

import os as _os
_contact = _os.environ.get("SEC_CONTACT", "").strip()
if not _contact:
    raise SystemExit('Set SEC_CONTACT to a contact e-mail address first, for example:  SEC_CONTACT="you@example.com" python ' + _os.path.basename(__file__))
UA = f"credit-research-script/0.1 ({_contact})"
D = date.fromisoformat

raw = json.load(open("events_raw.json"))
have_xbrl = set()
for line in open("facts.jsonl"):
    r = json.loads(line)
    if r["status"] == "ok" and r["facts"].get("Assets"):
        have_xbrl.add(r["cik"])


def name_for(e, cik):
    for n in e["display_names"] or []:
        if cik in n:
            return re.sub(r"\s*\(CIK \d+\)", "", n).strip()
    return (e["display_names"] or [""])[0]


by_cik = collections.defaultdict(list)
for e in raw:
    when = D(e["period_ending"]) if e.get("period_ending") else D(e["file_date"])
    filed = D(e["file_date"])
    if when > filed or (filed - when).days > 60:
        when = filed
    for c in e["ciks"]:
        by_cik[c].append((when, e))

events = []
for c, lst in by_cik.items():
    lst.sort(key=lambda t: t[0])
    last = None
    for when, e in lst:
        if last is None or (when - last).days > 730:
            if when >= date(2010, 1, 1) and c in have_xbrl:
                events.append(dict(id=f"{c}_{when}", cik=c, name=name_for(e, c), adsh=e["adsh"], file_date=e["file_date"],
                                   report_date=e.get("period_ending"), event_date=str(when), sic=(e.get("sics") or [None])[0]))
        last = when
print("events to read:", len(events))

HEAD = re.compile(r"Item\s*1\.03\.?\s*(?:[-–—:.]\s*)?Bankruptcy", re.I)
ANY = re.compile(r"Item\s*1\.03", re.I)
KEY = re.compile(r"voluntary petition|involuntary petition|petition for|Chapter\s*(?:11|7|15)|receiver|liquidat", re.I)


def section(t: str) -> str:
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


done = {}
if os.path.exists("sections.json"):
    done = {r["id"]: r for r in json.load(open("sections.json")) if not r["text"].startswith("FETCH FAILED")}

out = []
for i, ev in enumerate(events):
    if ev["id"] in done:
        out.append(done[ev["id"]])
        continue
    nodash = ev["adsh"].replace("-", "")
    url = f"https://www.sec.gov/Archives/edgar/data/{int(ev['cik'])}/{nodash}/{ev['adsh']}.txt"
    text = None
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-160000"})
            text = section(urllib.request.urlopen(req, timeout=60).read().decode("latin-1"))
            break
        except Exception as ex:
            text = f"FETCH FAILED {ex}"
            time.sleep(3 + 4 * attempt)
    out.append(dict(ev, text=text))
    if i % 50 == 0:
        json.dump(out, open("sections.json", "w"))
        print(i, len(events), flush=True)
    time.sleep(0.15)
json.dump(out, open("sections.json", "w"))
print("fetched", len(out), "failed", sum(r["text"].startswith("FETCH FAILED") for r in out))
