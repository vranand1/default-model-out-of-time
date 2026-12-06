"""The charts of the blog post and of the paper's Figures 1 to 5, drawn from the output files of the scripts.

    cd figures && python make_figures.py            # paper-and-ink charts for the blog post: nine pd-*.png and the card pd-card-paper.png
    cd figures && python make_figures.py --paper    # light charts for the paper:    ../paper/figures/fig-*.png (five)

Reads   ../test/results.csv, ../test/by_year.csv, ../test/calibration.csv, ../ratios/leases.csv
Writes  pd-summary.png, pd-clock.png, pd-calibration.png, pd-by-year.png, pd-leases.png  (or fig-*.png with --paper)

The blog post has four more charts and a card for link previews, which the paper does not use:
Reads   ../sample/rate_by_year.csv, ../model/transforms.csv, ../model/coefficients.csv, ../post/extra_numbers.csv,
        ../panel/data/panel.parquet (one column, for the median days from year end to filing)
Writes  pd-design.png, pd-transforms.png, pd-coverage.png, pd-two-clocks.png, pd-card-paper.png
The blog's charts and card are set in the typefaces of fonts/ (Fraunces, IBM Plex Sans, IBM Plex Mono; SIL Open Font License),
or in a fallback without them. The paper's charts (--paper) keep Helvetica.

Reads   ../test/results_rehearsal.csv too, for the left-out accuracy ratio of the development years and its interval.
One result is typed here, because no output file holds it: the calibration slope (0.793) and its floor (0.8), which the
test script prints and the paper quotes. Every other number is read from a file. The dates in pd-two-clocks.png are an
example, and the chart says so.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.font_manager
import matplotlib.lines
import matplotlib.patches
import matplotlib.pyplot as plt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
# The blog's charts are set in the paper-and-ink system of the site: paper, near-black ink, warm grey for the development
# years and the benchmark, amber for the observed defaults and the problem being shown, ink for the model.
# (The names BLUE and ORANGE are kept from the first edition: BLUE is the model, ORANGE the highlighted series.)
BG, PANEL, INK, MUTED, GRID = "#F6F2E9", "#FCFAF5", "#15171B", "#4D5259", "#D3CEC3"
BLUE, ORANGE, GREEN, GREY = "#15171B", "#8C5A0E", "#1F7A4D", "#A39E93"
SOURCE_DATA = "Source: author's calculations from public SEC filings."
SOURCE = SOURCE_DATA + " The author's script opened the test outcomes once, on 30 November 2026, under a plan fixed in advance."
SITE = "vranand1.github.io"
CALIBRATION_SLOPE, SLOPE_FLOOR = 0.793, 0.8
DEV = pd.read_csv(os.path.join(HERE, "..", "test", "results_rehearsal.csv")).set_index("result").loc["model, all rows"]
DEV_LEFT_OUT = round(float(DEV["estimate"]), 3)                        # 0.745: development rows, each scored by a fit that left its registrant out
LEFT = -(0.47 - 0.035) / 0.49          # the title's left margin, in the units of an axes that starts at 0.47 and is 0.49 wide
PAPER = "--paper" in sys.argv
if PAPER:
    BG, PANEL, INK, MUTED, GRID = "#FFFFFF", "#FFFFFF", "#111111", "#444444", "#D5D5D5"
    BLUE, ORANGE, GREEN, GREY = "#1F5FBF", "#C8530A", "#1F7A4D", "#777777"
OUT = os.path.join(HERE, "..", "paper", "figures") if PAPER else HERE
os.makedirs(OUT, exist_ok=True)
FONTS = os.path.join(HERE, "fonts")
if not PAPER:
    for f in sorted(os.listdir(FONTS)) if os.path.isdir(FONTS) else []:
        if f.endswith(".ttf"):
            matplotlib.font_manager.fontManager.addfont(os.path.join(FONTS, f))
TITLE_FONT = (matplotlib.font_manager.FontProperties(fname=os.path.join(FONTS, "Fraunces-Medium.ttf"))
              if not PAPER and os.path.exists(os.path.join(FONTS, "Fraunces-Medium.ttf")) else None)
plt.rcParams.update({"font.family": (["Helvetica Neue", "Helvetica", "Arial"] if PAPER else ["IBM Plex Sans", "Helvetica", "Arial"]),
                     "text.color": INK, "axes.edgecolor": GRID,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED, "figure.facecolor": BG,
                     "axes.facecolor": BG, "savefig.facecolor": BG})


def frame(title, subtitle, takeaway, height=7.15, source=None):
    fig = plt.figure(figsize=(11, height), dpi=200)
    if PAPER:
        return fig
    if TITLE_FONT is not None:
        fig.text(0.035, 1 - 0.50 / height, title, fontsize=21, va="top", fontproperties=TITLE_FONT, color=INK)
    else:
        fig.text(0.035, 1 - 0.50 / height, title, fontsize=20, fontweight="bold", va="top")
    fig.text(0.035, 1 - 1.05 / height, subtitle, fontsize=11.5, color=MUTED, va="top", linespacing=1.45)
    fig.text(0.035, 0.62 / height, takeaway, fontsize=11.5, color=INK, va="bottom", linespacing=1.45)
    fig.text(0.035, 0.22 / height, source or SOURCE, fontsize=8, color=GREY, va="bottom")
    fig.text(0.965, 0.22 / height, SITE, fontsize=8, color=GREY, va="bottom", ha="right")
    return fig


def boxed():
    """A background box behind a value label, so that a reference line never strikes through the digits."""
    return dict(facecolor=BG, edgecolor="none", pad=1.6)


def save(fig, name):
    if PAPER:
        fig.savefig(os.path.join(OUT, name.replace("pd-", "fig-")), bbox_inches="tight", pad_inches=0.12)
    else:
        fig.savefig(os.path.join(OUT, name))
    plt.close(fig)


def clean(ax, grid_axis="x"):
    for s in ("top", "right", "left", "bottom"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0, labelsize=10.5)
    ax.grid(axis=grid_axis, color=GRID, lw=0.7)
    ax.set_axisbelow(True)


def results():
    r = pd.read_csv(os.path.join(HERE, "..", "test", "results.csv")).set_index("result")
    return r


def summary():
    r = results()
    rows = [  # (label, key or None, colour, group header)
        ("head", "The model"),
        ("Development firm-years, left out of each fit" if PAPER else "Development years (2012 to 2018)", None, GREY),
        ("Holdout years (2020 to 2025), all 23,027 firm-years" if PAPER else "Test years (2020 to 2025), all 23,027 rows", "model, all rows", BLUE),
        ("head", "Holdout years, by registrant" if PAPER else "Test years, by whether the registrant has a development row"),
        ("Registrants with a development firm-year" if PAPER else "Registrants with a development row", "model, registrants with a development row", BLUE),
        ("Registrants with none", "model, registrants with no development row", ORANGE),
        ("head", "Against Altman's Z″, on 21,098 holdout firm-years" if PAPER else "Against Altman's Z″, on 21,098 test rows"),
        ("The model", "model, rows with a benchmark score", BLUE),
        ("Altman's Z″, published coefficients", "benchmark, rows with a benchmark score", GREEN if PAPER else GREY),   # paper: not the grey of the development reference
    ]
    all_rows, seen, unseen = (r.loc[k, "estimate"] for k in ("model, all rows", "model, registrants with a development row",
                                                              "model, registrants with no development row"))
    fig = frame(f"On six later years the accuracy ratio fell from {DEV_LEFT_OUT} to {all_rows:.3f}",
                "Accuracy ratio (Gini, 2 × AUC − 1): 0 for a ranking with no information, 1 for a perfect one. Lines are 95% intervals\n"
                "from 2,000 resamples of registrants. Hollow dot and dashed line: the development years, each registrant scored by a fit that left it out.",
                f"The whole interval for the test years lies below the {DEV_LEFT_OUT} of the development years. The accuracy ratio was {seen:.3f} for registrants with\n"
                f"a development row and {unseen:.3f} for the rest. The split was fixed in advance, but its link to the fall was noticed only after the results were opened.",
                height=7.6)
    ax = fig.add_axes([0.47, 0.20, 0.49, 0.585])
    y, ticks = 0, []
    for row in rows:
        if row[0] == "head":
            y -= 0.55
            fig_y = y
            ax.text(LEFT, fig_y, row[1], transform=ax.get_yaxis_transform(), fontsize=11.5, fontweight="bold", va="center", ha="left")
            y -= 1
            continue
        label, key, col = row
        if key is None:
            est, lo, hi = DEV_LEFT_OUT, DEV["low"], DEV["high"]
        else:
            est, lo, hi = r.loc[key, ["estimate", "low", "high"]]
        if lo is not None:
            ax.plot([lo, hi], [y, y], color=col, lw=2.2, solid_capstyle="round")
        ax.plot([est], [y], "o", ms=9, color=col if key else BG, mec=col, mew=2)
        ax.text(est, y + 0.42, f"{est:.3f}", ha="center", va="bottom", fontsize=11, fontweight="bold",
                bbox=boxed())
        ax.text(LEFT + 0.03, y, label, transform=ax.get_yaxis_transform(), fontsize=11, color=MUTED, va="center", ha="left")
        y -= 1
    ax.axvline(DEV_LEFT_OUT, color=MUTED, lw=1, ls=(0, (4, 4)))
    ax.set_ylim(y + 0.3, 0.2)
    ax.set_xlim(0.38, 0.82)
    ax.set_yticks([])
    ax.set_xticks([0.4, 0.5, 0.6, 0.7, 0.8])
    if PAPER:
        ax.set_xlabel("Accuracy ratio (95% interval)", fontsize=10.5, labelpad=8)
    clean(ax)
    save(fig, "pd-summary.png")


def clock():
    r = results()
    rows = [("Model minus the benchmark Z″", "model minus benchmark", BLUE),
            ("Fiscal-year-end dating: reported minus delivered" if PAPER else "Year-end clock: reported minus delivered", "reported minus delivered", ORANGE),
            ("Year-end fit minus filing-date fit, same firm-years" if PAPER else "Year-end fit minus filing-date fit, same rows", "naive fit minus as-of fit", GREY),
            ("Lease adjustment to the benchmark: with minus without", "lease step: with minus without", GREY)]
    reach = 2.498                                                      # four verdicts judged together (paper, Table 7 and equation (12))
    reported, delivered, gap = (r.loc[k, "estimate"] for k in ("naive fit on its own rows (reported)", "naive fit on the as-of rows (delivered)",
                                                               "reported minus delivered"))
    fig = frame(f"A year-end clock added {gap:.3f} to the accuracy ratio, on thin evidence",
                "Differences in accuracy ratio on the six test years. Thick lines are 95% intervals for each difference judged alone.\n"
                "Thin lines are the wider intervals when the four are judged together (Bonferroni).",
                f"On the year-end clock the evaluation reported {reported:.3f}. On rows dated by filing date, as a lender would have had them, the same fit\n"
                f"delivered {delivered:.3f}. The interval for the cost of {gap:.3f} excludes zero when judged alone, but not when judged with the other three.", height=6.6)
    ax = fig.add_axes([0.47, 0.25, 0.49, 0.50])
    for i, (label, key, col) in enumerate(rows):
        y = -i
        est, lo, hi, se = r.loc[key, ["estimate", "low", "high", "se"]]
        ax.plot([est - reach * se, est + reach * se], [y, y], color=col, lw=1.1)
        ax.plot([lo, hi], [y, y], color=col, lw=3.4, solid_capstyle="round")
        ax.plot([est], [y], "o", ms=9, color=col, mec=BG, mew=1.5)
        ax.text(est, y + 0.3, f"{est:+.3f}".replace("-", "\u2212"), ha="center", va="bottom", fontsize=11, fontweight="bold", bbox=boxed())
        ax.text(LEFT, y, label, transform=ax.get_yaxis_transform(), fontsize=11, color=MUTED, va="center", ha="left")
    ax.axvline(0, color=MUTED, lw=1)
    ax.set_ylim(-len(rows) + 0.4, 0.75)
    ax.set_xlim(-0.05, 0.19)
    ax.set_yticks([])
    ax.set_xticks([-0.05, 0, 0.05, 0.10, 0.15])
    ax.set_xticklabels(["−0.05", "0", "+0.05", "+0.10", "+0.15"])
    if PAPER:
        ax.set_xlabel("Difference in accuracy ratio", fontsize=10.5, labelpad=8)
    clean(ax)
    save(fig, "pd-clock.png")


def calibration():
    c = pd.read_csv(os.path.join(HERE, "..", "test", "calibration.csv"))
    first = c.iloc[:4].sum(numeric_only=True)
    rows = [("Bands 1 to 4", 1000 * first["predicted"] / first["rows"], 1000 * first["flagged"] / first["rows"], int(first["flagged"]), int(first["rows"]))]
    for k in range(4, 10):
        rows.append((f"Band {k + 1}", c.loc[k, "predicted_per_1000"], c.loc[k, "observed_per_1000"], int(c.loc[k, "flagged"]), int(c.loc[k, "rows"])))
    total_pred, total_obs = c["predicted"].sum(), int(c["flagged"].sum())
    fig = frame("Too few defaults predicted below the riskiest band, too many in it",
                "Defaults per 1,000 annual reports in each band of predicted probability, test years 2020 to 2025, on a log scale.\n"
                "Hollow dots are predicted, filled dots observed. Band limits are the deciles of predicted probability in the development years.",
                f"The model predicted {total_pred:.1f} defaults in total and {total_obs} were observed, {total_obs / total_pred:.2f} times the prediction. It predicted too few in bands 1 to 4\n"
                f"together and in each of bands 5 to 9, and too many in band 10. The calibration slope was {CALIBRATION_SLOPE}, below the floor of {SLOPE_FLOOR} fixed in advance.",
                height=7.4)
    ax = fig.add_axes([0.16, 0.27, 0.50, 0.50])
    for i, (label, pred, obs, n, m) in enumerate(rows):
        y = -i
        ax.plot([pred, obs], [y, y], color=GRID, lw=3, solid_capstyle="round", zorder=1)
        if PAPER:     # exact (Clopper-Pearson) 95% interval of the observed rate, drawn just below the dots
            from scipy.stats import beta
            lo = 1000 * (beta.ppf(0.025, n, m - n + 1) if n else 0.0)
            hi = 1000 * beta.ppf(0.975, n + 1, m - n)
            ax.plot([max(lo, 0.3), hi], [y - 0.22, y - 0.22], color=ORANGE, lw=1.2, zorder=2)
        ax.plot([pred], [y], "o", ms=10, color=BG, mec=BLUE, mew=2.2, zorder=3)
        ax.plot([obs], [y], "o", ms=10, color=ORANGE, mec=BG, mew=1.5, zorder=3)
        ax.text(1.05, y, f"{pred:.1f}", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=11, color=BLUE, fontweight="bold")
        ax.text(1.20, y, f"{obs:.1f}", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=11, color=ORANGE, fontweight="bold")
        ax.text(1.36, y, f"{n}", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=11, color=MUTED)
    for x, head in ((1.05, "predicted"), (1.20, "observed"), (1.36, "firm-years" if PAPER else "defaults")):
        ax.text(x, 0.72, head, transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=10, color=MUTED)
    ax.text(1.20, 1.25, "per 1,000 firm-years" if PAPER else "per 1,000 reports", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=10, color=MUTED)
    ax.text(1.36, 1.25, "default" if PAPER else "observed", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=10, color=MUTED)
    ax.set_xscale("log")
    ax.set_xlim(0.3, 70)
    ax.set_xticks([0.5, 1, 2, 5, 10, 20, 50])
    ax.set_xticklabels(["0.5", "1", "2", "5", "10", "20", "50"])
    ax.minorticks_off()
    ax.set_yticks([-i for i in range(len(rows))])
    ax.set_yticklabels([r[0] for r in rows], fontsize=11)
    ax.set_ylim(-len(rows) + 0.4, 1.5)
    ax.set_xlabel("Default firm-years per 1,000 firm-years (log scale)" if PAPER else "Defaults per 1,000 annual reports (log scale)", fontsize=10.5, labelpad=8)
    clean(ax)
    save(fig, "pd-calibration.png")


def by_year():
    b = pd.read_csv(os.path.join(HERE, "..", "test", "by_year.csv"))
    fig = frame(f"Predicted defaults ran from {b['predicted'].min():.0f} to {b['predicted'].max():.0f} a year, observed from {int(b['flagged'].min())} to {int(b['flagged'].max())}",
                "Defaults within 365 days of the reports filed in each test year.",
                "The model ranks firms within a year. It does not forecast how bad the year will be,\n"
                "and every interval in this study holds the six years fixed.", height=6.8)
    ax = fig.add_axes([0.07, 0.23, 0.89, 0.53])
    x = range(len(b))
    half = 0.39                                                    # the prediction line is wider than the bar (0.56)
    ax.bar(x, b["flagged"], width=0.56, color=BLUE, zorder=2)                # ink: observed defaults in the test years, as in pd-design.png
    for i, (f, p) in enumerate(zip(b["flagged"], b["predicted"])):
        # (the paper's chart drew the independence range of Table 10 as whiskers until a sixteenth referee; that range
        # assumes independent defaults, which the dispersion of the yearly counts rejects, so it is now left to Table 10)
        ax.plot([i - half, i + half], [p, p], color=ORANGE, lw=2.8, solid_capstyle="butt", zorder=4)   # amber: the one highlighted series
        ax.text(i, f + 1.1, f"{int(f)}", ha="center", va="bottom", fontsize=12, fontweight="bold", color=INK, zorder=5)
        ax.text(i + half + 0.04, p, f"{p:.0f}", ha="left", va="center", fontsize=11, color=ORANGE, fontweight="bold")
    ax.text(0.0, 1.02, "\u25A0", transform=ax.transAxes, color=BLUE, fontsize=11, va="center")
    ax.text(0.018, 1.02, "observed", transform=ax.transAxes, color=MUTED, fontsize=10.5, va="center")
    ax.plot([0.105, 0.130], [1.02, 1.02], color=ORANGE, lw=2.8, transform=ax.transAxes, clip_on=False)
    ax.text(0.138, 1.02, "predicted by the model", transform=ax.transAxes, color=MUTED, fontsize=10.5, va="center")
    ax.set_xticks(list(x))
    ax.set_xticklabels([str(y) if y != 2025 else "2025\n(to 19 Nov)" for y in b["obs_year"]], fontsize=11)
    ax.set_ylim(0, 78)
    ax.set_yticks([0, 20, 40, 60])
    if PAPER:
        ax.set_ylabel("Default firm-years", fontsize=10.5, labelpad=8)
        ax.set_xlabel("Observation year (calendar year of filing)", fontsize=10.5, labelpad=8)
    clean(ax, "y")
    save(fig, "pd-by-year.png")


def leases():
    t = pd.read_csv(os.path.join(HERE, "..", "ratios", "leases.csv"))
    r19 = t[t["fiscal_year"] == 2019].iloc[0]
    if PAPER:                    # the paper: every sample row of fiscal 2016 to 2024, not only those with a prior-year report
        t = pd.read_csv(os.path.join(HERE, "..", "post", "leases_all.csv"))
    fig = frame("In fiscal 2019, operating leases reached three in four balance sheets",
                "Share carrying an operating lease liability, among sample reports that have a prior-year report, fiscal years 2016 to 2023.\n"
                "The standard put existing lease obligations on the balance sheet, and firms were allowed to adopt it early.",
                f"In the {int(r19['first_time']):,} fiscal 2019 reports that first showed a lease liability above 1% of assets, the median rise in liabilities over assets\n"
                f"from the year before was {100 * r19['d_leverage_first_time']:.1f} percentage points, against {100 * r19['d_leverage_others']:.1f} points in the other fiscal 2019 reports.",
                height=6.6, source=SOURCE_DATA)
    ax = fig.add_axes([0.07, 0.25, 0.89, 0.50])
    x = list(range(len(t)))
    ax.bar(x, t["pct_with_lease"], width=0.58, color=[ORANGE if y >= 2019 else GREY for y in t["fiscal_year"]], zorder=2)
    for i, v in enumerate(t["pct_with_lease"]):
        ax.text(i, v + 2, f"{v:.1f}%", ha="center", va="bottom", fontsize=12, fontweight="bold")
    ax.set_xticks(x)
    ax.set_xticklabels([str(y) for y in t["fiscal_year"]], fontsize=11)
    ax.set_ylim(0, 104)
    ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_yticklabels(["0", "25%", "50%", "75%", "100%"])
    ax.annotate("New lease standard\n(ASC 842) takes effect", xy=(2.7, 60) if PAPER else (3, 77), xytext=(1.15, 45) if PAPER else (1.15, 62), fontsize=10.5, color=MUTED, ha="center",
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    if PAPER:
        ax.set_ylabel("Firm-years with an operating lease liability", fontsize=10.5, labelpad=8)
        ax.set_xlabel("Fiscal year", fontsize=10.5, labelpad=8)
    clean(ax, "y")
    save(fig, "pd-leases.png")


def extra():
    """The counts of post/extra_numbers.csv, by name."""
    return pd.read_csv(os.path.join(HERE, "..", "post", "extra_numbers.csv")).set_index("count")["value"]


def coverage_counts():
    """All default events, those with an annual report in the 365 days before, and those with none."""
    e = extra()
    return (int(e["distinct default events"]), int(e["default events with an annual report filed in the 365 days before"]),
            int(e["default events with no such report"]))


def in_words(n):
    """A small count as a word, as the text of the post writes it."""
    return {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 10: "ten", 30: "thirty"}.get(n, str(n))


def dots(ax, total, filled, rows, size, ring=1.5, solid=None, ring_colour=None, face=None):
    """One dot per event, filled column by column: the first `filled` are solid, the rest are rings."""
    xs = [k // rows for k in range(total)]
    ys = [-(k % rows) for k in range(total)]
    ax.plot(xs[:filled], ys[:filled], "o", ms=size, color=solid or BLUE, mew=0, zorder=3)
    ax.plot(xs[filled:], ys[filled:], "o", ms=size - ring, color=face or BG, mec=ring_colour or ORANGE, mew=ring, zorder=3)
    ax.set_aspect("equal", anchor="W")
    ax.axis("off")
    return xs[-1]


def design():
    t = pd.read_csv(os.path.join(HERE, "..", "sample", "rate_by_year.csv"))
    dev, test = t[t["obs_year"] <= 2018], t[t["obs_year"] >= 2020]
    fig = frame(f"The model was built on {in_words(len(dev))} years of reports and tested on {in_words(len(test))} later years",
                "Annual reports in the sample that were followed by a default event within 365 days, by the year the report was filed.",
                f"The development years hold {int(dev['rows'].sum()):,} reports, of which {int(dev['flagged_rows'].sum())} were followed by a default event. The test years hold {int(test['rows'].sum()):,},\n"
                f"of which {int(test['flagged_rows'].sum())} were. Reports filed in 2019 are left out, because the outcome windows of reports filed in 2018 run into that year.",
                height=6.9, source=SOURCE_DATA)
    ax = fig.add_axes([0.07, 0.25, 0.89, 0.53])
    for i, (year, n) in enumerate(zip(t["obs_year"], t["flagged_rows"])):
        if year == 2019:
            ax.bar(i, n, width=0.58, facecolor=BG, edgecolor=GREY, linewidth=1.3, hatch="////", zorder=2)
        else:
            ax.bar(i, n, width=0.58, color=GREY if year < 2019 else BLUE, zorder=2)       # ink: observed defaults in the test years, as in pd-by-year.png
        ax.text(i, n + 1.1, f"{int(n)}", ha="center", va="bottom", fontsize=12, fontweight="bold", color=INK, zorder=5)
    years = list(t["obs_year"])
    spans = ((years.index(2012), years.index(2018), "Development years", f"{int(dev['flagged_rows'].sum())} followed by a default event"),
             (years.index(2019), years.index(2019), "Left out", ""),
             (years.index(2020), years.index(2025), "Test years", f"{int(test['flagged_rows'].sum())} followed by a default event"))
    for lo, hi, head, note in spans:
        ax.plot([lo - 0.29, hi + 0.29], [79, 79], color=MUTED, lw=1, solid_capstyle="butt")
        ax.text((lo + hi) / 2, 86.5 if note else 81, head, ha="center", va="bottom", fontsize=11.5, fontweight="bold", color=INK)
        if note:
            ax.text((lo + hi) / 2, 81, note, ha="center", va="bottom", fontsize=10.5, color=MUTED)
    ax.set_xticks(list(range(len(t))))
    ax.set_xticklabels([str(y) if y != 2025 else "2025\n(to 19 Nov)" for y in years], fontsize=11)
    ax.set_xlim(-0.6, len(t) - 0.4)
    ax.set_ylim(0, 94)
    ax.set_yticks([0, 20, 40, 60])
    if PAPER:
        ax.set_ylabel("Flagged rows", fontsize=10.5, labelpad=8)
        ax.set_xlabel("Observation year (calendar year of filing)", fontsize=10.5, labelpad=8)
    clean(ax, "y")
    save(fig, "pd-design.png")


def transforms():
    t = pd.read_csv(os.path.join(HERE, "..", "model", "transforms.csv"))
    weight = pd.read_csv(os.path.join(HERE, "..", "model", "coefficients.csv")).set_index("term")["coefficient"]
    names = {"roa": "Return on assets", "leverage_xl": "Leverage", "ebitda_debt": "EBITDA to borrowings",
             "int_cover": "Interest cover", "wc_ta": "Working capital to assets", "ni_change": "Change in net income"}
    five = t[t["group"] != "missing"]
    one_way = []
    for key, name in names.items():
        step = five.loc[five["input"] == key, "value"].diff().dropna()
        if (step > 0).all() or (step < 0).all():
            one_way.append(name if name[1].isupper() else name[0].lower() + name[1:])      # an acronym keeps its capitals
    rest = len(names) - len(one_way)
    thin, groups = int((five["flagged"] < 10).sum()), len(five)
    if one_way and rest:
        first = (f"The values of {' and of '.join(one_way)} rise or fall in one direction across the five groups.\n"
                 f"Those of the other {in_words(rest)} ratios do not. ")
    else:
        first = (f"The values of {'all ' + in_words(len(names)) if one_way else 'none of the ' + in_words(len(names))} ratios "
                 f"rise or fall in one direction across the five groups.\n")
    tall = 9.45
    fig = frame("Each ratio enters the model through the value of the group it falls in",
                "Value of each group in the development years: the log-odds of the group's default rate less the log-odds of the average rate,\n"
                "after shrinkage. Group 1 is the lowest fifth of the ratio and group 5 the highest. Weight: the ratio's coefficient in the score.",
                first + f"{in_words(thin).capitalize()} of the {in_words(groups)} groups hold fewer than ten flagged reports.",
                height=tall, source=SOURCE_DATA)
    key_y = 1 - 2.02 / tall
    for x, col, hollow, text in ((0.035, ORANGE, False, "default rate above the average"), (0.262, BLUE, False, "below the average"),
                                 (0.405, MUTED, True, "reports where the ratio is missing")):
        fig.patches.append(matplotlib.patches.Rectangle((x, key_y - 0.006), 0.011, 0.013, transform=fig.transFigure,
                                                        facecolor=BG if hollow else col, edgecolor=col, linewidth=1.3))
        fig.text(x + 0.017, key_y, text, fontsize=10.5, color=MUTED, va="center")
    left, width, gap, height = 0.065, 0.265, 0.049, 1.8 / tall
    for n, (key, name) in enumerate(names.items()):
        row, col = divmod(n, 3)
        ax = fig.add_axes([left + col * (width + gap), 1 - (4.7 + row * 2.95) / tall, width, height])
        g = t[t["input"] == key]
        for i, (group, v) in enumerate(zip(g["group"], g["value"])):
            x = i if group != "missing" else i + 0.55
            colour = ORANGE if v > 0 else BLUE
            if group == "missing":
                ax.bar(x, v, width=0.62, facecolor=BG, edgecolor=colour, linewidth=1.5, zorder=2)
            else:
                ax.bar(x, v, width=0.62, color=colour, zorder=2)
            ax.text(x, v + (0.12 if v > 0 else -0.14), f"{v:+.2f}".replace("-", "−"), ha="center", va="bottom" if v > 0 else "top",
                    fontsize=10, color=INK, zorder=5, bbox=boxed())
        ax.axhline(0, color=MUTED, lw=1, zorder=3)
        ax.text(0, 1.20, name, transform=ax.transAxes, fontsize=12, fontweight="bold", va="bottom")
        ax.text(0, 1.165, f"weight {weight[key]:.3f}", transform=ax.transAxes, fontsize=10.5, color=MUTED, va="top")
        ax.set_xticks([0, 1, 2, 3, 4, 5.55])
        ax.set_xticklabels(["1", "2", "3", "4", "5", "missing"], fontsize=10.5)
        ax.set_xlim(-0.6, 6.15)
        ax.set_ylim(-3.55, 1.95)
        ax.set_yticks([-3, -2, -1, 0, 1])
        ax.set_yticklabels(["−3", "−2", "−1", "0", "+1"] if col == 0 else [])
        clean(ax, "y")
    save(fig, "pd-transforms.png")


def coverage():
    total, with_report, none = coverage_counts()
    kept = int(extra()["distinct default events behind the flagged rows of the sample"])
    fig = frame(f"For {none} of the {total} default events there is no annual report to score",
                "Each dot is one default event. Filled: an annual report was filed in the 365 days before the event. Ring: none was.",
                f"The accuracy ratios in this study carry no information about the {none} default events with no such report.\n"
                f"The sample's rules remove more: its flagged reports come from {kept} of the {with_report} events that have one.",
                height=6.9, source=SOURCE_DATA)
    ax = fig.add_axes([0.035, 0.225, 0.93, 0.56])
    rows = 16
    last = dots(ax, total, with_report, rows, size=9.4)
    first_ring = with_report // rows + (1 if with_report % rows else 0)
    ax.plot([0], [1.75], "o", ms=9.4, color=BLUE, mew=0, clip_on=False)
    ax.text(0.75, 1.75, f"{with_report} with a report in the 365 days before ({100 * with_report / total:.0f}%)", fontsize=12, fontweight="bold", va="center", color=INK)
    ax.plot([first_ring], [1.75], "o", ms=7.9, color=BG, mec=ORANGE, mew=1.5, clip_on=False)
    ax.text(first_ring + 0.75, 1.75, f"{none} with none ({100 * none / total:.0f}%)", fontsize=12, fontweight="bold", va="center", color=INK)
    ax.set_xlim(-0.6, last + 0.6)
    ax.set_ylim(-rows + 0.4, 2.6)
    save(fig, "pd-coverage.png")


def two_clocks():
    e = extra()
    total, early = int(e["distinct default events"]), int(e["default events whose report the naive clock flags although it was filed on or after the event"])
    lag = int(pd.read_parquet(os.path.join(HERE, "..", "panel", "data", "panel.parquet"), columns=["lag_days"])["lag_days"].median())
    year_end = pd.Timestamp(2021, 12, 31)                          # the example's fiscal year end; only the day and month are shown
    filed = year_end + pd.Timedelta(days=lag)
    filed_on = f"{filed.day} {filed.strftime('%B')}"
    default = 45                                                   # the example's default event, in days after the year end: 14 February
    last_day = 462                                                 # the right end of the time axis, in days after the year end
    fig = frame("A year-end clock lets a default flag a report that had not yet been filed",
                f"One report under two clocks, as an example. The fiscal year ends on 31 December, the firm defaults in mid-February, and the annual\n"
                f"report is filed on {filed_on}, {lag} days after the year end (the median gap in the panel of annual reports).",
                f"On the year-end clock, {early} of the {total} default events flag a report that was filed on or after the event.\n"
                f"On the filing-date clock none can, because a report is flagged only by an event after its filing date.", height=7.5, source=SOURCE_DATA)
    ax = fig.add_axes([0.035, 0.21, 0.93, 0.585])
    ax.set_xlim(-128, 470)
    ax.set_ylim(-2.6, 6.1)
    ax.axis("off")
    axis_y = 3.55
    ax.plot([-20, last_day], [axis_y, axis_y], color=MUTED, lw=1.2, solid_capstyle="butt")
    for k in range(16):                                            # a tick at the start of each month, a name at each quarter
        month = year_end + pd.Timedelta(days=1) + pd.DateOffset(months=k)
        d = (month - year_end).days
        ax.plot([d, d], [axis_y - 0.09, axis_y + 0.09], color=MUTED, lw=1)
        if month.month in (1, 4, 7, 10):
            ax.text(d, axis_y - 0.22, month.strftime("%b"), fontsize=10, color=MUTED, ha="center", va="top")
    ax.text(-128, axis_y, "Time", fontsize=10.5, color=MUTED, va="center", ha="left")
    # the three dates
    for d, label, sub, y, ha, col in ((0, "Fiscal year ends", "31 December", 4.55, "right", INK),
                                      (default, "Default event", "mid-February", 5.45, "center", ORANGE),
                                      (lag, "Report filed", filed_on, 4.55, "left", INK)):
        ax.plot([d, d], [axis_y, y - 0.42], color=ORANGE if col == ORANGE else MUTED, lw=1.1)
        ax.plot([d], [axis_y], "o", ms=8.5, color=col, mec=BG, mew=1.3, zorder=5)
        dx = {"right": -5, "center": 0, "left": 5}[ha]
        ax.text(d + dx, y + 0.02, label, fontsize=11.5, fontweight="bold", color=INK, ha=ha, va="bottom")
        ax.text(d + dx, y - 0.02, sub, fontsize=10.5, color=MUTED, ha=ha, va="top")
    ax.plot([default, default], [axis_y, -2.0], color=ORANGE, lw=1.1, ls=(0, (3, 3)), zorder=1)
    # the two outcome windows of 365 days
    for start, y, col, head, note, verdict in (
            (0, 1.55, ORANGE, "Year-end clock", "the report is dated 31 December, and its 365 days of outcomes start then",
             "The default falls inside the window: the report is flagged."),
            (lag, -0.75, BLUE, "Filing-date clock", f"the report is dated {filed_on}, and its 365 days of outcomes start then",
             "The default came before the filing: the report is not flagged.\nThe sample leaves the report out, because it was filed after the firm's own default.")):
        inside = start <= default
        ax.barh(y, 365, left=start, height=0.5, color=col, zorder=2)
        ax.text(-128, y + 0.16, head, fontsize=11.5, fontweight="bold", color=INK, ha="left", va="center")
        ax.text(max(start, default) + 7, y + 0.42, note, fontsize=10.5, color=MUTED, ha="left", va="bottom")
        ax.text(max(start, default) + 7, y - 0.42, verdict, fontsize=11, color=INK, ha="left", va="top", linespacing=1.5)
        ax.plot([default], [y], "D", ms=8, color=INK if inside else BG, mec=BG if inside else ORANGE, mew=1.6, zorder=6)
    save(fig, "pd-two-clocks.png")


CARD_PAPER, CARD_INK, CARD_AMBER = "#F6F2E9", "#15171B", "#8C5A0E"      # the paper, ink and amber of the calculator page


def card_font(file, fallback):
    """A typeface of the card, read from figures/fonts/ (SIL Open Font License); the fallback family if the file is not there."""
    path = os.path.join(HERE, "fonts", file)
    if os.path.exists(path):
        return matplotlib.font_manager.FontProperties(fname=path)
    print(f"warning: {path} not found, the card falls back to the {fallback} family")
    return matplotlib.font_manager.FontProperties(family=fallback)


def card():
    """The picture shown with a link to the post: 2400 by 1260 pixels, with everything inside the middle 84% of the width,
    because the home page crops it to 16:10. It is set in ink on paper, like the calculator page: Fraunces for the number
    and the sentence, IBM Plex Mono for the line above them, ink dots for the events with a report and amber rings for
    those with none, row by row."""
    total, with_report, none = coverage_counts()
    display, medium, mono = (card_font("Fraunces-SemiBold.ttf", "serif"), card_font("Fraunces-Medium.ttf", "serif"),
                             card_font("IBMPlexMono-Medium.ttf", "monospace"))
    fig = plt.figure(figsize=(12, 6.3), dpi=200, facecolor=CARD_PAPER)
    left = 0.128
    fig.text(left, 0.812, f"OF {total} DEFAULT EVENTS", fontsize=21, color=CARD_AMBER, va="center", fontproperties=mono)
    fig.add_artist(matplotlib.lines.Line2D([left, 0.452], [0.752, 0.752], color=CARD_INK, linewidth=1.2))
    fig.text(left - 0.006, 0.535, f"{none}", fontsize=168, color=CARD_INK, va="center", fontproperties=display)
    fig.text(left, 0.292, "had no annual report", fontsize=28.5, color=CARD_INK, va="center", fontproperties=medium)
    fig.text(left, 0.196, "in the 365 days before", fontsize=28.5, color=CARD_INK, va="center", fontproperties=medium)
    ax = fig.add_axes([0.512, 0.14, 0.362, 0.72])
    ax.set_facecolor(CARD_PAPER)
    cols = 31                                       # filled row by row, so the short last row sits at the bottom right
    rows = -(-total // cols)
    xs, ys = [k % cols for k in range(total)], [-(k // cols) for k in range(total)]
    ax.plot(xs[:with_report], ys[:with_report], "o", ms=8.0, color=CARD_INK, mew=0)
    ax.plot(xs[with_report:], ys[with_report:], "o", ms=8.0 - 1.75, color=CARD_PAPER, mec=CARD_AMBER, mew=1.75)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.set_xlim(-0.6, cols - 0.4)
    ax.set_ylim(-rows + 0.4, 0.6)
    ax.set_anchor("C")
    fig.savefig(os.path.join(OUT, "pd-card-paper.png"), facecolor=CARD_PAPER)
    plt.close(fig)


if __name__ == "__main__":
    charts = (summary, clock, calibration, by_year, leases) if PAPER else (summary, clock, calibration, by_year, leases,
                                                                           design, transforms, coverage, two_clocks, card)
    only = [a for a in sys.argv[1:] if not a.startswith("--")]      # e.g. "--paper by_year" draws that chart alone
    for f in charts:
        if only and f.__name__ not in only:
            continue
        f()
        print("wrote", f.__name__)
