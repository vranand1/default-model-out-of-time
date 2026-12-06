"""Figure 3 redrawn in the paper's serif typeface, beside Figure 2, as a twenty-first referee asked.

    python fig3_serif.py            writes paper/figures/fig-by-year.png (under ten seconds)

The script reads no file. Its only inputs are the counts printed in Table 7 of the paper, copied below: the default
firm-years observed in each holdout observation year and the default firm-years the frozen fit predicts. It opens
nothing in test/, reads no flag column of any data file and no firm-year; the assertions below stop it if the copied
counts no longer add to the totals that Table 7 prints.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "paper", "figures", "fig-by-year.png")

# ---- the only input: the printed counts of Table 7, never a firm-year or a flag column -----------------------------------
YEARS = ["2020", "2021", "2022", "2023", "2024", "2025\n(to 19 November)"]
OBSERVED = [45, 5, 30, 66, 52, 21]                 # Table 7, "Default firm-years"
PREDICTED = [31.3, 33.7, 30.2, 35.8, 34.2, 27.4]   # Table 7, "Predicted default firm-years"
assert sum(OBSERVED) == 219, "the total of Table 7"
assert abs(sum(PREDICTED) - 192.7) < 0.15, "the total of Table 7, from rounded yearly figures"
assert len(YEARS) == len(OBSERVED) == len(PREDICTED) == 6, "six holdout years"
TEST = os.path.realpath(os.path.join(HERE, "..", "test")) + os.sep
assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"

INK, MUTED, GRID, BLUE = "#111111", "#444444", "#E3E3E3", "#2E4A6B"   # one muted accent
plt.rcParams.update({"pdf.fonttype": 42, "font.family": ["STIX Two Text", "Times New Roman", "serif"], "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED})

fig, ax = plt.subplots(figsize=(6.2, 3.4), dpi=300)
xs = range(len(YEARS))
ax.bar(xs, OBSERVED, width=0.56, color="#B9C3CF", edgecolor=BLUE, linewidth=0.6, zorder=2, label="Observed")
for x, o, p in zip(xs, OBSERVED, PREDICTED):
    ax.plot([x - 0.38, x + 0.38], [p, p], color=INK, lw=1.6, zorder=3, label="Predicted by the model" if x == 0 else None)
    inside = abs(o - p) < 5                                                 # a label that the predicted line would cross goes inside the bar
    ax.annotate(f"{o}", (x, o), xytext=(0, -4 if inside else 3), textcoords="offset points", ha="center",
                va="top" if inside else "bottom", fontsize=8.5, color=INK)
    ax.annotate(f"{p:.0f}", (x + 0.38, p), xytext=(3, 0), textcoords="offset points", ha="left", va="center", fontsize=8, color=INK)
ax.set_xticks(list(xs))
ax.set_xticklabels(YEARS, fontsize=9)
ax.set_ylim(0, 75)
ax.set_yticks([0, 20, 40, 60])
ax.set_xlabel("Observation year (calendar year of filing)", fontsize=9.5, labelpad=6)
ax.set_ylabel("Default firm-years", fontsize=9.5, labelpad=6)
for s in ["top", "right", "left", "bottom"]:
    ax.spines[s].set_visible(False)
ax.tick_params(length=0, labelsize=9)
ax.grid(axis="y", color=GRID, lw=0.6)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="upper left", fontsize=8.5, handletextpad=0.5, borderaxespad=0.2)
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.06, facecolor="white")
fig.savefig(OUT[:-4] + ".pdf", bbox_inches="tight", pad_inches=0.06, facecolor="white")   # the vector copy that the PDF of the paper sets
plt.close(fig)
print("wrote", os.path.relpath(OUT, HERE))
