# How much of a default model's accuracy survives six years it never saw

## What is this?

This repository holds the code, the output files, the analysis plan and the log of the holdout evaluation behind the paper [`paper/paper.pdf`](paper/paper.pdf). The paper's text is [`paper/paper.md`](paper/paper.md), which is assembled from [`post/post.md`](post/post.md). The paper's first finding, in its own words:

> On the six later years the model's accuracy ratio is 0.654, below 0.745, the accuracy ratio of its cross-validated scores on the years it was built on.

The model was fitted on annual reports filed in 2012–2018, the development firm-years, and scored in a planned holdout evaluation on those filed in 2020–2025, the holdout firm-years. The holdout accuracy ratio is 0.654, with a 95% interval of 0.606 to 0.701. The development accuracy ratio, cross-validated, is 0.745. The decline is 0.090, with a 95% interval of 0.028 to 0.153 for this fit over these years; an interval that also resamples years includes zero. Refitting the same specification on the later years raises the accuracy ratio by only 0.003. The paper marks the results that were planned before the holdout evaluation; every other result is post hoc.

- **Paper:** [`paper/paper.pdf`](paper/paper.pdf), 64 pages: the main text (Sections 1 to 9), the printed Appendix A, and the Internet Appendix (IA.A to IA.N). The paper as described here is at the tag `paper-v2.1`: the second edition, revised for readability on 6 December 2026, with every result unchanged. The second edition as first published is at the tag `paper-v2`, and the first edition at the tag `paper-v1`.
- **Replication notes:** [`docs/replication_notes.md`](docs/replication_notes.md), which name the program behind each analysis made after the holdout evaluation.
- **Short account, with charts:** <https://vranand1.github.io/2026/12/05/default-model-three-data-traps.html>
- **Calculator** (the fitted model, run in your browser): <https://vranand1.github.io/pd-calculator/>
- **Application code** (scoring package, EDGAR fetch, command line, web service): [`app/`](app/README.md)

Everything is built from public SEC data: Form 8-K filings tagged Item 1.03 for the default events, and XBRL financial statement data for the annual reports.

## What exactly is the model?

The model takes six ratios from an annual report, replaces each by the value of the group it falls in, and passes the six values to a logit. The 12-month probability of a default event is

$$P = \frac{1}{1 + e^{-s}}, \qquad s = -4.955 + 0.542 w_1 + 0.669 w_2 + 0.448 w_3 + 0.449 w_4 + 0.169 w_5 + 0.261 w_6 .$$

Here $w_1$ to $w_6$ are the transforms of return on assets, leverage, EBITDA to borrowings, interest cover, working capital to assets and the change in net income. Each transform is the log-odds of the default rate in the input's group, less the log-odds of the average rate, after the group's rate is pulled towards the average by 200 prior rows.

- **The full specification** is in Sections 3.3 and 4 and in Appendix A of the paper: the formula of each ratio (equation (3)), the transform (equations (4) and (5)), the logit (equation (6)), the definition of each line item (Table A1), the limits of each group (Table A2), the value of each group (Table A3), the counts behind them (Table A4) and the fitted score (equation (A1)).
- **The fitted values** are in `model/coefficients.csv` and `model/transforms.csv`.
- **The calculator page**, `app/calculator/index.html`, runs the same arithmetic.

## What comes next?

Section 9.1 of the paper names four directions of further research: tests over a longer history with an outcome list independent of SEC filings, a match of the default list to an independent bankruptcy source, a rebuilt model tested against other specifications, and a wider default event tested on a lender's own borrowers. Each would be tested under a plan fixed before a single run on unseen years. `notes/next_version.md` is a longer note on the same subject. It was written for an earlier edition, so it lists five directions and its section numbers are not those of the current paper. [`plan/next_version_2026-12-06.md`](plan/next_version_2026-12-06.md), dated 6 December 2026, fixes what the next version of the model may change, the rows it may use, the counts at which its test may be opened and how the results will be read.

## What do I need?

- Python 3.13.5.
- The packages below, pinned in `requirements.txt`, because a different version of a library can move a third decimal:
  - numpy 2.5.5;
  - pandas 3.1.1;
  - pyarrow 26.0.1, which reads and writes the parquet files;
  - statsmodels 0.15.0, for the logit and its clustered standard errors;
  - scipy 1.18.1, for the quantile functions;
  - matplotlib 3.11.2, for the figures.
- Only if you build the PDF of the paper: XeLaTeX with the STIX Two fonts (see "How do I build the paper?").
- Only if you pull fresh data: a contact address for the SEC's servers, which ask every client to identify itself. Pass it in the environment variable `SEC_CONTACT` on the command line, for example `SEC_CONTACT="you@example.com" python pull_events.py`. It is never written in any file of this repository.

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
```

## In what order do I run things?

Run the steps in this order. Each one reads the output of the step before it.

| Step | Scripts | Reads | Writes |
|---|---|---|---|
| Events | `feasibility/`: the pull scripts, `clean_events.py`, `count_usable.py` | SEC filings; the shipped label files of the candidate events | The event list (`events_clean.csv`) and its counts |
| Panel | `panel/`: `list_filers.py`, `pull_all_facts.py`, `build_panel.py`, `check_panel.py` | SEC financial-statement data | The statement panel (`panel/data/panel.parquet`, shipped) |
| Sample | `sample/build_sample.py` | Event list, panel | The sample under each of the two datings, the waterfall, rows by year |
| Ratios | `ratios/build_ratios.py` | Sample | The ratios, the traps table (`ratios/traps.csv`), the lease table (`ratios/leases.csv`), the split into development, 2019 and holdout firm-years |
| Model | `model/fit_model.py` | Ratios, development firm-years only | Coefficients, transforms (`model/transforms.csv`), scores |
| Holdout evaluation | `test/run_test.py` | Model, holdout firm-years; reads the holdout default flags only with `--open` | Results (`results.csv`), calibration bands, results by year (`by_year.csv`), the opening log. Shipped; not to be rerun with `--open` (see below) |
| Analyses | the scripts of `post/` other than those of the next three rows | The outputs above; some read the holdout default flags again (see below) | One `.csv` file for each script, of the same name, in `post/` |
| Figures of the paper | `post/fig_ref11.py`, then `post/fig1_serif.py`, `post/fig2_serif.py`, `post/fig3_serif.py` and `post/fig4_serif.py` | Model and ratio outputs, `test/calibration.csv` | The four figures, in `paper/figures/` |
| Audit of the numbers | `post/posthoc_multiplicity.py`, then `post/check_post.py` | The output files of every step | `post/posthoc_multiplicity.csv`, `post/numbers_audit.csv` |
| Paper | `paper/build_paper.py` | `post/post.md`, `notes/label_error.md`, the fitted values, the figures | `paper.md`, `paper.html`, `paper.tex`, `paper.pdf` |
| Charts of the short account | `figures/make_figures.py` | Panel, sample, ratio, model and holdout-evaluation outputs, and the extra counts | The nine charts of the short account and the card shown with links to it |

To rebuild the model from the shipped event list and statement panel, without contacting the SEC:

```bash
(cd feasibility && python clean_events.py)
(cd sample && python build_sample.py)
(cd ratios && python build_ratios.py)
(cd model && python fit_model.py)
```

The holdout-evaluation step is left out of that list on purpose. Its outputs (`test/results.csv`, `test/calibration.csv`, `test/by_year.csv`, `test/open_run.txt`) are the outputs of the one holdout evaluation and are shipped. The next section says why `python run_test.py --open` must not be run again.

Each analysis is one script of `post/`, run from that folder:

```bash
(cd post && python after_opening.py)        # any script of post/ is run the same way
```

The docstring at the top of each script says what it reads and what it writes; most also say which default flags the script reads and how long it takes. Run times range from seconds to about 40 minutes: `holdout_groups_lags_benchmarks.py` and `bayes_boot_dev.py` take about 40 minutes each, and `refit_subgroups.py` about half an hour on twelve cores. The analyses do not read each other's output files except in these places:

- `after_opening.py` runs before `nested_cv_dev_se.py`, which reads one standard error from `after_opening.csv`.
- `dev_refit_years.py` runs before `twoway_refit_dev.py`.
- `bayes_boot_dev.py` and `holdout_inperiod_stops_bootstrap.py` run before `python bayes_boot_dev.py --interval`, which is arithmetic on their saved variances.
- `registrant_age.py` dates each registrant's CIK from the filing lists in `recall/filings/`. Seven scripts load it: `populations_and_stops.py`, `missing_groups.py`, `covshift.py`, `cohort_overlap.py`, `reweight_within_cross.py`, `refit_subgroups.py` and `subgroups.py`. They, `recall_audit.py` and `holdout_posthoc_q_despac.py` need `fetch_recall.py` to have run first. `holdout_posthoc_q_despac_edgar.py` needs `fetch_despac.py` to have run first.
- `fig_ref11.py` writes `post/fig_reliability.csv`, which `fig2_serif.py` draws. It also writes earlier versions of `fig-reliability.png` and `fig-timeline.png`, so `fig2_serif.py` and `fig1_serif.py` run after it.
- `posthoc_multiplicity.py` reads the output files of the other analyses, so it runs after them.
- `check_post.py` runs last, and `paper/build_paper.py` after it.

`figures/make_figures.py` draws the charts of the short account. With `--paper` it writes five charts into `paper/figures/`, which were Figures 1 to 5 of the first edition. The paper no longer uses them, and one of them has the file name of the paper's Figure 4, `fig-by-year.png`. If you run `make_figures.py --paper`, run `post/fig3_serif.py` after it.

## What will a rerun reproduce, and what will it not?

A rerun of the scripts on the shipped statement panel and event list, with the pinned versions, recomputes the model and the output files of `post/`. Five things lie outside such a rerun.

1. **The holdout evaluation is not a step to rerun.** `test/run_test.py` is the test script. Run without `--open`, it is a rehearsal on development firm-years only. Run with `--open`, it reads the holdout default flags, rewrites the output files in `test/` and adds a line to `test/opening_log.csv`. That log has one line for each run with `--open`: its number, its time, and three digests, of the plan's settings, of the four test functions and of the whole script. It holds one line, stamped 09:47 on 30 November 2026, and that run is the holdout evaluation. Do not run `python run_test.py --open` to check the result. A second run would be a second reading of the holdout outcomes by the test script, it would add a second line to the log, and its output would not be the paper's result. To check the planned numbers, read the shipped files in `test/`; `post/check_post.py` traces the numbers of the paper to them. The test script read the holdout default flags once. That is not true of the project as a whole, as the next item and "What will differ if I rerun?" explain.
2. **Some scripts read the holdout default flags again, after the holdout evaluation.** They are `post/after_opening.py`, the scripts named `post/holdout_*.py` (except `holdout_posthoc_q_despac.py`, which stops before it reads any default flag), `post/held_bc.py`, `post/recall_audit.py`, `post/fig_cap.py` and `post/fig4_serif.py`. Their results are post hoc analyses, and the paper declares them as such: every result that the notes to the tables of Section 6 do not mark as planned is post hoc, and Table IA.G1 adjusts the post hoc intervals and tests for multiplicity. Rerunning one of these scripts repeats an analysis that the paper already reports; it is not a new test. The scripts of `post/` that work on development firm-years only, or on no default flag at all, say so in their docstrings, and Table R1 of the replication notes gives the firm-years that each analysis used. Other scripts read the saved output of the holdout evaluation as files: `post/check_post.py`, `post/extra_numbers.py`, `post/fig_ref11.py`, `post/devcheck.py` and `post/dev_first_fit_benchmarks_dispersion.py` read the tables in `test/`, and `post/extra_numbers.py` also totals the flag column of the whole sample to count its default firm-years.
3. **Two scripts contact SEC EDGAR, and their downloads are not in the repository.** `post/fetch_recall.py` writes the list of registrants that stop filing (`recall/stops.csv`, shipped) and saves the filing list of each in `recall/filings/` (226 MB, about 4,000 requests). `post/fetch_despac.py` saves the submissions file of every holdout registrant in `despac/submissions/` (306 MB, about 5,300 requests). Each stops unless a contact address is set in the environment variable `SEC_CONTACT`:

   ```bash
   (cd post && SEC_CONTACT="you@example.com" python fetch_recall.py)
   (cd post && SEC_CONTACT="you@example.com" python fetch_despac.py)
   ```

   Neither reads a default flag. The scripts that need these files are listed in the section above; among the main-text tables they are behind Table 2 and Table 10, whose CIK vintages and registrant ages are dated from `recall/filings/`. A fresh download holds the SEC's records as they stand on the day, so the numbers that rest on them can differ from the shipped ones. The pull scripts of `feasibility/` and `panel/` contact the SEC in the same way and are needed only for a fresh event list or statement panel.
4. **One large output file is not in the repository.** `post/bayes_boot_dev_draws.csv` (10 MB) holds the bootstrap draws behind the variances of `post/bayes_boot_dev.csv`. `post/bayes_boot_dev.py` rewrites it.
5. **The hand labels cannot be remade by a script.** Each label of a candidate event records one reading of a filing against the codebook (`feasibility/label_guide.md`), and a second reading would not return the same labels word for word. So this repository ships the label files (`feasibility/labels/`), and the Events step starts from them. The same holds for `recall/read_for_audit.csv`, which records the reading of the bankruptcy reports that the recall audit found unread. The raw pull behind the statement panel (431 MB) is not shipped; `panel/pull_all_facts.py` remakes it, and `panel/build_panel.py` then rebuilds the panel.

## How do I build the paper?

```bash
(cd post && python check_post.py)
(cd paper && python build_paper.py)
```

`check_post.py` reads `post/post.md` and the output files of every step. It looks for each number of the text, the Internet Appendix included, in an output file, a recorded formula, a recorded hand count or a list of settings, and it writes `post/numbers_audit.csv` with one line for each number. It does not read the reference lists or the figure captions. It also checks that the sentence quoted at the top of this page stands word for word in the Introduction, the length of each section, the numbering of the tables and figures, and words that must not reach a reader. It prints the checks that fail. It cannot see a number written as a word or a whole number below 20.

`build_paper.py` writes four files in `paper/`: `paper.md`, `paper.html`, `paper.tex` and `paper.pdf`. It numbers the sections and subsections of `post/post.md`, places the figures, prints Appendix A from `model/coefficients.csv` and `model/transforms.csv`, inserts `notes/label_error.md` as the notes of Internet Appendix IA.A, and builds Tables IA.D1 and IA.H1 from `post/dev_first_fit_benchmarks_dispersion.csv`. It stops if the text refers to a section that does not exist, if the Internet Appendix is not lettered in the order in which the main text first cites it, if an appendix table is never cited or if a reference is cited nowhere. Then it typesets `paper.tex` with XeLaTeX, which it runs twice in a temporary folder:

```bash
xelatex -interaction=nonstopmode -halt-on-error -output-directory=<temporary folder> paper.tex
```

You do not run that command yourself. If XeLaTeX fails, the script stops and prints the end of the LaTeX log; it also stops if a character is missing from the fonts. `paper.html` is the same text as a web page; it loads two libraries from a public content delivery network when a browser opens it. No step prints it to make the PDF.

To build the PDF you need, beside Python:

- XeLaTeX, from a TeX distribution such as TeX Live. The script uses the `xelatex` on your path, or `/Library/TeX/texbin/xelatex` if there is none.
- The STIX Two fonts, as files that XeLaTeX finds by name: `STIXTwoText-Regular.otf`, `STIXTwoText-Bold.otf`, `STIXTwoText-Italic.otf`, `STIXTwoText-BoldItalic.otf` and `STIXTwoMath-Regular.otf`.
- These LaTeX packages: `geometry`, `amsmath`, `fontspec`, `unicode-math`, `microtype`, `setspace`, `graphicx`, `booktabs`, `array`, `tabularx`, `xltabular`, `needspace`, `placeins`, `footmisc`, `titlesec`, `xurl` and `hyperref`.

The script itself imports only the Python standard library. The four figure scripts ask matplotlib for the typeface STIX Two Text and fall back to another serif typeface without it. Each writes a `.png` and a `.pdf`; the PDF of the paper sets the `.pdf` version.

## Which script makes which table?

The table below covers the main text, Appendix A and the parts of the Internet Appendix that were not made after the holdout evaluation. For every analysis made after the holdout evaluation, Table R1 of [`docs/replication_notes.md`](docs/replication_notes.md) gives the firm-years it used, the place where the paper reports it and the program that makes it; that list covers the rest of the Internet Appendix and is not repeated here. Every program it names is in `post/`, and each analysis script writes a `.csv` file of its own name there.

| In the paper | Made by | File |
|---|---|---|
| Table 1, from candidate events to default events | `feasibility/clean_events.py`; the candidate events never read are counted by `post/populations_and_stops.py` | `feasibility/count_clean.json`, `post/populations_and_stops.csv` |
| Table 2, summary statistics of the two periods | `post/populations_and_stops.py`, with `post/registrant_age.py` (needs `recall/filings/`) | `post/populations_and_stops.csv` |
| Table 3, Panel A: coefficients and clustered standard errors | `model/fit_model.py` | `model/coefficients.csv` |
| Table 3, Panel A: bootstrap standard errors (development firm-years only) | `post/se_diagnosis.py` | `post/se_diagnosis.csv` |
| Table 3, Panel B: fit statistics (development firm-years only) | `post/fit_stats.py` | `post/fit_stats.csv` |
| Table 4, accuracy ratios on the holdout firm-years (planned) | `test/run_test.py` | `test/results.csv` |
| Table 5, first four rows: the planned paired differences | `test/run_test.py` | `test/results.csv` |
| Table 5, last row: continuing minus new registrants (post hoc) | `post/holdout_groups_lags_benchmarks.py` | `post/holdout_groups_lags_benchmarks.csv` |
| Table 6, Panel A: the holdout shares (planned) | `test/run_test.py` | `test/open_run.txt` |
| Table 6, Panel A: their intervals, and the model minus Z″ (post hoc) | `post/holdout_posthoc_i_shares.py` | `post/holdout_posthoc_i_shares.csv` |
| Table 6, Panel B: the development shares and their intervals | `post/table8_dev.py` | `post/table8_dev.csv` |
| Table 7, calibration bands (planned); bands 1 to 4 one at a time are Table R3 of the replication notes | `test/run_test.py` | `test/calibration.csv` |
| Table 8, the holdout firm-years by observation year (planned) | `test/run_test.py` | `test/by_year.csv` |
| Table 8, the independence range (no default flag is read) | `post/table11_pb.py` | `post/table11_pb.csv` |
| Table 9, the decline, its decomposition and its intervals (post hoc) | `post/after_opening.py` (the conditional interval), `post/holdout_inperiod_stops_bootstrap.py` (the refits on the holdout years, and the holdout side of the unconditional interval), `post/held_bc.py` (the adjusted gain), `post/holdout_groups_lags_benchmarks.py` (the reweighted decline), `post/dev_refit_years.py` (the development side of the unconditional interval); `post/check_post.py` records the formulas that combine them | the `.csv` file of each script |
| Table 10, what the development years predict about the decline (development outcomes; holdout firm-years enter through their covariates only) | `post/covshift.py`, `post/cohort_overlap.py`, `post/refit_subgroups.py`, with `post/registrant_age.py` (needs `recall/filings/`) | `post/covshift.csv`, `post/cohort_overlap.csv`, `post/refit_subgroups.csv` |
| Table 11, declines of the model and the benchmarks | `post/dev_first_fit_benchmarks_dispersion.py` (development, re-estimated benchmarks), `post/zpp_dev.py` (development, published Z″), `post/holdout_groups_lags_benchmarks.py` (holdout, re-estimated benchmarks), `test/run_test.py` (holdout, published Z″ and the model); `post/check_post.py` records the subtractions | the `.csv` file of each script; `test/results.csv` |
| Figure 1, the two datings (a schematic; no file is read) | `post/fig1_serif.py` | `paper/figures/fig-timeline.png` and `.pdf` |
| Figure 2, cumulative accuracy profiles (post hoc; reads the holdout default flags) | `post/fig4_serif.py` | `paper/figures/fig-cap-serif.png` and `.pdf` |
| Figure 3, reliability of the predicted default rates | `post/fig_ref11.py` writes the band counts, `post/fig2_serif.py` draws them | `post/fig_reliability.csv`; `paper/figures/fig-reliability.png` and `.pdf` |
| Figure 4, default firm-years by observation year | `post/fig3_serif.py`, from the counts of Table 8, which are copied into the script | `paper/figures/fig-by-year.png` and `.pdf` |
| Appendix A: Tables A2 to A4 and equation (A1), the fitted model | `paper/build_paper.py`, from the fitted values | `model/coefficients.csv`, `model/transforms.csv` |
| Appendix A: Table A1, variable definitions, and Table A5, symbols | written by hand, in `paper/build_paper.py` | |
| Internet Appendix IA.A.1 to IA.A.3, the notes on the default events | written by hand | `notes/label_error.md` |
| Table IA.A1, the sample waterfall | `sample/build_sample.py` | `sample/waterfall.csv` |
| Table IA.A2, summary statistics of the six inputs | `post/extra_numbers.py` | `post/extra_numbers.csv` |
| Table IA.B1, the reading rules of the plan | written by hand, from the plan | `plan/plan_2026-11-30.md` |
| Table IA.F1, Panel A: the calibration summary on the holdout firm-years (planned) | `test/run_test.py` | `test/results.csv`, `test/open_run.txt` |
| Counts in the text that no other output file held, such as 6,690 of 54,810 | `post/extra_numbers.py` | `post/extra_numbers.csv` |
| Every other table of the Internet Appendix, and every other result of Section 7 | see Table R1 of the replication notes | `post/` |

Two names can mislead. The figure scripts are numbered as the figures once were: `fig4_serif.py` draws Figure 2, `fig2_serif.py` Figure 3 and `fig3_serif.py` Figure 4. And `post/robustness.py` holds two checks on development firm-years: a bootstrap of the whole pipeline, whose coefficient spreads the paper does not use, and a logit on the four ratios of Z″, which Table IA.H1 now takes from `post/dev_first_fit_benchmarks_dispersion.csv`. `check_post.py` still reads its output file.

## What will differ if I rerun?

1. **The data.** Every number was computed from SEC data pulled on 19 November 2026 (the event list; the later filings of some candidate events were fetched on 20, 22 and 23 November) and 20 November 2026 (the statement panel). The SEC's data change, so a fresh pull gives different counts. The shipped statement panel, the pinned versions and seed 5 reproduce my numbers, apart from the limits of the section "What will a rerun reproduce, and what will it not?".
2. **The opening log.** A run with `--open` adds a line to `test/opening_log.csv`. The holdout evaluation is the line stamped 09:47 on 30 November 2026. Any later line is a rerun and is not the paper's result. One earlier run is not in the log: an early version of the test pipeline ran on the holdout firm-years and read their default flags on 28 November 2026, two days before the plan was fixed. The Introduction of the paper, Internet Appendix IA.B.1 and section 2 of the replication notes describe it. The log holds three fingerprints: of the plan, of the four test functions, and of the whole script as it was run. The first two match the shipped `test/run_test.py`. The third (`0cbe1edeb12a`) does not, because comments and docstrings in the script were reworded for publication on 5 December 2026. No statement changed.
3. **The times and the tag.** My machine supplied two times: 09:37 on 30 November 2026, when the plan's file was last saved, and the log's 09:47. You have to take both on my word. `plan/plan_2026-11-30.md` is a transcript of that plan, and its first paragraph says what it leaves out. The paper points to the tagged commit `paper-v2`, so a later change to the code cannot change what the paper points at. The first edition of the paper points to the tag `paper-v1`.

## May I reuse it?

Yes. The code is released under the MIT licence (`LICENSE`). The SEC data are public. The label files are released with the code. The eight typeface files in `figures/fonts/` (Fraunces, IBM Plex Sans and IBM Plex Mono), which the charts of the short account and the link card are set in, are the work of their own authors and are released under the SIL Open Font License; the licence texts are beside them.

## How do I read the comments in the scripts?

The work was done in six stages, and the scripts carry that vocabulary. "Act 1" to "Act 6" are the stages (events, sample, ratios, model, test, text). "Lesson section 5.7", "course chapter 2.4", "P4" and similar numbers refer to working notes that are not part of this repository. The marker `CORE` stands above the functions that hold the modelling choices and the test statistics, as distinct from the code that loads data and writes files. A "rehearsal" is a run of `test/run_test.py` without `--open`: every table is computed on development rows only, and its files carry the suffix `_rehearsal`. A message that a script prints is addressed to whoever runs it.

The scripts and the output files were written before the paper settled its terms, and they keep the earlier words. This list gives the paper's term for each.

| In the scripts and output files | In the paper |
|---|---|
| rows; flagged rows | firm-years; default firm-years |
| test rows, test years | holdout firm-years, holdout years |
| the opening | the holdout evaluation |
| the gap | the year 2019, which is left out |
| left-out scores, left-out fits | cross-validated scores, cross-validated fits |
| the published fit, the frozen fit | the 2012–2018 fit |
| in-period fits | the refits on the holdout years |
| the fall | the decline in accuracy |
| the naive clock; the as-of clock | fiscal-year-end dating; filing-date dating |
| reported minus delivered; naive fit minus as-of fit | the dating bias; the fit effect |
| the benchmark; the lease step | Z″; the lease adjustment |
| registrants with, and with no, development row | continuing registrants; new registrants |

Many of the numbers of tables, sections and appendices in the scripts' docstrings and comments are those of earlier editions of the paper. The table of this page and Table R1 of the replication notes give the current ones. The replication notes say the same of the letters of Table IA.C1 that the scripts cite.

Comments, docstrings and usage lines were edited for publication on 5 December 2026, and the pull scripts were changed to read `SEC_CONTACT`. In `sample/build_sample.py`, `ratios/build_ratios.py`, `model/fit_model.py`, `test/run_test.py` and `feasibility/clean_events.py`, no statement differs from the version that produced the shipped outputs.

## What goes in, and what stays out

**In:**

- every script listed above, and every script of `post/`;
- `requirements.txt`, with pinned versions;
- the statement panel file, and the smaller raw statement file the Events step reads (`feasibility/facts.jsonl`);
- the label files of the candidate events;
- the output files the paper cites, among them `test/results.csv`, `test/by_year.csv`, `model/transforms.csv`, `ratios/traps.csv` and the `.csv` files of `post/`;
- the plan of 30 November 2026, as a transcript (`plan/plan_2026-11-30.md`);
- `test/opening_log.csv`;
- the replication notes (`docs/replication_notes.md`);
- the three small files of the recall audit (`recall/stops.csv`, `recall/read_for_audit.csv`, `recall/audited_stops.csv`);
- `notes/label_error.md`, the derivation of the 2.9% and the bound of 11.5%, `notes/size_band.md`, and `notes/next_version.md`, the earlier note on future research;
- the paper (`paper/paper.pdf`, `paper/paper.md`, `paper/paper.tex` and its figures), its text (`post/post.md`), `README.md` and `LICENSE`;
- eight typeface files for the charts of the short account and the link card, with their licence texts (`figures/fonts/`).

**Out:**

- my working notes and drafts;
- the original PDF of the plan (the transcript says what it leaves out);
- any file holding an e-mail address, including the contact address for the SEC;
- the intermediate tables (`sample/`, `ratios/` and `model/` parquet files), which the scripts rewrite;
- the 431 MB raw pull behind the statement panel;
- the files downloaded from SEC EDGAR for the post hoc analyses: `recall/filings/` (226 MB), which `post/fetch_recall.py` remakes, and `despac/submissions/` (306 MB), which `post/fetch_despac.py` remakes;
- `post/bayes_boot_dev_draws.csv` (10 MB), which `post/bayes_boot_dev.py` rewrites;
- `paper/paper.html`, which `paper/build_paper.py` rewrites;
- the list of the 74 audited labels with my reading of each. `post/numbers_audit.csv` names a file for that hand count, and that file is not here. The counts by stratum are in `notes/label_error.md`.

## What this is not

The model is a research artefact. It was built on SEC registrants, its accuracy ratio declined on the holdout firm-years, its calibration slope there is 0.793 (0.701 to 0.885), below the floor of 0.8 that the plan set, and Section 8 of the paper sets out its limitations. Do not use its output as a credit rating or as the basis of a lending or investment decision.
