# Notes to "What counts as a default here"

These are the notes to Table 1 of the paper, kept out of the main text. The table cites notes (a) and (c).

## (a) Subsidiaries, schemes and start dates

Five subsidiaries pass the 80% test; all are small (the largest had total assets of USD 121 million), and one, DarkPulse, sits at 81%. For 42 subsidiary-only candidate events the asset figures needed for the test do not exist (for five, because they are too recent to have a later annual report), and these are set aside. Atlas Financial's note exchange under a Cayman scheme names no liquidator or winding-up and is removed. Involuntary petitions count as starts on the day they are filed, so Luxeyard and China Natural Gas, both involuntary, remain default events. A start date stated in the text is used however old: W.R. Grace is dated at its petition of 2 April 2001, not at its 2014 filing on the plan taking effect (the 2010 window applies to filings, not start dates), and so has no usable annual report.

## (b) The error rate of the labels: the estimate of 2.9% and the bound of 11.5%

The strata $h \in \{\text{routine}, \text{unusual}\}$ have sizes $N_h = 770, 142$ ($N = 912$), random draws $n_h = 59, 15$ and wrong labels $k_h = 2, 0$. The estimator is $\hat p = \sum_h (N_h/N)(k_h/n_h) = 0.8443 \times 2/59 = 2.86\%$. The upper limit is $U(k,n) = B^{-1}(0.95;\, k+1,\, n-k)$, the 0.95 quantile of the Beta$(k+1, n-k)$ distribution (Clopper and Pearson, 1934); $U(2,59) = 10.29\%$ and $U(0,15) = 18.10\%$, so $p \le 0.8443 \times 10.29\% + 0.1557 \times 18.10\% = 11.51\%$. Because $p = \sum_h (N_h/N)\,p_h$, where $p_h$ is stratum $h$'s share of wrong labels, the bound holds whenever $p_h \le U(k_h, n_h)$ in both strata. Each limit fails with probability at most 5%, so by the union (Bonferroni) bound both hold with probability at least 90%. Draws were made without replacement; for these stratum and sample sizes the exact hypergeometric probability that a limit falls below its stratum's true rate is at most 4.4%, so the binomial limits are conservative. The 15 unusual draws were taken in fixed numbers for each kind of label, so treating them as one simple random sample is an approximation. Counting only the one error that changes whether a default event is counted, the estimate is 1.43% and the bound 9.40%. Both errors found have since been corrected; $\hat p$ and its bound are read as estimates for the 838 labels not checked.

## (c) The 31 labels with no date, and the intentions to file

The 31 were re-read against the excerpt used for the first label plus the petition sentences selected from the rest of each 8-K, not each whole filing. Of the six intention-only candidate events, four were re-dated to petitions filed 3 to 42 days later (PG&E, Uni-Pixel, Ecology Coatings and Cyren); two (CSA Holdings and Worthington Energy) show no later petition and are set aside. In 17 of the 31, the filing states a start date that the excerpt-based label lacked. In 16 of them the excerpt was cut before the petition sentence, or Item 1.03 referred to another item of the same filing. The 17th (Diebold) was a slip in a correction made by hand. Crossroads Systems (2017) is one: its Item 1.03 only incorporates Item 1.01 by reference, and the excerpt shows just an exhibit list with a prepackaged Chapter 11 plan dated 13 August 2017; the sentence reporting the petition, filed that same day, appears elsewhere in the filing. The other eight report a proceeding that has started but state no start date in the text read; each is dated at the report date of its 8-K.

## (d) Why missed payments and distressed exchanges matter

Regulators treat a borrower more than 90 days past due, or unlikely to pay, as in default, with a distressed restructuring a sign of the latter (BCBS, 2006, paras 452–453); rating agencies treat a distressed exchange as equivalent to a default (S&P, 2009); academic studies of corporate failure count bankruptcy filings together with performance delistings and default ratings (Campbell et al., 2008).

## (e) One duplicate that can be counted either way

Counting Positron (2016) as a non-event rather than a duplicate gives 25 duplicates and 100 non-events; the default-event count is unchanged.

## References

- Basel Committee on Banking Supervision [BCBS] (2006). *International Convergence of Capital Measurement and Capital Standards: A Revised Framework, Comprehensive Version.* Basel: Bank for International Settlements, June, paragraphs 452–453. https://www.bis.org/publ/bcbs128.pdf
- Campbell, J.Y., Hilscher, J. and Szilagyi, J. (2008). In search of distress risk. *Journal of Finance*, 63(6), 2899–2939. https://doi.org/10.1111/j.1540-6261.2008.01416.x
- Clopper, C.J. and Pearson, E.S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika*, 26(4), 404–413. https://doi.org/10.1093/biomet/26.4.404
- S&P Global Ratings [S&P] (2009). General criteria: Rating implications of exchange offers and similar restructurings, update. 12 May 2009 (archived). https://spratings.spglobal.com/ratings/en/regulatory/article/-/view/sourceId/5402557
