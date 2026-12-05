"""Checks on the panel. Nothing here is written back into it.

1. Does the panel reproduce the feasibility count? Apply the same rule as feasibility/clean_events.py
   (an annual report filed in the 365 days before the event) using the panel's filing dates.
2. How rare is a default? Events per panel row, by year.
3. What kinds of registrant are in the panel? (industry division, size) so the sample filters can be chosen.
"""
import json
import sys

import pandas as pd

P = sys.argv[1] if len(sys.argv) > 1 else "data/panel.parquet"
df = pd.read_parquet(P)
ev = pd.DataFrame(json.load(open("../feasibility/events_clean.json")))
ev["cik"] = ev["cik"].astype(str).str.zfill(10)
ev["event"] = pd.to_datetime(ev["event"])
kept = ev[ev["is_default"] & ~ev["dup_same_firm"] & ~ev["dup_coregistrant"] & ~ev["dup_family"]].copy()
print("distinct default events:", len(kept), "| usable in the feasibility count:", int(kept["usable"].sum()))

# 1. the same rule on the panel's dates
m = kept[["id", "cik", "name", "event", "usable", "obs"]].merge(df[["cik", "filed", "period_end", "Assets"]], on="cik", how="left")
gap = (m["event"] - m["filed"]).dt.days
m["hit"] = (gap > 0) & (gap <= 365)
best = m[m["hit"]].sort_values("filed").groupby("id").tail(1).set_index("id")
kept["usable_panel"] = kept["id"].isin(best.index)
kept["obs_panel"] = kept["id"].map(best["filed"])
kept["assets_panel"] = kept["id"].map(best["Assets"])
print("usable on the panel's dates:", int(kept["usable_panel"].sum()))
print(pd.crosstab(kept["usable"], kept["usable_panel"], rownames=["feasibility"], colnames=["panel"]).to_string())
diff = kept[kept["usable"] != kept["usable_panel"]]
print("disagreements:", len(diff))
print(diff[["id", "name", "event", "usable", "obs", "usable_panel", "obs_panel"]].head(25).to_string())
print("default firms with no row in the panel at all:", int((~kept["cik"].isin(df["cik"])).sum()))

# 2. base rate by observation year (rows filed in that year; events in the following 365 days)
use = kept[kept["usable_panel"]]
rows_y = df.groupby(df["filed"].dt.year).size()
ev_y = use.groupby(use["obs_panel"].dt.year).size()
tab = pd.DataFrame({"rows": rows_y, "defaults": ev_y}).fillna(0).astype(int)
tab["per_1000"] = (1000 * tab["defaults"] / tab["rows"]).round(1)
print("\nannual reports filed, and those followed by a default within 365 days:")
print(tab.to_string())
core = tab.loc[2010:2025]
print(f"2010 to 2025: rows {core['rows'].sum()} | defaults {core['defaults'].sum()} | rate {100 * core['defaults'].sum() / core['rows'].sum():.2f}%")

# 3. who is in the panel
sic = pd.to_numeric(df["sic"], errors="coerce")
div = pd.cut(sic, [0, 999, 1499, 1799, 3999, 4999, 5199, 5999, 6799, 8999, 9999],
             labels=["agriculture", "mining and oil", "construction", "manufacturing", "transport and utilities",
                     "wholesale", "retail", "finance, insurance, real estate", "services", "public admin and other"])
div = div.cat.add_categories("no industry code").fillna("no industry code")
dmap = dict(zip(zip(df["cik"], df["filed"]), div))
use_div = [dmap.get((c, f), "no industry code") for c, f in zip(use["cik"], use["obs_panel"])]
t3 = pd.DataFrame({"rows": div.value_counts(), "defaults": pd.Series(use_div).value_counts()}).fillna(0).astype(int)
t3["per_1000"] = (1000 * t3["defaults"] / t3["rows"]).round(1)
print("\nby industry division:")
print(t3.sort_values("rows", ascending=False).to_string())
size = pd.cut(df["Assets"], [-1, 1e6, 1e7, 1e8, 1e9, 1e10, 1e15], labels=["< $1M", "$1M to $10M", "$10M to $100M", "$100M to $1B", "$1B to $10B", "> $10B"])
usize = pd.cut(use["assets_panel"], [-1, 1e6, 1e7, 1e8, 1e9, 1e10, 1e15], labels=size.cat.categories)
t4 = pd.DataFrame({"rows": size.value_counts(sort=False), "defaults": usize.value_counts(sort=False)})
t4["per_1000"] = (1000 * t4["defaults"] / t4["rows"]).round(1)
print("\nby total assets:")
print(t4.to_string())
json.dump({"usable_feasibility": int(kept["usable"].sum()), "usable_panel": int(kept["usable_panel"].sum()),
           "disagreements": int(len(diff)), "by_year": tab.reset_index().values.tolist(),
           "by_division": t3.reset_index().values.tolist(), "by_assets": t4.reset_index().astype(str).values.tolist()},
          open("data/check_summary.json", "w"), indent=1, default=str)
