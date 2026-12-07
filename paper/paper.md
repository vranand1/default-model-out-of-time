# How much of a default model's accuracy survives six years it never saw

*An out-of-time test of a 12-month default model built from public SEC filings*

Vivek Raj Anand

December 2026

**Abstract.** A validator whose default model ranks later borrowers worse must decide whether to re-estimate it. A logit on six accounting ratios, fitted to SEC registrants' annual reports filed in 2012–2018, has a cross-validated accuracy ratio of 0.745; on reports filed in 2020–2025, 0.654. The decline for this fit over these years is 0.090 (95% interval 0.028 to 0.153), but an interval that also resamples years includes zero. Refitting the logit on the later years changes the weights, chiefly on interest cover, but raises the accuracy ratio by only 0.003. Ranking is weakest among registrants absent from the estimation years (0.512 against 0.713); continuing registrants decline by a similar, imprecisely estimated amount. Covariate shift predicts little of the decline. Before concluding that a model has aged, a validator should ask whether a refit ranks later years better. These results are post hoc; the decline's interval does not survive a familywise adjustment.

**Keywords:** probability of default; out-of-time validation; holdout evaluation; look-ahead bias; accuracy ratio; calibration slope; model validation

**JEL classification:** G33; G32; G21; C52; C53; M41

**Code and data:** https://github.com/vranand1/default-model-out-of-time

## 1. Introduction

A lender that scores borrowers with a default model fitted on past years relies on the model to rank the borrowers of the years that follow, and a bank must also validate the internal ratings behind its regulatory capital (Basel Committee on Banking Supervision [BCBS], 2005). The value of a score in lending rises with its power to rank (Stein, 2005; Blöchlinger and Leippold, 2006). When a model ranks the borrowers of later years less well than its validation suggested, the validator must decide whether to re-estimate it. That decision turns on a question that a single out-of-time accuracy figure cannot answer: would a fit on the later years rank their borrowers better? This paper answers the question for one default model, a logit on six accounting ratios.

The unit of observation, a *firm-year*, is an annual report of an SEC registrant, dated at its filing. Its outcome is a bankruptcy, receivership or assignment for the benefit of creditors that the registrant reports to the SEC within the next 365 days, from a list of 787 such events coded under a written codebook (Internet Appendix IA.A). The model was fitted to the firm-years filed from 2012 to 2018, the *development firm-years*, and scored in a planned *holdout evaluation* on those filed from 2020 to 2025, the *holdout firm-years*. I measure accuracy by the accuracy ratio, twice the area under the ROC curve minus one; on the development years it is measured by cross-validation over registrants.

The first finding is that the model ranks the holdout firm-years less well. On the six later years the model's accuracy ratio is 0.654, below 0.745, the accuracy ratio of its cross-validated scores on the years it was built on. Paired over registrants, the decline in accuracy is 0.090. Its *conditional interval* holds the fit and the years fixed. That interval excludes zero one at a time, but not after Holm's adjustment over the 106 post hoc intervals and tests that the paper reports (Section 7.1). The *unconditional interval* also resamples years and refits the model, so it targets the decline to expect from the fitting procedure; with seven development and six holdout years it is wide and includes zero. The data therefore point to a decline of this fit over these years, though not robustly to a familywise adjustment, and they do not show that the fitting procedure declines in expectation.

The second finding is that re-estimating the same specification would not have recovered the loss. Fits of the same form made on the holdout firm-years, cross-validated over their registrants, rank those firm-years almost exactly as well as the 2012–2018 fit does: the *re-estimation gain* is 0.003, with an interval that includes zero. Nearly all of the decline is therefore the *population term*: scored by fits of its own, the later population is harder to rank against this outcome list. A refit does change the weights, chiefly through a smaller weight on interest cover, and it calibrates the later years themselves, but its score orders those years almost as the original score does (Section 7.6). Estimating the transforms on the same default flags as the logit explains little of the change in the weight on interest cover, although it inflates the weight on the change in net income.

The third finding is that the shortfall is concentrated among new registrants, those with no development firm-year (Section 3.2), though not confined to them. The model's accuracy ratio is 0.512 among new registrants against 0.713 among continuing registrants. Registrants that entered through a special-purpose acquisition company, flagged post hoc, account for about a quarter of that difference as a point estimate (Section 7.2). Continuing registrants also decline from their own development baseline, by a similar but imprecisely estimated amount.

Other explanations account for little. Measured covariate shift predicts almost none of the pooled decline (Section 7.3), and an incomplete list of later defaults would explain it only if it missed far more defaults than the development list (Section 7.4). The decline does depend on the event measured, because counting the debt accelerations of registrants that stop filing as defaults shrinks it to an amount whose interval includes zero (Section 8). A secondary, planned comparison finds that dating each report at its fiscal year end, as many studies do, flatters the evaluation slightly (Section 6.5).

The paper's contribution is to split an out-of-time decline in accuracy into what a refit would recover and what it would not. Bankruptcy models lose accuracy after their estimation periods (Mensah, 1984; Grice and Ingram, 2001), and the predictive power of accounting ratios over time is debated (Beaver, McNichols and Rhie, 2005; Beaver, Correia and McNichols, 2012). Those studies report one accuracy figure per period. One figure cannot say whether the later years are harder to rank or the fit's weights are outdated, and only the second calls for re-estimation. This paper separates the two by refitting the same specification on the later years, and it bounds the direction of each term's bias. It also estimates, from development outcomes alone, how much of the decline a shift in measured covariates predicts, after Cai, Namkoong and Yadlowsky (2026), and it bounds how much an incomplete outcome list could explain. Finally, it separates the decline of the fit in hand from the expected decline of the fitting procedure, the analogues of the conditional and the average prediction error of Bates, Hastie and Tibshirani (2024); one pair of periods measures the first far more precisely than the second. For a validator the implication is to ask whether a refit ranks the later firm-years better before concluding that a model's weights are outdated, and to check how much of the scored population the fit's years cover.

The outcome list comes from SEC current reports, coded by one reader who re-checked 74 labels drawn at random, and is joined to a panel of annual reports dated at filing. The code, the output files, the plan and the log of the holdout evaluation are public. The analyses were fixed in a written plan before the holdout evaluation, the device by which a pre-analysis plan limits the choices made after outcomes are seen (Olken, 2015; Harvey, 2017). The plan was not blind to the holdout outcomes, however, because an early run of an earlier version of the pipeline had computed its statistics on the holdout firm-years.[^plan] The planned results are those that the notes to the tables of Section 6 mark as planned. Every other result, including the conditional interval of the decline, the decomposition and all of Section 7, was chosen with the evaluation's results known and is post hoc. Internet Appendix IA.B sets out the plan and the departures from it.

[^plan]: The plan is dated 30 November 2026, and the early run was made on 28 November 2026. The test script read the holdout default flags once; later scripts read them again for the post hoc analyses, and no rule fixed in advance said which analyses would do so. The plan was made public with the code on 5 December 2026, after the evaluation. Its decision rules, given in Internet Appendix IA.B, do not make the results confirmatory.

Sections 2 to 5 give the literature, the data, the model and the design. Section 6 reports the results, including the planned comparison of two datings (Section 6.5). Section 7 examines the sources of the decline, and Sections 8 and 9 give the limitations and the conclusion. Appendix A lists the symbols.

## 2. Related literature

Four strands of work bear on the design. The first supplies the model and benchmarks. Beaver (1966), Altman (1968) and Ohlson (1980) showed that accounting ratios predict failure. Zmijewski (1984) showed that samples which overweight failures, or require complete data, bias the estimates; the sample here is every eligible filer, and Section 8 counts the defaults the data filters drop. Shumway (2001) showed that a logit on every firm-year is a discrete-time hazard model, as the logit here is. The published benchmark is the Z″ score of Altman (2000), and the re-estimated ones take the forms of Ohlson (1980) and the accounting variables of Campbell, Hilscher and Szilagyi (2008). There is no market variable, because the model is meant for borrowers without traded equity (Altman and Sabato, 2007), and the transform is that of credit scorecards (Siddiqi, 2006).

The second concerns validation and time. Engelmann, Hayden and Tasche (2003), BCBS (2005) and Tasche (2008) set out how discrimination and calibration are measured; Stein (2007) recommends scoring on data separated from the fit in time. Mensah (1984), Begley, Ming and Watts (1996) and Grice and Ingram (2001) found that bankruptcy models degrade after their estimation periods. Beaver, McNichols and Rhie (2005) found a slight decline in the ratios' predictive power, offset by market variables, and Beaver, Correia and McNichols (2012) found that it declined with changes in financial reporting. Those studies report one accuracy figure per period, and Chava and Jarrow (2004), Hillegeist et al. (2004) and Bharath and Shumway (2008) compare models within one period. By contrast, this paper splits one fit's change between periods. Calibration follows Van Calster et al. (2019) and Steyerberg (2019), with bands in the grouped form of Hosmer and Lemeshow (1980); inference on accuracy ratios follows Hanley and McNeil (1982) and DeLong, DeLong and Clarke-Pearson (1988). Defaults cluster beyond what firm-level covariates explain (Das et al., 2007; Duffie et al., 2009), which is why the years are resampled as well as the registrants. On dating, the convention of Fama and French (1992), followed by Shumway (2001) and Campbell, Hilscher and Szilagyi (2008), lags accounting data by several months. Alford, Jones and Zmijewski (1994) show that filing delays differ across firms, and Du, Vasarhelyi and Zheng (2013) document errors in early XBRL filings, the source of every figure here.

The third is the econometrics of evaluating forecasts and fitted models out of sample, where Diebold and Mariano (1995) and Clark and McCracken (2013) set out tests of equal predictive accuracy. West (1996) evaluates a model at its population parameters, whose estimation adds variance to an out-of-sample comparison. Giacomini and White (2006) evaluate a forecasting method, model and estimation together, so their target includes the noise of estimating the model. Bates, Hastie and Tibshirani (2024) separate the error of the model fitted on the data in hand, $\mathrm{Err}_{XY}$, from its average over training samples, $\mathrm{Err}$, and show that cross-validation tracks the second more closely than the first. Section 5.1 maps these targets to the estimands here. None of these frameworks splits a decline into parts.

The fourth concerns why a classifier's accuracy changes between populations. Under covariate shift, accuracy on a new population can be estimated on the old one by weighting each observation by the density ratio of the two (Shimodaira, 2000; Sugiyama, Krauledat and Müller, 2007). The ratio can be estimated by a classifier of the population (Bickel, Brückner and Scheffer, 2009). Cai, Namkoong and Yadlowsky (2026) split a rise in expected loss into harder examples the training data contain, a changed relation between inputs and outcome, and examples rare in training. Section 7.3 estimates the analogue of the first for the accuracy ratio. Hand (2006) argues that the population a classifier scores drifts from the one it was built on. Menon et al. (2015) show that the area under the curve against corrupted labels is an affine function of the clean one; Section 7.4 states the corresponding relation for a list of incomplete recall.

## 3. Data

All data come from filings with the SEC. The default events come from current reports (Form 8-K) carrying Item 1.03, found by the EDGAR full-text search on 19 November 2026. The financial statements are the XBRL figures of annual reports (Form 10-K), read from data.sec.gov the next day, each as first reported.

### 3.1 Default events

A *candidate event* is a group of a registrant's current reports that carry Item 1.03 (Bankruptcy or Receivership), taken as one event where consecutive reports lie at most 730 days apart. A default event is a candidate event that I accept, under a written codebook kept in the repository, as a bankruptcy, a receivership or an assignment for the benefit of creditors.

Of 912 candidate events, 99 (11%) are not default events, and 26 report a proceeding already counted, which leaves 787 distinct default events (Table 1). Another 181, all dated June 2021 or earlier, were never read; their registrants have no firm-year in the panel, so they cannot mislabel one.

One reader, the author, coded every label and later re-checked 74 labels drawn at random. No second reader coded them, so the re-check measures one reader's consistency with the codebook. The estimated label error rate is 2.9%, with an upper bound of 11.5% at a confidence of at least 90% (Internet Appendix IA.A). It says nothing of recall, the share of true defaults the list contains (Section 8).

**Table 1. From candidate events to default events**

| Step | Change | Count |
|---|---:|---:|
| *Panel A. Running total of candidate events* |  |  |
| Candidate events read, 2010 to November 2026 |  | 912 |
| Registrant is not the debtor in the first filing | −115 | 797 |
| Registrant is the debtor only in a later filing | +14 | 811 |
| Debtor is a subsidiary, and the registrant's total assets fell by at least 80%, a threshold fixed in advance (Internet Appendix IA.A) | +5 | 816 |
| Creditor-voted scheme with no insolvency proceeding (Internet Appendix IA.A) | −1 | 815 |
| Intention to file, no petition followed (Internet Appendix IA.A) | −2 | 813 |
| Same proceeding reported by two candidate events (Internet Appendix IA.A) | −26 | 787 |
| **Default events** |  | **787** |
| *Panel B. Memorandum items, not part of the running total* |  |  |
| Default events with an annual report filed in the 365 days before the event date |  | 552 of 787 |
| Candidate events that are not default events: no filing shows a qualifying debtor (912 − 797 − 14 − 5) |  | 96 |
| Candidate events that are not default events: removed in Panel A (one scheme, two intentions) |  | 3 |
| Candidate events that are not default events, in total |  | 99 of 912 |
| Of these, set aside: subsidiary-only events whose size cannot be tested (42) and intentions never followed by a petition (2) |  | 44 of 99 |
| Candidate events not read, all dated 2010 to June 2021: no machine-readable total assets, no firm-year in the panel |  | 181 |

*Note. Filings from 2010 to November 2026; current reports more than 730 days apart start a new candidate event. In Panel A the last column is the running total after each change. In Panel B it is a count of the subset named; the first line counts default events, the others candidate events, the last of them outside the 912 read. The row for the five subsidiary events states the size of the drop in total assets, not its cause.*

### 3.2 The sample

One firm-year is one registrant's annual report, with its figures as first reported and observed on its filing date. A registrant is identified by its Central Index Key (CIK), the number the SEC assigns to each filer. Let $t_i$ be the filing date of firm-year $i$ and $\Omega_i$ the set of dates of the default events of its registrant. The outcome is

$$y_i = \mathbf{1}\{\exists\, \omega \in \Omega_i : 0 < \omega - t_i \le 365 \text{ days}\}. \tag{1}$$

Firm-years filed 0 to 730 days after the registrant's own default event are removed, because the firm is then in or just out of a proceeding; later ones are kept. The *observation year* of a firm-year is the calendar year of its filing date.

The development firm-years are the observation years 2012–2018: 28,093 firm-years, 218 of them default firm-years (7.8 per 1,000). The holdout firm-years are the years 2020–2025: 23,027 firm-years from 5,250 registrants, 219 of them default firm-years (9.5 per 1,000). The year 2019 is left out, so that no default event can flag firm-years on both sides. The split is in time only: 3,267 of the 5,250 holdout registrants (62.2%), with 16,382 of the 23,027 holdout firm-years (71.1%), also have development firm-years. I call them *continuing registrants*, and the other 1,983, with no development firm-year, *new registrants*. The sample excludes financial firms (industry codes 6000–6799) and firm-years with no industry code, with total assets below USD 1 million or without a full-year income statement (Table IA.A1). Two of its rules condition on information dated after the filing, removing 59 firm-years near an event the codebook cannot resolve (Table IA.A1).

Of the 787 default events, 552 flag a firm-year of the panel; the other 235 (30%) have no annual report in the 365 days before. Of the panel's 13,929 registrants (the panel includes 2019, financial firms and filtered firm-years; Table IA.A1), 7,270 (52.2%) have no default event and filed their last annual report on or before 31 May 2024, at least 902 days before the filings were read. The filings do not say whether each was acquired, went private or failed. Any that failed without an Item 1.03 report is a default the list misses, so the list's recall, not its label accuracy, is the open question.

**Table 2. Summary statistics of the two periods**

| Measure | Development, 2012–2018 | Holdout, 2020–2025 |
|---|---:|---:|
| *Panel A. Composition* |  |  |
| Firm-years | 28,093 | 23,027 |
| Registrants | 6,262 | 5,250 |
| Default firm-years (per 1,000) | 218 (7.8) | 219 (9.5) |
| Firm-years of new registrants (%) | 0.0 | 28.9 |
| New registrants (%) | 0.0 | 37.8 |
| Median total assets minus lease liability (USD million) | 343 | 493 |
| In the smallest development fifth of assets (%) | 20.0 | 15.3 |
| CIK vintage by 2011 (%) | 92.2 | 64.7 |
| CIK vintage 2012–2014 (%) | 6.0 | 8.6 |
| CIK vintage 2015–2018 (%) | 1.8 | 13.2 |
| CIK vintage 2019 or later (%) | 0.0 | 13.5 |
| Registrant age 0 to 2 years (%) | 4.4 | 6.2 |
| Registrant age 3 to 5 years (%) | 9.6 | 12.5 |
| Registrant age 6 to 10 years (%) | 18.0 | 15.6 |
| Registrant age 11 years or more (%) | 68.1 | 65.7 |
| Manufacturing (%) | 47.0 | 52.0 |
| Services (%) | 20.8 | 22.5 |
| Transport and utilities (%) | 10.8 | 8.9 |
| Mining (%) | 9.0 | 5.6 |
| Other industry divisions (%) | 12.4 | 11.0 |
| *Panel B. The six inputs: median* |  |  |
| $x_1$ Return on assets | 0.012 | −0.016 |
| $x_2$ Leverage | 0.534 | 0.508 |
| $x_3$ EBITDA to borrowings | 0.228 | 0.186 |
| $x_4$ Interest cover | 0.699 | 0.438 |
| $x_5$ Working capital to assets | 0.176 | 0.207 |
| $x_6$ Change in net income | 0.012 | 0.002 |
| *Panel C. The six inputs: share missing (%)* |  |  |
| $x_1$ Return on assets | 4.3 | 0.7 |
| $x_2$ Leverage | 2.0 | 0.8 |
| $x_3$ EBITDA to borrowings | 55.0 | 54.3 |
| $x_4$ Interest cover | 34.4 | 43.5 |
| $x_5$ Working capital to assets | 3.3 | 2.4 |
| $x_6$ Change in net income | 21.1 | 8.4 |

*Note. Panels B and C use no outcome. Panel A: the default firm-years are those of Section 3.2, with their rate per 1,000 firm-years in parentheses; the share of firm-years from new registrants is 6,645 of 23,027, and the share of registrants 1,983 of 5,250; new registrants have no development firm-year, so their development shares are zero by definition. The CIK vintage is the first year by whose end a CIK at least as high had submitted a filing to the SEC, read from the accession numbers of the filings collected (Section 7.2); registrant age is the observation year minus the CIK vintage. Industry divisions follow the SIC code; the last row of Panel A pools retail, wholesale and the rest. Panels B and C: the inputs of equation (3), capped at the 1st and 99th percentiles of the development firm-years; medians are over the firm-years that have a value. The inputs are ratios and have no unit. Table IA.A2 gives further moments of the inputs on the development firm-years.*

### 3.3 Variable construction

All figures are in U.S. dollars, as first reported; Table A1 in Appendix A defines each item. Let $\mathrm{OL}$ be the operating lease liability and $\mathrm{OL}_{\mathrm{cur}}$ its current part, each read as zero where a report gives none. Three balance-sheet items are adjusted for leases:

$$A = \text{total assets} - \mathrm{OL}, \qquad \mathrm{TL} = \text{total liabilities} - \mathrm{OL}, \qquad \mathrm{CL} = \text{current liabilities} - \mathrm{OL}_{\mathrm{cur}}. \tag{2}$$

Let $\mathrm{NI}$ be net income, $\mathrm{NI}_{-1}$ net income of the previous fiscal year as first reported, $\mathrm{OP}$ operating profit, $\mathrm{DA}$ depreciation and amortization, $\mathrm{INT}$ interest expense, $\mathrm{BOR}$ borrowings and $\mathrm{CA}$ current assets. The six inputs are

$$\begin{aligned} x_1 &= \frac{\mathrm{NI}}{A}, & x_2 &= \frac{\mathrm{TL}}{A}, & x_3 &= \frac{\mathrm{OP} + \mathrm{DA}}{\mathrm{BOR} + \lvert \mathrm{OP} + \mathrm{DA} \rvert}, \\[6pt] x_4 &= \frac{\mathrm{OP}}{\mathrm{INT} + \lvert \mathrm{OP} \rvert}, & x_5 &= \frac{\mathrm{CA} - \mathrm{CL}}{A}, & x_6 &= \frac{\mathrm{NI} - \mathrm{NI}_{-1}}{\lvert \mathrm{NI} \rvert + \lvert \mathrm{NI}_{-1} \rvert}. \end{aligned} \tag{3}$$

They are return on assets, leverage, EBITDA to borrowings, interest cover, working capital to assets and the change in net income; $x_3$, $x_4$ and $x_6$ lie between −1 and 1 by construction, as in Ohlson (1980). An input is missing where an item it needs is missing or its denominator is not above zero (Appendix A.2).

Three properties of accounting ratios shaped equation (3). First, a ratio must keep the meaning of its sign. Equity is at or below zero in 12.2% of the sample's firm-years, where a loss over negative equity gives a positive return on equity, so return on equity is not an input. Second, an accounting rule changed within the sample. From fiscal 2019 operating leases enter balance sheets (FASB, 2016), and the share of firm-years carrying a lease liability rose from almost none to nearly three quarters, so equation (2) takes the leases out in every year. Third, a missing item is not a zero. Most firm-years with no borrowings figure still carry an interest tag, so firm-years with an input missing form a group of their own (Section 4.1).

One break in tagging lies inside the holdout years. Interest cover is missing in 70.6% of the firm-years of 2025, against at most 42.2% in any earlier year. The share of firm-years carrying any of the three interest-expense tags that the panel reads about halved from 2024 to 2025. The likely cause, which the panel cannot confirm because it stores only the tags it reads (Internet Appendix IA.C), is a move to the new interest-expense tags of the 2024 taxonomy (FASB, 2024; XBRL US, 2024). Tagging differs before 2025 too: interest paid reported without interest expense is several times as common in the earlier holdout years as in the development years (Section 7.6).

Table 2 compares the two periods. The holdout firm-years come from larger registrants, and from registrants of more recent vintage. The CIK dates from 2015 or later for about a quarter of them, against under 2% of development firm-years. Interest cover is missing more often in the holdout years, and the median return on assets is negative there.

## 4. Model

### 4.1 The weight-of-evidence transform

Each input enters through a *weight-of-evidence (WoE) transform* that replaces its value with the default risk of similar development firm-years. For input $j$, the development firm-years that have a value are sorted and cut into five groups of equal count, $m = 1, \dots, 5$; those with no value form a sixth group. Let $n_{jm}$ be the number of development firm-years in group $m$ and $n^{1}_{jm}$ the number of default firm-years among them. Let $\bar p$ be the share of default firm-years among all development firm-years, 218 of 28,093, and let $\nu = 200$. The default share of each group is estimated as

$$\tilde p_{jm} = \frac{n^{1}_{jm} + \nu\,\bar p}{n_{jm} + \nu}, \tag{4}$$

the posterior mean of the group's rate under a Beta prior with mean $\bar p$ and the weight of $\nu$ pseudo-observations. The value $\nu = 200$ was fixed before the first fit; it gives the prior the weight of about 1.6 default firm-years. The transform value of the group is its *log-odds* minus the log-odds of $\bar p$:

$$w_{jm} = \ln \frac{\tilde p_{jm}}{1 - \tilde p_{jm}} - \ln \frac{\bar p}{1 - \bar p}. \tag{5}$$

The transform of a value $x$ of input $j$ is $w_j(x) = w_{jm}$ for the group $m$ that $x$ falls in. This is the WoE coding of credit scorecards (Siddiqi, 2006), with a prior added and no ordering of the groups imposed. Its sign is reversed from the scorecard convention, which takes the log of the share of non-defaults over the share of defaults, so here a positive value marks a riskier group. Tables A2 to A4 in Appendix A give the limits, values and counts of every group.

### 4.2 The logit

The probability that firm-year $i$ is a default firm-year is a logit in the six transforms:

$$\Pr(y_i = 1 \mid x_i) = \frac{1}{1 + e^{-s_i}}, \qquad s_i = \beta_0 + \sum_{j=1}^{6} \beta_j\, w_j(x_{ij}). \tag{6}$$

I call $s_i$ the linear score. The coefficients are estimated by maximum likelihood on the development firm-years, with standard errors clustered by registrant; as each transform is a difference of log-odds (equation (5)), every $\beta_j$ is expected to be positive. A rule fixed before the first fit drops the first-named member of a pair that measures much the same thing (the negative-equity indicator with leverage, EBITDA to borrowings with interest cover) if either coefficient is not above zero. In the first fit, on seven inputs, the indicator had the wrong sign and was dropped (Internet Appendix IA.D). Table 3 reports the second fit. All six of its coefficients are positive, as the transform implies.

On leverage, the transform rises by 1.275 from the fourth group to the fifth; with a coefficient of 0.669, the odds multiply by 2.35. Two coefficients are imprecise: those of working capital to assets and of the change in net income have $t$-statistics of 1.4 and 1.2. The clustered standard errors treat the transforms as known, and estimating them adds materially to the uncertainty of one firm's score (Internet Appendix IA.D).

Development accuracy is measured without scoring a firm-year by a fit that saw it: registrants are split at random into five folds, and each fold is scored by a model, transforms included, fitted on the other four. I call these five fits the *cross-validated fits*. The pooled accuracy ratio of their scores is 0.745; over 25 other assignments it runs from 0.738 to 0.751 (standard deviation 0.003). Such estimates are, on average, slightly pessimistic about the fit on all the data (Hastie, Tibshirani and Friedman, 2009, chapter 7). The fitted probability is bounded above by 10.3%, and only 2.8% of development firm-years exceed 5%, so for the riskiest firms the model ranks rather than prices risk.

**Table 3. The model's coefficients and fit**

| Term | Estimate | Clustered standard error | Bootstrap standard error | Odds multiplier per unit of WoE, $e^{\beta_j}$ |
|---|---:|---:|---:|---:|
| *Panel A. Coefficients* |  |  |  |  |
| Constant, $\beta_0$ | −4.955 | 0.096 | 0.097 |  |
| $w_1$ Return on assets | 0.542 | 0.103 | 0.107 | 1.72 |
| $w_2$ Leverage | 0.669 | 0.088 | 0.092 | 1.95 |
| $w_3$ EBITDA to borrowings | 0.448 | 0.087 | 0.090 | 1.57 |
| $w_4$ Interest cover | 0.449 | 0.098 | 0.101 | 1.57 |
| $w_5$ Working capital to assets | 0.169 | 0.122 | 0.126 | 1.18 |
| $w_6$ Change in net income | 0.261 | 0.212 | 0.219 | 1.30 |
| *Panel B. Fit statistics* |  |  |  |  |
| Development firm-years | 28,093 |  |  |  |
| Default firm-years | 218 |  |  |  |
| Log-likelihood | −1,032.2 |  |  |  |
| Log-likelihood, constant only | −1,276.4 |  |  |  |
| Likelihood ratio (6 df) | 488.4 |  |  |  |
| McFadden pseudo-$R^2$ | 0.191 |  |  |  |
| Akaike information criterion | 2,078.4 |  |  |  |

*Note. Panel A: maximum-likelihood estimates of equation (6) on the 28,093 development firm-years, the fit used throughout. Each $w_j$ is the transform of equation (5). Standard errors are clustered by registrant (6,262 clusters). The odds multiplier is per unit of the transform, the weight of evidence (WoE). The bootstrap standard error is the standard deviation over 1,000 resamples of development registrants, refitting the logit with the transform tables of this fit held fixed. Panel B: the Akaike criterion counts seven parameters.*

### 4.3 The benchmark

The benchmark is the Z″ score of Altman (2000), first published by Altman, Hartzell and Peck (1998), chosen before the first fit and used with its published coefficients:

$$\begin{aligned} \mathrm{Z}'' &= 6.56\,X_1 + 3.26\,X_2 + 6.72\,X_3 + 1.05\,X_4, \\[6pt] X_1 &= \frac{\mathrm{CA} - \mathrm{CL}}{A}, \quad X_2 = \frac{\mathrm{RE}}{A}, \quad X_3 = \frac{\mathrm{OP}}{A}, \quad X_4 = \frac{\mathrm{EQ}}{\mathrm{TL}}, \end{aligned} \tag{7}$$

where $\mathrm{RE}$ is retained earnings and $\mathrm{EQ}$ book equity; $A$, $\mathrm{TL}$ and $\mathrm{CL}$ are those of equation (2), the *lease adjustment*, and operating profit stands in for earnings before interest and taxes. Firm-years are ranked by $-\mathrm{Z}''$.

## 5. Validation design and estimands

### 5.1 Populations, fits and estimands

Four estimands carry the argument of Sections 6 and 7. In plain terms they are the following, and the rest of this subsection defines them.

| Estimand | What it measures | Where |
|---|---|---|
| $\Gamma$, decline | How much less well the 2012–2018 fit ranks the holdout years than cross-validated fits rank the development years: the decline of the fit in hand over these years | Equation (9); Table 9 |
| $\Pi$, population term | How much less well the holdout years are ranked than the development years when each period is scored by cross-validated fits of the same form on its own years | Equation (9); Table 9 |
| $G$, re-estimation gain | What fitting on the later years would add: how much better cross-validated refits on the holdout years rank them than the 2012–2018 fit does | Equation (9); Table 9 |
| $\bar\Gamma$, expected decline | The decline to expect from the fitting procedure: $\Gamma$ averaged over fits and over draws of years and registrants like those observed | Equation (10); Table 9 |

Let $P_d$ and $P_h$ be the distributions of $(x, y)$ over firm-years of registrants exchangeable with those observed, in the development and the holdout years; each period is held fixed, and registrants are draws from a notional superpopulation within it. A fitting map $F$ takes a sample of firm-years to a risk score $r_f$. For a score $r_f$ and a distribution $P$, the population accuracy ratio is

$$\theta(f, P) = 2 \Pr_P\!\left( r_f(\xi_1) > r_f(\xi_0) \right) + \Pr_P\!\left( r_f(\xi_1) = r_f(\xi_0) \right) - 1, \tag{8}$$

where $\xi_1$ and $\xi_0$ are the inputs of two firm-years drawn independently from $P$, the first given $y = 1$ and the second given $y = 0$. For a sample $S$ of firm-years, $\mathrm{AR}(f; S)$ is the sample analogue of $\theta(f, P)$, computed by equation (14) of Section 5.3. The fit on all development firm-years, the *2012–2018 fit*, is $f_d = F(S_d)$, on the development sample $S_d$. Let $f^{\mathrm{cv}}_d$ be the five cross-validated fits on $S_d$, the $k$th fitted on the four folds other than fold $k$, and $f^{\mathrm{cv}}_h$ the same on the holdout sample $S_h$. A firm-year drawn from $P$ is scored by the fit of its registrant's fold, drawn uniformly from the five. The estimands are conditional on the realized fits and assignments:

$$\Gamma = \theta(f^{\mathrm{cv}}_d, P_d) - \theta(f_d, P_h), \qquad \Pi = \theta(f^{\mathrm{cv}}_d, P_d) - \theta(f^{\mathrm{cv}}_h, P_h), \qquad G = \theta(f^{\mathrm{cv}}_h, P_h) - \theta(f_d, P_h). \tag{9}$$

$\Gamma$ is the decline in accuracy of Section 1, from the cross-validated accuracy of the development years to the 2012–2018 fit's accuracy in the holdout years. $\Pi$, the population term, compares two populations, each scored by cross-validated fits of the same form. $G$, the re-estimation gain, is what fitting on the later years would add. $\Gamma = \Pi + G$ is an accounting identity that says nothing about causes. $\Gamma$ is conditional on the 2012–2018 fit as estimated, the analogue of $\mathrm{Err}_{XY}$ of Bates, Hastie and Tibshirani (2024), the error of the model in hand.

The expected decline of the fitting procedure averages $\Gamma$ over the draws that produce the data. Let the years of each period be draws from a superpopulation of years like them, whose aggregate conditions vary from year to year as they did within the period. Let the registrants of those years be draws from a superpopulation within them. Let $\mathcal{V}_d$ be a draw of seven years of the first period and $\mathcal{V}_h$ of six of the second, $P_{\mathcal{V}}$ the distribution of $(x, y)$ in the years $\mathcal{V}$, and $S_d$ a sample of registrants from $P_{\mathcal{V}_d}$. The expected decline of the fitting procedure is

$$\bar\Gamma = \mathrm{E}_{\mathcal{V}_d,\, \mathcal{V}_h,\, S_d}\!\left[ \theta\big(F^{\mathrm{cv}}(S_d), P_{\mathcal{V}_d}\big) - \theta\big(F(S_d), P_{\mathcal{V}_h}\big) \right], \tag{10}$$

where $F^{\mathrm{cv}}(S_d)$ are the five cross-validated fits on $S_d$. Given the realized years and sample, the term in brackets is $\Gamma$ of equation (9), with $P_d = P_{\mathcal{V}_d}$, $P_h = P_{\mathcal{V}_h}$, $f^{\mathrm{cv}}_d = F^{\mathrm{cv}}(S_d)$ and $f_d = F(S_d)$. $\bar\Gamma$ averages $\Gamma$ over fits and draws of years, so an interval for $\bar\Gamma$ must include the estimation variance of West (1996) and the variance of the years, which an interval for $\Gamma$ does not. $\bar\Gamma$ is the analogue of $\mathrm{Err}$ of Bates, Hastie and Tibshirani (2024) and of the target of Giacomini and White (2006), which include the noise of estimation. Only the refitted interval of Section 7.1 targets it; Table IA.E2 lists the components of variance each interval covers. No interval covers a new period whose conditions differ from those of both periods.

The estimands of equation (9) are defined by cross-validated fits, which are not the fits a validator would use, so I define two further targets, $G^{*}$ and $\Gamma^{*}$, and an auxiliary quantity $D$:

$$G^{*} = \theta\big(F(S_h), P_h\big) - \theta(f_d, P_h), \qquad \Gamma^{*} = D - \theta(f_d, P_h), \qquad D = \mathrm{E}_{S}\!\left[ \theta\big(F(S), P_d\big) \right], \tag{11}$$

where the expectation in $D$ runs over samples $S$ of development registrants four fifths the size of $S_d$. $G^{*}$ is the gain from a single refit on all holdout firm-years. $\Gamma^{*}$ is the decline from $D$, the accuracy that cross-validation tracks, which is the average accuracy of fits on samples of that size rather than the accuracy of the fit in hand (Bates, Hastie and Tibshirani, 2024). The sample $G$ of Section 7.1 is a biased estimate of $G^{*}$: the refits train on four fifths of the holdout registrants and their five scores are pooled, which understate it, and later firm-years help to score earlier ones, which overstates it (Table IA.E3). The pooled cross-validated accuracy ratio likewise estimates $D$ with a pooling bias. Sized on development data, each of these biases is below 0.01 (Internet Appendix IA.E.2).

### 5.2 Dating the firm-years

Under *fiscal-year-end dating* a firm-year is dated at its fiscal year end $\tau_i$, not its filing date, so it can be flagged although filed on or after the default event (Figure 1). Its outcome is equation (1) with $\tau_i$ in place of $t_i$,

$$y_i^{\tau} = \mathbf{1}\{\exists\, \omega \in \Omega_i : 0 < \omega - \tau_i \le 365 \text{ days}\}, \tag{12}$$

and its sample applies the event rules of Section 3.2 with $\tau_i$ in place of $t_i$. The whole pipeline is run a second time with this dating, and the *year-end fit* $f_\tau$ is fitted on the development firm-years of that sample. Let $P_h^{\tau}$ and $S_h^{\tau}$ be the distribution and the sample of $(x, y^{\tau})$ over holdout firm-years of the year-end sample. A year-end evaluation would report $\theta(f_\tau, P_h^{\tau})$, the year-end fit's accuracy on its own sample. On the filing-date firm-years the same fit's accuracy is $\theta(f_\tau, P_h)$. The two estimands, conditional on the realized fits as in equation (9), are

$$\text{dating bias} = \theta(f_\tau, P_h^{\tau}) - \theta(f_\tau, P_h), \qquad \text{fit effect} = \theta(f_\tau, P_h) - \theta(f_d, P_h). \tag{13}$$

Each is estimated by its sample analogue, with $\mathrm{AR}(\cdot\,; S_h^{\tau})$ and $\mathrm{AR}(\cdot\,; S_h)$ of equation (14) in place of $\theta(\cdot, P_h^{\tau})$ and $\theta(\cdot, P_h)$. The *dating bias* holds the fit fixed and measures how much year-end dating flatters the evaluation; the *fit effect* holds the population fixed and measures whether year-end dating changes the fit.

<figure class="fig"><img src="figures/fig-timeline.png" alt="Figure 1. Two datings of a report filed after a default event. The report&#x27;s fiscal year ends before the default event, and the report is filed after it. Under fiscal-year-end dating the outcome window opens at the fiscal year end, so the report is kept and flagged. Under filing-date dating it opens at the filing date, and the report, filed 0 to 730 days after its registrant&#x27;s default event, is removed. A schematic; no data are drawn."><figcaption>Figure 1. Two datings of a report filed after a default event. The report&#x27;s fiscal year ends before the default event, and the report is filed after it. Under fiscal-year-end dating the outcome window opens at the fiscal year end, so the report is kept and flagged. Under filing-date dating it opens at the filing date, and the report, filed 0 to 730 days after its registrant&#x27;s default event, is removed. A schematic; no data are drawn.</figcaption></figure>

### 5.3 Statistics

Let $r_i = r_f(x_i)$ be the variable that ranks firm-year $i$, higher for riskier firm-years: the linear score $s_i$ for the model, $-\mathrm{Z}''$ for the benchmark. Let $n_1$ and $n_0$ be the numbers of default and other firm-years. The sample accuracy ratio is

$$\mathrm{AR} = 2\,\mathrm{AUC} - 1, \qquad \mathrm{AUC} = \frac{1}{n_1 n_0} \sum_{i:\, y_i = 1}\; \sum_{i':\, y_{i'} = 0} \left( \mathbf{1}\{r_i > r_{i'}\} + \tfrac{1}{2}\, \mathbf{1}\{r_i = r_{i'}\} \right), \tag{14}$$

the sample analogue of equation (8) (Hanley and McNeil, 1982; Engelmann, Hayden and Tasche, 2003). With $\hat p_i$ the fitted probability, the *O/E ratio*, observed over predicted (expected) default firm-years, is $\sum_i y_i / \sum_i \hat p_i$, a measure of calibration-in-the-large (Van Calster et al., 2019).

Let $O_v$ and $E_v$ be the observed and predicted default firm-years of year $v$, over $V$ years. Their dispersion is

$$\hat\phi = \frac{1}{V - \kappa} \sum_{v=1}^{V} \frac{(O_v - E_v)^2}{E_v}, \tag{15}$$

where $\kappa$ is 1 if the overall level of the predicted counts was fitted on the same years and 0 if not; $\hat\phi$ is about 1 for independent firm-years. Around a flat rate the six holdout years have a dispersion of 12.2, against 2.5 for the seven development years. Around the model's predictions it is 11.1 in the holdout years ($\kappa = 0$) and 2.03 in the development years ($\kappa = 1$). Internet Appendix IA.F gives what these values imply for the O/E ratio.

The *calibration slope* is $b$ in a logit of the holdout flags on the model's linear score (Cox, 1958):

$$\Pr(y_i = 1) = \frac{1}{1 + e^{-(a + b\, s_i)}}. \tag{16}$$

Correct calibration gives $a = 0$ and $b = 1$; a slope below 1 means the scores are spread too widely. The *calibration bands* are ten groups cut at the tenths of the development firm-years' in-sample probability.

### 5.4 Inference

Intervals come from 2,000 resamples of registrants, with replacement, each bringing all its firm-years: 95% percentile intervals, with standard errors the standard deviations of the resampled values (Efron and Tibshirani, 1993). The text gives an interval in parentheses after its estimate. The tables give it in brackets, in a column of its own or, where the estimates run across the columns, in the row beneath them. Every interval is a percentile interval unless its note says otherwise. Differences are paired over the same resamples; DeLong, DeLong and Clarke-Pearson (1988) give an analytic alternative. These intervals hold the fitted scores fixed, so they target the conditional estimands of equation (9) and describe sampling noise within these years, not a new period. Section 7.1 adds the variance of the years and of the refit, for $\bar\Gamma$ of equation (10); Table IA.E2 lists every source. On the development side, where an interval that holds cross-validated scores fixed can under-cover (Bates, Hastie and Tibshirani, 2024), their nested cross-validation gives a standard error of 0.0195, essentially equal to the resampling one, 0.0196 (Internet Appendix IA.E.2).

Every interval is reported one at a time, unadjusted for multiplicity. The seven intervals that the plan's decision rules read are also given as simultaneous (Bonferroni-type) intervals (Internet Appendix IA.B.2). For the post hoc results the family was fixed by type before any adjustment was computed: every post hoc interval for a contrast whose value under no effect is zero and every post hoc test, 106 in all, whether or not it excludes zero. Of these, 35 have a normal-approximation $p$-value below 0.05; 8 remain below 0.05 after the familywise adjustment of Holm (1979) and 25 after the false-discovery-rate adjustment of Benjamini and Hochberg (1995) (Table IA.G1). The replication notes of the repository list each analysis made after the holdout evaluation, the firm-years it used and the program that makes it.

## 6. Results

### 6.1 Discrimination

The model ranks the holdout firm-years less well than the development firm-years. On all holdout firm-years the accuracy ratio is 0.654 (0.606 to 0.701; Table 4). The development firm-years, each scored by a cross-validated fit, score 0.745 (0.704 to 0.781). Paired over the 8,245 registrants with a firm-year in either period, the decline is 0.090 (0.028 to 0.153); Section 7.1 splits it and gives its interval for the fitting procedure. With interest paid in place of a missing interest expense in every year of both periods, the decline is 0.083 (0.022 to 0.144), so how firms tag interest expense moves it little (Section 7.6).

In terms a lender can use, the riskiest fifth of firm-years by the model held 82.6% of the default firm-years in the development years and 71.7% in the holdout years, among the firm-years for which Z″ is defined (Table 6). The two shares come from different fits and populations, so they are not a paired comparison. The cumulative accuracy profiles of the two periods part among the riskiest firm-years and stay apart until both have captured nearly every default firm-year (Figure 2). Within the holdout years the accuracy ratio is 0.512 (0.409 to 0.603) among new registrants, against 0.713 (0.657 to 0.765) among continuing registrants, a paired difference of 0.201 (0.085 to 0.318).

<figure class="fig"><img src="figures/fig-cap-serif.png" alt="Figure 2. Cumulative accuracy profiles of the two periods. Development firm-years scored by the cross-validated fits (28,093 firm-years, 218 default firm-years) and holdout firm-years scored by the 2012–2018 fit (23,027 and 219), as the legend names them. Each curve pools all the registrants of its period, so the figure does not separate the two registrant groups of Table 4. Each curve plots the share of default firm-years captured against the share of firm-years, riskiest first; the dashed line is a ranking with no information. A perfect ranking would capture every default firm-year within the riskiest 1% of firm-years (0.8% and 1.0% in the two periods), close to the vertical axis at this scale."><figcaption>Figure 2. Cumulative accuracy profiles of the two periods. Development firm-years scored by the cross-validated fits (28,093 firm-years, 218 default firm-years) and holdout firm-years scored by the 2012–2018 fit (23,027 and 219), as the legend names them. Each curve pools all the registrants of its period, so the figure does not separate the two registrant groups of Table 4. Each curve plots the share of default firm-years captured against the share of firm-years, riskiest first; the dashed line is a ranking with no information. A perfect ranking would capture every default firm-year within the riskiest 1% of firm-years (0.8% and 1.0% in the two periods), close to the vertical axis at this scale.</figcaption></figure>

### 6.2 Comparison with the benchmark

The model ranks the holdout firm-years better than the published benchmark. On the 21,098 holdout firm-years for which Z″ is defined, the model's accuracy ratio exceeds that of Z″ by 0.097 (0.037 to 0.153; Table 5). Re-estimating Z″'s own four ratios as a logit on the development firm-years closes about a third of that lead; the other two re-estimated benchmarks trail the model by more, each on its own firm-years (Internet Appendix IA.H). The riskiest fifth of these firm-years by the model holds 71.7% of their default firm-years, against 46.8% by Z″ (Table 6). The plan reported these shares with no comparison drawn, so their difference, 24.9 percentage points (15.8 to 32.6), is post hoc.

**Table 4. Accuracy ratios on the holdout firm-years**

| Group or score | Firm-years | Default firm-years | Accuracy ratio | Standard error | 95% interval |
|---|---:|---:|---:|---:|---:|
| *Panel A. The model, by group of registrants* |  |  |  |  |  |
| All holdout firm-years | 23,027 | 219 | 0.654 | 0.025 | [0.606, 0.701] |
| Continuing registrants | 16,382 | 133 | 0.713 | 0.028 | [0.657, 0.765] |
| New registrants | 6,645 | 86 | 0.512 | 0.050 | [0.409, 0.603] |
| *Panel B. The firm-years for which Z″ is defined, by score* |  |  |  |  |  |
| Model | 21,098 | 205 | 0.653 | 0.025 | [0.602, 0.702] |
| Z″ | 21,098 | 205 | 0.556 | 0.024 | [0.507, 0.603] |

*Note. Planned statistics of the holdout evaluation. Holdout firm-years are the observation years 2020–2025; the accuracy ratio is equation (14), and the 2012–2018 fit scores every row but the last. Intervals and standard errors come from 2,000 resamples of registrants; the 95% interval is the percentile interval. In Panel A the second and third rows split the first, whose 5,250 registrants they divide into 3,267 and 1,983, into two disjoint groups. Panel B uses the 21,098 firm-years, from 4,897 registrants, for which Z″ can be computed; Table 5 gives the paired difference of its two rows. Table IA.B2 gives simultaneous intervals for the first three rows and the four others that the plan's decision rules read.*

**Table 5. Paired differences in accuracy ratio on the holdout firm-years**

| Paired difference in accuracy ratio, holdout firm-years | Status | Estimate | Standard error | 95% interval |
|---|---|---:|---:|---:|
| Model minus Z″ | Planned | 0.097 | 0.030 | [0.037, 0.153] |
| Lease adjustment: with minus without | Planned | −0.003 | 0.005 | [−0.015, 0.005] |
| Dating bias, equation (13) | Planned | 0.025 | 0.013 | [0.002, 0.052] |
| Fit effect, equation (13) | Planned | −0.004 | 0.004 | [−0.011, 0.004] |
| Continuing minus new registrants | Post hoc | 0.201 | 0.059 | [0.085, 0.318] |

*Note. Holdout firm-years; the first two rows on the 21,098 firm-years for which Z″ is defined. "Planned" rows are statistics of the holdout evaluation. The lease adjustment row shows that the test cannot tell whether the adjustment of equation (2) helped Z″. The standard error is the standard deviation over 2,000 resamples of registrants, and the interval is the percentile interval. The dating bias is the year-end fit's accuracy ratio on the year-end sample minus that on the filing-date sample; the fit effect is the year-end fit's minus the 2012–2018 fit's, both on the filing-date sample. The last row, post hoc, is the paired difference of the two groups of Table 4, from a separate run with its own resamples. The year-end fit dropped the same input as the 2012–2018 fit, under the same rule. Table IA.B2 gives simultaneous intervals for the first four rows and three others.*

**Table 6. Share of default firm-years in the riskiest firm-years**

| Score | Riskiest tenth (%) | 95% interval | Riskiest fifth (%) | 95% interval |
|---|---:|---:|---:|---:|
| *Panel A. Holdout firm-years, 2012–2018 fit* |  |  |  |  |
| Model | 43.4 | [36.9, 50.5] | 71.7 | [65.7, 77.5] |
| Z″ | 25.4 | [19.5, 31.5] | 46.8 | [40.5, 53.8] |
| *Panel B. Development firm-years, cross-validated fits* |  |  |  |  |
| Model | 55.9 | [48.9, 63.2] | 82.6 | [76.2, 87.6] |
| Z″ | 24.6 | [19.4, 31.4] | 58.5 | [50.9, 65.9] |

*Note. The holdout shares are planned statistics of the holdout evaluation. Holdout: the 21,098 holdout firm-years for which Z″ is defined and their 205 default firm-years, scored by the 2012–2018 fit. Development: the 23,635 development firm-years for which Z″ is defined and their 195 default firm-years, scored by the cross-validated fits; the two periods differ in fit and population, so the two panels are not a paired comparison. Each share is the share of default firm-years among the riskiest tenth or fifth of those firm-years by each score. Intervals are 95% percentile intervals from 2,000 resamples of registrants. The development intervals resample development registrants. The holdout intervals are post hoc, from a later run that resampled holdout registrants; the shares themselves are those of the holdout evaluation. In that run the model minus Z″ is 18.0 percentage points (9.7 to 26.8) in the riskiest tenth and 24.9 (15.8 to 32.6) in the riskiest fifth. The plan reported the shares with no comparison drawn, so these differences are post hoc too.*

### 6.3 Calibration

The model's overall level is close to the outcome, but its scores are spread too widely. It predicted 192.7 default firm-years and 219 occurred, an O/E ratio of 1.14 (Table IA.F1). Its resampling interval, 0.98 to 1.29, holds the years fixed and so ignores common shocks, which the yearly counts show: around the model's predictions their dispersion is 11.1 (Section 5.3). At the development dispersion of 2.03, estimated without holdout outcomes, the O/E ratio lies about 1.3 standard deviations above 1. Six yearly counts cannot separate common shocks to default rates from an error in the model's level.[^counts]

[^counts]: The yearly counts of holdout defaults were known before the evaluation (Internet Appendix IA.B), so the O/E ratio describes the data rather than testing the model.

The calibration slope is 0.793 (0.701 to 0.885), so the scores are spread too widely. Its interval is clustered by registrant only and ignores the variation between years, so it is likely too narrow (Internet Appendix IA.F).

Figure 3 and Table 7 show where the errors lie. In bands 9 and 10, which hold 157 of the 219 default firm-years, the errors have opposite signs, as a slope below 1 produces, and cross-validated development scores show the same pattern. The holdout departs from the development curve in bands 1 to 8, which hold 62 default firm-years against 39.6 predicted.

**Table 7. Calibration bands on the holdout firm-years**

| Band | Range per 1,000 | Firm-years | Default firm-years | Predicted default firm-years | Observed per 1,000 | Predicted per 1,000 |
|---|---|---:|---:|---:|---:|---:|
| 1 to 4 | up to 0.87 | 7,760 | 7 | 3.1 | 0.9 | 0.4 |
| 5 | 0.87 to 1.71 | 2,026 | 3 | 2.5 | 1.5 | 1.2 |
| 6 | 1.71 to 2.84 | 3,205 | 10 | 7.2 | 3.1 | 2.2 |
| 7 | 2.84 to 4.78 | 2,549 | 20 | 9.6 | 7.8 | 3.8 |
| 8 | 4.78 to 9.46 | 2,532 | 22 | 17.2 | 8.7 | 6.8 |
| 9 | 9.46 to 23.51 | 2,497 | 54 | 38.9 | 21.6 | 15.6 |
| 10 | above 23.51 | 2,458 | 103 | 114.2 | 41.9 | 46.5 |
| All holdout firm-years |  | 23,027 | 219 | 192.7 | 9.5 | 8.4 |

*Note. Planned statistics of the holdout evaluation. A band is one of the ten groups cut at the tenths of the development firm-years' in-sample probability, applied unchanged to the holdout firm-years; bands 1 to 4 are pooled, as the plan fixed, and the replication notes give them one at a time. A firm-year whose probability equals a limit goes to the lower band. Predicted default firm-years are the sum of the fitted probabilities in the band.*

### 6.4 Results by year

The yearly counts vary far more than independent defaults would make them. Table 8 and Figure 4 give the holdout years. The yearly O/E ratio runs from 0.15 in 2021 to 1.84 in 2023, and four of the six counts lie outside the range that independent defaults under a correct model would give 95% of the time. A Pearson test of the six counts against the model's predictions rejects independent defaults under the model (66.6 on six degrees of freedom, $p < 10^{-11}$), but six years cannot separate common shocks from an error in the model's level. The yearly accuracy ratios have wide intervals, so I read no trend into them (2021 has 5 default firm-years, and its interval is 0.760 to 0.953).

The year 2020 has the weakest ranking, 0.580, and more default firm-years than predicted, 45 against 31.3. Its reports mostly describe fiscal years that ended before the pandemic, while their outcome windows run through it. Statements that predate the pandemic may simply carry less information about defaults during it. Leaving 2020 out raises the pooled holdout accuracy ratio to 0.673, still below 0.745 (Table IA.E4).

<figure class="fig"><img src="figures/fig-reliability.png" alt="Figure 3. Reliability of the predicted default rates. Observed against predicted default firm-years per 1,000 in the calibration bands of Table 7, bands 1 to 4 pooled. Holdout firm-years scored by the 2012–2018 fit, from the band counts of Table 7; development firm-years scored by the cross-validated fits, binned at the same limits. Vertical bars on the holdout points are 95% intervals for the observed rate (Clopper and Pearson, 1934), from the band counts of Table 7, treating firm-years as independent, which the dispersion of the yearly counts makes optimistic. The development points carry no intervals. The dashed line is perfect calibration. Labels name the holdout bands."><figcaption>Figure 3. Reliability of the predicted default rates. Observed against predicted default firm-years per 1,000 in the calibration bands of Table 7, bands 1 to 4 pooled. Holdout firm-years scored by the 2012–2018 fit, from the band counts of Table 7; development firm-years scored by the cross-validated fits, binned at the same limits. Vertical bars on the holdout points are 95% intervals for the observed rate (Clopper and Pearson, 1934), from the band counts of Table 7, treating firm-years as independent, which the dispersion of the yearly counts makes optimistic. The development points carry no intervals. The dashed line is perfect calibration. Labels name the holdout bands.</figcaption></figure>

**Table 8. The holdout firm-years by observation year**

| Year | Firm-years | Default firm-years | Predicted default firm-years | O/E ratio | Independence range | Outside range | Accuracy ratio | 95% interval |
|---|---:|---:|---:|---:|---|---|---:|---:|
| 2020 | 3,646 | 45 | 31.3 | 1.44 | 21 to 43 | Above | 0.580 | [0.456, 0.693] |
| 2021 | 3,717 | 5 | 33.7 | 0.15 | 23 to 45 | Below | 0.865 | [0.760, 0.953] |
| 2022 | 4,171 | 30 | 30.2 | 0.99 | 20 to 41 | Within | 0.663 | [0.522, 0.785] |
| 2023 | 4,114 | 66 | 35.8 | 1.84 | 25 to 48 | Above | 0.634 | [0.533, 0.728] |
| 2024 | 3,857 | 52 | 34.2 | 1.52 | 23 to 46 | Above | 0.693 | [0.616, 0.763] |
| 2025 | 3,522 | 21 | 27.4 | 0.77 | 18 to 38 | Within | 0.730 | [0.620, 0.828] |
| All years | 23,027 | 219 | 192.7 | 1.14 | — | — | 0.654 | [0.606, 0.701] |

*Note. Planned statistics of the holdout evaluation, except the independence range. The year is the observation year, the calendar year of the filing date; 2025 covers reports filed to 19 November. Predicted default firm-years are the sum of the fitted probabilities of the 2012–2018 fit. The independence range is the 2.5th to 97.5th percentile of the year's count if each firm-year defaulted independently with its own fitted probability, the exact Poisson-binomial distribution, computed after the evaluation; it uses no outcome, and in every year it has the same limits as a binomial count with the year's mean probability. It is computed by year only, so the last row has none. Intervals are 95% percentile intervals from 2,000 resamples of registrants. In 2021, 18 of the 2,000 resamples held no default firm-year and were left out, which probably makes the interval too narrow.*

<figure class="fig"><img src="figures/fig-by-year.png" alt="Figure 4. Default firm-years by observation year. Observed counts (bars) and the counts predicted by the model (black lines, labeled with the predicted count rounded to a whole number), from Table 8. Table 8 gives each year&#x27;s independence range, which assumes that firm-years default independently; the holdout dispersion of 11.1 around the model&#x27;s predictions rejects that assumption, so the range is not drawn. The bar for 2025 counts reports filed to 19 November only, a part year."><figcaption>Figure 4. Default firm-years by observation year. Observed counts (bars) and the counts predicted by the model (black lines, labeled with the predicted count rounded to a whole number), from Table 8. Table 8 gives each year&#x27;s independence range, which assumes that firm-years default independently; the holdout dispersion of 11.1 around the model&#x27;s predictions rejects that assumption, so the range is not drawn. The bar for 2025 counts reports filed to 19 November only, a part year.</figcaption></figure>

### 6.5 Fiscal-year-end against filing-date dating

Fiscal-year-end dating flatters the evaluation, but only slightly. Under fiscal-year-end dating the holdout years hold 23,053 firm-years, 197 of them default firm-years. The year-end fit has an accuracy ratio of 0.676 on the holdout firm-years of its own sample and 0.651 on the filing-date firm-years, a dating bias of 0.025 (0.002 to 0.052; Table 5). The interval nearly reaches zero, and the simultaneous (Bonferroni-type) interval over the plan's seven intervals contains zero (−0.009 to 0.059; Table IA.B2), so the evidence is marginal. The fit effect is −0.004 (−0.011 to 0.004): the year-end fit ranks the filing-date firm-years as well as the 2012–2018 fit does.

The dating bias is a sample-construction effect, not a property of the fit. Year-end dating keeps reports filed after their registrant's default event, which filing-date dating removes, and a split by source attributes almost all of the bias to 27 such default firm-years, which are easy to rank (Internet Appendix IA.I). With the 2012–2018 fit, lags of three, four and six months after the fiscal year end change the accuracy ratio by no detectable amount relative to filing-date dating (Table IA.I1). For a validator without filing dates, these results show no evidence against a three-month lag. Fiscal-year-end dating has an accuracy ratio that exceeds the three-month lag's by 0.027 (0.004 to 0.052), but this is one of three lag comparisons, and its simultaneous interval over the three is −0.003 to 0.056; a six-month lag gives a similar point estimate with an interval that includes zero.

## 7. Sources of the decline in accuracy

This section asks where the decline comes from: what a refit would recover (Section 7.1), which registrants carry it (Section 7.2), how much of it measured covariate shift (Section 7.3) and an incomplete outcome list (Section 7.4) could explain, whether the weights are outdated (Section 7.5) and what re-estimation would change (Section 7.6). Every result is post hoc, and its intervals are reported one at a time; Table IA.G1 adjusts every post hoc interval and test for multiplicity.

### 7.1 The decomposition of the decline

Nearly all of the decline is a population term: the later years are harder to rank even for fits of their own. The sample analogue of equation (9) is

$$\begin{aligned} \mathrm{AR}(f^{\mathrm{cv}}_{d}; S_{d}) - \mathrm{AR}(f_{d}; S_{h}) &= \left[ \mathrm{AR}(f^{\mathrm{cv}}_{d}; S_{d}) - \mathrm{AR}(f^{\mathrm{cv}}_{h}; S_{h}) \right] \\[2pt] &\quad + \left[ \mathrm{AR}(f^{\mathrm{cv}}_{h}; S_{h}) - \mathrm{AR}(f_{d}; S_{h}) \right], \end{aligned} \tag{17}$$

where $f^{\mathrm{cv}}_h$ are the refits on the holdout years: cross-validated fits of the same form, transform tables and logit, on five folds of the holdout registrants. The refits score 0.657, so the three terms of equation (17) are 0.090, 0.087 and 0.003 (Table 9). The interval of the re-estimation gain includes zero.

*The inference.* Over the 106 post hoc results of Table IA.G1, the decline and the population term pass the Benjamini–Hochberg rule ($q = 0.023$) but not Holm's (adjusted $p = 0.38$). The population term's interval holds the cross-validated fits of both periods fixed and so omits the variance of refitting. An interval that included it would refit the holdout-year fits on each resample, which re-uses the holdout outcomes, and has not been computed (row (r) of Table IA.C1).

*The biases.* The terms of equation (17) are biased estimates of $G^{*}$ and $\Gamma^{*}$ of equation (11). Three biases understate the re-estimation gain and one, which is not sized, overstates it, so the net direction is unknown (Table IA.E3). Removing the training size and the pooling of the refits raises the gain only to 0.006, and the other biases, sized on development data, are below 0.01 or not detected (Internet Appendix IA.E.2).

*A check inside the development years.* Repeating the design inside 2012–2018, which uses no holdout outcomes, gives declines too imprecise to say whether a decline of 0.090 is usual (Internet Appendix IA.E.3).

*The two intervals.* The interval of the decline depends on its target. The conditional interval resamples registrants with the fits and the years held fixed, so it targets $\Gamma$ of equation (9), the decline of this fit over these six years. The unconditional interval targets $\bar\Gamma$ of equation (10): it resamples registrants and years in each period and refits the whole pipeline on every resample. With seven development and six holdout years, the variance due to the years is imprecisely estimated (Internet Appendix IA.E.1). This crossed bootstrap is conservative. It gives −0.033 to 0.213 (Table 9), and treatments that remove part of its conservatism put the lower end between −0.005 and 0.005 (Table IA.E1).[^uncond] Whether the fitting procedure declines in expectation is therefore not established.

[^uncond]: On each side the part of the variance due to the years is multiplied by $V/(V - 1)$, because a bootstrap over $V$ years understates it by about $(V - 1)/V$ (Cameron, Gelbach and Miller, 2011), with $V_d = 7$ and $V_h = 6$, and the two sides are combined as independent, with the 23.5 degrees of freedom of the approximation of Satterthwaite (1946). Part of the width comes from duplicated observations in the two-way bootstrap. Internet Appendix IA.E.4 measures that part, and Table IA.E1 gives the interval under other treatments of the years.

**Table 9. The decline in accuracy: its decomposition and its intervals**

| Comparison | Target | Estimate | Standard error | 95% interval |
|---|---|---:|---:|---:|
| *Panel A. Decomposition, equation (17)* |  |  |  |  |
| Population term$^{\mathrm{a}}$ | $\Pi$ | 0.087 | 0.031 | [0.027, 0.147] |
| Re-estimation gain | $G$ | 0.003 | 0.010 | [−0.017, 0.022] |
| Re-estimation gain, adjusted for training size and pooling | $G^{*}$ | 0.006 | 0.010 | [−0.013, 0.025] |
| Decline, holdout reweighted to the development mix of cells$^{\mathrm{a}}$ | $\Gamma_w$ | 0.078 | 0.035 | [0.009, 0.148] |
| *Panel B. The decline and its two intervals* |  |  |  |  |
| Conditional: registrants resampled, fits and years fixed | $\Gamma$ | 0.090 | 0.032 | [0.028, 0.153] |
| Unconditional: registrants and years resampled, pipeline refitted$^{\mathrm{b}}$ | $\bar\Gamma$ | 0.090 | 0.060 | [−0.033, 0.213] |

*Note. Estimates are differences of unrounded accuracy ratios. The population term is the development accuracy ratio, cross-validated, minus that of the refits on the holdout years; the re-estimation gain is the accuracy ratio of those refits minus that of the 2012–2018 fit, both on the holdout firm-years. The adjusted gain scores each holdout fold by development fits of the refits' training size, pooled as the refits are. The reweighted decline gives each holdout firm-year the development share of its cell over its holdout share, so it estimates $\Gamma_w$ of Section 7.3, not $\Gamma$; its cells date CIK vintage by the panel's annual-report edge, not by the accession dating of Table 2 (Internet Appendix IA.E.1). $\Pi$, $G$ and $\Gamma$ are those of equation (9), given the realized fits; $\bar\Gamma$ is the expected decline of the fitting procedure, equation (10). Unmarked intervals are percentile intervals over 2,000 resamples of registrants: of both periods for the conditional interval, of the holdout period for the two gains. a: normal approximation, with the standard errors of separate resamples of the two sides combined as independent; the 3,267 shared registrants make the sides dependent, but the measured correlations of the two accuracy ratios are small (−0.009 with the fits fixed and 0.044 in the joint refitted bootstrap; Internet Appendix IA.E.1) and would change the standard error by about 2% at most. b: the two refitted sides combined by equation (IA.E1), with the $t$ multiple for 23.5 degrees of freedom. Internet Appendix IA.E.1 gives the details and Table IA.E1 other treatments of the years.*

### 7.2 Registrant groups

The decline is concentrated among new registrants but not confined to them. The model's accuracy ratio is 0.512 among new registrants and 0.713 among continuing registrants, a difference of 0.201 (Table 5). The share of new registrants in the holdout firm-years nearly tripled from 2020 to 2025, during a wave of listings through special-purpose acquisition companies (Gahng, Ritter and Zhang, 2023), and almost half of their firm-years come from registrants whose CIK dates from 2019 or later (Internet Appendix IA.J).

*Entry through a special-purpose acquisition company.* A flag made post hoc from the SEC's filing records identifies the registrants that entered through such a company (Internet Appendix IA.J.6). Among the 379 registrants so flagged, most of them new registrants, the accuracy ratio is 0.380. Setting them aside narrows the difference between the two groups from 0.201 to 0.154, a change whose interval contains zero. As a point estimate they account for about a quarter of the difference, and for about a third under a broader flag (Table IA.J3). The difference that remains excludes zero one at a time but not after either multiplicity adjustment (Table IA.G1).

*Pairs within and across the groups.* Splitting the holdout accuracy ratio into pairs of a default and a non-default firm-year locates part of the contrast. Defaults of continuing registrants rank worse against the non-defaults of new registrants than against those of their own group, so the non-defaults of new registrants look risky. For defaults of new registrants ranked against the non-defaults of continuing registrants, the interval of the shortfall contains zero, so these data cannot tell whether they also rank worse (Table IA.J2).

*The missing group of an input.* Part of the contrast is built into an input. The missing group of the change in net income was estimated mostly on first reports from the phase-in of XBRL filings, yet in the holdout years it holds 24.5% of the firm-years of new registrants, against 1.9% of those of continuing registrants (Table IA.J1).

*Continuing registrants.* New registrants do not account for the whole decline. The accuracy ratio of the 3,267 continuing registrants is 0.806 on their development firm-years, cross-validated, and 0.713 on their holdout firm-years, a decline of 0.093, close to the pooled decline (Table IA.E1). Its interval contains zero, it rests on 31 development default firm-years, and its baseline is selected on survival. The point estimate suggests, but does not show, that the decline would remain without new registrants.

*Registrants that stop filing.* New registrants also stop filing more often than continuing ones (10.1% against 6.1%; Table IA.J1). Missed defaults among them could lower the measured accuracy ratio, but they would explain the decline only if the later list missed far more defaults than the development list (Section 7.4; Internet Appendix IA.K).

### 7.3 Covariate shift

Measured covariate shift predicts little of the pooled decline. The covariates shifted between the periods (Table 2), but the distribution of the score moved little: its population stability index over the ten calibration bands (Yurdakul and Naranjo, 2020) is 0.035.[^psi]

[^psi]: The index is $\sum_c (u^{h}_c - u^{d}_c) \ln(u^{h}_c / u^{d}_c)$, where $u^{d}_c$ and $u^{h}_c$ are the development and holdout shares of calibration band $c$; it uses no outcome.

*The prediction and its assumptions.* Let $z$ be the covariates of the density-ratio classifier: each input's fifth among development firm-years or a missing class, the fifth of size, the industry division and the registrant age bin. Extend $P_d$ and $P_h$ to $(z, x, y)$, and let $\tilde P(z, x, y) = P_h(z)\, P_d(x, y \mid z)$ join the holdout distribution of $z$ to the development distribution of inputs and outcome given $z$. The *covariate-shift prediction*, $\theta(f^{\mathrm{cv}}_d, P_d) - \theta(f^{\mathrm{cv}}_d, \tilde P)$, uses no holdout outcomes. Beyond a good enough estimate of the density ratio, it rests on two assumptions. *Overlap*: $P_h(z) > 0$ only where $P_d(z) > 0$, so that the density ratio $\psi(z) = dP_h(z)/dP_d(z)$ exists; then $\theta(f^{\mathrm{cv}}_d, \tilde P)$ is equation (8) with $\xi_1$ and $\xi_0$ drawn from $P_d$ and each pair weighted by $\psi(z_1)\,\psi(z_0)$. *Invariance*: $P_h(x, y \mid z) = P_d(x, y \mid z)$; then $\tilde P = P_h$. Invariance must hold for the inputs within each cell of $z$ as well as for the outcome, because the score is not exactly a function of $z$ (Internet Appendix IA.L.1); without it the prediction is only the part of the decline that the change in $z$ produces. The prediction is for cross-validated fits, not for the 2012–2018 fit.

*The reverse reweighting.* A reverse reweighting changes the holdout term instead. With $c$ a firm-year's cell of CIK vintage, fifth of size and industry division, let $P^{w}_h(c, x, y) = P_d(c)\, P_h(x, y \mid c)$. The *reweighted decline*, $\Gamma_w = \theta(f^{\mathrm{cv}}_d, P_d) - \theta(f_d, P^{w}_h)$, differs from $\Gamma$ only in the holdout mix of cells, and weighting each holdout firm-year by the ratio of its cell's development and holdout shares estimates it.

*The pooled prediction.* A logit of period membership on $z$ gives each development firm-year a density ratio (Bickel, Brückner and Scheffer, 2009), and the weighted accuracy ratio estimates $\theta(f^{\mathrm{cv}}_d, \tilde P)$ from development outcomes only (Table 10). Covariate shift predicts a pooled decline of 0.001. That net figure reflects two shifts that pull in opposite directions, and the reweightings are not additive. The shift in the six inputs alone predicts a decline of 0.024, about a quarter of the decline measured, while the shift in size and industry alone predicts a rise that offsets it.

*New registrants and the reverse reweighting.* For new registrants the covariates predict more, a decline of 0.132 against their shortfall of 0.233 below 0.745, and the remainder is within sampling error (Internet Appendix IA.L.2). The reverse reweighting, of the holdout firm-years to the development mix of CIK vintage, size and industry, moves the decline only to 0.078, an estimate of $\Gamma_w$ (Table 9).

**Table 10. What the development years predict about the decline**

| Holdout target of the reweighting | Effective firm-years | Effective default firm-years | Reweighted accuracy ratio | Predicted decline | 95% interval of the predicted decline |
|---|---:|---:|---:|---:|---:|
| None: development firm-years unweighted | 28,093 | 218 | 0.745 | — | — |
| *Panel A. All holdout firm-years* |  |  |  |  |  |
| Inputs, size, industry and registrant age | 18,187 | 156 | 0.743 | 0.001 | [−0.025, 0.027] |
| Inputs only | 22,279 | 184 | 0.721 | 0.024 | [0.001, 0.046] |
| Size and industry only | — | — | 0.763 | −0.019 | — |
| *Panel B. Holdout subgroups: inputs, size, industry and registrant age* |  |  |  |  |  |
| New registrants | 3,923 | 42 | 0.612 | 0.132 | [0.017, 0.282] |
| Registrants of CIK vintage 2019 or later | 1,632 | 14 | 0.601 | 0.144 | [−0.077, 0.437] |

*Note. The 28,093 development firm-years and their 218 default firm-years, with their cross-validated scores. No holdout outcome is used; holdout firm-years enter only through their covariates. Each development firm-year is weighted by the odds of a logit of the target holdout group against the development firm-years, on the covariates named in the row; inputs enter in fifths with a missing class. The predicted decline is the unweighted accuracy ratio minus the reweighted one, from unrounded values, so a negative value predicts a rise. Effective numbers follow Kish (1965). Intervals are 95% percentile intervals from 2,000 resamples of the registrants of both periods, with every logit refitted, so they include the error of the estimated weights. The rows of Panel A are separate reweightings, so the predicted declines of its last two rows do not sum to that of its first. A dash marks a figure that does not apply (first row) or was not computed (the row for size and industry only, a point estimate). Internet Appendix IA.L gives the weights and the covariates.*

*Weak overlap.* For registrants whose CIK dates from 2019 or later overlap is weak, and the reweighting to them keeps an effective 14 development default firm-years, too few to be informative (Internet Appendix IA.L.2).

### 7.4 Incomplete recall

An incomplete list of later defaults could explain the decline only if it missed far more of them than the development list missed. Let the list hold a share $\rho$ of the true defaults, its recall. Against the true defaults and the true non-defaults, the accuracy ratio is

$$\mathrm{AR}_{\mathrm{true}} = \rho\, \mathrm{AR}_{\mathrm{LN}} + (1 - \rho)\, \mathrm{AR}_{\mathrm{MN}}, \tag{18}$$

where $\mathrm{AR}_{\mathrm{LN}}$ and $\mathrm{AR}_{\mathrm{MN}}$ are the accuracy ratios of the listed and the missed defaults against the true non-defaults (Menon et al., 2015, give the general affine form). Incompleteness moves the measured figure mainly when recall depends on the score.

*The bound.* Take a binormal model fitted to the development scores, with the true accuracy ratio set at 0.745. The later list then lowers the measured figure to 0.654 only if its recall is below about 0.72, that is, only if it misses more than about 28% of the later defaults while the development list misses none. The bound lets the riskiest defaults be missed first, the selection that lowers the measured figure most, so no pattern of missed defaults gives a weaker bound within the binormal model (Internet Appendix IA.K).

*The evidence on recall.* New registrants stop filing most often (Section 7.2), the direction that such a gap in recall would require. An audit of the filings of registrants that stop filing finds no missed bankruptcy in either period, but it has little power (Internet Appendix IA.M).

### 7.5 Benchmarks and outdated weights

The benchmarks give at most weak evidence that the weights are outdated. A fit's weights are *outdated* if a fit of the same inputs on the later years would weight them differently enough to rank those years better.

*Re-estimated benchmarks.* Two benchmarks re-estimated on the development firm-years, the logit on the four ratios of Z″ and the O-score, decline by about as much as the model on the same firm-years (Table 11).

*The published benchmark.* Published Z″, fitted on no year of this sample, declines by about half as much as the logit on its four ratios (0.050 against 0.092). The two scores differ only in their weights and in the logit's capping of its inputs, so this contrast is the one result that points to outdated weights. It is also larger than a binormal model of uniformly harder ranking implies (Internet Appendix IA.H).

*The strength of the evidence.* These are point estimates without intervals, and inside 2012–2018 every interval for the corresponding contrast contains zero (Table IA.H3). The accounting hazard logit ranks poorly in both periods, so its decline says little.

**Table 11. Declines in accuracy of the model and the benchmarks, each on its own firm-years**

| Score | Development firm-years | Development accuracy ratio | Holdout firm-years | Holdout accuracy ratio | Decline |
|---|---:|---:|---:|---:|---:|
| Logit on the four ratios of Z″ | 23,635 | 0.679 | 21,098 | 0.587 | 0.092 |
| The model, same firm-years | 23,635 | 0.756 | 21,098 | 0.653 | 0.104 |
| O-score | 14,994 | 0.671 | 20,015 | 0.589 | 0.082 |
| The model, same firm-years | 14,994 | 0.762 | 20,015 | 0.675 | 0.087 |
| Accounting hazard logit | 25,078 | 0.582 | 22,028 | 0.487 | 0.095 |
| The model, same firm-years | 25,078 | 0.749 | 22,028 | 0.664 | 0.086 |
| Z″, published coefficients | 23,635 | 0.606 | 21,098 | 0.556 | 0.050 |
| The model, all firm-years | 28,093 | 0.745 | 23,027 | 0.654 | 0.090 |

*Note. Development: each benchmark and the model are scored by cross-validated fits, with the five folds of Section 4.2; Z″ is not fitted. Holdout: each benchmark is re-estimated on all development firm-years, and the model is the 2012–2018 fit. Each pair of rows uses the firm-years where the benchmark exists in each period, so the firm-years differ between rows and between periods. The decline is the development accuracy ratio minus the holdout one, from unrounded values; it is not a paired estimate and has no interval, which would require re-using the holdout outcomes (Internet Appendix IA.C). Z″ exists on the same firm-years as the logit on its four ratios, so the model's figures for it are those of the second row. Table IA.H1 specifies the benchmarks. The development figure for Z″ uses no holdout outcomes.*

### 7.6 Calibration and re-estimation

A refit calibrates the later years themselves (slope 0.947, cross-validated) but does not rank them better. The 2012–2018 fit's slope on those firm-years is 0.793, but the refit is estimated on the years it is scored on, so its slope describes calibration within the period. Whether a refit stays calibrated on still later years, which a validator deciding whether to re-estimate needs to know, is not tested. The test would score a refit on the earlier holdout years on the later ones, which re-uses the holdout outcomes (row (w) of Table IA.C1).

*The weights.* Refitted through the 2012–2018 transforms, the logit's coefficients differ jointly from those of Table 3 ($p = 0.008$), mostly because the coefficient of interest cover falls from 0.449 to 0.058 (Internet Appendix IA.N).

*In-sample target encoding.* Part of that comparison is not like for like. The coefficients of Table 3 multiply transforms estimated on the same 218 default flags, an in-sample target encoding, whereas the holdout logit multiplies transforms estimated on other firm-years.

*Cross-fitted transforms.* On cross-fitted transforms, each firm-year's estimated on the other four parts of the development registrants, the development logit puts the coefficient of interest cover at 0.428 rather than 0.449, so for interest cover the in-sample encoding explains little of the change. It matters for another weight: the cross-fitted coefficient of the change in net income is −0.032, against 0.261 in Table 3, the opposite of the sign the transform implies (Section 4.2; Table IA.N2). Table 3 therefore overstates at least that weight. A like-for-like comparison across periods needs cross-fitted transforms in both. That comparison, a logit of both periods stacked, would re-use the holdout outcomes and has not been made (row (t) of Table IA.C1).

*The tagging break.* The 2025 break in interest tagging (Section 3.3) does not explain the change in the weight on interest cover either. Without 2025 that coefficient still falls, to 0.017, and the six coefficients still differ jointly ($p = 0.002$).

*Interest paid in place of interest expense.* Substituting interest paid for a missing interest expense in both periods removes about a third of the reduction, and with it the decline falls only from 0.090 to 0.083 (Section 6.1). After the substitution the six coefficients differ jointly without 2025 ($p = 0.025$) but not on all holdout years ($p = 0.064$; Table IA.N3). Because the substitution changes the input, this check cannot separate a changed relation of interest cover to default from a change in its measurement.

*The joint tests under multiplicity.* Over the 106 post hoc results of Table IA.G1, neither joint test on the unsubstituted inputs survives Holm's adjustment, although both pass the Benjamini–Hochberg rule.

*The ranking.* The change in the weights does not carry over to the ranking. The refitted linear score stays close to a linear function of the 2012–2018 one (correlation 0.970). A re-estimation that nearly preserves the order of the scores changes the accuracy ratio little. Refitted on the holdout years, neither the whole pipeline nor the logit alone, in any variant, ranks them better than the 2012–2018 fit (Table IA.N3).

## 8. Limitations

*The list of default events.* One reader's re-check of 74 labels measures label accuracy, not recall, and neither period's list has been matched to an independent bankruptcy source. A registrant that deregisters before it petitions files no Item 1.03 report, and most registrants that stop filing deregister (Internet Appendix IA.M). The recall bound of Section 7.4 assumes that the development list is complete, so it bounds how much less complete the later list must be, not recall itself. Missed payments, distressed exchanges and defaults with no Item 1.03 report leave their firm-years counted as non-defaults; every accuracy ratio is accuracy against this list.

*The event measured.* The decline measured here concerns bankruptcies, receiverships and assignments only. A sensitivity counts as defaults the debt accelerations (Item 2.04 reports) filed by registrants that stop filing, leaving out those at a takeover's closing. The decline then shrinks to 0.030 (−0.030 to 0.091), mostly because the development accuracy ratio drops to 0.691 (Internet Appendix IA.M). The evidence is weak. The accelerations were not read, and they are added only among registrants that later stop filing, which selects on information dated after the filing. A development registrant has also had more years in which to be seen to stop filing than a holdout registrant, so the added events are not measured alike in the two periods.

*Defaults with no firm-year.* Of the 787 default events, 235 (30%) have no annual report in the 365 days before, so no model on these reports can reach more than 552 of 787 (70.1%). Whether that share differs between the periods is not known (Internet Appendix IA.C). Of the 76 default firm-years lost between the panel and the sample (Table IA.A1), 16 fall to the data filters, the kind Zmijewski (1984) showed to bias a sample.

*The period.* The conclusions concern one pair of periods. The holdout years hold the pandemic and its support for firms, with commercial Chapter 11 filings 48% lower in 2021 than in 2020 (American Bankruptcy Institute [ABI], 2022), the rate rises of 2022 and 2023 and a wave of new listings. A calmer period could show a smaller decline. Defaults also cluster beyond what firm-level covariates explain (Das et al., 2007), as a common unobserved frailty would make them (Duffie et al., 2009), and the holdout dispersion of 12.2 fits such shocks. One draw of years cannot give the distribution of the decline across periods. The last holdout year is a part year, of reports filed to 19 November 2025, although each of its firm-years has its 365 days observed (Internet Appendix IA.N).

*Comparisons not made.* Table IA.C1 in Internet Appendix IA.C lists twenty-two comparisons that would require re-using the holdout outcomes, one check that requires data the panel does not contain, and one audit that was not carried out.

*External validity.* A lender's borrowers are mostly private firms, untested here; the model should be tested on a lender's own book before use.

## 9. Conclusion

A logit on six ratios from public filings, fitted on 2012–2018, ranks the firm-years of 2020–2025 with an accuracy ratio of 0.654, against 0.745 cross-validated on the years it was built on. The paper has three findings. First, the decline of 0.090 for this fit over these years excludes zero one at a time, though not after Holm's adjustment over the post hoc results, and the expected decline of the fitting procedure is not established, because seven and six years cannot measure how much the decline varies from one draw of years to another. Second, refitting the same specification on the later years changes the weights, chiefly on interest cover, but raises the accuracy ratio by only 0.003: scored by fits of its own, the later population is harder to rank on these six transforms. Third, the ranking is weakest among new registrants, but continuing registrants also decline from their own development baseline, by a similar amount that is imprecisely measured. Measured covariate shift predicts almost none of the pooled decline. Repeating the design inside the development years cannot say whether a decline of this size is usual, and counting debt accelerations as defaults shrinks it to an amount whose interval includes zero.

The implication for validators is practical. A cross-validated accuracy ratio from the years of a fit did not predict the accuracy of a period with many new registrants. Before concluding that a model's weights are outdated, a validator should check how much of the scored population the fit's years cover, and should ask whether a refit on the later years ranks them better. Here a refit of the same specification calibrates the later years themselves but does not rank them better. Whether a refit stays calibrated on still later years is not tested, and a different specification might rank better (Section 9.1). A validator without filing dates loses nothing detectable by lagging the statements three months instead of dating them at the fiscal year end, a dating that appears to have flattered this evaluation. Fiscal-year-end dating scores 0.027 (0.004 to 0.052) above the three-month lag, in one of three lag comparisons and unadjusted for multiplicity.

### 9.1 Future research

Four directions follow, each to be tested under a plan fixed before a single run on unseen years. First, rolling-origin tests over a longer history, with an outcome list independent of SEC filings, would turn this one draw of periods into a distribution of declines and give the expected decline of the fitting procedure an interval of its own. Second, a match of the 2012–2018 list, and then of the later one, to an independent bankruptcy source, such as court records or exchange delisting codes, would measure the recall that the bound of Section 7.4 assumes. Third, the model could be rebuilt with smooth monotone transforms, a calibration map fitted on years the fit did not use and the interest-expense tags of the 2024 taxonomy. It could then be tested against a segment for young registrants, a gradient-boosted model constrained to monotone effects and a distance to default for listed firms (Merton, 1974). Fourth, the event could be widened to missed payments and distressed exchanges, and the test extended to a lender's own borrowers. The panel already holds 5,475 unscored annual reports filed from 20 November 2025, to be tested once each has 365 days of outcomes.

## Data and code availability

The code, the output files, the analysis plan of 30 November 2026, the log of the holdout evaluation and the labeled list of candidate default events are in a public repository, at the commit tagged paper-v2.1: https://github.com/vranand1/default-model-out-of-time. The repository's README describes how to rebuild every table and figure and what a rerun will and will not reproduce; its replication notes name the program behind each analysis made after the holdout evaluation.

## Disclosure statement

The author received no funding for this work and has no competing interests to declare.

## References

Alford, A.W., Jones, J.J. and Zmijewski, M.E. (1994). Extensions and violations of the statutory SEC Form 10-K filing requirements. *Journal of Accounting and Economics*, 17(1–2), 229–254.

Altman, E.I. (1968). Financial ratios, discriminant analysis and the prediction of corporate bankruptcy. *Journal of Finance*, 23(4), 589–609.

Altman, E.I. (2000). Predicting financial distress of companies: revisiting the Z-score and ZETA models. Working paper, Stern School of Business, New York University, July.

Altman, E.I. and Sabato, G. (2007). Modelling credit risk for SMEs: evidence from the U.S. market. *Abacus*, 43(3), 332–357.

Altman, E.I., Hartzell, J. and Peck, M. (1998). Emerging market corporate bonds: a scoring system. In R.M. Levich (ed.), *Emerging Market Capital Flows*, 391–400. Boston: Kluwer Academic Publishers.

American Bankruptcy Institute [ABI] (2022). Total bankruptcy filings drop 24 percent in calendar year 2021, commercial chapter 11s down 48 percent. Press release, January 2022. https://www.abi.org/node/302491

Basel Committee on Banking Supervision [BCBS] (2005). *Studies on the Validation of Internal Rating Systems* (revised). Working Paper No. 14, May. Basel: Bank for International Settlements.

Bates, S., Hastie, T. and Tibshirani, R. (2024). Cross-validation: what does it estimate and how well does it do it? *Journal of the American Statistical Association*, 119(546), 1434–1445.

Beaver, W.H. (1966). Financial ratios as predictors of failure. *Journal of Accounting Research*, 4 (Empirical Research in Accounting: Selected Studies 1966), 71–111.

Beaver, W.H., Correia, M. and McNichols, M.F. (2012). Do differences in financial reporting attributes impair the predictive ability of financial ratios for bankruptcy? *Review of Accounting Studies*, 17(4), 969–1010.

Beaver, W.H., McNichols, M.F. and Rhie, J.-W. (2005). Have financial statements become less informative? Evidence from the ability of financial ratios to predict bankruptcy. *Review of Accounting Studies*, 10(1), 93–122.

Begley, J., Ming, J. and Watts, S. (1996). Bankruptcy classification errors in the 1980s: an empirical analysis of Altman's and Ohlson's models. *Review of Accounting Studies*, 1(4), 267–284.

Benjamini, Y. and Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. *Journal of the Royal Statistical Society: Series B (Methodological)*, 57(1), 289–300.

Bharath, S.T. and Shumway, T. (2008). Forecasting default with the Merton distance to default model. *Review of Financial Studies*, 21(3), 1339–1369.

Bickel, S., Brückner, M. and Scheffer, T. (2009). Discriminative learning under covariate shift. *Journal of Machine Learning Research*, 10, 2137–2155.

Blöchlinger, A. and Leippold, M. (2006). Economic benefit of powerful credit scoring. *Journal of Banking & Finance*, 30(3), 851–873.

Cai, T., Namkoong, H. and Yadlowsky, S. (2026). Diagnosing model performance under distribution shift. *Operations Research*, 74(2), 898–916.

Cameron, A.C., Gelbach, J.B. and Miller, D.L. (2011). Robust inference with multiway clustering. *Journal of Business & Economic Statistics*, 29(2), 238–249.

Campbell, J.Y., Hilscher, J. and Szilagyi, J. (2008). In search of distress risk. *Journal of Finance*, 63(6), 2899–2939.

Chava, S. and Jarrow, R.A. (2004). Bankruptcy prediction with industry effects. *Review of Finance*, 8(4), 537–569.

Clark, T.E. and McCracken, M.W. (2013). Advances in forecast evaluation. In G. Elliott and A. Timmermann (eds.), *Handbook of Economic Forecasting*, vol. 2B, 1107–1201. Amsterdam: Elsevier.

Clopper, C.J. and Pearson, E.S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika*, 26(4), 404–413.

Cox, D.R. (1958). Two further applications of a model for binary regression. *Biometrika*, 45(3/4), 562–565.

Das, S.R., Duffie, D., Kapadia, N. and Saita, L. (2007). Common failings: how corporate defaults are correlated. *Journal of Finance*, 62(1), 93–117.

DeLong, E.R., DeLong, D.M. and Clarke-Pearson, D.L. (1988). Comparing the areas under two or more correlated receiver operating characteristic curves: a nonparametric approach. *Biometrics*, 44(3), 837–845.

Diebold, F.X. and Mariano, R.S. (1995). Comparing predictive accuracy. *Journal of Business & Economic Statistics*, 13(3), 253–263.

Du, H., Vasarhelyi, M.A. and Zheng, X. (2013). XBRL mandate: thousands of filing errors and so what? *Journal of Information Systems*, 27(1), 61–78.

Duffie, D., Eckner, A., Horel, G. and Saita, L. (2009). Frailty correlated default. *Journal of Finance*, 64(5), 2089–2123.

Efron, B. and Tibshirani, R.J. (1993). *An Introduction to the Bootstrap.* New York: Chapman & Hall.

Engelmann, B., Hayden, E. and Tasche, D. (2003). Testing rating accuracy. *Risk*, 16(1), 82–86.

Fama, E.F. and French, K.R. (1992). The cross-section of expected stock returns. *Journal of Finance*, 47(2), 427–465.

Financial Accounting Standards Board [FASB] (2016). *Accounting Standards Update No. 2016-02, Leases (Topic 842).* Norwalk, CT: FASB, February.

Financial Accounting Standards Board [FASB] (2024). *2024 GAAP Financial Reporting Taxonomy.* Norwalk, CT: FASB.

Gahng, M., Ritter, J.R. and Zhang, D. (2023). SPACs. *Review of Financial Studies*, 36(9), 3463–3501.

Giacomini, R. and White, H. (2006). Tests of conditional predictive ability. *Econometrica*, 74(6), 1545–1578.

Grice, J.S. and Ingram, R.W. (2001). Tests of the generalizability of Altman's bankruptcy prediction model. *Journal of Business Research*, 54(1), 53–61.

Hand, D.J. (2006). Classifier technology and the illusion of progress. *Statistical Science*, 21(1), 1–14.

Hanley, J.A. and McNeil, B.J. (1982). The meaning and use of the area under a receiver operating characteristic (ROC) curve. *Radiology*, 143(1), 29–36.

Harvey, C.R. (2017). Presidential address: the scientific outlook in financial economics. *Journal of Finance*, 72(4), 1399–1440.

Hastie, T., Tibshirani, R. and Friedman, J. (2009). *The Elements of Statistical Learning: Data Mining, Inference, and Prediction.* 2nd ed. New York: Springer.

Hillegeist, S.A., Keating, E.K., Cram, D.P. and Lundstedt, K.G. (2004). Assessing the probability of bankruptcy. *Review of Accounting Studies*, 9(1), 5–34.

Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2), 65–70.

Hosmer, D.W. and Lemeshow, S. (1980). Goodness of fit tests for the multiple logistic regression model. *Communications in Statistics – Theory and Methods*, 9(10), 1043–1069.

Kish, L. (1965). *Survey Sampling.* New York: Wiley.

Menon, A.K., van Rooyen, B., Ong, C.S. and Williamson, R.C. (2015). Learning from corrupted binary labels via class-probability estimation. In *Proceedings of the 32nd International Conference on Machine Learning*, PMLR 37, 125–134.

Mensah, Y.M. (1984). An examination of the stationarity of multivariate bankruptcy prediction models: a methodological study. *Journal of Accounting Research*, 22(1), 380–395.

Merton, R.C. (1974). On the pricing of corporate debt: the risk structure of interest rates. *Journal of Finance*, 29(2), 449–470.

Ohlson, J.A. (1980). Financial ratios and the probabilistic prediction of bankruptcy. *Journal of Accounting Research*, 18(1), 109–131.

Olken, B.A. (2015). Promises and perils of pre-analysis plans. *Journal of Economic Perspectives*, 29(3), 61–80.

Satterthwaite, F.E. (1946). An approximate distribution of estimates of variance components. *Biometrics Bulletin*, 2(6), 110–114.

Shimodaira, H. (2000). Improving predictive inference under covariate shift by weighting the log-likelihood function. *Journal of Statistical Planning and Inference*, 90(2), 227–244.

Shumway, T. (2001). Forecasting bankruptcy more accurately: a simple hazard model. *Journal of Business*, 74(1), 101–124.

Siddiqi, N. (2006). *Credit Risk Scorecards: Developing and Implementing Intelligent Credit Scoring.* Hoboken, NJ: Wiley.

Stein, R.M. (2005). The relationship between default prediction and lending profits: integrating ROC analysis and loan pricing. *Journal of Banking & Finance*, 29(5), 1213–1236.

Stein, R.M. (2007). Benchmarking default prediction models: pitfalls and remedies in model validation. *Journal of Risk Model Validation*, 1(1), 77–113.

Steyerberg, E.W. (2019). *Clinical Prediction Models: A Practical Approach to Development, Validation, and Updating.* 2nd ed. Cham: Springer.

Sugiyama, M., Krauledat, M. and Müller, K.-R. (2007). Covariate shift adaptation by importance weighted cross validation. *Journal of Machine Learning Research*, 8, 985–1005.

Tasche, D. (2008). Validation of internal rating systems and PD estimates. In G. Christodoulakis and S. Satchell (eds.), *The Analytics of Risk Model Validation*, chapter 11. Amsterdam: Elsevier Academic Press.

Van Calster, B., McLernon, D., van Smeden, M., Wynants, L. and Steyerberg, E.W. (2019). Calibration: the Achilles heel of predictive analytics. *BMC Medicine*, 17, 230.

West, K.D. (1996). Asymptotic inference about predictive ability. *Econometrica*, 64(5), 1067–1084.

XBRL US (2024). Data Quality Committee rule DQC_0181: Interest expense operating and nonoperating. Final rule for the 2024 taxonomy, effective 31 August 2024. https://xbrl.us/data-rule/dqc_0181

Yurdakul, B. and Naranjo, J. (2020). Statistical properties of the population stability index. *Journal of Risk Model Validation*, 14(4), 89–100.

Zmijewski, M.E. (1984). Methodological issues related to the estimation of financial distress prediction models. *Journal of Accounting Research*, 22(Supplement), 59–82.

## Appendix A. Variable definitions, the fitted model, and symbols

This appendix gives what a reader needs to compute a probability by hand: the rule behind each line item, the groups of each transform and the fitted score of the 2012–2018 fit. Table A5 lists the symbols of the paper. The replication package holds the fitted values in machine-readable form, the code that reads each line item and a calculator that runs the same steps.

### A.1 Line items

Table A1 defines each symbol of equations (2), (3) and (7). All figures are in U.S. dollars, as first reported. A missing item is never read as zero, except the operating lease liability. The replication package lists the tags behind each item, in the order they are read.

**Table A1. Variable definitions**

| Symbol | Item | Rule where a report does not tag the item directly |
|---|---|---|
| $\mathrm{OL}$, $\mathrm{OL}^c$ | Operating lease liability, and its current part | Read as zero where the report gives none. |
| $A$ | Total assets minus $\mathrm{OL}$ | — |
| $\mathrm{TL}$ | Total liabilities minus $\mathrm{OL}$ | Total liabilities are the reported figure. Where a report gives none, or gives zero against a derived figure above 1% of total assets, they are total liabilities and equity minus total equity, and they then include temporary equity. |
| $\mathrm{CL}$ | Current liabilities minus $\mathrm{OL}^c$ | — |
| $\mathrm{CA}$ | Current assets | — |
| $\mathrm{BOR}$ | Borrowings | The combined figure; where a report gives none, long-term debt plus short-term borrowings. |
| $\mathrm{NI}$ | Net income | The parent's figure, or the group's where the parent's is not reported. |
| $\mathrm{NI}_{-1}$ | Net income of the previous fiscal year | Taken from the report for the year that ended 330 to 400 days earlier, as first reported. |
| $\mathrm{OP}$ | Operating profit | Pre-tax income plus interest expense where operating profit is not reported. |
| $\mathrm{DA}$ | Depreciation and amortization | — |
| $\mathrm{INT}$ | Interest expense | — |
| $\mathrm{RE}$ | Retained earnings | — |
| $\mathrm{EQ}$ | Book equity | The parent's figure, or the group's where the parent's is not reported. |

*Note. The items are read from the machine-readable figures of each annual report. A dash marks an item with no such rule: it is missing where the report carries none of its tags.*

### A.2 Missing values, bounds and caps

An input of equation (3) is missing where an item it needs is missing or where its denominator is not above zero. $x_3$ and $x_4$ are also missing where borrowings or interest expense is negative. $x_3$ equals +1 or −1 where the report states borrowings of zero, and $x_4$ equals +1 or −1 where it states interest expense of zero. Each input is capped at the 1st and 99th percentiles of the development firm-years. A cap cannot change a probability, because the transform depends only on the group a value falls in.

### A.3 The groups of each transform

The groups of equation (5) are cut on the development firm-years. The limit between two neighboring groups lies halfway between the highest development value of the lower group and the lowest development value of the upper group. A value equal to a limit goes to the lower group. A value below the first limit is in group 1, and a value above the fourth is in group 5. A missing value takes the value of the missing group. Table A2 gives the limits, Table A3 the transform values $w_{jm}$ and Table A4 the counts $n^{1}_{jm}$ and $n_{jm}$.

**Table A2. The limits between groups**

| Input | Group 1 ends at | Group 2 ends at | Group 3 ends at | Group 4 ends at |
|---|---:|---:|---:|---:|
| $x_1$ Return on assets | −0.2845 | −0.0222 | 0.0312 | 0.0738 |
| $x_2$ Leverage | 0.2663 | 0.4513 | 0.6144 | 0.8094 |
| $x_3$ EBITDA to borrowings | −0.0400 | 0.1795 | 0.2913 | 0.4954 |
| $x_4$ Interest cover | −0.8839 | 0.4358 | 0.8041 | 0.9333 |
| $x_5$ Working capital to assets | −0.0086 | 0.1071 | 0.2540 | 0.4612 |
| $x_6$ Change in net income | −0.4013 | −0.0659 | 0.0752 | 0.3307 |

*Note. Development firm-years. Each limit is the midpoint between the highest development value of one group and the lowest of the next. The inputs are pure ratios and have no unit.*

**Table A3. The transform value of each group, $w_{jm}$**

| Input | Group 1 | Group 2 | Group 3 | Group 4 | Group 5 | Missing |
|---|---:|---:|---:|---:|---:|---:|
| $x_1$ Return on assets | 1.030 | 0.522 | −1.418 | −2.259 | −2.061 | 0.295 |
| $x_2$ Leverage | −1.775 | −1.051 | −0.930 | −0.089 | 1.187 | −0.515 |
| $x_3$ EBITDA to borrowings | 1.421 | 0.580 | −1.178 | −2.122 | −1.543 | −0.296 |
| $x_4$ Interest cover | 0.832 | 1.127 | −1.265 | −2.974 | −2.476 | −0.342 |
| $x_5$ Working capital to assets | 0.903 | 0.019 | −0.360 | −0.665 | −0.809 | −0.911 |
| $x_6$ Change in net income | 0.560 | −0.011 | −0.426 | −0.232 | −0.268 | 0.041 |

*Note. Development firm-years. Each value is equation (5) with $\nu = 200$. A positive value marks a group whose share of default firm-years is above that of all development firm-years, and a negative value one below it. The sign is reversed from the scorecard convention of Siddiqi (2006), so a positive value marks a riskier group.*

**Table A4. Default firm-years and firm-years in each group, $n^{1}_{jm}$ of $n_{jm}$**

| Input | Group 1 | Group 2 | Group 3 | Group 4 | Group 5 | Missing |
|---|---:|---:|---:|---:|---:|---:|
| $x_1$ Return on assets | 118 of 5,379 | 71 of 5,378 | 9 of 5,379 | 3 of 5,378 | 4 of 5,379 | 13 of 1,200 |
| $x_2$ Leverage | 6 of 5,506 | 14 of 5,506 | 16 of 5,505 | 39 of 5,506 | 141 of 5,506 | 2 of 564 |
| $x_3$ EBITDA to borrowings | 84 of 2,527 | 36 of 2,526 | 5 of 2,527 | 1 of 2,526 | 3 of 2,527 | 89 of 15,460 |
| $x_4$ Interest cover | 67 of 3,684 | 90 of 3,684 | 7 of 3,684 | 0 of 3,684 | 1 of 3,684 | 53 of 9,673 |
| $x_5$ Working capital to assets | 105 of 5,432 | 43 of 5,432 | 29 of 5,432 | 21 of 5,432 | 18 of 5,432 | 2 of 933 |
| $x_6$ Change in net income | 61 of 4,433 | 34 of 4,432 | 22 of 4,433 | 27 of 4,432 | 26 of 4,433 | 48 of 5,930 |

*Note. The 28,093 development firm-years. The five groups of an input are equal in count among the firm-years that have a value. EBITDA to borrowings needs operating profit, depreciation and amortization, and borrowings. 15,460 of the development firm-years have no value for it, because one of the three is missing or borrowings are negative.*

**Table A5. Symbols**

| Symbol | Meaning | Where |
|---|---|---|
| $y_i$, $y_i^{\tau}$ | Default flag, dated at filing and at fiscal year end | Equations (1) and (12) |
| $t_i$, $\Omega_i$ | Filing date, default dates | Section 3.2 |
| $\tau_i$ | Fiscal year end | Section 5.2 |
| $x_j$, $w_j$, $w_{jm}$ | Input $j$, its transform, the value of group $m$ | Equations (3) to (5) |
| $\tilde p_{jm}$, $\bar p$, $\nu$ | Smoothed group default share; base share; prior weight | Equation (4) |
| $s_i$, $\beta_j$ | Linear score and its coefficients | Equation (6) |
| $S_d$, $S_h$; $P_d$, $P_h$ | Development and holdout samples; their distributions | Section 5.1 |
| $f_d$, $f^{\mathrm{cv}}_d$, $f^{\mathrm{cv}}_h$, $f_\tau$ | 2012–2018 fit; cross-validated fits; year-end fit | Sections 5.1 and 5.2 |
| $\theta(f, P)$, $\mathrm{AR}$ | Accuracy ratio in a population and in a sample | Equations (8) and (14) |
| $\Gamma$, $\Pi$, $G$ | Decline in accuracy, population term, re-estimation gain | Equation (9) |
| $\bar\Gamma$; $\mathcal{V}_d$, $\mathcal{V}_h$ | Expected decline of the fitting procedure; draws of years | Equation (10) |
| $G^{*}$, $\Gamma^{*}$, $D$ | Gain of a single refit; decline from $D$; expected accuracy of fits on four fifths of the development registrants | Equation (11) |
| $z$, $\psi$, $\tilde P$ | Covariates of $\psi$; density ratio; reweighted distribution | Section 7.3 |
| $\Gamma_w$; $c$, $P^{w}_h$ | Reweighted decline; cell of a firm-year; holdout distribution with the development mix of cells | Section 7.3 |
| $O_v$, $E_v$, $V$ | Observed and predicted defaults of year $v$; years | Equation (15) |
| $\hat\phi$, $\kappa$ | Dispersion; whether the level is fitted | Equation (15) |
| $a$, $b$ | Calibration intercept and slope | Equation (16) |
| $\rho$; $\mathrm{AR}_{\mathrm{LN}}$, $\mathrm{AR}_{\mathrm{MN}}$ | Recall; accuracy ratios of listed and missed defaults | Equation (18) |

*Note. Sections and equations are those of the paper. Symbols used only in the Internet Appendix are defined there.*

### A.4 The fitted score

With $w_j$ short for $w_j(x_j)$, the fitted score of equation (6) is

$$s = -4.955 + 0.542 w_1 + 0.669 w_2 + 0.448 w_3 + 0.449 w_4 + 0.169 w_5 + 0.261 w_6. \tag{A1}$$

The probability is $1 / (1 + e^{-s})$. The score can take a limited number of values, because each input has six groups. The lowest probability the fitted model can return is 0.05 per 1,000 and the highest is 103 per 1,000.

To compute a probability by hand: form the six inputs of equation (3) from the line items of Table A1; find the group of each input in Table A2, or take the missing group; read the six transform values from Table A3; and apply equation (A1).

Table A5 lists each symbol of the paper once, with the place where it is defined; terms are defined in the text where they are first used.

<header class="ia"><h1>Internet Appendix</h1><p class="sub">to &ldquo;How much of a default model&#x27;s accuracy survives six years it never saw&rdquo;</p><p class="who">Vivek Raj Anand</p><p class="when">December 2026</p></header>

*This Internet Appendix accompanies the paper and is lettered apart from its printed Appendix A. Its sections, IA.A to IA.N, follow the order in which the paper first cites them; its tables and equations carry the letter of their section. Sections, tables and equations without the prefix IA are those of the paper. It has its own list of references.*

## Internet Appendix IA.A. The default events, the sample and the inputs

Subsections IA.A.1 to IA.A.3 support Table 1 and the audit of the labels in Section 3.1. Subsection IA.A.4 gives the sample waterfall and the summary statistics of the inputs of Section 3.

The default event of this paper is narrower than the definitions that lenders, regulators and researchers use, which is why missed payments and distressed exchanges matter. Regulators treat a borrower more than 90 days past due, or unlikely to pay, as in default, with a distressed restructuring a sign of the latter (BCBS, 2006, paragraphs 452–453); rating agencies treat a distressed exchange as equivalent to a default (S&P, 2009); academic studies of corporate failure count bankruptcy filings together with performance delistings and default ratings (Campbell, Hilscher and Szilagyi, 2008).

### IA.A.1 Subsidiaries, schemes, start dates and one duplicate

Five subsidiaries pass the 80% test; all are small (the largest had total assets of USD 121 million), and one, DarkPulse, sits at 81%. For 42 subsidiary-only candidate events the asset figures needed for the test do not exist (for five, because they are too recent to have a later annual report), and these are set aside. Atlas Financial's note exchange under a Cayman scheme names no liquidator or winding-up and is removed. Involuntary petitions count as starts on the day they are filed, so Luxeyard and China Natural Gas, both involuntary, remain default events. A start date stated in the text is used however old: W.R. Grace is dated at its petition of 2 April 2001, not at its 2014 filing on the plan taking effect (the 2010 window applies to filings, not start dates), and so has no usable annual report. One duplicate can be counted either way: counting Positron's 2016 event as a non-event rather than a duplicate gives 25 duplicates and 100 non-events, and the default-event count is unchanged.

### IA.A.2 The error rate of the candidate labels: the estimate of 2.9% and its bounds

The audit is a stratified random sample of the 912 labels. One reader, the author, coded every label and read the audit sample; a second coder is not available, so the audit measures one reader's consistency with the codebook, not agreement between readers. There are two strata, routine and unusual, indexed by $l$. Their sizes $T_l$ are 770 and 142 ($T = 912$), their random draws $n_l$ are 59 and 15, and their wrong labels $e_l$ are 2 and 0. Let $p_l$ be the share of wrong labels in stratum $l$, so that the share of wrong labels among all labels is $p = \sum_l (T_l/T)\,p_l$. The estimator is

$$\hat p = \sum_l \frac{T_l}{T}\,\frac{e_l}{n_l} = 0.8443 \times \frac{2}{59} = 2.86\%. \tag{IA.A1}$$

The upper limit for one stratum is the one-sided limit of Clopper and Pearson (1934),

$$U(e, n) = F^{-1}_{\mathrm{Beta}}(0.95;\, e+1,\, n-e), \tag{IA.A2}$$

the 0.95 quantile of the Beta$(e+1, n-e)$ distribution, which gives $U(2,59) = 10.29\%$ and $U(0,15) = 18.10\%$. Whenever $p_l \le U(e_l, n_l)$ in both strata,

$$p \le \sum_l \frac{T_l}{T}\,U(e_l, n_l) = 0.8443 \times 10.29\% + 0.1557 \times 18.10\% = 11.51\%. \tag{IA.A3}$$

Each limit fails with probability at most 5%, so by the union (Bonferroni) bound both hold, and the bound of equation (IA.A3) with them, with probability at least 90%. With the 0.975 quantile in equation (IA.A2), $U(2,59) = 11.71\%$ and $U(0,15) = 21.80\%$, and the bound is 13.29% with probability at least 95%.

Draws were made without replacement; for these stratum and sample sizes the exact hypergeometric probability that a limit falls below its stratum's true rate is at most 4.4%, so the binomial limits are conservative. The 15 unusual draws were taken in fixed numbers for each kind of label, so treating them as one simple random sample is an approximation. Counting only the one error that changes whether a default event is counted, the estimate is 1.43% and the bound 9.40%. Both errors found have since been corrected. $\hat p$ and its bounds estimate the error rate of the 912 labels as they stood before the audit; the labels used carry two fewer known errors. The audit can find a wrong label only among candidate events, so it says nothing of defaults that produced none (Internet Appendix IA.M and Section 8).

### IA.A.3 The 31 labels with no date, and the intentions to file

The 31 were re-read against the excerpt used for the first label plus the petition sentences selected from the rest of each 8-K, not each whole filing. Of the six intention-only candidate events, four were re-dated to petitions filed 3 to 42 days later (PG&E, Uni-Pixel, Ecology Coatings and Cyren); two (CSA Holdings and Worthington Energy) show no later petition and are set aside. In 17 of the 31, the filing states a start date that the excerpt-based label lacked. In 16 of them the excerpt was cut before the petition sentence, or Item 1.03 referred to another item of the same filing. The 17th (Diebold) was a slip in a correction made by hand. Crossroads Systems' 2017 filing is one: its Item 1.03 only incorporates Item 1.01 by reference, and the excerpt shows just an exhibit list with a prepackaged Chapter 11 plan dated 13 August 2017; the sentence reporting the petition, filed that same day, appears elsewhere in the filing. The other eight report a proceeding that has started but state no start date in the text read; each is dated at the report date of its 8-K.

### IA.A.4 The sample waterfall and the inputs

Table IA.A1 applies the sample rules of Section 3.2 one at a time, from the statement panel to the sample. Table IA.A2 summarizes the six inputs on the development firm-years.

**Table IA.A1. The sample waterfall**

| Step | Firm-years | Share removed (%) | Default firm-years | Registrants |
|---|---:|---:|---:|---:|
| All firm-years of the statement panel | 93,789 |  | 554 | 13,929 |
| Filed on or before 19 November 2025 | 88,314 | 5.8 | 536 | 13,475 |
| Filed on or after 1 January 2012 | 86,021 | 2.6 | 532 | 13,372 |
| Not 0–730 days after own default event | 85,732 | 0.3 | 532 | 13,364 |
| Not 365 days before to 730 days after a set-aside event | 85,702 | 0.03 | 532 | 13,360 |
| Not 365 days before to 730 days after a second registrant's event | 85,673 | 0.03 | 532 | 13,356 |
| Industry code recorded | 85,275 | 0.5 | 532 | 13,176 |
| Industry code outside 6000–6799 | 64,379 | 24.5 | 494 | 9,722 |
| Total assets at least USD 1 million | 55,333 | 14.1 | 481 | 8,309 |
| Full-year income statement (the sample) | 54,810 | 0.9 | 478 | 8,269 |
| *Memorandum: the sample by period* |  |  |  |  |
| Development firm-years, 2012–2018 | 28,093 |  | 218 |  |
| Gap, 2019, used for nothing | 3,690 |  | 41 |  |
| Holdout firm-years, 2020–2025 | 23,027 |  | 219 |  |

*Note. Each line applies one rule to the firm-years left by the line above; the share removed is of the firm-years of the line above. A default firm-year has $y_i = 1$ in equation (1). The first line counts the default firm-years of the whole panel as built, including 18 among firm-years filed after 19 November 2025, whose outcome windows were still open; those firm-years are used for nothing here. The memorandum rows divide the sample by observation year; a registrant can appear in more than one period.*

**Table IA.A2. Summary statistics of the six inputs, development firm-years**

| Input | Firm-years with a value | Share missing (%) | Mean | Standard deviation | 25th percentile | Median | 75th percentile |
|---|---:|---:|---:|---:|---:|---:|---:|
| $x_1$ Return on assets | 26,893 | 4.3 | −0.215 | 0.675 | −0.173 | 0.012 | 0.061 |
| $x_2$ Leverage | 27,529 | 2.0 | 0.647 | 0.637 | 0.316 | 0.534 | 0.743 |
| $x_3$ EBITDA to borrowings | 12,633 | 55.0 | 0.186 | 0.459 | 0.073 | 0.228 | 0.425 |
| $x_4$ Interest cover | 18,420 | 34.4 | 0.223 | 0.805 | −0.795 | 0.699 | 0.909 |
| $x_5$ Working capital to assets | 27,160 | 3.3 | 0.150 | 0.513 | 0.018 | 0.176 | 0.399 |
| $x_6$ Change in net income | 22,163 | 21.1 | −0.016 | 0.525 | −0.276 | 0.012 | 0.232 |

*Note. The 28,093 development firm-years (observation years 2012–2018). Each input is defined in equation (3) and capped at the 1st and 99th percentiles of the development firm-years. Statistics are over the firm-years that have a value; the third column is the share that have none. The inputs are ratios and have no unit.*

## Internet Appendix IA.B. The analysis plan: rules and departures

### IA.B.1 What the plan fixed and how the test departed from it

The plan of 30 November 2026 fixed, before the holdout evaluation, the statistics, the rule by which each would be read and the sentence each outcome would produce (Table IA.B1); the holdout default flags were kept out of every script of the final pipeline until one run of the test script, the holdout evaluation. Pre-analysis plans limit the choices made after seeing outcomes (Olken, 2015; Christensen and Miguel, 2018; Harvey, 2017), including in observational studies (Burlig, 2018; Fafchamps and Labonne, 2017; Anderson and Magruder, 2017), but cannot guarantee that no choice was made (Banerjee et al., 2020). This plan departs from a blind one in four ways.

First, on 28 November 2026 an early version of the test pipeline ran on the holdout firm-years and read their flags. Its output files, which existed when the plan was written, hold every statistic the plan later named, with a different seed. I had seen none of these results when I fixed the plan, but the record cannot show that working notes did not draw on them. Second, the yearly counts of holdout default firm-years (45, 5, 30, 66, 52 and 21) had been printed by the sample script, so the numerator of the O/E ratio was known when its range was fixed; the ranking and the slope were less exposed. Third, the run contradicted one sentence written in advance, on the width of the 2021 interval, which Section 6.4 corrects; after the evaluation I also shortened the plan's wording and added two sentences, and the replication notes give the original wording. Fourth, later scripts used the holdout outcomes again for post hoc analyses that no rule fixed in advance. The paper therefore marks the planned results, the smaller set, and every result not so marked is post hoc (Internet Appendix IA.G).

**Table IA.B1. Reading rules of the plan of 30 November 2026**

| Quantity | Statistic | Rule |
|---|---|---|
| Ranking on all holdout firm-years | Accuracy ratio and its 95% interval | The interval lies below 0.745: the model ranks the later years less well. It contains 0.745: no loss of ranking is found. It contains zero: the ranking cannot be told from chance. |
| Model against Z″ | Difference in accuracy ratio on the holdout firm-years that have a Z″ | The interval lies above zero: the model ranks better. It contains zero: the two cannot be told apart. |
| Lease adjustment | Z″ with the adjustment minus Z″ without it | The same rule on the sign of the interval. |
| Continuing and new registrants | Two accuracy ratios | The two intervals do not overlap: the groups differ. Otherwise they cannot be told apart. |
| Bias of fiscal-year-end dating | Dating bias of equation (13); expected sign positive | The interval lies above zero: the year-end evaluation flatters its own model. |
| Effect of fiscal-year-end dating on the fit | Fit effect of equation (13) | The interval contains zero: the harm lies in the evaluation and not in the model. |
| Share captured | Default firm-years in the riskiest tenth and fifth, model and Z″ | Reported with no comparison drawn. |
| O/E ratio (not fixed blind) | Observed over predicted default firm-years | It holds if it lies from 0.5 to 1.5. Where it lies against 0.8 to 1.2 is a description. |
| Calibration bands | Observed against predicted in bands 9 and 10; bands 1 to 4 pooled | The two top bands err in opposite directions: the pattern of a slope away from 1, left to the calibration fit. Otherwise: no error that cancels. A description. |
| Calibration slope | Slope of equation (16) | Below 0.8 or above 1.25: re-estimate the model. Between them: recalibrate at most. |
| Results by observation year | Accuracy ratio and interval for each year | Reported with no conclusion drawn. |

*Note. The rules of the plan, in shortened wording. An interval is the 95% percentile interval from 2,000 resamples of registrants. The limits 0.8 and 1.25 on the slope are symmetric in the logarithm. Section 6 applies the rules one at a time. The slope rule, read at the point estimate, calls for re-estimation, but the slope's interval contains 0.8 and is likely too narrow, so that conclusion is not supported; Section 7.6 finds that a refit brings the slope near 1 on the holdout years themselves and ranks them no better. With simultaneous intervals (Table IA.B2), the dating bias's interval and the two groups' intervals no longer support their conclusions.*

### IA.B.2 The decision rules and simultaneous intervals

The plan read each of its interval rules one at a time, and its rule for the accuracy ratio compares the holdout interval with the point 0.745, although the development figure has a standard error of 0.020; the paper therefore reports the paired interval of the decline instead. When $J$ intervals are read together, each can be widened so that all $J$ cover their targets with a probability of at least 95% under a normal approximation (Dunn, 1961):

$$\hat\zeta_\ell \pm z_{1 - \alpha/(2J)}\; \widehat{se}_\ell, \qquad \ell = 1, \dots, J, \tag{IA.B1}$$

where $\hat\zeta_\ell$ is the estimate of interval $\ell$, $\widehat{se}_\ell$ its resampling standard error, $z_q$ the $q$ quantile of the standard normal distribution and $\alpha = 0.05$. The family is the seven intervals that the plan's six interval rules read, the rule on the registrant groups reading two, so the multiple is 2.690. The adjustment is post hoc, but its family was fixed before the holdout evaluation. In Table IA.B2 the model still ranks better than Z″, but the simultaneous interval of the dating bias contains zero and those of the two registrant groups overlap, so the plan's rule can no longer tell the groups apart. The paired decline, widened by the same multiple, is 0.005 to 0.175. The simultaneous intervals rest on a normal approximation, because the resampling draws were not saved.

**Table IA.B2. The seven intervals of the plan's decision rules, one at a time and simultaneous**

| Interval | Estimate | Standard error | 95% interval | Simultaneous, *J* = 7 |
|---|---:|---:|---:|---|
| Accuracy ratio, all holdout firm-years | 0.654 | 0.025 | [0.606, 0.701] | 0.588 to 0.720 |
| Accuracy ratio, continuing registrants | 0.713 | 0.028 | [0.657, 0.765] | 0.638 to 0.787 |
| Accuracy ratio, new registrants | 0.512 | 0.050 | [0.409, 0.603] | 0.378 to 0.646 |
| Model minus Z″ | 0.097 | 0.030 | [0.037, 0.153] | 0.017 to 0.176 |
| Lease adjustment: with minus without | −0.003 | 0.005 | [−0.015, 0.005] | −0.017 to 0.011 |
| Dating bias | 0.025 | 0.013 | [0.002, 0.052] | −0.009 to 0.059 |
| Fit effect | −0.004 | 0.004 | [−0.011, 0.004] | −0.014 to 0.007 |
| *Memorandum, outside the family* |  |  |  |  |
| The paired decline | 0.090 | 0.032 | [0.028, 0.153] | 0.005 to 0.175 |

*Note. Holdout firm-years, as in Tables 4 and 5. The last column is equation (IA.B1) with $J = 7$, the estimate plus or minus 2.690 standard errors, from unrounded values. The memorandum row is the decline of Section 6.1, widened by the same multiple for comparison; its standard error is that of the paired resamples of registrants of both periods.*

## Internet Appendix IA.C. Comparisons not made

Several comparisons that this table first listed were later made post hoc (Internet Appendix IA.G); one, the flag for entry through a special-purpose acquisition company, stays in the table as row (n). Twenty-two comparisons would require re-using the holdout outcomes, and whether to make them is not yet decided. Table IA.C1 lists them, (a) to (w) without (n), with two checks that need no holdout outcome.

**Table IA.C1. Comparisons not made**

| Comparison | What it would show | Holdout outcomes |
|---|---|---|
| (a) The joint pipeline bootstrap, folds assigned by original registrant | The covariance of the two sides of the unconditional interval (Section 7.1) | Needed |
| (b) The re-estimated benchmarks on common holdout firm-years | Whether the benchmarks differ on the same firm-years (Internet Appendix IA.H) | Needed |
| (c) The holdout accuracy ratio with the 59 firm-years near unresolved events kept, labeled each way | The effect of the two rules that use information dated after the filing (Section 3.2) | Needed |
| (d) Holdout calibration-in-the-large | A test of the level, which the O/E ratio only describes (Section 6.3) | Needed |
| (e) The refits on the holdout years over many assignments to folds | The variance that the assignment adds to the gain (Table IA.E2) | Needed |
| (f) The filing exits with post-default last reports excluded in both periods | Whether exits are as common, and ranked alike, without defaults | Needed |
| (g) Percentile versions of the seven simultaneous intervals | Whether the normal approximation of Internet Appendix IA.B.2 matters | Needed |
| (h) The registrants that stop filing matched to bankruptcy dockets | A more powerful audit of recall (Internet Appendix IA.M) | Needed |
| (i) An interval for the holdout calibration slope that resamples years | Whether the slope's conclusion survives the variation between years (Section 6.3) | Needed |
| (j) Every Item 2.04 report of all registrants, read | Whether accuracy declines as far for a broader event (Section 8) | Needed |
| (k) Table 9's reweighting and the accuracy by CIK vintage, rebuilt with the accession dating | Whether the sparser dating edge moves those figures (Section 7.3) | Needed |
| (l) The decline in lending profit from the holdout ROC curve | What the decline costs a lender (Section 1) | Needed |
| (m) An interval for the logit alone refitted through the 2012–2018 transforms (Table IA.N1) | Whether reweighting the transforms can be told from the 2012–2018 fit | Needed |
| (n) A flag for entry through a special-purpose acquisition company | Its share of the difference between the registrant groups: about a quarter as a point estimate, with an interval for the change that contains zero (Internet Appendix IA.J.6) | Made post hoc |
| (o) The 235 of 787 default events with no annual report in the 365 days before, by period | Whether the model reaches a smaller share of later defaults (Section 8) | Needed |
| (p) Intervals for the declines of the benchmarks (Table 11) | Whether those declines can be told apart (Section 7.5) | Needed |
| (q) The holdout side refitted with firm-years or years resampled, and with Bayesian weights | The holdout year component and its duplicated-observation part (Internet Appendix IA.E) | Needed |
| (r) The refits on the holdout years refitted on each resample | An interval for the population term that includes the variance of refitting (Section 7.1) | Needed |
| (s) Paired differences between the three parts of Table IA.J2 | Whether the shortfall of new registrants differs by kind of pair (Internet Appendix IA.J.5) | Needed |
| (t) A stacked logit of both periods on cross-fitted transforms (Table IA.N2) | Whether the weight on interest cover differs once both periods use cross-fitted transforms (Section 7.6) | Needed |
| (u) Intervals for the change that the substitution of interest paid removes | Whether "about a third" can be told from none or all of it (Section 7.6) | Needed |
| (v) Percentile-based $p$-values for the post hoc results of Table IA.G1 | Whether the adjusted results survive skewed resampling distributions | Needed |
| (w) A refit on the earlier holdout years scored on the later ones | Whether a refit stays calibrated out of time (Section 7.6) | Needed |
| The company-facts files of 2024 and 2025, searched for two interest tags the panel does not store | Whether the move to those tags explains the missing interest cover of 2025 (Section 3.3) | Not needed |
| An audit of filing dates | Whether the dates that define each firm-year are those of the filings | Not needed |

*Note. Any of rows (a) to (w) made now would be post hoc. The rows were re-lettered when the comparisons named above left the table; the scripts listed in the replication notes cite the earlier letters, under which rows (m) and (n) were (p) and (q).*

## Internet Appendix IA.D. The first fit and the uncertainty of the transforms

### IA.D.1 The first fit

Table IA.D1 reports the first fit, on the seven inputs fixed before it, whose wrong-signed indicator the rule of Section 4.2 dropped; it uses no holdout outcome. The indicator's coefficient is −0.167 (standard error 0.105). That fit's Akaike criterion, 2,077.7, is slightly below the second fit's 2,078.4, so the drop followed the rule, not the fit.

**Table IA.D1. The first fit, on seven inputs**

| Term | Coefficient | Clustered standard error | Odds multiplier |
|---|---:|---:|---:|
| Constant | −4.964 | 0.097 |  |
| Return on assets | 0.579 | 0.108 | 1.78 |
| Leverage | 0.745 | 0.094 | 2.11 |
| EBITDA to borrowings | 0.446 | 0.087 | 1.56 |
| Interest cover | 0.446 | 0.098 | 1.56 |
| Working capital to assets | 0.201 | 0.124 | 1.22 |
| Equity at or below zero (indicator) | −0.167 | 0.105 | 0.85 |
| Change in net income | 0.231 | 0.212 | 1.26 |
| Log-likelihood | −1,030.8 |  |  |
| Akaike information criterion | 2,077.7 |  |  |

*Note. The 28,093 development firm-years and 218 default firm-years; each input enters through its transform, equation (5), and the indicator through its own two-group transform. Standard errors are clustered by registrant. The Akaike criterion counts eight parameters; it is slightly lower than that of the second fit in Table 3, so the indicator was dropped by the sign rule fixed in advance, not for a better fit.*

### IA.D.2 Groups dominated by the prior and the uncertainty of the transforms

Ten of the 30 non-missing groups hold fewer than ten default firm-years, and only the three with 0 or 1 default firm-years are dominated by the prior: group 4 of interest cover has none in 3,684, so its value, −2.974, is the log-odds of about 1.6 pseudo-defaults in 3,884 against the base rate. Interest cover's group 2 lies 0.295 above its group 1, on 90 and 67 default firm-years, and the transform keeps that order. Table IA.D2 gives each input's group 1 to group 5 effect.

**Table IA.D2. The change in the score from group 1 to group 5 of each input**

| Input | $\Delta_j$ | Standard deviation, tables fixed | Standard deviation, tables refitted |
|---|---:|---:|---:|
| $w_1$ Return on assets | −1.675 | 0.332 | 0.371 |
| $w_2$ Leverage | 1.981 | 0.272 | 0.333 |
| $w_3$ EBITDA to borrowings | −1.329 | 0.268 | 0.297 |
| $w_4$ Interest cover | −1.484 | 0.333 | 0.288 |
| $w_5$ Working capital to assets | −0.289 | 0.216 | 0.220 |
| $w_6$ Change in net income | −0.216 | 0.181 | 0.172 |

*Note. $\Delta_j = \beta_j (w_{j5} - w_{j1})$, the change in the score of equation (6) from group 1 to group 5 of input $j$, negative where the risk falls as the input rises. Standard deviations over 1,000 resamples of development registrants, refitting the logit alone (tables fixed) or the tables and the logit together. Differences are computed from unrounded values. For interest cover the standard deviation is smaller with the tables refitted, because each resample's table absorbs that resample's group default rates, so the coefficient varies less (0.061 against 0.101).*

All six coefficients of Table 3 lie below 1, as expected when correlated transforms share the work (variance inflation factors 1.13 to 2.01). The fitted probability is bounded above by 10.3%, and 81 of the 54,810 firm-years of the sample sit at that ceiling. The clustered standard errors of Table 3 treat the transforms as known; refitting the logit on resampled registrants with the tables fixed gives standard deviations 1.02 to 1.05 times them, but refitting the tables too raises the median standard deviation of a firm-year's score from 0.265 to 0.378.

## Internet Appendix IA.E. The interval of the decline, its biases and checks inside the development years

This appendix supports Section 7.1.

### IA.E.1 The interval of the decline under each source of variance

Table IA.E1 extends Panel B of Table 9. Panel A holds the fits fixed. In Panel B the rows that resample holdout years with the fits fixed target a third estimand, $\Gamma_V = \mathrm{E}_{\mathcal{V}_h}[\theta(f^{\mathrm{cv}}_d, P_d) - \theta(f_d, P_{\mathcal{V}_h})]$, the decline of the fits in hand averaged over draws $\mathcal{V}_h$ of six holdout years, with $P_{\mathcal{V}}$ as in equation (10); they use the conservative multiple of the $t$ distribution with five degrees of freedom, 2.571.

The unconditional row refits the whole pipeline on every resample: 1,000 resamples of registrants and years for the holdout side, and a separate 2,000 for the development side with the folds assigned by original registrant, because in a joint bootstrap a registrant drawn twice can fall into two folds. Let $\hat s_{h,RY} = 0.0400$ and $\hat s_{h,R} = 0.0255$ be the standard errors of the refitted holdout accuracy ratio with registrants and years resampled and with registrants alone, and $\hat s_{d,RY} = 0.0397$ and $\hat s_{d,R} = 0.0217$ the same on the development side. On each side $k$ the year part is $\hat s_{k,Y}^2 = \hat s_{k,RY}^2 - \hat s_{k,R}^2$. A bootstrap over $V$ years understates the variance due to the years by about $(V - 1)/V$, so each year part is multiplied by $C_k = V_k/(V_k - 1)$:

$$\hat\Sigma = \hat s_{h,R}^2 + C_h\, \hat s_{h,Y}^2 + \hat s_{d,R}^2 + C_d\, \hat s_{d,Y}^2, \qquad C_h = 6/5, \quad C_d = 7/6. \tag{IA.E1}$$

The year parts, 68.4% of $\hat\Sigma$, are given five and six degrees of freedom, and the registrant parts are treated as exact. The approximation of Satterthwaite (1946) gives

$$\hat d = \frac{\hat\Sigma^2}{(C_h\, \hat s_{h,Y}^2)^2/5 + (C_d\, \hat s_{d,Y}^2)^2/6} = 23.5, \tag{IA.E2}$$

and the interval is the estimate plus or minus $2.066 \times 0.060$, −0.033 to 0.213. Zero lies inside it for any number of degrees of freedom.

The crossed design overstates the year part. Drawing registrants and years together is the pigeonhole bootstrap of Owen (2007), which is conservative for crossed data (McCullagh, 2000): to first order its year part is the year variance plus the firm-year variance, whereas two-way clustering (Cameron, Gelbach and Miller, 2011) counts the firm-year variance once. With the pipeline refitted, the crossed development variance also exceeds the sum of the three single designs by 0.00034, about half of it an artifact of duplicated observations (Internet Appendix IA.E.4). The other rows of Panel B remove parts of the year part, as their third column shows. Removing the firm-year variance a second time, as two-way clustering does, leaves the year component alone: on the development side 7/6 times 0.000307 minus 0.000456, or −0.0001, with an approximate 95% interval of −0.0003 to 0.0013, so seven years cannot say whether the year component is nil or large. The holdout year component would require re-using the holdout outcomes (Internet Appendix IA.C). The jackknife over years gives a narrower interval but was chosen after the results were known.

Holding the development accuracy ratio at its estimate, the population term has the percentile interval 0.040 to 0.134 over 2,000 resamples of holdout registrants, and the decline with the holdout reweighted to the development mix 0.025 to 0.139. The reweighting gives each holdout firm-year the development share of its cell (CIK vintage, fifth of log assets, industry division) over its holdout share, with 16% of holdout firm-years in cells holding no development firm-year; it moves the decline by 0.012 (−0.027 to 0.054). Its vintages date a CIK by the panel's annual-report edge, which puts 3,701 holdout firm-years at a vintage of 2019 or later, against 3,101 under the accession dating of Internet Appendix IA.J.

**Table IA.E1. The decline from the development accuracy ratio under each source of variance**

| Interval for the decline | Target | Year parts, holdout; development | Standard error | 95% interval | Method |
|---|---|---|---:|---:|---|
| *Panel A. Fits fixed* |  |  |  |  |  |
| Registrants resampled, both sides | $\Gamma$ |  | 0.032 | [0.028, 0.153] | Percentile |
| Development standard error by nested cross-validation | $\Gamma$ |  | 0.031 | [0.029, 0.152] | Normal |
| *Panel B. Other sources of variance* |  |  |  |  |  |
| Holdout years left out one at a time | $\Gamma_V$ |  | 0.031 | [0.011, 0.170] | $t_5$ |
| Holdout years resampled | $\Gamma_V$ |  | 0.029 | [0.015, 0.166] | $t_5$ |
| Years left out in both periods (jackknife) | $\bar\Gamma$ |  | 0.029 | [0.024, 0.156] | $t$, 9.4 df |
| Unconditional: registrants and years resampled, refitted | $\bar\Gamma$ | 0.00095 × 6/5; 0.00110 × 7/6 | 0.060 | [−0.033, 0.213] | $t$, 23.5 df |
| Firm-year variance removed once, holdout by proxy | $\bar\Gamma$ | 0.00030 × 6/5; 0.00065 × 7/6 | 0.047 | [−0.005, 0.186] | $t$, 41.3 df |
| Removed once; development under Bayesian weights | $\bar\Gamma$ | 0.00030 × 6/5; 0.000466 × 4/3 | 0.046 | [−0.002, 0.182] | $t$, 49.5 df |
| Removed once; development year variance alone | $\bar\Gamma$ | 0.00030 × 6/5; 0.000307 × 7/6 | 0.043 | [0.005, 0.176] | $t$, 72.2 df |
| Unconditional, no correction for the number of years | $\bar\Gamma$ | 0.00095; 0.00110 | 0.056 | [−0.026, 0.206] | $t$, 26.3 df |
| Unconditional, with the normal multiple | $\bar\Gamma$ | 0.00095 × 6/5; 0.00110 × 7/6 | 0.060 | [−0.027, 0.207] | Normal |
| Unconditional, percentile, development fixed | $\bar\Gamma$ |  |  | [0.022, 0.182] | Percentile |
| Unconditional, with the $t_5$ multiple | $\bar\Gamma$ | 0.00095 × 6/5; 0.00110 × 7/6 | 0.060 | [−0.063, 0.243] | $t_5$ |
| Holdout refitted, development scores fixed | $\bar\Gamma$ |  | 0.045 | [−0.002, 0.183] | $t$, 21.9 df |
| The 3,267 shared registrants (estimate 0.093) | $\Gamma$ |  | 0.057 | [−0.025, 0.197] | Percentile |

*Note. Every row but the last estimates the decline of 0.090 (0.745 minus 0.654, from unrounded values). $\Gamma_V$ is the decline of the fits in hand averaged over draws of six holdout years; $\bar\Gamma$ is the expected decline of the fitting procedure. The year parts are the variances that enter equation (IA.E1), with the factor applied to each; the registrant parts are $0.0255^2$ on the holdout side and $0.0217^2$ on the development side, $0.000477$ under Bayesian weights. Rows with a normal or $t_5$ multiple add the squared standard errors of the two sides; the $t$ rows use Satterthwaite's degrees of freedom. The shared-registrant row starts from those registrants' own cross-validated development accuracy ratio, 0.806, on 31 default firm-years, and is selected on survival.*

**Table IA.E2. Sources of variance and the intervals that include them**

| Source of variance | Included in | Measured where |
|---|---|---|
| Which registrants are sampled | Every interval in the paper | Resampling of registrants (Section 5.4) |
| Which years are observed | Rows of Table IA.E1 that resample years; both sides of the unconditional interval | Years resampled or left out, with the fits fixed or refitted (Section 7.1) |
| Estimation of the transforms and the logit | Refitted rows of Tables 9 and IA.E1; the last column of Table IA.D2 | Pipeline refitted on resamples (Sections 4.2 and 7.1; Internet Appendix IA.E.4) |
| Dependence of the two sides | No interval: the sides are combined as independent | Correlation 0.044 in the joint refitted bootstrap and −0.009 with the fits fixed |
| Assignment of registrants to the five parts | No interval | Development: standard deviation 0.003 over 25 assignments (Section 4.2) |
| Conditions of a new period | No interval | Not measurable from one period |

*Note. The conditional intervals target $\Gamma$ of equation (9); the rows of Table IA.E1 that resample holdout years with the fits fixed target $\Gamma_V$; the unconditional interval targets $\bar\Gamma$ of equation (10) and covers the first three sources on both sides. No interval covers the last three, so none is the full uncertainty about another period. The sides are dependent through the development sample and the 3,267 shared registrants; the joint refitted bootstrap behind the correlation of 0.044 has a leaking development side, and either correlation would change the standard error by about 2% at most.*

### IA.E.2 Biases, nested cross-validation and the jackknife over years

The adjusted re-estimation gain removes the first two biases of Table IA.E3. Each holdout fold was scored by a fit on development registrants with as many firm-years as the refit for that fold had (18,422 firm-years, of which 137 to 147 were default firm-years over 20 random draws), and the five scores were pooled as the refits' are. These fits score the holdout at 0.651 (0.643 to 0.657 over the draws), so the gain is 0.006, against 0.003 by equation (17). Three biases can be sized, as proxies, on development firm-years. Pooling five fits lowers the development accuracy ratio by 0.005 (0.745 against a within-fold mean of 0.750; −0.006 to −0.001 over eleven assignments). Training on 16/25 of the registrants instead of four fifths changes it by 0.001 (−0.005 to 0.008). In the rolling origins of Internet Appendix IA.E.3, the out-of-time change for registrants seen in training minus unseen ones runs from −0.067 to 0.010, each interval containing zero. If these carry over, the downward biases are each below 0.01 and the overlap effect is not detected.

**Table IA.E3. Biases of the estimates in equation (17)**

| Bias | Acts on | Direction | Effect on the estimated re-estimation gain |
|---|---|---|---|
| Smaller training sample: four fifths of the holdout firm-years | Holdout refits | Lowers their accuracy ratio | Understates it |
| Five fits pooled, each with its own scale | Holdout refits | Lowers their accuracy ratio | Understates it |
| Later firm-years help score earlier ones | Holdout refits | Raises their accuracy ratio | Overstates it |
| 71.1% of holdout firm-years from registrants seen in training | 2012–2018 fit | Raises its holdout accuracy ratio | Understates it, and understates the decline |
| Assignment of registrants to parts | Holdout refits | Variance, not bias | Omitted from the interval |

*Note. The direction of each bias is the direction it pushes the estimate. The first, second and fourth are sized on development data only, as proxies, in the text of this appendix. The first two are also removed on holdout firm-years by the adjusted gain of Section 7.1, where together they are worth 0.003. The third is not sized, so the net direction is unknown.*

The nested cross-validation of Bates, Hastie and Tibshirani (2024), over 200 random assignments of development registrants to five folds, gives a standard error of the development accuracy ratio of 0.0195, against 0.0196 from resampling registrants with the scores fixed; its Monte Carlo error allows a value up to 0.023, which would widen the paired interval of the decline to 0.024 to 0.157. Every holdout accuracy ratio with one year left out lies below the development figure (Table IA.E4).

**Table IA.E4. The holdout accuracy ratio with one observation year left out**

| Observation year left out | Default firm-years of that year | Accuracy ratio of the other five years |
|---|---:|---:|
| 2020 | 45 | 0.673 |
| 2021 | 5 | 0.654 |
| 2022 | 30 | 0.651 |
| 2023 | 66 | 0.662 |
| 2024 | 52 | 0.641 |
| 2025 (to 19 November) | 21 | 0.646 |
| None: all six holdout years | 219 | 0.654 |
| Jackknife standard error of the accuracy ratio |  | 0.024 |

*Note. Holdout firm-years scored by the 2012–2018 fit; each row computes the accuracy ratio of equation (14) on the other five years. The development cross-validated figure is 0.745.*

### IA.E.3 Checks inside the development years

Table IA.E5 repeats the design inside 2012–2018, with no holdout outcome used. For each origin year $o$ from 2013 to 2016, the years 2012 to $o$ play the development years, year $o + 1$ is skipped as 2019 is, and the years $o + 2$ to 2018 play the holdout years. Fitted on 2012 and 2013, the model declines by 0.081 (−0.014 to 0.167), close to the holdout's 0.090, and refitting recovers 0.039 (0.012 to 0.068). Fitted on three or more years, it declines by 0.015, 0.003 and −0.026, but every interval contains zero and two of the three also contain 0.090: with 27 to 98 later default firm-years, the windows cannot tell a decline of the holdout's size from none. Whether the holdout's decline is unusual for a fit on seven years cannot be settled with these data.

**Table IA.E5. The decline and its two terms inside the development years**

| Origin year $o$ | 2013 | 2014 | 2015 | 2016 |
|---|---:|---:|---:|---:|
| *Panel A. Windows and levels* |  |  |  |  |
| Origin years, fitted | 2012–2013 | 2012–2014 | 2012–2015 | 2012–2016 |
| Later years, scored | 2015–2018 | 2016–2018 | 2017–2018 | 2018 |
| Default firm-years in the origin years | 47 | 81 | 120 | 164 |
| Default firm-years in the later years | 137 | 98 | 54 | 27 |
| (a) Origin years, cross-validated fits on origin registrants | 0.781 | 0.754 | 0.741 | 0.750 |
| (b) Later years, one fit on all origin firm-years | 0.700 | 0.739 | 0.738 | 0.776 |
| (c) Later years, cross-validated fits on the later years alone | 0.739 | 0.751 | 0.724 | 0.633 |
| *Panel B. Differences* |  |  |  |  |
| Decline, $\Gamma$: (a) minus (b) | 0.081 | 0.015 | 0.003 | −0.026 |
| 95% interval | [−0.014, 0.167] | [−0.068, 0.098] | [−0.087, 0.098] | [−0.122, 0.089] |
| Population term, $\Pi$: (a) minus (c) | 0.043 | 0.003 | 0.017 | 0.118 |
| 95% interval | [−0.051, 0.123] | [−0.082, 0.089] | [−0.079, 0.119] | [−0.036, 0.294] |
| Re-estimation gain, $G$: (c) minus (b) | 0.039 | 0.012 | −0.014 | −0.144 |
| 95% interval | [0.012, 0.068] | [−0.015, 0.040] | [−0.055, 0.025] | [−0.240, −0.054] |

*Note. Development firm-years only; no holdout outcome is used. Rows (a) to (c) are accuracy ratios; each column repeats equation (17) inside 2012–2018, with year $o + 1$ skipped as 2019 is, and cross-validated fits use five folds of the registrants of their own window. Intervals are 95% percentile intervals from 2,000 resamples, with the plan's seed, of the registrants with a firm-year in either window, the fits held fixed.*

### IA.E.4 The excess of the crossed refitted design

In a crossed resample copies multiply: a firm-year whose registrant and year are each drawn three times enters the refit nine times. A further run on development firm-years repeats the four designs (20,000 resamples each, pipeline refitted, folds fixed) under multinomial weights and under Bayesian bootstrap weights (Rubin, 1981), which copy no row; the replication notes give its variances.

Under multinomial weights the excess is 0.000371 (Monte Carlo standard error 0.000027); under Bayesian weights it is 0.000169 (0.000017), so the part due to duplicated observations is 0.000203 (0.000032), about half. A flat Dirichlet weight over $V$ years, scaled to a mean of one, has variance $(V - 1)/(V + 1)$, against $(V - 1)/V$ for a multinomial count, so a year part measured with Bayesian weights is multiplied by $(V + 1)/(V - 1)$, 4/3 for seven years. The other half is variance that the refit adds when registrants and years are weighted together; the Bayesian figures enter the corresponding row of Table IA.E1.

## Internet Appendix IA.F. Calibration: the summary, the bands, the yearly counts and probability scores

### IA.F.1 The summary and the bands

Table IA.F1 gives the summary of calibration that Section 6.3 reads. The slope's interval, unlike every other interval in the paper, is a Wald interval clustered by registrant only; it ignores the year-level variation that the holdout dispersion of 11.1 shows, so it is likely too narrow, and a resampled interval would require re-using the holdout outcomes (Internet Appendix IA.C).

A fitted model typically spreads its scores too widely on new firm-years, and on the development firm-years, cross-validated, the slope is already 0.939 (Panel B). Binned at the same limits, those firm-years show the top-band errors of the holdout: 21.5 against 15.4 and 41.1 against 46.4 per 1,000 in bands 9 and 10 (Figure 3). The further drop to 0.793 comes with an excess of defaults where the model sees little risk: bands 1 to 8 hold 62 against 39.6 predicted, bands 9 and 10 hold 157 against 153.1.

**Table IA.F1. Calibration**

| Measure | Value |
|---|---:|
| *Panel A. Holdout firm-years* |  |
| Default firm-years, observed | 219 |
| Default firm-years, predicted | 192.7 |
| Default firm-years per 1,000, observed | 9.5 |
| Default firm-years per 1,000, predicted | 8.4 |
| O/E ratio (from unrounded counts) | 1.14 |
| O/E ratio, 95% interval, years fixed | [0.98, 1.29] |
| Calibration intercept (standard error), not interpretable alone | −0.676 (0.204) |
| Calibration slope (standard error) | 0.793 (0.047) |
| Calibration slope, 95% interval | [0.701, 0.885] |
| *Panel B. Development firm-years, cross-validated scores* |  |
| Calibration intercept (standard error) | −0.228 (0.204) |
| Calibration slope (standard error) | 0.939 (0.050) |

*Note. Panel A: the 23,027 holdout firm-years, scored by the 2012–2018 fit; the intercept and slope are $a$ and $b$ in equation (16), with standard errors clustered by registrant. Panel B fits equation (16) to the 28,093 development firm-years, each scored by the cross-validated fit for its registrant's fold; the plan quotes its slope. The O/E ratio is computed from unrounded counts, so it differs in the second decimal from the ratio of the printed rates; its interval resamples registrants with the years fixed.*

The plan pooled bands 1 to 4 of Table 7 and fixed that they are not read one at a time, because they hold too few default firm-years. The replication notes give them separately for the record; they support no conclusion.

### IA.F.2 The yearly counts

Around the model's predictions ($\kappa = 0$ in equation (15)) the six holdout years have a Pearson sum of 66.6, against 61.0 around a flat rate fitted to them ($\kappa = 1$): the predictions explain none of the year-to-year variation, and their dispersion, 11.1, is below the flat rate's 12.2 only through the divisor. The seven development years have a dispersion of 2.03 around the cross-validated predictions with $\kappa = 1$, the plan's divisor, because the intercept of every cross-validated fit is estimated on four fifths of the same seven years; with $\kappa = 0$ it would be 1.74. Treating each Pearson sum as chi-squared with $V - \kappa$ degrees of freedom, the 95% interval for $\phi$ runs from 0.84 to 9.83 in the development years and from 4.6 to 53.8 in the holdout years. The yearly accuracy ratios also varied more, 0.580 to 0.865 (standard deviation 0.098) against 0.685 to 0.840 (0.055); their default-weighted mean, 0.655, is close to the pooled 0.654, so pooling years is not the artifact. For the O/E ratio the standard deviation is $\sqrt{\phi / E}$: at $E = 218$, the plan's working value, about 0.10 at the development dispersion and about 0.24 at 12.2 (0.25 at the realized 192.7).

### IA.F.3 Probability scores

The Brier score of the development cross-validated scores is 7.53 per 1,000 against 7.70 for a flat rate (skill 2.2%; log score 17.8% better); on the holdout, against the development rate, it is 9.28 per 1,000 against 9.42 (skill 1.5%; log score 12.7% better). Over the ten bands the holdout Brier score splits approximately (Murphy, 1973) into a reliability of 0.009, a resolution of 0.165 and an uncertainty of 9.420 per 1,000: the miscalibration costs little beside the resolution.

## Internet Appendix IA.G. What was analyzed after the holdout evaluation

Every result not marked as planned is post hoc (Internet Appendix IA.B.1). The replication notes of the repository list each post hoc analysis, the firm-years it uses, where the paper reports it and the program that makes it, and every member of the multiplicity family with its adjusted values. The family was fixed by type before any adjustment was computed. It holds every post hoc interval for a contrast whose value under no effect is zero, and every post hoc test statistic, each counted once, whether or not it excludes zero: 106 results. It leaves out levels (accuracy ratios, slopes, O/E ratios, shares, dispersions and variance components), Monte Carlo standard errors, alternative intervals for the same estimand (the sensitivity rows of Table IA.E1, the jackknife and reruns of planned statistics) and the planned statistics, whose simultaneous intervals are in Table IA.B2. Table IA.G1 gives the counts by group (Panel A), the results that the text cites (Panel B) and the eight that survive Holm's adjustment (Panel C).

**Table IA.G1. The post hoc results adjusted for multiplicity**

| Group or result | Where | Estimate | $p$-value | Holm | $q$-value |
|---|---|---:|---:|---:|---:|
| *Panel A. Results by group; the last three columns count those below 0.05* |  |  |  |  |  |
| Decline and decomposition (9 results) |  |  | 4 | 0 | 3 |
| Inside the development years (17 results) |  |  | 2 | 0 | 2 |
| Registrant groups (15 results) |  |  | 10 | 2 | 6 |
| Covariate shift (13 results) |  |  | 2 | 0 | 1 |
| Benchmarks and shares (13 results) |  |  | 5 | 3 | 5 |
| Recall and the event (4 results) |  |  | 1 | 1 | 1 |
| Dating (12 results) |  |  | 3 | 0 | 1 |
| Calibration and coefficients (22 results) |  |  | 7 | 1 | 5 |
| Yearly counts (1 result) |  |  | 1 | 1 | 1 |
| All groups (106 results) |  |  | 35 | 8 | 25 |
| *Panel B. Results cited in the text* |  |  |  |  |  |
| Decline, paired over registrants (conditional) | Table 9 | 0.090 | 0.004 | 0.378 | 0.023 |
| Population term | Table 9 | 0.087 | 0.004 | 0.378 | 0.023 |
| Re-estimation gain | Table 9 | 0.003 | 0.781 | 1.000 | 0.862 |
| Continuing minus new registrants | Table 5 | 0.201 | 0.001 | 0.062 | 0.007 |
| Continuing minus new registrants, narrow flag set aside | Table IA.J3 | 0.154 | 0.013 | 1.000 | 0.052 |
| Coefficient of interest cover, holdout minus development | Table IA.N2 | −0.391 | 0.004 | 0.383 | 0.023 |
| Six coefficients equal, all holdout years (Wald) | Table IA.N2 |  | 0.008 | 0.667 | 0.035 |
| Six coefficients equal, without 2025 (Wald) | Table IA.N3 |  | 0.002 | 0.162 | 0.014 |
| *Panel C. Results that survive Holm's adjustment* |  |  |  |  |  |
| Defaults of continuing against non-defaults of new, minus within continuing | Table IA.J2 | −0.139 | <0.001 | <0.001 | <0.001 |
| Pooled minus pairs within continuing registrants: part from defaults of continuing | Table IA.J2 | −0.024 | <0.001 | <0.001 | <0.001 |
| Model minus Z″, share in the riskiest tenth (points) | Table 6 | 18.0 | <0.001 | 0.003 | <0.001 |
| Model minus Z″, share in the riskiest fifth (points) | Table 6 | 24.9 | <0.001 | <0.001 | <0.001 |
| Model minus the accounting hazard logit | Table IA.H2 | 0.177 | <0.001 | <0.001 | <0.001 |
| Binormal shape: unequal against equal variances (likelihood ratio) | IA.K | 30.10 | <0.001 | <0.001 | <0.001 |
| Calibration slope, refits minus the 2012–2018 fit | Table IA.N1 | 0.154 | <0.001 | <0.001 | <0.001 |
| Six yearly counts against the model's predictions (Pearson) | Section 6.4 | 66.57 | <0.001 | <0.001 | <0.001 |

*Note. The $p$-value is two-sided, from a normal approximation to the estimate over its standard error, taken from the resampling or clustered standard error, or as the width of the 95% interval over 3.92 where no standard error is saved; the Pearson, likelihood-ratio and Wald tests enter with their chi-squared $p$-values. Holm is the step-down adjustment of Holm (1979), which controls the familywise error rate; the $q$-value is that of Benjamini and Hochberg (1995), which controls the false-discovery rate. In Panel A the last three columns count the results with an unadjusted $p$-value, a Holm-adjusted $p$-value and a $q$-value below 0.05. Development rows use no holdout outcome. Values below 0.001 are shown as <0.001.*

## Internet Appendix IA.H. Re-estimated benchmarks

Part of the model's advantage over Z″ is estimation. Table IA.H1 specifies three benchmarks re-estimated on the development firm-years: a logit on the four ratios of Z″, an O-score in the form of Ohlson (1980), and an accounting hazard logit on the accounting variables of Campbell, Hilscher and Szilagyi (2008). On the 12,773 development firm-years where all three exist, the model scores 0.780 against 0.693, 0.701 and 0.612, and published Z″ 0.630. On the holdout firm-years the model leads them by 0.066, 0.086 and 0.177 (Table IA.H2), against 0.097 for published Z″. Only the logit on the four ratios of Z″ is compared on the same 21,098 firm-years as published Z″, and re-estimating it closes about a third of the advantage. Each holdout comparison uses its own firm-years (Internet Appendix IA.C).

**Table IA.H1. Benchmarks re-estimated on the development firm-years**

| Benchmark | Inputs | Development firm-years with a score | Default firm-years | Accuracy ratio, cross-validated | The model, same firm-years |
|---|---|---:|---:|---:|---:|
| Logit on the four ratios of Z″ | $X_1$ to $X_4$ of equation (7) | 23,635 | 195 | 0.679 | 0.756 |
| O-score | log $A$; $\mathrm{TL}/A$; $(\mathrm{CA} - \mathrm{CL})/A$; $\mathrm{CL}/\mathrm{CA}$; $\mathbf{1}\{\mathrm{TL} > A\}$; $\mathrm{NI}/A$; operating cash flow over $\mathrm{TL}$; $\mathbf{1}\{\text{loss in both years}\}$; $x_6$ | 14,994 | 114 | 0.671 | 0.762 |
| Accounting hazard logit | $\mathrm{NI}/A$; $\mathrm{TL}/A$; cash over $A$; log $A$ | 25,078 | 198 | 0.582 | 0.749 |

*Note. Each benchmark is a logit on its raw inputs, capped at the 1st and 99th percentiles of the firm-years it is fitted on, and cross-validated over the five folds of registrants of Section 4.2. $A$, $\mathrm{TL}$ and $\mathrm{CL}$ are those of equation (2). The O-score follows the form of Ohlson (1980); the accounting hazard logit uses the accounting variables of Campbell, Hilscher and Szilagyi (2008). No holdout flag is read.*

**Table IA.H2. The model minus a benchmark re-estimated on development firm-years, holdout firm-years**

| Benchmark | Estimate | Standard error | 95% interval |
|---|---:|---:|---:|
| Logit on the four ratios of Z″ | 0.066 | 0.025 | [0.016, 0.113] |
| O-score | 0.086 | 0.029 | [0.029, 0.144] |
| Accounting hazard logit | 0.177 | 0.033 | [0.113, 0.244] |

*Note. Each difference is paired, on the holdout firm-years where both scores exist, so each benchmark is compared on its own firm-years. Intervals are 95% percentile intervals from 2,000 resamples of registrants with the plan's seed. Table IA.H1 specifies the benchmarks.*

**Table IA.H3. Declines of the logit on the four ratios of Z″, of published Z″ and of the model inside the development years**

| Origin year $o$ | 2013 | 2014 | 2015 | 2016 |
|---|---:|---:|---:|---:|
| Origin firm-years for which Z″ is defined (default firm-years) | 6,888 (40) | 10,260 (68) | 13,720 (106) | 17,115 (145) |
| Later firm-years for which Z″ is defined (default firm-years) | 13,375 (127) | 9,915 (89) | 6,520 (50) | 3,259 (25) |
| (a) Decline of the logit on the four ratios of Z″ | 0.141 | 0.044 | 0.029 | 0.056 |
| (b) Decline of published Z″ | 0.044 | 0.018 | 0.003 | −0.009 |
| (c) Decline of the model | 0.110 | 0.038 | 0.008 | −0.027 |
| (a) minus (b) | 0.098 | 0.026 | 0.026 | 0.065 |
| 95% interval | [−0.007, 0.202] | [−0.099, 0.151] | [−0.121, 0.189] | [−0.106, 0.271] |
| (c) minus (b) | 0.066 | 0.020 | 0.005 | −0.018 |
| 95% interval | [−0.051, 0.196] | [−0.081, 0.123] | [−0.099, 0.115] | [−0.140, 0.085] |

*Note. Development firm-years only; no holdout outcome is used. The windows are those of Table IA.E5: origin years 2012 to $o$, year $o + 1$ skipped, later years $o + 2$ to 2018. Each decline is the accuracy ratio on the origin years, with cross-validated scores for the logit and the model (five folds of origin registrants, assigned as for the model), minus that on the later years, scored by one fit on all origin firm-years; published Z″ is fitted on nothing. The logit's inputs are capped as in Table IA.H1. Intervals are 95% percentile intervals from 2,000 resamples, with the plan's seed, of the registrants with a firm-year in either window, the fits held fixed.*

Published Z″ and the logit on its four ratios share their inputs and firm-years, so the difference between their declines in Table 11, 0.050 against 0.092, concerns the weights. Two checks bear on it. First, a population uniformly harder to rank: in a binormal model, with non-default scores standard normal and default scores normal with mean $\delta$ and standard deviation $\sigma$, the accuracy ratio is $2\Phi(\delta/\sqrt{1 + \sigma^2}) - 1$. If the later years multiply every score's $\delta$ by the same factor and leave its $\sigma$ unchanged, the probit of each score's area under the ROC curve is multiplied by that factor, whatever $\sigma$ is. The factor that takes the model from 0.756 to 0.653 on the firm-years for which Z″ is defined, 0.807, takes published Z″ from 0.606 to 0.509, a decline of 0.097, and the logit's factor implies 0.088; the decline of published Z″, 0.050, is about half of either. Second, the rolling origins of Internet Appendix IA.E.3 (Table IA.H3): at each origin the logit on the four ratios declines more than published Z″, by 0.098, 0.026, 0.026 and 0.065, but every interval contains zero, and the model declines less than the logit at every origin.

## Internet Appendix IA.I. The dating analysis

With the 2012–2018 fit, lags of three, four and six months after the fiscal year end change the accuracy ratio little against filing-date dating, and fiscal-year-end dating raises it by 0.021 (Table IA.I1). Flagged holdout reports filed on or after their registrant's default number 27 at the fiscal year end, 6 at three months and none at six; across the panel 81 of the 787 default events (10.3%) have such a report under fiscal-year-end dating.

**Table IA.I1. Dating and the accuracy ratio of the 2012–2018 fit**

| Each dating minus filing-date dating, holdout firm-years | Estimate | Standard error | 95% interval |
|---|---:|---:|---:|
| Fiscal year end | 0.021 | 0.012 | [−0.001, 0.047] |
| Three months after the fiscal year end | −0.005 | 0.006 | [−0.017, 0.006] |
| Four months after | 0.002 | 0.007 | [−0.012, 0.015] |
| Six months after | −0.004 | 0.012 | [−0.027, 0.019] |
| Fiscal year end minus three months after | 0.027 | 0.012 | [0.004, 0.052] |
| Fiscal year end minus six months after | 0.025 | 0.017 | [−0.007, 0.060] |

*Note. Each row dates every holdout report at the stated point, rebuilds its flag and its sample, and scores it with the 2012–2018 fit. Each accuracy ratio is computed on the firm-years of its own dating, and each difference is paired over the same resamples of registrants. Intervals are 95% percentile intervals from 2,000 resamples of registrants with the plan's seed.*

The two holdout samples share 23,024 reports, matched by accession number (Table IA.I2). Fiscal-year-end dating alone holds 29 more, and 27 of them, every one a default firm-year, were filed 0 to 253 days (median 52) after their registrant's default event; removing the 29 accounts for 0.024 of the dating bias. Changing the flags of the 49 common reports that are default firm-years only under filing-date dating accounts for 0.001.

**Table IA.I2. The dating bias, by source**

| Step | Reports | Default firm-years | Accuracy ratio | Reduction | 95% interval of the reduction |
|---|---:|---:|---:|---:|---:|
| Year-end fit on the year-end holdout firm-years | 23,053 | 197 | 0.676 |  |  |
| 1. Remove the reports that only fiscal-year-end dating holds | −29 | −27 |  | 0.024 | [0.011, 0.039] |
| 2. Give the common reports their filing-date flags | 0 | +49 |  | 0.001 | [−0.025, 0.027] |
| 3. Give the common reports their filing-date scores | 0 | 0 |  | 0.000 | none: no score changes |
| 4. Add the reports that only filing-date dating holds | +3 | 0 |  | below 0.001 | below 0.001 either way |
| Year-end fit on the filing-date holdout firm-years | 23,027 | 219 | 0.651 |  |  |
| Dating bias: steps 1 to 4 |  |  |  | 0.025 | [0.001, 0.051] |

*Note. Holdout firm-years of the two samples, matched by accession number. Reports and default firm-years are levels in the first and the last two rows and changes in the four steps. Each step changes one thing, in the order shown, so the four reductions add to the dating bias. Intervals are 95% percentile intervals from 2,000 resamples of registrants with the plan's seed, drawn in a different order from the test script's, so the interval of the total differs in the third decimal from that of Table 5.*

The *late filers* are the reports that only year-end dating holds and flags; let $\lambda$ be their share of the default firm-years of the year-end sample. Its AUC is exactly $(1 - \lambda)$ times that of its other default firm-years plus $\lambda$ times that of the late filers, and an intercept absorbs the filing-date sample's own non-defaults:

$$\text{dating bias}(\lambda) = \left[ \mathrm{AR}_{\mathrm{rest}} - \mathrm{AR}_{\mathrm{filing}} \right] + \lambda\,\left( \mathrm{AR}_{\mathrm{late}} - \mathrm{AR}_{\mathrm{rest}} \right), \tag{IA.I1}$$

where $\mathrm{AR}_{\mathrm{filing}}$ is the accuracy ratio of the filing-date sample, $\mathrm{AR}_{\mathrm{rest}}$ that of the year-end sample without the late filers and $\mathrm{AR}_{\mathrm{late}}$ that of the late filers against its non-defaults. In the holdout years $\lambda$ is 27 of 197 (13.7%), the slope term is about the 0.024 of step 1, so the late filers outrank the other defaults by about 0.175, and the intercept is near zero. On development firm-years the dating bias is 0.029 (0.006 to 0.055) with a late-filer share of 19.7%, but most of it, 0.022, is in the intercept, from the flags of the common reports, and the late filers outrank the other defaults by only 0.038 (Table IA.I3). Equation (IA.I1) is an accounting identity, not a formula that carries from one sample to another.

**Table IA.I3. The dating bias on development firm-years, by the terms of equation (IA.I1)**

| Quantity | Estimate | Standard error | 95% interval |
|---|---:|---:|---:|
| Accuracy ratio, filing-date sample, $\mathrm{AR}_{\mathrm{filing}}$ | 0.745 | 0.020 | [0.705, 0.782] |
| Accuracy ratio, year-end sample | 0.774 | 0.020 | [0.734, 0.810] |
| Dating bias: year-end minus filing-date sample | 0.029 | 0.013 | [0.006, 0.055] |
| Year-end sample without the late filers, $\mathrm{AR}_{\mathrm{rest}}$ | 0.766 | 0.021 | [0.722, 0.806] |
| Late filers against the year-end non-defaults, $\mathrm{AR}_{\mathrm{late}}$ | 0.805 | 0.053 | [0.683, 0.894] |
| Intercept, $\mathrm{AR}_{\mathrm{rest}} - \mathrm{AR}_{\mathrm{filing}}$ | 0.022 | 0.014 | [−0.004, 0.051] |
| Slope, $\mathrm{AR}_{\mathrm{late}} - \mathrm{AR}_{\mathrm{rest}}$ | 0.038 | 0.057 | [−0.082, 0.138] |
| Slope times the holdout late-filer share of 13.7% | 0.005 | 0.008 | [−0.011, 0.019] |

*Note. Development firm-years of both datings, every one filed by 31 December 2018, each scored by the cross-validated fit of the filing-date sample for its registrant's fold. The late filers are the 38 default firm-years that only the year-end sample holds, of its 193 default firm-years (19.7%); their median filing lag is 90 days, against 87 for the other default firm-years. Intervals are 95% percentile intervals from 2,000 resamples of registrants with the plan's seed.*

The fit effect, −0.004 (−0.011 to 0.004), is small and its sign unsettled. A *dry run* on development firm-years only, made before the plan to check the code, scores the year-end fit on its own firm-years, so it is not a second estimate.

## Internet Appendix IA.J. CIK vintage, registrants that stop filing, the missing groups, accuracy by vintage and entry through special-purpose acquisition companies

### IA.J.1 Dating a CIK

The SEC assigns CIKs in sequence at a registrant's first contact, and the first ten digits of an accession number are the CIK of its submitter, so each accession number proves that its CIK existed by the year of filing. A CIK is dated to the first year by whose end a CIK at least as high had submitted a filing, over every accession number in the full filing histories of the 3,751 registrants that stop filing (Table IA.J1, Panel A). Every CIK vintage and registrant age of Sections 7.2 and 7.3 that uses no holdout outcome uses this date, which marks first contact with the SEC rather than a first annual report. The share of each holdout year's firm-years from new registrants rose from 13% in 2020 to 37% in 2025, and 46.7% of those registrants' firm-years come from CIK vintage 2019 or later.

### IA.J.2 Registrants that stop filing

A *filing exit* is a registrant's last annual report followed by at least 24 months with no annual report. As a proxy for missed defaults, 1,238 holdout exits have no default event. The model ranks them above other non-defaults (accuracy ratio 0.229), and counting every exit as a default would cut the accuracy ratio on the 19,360 firm-years with 24 months of margin from 0.644 to 0.288, a point that fits equation (18) at a recall near 0.13. Exits are about as common in both periods (8.4% and 7.2%) and placed alike by the scores (Table IA.J1, Panel A), but among new registrants the exit rate is 10.1%, against 6.1%.

### IA.J.3 The missing group of the change in net income

The missing group of the change in net income, valued near average risk (+0.041), was learned on 5,930 development firm-years, 73.8% of them a registrant's first annual report in the panel and 51.6% first reports filed in 2012. Most of these lack a previous year because machine-readable figures were required of all filers only for fiscal periods ending after 15 June 2011 (Securities and Exchange Commission, 2009), not because the registrant is new; only 5.1% of the first reports of 2012 come from young registrants. In the holdout years the group's 1,933 firm-years come mostly from young and new registrants (Table IA.J1, Panel B). The missing group of interest cover, valued at below-average risk (−0.342), changed too: interest cover is missing in 53.3% of the firm-years of new registrants, against 39.6% for the rest.

**Table IA.J1. Registrants that stop filing and the missing groups of two inputs, without outcomes**

| Measure | Development, 2012–2018 | Holdout, 2020–2025 |
|---|---:|---:|
| *Panel A. Registrants that stop filing for 24 months* |  |  |
| Firm-years with 24 months of margin | 28,093 | 19,360 |
| Exits | 2,359 | 1,392 |
| Exit rate (%) | 8.4 | 7.2 |
| Exit rate by observation year, range (%) | 7.3 to 9.7 | 5.1 to 9.2 |
| Exit rate, continuing and new registrants (%) |  | 6.1 and 10.1 |
| Exits in the riskiest fifth (%) | 35.9 | 37.8 |
| Accuracy ratio of the score for an exit | 0.250 | 0.278 |
| *Panel B. The missing groups of two inputs* |  |  |
| Change in net income missing, after a first annual report (%) | 6.5 | 2.9 |
| Change in net income missing, continuing and new registrants (%) |  | 1.9 and 24.5 |
| Its missing group: firm-years | 5,930 | 1,933 |
| Its missing group: first annual reports in the panel (%) | 73.8 | 67.5 |
| Its missing group: first annual reports filed in 2012 or earlier (%) | 51.6 | 0.0 |
| Its missing group: from young registrants (%) | 14.9 | 50.7 |
| Its missing group: from CIK vintage 2019 or later (%) | 0.0 | 54.4 |
| Interest cover missing, continuing and new registrants (%) |  | 39.6 and 53.3 |
| Missing group of interest cover: share from new registrants (%) |  | 35.3 |

*Note. The table uses no default flag. Panel A: a filing exit is a registrant's last annual report in the panel followed by at least 24 months with no annual report to 19 November 2026, defined from the filing records alone, so it includes the 154 holdout exits that a default event follows within 365 days (Internet Appendix IA.M). Development firm-years are ranked by the cross-validated scores, holdout firm-years by the 2012–2018 fit's scores. Panel B: a registrant's first annual report in the panel is its earliest annual report with machine-readable figures, from 2009 on and before any sample filter; such a report has no previous year in the panel, so its change in net income is missing by construction. A young registrant's CIK was assigned in the filing year or the two before, and the CIK vintage is dated by accession numbers (Internet Appendix IA.J.1).*

### IA.J.4 Holdout accuracy by CIK vintage

Within each group of Table 4, registrants of later vintage score lower, with heavily overlapping intervals: 0.730 (0.667 to 0.785) for continuing registrants whose CIK dates from 2011 or earlier against 0.632 (0.488 to 0.756) for 2012–2018, and 0.588 (0.453 to 0.725) for new registrants whose CIK dates from 2018 or earlier against 0.494 (0.356 to 0.619) for 2019 or later. These four figures date each CIK by the panel's annual-report edge, which can date a CIK up to a year late. Re-dating them would require re-using the holdout outcomes (Internet Appendix IA.C).

### IA.J.5 Holdout pairs within and across the two registrant groups


**Table IA.J2. Holdout accuracy ratio by pairs within and across the two registrant groups**

| Holdout pairs of a default and a non-default firm-year, 2012–2018 fit | Share of the pairs (%) | Accuracy ratio | Standard error | 95% interval |
|---|---:|---:|---:|---:|
| Within continuing registrants | 43.3 | 0.713 | 0.028 | [0.655, 0.765] |
| Within new registrants | 11.3 | 0.512 | 0.050 | [0.411, 0.611] |
| Defaults of new registrants against non-defaults of continuing registrants | 28.0 | 0.672 | 0.036 | [0.599, 0.741] |
| Defaults of continuing registrants against non-defaults of new registrants | 17.5 | 0.574 | 0.040 | [0.495, 0.647] |
| All pairs: the pooled accuracy ratio |  | 0.654 | 0.024 | [0.607, 0.701] |
| All pairs within a group |  | 0.671 | 0.025 | [0.622, 0.717] |
| All pairs across the groups |  | 0.634 | 0.026 | [0.583, 0.686] |
| *Paired differences* |  |  |  |  |
| Within new registrants minus within continuing registrants |  | −0.201 | 0.059 | [−0.318, −0.085] |
| Defaults of new against non-defaults of continuing registrants, minus within continuing registrants |  | −0.041 | 0.046 | [−0.132, 0.048] |
| Defaults of continuing against non-defaults of new registrants, minus within continuing registrants |  | −0.139 | 0.016 | [−0.171, −0.109] |
| The first cross kind minus the second |  | 0.098 | 0.055 | [−0.013, 0.206] |
| Pairs across the groups minus pairs within a group |  | −0.037 | 0.016 | [−0.068, −0.005] |
| *The pooled figure minus pairs within continuing registrants, by part* |  |  |  |  |
| From pairs within new registrants |  | −0.023 | 0.007 | [−0.037, −0.009] |
| From defaults of new against non-defaults of continuing registrants |  | −0.011 | 0.013 | [−0.038, 0.014] |
| From defaults of continuing against non-defaults of new registrants |  | −0.024 | 0.003 | [−0.030, −0.019] |
| The three parts summed |  | −0.058 | 0.019 | [−0.096, −0.022] |

*Note. Holdout firm-years scored by the 2012–2018 fit: 16,382 firm-years with 133 default firm-years from continuing registrants, and 6,645 with 86 from new registrants. Each part is a kind's share times its difference from pairs within continuing registrants. Intervals and standard errors come from 2,000 resamples of holdout registrants with the plan's seed, each registrant keeping its group, with differences paired over the same resamples; these are not the resamples of Tables 4 and 5, so the within-group intervals differ slightly from theirs.*

The holdout accuracy ratio is an average over pairs of a default and a non-default firm-year, so it splits exactly into four kinds of pair by the registrant groups of Table 4, each weighted by its share of the pairs (Table IA.J2). Pairs within new registrants rank at 0.512, 0.201 below pairs within continuing registrants. Defaults of new registrants ranked against non-defaults of continuing registrants fall short of pairs within continuing registrants by 0.041, with an interval that contains both zero and shortfalls as large as 0.132. Defaults of continuing registrants ranked against non-defaults of new registrants fall short by 0.139 (−0.171 to −0.109), the one cross kind that survives Holm's adjustment (Table IA.G1). Of the pooled figure's shortfall from pairs within continuing registrants, −0.058, pairs within new registrants contribute −0.023 and non-defaults of new registrants ranked against defaults of continuing ones −0.024; whether the parts differ from one another was not tested (row (s) of Table IA.C1). These splits describe one set of scores; they do not say why the groups differ.

### IA.J.6 Registrants that entered through a special-purpose acquisition company


**Table IA.J3. Holdout accuracy ratio with and without registrants that entered through a special-purpose acquisition company**

| Quantity | Narrow flag (main) | 95% interval | Broad flag (sensitivity) | 95% interval |
|---|---:|---:|---:|---:|
| *Panel A. Flagged holdout registrants* |  |  |  |  |
| Registrants flagged | 379 |  | 557 |  |
| Continuing registrants flagged | 34 |  | 97 |  |
| Their firm-years (default firm-years) | 167 (5) |  | 413 (8) |  |
| New registrants flagged | 345 |  | 460 |  |
| Their firm-years (default firm-years) | 1,214 (32) |  | 1,524 (34) |  |
| Accuracy ratio of the flagged registrants' firm-years | 0.380 | [0.185, 0.549] | 0.336 | [0.157, 0.501] |
| *Panel B. Accuracy ratios without the flagged registrants* |  |  |  |  |
| All holdout firm-years (0.654 with them) | 0.688 | [0.639, 0.734] | 0.697 | [0.649, 0.743] |
| Continuing registrants (0.713 with them) | 0.724 | [0.668, 0.774] | 0.727 | [0.671, 0.778] |
| New registrants (0.512 with them) | 0.571 | [0.459, 0.674] | 0.599 | [0.489, 0.701] |
| *Panel C. Paired differences* |  |  |  |  |
| All holdout firm-years: without minus with the flagged registrants | 0.034 | [0.009, 0.062] | 0.043 | [0.016, 0.073] |
| Difference between the groups without the flagged registrants (0.201 with them) | 0.154 | [0.035, 0.276] | 0.129 | [0.012, 0.252] |
| Change in the difference between the groups | −0.047 | [−0.135, 0.035] | −0.072 | [−0.164, 0.015] |
| Share of the difference that the flagged registrants account for | 0.234 |  | 0.359 |  |

*Note. Holdout firm-years scored by the 2012–2018 fit. The flags are defined in the text; an 8-K/A counts as an 8-K. A registrant's group is set by whether it has a development firm-year. Intervals are 95% percentile intervals from 2,000 resamples of holdout registrants with the plan's seed, each registrant keeping its group and its flag, with differences paired over the same resamples; these resamples are not those of Tables 4 and 5. The share of the difference is one minus the ratio of the difference without the flagged registrants to that with them.*

Row (n) of Table IA.C1 asked how much of the difference between the two registrant groups comes from registrants that entered through a special-purpose acquisition company. No data in the panel flagged them, so after the holdout evaluation I fetched the SEC's submissions files of all 5,250 holdout registrants and fixed the flag before any default flag was read. Its broad form counts a registrant that filed an 8-K reporting Item 5.06, a change in shell company status, on or after 1 January 2015, as any shell that acquires an operating business does. The narrow form, the main one, also requires a former name of the special-purpose kind (containing Acquisition, Acq, Merger, SPAC or Blank Check as a word) or a Form 425 in the two years up to the first such 8-K. All the holdout firm-years of a flagged registrant are set aside.

Under the narrow flag the flagged registrants' firm-years rank at 0.380 among themselves (Table IA.J3). Setting them aside raises the pooled holdout accuracy ratio by 0.034 (0.009 to 0.062), and the difference between the two groups falls from 0.201 to 0.154; the change, −0.047, has the interval −0.135 to 0.035, which contains zero. As a point estimate the flagged registrants account for 23% of the difference, and for 36% under the broad flag. The flag rests on names and filings rather than on a list of these mergers, so it can miss some and catch some ordinary reverse mergers.

## Internet Appendix IA.K. The accuracy ratio under incomplete recall

Let the true defaults be the listed set $\mathcal{L}$, of $n_1$ firm-years, and a missed set $\mathcal{M}$, of $n_M$, so the list's recall is $\rho = n_1/(n_1 + n_M)$; let $\mathcal{N}$ be the true non-defaults. Measured against the list, the non-defaults are $\mathcal{N} \cup \mathcal{M}$, numbering $n_0$. For two sets $\mathcal{U}$ and $\mathcal{V}$ let $\eta_{\mathrm{UV}}$ be the chance that a member of $\mathcal{U}$ drawn at random outranks one of $\mathcal{V}$, ties counted half, so that the AUC of $\mathcal{U}$ against $\mathcal{V}$ is $\eta_{\mathrm{UV}}$ and its accuracy ratio $2\eta_{\mathrm{UV}} - 1$. The AUC is an average over pairs, so splitting the non-default side gives

$$\mathrm{AUC}_{\mathrm{list}} = \frac{(n_0 - n_M)\, \eta_{\mathrm{LN}} + n_M\, \eta_{\mathrm{LM}}}{n_0}, \qquad \mathrm{AR}_{\mathrm{list}} - \mathrm{AR}_{\mathrm{LN}} = 2\,\frac{n_M}{n_0}\,(\eta_{\mathrm{LM}} - \eta_{\mathrm{LN}}), \tag{IA.K1}$$

with $\mathrm{AR}_{\mathrm{LN}} = 2\eta_{\mathrm{LN}} - 1$, the listed defaults against the true non-defaults. Splitting the default side instead gives the AUC of all true defaults against the true non-defaults,

$$\mathrm{AUC}_{\mathrm{true}} = \frac{n_1\, \eta_{\mathrm{LN}} + n_M\, \eta_{\mathrm{MN}}}{n_1 + n_M} = \rho\, \eta_{\mathrm{LN}} + (1 - \rho)\, \eta_{\mathrm{MN}}, \tag{IA.K2}$$

and doubling and subtracting one gives equation (18), with $\mathrm{AR}_{\mathrm{MN}} = 2\eta_{\mathrm{MN}} - 1$. Both relations are identities. By equation (IA.K1), counting missed defaults as non-defaults moves the measured figure by at most $2n_M/n_0$; with $\eta_{\mathrm{LM}} = 0$ and $\eta_{\mathrm{LN}}$ set so that the measured accuracy ratio is the holdout 0.654, a measured figure below the clean one by the unrounded decline, 0.0902, needs about 1,180 missed defaults.[^rounding]

[^rounding]: The script uses the difference of the rounded figures, 0.745 minus 0.654, which is 0.091 and needs about 1,189.

Selection by score is studied in a binormal model: non-default scores are standard normal, and true default scores normal with mean $\delta$ and standard deviation $\sigma$. The list catches a default of score $z$ with chance $1/(1 + e^{-(a_\rho - \gamma z)})$, so $\gamma > 0$ misses the riskiest defaults first; $a_\rho$ sets the overall recall to $\rho$, and missed defaults are counted among the non-defaults, as on the list. The true accuracy ratio is set at the development figure, 0.745, which treats the development list as complete, so the search bounds recall that differs between the periods. For each $\rho$, $\gamma$ is searched from 0 to 6 for the value that brings the measured accuracy ratio to 0.654; no data file is read.

The binormal shape is fitted to the development cross-validated scores, cut into 20 groups of equal count, by maximum likelihood (Dorfman and Alf, 1969): $\sigma = 0.683$ (0.567 to 0.807 over 500 resamples of registrants) and $\delta = 1.354$, and a likelihood ratio rejects $\sigma = 1$ (30.1 on one degree of freedom, treating firm-years as independent). With the fitted $\sigma$, the steepest gradient searched reaches 0.654 at recalls up to 0.707, and a hard cut, which misses every default above a score and lists every one below it, at recalls up to 0.721; over the interval of $\sigma$ the hard cut's bound runs from 0.701 to 0.734. Among all selections with a given recall the hard cut lowers the measured accuracy ratio most, so within the binormal model no pattern of missed defaults reaches 0.654 at a higher recall. The bound that the paper uses is therefore a recall of about 0.72. With equal variances ($\sigma = 1$, $\delta = 1.610$), a shape the data reject, the bound would be about 0.74.

## Internet Appendix IA.L. The covariate-shift reweighting: variants, overlap, the mixture split and subgroups

No holdout outcome is used here; holdout firm-years enter only through their covariates.

### IA.L.1 Variants of the pooled reweighting

Each development firm-year $i$ has the weight $\psi_i = \hat\mu_i/(1 - \hat\mu_i)$ times the ratio of development firm-years to those of the target group, where $\hat\mu_i$ is its fitted probability in a logit of the target group (all holdout firm-years, or a named holdout subgroup) against the development firm-years. The logit has dummies for each input's fifth among development firm-years or a missing class, the fifth of log assets minus lease liability, the industry division and four bins of registrant age (0 to 2, 3 to 5, 6 to 10, and 11 or more years since the CIK was assigned, dated by accession numbers; Internet Appendix IA.J); the inputs-only variant uses the input dummies alone, and no variant uses the CIK vintage. The weighted accuracy ratio weights each pair of a default and a non-default by $\psi_i \psi_{i'}$, and the pooled reweighting keeps an effective number, $(\sum_i \psi_i)^2/\sum_i \psi_i^2$ over the default firm-years (Kish, 1965), of 156 of the 218 default firm-years. The inputs alone predict a decline of 0.024 (0.001 to 0.046); size and industry offset it, since reweighting on them alone predicts a rise, to 0.763. Two variants of age, capped at three years or measured from the first annual report, predict declines of 0.003 and 0.000. The intervals of Tables 10 and IA.L1 refit the classifier on each resample.

The score is not exactly a function of $z$, for two reasons. First, the classifier cuts each input's fifths at the development quantiles, whereas the 2012–2018 fit cuts its groups halfway between neighboring development values, so the two can put a value near a limit in neighboring groups. Second, each cross-validated fit cuts its own groups on four fifths of the registrants, so its limits differ slightly from the classifier's.

### IA.L.2 Overlap and the newest registrants

Registrants of CIK vintage 2019 or later are rare in the development years' covariates, not absent, but overlap is weak. Under the classifier of this cohort against the development firm-years, 32.0% of the cohort's firm-years have odds above the development 99th percentile. Their 3,101 holdout firm-years are 42.3% in the youngest age bin and 54.4% in the next, bins that hold only 8 and 17 development default firm-years. Reweighted to the cohort, the development firm-years keep an effective 14 of 218 default firm-years, and their accuracy ratio, 0.601 (0.308 to 0.819), is too imprecise to say how the development years would rank such registrants.

For new registrants the reweighting keeps an effective 42 default firm-years, with a largest weight of 48.9 times the mean. The development accuracy ratio so weighted is 0.612, against the 0.512 that those registrants score: a predicted decline of 0.132 (0.017 to 0.282) against their shortfall of 0.233. The remaining 0.101 is within sampling error (standard error 0.0895, from 0.074 and 0.050 combined as independent; interval −0.075 to 0.276).

### IA.L.3 Pairs within and across the two registrant groups

Why the pooled reweighting predicts almost no decline, while that for new registrants predicts 0.132, can be examined on development data (Table IA.L1). Weighting each development firm-year by a mixture of the two groups' density ratios splits the weighted accuracy ratio exactly into pairs within each group and across the two. The pooled prediction stays near the development figure because the weak pairs carry little weight and the other registrants are predicted to rank better than the development average. The mixture predicts a pooled decline of 0.021, against 0.001 from the single period classifier; both are small beside 0.090.

**Table IA.L1. Development accuracy reweighted to the mixture of the two holdout registrant groups: pairs within and across groups**

| Development firm-years, cross-validated scores | Share of the pair weight (%) | Accuracy ratio | 95% interval |
|---|---:|---:|---:|
| Within new registrants | 9.1 | 0.612 | [0.454, 0.734] |
| Within continuing registrants | 48.8 | 0.765 | [0.720, 0.810] |
| Defaults of the first group against non-defaults of the second | 22.4 | 0.753 | [0.655, 0.830] |
| Defaults of the second group against non-defaults of the first | 19.8 | 0.638 | [0.566, 0.710] |
| All pairs: the mixture reweighting |  | 0.723 | [0.669, 0.770] |
| Unweighted minus the mixture reweighting |  | 0.021 | [−0.013, 0.058] |
| Cross pairs minus within pairs |  | −0.042 | [−0.070, −0.017] |

*Note. Each development firm-year has the weight $\pi \psi^{\mathrm{no}}_i + (1 - \pi) \psi^{\mathrm{yes}}_i$, where $\pi$ is the share of holdout firm-years from new registrants (28.9%) and $\psi^{\mathrm{no}}_i$ and $\psi^{\mathrm{yes}}_i$ are the weights of Table 10 for the two groups, each scaled to mean 1. A within or cross row weights defaults and non-defaults by the term of their group, and the share of the pair weight is that term's share of the pooled pair weights, so the four rows, weighted by those shares, average to the mixture row. Intervals: 2,000 resamples that draw development and holdout registrants separately, with every logit refitted on each resample; a registrant's group does not change between resamples, and differences are paired over the same resamples.*

### IA.L.4 Development subgroups

The development years hold too few young registrants to say whether they rank worse (Table IA.L2): their firm-years hold 8 default firm-years and score 0.697 (0.403 to 0.906), against 0.746 for the rest. Among reports filed from 2013 on, first annual reports hold 6 default firm-years and score 0.554 (0.101 to 0.899). Firm-years in either missing group rank about 0.04 worse than the rest, each interval including zero.

**Table IA.L2. Development cross-validated accuracy by subgroup**

| Development firm-years, cross-validated scores | Firm-years | Default firm-years | Accuracy ratio | 95% interval |
|---|---:|---:|---:|---:|
| Young registrants: CIK assigned in the filing year or the two before | 1,229 | 8 | 0.697 | [0.403, 0.906] |
| Older registrants | 26,864 | 210 | 0.746 | [0.704, 0.783] |
| Young minus older |  |  | −0.049 | [−0.344, 0.166] |
| Filed 2013–2018: a registrant's first annual report in the panel | 1,322 | 6 | 0.554 | [0.101, 0.899] |
| Filed 2013–2018: later annual reports | 22,485 | 182 | 0.743 | [0.702, 0.782] |
| First minus later |  |  | −0.189 | [−0.636, 0.156] |
| Change in net income missing | 5,930 | 48 | 0.715 | [0.608, 0.802] |
| Change in net income present | 22,163 | 170 | 0.754 | [0.712, 0.793] |
| Missing minus present |  |  | −0.039 | [−0.148, 0.056] |
| Interest cover missing | 9,673 | 53 | 0.709 | [0.620, 0.788] |
| Interest cover present | 18,420 | 165 | 0.749 | [0.702, 0.790] |
| Missing minus present |  |  | −0.040 | [−0.135, 0.050] |

*Note. Intervals resample development registrants 2,000 times with the plan's seed. A registrant has at most one first annual report in the panel, and the reports of 2012 are left out because many first reports in the panel that year follow earlier reports without machine-readable figures (Internet Appendix IA.J).*

## Internet Appendix IA.M. A recall audit of registrants that stop filing

After the holdout evaluation, the SEC submission records of each registrant that stops filing with no default event within 365 days (Table IA.J1, Panel A; 2,218 development and 1,238 holdout last reports) were read against the default list. Table IA.M1 counts what each filed within 365 days of its last report.

Sixteen development and two holdout registrants filed a current report tagged Item 1.03, bankruptcy or receivership, in the window. None reports the registrant's own bankruptcy (Table IA.M1). The audit finds no missed bankruptcy in either period, a test with low power: it can find only Item 1.03 reports that the full-text search missed, and most audited registrants file nothing after the window. Nor has either list been matched to a source independent of the SEC's filings: a registrant that deregisters with a Form 15, as most of those audited did (Table IA.M1), produces no default event if it later petitions. The recall bound of Section 7.4 treats the development list as complete, an assumption that rests on no check.

**Table IA.M1. Registrants that stop filing with no default event: what they filed within 365 days**

|  | Development | Holdout |
|---|---:|---:|
| Registrants audited | 2,218 | 1,238 |
| Current report tagged Item 1.03, bankruptcy or receivership | 16 | 2 |
| &nbsp;&nbsp;read when the list was built, not the registrant's own proceeding | 14 | 0 |
| &nbsp;&nbsp;never read; read for this audit, no bankruptcy | 2 | 2 |
| &nbsp;&nbsp;missed bankruptcies | 0 | 0 |
| Current report tagged Item 2.04, acceleration of a debt | 113 | 79 |
| &nbsp;&nbsp;not at a takeover's closing | 78 | 44 |
| &nbsp;&nbsp;the same, per 1,000 registrants audited | 35.2 | 35.5 |
| Delisting notice, Item 3.01 or Form 25 | 1,130 | 839 |
| Deregistration, Form 15 | 1,488 | 861 |
| Notice of a late annual report, NT 10-K | 184 | 112 |
| No filing of any form after the window (%) | 54.6 | 67.1 |
| Accuracy ratio, accelerations not at a takeover counted as defaults | 0.691 | 0.660 |
| Accuracy ratio, every acceleration counted | 0.644 | 0.617 |

*Note. The registrants are the exits of Table IA.J1, Panel A, minus the 141 development and 154 holdout last reports that a default event follows within 365 days. A registrant is counted once in a row however many such reports it filed. Development firm-years are ranked by the cross-validated scores, holdout firm-years by the 2012–2018 fit's scores; the counted accelerations join the default firm-years of their own period only. The holdout rate of accelerations not at a takeover exceeds the development rate by 0.4 per 1,000 (−12.1 to 12.5). Intervals resample registrants across both periods together, 2,000 times with the plan's seed; with no event added, the same resampling gives the conditional interval of the decline, 0.028 to 0.153.*

The audit does not test a broader event: a current report tagged Item 2.04 records an event, often a breach or a missed payment, that accelerates a debt. Counting such reports not at a takeover's closing as default firm-years shrinks the decline to 0.030 (−0.030 to 0.091), and counting every acceleration shrinks it to 0.027 (−0.039 to 0.089) (Table IA.M1). The accelerations were not read, some are not defaults, and they are added only among registrants that later stop filing, so these are sensitivities, not estimates (Section 8).

## Internet Appendix IA.N. The refits on the holdout years and the last holdout year

### IA.N.1 The refits on the holdout years: calibration and coefficients

Section 7.6 summarizes Tables IA.N1 to IA.N3. Scored cross-validated, the refits have calibration slopes of 0.947 for the whole pipeline and 0.975 for the logit alone refitted on the 2012–2018 transforms, close to the development figure of 0.939, and the pipeline's slope exceeds the 2012–2018 fit's by 0.154 (0.111 to 0.199). Because the refits are estimated on the holdout population, their slopes sit near 1 either way. Refitted through the 2012–2018 transforms, the logit's coefficients differ from those of Table 3 jointly ($p = 0.008$, unadjusted; Table IA.N2); only the coefficient of interest cover differs at the 5% level, falling from 0.449 to 0.058. The refitted linear score has a slope of 0.77 on the 2012–2018 one and a correlation of 0.970 with it, so the two order the holdout firm-years almost alike, and the refits rank them no better (0.657 and 0.656; Table IA.N1). What the refits leave open is a change that weakens the inputs themselves, so that no weighting of these six ratios ranks the later years as well.

**Table IA.N1. The refits on the holdout years, scored on the holdout firm-years**

| Quantity | Estimate | Standard error | 95% interval |
|---|---:|---:|---:|
| Calibration slope, holdout pipeline, cross-validated scores | 0.947 | 0.054 | [0.842, 1.053] |
| Calibration slope, logit alone refitted on the 2012–2018 transforms | 0.975 | 0.057 | [0.862, 1.087] |
| Holdout pipeline slope minus the 2012–2018 fit's slope | 0.154 | 0.022 | [0.111, 0.199] |
| Accuracy ratio, holdout pipeline, cross-validated scores | 0.657 | 0.024 | [0.610, 0.704] |
| Accuracy ratio, logit alone refitted on the 2012–2018 transforms, cross-validated scores | 0.656 |  |  |

*Note. Holdout firm-years. Slopes are $b$ of equation (16) on cross-validated linear scores, with standard errors clustered by registrant; their intervals are the estimate plus or minus 1.96 standard errors, Wald intervals like that of the 2012–2018 fit's slope in Table IA.F1, which ignore year-level variation. The paired difference and the pipeline's accuracy ratio have percentile intervals from 2,000 resamples of registrants; the logit alone has none (row (m) of Table IA.C1).*

**Table IA.N2. The coefficients of the 2012–2018 fit and of the refits on the holdout firm-years**

| Term | 2012–2018 fit | 2012–2018 firm-years, cross-fitted transforms | Holdout logit, 2012–2018 transforms | Difference | Standard error of the difference | Holdout pipeline, own transforms |
|---|---:|---:|---:|---:|---:|---:|
| Constant, $\beta_0$ | −4.955 | −4.918 | −4.619 |  |  | −4.701 |
| $w_1$ Return on assets | 0.542 | 0.531 | 0.661 | 0.119 | 0.141 | 0.674 |
| $w_2$ Leverage | 0.669 | 0.654 | 0.562 | −0.107 | 0.124 | 0.690 |
| $w_3$ EBITDA to borrowings | 0.448 | 0.467 | 0.267 | −0.182 | 0.120 | 0.477 |
| $w_4$ Interest cover | 0.449 | 0.428 | 0.058 | −0.391 | 0.137 | 0.220 |
| $w_5$ Working capital to assets | 0.169 | 0.158 | 0.263 | 0.094 | 0.178 | 0.350 |
| $w_6$ Change in net income | 0.261 | −0.032 | 0.393 | 0.132 | 0.287 | 0.493 |
| Wald $\chi^2_6$, coefficients equal |  |  |  | 17.4 |  |  |
| $p$-value of the Wald statistic |  |  |  | 0.008 |  |  |

*Note. The 2012–2018 fit is that of Table 3. The cross-fitted column refits that logit on the development firm-years with each firm-year's transform values estimated on the other four parts of the development registrants, so that, as in the holdout logit, no coefficient multiplies a transform estimated on its own registrant's flags; it uses no holdout outcome (crossfit_dev.py), and its standard error for interest cover is 0.098. The difference, its standard error and the joint Wald statistic compare the two logits that multiply the same transforms and come from one logit stacked over both periods with every term interacted with a holdout indicator, clustered by registrant. The last column re-estimates the transforms on the holdout years, so its coefficients are not compared with the others.*

The fall in the coefficient of interest cover coincides with the tagging break of 2025 (Section 3.3), but without 2025 the coefficient is 0.017 (Table IA.N3). Putting interest paid in place of a missing interest expense in both periods, the like-for-like test of Panel B, changes 5,149 holdout and 1,086 development firm-years and raises the two coefficients to 0.293 and 0.546. The difference then is −0.253 ($p = 0.097$) on all holdout years and −0.297 ($p = 0.057$) without 2025, against −0.391 and −0.432 without the substitution: about a third of the reduction (35% and 31%) goes. Without 2025 the six coefficients still differ jointly ($p = 0.025$); Panel C, against the published development logit, is not like for like. In no variant does re-estimation rank better: the logit alone refitted differs from the 2012–2018 fit by at most 0.003, and every paired interval contains zero (Panel D).

**Table IA.N3. The logit refitted on the holdout firm-years without 2025 and with interest paid in place of a missing interest expense**

| Quantity | All holdout years | Without 2025 | Interest paid substituted | Both |
|---|---:|---:|---:|---:|
| *Panel A. The refitted holdout logit* |  |  |  |  |
| Holdout firm-years | 23,027 | 19,505 | 23,027 | 19,505 |
| Default firm-years | 219 | 198 | 219 | 198 |
| Coefficient of interest cover | 0.058 | 0.017 | 0.293 | 0.249 |
| Its standard error | 0.095 | 0.102 | 0.110 | 0.115 |
| Correlation of the refitted and 2012–2018 linear scores | 0.970 | 0.960 | 0.993 | 0.989 |
| *Panel B. Like for like: the development logit with the same interest expense* |  |  |  |  |
| Development coefficient of interest cover | 0.449 | 0.449 | 0.546 | 0.546 |
| Holdout coefficient minus the development one | −0.391 | −0.432 | −0.253 | −0.297 |
| Standard error of the difference | 0.137 | 0.142 | 0.153 | 0.156 |
| p-value of the difference | 0.004 | 0.002 | 0.097 | 0.057 |
| Wald statistic, six coefficients equal, $\chi^2_6$ | 17.4 | 21.2 | 11.9 | 14.4 |
| $p$-value of the Wald statistic | 0.008 | 0.002 | 0.064 | 0.025 |
| *Panel C. Not like for like: the published development logit (0.449)* |  |  |  |  |
| Holdout coefficient minus the development one |  |  | −0.156 | −0.200 |
| Standard error of the difference |  |  | 0.148 | 0.152 |
| p-value of the difference |  |  | 0.294 | 0.189 |
| Wald statistic, six coefficients equal, $\chi^2_6$ |  |  | 10.7 | 13.0 |
| $p$-value of the Wald statistic |  |  | 0.098 | 0.043 |
| *Panel D. Accuracy ratios on the variant's holdout firm-years* |  |  |  |  |
| 2012–2018 fit | 0.654 | 0.646 | 0.664 | 0.656 |
| 95% interval | [0.606, 0.701] | [0.595, 0.697] | [0.617, 0.711] | [0.605, 0.707] |
| Logit alone refitted, cross-validated | 0.656 | 0.649 | 0.662 | 0.654 |
| 95% interval |  | [0.598, 0.702] | [0.615, 0.710] | [0.604, 0.706] |
| Refitted minus the 2012–2018 fit |  | 0.003 | −0.003 | −0.002 |
| 95% interval |  | [−0.012, 0.020] | [−0.011, 0.005] | [−0.013, 0.008] |

*Note. Each column refits the logit alone through the 2012–2018 transform tables, as in Table IA.N2, whose figures the first column reproduces; differences and Wald statistics are computed as there. Interest paid replaces interest expense only where interest expense is missing and interest paid is reported. In Panel B the development firm-years are treated as the holdout ones are (development standard error 0.105 with the substitution); Panel C keeps those of Table 3. Panel D intervals are 95% percentile intervals from 2,000 resamples of holdout registrants with the plan's seed, the differences paired; the first column's are those of Table 4, and the logit alone has none on all holdout years (row (m) of Table IA.C1).*

### IA.N.2 The last holdout year: interest cover and censoring

In the break of Section 3.3 the share of firm-years with any interest-expense tag that the panel reads fell from 59.5% in 2024 to 30.6% in 2025. With interest paid in place of a missing interest expense, which gives 73.8% of 2025 an interest cover, the holdout accuracy ratio is 0.664 (Table IA.N3), and 2025 alone scores 0.756 against 0.730. On the development firm-years the same substitution changes 1,086 firm-years with 13 default firm-years and moves the cross-validated accuracy ratio to 0.748, 0.003 above the published 0.745 (paired interval −0.001 to 0.008). With the substitution in both periods the decline is 0.083 (0.022 to 0.144), 0.007 below 0.090.

Every holdout firm-year has its 365 days observed. Leaving out the 249 filed after 19 August 2025 (one default firm-year), or the 500 filed after 19 May 2025 (3, an O/E ratio of 0.72), leaves the accuracy ratio at 0.653, with an O/E ratio of 1.15 on the rest in the second case.

## References for the Internet Appendix

Anderson, M.L. and Magruder, J. (2017). Split-sample strategies for avoiding false discoveries. NBER Working Paper 23544.

Banerjee, A., Duflo, E., Finkelstein, A., Katz, L.F., Olken, B.A. and Sautmann, A. (2020). In praise of moderation: suggestions for the scope and use of pre-analysis plans for RCTs in economics. NBER Working Paper 26993.

Basel Committee on Banking Supervision [BCBS] (2006). *International Convergence of Capital Measurement and Capital Standards: A Revised Framework, Comprehensive Version.* Basel: Bank for International Settlements, June, paragraphs 452–453. https://www.bis.org/publ/bcbs128.pdf

Bates, S., Hastie, T. and Tibshirani, R. (2024). Cross-validation: what does it estimate and how well does it do it? *Journal of the American Statistical Association*, 119(546), 1434–1445.

Benjamini, Y. and Hochberg, Y. (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. *Journal of the Royal Statistical Society: Series B (Methodological)*, 57(1), 289–300.

Burlig, F. (2018). Improving transparency in observational social science research: a pre-analysis plan approach. *Economics Letters*, 168, 56–60.

Cameron, A.C., Gelbach, J.B. and Miller, D.L. (2011). Robust inference with multiway clustering. *Journal of Business & Economic Statistics*, 29(2), 238–249.

Campbell, J.Y., Hilscher, J. and Szilagyi, J. (2008). In search of distress risk. *Journal of Finance*, 63(6), 2899–2939.

Christensen, G. and Miguel, E. (2018). Transparency, reproducibility, and the credibility of economics research. *Journal of Economic Literature*, 56(3), 920–980.

Clopper, C.J. and Pearson, E.S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika*, 26(4), 404–413.

Dorfman, D.D. and Alf, E., Jr. (1969). Maximum-likelihood estimation of parameters of signal-detection theory and determination of confidence intervals: rating-method data. *Journal of Mathematical Psychology*, 6(3), 487–496.

Dunn, O.J. (1961). Multiple comparisons among means. *Journal of the American Statistical Association*, 56(293), 52–64.

Fafchamps, M. and Labonne, J. (2017). Using split samples to improve inference on causal effects. *Political Analysis*, 25(4), 465–482.

Harvey, C.R. (2017). Presidential address: the scientific outlook in financial economics. *Journal of Finance*, 72(4), 1399–1440.

Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2), 65–70.

Kish, L. (1965). *Survey Sampling.* New York: Wiley.

McCullagh, P. (2000). Resampling and exchangeable arrays. *Bernoulli*, 6(2), 285–301.

Murphy, A.H. (1973). A new vector partition of the probability score. *Journal of Applied Meteorology*, 12(4), 595–600.

Ohlson, J.A. (1980). Financial ratios and the probabilistic prediction of bankruptcy. *Journal of Accounting Research*, 18(1), 109–131.

Olken, B.A. (2015). Promises and perils of pre-analysis plans. *Journal of Economic Perspectives*, 29(3), 61–80.

Owen, A.B. (2007). The pigeonhole bootstrap. *Annals of Applied Statistics*, 1(2), 386–411.

Rubin, D.B. (1981). The Bayesian bootstrap. *Annals of Statistics*, 9(1), 130–134.

S&P Global Ratings [S&P] (2009). General criteria: Rating implications of exchange offers and similar restructurings, update. 12 May 2009 (archived). https://spratings.spglobal.com/ratings/en/regulatory/article/-/view/sourceId/5402557

Satterthwaite, F.E. (1946). An approximate distribution of estimates of variance components. *Biometrics Bulletin*, 2(6), 110–114.

Securities and Exchange Commission (2009). *Interactive Data to Improve Financial Reporting.* Release No. 33-9002, January. Washington, DC: SEC.
