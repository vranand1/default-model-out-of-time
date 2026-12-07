"""Assemble the technical paper from the checked text and print it.

    python build_paper.py        writes paper.md, paper.html, paper.tex and paper.pdf

paper.pdf is typeset from paper.tex by XeLaTeX (TeX Live, with the STIX Two fonts), which this script runs; paper.html
is the same text as a web page, rendered in a browser.

Reads   ../post/post.md             sections 1 to 9 and the Internet Appendix: the text that post/check_post.py audits number by number
        ../notes/label_error.md     the notes on the event list, printed as Internet Appendix IA.A
        ../model/coefficients.csv   the fitted coefficients, printed in Appendix A
        ../model/transforms.csv     the fitted transform of each input, printed in Appendix A
        ../post/dev_first_fit_benchmarks_dispersion.csv        the first fit and the re-estimated benchmarks, for Tables IA.D1 and IA.H1
Writes  paper.md, paper.html, paper.tex, paper.pdf

The order is that of an economics paper: the numbered sections, a statement on data and code, the references, the
printed Appendix A, then the Internet Appendix, lettered IA.A, IA.B, ... in the order in which the main text first
cites each section (the script checks that order). This script numbers the sections and subsections of post.md, turns
each figure line of post.md into a figure with its caption, puts the generated tables where post.md marks them, and
checks that every section the text refers to exists. The abstract repeats numbers that the audited text already
prints. Appendix A prints the fitted values as the model script wrote them; the only arithmetic here is the limit
between two groups (the midpoint that the scoring code uses) and the lowest and highest probability the fitted model
can return.
"""
import csv
import html
import math
import os
import re
import shutil
import subprocess
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TITLE = "How much of a default model's accuracy survives six years it never saw"
SUBTITLE = "An out-of-time test of a 12-month default model built from public SEC filings"
AUTHOR = "Vivek Raj Anand"
DATE = "December 2026"
REPO = "https://github.com/vranand1/default-model-out-of-time"
ABSTRACT = (
    "A validator whose default model ranks later borrowers worse must decide whether to re-estimate it. "
    "A logit on six accounting ratios, fitted to SEC registrants' annual reports filed in 2012–2018, has a cross-validated accuracy ratio of 0.745; "
    "on reports filed in 2020–2025, 0.654. "
    "The decline for this fit over these years is 0.090 (95% interval 0.028 to 0.153), but an interval that also resamples years includes zero. "
    "Refitting the logit on the later years changes the weights, chiefly on interest cover, but raises the accuracy ratio by only 0.003. "
    "Ranking is weakest among registrants absent from the estimation years (0.512 against 0.713); continuing registrants decline by a similar, imprecisely estimated amount. "
    "Covariate shift predicts little of the decline. "
    "Before concluding that a model has aged, a validator should ask whether a refit ranks later years better. "
    "These results are post hoc; the decline's interval does not survive a familywise adjustment.")
assert 120 <= len(ABSTRACT.split()) <= 150, "the abstract is not 120 to 150 words"     # the first journal report asked for 120 to 150 words of full sentences
assert len(re.findall(r"\d\.\d+", ABSTRACT)) <= 8, "the abstract prints more than eight numbers"
KEYWORDS = "probability of default; out-of-time validation; holdout evaluation; look-ahead bias; accuracy ratio; calibration slope; model validation"
JEL = "G33; G32; G21; C52; C53; M41"
AVAILABILITY = (
    "The code, the output files, the analysis plan of 30 November 2026, the log of the holdout evaluation and the labeled list of candidate default events "
    "are in a public repository, at the commit tagged paper-v2.1: " + REPO + ". The repository's README describes how to rebuild every table and figure "
    "and what a rerun will and will not reproduce; its replication notes name the program behind each analysis made after the holdout evaluation.")
DECLARATIONS = "The author received no funding for this work and has no competing interests to declare."
REFERENCES = [
    "Benjamini, Y. and Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. *Journal of the Royal Statistical Society: Series B (Methodological)*, 57(1), 289–300.",
    "Altman, E.I., Hartzell, J. and Peck, M. (1998). Emerging market corporate bonds: a scoring system. In R.M. Levich (ed.), *Emerging Market Capital Flows*, 391–400. Boston: Kluwer Academic Publishers.",
    "Anderson, M.L. and Magruder, J. (2017). Split-sample strategies for avoiding false discoveries. NBER Working Paper 23544.",
    "Banerjee, A., Duflo, E., Finkelstein, A., Katz, L.F., Olken, B.A. and Sautmann, A. (2020). In praise of moderation: suggestions for the scope and use of pre-analysis plans for RCTs in economics. NBER Working Paper 26993.",
    "Beaver, W.H., Correia, M. and McNichols, M.F. (2012). Do differences in financial reporting attributes impair the predictive ability of financial ratios for bankruptcy? *Review of Accounting Studies*, 17(4), 969–1010.",
    "Hand, D.J. (2006). Classifier technology and the illusion of progress. *Statistical Science*, 21(1), 1–14.",
    "Beaver, W.H., McNichols, M.F. and Rhie, J.-W. (2005). Have financial statements become less informative? Evidence from the ability of financial ratios to predict bankruptcy. *Review of Accounting Studies*, 10(1), 93–122.",
    "Burlig, F. (2018). Improving transparency in observational social science research: a pre-analysis plan approach. *Economics Letters*, 168, 56–60.",
    "Fafchamps, M. and Labonne, J. (2017). Using split samples to improve inference on causal effects. *Political Analysis*, 25(4), 465–482.",
    "Financial Accounting Standards Board [FASB] (2024). *2024 GAAP Financial Reporting Taxonomy.* Norwalk, CT: FASB.",
    "Hastie, T., Tibshirani, R. and Friedman, J. (2009). *The Elements of Statistical Learning: Data Mining, Inference, and Prediction.* 2nd ed. New York: Springer.",
    'Van Calster, B., McLernon, D., van Smeden, M., Wynants, L. and Steyerberg, E.W. (2019). Calibration: the Achilles heel of predictive analytics. *BMC Medicine*, 17, 230.',
    "Begley, J., Ming, J. and Watts, S. (1996). Bankruptcy classification errors in the 1980s: an empirical analysis of Altman's and Ohlson's models. *Review of Accounting Studies*, 1(4), 267–284.",
    'Christensen, G. and Miguel, E. (2018). Transparency, reproducibility, and the credibility of economics research. *Journal of Economic Literature*, 56(3), 920–980.',
    'Engelmann, B., Hayden, E. and Tasche, D. (2003). Testing rating accuracy. *Risk*, 16(1), 82–86.',
    "Grice, J.S. and Ingram, R.W. (2001). Tests of the generalizability of Altman's bankruptcy prediction model. *Journal of Business Research*, 54(1), 53–61.",
    'Stein, R.M. (2007). Benchmarking default prediction models: pitfalls and remedies in model validation. *Journal of Risk Model Validation*, 1(1), 77–113.',
    'Blöchlinger, A. and Leippold, M. (2006). Economic benefit of powerful credit scoring. *Journal of Banking & Finance*, 30(3), 851–873.',
    'Murphy, A.H. (1973). A new vector partition of the probability score. *Journal of Applied Meteorology*, 12(4), 595–600.',
    'Stein, R.M. (2005). The relationship between default prediction and lending profits: integrating ROC analysis and loan pricing. *Journal of Banking & Finance*, 29(5), 1213–1236.',
    'Tasche, D. (2008). Validation of internal rating systems and PD estimates. In G. Christodoulakis and S. Satchell (eds.), *The Analytics of Risk Model Validation*, chapter 11. Amsterdam: Elsevier Academic Press.',
    'Yurdakul, B. and Naranjo, J. (2020). Statistical properties of the population stability index. *Journal of Risk Model Validation*, 14(4), 89–100.',
    'Zmijewski, M.E. (1984). Methodological issues related to the estimation of financial distress prediction models. *Journal of Accounting Research*, 22(Supplement), 59–82.',
    "Altman, E.I. (1968). Financial ratios, discriminant analysis and the prediction of corporate bankruptcy. *Journal of Finance*, 23(4), 589–609.",
    "Altman, E.I. (2000). Predicting financial distress of companies: revisiting the Z-score and ZETA models. Working paper, Stern School of Business, New York University, July.",
    "Du, H., Vasarhelyi, M.A. and Zheng, X. (2013). XBRL mandate: thousands of filing errors and so what? *Journal of Information Systems*, 27(1), 61–78.",
    "Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2), 65–70.",
    "Harvey, C.R. (2017). Presidential address: the scientific outlook in financial economics. *Journal of Finance*, 72(4), 1399–1440.",
    "Hosmer, D.W. and Lemeshow, S. (1980). Goodness of fit tests for the multiple logistic regression model. *Communications in Statistics – Theory and Methods*, 9(10), 1043–1069.",
    "Beaver, W.H. (1966). Financial ratios as predictors of failure. *Journal of Accounting Research*, 4 (Empirical Research in Accounting: Selected Studies 1966), 71–111.",
    "Cox, D.R. (1958). Two further applications of a model for binary regression. *Biometrika*, 45(3/4), 562–565.",
    "Dunn, O.J. (1961). Multiple comparisons among means. *Journal of the American Statistical Association*, 56(293), 52–64.",
    "Efron, B. and Tibshirani, R.J. (1993). *An Introduction to the Bootstrap.* New York: Chapman & Hall.",
    "Financial Accounting Standards Board [FASB] (2016). *Accounting Standards Update No. 2016-02, Leases (Topic 842).* Norwalk, CT: FASB, February.",
    "Hanley, J.A. and McNeil, B.J. (1982). The meaning and use of the area under a receiver operating characteristic (ROC) curve. *Radiology*, 143(1), 29–36.",
    "Merton, R.C. (1974). On the pricing of corporate debt: the risk structure of interest rates. *Journal of Finance*, 29(2), 449–470.",
    "Ohlson, J.A. (1980). Financial ratios and the probabilistic prediction of bankruptcy. *Journal of Accounting Research*, 18(1), 109–131.",
    "Olken, B.A. (2015). Promises and perils of pre-analysis plans. *Journal of Economic Perspectives*, 29(3), 61–80.",
    "Shumway, T. (2001). Forecasting bankruptcy more accurately: a simple hazard model. *Journal of Business*, 74(1), 101–124.",
    "American Bankruptcy Institute [ABI] (2022). Total bankruptcy filings drop 24 percent in calendar year 2021, commercial chapter 11s down 48 percent. Press release, January 2022. https://www.abi.org/node/302491",
    "DeLong, E.R., DeLong, D.M. and Clarke-Pearson, D.L. (1988). Comparing the areas under two or more correlated receiver operating characteristic curves: a nonparametric approach. *Biometrics*, 44(3), 837–845.",
    "Fama, E.F. and French, K.R. (1992). The cross-section of expected stock returns. *Journal of Finance*, 47(2), 427–465.",
    "Gahng, M., Ritter, J.R. and Zhang, D. (2023). SPACs. *Review of Financial Studies*, 36(9), 3463–3501.",
    "Mensah, Y.M. (1984). An examination of the stationarity of multivariate bankruptcy prediction models: a methodological study. *Journal of Accounting Research*, 22(1), 380–395.",
    "Steyerberg, E.W. (2019). *Clinical Prediction Models: A Practical Approach to Development, Validation, and Updating.* 2nd ed. Cham: Springer.",
    "XBRL US (2024). Data Quality Committee rule DQC_0181: Interest expense operating and nonoperating. Final rule for the 2024 taxonomy, effective 31 August 2024. https://xbrl.us/data-rule/dqc_0181",
    "Altman, E.I. and Sabato, G. (2007). Modelling credit risk for SMEs: evidence from the U.S. market. *Abacus*, 43(3), 332–357.",
    "Alford, A.W., Jones, J.J. and Zmijewski, M.E. (1994). Extensions and violations of the statutory SEC Form 10-K filing requirements. *Journal of Accounting and Economics*, 17(1–2), 229–254.",
    "Siddiqi, N. (2006). *Credit Risk Scorecards: Developing and Implementing Intelligent Credit Scoring.* Hoboken, NJ: Wiley.",
    "Basel Committee on Banking Supervision [BCBS] (2005). *Studies on the Validation of Internal Rating Systems* (revised). Working Paper No. 14, May. Basel: Bank for International Settlements.",
    "Shimodaira, H. (2000). Improving predictive inference under covariate shift by weighting the log-likelihood function. *Journal of Statistical Planning and Inference*, 90(2), 227–244.",
    "Sugiyama, M., Krauledat, M. and Müller, K.-R. (2007). Covariate shift adaptation by importance weighted cross validation. *Journal of Machine Learning Research*, 8, 985–1005.",
    "Bickel, S., Brückner, M. and Scheffer, T. (2009). Discriminative learning under covariate shift. *Journal of Machine Learning Research*, 10, 2137–2155.",
    "Menon, A.K., van Rooyen, B., Ong, C.S. and Williamson, R.C. (2015). Learning from corrupted binary labels via class-probability estimation. In *Proceedings of the 32nd International Conference on Machine Learning*, PMLR 37, 125–134.",
    "Kish, L. (1965). *Survey Sampling.* New York: Wiley.",
    "Das, S.R., Duffie, D., Kapadia, N. and Saita, L. (2007). Common failings: how corporate defaults are correlated. *Journal of Finance*, 62(1), 93–117.",
    "Duffie, D., Eckner, A., Horel, G. and Saita, L. (2009). Frailty correlated default. *Journal of Finance*, 64(5), 2089–2123.",
    "Cai, T., Namkoong, H. and Yadlowsky, S. (2026). Diagnosing model performance under distribution shift. *Operations Research*, 74(2), 898–916.",
    "Giacomini, R. and White, H. (2006). Tests of conditional predictive ability. *Econometrica*, 74(6), 1545–1578.",
    "West, K.D. (1996). Asymptotic inference about predictive ability. *Econometrica*, 64(5), 1067–1084.",
    "Diebold, F.X. and Mariano, R.S. (1995). Comparing predictive accuracy. *Journal of Business & Economic Statistics*, 13(3), 253–263.",
    "Clark, T.E. and McCracken, M.W. (2013). Advances in forecast evaluation. In G. Elliott and A. Timmermann (eds.), *Handbook of Economic Forecasting*, vol. 2B, 1107–1201. Amsterdam: Elsevier.",
    "Bharath, S.T. and Shumway, T. (2008). Forecasting default with the Merton distance to default model. *Review of Financial Studies*, 21(3), 1339–1369.",
    "Chava, S. and Jarrow, R.A. (2004). Bankruptcy prediction with industry effects. *Review of Finance*, 8(4), 537–569.",
    "Bates, S., Hastie, T. and Tibshirani, R. (2024). Cross-validation: what does it estimate and how well does it do it? *Journal of the American Statistical Association*, 119(546), 1434–1445.",
    "Hillegeist, S.A., Keating, E.K., Cram, D.P. and Lundstedt, K.G. (2004). Assessing the probability of bankruptcy. *Review of Accounting Studies*, 9(1), 5–34.",
    "Dorfman, D.D. and Alf, E., Jr. (1969). Maximum-likelihood estimation of parameters of signal-detection theory and determination of confidence intervals: rating-method data. *Journal of Mathematical Psychology*, 6(3), 487–496.",
    "McCullagh, P. (2000). Resampling and exchangeable arrays. *Bernoulli*, 6(2), 285–301.",
    "Rubin, D.B. (1981). The Bayesian bootstrap. *Annals of Statistics*, 9(1), 130–134.",
    "Owen, A.B. (2007). The pigeonhole bootstrap. *Annals of Applied Statistics*, 1(2), 386–411.",
    "Cameron, A.C., Gelbach, J.B. and Miller, D.L. (2011). Robust inference with multiway clustering. *Journal of Business & Economic Statistics*, 29(2), 238–249.",
    "Satterthwaite, F.E. (1946). An approximate distribution of estimates of variance components. *Biometrics Bulletin*, 2(6), 110–114.",
    "Securities and Exchange Commission (2009). *Interactive Data to Improve Financial Reporting.* Release No. 33-9002, January. Washington, DC: SEC.",
]

FIGURE_LINE = re.compile(r"^!\[(Figure [A-D]?\d+\..*)\]\(\.\./paper/(figures/[\w.-]+)\)$")
IA_HEAD = re.compile(r"Internet Appendix (IA\.[A-Z])\. ")


def notes_text():
    """The notes on the default events (../notes/label_error.md), as the body of Internet Appendix IA.A, and their references."""
    notes = open(os.path.join(HERE, "..", "notes", "label_error.md"), encoding="utf-8").read()
    notes, refs = notes.split("\n## References\n")
    notes = notes.split("\n", 1)[1].strip()                              # drop the file's own title
    notes = notes.split("\n", 1)[1].strip()                              # and its first line, which the paper says in its own words
    notes = re.sub(r"^## IA\.A\.\d+ ", "### ", notes, flags=re.M)       # the paper numbers the subsections itself
    refs = [re.sub(r"\s*https://doi\.org/\S+$", "", r[2:].strip()) for r in refs.strip().split("\n") if r.startswith("- ")]
    return notes, refs


def body_and_notes():
    post = open(os.path.join(HERE, "..", "post", "post.md"), encoding="utf-8").read()
    head, rest = post.split("\n## ", 1)
    assert head.strip() == "# " + TITLE, "the title of post.md changed"
    notes, refs = notes_text()
    inserts = {"notes": notes, "first fit": first_fit_table(), "benchmarks": benchmark_table()}
    for key, val in inserts.items():
        marker = f"<!-- insert: {key} -->"
        assert rest.count(marker) == 1, f"post.md must hold the marker {marker} once"
        rest = rest.replace(marker, val.strip())
    sections = ("## " + rest).split("\n## ")
    out, extra, labels = [], [], set()
    k = 0
    for sec in sections:
        name, text = sec.lstrip("# ").split("\n", 1)
        letter = IA_HEAD.match(name)
        if not letter:
            k += 1
        lines, m = [], 0
        for ln in text.rstrip().split("\n"):
            fig = FIGURE_LINE.match(ln.strip())
            if ln.startswith("### "):
                m += 1
                tag = f"{letter.group(1)}.{m}" if letter else f"{k}.{m}"
                labels.add(tag)
                ln = f"### {tag} {ln[4:]}"
            elif fig:
                cap = html.escape(fig.group(1), quote=True)
                ln = f'<figure class="fig"><img src="{fig.group(2)}" alt="{cap}"><figcaption>{cap}</figcaption></figure>'
            else:
                assert not ln.startswith("!["), "a figure line of post.md is not in the expected form: " + ln[:60]
            lines.append(ln)
        if letter:
            labels.add(letter.group(1))
            extra.append(f"## {name}\n" + "\n".join(lines) + "\n")
            continue
        labels.add(str(k))
        out.append(f"## {k}. {name}\n" + "\n".join(lines) + "\n")
    order = [IA_HEAD.match(e[3:]).group(1) for e in extra]
    assert order == [f"IA.{chr(65 + i)}" for i in range(len(order))], f"the Internet Appendix is not lettered in order: {order}"
    whole = "\n".join(out + extra)
    cited = set(re.findall(r"Sections? (\d+(?:\.\d+)?)", whole))
    assert cited <= labels, f"the text refers to sections that do not exist: {sorted(cited - labels)}"
    cited = set(re.findall(r"\b(IA\.[A-Z](?:\.\d+)?)\b", whole))
    assert cited <= labels, f"the text refers to Internet Appendix sections that do not exist: {sorted(cited - labels)}"
    first = []                                                             # the Internet Appendix follows the order of first citation
    for x in re.findall(r"\bIA\.([A-Z])", "\n".join(out)):
        if x not in first:
            first.append(x)
    assert first == sorted(first) and "".join(first) == "".join(chr(65 + i) for i in range(len(first))), \
        f"the Internet Appendix sections are not lettered in the order the main text first cites them: {first}"
    cited = set(re.findall(r"Appendix (A\.\d+)", whole))
    assert cited <= {"A.1", "A.2", "A.3", "A.4", "A.5"}, f"the text refers to sections of Appendix A that do not exist: {sorted(cited)}"
    return out, extra, refs


# Appendix A: the six inputs in the order of Table 3, with the symbol and the name each has in the appendix.
INPUTS = [("roa", "Return on assets"), ("leverage_xl", "Leverage"), ("ebitda_debt", "EBITDA to borrowings"),
          ("int_cover", "Interest cover"), ("wc_ta", "Working capital to assets"), ("ni_change", "Change in net income")]


def _num(x, decimals):
    """A number at fixed decimals with a true minus sign, and no minus on a zero."""
    s = f"{x:.{decimals}f}"
    return s.replace("-", "−") if float(s) != 0 else s.lstrip("-")


def _here(*p):
    return os.path.join(HERE, "..", *p)


def _dev_csv():
    r5 = {}
    for r in csv.DictReader(open(_here("post", "dev_first_fit_benchmarks_dispersion.csv"), encoding="utf-8")):
        r5[(r["part"], r["result"])] = (float(r["estimate"]), r["note"])
    return r5


def first_fit_table():
    """Table IA.D1: the first fit, on seven inputs, read from post/dev_first_fit_benchmarks_dispersion.csv."""
    r5 = _dev_csv()
    first = []
    names7 = [("const", "Constant")] + INPUTS[:5] + [("neg_equity", "Equity at or below zero (indicator)"), INPUTS[5]]
    for key, name in names7:
        c, e, o = (r5[("first fit", f"{key}: {w}")][0] for w in ("coefficient", "clustered standard error", "odds multiplier"))
        first.append(f"| {name} | {_num(c, 3)} | {e:.3f} | " + ("" if key == "const" else f"{o:.2f}") + " |")
    ll7, aic7 = r5[("first fit", "log-likelihood")][0], r5[("first fit", "Akaike information criterion")][0]
    return f"""**Table IA.D1. The first fit, on seven inputs**

| Term | Coefficient | Clustered standard error | Odds multiplier |
|---|---:|---:|---:|
{chr(10).join(first)}
| Log-likelihood | {f'{ll7:,.1f}'.replace('-', '−')} | | |
| Akaike information criterion | {aic7:,.1f} | | |

*Note. The 28,093 development firm-years and 218 default firm-years; each input enters through its transform, equation (5), and the indicator through its own two-group transform. Standard errors are clustered by registrant. The Akaike criterion counts eight parameters; it is slightly lower than that of the second fit in Table 3, so the indicator was dropped by the sign rule fixed in advance, not for a better fit.*"""


def benchmark_table():
    """Table IA.H1: the three re-estimated benchmarks and their development accuracy ratios, read from post/dev_first_fit_benchmarks_dispersion.csv."""
    r5 = _dev_csv()
    bench = []
    for key, name, spec in [("logit on the four ratios of Z''", "Logit on the four ratios of Z″", "$X_1$ to $X_4$ of equation (7)"),
                            ("O-score", "O-score", "log $A$; $\\mathrm{TL}/A$; $(\\mathrm{CA} - \\mathrm{CL})/A$; $\\mathrm{CL}/\\mathrm{CA}$; $\\mathbf{1}\\{\\mathrm{TL} > A\\}$; $\\mathrm{NI}/A$; operating cash flow over $\\mathrm{TL}$; $\\mathbf{1}\\{\\text{loss in both years}\\}$; $x_6$"),
                            ("accounting hazard logit", "Accounting hazard logit", "$\\mathrm{NI}/A$; $\\mathrm{TL}/A$; cash over $A$; log $A$")]:
        n, note = r5[("benchmarks, development", f"{key}: development rows with a score")]
        ar = r5[("benchmarks, development", f"{key}: left-out accuracy ratio")][0]
        arm = r5[("benchmarks, development", f"{key}: the model's left-out accuracy ratio on those rows")][0]
        bench.append(f"| {name} | {spec} | {int(n):,} | {note.split()[0]} | {ar:.3f} | {arm:.3f} |")
    return f"""**Table IA.H1. Benchmarks re-estimated on the development firm-years**

| Benchmark | Inputs | Development firm-years with a score | Default firm-years | Accuracy ratio, cross-validated | The model, same firm-years |
|---|---|---:|---:|---:|---:|
{chr(10).join(bench)}

*Note. Each benchmark is a logit on its raw inputs, capped at the 1st and 99th percentiles of the firm-years it is fitted on, and cross-validated over the five folds of registrants of Section 4.2. $A$, $\\mathrm{{TL}}$ and $\\mathrm{{CL}}$ are those of equation (2). The O-score follows the form of Ohlson (1980); the accounting hazard logit uses the accounting variables of Campbell, Hilscher and Szilagyi (2008). No holdout flag is read.*""".replace("{{", "{").replace("}}", "}")


def model_appendix():
    """Appendix A, the printed appendix, in Markdown: the variable definitions and the fitted model, with every fitted value read from ../model."""
    coef = {r["term"]: float(r["coefficient"]) for r in csv.DictReader(open(_here("model", "coefficients.csv"), encoding="utf-8"))}
    groups = {}
    for r in csv.DictReader(open(_here("model", "transforms.csv"), encoding="utf-8")):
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

    return rf"""This appendix gives what a reader needs to compute a probability by hand: the rule behind each line item, the groups of each transform and the fitted score of the 2012–2018 fit. Table A5 lists the symbols of the paper. The replication package holds the fitted values in machine-readable form, the code that reads each line item and a calculator that runs the same steps.

### A.1 Line items

Table A1 defines each symbol of equations (2), (3) and (7). All figures are in U.S. dollars, as first reported. A missing item is never read as zero, except the operating lease liability. The replication package lists the tags behind each item, in the order they are read.

**Table A1. Variable definitions**

| Symbol | Item | Rule where a report does not tag the item directly |
|---|---|---|
| $\mathrm{{OL}}$, $\mathrm{{OL}}^c$ | Operating lease liability, and its current part | Read as zero where the report gives none. |
| $A$ | Total assets minus $\mathrm{{OL}}$ | — |
| $\mathrm{{TL}}$ | Total liabilities minus $\mathrm{{OL}}$ | Total liabilities are the reported figure. Where a report gives none, or gives zero against a derived figure above 1% of total assets, they are total liabilities and equity minus total equity, and they then include temporary equity. |
| $\mathrm{{CL}}$ | Current liabilities minus $\mathrm{{OL}}^c$ | — |
| $\mathrm{{CA}}$ | Current assets | — |
| $\mathrm{{BOR}}$ | Borrowings | The combined figure; where a report gives none, long-term debt plus short-term borrowings. |
| $\mathrm{{NI}}$ | Net income | The parent's figure, or the group's where the parent's is not reported. |
| $\mathrm{{NI}}_{{-1}}$ | Net income of the previous fiscal year | Taken from the report for the year that ended 330 to 400 days earlier, as first reported. |
| $\mathrm{{OP}}$ | Operating profit | Pre-tax income plus interest expense where operating profit is not reported. |
| $\mathrm{{DA}}$ | Depreciation and amortization | — |
| $\mathrm{{INT}}$ | Interest expense | — |
| $\mathrm{{RE}}$ | Retained earnings | — |
| $\mathrm{{EQ}}$ | Book equity | The parent's figure, or the group's where the parent's is not reported. |

*Note. The items are read from the machine-readable figures of each annual report. A dash marks an item with no such rule: it is missing where the report carries none of its tags.*

### A.2 Missing values, bounds and caps

An input of equation (3) is missing where an item it needs is missing or where its denominator is not above zero. $x_3$ and $x_4$ are also missing where borrowings or interest expense is negative. $x_3$ equals +1 or −1 where the report states borrowings of zero, and $x_4$ equals +1 or −1 where it states interest expense of zero. Each input is capped at the 1st and 99th percentiles of the development firm-years. A cap cannot change a probability, because the transform depends only on the group a value falls in.

### A.3 The groups of each transform

The groups of equation (5) are cut on the development firm-years. The limit between two neighboring groups lies halfway between the highest development value of the lower group and the lowest development value of the upper group. A value equal to a limit goes to the lower group. A value below the first limit is in group 1, and a value above the fourth is in group 5. A missing value takes the value of the missing group. Table A2 gives the limits, Table A3 the transform values $w_{{jm}}$ and Table A4 the counts $n^{{1}}_{{jm}}$ and $n_{{jm}}$.

**Table A2. The limits between groups**

| Input | Group 1 ends at | Group 2 ends at | Group 3 ends at | Group 4 ends at |
|---|---:|---:|---:|---:|
{chr(10).join(limits)}

*Note. Development firm-years. Each limit is the midpoint between the highest development value of one group and the lowest of the next. The inputs are pure ratios and have no unit.*

**Table A3. The transform value of each group, $w_{{jm}}$**

{head5}{chr(10).join(values)}

*Note. Development firm-years. Each value is equation (5) with $\nu = 200$. A positive value marks a group whose share of default firm-years is above that of all development firm-years, and a negative value one below it. The sign is reversed from the scorecard convention of Siddiqi (2006), so a positive value marks a riskier group.*

**Table A4. Default firm-years and firm-years in each group, $n^{{1}}_{{jm}}$ of $n_{{jm}}$**

{head5}{chr(10).join(counts)}

*Note. The 28,093 development firm-years. The five groups of an input are equal in count among the firm-years that have a value. EBITDA to borrowings needs operating profit, depreciation and amortization, and borrowings. {ebitda_missing:,} of the development firm-years have no value for it, because one of the three is missing or borrowings are negative.*

**Table A5. Symbols**

| Symbol | Meaning | Where |
|---|---|---|
| $y_i$, $y_i^{{\tau}}$ | Default flag, dated at filing and at fiscal year end | Equations (1) and (12) |
| $t_i$, $\Omega_i$ | Filing date, default dates | Section 3.2 |
| $\tau_i$ | Fiscal year end | Section 5.2 |
| $x_j$, $w_j$, $w_{{jm}}$ | Input $j$, its transform, the value of group $m$ | Equations (3) to (5) |
| $\tilde p_{{jm}}$, $\bar p$, $\nu$ | Smoothed group default share; base share; prior weight | Equation (4) |
| $s_i$, $\beta_j$ | Linear score and its coefficients | Equation (6) |
| $S_d$, $S_h$; $P_d$, $P_h$ | Development and holdout samples; their distributions | Section 5.1 |
| $f_d$, $f^{{\mathrm{{cv}}}}_d$, $f^{{\mathrm{{cv}}}}_h$, $f_\tau$ | 2012–2018 fit; cross-validated fits; year-end fit | Sections 5.1 and 5.2 |
| $\theta(f, P)$, $\mathrm{{AR}}$ | Accuracy ratio in a population and in a sample | Equations (8) and (14) |
| $\Gamma$, $\Pi$, $G$ | Decline in accuracy, population term, re-estimation gain | Equation (9) |
| $\bar\Gamma$; $\mathcal{{V}}_d$, $\mathcal{{V}}_h$ | Expected decline of the fitting procedure; draws of years | Equation (10) |
| $G^{{*}}$, $\Gamma^{{*}}$, $D$ | Gain of a single refit; decline from $D$; expected accuracy of fits on four fifths of the development registrants | Equation (11) |
| $z$, $\psi$, $\tilde P$ | Covariates of $\psi$; density ratio; reweighted distribution | Section 7.3 |
| $\Gamma_w$; $c$, $P^{{w}}_h$ | Reweighted decline; cell of a firm-year; holdout distribution with the development mix of cells | Section 7.3 |
| $O_v$, $E_v$, $V$ | Observed and predicted defaults of year $v$; years | Equation (15) |
| $\hat\phi$, $\kappa$ | Dispersion; whether the level is fitted | Equation (15) |
| $a$, $b$ | Calibration intercept and slope | Equation (16) |
| $\rho$; $\mathrm{{AR}}_{{\mathrm{{LN}}}}$, $\mathrm{{AR}}_{{\mathrm{{MN}}}}$ | Recall; accuracy ratios of listed and missed defaults | Equation (18) |

*Note. Sections and equations are those of the paper. Symbols used only in the Internet Appendix are defined there.*

### A.4 The fitted score

With $w_j$ short for $w_j(x_j)$, the fitted score of equation (6) is

$$s = {score}. \tag{{A1}}$$

The probability is $1 / (1 + e^{{-s}})$. The score can take a limited number of values, because each input has six groups. The lowest probability the fitted model can return is {prob(lowest):.2f} per 1,000 and the highest is {prob(highest):.0f} per 1,000.

To compute a probability by hand: form the six inputs of equation (3) from the line items of Table A1; find the group of each input in Table A2, or take the missing group; read the six transform values from Table A3; and apply equation (A1).

Table A5 lists each symbol of the paper once, with the place where it is defined; terms are defined in the text where they are first used.

"""


INTERVAL_CELL = re.compile(r"^(−?[\d,]*\d(?:\.\d+)?) to (−?[\d,]*\d(?:\.\d+)?)$")


def bracket_intervals(md):
    """Every interval in a table, "a to b" in post.md, is printed as [a, b] in a right-aligned column, the same in every
    table; the page script then aligns each limit of a column on its decimal point. An interval column is one
    whose header names an interval (or the joint intervals), and an interval row one whose first cell does. Ranges
    that are not intervals (the limits of a calibration band, the independence range of a yearly count) are left alone."""
    lines, out, i = md.split("\n"), [], 0
    while i < len(lines):
        if not (lines[i].startswith("|") and i + 1 < len(lines) and re.match(r"^\|(\s*:?-+:?\s*\|)+\s*$", lines[i + 1])):
            out.append(lines[i]); i += 1; continue
        head = [c.strip() for c in lines[i].strip().strip("|").split("|")]
        seps = [c.strip() for c in lines[i + 1].strip().strip("|").split("|")]
        j = i + 2
        body = []
        while j < len(lines) and lines[j].startswith("|"):
            body.append([c.strip() for c in lines[j].strip().strip("|").split("|")]); j += 1
        icol = {k for k, h in enumerate(head) if k > 0 and re.search(r"interval|Judged together", h, re.I)}
        for row in body:
            irow = bool(row) and re.search(r"\binterval\b", row[0], re.I) is not None
            for k in range(1, len(row)):
                m = INTERVAL_CELL.match(row[k])
                if m and (k in icol or irow):
                    row[k] = f"[{m.group(1)}, {m.group(2)}]"
        seps = [("---:" if k in icol else sp) for k, sp in enumerate(seps)]
        out.append("| " + " | ".join(head) + " |")
        out.append("|" + "|".join(seps) + "|")
        out.extend("| " + " | ".join(r) + " |" for r in body)
        i = j
    return "\n".join(out)


def cited_in(ref, text):
    """Whether a text cites a reference: its first author (or the acronym in brackets) and its year, close together."""
    year = re.search(r"\((\d{4})\)", ref).group(1)
    head = ref.split(" (" + year + ")")[0]
    names = re.findall(r"\[([^\]]+)\]", head) + [re.sub(r"\s*\[[^\]]+\]", "", head).split(",")[0].strip()]
    return any(re.search(re.escape(n) + r"[^);]{0,80}?\b" + year + r"\b", text) for n in names)


def main():
    sections, extra, note_refs = body_and_notes()
    refs = sorted(REFERENCES + note_refs, key=lambda r: r.lower())
    appendix_a = model_appendix().strip()
    main_text = "\n".join(sections) + AVAILABILITY + appendix_a
    ia_text = "\n".join(extra)
    main_refs = [r for r in refs if cited_in(r, main_text)]                # the main text and Appendix A list only what they cite
    ia_refs = [r for r in refs if cited_in(r, ia_text)]                    # the Internet Appendix lists what it cites, so it can stand alone
    unused = [r[:50] for r in refs if r not in main_refs and r not in ia_refs]
    assert not unused, f"references cited nowhere: {unused}"
    md = "\n".join(sections)
    md += ("\n## Data and code availability\n\n" + AVAILABILITY
           + "\n\n## Disclosure statement\n\n" + DECLARATIONS
           + "\n\n## References\n\n" + "\n\n".join(main_refs)
           + "\n\n## Appendix A. Variable definitions, the fitted model, and symbols\n\n" + appendix_a
           + f'\n\n<header class="ia"><h1>Internet Appendix</h1><p class="sub">to &ldquo;{html.escape(TITLE)}&rdquo;</p>'
           + f'<p class="who">{AUTHOR}</p><p class="when">{DATE}</p></header>\n\n'
           + "*This Internet Appendix accompanies the paper and is lettered apart from its printed Appendix A. Its sections, IA.A to "
           + f"IA.{chr(64 + len(extra))}, follow the order in which the paper first cites them; its tables and equations carry the letter of their section. "
           + "Sections, tables and equations without the prefix IA are those of the paper. It has its own list of references.*\n"
           + "".join("\n" + e for e in extra)
           + "\n## References for the Internet Appendix\n\n" + "\n\n".join(ia_refs) + "\n")
    md = bracket_intervals(md)
    for label in re.findall(r"\*\*(Table (?:IA\.)?[A-Z]\d+)\.", md):                  # every appendix table is cited in a sentence
        assert len(re.findall(re.escape(label) + r"\b", md)) >= 2, f"{label} is never cited"
    front = (f"# {TITLE}\n\n*{SUBTITLE}*\n\n{AUTHOR}\n\n{DATE}\n\n**Abstract.** {ABSTRACT}\n\n**Keywords:** {KEYWORDS}\n\n"
             f"**JEL classification:** {JEL}\n\n**Code and data:** {REPO}\n\n")
    open(os.path.join(HERE, "paper.md"), "w", encoding="utf-8").write(front + md)
    page = TEMPLATE
    for key, val in (("TITLE", html.escape(TITLE)), ("SUBTITLE", html.escape(SUBTITLE)), ("AUTHOR", AUTHOR), ("DATE", DATE),
                     ("ABSTRACT", html.escape(ABSTRACT)), ("KEYWORDS", KEYWORDS), ("JEL", JEL), ("REPO", REPO),
                     ("MARKDOWN", html_footnotes(md).replace("</script", "<\\/script"))):
        page = page.replace("@@" + key + "@@", val)
    open(os.path.join(HERE, "paper.html"), "w", encoding="utf-8").write(page)
    print(f"wrote paper.md and paper.html ({len((front + md).split()):,} words)")
    write_pdf(md)


# ---------------------------------------------------------------------------------------------------------------------
# Footnotes. post.md writes a footnote as a marker [^name] in the text and a definition line "[^name]: text" after the
# paragraph. paper.md keeps that form; the HTML page prints the notes as numbered endnotes; the PDF sets them as footnotes.
FOOTDEF = re.compile(r"^\[\^([A-Za-z][\w-]*)\]:\s+(.*)$")
FOOTREF = re.compile(r"\[\^([A-Za-z][\w-]*)\]")


def footnotes_of(md):
    """(md without its footnote definitions, {name: text}). Every marker must have one definition and the reverse."""
    notes, keep = {}, []
    for ln in md.split("\n"):
        m = FOOTDEF.match(ln.strip())
        if m:
            assert m.group(1) not in notes, f"footnote {m.group(1)} is defined twice"
            notes[m.group(1)] = m.group(2).strip()
        else:
            keep.append(ln)
    body = re.sub(r"\n{3,}", "\n\n", "\n".join(keep))
    refs = FOOTREF.findall(body)
    assert sorted(refs) == sorted(notes), f"footnote markers and definitions differ: {sorted(refs)} against {sorted(notes)}"
    return body, notes


def html_footnotes(md):
    """The HTML page: markers become superscript numbers, and the notes are printed as endnotes after the main text."""
    body, notes = footnotes_of(md)
    order = []
    def mark(m):
        order.append(m.group(1))
        return f"<sup>{len(order)}</sup>"
    body = FOOTREF.sub(mark, body)
    if not order:
        return body
    end = "\n## Notes\n\n" + "\n\n".join(f"{k}. {notes[n]}" for k, n in enumerate(order, 1)) + "\n"
    at = body.index("\n## Data and code availability")
    return body[:at] + "\n" + end + body[at:]


# ---------------------------------------------------------------------------------------------------------------------
# The PDF. The same Markdown is set in LaTeX (XeLaTeX): one serif family with lining figures for text, tables, notes and
# mathematics (STIX Two Text and STIX Two Math), 11-point text, tables in 10 points and notes in 9, floats for tables
# and figures, footnotes, and headings kept with the lines that follow them.
LATEX = shutil.which("xelatex") or "/Library/TeX/texbin/xelatex"
MATH = re.compile(r"\$[^$\n]+\$")


def _esc(t):
    """Escape LaTeX's special characters in plain text (text that holds no mathematics)."""
    assert "\\" not in t, "a backslash outside mathematics: " + t[:60]
    out = []
    for ch in t:
        out.append({"&": r"\&", "%": r"\%", "#": r"\#", "_": r"\_\allowbreak{}", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
                    "^": r"\textasciicircum{}", "\u202f": r"\,", "\u00a0": "~"}.get(ch, ch))
    return re.sub(r"(?<=[a-z])/(?=[a-z])", r"/\\allowbreak{}", "".join(out))      # file paths may break after a slash


def _quotes(t):
    """Straight double quotes to curly ones."""
    out, opened = [], False
    for k, ch in enumerate(t):
        if ch == '"':
            prev = t[k - 1] if k else " "
            ch = "\u201c" if (prev in " ([\u2014\n" or k == 0) else "\u201d"
        out.append(ch)
    return "".join(out)


def tex_inline(s, notes=None):
    """One line of Markdown to LaTeX: mathematics kept as written, footnote markers to footnotes, emphasis, links, code."""
    keep = []
    def hold(x):
        keep.append(x)
        return f"\u0001{len(keep) - 1}\u0002"
    s = s.replace("&nbsp;", "\u00a0").replace("&ldquo;", "\u201c").replace("&rdquo;", "\u201d").replace("&amp;", "&")
    s = re.sub(r"<sup>(\d+)</sup>", lambda m: hold(r"\textsuperscript{" + m.group(1) + "}"), s)
    if notes is not None:
        s = FOOTREF.sub(lambda m: hold(r"\footnote{" + tex_inline(notes[m.group(1)]) + "}"), s)
    s = MATH.sub(lambda m: hold(m.group(0)), s)
    s = re.sub(r"`([^`]+)`", lambda m: hold(r"\texttt{" + _esc(m.group(1)) + "}"), s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", lambda m: hold(r"\href{" + m.group(2).replace("%", r"\%").replace("#", r"\#") + "}{" + tex_inline(m.group(1)) + "}"), s)
    def url(m):
        u, tail = m.group(0), ""
        while u and u[-1] in ".,;:)":
            tail, u = u[-1] + tail, u[:-1]
        return hold(r"\url{" + u.replace("%", r"\%").replace("#", r"\#") + "}") + tail
    s = re.sub(r"https?://\S+", url, s)
    s = _esc(_quotes(s))
    s = re.sub(r"\b(Tables?|Sections?|Figures?|Appendix|[Ee]quations?|Panels?|rows?|Chapter) (?=[0-9A-Z(])", r"\1~", s)   # no break after a cross-reference word
    s = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", s)
    s = re.sub(r"(?<![\w*\\])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])", r"\\emph{\1}", s)
    while "\u0001" in s:
        s = re.sub("\u0001(\\d+)\u0002", lambda m: keep[int(m.group(1))], s)
    return s


def _plain_len(cell):
    """The printed length of a cell, roughly: mathematics counts by its visible letters."""
    c = MATH.sub(lambda m: re.sub(r"\\[A-Za-z]+|[{}_^$\\]", "", m.group(0)), cell)
    return len(re.sub(r"\*+", "", c))


INTERVAL_TEX = re.compile(r"^\[(−?[\d.,]+), (−?[\d.,]+)\]$")


def _table(title, rows, aligns, note, notes):
    """A Markdown table to LaTeX: booktabs rules, a bold title above, the note below in smaller type. A short table
    floats; a long one may break across pages and repeats its column heads."""
    head, body = rows[0], rows[1:]
    n = len(head)
    body = [r + [""] * (n - len(r)) for r in body]
    panel = [bool(r[0].startswith("*")) and r[0].endswith("*") and not any(c.strip() for c in r[1:]) for r in body]
    num = [k > 0 and aligns[k] == "r" for k in range(n)]
    # an interval [a, b]: a column keeps room for a minus sign where one of its limits has one, outside the brackets, so
    # that the brackets hug the figures; the commas and the lower limits then align down the column
    for k in range(1, n):
        cells = [INTERVAL_TEX.match(r[k]) for r, p in zip(body, panel) if not p]
        if any(cells):
            neg = [any(m and m.group(g).startswith("−") for m in cells) for g in (1, 2)]
            for r, p in zip(body, panel):
                m = INTERVAL_TEX.match(r[k]) if not p else None
                if m:
                    a, b = m.group(1), m.group(2)
                    pa = "" if a.startswith("−") or not neg[0] else "\u0003"
                    pb = "" if b.startswith("−") or not neg[1] else "\u0003"
                    r[k] = f"{pa}[{a}, {b}]{pb}"
    width_in, fixed, spec = 6.5, 0.0, []
    sep = 3.5 if n >= 6 else 4.5                                        # column padding (pt); a table of many columns is set tighter,
    pad = 2 * sep / 72                                                  # so that its row labels keep a wide first column
    lens = [[_plain_len(r[k]) for r, p in zip(body, panel) if not p] or [0] for k in range(n)]
    for k in range(n):
        longest = max(lens[k])
        hw = max((len(w) for w in re.sub(r"\$[^$]*\$", "xx", head[k]).split()), default=1)
        if k == 0 or (not num[k] and longest > 22):
            spec.append("X")
            continue
        w = max(0.072 * longest + 0.06, 0.068 * hw + 0.04, 0.42)
        w = min(w, 1.45)
        fixed += w + pad
        spec.append((">{\\raggedleft\\arraybackslash}p{%.2fin}" if num[k] else ">{\\raggedright\\arraybackslash}p{%.2fin}") % w)
    if spec[0] == "X" and spec.count("X") > 1 and max(lens[0]) <= 22:   # a short stub beside a text column (a list of symbols)
        w0 = max(0.072 * max(lens[0]) + 0.06, 1.0)                      # takes only its own width, and the text gets the rest
        spec[0] = ">{\\raggedright\\arraybackslash}p{%.2fin}" % w0
        fixed += w0 + pad
    size = "\\small"
    nx = max(1, spec.count("X"))
    if fixed > width_in - 1.15 * nx:                                    # the X columns would be too narrow: shrink the fixed ones
        f = (width_in - 1.15 * nx) / fixed
        spec = [re.sub(r"p\{([\d.]+)in\}", lambda m: "p{%.2fin}" % (float(m.group(1)) * f), x) for x in spec]
        fixed *= f
    if fixed > width_in - 1.6:
        size = "\\footnotesize"
        spec = [re.sub(r"p\{([\d.]+)in\}", lambda m: "p{%.2fin}" % (float(m.group(1)) * 0.9), x) for x in spec]
    floor = 0.062 if size == "\\footnotesize" else 0.068                # no column narrower than the longest word of its head
    for k in range(n):
        hw = max((len(w) for w in re.sub(r"\$[^$]*\$", "xx", head[k]).split()), default=1)
        spec[k] = re.sub(r"p\{([\d.]+)in\}", lambda m: "p{%.2fin}" % max(float(m.group(1)), floor * hw + 0.02), spec[k])
    colspec = "@{}" + "".join((">{\\raggedright\\arraybackslash}X" if x == "X" else x) for x in spec) + "@{}"
    def cell(c):
        t = tex_inline(c, notes).replace("\u0003", r"\phantom{−}")
        return t
    head_tex = " & ".join(cell(h) for h in head) + r" \\"
    lines, first = [], True
    for r, p in zip(body, panel):
        if p:
            lines.append(("" if first else r"\addlinespace[3pt]") + r"\multicolumn{%d}{@{}l}{%s} \\" % (n, cell(r[0])))
        else:
            lines.append(" & ".join(cell(c) for c in r) + r" \\")
        first = False
    keep = [p for p in panel]                                            # rows after which a long table may not break: a panel
    if len(keep) >= 2:                                                  # heading, and the row before the last, so that no row
        keep[-2] = True                                                 # stands alone on a page
    if title is None:                                                    # a table set in the text: no number, no title and no note; it stays where it stands
        return "\n".join([r"\par\vspace{7pt}\noindent\begin{minipage}{\textwidth}" + size + r"\setlength{\tabcolsep}{%.1fpt}\setstretch{1.0}" % sep,
                          r"\begin{tabularx}{\textwidth}{" + colspec + "}", r"\toprule", head_tex, r"\midrule", *lines, r"\bottomrule", r"\end{tabularx}",
                          r"\end{minipage}\par\vspace{9pt}"])
    m = re.match(r"^\*\*(Table (?:IA\.)?[A-Z]?\d+(?: \(continued\))?\.)\s*(.*)\*\*$", title.strip())
    label, ttext = m.group(1), m.group(2)
    title_tex = r"\tabletitle{" + tex_inline(label) + "}{" + tex_inline(ttext) + "}"
    note_tex = ""
    if note:
        t = note.strip()
        assert t.startswith("*") and t.endswith("*"), note[:40]
        t = t[1:-1]
        lead = re.match(r"^(Notes?\.)\s*", t)
        note_tex = r"\tablenote{" + lead.group(1) + "}{" + tex_inline(t[lead.end():], notes) + "}"
    xw = max(0.8, (width_in - fixed) / max(1, spec.count("X")))          # inches per text column
    per_line = {k: (xw if spec[k] == "X" else 9) * 14.5 for k in range(n)}
    est = sum(max([1] + [-(-_plain_len(c) // max(1, int(per_line[k]))) for k, c in enumerate(r)]) for r in body)
    est += 4 + (len(note) // 105 if note else 0)
    long = est > 51
    if not long:
        return "\n".join([r"\begin{table}[!htbp]", size, r"\setlength{\tabcolsep}{%.1fpt}" % sep, title_tex, r"\begin{tabularx}{\textwidth}{" + colspec + "}", r"\toprule",
                          head_tex, r"\midrule", *lines, r"\bottomrule", r"\end{tabularx}", note_tex, r"\end{table}"])
    cont = r"\multicolumn{%d}{@{}l}{\textit{%s (continued)}} \\" % (n, tex_inline(label.rstrip(".")))
    title_row = r"\multicolumn{%d}{@{}p{\textwidth}@{}}{\normalsize\bfseries %s %s} \\[3pt]" % (n, tex_inline(label), tex_inline(ttext))
    return "\n".join([r"\begingroup" + size, r"\setlength{\tabcolsep}{%.1fpt}" % sep, r"\setstretch{1.0}", r"\begin{xltabular}{\textwidth}{" + colspec + "}",
                      title_row, r"\toprule", head_tex, r"\midrule", r"\endfirsthead", cont, r"\toprule", head_tex, r"\midrule", r"\endhead",
                      r"\midrule \multicolumn{%d}{@{}r}{\textit{continued}} \\" % n, r"\endfoot", r"\bottomrule", r"\endlastfoot",
                      *[(ln[:-2] + r"\\*" if k and ln.endswith(r"\\") else ln) for ln, k in zip(lines, keep)], r"\end{xltabular}", note_tex, r"\endgroup"])


def _png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    return int.from_bytes(head[16:20], "big"), int.from_bytes(head[20:24], "big")


def _figure(line):
    m = re.match(r'^<figure class="fig"><img src="([^"]+)" alt="[^"]*"><figcaption>(.*)</figcaption></figure>$', line.strip())
    src, cap = m.group(1), html.unescape(m.group(2))
    lab = re.match(r"^(Figure \d+\.)\s+(.*?\.)\s+(.*)$", cap)
    w, h = _png_size(os.path.join(HERE, src))
    width = "%.2fin" % min(w / 300, 6.5)                                  # natural size (the figures are drawn at 300 dpi), at most the text width
    vector = src[:-4] + ".pdf"                                           # the PDF sets the vector version of a figure where there is one
    if src.endswith(".png") and os.path.exists(os.path.join(HERE, vector)):
        src = vector
    return "\n".join([r"\begin{figure}[htbp]", r"\figuretitle{" + tex_inline(lab.group(1)) + "}{" + tex_inline(lab.group(2).rstrip(".")) + "}",
                      r"{\centering\includegraphics[width=" + width + r",height=0.42\textheight,keepaspectratio]{" + src + r"}\par}",
                      r"\figurenote{" + tex_inline(lab.group(3)) + "}", r"\end{figure}"])


_ANCHOR = [0]


def _heading(level, text):
    t = text.strip()
    _ANCHOR[0] += 1
    m = re.match(r"^(Internet Appendix )?((?:IA\.)?[A-Z]?\d*(?:\.\d+)*\.?)\s+(.*)$", t)
    if m and re.search(r"\d|IA\.[A-Z]", m.group(2)):
        num, name = m.group(2), m.group(3)
        if m.group(1):
            num = num.rstrip(".") + "."
        shown = tex_inline(num) + r"\enspace " + tex_inline(name)
    else:
        shown = tex_inline(t)
    plain = re.sub(r"\$[^$]*\$", "", html.unescape(t)).replace("″", "''")
    cmd = "section" if level == 2 else "subsection"
    space = "7" if level == 2 else "5"
    barrier = level == 2 and not t.startswith("Internet Appendix IA.")          # IA tables may float into the next section
    return "\n".join([r"\FloatBarrier" if barrier else "",
                      r"\pdfbookmark[" + ("1" if level == 2 else "2") + "]{" + _esc(plain) + "}{h" + str(_ANCHOR[0]) + "}",
                      "\\" + cmd + "*{" + shown + "}"])


def to_latex(md, notes):
    """The paper's Markdown (paper.md without its front matter) to the body of the LaTeX document."""
    lines = md.split("\n")
    out, i, para = [], 0, []
    state = {"refs": False}
    def flush():
        if para:
            out.append(tex_inline(" ".join(para), notes))
            out.append("")
            para.clear()
    def end_refs():
        if state["refs"]:
            out.append(r"\endgroup")
            state["refs"] = False
    while i < len(lines):
        t = lines[i].strip()
        if not t:
            flush(); i += 1; continue
        if t.startswith('<header class="ia">'):
            flush(); end_refs()
            out += [r"\FloatBarrier", r"\clearpage", r"\setcounter{page}{1}", r"\renewcommand{\thepage}{IA-\arabic{page}}",
                    r"\setcounter{footnote}{0}", r"\pdfbookmark[0]{Internet Appendix}{ia}",
                    r"\begin{center}{\LARGE\bfseries Internet Appendix\par}\vspace{6pt}{\large\itshape to \textquotedblleft " + _esc(TITLE) +
                    r"\textquotedblright\par}\vspace{10pt}{\large " + _esc(AUTHOR) + r"\par}\vspace{3pt}{" + _esc(DATE) + r"\par}\end{center}",
                    r"\vspace{8pt}", ""]
            i += 1; continue
        if t.startswith("## "):
            flush(); end_refs()
            name = t[3:]
            if name.startswith("Appendix A."):
                out += [r"\FloatBarrier", r"\clearpage"]
            out.append(_heading(2, name))
            if name.startswith("References"):
                out.append(r"\begingroup\small\setstretch{0.97}\raggedright\hyphenpenalty=10000\exhyphenpenalty=10000")
                state["refs"] = True
            i += 1; continue
        if t.startswith("### "):
            flush(); out.append(_heading(3, t[4:])); i += 1; continue
        if t.startswith("<figure"):
            flush(); out.append(_figure(t)); i += 1; continue
        if t.startswith("$$") and t.endswith("$$"):
            flush()
            if out and out[-1] == "":
                out.pop()                                                # the display continues the paragraph that leads into it
            out += [r"\begin{equation*}", t[2:-2].strip(), r"\end{equation*}"]
            i += 1; continue
        if re.fullmatch(r"\*\*Table [^*]+\*\*", t):
            flush()
            j = i + 1
            while not lines[j].strip():
                j += 1
            rows, aligns = [], None
            while j < len(lines) and lines[j].strip().startswith("|"):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                if aligns is None and rows and all(re.fullmatch(r":?-+:?", c) for c in cells):
                    aligns = ["r" if c.endswith(":") else "l" for c in cells]
                else:
                    rows.append(cells)
                j += 1
            k = j
            while k < len(lines) and not lines[k].strip():
                k += 1
            note = None
            if k < len(lines) and re.match(r"^\*Notes?\.", lines[k].strip()):
                note = lines[k]; j = k + 1
            out.append(_table(t, rows, aligns, note, notes))
            out.append("")
            i = j; continue
        if state["refs"]:
            out.append(r"\par\noindent\hangindent=1.5em\hangafter=1 " + tex_inline(t) + r"\par")
            i += 1; continue
        if t.startswith("|"):                                              # rows under no title: a table set in the text (the road map of Section 5.1)
            flush()
            rows, aligns, j = [], None, i
            while j < len(lines) and lines[j].strip().startswith("|"):
                cells = [c.strip() for c in lines[j].strip().strip("|").split("|")]
                if aligns is None and rows and all(re.fullmatch(r":?-+:?", c) for c in cells):
                    aligns = ["r" if c.endswith(":") else "l" for c in cells]
                else:
                    rows.append(cells)
                j += 1
            out.append(_table(None, rows, aligns, None, notes))
            out.append("")
            i = j; continue
        para.append(t); i += 1
    flush(); end_refs()
    return "\n".join(out)


PREAMBLE = r"""\documentclass[11pt,letterpaper]{article}
\usepackage[margin=1in,footskip=0.5in]{geometry}
\usepackage{amsmath}
\usepackage{fontspec}
\usepackage{unicode-math}
\setmainfont{STIXTwoText}[Extension=.otf, UprightFont=*-Regular, BoldFont=*-Bold, ItalicFont=*-Italic, BoldItalicFont=*-BoldItalic, Ligatures=TeX, Numbers=Lining]
\setmathfont{STIXTwoMath-Regular.otf}
\usepackage{microtype}
\usepackage{setspace}
\setstretch{1.18}
\frenchspacing
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{array}
\usepackage{tabularx}
\usepackage{xltabular}
\usepackage{needspace}
\usepackage{placeins}
\usepackage[bottom,hang]{footmisc}
\setlength{\footnotemargin}{1.2em}
\usepackage{titlesec}
\titleformat{\section}{\large\bfseries\raggedright}{}{0pt}{}
\titleformat{\subsection}{\normalsize\bfseries\itshape\raggedright}{}{0pt}{}
\titlespacing*{\section}{0pt}{3.2ex plus 1ex minus .3ex}{1.4ex plus .2ex}
\titlespacing*{\subsection}{0pt}{2.4ex plus .8ex minus .2ex}{1.0ex plus .2ex}
\setlength{\parindent}{1.6em}
\setlength{\parskip}{0pt}
\renewcommand{\topfraction}{0.92}
\renewcommand{\bottomfraction}{0.6}
\renewcommand{\textfraction}{0.06}
\renewcommand{\floatpagefraction}{0.85}
\setcounter{topnumber}{3}
\setcounter{bottomnumber}{2}
\setcounter{totalnumber}{4}
\setlength{\textfloatsep}{14pt plus 4pt minus 4pt}
\setlength{\floatsep}{12pt plus 3pt minus 3pt}
\setlength{\abovedisplayskip}{8pt plus 2pt minus 3pt}
\setlength{\belowdisplayskip}{8pt plus 2pt minus 3pt}
\renewcommand{\arraystretch}{1.12}
\setlength{\tabcolsep}{4.5pt}
\newcommand{\tabletitle}[2]{\par\noindent{\normalsize\bfseries #1 #2\par}\vspace{5pt}\setstretch{1.0}}
\newcommand{\tablenote}[2]{\par\vspace{4pt}{\footnotesize\setstretch{1.04}\noindent\textit{#1} #2\par}}
\newcommand{\figuretitle}[2]{\par\noindent{\normalsize\bfseries #1 #2\par}\vspace{6pt}}
\newcommand{\figurenote}[1]{\par\vspace{4pt}{\footnotesize\setstretch{1.04}\noindent\textit{Note.} #1\par}}
\setlength{\LTpre}{14pt plus 4pt minus 2pt}
\setlength{\LTpost}{10pt plus 2pt}
\interfootnotelinepenalty=10000
\setlength{\emergencystretch}{1.5em}
\hyphenation{Altman Beaver Begley Bharath Calster Campbell Chava Correia Engelmann Giacomini Grice Hastie Hilscher Hillegeist Ingram Jarrow Lemeshow McNichols Mensah Namkoong Ohlson Satterthwaite Shimodaira Shumway Siddiqi Steyerberg Szilagyi Tibshirani Vasarhelyi Yadlowsky Yurdakul Zmijewski Business Economics Econometrica Finance Statistics}
\widowpenalty=10000
\clubpenalty=10000
\usepackage{xurl}
\usepackage[hidelinks,bookmarksnumbered=false]{hyperref}
\hypersetup{pdftitle={@@TITLE@@}, pdfauthor={@@AUTHOR@@}, pdfsubject={@@SUBJECT@@}, pdfkeywords={@@KEYWORDS@@}}
\begin{document}
"""


def latex_document(md, notes):
    front = "\n".join([
        r"\begin{titlepage}", r"\centering", r"\vspace*{0.6in}",
        r"{\LARGE\bfseries " + _esc(TITLE) + r"\par}\vspace{10pt}",
        r"{\large\itshape " + _esc(SUBTITLE) + r"\par}\vspace{22pt}",
        r"{\large " + _esc(AUTHOR) + r"\par}\vspace{4pt}", r"{" + _esc(DATE) + r"\par}\vspace{34pt}",
        r"\begin{minipage}{0.86\textwidth}\setstretch{1.15}\small",
        r"\noindent\textbf{Abstract.} " + tex_inline(ABSTRACT) + r"\par\vspace{12pt}",
        r"\noindent\textbf{Keywords:} " + _esc(KEYWORDS) + r"\par\vspace{3pt}",
        r"\noindent\textbf{JEL classification:} " + _esc(JEL) + r"\par\vspace{3pt}",
        r"\noindent\textbf{Code and data:} \url{" + REPO + r"}\par",
        r"\end{minipage}", r"\end{titlepage}", r"\setcounter{page}{1}", ""])
    pre = (PREAMBLE.replace("@@TITLE@@", _esc(TITLE)).replace("@@AUTHOR@@", _esc(AUTHOR))
           .replace("@@SUBJECT@@", _esc(SUBTITLE)).replace("@@KEYWORDS@@", _esc(KEYWORDS)))
    return pre + front + to_latex(md, notes) + "\n\\end{document}\n"


def write_pdf(md):
    """paper.tex, and paper.pdf from it: XeLaTeX run twice in a scratch folder, the PDF copied next to this script."""
    body, notes = footnotes_of(md)
    tex = latex_document(body, notes)
    open(os.path.join(HERE, "paper.tex"), "w", encoding="utf-8").write(tex)
    with tempfile.TemporaryDirectory() as tmp:
        for _ in range(2):
            r = subprocess.run([LATEX, "-interaction=nonstopmode", "-halt-on-error", "-output-directory=" + tmp, "paper.tex"],
                               cwd=HERE, capture_output=True, text=True)
            if r.returncode != 0:
                log = open(os.path.join(tmp, "paper.log"), encoding="utf-8", errors="replace").read()
                raise SystemExit("XeLaTeX failed:\n" + log[-3000:])
        log = open(os.path.join(tmp, "paper.log"), encoding="utf-8", errors="replace").read()
        bad = re.findall(r"Overfull \\hbox \((\d+\.\d+)pt too wide\)[^\n]*\n", log)
        missing = sorted(set(re.findall(r"Missing character: There is no (\S+)", log)))
        assert not missing, f"glyphs missing from the fonts: {missing}"
        shutil.copy(os.path.join(tmp, "paper.pdf"), os.path.join(HERE, "paper.pdf"))
    print(f"wrote paper.tex and paper.pdf ({len([b for b in bad if float(b) > 2])} overfull lines over 2pt)")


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
header.ia { margin: 0 0 8mm; padding-top: 6mm; }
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
table { border-collapse: collapse; width: 100%; margin: 1.5mm 0 1.5mm; font-size: 8pt; line-height: 1.28; break-inside: avoid;
        border-top: 1.1pt solid #111; border-bottom: 1.1pt solid #111; font-variant-numeric: lining-nums tabular-nums;
        font-family: Charter, "Times New Roman", serif; }   /* Georgia has only old-style figures; Charter's are lining and tabular */
thead { display: table-header-group; }   /* a table that runs on to the next page repeats its column headers */
th { border-bottom: 0.6pt solid #111; font-weight: 600; vertical-align: bottom; padding: 1.2mm 1.6mm; }
th:not([align]) { text-align: left; }
td.nw { white-space: nowrap; }
td { padding: 0.9mm 1.6mm; vertical-align: top; }
p.tabletitle { text-align: left; margin: 4.5mm 0 0.8mm; font-size: 9.6pt; break-after: avoid; break-inside: avoid; }
p.tablenote { font-size: 8.3pt; line-height: 1.32; margin: 0.8mm 0 4mm; text-align: justify; }
p.tablenote em { font-style: normal; }
p.tablenote em.lead { font-style: italic; }
.refs p { padding-left: 6mm; text-indent: -6mm; text-align: left; font-size: 9.6pt; margin-bottom: 1.0mm; }
.katex { font-size: 1em; }
.katex-display { margin: 2.2mm 0 2.8mm; }
table { border-left: 0; border-right: 0; }
td, th, tr, tbody, thead { border-left: 0; border-right: 0; border-top: 0; background: none; }
td, tbody tr, tbody th { border-bottom: 0 !important; box-shadow: none; outline: 0; }
thead th { border-bottom: 0.6pt solid #111 !important; }
tbody:first-of-type tr:first-child td, tbody:first-of-type tr:first-child th { padding-top: 1.4mm; }
table.wide { font-size: 8pt; }   /* every table is set in one size */
table.long { break-inside: auto; }
table.posthoc { table-layout: fixed; }   /* set like every other table: the same size, leading and padding */
table.posthoc td { overflow-wrap: break-word; hyphens: manual; }
table.posthoc td:nth-child(4) { hyphens: none; overflow-wrap: normal; word-break: normal; }   /* script names wrap only after an underscore */
figure.fig { margin: 10pt 0 12pt; break-inside: avoid; text-align: center; }
div.tblock { break-inside: avoid; page-break-inside: avoid; }
figure.fig img { width: auto; max-width: 78%; max-height: 86mm; }
tr { break-inside: avoid; }
p.tablenote { break-before: avoid; break-inside: avoid; }
table.wide td:first-child, table.wide th:first-child { min-width: 30mm; }
figure.fig figcaption { font-size: 9pt; text-align: left; margin-top: 4pt; }
/* A table that runs on to another page repeats its header rows there, and the first of them reads "Table N (continued)".
   On the table's first page that row is hidden under the table's own title, which is drawn over it on a white ground. */
thead tr.cont th { border-bottom: 0 !important; border-top: 0 !important; font-weight: 600; font-family: Georgia, "Times New Roman", serif;
                   font-size: 9.6pt; line-height: 4.6mm; height: 4.6mm; text-align: left; vertical-align: middle; white-space: nowrap;
                   padding: 0 !important; }   /* a fixed height, so that the title drawn over it covers it exactly */
table.runs { border-top: 0 !important; margin-top: 0; }   /* no top margin to collapse with the title's negative one */
table.runs thead tr:nth-child(2) th { border-top: 1.1pt solid #111 !important; }
p.tabletitle.cover { position: relative; z-index: 2; background: #fff; padding-bottom: 0.8mm; margin-left: -1.2mm; padding-left: 1.2mm; }
</style></head>
<body>
<header>
<h1>@@TITLE@@</h1>
<p class="sub">@@SUBTITLE@@</p>
<p class="who">@@AUTHOR@@</p>
<p class="when">@@DATE@@</p>
</header>
<div class="abstract"><p><strong>Abstract.</strong> @@ABSTRACT@@</p></div>
<div class="meta"><p><strong>Keywords:</strong> @@KEYWORDS@@</p><p><strong>JEL classification:</strong> @@JEL@@</p><p><strong>Code and data:</strong> <a href="@@REPO@@">@@REPO@@</a></p></div>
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
  if (/^Table (IA\.)?[A-Z]?\d+\./.test(t) && p.querySelector('strong')) p.className = 'tabletitle';
  if (/^Notes?\./.test(t) && p.querySelector('em')) { p.className = 'tablenote'; const e = p.querySelector('em'); e.innerHTML = e.innerHTML.replace(/^(Notes?\.)/, '<em class="lead">$1</em>'); }
}
for (const t of doc.querySelectorAll('table')) { if (t.rows[0].cells.length >= 7) t.className = 'wide'; else if (t.textContent.length > 1500) t.className = 'wide long'; else if ([...t.rows].some(r => [...r.cells].slice(1).some(c => c.textContent.length > 40))) t.className = 'prose';
  for (const r of t.tBodies[0] ? t.tBodies[0].rows : []) for (const c of [...r.cells].slice(1)) if (c.textContent.trim().length <= 26) c.classList.add('nw');   // a number or an interval never wraps; headers and prose cells may
  for (const r of t.tBodies[0] ? [...t.tBodies[0].rows] : []) { const cs = [...r.cells];                                            // a panel heading spans the table
    if (cs.length > 1 && cs[0].querySelector('em') && cs.slice(1).every(c => !c.textContent.trim())) { cs.slice(1).forEach(c => c.remove()); cs[0].colSpan = cs.length; cs[0].classList.remove('nw'); } }
  if (t.classList.contains('wide') && !t.classList.contains('long') && t.rows[0].cells.length >= 7) t.rows[0].cells[0].style.width = '36%';   // a wide first column in a wide table
  else if (t.rows[0].cells.length >= 4 && t.rows[0].cells.length <= 6 && t.tBodies[0] && [...t.tBodies[0].rows].every(r => [...r.cells].slice(1).every(c => c.textContent.trim().length <= 30)))
    { t.rows[0].cells[0].style.width = '38%';                                                                                      // and in a table of four to six columns of figures, so that row labels do not wrap;
      const n = t.rows[0].cells.length;                                                                                            // where every other cell is a figure or an interval, those columns share the rest equally
      if ([...t.tBodies[0].rows].every(r => [...r.cells].slice(1).every(c => /^[\[\]−\-\d.,%\s]*$/.test(c.textContent.trim()))))
        for (const c of [...t.rows[0].cells].slice(1)) c.style.width = (62 / (n - 1)).toFixed(2) + '%'; } }
for (const t of doc.querySelectorAll('table')) {                     // an interval [a, b]: each limit is aligned on its decimal point down its column,
  const cols = {}; let panel = 0;                                     // and a column keeps room for a minus sign only where one of its limits in that panel has one, left of the bracket
  const part = s => { const neg = s.startsWith('−'), b = neg ? s.slice(1) : s, k = b.indexOf('.');
                      return [neg ? '−' : '', k < 0 ? b : b.slice(0, k), k < 0 ? '' : b.slice(k)]; };
  for (const r of t.tBodies[0] ? t.tBodies[0].rows : []) { if (r.cells.length === 1 && r.cells[0].colSpan > 1) panel++; [...r.cells].forEach((c, i) => {
    const m = c.textContent.trim().match(/^\[(−?[\d.,]+), (−?[\d.,]+)\]$/); if (!m) return;
    c.innerHTML = [part(m[1]), part(m[2])].map((q, k) => '<span class="sg">' + (k ? '\u00a0' : '[') + q[0] + '</span><span class="ip">' + q[1] + '</span><span class="fp">' + q[2] + (k ? ']' : ',') + '</span>').join('');   // the brackets and comma hug the figures
    (cols[panel + ':' + i] = cols[panel + ':' + i] || []).push(c); }); }
  for (const cs of Object.values(cols)) for (const k of [0, 1]) for (const cls of ['sg', 'ip', 'fp']) {
    const sp = cs.map(c => c.querySelectorAll('span.' + cls)[k]);
    const w = Math.max(...sp.map(x => x.getBoundingClientRect().width));
    sp.forEach(x => { x.style.display = 'inline-block'; x.style.width = w.toFixed(2) + 'px'; x.style.textAlign = cls === 'fp' ? 'left' : 'right'; }); } }
for (const p of [...doc.querySelectorAll('p.tabletitle')]) {                                                                         // a table's title never ends a page alone
  const t = p.nextElementSibling; if (!t || t.tagName !== 'TABLE' || t.classList.contains('posthoc') || t.rows.length > 36) continue;
  const d = document.createElement('div'); d.className = 'tblock'; p.before(d); d.appendChild(p); d.appendChild(t);
  const n = d.nextElementSibling; if (n && n.classList.contains('tablenote')) d.appendChild(n); }
for (const x of doc.querySelectorAll('h2')) { if (/^Appendix [A-Z]\./.test(x.textContent.trim())) x.style.breakBefore = 'page'; }   // the printed appendix starts a page
for (const x of doc.querySelectorAll('header.ia')) x.style.breakBefore = 'page';                                                    // and so does the Internet Appendix, under its own title
for (const h of [...doc.querySelectorAll('h2')].filter(x => /^References/.test(x.textContent.trim()))) {
  const d = document.createElement('div'); d.className = 'refs'; let n = h.nextElementSibling; h.after(d);
  while (n && n.tagName !== 'H2' && n.tagName !== 'HEADER') { const nx = n.nextElementSibling; d.appendChild(n); n = nx; } }
renderMathInElement(doc, {delimiters: [{left: '$$', right: '$$', display: true}, {left: '$', right: '$', display: false}], throwOnError: false});
for (const p of doc.querySelectorAll('p')) { const n = p.nextElementSibling;                                                       // a sentence that leads into a displayed equation stays on its page
  const k = n && n.tagName === 'P' ? n.querySelector('.katex-display') : null; if (k && n.textContent.trim() === k.textContent.trim()) p.style.breakAfter = 'avoid'; }
const pageH = (279.4 - 25 - 24) * 96 / 25.4;                                                                                        // the printed text block of a Letter page, in CSS pixels
// A tall table may run on to the next page. It stays one table, so its column headers (thead, a table-header-group)
// repeat at the top of every page it reaches. Its rows are put in three row groups: the first rows, which stay with the
// title and the headers; the middle rows, which may break between rows; and the last rows, which stay with the note.
// So a title never ends a page alone and a note is never parted from its table.
function splitTall(t, note, title) {
  const body = t.tBodies[0]; if (!body || body.rows.length < 12) return false;
  const all = [...body.rows], first = 5, last = 3;
  const group = rows => { const b = document.createElement('tbody'); rows.forEach(r => b.appendChild(r)); return b; };
  const heads = all.map((r, i) => r.cells.length === 1 && r.cells[0].colSpan > 1 ? i : -1).filter(i => i > 0);
  const cuts = [0, ...heads, all.length], panels = cuts.slice(1).map((e, k) => all.slice(cuts[k], e));
  if (heads.length >= 1 && panels.every(p => p.length <= 14)) {                                                                   // a table in short panels breaks only between panels
    const gs = panels.map(group); gs.forEach(g => { g.style.breakInside = 'avoid'; }); body.remove(); t.append(...gs); }
  else {
  const top = group(all.slice(0, first)), mid = group(all.slice(first, all.length - last)), end = group(all.slice(all.length - last));
  top.style.breakInside = 'avoid'; end.style.breakInside = 'avoid'; mid.style.breakInside = 'auto';
  body.remove(); t.append(top, mid, end); }
  t.style.breakInside = 'auto';
  if (title && t.tHead) {                                                                                                          // the "(continued)" row
    const m = title.textContent.trim().match(/^(Table (?:IA\.)?[A-Z]?\d+)\./);
    const tr = document.createElement('tr'); tr.className = 'cont'; const th = document.createElement('th');
    th.colSpan = t.tHead.rows[0].cells.length; th.textContent = (m ? m[1] : 'Table') + ' (continued)'; tr.appendChild(th);
    t.tHead.prepend(tr); t.classList.add('runs');
    title.classList.add('cover'); title.style.marginBottom = '-4.6mm'; }
  if (t.parentElement.classList.contains('tblock')) { t.parentElement.style.breakInside = 'auto'; t.parentElement.style.pageBreakInside = 'auto'; }
  if (title) title.style.breakAfter = 'avoid';
  if (note) note.style.breakBefore = 'avoid';
  return true; }
for (const d of [...doc.querySelectorAll('div.tblock')]) if (d.getBoundingClientRect().height > 0.8 * pageH) {   // a shorter table is kept whole
  const t = d.querySelector('table'), title = d.querySelector('p.tabletitle'), note = d.querySelector('p.tablenote');
  if (!splitTall(t, note, title)) d.style.breakInside = 'auto'; }
for (const t of [...doc.querySelectorAll('main > table')]) {                                                                         // the tables too long to have been blocked
  const title = t.previousElementSibling && t.previousElementSibling.classList.contains('tabletitle') ? t.previousElementSibling : null;
  const note = t.nextElementSibling && t.nextElementSibling.classList.contains('tablenote') ? t.nextElementSibling : null;
  if (title) splitTall(t, note, title); }
document.title = document.title;
</script>
</body></html>
"""

if __name__ == "__main__":
    main()
