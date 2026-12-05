"""List every SEC registrant that ever reported total assets in XBRL.

Source: SEC's frames API, one request per calendar quarter end from 2009 on. A frame holds one fact
per entity whose balance-sheet date falls near that quarter end, so the union over all quarters
covers every fiscal-year-end month. Output: data/filers.json (list of 10-digit CIK strings).
"""
import json
import time
import urllib.error
import urllib.request

import os as _os
_contact = _os.environ.get("SEC_CONTACT", "").strip()
if not _contact:
    raise SystemExit('Set SEC_CONTACT to a contact e-mail address first, for example:  SEC_CONTACT="you@example.com" python ' + _os.path.basename(__file__))
UA = f"credit-research-script/0.1 ({_contact})"
ciks, log = {}, []
for year in range(2009, 2027):
    for q in (1, 2, 3, 4):
        frame = f"CY{year}Q{q}I"
        url = f"https://data.sec.gov/api/xbrl/frames/us-gaap/Assets/USD/{frame}.json"
        n = 0
        for attempt in range(4):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=90) as r:
                    d = json.load(r)
                for row in d["data"]:
                    ciks[f"{row['cik']:010d}"] = row["entityName"]
                n = len(d["data"])
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:      # a quarter with no data yet
                    break
                time.sleep(3 + 4 * attempt)
            except Exception:
                time.sleep(3 + 4 * attempt)
        log.append((frame, n))
        print(frame, n, len(ciks), flush=True)
        time.sleep(0.2)
json.dump(sorted(ciks), open("data/filers.json", "w"))
json.dump(log, open("data/filers_log.json", "w"))
print("registrants", len(ciks))
