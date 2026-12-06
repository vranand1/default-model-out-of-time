"""The web API through FastAPI's test client: right answers, clear refusals, and nothing sent to a real service."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Callable

import httpx
import pytest
from fastapi.testclient import TestClient

from pdapp.edgar import EdgarClient
from pdapp.filing_reader import MAX_TEXT_CHARS
from pdapp.memo import check_note, memo_facts
from pdapp.model import ITEM_NAMES, Model
from pdapp.server import CALCULATOR_CSP, create_app

from test_memo import STEADY, draft

CONTACT = "unit-test contact"          # a stand-in: no real address is written anywhere in this repository
FILING = ("Our recurring losses raise substantial doubt about our ability to continue as a going concern.\n"
          "We were in compliance with all financial covenants at year end.")
QUOTE = "raise substantial doubt about our ability to continue as a going concern"


def sec(handler: Callable[[httpx.Request], httpx.Response]) -> EdgarClient:
    """An SEC client whose requests are answered by ``handler`` and whose waits take no time."""
    now = [0.0]

    def sleep(seconds: float) -> None:
        now[0] += seconds

    return EdgarClient(CONTACT, transport=httpx.MockTransport(handler), sleep=sleep, clock=lambda: now[0])


def app_client(model: Model, **options: Any) -> TestClient:
    return TestClient(create_app(model=model, **options))


@pytest.fixture()
def api(model: Model) -> TestClient:
    """The application with no SEC contact and no API key: the state of a fresh checkout."""
    return app_client(model)


# ---- health ------------------------------------------------------------------------------------------------------
def test_healthz_reports_settings_without_their_values(api: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    body = api.get("/healthz").json()
    assert body["status"] == "ok" and body["claude_model"] == "claude-opus-5-5"
    assert body["model_inputs"] == ["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
    assert body["claude_configured"] is False and body["sec_contact_configured"] is False
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-placeholder-not-a-key")
    monkeypatch.setenv("SEC_CONTACT", CONTACT)
    response = api.get("/healthz")
    assert response.json()["claude_configured"] is True and response.json()["sec_contact_configured"] is True
    assert "test-placeholder" not in response.text and CONTACT not in response.text


# ---- POST /api/score ---------------------------------------------------------------------------------------------
def test_score_matches_the_research_probability(api: TestClient, parity_rows: list[dict[str, Any]]) -> None:
    for row in parity_rows[::15]:
        response = api.post("/api/score", json={"items": row["items"]})
        assert response.status_code == 200, response.text
        score = response.json()["score"]
        assert abs(score["probability"] - row["pd"]) <= 1e-9, row["id"]
        assert abs(score["log_odds"] - row["log_odds"]) <= 1e-9, row["id"]
        assert [part["name"] for part in score["inputs"]] == list(row["ratios"])


def test_every_probability_comes_with_the_caveat(api: TestClient) -> None:
    body = api.post("/api/score", json={"items": STEADY}).json()
    assert body["caveat"].startswith("Research demonstration, not credit advice.")
    for figure in ("0.654", "0.606 to 0.701", "0.745", "1.14", "0.793", "not the ranking"):
        assert figure in body["caveat"]
    assert "bankruptcy" in body["definition"]
    score = body["score"]
    assert score["probability_pct"] == pytest.approx(100 * score["probability"])
    assert score["per_1000"] == pytest.approx(1000 * score["probability"])
    assert set(score["inputs"][0]) >= {"ratio", "group", "transform", "coefficient", "contribution"}


def test_missing_items_are_scored_as_missing(api: TestClient, model: Model) -> None:
    body = api.post("/api/score", json={"items": {"ta": 1000, "tl": 600, "ni": None}}).json()
    assert body["score"]["missing_inputs"] == ["roa", "ebitda_debt", "int_cover", "wc_ta", "ni_change"]
    assert body["score"]["probability"] == model.score_items({"ta": 1000, "tl": 600}).probability
    assert api.post("/api/score", json={"items": {}}).json()["score"]["missing_inputs"] == list(model.inputs)


@pytest.mark.parametrize("content, words", [
    ('{"items": {"ta": 1000, "revenue": 5}}', "items.revenue: unknown field"),
    ('{"items": {"ta": "1000"}}', "items.ta: must be a number, or null when the report gives no figure"),
    ('{"items": {"ta": true}}', "items.ta: must be a number"),
    ('{"items": {"ta": 1e999}}', "items.ta: must be a finite number"),
    ('{"items": [1, 2]}', "items: "),
    ('{}', "items: Field required"),
    ('{"items": {}, "note": "x"}', "note: unknown field"),
    ('{"items": {"ta": 1000,', "body: not valid JSON (at character 22)"),
])
def test_invalid_score_requests_get_a_clear_422(api: TestClient, content: str, words: str) -> None:
    response = api.post("/api/score", content=content, headers={"Content-Type": "application/json"})
    assert response.status_code == 422, response.text
    body = response.json()
    assert body["error"] == "invalid_request" and words in body["message"]
    assert body["allowed_items"] == list(ITEM_NAMES)                      # the answer says what would be accepted
    assert body["details"] and set(body["details"][0]) == {"field", "problem"}


def test_items_sent_without_their_wrapper_get_a_hint(api: TestClient) -> None:
    response = api.post("/api/score", json={"ta": 1000, "tl": 600})
    assert response.status_code == 422
    assert 'Send the line items inside an object named "items"' in response.json()["message"]


# ---- GET /api/company/{cik} --------------------------------------------------------------------------------------
def test_company_is_fetched_and_scored(model: Model, companyfacts: dict[str, Any]) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=companyfacts)

    with app_client(model, edgar_client=sec(handler)) as api:
        response = api.get("/api/company/9999999")
    assert response.status_code == 200, response.text
    body = response.json()
    assert str(seen[0].url) == "https://data.sec.gov/api/xbrl/companyfacts/CIK0009999999.json"
    assert CONTACT in seen[0].headers["User-Agent"]
    company = body["company"]
    assert (company["cik"], company["period_end"], company["form"]) == ("0009999999", "2024-12-31", "10-K")
    assert company["items"]["ta"] == 5_000_000_000 and company["items"]["ni_prev"] == 180_000_000
    assert body["score"]["probability"] == model.score_items(company["items"]).probability
    assert "not credit advice" in body["caveat"]


def test_company_errors(model: Model, companyfacts: dict[str, Any]) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if "CIK0000000404" in str(request.url):
            return httpx.Response(404)
        if "CIK0000000500" in str(request.url):
            return httpx.Response(500)
        if "CIK0000000403" in str(request.url):
            return httpx.Response(403)
        return httpx.Response(200, json={"cik": 7, "entityName": "No Reports Inc", "facts": {}})

    with app_client(model, edgar_client=sec(handler)) as api:
        cases = {"404": (404, "company_not_found", "no machine-readable facts"),
                 "500": (502, "sec_unavailable", "after 4 attempts"),
                 "403": (502, "sec_unavailable", "SEC_CONTACT"),
                 "7": (404, "no_annual_report", "no annual report"),
                 "abc": (400, "invalid_cik", "for example 320193"),
                 "12345678901": (400, "invalid_cik", "1 to 10 digits")}
        for cik, (status, code, words) in cases.items():
            response = api.get(f"/api/company/{cik}")
            assert (response.status_code, response.json()["error"]) == (status, code), cik
            assert words in response.json()["message"], cik


def test_company_without_a_contact_is_a_503_that_says_what_to_set(api: TestClient) -> None:
    response = api.get("/api/company/320193")
    assert response.status_code == 503
    assert response.json()["error"] == "not_configured" and "SEC_CONTACT" in response.json()["message"]
    assert api.get("/api/company/not-a-number").status_code == 400       # a bad id is refused before that


# ---- POST /api/read-filing ---------------------------------------------------------------------------------------
def test_read_filing_without_a_key_is_a_503(api: TestClient) -> None:
    response = api.post("/api/read-filing", json={"text": FILING})
    assert response.status_code == 503
    assert response.json()["error"] == "not_configured" and "ANTHROPIC_API_KEY" in response.json()["message"]


def test_read_filing_returns_verified_and_rejected_counts(model: Model, fake_claude: Any) -> None:
    fake = fake_claude([json.dumps({"findings": [
        {"category": "going_concern", "summary": "Management doubts the company can continue.", "quote": QUOTE},
        {"category": "covenant", "summary": "A covenant was breached.",
         "quote": "We were not in compliance with the leverage covenant at year end."}]})])
    api = app_client(model, claude_client_factory=lambda: fake)
    response = api.post("/api/read-filing", json={"text": FILING})
    assert response.status_code == 200, response.text
    reading = response.json()["reading"]
    assert (reading["verified_count"], reading["rejected_count"]) == (1, 1)
    assert reading["findings"][0]["quote"] == QUOTE and reading["flags"]["going_concern"] is True
    assert reading["flags"]["covenant"] is False                         # its quote is not in the text
    assert reading["rejected"][0]["rejection_reason"] == "the quote is not in the text"
    assert "not part of the model's probability" in response.json()["note"]
    assert fake.calls[0]["messages"][0]["content"] == f"<filing_text>\n{FILING}\n</filing_text>"


def test_read_filing_refuses_empty_and_oversized_text(model: Model, fake_claude: Any) -> None:
    fake = fake_claude([])
    api = app_client(model, claude_client_factory=lambda: fake)
    empty = api.post("/api/read-filing", json={"text": "  \n "})
    assert empty.status_code == 422 and "must not be empty" in empty.json()["message"]
    big = api.post("/api/read-filing", json={"text": "x" * (MAX_TEXT_CHARS + 1)})
    assert big.status_code == 413 and big.json()["error"] == "text_too_long"
    assert "400,001 characters" in big.json()["message"]
    missing = api.post("/api/read-filing", json={})
    assert missing.status_code == 422 and "text: Field required" in missing.json()["message"]
    assert fake.calls == []                                              # nothing reached the API


def test_read_filing_when_the_api_fails_is_a_502(model: Model, fake_claude: Any) -> None:
    api = app_client(model, claude_client_factory=lambda: fake_claude([{"text": None, "stop_reason": "refusal"}]))
    response = api.post("/api/read-filing", json={"text": FILING})
    assert response.status_code == 502 and response.json()["error"] == "claude_unavailable"


# ---- POST /api/memo ----------------------------------------------------------------------------------------------
def test_memo_without_a_key_is_a_503_unless_the_template_is_asked_for(api: TestClient, model: Model) -> None:
    refused = api.post("/api/memo", json={"items": STEADY})
    assert refused.status_code == 503 and "ANTHROPIC_API_KEY" in refused.json()["message"]
    response = api.post("/api/memo", json={"items": STEADY, "use_template": True})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["memo"]["source"] == "template" and 120 <= body["memo"]["word_count"] <= 180
    assert check_note(body["memo"]["text"], memo_facts(model.score_items(STEADY), model)) == []
    assert body["score"]["probability"] == model.score_items(STEADY).probability
    assert "not credit advice" in body["caveat"] and "not credit advice" in body["memo"]["text"]


def test_memo_written_by_the_api_and_guarded(model: Model, fake_claude: Any) -> None:
    facts = memo_facts(model.score_items(STEADY), model)
    good = draft(facts)
    api = app_client(model, claude_client_factory=lambda: fake_claude([good]))
    body = api.post("/api/memo", json={"items": STEADY}).json()
    assert (body["memo"]["source"], body["memo"]["text"], body["memo"]["attempts"]) == ("claude", good, 1)

    bad = draft(facts, extra=" About 35 such companies fail each year.")
    api = app_client(model, claude_client_factory=lambda: fake_claude([bad, bad]))
    body = api.post("/api/memo", json={"items": STEADY}).json()
    assert (body["memo"]["source"], body["memo"]["attempts"]) == ("template", 2)
    assert "35 such companies" not in body["memo"]["text"]
    assert body["memo"]["problems"][0] == "draft 1 rejected: numbers that are not in the facts: 35"


def test_memo_validates_its_items(api: TestClient) -> None:
    response = api.post("/api/memo", json={"items": {"sales": 1}, "use_template": True})
    assert response.status_code == 422 and "items.sales: unknown field" in response.json()["message"]


# ---- the page and everything else --------------------------------------------------------------------------------
def test_calculator_page_is_served_with_a_policy_that_blocks_sending(api: TestClient) -> None:
    response = api.get("/")
    assert response.status_code == 200 and response.headers["content-type"].startswith("text/html")
    assert response.headers["Content-Security-Policy"] == CALCULATOR_CSP
    assert "connect-src" not in CALCULATOR_CSP and "default-src 'none'" in CALCULATOR_CSP
    assert 'id="pd-model"' in response.text and "not credit advice" in response.text


def test_missing_calculator_page_says_how_to_build_it(model: Model, tmp_path: Path) -> None:
    response = app_client(model, calculator_path=tmp_path / "absent.html").get("/")
    assert response.status_code == 404
    assert response.json()["error"] == "calculator_missing" and "build_calculator.py" in response.json()["message"]


def test_unknown_routes_and_methods_answer_in_json(api: TestClient) -> None:
    missing = api.get("/api/nothing")
    assert missing.status_code == 404 and missing.json()["error"] == "not_found"
    wrong = api.get("/api/score")
    assert wrong.status_code == 405 and wrong.json()["error"] == "method_not_allowed"


def test_requests_are_logged_without_their_bodies(api: TestClient, caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.INFO, logger="pdapp.server"):
        api.post("/api/score", json={"items": {"ta": 123456789, "tl": 600}})
        api.get("/api/company/320193")
    lines = [record.getMessage() for record in caplog.records if record.name == "pdapp.server"]
    assert any(line.startswith("POST /api/score -> 200 in ") for line in lines)
    assert any(line.startswith("GET /api/company/320193 -> 503 in ") for line in lines)
    assert any("MissingSecContactError" in line for line in lines)       # the reason for a refusal is logged
    assert "123456789" not in caplog.text                                # what was sent is not


def test_api_documents_itself_with_the_caveat(api: TestClient) -> None:
    schema = api.get("/openapi.json").json()
    assert "not credit advice" in schema["info"]["description"]
    assert {"/api/score", "/api/company/{cik}", "/api/read-filing", "/api/memo", "/healthz"} <= set(schema["paths"])
    # the calculator is the only page the server sends: the stock documentation pages, which load third-party
    # scripts, are off
    assert api.get("/docs").status_code == 404 and api.get("/redoc").status_code == 404
