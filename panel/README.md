# The all-firm annual panel (built 20 November 2026)

Statement data for every SEC registrant that filed an annual report with machine-readable figures, 2009 to November 2026. It is the "firms that did not default" half of the study; the "firms that did" half is `../feasibility/events_clean.csv`.

These scripts are data plumbing. The panel carries **no default flag, no ratio and no sample filter**. Joining events to rows, choosing the definition of default, choosing which firms to keep and defining the ratios are the modelling work, and they are done in the later steps (`../sample`, `../ratios`, `../model`).

## What one row is

One firm's fiscal year, as its **first** annual report stated it.

| Column | Meaning |
|---|---|
| `cik`, `name` | SEC registrant id (10 digits, as text) and name |
| `sic`, `sic_description`, `state_inc` | industry code and state of incorporation, as SEC lists them **today** (not as of the row's date) |
| `period_end` | balance-sheet date of the annual report |
| `filed` | date the report reached the SEC: the earliest date anyone could have used the row |
| `lag_days` | `filed` minus `period_end` |
| `form`, `accn` | form type (10-K, 10-K/A, 10-KT) and the filing's id |
| `n_annual_filings_for_period` | how many annual-report filings cover this balance-sheet date (more than 1 means an amendment exists) |
| `assets_changed_later` | a later annual report gave a different total-assets figure for this date |
| 39 statement columns | named by their XBRL tag, in US dollars, taken only from the first report |
| `flow_days` | length of the income-statement period; empty when the report has no full-year figure |
| `public_float`, `public_float_date`, `shares_outstanding` | from the report's cover page |

## Numbers

- 93,789 rows, 13,929 firms. 88,283 rows were filed between 2010 and 19 November 2025, so their 365-day window is complete; the 5,475 filed later are censored.
- Filing lag: median 70 days, 95th percentile 108 days.
- 10.5% of rows had total assets changed by a later annual report. The panel keeps the first figure.
- 18.6% of rows have negative stockholders' equity.
- Coverage is thin before 2012 because small companies were not yet required to file machine-readable figures.

## Check against the event list

`check_panel.py` applies the feasibility rule (an annual report filed in the 365 days before the event) to the panel's dates. It finds the same 552 usable events as `../feasibility/clean_events.py`, with no disagreement on any event. Over rows filed 2010 to 2025 that is 536 defaults in 88,487 rows: 0.61%. (Before the default definition was decided on 23 November 2026 these were 550, 534 and 0.60%.) The check does not yet remove the annual reports of the 44 set-aside candidate events; that rule belongs to Act 2.

## Known limits

- **Late filers are dropped.** 1,748 annual reports arrived more than a year after their period end (1,156 firms, 70 of them firms that later defaulted). Filing late is itself a sign of distress, so decide whether to bring them back.
- **Debt is poorly covered.** Only 49% of rows have any of the six debt tags pulled, because firms tag borrowings in many ways. Total liabilities (81% directly, more if derived from total assets less equity) is the dependable leverage figure.
- **Revenue is split across four tags** (72% of rows have at least one) and net income across two (96%). Combining synonyms is a choice the post should state.
- **Industry code is today's**, so a firm that changed business carries its current code on old rows.
- **Not operating companies only.** The panel includes banks and insurers (22,813 rows under finance, insurance and real estate), funds, trusts and shells (11,031 rows with assets under $1M).
- **41 defaulting firms never filed an annual report with machine-readable figures** and so have no row.
- SEC's bulk file `companyfacts.zip` was not used: sec.gov's file server refused an automated request without a contact address. The same per-firm files were pulled from SEC's data API.

## Files and how to rerun

| File | What it does |
|---|---|
| `list_filers.py` | lists the 16,115 registrants that ever reported total assets → `data/filers.json` |
| `pull_all_facts.py` | pulls each firm's annual-report facts and industry code → `data/facts_10k.jsonl` (430 MB, 84 minutes; resumable) |
| `build_panel.py` | builds `data/panel.parquet` and `data/panel_summary.json` |
| `check_panel.py` | the checks above → `data/check_summary.json` |

```bash
cd panel && python build_panel.py && python check_panel.py
```
