"""Fetch what the 'intention is not an event' rule needs (23 Nov 2026).

Six first tagged filings report only an intention or a board authorisation to file (labels/intention.json).
If such a filing is not an event, the event has to come from a later tagged filing by the same registrant.
This script fetches the Item 1.03 section of every later tagged filing within 730 days of those six.

    SEC_CONTACT="you@example.com" python fetch_intention.py

Output: sections_later_intention.json (same fields as sections_later.json).
With WIDE=id1,id2 it instead prints the sentences of the 8-K itself (not its exhibits) that mention a petition
in the named first filings, for excerpts that were cut before the key sentence. WIDE_OUT=path also saves them.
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
    sys.exit("Set SEC_CONTACT to a contact email first.")
UA = f"credit-research-script/0.1 ({contact})"
D = date.fromisoformat

HEAD = re.compile(r"Item\s*1\.03\.?\s*(?:[-–—:.]\s*)?Bankruptcy", re.I)
ANY = re.compile(r"Item\s*1\.03", re.I)
KEY = re.compile(r"voluntary petition|involuntary petition|petition for|Chapter\s*(?:11|7|15)|receiver|liquidat", re.I)


def clean(t):
    t = html.unescape(re.sub(r"<[^>]+>", " ", t))
    return re.sub(r"\s+", " ", t)


def section(t):                     # identical to fetch_sections.py and fetch_later.py
    t = clean(t)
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


def get(cik, adsh):
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{adsh.replace('-', '')}/{adsh}.txt"
    for attempt in range(4):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Range": "bytes=0-200000"})
            return urllib.request.urlopen(req, timeout=60).read().decode("latin-1")
        except Exception as ex:
            err = f"FETCH FAILED {ex}"
            time.sleep(3 + 4 * attempt)
    return err


secs = {s["id"]: s for s in json.load(open("sections.json"))}
wide = [i for i in os.environ.get("WIDE", "").split(",") if i]
if wide:
    ABBR = re.compile(r"\b(Inc|Corp|Ltd|Co|No|Nos|L\.P|U\.S|N\.A|S\.A|B\.V|N\.V|et al|Mr|Ms|Dr|St)\.")
    PET = re.compile(r"[^.;]{0,700}\b(?:voluntary petitions?|involuntary petitions?|Chapter (?:11|7) Cases?|Bankruptcy Petitions?|Petition Date|chapter 11 cases|bankruptcy proceeding|liquidation petition|chapter 7 bankruptcy|Chapter 11 reorganization|Initial Order)\b[^.;]{0,500}[.;]")
    VERB = re.compile(r"\bfiled\b|\bcommenced\b|intends?\b|expects?\b|anticipat|will file|not yet|decided|authorized|entered into the|issued", re.I)
    found = {}
    for i in wide:
        s = secs[i]
        body = clean(get(s["cik"], s["adsh"]))
        cut = re.search(r"\bSIGNATURES?\b\s+Pursuant", body)
        body = body[: cut.start()] if cut else body          # the 8-K itself, not its exhibits
        body = ABBR.sub(lambda m: m.group(0).replace(".", "\u00a7"), body)     # do not split a sentence at "Inc."
        hits = []
        for m in PET.finditer(body):
            t = m.group(0).strip().replace("\u00a7", ".")
            if VERB.search(t) and t not in hits:
                hits.append(t)
        found[i] = hits[:5]
        print(f"\n### {i} {s['name']} filed {s['file_date']}")
        for t in found[i]:
            print("  -", t)
        time.sleep(0.4)
    if os.environ.get("WIDE_OUT"):
        json.dump(found, open(os.environ["WIDE_OUT"], "w"), indent=1)
    sys.exit()

raw = json.load(open("events_raw.json"))
by_cik = collections.defaultdict(list)
for r in raw:
    for c in r["ciks"]:
        by_cik[c].append(r)
out = []
for lab in json.load(open("labels/intention.json")):
    e = secs[lab["id"]]
    first = D(e["file_date"])
    for r in sorted(by_cik[e["cik"]], key=lambda r: r["file_date"]):
        if r["adsh"] != e["adsh"] and 0 < (D(r["file_date"]) - first).days <= 730:
            text = get(e["cik"], r["adsh"])
            text = text if text.startswith("FETCH FAILED") else section(text)
            out.append(dict(id=f"{e['cik']}_{r['file_date']}_later", first_id=e["id"], cik=e["cik"], name=e["name"], adsh=r["adsh"],
                            file_date=r["file_date"], report_date=r.get("period_ending"), first_debtor="registrant", text=text))
            print(len(out), e["name"][:40], r["file_date"], "ok" if not text.startswith("FETCH FAILED") else text[:60], flush=True)
            time.sleep(0.4)
json.dump(out, open("sections_later_intention.json", "w"), indent=1)
print("fetched", len(out), "| failed", sum(r["text"].startswith("FETCH FAILED") for r in out))
