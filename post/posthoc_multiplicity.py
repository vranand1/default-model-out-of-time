"""Post hoc, arithmetic on saved output files only: every post hoc interval and test of the paper, adjusted for
multiplicity (Table IA.G1 of the Internet Appendix).

    python posthoc_multiplicity.py        writes posthoc_multiplicity.csv (instant)

The family was fixed by a rule before any p-value was computed, and it does not depend on which results are
significant. It is every interval or test that the paper reports for an analysis made after the holdout evaluation
(every analysis listed in docs/replication_notes.md), of one of two kinds:
  (i)  an interval for a contrast whose value under no effect is zero: a difference or decline in accuracy ratio, a
       re-estimation gain, a population term, a predicted decline, a difference in shares, rates or coefficients;
  (ii) a test statistic with its p-value: the Wald tests of the coefficients, the likelihood ratio of the binormal
       shape and the Pearson test of the yearly counts.
Each is counted once, whether or not it contains zero. Three kinds of number are not in the family, because none
is a test of a null hypothesis: levels (accuracy ratios, calibration slopes, O/E ratios, shares, dispersions,
variance components); Monte Carlo standard errors; and alternative intervals for an estimand that is already in the
family on the same data (the sensitivity rows of Table IA.E1, the jackknife, the interval with the development side
held fixed, and the reruns of a planned statistic such as the total of Table IA.I2). The planned statistics of the
holdout evaluation are judged together in Table IA.B2 instead. The dry run on development firm-years was made before
the plan and is not post hoc.

Each result enters with its estimate and its resampling or clustered standard error from the output file named
beside it; where a file gives only an interval, the standard error is the interval's width over 2 x 1.96. The
two-sided p-value is that of a normal approximation, z = estimate / standard error, for every interval; the three
kinds of test enter with their own p-values (chi-squared). Two adjustments are made over the whole family: Holm's
(1979) step-down adjustment, which controls the familywise error rate, and the q-values of Benjamini and Hochberg
(1995), which control the false discovery rate.

What it reads: the .csv output files of post/ named below, which hold estimates and no default flag. Nothing in
test/ is opened. Where the paper combines two printed standard errors, the constants are those printed figures.
"""
import csv
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEST = os.path.realpath(os.path.join(HERE, "..", "test")) + os.sep
Z975 = 1.959963984540054
_cache = {}


def rows_of(name):
    if name not in _cache:
        path = os.path.join(HERE, name)
        assert not os.path.realpath(path).startswith(TEST), "opens nothing in test/"
        with open(path, newline="", encoding="utf-8") as f:
            _cache[name] = list(csv.DictReader(f))
    return _cache[name]


def get(name, text, key="result", part=None, partkey="part"):
    """The one row of file `name` whose `key` column starts with `text` (and whose part column equals `part`)."""
    hits = [r for r in rows_of(name) if r.get(key, "").startswith(text) and (part is None or r.get(partkey) == part)]
    assert len(hits) == 1, f"{name}: {len(hits)} rows match {text!r} (part {part!r})"
    return hits[0]


def est_se(name, text, key="result", part=None, partkey="part"):
    r = get(name, text, key, part, partkey)
    est = float(r["estimate"])
    if r.get("se"):
        return est, float(r["se"])
    return est, (float(r["high"]) - float(r["low"])) / (2 * Z975)


def p_normal(est, se):
    return math.erfc(abs(est / se) / math.sqrt(2))


def p_chi2(x, df):
    if df == 1:
        return math.erfc(math.sqrt(x / 2))
    assert df % 2 == 0
    return math.exp(-x / 2) * sum((x / 2) ** k / math.factorial(k) for k in range(df // 2))


FAMILY = []                                                                 # (group, result, where, estimate, se, p)


def add(group, result, where, est, se):
    FAMILY.append((group, result, where, est, se, p_normal(est, se)))


def add_test(group, result, where, p, stat=None):
    FAMILY.append((group, result, where, stat, None, p))


# 1. The decline, its decomposition and its intervals (Sections 6.1 and 7.1; Internet Appendix IA.E)
g = "Decline and decomposition"
add(g, "Decline, paired over registrants (conditional)", "Table 9", *est_se("after_opening.csv", "fall: development minus test"))
d_se = float(get("after_opening.csv", "development, left-out")["se"])
e, s = est_se("holdout_inperiod_stops_bootstrap.csv", "left-out development minus in-period test")
add(g, "Population term", "Table 9", e, math.hypot(d_se, s))
add(g, "Re-estimation gain", "Table 9", *est_se("held_bc.csv", "re-estimation gain as in equation (16)"))
add(g, "Re-estimation gain, training size and pooling removed", "Table 9", *est_se("held_bc.csv", "re-estimation gain like for like"))
e, s = est_se("holdout_groups_lags_benchmarks.csv", "fall from 0.745 to the reweighted test accuracy ratio")
add(g, "Decline, holdout reweighted to the development mix of cells", "Table 9", e, math.hypot(d_se, s))
add(g, "Reweighting minus no reweighting, holdout accuracy ratio", "IA.E.1", *est_se("holdout_groups_lags_benchmarks.csv", "reweighted minus unweighted, test rows"))
hry = float(get("holdout_inperiod_stops_bootstrap.csv", "registrants and years: test accuracy ratio, pipeline refitted")["se"])
hr = float(get("holdout_inperiod_stops_bootstrap.csv", "registrants: test accuracy ratio, pipeline refitted")["se"])
dry = float(get("dev_refit_years.csv", "registrants and years: cross-validated")["se"])
dr = float(get("dev_refit_years.csv", "registrants: cross-validated")["se"])
add(g, "Decline, unconditional (registrants and years resampled, refitted)", "Table 9",
    float(get("after_opening.csv", "fall: development minus test")["estimate"]),
    math.sqrt(hr ** 2 + 6 / 5 * (hry ** 2 - hr ** 2) + dr ** 2 + 7 / 6 * (dry ** 2 - dr ** 2)))
add(g, "Decline, the 3,267 shared registrants", "Table IA.E1", *est_se("holdout_groups_lags_benchmarks.csv", "fall, shared registrants (paired)"))
dev_ip = get("interest_paid_dev.csv", "cross-validated development accuracy ratio, interest paid substituted, the same five fits")
ho_ip = get("holdout_groups_lags_benchmarks.csv", "test accuracy ratio, interest paid in place of a missing interest expense")
add(g, "Decline, interest paid substituted in both periods", "Section 6.1",
    float(dev_ip["estimate"]) - float(ho_ip["estimate"]), math.hypot(float(dev_ip["se"]), float(ho_ip["se"])))

# 2. Checks inside the development years (Internet Appendix IA.E; development firm-years only)
g = "Inside the development years"
for o in ("2013", "2014", "2015", "2016"):
    add(g, f"Decline, origin {o}", "Table IA.E5", *est_se("devside_gap_terms.csv", "fall:", part=o, partkey="origin"))
    add(g, f"Population term, origin {o}", "Table IA.E5", *est_se("devside_gap_terms.csv", "population term:", part=o, partkey="origin"))
    add(g, f"Re-estimation gain, origin {o}", "Table IA.E5", *est_se("devside_gap_terms.csv", "re-estimation gain:", part=o, partkey="origin"))
add(g, "Training-size bias: four fifths minus 16/25", "IA.E.2", *est_se("bias_sizes.csv", "4/5 minus 16/25, published"))
for o in ("2013", "2014", "2015", "2016"):
    add(g, f"Overlap bias: seen minus unseen registrants, origin {o}", "IA.E.2",
        *est_se("bias_sizes.csv", f"origin {o}: seen minus unseen"))

# 3. Registrant groups (Section 7.2; Internet Appendix IA.J)
g = "Registrant groups"
add(g, "Continuing minus new registrants", "Table 5", *est_se("holdout_groups_lags_benchmarks.csv", "with minus without a development row"))
P = "holdout_posthoc_g_pairs.csv"
add(g, "Pairs across minus within the groups", "Table IA.J2", *est_se(P, "cross-group pairs minus within-group pairs"))
add(g, "Defaults of new against non-defaults of continuing, minus within continuing", "Table IA.J2", *est_se(P, "defaults of B against non-defaults of A, minus within A"))
add(g, "Defaults of continuing against non-defaults of new, minus within continuing", "Table IA.J2", *est_se(P, "defaults of A against non-defaults of B, minus within A"))
add(g, "The first cross kind minus the second", "Table IA.J2", *est_se(P, "defaults of B against non-defaults of A, minus defaults of A"))
add(g, "Pooled minus within continuing: part from pairs within new", "Table IA.J2", *est_se(P, "pooled minus within A, part from pairs within B"))
add(g, "Pooled minus within continuing: part from defaults of new", "Table IA.J2", *est_se(P, "pooled minus within A, part from defaults of B"))
add(g, "Pooled minus within continuing: part from defaults of continuing", "Table IA.J2", *est_se(P, "pooled minus within A, part from defaults of A"))
add(g, "Pooled minus within continuing registrants", "Table IA.J2", *est_se(P, "pooled minus within A (the three parts"))
Q = "holdout_posthoc_q_despac_edgar.csv"
for flag in ("narrow", "broad"):
    add(g, f"SPAC flag ({flag}): pooled, without minus with the flagged", "Table IA.J3", *est_se(Q, f"{flag}: pooled: without flagged minus all"))
    add(g, f"SPAC flag ({flag}): continuing minus new, flagged set aside", "Table IA.J3", *est_se(Q, f"{flag}: group A minus group B, without flagged"))
    add(g, f"SPAC flag ({flag}): change in the difference between the groups", "Table IA.J3", *est_se(Q, f"{flag}: change in the difference"))

# 4. Covariate shift (Section 7.3; Internet Appendix IA.L; no holdout outcome)
g = "Covariate shift"
R = "refit_subgroups.csv"
add(g, "Predicted decline, pooled", "Table 10", *est_se(R, "fall pooled"))
add(g, "Predicted decline, inputs only", "Table 10", *est_se(R, "fall inputs only"))
add(g, "Predicted decline, new registrants", "Table 10", *est_se(R, "fall no development firm-year"))
add(g, "Predicted decline, CIK vintage 2019 or later", "Table 10", *est_se(R, "fall cohort"))
add(g, "Predicted decline, mixture of the two groups", "Table IA.L1", *est_se(R, "fall mixture"))
add(g, "Mixture: cross minus within pairs", "Table IA.L1", *est_se(R, "cross minus within"))
add(g, "Predicted decline, age capped at three years", "IA.L.1", *est_se("covshift.csv", "unweighted minus reweighted, age capped at 3"))
add(g, "Predicted decline, age from the first annual report", "IA.L.1", *est_se("covshift.csv", "unweighted minus reweighted, age from the first"))
# shortfall of new registrants beyond the prediction: 0.612 - 0.512, standard errors 0.074 (refit_subgroups.csv) and
# 0.050 (Table 4, as printed), combined as independent
add(g, "Shortfall of new registrants beyond the prediction", "IA.L.2",
    float(get(R, "AR no development firm-year")["estimate"]) - 0.5118566003751281,
    math.hypot(float(get(R, "AR no development firm-year")["se"]), 0.04991106070918752))
for text, label in (("new registrant (CIK assigned", "Development: young minus older registrants"),
                    ("first annual report in the panel, filed 2013-2018 minus", "Development: first minus later annual reports"),
                    ("change in net income missing minus", "Development: change in net income missing minus present"),
                    ("interest cover missing minus", "Development: interest cover missing minus present")):
    r = [x for x in rows_of("subgroups.csv") if x["result"].startswith(text) and "paired" in x["result"]]
    assert len(r) == 1
    add(g, label, "Table IA.L2", float(r[0]["estimate"]), float(r[0]["se"]))

# 5. The benchmarks and the shares captured (Sections 6.2 and 7.5; Internet Appendix IA.H)
g = "Benchmarks and shares"
add(g, "Model minus Z'', share in the riskiest tenth (points)", "Table 6", *est_se("holdout_posthoc_i_shares.csv", "model minus Z'', riskiest tenth"))
add(g, "Model minus Z'', share in the riskiest fifth (points)", "Table 6", *est_se("holdout_posthoc_i_shares.csv", "model minus Z'', riskiest fifth"))
B = "holdout_groups_lags_benchmarks.csv"
for name, label in (("logit on the four ratios of Z'': the model minus it", "Model minus the logit on the ratios of Z''"),
                    ("O-score, accounting-only, re-estimated: the model minus it", "Model minus the O-score"),
                    ("accounting-only hazard logit (NI/A, D/A, cash/A, log A): the model minus it", "Model minus the accounting hazard logit")):
    add(g, label, "Table IA.H2", *est_se(B, name))
for o in ("2013", "2014", "2015", "2016"):
    add(g, f"Development: decline of the Z'' logit minus published Z'', origin {o}", "Table IA.H3",
        *est_se("dev_zpp_origins.csv", "fall of the logit minus fall of Z''", part=o, partkey="origin"))
    add(g, f"Development: decline of the model minus published Z'', origin {o}", "Table IA.H3",
        *est_se("dev_zpp_origins.csv", "fall of the model minus fall of Z''", part=o, partkey="origin"))

# 6. Recall and the event measured (Sections 7.4 and 8; Internet Appendix IA.K and IA.M)
g = "Recall and the event"
lr = float(get("binormal_dev.csv", "likelihood ratio, sigma free")["estimate"])
add_test(g, "Binormal shape: unequal against equal variances (likelihood ratio)", "IA.K", p_chi2(lr, 1), lr)
for text, label in (("accuracy ratio gap, development minus holdout (missed bankruptcy or acceleration not at a takeover)", "Decline, accelerations not at a takeover counted"),
                    ("accuracy ratio gap, development minus holdout (missed bankruptcy or any acceleration)", "Decline, every acceleration counted")):
    r = get("recall_audit.csv", text)
    add(g, label, "IA.M", float(r["development"]), (float(r["hi"]) - float(r["lo"])) / (2 * Z975))
r = get("recall_audit.csv", "candidate misses (missed bankruptcy or acceleration not at a takeover) per 1,000")
add(g, "Accelerations per 1,000 registrants audited, holdout minus development", "Table IA.M1", float(r["diff"]),
    (float(r["hi"]) - float(r["lo"])) / (2 * Z975))

# 7. Dating (Section 6.5; Internet Appendix IA.I)
g = "Dating"
for text, label in (("cost against the filing date: fiscal year end (naive)", "Fiscal year end minus filing date, 2012-2018 fit"),
                    ("cost against the filing date: 3 months", "Three-month lag minus filing date"),
                    ("cost against the filing date: 4 months", "Four-month lag minus filing date"),
                    ("cost against the filing date: 6 months", "Six-month lag minus filing date")):
    add(g, label, "Table IA.I1", *est_se(B, text))
add(g, "Fiscal year end minus a three-month lag", "Table IA.I1", *est_se("holdout_inperiod_stops_bootstrap.csv", "fiscal year end minus 3 months"))
add(g, "Fiscal year end minus a six-month lag", "Table IA.I1", *est_se("holdout_inperiod_stops_bootstrap.csv", "fiscal year end minus 6 months"))
add(g, "Dating bias, step 1: reports only fiscal-year-end dating holds", "Table IA.I2", *est_se("after_opening.csv", "step 1:"))
add(g, "Dating bias, step 2: flags of the common reports", "Table IA.I2", *est_se("after_opening.csv", "step 2:"))
add(g, "Dating bias, step 4: reports only filing-date dating holds", "Table IA.I2", *est_se("after_opening.csv", "step 4:"))
add(g, "Development: dating bias", "Table IA.I3", *est_se("late_filers.csv", "cost on development firm-years"))
add(g, "Development: intercept of equation (IA.I1)", "Table IA.I3", *est_se("late_filers.csv", "intercept of (L1)"))
add(g, "Development: slope of equation (IA.I1)", "Table IA.I3", *est_se("late_filers.csv", "slope of (L1)"))

# 8. Calibration, the coefficients and interest cover (Section 7.6; Internet Appendix IA.N)
g = "Calibration and coefficients"
add(g, "Calibration slope, refits minus the 2012-2018 fit", "Table IA.N1", *est_se("held_bc.csv", "in-period pipeline slope minus frozen slope"))
H = "holdout_posthoc_h_interest.csv"
for term, label in (("roa", "return on assets"), ("leverage_xl", "leverage"), ("ebitda_debt", "EBITDA to borrowings"),
                    ("int_cover", "interest cover"), ("wc_ta", "working capital to assets"), ("ni_change", "change in net income")):
    add(g, f"Coefficient of {label}, holdout minus development", "Table IA.N2",
        *est_se(H, f"all holdout years (Table IA.N2): holdout minus development, coefficient {term} "))
add_test(g, "Six coefficients equal, all holdout years (Wald)", "Table IA.N2",
         float(get(H, "all holdout years (Table IA.N2): Wald test")["p"]))
for variant, label in (("without 2025: ", "without 2025"),
                       ("all years, interest paid, development rows substituted too: ", "interest paid substituted"),
                       ("without 2025, interest paid, development rows substituted too: ", "without 2025, interest paid substituted")):
    add(g, f"Coefficient of interest cover, holdout minus development, {label}", "Table IA.N3",
        *est_se(H, variant + "holdout minus development, coefficient int_cover"))
    add_test(g, f"Six coefficients equal, {label} (Wald)", "Table IA.N3", float(get(H, variant + "Wald test")["p"]))
for variant, label in (("all years, interest paid in place of a missing interest expense: ", "interest paid, published development logit"),
                       ("without 2025, interest paid in place of a missing interest expense: ", "without 2025, interest paid, published development logit")):
    add(g, f"Coefficient of interest cover, holdout minus development, {label}", "Table IA.N3",
        *est_se(H, variant + "holdout minus development, coefficient int_cover"))
    add_test(g, f"Six coefficients equal, {label} (Wald)", "Table IA.N3", float(get(H, variant + "Wald test")["p"]))
for variant, label in (("without 2025: ", "without 2025"), ("all years, interest paid in place", "interest paid substituted"),
                       ("without 2025, interest paid in place", "without 2025, interest paid substituted")):
    r = [x for x in rows_of(H) if x["result"].startswith(variant) and "refitted minus 2012-2018 fit (paired)" in x["result"]]
    assert len(r) == 1, (variant, len(r))
    add(g, f"Logit alone refitted minus the 2012-2018 fit, {label}", "Table IA.N3", float(r[0]["estimate"]), float(r[0]["se"]))
add(g, "Development: interest paid substituted minus published", "IA.N.2",
    *est_se("interest_paid_dev.csv", "substituted (same fits) minus published, paired"))

# 9. The yearly counts (Section 6.4)
pearson = float(get("after_opening.csv", "Pearson sum around the model's predictions")["estimate"])
add_test("Yearly counts", "Six yearly counts against the model's predictions (Pearson)", "Section 6.4", p_chi2(pearson, 6), pearson)

# ---- the adjustments ---------------------------------------------------------------------------------------------------
rows = [{"group": grp, "result": res, "where": wh, "estimate": e, "se": s, "z": (e / s if s else None), "p": p}
        for grp, res, wh, e, s, p in FAMILY]
m = len(rows)
order = sorted(range(m), key=lambda k: rows[k]["p"])
running = 0.0
for rank, k in enumerate(order):                                           # Holm: (m - rank) p, made monotone, capped at 1
    running = max(running, min(1.0, (m - rank) * rows[k]["p"]))
    rows[k]["holm"] = running
running = 1.0
for rank in range(m - 1, -1, -1):                                          # Benjamini-Hochberg: m p / rank, made monotone from the top
    k = order[rank]
    running = min(running, m * rows[k]["p"] / (rank + 1))
    rows[k]["bh_q"] = running
for r in rows:
    r["unadjusted_below_005"] = r["p"] < 0.05
    r["holm_below_005"] = r["holm"] < 0.05
    r["bh_below_005"] = r["bh_q"] < 0.05
for r in sorted(rows, key=lambda r: r["p"]):
    print(f"{r['result'][:78]:78s} p {r['p']:.4f}  Holm {r['holm']:.4f}  BH {r['bh_q']:.4f}")
print(f"\n{m} results; below 0.05: unadjusted {sum(r['unadjusted_below_005'] for r in rows)}, "
      f"Holm {sum(r['holm_below_005'] for r in rows)}, Benjamini-Hochberg {sum(r['bh_below_005'] for r in rows)}")
groups = list(dict.fromkeys(r["group"] for r in rows))
for grp in groups:
    mine = [r for r in rows if r["group"] == grp]
    print(f"   {grp:32s} {len(mine):3d}  unadjusted {sum(r['unadjusted_below_005'] for r in mine):3d}  "
          f"Holm {sum(r['holm_below_005'] for r in mine):3d}  BH {sum(r['bh_below_005'] for r in mine):3d}")
assert not any(os.path.realpath(getattr(mod, "__file__", None) or "").startswith(TEST) for mod in list(sys.modules.values())), "opens nothing in test/"
with open(os.path.join(HERE, "posthoc_multiplicity.csv"), "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
print("wrote posthoc_multiplicity.csv")
