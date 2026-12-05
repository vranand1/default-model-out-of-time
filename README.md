# How much of a default model's accuracy survives six years it never saw

## What is this?

This repository holds the code, the output files, the plan and the opening log behind the paper [`paper/paper.pdf`](paper/paper.pdf) (text: [`post/post.md`](post/post.md)). The paper's claim, in its own words:

> On six later years it never saw, the model's accuracy ratio is 0.65 (0.61 to 0.70), wholly below the 0.745 it scored on left-out rows of the years it was built on.

- **Paper:** [`paper/paper.pdf`](paper/paper.pdf)
- **Short account, with charts:** <https://vranand1.github.io/2026/12/05/default-model-three-data-traps.html>
- **Calculator** (the fitted model, run in your browser): <https://vranand1.github.io/pd-calculator/>
- **Application code** (scoring package, EDGAR fetch, command line, web service): [`app/`](app/README.md)

Everything is built from public SEC data: Form 8-K filings tagged Item 1.03 for the default events, and XBRL financial statement data for the annual reports.

## What exactly is the model?

The model takes six ratios from an annual report, replaces each by the value of the group it falls in, and passes the six values to a logit. The 12-month probability of a default event is

$$P = \frac{1}{1 + e^{-s}}, \qquad s = -4.955 + 0.542 w_1 + 0.669 w_2 + 0.448 w_3 + 0.449 w_4 + 0.169 w_5 + 0.261 w_6 .$$

Here $w_1$ to $w_6$ are the transforms of return on assets, leverage, EBITDA to borrowings, interest cover, working capital to assets and the change in net income. Each transform is the log-odds of the default rate in the input's group, less the log-odds of the average rate, after the group's rate is pulled towards the average by 200 prior rows.

- **The full specification** is Appendix C of the paper: the formula of each ratio, the limits of each group (Table C1), the value of each group (Table C2) and the counts behind them (Table C3).
- **The fitted values** are in `model/coefficients.csv` and `model/transforms.csv`.
- **The calculator page**, `app/calculator/index.html`, runs the same arithmetic.

## What comes next?

Appendix D of the paper (`notes/next_version.md`) sets out thirteen steps of further research. Each starts from a result or a limit of the paper, or from something the model lacks, and the appendix gives the order I will take them in. The first two are to re-estimate the model with smooth transforms and to add a separate calibration map, tested on a later window of reports.

## What do I need?

- Python 3.13.5.
- The packages below, pinned in `requirements.txt`, because a different version of a library can move a third decimal:
  - numpy 2.5.5;
  - pandas 3.1.1;
  - pyarrow 26.0.1, which reads and writes the parquet files;
  - statsmodels 0.15.0, for the logit and its clustered standard errors;
  - scipy 1.18.1, for two quantile functions;
  - matplotlib 3.11.2, for the figures.
- Only if you pull fresh data: a contact address for the SEC's servers, which ask every client to identify itself. Pass it in the environment variable `SEC_CONTACT` on the command line, for example `SEC_CONTACT="you@example.org" python pull_events.py`. It is never written in any file of this repository.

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
| Sample | `sample/build_sample.py` | Event list, panel | The sample, the waterfall, rows by year |
| Ratios | `ratios/build_ratios.py` | Sample | The ratios, the traps table (`ratios/traps.csv`), the lease table (`ratios/leases.csv`), the split |
| Model | `model/fit_model.py` | Ratios, development rows only | Coefficients, transforms (`model/transforms.csv`), scores |
| Test | `test/run_test.py` | Model, test rows; reads the flags only with `--open` | Results (`results.csv`), calibration, by year (`by_year.csv`), the opening log |
| Paper | `post/extra_numbers.py`, `post/check_post.py`, `paper/build_paper.py` | All of the above | Extra counts, the numbers audit, `paper.md` and `paper.html` |
| Figures | `figures/make_figures.py` | Panel, sample, ratio, model and test outputs, and the extra counts | The nine charts of the short account and the card shown with links to it. Five of the charts are also the paper's Appendix B |

To reproduce every table from the shipped event list and statement panel, without contacting the SEC:

```bash
(cd feasibility && python clean_events.py)
(cd sample && python build_sample.py)
(cd ratios && python build_ratios.py)
(cd model && python fit_model.py)
(cd post && python extra_numbers.py && python check_post.py)
(cd figures && python make_figures.py && python make_figures.py --paper)
(cd paper && python build_paper.py)
```

`check_post.py` traces every number in sections 1 to 8 of the paper (`post/post.md`) to an output file, a formula, a hand count or a setting, and stops if one cannot be traced. `build_paper.py` prints Appendix C from the fitted-value files. Appendices A and D are written by hand.

`build_paper.py` writes `paper/paper.md` and `paper/paper.html`. The PDF is that page printed by a browser. With Chrome on macOS:

```bash
(cd paper && "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" --headless=new --no-pdf-header-footer --virtual-time-budget=20000 --print-to-pdf=paper.pdf "file://$PWD/paper.html")
```

The test step is left out of that list on purpose. Its outputs (`test/results.csv`, `test/calibration.csv`, `test/by_year.csv`, `test/open_run.txt`) are the outputs of my one opening and are shipped. If you run `python run_test.py --open` yourself, the script recomputes them and adds a line to `test/opening_log.csv` (see "What will differ if I rerun?").

The labels of the candidate events cannot be remade by a script. Each label records one reading of a filing against the codebook (`feasibility/label_guide.md`), and a second reading would not return the same labels word for word. So this repository ships the label files (`feasibility/labels/`), and the Events step starts from them. The raw pull behind the statement panel (431 MB) is not shipped; `panel/pull_all_facts.py` remakes it, and `panel/build_panel.py` then rebuilds the panel.

## Which script makes which table?

| In the paper | Made by | File |
|---|---|---|
| Table 1, from candidate events to default events | `feasibility/clean_events.py` | `feasibility/count_clean.json` |
| Table 2, the sample waterfall | `sample/build_sample.py` | `sample/waterfall.csv` |
| Table 3, the model's coefficients | `model/fit_model.py` | `model/coefficients.csv` |
| Table 4, accuracy ratios on the test rows | `test/run_test.py` | `test/results.csv` |
| Table 5, the four differences | `test/run_test.py` | `test/results.csv` |
| Table 6, level and calibration | `test/run_test.py` | `test/results.csv` |
| Table 7, the test rows by observation year | `test/run_test.py` | `test/by_year.csv` |
| Table 8, calibration bands | `test/run_test.py` | `test/calibration.csv` |
| Counts in the text that no output file held, such as 6,690 of 54,810 | `post/extra_numbers.py` | `post/extra_numbers.csv` |
| Appendix A, the notes to Table 1 | written by hand | `notes/label_error.md` |
| Appendix B, Figures B1 to B5 | `figures/make_figures.py --paper` | `paper/figures/` |
| Appendix C, the model in full (Tables C1 to C3) | `paper/build_paper.py`, from the fitted values | `model/coefficients.csv`, `model/transforms.csv` |
| Appendix D, future research | written by hand | `notes/next_version.md` |

## What will differ if I rerun?

1. **The data.** Every number was computed from SEC data pulled on 19 November 2026 (the event list; the later filings of some candidate events were fetched on 20, 22 and 23 November) and 20 November 2026 (the statement panel). The SEC's data change, so a fresh pull gives different counts. The shipped statement panel, the pinned versions and seed 5 reproduce my numbers.
2. **The opening log.** A run with `--open` adds a line to `test/opening_log.csv`. The one opening by my test script is the line stamped 09:47 on 30 November 2026. Any later line is a rerun and is not the paper's result. One earlier run is not in the log: a reference version of the pipeline was run on the test rows on 28 November 2026, before the plan was fixed. "Method and code" in the paper describes it. The log holds three fingerprints: of the plan, of the four test functions, and of the whole script as it was run. The first two match the shipped `test/run_test.py`. The third (`0cbe1edeb12a`) does not, because comments and docstrings in the script were reworded for publication on 5 December 2026. No statement changed.
3. **The times and the tag.** My machine supplied two times: 09:37 on 30 November 2026, when the plan's file was last saved, and the log's 09:47. You have to take both on my word. `plan/plan_2026-11-30.md` is a transcript of that plan, and its first paragraph says what it leaves out. The paper points to the tagged commit `paper-v1`, so a later change to the code cannot change what the paper points at.

## May I reuse it?

Yes. The code is released under the MIT licence (`LICENSE`). The SEC data are public. The label files are released with the code. The eight typeface files in `figures/fonts/` (Fraunces, IBM Plex Sans and IBM Plex Mono), which the charts and the link card are set in, are the work of their own authors and are released under the SIL Open Font License; the licence texts are beside them.

## How do I read the comments in the scripts?

The work was done in six stages, and the scripts carry that vocabulary. "Act 1" to "Act 6" are the stages (events, sample, ratios, model, test, text). "Lesson section 5.7", "course chapter 2.4", "P4" and similar numbers refer to working notes that are not part of this repository. The marker `CORE` stands above the functions that hold the modelling choices and the test statistics, as distinct from the code that loads data and writes files. A "rehearsal" is a run of `test/run_test.py` without `--open`: every table is computed on development rows only, and its files carry the suffix `_rehearsal`. A message that a script prints is addressed to whoever runs it.

Comments, docstrings and usage lines were edited for publication on 5 December 2026, and the pull scripts were changed to read `SEC_CONTACT`. In `sample/build_sample.py`, `ratios/build_ratios.py`, `model/fit_model.py`, `test/run_test.py` and `feasibility/clean_events.py`, no statement differs from the version that produced the shipped outputs.

## What goes in, and what stays out

**In:**

- every script listed above;
- `requirements.txt`, with pinned versions;
- the statement panel file, and the smaller raw statement file the Events step reads (`feasibility/facts.jsonl`);
- the label files of the candidate events;
- the output files the paper cites, among them `test/results.csv`, `test/by_year.csv`, `model/transforms.csv` and `ratios/traps.csv`;
- the plan of 30 November 2026, as a transcript (`plan/plan_2026-11-30.md`);
- `test/opening_log.csv`;
- `notes/label_error.md`, the derivation of the 2.9% and the bound of 11.5%, `notes/size_band.md`, and `notes/next_version.md`, the future research;
- the paper (`paper/paper.pdf`), its text (`post/post.md`), `README.md` and `LICENSE`.
- eight typeface files for the charts and the link card, with their licence texts (`figures/fonts/`).

**Out:**

- my working notes and drafts;
- the original PDF of the plan (the transcript says what it leaves out);
- any file holding an e-mail address, including the contact address for the SEC;
- the intermediate tables (`sample/`, `ratios/` and `model/` parquet files), which the scripts rewrite;
- the 431 MB raw pull behind the statement panel;
- the list of the 74 audited labels with my reading of each. `post/numbers_audit.csv` names a file for that hand count, and that file is not here. The counts by stratum are in `notes/label_error.md`.

## What this is not

The model is a research artefact. It was built on SEC registrants, it failed its calibration-slope test (0.793 against a floor of 0.8), and the paper's section 7 lists nine limits. Do not use its output as a credit rating or as the basis of a lending or investment decision.
