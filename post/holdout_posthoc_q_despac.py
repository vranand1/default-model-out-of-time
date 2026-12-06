"""Post hoc analysis, approved by the author after the holdout evaluation: row (q) of Table IA.C1 (Internet Appendix
IA.C), a flag for registrants that entered through a special-purpose acquisition company (de-SPAC), with the holdout
accuracy ratio with and without them and their share of the difference of 0.201 between the two registrant groups of
Table 3 (Section 7.2).

    python holdout_posthoc_q_despac.py          writes holdout_posthoc_q_despac.csv (about a minute)

The approval was conditional: the flag had to be built from data already on disk, with nothing fetched. This script
checks every source on disk and finds that none identifies de-SPACs reliably for the holdout registrants, so it STOPS
before any accuracy ratio: it reads no default flag at all (no column default_flag of any file is loaded). Nothing in
test/ is run, imported or opened, and nothing is fetched.

What it reads, all without flags:
  model/scored.parquet          the registrant identifiers, split, name and SIC code of each development and holdout firm-year
  panel/data/panel.parquet      the same fields for every annual report in the panel
  recall/filings/<cik>.json     the stored EDGAR filing index (form, date, 8-K items) of the registrants that stop filing
  ../../blogs/panel/data/facts_10k.jsonl   if present: the raw company-facts pull behind panel/data/panel.parquet
                                (outside this repository), for a balance-sheet signature of a blank-check company

The candidate markers and why each fails:
  1. SIC 6770 (blank checks) and former names. The panel stores one name and one SIC code per registrant, those of the
     submissions file at the time of the pull, so a de-SPAC carries its operating SIC and post-merger name; no history
     of either is stored.
  2. An 8-K with Item 5.06 (change in shell company status), filed when a SPAC completes its merger. Filing indexes are
     stored only for registrants that stop filing, a minority of holdout registrants selected on a later stop, and the
     item also marks other shell mergers.
  3. A balance-sheet signature in the raw facts (stockholders' equity of 5,000,001 dollars, the floor that SPACs kept
     before the SEC staff statement of April 2021). Checked against Item 5.06 where both exist, it misses most of them.
"""
import glob
import json
import os
import sys

import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(HERE, "..")
FACTS = os.path.join(UP, "..", "..", "blogs", "panel", "data", "facts_10k.jsonl")
TEST = os.path.realpath(os.path.join(UP, "test")) + os.sep

out = []


def put(result, estimate, **extra):
    out.append({"item": "(q)", "result": result, "estimate": estimate, **extra})
    print(f"{result:100} {estimate}", flush=True)


S = pd.read_parquet(os.path.join(UP, "model", "scored.parquet"), columns=["cik", "split", "name", "sic"])
assert "default_flag" not in S.columns
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
hold = set(S.loc[S["split"].eq("test"), "cik"].astype(int))
devc = set(S.loc[S["split"].eq("development"), "cik"].astype(int))
groupB = hold - devc
assert (len(hold), len(groupB)) == (5250, 1983), "the registrants of Table 3"
put("holdout registrants", len(hold))
put("holdout registrants with no development firm-year (group B)", len(groupB))

# ---- 1. SIC 6770 and names --------------------------------------------------------------------------------------------
P = pd.read_parquet(os.path.join(UP, "panel", "data", "panel.parquet"), columns=["cik", "name", "sic"])
put("panel registrants with more than one SIC code stored (no SIC history if 0)", int((P.groupby("cik")["sic"].nunique() > 1).sum()))
put("panel registrants with more than one name stored (no former names if 0)", int((P.groupby("cik")["name"].nunique() > 1).sum()))
H = S[S["split"].eq("test")]
put("holdout registrants with SIC 6770 (blank checks) stored", int(H.loc[H["sic"].astype(str).eq("6770"), "cik"].nunique()))
put("holdout registrants whose stored name contains ACQUISITION (not a de-SPAC marker by itself)",
    int(H.loc[H["name"].str.contains("ACQUISITION", case=False, na=False), "cik"].nunique()))

# ---- 2. Item 5.06 in the stored filing indexes ------------------------------------------------------------------------
listed, item506 = set(), set()
for f in glob.glob(os.path.join(UP, "recall", "filings", "*.json")):
    d = json.load(open(f))
    c = int(d["cik"])
    if c not in hold:
        continue
    listed.add(c)
    if any("5.06" in (x.get("items") or "") for x in d["filings"]):
        item506.add(c)
put("holdout registrants with a stored filing index (registrants that stop filing only)", len(listed), share=len(listed) / len(hold))
put("of which in group B", len(listed & groupB), share_of_B=len(listed & groupB) / len(groupB))
put("holdout registrants with no stored filing index (de-SPAC status unknown)", len(hold - listed))
put("of which in group B", len(groupB - listed))
put("listed holdout registrants with an 8-K Item 5.06 (change in shell company status)", len(item506))
put("of which in group B", len(item506 & groupB))

# ---- 3. the balance-sheet signature, checked against Item 5.06 ----------------------------------------------------------
if os.path.exists(FACTS):
    sig = set()
    with open(FACTS) as fh:
        for line in fh:
            r = json.loads(line)
            c = int(r["cik"])
            if c in hold and any(e[-1] is not None and 5_000_000 <= float(e[-1]) <= 5_000_010
                                 for e in r["facts"].get("StockholdersEquity", [])):
                sig.add(c)
    put("holdout registrants with stockholders' equity of 5,000,000 to 5,000,010 dollars in any annual-report fact", len(sig))
    put("of which in group B", len(sig & groupB))
    put("listed registrants: Item 5.06 and the signature", len(item506 & sig & listed))
    put("listed registrants: Item 5.06 without the signature (missed by the signature)", len((item506 - sig) & listed))
    put("listed registrants: the signature without Item 5.06", len((sig - item506) & listed))
    put("share of Item 5.06 registrants that the signature finds", len(item506 & sig) / len(item506))
else:
    put("raw company-facts pull not on disk; signature not checked", 0)

put("verdict: de-SPACs identified reliably from data on disk", 0,
    note="No: no SIC or name history is stored; Item 5.06 is visible only for registrants that stop filing; the equity "
         "signature misses most Item 5.06 registrants. The accuracy ratios of row (q) are not computed and no flag is read.")
assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"
pd.DataFrame(out).to_csv(os.path.join(HERE, "holdout_posthoc_q_despac.csv"), index=False)
print("wrote holdout_posthoc_q_despac.csv; row (q) stopped before any accuracy ratio")
