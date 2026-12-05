# How much of a default model's accuracy survives six years it never saw

*An out-of-time test of a 12-month default model built from public SEC filings*

Vivek Raj Anand

December 2026

**Abstract.** How much of a 12-month default model's accuracy survives three tests: the definition of default, the clock, and time? Using only public SEC filings, I build a list of 787 default events, a sample of 54,810 annual reports as a lender would have held them, and a logit on six inputs. I then score the model once on six later years, under a plan fixed in advance. On those years the model's accuracy ratio is 0.65 (0.61 to 0.70), wholly below the 0.745 it scored on left-out rows of the years it was built on. It still ranks firms better than Altman's Z″, by 0.10 (0.04 to 0.15). A naive clock flatters the reported accuracy by 0.025 (0.002 to 0.052), which clears zero only when judged alone. The level of predicted defaults holds, at 1.14, but the calibration slope is 0.793, so the model should be re-estimated. This is one six-year period with 219 flagged rows, and 235 of the 787 default events have no annual report in the 365 days before.

**Keywords:** probability of default; out-of-time validation; look-ahead bias; lease accounting; accuracy ratio; calibration

**Code and data:** https://github.com/vranand1/default-model-out-of-time

## 1. The question

How much of a 12-month default model's accuracy survives three tests: the definition of default, the clock, and time? Using only public SEC filings, I built a list of default events, a sample of annual reports as a lender would have held them, and a logit on six inputs. I then scored the model once on six later years, under a plan fixed in advance. Accuracy is measured by the **accuracy ratio**: 0 for a ranking with no information, 1 for one that puts every flagged row (a report followed by a default event within 365 days) above every other. My claim: On six later years it never saw, the model's accuracy ratio is 0.65 (0.61 to 0.70), wholly below the 0.745 it scored on left-out rows of the years it was built on. The main limit: this is one six-year period with 219 flagged rows, and no paired interval joins the two samples, so the size of the fall is less certain than its direction.

## 2. What counts as a default here

A **candidate event** is a registrant's filings tagged as possible defaults that lie at most 730 days apart, taken as one. A **default event** is a candidate event I accept as a bankruptcy, a receivership or an assignment for the benefit of creditors. Defaults by missed payment and distressed exchanges are not in the list.

Of 912 candidate events, 99 are not default events (11%), and 26 duplicates take the other 813 to 787 distinct default events (Table 1). The labels follow a written codebook, kept in the repository.

I audited 74 labels drawn at random and re-read the 31 that had no date. From that audit, a label is wrong in an estimated 2.9% of cases, with a bound of 11.5% at no less than 90% confidence. The derivation is in the repository, in notes/label_error.md.

180 candidate events were never read, because their registrants file no machine-readable statements.

**Table 1. From candidate events to default events**

| From candidate events to default events | Count |
|---|---:|
| Candidate events read, 2010 to November 2026 (filings more than 730 days apart start a new one) | 912 |
| Registrant is the debtor in the first filing | 797 |
| Registrant is the debtor only in a later filing | +14 |
| Debtor is a subsidiary, and the registrant's total assets fell by at least 80%, a threshold fixed in advance (note a) | +5 |
| Creditor-voted scheme with no insolvency proceeding (note a) | −1 |
| Intention to file, no petition followed (note c) | −2 |
| **Candidate events reporting a default event** | **813 of 912** |
| Same proceeding reported by two candidate events | −26 |
| **Default events** | **787** |
| Usable: an annual report filed in the 365 days before the event date | 552 of 787 |
| Not default events: no filing shows a qualifying debtor (912 − 797 − 14 − 5 = 96), plus the 3 removed | 99 of 912 |
| Of these, set aside: subsidiary-only candidate events whose size cannot be tested (42) and intentions never followed by a petition (2) | 44 of 99 |

*Note. Notes (a) and (c) are in the repository, in notes/label_error.md. The row for the five subsidiary events states the size of the fall in total assets, not its cause.*

## 3. The sample

One row is one registrant's annual report, with its figures as first reported, observed on its filing date. A row is **flagged** if a default event of its registrant falls in the 365 days after that date. Rows filed 0 to 730 days after the registrant's own default event are removed: in that window a firm is in default or has only just emerged.

**Development rows** are the observation years 2012 to 2018: 28,093 rows, 218 flagged (7.8 per 1,000). **Test rows** are the years 2020 to 2025: 23,027 rows from 5,250 registrants, 219 flagged (9.5 per 1,000). The year 2019 is a gap, used for nothing. Table 2 shows each rule.

552 of the 787 default events flag a row of the panel (554 flagged rows); the other 235 (30%) have no annual report in the 365 days before. In the sample, 478 flagged rows come from 477 default events, so one event supplies two.

7,270 of 13,929 registrants (52.2%) stopped filing before 1 June 2024 with none of the 787 default events as their own. The flagged share is the share of registrant-years followed by a default event within 365 days, not the share of registrants that default.

**Table 2. The sample waterfall**

| Step | Rows | Flagged rows | Registrants |
|---|---:|---:|---:|
| All rows of the statement panel | 93,789 | 554 | 13,929 |
| Filed on or before 19 November 2025 | 88,314 | 536 | 13,475 |
| Filed on or after 1 January 2012 | 86,021 | 532 | 13,372 |
| Not 0–730 days after own default event | 85,732 | 532 | 13,364 |
| Not 365 days before to 730 days after a set-aside event | 85,702 | 532 | 13,360 |
| Not 365 days before to 730 days after a second registrant's event | 85,673 | 532 | 13,356 |
| Industry code recorded | 85,275 | 532 | 13,176 |
| Industry code outside 6000–6799 | 64,379 | 494 | 9,722 |
| Total assets at least USD 1 million | 55,333 | 481 | 8,309 |
| Full-year income statement (the sample) | 54,810 | 478 | 8,269 |

*Note. 552 of the 787 default events flag a row of the panel, which holds 554 flagged rows. The sample holds 478 flagged rows from 477 default events.*

## 4. Three ways a ratio lies

A ratio can mislead through its sign, a change of accounting rule, or a missing value.

**Sign.** Equity is at or below zero in 6,690 of 54,810 rows (12.2%). There, a loss divided by negative equity gives a positive return on equity, so return on equity is not an input. An indicator for equity at or below zero was tried, and my rule dropped it (see "The model"). The four cells of equity sign by net-income sign hold 51,738 of the 54,810 rows; 3,072 rows have equity or net income missing.

**Rule.** From fiscal 2019, operating leases enter balance sheets. To keep one rule across all years, total assets, liabilities and current liabilities exclude operating lease liabilities, so leverage and working capital do too.

**Missing.** 23,385 of the 54,810 rows carry no borrowings figure, yet 13,849 of those (59.2%) carry an interest tag. A missing value is therefore not a zero, and each input's missing rows form a group of their own. Interest cover is missing in 2,488 of 3,522 rows of 2025 (70.6%), against 33% (2013) to 42% (2024) over 2012 to 2024. I have not confirmed why.

## 5. The model

First, each input becomes a **transform**: development rows are grouped by the input, and each group gets the **log-odds** of its flagged rate (the log of rate over one minus rate) minus that of all development rows, after pulling the rate towards the average with 200 prior rows. Second, a logit weights the transforms.

The script fitted twice. In the first fit, on seven inputs, the indicator for equity at or below zero had the wrong sign, −0.167 (standard error 0.105), so my rule dropped it. The second fit uses six inputs (Table 3): return on assets, leverage, EBITDA over borrowings plus |EBITDA|, operating profit over interest plus |operating profit|, working capital over assets, and the change in net income.

On leverage, the transform rises by 1.275 from the fourth group to the fifth. With a coefficient of 0.669, the **odds** (rate over one minus rate) multiply by 2.35.

Two of the six coefficients are within 1.4 standard errors of zero. Ten of the thirty groups hold fewer than ten flagged rows, and one group's value is set by the prior rows alone.

Scored on development rows left out of each fit, the accuracy ratio is 0.745.

The benchmark is Altman's Z″, chosen before the first fit (note to Table 5).

**Table 3. The model's coefficients**

| Input | Coefficient | Standard error | Odds multiplier, $e^{\beta}$ |
|---|---:|---:|---:|
| Constant | −4.955 | 0.096 |  |
| Return on assets | 0.542 | 0.103 | 1.72 |
| Leverage | 0.669 | 0.088 | 1.95 |
| EBITDA / (borrowings + \|EBITDA\|) | 0.448 | 0.087 | 1.57 |
| Operating profit / (interest + \|operating profit\|) | 0.449 | 0.098 | 1.57 |
| Working capital / assets | 0.169 | 0.122 | 1.18 |
| Change in net income | 0.261 | 0.212 | 1.30 |

*Note. Logit on five-group transforms with 200 prior rows; 28,093 development rows, 218 flagged; standard errors clustered by registrant (6,262 clusters). The odds multiplier is the factor on the odds when a transform value rises by 1. Differences and ratios are computed from unrounded values. The leverage coefficient, 0.669, is the one used for the 2.35 odds multiplier in the text. Appendix C gives the formula of each input and the limits and value of each group.*

## 6. Does it work on years it never saw?

My plan fixed each verdict and its rule before the test flags were read; my script opened them once. After the opening I shortened the wording, rounded the figures and added two sentences: on four or six verdicts, and the slope's margin.

On all test rows the accuracy ratio is 0.65 (0.61 to 0.70; Table 4). That is below the 0.745 on development rows left out: the model ranks the later years less well than the years it was built on.

On the 21,098 test rows with a Z″ (205 flagged), the model's accuracy ratio exceeds Z″'s by 0.10 (0.04 to 0.15). The model ranks these rows better than Z″. The **lease step**, removing operating lease liabilities from Z″'s inputs, changes its accuracy ratio by −0.003 (−0.015 to 0.005): the test cannot tell whether it helped or hurt.

Registrants with no development row score 0.51 (0.41 to 0.60), against 0.71 for the rest. The intervals do not overlap: the model ranks registrants it has never seen worse than those it has.

The **naive clock** can flag a report filed on or after the default event. Built and evaluated with it, the same fit **reports** 0.676 on its own test rows and **delivers** 0.651 on the rows a lender scores. The cost of the naive clock is 0.025 (0.002 to 0.052): the naive evaluation flatters its own model by that much. That just clears zero judged alone, the plan's rule, but not with four or six verdicts judged together (Table 5). The naive fit minus mine is −0.004 (−0.011 to 0.004): the test cannot tell the two fits apart, so the harm lies in the evaluation.

The **level**, observed over predicted flagged rows, is 1.14 (Table 6). I fixed the range 0.5 to 1.5 knowing the test years held 219 flagged rows. The level holds.

The **calibration slope**, from a logit of the flags on the model's score, is 0.793 (0.047), below 0.8 by 0.007. The slope is far from 1, so the repair is to re-estimate the model, not to rescale its score. After the opening I noticed that bands 1 to 8 hold 62 flagged rows against 39.6 predicted, and bands 9 and 10 hold 157 against 153.1 (Table 8): the excess behind the level sits in the low bands.

The intervals by year are wide, so I read no trend into them (2021 has 5 flagged rows, and its interval is 0.760 to 0.953; Table 7).

**Table 4. Accuracy ratios on the test rows**

| Group | Rows | Flagged rows | Accuracy ratio | 95% interval |
|---|---:|---:|---:|---|
| All test rows (headline) | 23,027 | 219 | 0.654 | 0.606 to 0.701 |
| Registrants with a development row | 16,382 | 133 | 0.713 | 0.657 to 0.765 |
| Registrants with no development row | 6,645 | 86 | 0.512 | 0.409 to 0.603 |

*Note. Percentile intervals from 2,000 resamples of registrants, which hold the six years fixed. On the 21,098 rows with a Z″, the model's riskiest fifth holds 147 of the 205 flagged rows (71.7%), a description with no comparison drawn. Differences and ratios are computed from unrounded values. The two groups are disjoint, so they are compared by whether their intervals overlap, the rule fixed in advance.*

**Table 5. The four differences**

| Difference | Estimate | Standard error | 95% interval | Four together, ±2.498 standard errors |
|---|---:|---:|---|---|
| Model minus Z″ | 0.09652 | 0.02957 | 0.037 to 0.153 | 0.023 to 0.170 |
| Reported minus delivered | 0.02538 | 0.01263 | 0.002 to 0.052 | −0.006 to 0.057 |
| Naive fit minus as-of fit | −0.00371 | 0.00385 | −0.011 to 0.004 | −0.013 to 0.006 |
| Lease step: with minus without | −0.00331 | 0.00517 | −0.015 to 0.005 | −0.016 to 0.010 |

*Note. Five decimals are printed so that each interval can be recomputed. The last column is the estimate plus or minus 2.498 standard errors. Reported minus delivered is 2.01 standard errors from zero: two-sided it clears zero only alone; one-sided, as its sign was stated in advance, it clears for a family of one or two. At the reach for six verdicts, ±2.638, it runs from −0.008 to 0.059. The naive fit dropped the same input as mine, under the same rule. Z″ = 6.56 X1 + 3.26 X2 + 6.72 X3 + 1.05 X4, with X1 = (current assets − current liabilities) / total assets, X2 = retained earnings / total assets, X3 = operating profit / total assets, and X4 = book equity / total liabilities. Operating lease liabilities are taken out of total assets, total liabilities and current liabilities. The one substitution is operating profit for earnings before interest and taxes. The coefficients are those printed in Altman (2000).*

**Table 6. Level and calibration on the test rows**

| Measure | Value | Rule fixed in advance | Verdict |
|---|---:|---|---|
| Flagged rows, observed and predicted | 219 and 192.7 | | |
| Flagged rows per 1,000, observed and predicted | 9.5 and 8.4 | | |
| Level (from unrounded counts) | 1.14 | 0.5 to 1.5 | Holds |
| Calibration slope (standard error) | 0.793 (0.047) | 0.8 to 1.25 | Below 0.8: re-estimate |

*Note. Rates are printed to one decimal, but the level is computed from the unrounded counts, so it differs in the second decimal from the ratio of the printed rates. The level also lies inside 0.8 to 1.2, the narrower range the development years' year-to-year dispersion would give; that is a description, with no verdict.*

**Table 7. The test rows by observation year**

| Observation year | Rows | Flagged rows | Per 1,000 | Accuracy ratio | 95% interval | Resamples used |
|---|---:|---:|---:|---:|---|---:|
| 2020 | 3,646 | 45 | 12.3 | 0.580 | 0.456 to 0.693 | 2,000 |
| 2021 | 3,717 | 5 | 1.3 | 0.865 | 0.760 to 0.953 | 1,982 |
| 2022 | 4,171 | 30 | 7.2 | 0.663 | 0.522 to 0.785 | 2,000 |
| 2023 | 4,114 | 66 | 16.0 | 0.634 | 0.533 to 0.728 | 2,000 |
| 2024 | 3,857 | 52 | 13.5 | 0.693 | 0.616 to 0.763 | 2,000 |
| 2025 (to 19 November) | 3,522 | 21 | 6.0 | 0.730 | 0.620 to 0.828 | 2,000 |
| All six test years | 23,027 | 219 | 9.5 | 0.654 | 0.606 to 0.701 | 2,000 |

*Note. In 2021 the interval rests on 5 flagged rows. Five rows that happen to rank alike give a small measured spread, so a narrow interval there is not to be trusted. 1,982 of 2,000 resamples were used in 2021; 18 held no flagged row and were left out.*

**Table 8. Calibration bands**

| Band | Probability, per 1,000 | Rows | Flagged rows | Predicted flagged rows | Observed per 1,000 | Predicted per 1,000 |
|---|---|---:|---:|---:|---:|---:|
| 1 to 4 | up to 0.87 | 7,760 | 7 | 3.1 | 0.9 | 0.4 |
| 5 | 0.87 to 1.71 | 2,026 | 3 | 2.5 | 1.5 | 1.2 |
| 6 | 1.71 to 2.84 | 3,205 | 10 | 7.2 | 3.1 | 2.2 |
| 7 | 2.84 to 4.78 | 2,549 | 20 | 9.6 | 7.8 | 3.8 |
| 8 | 4.78 to 9.46 | 2,532 | 22 | 17.2 | 8.7 | 6.8 |
| 9 | 9.46 to 23.51 | 2,497 | 54 | 38.9 | 21.6 | 15.6 |
| 10 | above 23.51 | 2,458 | 103 | 114.2 | 41.9 | 46.5 |
| All test rows | | 23,027 | 219 | 192.7 | 9.5 | 8.4 |

*Note. A band is one of the ten groups cut at the tenths of the development rows' in-sample probability, applied unchanged to the test rows; bands 1 to 4 are pooled, as the plan fixed. A row whose probability equals a limit goes to the lower band. Bands 1 to 8 hold 62 flagged rows against 39.6 predicted; bands 9 and 10 hold 157 against 153.1.*

## 7. What this does not show

**Where the fall sits.** After the opening I noticed that the fall from 0.745 sits with registrants that have no development row: 6,645 of 23,027 test rows (29%), scoring 0.51 against 0.71. The cut was fixed in advance; its link to the fall was not, and no paired interval joins the two samples. Their share of each year's rows rose from 13% in 2020 to 37% in 2025. Treat the fall as one period's figure, and do not assume a first-time borrower is ranked as well as a known one.

**Defaults with no row.** 235 of 787 default events (30%) have no annual report in the 365 days before, so have no score. No model built on these annual reports can reach more than 552 of 787 (70.1%); their effect on the accuracy ratio cannot be sized from my files. Do not read a good score as the absence of risk.

**The definition.** A label is wrong in an estimated 2.9% of cases (bound 11.5%), and missed payments and distressed exchanges are absent. The effect on accuracy was not measured: read every accuracy ratio as accuracy against this list.

**Return on assets.** It is missing in 1,200 of 28,093 development rows (4.3%), because the panel reads two net-income tags only. Those rows, 13 flagged, are scored through a missing group (value +0.295) with a rate of 10.8 per 1,000, against 7.8 overall. That rate reflects which firms the data source misses, not their returns. A lender whose borrowers use other tags should recompute the ratio first.

**Year to year.** After the opening I noticed that the six yearly counts vary about as much around the model's predictions (a dispersion of 13.3) as around a flat rate (12.2). The level held in total, but the predictions do not narrow the yearly swing. Use the model to rank firms within a year, not to forecast a year's count.

**Fixed years.** Every interval resamples registrants and holds the six years fixed, for the ranking as well as the level, so it omits the luck of which years came. Its size is not measured. Read each interval as too narrow for another period.

**Interest cover in 2025.** It is missing in 70.6% of the 3,522 rows of 2025, against 33% to 42% before, and those rows are scored through a missing group learned on development rows. Discount 2025, also a part year.

**Whose firms.** The rows are SEC registrants; a lender's borrowers are mostly private firms, untested here. Test the model on your own book first.

**Standard errors.** They treat each transform table as known, and ten of thirty groups hold fewer than ten flagged rows; the size is not measured. Treat each printed standard error as probably too small.

## 8. Method and code

The repository's scripts rebuild every table, at the tagged commit named in its README, and a checking script traces every number in sections 1 to 8 to an output file, a formula, a setting or a hand count. Appendix C states the model with every fitted value, and Appendix D sets out further research.

The test departed in four ways from the plan, or from the rule that no test flag is read before the opening.

First, on 28 November 2026, two days before the plan was fixed, a reference version of the pipeline, kept to check my scripts against, was run on the test rows and read their flags. I had seen none of its results when I fixed the plan. But the notes and checks I worked from after that date were prepared with those results available, and I cannot prove that nothing carried over. "Once" is true of my test script, not of the whole project.

Second, the run contradicted one pre-written sentence, on the width of the 2021 interval. The sentence was changed after the run. The plan's original reads: "The intervals by year are wide (2021 has 5 flagged rows, and its interval spans about half the scale), so I read no trend into them."

Third, I saw the ratios of three test rows before the split was fixed. I never saw their flags. I have not measured any effect.

Fourth, some readings were made after the opening. Each carries the words "after the opening".

## Appendix A. Notes to Table 1

These are the notes to Table 1 of the paper, kept out of the main text. The table cites notes (a) and (c).

### (a) Subsidiaries, schemes and start dates

Five subsidiaries pass the 80% test; all are small (the largest had total assets of USD 121 million), and one, DarkPulse, sits at 81%. For 42 subsidiary-only candidate events the asset figures needed for the test do not exist (for five, because they are too recent to have a later annual report), and these are set aside. Atlas Financial's note exchange under a Cayman scheme names no liquidator or winding-up and is removed. Involuntary petitions count as starts on the day they are filed, so Luxeyard and China Natural Gas, both involuntary, remain default events. A start date stated in the text is used however old: W.R. Grace is dated at its petition of 2 April 2001, not at its 2014 filing on the plan taking effect (the 2010 window applies to filings, not start dates), and so has no usable annual report.

### (b) The error rate of the labels: the estimate of 2.9% and the bound of 11.5%

The strata $h \in \{\text{routine}, \text{unusual}\}$ have sizes $N_h = 770, 142$ ($N = 912$), random draws $n_h = 59, 15$ and wrong labels $k_h = 2, 0$. The estimator is $\hat p = \sum_h (N_h/N)(k_h/n_h) = 0.8443 \times 2/59 = 2.86\%$. The upper limit is $U(k,n) = B^{-1}(0.95;\, k+1,\, n-k)$, the 0.95 quantile of the Beta$(k+1, n-k)$ distribution (Clopper and Pearson, 1934); $U(2,59) = 10.29\%$ and $U(0,15) = 18.10\%$, so $p \le 0.8443 \times 10.29\% + 0.1557 \times 18.10\% = 11.51\%$. Because $p = \sum_h (N_h/N)\,p_h$, where $p_h$ is stratum $h$'s share of wrong labels, the bound holds whenever $p_h \le U(k_h, n_h)$ in both strata. Each limit fails with probability at most 5%, so by the union (Bonferroni) bound both hold with probability at least 90%. Draws were made without replacement; for these stratum and sample sizes the exact hypergeometric probability that a limit falls below its stratum's true rate is at most 4.4%, so the binomial limits are conservative. The 15 unusual draws were taken in fixed numbers for each kind of label, so treating them as one simple random sample is an approximation. Counting only the one error that changes whether a default event is counted, the estimate is 1.43% and the bound 9.40%. Both errors found have since been corrected; $\hat p$ and its bound are read as estimates for the 838 labels not checked.

### (c) The 31 labels with no date, and the intentions to file

The 31 were re-read against the excerpt used for the first label plus the petition sentences selected from the rest of each 8-K, not each whole filing. Of the six intention-only candidate events, four were re-dated to petitions filed 3 to 42 days later (PG&E, Uni-Pixel, Ecology Coatings and Cyren); two (CSA Holdings and Worthington Energy) show no later petition and are set aside. In 17 of the 31, the filing states a start date that the excerpt-based label lacked. In 16 of them the excerpt was cut before the petition sentence, or Item 1.03 referred to another item of the same filing. The 17th (Diebold) was a slip in a correction made by hand. Crossroads Systems (2017) is one: its Item 1.03 only incorporates Item 1.01 by reference, and the excerpt shows just an exhibit list with a prepackaged Chapter 11 plan dated 13 August 2017; the sentence reporting the petition, filed that same day, appears elsewhere in the filing. The other eight report a proceeding that has started but state no start date in the text read; each is dated at the report date of its 8-K.

### (d) Why missed payments and distressed exchanges matter

Regulators treat a borrower more than 90 days past due, or unlikely to pay, as in default, with a distressed restructuring a sign of the latter (BCBS, 2006, paras 452–453); rating agencies treat a distressed exchange as equivalent to a default (S&P, 2009); academic studies of corporate failure count bankruptcy filings together with performance delistings and default ratings (Campbell et al., 2008).

### (e) One duplicate that can be counted either way

Counting Positron (2016) as a non-event rather than a duplicate gives 25 duplicates and 100 non-events; the default-event count is unchanged.

## Appendix B. Figures

<figure class="fig"><img src="figures/fig-summary.png" alt="Figure B1. Accuracy ratios with 95% intervals (Table 4; test/results.csv, and test/results_rehearsal.csv for the development rows). The dashed line is the 0.745 scored on development rows left out of each fit. The last two rows, the model and Z″ on the 21,098 test rows with a Z″, are printed in no table: Table 5 gives their difference."><figcaption>Figure B1. Accuracy ratios with 95% intervals (Table 4; test/results.csv, and test/results_rehearsal.csv for the development rows). The dashed line is the 0.745 scored on development rows left out of each fit. The last two rows, the model and Z″ on the 21,098 test rows with a Z″, are printed in no table: Table 5 gives their difference.</figcaption></figure>

<figure class="fig"><img src="figures/fig-clock.png" alt="Figure B2. The four differences of Table 5 (test/results.csv). Thick lines are 95% intervals for each difference alone; thin lines are the estimate plus or minus 2.498 standard errors, for four judged together."><figcaption>Figure B2. The four differences of Table 5 (test/results.csv). Thick lines are 95% intervals for each difference alone; thin lines are the estimate plus or minus 2.498 standard errors, for four judged together.</figcaption></figure>

<figure class="fig"><img src="figures/fig-calibration.png" alt="Figure B3. Flagged rows per 1,000, predicted and observed, by calibration band (Table 8; test/calibration.csv), on a log scale."><figcaption>Figure B3. Flagged rows per 1,000, predicted and observed, by calibration band (Table 8; test/calibration.csv), on a log scale.</figcaption></figure>

<figure class="fig"><img src="figures/fig-by-year.png" alt="Figure B4. Flagged rows by observation year, observed and predicted (Table 7; test/by_year.csv)."><figcaption>Figure B4. Flagged rows by observation year, observed and predicted (Table 7; test/by_year.csv).</figcaption></figure>

<figure class="fig"><img src="figures/fig-leases.png" alt="Figure B5. Share carrying an operating lease liability, among sample rows that have a prior-year report, by fiscal year (ratios/leases.csv). It supports the rule of section 4: from fiscal 2019, operating leases enter balance sheets."><figcaption>Figure B5. Share carrying an operating lease liability, among sample rows that have a prior-year report, by fiscal year (ratios/leases.csv). It supports the rule of section 4: from fiscal 2019, operating leases enter balance sheets.</figcaption></figure>

## Appendix C. The model in full

This appendix states the fitted model so that a reader can compute a probability by hand. The fitted values are read from model/coefficients.csv and model/transforms.csv when the paper is built. The calculator in the repository (app/calculator) runs the same steps.

### C.1 The row and the outcome

One row $i$ is one annual report, dated by its filing date $t_i$. The outcome is $y_i = 1$ if a default event of the same registrant has a date $e$ with $0 < e - t_i \le 365$ days, and $y_i = 0$ otherwise.

### C.2 The line items

All figures are in US dollars, as first reported. $L$ is the operating lease liability and $L^c$ is its current part; each is read as zero where the report gives none. The lease step defines three adjusted items:

$$A = \text{total assets} - L, \qquad D = \text{total liabilities} - L, \qquad C = \text{current liabilities} - L^c.$$

The other items are net income $NI$, net income of the previous fiscal year $NI_{-1}$ (from the report for the year that ended 330 to 400 days earlier, as first reported), operating profit $OP$ (pre-tax income plus interest expense where operating profit is not reported), depreciation and amortisation $DA$, interest expense $INT$, borrowings $B$ and current assets $CA$.

Three rules fill an item that a report does not tag directly. Total liabilities are the reported figure; where a report gives none, or gives zero against a derived figure above 1% of total assets, they are total liabilities and equity less total equity, and they then include temporary equity. Borrowings are the combined figure; where a report gives none, they are long-term debt plus short-term borrowings. Net income and equity are the parent's figures, or the group's where the parent's are not reported. A missing item is never read as zero, except the lease liability. The function `line_items` in ratios/build_ratios.py lists the tags behind each item, in the order they are read.

### C.3 The six inputs

$$x_1 = \frac{NI}{A} \qquad \text{return on assets}$$

$$x_2 = \frac{D}{A} \qquad \text{leverage}$$

$$x_3 = \frac{OP + DA}{B + \lvert OP + DA \rvert} \qquad \text{EBITDA to borrowings}$$

$$x_4 = \frac{OP}{INT + \lvert OP \rvert} \qquad \text{interest cover}$$

$$x_5 = \frac{CA - C}{A} \qquad \text{working capital to assets}$$

$$x_6 = \frac{NI - NI_{-1}}{\lvert NI \rvert + \lvert NI_{-1} \rvert} \qquad \text{change in net income}$$

An input is missing where an item it needs is missing or where its denominator is not above zero. $x_3$ and $x_4$ are also missing where borrowings or interest expense is negative. $x_3$, $x_4$ and $x_6$ lie between −1 and 1; Ohlson (1980) bounds the change in net income in the same way. $x_3$ equals +1 or −1 where the report states borrowings of zero, and $x_4$ equals +1 or −1 where it states interest expense of zero. Each input is capped at the 1st and 99th percentiles of the development rows. A cap cannot change a probability, because the transform below depends only on the group a value falls in.

### C.4 The transform

For input $j$, the development rows that have a value are sorted and cut into five groups of equal count, $g = 1, \dots, 5$. The rows with no value form a sixth group, the missing group. Let $n_{jg}$ be the number of rows in group $g$ and $d_{jg}$ the number of those that are flagged. Let $\bar p = 218 / 28{,}093$ be the flagged share of all development rows, and let $m = 200$ be the number of prior rows. Each group's flagged share is pulled towards $\bar p$, and the transform value is its log-odds less the log-odds of $\bar p$:

$$\tilde p_{jg} = \frac{d_{jg} + m \bar p}{n_{jg} + m}, \qquad w_{jg} = \ln \frac{\tilde p_{jg}}{1 - \tilde p_{jg}} - \ln \frac{\bar p}{1 - \bar p}.$$

The transform of a value $x$ of input $j$ is $w_j(x) = w_{jg}$ for the group $g$ that $x$ falls in. The limit between two neighbouring groups lies halfway between the highest development value of the lower group and the lowest development value of the upper group. A value equal to a limit goes to the lower group. A value below the first limit is in group 1, and a value above the fourth is in group 5. A missing value takes the value of the missing group. Table C1 gives the limits, Table C2 the values and Table C3 the counts.

**Table C1. The limits between groups**

| Input | Group 1 ends at | Group 2 ends at | Group 3 ends at | Group 4 ends at |
|---|---:|---:|---:|---:|
| $x_1$ Return on assets | −0.2845 | −0.0222 | 0.0312 | 0.0738 |
| $x_2$ Leverage | 0.2663 | 0.4513 | 0.6144 | 0.8094 |
| $x_3$ EBITDA to borrowings | −0.0400 | 0.1795 | 0.2913 | 0.4954 |
| $x_4$ Interest cover | −0.8839 | 0.4358 | 0.8041 | 0.9333 |
| $x_5$ Working capital to assets | −0.0086 | 0.1071 | 0.2540 | 0.4612 |
| $x_6$ Change in net income | −0.4013 | −0.0659 | 0.0752 | 0.3307 |

*Note. Each limit is the midpoint between the highest development value of one group and the lowest of the next, from model/transforms.csv. A value at or below a limit belongs to the group that ends there.*

**Table C2. The transform value of each group**

| Input | Group 1 | Group 2 | Group 3 | Group 4 | Group 5 | Missing |
|---|---:|---:|---:|---:|---:|---:|
| $x_1$ Return on assets | 1.030 | 0.522 | −1.418 | −2.259 | −2.061 | 0.295 |
| $x_2$ Leverage | −1.775 | −1.051 | −0.930 | −0.089 | 1.187 | −0.515 |
| $x_3$ EBITDA to borrowings | 1.421 | 0.580 | −1.178 | −2.122 | −1.543 | −0.296 |
| $x_4$ Interest cover | 0.832 | 1.127 | −1.265 | −2.974 | −2.476 | −0.342 |
| $x_5$ Working capital to assets | 0.903 | 0.019 | −0.360 | −0.665 | −0.809 | −0.911 |
| $x_6$ Change in net income | 0.560 | −0.011 | −0.426 | −0.232 | −0.268 | 0.041 |

*Note. A positive value marks a group whose flagged share is above that of all development rows, and a negative value one below it.*

**Table C3. Flagged rows and rows in each group, development rows**

| Input | Group 1 | Group 2 | Group 3 | Group 4 | Group 5 | Missing |
|---|---:|---:|---:|---:|---:|---:|
| $x_1$ Return on assets | 118 of 5,379 | 71 of 5,378 | 9 of 5,379 | 3 of 5,378 | 4 of 5,379 | 13 of 1,200 |
| $x_2$ Leverage | 6 of 5,506 | 14 of 5,506 | 16 of 5,505 | 39 of 5,506 | 141 of 5,506 | 2 of 564 |
| $x_3$ EBITDA to borrowings | 84 of 2,527 | 36 of 2,526 | 5 of 2,527 | 1 of 2,526 | 3 of 2,527 | 89 of 15,460 |
| $x_4$ Interest cover | 67 of 3,684 | 90 of 3,684 | 7 of 3,684 | 0 of 3,684 | 1 of 3,684 | 53 of 9,673 |
| $x_5$ Working capital to assets | 105 of 5,432 | 43 of 5,432 | 29 of 5,432 | 21 of 5,432 | 18 of 5,432 | 2 of 933 |
| $x_6$ Change in net income | 61 of 4,433 | 34 of 4,432 | 22 of 4,433 | 27 of 4,432 | 26 of 4,433 | 48 of 5,930 |

*Note. The five groups of an input are equal in count among the rows that have a value. EBITDA to borrowings needs operating profit, depreciation and amortisation, and borrowings. 15,460 of the 28,093 development rows have no value for it, because one of the three is missing or borrowings are negative.*

### C.5 The logit

The probability that row $i$ is flagged is a logit in the six transforms:

$$\Pr(y_i = 1) = \frac{1}{1 + e^{-s_i}}, \qquad s_i = \beta_0 + \sum_{j=1}^{6} \beta_j w_j(x_{ij}).$$

The coefficients are estimated by maximum likelihood on the 28,093 development rows, with standard errors clustered by registrant (Table 3). With $w_j$ short for $w_j(x_j)$, the fitted score is

$$s = -4.955 + 0.542 w_1 + 0.669 w_2 + 0.448 w_3 + 0.449 w_4 + 0.169 w_5 + 0.261 w_6.$$

The score can take a limited number of values, because each input has six groups. The lowest probability the fitted model can return is 0.05 per 1,000 and the highest is 103 per 1,000.

### C.6 The benchmark

The benchmark is Altman's Z″ with its published coefficients (Altman, 2000), computed on the same lease-adjusted items:

$$Z'' = 6.56 X_1 + 3.26 X_2 + 6.72 X_3 + 1.05 X_4,$$

$$X_1 = \frac{CA - C}{A}, \qquad X_2 = \frac{RE}{A}, \qquad X_3 = \frac{OP}{A}, \qquad X_4 = \frac{EQ}{D},$$

where $RE$ is retained earnings and $EQ$ is book equity. A higher Z″ means lower risk, so rows are ranked by $-Z''$. A row has no Z″ where an item is missing or where $A$ or $D$ is not above zero.

### C.7 The test statistics

The accuracy ratio is $AR = 2 AUC - 1$. $AUC$ is the probability that a flagged row has a higher score than a row that is not flagged, with a tie counted as one half. The level is the number of flagged test rows over the number predicted, $\sum_i y_i / \sum_i \hat p_i$, where $\hat p_i$ is the fitted probability of row $i$. The calibration slope is $b$ in a logit of the test flags on the model's score:

$$\Pr(y_i = 1) = \frac{1}{1 + e^{-(a + b s_i)}}.$$

Probabilities that are right give $a = 0$ and $b = 1$. A slope below 1 means that the scores are spread too widely: the model predicts too many defaults where it sees high risk, too few where it sees low risk, or both. Unless stated otherwise, an interval is a 95% percentile interval from 2,000 resamples of registrants. Each resample draws registrants with replacement, and a registrant that is drawn brings all of its rows. The intervals for several comparisons judged together (Table 5) are the estimate plus or minus a multiple of the bootstrap standard error.

## Appendix D. Future research

Each step below starts from a result or a limit of the paper, or from something the model lacks. Each would be tested as the paper's model was: under a written plan, fixed before one opening of rows the model has not seen.

### D.1 The steps

**Table D1. Thirteen steps, and what motivates each**

| Step | Change | What motivates it | New data |
|---|---|---|---|
| 1 | **Smooth transforms.** Replace the five groups of each input with a smooth, monotone curve of the flagged share against the input, and keep the caps at the 1st and 99th percentiles. | Ten of the thirty groups hold fewer than ten flagged rows, and the standard errors treat each transform as known. | None |
| 2 | **A separate calibration map.** After the regression on the transforms, map the score to a probability in a second step, estimated on years the fit did not use and anchored to a stated long-run default rate. Report a probit link beside the logit. | The calibration slope is 0.793, and bands 1 to 8 hold 62 flagged rows against 39.6 predicted. | None |
| 3 | **More families of ratios.** Add size, sales growth, cash to assets and an activity ratio. | Six inputs were chosen once, and two coefficients are within 1.4 standard errors of zero. | None: the tags are in the panel |
| 4 | **A credit-cycle term.** Add a market-based factor by sector, such as an index of credit spreads, to the score from the statements. | The yearly counts vary about as much around the model's predictions (a dispersion of 13.3) as around a flat rate (12.2). | Public spread indices |
| 5 | **A wider definition of default.** Add missed payments and distressed exchanges, from Form 8-K Items 2.04 and 1.01 and from the text of annual reports. Treat late-filing notices and deregistration as outcomes of their own. | Missed payments and distressed exchanges are absent, and 7,270 of 13,929 registrants stopped filing with no default event. | More filings, labelled against the same codebook and audited in the same way |
| 6 | **Registrants with no development row.** Model them as a segment, with transforms of their own or with age and size as inputs. | The accuracy ratio is 0.51 for registrants with no development row, against 0.71 for the rest. | None |
| 7 | **Quarterly reports.** Score the latest quarterly report where no annual report is recent enough. | 235 of 787 default events have no annual report in the 365 days before. | Quarterly statement data |
| 8 | **Intervals that do not hold the years fixed.** Test on several windows with a rolling origin, resample years as well as registrants, and give a paired interval for the fall from development to test. | Every interval holds the six years fixed, and no paired interval joins the two samples. | None |
| 9 | **The clock and the lease step, tested in full.** Compare the as-of clock with a fixed lag of some months after the year end, and re-fit the model with and without the lease step. | The clock test covers only the naive clock, which dates a report by its fiscal year end, and the lease step was tested only on the benchmark. | None |
| 10 | **A term structure.** Give a cumulative probability to five years, from a discrete-time hazard on registrant-years (Shumway, 2001). | The model has one horizon, 365 days. | None |
| 11 | **A market-based score for listed firms.** Compute a distance to default from equity prices (Merton, 1974), and test what it adds to the score from the statements. | The model uses no market prices. | Daily equity prices |
| 12 | **A challenger.** Fit a gradient-boosted model with monotone constraints on the same inputs, under the same plan. | A weighted sum of six transforms may leave ranking power unused. | None |
| 13 | **Private firms.** Test the model on a lender's own borrowers. | The rows are SEC registrants, and a lender's borrowers are mostly private firms. | A lender's or a vendor's data |

### D.2 The order

I will start with steps 1 and 2. They use the same data, and they address the one test this model failed. They also give the model the form that is common in commercial default models for private firms: a transform of each ratio, a regression on the transforms, and a separate map from the score to a probability.

I will test the result on a later window: the annual reports filed from 20 November 2025, once each has 365 days of outcomes and a new plan is written. That window is not untouched. The panel already holds 5,475 of its reports, and 18 of them are already flagged (the first two lines of Table 2). The scripts in the repository have scored none of them.

Step 8 comes next, because every later comparison needs an interval that does not hold the years fixed. Steps 4 and 5 address two gaps that this paper states and does not close: the credit cycle and the definition of default. Steps 4, 11 and 13 need data from outside the filings.

### D.3 What I will not do

A higher accuracy ratio on the development rows is not a reason to add an input. Every addition goes through a written plan and one opening.

I will not replace the transform and the regression with a model in which the effect of one input cannot be separated from the others. A challenger of that kind is useful as a check (step 12). The main model should stay one in which the effect of each input can be read from a table.

### D.4 From the research to a tool

The repository's `app/` folder holds a first version of a tool. A calculator runs the fitted model in a browser. A package fetches a registrant's latest annual figures from the SEC and scores them. A text reader looks in the annual report for what ratios cannot show, such as doubt about the going concern, a covenant waiver or a missed payment, and it keeps a finding only if the finding quotes the filing word for word. The fetch and the text reader have so far been run only against stand-in data, and `app/README.md` lists what is untested.

Three directions follow from it. The first is to score a private firm from its statements: the figures are read into the model's line items, each with the page it came from, and a person confirms them before the model scores. The second is to watch a list of firms and score each again when a new report arrives, with the change explained input by input. The third is to keep the list of default events current and to widen it as in step 5, because every figure in this paper depends on that list.

One rule holds in all of them. The probability comes from the fitted model alone: what the text reader finds is reported beside the probability and never changes it.

## References

Altman, E.I. (2000). Predicting financial distress of companies: revisiting the Z-score and ZETA models. Working paper, Stern School of Business, New York University.

Basel Committee on Banking Supervision [BCBS] (2006). *International Convergence of Capital Measurement and Capital Standards: A Revised Framework, Comprehensive Version.* Basel: Bank for International Settlements, June, paragraphs 452–453. https://www.bis.org/publ/bcbs128.pdf

Campbell, J.Y., Hilscher, J. and Szilagyi, J. (2008). In search of distress risk. *Journal of Finance*, 63(6), 2899–2939. https://doi.org/10.1111/j.1540-6261.2008.01416.x

Clopper, C.J. and Pearson, E.S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika*, 26(4), 404–413. https://doi.org/10.1093/biomet/26.4.404

Merton, R.C. (1974). On the pricing of corporate debt: the risk structure of interest rates. *Journal of Finance*, 29(2), 449–470.

Ohlson, J.A. (1980). Financial ratios and the probabilistic prediction of bankruptcy. *Journal of Accounting Research*, 18(1), 109–131.

S&P Global Ratings [S&P] (2009). General criteria: Rating implications of exchange offers and similar restructurings, update. 12 May 2009 (archived). https://spratings.spglobal.com/ratings/en/regulatory/article/-/view/sourceId/5402557

Shumway, T. (2001). Forecasting bankruptcy more accurately: a simple hazard model. *Journal of Business*, 74(1), 101–124.
