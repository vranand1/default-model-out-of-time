"""Act 6: check the post, then export the published text.

    python check_post.py            the report; also writes numbers_audit.csv
    python check_post.py --export   the report, then post.md if no hard check fails

Reads   draft.md, and the .csv, .txt and .json files that the scripts of Acts 1 to 5 wrote (FILES below)
Writes  numbers_audit.csv   one line per number in the post: where it stands, and the file that holds it
        post.md             with --export: draft.md without its comments and without the draft banner

How the script is laid out. Everything below the line "plumbing" is the checking machinery. The five entries above
it (CLAIM, BUDGET, DERIVED, BY_HAND, SETTINGS) are the editing decisions of Act 6. Section numbers quoted beside each
part refer to working notes that are not part of this repository.

What the audit can see (lesson section 6.7). For each number in a section it looks in the files of that section's
act and of the acts before it for a number that prints the same way: the same sign, at the decimals the post shows.
A share stored as 0.427 is found by "42.7%" only where the post writes a percent sign, and a rate by a figure "per
1,000" only where the post writes those words. That is a screen and not a proof: a short number can sit in a file
by coincidence. The audit cannot see a number written as a word, or a whole number below 20. Read those by eye.
"""
import csv
import glob
import json
import math
import os
import re
import sys

# ---- editing decisions (lesson sections 6.11 and 6.15), set before the first --export -------------------------------
# The five entries below were fixed on 5 December 2026. Entries added later that day, for numbers that were in no
# output file, are under a line that says so.
CLAIM = ("On the six later years the model's accuracy ratio is 0.654, below 0.745, the accuracy ratio of its cross-validated scores on the years it was built on.")
# (The interval 0.606 to 0.701 left the sentence after the fifth journal referee report, which asked the introduction to
# print only the headline figures; Section 6.1 and Table 4 still give it.)
# (Reworded after the twentieth report, which asked for "cross-validated (out-of-fold)" in place of "left-out" and for
# 0.745 never to be used as a noun; the numbers are unchanged.)

BUDGET = {          # Decision 2: words of main text for each section. Reset in December 2026, when the paper was
                    # restructured into the sections below, and raised after each of the first four referee reports; cut after the fifth;
                    # raised after the sixth, which asked for the decomposition, the citations and the five held comparisons;
                    # raised after the seventh, which asked for the plan's committed outputs, the flag-free comparison of the two
                    # populations and the runs named apart.
    # Reset after the ninth report, which reordered the paper into the sections below.
    # Reset after the eleventh report, which asked for about a quarter less prose and three new development-side analyses.
    # Raised after the twelfth report, which asked the introduction to say what the plan fixed and what is new against
    # three named studies, and moved the comparisons not made and the recall derivations into Appendix D.
    # Raised on 6 December 2026 after the thirteenth report, which asked the introduction to state the economic stakes,
    # the assumptions of the recall bound and the caveats of the acceleration sensitivity, and the design section to
    # define the left-out estimand over assignments and to justify the family of joint intervals before the results.
    # Reset later on 6 December 2026 after the fourteenth report, which folded the dating section into the results
    # (Section 6.5), moved every appendix but the printed Appendix A into a separately lettered Internet Appendix
    # (IA.A to IA.O, read by eye and not budgeted here), and asked the introduction for one result per paragraph, the
    # literature for three named studies and the results for the six planned verdicts judged together.
    # Raised on 6 December 2026 after the fifteenth report, which asked for one claim per sentence with qualifiers in
    # sentences of their own, three intervals for the refitted gap, the lender's capture rates, a separate subsection
    # for the acceleration sensitivity, a multiplicity statement and the registrant-age measure rebuilt.
    # Cut on 6 December 2026 after the nineteenth report, which asked for an introduction about a third shorter.
    # Cut on 6 December 2026 after the twentieth report, which asked for about 40% less main text: the checks inside the
    # development years, the mixture split, the development subgroups, most of the calibration diagnosis and the
    # dating-source split went to the Internet Appendix.
    # Raised after the twenty-third report, which asked the introduction to lead with the decomposition, to state the
    # disclosure once and to split the contribution, the literature and the caveats into paragraphs of their own.
    # Raised after the third journal referee report, which asked Section 3.2 to define new and continuing registrants and
    # Section 7 to report the refits without 2025 beside the substitution and to move the overlap diagnostics out of
    # the note to Table 10 into the text.
    'Introduction': 1300,
    'Related literature': 650,
    'Data': 950,
    'Model': 650,
    'Validation design and estimands': 1450,
    'Results': 1050,
    # Section 7 was renamed from "Sources of the fall" after the fourth journal referee report; its budget is unchanged.
    # Raised on 6 December 2026 after a reader's report on readability, which asked Section 7 for a lead-in phrase on each
    # paragraph, as in Section 8, and for the point of each Internet Appendix row or table to be stated in the text.
    'Sources of the decline in accuracy': 2250,
    'Limitations': 600,
    # Raised after the twenty-second report, which asked the conclusion to state the paired fall judged with the seven
    # intervals, the weights-versus-ratios reading of Z'' and the construction artifact of the missing group.
    'Conclusion': 720,
}

DERIVED = [         # (the number as printed, a Python expression, the section)
    # readings made after the opening from frozen outputs: test/results.csv, test/results_rehearsal.csv, test/open_run.txt
    # (the fall from 0.745, its paired standard error and z are read from post/after_opening.csv since the third edition)
    ('0.701', '0.793 - z(0.975) * 0.047', 'Results'),
    ('0.885', '0.793 + z(0.975) * 0.047', 'Results'),
    ('−0.011', '-0.011098', 'Results'),
    ('1.6', '200 * 218 / 28093', 'Model and empirical design'),
    ('0.007', '0.8 - 0.793', 'Results'),
    ('3,884', '3684 + 200', 'Model and empirical design'),              # rows of interest-cover group 4 plus the prior rows
    ('76', '554 - 478', 'Limitations'),                               # default firm-years lost between the panel and the sample (Table 2)
    ('0.15', '0.153', 'Results'),
    ('0.025', '0.02538', 'Results'),
    ('133', '219 - 86', 'Results'),
    ('30', '235 / 787 * 100', 'Data'),
    ('30', '235 / 787 * 100', 'Limitations'),
    ('70.1', '552 / 787 * 100', 'Limitations'),
    ('7.8', '218 / 28093 * 1000', 'Data'),
    ('9.5', '219 / 23027 * 1000', 'Data'),
    ('9.5', '219 / 23027 * 1000', 'Results'),
    ('52.2', '7270 / 13929 * 100', 'Data'),
    ('12.2', '6690 / 54810 * 100', 'Data'),
    ('70.6', '2488 / 3522 * 100', 'Data'),
    ('1.275', '1.18672 - (-0.08857)', 'Model and empirical design'),
    ('2.35', 'exp(0.669 * 1.27529)', 'Model and empirical design'),
    ('4.3', '1200 / 28093 * 100', 'Limitations'),
    ('10.8', '13 / 1200 * 1000', 'Limitations'),
    # ---- entries added on 5 December 2026 ----
    ('813', '797 + 14 + 5 - 1 - 2', 'Data'),
    ('−26', '787 - 813', 'Data'),
    ('192.7', '39.6 + 153.1', 'Results'),
    ('8.4', '1000 * 192.7 / 23027', 'Results'),
    ('1.14', '219 / 192.7', 'Results'),
    # ---- added on 5 December 2026: each was in no file of its act ----
    ('99', '912 - 813', 'Data'),
    ('2.9', '100 * (770 / 912 * 2 / 59 + 142 / 912 * 0 / 15)', 'Data'),
    ('11.5', '100 * (770 / 912 * U(2, 59) + 142 / 912 * U(0, 15))', 'Data'),
    ('0.023', '0.09652 - 2.498 * 0.02957', 'Results'),
    ('0.170', '0.09652 + 2.498 * 0.02957', 'Results'),
    ('−0.006', '0.02538 - 2.498 * 0.01263', 'Results'),
    ('0.057', '0.02538 + 2.498 * 0.01263', 'Results'),
    ('−0.013', '-0.00371 - 2.498 * 0.00385', 'Results'),
    ('0.006', '-0.00371 + 2.498 * 0.00385', 'Results'),
    ('−0.016', '-0.00331 - 2.498 * 0.00517', 'Results'),
    ('0.010', '-0.00331 + 2.498 * 0.00517', 'Results'),
    # ---- added for the second edition of the paper (December 2026): numbers repeated in the new sections ----
    ('28', '100 * (1 - 0.7211641005574942)', 'Introduction'),   # binormal_dev.csv: share of later defaults a list must miss, at the recall bound of about 0.72 (added after the fifth journal referee report)
    ('902', '214 + 365 + 323', 'Data'),      # days from 31 May 2024 to 19 November 2026: the rest of 2024, all of 2025, 2026 to 19 November
    ('0.24', 'sqrt(12.2 / 218)', 'Model and empirical design'),      # the plan's standard deviation of the level at a dispersion of 12.2
    # ---- added for the third edition (second referee report): post-hoc readings of post/after_opening.py ----
    ('0.25', 'sqrt(12.2 / 192.7)', 'Model and empirical design'),      # the standard deviation of the O/E ratio at the realized E
    # ---- added for the fourth edition (fifth referee report) ----
    ('16,382', '23027 - 6645', 'Data'),                                 # holdout firm-years of registrants with a development firm-year (Table 6)
    ('1.96', 'z(0.975)', 'Robustness and post-hoc analyses'),
    # approximate intervals of Table 13: holdout-side estimate +- 1.96 sqrt(se_holdout^2 + se_dev^2), se_dev = 0.01958 (after_opening.csv)
    ('0.030', '0.09023 - z(0.975) * sqrt(0.023835**2 + 0.01958**2)', 'Robustness and post-hoc analyses'),
    ('0.151', '0.09023 + z(0.975) * sqrt(0.023835**2 + 0.01958**2)', 'Robustness and post-hoc analyses'),
    ('0.027', '0.087443 - z(0.975) * sqrt(0.023545**2 + 0.01958**2)', 'Robustness and post-hoc analyses'),
    ('0.147', '0.087443 + z(0.975) * sqrt(0.023545**2 + 0.01958**2)', 'Robustness and post-hoc analyses'),
    ('−0.027', '-0.027267', 'Robustness and post-hoc analyses'),        # holdout_groups_lags_benchmarks.csv: low end, six-month lag minus filing date (shadowed by the 0.027 entry)
    ('0.009', '0.078304 - z(0.975) * sqrt(0.029575**2 + 0.01958**2)', 'Robustness and post-hoc analyses'),
    ('0.148', '0.078304 + z(0.975) * sqrt(0.029575**2 + 0.01958**2)', 'Robustness and post-hoc analyses'),
    # ---- added for the fifth edition (sixth referee report) ----
    # ---- added for the sixth edition (seventh referee report) ----
    ('157', '54 + 103', 'Results'),                                     # default firm-years in calibration bands 9 and 10 (test/calibration.csv)
    ('3.1', '0.22949 + 0.39618 + 0.88969 + 1.59248', 'Results'),        # predicted default firm-years, bands 1 to 4 pooled
    ('12.4', '6.6458 + 3.5916 + 2.1215', 'Robustness and post-hoc analyses'),   # populations_and_stops.csv: retail, wholesale and other divisions, development
    ('11.0', '5.9452 + 2.9140 + 2.1887', 'Robustness and post-hoc analyses'),   # the same, holdout
    # gap with 0.745 held fixed, from the holdout accuracy ratio of the two-way refitted bootstrap (holdout_inperiod_stops_bootstrap.csv)
    ('0.022', '0.7445032 - 0.7223932', 'Robustness and post-hoc analyses'),
    ('0.033', '0.090232 - z(0.975) * sqrt(0.021982**2 + 0.01958**2)', 'Robustness and post-hoc analyses'),
    ('0.178', '0.090232 + z(0.975) * sqrt(0.039996**2 + 0.01958**2)', 'Robustness and post-hoc analyses'),
    # ---- added for the seventh edition (eighth referee report) ----
    ('154', '1392 - 1238', 'Robustness and post-hoc analyses'),        # holdout stops (populations_and_stops.csv) less stops with no default within 365 days (holdout_inperiod_stops_bootstrap.csv)
    ('13.7', '27 / 197 * 100', 'Robustness and post-hoc analyses'),    # post-default reports over the year-end sample's default firm-years (Table 14)
    ('0.655', '(45*0.580098 + 5*0.864709 + 30*0.663407 + 66*0.634077 + 52*0.692924 + 21*0.729778) / 219', 'Appendix D. Further post-hoc analyses'),   # test/by_year.csv
    ('0.953', '0.952571', 'Model and empirical design'),               # test/by_year.csv, quoted in the departures from the plan (Section 3.6)
    # ---- added for the eighth edition (ninth referee report) ----
    ('0.295', '1.1271304291917317 - 0.831769481718613', 'Model'),     # interest cover, group 2 minus group 1 (model/transforms.csv)
    ('816', '797 + 14 + 5', 'Data'),                                     # running total of Table 1
    ('815', '797 + 14 + 5 - 1', 'Data'),
]

BY_HAND = [         # (the number as printed, where the count is recorded, the section)
    ('74', 'events/audit_sample.csv: 59 + 15 labels drawn at random and read by me [file name to confirm]', 'Data'),
]
# ---- added after the tenth report (no output file prints these) ----
DERIVED += [
    ('−115', '797 - 912', 'Data'),                                                  # Table 1: candidate events where the registrant is not the debtor in the first filing
    ('2.5', '((30 - 4286*218/28093)**2 / (4286*218/28093) + (17 - 4141*218/28093)**2 / (4141*218/28093) + (34 - 4144*218/28093)**2 / (4144*218/28093) + (39 - 4136*218/28093)**2 / (4136*218/28093) + (44 - 3952*218/28093)**2 / (3952*218/28093) + (27 - 3737*218/28093)**2 / (3737*218/28093) + (27 - 3697*218/28093)**2 / (3697*218/28093)) / 6',
     'Validation design and estimands'),                                            # flat-rate dispersion of the seven development years (counts by year, development flags only); also quoted in plan line 42
    ('0.10', 'sqrt(2.03 / 218)', 'Validation design and estimands'),               # O/E standard deviation at the development dispersion (dev_first_fit_benchmarks_dispersion.csv) and the plan's E
    ('1.3', '(219 / 192.7 - 1) / sqrt(2.03 / 192.7)', 'Results'),                  # O/E ratio above 1 in standard deviations at the development dispersion
]

# ---- added after the eleventh report ----
DERIVED += [
    ('0.024', '0.7445032 - 0.7206164', 'Sources of the decline in accuracy'),            # covshift.csv: unweighted minus the inputs-only reweighted accuracy ratio
    ('0.175', '0.024 / (27 / 197)', 'Dating'),                           # holdout step 1 of Table D6 over the late-filer share
    ('193', '155 + 38', 'Dating'),                                        # late_filers.csv: year-end development default firm-years
    ('0.13', '219 / (219 + 1524)', 'Appendix D. Further analyses'),       # recall if every 12-month stop were a missed default
    ('37.8', '1983 / 5250 * 100', 'Sources of the decline in accuracy'),                  # Table 13: registrants with no development firm-year
    ('−0.004', '-0.0036418266', 'Sources of the decline in accuracy'),                   # bias_sizes.csv: mean pooled minus within-part over 11 assignments
]

# ---- added after the twelfth report: intervals over the six holdout years use the t quantile with 5 df ----
DERIVED += [
    ('2.571', 't(0.975, 5)', 'Validation design and estimands'),
    ('0.011', '0.09023 - t(0.975, 5) * sqrt(0.023835**2 + 0.01958**2)', 'Results'),        # years left out one at a time (jackknife)
    ('0.015', '0.090232 - t(0.975, 5) * sqrt(0.021982**2 + 0.01958**2)', 'Sources of the decline in accuracy'),   # years resampled
    ('0.166', '0.090232 + t(0.975, 5) * sqrt(0.021982**2 + 0.01958**2)', 'Sources of the decline in accuracy'),
    # (two entries for the refitted row with t5, −0.024 and 0.205, were removed after the twenty-second report: that row now uses the variance of IA.E1)
    ('1.610', '1.6097831511454526', 'Appendix D. Further analyses'),                         # recall_sensitivity.csv: delta, rounded
]

# ---- added after the thirteenth report (6 December 2026): the planned interval verdicts judged together, equation (15)
# with the standard errors of test/results.csv. After the twentieth report the family is J = 7, not 6: the six verdicts
# read seven intervals, because the verdict on the two registrant groups reads two. The multiple is computed exactly
# as the J = 6 one was, z(1 - 0.05 / (2 J)): 2.638 for J = 6, 2.690 for J = 7.
DERIVED += [
    ('2.690', 'z(1 - 0.05 / (2 * 7))', 'Validation design and estimands'),
    ('0.588', '0.65427135 - z(1 - 0.05 / 14) * 0.02451796', 'Results'),        # headline, holdout side
    ('0.720', '0.65427135 + z(1 - 0.05 / 14) * 0.02451796', 'Results'),        # below 0.745: the headline verdict survives
    ('0.017', '0.09651756 - z(1 - 0.05 / 14) * 0.02957493', 'Results'),        # model minus Z'': above zero, survives
    ('0.176', '0.09651756 + z(1 - 0.05 / 14) * 0.02957493', 'Results'),
    ('−0.017', '-0.00330931 - z(1 - 0.05 / 14) * 0.00516669', 'Results'),      # lease adjustment
    ('0.011', '-0.00330931 + z(1 - 0.05 / 14) * 0.00516669', 'Results'),
    ('−0.014', '-0.00371475 - z(1 - 0.05 / 14) * 0.00384917', 'Results'),      # fit effect
    ('0.007', '-0.00371475 + z(1 - 0.05 / 14) * 0.00384917', 'Results'),
    ('−0.009', '0.02538405 - z(1 - 0.05 / 14) * 0.01262562', 'Results'),       # cost: contains zero
    ('0.059', '0.02538405 + z(1 - 0.05 / 14) * 0.01262562', 'Results'),
    ('0.638', '0.71260325 - z(1 - 0.05 / 14) * 0.02763628', 'Results'),        # registrants with a development firm-year
    ('0.787', '0.71260325 + z(1 - 0.05 / 14) * 0.02763628', 'Results'),
    ('0.378', '0.51185660 - z(1 - 0.05 / 14) * 0.04991106', 'Results'),        # registrants with none: overlaps 0.638
    ('0.646', '0.51185660 + z(1 - 0.05 / 14) * 0.04991106', 'Results'),
]

# ---- added after the fourteenth report (6 December 2026) ----
DERIVED += [
    # Wald intervals of the in-period calibration slopes (Table 15), from the estimates and standard errors of held_bc.csv
    ('0.842', '0.9473174083019674 - z(0.975) * 0.0539296294751877', 'Sources of the decline in accuracy'),
    ('1.053', '0.9473174083019674 + z(0.975) * 0.0539296294751877', 'Sources of the decline in accuracy'),
    ('0.862', '0.9748195185210515 - z(0.975) * 0.057340814660325555', 'Sources of the decline in accuracy'),
    ('1.087', '0.9748195185210515 + z(0.975) * 0.057340814660325555', 'Sources of the decline in accuracy'),
    # (two entries for the development dispersion with kappa = 0, 1.74, were removed after the fifteenth report)
]

# ---- added after the fifteenth report (6 December 2026) ----
# kappa is now 1 for the development left-out predictions (their overall level is fitted on the same years), so the
# development dispersion is 2.03 (divisor V - 1; dev_first_fit_benchmarks_dispersion.csv), and the O/E ratio's distance
# from 1 is the existing '1.3' entry; 1.74 (kappa = 0) is still printed once, from the same file.
DERIVED += [
    # ('88', share of the in-period accuracy ratio that survives) was removed after the nineteenth report: it had no interval
    ('87', '100 * (1 - 0.05786123842941859 / 0.4485356802049594)', 'Sources of the decline in accuracy'),   # fall of the interest-cover coefficient (held_bc.csv, b2)
    ('0.84', '12.168653498893674 / chi2(0.975, 6)', 'Internet Appendix IA.F. Year to year'),  # 95% interval for phi, development, V - 1 = 6 df
    ('9.83', '12.168653498893674 / chi2(0.025, 6)', 'Internet Appendix IA.F. Year to year'),
    ('3,751', '2359 + 1392', 'Sources of the decline in accuracy'),                               # stops of both periods (Table IA.L1): the submission records on disk
]

# ---- added after the sixteenth report (6 December 2026) ----
# The rolling origins of Table 13 were replaced by the fall and its two terms (devside_gap_terms.csv), so the entries
# for the old differences (0.028, 0.004, 0.051, -0.033) were removed; the joint interval of the memorandum row of Table 6
# (0.046 to 0.356) was dropped, being a seventh interval outside the family of six.
DERIVED += [
    # Table 11, Panel B, and Table 12: standard errors combining the holdout side with the development one, 0.01958
    ('0.031', 'sqrt(0.023835**2 + 0.01958**2)', 'Sources of the decline in accuracy'),      # years left out one at a time (0.0308); also the population term, sqrt(0.023545**2 + 0.01958**2) = 0.0306
    ('0.029', 'sqrt(0.021982**2 + 0.01958**2)', 'Sources of the decline in accuracy'),      # years resampled
    ('0.035', 'sqrt(0.029575**2 + 0.01958**2)', 'Sources of the decline in accuracy'),      # fall with the holdout reweighted to the development mix
    # Table 13: values that print like an earlier entry of the same section, judged here by their own source (devside_gap_terms.csv)
    ('−0.015', '-0.015072396100680646', 'Sources of the decline in accuracy'),             # origin 2014, re-estimation gain, low end
    ('−0.051', '-0.051109591057326216', 'Sources of the decline in accuracy'),             # origin 2013, population term, low end
    # Section 7.3: shares of the two youngest age bins (populations_and_stops.csv)
    # Section 7.3: registrants with no development firm-year, realized (test/results.csv) against predicted (cohort_overlap.csv)
    ('0.233', '0.7445032295223599 - 0.51185660', 'Sources of the decline in accuracy'),    # shortfall from 0.745
    ('0.101', '0.6124815003781534 - 0.51185660', 'Sources of the decline in accuracy'),    # predicted minus realized
    # after the eighteenth report the standard error of the reweighted figure is that of refit_subgroups.csv, classifier refitted
    ('−0.075', '(0.6124815003781534 - 0.51185660) - z(0.975) * sqrt(0.07433306122898654**2 + 0.04991106**2)', 'Sources of the decline in accuracy'),
    ('0.276', '(0.6124815003781534 - 0.51185660) + z(0.975) * sqrt(0.07433306122898654**2 + 0.04991106**2)', 'Sources of the decline in accuracy'),
    ('−0.025', '-0.025216369202595172', 'Introduction'),   # refit_subgroups.csv: low end of the pooled predicted fall, classifier refitted (prints like the dating cost of DERIVED)
]

# ---- added after the seventeenth report (6 December 2026) ----
# The development standard error by nested cross-validation (nested_cv_dev_se.csv): 0.0195, bounded below by the
# resampling standard error 0.01958 (after_opening.csv), so the intervals that add the development side are unchanged.
# The new row of Table 11 combines that bounded value with the holdout standard error of after_opening.csv.
DERIVED += [
    ('0.152', '0.0902318771650199 + z(0.975) * sqrt(0.024618090822269335**2 + 0.019579708927899734**2)', 'Sources of the decline in accuracy'),   # Table 11, nested row, high end (low end 0.029 prints as the years-resampled standard error does)
    ('0.019', '0.019483375159138904', 'Validation design and estimands'),                       # nested cross-validation standard error, before the bound
    ('0.157', '0.0902318771650199 + z(0.975) * sqrt(0.024618090822269335**2 + 0.8 * (0.0004745023844896887 + z(0.975) * 0.00010784546354616918))', 'Validation design and estimands'),
]

# ---- added after the nineteenth report (6 December 2026) ----
# Table 12: the fall of each benchmark and of the model on that benchmark's firm-years, development left-out accuracy
# ratio (dev_first_fit_benchmarks_dispersion.csv; zpp_dev.csv for published Z'') less holdout accuracy ratio
# (holdout_groups_lags_benchmarks.csv), from unrounded values. Not paired, no interval.
DERIVED += [
    ('0.092', '0.6790561827251247 - 0.5867818956751765', 'Sources of the decline in accuracy'),   # logit on the four ratios of Z''
    ('0.104', '0.7562805198214755 - 0.6526134905727556', 'Sources of the decline in accuracy'),   # the model on its firm-years
    ('0.082', '0.6710337672137332 - 0.589051123274311', 'Sources of the decline in accuracy'),    # O-score
    ('0.087', '0.7622170345217882 - 0.6751109296440163', 'Sources of the decline in accuracy'),   # the model on its firm-years (prints as the population term, 0.087443)
    ('0.095', '0.5816034135567898 - 0.4868341559998517', 'Sources of the decline in accuracy'),   # accounting hazard logit
    ('0.086', '0.7494636883302479 - 0.6636053779562214', 'Sources of the decline in accuracy'),   # the model on its firm-years
    ('0.050', '0.6057092850266912 - 0.5560959266319796', 'Sources of the decline in accuracy'),   # published Z''
    ('0.606', '0.6057092850266912', 'Sources of the decline in accuracy'),                      # zpp_dev.csv: published Z'', development (prints as the low end of the headline interval)
]

# ---- added after the twenty-first report (6 December 2026), revised after the twenty-second ----
# The primary interval for the fitting procedure (Internet Appendix IA.E.1, equations IA.E1 and IA.E2) combines two
# refitted sides, each split into a registrant part and a year part. Holdout side (holdout_inperiod_stops_bootstrap.csv):
# the refitted holdout accuracy ratio with registrants and years resampled (0.0399962) and with registrants alone
# (0.0255318). Development side (dev_refit_years.csv, added after the twenty-second report, development firm-years
# only): the cross-validated accuracy ratio refitted with registrants and years resampled (0.0396752) and with
# registrants alone (0.0216631), the parts assigned by original registrant. Each year part is the difference of the
# two variances of its side, multiplied by G/(G - 1) (6/5 for the six holdout years, 7/6 for the seven development
# years) and given G - 1 degrees of freedom; the registrant parts are treated as exact.
_HRY, _HR = '0.03999617885542121', '0.025531847380605526'
_DRY, _DR = '0.03967524189234166', '0.021663052538377834'
_EST = '0.0902318771650199'
_YH, _YD = f'({_HRY}**2 - {_HR}**2)', f'({_DRY}**2 - {_DR}**2)'                 # year parts, uncorrected
_V = f'({_HR}**2 + 6/5 * {_YH} + {_DR}**2 + 7/6 * {_YD})'                       # combined variance, corrected
_NU = f'({_V}**2 / ((6/5 * {_YH})**2 / 5 + (7/6 * {_YD})**2 / 6))'              # Satterthwaite degrees of freedom, 23.5
_V0 = f'({_HRY}**2 + {_DRY}**2)'                                                 # the same without the correction
_NU0 = f'({_V0}**2 / ({_YH}**2 / 5 + {_YD}**2 / 6))'                             # 26.3
_VS = f'({_HRY}**2 + 0.019579708927899734**2)'                                   # holdout side with the development standard error of fixed scores
_NUS = f'({_VS}**2 / ({_YH}**2 / 5))'                                            # 21.9, the interval of the twenty-first report
_IAE = 'Internet Appendix IA.E. The interval of the decline, its biases and checks inside the development years'
DERIVED += [
    ('0.00095', _YH, _IAE),
    ('23.5', _NU, 'Sources of the decline in accuracy'),
    ('0.060', f'sqrt({_V})', 'Sources of the decline in accuracy'),
    ('−0.033', f'{_EST} - t(0.975, {_NU}) * sqrt({_V})', 'Sources of the decline in accuracy'),
    ('0.213', f'{_EST} + t(0.975, {_NU}) * sqrt({_V})', 'Sources of the decline in accuracy'),
    ('0.206', f'{_EST} + t(0.975, {_NU0}) * sqrt({_V0})', 'Sources of the decline in accuracy'),
    ('0.056', f'sqrt({_V0})', 'Sources of the decline in accuracy'),
    ('0.207', f'{_EST} + z(0.975) * sqrt({_V})', 'Sources of the decline in accuracy'),
    # the same in the Internet Appendix (Table IA.E1 and Internet Appendix IA.E.1), where some print like other entries
    ('68.4', f'100 * (6/5 * {_YH} + 7/6 * {_YD}) / {_V}', _IAE),
    ('23.5', _NU, _IAE),
    ('2.066', f't(0.975, {_NU})', _IAE),
    ('0.060', f'sqrt({_V})', _IAE),
    ('−0.033', f'{_EST} - t(0.975, {_NU}) * sqrt({_V})', _IAE),
    ('0.213', f'{_EST} + t(0.975, {_NU}) * sqrt({_V})', _IAE),
    ('−0.026', f'{_EST} - t(0.975, {_NU0}) * sqrt({_V0})', _IAE),
    ('0.206', f'{_EST} + t(0.975, {_NU0}) * sqrt({_V0})', _IAE),
    ('0.056', f'sqrt({_V0})', _IAE),
    ('26.3', _NU0, _IAE),
    ('−0.027', f'{_EST} - z(0.975) * sqrt({_V})', _IAE),
    ('0.207', f'{_EST} + z(0.975) * sqrt({_V})', _IAE),
    ('−0.063', f'{_EST} - t(0.975, 5) * sqrt({_V})', _IAE),
    ('0.243', f'{_EST} + t(0.975, 5) * sqrt({_V})', _IAE),
    # the sensitivity that keeps the development standard error of fixed scores (the primary interval of the twenty-first report)
    ('21.9', _NUS, _IAE),
    ('−0.002', f'{_EST} - t(0.975, {_NUS}) * sqrt({_VS})', _IAE),
    ('0.183', f'{_EST} + t(0.975, {_NUS}) * sqrt({_VS})', _IAE),
    # the correlation of the two accuracy ratios over the paired resamples, fits fixed (after_opening.csv); printed in the
    # same appendix as the refitted design's 0.044 (holdout_inperiod_stops_bootstrap.csv), and judged by its own source
    # rather than by the joint interval of the dating cost, which prints the same
    ('−0.009', '-0.009187337053735336', _IAE),
]

# ---- added after the twenty-second report (6 December 2026) ----
# The paired fall widened as the seven intervals of the planned verdicts are, equation (15) with J = 7, from its saved
# standard error (after_opening.csv): the reading of the headline that does not treat 0.745 as a constant.
DERIVED += [
    ('0.005', f'{_EST} - z(1 - 0.05 / 14) * 0.0315954469337326', 'Results'),
]

# ---- added after the twenty-third report (6 December 2026) ----
# The refitted interval for the fitting procedure with the year parts set to zero, as two-way clustering finds them on
# the development scores (twoway_dev.csv): the two refitted variances with registrants alone resampled, _HR and _DR.
# The standard error below which the primary interval would exclude zero at the normal multiple. The frozen fit's holdout
# accuracy ratio with interest paid in place of a missing interest expense (holdout_groups_lags_benchmarks.csv) less the
# headline (test/results.csv).
_VR = f'({_HR}**2 + {_DR}**2)'
DERIVED += [
    ('0.156', f'{_EST} + z(0.975) * sqrt({_VR})', 'Introduction'),
    ('0.025', f'{_EST} - z(0.975) * sqrt({_VR})', 'Sources of the decline in accuracy'),
    ('0.025', f'{_EST} - z(0.975) * sqrt({_VR})', _IAE),
    ('0.156', f'{_EST} + z(0.975) * sqrt({_VR})', _IAE),
    ('0.046', f'{_EST} / z(0.975)', 'Sources of the decline in accuracy'),
    # signed numbers that print like the entries above, judged by their own sources
    ('−0.025', '-0.024510705675221393', 'Sources of the decline in accuracy'),           # holdout_groups_lags_benchmarks.csv: shared registrants, low end
    ('−0.025', '-0.024510705675221393', _IAE),
    ('0.010', '0.6644320105578592 - 0.65427135', 'Results'),
]

# ---- added after the twenty-fourth report (6 December 2026) ----
# The refitted interval for the fitting procedure with the firm-year variance removed once from the year part of each
# side. Development side: the refitted firm-year variance of twoway_refit_dev.csv (development firm-years only).
# Holdout side: the firm-year variance is not measured; the proxy is the refitted holdout registrant variance, _HR**2,
# because the two are nearly equal on the development side (0.000456 and 0.000469). Each year part is then multiplied
# by G/(G - 1) and given G - 1 degrees of freedom, as in the primary interval.
_VFD = '0.00045627453093140784'
_YH1, _YD1 = f'({_YH} - {_HR}**2)', f'({_YD} - {_VFD})'
_V1 = f'({_HR}**2 + 6/5 * {_YH1} + {_DR}**2 + 7/6 * {_YD1})'
_NU1 = f'({_V1}**2 / ((6/5 * {_YH1})**2 / 5 + (7/6 * {_YD1})**2 / 6))'           # 41.3
DERIVED += [
    ('0.047', f'sqrt({_V1})', 'Sources of the decline in accuracy'),
    ('−0.005', f'{_EST} - t(0.975, {_NU1}) * sqrt({_V1})', 'Sources of the decline in accuracy'),
    ('0.186', f'{_EST} + t(0.975, {_NU1}) * sqrt({_V1})', 'Sources of the decline in accuracy'),
    ('0.047', f'sqrt({_V1})', _IAE),
    ('41.3', _NU1, _IAE),
    ('−0.005', f'{_EST} - t(0.975, {_NU1}) * sqrt({_V1})', _IAE),
    ('0.186', f'{_EST} + t(0.975, {_NU1}) * sqrt({_V1})', _IAE),
    ('0.00030', _YH1, _IAE),                                                    # the holdout year part less the proxy
    ('0.0255', _HR, _IAE),
]

# ---- added after the twenty-fifth report (6 December 2026) ----
# The refitted interval for the fitting procedure with the development year part set to the refitted year variance
# alone (twoway_refit_dev.csv, development firm-years only), which drops both the firm-year variance and the excess of
# the crossed design on that side; the holdout year part is that of the row above, the firm-year variance removed once
# by proxy, its own excess kept. The remaining shortfall of registrants with no development firm-year: 0.745 cancels, so
# it is the reweighted development accuracy ratio (refit_subgroups.csv) less the holdout one (test/results.csv), with
# the two standard errors combined as independent. The missed defaults of equation (IA.K1) at the unrounded fall, from
# the closed form of recall_sensitivity.py with s = 0: m = d n0 / (2 A + d), A = (1 + 0.654) / 2, n0 = 22,808.
_VYD = '0.00030687687326626413'
_V2 = f'({_HR}**2 + 6/5 * {_YH1} + {_DR}**2 + 7/6 * {_VYD})'
_NU2 = f'({_V2}**2 / ((6/5 * {_YH1})**2 / 5 + (7/6 * {_VYD})**2 / 6))'           # 72.2
_SER = 'sqrt(0.07433306122898654**2 + 0.04991106**2)'
DERIVED += [
    ('0.043', f'sqrt({_V2})', 'Sources of the decline in accuracy'),
    ('0.043', f'sqrt({_V2})', _IAE),
    ('72.2', _NU2, _IAE),
    ('0.005', f'{_EST} - t(0.975, {_NU2}) * sqrt({_V2})', _IAE),
    ('0.176', f'{_EST} + t(0.975, {_NU2}) * sqrt({_V2})', _IAE),
    ('0.074', '0.07433306122898654', 'Sources of the decline in accuracy'),
    ('0.050', '0.04991106', 'Sources of the decline in accuracy'),
    ('0.0895', _SER, 'Internet Appendix IA.L. The covariate-shift reweighting: variants, overlap, the mixture split and subgroups'),
    ('0.0902', _EST, 'Internet Appendix IA.K. The accuracy ratio under incomplete recall'),
    ('1,180', f'{_EST} * 22808 / (1 + 0.654 + {_EST})', 'Internet Appendix IA.K. The accuracy ratio under incomplete recall'),
    ('0.091', '0.745 - 0.654', 'Internet Appendix IA.K. The accuracy ratio under incomplete recall'),
]

# The development side measured without copied rows (bayes_boot_dev.csv, development firm-years only, Bayesian bootstrap
# weights, 20,000 resamples): its refitted registrant variance and its year part less the firm-year variance replace
# those of the development side in the interval with the firm-year variance removed once; the holdout side is unchanged.
# The part of the excess due to copied rows, and the excess measured from the level with the scores fixed.
_BR, _BF, _BRY = '0.0004770579046139138', '0.0004581063893311057', '0.001401178990118028'
_YDB = f'({_BRY} - {_BR} - {_BF})'                                                # 0.000466
_V3 = f'({_HR}**2 + 6/5 * {_YH1} + {_BR} + 8/6 * {_YDB})'                          # (G + 1)/(G - 1) = 4/3 for Bayesian weights, after the twenty-sixth report
_NU3 = f'({_V3}**2 / ((6/5 * {_YH1})**2 / 5 + (8/6 * {_YDB})**2 / 6))'           # 49.5
_EB, _EM = '0.00016866218023106903', '0.00037121601023453957'
_EBF, _EMF = '-9.265768201417788e-05', '-7.190079893487313e-05'
# After the twenty-sixth report: a flat Dirichlet weight over G years scaled to mean one has variance (G - 1)/(G + 1),
# against (G - 1)/G for a multinomial count, so a year part measured with Bayesian weights understates the variance of
# the years by (G - 1)/(G + 1) and is multiplied by (G + 1)/(G - 1), 4/3 for seven years, in place of 7/6 (Internet
# Appendix IA.E.3; bayes_boot_dev.py --interval writes the same interval to bayes_boot_dev.csv). The interval is
# -0.002 to 0.182, standard error 0.046, 49.5 degrees of freedom; it replaces -0.000004 to 0.180 (0.045, 55.2).
# (the copies of these two entries for the Introduction, Section 7 and the Conclusion were removed after the panel
# report, when those sections stopped printing this sensitivity interval)
DERIVED += [
    ('0.182', f'{_EST} + t(0.975, {_NU3}) * sqrt({_V3})', _IAE),   # also prints as the high end with the development side fixed, 0.7445 - 0.5626
    ('0.046', f'sqrt({_V3})', 'Sources of the decline in accuracy'),
    ('0.046', f'sqrt({_V3})', _IAE),
    ('49.5', _NU3, _IAE),
    ('0.045', f'sqrt({_VS})', _IAE),   # Table IA.E1: holdout side refitted, development side with its scores fixed
    ('0.000466', _YDB, _IAE),
    ('0.000203', f'{_EM} - {_EB}', _IAE),
]

# ---- added after the twenty-sixth report (6 December 2026) ----
# Section 6.1 and Internet Appendix IA.N.2: the fall with interest paid in place of a missing interest expense in both
# periods. Development side: the published cross-validated fits scoring the substituted development firm-years
# (interest_paid_dev.csv, development firm-years only), standard error over 2,000 resamples of development registrants.
# Holdout side: the 2012-2018 fit on the substituted holdout firm-years and its standard error (holdout_posthoc_h_interest.csv).
# The two standard errors are combined as independent. Internet Appendix IA.N: the share of the fall in the coefficient of
# interest cover that the like-for-like substitution removes (holdout_posthoc_h_interest.csv, Panel B of Table IA.N3).
_DS, _DSE = '0.7476340148928293', '0.01961763555468942'
_HS, _HSE = '0.6644320105578592', '0.024099544675035067'
_IAN = 'Internet Appendix IA.N. The refits on the holdout years and the last holdout year'
for _sec in ('Results', _IAN):
    DERIVED += [('0.083', f'{_DS} - {_HS}', _sec),
                ('0.022', f'{_DS} - {_HS} - z(0.975) * sqrt({_DSE}**2 + {_HSE}**2)', _sec),
                ('0.144', f'{_DS} - {_HS} + z(0.975) * sqrt({_DSE}**2 + {_HSE}**2)', _sec)]
DERIVED += [
    ('0.007', f'{_EST} - ({_DS} - {_HS})', _IAN),                                  # the part of the fall that the substitution accounts for
    ('35', '100 * (1 - 0.2529189431055308 / 0.39067444177554056)', _IAN),          # all holdout years: -0.253 against -0.391
    ('31', '100 * (1 - 0.2970060368669014 / 0.43190293660541207)', _IAN),          # without 2025: -0.297 against -0.432
]

SETTINGS = [        # numbers that are rules chosen, each listed once as printed
    '365',    # outcome window, days after the filing date
    '730',    # days after a registrant's own default event in which its rows are removed
    '90',    # confidence of the bound on the label error rate, per cent
    '200',    # prior rows that pull each group's rate towards the average
    '2,000',    # resamples of registrants
    # interval confidence, per cent
    '0.5',    # lower end of the range in which the level holds
    '1.5',    # upper end of that range
    '0.8',    # slope threshold below which the model is re-estimated; also the low end of the narrower level range
    '1.25',    # slope threshold above which the model is re-estimated
    '1.2',    # high end of the narrower level range, a description with no verdict
    # ---- added on 5 December 2026: Altman's published coefficients of Z'' (note to Table 5) ----
    # the year of a reference (Altman 2000), not a count
    '6.56',
    '3.26',
    '6.72',
    '1.05',
]


# ---- added after the first journal referee report (6 December 2026) ----
# A check on the year component of the interval for the fitting procedure: the leave-one-year-out jackknife of the
# refitted development accuracy ratio (dev_jackknife_years.csv, development firm-years only) combined as independent with
# the holdout jackknife over years, the fit fixed (holdout_groups_lags_benchmarks.csv), with six and five degrees of
# freedom and the approximation of Satterthwaite.
_JD, _JH = '0.017201642300670783', '0.02383467971989378'
_VJ = f'({_JD}**2 + {_JH}**2)'
_NUJ = f'({_VJ}**2 / ({_JD}**4 / 6 + {_JH}**4 / 5))'
DERIVED += [
    ('0.029', f'sqrt({_VJ})', 'Sources of the decline in accuracy'),
    ('0.029', f'sqrt({_VJ})', _IAE),
    ('9.4', _NUJ, _IAE),
    ('0.024', f'{_EST} - t(0.975, {_NUJ}) * sqrt({_VJ})', _IAE),
    # the largest lag difference against filing-date dating (holdout_groups_lags_benchmarks.csv), judged by its own source
    # added after the second journal referee report: the fall that reweighting on size and industry alone predicts (Table 10),
    # the unweighted development accuracy ratio (after_opening.csv) less the reweighted one (covshift.csv)
    ('−0.019', '0.7445032295223599 - 0.7630795145690081', 'Sources of the decline in accuracy'),
    # added after the journal panel of referees: the cross-pair difference of Table IA.J2 (holdout_posthoc_g_pairs.csv),
    # printed as a positive shortfall in Section 7.2, with its percentile interval reversed
    ('0.139', '0.13906313451365326', 'Sources of the decline in accuracy'),
    # the three-month-lag comparison of Section 6.5 judged with the other two lag comparisons (Bonferroni, J = 3), from
    # holdout_inperiod_stops_bootstrap.csv: estimate 0.02661226923010762, standard error 0.012453423858752026
    ('−0.003', '0.02661226923010762 - z(1 - 0.05 / 6) * 0.012453423858752026', 'Results'),
    ('0.056', '0.02661226923010762 + z(1 - 0.05 / 6) * 0.012453423858752026', 'Results'),
    # t-statistics of the two imprecise coefficients of Table 3 (crossfit_dev.csv, in-sample columns, = Table 3)
    ('1.4', '0.16889620796926333 / 0.12246935175554212', 'Model'),
]


# ---- plumbing ---------------------------------------------------------------------------------------------------------
HERE = os.path.dirname(os.path.abspath(__file__))
FILES = [           # the files of each stage, in order. A section is checked against its own stage and the stages before it.
    ("Data", ["../feasibility/count_clean.json", "../feasibility/count_clean_as_read.json",
              "../feasibility/count_result.json", "extra_numbers.csv", "data_notes.csv", "devcheck.csv", "dev_first_fit_benchmarks_dispersion.csv", "populations_and_stops.csv", "leases_all.csv",
              "../panel/data/panel_summary.json", "../panel/data/check_summary.json", "../sample/*.csv", "../ratios/*.csv"]),
    ("Model", ["../model/*.csv", "../model/*.txt", "../test/*_rehearsal.csv", "../test/rehearsal_run.txt",
               "robustness.csv", "se_diagnosis.csv", "fit_stats.csv", "devside.csv", "bias_sizes.csv"]),
    ("Results", ["../test/*.csv", "../test/*.txt", "after_opening.csv", "holdout_groups_lags_benchmarks.csv", "holdout_inperiod_stops_bootstrap.csv", "dev_first_fit_benchmarks_dispersion.csv", "missing_groups.csv",
                 "bias_sizes.csv", "covshift.csv", "subgroups.csv", "recall_sensitivity.csv", "late_filers.csv", "fig_reliability.csv", "held_bc.csv", "held_bc_draws.txt", "recall_audit.csv", "table8_dev.csv",
                 # added after the sixteenth report
                 "devside_gap_terms.csv", "cohort_overlap.csv", "registrant_age_edges.csv",
                 # added after the seventeenth report
                 "nested_cv_dev_se.csv", "binormal_dev.csv", "reweight_within_cross.csv",
                 # added after the eighteenth report
                 "refit_subgroups.csv",
                 # added after the nineteenth report
                 "zpp_dev.csv",
                 # added after the twenty-second report
                 "dev_refit_years.csv", "dev_zpp_origins.csv",
                 # added after the twenty-third report
                 "twoway_dev.csv",
                 # added after the twenty-fourth report
                 "twoway_refit_dev.csv",
                 # added after the twenty-fifth report
                 "bayes_boot_dev.csv",
                 # added for the post hoc rows (g), (h), (i) and (q) of Table IA.C1, approved by the author
                 "holdout_posthoc_g_pairs.csv", "holdout_posthoc_h_interest.csv", "holdout_posthoc_i_shares.csv",
                 "holdout_posthoc_q_despac.csv",
                 # added after the twenty-sixth report: development firm-years only
                 "interest_paid_dev.csv",
                 # added after the first journal referee report: development firm-years only
                 "dev_jackknife_years.csv",
                 # added after the second journal referee report: row (n) of Table IA.C1, made post hoc with the author's
                 # approval. holdout_posthoc_q_despac_edgar.py writes this file from the EDGAR submissions files that
                 # fetch_despac.py saved under ../despac/submissions (which hold no outcome and print no number here).
                 "holdout_posthoc_q_despac_edgar.csv",
                 # added after the journal panel of referees: development firm-years only (crossfit_dev.py), and the
                 # multiplicity adjustment of Table IA.G1 (posthoc_multiplicity.py), which reads only output CSVs of post/,
                 # never test/ or a holdout flag, and adjusts the 106 post hoc results fixed by type
                 "crossfit_dev.csv", "posthoc_multiplicity.csv"]),
]
NUM = re.compile(r"(?<![\w.,])(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w]|[.,]\d)")
NOT_NUMBERS = [r"Item\s+\d\.\d\d", r"\bForm\s+425\b", r"\b(?:Form\s+)?(?:8|10)-K\b", r"Chapter\s+\d+", r"\b6000\s*[–-]\s*6799\b", r"paras?\s+\d+\s*[–-]\s*\d+",
               r"paragraphs?\s+\d+\s*[–-]\s*\d+", r"\b(?:19|20)\d\d\b", r"https?://\S+", r"Figure\s+\d+", r"Table\s+\d+",
               r"\([a-h]\)", r"\b\d{1,2}\s+(?:January|February|March|April|May|June|July|August|September|October|November|December)\b",
               r"Beta\$?\([^)]*\)", r"\b95%|\b90%|0\.95\b", r"1st/99th|\b1st\b|\b99th\b", r"[Pp]er 1,000",
               # cross-references of the second edition: sections, appendices, appendix tables, equation numbers
               r"Sections?\s+\d+(?:\.\d+)?", r"Appendix\s+[A-E](?:\.\d+)?", r"Tables?\s+[A-E]\d+(?:\s+to\s+[A-E]\d+)?",
               # Internet Appendix labels, added 6 December 2026 after the fourteenth report: IA.A to IA.O, IA.B.2, Table IA.B1, (IA.K1)
               r"\bIA\.[A-Z](?:\.?\d+)?",
               r"[Ee]quations?\s+\(\d+\)", r"\\tag\{\d+\}", r"SHA-256"]
# A name the text must not print, if any: pass it in the environment variable BANNED_NAME.
FIRM = re.compile(re.escape(os.environ["BANNED_NAME"]) if os.environ.get("BANNED_NAME") else r"(?!x)x", re.I)
PRIVATE = re.compile(r"\[run\]|⟦[^⟧]*⟧|\bTODO\b|\blessons?\b|\bcourse\b|\bworksheets?\b|\brehearsal\b|\bmilestone\b|\bDecision \d\b|\bAct [1-6]\b"
                     r"|\bPart [A-D]\b|\bP[1-8]\([a-h]\)", re.I)


def stop(msg):
    raise SystemExit(msg)


def strip_comments(text):
    return re.sub(r"<!--.*?-->", "", text, flags=re.S)


def split_sections(text):
    """[(heading, [lines])]. The text before the first '## ' heading (the title) comes first, as "(title)"."""
    parts = re.split(r"^## ", text, flags=re.M)
    title = [ln for ln in parts[0].splitlines() if not re.match(r"^\*Draft\..*\*\s*$", ln.strip())]
    out = [("(title)", title)]
    for part in parts[1:]:
        head, _, body = part.partition("\n")
        out.append((head.strip(), body.splitlines()))
    return out


def classify(lines):
    """Each non-empty line becomes one of: main, table, caption, notes, references, figure."""
    kinds, mode = [], "main"
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        if s.startswith("**References**"):
            mode = "references"
        elif s.startswith("*Notes.*"):
            mode = "notes"
        if s.startswith("|"):
            kind = "table"
        elif s.startswith("!["):
            kind = "figure"
        elif mode != "main":
            kind = mode
        elif (s.startswith("*") and not s.startswith("**") and s.endswith("*")) or re.fullmatch(r"\*\*[^*]+\*\*", s):
            kind = "caption"                                                 # a note in italics, or a title in bold on its own line
        else:
            kind = "main"
        kinds.append((kind, s))
    return kinds


def words(lines):
    return sum(len(re.sub(r"\$\$.*?\$\$|\$[^$]*\$", " formula ", s).split()) for s in lines)


def numbers_in(s):
    """The numbers a reader sees in one line: (as printed, negative?, a percent sign follows?)."""
    t = s
    for pat in NOT_NUMBERS:
        t = re.sub(pat, lambda m: " " * len(m.group(0)), t)
    t = re.sub(r"\\[A-Za-z]+", lambda m: " " * len(m.group(0)), t)
    out = []
    for m in NUM.finditer(t):
        before, before2 = t[m.start() - 1: m.start()], t[max(0, m.start() - 2): m.start() - 1]
        negative = before in ("−", "-") and before2 in ("", " ", "(", "|", "[", ",", ":", "=", "{", "$")   # a sign, not a subtraction or a range
        out.append((m.group(0), negative, t[m.end(): m.end() + 2].lstrip("\\")[:1] == "%"))
    return out


def decimals(printed):
    return len(printed.split(".")[1]) if "." in printed else 0


def file_numbers(path):
    """Every number in one output file. A .csv is read cell by cell, so that two neighbouring cells are never read as
    one number with a thousands separator; a .json by its values; a .txt by the numbers in its text."""
    vals = []
    if path.endswith(".csv"):
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            for row in csv.reader(f):
                for cell in row:
                    try:
                        vals.append(float(cell.strip()))
                    except ValueError:
                        pass
    elif path.endswith(".json"):
        def walk(o):
            if isinstance(o, bool):
                return
            if isinstance(o, (int, float)):
                vals.append(float(o))
            elif isinstance(o, dict):
                for v in o.values():
                    walk(v)
            elif isinstance(o, list):
                for v in o:
                    walk(v)
        walk(json.load(open(path, encoding="utf-8")))
    else:
        raw = re.compile(r"(?<![\w.])[-−]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?![\w])")
        for m in raw.finditer(open(path, encoding="utf-8", errors="replace").read()):
            vals.append(float(m.group(0).replace(",", "").replace("−", "-")))
    return [v for v in vals if math.isfinite(v)]


def pools():
    """{section: [(file name, numbers)]}: the files of the section's act and of the acts before it. A section that
    has no stage of its own (the title, the introduction, the discussion, the conclusion) is checked against every file."""
    loaded, by_section, so_far = {}, {}, []
    for head, pats in FILES:
        for pat in pats:
            for f in sorted(glob.glob(os.path.join(HERE, pat))):
                if f not in loaded:
                    loaded[f] = file_numbers(f)
                if f not in so_far:
                    so_far.append(f)
        by_section[head] = list(so_far)
    # Search order (after the tenth report): the files of the latest stage first, so that a number is traced to the
    # analysis that made it rather than to an earlier file that happens to print it, and the frozen output of the early
    # holdout run (the *_rehearsal files) last of all.
    stage_of = {}
    for head, pats in FILES:
        for pat in pats:
            for f in sorted(glob.glob(os.path.join(HERE, pat))):
                stage_of.setdefault(f, [h for h, _ in FILES].index(head))
    order = lambda fs: sorted(fs, key=lambda f: ("rehearsal" in os.path.basename(f), -stage_of[f]))
    by_section = {h: order(fs) for h, fs in by_section.items()}
    so_far = order(so_far)
    name = lambda f: os.path.relpath(f, os.path.join(HERE, ".."))
    return {h: [(name(f), loaded[f]) for f in fs] for h, fs in by_section.items()}, [(name(f), loaded[f]) for f in so_far]


def find(v, d, scales, files):
    """The first file that holds a number printing as v at d decimals, with the sign kept."""
    for fname, vals in files:
        for x in vals:
            for k in scales:
                if abs(round(x * k, d) - v) < 10 ** -(d + 3):
                    return fname + ("" if k == 1 else f" (times {k})")
    return ""


def audit(sections):
    by_section, everything = pools()
    from scipy.stats import beta, norm
    safe = {k: getattr(math, k) for k in ("exp", "log", "sqrt")} | {"abs": abs, "round": round, "min": min, "max": max}
    safe["U"] = lambda k, n: float(beta.ppf(0.95, k + 1, n - k))            # the one-sided 95% upper limit of Clopper and Pearson
    safe["z"] = lambda q: float(norm.ppf(q))                                # the standard normal quantile, for a reach
    from scipy.stats import t as student_t
    safe["t"] = lambda q, df: float(student_t.ppf(q, df))                  # the t quantile, for intervals over six years
    from scipy.stats import chi2 as chi_squared
    safe["chi2"] = lambda q, df: float(chi_squared.ppf(q, df))             # the chi-squared quantile, for the interval of a dispersion
    derived = {(n, sec): expr for n, expr, sec in DERIVED}
    by_hand = {(n, sec): why for n, why, sec in BY_HAND}
    # The ninth report moved text between sections, so the section of an entry may no longer be where its number is
    # printed. Where (number, section) has no entry, the first entry with the same printed number, from any section,
    # with the same sign, is used, and that entry counts as used. This widens the check: a number printed in a section other than the
    # entry's is judged by the same formula, not found in a file of its own section.
    for n, expr, sec in DERIVED:
        derived.setdefault((n, "*"), expr); derived.setdefault((n, "*", "from"), sec)
    for n, why, sec in BY_HAND:
        by_hand.setdefault((n, "*"), why); by_hand.setdefault((n, "*", "from"), sec)
    used, rows = set(), []
    for head, lines in sections:
        files = by_section.get(head, everything)
        header = ""
        prev_table = False
        for kind, s in classify(lines):
            if kind == "table" and not prev_table:
                header = s
            prev_table = kind == "table"
            if kind in ("references", "figure"):
                continue
            hint = s + (" " + header if kind == "table" else "")
            per_1000 = "per 1,000" in hint
            pct_col = kind == "table" and ("%" in header or "per cent" in header.lower())
            for printed, negative, pct in numbers_in(s):
                d = decimals(printed)
                mag = float(printed.replace(",", ""))
                v = -mag if negative else mag
                shown = ("−" if negative else "") + printed
                at = s.find(printed)
                context = s[max(0, at - 45): at + len(printed) + 25]
                if d == 0 and mag < 20:
                    status, src = "small whole number, not audited", ""
                elif printed in SETTINGS and not negative:
                    used.add(("SETTINGS", printed))
                    status, src = "a setting", "listed in SETTINGS"
                elif any(k in derived for k in ((shown, head), (printed, head), (shown, "*"))):
                    key = next(k for k in ((shown, head), (printed, head), (shown, "*")) if k in derived)
                    used.add(("DERIVED", key[0], derived[key + ("from",)]) if key[1] == "*" else ("DERIVED",) + key)
                    try:
                        got = float(eval(derived[key], {"__builtins__": {}}, safe))
                        ok = abs(round(got, d) - v) < 10 ** -(d + 3) or abs(round(abs(got), d) - mag) < 10 ** -(d + 3) and not negative
                    except Exception as e:                                   # a formula that does not run is a finding
                        got, ok = repr(e), False
                    status, src = ("derived" if ok else f"DERIVED BUT THE FORMULA GIVES {got}"), derived[key]
                elif any(k in by_hand for k in ((shown, head), (printed, head), (shown, "*"))):
                    key = next(k for k in ((shown, head), (printed, head), (shown, "*")) if k in by_hand)
                    used.add(("BY_HAND", key[0], by_hand[key + ("from",)]) if key[1] == "*" else ("BY_HAND",) + key)
                    status, src = "by hand", by_hand[key]
                else:
                    scales = [1] + ([100] if pct or pct_col else []) + ([1000] if per_1000 else [])
                    src = find(v, d, scales, files)
                    status = "found in a file" if src else "IN NO FILE"
                rows.append({"section": head, "where": kind, "number": shown, "status": status, "source": src, "context": context})
    unused = [f'{kind} entry ("{n}", ..., "{sec}") matches no number in that section.' for kind, entries in (("DERIVED", DERIVED), ("BY_HAND", BY_HAND))
              for n, _, sec in entries if (kind, n, sec) not in used]
    unused += [f'SETTINGS entry "{n}" matches no number in the post.' for n in SETTINGS if ("SETTINGS", n) not in used]
    return rows, len(everything), unused


def definitions(sections):
    """A term set in bold inside a sentence is read as its definition. Bold table cells, bold titles on a line of
    their own and bold run-in headings are not. Returns (terms defined, terms used earlier than their definition)."""
    flat = " ".join(s for _, lines in sections for kind, s in classify(lines) if kind in ("main", "notes"))
    flat = re.sub(r"\$\$.*?\$\$", " ", flat)
    defined, early = [], []
    for m in re.finditer(r"\*\*([^*|]{3,40})\*\*", flat):
        term = m.group(1).strip()
        if term.endswith((".", ":", "?")) or term.lower() in ("references",):
            continue                                                         # a run-in heading, not a definition
        low = term.lower()
        if low in defined:
            continue
        defined.append(low)
        first = flat.lower().find(low)
        if 0 <= first < m.start():
            early.append(low)
    return defined, early


def glossary_terms():
    """Terms of the two glossaries of the working notes (Acts 1 to 5). Those files are not in this repository, and
    without them the list is empty. Act 6's terms describe the editing, not the model, so the post need not define them."""
    terms = []
    for rel in (("..", "..", "reference", "glossary.md"), ("..", "journey", "glossary.md")):
        path = os.path.join(HERE, *rel)
        if os.path.exists(path):
            for ln in open(path, encoding="utf-8").read().splitlines():
                m = re.match(r"^\|\s*\*\*([^*]+)\*\*", ln)
                if m and not ln.rstrip().endswith("| Act 6 |"):
                    terms.append(re.sub(r"\s*\(.*?\)", "", m.group(1)).strip().lower())
    return list(dict.fromkeys(terms))


def main():
    export = "--export" in sys.argv
    src = "draft.md" if os.path.exists(os.path.join(HERE, "draft.md")) else "post.md"      # the public copy holds post.md only
    raw = open(os.path.join(HERE, src), encoding="utf-8").read()
    body = strip_comments(raw)
    sections = split_sections(body)
    heads = [h for h, _ in sections]
    hard, soft = [], []

    print("THE POST, CHECKED" + (" (export requested)" if export else ""))
    print("\n1. length. Main text only; a formula counts as one word. Your budget is beside each section.")
    total = 0
    print(f"   {'section':40s} {'main':>5s} {'budget':>7s} {'tables':>7s} {'notes':>6s} {'refs':>5s}")
    for head, lines in sections:
        if head == "(title)":
            continue
        k = classify(lines)
        w = {kind: words([s for kk, s in k if kk == kind]) for kind in ("main", "caption", "notes", "references")}
        tables = sum(1 for i, (kk, _) in enumerate(k) if kk == "table" and (i == 0 or k[i - 1][0] != "table"))
        b = BUDGET.get(head)
        over = b is not None and w["main"] > 1.1 * b
        print(f"   {head[:40]:40s} {w['main']:5d} {('unset' if b is None else str(b)):>7s} {tables:7d} {w['notes']:6d} {w['references']:5d}{'  OVER' if over else ''}")
        total += w["main"]
        if over:
            soft.append(f'"{head}" has {w["main"]} words of main text against your budget of {b}.')
        if w["main"] == 0:
            hard.append(f'"{head}" is empty.')
    print(f"   {'all sections':40s} {total:5d}   about {total / 238:.0f} minutes at 238 words a minute (lesson section 6.7)")
    unset = [h for h in BUDGET if BUDGET[h] is None]
    if unset:
        hard.append("BUDGET is not set for: " + "; ".join(unset))
    missing = [h for h in BUDGET if h not in heads]
    if missing:
        hard.append("These sections named in BUDGET are not in draft.md: " + "; ".join(missing))

    print("\n2. the claim")
    if CLAIM is None:
        hard.append("CLAIM is not set.")
        print("   CLAIM is not set.")
    else:
        q = " ".join(" ".join(s for _, s in classify(dict(sections).get("Introduction", []))).split())
        found = " ".join(CLAIM.split()) in q
        print(f"   {'found' if found else 'NOT FOUND'} word for word in \"Introduction\": {CLAIM}")
        if not found:
            hard.append('The CLAIM is not in "Introduction" word for word.')

    print("\n3. every number, against the files of its own act and of the acts before it")
    rows, n_files, unused = audit(sections)
    with open(os.path.join(HERE, "numbers_audit.csv"), "w", newline="", encoding="utf-8") as f:
        wri = csv.DictWriter(f, fieldnames=["section", "where", "number", "status", "source", "context"])
        wri.writeheader(); wri.writerows(rows)
    print(f"   {n_files} files read. {len(rows)} numbers in the post (references and figure lines are not read;")
    print("   numbers written as words and whole numbers below 20 are not audited).")
    order = ["found in a file", "derived", "by hand", "a setting", "small whole number, not audited", "IN NO FILE"]
    print(f"   {'section':40s} " + " ".join(f"{o.split(',')[0][:15]:>15s}" for o in order))
    for head in heads:
        mine = [r for r in rows if r["section"] == head]
        if mine:
            print(f"   {head[:40]:40s} " + " ".join(f"{sum(r['status'] == o for r in mine):15d}" for o in order))
    print(f"   {'all':40s} " + " ".join(f"{sum(r['status'] == o for r in rows):15d}" for o in order))
    bad = [r for r in rows if r["status"] == "IN NO FILE" or r["status"].startswith("DERIVED BUT")]
    seen = []
    for r in bad:
        if (r["section"], r["number"]) not in seen:
            seen.append((r["section"], r["number"]))
            if len(seen) <= 80:
                print(f"   {r['status'][:11]:11s} {r['number']:>9s}  [{r['section'][:24]}] ...{r['context']}...")
    if len(seen) > 80:
        print(f"   ... and {len(seen) - 80} more: see numbers_audit.csv")
    if bad:
        hard.append(f"{len({n for _, n in seen})} different numbers, in {len(bad)} places, are in no file of their act and are not listed in DERIVED, BY_HAND or SETTINGS, or disagree with their formula.")
    soft += unused

    print("\n4. words that must not reach a reader (the title and the headings are read too)")
    n_words = 0
    for head, lines in sections:
        for s in ([head] if head != "(title)" else []) + [s for _, s in classify(lines)]:
            if FIRM.search(s):
                n_words += 1
                hard.append(f'"{head}" names the firm: ...{s[max(0, FIRM.search(s).start() - 30): FIRM.search(s).end() + 30]}...')
            for m in PRIVATE.finditer(s):
                n_words += 1
                hard.append(f'"{head}" has "{m.group(0)}", which points at material a reader does not have: ...{s[max(0, m.start() - 40): m.end() + 30]}...')
    print("   " + ("none found" if not n_words else f"{n_words} found: see the hard checks below"))

    print("\n5. definitions. A term set in bold inside a sentence is read as its definition.")
    defined, early = definitions(sections)
    print(f"   {len(defined)} terms set in bold: " + (", ".join(defined) if defined else "none"))
    for t in early:
        soft.append(f'"{t}" is used before the place where it is set in bold.')
    flat = body.lower()
    listed = [t for t in glossary_terms() if re.search(r"\b" + re.escape(t) + r"\b", flat) and t not in defined
              and not any(t in d2 or d2 in t for d2 in defined)]
    if listed:
        print(f"   A list to read by eye, not a check: {len(listed)} terms of the course and journey glossaries that the post uses and does not\n"
              "   set in bold. Some are everyday words, and some you define in running text. Define the ones a statement depends on.\n   "
              + ", ".join(listed))

    print("\n6. tables and figures")
    text_lines = " ".join(s for _, lines in sections for kind, s in classify(lines) if kind in ("main", "notes"))
    for label in ("Table", "Figure"):
        n_obj = sum(1 for h, lines in sections if not h.startswith(("Appendix", "Internet Appendix")) for i, (kk, _) in enumerate(classify(lines))
                    if (kk == "table" and i > 0 and classify(lines)[i - 1][1].startswith("**Table") and label == "Table") or (kk == "figure" and label == "Figure"))
        # a table counts where its title stands above it; rows set in the text under no title (the road map of Section 5.1) carry no number
        anywhere = sorted({int(n) for n in re.findall(label + r"\s+(\d+)", body)})
        in_text = sorted({int(n) for n in re.findall(label + r"\s+(\d+)", text_lines)})
        print(f"   {n_obj} {label.lower()}s; numbered {anywhere if anywhere else 'none'}; named in a sentence {in_text if in_text else 'none'}")
        if anywhere != list(range(1, n_obj + 1)):
            soft.append(f"{label}s: {n_obj} in the post, numbered {anywhere or 'none'}. Number them 1 to {n_obj}.")
        elif in_text != anywhere:
            soft.append(f"{label}s {sorted(set(anywhere) - set(in_text))} are numbered and never named in a sentence.")
    we, i_ = len(re.findall(r"\b[Ww]e\b", body)), len(re.findall(r"\bI\b", body))
    if we and i_:
        soft.append(f'The post says "we" {we} times and "I" {i_} times. Choose one.')

    print("\nHARD CHECKS (each must pass before an export)")
    print("   " + ("\n   ".join(hard) if hard else "all pass"))
    print("\nSOFT CHECKS (yours to decide)")
    print("   " + ("\n   ".join(soft) if soft else "none"))

    if export:
        if hard:
            stop("\nNot exported: a hard check fails.")
        out = re.sub(r"^\*Draft\..*?\*\s*$", "", body, flags=re.M)
        out = re.sub(r"\n{3,}", "\n\n", out).strip() + "\n"
        open(os.path.join(HERE, "post.md"), "w", encoding="utf-8").write(out)
        print(f"\nwrote post.md ({len(out.split()):,} words in all) and numbers_audit.csv")
    else:
        print("\nwrote numbers_audit.csv")


if __name__ == "__main__":
    main()
