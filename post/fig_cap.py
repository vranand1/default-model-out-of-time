"""Figure 6 of the paper, redrawn in the style of Figures 1 to 5: the cumulative accuracy profiles that post/holdout_inperiod_stops_bootstrap.py
first drew. The same two curves, from the same inputs: the published probabilities of the test rows with their flags
(read after the opening, as holdout_groups_lags_benchmarks.py and holdout_inperiod_stops_bootstrap.py read them, through ratios/ratios.parquet), and the left-out
probabilities of the development rows. No statistic is computed or printed beyond the two curves themselves, nothing
in test/ is run or imported, and no gap flag is read.

    python fig_cap.py              writes paper/figures/fig-cap.png
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
R = pd.read_parquet(os.path.join(HERE, "..", "ratios", "ratios.parquet"), columns=["cik", "period_end", "split", "default_flag"])
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd", "pd_left_out"])
keep_r, keep_s = R["split"].isin(["development", "test"]), S["split"].isin(["development", "test"])
R, S = R[keep_r].reset_index(drop=True), S[keep_s].reset_index(drop=True)
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
dev, test = R["split"].eq("development").to_numpy(), R["split"].eq("test").to_numpy()
y = R["default_flag"].astype(float).to_numpy()


def cap(p, f):
    o = np.argsort(-p, kind="mergesort")
    return np.r_[0, np.arange(1, p.size + 1) / p.size], np.r_[0, np.cumsum(f[o]) / f.sum()]


INK, MUTED, GRID, BLUE, GREY = "#111111", "#444444", "#D5D5D5", "#1F5FBF", "#777777"
plt.rcParams.update({"font.family": ["Helvetica Neue", "Helvetica", "Arial"], "text.color": INK, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED})
fig, ax = plt.subplots(figsize=(11, 6.2), dpi=200)
ax.plot([0, 1], [0, 1], color=GREY, lw=1.0, ls=(0, (4, 4)))
x, c = cap(S["pd_left_out"].to_numpy()[dev], y[dev])
ax.plot(x, c, color=GREY, lw=2.4, label=f"Development firm-years, left out of each fit ({int(dev.sum()):,}; {int(y[dev].sum())} default firm-years)")
x, c = cap(S["pd"].to_numpy()[test], y[test])
ax.plot(x, c, color=BLUE, lw=2.4, label=f"Holdout firm-years, frozen fit ({int(test.sum()):,}; {int(y[test].sum())} default firm-years)")
ax.set_xlim(0, 1)
ax.set_ylim(0, 1.01)
ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
ax.set_xticklabels(["0", "20%", "40%", "60%", "80%", "100%"])
ax.set_yticks([0, 0.25, 0.5, 0.75, 1.0])
ax.set_yticklabels(["0", "25%", "50%", "75%", "100%"])
ax.set_xlabel("Share of firm-years, riskiest first", fontsize=10.5, labelpad=8)
ax.set_ylabel("Share of default firm-years captured", fontsize=10.5, labelpad=8)
for s in ("top", "right", "left", "bottom"):
    ax.spines[s].set_visible(False)
ax.tick_params(length=0, labelsize=10.5)
ax.grid(axis="both", color=GRID, lw=0.7)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="lower right", fontsize=10.5)
fig.savefig(os.path.join(HERE, "..", "paper", "figures", "fig-cap.png"), bbox_inches="tight", pad_inches=0.12, facecolor="white")
print("wrote paper/figures/fig-cap.png")
