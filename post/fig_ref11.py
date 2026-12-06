"""Two figures asked for by an eleventh referee, in the style of the paper's other figures.

    python fig_ref11.py             writes paper/figures/fig-reliability.png, paper/figures/fig-timeline.png
                                    and post/fig_reliability.csv

1. Reliability. Observed against predicted default firm-years per 1,000 in the calibration bands of Table 9 (bands
   1 to 4 pooled, as the plan fixed). The holdout curve is read as text from the frozen output of the holdout
   evaluation, test/calibration.csv, which no step here recomputes; nothing in test/ is run or imported. Its vertical
   bars are 95% Clopper-Pearson intervals from the band counts of that file alone. The
   development curve bins the development firm-years by their left-out probability at the same limits, with their
   flags read through fit_model.flags(), which refuses any row outside the development years. No holdout flag is read.
2. Dating timeline. A schematic of the two datings of one report, with no data: the fiscal year end, the filing date
   and a default event between them, and the 365-day window of each dating.
"""
import csv
import importlib.util
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
FIGS = os.path.join(HERE, "..", "paper", "figures")


def load_module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


fm = load_module("fit_model", os.path.join(HERE, "..", "model", "fit_model.py"))
INK, MUTED, GRID, BLUE, ORANGE, GREY = "#111111", "#444444", "#D5D5D5", "#1F5FBF", "#C8510A", "#777777"
plt.rcParams.update({"font.family": ["Helvetica Neue", "Helvetica", "Arial"], "text.color": INK, "axes.labelcolor": MUTED,
                     "xtick.color": MUTED, "ytick.color": MUTED})

# ---- 1. reliability -------------------------------------------------------------------------------------------------------
bands = list(csv.DictReader(open(os.path.join(HERE, "..", "test", "calibration.csv"), encoding="utf-8")))
limits = [float(b["high"]) for b in bands][:-1]                          # the nine inner limits
hold = [(sum(float(b["predicted"]) for b in bands[:4]), sum(int(b["flagged"]) for b in bands[:4]), sum(int(b["rows"]) for b in bands[:4]))]
hold += [(float(b["predicted"]), int(b["flagged"]), int(b["rows"])) for b in bands[4:]]

R = fm.load(os.path.join(HERE, "..", "ratios", "ratios.parquet"))
S = pd.read_parquet(os.path.join(HERE, "..", "model", "scored.parquet"), columns=["cik", "period_end", "split", "pd_left_out"])
assert (R["cik"].values == S["cik"].values).all() and (R["period_end"].values == S["period_end"].values).all()
dev = R["split"].eq("development").to_numpy()
D = R[dev].reset_index(drop=True)
y = fm.flags(D).to_numpy()
p = S.loc[dev, "pd_left_out"].to_numpy()
band = np.searchsorted(np.asarray(limits), p, side="left")                # a probability equal to a limit goes to the lower band
band = np.maximum(band, 3)                                                # bands 1 to 4 pooled (indices 0 to 3)
devrows = []
for k in range(3, 10):
    m = band == k
    devrows.append((p[m].sum(), int(y[m].sum()), int(m.sum())))

rows = []
names = ["1 to 4"] + [str(k) for k in range(5, 11)]
for name, (pe, fl, n), (hpe, hfl, hn) in zip(names, devrows, hold):
    rows.append({"band": name, "dev_rows": n, "dev_flagged": fl, "dev_predicted": pe, "dev_observed_per_1000": 1000 * fl / n,
                 "dev_predicted_per_1000": 1000 * pe / n, "holdout_rows": hn, "holdout_flagged": hfl, "holdout_predicted": hpe,
                 "holdout_observed_per_1000": 1000 * hfl / hn, "holdout_predicted_per_1000": 1000 * hpe / hn})
pd.DataFrame(rows).to_csv(os.path.join(HERE, "fig_reliability.csv"), index=False)

fig, ax = plt.subplots(figsize=(8.6, 6.4), dpi=200)
lo, hi = 0.2, 80
ax.plot([lo, hi], [lo, hi], color=GREY, lw=1.0, ls=(0, (4, 4)))
for key, colour, marker, label in [("dev", GREY, "s", "Development firm-years, left out of each fit (28,093; 218 default firm-years)"),
                                   ("holdout", BLUE, "o", "Holdout firm-years, frozen fit (23,027; 219 default firm-years)")]:
    xs = np.array([r[f"{key}_predicted_per_1000"] for r in rows])
    ys = np.array([max(r[f"{key}_observed_per_1000"], lo * 1.05) for r in rows])
    zero = np.array([r[f"{key}_flagged"] == 0 for r in rows])
    ax.plot(xs, ys, color=colour, lw=1.6, zorder=2)
    ax.scatter(xs[~zero], ys[~zero], s=46, color=colour, marker=marker, zorder=3, label=label)
    if zero.any():
        ax.scatter(xs[zero], ys[zero], s=46, facecolor="white", edgecolor=colour, marker=marker, zorder=3)
# 95% Clopper-Pearson intervals for the holdout observed rates, from the frozen band counts alone (firm-years independent)
from scipy.stats import beta as beta_dist
for r in rows:
    k, n = r["holdout_flagged"], r["holdout_rows"]
    lo_cp = beta_dist.ppf(0.025, k, n - k + 1) if k > 0 else 0.0
    hi_cp = beta_dist.ppf(0.975, k + 1, n - k)
    ax.plot([r["holdout_predicted_per_1000"]] * 2, [max(1000 * lo_cp, lo * 1.05), 1000 * hi_cp], color=BLUE, lw=1.0, alpha=0.75, zorder=2)
for r in rows:
    ax.annotate(r["band"], (r["holdout_predicted_per_1000"], r["holdout_observed_per_1000"]), xytext=(6, -12),
                textcoords="offset points", fontsize=8.5, color=MUTED)
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_xlim(lo, hi)
ax.set_ylim(lo, hi)
ticks = [0.5, 1, 2, 5, 10, 20, 50]
ax.set_xticks(ticks)
ax.set_xticklabels([f"{t:g}" for t in ticks])
ax.set_yticks(ticks)
ax.set_yticklabels([f"{t:g}" for t in ticks])
ax.minorticks_off()
ax.set_xlabel("Predicted default firm-years per 1,000 (log scale)", fontsize=10.5, labelpad=8)
ax.set_ylabel("Observed default firm-years per 1,000 (log scale)", fontsize=10.5, labelpad=8)
for s in ("top", "right", "left", "bottom"):
    ax.spines[s].set_visible(False)
ax.tick_params(length=0, labelsize=10)
ax.grid(axis="both", color=GRID, lw=0.7)
ax.set_axisbelow(True)
ax.legend(frameon=False, loc="upper left", fontsize=9.5)
fig.savefig(os.path.join(FIGS, "fig-reliability.png"), bbox_inches="tight", pad_inches=0.12, facecolor="white")
plt.close(fig)

# ---- 2. dating timeline (a schematic, no data) -------------------------------------------------------------------------------
fig, ax = plt.subplots(figsize=(11, 3.9), dpi=200)
ax.set_xlim(-40, 560)
ax.set_ylim(-1.9, 2.15)
ax.axis("off")
tau, event, t = 0, 50, 90                                                 # days: fiscal year end, default event, filing date
ax.annotate("", xy=(555, 0), xytext=(-35, 0), arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.1))
ax.text(555, -0.28, "time", ha="right", va="top", fontsize=9.5, color=MUTED)
for x, lab, sub in [(tau, "Fiscal year end", r"$\tau_i$"), (t, "Filing date", r"$t_i$")]:
    ax.plot([x, x], [-0.18, 0.18], color=INK, lw=1.6)
    ax.text(x, -0.38, lab, ha="center", va="top", fontsize=10)
    ax.text(x, -0.82, sub, ha="center", va="top", fontsize=11)
ax.plot([event], [0], marker="X", ms=11, color=ORANGE, zorder=4)
ax.text(event, 0.32, "Default event $e$", ha="center", va="bottom", fontsize=10, color=ORANGE)
ax.annotate("", xy=(tau + 365, 1.05), xytext=(tau, 1.05), arrowprops=dict(arrowstyle="<->", color=GREY, lw=2.2))
ax.text(tau + 182, 1.2, "Fiscal-year-end dating: flagged if $0 < e - \\tau_i \\leq 365$ days. The report is kept and flagged,\n"
        "although the default was known when it was filed.", ha="center", va="bottom", fontsize=9.3, color=MUTED)
ax.annotate("", xy=(t + 365, -1.25), xytext=(t, -1.25), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=2.2))
ax.text(t + 182, -1.42, "Filing-date dating: the window opens at $t_i$, after $e$. The report, filed 0 to 730 days after its\n"
        "registrant's default, is removed from the sample.", ha="center", va="top", fontsize=9.3, color=BLUE)
fig.savefig(os.path.join(FIGS, "fig-timeline.png"), bbox_inches="tight", pad_inches=0.12, facecolor="white")
plt.close(fig)
print("wrote paper/figures/fig-reliability.png, paper/figures/fig-timeline.png and post/fig_reliability.csv")
