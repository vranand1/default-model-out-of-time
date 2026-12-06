"""The recall audit that the paper first held back (Internet Appendix IA.D; reported in IA.B), run after the owner's decision to read the holdout outcomes
again for it. Post hoc; the paper prints it with those words. Reads the filing indexes saved by fetch_recall.py.
No gap flag is read. Nothing in test/ is run or imported.

    python recall_audit.py          writes recall_audit.csv (a minute)

Every registrant that stops filing (Table IA.L1, Panel A) in both periods is read against everything it filed after its
last annual report, within 365 days of that report's filing date (the outcome window of the default flag) and within
730 days. What is counted, per stop:
  bankruptcy      an 8-K with Item 1.03 (bankruptcy or receivership). Split three ways: on the default list (the event
                  is there), read and judged when the list was built (its accession is among the tagged 8-Ks that
                  were read, and it was judged not the registrant's own proceeding), or never read: a miss of the list.
  acceleration    an 8-K with Item 2.04 (a triggering event that accelerates a debt), a payment default that the
                  paper's outcome, a filing for bankruptcy, does not count.
  delisting       an 8-K with Item 3.01, or a Form 25 or 25-NSE.
  deregistration  a Form 15 (15-12B, 15-12G or 15-15D).
  late notice     a Form NT 10-K.
  silent          no filing of any form after the 365 days.
A bankruptcy 8-K never read when the list was built was read for this audit (../recall/read_for_audit.csv, with the
reason for each judgment); only one judged the registrant's own proceeding counts as a miss. An acceleration is also
split by whether the same 8-K reports the closing of a takeover (Item 2.01 or 5.01), where a change-of-control clause,
not distress, accelerates the debt.
The audit separates a harder population from a less complete list in one way only: a list that missed more defaults
in the holdout years shows more stops with a bankruptcy 8-K that was never read, or with an acceleration, there than
in the development years. A stop that goes silent may hide a default no filing records; the audit cannot see those,
in either period.
"""
import importlib.util
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(HERE, "..")
REPS, SEED = 2000, 5
FORM15 = {"15-12B", "15-12G", "15-15D", "15-12B/A", "15-12G/A", "15-15D/A"}


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(UP, "model", "fit_model.py"))


def accuracy_ratio(risk, flag):
    r, f = np.asarray(risk, float), np.asarray(flag, float)
    n1 = f.sum()
    n0 = f.size - n1
    ranks = pd.Series(r).rank(method="average").to_numpy()
    return float(2 * (ranks[f == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0) - 1)


out = []


def put(part, result, development=np.nan, holdout=np.nan, note="", **extra):
    out.append({"part": part, "result": result, "development": development, "holdout": holdout, "note": note, **extra})
    print(f"{part:8} {result:80} {development:10.4f} {holdout:10.4f} {note}", flush=True)


# ---- the stops, their flags and scores --------------------------------------------------------------------------------------
stops = pd.read_csv(os.path.join(UP, "recall", "stops.csv"), dtype={"cik": str})
R = pd.read_parquet(os.path.join(UP, "ratios", "ratios.parquet"))
R = R[R["split"].isin(["development", "test"])].reset_index(drop=True)
S = pd.read_parquet(os.path.join(UP, "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd", "pd_left_out"])
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
R["risk"] = np.where(R["split"].eq("development"), S["pd_left_out"], S["pd"])  # each period's own ranking, as Table IA.L1
R["y"] = R[fm.OUTCOME].astype(float)
R["key"] = R["cik"].astype(str).str.zfill(10) + "|" + pd.to_datetime(R["period_end"]).dt.strftime("%Y-%m-%d")
stops["key"] = stops["cik"].str.zfill(10) + "|" + pd.to_datetime(stops["period_end"]).dt.strftime("%Y-%m-%d")
stops = stops.merge(R[["key", "y", "risk"]], on="key", how="left")
assert stops["y"].notna().all()

raw = json.load(open(os.path.join(UP, "feasibility", "events_raw.json")))
raw += json.load(open(os.path.join(UP, "feasibility", "events_raw_extra.json"))) if os.path.exists(os.path.join(UP, "feasibility", "events_raw_extra.json")) else []
read_adsh = {r["adsh"] for r in raw}
ev = pd.DataFrame(json.load(open(os.path.join(UP, "feasibility", "events_clean.json"))))
listed_adsh = set(ev.loc[ev["is_default"], "adsh"])
audit = pd.read_csv(os.path.join(UP, "recall", "read_for_audit.csv"), dtype=str)
audit_not_own = set(audit.loc[audit["judgment"].ne("own bankruptcy"), "accessionNumber"])
ev_dates = ev[ev["is_default"]].assign(cik=lambda e: e["cik"].astype(str).str.zfill(10), event=lambda e: pd.to_datetime(e["event"]))


def read_one(cik, filed):
    path = os.path.join(UP, "recall", "filings", f"{int(cik):010d}.json")
    f = json.load(open(path))
    rows = pd.DataFrame(f["filings"], columns=["form", "filingDate", "items", "accessionNumber"])
    rows["d"] = pd.to_datetime(rows["filingDate"], errors="coerce")
    gap = (rows["d"] - filed).dt.days
    res = {"found": f["found"]}
    for horizon in (365, 730):
        w = rows[(gap > 0) & (gap <= horizon)]
        items = w["items"].fillna("").astype(str)
        is8k = w["form"].str.startswith("8-K")
        bk = w[is8k & items.str.contains(r"\b1\.03\b")]
        res[f"bankruptcy_{horizon}"] = len(bk) > 0
        res[f"bk_listed_{horizon}"] = bk["accessionNumber"].isin(listed_adsh).any()
        res[f"bk_read_{horizon}"] = (bk["accessionNumber"].isin(read_adsh) & ~bk["accessionNumber"].isin(listed_adsh)).any()
        never = ~bk["accessionNumber"].isin(read_adsh)
        res[f"bk_audit_{horizon}"] = (never & bk["accessionNumber"].isin(audit_not_own)).any()
        res[f"bk_unread_{horizon}"] = (never & ~bk["accessionNumber"].isin(audit_not_own)).any()
        acc = is8k & items.str.contains(r"\b2\.04\b")
        res[f"acceleration_{horizon}"] = acc.any()
        res[f"accel_distress_{horizon}"] = (acc & ~items.str.contains(r"\b(?:2\.01|5\.01)\b")).any()
        res[f"delisting_{horizon}"] = ((is8k & items.str.contains(r"\b3\.01\b")) | w["form"].isin(["25", "25-NSE"])).any()
        res[f"deregistration_{horizon}"] = w["form"].isin(FORM15).any()
        res[f"late_{horizon}"] = w["form"].str.startswith("NT 10-K").any()
    res["silent"] = not (gap > 365).any()
    return res


stops = pd.concat([stops, pd.DataFrame([read_one(c, pd.Timestamp(f)) for c, f in zip(stops["cik"], stops["filed"])])], axis=1)
dev = stops["split"].eq("development")
D, T = stops[dev], stops[~dev]
put("stops", "stops (Table IA.L1, Panel A: 2,359 and 1,392)", len(D), len(T))
put("stops", "stops whose filing index was found", int(D["found"].sum()), int(T["found"].sum()))
put("stops", "stops already flagged as defaults", int(D["y"].sum()), int(T["y"].sum()))
U = stops[stops["y"].eq(0)]
uD, uT = U[U["split"].eq("development")], U[U["split"].eq("test")]
put("stops", "unflagged stops: the population audited", len(uD), len(uT))
labels = [("bankruptcy", "a bankruptcy 8-K (Item 1.03)"), ("bk_listed", "  of which on the default list"),
          ("bk_read", "  of which read and judged not the registrant's own proceeding"), ("bk_audit", "  of which never read, read now: not a bankruptcy"), ("bk_unread", "  of which never read, read now: a miss of the list"),
          ("acceleration", "an acceleration 8-K (Item 2.04)"), ("accel_distress", "  of which not at a takeover's closing"), ("delisting", "a delisting notice (Item 3.01 or Form 25)"),
          ("deregistration", "a deregistration (Form 15)"), ("late", "a late-filing notice (NT 10-K)")]
for horizon in (365, 730):
    for k, lab in labels:
        put(f"w{horizon}", f"unflagged stops with {lab}, within {horizon} days (count)", int(uD[f"{k}_{horizon}"].sum()), int(uT[f"{k}_{horizon}"].sum()))
        put(f"w{horizon}", f"  per 1,000 unflagged stops", 1000 * uD[f"{k}_{horizon}"].mean(), 1000 * uT[f"{k}_{horizon}"].mean())
put("silent", "unflagged stops with no filing of any form after 365 days (per cent)", 100 * uD["silent"].mean(), 100 * uT["silent"].mean())

# a candidate miss: a never-read bankruptcy 8-K or an acceleration, within the outcome window
for name, cand in (("missed bankruptcy", ["bk_unread_365"]), ("missed bankruptcy or acceleration not at a takeover", ["bk_unread_365", "accel_distress_365"]),
                   ("missed bankruptcy or any acceleration", ["bk_unread_365", "acceleration_365"])):
    c = U[cand].any(axis=1)
    cD, cT = c[U["split"].eq("development")], c[U["split"].eq("test")]
    rng = np.random.default_rng(SEED)
    diff = [rng.choice(cT.to_numpy(), cT.size).mean() - rng.choice(cD.to_numpy(), cD.size).mean() for _ in range(REPS)]
    put("miss", f"candidate misses ({name}) per 1,000 unflagged stops; holdout minus development in note", 1000 * cD.mean(), 1000 * cT.mean(),
        note=f"{1000 * (cT.mean() - cD.mean()):.2f} ({1000 * np.percentile(diff, 2.5):.2f} to {1000 * np.percentile(diff, 97.5):.2f})",
        diff=1000 * (cT.mean() - cD.mean()), lo=1000 * float(np.percentile(diff, 2.5)), hi=1000 * float(np.percentile(diff, 97.5)))
    # the accuracy ratio of each period with those stops counted as defaults
    for split, label in (("development", "development left-out"), ("test", "holdout, frozen fit")):
        X = R[R["split"].eq(split)]
        miss_keys = set(U.loc[U["split"].eq(split) & c, "key"])
        y_alt = np.where(X["key"].isin(miss_keys), 1.0, X["y"])
        put("miss", f"accuracy ratio, {label}, those stops counted as defaults ({name})", accuracy_ratio(X["risk"], y_alt) if split == "development" else np.nan,
            accuracy_ratio(X["risk"], y_alt) if split == "test" else np.nan, note=f"{int(y_alt.sum() - X['y'].sum())} added to {int(X['y'].sum())}")
# the gap (development left-out minus holdout frozen fit) under each definition, with registrants resampled across both
# periods together (a registrant drawn brings all its firm-years of both periods), as the paper's paired intervals
defs = {"as listed": [], "missed bankruptcy": ["bk_unread_365"], "missed bankruptcy or acceleration not at a takeover": ["bk_unread_365", "accel_distress_365"],
        "missed bankruptcy or any acceleration": ["bk_unread_365", "acceleration_365"]}
R["cid"] = pd.factorize(R["cik"].astype(str).str.zfill(10))[0]
isdev = R["split"].eq("development").to_numpy()
risk = R["risk"].to_numpy(float)
groups = [np.flatnonzero(R["cid"].to_numpy() == g) for g in range(R["cid"].max() + 1)]
for name, cols in defs.items():
    keys = set(U.loc[U[cols].any(axis=1), "key"]) if cols else set()
    y_alt = np.where(R["key"].isin(keys), 1.0, R["y"].to_numpy(float))
    gap = accuracy_ratio(risk[isdev], y_alt[isdev]) - accuracy_ratio(risk[~isdev], y_alt[~isdev])
    rng = np.random.default_rng(SEED)
    draws = []
    for _ in range(REPS):
        idx = np.concatenate([groups[g] for g in rng.integers(0, len(groups), len(groups))])
        d = isdev[idx]
        draws.append(accuracy_ratio(risk[idx][d], y_alt[idx][d]) - accuracy_ratio(risk[idx][~d], y_alt[idx][~d]))
    put("gap", f"accuracy ratio gap, development minus holdout ({name}); 95% interval in note", gap, np.nan,
        note=f"{np.percentile(draws, 2.5):.3f} to {np.percentile(draws, 97.5):.3f}", lo=float(np.percentile(draws, 2.5)), hi=float(np.percentile(draws, 97.5)))
pd.DataFrame(out).to_csv(os.path.join(HERE, "recall_audit.csv"), index=False)
U.drop(columns=["key"]).to_csv(os.path.join(UP, "recall", "audited_stops.csv"), index=False)
print("wrote recall_audit.csv and ../recall/audited_stops.csv")
