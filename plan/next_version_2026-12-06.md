# The next version: what is fixed before work on it starts

*6 December 2026*

*About this file.* This note fixes, before any work on the next version of the model starts, what that version may change, which rows it may use, when its test may be opened and how the result will be read. It is not the full plan of that test. The full plan, with the sentence each outcome will produce, will be written before the first opening gate below is met, and it may add detail but may not change anything fixed here. The plan of the first test is [`plan_2026-11-30.md`](plan_2026-11-30.md).

**What calls for a next version.** On the test years 2020 to 2025 the calibration slope of the model was 0.793, with a standard error of 0.047. The plan of 30 November 2026 fixed limits of 0.8 and 1.25 for the slope, and a slope outside them calls for re-estimating the model, not for rescaling its score. The slope's interval contains 0.8, so the data cannot say on which side of the limit the slope lies. The rule, read at the estimate, decides.

## 1. What the next version may change

Three things, and no others.

1. **The transform and the calibration.** The five equal-count groups of each ratio are replaced by a smooth, monotone curve, and the rows where a ratio is missing keep a value of their own. The score is mapped to a 12-month probability in a separate step, estimated on development years that the fit did not use. The model stays additive: the effect of each ratio can still be read from a table or a curve.
2. **New registrants.** I will find out why registrants with no row in the development years ranked at 0.512, against 0.713 for the rest. Any term for a registrant's age or filing history that follows from this must be fixed in code before the first opening.
3. **The interest-expense tags.** The panel reads the interest-expense tags added in the 2024 taxonomy, in every year, so that interest cover is not missing for a reason of tagging. In the reports filed in 2025 it was missing in 70.6% of rows, against at most 42.2% in any earlier year. The definition of the ratio does not change.

Everything else stays as it is: the six ratios, the rules of the sample, the dating of each report by its filing date, the lease adjustment, the definition of a default event and the benchmark.

## 2. The rows

| Rows | Reports filed | Use |
|---|---|---|
| Development | 2012 to 19 November 2024 | Every fit, every choice of a setting and the calibration map. Choices are made on fits that leave each registrant's rows out. |
| Left out | 20 November 2024 to 19 November 2025 | Nothing |
| Test | From 20 November 2025 | The test, once the gates of Section 3 are met |

The development rows include the test years of the first test, whose outcomes are now open, and the reports filed in 2019.

One year of reports is left out, as the reports filed in 2019 were in the first test. A report filed in that year has outcomes that arrive while the reports of the test window are being filed. A fit that used those outcomes would have learned from the same months it is tested on.

**What is already known about the test window.** The panel holds 5,475 of its reports, and 18 of them are flagged so far (Table IA.A1 of the paper). None has a full 365 days of outcomes yet, and no script has scored any of them.

**The rule on reading outcomes.** No script reads a default flag of a report filed from 20 November 2025 before its gate is met, with one exception: a counter that prints two numbers for the window, the reports that have 365 days of outcomes and the flagged reports among them. Checks of the pipeline run on the development rows or on made-up rows. Default events of the window are labeled under the codebook of the first test, before any report of the window is scored.

## 3. The opening gates

Eighteen flagged reports are too few to test a calibration slope. On the 219 flagged rows of the first test the slope had a standard error of 0.047. If the standard error falls with the square root of the number of flagged rows, it would be about 0.16 at 18 flagged rows, 0.10 at 50 and 0.07 at 100. This is an approximation, and it is the only basis for the two counts below.

| Gate | Opens when the window holds | What is computed |
|---|---|---|
| A. A first look at the ranking | At least 50 flagged reports and 10,000 reports, each with 365 days of outcomes, from at least two full years of filings | The accuracy ratio, its difference from that of Altman's Z″ with its published coefficients, and the accuracy ratios of new and continuing registrants. No calibration statistic. |
| B. The test of the calibration | At least 100 flagged reports | Everything in gate A again, the level and the calibration slope |

The code of the next version is fixed and tagged before gate A. Nothing in it changes between gate A and gate B.

## 4. How the results will be read

Every interval is a 95% percentile interval from 2,000 resamples of registrants. The one exception is the interval of the calibration slope, which is the slope plus or minus 1.96 standard errors clustered by registrant, as in the first test.

- **The ranking.** The accuracy ratio on all test rows, its difference from that of Z″ on the rows where Z″ can be computed, and the accuracy ratios of new and continuing registrants are reported with their intervals. The full plan fixes the rule for each.
- **The level.** Observed over predicted defaults holds if it lies from 0.5 to 1.5, limits included. I fix this range today, when the only count I know for the window is the 18 above.
- **The calibration slope.** The four cases of the plan of 30 November 2026 apply unchanged. A slope below 0.8 or above 1.25 calls for another re-estimation. A slope between them calls for a recalibration at most: of the constant if the level does not hold, and of the constant and the slope together if the slope's interval excludes 1.
- **Anything else.** An analysis that the full plan does not name is post hoc, and the next paper marks it as such.
