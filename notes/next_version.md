# Future research

This note is Appendix D of the paper. Each step below starts from a result or a limit of the paper, or from something the model lacks. Each would be tested as the paper's model was: under a written plan, fixed before one opening of rows the model has not seen.

## D.1 The steps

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

## D.2 The order

I will start with steps 1 and 2. They use the same data, and they address the one test this model failed. They also give the model the form that is common in commercial default models for private firms: a transform of each ratio, a regression on the transforms, and a separate map from the score to a probability.

I will test the result on a later window: the annual reports filed from 20 November 2025, once each has 365 days of outcomes and a new plan is written. That window is not untouched. The panel already holds 5,475 of its reports, and 18 of them are already flagged (the first two lines of Table 2). The scripts in the repository have scored none of them.

Step 8 comes next, because every later comparison needs an interval that does not hold the years fixed. Steps 4 and 5 address two gaps that this paper states and does not close: the credit cycle and the definition of default. Steps 4, 11 and 13 need data from outside the filings.

## D.3 What I will not do

A higher accuracy ratio on the development rows is not a reason to add an input. Every addition goes through a written plan and one opening.

I will not replace the transform and the regression with a model in which the effect of one input cannot be separated from the others. A challenger of that kind is useful as a check (step 12). The main model should stay one in which the effect of each input can be read from a table.

## D.4 From the research to a tool

The repository's `app/` folder holds a first version of a tool. A calculator runs the fitted model in a browser. A package fetches a registrant's latest annual figures from the SEC and scores them. A text reader looks in the annual report for what ratios cannot show, such as doubt about the going concern, a covenant waiver or a missed payment, and it keeps a finding only if the finding quotes the filing word for word. The fetch and the text reader have so far been run only against stand-in data, and `app/README.md` lists what is untested.

Three directions follow from it. The first is to score a private firm from its statements: the figures are read into the model's line items, each with the page it came from, and a person confirms them before the model scores. The second is to watch a list of firms and score each again when a new report arrives, with the change explained input by input. The third is to keep the list of default events current and to widen it as in step 5, because every figure in this paper depends on that list.

One rule holds in all of them. The probability comes from the fitted model alone: what the text reader finds is reported beside the probability and never changes it.
