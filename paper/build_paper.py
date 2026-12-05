"""Assemble the technical paper from the checked text and print it.

    python build_paper.py        writes paper.md and paper.html
    then print paper.html to paper.pdf with a browser (the command is in the README)

Reads   ../post/post.md             the text that post/check_post.py audits number by number
        ../notes/label_error.md     the notes to Table 1, printed as Appendix A
        ../model/coefficients.csv   the fitted coefficients, printed in Appendix C
        ../model/transforms.csv     the fitted transform of each input, printed in Appendix C
        ../notes/next_version.md    future research, printed as Appendix D
Writes  paper.md, paper.html

The abstract repeats numbers that the audited text already prints. Appendix C prints the fitted values as the model
script wrote them; the only arithmetic here is the limit between two groups (the midpoint that the scoring code uses)
and the lowest and highest probability the fitted model can return.
"""
import csv
import html
import math
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
TITLE = "How much of a default model's accuracy survives six years it never saw"
SUBTITLE = "An out-of-time test of a 12-month default model built from public SEC filings"
AUTHOR = "Vivek Raj Anand"
DATE = "December 2026"
REPO = "https://github.com/vranand1/default-model-out-of-time"
ABSTRACT = (
    "How much of a 12-month default model's accuracy survives three tests: the definition of default, the clock, "
    "and time? Using only public SEC filings, I build a list of 787 default events, a sample of 54,810 annual reports "
    "as a lender would have held them, and a logit on six inputs. I then score the model once on six later years, "
    "under a plan fixed in advance. On those years the model's accuracy ratio is 0.65 (0.61 to 0.70), wholly below "
    "the 0.745 it scored on left-out rows of the years it was built on. It still ranks firms better than Altman's "
    "Z″, by 0.10 (0.04 to 0.15). A naive clock flatters the reported accuracy by 0.025 (0.002 to 0.052), which "
    "clears zero only when judged alone. The level of predicted defaults holds, at 1.14, but the calibration slope is "
    "0.793, so the model should be re-estimated. This is one six-year period with 219 flagged rows, and 235 of the "
    "787 default events have no annual report in the 365 days before.")
KEYWORDS = "probability of default; out-of-time validation; look-ahead bias; lease accounting; accuracy ratio; calibration"
REFERENCES = [
    "Altman, E.I. (2000). Predicting financial distress of companies: revisiting the Z-score and ZETA models. Working paper, Stern School of Business, New York University.",
    "Merton, R.C. (1974). On the pricing of corporate debt: the risk structure of interest rates. *Journal of Finance*, 29(2), 449–470.",
    "Ohlson, J.A. (1980). Financial ratios and the probabilistic prediction of bankruptcy. *Journal of Accounting Research*, 18(1), 109–131.",
    "Shumway, T. (2001). Forecasting bankruptcy more accurately: a simple hazard model. *Journal of Business*, 74(1), 101–124.",
]


# Appendix B: the charts are drawn by ../figures/make_figures.py --paper from the output files named in each caption.
FIGURE_LIST = [
    ("fig-summary.png", "Figure B1. Accuracy ratios with 95% intervals (Table 4; test/results.csv, and test/results_rehearsal.csv for the "
                        "development rows). The dashed line is the 0.745 scored on development rows left out of each fit. The last two rows, the "
                        "model and Z″ on the 21,098 test rows with a Z″, are printed in no table: Table 5 gives their difference."),
    ("fig-clock.png", "Figure B2. The four differences of Table 5 (test/results.csv). Thick lines are 95% intervals for each difference alone; "
                      "thin lines are the estimate plus or minus 2.498 standard errors, for four judged together."),
    ("fig-calibration.png", "Figure B3. Flagged rows per 1,000, predicted and observed, by calibration band (Table 8; test/calibration.csv), on a log scale."),
    ("fig-by-year.png", "Figure B4. Flagged rows by observation year, observed and predicted (Table 7; test/by_year.csv)."),
    ("fig-leases.png", "Figure B5. Share carrying an operating lease liability, among sample rows that have a prior-year report, by fiscal year (ratios/leases.csv). "
                       "It supports the rule of section 4: from fiscal 2019, operating leases enter balance sheets."),
]
FIGURES = "\n\n".join(f'<figure class="fig"><img src="figures/{f}" alt="{c}"><figcaption>{c}</figcaption></figure>' for f, c in FIGURE_LIST)


def body_and_notes():
    post = open(os.path.join(HERE, "..", "post", "post.md"), encoding="utf-8").read()
    head, rest = post.split("\n## ", 1)
    assert head.strip() == "# " + TITLE, "the title of post.md changed"
    sections = ("## " + rest).split("\n## ")
    out = []
    for k, sec in enumerate(sections, 1):
        name, text = sec.lstrip("# ").split("\n", 1)
        out.append(f"## {k}. {name}\n{text.rstrip()}\n")
    notes = open(os.path.join(HERE, "..", "notes", "label_error.md"), encoding="utf-8").read()
    notes, refs = notes.split("\n## References\n")
    notes = notes.split("\n", 1)[1].strip()                              # drop the file's own title
    notes = re.sub(r"^## ", "### ", notes, flags=re.M)
    refs = [r[2:].strip() for r in refs.strip().split("\n") if r.startswith("- ")]
    return out, notes, refs


# Appendix C: the six inputs in the order of Table 3, with the symbol and the name each has in the appendix.
INPUTS = [("roa", "Return on assets"), ("leverage_xl", "Leverage"), ("ebitda_debt", "EBITDA to borrowings"),
          ("int_cover", "Interest cover"), ("wc_ta", "Working capital to assets"), ("ni_change", "Change in net income")]


def _num(x, decimals):
    """A number at fixed decimals with a true minus sign, and no minus on a zero."""
    s = f"{x:.{decimals}f}"
    return s.replace("-", "−") if float(s) != 0 else s.lstrip("-")


def model_appendix():
    """Appendix C in Markdown: the model's formulas, with every fitted value read from ../model."""
    here = lambda *p: os.path.join(HERE, "..", *p)
    coef = {r["term"]: float(r["coefficient"]) for r in csv.DictReader(open(here("model", "coefficients.csv"), encoding="utf-8"))}
    groups = {}
    for r in csv.DictReader(open(here("model", "transforms.csv"), encoding="utf-8")):
        groups.setdefault(r["input"], []).append(r)
    assert list(coef) == ["const"] + [k for k, _ in INPUTS] and set(groups) == set(coef) - {"const"}, "the fitted inputs changed"

    limits, values, counts, lowest, highest = [], [], [], coef["const"], coef["const"]
    for j, (key, name) in enumerate(INPUTS, 1):
        g = [r for r in groups[key] if r["low"] != ""]
        miss = [r for r in groups[key] if r["low"] == ""]
        assert len(g) == 5 and len(miss) == 1, f"{key}: five groups and a missing group were expected"
        cuts = [(float(a["high"]) + float(b["low"])) / 2 for a, b in zip(g[:-1], g[1:])]     # as apply_transform cuts
        w = [float(r["value"]) for r in g + miss]
        label = f"$x_{j}$ {name}"
        limits.append(f"| {label} | " + " | ".join(_num(c, 4) for c in cuts) + " |")
        values.append(f"| {label} | " + " | ".join(_num(v, 3) for v in w) + " |")
        counts.append(f"| {label} | " + " | ".join(f"{int(r['flagged'])} of {int(r['rows']):,}" for r in g + miss) + " |")
        lowest += coef[key] * min(w)
        highest += coef[key] * max(w)
        if key == "ebitda_debt":
            ebitda_missing = int(miss[0]["rows"])
    prob = lambda s: 1000 / (1 + math.exp(-s))
    score = f"{coef['const']:.3f}" + "".join(f" + {coef[k]:.3f} w_{j}" for j, (k, _) in enumerate(INPUTS, 1))
    head5 = "| Input | Group 1 | Group 2 | Group 3 | Group 4 | Group 5 | Missing |\n|---|---:|---:|---:|---:|---:|---:|\n"

    return rf"""This appendix states the fitted model so that a reader can compute a probability by hand. The fitted values are read from model/coefficients.csv and model/transforms.csv when the paper is built. The calculator in the repository (app/calculator) runs the same steps.

### C.1 The row and the outcome

One row $i$ is one annual report, dated by its filing date $t_i$. The outcome is $y_i = 1$ if a default event of the same registrant has a date $e$ with $0 < e - t_i \le 365$ days, and $y_i = 0$ otherwise.

### C.2 The line items

All figures are in US dollars, as first reported. $L$ is the operating lease liability and $L^c$ is its current part; each is read as zero where the report gives none. The lease step defines three adjusted items:

$$A = \text{{total assets}} - L, \qquad D = \text{{total liabilities}} - L, \qquad C = \text{{current liabilities}} - L^c.$$

The other items are net income $NI$, net income of the previous fiscal year $NI_{{-1}}$ (from the report for the year that ended 330 to 400 days earlier, as first reported), operating profit $OP$ (pre-tax income plus interest expense where operating profit is not reported), depreciation and amortisation $DA$, interest expense $INT$, borrowings $B$ and current assets $CA$.

Three rules fill an item that a report does not tag directly. Total liabilities are the reported figure; where a report gives none, or gives zero against a derived figure above 1% of total assets, they are total liabilities and equity less total equity, and they then include temporary equity. Borrowings are the combined figure; where a report gives none, they are long-term debt plus short-term borrowings. Net income and equity are the parent's figures, or the group's where the parent's are not reported. A missing item is never read as zero, except the lease liability. The function `line_items` in ratios/build_ratios.py lists the tags behind each item, in the order they are read.

### C.3 The six inputs

$$x_1 = \frac{{NI}}{{A}} \qquad \text{{return on assets}}$$

$$x_2 = \frac{{D}}{{A}} \qquad \text{{leverage}}$$

$$x_3 = \frac{{OP + DA}}{{B + \lvert OP + DA \rvert}} \qquad \text{{EBITDA to borrowings}}$$

$$x_4 = \frac{{OP}}{{INT + \lvert OP \rvert}} \qquad \text{{interest cover}}$$

$$x_5 = \frac{{CA - C}}{{A}} \qquad \text{{working capital to assets}}$$

$$x_6 = \frac{{NI - NI_{{-1}}}}{{\lvert NI \rvert + \lvert NI_{{-1}} \rvert}} \qquad \text{{change in net income}}$$

An input is missing where an item it needs is missing or where its denominator is not above zero. $x_3$ and $x_4$ are also missing where borrowings or interest expense is negative. $x_3$, $x_4$ and $x_6$ lie between −1 and 1; Ohlson (1980) bounds the change in net income in the same way. $x_3$ equals +1 or −1 where the report states borrowings of zero, and $x_4$ equals +1 or −1 where it states interest expense of zero. Each input is capped at the 1st and 99th percentiles of the development rows. A cap cannot change a probability, because the transform below depends only on the group a value falls in.

### C.4 The transform

For input $j$, the development rows that have a value are sorted and cut into five groups of equal count, $g = 1, \dots, 5$. The rows with no value form a sixth group, the missing group. Let $n_{{jg}}$ be the number of rows in group $g$ and $d_{{jg}}$ the number of those that are flagged. Let $\bar p = 218 / 28{{,}}093$ be the flagged share of all development rows, and let $m = 200$ be the number of prior rows. Each group's flagged share is pulled towards $\bar p$, and the transform value is its log-odds less the log-odds of $\bar p$:

$$\tilde p_{{jg}} = \frac{{d_{{jg}} + m \bar p}}{{n_{{jg}} + m}}, \qquad w_{{jg}} = \ln \frac{{\tilde p_{{jg}}}}{{1 - \tilde p_{{jg}}}} - \ln \frac{{\bar p}}{{1 - \bar p}}.$$

The transform of a value $x$ of input $j$ is $w_j(x) = w_{{jg}}$ for the group $g$ that $x$ falls in. The limit between two neighbouring groups lies halfway between the highest development value of the lower group and the lowest development value of the upper group. A value equal to a limit goes to the lower group. A value below the first limit is in group 1, and a value above the fourth is in group 5. A missing value takes the value of the missing group. Table C1 gives the limits, Table C2 the values and Table C3 the counts.

**Table C1. The limits between groups**

| Input | Group 1 ends at | Group 2 ends at | Group 3 ends at | Group 4 ends at |
|---|---:|---:|---:|---:|
{chr(10).join(limits)}

*Note. Each limit is the midpoint between the highest development value of one group and the lowest of the next, from model/transforms.csv. A value at or below a limit belongs to the group that ends there.*

**Table C2. The transform value of each group**

{head5}{chr(10).join(values)}

*Note. A positive value marks a group whose flagged share is above that of all development rows, and a negative value one below it.*

**Table C3. Flagged rows and rows in each group, development rows**

{head5}{chr(10).join(counts)}

*Note. The five groups of an input are equal in count among the rows that have a value. EBITDA to borrowings needs operating profit, depreciation and amortisation, and borrowings. {ebitda_missing:,} of the 28,093 development rows have no value for it, because one of the three is missing or borrowings are negative.*

### C.5 The logit

The probability that row $i$ is flagged is a logit in the six transforms:

$$\Pr(y_i = 1) = \frac{{1}}{{1 + e^{{-s_i}}}}, \qquad s_i = \beta_0 + \sum_{{j=1}}^{{6}} \beta_j w_j(x_{{ij}}).$$

The coefficients are estimated by maximum likelihood on the 28,093 development rows, with standard errors clustered by registrant (Table 3). With $w_j$ short for $w_j(x_j)$, the fitted score is

$$s = {score}.$$

The score can take a limited number of values, because each input has six groups. The lowest probability the fitted model can return is {prob(lowest):.2f} per 1,000 and the highest is {prob(highest):.0f} per 1,000.

### C.6 The benchmark

The benchmark is Altman's Z″ with its published coefficients (Altman, 2000), computed on the same lease-adjusted items:

$$Z'' = 6.56 X_1 + 3.26 X_2 + 6.72 X_3 + 1.05 X_4,$$

$$X_1 = \frac{{CA - C}}{{A}}, \qquad X_2 = \frac{{RE}}{{A}}, \qquad X_3 = \frac{{OP}}{{A}}, \qquad X_4 = \frac{{EQ}}{{D}},$$

where $RE$ is retained earnings and $EQ$ is book equity. A higher Z″ means lower risk, so rows are ranked by $-Z''$. A row has no Z″ where an item is missing or where $A$ or $D$ is not above zero.

### C.7 The test statistics

The accuracy ratio is $AR = 2 AUC - 1$. $AUC$ is the probability that a flagged row has a higher score than a row that is not flagged, with a tie counted as one half. The level is the number of flagged test rows over the number predicted, $\sum_i y_i / \sum_i \hat p_i$, where $\hat p_i$ is the fitted probability of row $i$. The calibration slope is $b$ in a logit of the test flags on the model's score:

$$\Pr(y_i = 1) = \frac{{1}}{{1 + e^{{-(a + b s_i)}}}}.$$

Probabilities that are right give $a = 0$ and $b = 1$. A slope below 1 means that the scores are spread too widely: the model predicts too many defaults where it sees high risk, too few where it sees low risk, or both. Unless stated otherwise, an interval is a 95% percentile interval from 2,000 resamples of registrants. Each resample draws registrants with replacement, and a registrant that is drawn brings all of its rows. The intervals for several comparisons judged together (Table 5) are the estimate plus or minus a multiple of the bootstrap standard error.
"""


def main():
    sections, notes, note_refs = body_and_notes()
    refs = sorted(REFERENCES + note_refs, key=lambda r: r.lower())
    future = open(os.path.join(HERE, "..", "notes", "next_version.md"), encoding="utf-8").read()
    future = re.sub(r"^## ", "### ", future.split("\n", 1)[1].strip(), flags=re.M)        # drop the file's own title
    future = future.replace("This note is Appendix D of the paper. ", "", 1)
    md = "\n".join(sections)
    md += ("\n## Appendix A. Notes to Table 1\n\n" + notes + "\n\n## Appendix B. Figures\n\n" + FIGURES
           + "\n\n## Appendix C. The model in full\n\n" + model_appendix().strip()
           + "\n\n## Appendix D. Future research\n\n" + future
           + "\n\n## References\n\n" + "\n\n".join(refs) + "\n")
    front = (f"# {TITLE}\n\n*{SUBTITLE}*\n\n{AUTHOR}\n\n{DATE}\n\n**Abstract.** {ABSTRACT}\n\n**Keywords:** {KEYWORDS}\n\n"
             f"**Code and data:** {REPO}\n\n")
    open(os.path.join(HERE, "paper.md"), "w", encoding="utf-8").write(front + md)
    page = TEMPLATE
    for key, val in (("TITLE", html.escape(TITLE)), ("SUBTITLE", html.escape(SUBTITLE)), ("AUTHOR", AUTHOR), ("DATE", DATE),
                     ("ABSTRACT", html.escape(ABSTRACT)), ("KEYWORDS", KEYWORDS), ("REPO", REPO),
                     ("MARKDOWN", md.replace("</script", "<\\/script"))):
        page = page.replace("@@" + key + "@@", val)
    open(os.path.join(HERE, "paper.html"), "w", encoding="utf-8").write(page)
    print(f"wrote paper.md and paper.html ({len((front + md).split()):,} words)")


TEMPLATE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<title>@@TITLE@@</title>
<meta name="author" content="@@AUTHOR@@">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.11/katex.min.css">
<script src="https://cdnjs.cloudflare.com/ajax/libs/marked/12.0.2/marked.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.11/katex.min.js"></script>
<script src="https://cdnjs.cloudflare.com/ajax/libs/KaTeX/0.16.11/contrib/auto-render.min.js"></script>
<style>
@page { size: Letter; margin: 25mm 24mm 24mm 24mm; @bottom-center { content: counter(page); font: 9.5pt Georgia, serif; color: #333; } }
html { font: 10.6pt/1.42 Georgia, "Times New Roman", serif; color: #111; }
body { margin: 0 auto; max-width: 165mm; }
header { text-align: center; margin: 6mm 0 7mm; }
header p { text-align: center; }
header h1 { font-size: 17.5pt; line-height: 1.22; font-weight: 600; margin: 0 0 3mm; }
header .sub { font-style: italic; font-size: 11.5pt; margin: 0 0 5mm; }
header .who { font-size: 11pt; margin: 0; }
header .when { font-size: 10pt; color: #333; margin: 1mm 0 0; }
.abstract { margin: 0 9mm 6mm; font-size: 9.9pt; text-align: justify; hyphens: auto; }
.abstract p { margin: 0 0 2mm; }
.meta { margin: 0 9mm 7mm; font-size: 9.4pt; }
.meta p { margin: 0 0 1mm; }
h2 { font-size: 12.2pt; font-weight: 600; margin: 6.5mm 0 2mm; break-after: avoid; }
h3 { font-size: 10.8pt; font-weight: 600; font-style: italic; margin: 4.5mm 0 1.5mm; break-after: avoid; }
p { margin: 0 0 2.6mm; text-align: justify; hyphens: auto; orphans: 3; widows: 3; }
a { color: #111; text-decoration: none; }
table { border-collapse: collapse; width: 100%; margin: 1.5mm 0 1.5mm; font-size: 8.5pt; line-height: 1.28; break-inside: avoid;
        border-top: 1.1pt solid #111; border-bottom: 1.1pt solid #111; font-variant-numeric: tabular-nums lining-nums; }
th { border-bottom: 0.6pt solid #111; font-weight: 600; vertical-align: bottom; padding: 1.2mm 1.6mm; }
th:not([align]) { text-align: left; }
table:not(.wide) td:not(:first-child), table:not(.wide) th:not(:first-child) { white-space: nowrap; }
table.prose td:not(:first-child), table.prose th:not(:first-child) { white-space: normal; }
td { padding: 0.9mm 1.6mm; vertical-align: top; }
p.tabletitle { text-align: left; margin: 4.5mm 0 0.8mm; font-size: 9.6pt; break-after: avoid; }
p.tablenote { font-size: 8.3pt; line-height: 1.32; margin: 0.8mm 0 4mm; text-align: justify; }
p.tablenote em { font-style: normal; }
p.tablenote em.lead { font-style: italic; }
.refs p { padding-left: 6mm; text-indent: -6mm; text-align: left; font-size: 9.6pt; margin-bottom: 1.6mm; }
.katex { font-size: 1em; }
table.wide { font-size: 7.5pt; }
figure.fig { margin: 14pt 0 18pt; break-inside: avoid; text-align: center; }
figure.fig img { width: 100%; }
figure.fig figcaption { font-size: 9pt; text-align: left; margin-top: 4pt; }
</style></head>
<body>
<header>
<h1>@@TITLE@@</h1>
<p class="sub">@@SUBTITLE@@</p>
<p class="who">@@AUTHOR@@</p>
<p class="when">@@DATE@@</p>
</header>
<div class="abstract"><p><strong>Abstract.</strong> @@ABSTRACT@@</p></div>
<div class="meta"><p><strong>Keywords:</strong> @@KEYWORDS@@</p><p><strong>Code and data:</strong> <a href="@@REPO@@">@@REPO@@</a></p></div>
<main id="doc"></main>
<script type="text/markdown" id="src">@@MARKDOWN@@</script>
<script>
const src = document.getElementById('src').textContent;
const slots = [];
// keep formulas away from the Markdown parser, then put them back for KaTeX
const text = src.replace(/\$[^$\n]+\$/g, m => { slots.push(m); return '\u0000' + (slots.length - 1) + '\u0000'; });
marked.use({gfm: true, breaks: false});
let out = marked.parse(text).replace(/\u0000(\d+)\u0000/g, (m, i) => slots[+i].replace(/&/g, '&amp;').replace(/</g, '&lt;'));
const doc = document.getElementById('doc');
doc.innerHTML = out;
for (const p of doc.querySelectorAll('p')) {
  const t = p.textContent.trim();
  if (/^Table [A-D]?\d+\./.test(t) && p.querySelector('strong')) p.className = 'tabletitle';
  if (/^Notes?\./.test(t) && p.querySelector('em')) { p.className = 'tablenote'; const e = p.querySelector('em'); e.innerHTML = e.innerHTML.replace(/^(Notes?\.)/, '<em class="lead">$1</em>'); }
}
for (const t of doc.querySelectorAll('table')) { if (t.rows[0].cells.length >= 7 || t.textContent.length > 1500) t.className = 'wide'; else if ([...t.rows].some(r => [...r.cells].slice(1).some(c => c.textContent.length > 40))) t.className = 'prose'; }
for (const x of doc.querySelectorAll('h2')) if (/^Appendix D\./.test(x.textContent.trim())) x.style.breakBefore = 'page';   // keeps its long table with its heading
const h = [...doc.querySelectorAll('h2')].find(x => x.textContent.trim() === 'References');
if (h) { const d = document.createElement('div'); d.className = 'refs'; let n = h.nextElementSibling; h.after(d); while (n) { const nx = n.nextElementSibling; d.appendChild(n); n = nx; } }
renderMathInElement(doc, {delimiters: [{left: '$$', right: '$$', display: true}, {left: '$', right: '$', display: false}], throwOnError: false});
document.title = document.title;
</script>
</body></html>
"""

if __name__ == "__main__":
    main()
