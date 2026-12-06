"""The age of a registrant at a firm-year, read from filing records alone. No default flag is read; nothing in test/ is
run or imported. Loaded (not run) by covshift.py, subgroups.py, missing_groups.py, populations_and_stops.py and
cohort_overlap.py; asked for by a fifteenth referee, and made the one dating of CIKs after a sixteenth.

    python registrant_age.py        writes registrant_age_edges.csv, the year-end CIK edges below (seconds)

Why. The sample starts in 2012, so "years since a registrant's first firm-year in the sample" counts every firm-year
of 2012 as a first one. Two measures replace it.

1. Years since the registrant's CIK was assigned (its first contact with the SEC). The SEC assigns central index keys
   in sequence. The first ten digits of an EDGAR accession number are the CIK of the entity that submitted the filing
   and the next two the year of submission, so every accession number proves that its CIK existed by that year's end.
   The edge of year Y is the highest CIK that submitted any filing by the end of Y, over the accession numbers of
   every filing in the submission records on disk (recall/filings: the complete filing histories of the 3,751
   registrants that stop filing, fetched for the recall audit; they hold filings by agents and other filers too).
   Prefixes of 5,000,000,000 or more (paper-filing placeholders) and numbers whose two-digit year differs by more than
   one from the filing date are skipped. A CIK is dated to the first year whose edge reaches it: it was assigned by
   that year's end, and, as the edges are dense, probably not much earlier. The age bins of the reweighting (0 to 2,
   3 to 5, 6 to 10, 11 or more years; age_bin below, after a sixteenth referee) and the earlier cap at 3 are both
   below the floor of the records (1994), which therefore does not bind: a CIK dated 1994 is at least 18 years old in
   2012. The measure is not cut at 2012. It dates first contact, not the first annual report:
   a CIK is assigned when an entity first files anything (a registration statement, a private-offering notice, an
   insider's report), and a registrant that took over an older shell or a special-purpose acquisition company keeps
   that entity's CIK.
2. Years since the registrant's first annual report in the panel (panel/data/panel.parquet, every annual report with
   machine-readable figures from 2009 on, before any sample filter). Machine-readable figures were phased in for
   fiscal periods ending after 15 June 2009 (the largest filers) to 15 June 2011 (all others), so a first report in
   the panel filed before 2013 may follow earlier reports without such figures: this measure is still truncated for
   registrants that first appear in 2009 to 2012, and exact for those that first appear in 2013 or later.

The year-end edges of the panel's own annual reports (the highest CIK filing a report in the panel by each year's
end) are 1,512,574 (2011), 1,603,969 (2014) and 1,734,713 (2018). They are sparser than the accession edges, so they
date a CIK up to about a year late. Until the sixteenth report they dated the CIK vintages of the paper's Table 14;
since then every vintage and age that reads no holdout outcome uses the accession edges (vintage below). Two results
that read holdout outcomes keep the panel edges, because re-dating them would read those outcomes again: the cells of
the reverse reweighting (Table 12) and the holdout accuracy ratios by vintage (holdout_groups_lags_benchmarks.py).
"""
import collections
import glob
import json
import os

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.join(HERE, "..")


def accession_edges():
    """Series: year -> the highest CIK that submitted a filing by that year's end, from recall/filings."""
    best = collections.defaultdict(int)
    for fn in sorted(glob.glob(os.path.join(UP, "recall", "filings", "*.json"))):
        for x in json.load(open(fn, encoding="utf-8")).get("filings", []):
            a = x.get("accessionNumber", "")
            if len(a) != 20 or not x.get("filingDate"):
                continue
            pfx, yy = int(a[:10]), int(a[11:13])
            yr = 2000 + yy if yy < 50 else 1900 + yy
            if pfx >= 5_000_000_000 or abs(int(x["filingDate"][:4]) - yr) > 1:
                continue
            best[yr] = max(best[yr], pfx)
    return pd.Series(best).sort_index().cummax()


def panel_edges():
    """Series: year -> the highest CIK filing an annual report in the panel by that year's end (the Table 14 vintages)."""
    p = pd.read_parquet(os.path.join(UP, "panel", "data", "panel.parquet"), columns=["cik", "filed"])
    return p.assign(c=p["cik"].astype(int), y=pd.to_datetime(p["filed"]).dt.year).groupby("y")["c"].max().cummax()


def assignment_year(cik, edges=None):
    """The first year whose edge reaches each CIK."""
    e = accession_edges() if edges is None else edges
    c = np.asarray(pd.Series(cik).astype(int))
    k = np.searchsorted(e.to_numpy(), c, side="left")
    assert (k < e.size).all(), "a CIK above every edge"
    return e.index.to_numpy()[k]


VINTAGE_LABELS = ("by 2011", "2012 to 2014", "2015 to 2018", "2019 or later")
AGE_BINS = ("0 to 2", "3 to 5", "6 to 10", "11 or more")


def vintage(cik, edges=None):
    """The CIK vintage of each registrant, dated by the accession edges: by 2011, 2012 to 2014, 2015 to 2018, 2019 or later."""
    e = accession_edges() if edges is None else edges
    c = np.asarray(pd.Series(cik).astype(int))
    return np.select([c <= e[2011], c <= e[2014], c <= e[2018]], list(VINTAGE_LABELS[:3]), VINTAGE_LABELS[3])


def age_bin(age):
    """Years since the CIK was assigned, in four bins: 0 to 2, 3 to 5, 6 to 10, 11 or more."""
    a = np.asarray(age, int)
    return np.select([a <= 2, a <= 5, a <= 10], list(AGE_BINS[:3]), AGE_BINS[3])


def first_report_year():
    """Series: CIK (int) -> calendar year in which its first annual report in the panel was filed."""
    p = pd.read_parquet(os.path.join(UP, "panel", "data", "panel.parquet"), columns=["cik", "filed"])
    return p.assign(c=p["cik"].astype(int), y=pd.to_datetime(p["filed"]).dt.year).groupby("c")["y"].min()


def first_report_flag(rows):
    """True for the firm-year that is its registrant's first annual report in the panel: one per registrant at most
    (the earliest filing, then the earliest period end), and only where the sample holds that report."""
    p = pd.read_parquet(os.path.join(UP, "panel", "data", "panel.parquet"), columns=["cik", "filed", "period_end", "accn"])
    p = p.sort_values(["cik", "filed", "period_end", "accn"])
    first_accn = set(p.drop_duplicates("cik")["accn"])
    return rows["accn"].isin(first_accn).to_numpy()


def ages(rows, cap=3):
    """DataFrame with, for each row (needs cik, obs_year): the CIK assignment year, the years since it (capped, and in
    the four bins of age_bin), the year of the registrant's first annual report in the panel and the years since it
    (capped)."""
    e = accession_edges()
    obs = pd.to_numeric(rows["obs_year"]).to_numpy()
    va = assignment_year(rows["cik"], e)
    fr = pd.Series(rows["cik"]).astype(int).map(first_report_year()).to_numpy()
    assert (obs - va >= 0).all() and (obs - fr >= 0).all()
    return pd.DataFrame({"cik_year": va, "cik_age": np.minimum(obs - va, cap), "cik_age_bin": age_bin(obs - va),
                         "first_report_year": fr, "report_age": np.minimum(obs - fr, cap)}, index=rows.index)


if __name__ == "__main__":
    e, pe = accession_edges(), panel_edges()
    assert [pe[2011], pe[2014], pe[2018]] == [1512574, 1603969, 1734713], "the panel edges no longer match the vintages"
    pd.DataFrame({"year": e.index, "accession_edge": e.values, "panel_edge": pe.reindex(e.index).values}).to_csv(
        os.path.join(HERE, "registrant_age_edges.csv"), index=False)
    print(pd.DataFrame({"accession": e, "panel": pe}).to_string())
    print("wrote registrant_age_edges.csv")
