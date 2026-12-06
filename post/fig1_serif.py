"""Figure 1 redrawn in the serif style of fig2_serif.py and fig3_serif.py, with annotations large and dark enough to
read in print, as a twenty-second referee asked.

    python fig1_serif.py            writes paper/figures/fig-timeline.png and .pdf (under ten seconds)

A schematic of the two datings of one report, with no data: the fiscal year end, a default event and the filing date,
and the 365-day outcome window of each dating. The script reads no file at all, so it reads no firm-year and no
default flag, and it opens nothing in test/. It replaces part 2 of fig_ref11.py, which drew the same schematic in a
smaller, lighter style.
"""
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "paper", "figures", "fig-timeline.png")
assert os.sep + "test" + os.sep not in os.path.realpath(OUT)

INK, MUTED, BLUE, GREY = "#111111", "#333333", "#2E4A6B", "#666666"   # one muted accent, as in Figures 2 to 4
plt.rcParams.update({"pdf.fonttype": 42, "font.family": ["STIX Two Text", "Times New Roman", "serif"], "text.color": INK, "mathtext.fontset": "stix"})

tau, event, t = 0, 60, 120                                   # days, schematic: fiscal year end, default event, filing date
fig, ax = plt.subplots(figsize=(6.6, 2.3), dpi=300)
ax.set_xlim(-60, 560)
ax.set_ylim(-1.92, 1.88)
ax.axis("off")

ax.annotate("", xy=(552, 0), xytext=(-55, 0), arrowprops=dict(arrowstyle="-|>", color=MUTED, lw=1.0))
ax.text(552, -0.2, "time", ha="right", va="top", fontsize=8.5, color=MUTED, style="italic")
for x, lab in [(tau, "Fiscal year end, $\\tau_i$"), (t, "Filing date, $t_i$")]:
    ax.plot([x, x], [-0.16, 0.16], color=INK, lw=1.4)
    ax.text(x, -0.3, lab, ha="center", va="top", fontsize=9)
ax.plot([event], [0], marker="X", ms=8, color=INK, zorder=4)
ax.text(event, 0.26, "Default event, $\\omega$", ha="center", va="bottom", fontsize=9)

# fiscal-year-end dating: the window opens at the fiscal year end
ax.annotate("", xy=(tau + 365, 1.05), xytext=(tau, 1.05), arrowprops=dict(arrowstyle="<->", color=GREY, lw=1.6, shrinkA=0, shrinkB=0))
ax.text(tau + 365 + 8, 1.05, "365 days", ha="left", va="center", fontsize=8.5, color=GREY)
ax.text(tau, 1.28, "Fiscal-year-end dating: flagged if $0 < \\omega - \\tau_i \\leq 365$ days. The report is kept\n"
        "and flagged, although the default was known when it was filed.", ha="left", va="bottom", fontsize=8.5, color=INK)

# filing-date dating: the window opens at the filing date, after the event
ax.annotate("", xy=(t + 365, -1.05), xytext=(t, -1.05), arrowprops=dict(arrowstyle="<->", color=BLUE, lw=1.6, shrinkA=0, shrinkB=0))
ax.text(t + 365 + 8, -1.05, "365 days", ha="left", va="center", fontsize=8.5, color=BLUE)
ax.text(tau, -1.28, "Filing-date dating: the window opens at $t_i$, after $\\omega$. The report, filed 0 to 730 days\n"
        "after its registrant's default event, is removed from the sample.", ha="left", va="top", fontsize=8.5, color=BLUE)

fig.savefig(OUT, bbox_inches="tight", pad_inches=0.06, facecolor="white")
fig.savefig(OUT[:-4] + ".pdf", bbox_inches="tight", pad_inches=0.06, facecolor="white")   # the vector copy that the PDF of the paper sets
plt.close(fig)
print("wrote", os.path.relpath(OUT, HERE))
