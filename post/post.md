# How much of a default model's accuracy survives six years it never saw

## The question

How much of a 12-month default model's accuracy survives three tests: the definition of default, the clock, and time? Using only public SEC filings, I built a list of default events, a sample of annual reports as a lender would have held them, and a logit on six inputs. I then scored the model once on six later years, under a plan fixed in advance. Accuracy is measured by the **accuracy ratio**: 0 for a ranking with no information, 1 for one that puts every flagged row (a report followed by a default event within 365 days) above every other. My claim: On six later years it never saw, the model's accuracy ratio is 0.65 (0.61 to 0.70), wholly below the 0.745 it scored on left-out rows of the years it was built on. The main limit: this is one six-year period with 219 flagged rows, and no paired interval joins the two samples, so the size of the fall is less certain than its direction.

## What counts as a default here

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

## The sample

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

## Three ways a ratio lies

A ratio can mislead through its sign, a change of accounting rule, or a missing value.

**Sign.** Equity is at or below zero in 6,690 of 54,810 rows (12.2%). There, a loss divided by negative equity gives a positive return on equity, so return on equity is not an input. An indicator for equity at or below zero was tried, and my rule dropped it (see "The model"). The four cells of equity sign by net-income sign hold 51,738 of the 54,810 rows; 3,072 rows have equity or net income missing.

**Rule.** From fiscal 2019, operating leases enter balance sheets. To keep one rule across all years, total assets, liabilities and current liabilities exclude operating lease liabilities, so leverage and working capital do too.

**Missing.** 23,385 of the 54,810 rows carry no borrowings figure, yet 13,849 of those (59.2%) carry an interest tag. A missing value is therefore not a zero, and each input's missing rows form a group of their own. Interest cover is missing in 2,488 of 3,522 rows of 2025 (70.6%), against 33% (2013) to 42% (2024) over 2012 to 2024. I have not confirmed why.

## The model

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

## Does it work on years it never saw?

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

## What this does not show

**Where the fall sits.** After the opening I noticed that the fall from 0.745 sits with registrants that have no development row: 6,645 of 23,027 test rows (29%), scoring 0.51 against 0.71. The cut was fixed in advance; its link to the fall was not, and no paired interval joins the two samples. Their share of each year's rows rose from 13% in 2020 to 37% in 2025. Treat the fall as one period's figure, and do not assume a first-time borrower is ranked as well as a known one.

**Defaults with no row.** 235 of 787 default events (30%) have no annual report in the 365 days before, so have no score. No model built on these annual reports can reach more than 552 of 787 (70.1%); their effect on the accuracy ratio cannot be sized from my files. Do not read a good score as the absence of risk.

**The definition.** A label is wrong in an estimated 2.9% of cases (bound 11.5%), and missed payments and distressed exchanges are absent. The effect on accuracy was not measured: read every accuracy ratio as accuracy against this list.

**Return on assets.** It is missing in 1,200 of 28,093 development rows (4.3%), because the panel reads two net-income tags only. Those rows, 13 flagged, are scored through a missing group (value +0.295) with a rate of 10.8 per 1,000, against 7.8 overall. That rate reflects which firms the data source misses, not their returns. A lender whose borrowers use other tags should recompute the ratio first.

**Year to year.** After the opening I noticed that the six yearly counts vary about as much around the model's predictions (a dispersion of 13.3) as around a flat rate (12.2). The level held in total, but the predictions do not narrow the yearly swing. Use the model to rank firms within a year, not to forecast a year's count.

**Fixed years.** Every interval resamples registrants and holds the six years fixed, for the ranking as well as the level, so it omits the luck of which years came. Its size is not measured. Read each interval as too narrow for another period.

**Interest cover in 2025.** It is missing in 70.6% of the 3,522 rows of 2025, against 33% to 42% before, and those rows are scored through a missing group learned on development rows. Discount 2025, also a part year.

**Whose firms.** The rows are SEC registrants; a lender's borrowers are mostly private firms, untested here. Test the model on your own book first.

**Standard errors.** They treat each transform table as known, and ten of thirty groups hold fewer than ten flagged rows; the size is not measured. Treat each printed standard error as probably too small.

## Method and code

The repository's scripts rebuild every table, at the tagged commit named in its README, and a checking script traces every number in sections 1 to 8 to an output file, a formula, a setting or a hand count. Appendix C states the model with every fitted value, and Appendix D sets out further research.

The test departed in four ways from the plan, or from the rule that no test flag is read before the opening.

First, on 28 November 2026, two days before the plan was fixed, a reference version of the pipeline, kept to check my scripts against, was run on the test rows and read their flags. I had seen none of its results when I fixed the plan. But the notes and checks I worked from after that date were prepared with those results available, and I cannot prove that nothing carried over. "Once" is true of my test script, not of the whole project.

Second, the run contradicted one pre-written sentence, on the width of the 2021 interval. The sentence was changed after the run. The plan's original reads: "The intervals by year are wide (2021 has 5 flagged rows, and its interval spans about half the scale), so I read no trend into them."

Third, I saw the ratios of three test rows before the split was fixed. I never saw their flags. I have not measured any effect.

Fourth, some readings were made after the opening. Each carries the words "after the opening".
