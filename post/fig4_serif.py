"""Figure 4 redrawn in the paper's serif style of fig1_serif.py, fig2_serif.py and fig3_serif.py: the cumulative accuracy
profiles that fig_cap.py draws, from the same inputs, written to a new file beside the one the paper now uses.

    python fig4_serif.py            writes paper/figures/fig-cap-serif.png (under ten seconds)

Post hoc in the sense of Table IA.C1: the read of the holdout default flags that fig_cap.py makes was approved again by
the author after the holdout evaluation for this redraw. What it reads: the default flags of ratios/ratios.parquet
(development and holdout rows only, as fig_cap.py, holdout_groups_lags_benchmarks.py and
holdout_inperiod_stops_bootstrap.py load them; no gap flag is read), and the 2012-2018 fit's probabilities and the
cross-validated probabilities of model/scored.parquet. No statistic is computed or printed beyond the two curves and
the counts in the legend. Nothing in test/ is run, imported or opened, and paper/figures/fig-cap.png is not touched.
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "paper", "figures", "fig-cap-serif.png")
TEST = os.path.realpath(os.path.join(HERE, "..", "test")) + os.sep
assert os.path.basename(OUT) != "fig-cap.png", "a new file, not the figure the paper uses"

R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=["cik", "period_end", "split", "default_flag"])
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd", "pd_left_out"])
R = R[R["split"].isin(["development", "test"])].reset_index(drop=True)
S = S[S["split"].isin(["development", "test"])].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
dev, test = R["split"].eq("development").to_numpy(), R["split"].eq("test").to_numpy()
y = R["default_flag"].astype(float).to_numpy()
n_dev, k_dev, n_hold, k_hold = int(dev.sum()), int(y[dev].sum()), int(test.sum()), int(y[test].sum())
assert (n_dev, k_dev, n_hold, k_hold) == (28093, 218, 23027, 219), "the counts of the caption of Figure 4"


def cap(p, f):
    o = np.argsort(-p, kind="mergesort")
    return np.r_[0, np.arange(1, p.size + 1) / p.size], np.r_[0, np.cumsum(f[o]) / f.sum()]


INK, MUTED, GRID, BLUE, GREY = "#111111", "#444444", "#E3E3E3", "#2E4A6B", "#8C8C8C"   # one muted accent
plt.rcParams.update({"pdf.fonttype": 42, "font.family": ["STIX Two Text", "Times New Roman", "serif"], "text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED})

fig, ax = plt.subplots(figsize=(4.4, 3.8), dpi=300)            # set at its natural size in the paper
ax.plot([0, 1], [0, 1], color=GREY, lw=0.9, ls=(0, (4, 3)), zorder=1)
x, c = cap(S["pd_left_out"].to_numpy()[dev], y[dev])
ax.plot(x, c, color=GREY, lw=1.5, zorder=2, label="Development, cross-validated fits")    # the counts are in the figure note
x, c = cap(S["pd"].to_numpy()[test], y[test])
ax.plot(x, c, color=BLUE, lw=1.5, zorder=3, label="Holdout, 2012–2018 fit")
ax.set_xlim(0, 1)
ax.set_ylim(0, 1.01)
ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
ax.set_xticklabels(["0%", "20%", "40%", "60%", "80%", "100%"])
ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
ax.set_yticklabels(["0%", "25%", "50%", "75%", "100%"])
ax.set_xlabel("Share of firm-years, riskiest first", fontsize=9, labelpad=5)
ax.set_ylabel("Share of default firm-years captured", fontsize=9, labelpad=5)
for s in ["top", "right", "left", "bottom"]:
    ax.spines[s].set_visible(False)
ax.tick_params(length=0, labelsize=8.5)
ax.grid(axis="both", color=GRID, lw=0.6)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="lower right", fontsize=8, handletextpad=0.5, borderaxespad=0.3)
assert not any(os.path.realpath(getattr(m, "__file__", None) or "").startswith(TEST) for m in list(sys.modules.values())), "opens nothing in test/"
fig.savefig(OUT, bbox_inches="tight", pad_inches=0.06, facecolor="white")
fig.savefig(OUT[:-4] + ".pdf", bbox_inches="tight", pad_inches=0.06, facecolor="white")   # the vector copy that the PDF of the paper sets
plt.close(fig)
print("wrote", os.path.relpath(OUT, HERE))
