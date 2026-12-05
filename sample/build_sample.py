"""Act 2: the estimation sample on real data.

    cd sample && python build_sample.py

Reads   ../panel/data/panel.parquet          one row per registrant per fiscal year (first annual report, filing date)
        ../feasibility/events_clean.json     the event list fixed in Act 1
Writes  waterfall.csv, waterfall_naive.csv, rate_by_year.csv, sample.parquet (as-of sample), naive_sample.parquet
        Both samples keep the real `filed` date and add `clock_date`, `default_flag` and `obs_year` (year filed).

How the script is laid out. The loading, the step recorder and the output files below are plumbing. The three
functions marked CORE and the DECISIONS hold the modelling choices of Act 2. Section numbers quoted beside each
part refer to working notes that are not part of this repository.
"""
import json

import numpy as np
import pandas as pd

HORIZON = 365                                   # days in the outcome window (course chapter 2.4)
DATA_END = pd.Timestamp("2026-11-19")           # the last day on which the event list is complete

# ---- decisions (lesson section 2.10) ------------------------------------------------------------------------
DECISIONS = {
    "first_observation_date": "2012-01-01",  # Decision 3: 2009-2011 rows are mostly large firms (median assets $4.2bn);
                                             #   2012 is the first full year in which every registrant files
    "post_event_days": 730,                  # Decision 1: no row for reports dated 0..730 days after the registrant's own
                                             #   event (in a proceeding or just out of it); later reports return, so the
                                             #   ten second events that flag a row are kept
    "set_aside_after_days": 730,             # Decision 1, same reasoning: a set-aside event removes reports from 365 days
                                             #   before it (fixed in Act 1) to 730 days after it
    "second_registrants": "drop",            # Decision 2: one bankruptcy, one flagged row. Window: 365 days before the
                                             #   second registrant's event to 730 days after (see SECOND_WINDOW)
    "exclude_sic": [(6000, 6799)],           # Decision 4: banks, insurers, property trusts; utilities stay in. Rows with
                                             #   no industry code also leave: they cannot be shown to be non-financial
    "min_total_assets": 1_000_000,           # Decision 4: total assets of at least $1 million, fixed before looking at
                                             #   default flags by size; removes shells with no business
    "full_year_only": True,                  # Decision 4: income figures must cover a full year to be comparable
}
SECOND_WINDOW = (365, 730)                   # (days before, days after) a second registrant's event: no row


# ---- plumbing: load ------------------------------------------------------------------------------------------
def load():
    rows = pd.read_parquet("../panel/data/panel.parquet")
    rows = rows.sort_values(["cik", "filed"]).reset_index(drop=True)
    ev = pd.DataFrame(json.load(open("../feasibility/events_clean.json")))
    ev["event"] = pd.to_datetime(ev["event"])
    duplicate = ev["dup_same_firm"] | ev["dup_coregistrant"] | ev["dup_family"]
    events = ev[ev["is_default"] & ~duplicate][["cik", "event"]]                       # one row per default event
    second = ev[ev["is_default"] & (ev["dup_coregistrant"] | ev["dup_family"])][["cik", "event"]]   # second registrants
    aside = ev[ev["set_aside"] != ""][["cik", "event"]]                                # set-aside candidate events
    return rows, events, second, aside


# ---- CORE 1 (lesson 2.6 and 2.7): the default flag ----------------------------------------------------------
def default_flag(start: pd.Series, cik: pd.Series, events: pd.DataFrame, horizon: int = HORIZON) -> pd.Series:
    """True where the registrant has an event date e with 0 < e - start <= horizon days.

    `start` is the date each outcome window opens. Pass the filing date for the as-of clock and the
    fiscal year end for the naive clock: the same function serves both.
    A registrant can have more than one event. A row with no event gets False.
    Return one value per input row, in the input order, with the input's index.
    """
    r = pd.DataFrame({"cik": cik.to_numpy(), "start": pd.to_datetime(start).to_numpy(),
                      "_pos": np.arange(len(start))})            # row id that survives the merge
    ev = events[["cik", "event"]].drop_duplicates()
    m = r.merge(ev, on="cik", how="left")                        # left: rows of registrants with no event survive
    gap = (m["event"] - m["start"]).dt.days                      # NaN where the registrant has no event
    m["_hit"] = (gap > 0) & (gap <= horizon)                     # strictly after, inclusive at the horizon
    hit = m.groupby("_pos")["_hit"].any()                        # k events per row collapse back to one value
    return pd.Series(hit.reindex(np.arange(len(start)), fill_value=False).to_numpy(),
                     index=start.index, name="default_flag")


# ---- CORE 2 (lesson 2.9 and 2.10): a window around a list of dates ------------------------------------------
def near_event(when: pd.Series, cik: pd.Series, dates: pd.DataFrame, before_days: int, after_days: int) -> pd.Series:
    """True where `when` lies between `before_days` before and `after_days` after one of the registrant's
    dates in `dates` (columns cik, event), both ends included:  -before_days <= when - event <= after_days.

    One function, three uses: post-event reports (before_days=0), set-aside events and second registrants.
    Return one value per input row, in the input order, with the input's index.
    """
    r = pd.DataFrame({"cik": cik.to_numpy(), "when": pd.to_datetime(when).to_numpy(),
                      "_pos": np.arange(len(when))})
    ev = dates[["cik", "event"]].drop_duplicates()
    m = r.merge(ev, on="cik", how="left")
    d = (m["when"] - m["event"]).dt.days                         # positive: the row comes after the date
    m["_near"] = (d >= -before_days) & (d <= after_days)         # both ends included; NaN gives False
    near = m.groupby("_pos")["_near"].any()
    return pd.Series(near.reindex(np.arange(len(when)), fill_value=False).to_numpy(),
                     index=when.index, name="near_event")


# ---- CORE 3 (lesson 2.10 and 2.14): the steps of the waterfall, in the chosen order -------------------------
def steps(rows: pd.DataFrame, events: pd.DataFrame, second: pd.DataFrame, aside: pd.DataFrame) -> list:
    """Return a list of (name, keep) pairs. `keep` is a True/False Series over `rows`: True keeps the row.

    Two date columns, two jobs (lesson section 2.14):
      rows["filed"]       the real filing date, used for the calendar steps: first observation date, censoring.
      rows["clock_date"]  the date the row's clock starts. It equals `filed` in the as-of sample and the fiscal
                          year end in the naive sample. It serves every step that looks at an event date:
                          post-event reports, set-aside events, second registrants.
    main() calls this function twice, once per clock. Written this way, the two samples differ only in the clock.
    The reason for each step is in its name: the names become the first column of the waterfall.
    """
    d = DECISIONS
    clock, cik = rows["clock_date"], rows["cik"]
    last = DATA_END - pd.Timedelta(days=HORIZON)                 # last observation date, 19 Nov 2025
    sic = pd.to_numeric(rows["sic"], errors="coerce")            # text codes; empty becomes NaN
    financial = pd.Series(False, index=rows.index)
    for lo, hi in d["exclude_sic"]:
        financial |= sic.between(lo, hi)
    out = [
        ("filed on or before the last observation date (outcome window complete)", rows["filed"] <= last),
        (f"filed on or after {d['first_observation_date']} (every registrant files machine-readable statements)",
         rows["filed"] >= pd.Timestamp(d["first_observation_date"])),
        (f"not 0-{d['post_event_days']} days after own default event (report of a firm already in default)",
         ~near_event(clock, cik, events, 0, d["post_event_days"])),
        (f"not 365 days before to {d['set_aside_after_days']} days after a set-aside event (outcome unknowable)",
         ~near_event(clock, cik, aside, 365, d["set_aside_after_days"])),
    ]
    if d["second_registrants"] == "drop":
        b, a = SECOND_WINDOW
        out.append((f"not {b} days before to {a} days after a second registrant's event (one bankruptcy, one flag)",
                    ~near_event(clock, cik, second, b, a)))
    out += [
        ("industry code recorded (population must be shown non-financial)", sic.notna()),
        ("industry code outside " + ", ".join(f"{lo}-{hi}" for lo, hi in d["exclude_sic"])
         + " (banks, insurers, property trusts)", ~financial),
        (f"total assets at least ${d['min_total_assets']:,} (no shells)", rows["Assets"] >= d["min_total_assets"]),
    ]
    if d["full_year_only"]:
        out.append(("full-year income statement (comparable flows)", rows["flow_days"].notna()))
    return out


# ---- plumbing: record, report, write -------------------------------------------------------------------------
def checked(flag, rows, what):
    if not isinstance(flag, pd.Series) or len(flag) != len(rows) or not flag.index.equals(rows.index):
        raise SystemExit(f"{what} must return one value per row, in the input order, with the input's index. "
                         f"It returned {len(flag):,} values for {len(rows):,} rows. If the count is higher, a merge "
                         "has multiplied the rows of registrants with two events (lesson section 2.6).")
    return flag.astype(bool)


def run(rows, events, second, aside, label):
    table = [(f"all rows of the statement panel ({label})", len(rows), int(rows["default_flag"].sum()), rows["cik"].nunique())]
    keep = pd.Series(True, index=rows.index)
    for name, mask in steps(rows, events, second, aside):
        keep &= checked(mask.fillna(False), rows, f"step '{name}'")
        kept = rows[keep]
        table.append((name, len(kept), int(kept["default_flag"].sum()), kept["cik"].nunique()))
    wf = pd.DataFrame(table, columns=["step", "rows", "flagged_rows", "registrants"])
    wf["rows_removed"] = -wf["rows"].diff().fillna(0).astype(int)
    return rows[keep].copy(), wf


def main():
    missing = [k for k, v in DECISIONS.items() if v is None]
    if missing:
        raise SystemExit("Set these DECISIONS first (lesson section 2.10): " + ", ".join(missing))
    rows, events, second, aside = load()
    flag_second = DECISIONS["second_registrants"] == "flag"

    def flagged(start):
        y = checked(default_flag(start, rows["cik"], events), rows, "default_flag")
        if flag_second:
            y = y | checked(default_flag(start, rows["cik"], second), rows, "default_flag")
        return y

    asof = rows.assign(clock_date=rows["filed"], default_flag=flagged(rows["filed"]))
    naive = rows.assign(clock_date=rows["period_end"], default_flag=flagged(rows["period_end"]))
    print(f"before any step: {int(asof['default_flag'].sum())} rows flagged on the as-of clock, "
          f"{int(naive['default_flag'].sum())} on the naive clock\n")

    sample, wf = run(asof, events, second, aside, "as-of clock")
    print(wf.to_string(index=False))
    sample["obs_year"] = sample["filed"].dt.year
    by = sample.groupby("obs_year").agg(rows=("cik", "size"), flagged_rows=("default_flag", "sum")).reset_index()
    by["rate_per_1000"] = (1000 * by["flagged_rows"] / by["rows"]).round(1)
    print("\nrows and flagged rows by observation year:\n" + by.to_string(index=False))
    print(f"\nas-of sample: {len(sample):,} rows, {int(sample['default_flag'].sum())} flagged, rate {100 * sample['default_flag'].mean():.2f}%")

    # The naive sample, for Act 5: the same steps with the clock started at the fiscal year end.
    nsample, nwf = run(naive, events, second, aside, "naive clock")
    nsample["obs_year"] = nsample["filed"].dt.year
    both = len(sample.index.intersection(nsample.index))
    print(f"naive sample: {len(nsample):,} rows, {int(nsample['default_flag'].sum())} flagged, rate {100 * nsample['default_flag'].mean():.2f}%")
    print(f"rows in both samples: {both:,} | as-of only: {len(sample) - both:,} | naive only: {len(nsample) - both:,}")

    wf.to_csv("waterfall.csv", index=False)
    nwf.to_csv("waterfall_naive.csv", index=False)
    by.to_csv("rate_by_year.csv", index=False)
    sample.to_parquet("sample.parquet", index=False)
    nsample.to_parquet("naive_sample.parquet", index=False)
    print("\nwrote waterfall.csv, waterfall_naive.csv, rate_by_year.csv, sample.parquet, naive_sample.parquet")


if __name__ == "__main__":
    main()
