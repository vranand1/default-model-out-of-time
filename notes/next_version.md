# Future research

This note is an earlier and longer version of Section 9.1 of the paper, which names four directions of further research. Five directions are set out here; each follows from the results and limits of the paper. Each would be tested as the paper's model was: under a written plan, fixed before one run of a test script on firm-years the model has not seen.

## 1. Five directions

(1) *The transform and the calibration.* Replace the five groups of each input with a smooth, monotone curve, because ten of the 30 non-missing groups hold fewer than ten default firm-years and the standard errors treat each transform as known. Map the score to a probability in a separate step, estimated on years the fit did not use and anchored to a stated long-run default rate, because the calibration slope is 0.793 and the low-risk bands hold more default firm-years than predicted (Table 9). Read the interest-expense tags added in the 2024 taxonomy and more net-income tags, because interest cover is missing in 70.6% of the firm-years of 2025.

(2) *The inputs and the segments.* Add size, sales growth, cash to assets and an activity ratio, whose tags are already in the panel; model registrants with no development firm-year as a segment, because they score 0.51 against 0.71 for the rest and their share rose from 13% to 37%; and fit a gradient-boosted challenger with monotone constraints on the same inputs, to learn whether a weighted sum of six transforms leaves ranking power unused.

(3) *The outcome.* Widen the definition of default to missed payments and distressed exchanges, labeled and audited as the present list was; treat late-filing notices and deregistration as outcomes of their own; audit recall by reading the later filings of registrants with no default event; and score the latest quarterly report where no annual report is recent enough, because 235 of 787 default events have no annual report in the 365 days before.

(4) *The inference.* Test on several windows with a rolling origin, resampling years as well as registrants, because every interval holds the six holdout years fixed. Fix in the next plan the comparisons that this paper made post hoc or held back (Section 9): the decay comparison made like for like, with the variance of the refit, a recall audit of registrants that stop filing, the in-period coefficients and calibration slope, the lags of three, four and six months, the benchmarks on common firm-years, and the bound for the firm-years removed near unresolved events. Add a credit-cycle factor by sector, because the yearly counts are far more dispersed than independent firm-years would be.

(5) *Beyond the filings.* Add a distance to default from equity prices (Merton, 1974) for listed firms, give a cumulative probability to five years from a discrete-time hazard (Shumway, 2001), and test the model on a lender's own borrowers, who are mostly private firms.

## 2. The order

Direction 1 comes first: it needs no new data and addresses the one rule the model failed, the calibration slope. It would be tested on the annual reports filed from 20 November 2025, once each has 365 days of outcomes and a new plan is written. That window is not untouched: the panel already holds 5,475 of its reports, 18 of them default firm-years (Table 2), although no script has scored them. Direction 4 comes next, because every later comparison needs an interval that does not hold the years fixed. Direction 5 needs data from outside the filings.

<!-- Not printed in the paper: build_paper.py stops at this line. -->

## 3. What I will not do

A higher accuracy ratio on the development firm-years is not a reason to add an input. Every addition goes through a written plan and one opening.

I will not replace the transform and the regression with a model in which the effect of one input cannot be separated from the others. A challenger of that kind is useful as a check (direction 2). The main model should stay one in which the effect of each input can be read from a table.

## 4. From the research to a tool

The repository's `app/` folder holds a first version of a tool. A calculator runs the fitted model in a browser. A package fetches a registrant's latest annual figures from the SEC and scores them. A text reader looks in the annual report for what ratios cannot show, such as doubt about the going concern, a covenant waiver or a missed payment, and it keeps a finding only if the finding quotes the filing word for word. The fetch and the text reader have so far been run only against stand-in data, and `app/README.md` lists what is untested.

Three directions follow from it. The first is to score a private firm from its statements: the figures are read into the model's line items, each with the page it came from, and a person confirms them before the model scores. The second is to watch a list of firms and score each again when a new report arrives, with the change explained input by input. The third is to keep the list of default events current and to widen it as in direction 3, because every figure in this paper depends on that list.

One rule holds in all of them. The probability comes from the fitted model alone: what the text reader finds is reported beside the probability and never changes it.
