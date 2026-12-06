"""Figure 2 redrawn in the paper's serif typeface, with labels that do not overlap, as a twentieth referee asked.

    python fig2_serif.py            writes paper/figures/fig-reliability.png (under ten seconds)

Development-only in the sense of the plan: the script reads one file, post/fig_reliability.csv, the band aggregates
that fig_ref11.py wrote (counts of firm-years, default firm-years and summed probabilities in each calibration band).
It reads no firm-year, no flag column of any data file and no holdout default flag, and it opens nothing in test/;
the assertions below stop it if the input is anything else. The holdout counts in the CSV are the frozen band counts
of Table 6; the vertical bars are 95% Clopper-Pearson intervals from those counts alone. After a twenty-fifth
referee the holdout legend names the 2012-2018 fit, the paper's term, in place of "frozen fit".
"""
import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy.stats import beta as beta_dist

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "fig_reliability.csv")
OUT = os.path.join(HERE, "..", "paper", "figures", "fig-reliability.png")

# ---- the only input: band aggregates, never a firm-year or a flag column -------------------------------------------------
assert os.path.dirname(os.path.realpath(SRC)) == os.path.realpath(HERE), "reads only a CSV in post/"
assert os.sep + "test" + os.sep not in os.path.realpath(SRC), "opens nothing in test/"
rows = list(csv.DictReader(open(SRC, encoding="utf-8")))
COLS = ["band", "dev_rows", "dev_flagged", "dev_predicted", "dev_observed_per_1000", "dev_predicted_per_1000",
        "holdout_rows", "holdout_flagged", "holdout_predicted", "holdout_observed_per_1000", "holdout_predicted_per_1000"]
assert list(rows[0].keys()) == COLS, "the input must be the band aggregates of fig_ref11.py"
assert [r["band"] for r in rows] == ["1 to 4", "5", "6", "7", "8", "9", "10"], "seven bands, bands 1 to 4 pooled"
for r in rows:
    for k in COLS[1:]:
        r[k] = float(r[k])
n_dev, k_dev = int(sum(r["dev_rows"] for r in rows)), int(sum(r["dev_flagged"] for r in rows))
n_hold, k_hold = int(sum(r["holdout_rows"] for r in rows)), int(sum(r["holdout_flagged"] for r in rows))
assert (n_dev, k_dev, n_hold, k_hold) == (28093, 218, 23027, 219), "the totals of Tables 1 and 6"

INK, MUTED, GRID, BLUE, GREY = "#111111", "#444444", "#E3E3E3", "#2E4A6B", "#8C8C8C"   # one muted accent
plt.rcParams.update({"pdf.fonttype": 42, "font.family": ["STIX Two Text", "Times New Roman", "serif"], "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED})

fig, ax = plt.subplots(figsize=(4.4, 3.8), dpi=300)            # set at its natural size in the paper
lo, hi = 0.15, 80
ax.plot([lo, hi], [lo, hi], color=GREY, lw=0.9, ls=(0, (4, 3)), zorder=1)
for key, colour, marker, label in [("dev", GREY, "s", "Development, cross-validated fits"),
                                   ("holdout", BLUE, "o", "Holdout, 2012\u20132018 fit")]:
    xs = [r[f"{key}_predicted_per_1000"] for r in rows]
    ys = [r[f"{key}_observed_per_1000"] for r in rows]
    assert all(r[f"{key}_flagged"] > 0 for r in rows)                    # no empty band, so every point is on the log scale
    ax.plot(xs, ys, color=colour, lw=1.3, zorder=2)
    ax.scatter(xs, ys, s=26, color=colour, marker=marker, zorder=3, label=label, edgecolor="white", linewidth=0.5)
for r in rows:                                                          # 95% Clopper-Pearson intervals, holdout band counts
    k, n = r["holdout_flagged"], r["holdout_rows"]
    lo_cp, hi_cp = beta_dist.ppf(0.025, k, n - k + 1), beta_dist.ppf(0.975, k + 1, n - k)
    x0 = r["holdout_predicted_per_1000"]
    ax.plot([x0] * 2, [1000 * lo_cp, 1000 * hi_cp], color=BLUE, lw=0.8, zorder=2)
    for yc in (1000 * lo_cp, 1000 * hi_cp):                              # a cap at each end, inside the plotted range
        assert lo < yc < hi
        ax.plot([x0 / 1.06, x0 * 1.06], [yc, yc], color=BLUE, lw=0.8, zorder=2)
# Band labels sit to the upper left of each holdout point, away from the diagonal and the development curve, which lie
# below and to the right; band 10, which falls below the diagonal, is labelled to its right.
for r in rows:
    x, y = r["holdout_predicted_per_1000"], r["holdout_observed_per_1000"]
    right = r["band"] == "10"
    ax.annotate(r["band"], (x, y), xytext=(7, -2) if right else (-6, 5), textcoords="offset points",
                ha="left" if right else "right", va="center" if right else "bottom", fontsize=8.5, color=BLUE)
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlim(lo, hi)
ax.set_ylim(lo, hi)
ticks = [0.2, 0.5, 1, 2, 5, 10, 20, 50]                               # 0.2 shows the development point of bands 1 to 4
ax.set_xticks(ticks)
ax.set_xticklabels([f"{t:g}" for t in ticks])
ax.set_yticks(ticks)
ax.set_yticklabels([f"{t:g}" for t in ticks])
ax.minorticks_off()
ax.set_xlabel("Predicted default firm-years per 1,000 (log scale)", fontsize=9, labelpad=5)
ax.set_ylabel("Observed default firm-years per 1,000 (log scale)", fontsize=9, labelpad=5)
for s in ["top", "right", "left", "bottom"]:
    ax.spines[s].set_visible(False)
ax.tick_params(length=0, labelsize=8.5)
ax.grid(axis="both", color=GRID, lw=0.6)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="lower right", fontsize=8, handletextpad=0.4, borderaxespad=0.3)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.06, facecolor="white")
fig.savefig(OUT[:-4] + ".pdf", bbox_inches="tight", pad_inches=0.06, facecolor="white")   # the vector copy that the PDF of the paper sets
plt.close(fig)
print("wrote", os.path.relpath(OUT, HERE))
