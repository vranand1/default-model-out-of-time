# Replication notes

These notes accompany the paper and its Internet Appendix. They hold the procedural record that the Internet Appendix summarizes: the record of the analysis plan, the wording changed after the holdout evaluation, the program behind every analysis made after that evaluation, the variances behind Internet Appendix IA.E.4, and every member of the multiplicity family of Table IA.G1 with its adjusted values. Nothing here is a result that the paper does not report.

## 1. The record of the plan

The log of the holdout evaluation records it at 09:47:04 on 30 November 2026, with three digests: of the plan's settings in the test script (the headline statistic, the secondary cuts, the number of resamples, the seed, the confidence level, the number of calibration bands, the range for the O/E ratio and the name of the dating statistic), of the four test functions and of the whole test script. The repository gives the digests. They cover code and settings only. The decision rules and the sentences written in advance are prose in the plan file, which no digest covers, so nothing but the author's own record ties them to the run. The plan and the log were made public on 5 December 2026, after the run, and no third party holds an earlier copy.

The flat-rate dispersion of 12.2 needs only the yearly counts and firm-years; the plan quotes it from the counts the sample script had printed, although the output file that prints it now was written after the evaluation.

## 2. The early holdout run

On 28 November 2026, two days before the plan, an early version of the test pipeline ran on the holdout firm-years and read their default flags. Its two output files, both of which existed when the plan was written, hold every statistic the plan later named, computed with a different resampling seed: the headline accuracy ratio, the comparisons with Z″ and the lease adjustment, the dating bias and fit effect of fiscal-year-end dating, the O/E ratio, the calibration bands, intercept and slope, the results by year and by registrant group, and the shares captured. One file also holds the accuracy ratio of the gap year 2019, which no part of the paper uses. The statement that the flags were opened once is true of the test script, not of the whole project.

## 3. Wording changed after the evaluation

The plan's original sentence on the yearly intervals reads: "The intervals by year are wide (2021 has 5 flagged rows, and its interval spans about half the scale), so I read no trend into them." Section 6.4 replaces it with: "The yearly accuracy ratios have wide intervals, so I read no trend into them (2021 has 5 default firm-years, and its interval is 0.760 to 0.953)." After the evaluation the plan's wording was also shortened, its figures rounded and two sentences added: on comparisons read together, and on the slope's margin.

## 4. Analyses made after the holdout evaluation

Table R1 lists every analysis made after the holdout evaluation, the firm-years it used, where the paper reports it and the program of the repository that makes it. The scripts cite the earlier letters of Table IA.C1, under which rows (m) and (n) were (p) and (q).

**Table R1. Analyses and reporting scripts added after the holdout evaluation**

| Analysis | Firm-years | Where | Program |
|---|---|---|---|
| *Panel A. Model, sample and standard errors* | | | |
| First fit on seven inputs; lease shares, interest tags, returning filers; probability ceiling | Development; no flag | Sections 3 and 4, Table IA.D1 | dev_first_fit_benchmarks_dispersion.py, data_notes.py |
| Cross-validated accuracy ratio over 25 assignments to folds | Development | Section 4.2, Table IA.E2 | devside.py |
| Resampling study of the standard errors | Development | Tables 3 and IA.D2 | se_diagnosis.py |
| Development standard error by nested cross-validation | Development | Section 5.4, Table IA.E1 | nested_cv_dev_se.py |
| Dispersion of the yearly counts; spread of the yearly accuracy ratios | Both | Section 5.3, IA.F.2 | dev_first_fit_benchmarks_dispersion.py |
| *Panel B. Results of Section 6* | | | |
| Paired interval for the decline | Both | Sections 6.1 and 7.1, Table 9 | after_opening.py |
| Continuing minus new registrants; accuracy by CIK vintage | Holdout | Table 5, IA.J.4 | holdout_groups_lags_benchmarks.py |
| Intervals for the development shares of Table 6 | Development | Table 6 | table8_dev.py |
| Intervals for the holdout shares of Table 6, model minus Z″ | Holdout | Table 6 | holdout_posthoc_i_shares.py |
| Re-estimated benchmarks, development and holdout | Both | Tables IA.H1 and IA.H2 | dev_first_fit_benchmarks_dispersion.py, holdout_groups_lags_benchmarks.py |
| Clopper–Pearson intervals of the holdout bands; development reliability curve | Both | Figure 3 | fig_ref11.py, fig2_serif.py |
| Excess of defaults in bands 1 to 8; probability scores | Both | IA.F | holdout_inperiod_stops_bootstrap.py |
| Exact Poisson-binomial independence ranges | No flag | Table 8 | table11_pb.py |
| Split of the dating bias by source | Holdout | Table IA.I2 | after_opening.py |
| Dating bias on development firm-years, equation (IA.I1) | Development | Table IA.I3 | late_filers.py |
| Lags of three, four and six months after the fiscal year end | Holdout | Table IA.I1 | holdout_groups_lags_benchmarks.py, holdout_inperiod_stops_bootstrap.py |
| *Panel C. The decomposition and the intervals of Section 7.1* | | | |
| Refits on the holdout years against the 2012–2018 fit | Both | Table 9 | holdout_inperiod_stops_bootstrap.py |
| Gain with training size and pooling removed | Both | Table 9 | held_bc.py |
| Decline reweighted to the development mix; decline for shared registrants | Both | Tables 9 and IA.E1 | holdout_groups_lags_benchmarks.py |
| Decline with holdout years left out or resampled; Table IA.E4 | Both | Tables 9, IA.E1 and IA.E4 | holdout_groups_lags_benchmarks.py |
| Holdout side refitted on 1,000 resamples, of registrants and of registrants and years | Both | Tables 9 and IA.E1 | holdout_inperiod_stops_bootstrap.py |
| Pilot refit on 200 resamples, made before the run on 1,000 | Both | Not reported | holdout_groups_lags_benchmarks.py |
| Development side refitted on 2,000 resamples, of registrants and of registrants and years | Development | Tables 9 and IA.E1 | dev_refit_years.py |
| Four resampling designs, scores fixed | Development | IA.E.1 | twoway_dev.py |
| Four resampling designs, pipeline refitted; two-way year component | Development | IA.E.1 | twoway_refit_dev.py |
| Four designs under multinomial and Bayesian weights | Development | Table R2 of these notes; IA.E.4 | bayes_boot_dev.py |
| Interval with the development side under Bayesian weights | Printed | Table IA.E1 | bayes_boot_dev.py (its interval option), check_post.py |
| Degrees of freedom and the unconditional interval; intervals with the firm-year variance removed once, and with the year components set to zero | Printed | Tables 9 and IA.E1 | check_post.py |
| Intervals over the six holdout years with the $t_5$ quantile | Printed | Tables 9 and IA.E1 | check_post.py |
| Leave-one-year-out jackknife of the development side, refitted, and its check interval | Development; printed | Table IA.E1 | dev_jackknife_years.py, check_post.py |
| Sizes of three biases of Table IA.E3 | Development | IA.E.1 | bias_sizes.py |
| Decline, population term and gain at four origins inside 2012–2018 | Development | Table IA.E5 | devside_gap_terms.py |
| Calibration slope of a fit on 2012–2015, scored on 2017 and 2018 | Development | IA.E.3 | devcheck.py |
| Simultaneous intervals of the plan's decision rules, equation (IA.B1); the paired decline widened | Printed | Table IA.B2 | check_post.py |
| *Panel D. Registrant groups, covariate shift, benchmarks and recall, Section 7* | | | |
| Two populations compared without outcomes; filing exits | No flag | Tables 2 and IA.J1 | populations_and_stops.py, missing_groups.py, registrant_age.py |
| Covariate-shift reweighting, pooled, inputs only and age variants | Covariates | Table 10, IA.L.1 | covshift.py, registrant_age.py |
| Reweighting to new registrants and to CIK vintage 2019 or later; overlap | Covariates | Table 10, IA.L.2 | cohort_overlap.py, registrant_age.py |
| Reweighting to the mixture of the two groups, split into pairs | Covariates | Table IA.L1 | reweight_within_cross.py, registrant_age.py |
| Intervals for Tables 10 and IA.L1, every classifier refitted | Covariates | Tables 10 and IA.L1 | refit_subgroups.py, registrant_age.py |
| Shortfall of new registrants beyond the covariate-shift prediction | Printed | IA.L.2 | check_post.py |
| Development accuracy by subgroup | Development | Table IA.L2 | subgroups.py, registrant_age.py |
| Holdout pairs within and across the two registrant groups | Holdout | Table IA.J2 | holdout_posthoc_g_pairs.py |
| Search of the panel for entry through a special-purpose acquisition company | No flag | Table IA.C1 | holdout_posthoc_q_despac.py |
| Flag for entry through a special-purpose acquisition company; accuracy with and without | Holdout | Table IA.J3 | fetch_despac.py, holdout_posthoc_q_despac_edgar.py |
| Registrants that stop filing for 12 or 24 months | Holdout | IA.J.2 | holdout_inperiod_stops_bootstrap.py |
| Cumulative accuracy profiles, drawn and redrawn | Both | Figure 2 | fig_cap.py, fig4_serif.py |
| Declines of the benchmarks and of the model on each benchmark's firm-years | Printed | Table 11 | check_post.py |
| Published Z″ on the development Z″ firm-years | Development | Table 11 | zpp_dev.py |
| Declines of the Z″ logit, published Z″ and the model at four origins; binormal implication | Development; printed | Table IA.H3 | dev_zpp_origins.py |
| Accuracy ratio under incomplete recall: equation (18) and the binormal bound | Printed | IA.K | recall_sensitivity.py |
| Binormal ROC curve of the development scores; the bound rerun | Development | IA.K | binormal_dev.py |
| Recall audit of registrants that stop filing; accelerations counted as defaults | Both | Table IA.M1 | fetch_recall.py, recall_audit.py |
| *Panel E. Calibration, re-estimation and interest cover, Section 7.6* | | | |
| Coefficients and calibration slopes of the refits on the holdout years | Both | Tables IA.N1 and IA.N2 | held_bc.py, check_post.py |
| Logit refitted without 2025 and with interest paid in place of a missing interest expense | Both | Table IA.N3 | holdout_posthoc_h_interest.py |
| Interest cover in 2025; holdout accuracy with interest paid substituted | Holdout | Section 6.1, IA.N.2 | holdout_groups_lags_benchmarks.py |
| Development accuracy with interest paid substituted; the decline with it in both periods | Development; printed | Section 6.1, IA.N.2 | interest_paid_dev.py, check_post.py |
| Censoring cuts at 19 May and 19 August 2025 | Holdout | IA.N.2 | holdout_inperiod_stops_bootstrap.py |
| The development logit on cross-fitted transforms | Development | Section 7.6, Table IA.N2 | crossfit_dev.py |
| The post hoc results adjusted for multiplicity | Printed | Section 5.4, Table IA.G1 | posthoc_multiplicity.py |

*Note. Firm-years: "Development" uses development firm-years only and no holdout outcome; "Holdout" reads the holdout default flags, using development firm-years at most to name each registrant's group; "Both" reads the holdout default flags and development firm-years; "Covariates" reads development firm-years and the covariates of holdout firm-years, with no holdout flag; "No flag" reads firm-years of either period without their default flags; "Printed" is arithmetic on printed or saved figures, with no data file read. Where: sections and tables of the paper, or subsections of this Internet Appendix. Program: the program of the replication package that makes the analysis; for arithmetic on printed figures, the program that records each formula. Figure 1 is a schematic drawn from no data.*

## 5. The variances behind Internet Appendix IA.E.4

**Table R2. The variance of the cross-validated development accuracy ratio under multinomial and Bayesian weights**

| Variance | Refitted, multinomial | Refitted, Bayesian | Scores fixed, multinomial | Scores fixed, Bayesian | Refitted, multinomial, earlier run |
|---|---:|---:|---:|---:|---:|
| Registrants resampled | 0.000459 | 0.000477 | 0.000374 | 0.000375 | 0.000469 |
| Years resampled | 0.000331 | 0.000297 | 0.000314 | 0.000272 | 0.000307 |
| Firm-years resampled | 0.000452 | 0.000458 | 0.000362 | 0.000359 | 0.000456 |
| Registrants and years resampled, crossed | 0.001613 | 0.001401 | 0.000978 | 0.000912 | 0.001574 |
| Sum of the three single designs | 0.001242 | 0.001233 | 0.001050 | 0.001005 | 0.001232 |
| Excess: crossed minus the sum | 0.000371 | 0.000169 | −0.000072 | −0.000093 | 0.000342 |
| Monte Carlo standard error of the excess | 0.000027 | 0.000017 | 0.000010 | 0.000010 | |
| Year part: crossed minus registrants alone | 0.001154 | 0.000924 | 0.000604 | 0.000538 | 0.001105 |

*Note. Development firm-years only; no holdout outcome is used. The first four columns have 20,000 resamples of each design under each scheme, with the cross-validation folds fixed and the pipeline refitted or the cross-validated scores held fixed and reweighted; the Monte Carlo standard errors of the single designs are at most 0.000005, and those of the crossed design at most 0.000028. The last column is the earlier multinomial run, with 2,000 resamples and the folds assigned anew on each.*

## 6. Calibration bands 1 to 4

The plan pooled bands 1 to 4 of Table 7 and fixed that they are not read one at a time, because they hold too few default firm-years. Table R3 gives them separately for the record, as the saved output of the holdout evaluation (`test/calibration.csv`) holds them; it supports no conclusion.

**Table R3. Calibration bands 1 to 4 on the holdout firm-years**

| Band | Range per 1,000 | Firm-years | Default firm-years | Predicted default firm-years | Observed per 1,000 | Predicted per 1,000 |
|---|---|---:|---:|---:|---:|---:|
| 1 | 0.00 to 0.17 | 1,724 | 0 | 0.23 | 0.00 | 0.13 |
| 2 | 0.17 to 0.31 | 1,649 | 0 | 0.40 | 0.00 | 0.24 |
| 3 | 0.31 to 0.53 | 2,130 | 5 | 0.89 | 2.35 | 0.42 |
| 4 | 0.53 to 0.87 | 2,257 | 2 | 1.59 | 0.89 | 0.71 |

*Note. As Table 7 of the paper. A firm-year whose probability equals a limit goes to the lower band.*

## 7. The multiplicity family of Table IA.G1

The family is fixed by type: every post hoc interval for a contrast whose value under no effect is zero, and every post hoc test statistic, each counted once, whether or not it excludes zero. It leaves out levels, Monte Carlo standard errors, alternative intervals for the same estimand and the planned statistics. The $p$-values are two-sided normal approximations to the estimate over its standard error (the width of the 95% interval over 3.92 where no standard error is saved); the Pearson, likelihood-ratio and Wald tests enter with their chi-squared $p$-values. Holm is the adjustment of Holm (1979); the $q$-value is that of Benjamini and Hochberg (1995). The program posthoc_multiplicity.py writes post/posthoc_multiplicity.csv from the output files of post/ alone. The 106 results follow.

| Group | Result | Where | Estimate | Standard error | $p$-value | Holm | $q$-value |
|---|---|---|---:|---:|---:|---:|---:|
| Decline and decomposition | Decline, paired over registrants (conditional) | Table 9 | 0.0902 | 0.0316 | 0.004 | 0.378 | 0.023 |
| Decline and decomposition | Population term | Table 9 | 0.0874 | 0.0306 | 0.004 | 0.378 | 0.023 |
| Decline and decomposition | Re-estimation gain | Table 9 | 0.0028 | 0.0100 | 0.781 | 1.000 | 0.862 |
| Decline and decomposition | Re-estimation gain, training size and pooling removed | Table 9 | 0.0058 | 0.0099 | 0.561 | 1.000 | 0.749 |
| Decline and decomposition | Decline, holdout reweighted to the development mix of cells | Table 9 | 0.0783 | 0.0355 | 0.027 | 1.000 | 0.093 |
| Decline and decomposition | Reweighting minus no reweighting, holdout accuracy ratio | IA.E.1 | 0.0119 | 0.0208 | 0.566 | 1.000 | 0.749 |
| Decline and decomposition | Decline, unconditional (registrants and years resampled, refitted) | Table 9 | 0.0902 | 0.0596 | 0.130 | 1.000 | 0.283 |
| Decline and decomposition | Decline, the 3,267 shared registrants | Table IA.E1 | 0.0930 | 0.0568 | 0.102 | 1.000 | 0.239 |
| Decline and decomposition | Decline, interest paid substituted in both periods | Section 6.1 | 0.0832 | 0.0311 | 0.007 | 0.623 | 0.034 |
| Inside the development years | Decline, origin 2013 | Table IA.E5 | 0.0812 | 0.0458 | 0.076 | 1.000 | 0.197 |
| Inside the development years | Population term, origin 2013 | Table IA.E5 | 0.0426 | 0.0440 | 0.333 | 1.000 | 0.561 |
| Inside the development years | Re-estimation gain, origin 2013 | Table IA.E5 | 0.0386 | 0.0142 | 0.007 | 0.573 | 0.033 |
| Inside the development years | Decline, origin 2014 | Table IA.E5 | 0.0148 | 0.0429 | 0.731 | 1.000 | 0.831 |
| Inside the development years | Population term, origin 2014 | Table IA.E5 | 0.0028 | 0.0438 | 0.949 | 1.000 | 0.962 |
| Inside the development years | Re-estimation gain, origin 2014 | Table IA.E5 | 0.0119 | 0.0139 | 0.390 | 1.000 | 0.589 |
| Inside the development years | Decline, origin 2015 | Table IA.E5 | 0.0033 | 0.0464 | 0.944 | 1.000 | 0.962 |
| Inside the development years | Population term, origin 2015 | Table IA.E5 | 0.0174 | 0.0503 | 0.729 | 1.000 | 0.831 |
| Inside the development years | Re-estimation gain, origin 2015 | Table IA.E5 | −0.0141 | 0.0207 | 0.496 | 1.000 | 0.693 |
| Inside the development years | Decline, origin 2016 | Table IA.E5 | −0.0259 | 0.0550 | 0.638 | 1.000 | 0.823 |
| Inside the development years | Population term, origin 2016 | Table IA.E5 | 0.1178 | 0.0865 | 0.173 | 1.000 | 0.359 |
| Inside the development years | Re-estimation gain, origin 2016 | Table IA.E5 | −0.1437 | 0.0478 | 0.003 | 0.238 | 0.017 |
| Inside the development years | Training-size bias: four fifths minus 16/25 | IA.E.2 | 0.0014 | 0.0032 | 0.659 | 1.000 | 0.831 |
| Inside the development years | Overlap bias: seen minus unseen registrants, origin 2013 | IA.E.2 | 0.0100 | 0.0280 | 0.722 | 1.000 | 0.831 |
| Inside the development years | Overlap bias: seen minus unseen registrants, origin 2014 | IA.E.2 | −0.0235 | 0.0202 | 0.245 | 1.000 | 0.472 |
| Inside the development years | Overlap bias: seen minus unseen registrants, origin 2015 | IA.E.2 | −0.0324 | 0.0399 | 0.416 | 1.000 | 0.604 |
| Inside the development years | Overlap bias: seen minus unseen registrants, origin 2016 | IA.E.2 | −0.0670 | 0.0539 | 0.214 | 1.000 | 0.420 |
| Registrant groups | Continuing minus new registrants | Table 5 | 0.2007 | 0.0587 | 0.001 | 0.062 | 0.007 |
| Registrant groups | Pairs across minus within the groups | Table IA.J2 | −0.0369 | 0.0159 | 0.020 | 1.000 | 0.077 |
| Registrant groups | Defaults of new against non-defaults of continuing, minus within continuing | Table IA.J2 | −0.0407 | 0.0462 | 0.378 | 1.000 | 0.589 |
| Registrant groups | Defaults of continuing against non-defaults of new, minus within continuing | Table IA.J2 | −0.1391 | 0.0160 | <0.001 | <0.001 | <0.001 |
| Registrant groups | The first cross kind minus the second | Table IA.J2 | 0.0984 | 0.0553 | 0.075 | 1.000 | 0.197 |
| Registrant groups | Pooled minus within continuing: part from pairs within new | Table IA.J2 | −0.0227 | 0.0070 | 0.001 | 0.111 | 0.011 |
| Registrant groups | Pooled minus within continuing: part from defaults of new | Table IA.J2 | −0.0114 | 0.0130 | 0.381 | 1.000 | 0.589 |
| Registrant groups | Pooled minus within continuing: part from defaults of continuing | Table IA.J2 | −0.0243 | 0.0031 | <0.001 | <0.001 | <0.001 |
| Registrant groups | Pooled minus within continuing registrants | Table IA.J2 | −0.0583 | 0.0186 | 0.002 | 0.164 | 0.014 |
| Registrant groups | SPAC flag (narrow): pooled, without minus with the flagged | Table IA.J3 | 0.0336 | 0.0139 | 0.015 | 1.000 | 0.061 |
| Registrant groups | SPAC flag (narrow): continuing minus new, flagged set aside | Table IA.J3 | 0.1538 | 0.0618 | 0.013 | 1.000 | 0.052 |
| Registrant groups | SPAC flag (narrow): change in the difference between the groups | Table IA.J3 | −0.0469 | 0.0433 | 0.278 | 1.000 | 0.508 |
| Registrant groups | SPAC flag (broad): pooled, without minus with the flagged | Table IA.J3 | 0.0431 | 0.0146 | 0.003 | 0.281 | 0.019 |
| Registrant groups | SPAC flag (broad): continuing minus new, flagged set aside | Table IA.J3 | 0.1287 | 0.0610 | 0.035 | 1.000 | 0.109 |
| Registrant groups | SPAC flag (broad): change in the difference between the groups | Table IA.J3 | −0.0720 | 0.0458 | 0.115 | 1.000 | 0.266 |
| Covariate shift | Predicted decline, pooled | Table 10 | 0.0012 | 0.0132 | 0.925 | 1.000 | 0.962 |
| Covariate shift | Predicted decline, inputs only | Table 10 | 0.0239 | 0.0112 | 0.033 | 1.000 | 0.105 |
| Covariate shift | Predicted decline, new registrants | Table 10 | 0.1320 | 0.0710 | 0.063 | 1.000 | 0.180 |
| Covariate shift | Predicted decline, CIK vintage 2019 or later | Table 10 | 0.1437 | 0.1417 | 0.311 | 1.000 | 0.540 |
| Covariate shift | Predicted decline, mixture of the two groups | Table IA.L1 | 0.0212 | 0.0185 | 0.252 | 1.000 | 0.478 |
| Covariate shift | Mixture: cross minus within pairs | Table IA.L1 | −0.0423 | 0.0137 | 0.002 | 0.182 | 0.015 |
| Covariate shift | Predicted decline, age capped at three years | IA.L.1 | 0.0030 | 0.0131 | 0.819 | 1.000 | 0.886 |
| Covariate shift | Predicted decline, age from the first annual report | IA.L.1 | 0.0004 | 0.0159 | 0.978 | 1.000 | 0.978 |
| Covariate shift | Shortfall of new registrants beyond the prediction | IA.L.2 | 0.1006 | 0.0895 | 0.261 | 1.000 | 0.486 |
| Covariate shift | Development: young minus older registrants | Table IA.L2 | −0.0491 | 0.1336 | 0.713 | 1.000 | 0.831 |
| Covariate shift | Development: first minus later annual reports | Table IA.L2 | −0.1891 | 0.2011 | 0.347 | 1.000 | 0.575 |
| Covariate shift | Development: change in net income missing minus present | Table IA.L2 | −0.0387 | 0.0529 | 0.464 | 1.000 | 0.664 |
| Covariate shift | Development: interest cover missing minus present | Table IA.L2 | −0.0405 | 0.0468 | 0.387 | 1.000 | 0.589 |
| Benchmarks and shares | Model minus Z″, share in the riskiest tenth (points) | Table 6 | 18.05 | 4.2854 | <0.001 | 0.003 | <0.001 |
| Benchmarks and shares | Model minus Z″, share in the riskiest fifth (points) | Table 6 | 24.88 | 4.3335 | <0.001 | <0.001 | <0.001 |
| Benchmarks and shares | Model minus the logit on the ratios of Z″ | Table IA.H2 | 0.0658 | 0.0255 | 0.010 | 0.805 | 0.042 |
| Benchmarks and shares | Model minus the O-score | Table IA.H2 | 0.0861 | 0.0290 | 0.003 | 0.272 | 0.019 |
| Benchmarks and shares | Model minus the accounting hazard logit | Table IA.H2 | 0.1768 | 0.0332 | <0.001 | <0.001 | <0.001 |
| Benchmarks and shares | Development: decline of the Z″ logit minus published Z″, origin 2013 | Table IA.H3 | 0.0976 | 0.0536 | 0.068 | 1.000 | 0.186 |
| Benchmarks and shares | Development: decline of the model minus published Z″, origin 2013 | Table IA.H3 | 0.0660 | 0.0623 | 0.289 | 1.000 | 0.520 |
| Benchmarks and shares | Development: decline of the Z″ logit minus published Z″, origin 2014 | Table IA.H3 | 0.0261 | 0.0648 | 0.687 | 1.000 | 0.831 |
| Benchmarks and shares | Development: decline of the model minus published Z″, origin 2014 | Table IA.H3 | 0.0199 | 0.0528 | 0.705 | 1.000 | 0.831 |
| Benchmarks and shares | Development: decline of the Z″ logit minus published Z″, origin 2015 | Table IA.H3 | 0.0260 | 0.0776 | 0.737 | 1.000 | 0.831 |
| Benchmarks and shares | Development: decline of the model minus published Z″, origin 2015 | Table IA.H3 | 0.0049 | 0.0552 | 0.929 | 1.000 | 0.962 |
| Benchmarks and shares | Development: decline of the Z″ logit minus published Z″, origin 2016 | Table IA.H3 | 0.0649 | 0.0956 | 0.497 | 1.000 | 0.693 |
| Benchmarks and shares | Development: decline of the model minus published Z″, origin 2016 | Table IA.H3 | −0.0183 | 0.0577 | 0.751 | 1.000 | 0.838 |
| Recall and the event | Binormal shape: unequal against equal variances (likelihood ratio) | IA.K | 30.10 |  | <0.001 | <0.001 | <0.001 |
| Recall and the event | Decline, accelerations not at a takeover counted | IA.M | 0.0302 | 0.0307 | 0.326 | 1.000 | 0.557 |
| Recall and the event | Decline, every acceleration counted | IA.M | 0.0274 | 0.0326 | 0.400 | 1.000 | 0.589 |
| Recall and the event | Accelerations per 1,000 registrants audited, holdout minus development | Table IA.M1 | 0.3744 | 6.2826 | 0.952 | 1.000 | 0.962 |
| Dating | Fiscal year end minus filing date, 2012-2018 fit | Table IA.I1 | 0.0214 | 0.0123 | 0.081 | 1.000 | 0.204 |
| Dating | Three-month lag minus filing date | Table IA.I1 | −0.0052 | 0.0060 | 0.390 | 1.000 | 0.589 |
| Dating | Four-month lag minus filing date | Table IA.I1 | 0.0018 | 0.0068 | 0.791 | 1.000 | 0.864 |
| Dating | Six-month lag minus filing date | Table IA.I1 | −0.0040 | 0.0118 | 0.735 | 1.000 | 0.831 |
| Dating | Fiscal year end minus a three-month lag | Table IA.I1 | 0.0266 | 0.0125 | 0.033 | 1.000 | 0.105 |
| Dating | Fiscal year end minus a six-month lag | Table IA.I1 | 0.0254 | 0.0171 | 0.137 | 1.000 | 0.291 |
| Dating | Dating bias, step 1: reports only fiscal-year-end dating holds | Table IA.I2 | 0.0243 | 0.0073 | 0.001 | 0.086 | 0.009 |
| Dating | Dating bias, step 2: flags of the common reports | Table IA.I2 | 0.0011 | 0.0130 | 0.932 | 1.000 | 0.962 |
| Dating | Dating bias, step 4: reports only filing-date dating holds | Table IA.I2 | 0.0000 | 0.0000 | 0.924 | 1.000 | 0.962 |
| Dating | Development: dating bias | Table IA.I3 | 0.0293 | 0.0127 | 0.021 | 1.000 | 0.077 |
| Dating | Development: intercept of equation (IA.I1) | Table IA.I3 | 0.0217 | 0.0140 | 0.122 | 1.000 | 0.275 |
| Dating | Development: slope of equation (IA.I1) | Table IA.I3 | 0.0384 | 0.0573 | 0.503 | 1.000 | 0.693 |
| Calibration and coefficients | Calibration slope, refits minus the 2012-2018 fit | Table IA.N1 | 0.1539 | 0.0222 | <0.001 | <0.001 | <0.001 |
| Calibration and coefficients | Coefficient of return on assets, holdout minus development | Table IA.N2 | 0.1192 | 0.1407 | 0.397 | 1.000 | 0.589 |
| Calibration and coefficients | Coefficient of leverage, holdout minus development | Table IA.N2 | −0.1067 | 0.1243 | 0.391 | 1.000 | 0.589 |
| Calibration and coefficients | Coefficient of EBITDA to borrowings, holdout minus development | Table IA.N2 | −0.1815 | 0.1202 | 0.131 | 1.000 | 0.283 |
| Calibration and coefficients | Coefficient of interest cover, holdout minus development | Table IA.N2 | −0.3907 | 0.1374 | 0.004 | 0.383 | 0.023 |
| Calibration and coefficients | Coefficient of working capital to assets, holdout minus development | Table IA.N2 | 0.0937 | 0.1784 | 0.600 | 1.000 | 0.785 |
| Calibration and coefficients | Coefficient of change in net income, holdout minus development | Table IA.N2 | 0.1323 | 0.2868 | 0.645 | 1.000 | 0.823 |
| Calibration and coefficients | Six coefficients equal, all holdout years (Wald) | Table IA.N2 |  |  | 0.008 | 0.667 | 0.035 |
| Calibration and coefficients | Coefficient of interest cover, holdout minus development, without 2025 | Table IA.N3 | −0.4319 | 0.1422 | 0.002 | 0.219 | 0.017 |
| Calibration and coefficients | Six coefficients equal, without 2025 (Wald) | Table IA.N3 |  |  | 0.002 | 0.162 | 0.014 |
| Calibration and coefficients | Coefficient of interest cover, holdout minus development, interest paid substituted | Table IA.N3 | −0.2529 | 0.1526 | 0.097 | 1.000 | 0.237 |
| Calibration and coefficients | Six coefficients equal, interest paid substituted (Wald) | Table IA.N3 |  |  | 0.064 | 1.000 | 0.180 |
| Calibration and coefficients | Coefficient of interest cover, holdout minus development, without 2025, interest paid substituted | Table IA.N3 | −0.2970 | 0.1561 | 0.057 | 1.000 | 0.168 |
| Calibration and coefficients | Six coefficients equal, without 2025, interest paid substituted (Wald) | Table IA.N3 |  |  | 0.025 | 1.000 | 0.088 |
| Calibration and coefficients | Coefficient of interest cover, holdout minus development, interest paid, published development logit | Table IA.N3 | −0.1558 | 0.1485 | 0.294 | 1.000 | 0.520 |
| Calibration and coefficients | Six coefficients equal, interest paid, published development logit (Wald) | Table IA.N3 |  |  | 0.098 | 1.000 | 0.237 |
| Calibration and coefficients | Coefficient of interest cover, holdout minus development, without 2025, interest paid, published development logit | Table IA.N3 | −0.1999 | 0.1520 | 0.189 | 1.000 | 0.377 |
| Calibration and coefficients | Six coefficients equal, without 2025, interest paid, published development logit (Wald) | Table IA.N3 |  |  | 0.043 | 1.000 | 0.129 |
| Calibration and coefficients | Logit alone refitted minus the 2012-2018 fit, without 2025 | Table IA.N3 | 0.0034 | 0.0081 | 0.679 | 1.000 | 0.831 |
| Calibration and coefficients | Logit alone refitted minus the 2012-2018 fit, interest paid substituted | Table IA.N3 | −0.0027 | 0.0042 | 0.523 | 1.000 | 0.711 |
| Calibration and coefficients | Logit alone refitted minus the 2012-2018 fit, without 2025, interest paid substituted | Table IA.N3 | −0.0022 | 0.0053 | 0.679 | 1.000 | 0.831 |
| Calibration and coefficients | Development: interest paid substituted minus published | IA.N.2 | 0.0031 | 0.0023 | 0.178 | 1.000 | 0.363 |
| Yearly counts | Six yearly counts against the model's predictions (Pearson) | Section 6.4 | 66.57 |  | <0.001 | <0.001 | <0.001 |
