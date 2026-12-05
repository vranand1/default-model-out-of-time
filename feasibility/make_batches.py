"""Split the fetched sections into reading batches, plus one overlap batch read twice to measure agreement.

Also writes gold_hand.json: the 30 events read by hand before any batch was labelled.
"""
import json
import os
import random
import textwrap

import glob
import sys
if glob.glob("labels/batch_*.json"):
    sys.exit("labels already exist: re-running would reshuffle the batches they were made from")

secs = [s for s in json.load(open("sections.json")) if not s["text"].startswith("FETCH FAILED")]
random.seed(15559)
random.shuffle(secs)
os.makedirs("batches", exist_ok=True)
os.makedirs("labels", exist_ok=True)


def write(path, recs):
    with open(path, "w") as f:
        for k, s in enumerate(recs, 1):
            f.write(f"=== RECORD {k} of {len(recs)} ===\n")
            f.write(f"id: {s['id']}\nname: {s['name']}\n8-K report date: {s['report_date']}\ntext:\n")
            f.write("\n".join(textwrap.wrap(s["text"], 170)) + "\n\n")


SIZE = 100
n = 0
for i in range(0, len(secs), SIZE):
    n += 1
    write(f"batches/batch_{n:02d}.txt", secs[i:i + SIZE])
overlap = random.sample(secs, 80)
write("batches/batch_overlap.txt", overlap)
json.dump([s["id"] for s in overlap], open("batches/overlap_ids.json", "w"))
print("records", len(secs), "| batches", n, "| overlap", len(overlap))

# hand labels made on 2026-11-19 from sample30.json, before the batches were read
hand = {8: "subsidiary_only", 9: "subsidiary_only", 16: "affiliate_only", 21: "not_an_event", 28: "subsidiary_only", 30: "not_an_event"}
gold = []
# sample30.json was a scratch file of the 30 sampled events; gold_hand.json is the kept record
for k, r in enumerate(json.load(open("sample30.json")) if os.path.exists("sample30.json") else [], 1):
    gold.append({"id": f"{r['cik']}_{r['event']}", "name": r["name"], "debtor": hand.get(k, "registrant"),
                 "petition_date": "2020-11-01" if k == 25 else None})
if gold:
    json.dump(gold, open("gold_hand.json", "w"), indent=1)
else:
    gold = json.load(open("gold_hand.json"))
ids = {s["id"] for s in secs}
print("gold records present in batches:", sum(g["id"] in ids for g in gold), "of", len(gold))
