# The application layer

This folder turns the research model in this repository into things a person can run: a Python package
(`pdapp`), a command line, a small web API, and a one-file calculator that works in a browser with no server.
The model itself is not defined here. Everything in this folder reads the two files the research produced,
`model/transforms.csv` and `model/coefficients.csv`, and the tests prove that it reproduces the research
probabilities from them.

## Read this first

**This is a research demonstration, not credit advice.** In the paper's own out-of-time test (2020-2025) the
model's accuracy ratio was 0.654 (0.606 to 0.701), against 0.745 on left-out development rows; observed defaults
were 1.14 times the predicted number and the calibration slope was 0.793 (0.701 to 0.885). Re-estimating the
model on the later years restored almost none of the lost ranking (a gain of 0.003); re-estimation or
recalibration would correct the spread of the estimates, not the ranking.

The probability is the 12-month probability that a default event (bankruptcy, receivership, or assignment for
the benefit of creditors) follows the filing date of an annual report. The model was estimated on annual
reports that non-financial SEC registrants with total assets of at least 1 million US dollars filed from 2012
to 2018.

Every place where this code shows a probability shows the caveat with it: the command line, every API response
that carries a score, the calculator page (twice), and the written note. The wording lives in one file,
`pdapp/caveat.py`.

## Quick start

From the repository root, with Python 3.11 or later:

```bash
python3 -m venv .venv
. .venv/bin/activate
pip install -r app/requirements.txt
python -m pytest app/tests -q
```

The tests need no network, no API key and no settings. The JavaScript test also needs Node 18 or later, and is
skipped with a message when `node` is not installed.

Then, from inside `app/`:

```bash
cd app

# Score the line items of one annual report (made-up round numbers, in millions).
python -m pdapp score --items examples/items.json
python -m pdapp score --items examples/items.json --json

# A short written note about that score. Without an API key it is written by a fixed template.
python -m pdapp memo --items examples/items.json

# Fetch a registrant's latest annual report from the SEC and score it (needs SEC_CONTACT, see below).
python -m pdapp company --cik 320193

# Look for statements of distress in filing text (needs ANTHROPIC_API_KEY, see below).
python -m pdapp read-filing --file examples/filing_text.txt

# The web API and the calculator, on http://127.0.0.1:8000
python -m pdapp serve
```

The calculator needs none of this. Open `calculator/index.html` in a browser, or copy that one file to any
static host.

Line items are given by these names, all in one currency unit. Leave out (or set to `null`) whatever the
report does not give; the model then uses its value for a missing input.

| Name | Line item |
|---|---|
| `ta` | Total assets |
| `tl` | Total liabilities |
| `ca` | Current assets |
| `cl` | Current liabilities |
| `debt` | Borrowings (short-term plus long-term debt) |
| `oll` | Operating lease liabilities, total (empty is read as no leases) |
| `oll_cur` | Operating lease liabilities, current part |
| `ni` | Net income |
| `ni_prev` | Net income of the previous year |
| `ebit` | Operating profit |
| `da` | Depreciation and amortization |
| `intexp` | Interest expense |

The command line prints results on standard output and messages on standard error. Its exit codes are 0 for
success, 2 for input it cannot use (a bad argument, file, line item or registrant id), 3 for a missing setting,
4 when the SEC or the Anthropic API failed, and 1 for anything else. Add `-v` for debug logging.

### The web API

| Request | What it does | Without its setting |
|---|---|---|
| `POST /api/score` with `{"items": {...}}` | Scores the line items | needs none |
| `GET /api/company/{cik}` | Fetches the registrant from the SEC and scores it | 503, names `SEC_CONTACT` |
| `POST /api/read-filing` with `{"text": "..."}` | Finds statements of distress, each with a checked quote | 503, names `ANTHROPIC_API_KEY` |
| `POST /api/memo` with `{"items": {...}}` | Writes a note of 120 to 180 words about the score | 503, unless the body adds `"use_template": true` |
| `GET /healthz` | Says the server is up and which settings are present (never their values) | needs none |
| `GET /` | The calculator page | needs none |

Errors are JSON objects with a stable `error` code and a `message` written for a person. A request the server
cannot read gets a 422 that names the field and lists the names it accepts. A machine-readable description of
the API is at `/openapi.json`; the stock documentation pages are switched off because they load scripts from
a third-party host, and the calculator is the only page this server sends. The server logs one line per
request (method, path, status, time) and never the request body.

## Settings

All settings are environment variables. None has a default that contains a secret, and none is written to a
file by this code.

| Variable | Needed for | What it holds |
|---|---|---|
| `SEC_CONTACT` | `company`, `GET /api/company/{cik}` | Your contact e-mail address. The SEC asks automated clients to identify themselves, and this value is sent in the `User-Agent` header of each request to `data.sec.gov`. |
| `ANTHROPIC_API_KEY` | `read-filing`, the Claude-written note | An Anthropic API key. It is read from this variable only. |
| `PDAPP_CLAUDE_MODEL` | optional | The Claude model to call. The default is `claude-opus-5-5`, set in one constant in `pdapp/claude_client.py`. |
| `PDAPP_CLAUDE_FALLBACKS` | optional | Set to `off` to send plain requests. By default a request opts in to the API's server-side fallback, which re-runs a request on another model when the first one declines it. |
| `PDAPP_MODEL_DIR` | optional | A folder that holds `transforms.csv` and `coefficients.csv`, if not this repository's `model/`. |

## What is in this folder

| Path | What it does | Talks to |
|---|---|---|
| `pdapp/model.py` | Loads the two CSV files, computes the six ratios from line items, looks up each ratio's group and transform value, and returns the probability with every input's contribution. It imports none of the research scripts. | files only |
| `pdapp/edgar.py` | Fetches a registrant's facts from the SEC and picks the latest fiscal year as first reported, plus the previous year's net income, using the same rules as the research panel. It sets a timeout, retries a bounded number of times with growing waits, and keeps a gap between requests. | `data.sec.gov` |
| `pdapp/filing_reader.py` | Asks Claude what a piece of filing text says about five kinds of distress: going-concern doubt, a covenant breach, waiver or forbearance, a missed payment, a distressed exchange, and debt that matures within 12 months. Then it checks every quote in code. | Anthropic API |
| `pdapp/memo.py` | Asks Claude for a plain-English note of 120 to 180 words about one score, checks the note in code, and falls back to a fixed template. | Anthropic API |
| `pdapp/claude_client.py` | The one place that names the model, reads the key, sends a request, and turns the API's errors into messages a person can act on. | Anthropic API |
| `pdapp/cli.py` | The command line, `python -m pdapp`. | |
| `pdapp/server.py` | The web API (FastAPI) and the calculator page at `/`. | |
| `pdapp/caveat.py` | The caveat and the paper's test figures, in one place. | |
| `pdapp/errors.py` | The exception classes. Each message says what to do next. | |
| `calculator/index.html` | The static calculator: one file, no build step, nothing loaded except the fonts. Generated; do not edit by hand. | Google Fonts only |
| `tools/build_calculator.py` | Writes the calculator from the two CSV files, a template and the scoring script. | files only |
| `tools/calculator_core.js` | The calculator's arithmetic, its reading of typed numbers, and its two examples. The JavaScript test runs this code. | |
| `tools/build_fixture.py` | Builds the parity fixture from the research output (development rows only). | files only |
| `examples/` | A line-items file and a made-up filing text for the quick start. | |
| `tests/` | The tests and their two fixtures. | nothing |

### Three guards that are code, not prompts

**Quotes are checked.** The filing reader does not trust a quote because the model returned it. For each
finding, the code collapses runs of whitespace in both the quote and the text and requires the quote to be an
exact substring. A finding whose quote is not found, is shorter than 20 characters, or names an unknown
category is moved to a `rejected` list and sets no flag. The result reports how many findings were verified
and how many were rejected. The summaries are still the model's own words, and the output says so.

**Numbers are checked.** The note writer gives Claude a small table of figures, already rounded and written as
text. A draft is accepted only if every number in it appears in that table, it has 120 to 180 words, and it
contains the words "not credit advice". A rejected draft is sent back once with the reasons. If the second
draft fails too, or the API cannot be used, a fixed template writes the note from the same figures. The
template passes the same check and needs no key. Numbers spelled out as words are not checked.

**The calculator cannot send what you type.** The page carries a content security policy of
`default-src 'none'`, with exceptions only for its own inline code and the font stylesheet, so the browser
itself refuses any connection or form submission from the page. The server sends the same policy as a header.

### Rebuilding the calculator

```bash
python app/tools/build_calculator.py            # writes app/calculator/index.html, dated today
python app/tools/build_calculator.py --check    # exit code 1 if the page no longer matches the CSV files
```

Run it again whenever `model/transforms.csv`, `model/coefficients.csv`, the template or the scoring script
changes; a test fails if the page on disk is stale. The three links at the top of the page (the article, the
paper and this repository) are the constants `ARTICLE_URL`, `PAPER_URL` and `REPO_URL` at the top of
`tools/build_calculator.py`; change them there and rebuild. The builder refuses to write a page that
contains the two character sequences a Jekyll site would read as template markup.

## What each test proves

Run `python -m pytest app/tests -q` from the repository root: 204 tests, about three seconds. Every fixture
row is a development row (reports filed 2012 to 2018), no default flag is stored anywhere in this folder, and a
shared fixture fails any test that tries to open a network connection.

| Test file | Tests | What it proves |
|---|---|---|
| `test_model_parity.py` | 10 | On 300 development rows of the research output, drawn with a fixed seed so that rows with missing inputs, out-of-range ratios, lease figures and derived line items are all present, the package gives the research ratios and the research probability to within 1e-9, starting from the line items and also from the raw reported tags. When the fixture was built, all 28,093 development rows were compared the same way; the largest difference in probability was 3.5e-17. |
| `test_model_unit.py` | 34 | Group boundaries are right-closed, values beyond a table's ends take the end groups, a missing ratio takes the missing group, a zero or negative denominator makes a ratio missing, bad input is refused with a message that names it, and broken model files are reported clearly. A second, independent reading of the CSV files gives the same scores. |
| `test_calculator.py` | 18 | The JavaScript in the page that ships, run in Node, gives the research probability to within 1e-9 on the same 300 rows and agrees with Python input by input, including on exact group boundaries, empty input and zero denominators. A blank box is a missing figure; a decimal comma is refused, not guessed at. The page holds the current model data, is exactly what the builder writes, contains no template markup, states its generation date, labels every input, makes one outside request (the fonts), and carries the policy that blocks sending. |
| `test_edgar.py` | 34 | With a hand-written document in the shape of the SEC's API, the code picks the latest fiscal year as first reported, ignores amendments, restated comparatives, quarterly figures and other currencies, and takes the previous year's net income from the previous year's own report. The HTTP client sends the contact, refuses to run without one, does not retry a 404 or a 403, retries rate limits and server errors a bounded number of times with growing waits, and spaces its requests. No request leaves the machine. |
| `test_filing_reader.py` | 27 | With a stand-in for the Anthropic client: a verbatim quote is verified across line breaks; an invented, altered or trivial quote is rejected and sets no flag; the counts are right; the request has the documented shape and model id; refusals, cut-off replies, replies that are not JSON and every API error become clear messages; empty or oversized text is refused before any call; a missing key is a clear error. |
| `test_memo.py` | 29 | The number check finds every number that is not in the facts. A draft with an invented number is sent back once with the reason, and a second failure falls back to the template. The template passes the check on all 300 rows and at the extremes, and is used with no key, with no error. |
| `test_server.py` | 28 | Each endpoint returns the research probability and the caveat, invalid requests get a 422 that names the field, the two Claude endpoints and the SEC endpoint answer 503 with the name of the missing setting, upstream failures are 502, the calculator is served with its policy header, and request bodies stay out of the log. |
| `test_cli.py` | 24 | Each command prints what it should, `--json` output matches the package, each kind of failure has its exit code and a one-line message with no traceback, and `python -m pdapp` runs as a program. |

## Not verified

These have not been run, so treat them as untested until someone runs them.

- **Live calls to the Anthropic API.** The filing reader and the Claude-written note have only been run
  against a stand-in client. Not yet seen on the real API: that the model id `claude-opus-5-5` is accepted
  for the key in use, that the structured reply arrives in the requested shape, that the `effort` setting and
  the server-side fallback header are accepted (if the fallback is rejected, set `PDAPP_CLAUDE_FALLBACKS=off`),
  how long a full-length filing takes, and how often real drafts of the note pass the number check.
- **Live fetches from the SEC.** `company --cik` and `GET /api/company/{cik}` have only been run against a
  hand-written document. Real documents may hold shapes that the document does not, and the SEC's present
  rate limits and its treatment of the `User-Agent` header have not been observed.
- **The Dockerfile.** It has never been built or run.
- **The calculator in a real browser session with the fonts.** The page was opened once in a Chromium-based
  preview without network access, at 375 and 1,280 pixels wide: the examples, a blank box, a mistyped number
  and the Clear button behaved as intended and nothing overflowed. The web fonts did not load there, so the
  page has only been seen in its fallback fonts. It has not been opened in Safari or Firefox, and no screen
  reader has been used on it. The page's event wiring is checked by that one manual pass, not by a test; its
  arithmetic, number reading and examples are tested.
- **Python versions other than 3.13.** The tests ran on Python 3.13.5. The source files parse under 3.11, and
  nothing newer is used knowingly, but the tests have not been run there.
- **Rows outside the development period.** By design: the fixtures hold development rows only, so the parity
  tests say nothing about reports filed after 2018 beyond the fact that the arithmetic is the same.
- **Whether the filing reader finds what it should.** The tests prove that an unfounded quote cannot get
  through. They do not measure how often the model misses a statement that is there, or files one under the
  wrong heading.

## Choices worth knowing about

- The package reports each ratio as computed. The research cuts ratios off at the 1st and 99th percentiles of
  the development rows before the lookup; those cut-offs equal the ends of the lookup tables, so a ratio beyond
  them falls in the same end group either way and the probability is identical. `Model.cap_ratios` gives the
  cut-off values, and a test compares the tables' ends with `ratios/cut_offs.csv`.
- An empty lease figure is read as no leases, as in the research. Every other empty line item is a missing
  figure.
- Filing text longer than 400,000 characters is refused, not cut, so that a finding is never missed because
  the text was shortened silently. Send the liquidity and debt sections.
- The findings of the filing reader are not inputs to the model and do not change the probability.
- `GET /api/company/{cik}` scores registrants the research left out (financial firms, very small firms) if
  asked to; the response carries a note when total assets are under 1 million US dollars. The model was not
  built for them.
