"""Facts about the data asked for by a third referee. No default flag is read.

    python data_notes.py           writes data_notes.csv (a few seconds)

1. Interest expense in 2025: the share of rows of each observation year that carry each interest tag the panel reads,
   beside operating profit and interest paid, to show which tag changed.
2. Rows filed more than 730 days after their registrant's own default event (firms that re-emerged), which the
   sample keeps.
3. The bound on the label error rate at a joint confidence of 95% (97.5% for each stratum), beside the 90% bound.
"""
import json
import os

import pandas as pd
from scipy.stats import beta

HERE = os.path.dirname(os.path.abspath(__file__))
R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"),
                    columns=["cik", "filed", "obs_year", "InterestExpense", "InterestExpenseDebt", "InterestAndDebtExpense",
                             "InterestPaidNet", "item_intexp", "item_ebit", "int_cover"])
rows = []
g = R.groupby("obs_year")
for tag, label in (("InterestExpense", "InterestExpense tag"), ("item_intexp", "an interest expense (any of the three tags)"),
                   ("InterestPaidNet", "interest paid"), ("item_ebit", "operating profit"), ("int_cover", "interest cover")):
    share = 100 * g[tag].apply(lambda s: s.notna().mean())
    for y in (2024, 2025):
        rows.append((f"rows of {y} with {label} (per cent)", round(float(share.loc[y]), 1), ""))
    rows.append((f"rows of 2012 to 2024 with {label}, lowest year (per cent)", round(float(share.loc[:2024].min()), 1), ""))

ev = pd.DataFrame(json.load(open(os.path.join(HERE, "..", "feasibility", "events_clean.json"))))
ev["event"] = pd.to_datetime(ev["event"])
duplicate = ev["dup_same_firm"] | ev["dup_coregistrant"] | ev["dup_family"]
events = ev[ev["is_default"] & ~duplicate][["cik", "event"]]
m = R[["cik", "filed"]].reset_index().merge(events, on="cik")
after = m[(m["filed"] - m["event"]).dt.days > 730]
rows.append(("sample rows filed more than 730 days after their registrant's own default event", int(after["index"].nunique()), ""))
rows.append(("registrants of those rows", int(after["cik"].nunique()), ""))

U = lambda k, n, q: float(beta.ppf(q, k + 1, n - k))
for q, label in ((0.95, "90"), (0.975, "95")):
    a, b = U(2, 59, q), U(0, 15, q)
    rows.append((f"label error bound at a joint confidence of {label}%: routine stratum limit (per cent)", round(100 * a, 2), ""))
    rows.append((f"label error bound at a joint confidence of {label}%: unusual stratum limit (per cent)", round(100 * b, 2), ""))
    rows.append((f"label error bound at a joint confidence of {label}% (per cent)", round(100 * (770 / 912 * a + 142 / 912 * b), 2), ""))

out = pd.DataFrame(rows, columns=["count", "value", "note"])
out.to_csv(os.path.join(HERE, "data_notes.csv"), index=False)
print(out.to_string(index=False))
