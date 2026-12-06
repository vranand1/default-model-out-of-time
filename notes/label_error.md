# Notes on the default events

These notes are Internet Appendix IA.A of the paper. They support Table 1 and the audit of the labels in Section 3.1; the table cites IA.A.1 and IA.A.3.

## IA.A.1 Subsidiaries, schemes, start dates and one duplicate

Five subsidiaries pass the 80% test; all are small (the largest had total assets of USD 121 million), and one, DarkPulse, sits at 81%. For 42 subsidiary-only candidate events the asset figures needed for the test do not exist (for five, because they are too recent to have a later annual report), and these are set aside. Atlas Financial's note exchange under a Cayman scheme names no liquidator or winding-up and is removed. Involuntary petitions count as starts on the day they are filed, so Luxeyard and China Natural Gas, both involuntary, remain default events. A start date stated in the text is used however old: W.R. Grace is dated at its petition of 2 April 2001, not at its 2014 filing on the plan taking effect (the 2010 window applies to filings, not start dates), and so has no usable annual report. One duplicate can be counted either way: counting Positron's 2016 event as a non-event rather than a duplicate gives 25 duplicates and 100 non-events, and the default-event count is unchanged.

## IA.A.2 The error rate of the candidate labels: the estimate of 2.9% and its bounds

The audit is a stratified random sample of the 912 labels. One reader, the author, coded every label and read the audit sample; a second coder is not available, so the audit measures one reader's consistency with the codebook, not agreement between readers. There are two strata, routine and unusual, indexed by $l$. Their sizes $T_l$ are 770 and 142 ($T = 912$), their random draws $n_l$ are 59 and 15, and their wrong labels $e_l$ are 2 and 0. Let $p_l$ be the share of wrong labels in stratum $l$, so that the share of wrong labels among all labels is $p = \sum_l (T_l/T)\,p_l$. The estimator is

$$\hat p = \sum_l \frac{T_l}{T}\,\frac{e_l}{n_l} = 0.8443 \times \frac{2}{59} = 2.86\%. \tag{IA.A1}$$

The upper limit for one stratum is the one-sided limit of Clopper and Pearson (1934),

$$U(e, n) = F^{-1}_{\mathrm{Beta}}(0.95;\, e+1,\, n-e), \tag{IA.A2}$$

the 0.95 quantile of the Beta$(e+1, n-e)$ distribution, which gives $U(2,59) = 10.29\%$ and $U(0,15) = 18.10\%$. Whenever $p_l \le U(e_l, n_l)$ in both strata,

$$p \le \sum_l \frac{T_l}{T}\,U(e_l, n_l) = 0.8443 \times 10.29\% + 0.1557 \times 18.10\% = 11.51\%. \tag{IA.A3}$$

Each limit fails with probability at most 5%, so by the union (Bonferroni) bound both hold, and the bound of equation (IA.A3) with them, with probability at least 90%. With the 0.975 quantile in equation (IA.A2), $U(2,59) = 11.71\%$ and $U(0,15) = 21.80\%$, and the bound is 13.29% with probability at least 95%.

Draws were made without replacement; for these stratum and sample sizes the exact hypergeometric probability that a limit falls below its stratum's true rate is at most 4.4%, so the binomial limits are conservative. The 15 unusual draws were taken in fixed numbers for each kind of label, so treating them as one simple random sample is an approximation. Counting only the one error that changes whether a default event is counted, the estimate is 1.43% and the bound 9.40%. Both errors found have since been corrected. $\hat p$ and its bounds estimate the error rate of the 912 labels as they stood before the audit; the labels used carry two fewer known errors. The audit can find a wrong label only among candidate events, so it says nothing of defaults that produced none (Internet Appendix IA.M and Section 8).

## IA.A.3 The 31 labels with no date, and the intentions to file

The 31 were re-read against the excerpt used for the first label plus the petition sentences selected from the rest of each 8-K, not each whole filing. Of the six intention-only candidate events, four were re-dated to petitions filed 3 to 42 days later (PG&E, Uni-Pixel, Ecology Coatings and Cyren); two (CSA Holdings and Worthington Energy) show no later petition and are set aside. In 17 of the 31, the filing states a start date that the excerpt-based label lacked. In 16 of them the excerpt was cut before the petition sentence, or Item 1.03 referred to another item of the same filing. The 17th (Diebold) was a slip in a correction made by hand. Crossroads Systems' 2017 filing is one: its Item 1.03 only incorporates Item 1.01 by reference, and the excerpt shows just an exhibit list with a prepackaged Chapter 11 plan dated 13 August 2017; the sentence reporting the petition, filed that same day, appears elsewhere in the filing. The other eight report a proceeding that has started but state no start date in the text read; each is dated at the report date of its 8-K.

## References

- Basel Committee on Banking Supervision [BCBS] (2006). *International Convergence of Capital Measurement and Capital Standards: A Revised Framework, Comprehensive Version.* Basel: Bank for International Settlements, June, paragraphs 452–453. https://www.bis.org/publ/bcbs128.pdf
- Campbell, J.Y., Hilscher, J. and Szilagyi, J. (2008). In search of distress risk. *Journal of Finance*, 63(6), 2899–2939. https://doi.org/10.1111/j.1540-6261.2008.01416.x
- Clopper, C.J. and Pearson, E.S. (1934). The use of confidence or fiducial limits illustrated in the case of the binomial. *Biometrika*, 26(4), 404–413. https://doi.org/10.1093/biomet/26.4.404
- S&P Global Ratings [S&P] (2009). General criteria: Rating implications of exchange offers and similar restructurings, update. 12 May 2009 (archived). https://spratings.spglobal.com/ratings/en/regulatory/article/-/view/sourceId/5402557
