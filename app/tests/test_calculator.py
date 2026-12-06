"""The static calculator: the page that ships, read as text and run in Node (no browser).

The first half reads ``calculator/index.html`` as it stands on disk. The second half runs ``tests/js_parity.mjs``,
which takes the scoring code and the model data out of that same file and scores the research rows with them.
"""
from __future__ import annotations

import datetime as dt
import html
import importlib.util
import json
import math
import re
import shutil
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

from pdapp.caveat import CAVEAT_DETAIL, DEFINITION
from pdapp.model import ITEM_NAMES, Model
from pdapp.server import CALCULATOR_CSP

from conftest import APP_DIR, TESTS_DIR

PAGE_PATH = APP_DIR / "calculator" / "index.html"
PRIVACY_LINE = ("Your numbers stay in your browser: the arithmetic runs on this page and nothing you type is sent "
                "anywhere.")
LIQUID_MARKERS = ("{" + "{", "{" + "%")           # written apart so that this file holds neither sequence
TOLERANCE = 1e-9


@pytest.fixture(scope="module")
def page() -> str:
    return PAGE_PATH.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def builder() -> ModuleType:
    """``tools/build_calculator.py``, loaded from its file (the tools folder is not a package)."""
    spec = importlib.util.spec_from_file_location("build_calculator", APP_DIR / "tools" / "build_calculator.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class Tags(HTMLParser):
    """Every start tag of a page with its attributes, and the text inside buttons and labels."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.tags: list[tuple[str, dict[str, str | None]]] = []
        self.text: dict[int, str] = {}
        self._open: list[int] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        self.tags.append((tag, dict(attrs)))
        if tag in ("button", "label"):
            self._open.append(len(self.tags) - 1)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("button", "label") and self._open:
            self._open.pop()

    def handle_data(self, data: str) -> None:
        for index in self._open:
            self.text[index] = self.text.get(index, "") + data

    def of(self, tag: str) -> list[dict[str, str | None]]:
        return [attrs for name, attrs in self.tags if name == tag]


@pytest.fixture(scope="module")
def tags(page: str) -> Tags:
    parser = Tags()
    parser.feed(page)
    return parser


# ---- the page as text --------------------------------------------------------------------------------------------
def test_page_holds_no_liquid_markup(page: str) -> None:
    """The page is copied into a Jekyll site, which would read either sequence as a template instruction."""
    for marker in LIQUID_MARKERS:
        assert marker not in page


def test_links_out_of_the_page(tags: Tags, builder: ModuleType) -> None:
    links = [builder.ARTICLE_URL, builder.PAPER_URL, builder.REPO_URL]
    hrefs = [a["href"] for a in tags.of("a")]
    site = "https://vranand1.github.io/"
    header = [site, site + "Financial%20Models/", site + "about/", site + "projects/"]
    assert hrefs == ["#calculator", *header, *links]                    # no other link leaves the page
    assert all(url.startswith("https://") for url in links)


def test_privacy_line_and_caveat(page: str) -> None:
    assert page.count(PRIVACY_LINE) == 1
    assert page.count("Research demonstration, not credit advice") >= 3   # page head, beside the result, first section
    assert page.count(html.escape(CAVEAT_DETAIL, quote=False)) == 1       # in the first closed section
    assert html.escape(DEFINITION, quote=False) in page
    for figure in ("2020\u20132025", "0.654 (0.606 to 0.701)", "0.745", "1.14", "0.793", "0.701 to 0.885", "not the ranking"):
        assert figure in CAVEAT_DETAIL
    assert "made-up round numbers, not real companies" in page


def test_generation_date_is_stated(page: str) -> None:
    match = re.search(r'Generated on <time datetime="(\d{4}-\d{2}-\d{2})">([^<]+)</time>', page)
    assert match, "the page does not say when it was generated"
    day = dt.date.fromisoformat(match.group(1))
    assert match.group(2) == f"{day.day} {day:%B %Y}"
    assert dt.date(2026, 1, 1) <= day <= dt.date.today()


def test_fonts_are_the_only_outside_request(page: str, tags: Tags) -> None:
    (link,) = tags.of("link")                                           # exactly one, and it is the font stylesheet
    assert link["rel"] == "stylesheet"
    assert link["href"].startswith("https://fonts.googleapis.com/css2?")
    for family in ("Fraunces:opsz,wght@9..144,400..700", "IBM+Plex+Sans:wght@400;500;600", "IBM+Plex+Mono:wght@400;500"):
        assert family in link["href"]
    hosts = set(re.findall(r"https?://([^/\"' ;)<]+)", page))
    linked = {re.match(r"https://([^/]+)", a["href"]).group(1) for a in tags.of("a") if a["href"].startswith("https://")}
    assert hosts - linked == {"fonts.googleapis.com", "fonts.gstatic.com"}   # the second only inside the policy
    assert linked == {"vranand1.github.io", "github.com"}               # links a reader may follow; the page requests neither
    assert not any("src" in attrs for _, attrs in tags.tags)            # no script, image or frame is loaded
    assert not {"img", "iframe", "object", "embed", "video", "audio", "source", "base"} & {name for name, _ in tags.tags}
    assert all(form.get("action") is None for form in tags.of("form"))
    for forbidden in ("fetch(", "XMLHttpRequest", "sendBeacon", "WebSocket", "EventSource", "import(", "@import",
                      "url(", "localStorage", "sessionStorage", "document.cookie", "window.open", "innerHTML",
                      "eval(", "new Function"):
        assert forbidden not in page, forbidden


def test_page_carries_the_policy_that_blocks_sending(tags: Tags) -> None:
    (policy,) = [m for m in tags.of("meta") if m.get("http-equiv") == "Content-Security-Policy"]
    assert policy["content"] == CALCULATOR_CSP                          # the same as the header the server sends
    assert "default-src 'none'" in CALCULATOR_CSP and "form-action 'none'" in CALCULATOR_CSP
    assert "connect-src" not in CALCULATOR_CSP                          # so connections fall under default-src 'none'


def test_paper_and_ink_style(page: str, tags: Tags) -> None:
    assert {"name": "color-scheme", "content": "only light"} in tags.of("meta")
    assert "html { color-scheme: only light;" in page and "prefers-color-scheme" not in page
    for token in ("--paper: #F6F2E9;", "--surface: #FCFAF5;", "--inset: #EEE8DA;", "--ink: #15171B;",
                  "--ink-2: #4D5259;", "--rule: rgba(21, 23, 27, 0.18);", "--action: #1D4ED8;",
                  "--attention: #8C5A0E;", "--positive: #1F7A4D;", "--negative: #B42318;",
                  "--serif: Fraunces, Georgia, 'Times New Roman', serif;",
                  "--sans: 'IBM Plex Sans', Helvetica, Arial, sans-serif;",
                  "--mono: 'IBM Plex Mono', ui-monospace, Menlo, monospace;"):
        assert token in page, token
    assert "gradient(" not in page
    assert "box-shadow: 2px 2px 0 var(--ink)" in page                   # the one hard shadow, on the primary button
    assert "tabular-nums" in page and "min-height: 44px" in page
    assert not re.search(r"border-radius:\s*(?:[5-9]|\d{2,})px", page)  # 4px at most


def test_inputs_are_labelled_and_reachable_by_keyboard(tags: Tags) -> None:
    (root,) = tags.of("html")
    assert root["lang"] == "en"
    assert {"name": "viewport", "content": "width=device-width, initial-scale=1"} in tags.of("meta")
    ids = [attrs["id"] for _, attrs in tags.tags if attrs.get("id")]
    assert len(ids) == len(set(ids))
    inputs = tags.of("input")
    assert [field["name"] for field in inputs] == list(ITEM_NAMES)      # one box per line item, in the model's order
    labels = {attrs["for"]: tags.text[index].strip() for index, (name, attrs) in enumerate(tags.tags)
              if name == "label"}
    for field in inputs:
        assert field["id"] == f"f-{field['name']}" and labels.get(field["id"]), field["name"]
        assert field["type"] == "text" and "required" not in field      # a blank box is allowed: it means missing
        assert set(field["aria-describedby"].split()) <= set(ids)
        assert "tabindex" not in field and "disabled" not in field
    every = [(attrs, tags.text.get(index, "").strip()) for index, (name, attrs) in enumerate(tags.tags)
             if name == "button"]
    rows_help = [attrs for attrs, _ in every if attrs.get("class") == "info" and attrs.get("aria-controls") == "h-bars"]
    assert len(rows_help) == 1 and rows_help[0]["aria-expanded"] == "false"   # how to read the six ratio rows
    sub_help = [attrs for attrs, _ in every if attrs.get("class") == "info" and attrs.get("aria-controls") == "h-sub"]
    assert len(sub_help) == 1 and sub_help[0]["aria-expanded"] == "false"     # the caveat on short screens
    info = [attrs for attrs, _ in every if attrs.get("class") == "info" and attrs.get("aria-controls") not in ("h-bars", "h-sub")]   # one definition button for each box
    assert [attrs["aria-controls"] for attrs in info] == [f"h-{name}" for name in ITEM_NAMES]
    assert all(attrs["tabindex"] == "-1" and attrs["aria-expanded"] == "false" for attrs in info)   # Tab goes box to box
    assert sum(attrs.get("class") == "more-cue" for attrs, _ in every) == 1   # "More below" in the message box
    buttons = [(attrs, text) for attrs, text in every if attrs.get("class") not in ("info", "strip", "more-cue")]
    assert sum(attrs.get("class") == "strip" for attrs, _ in every) == 1   # the phone's result strip
    units = [attrs.get("value") for attrs in tags.of("option")]
    assert units == ["$m", "$k", "$", ""] and len(tags.of("select")) == 1
    assert [text for _, text in buttons] == ["Steady manufacturer", "Stretched retailer", "Calculate", "Clear", "Show", "Show the checks"]   # on a short screen: the six rows, or the checks
    assert [attrs.get("data-example") for attrs, _ in buttons] == ["steady", "stretched", None, None, None, None]
    assert len(tags.of("h1")) == 1 and len(tags.of("main")) == 1
    assert any(attrs.get("aria-live") == "polite" for _, attrs in tags.tags)   # the result is announced
    assert all(int(attrs["tabindex"]) <= 0 for _, attrs in tags.tags if "tabindex" in attrs)   # no forced tab order


def test_dashboard_keeps_the_detail_closed(page: str, tags: Tags) -> None:
    sections = tags.of("details")
    assert len(sections) == 5 and not any("open" in attrs for attrs in sections)   # nothing is cut, nothing is open
    ids = [attrs.get("id") for _, attrs in tags.tags]
    assert ids.index("calculator") < ids.index("out-pct")               # the boxes come first for a keyboard
    assert "usher" in ids and "Enter a company's figures to get its default probability" in page


# ---- the page against its sources --------------------------------------------------------------------------------
def test_page_holds_this_model_and_the_current_scoring_code(page: str, builder: ModuleType, model: Model) -> None:
    assert builder.is_current(model, PAGE_PATH)
    assert builder.embedded_model(page) == json.loads(json.dumps(model.to_dict()))
    assert builder.embedded_core(page) == (APP_DIR / "tools" / "calculator_core.js").read_text(encoding="utf-8").strip()


def test_page_on_disk_is_exactly_what_the_builder_writes(page: str, builder: ModuleType, model: Model) -> None:
    """Nobody edited the page by hand, and building twice gives the same file."""
    stated = dt.date.fromisoformat(re.search(r'<time datetime="([\d-]+)">', page).group(1))
    assert builder.render(model, stated) == page


def test_builder_check_mode(builder: ModuleType, model: Model, tmp_path: Path) -> None:
    out = tmp_path / "index.html"
    assert builder.main(["--out", str(out), "--date", "2026-01-31"]) == 0
    text = out.read_text(encoding="utf-8")
    assert '<time datetime="2026-01-31">31 January 2026</time>' in text
    assert builder.main(["--out", str(out), "--check"]) == 0
    stale = text.replace(f'"constant":{model.constant!r}', '"constant":-1.0', 1)
    assert stale != text
    out.write_text(stale, encoding="utf-8")
    assert builder.main(["--out", str(out), "--check"]) == 1             # a page with other numbers is out of date
    assert builder.main(["--out", str(tmp_path / "absent.html"), "--check"]) == 1


def test_builder_refuses_to_write_liquid_markup(builder: ModuleType, model: Model, tmp_path: Path,
                                                monkeypatch: pytest.MonkeyPatch) -> None:
    template = tmp_path / "template.html"
    template.write_text(builder.TEMPLATE.read_text(encoding="utf-8").replace("<h1>", "<h1>" + LIQUID_MARKERS[0], 1),
                        encoding="utf-8")
    monkeypatch.setattr(builder, "TEMPLATE", template)
    with pytest.raises(SystemExit, match="Liquid"):
        builder.render(model, dt.date(2026, 1, 31))


# ---- the page's code, run in Node --------------------------------------------------------------------------------
NODE = shutil.which("node")


def run_node(*arguments: str) -> dict[str, Any]:
    if NODE is None:
        pytest.skip("node is not installed: the JavaScript parity test needs Node 18 or later")
    done = subprocess.run([NODE, str(TESTS_DIR / "js_parity.mjs"), *arguments], capture_output=True, text=True,
                          timeout=120, check=False)
    assert done.stdout, done.stderr
    document = json.loads(done.stdout)
    assert done.returncode == 0 and document["failures"] == [], document["failures"][:5]
    return document


@pytest.fixture(scope="module")
def js() -> dict[str, Any]:
    return run_node()


def test_javascript_reproduces_the_research_probabilities(js: dict[str, Any], parity_rows: list[dict[str, Any]]) -> None:
    assert js["n"] == len(parity_rows) == 300
    assert [row["id"] for row in js["rows"]] == [row["id"] for row in parity_rows]
    for got, want in zip(js["rows"], parity_rows):
        assert abs(got["pd"] - want["pd"]) <= TOLERANCE, want["id"]
        assert abs(got["log_odds"] - want["log_odds"]) <= TOLERANCE, want["id"]
        for name, ratio in want["raw_ratios"].items():
            if ratio is None:
                assert got["ratios"][name] is None, (want["id"], name)
            else:
                assert got["ratios"][name] == pytest.approx(ratio, rel=TOLERANCE, abs=TOLERANCE), (want["id"], name)
    assert max(js["worst"].values()) <= TOLERANCE


def test_javascript_and_python_agree_input_by_input(js: dict[str, Any], parity_rows: list[dict[str, Any]],
                                                    model: Model) -> None:
    for got, row in zip(js["rows"], parity_rows):
        result = model.score_items(row["items"])
        assert abs(got["pd"] - result.probability) <= 1e-12, row["id"]
        for part in result.inputs:
            assert got["groups"][part.name] == part.group, (row["id"], part.name)
            assert got["transform"][part.name] == part.transform, (row["id"], part.name)
            assert got["ratios"][part.name] == part.ratio, (row["id"], part.name)


def test_javascript_agrees_with_python_at_the_edges(tmp_path: Path, model: Model) -> None:
    """Cases the 300 rows cannot be relied on to hold: exact group boundaries, nothing typed, zero denominators."""
    cases: dict[str, dict[str, float | None]] = {
        "nothing typed": {},
        "every figure zero": {name: 0.0 for name in ITEM_NAMES},
        "leases larger than assets": {"ta": 100.0, "oll": 150.0, "tl": 80.0, "ni": 5.0, "ca": 10.0, "cl": 5.0},
        "no debt and no interest": {"ta": 100.0, "tl": 20.0, "debt": 0.0, "intexp": 0.0, "ebit": 12.0, "da": 3.0},
        "no debt and an operating loss": {"ta": 100.0, "debt": 0.0, "intexp": 0.0, "ebit": -12.0, "da": 3.0},
        "negative assets": {"ta": -100.0, "tl": 50.0, "ni": 5.0},
        "far below every range": {"ta": 1.0, "tl": 0.0, "ca": 0.0, "cl": 50.0, "ni": -50.0, "ni_prev": 50.0,
                                  "ebit": -50.0, "da": 0.0, "debt": 1.0, "intexp": 1.0},
        "far above every range": {"ta": 1.0, "tl": 50.0, "ca": 50.0, "cl": 0.0, "ni": 50.0, "ni_prev": -50.0,
                                  "ebit": 50.0, "da": 0.0, "debt": 0.0, "intexp": 0.0},
        "profit swings from zero": {"ta": 100.0, "ni": 0.0, "ni_prev": 0.0},
    }
    for cut in model.tables["roa"].cuts:                                 # return on assets exactly on a boundary
        cases[f"roa on the boundary {cut!r}"] = {"ta": 1.0, "ni": cut}
        cases[f"roa just above {cut!r}"] = {"ta": 1.0, "ni": math.nextafter(cut, math.inf)}
    rows = []
    for name, items in cases.items():
        result = model.score_items(items)
        rows.append({"id": name, "items": items, "raw_ratios": {p.name: p.ratio for p in result.inputs},
                     "log_odds": result.log_odds, "pd": result.probability})
    fixture = tmp_path / "edges.json"
    fixture.write_text(json.dumps({"rows": rows}), encoding="utf-8")

    document = run_node(str(PAGE_PATH), str(fixture))
    assert document["n"] == len(cases)
    for got, (name, items) in zip(document["rows"], cases.items()):
        result = model.score_items(items)
        assert got["groups"] == {p.name: p.group for p in result.inputs}, name
        assert got["pd"] == pytest.approx(result.probability, rel=1e-12), name
    by_name = {row["id"]: row for row in document["rows"]}
    assert set(by_name["nothing typed"]["groups"].values()) == {"missing"}   # a blank box is a missing figure
    assert by_name["no debt and no interest"]["ratios"]["int_cover"] == 1.0
    assert by_name["no debt and an operating loss"]["ratios"]["ebitda_debt"] == -1.0
    assert by_name["leases larger than assets"]["ratios"]["roa"] is None
    low, high = model.tables["roa"].cuts[0], math.nextafter(model.tables["roa"].cuts[0], math.inf)
    assert by_name[f"roa on the boundary {low!r}"]["groups"]["roa"] == "1"   # a boundary belongs to the lower group
    assert by_name[f"roa just above {low!r}"]["groups"]["roa"] == "2"
    assert high > low


def test_page_reads_typed_numbers_as_expected(js: dict[str, Any]) -> None:
    expected: dict[str, float | None | str] = {
        "": None, "   ": None,                                           # blank: a missing figure, and not an error
        "0": 0, "1250": 1250, "1250.5": 1250.5, ".5": 0.5, "5.": 5, "1,234.5": 1234.5, "1,234,567": 1234567,
        "$ 1 234": 1234, "-45": -45, "−45": -45, "+45": 45, "(45)": -45, "(1,000)": -1000, "(-45)": -45,
        "1e3": 1000,
        # refused, never guessed at: a decimal comma, letters, numbers too large to hold
        "1234,5": "refused", "1,23": "refused", "1.234,5": "refused", "12,3456": "refused", "abc": "refused",
        "12abc": "refused", "--5": "refused", "1e999": "refused", "NaN": "refused", "Infinity": "refused",
        "()": "refused",
    }
    got = {text: ("refused" if not reading["ok"] else reading["value"]) for text, reading in js["parsed"]}
    assert got == expected
    assert all(reading["value"] is None for _, reading in js["parsed"] if not reading["ok"])


def test_examples_are_round_made_up_figures_on_either_side_of_average(js: dict[str, Any], model: Model) -> None:
    assert set(js["examples"]) == {"steady", "stretched"}
    for name, example in js["examples"].items():
        assert set(example["items"]) == set(ITEM_NAMES)                  # every box is filled
        assert all(float(value).is_integer() for value in example["items"].values()), name
        result = model.score_items(example["items"])
        assert example["pd"] == pytest.approx(result.probability, rel=1e-12)
        assert result.missing_inputs == ()
    assert js["examples"]["steady"]["pd"] < model.base_rate < js["examples"]["stretched"]["pd"]
    on_disk = json.loads((APP_DIR / "examples" / "items.json").read_text(encoding="utf-8"))
    assert on_disk == js["examples"]["steady"]["items"]                  # the README's example is the page's first one
