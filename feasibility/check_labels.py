"""Check the reading labels: agreement between two independent readers, and against the hand-read sample."""
import collections
import glob
import json

main = {}
for p in sorted(glob.glob("labels/batch_[0-9][0-9].json")):
    for lab in json.load(open(p)):
        main[lab["id"]] = lab
over = {lab["id"]: lab for lab in json.load(open("labels/batch_overlap.json"))}
both = [i for i in over if i in main]
print("labelled", len(main), "| read twice", len(both))


def is_reg(l):
    return l["debtor"] == "registrant"


for field in ("debtor", "proceeding", "stage", "petition_date"):
    agree = sum(main[i].get(field) == over[i].get(field) for i in both)
    print(f"  {field:14s} agree {agree}/{len(both)} = {agree/len(both):.0%}")
a = sum(is_reg(main[i]) == is_reg(over[i]) for i in both)
print(f"  registrant vs not agree {a}/{len(both)} = {a/len(both):.0%}")
tab = collections.Counter((main[i]["debtor"], over[i]["debtor"]) for i in both if main[i]["debtor"] != over[i]["debtor"])
print("  debtor disagreements (first reader, second reader):", dict(tab))
secs = {s["id"]: s for s in json.load(open("sections.json"))}
print("\ndisagreements on registrant vs not:")
for i in both:
    if is_reg(main[i]) != is_reg(over[i]):
        print(f"  {i} {secs[i]['name'][:40]:40s} | A: {main[i]['debtor']} | B: {over[i]['debtor']}")
print("\npetition date disagreements where both are registrant:")
for i in both:
    if is_reg(main[i]) and is_reg(over[i]) and main[i].get("petition_date") != over[i].get("petition_date"):
        print(f"  {i} {secs[i]['name'][:34]:34s} | A: {main[i].get('petition_date')} {main[i]['stage']} | B: {over[i].get('petition_date')} {over[i]['stage']}")

gold = json.load(open("gold_hand.json"))
got = [g for g in gold if g["id"] in main]
ok = sum((g["debtor"] == "registrant") == is_reg(main[g["id"]]) for g in got)
print(f"\nhand-read sample: {len(got)} of {len(gold)} labelled | registrant vs not matches my reading {ok}/{len(got)}")
for g in got:
    m = main[g["id"]]
    if (g["debtor"] == "registrant") != is_reg(m) or (g["petition_date"] and g["petition_date"] != m.get("petition_date")):
        print(f"  {g['id']} {g['name'][:36]:36s} | hand: {g['debtor']} {g['petition_date']} | reader: {m['debtor']} {m.get('petition_date')} {m['stage']}")
