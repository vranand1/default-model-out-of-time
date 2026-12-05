"""The five charts of the blog post and of the paper's Appendix B, drawn from the output files of the scripts.

    cd figures && python make_figures.py            # dark charts for the blog post: pd-*.png
    cd figures && python make_figures.py --paper    # light charts for the paper:    ../paper/figures/fig-*.png

Reads   ../test/results.csv, ../test/by_year.csv, ../test/calibration.csv, ../ratios/leases.csv
Writes  pd-summary.png, pd-clock.png, pd-calibration.png, pd-by-year.png, pd-leases.png  (or fig-*.png with --paper)

Reads   ../test/results_rehearsal.csv too, for the left-out accuracy ratio of the development years and its interval.
One result is typed here, because no output file holds it: the calibration slope (0.793) and its floor (0.8), which the
test script prints and the paper quotes. Every other number is read from a file.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
BG, PANEL, INK, MUTED, GRID = "#181818", "#202020", "#F2F2F2", "#B4B8BE", "#3A3D42"
BLUE, ORANGE, GREEN, GREY = "#5B9DF9", "#F0883E", "#4CC38A", "#8B9098"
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
plt.rcParams.update({"font.family": ["Helvetica Neue", "Helvetica", "Arial"], "text.color": INK, "axes.edgecolor": GRID,
                     "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED, "figure.facecolor": BG,
                     "axes.facecolor": BG, "savefig.facecolor": BG})


def frame(title, subtitle, takeaway, height=7.15, source=None):
    fig = plt.figure(figsize=(11, height), dpi=200)
    if PAPER:
        return fig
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
        ("Development years (2012 to 2018)", None, GREY),
        ("Test years (2020 to 2025), all 23,027 rows", "model, all rows", BLUE),
        ("head", "Test years, by whether the registrant has a development row"),
        ("Registrants with a development row", "model, registrants with a development row", BLUE),
        ("Registrants with none", "model, registrants with no development row", ORANGE),
        ("head", "Against Altman's Z″, on 21,098 test rows"),
        ("The model", "model, rows with a benchmark score", BLUE),
        ("Altman's Z″, published coefficients", "benchmark, rows with a benchmark score", GREY),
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
    clean(ax)
    save(fig, "pd-summary.png")


def clock():
    r = results()
    rows = [("Model minus the benchmark Z″", "model minus benchmark", BLUE),
            ("Year-end clock: reported minus delivered", "reported minus delivered", ORANGE),
            ("Year-end fit minus filing-date fit, same rows", "naive fit minus as-of fit", GREY),
            ("Lease adjustment to the benchmark: with minus without", "lease step: with minus without", GREY)]
    reach = 2.498                                                      # four verdicts judged together (paper, Table 5)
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
    clean(ax)
    save(fig, "pd-clock.png")


def calibration():
    c = pd.read_csv(os.path.join(HERE, "..", "test", "calibration.csv"))
    first = c.iloc[:4].sum(numeric_only=True)
    rows = [("Bands 1 to 4", 1000 * first["predicted"] / first["rows"], 1000 * first["flagged"] / first["rows"], int(first["flagged"]))]
    for k in range(4, 10):
        rows.append((f"Band {k + 1}", c.loc[k, "predicted_per_1000"], c.loc[k, "observed_per_1000"], int(c.loc[k, "flagged"])))
    total_pred, total_obs = c["predicted"].sum(), int(c["flagged"].sum())
    fig = frame("Too few defaults predicted below the riskiest band, too many in it",
                "Defaults per 1,000 annual reports in each band of predicted probability, test years 2020 to 2025, on a log scale.\n"
                "Hollow dots are predicted, filled dots observed. Band limits are the deciles of predicted probability in the development years.",
                f"The model predicted {total_pred:.1f} defaults in total and {total_obs} were observed, {total_obs / total_pred:.2f} times the prediction. It predicted too few in bands 1 to 4\n"
                f"together and in each of bands 5 to 9, and too many in band 10. The calibration slope was {CALIBRATION_SLOPE}, below the floor of {SLOPE_FLOOR} fixed in advance.",
                height=7.4)
    ax = fig.add_axes([0.16, 0.27, 0.50, 0.50])
    for i, (label, pred, obs, n) in enumerate(rows):
        y = -i
        ax.plot([pred, obs], [y, y], color=GRID, lw=3, solid_capstyle="round", zorder=1)
        ax.plot([pred], [y], "o", ms=10, color=BG, mec=BLUE, mew=2.2, zorder=3)
        ax.plot([obs], [y], "o", ms=10, color=ORANGE, mec=BG, mew=1.5, zorder=3)
        ax.text(1.05, y, f"{pred:.1f}", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=11, color=BLUE, fontweight="bold")
        ax.text(1.20, y, f"{obs:.1f}", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=11, color=ORANGE, fontweight="bold")
        ax.text(1.36, y, f"{n}", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=11, color=MUTED)
    for x, head in ((1.05, "predicted"), (1.20, "observed"), (1.36, "defaults")):
        ax.text(x, 0.72, head, transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=10, color=MUTED)
    ax.text(1.20, 1.25, "per 1,000 reports", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=10, color=MUTED)
    ax.text(1.36, 1.25, "observed", transform=ax.get_yaxis_transform(), va="center", ha="right", fontsize=10, color=MUTED)
    ax.set_xscale("log")
    ax.set_xlim(0.3, 70)
    ax.set_xticks([0.5, 1, 2, 5, 10, 20, 50])
    ax.set_xticklabels(["0.5", "1", "2", "5", "10", "20", "50"])
    ax.minorticks_off()
    ax.set_yticks([-i for i in range(len(rows))])
    ax.set_yticklabels([r[0] for r in rows], fontsize=11)
    ax.set_ylim(-len(rows) + 0.4, 1.5)
    ax.set_xlabel("Defaults per 1,000 annual reports (log scale)", fontsize=10.5, labelpad=8)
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
    ax.bar(x, b["flagged"], width=0.56, color=ORANGE, zorder=2)
    for i, (f, p) in enumerate(zip(b["flagged"], b["predicted"])):
        ax.plot([i - half, i + half], [p, p], color=BLUE, lw=2.8, solid_capstyle="butt", zorder=4)
        ax.text(i, f + 1.1, f"{int(f)}", ha="center", va="bottom", fontsize=12, fontweight="bold", color=INK, zorder=5)
        ax.text(i + half + 0.04, p, f"{p:.0f}", ha="left", va="center", fontsize=11, color=BLUE, fontweight="bold")
    ax.text(0.0, 1.02, "\u25A0", transform=ax.transAxes, color=ORANGE, fontsize=11, va="center")
    ax.text(0.018, 1.02, "observed", transform=ax.transAxes, color=MUTED, fontsize=10.5, va="center")
    ax.plot([0.105, 0.130], [1.02, 1.02], color=BLUE, lw=2.8, transform=ax.transAxes, clip_on=False)
    ax.text(0.138, 1.02, "predicted by the model", transform=ax.transAxes, color=MUTED, fontsize=10.5, va="center")
    ax.set_xticks(list(x))
    ax.set_xticklabels([str(y) if y != 2025 else "2025\n(to 19 Nov)" for y in b["obs_year"]], fontsize=11)
    ax.set_ylim(0, 78)
    ax.set_yticks([0, 20, 40, 60])
    clean(ax, "y")
    save(fig, "pd-by-year.png")


def leases():
    t = pd.read_csv(os.path.join(HERE, "..", "ratios", "leases.csv"))
    r19 = t[t["fiscal_year"] == 2019].iloc[0]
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
    ax.annotate("New lease standard\n(ASC 842) takes effect", xy=(3, 77), xytext=(1.15, 62), fontsize=10.5, color=MUTED, ha="center",
                arrowprops=dict(arrowstyle="-", color=MUTED, lw=0.8))
    clean(ax, "y")
    save(fig, "pd-leases.png")


if __name__ == "__main__":
    for f in (summary, clock, calibration, by_year, leases):
        f()
        print("wrote", f.__name__)
