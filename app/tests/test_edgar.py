"""The SEC module, without the network.

Part one reads a hand-written companyfacts document (fixtures/companyfacts_synthetic.json) and checks the panel
rules: annual-report forms only, the first report for each balance-sheet date, full-year income figures, and the
previous fiscal year. Part two drives the HTTP client through a mock transport: the contact header, the retries,
the waits and the error messages.
"""
from __future__ import annotations

import copy
import datetime as dt
import json
from typing import Any, Callable

import httpx
import pytest

from pdapp.edgar import (EdgarClient, company_items, fetch_company, fiscal_years, items_from_tags, normalise_cik,
                         sec_contact)
from pdapp.errors import (CompanyNotFoundError, EdgarDataError, EdgarUnavailableError, InvalidCikError,
                          MissingSecContactError, NoAnnualReportError)
from pdapp.model import Model, ratios_from_items

CIK = "0009999999"
URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"
CONTACT = "unit-test contact"          # a stand-in: no real address is written anywhere in this repository


# ---- part one: from the document to line items ---------------------------------------------------------------------
def test_one_row_per_fiscal_year_as_first_reported(companyfacts: dict[str, Any]) -> None:
    years = fiscal_years(companyfacts)
    assert [y.period_end for y in years] == [dt.date(2022, 12, 31), dt.date(2023, 12, 31), dt.date(2024, 12, 31)]
    by_end = {y.period_end.year: y for y in years}
    # fiscal 2021 has only a report filed 546 days late: no row. Its comparative in the 2022 report does not count.
    assert 2021 not in by_end
    # fiscal 2023: the 10-K of February wins over the 10-K/A of May and over the comparatives in the 2024 report
    assert by_end[2023].accn == "0009999999-24-000012" and by_end[2023].form == "10-K"
    assert by_end[2023].tags["Assets"] == 4_500_000_000
    assert by_end[2023].tags["NetIncomeLoss"] == 180_000_000
    assert by_end[2023].lag_days == 53 and by_end[2023].flow_days == 364        # end minus start, as the panel counts
    # fiscal 2024: the comparative for 2023 in the same filing is not read as the 2024 figure
    assert by_end[2024].tags["AssetsCurrent"] == 1_900_000_000
    assert by_end[2024].tags["NetIncomeLoss"] == 210_000_000            # the quarter of 55 million is ignored


def test_latest_fiscal_year_items_and_previous_net_income(companyfacts: dict[str, Any]) -> None:
    company = company_items(companyfacts)
    assert company.cik == CIK
    assert company.name is not None and company.name.startswith("Example Widgets Corp")
    assert (company.period_end, company.filed) == (dt.date(2024, 12, 31), dt.date(2025, 2, 25))
    assert (company.form, company.accn) == ("10-K", "0009999999-25-000011")
    assert company.previous_period_end == dt.date(2023, 12, 31)
    assert dict(company.items) == {
        "ta": 5_000_000_000.0,
        "tl": 3_200_000_000.0,         # derived: liabilities-and-equity 5,000 less total equity 1,800 (not parent 1,700)
        "ca": 1_900_000_000.0,
        "cl": 1_200_000_000.0,
        "debt": 1_550_000_000.0,       # non-current 1,400 + current maturities 100 + short-term borrowings 50
        "oll": 300_000_000.0,          # non-current 240 + current 60
        "oll_cur": 60_000_000.0,
        "ni": 210_000_000.0,
        "ni_prev": 180_000_000.0,      # as fiscal 2023's first report stated it, not the 185 restated a year later
        "ebit": 400_000_000.0,
        "da": 150_000_000.0,           # second synonym tag
        "intexp": 90_000_000.0,        # second synonym tag
    }
    assert any("derived" in note for note in company.notes)
    json.dumps(company.to_dict())      # serialisable


def test_ratios_and_score_of_the_synthetic_company(companyfacts: dict[str, Any], model: Model) -> None:
    ratios = ratios_from_items(company_items(companyfacts).items)
    assert ratios == pytest.approx({
        "roa": 210 / 4700,                     # leases (300) taken out of assets
        "leverage_xl": 2900 / 4700,
        "ebitda_debt": 550 / (1550 + 550),
        "int_cover": 400 / (90 + 400),
        "wc_ta": (1900 - (1200 - 60)) / 4700,
        "ni_change": 30 / 390,
    }, rel=1e-12)
    result = model.score(ratios)
    assert 0 < result.probability < 0.01 and not result.missing_inputs


def test_no_previous_year_when_the_gap_is_not_about_a_year(companyfacts: dict[str, Any]) -> None:
    for tag in companyfacts["facts"]["us-gaap"].values():          # remove fiscal 2023's own filings
        tag["units"]["USD"] = [f for f in tag["units"]["USD"]
                               if f["accn"] not in ("0009999999-24-000012", "0009999999-24-000030")]
    company = company_items(companyfacts)
    assert company.period_end == dt.date(2024, 12, 31)
    assert company.previous_period_end is None and company.items["ni_prev"] is None      # 2022 is 731 days back
    assert any("previous fiscal year" in note for note in company.notes)


def test_transition_period_has_no_full_year_income(companyfacts: dict[str, Any]) -> None:
    gaap = companyfacts["facts"]["us-gaap"]
    for name in ("NetIncomeLoss", "OperatingIncomeLoss", "DepreciationAndAmortization", "InterestAndDebtExpense"):
        for fact in gaap[name]["units"]["USD"]:
            if fact["end"] == "2024-12-31" and fact["start"] == "2024-01-01":
                fact["start"] = "2024-07-01"                       # a six-month period
    company = company_items(companyfacts)
    assert company.items["ni"] is None and company.items["ebit"] is None
    assert company.items["ta"] == 5_000_000_000.0
    assert any("full-year" in note for note in company.notes)


def test_registrant_without_an_annual_report(companyfacts: dict[str, Any]) -> None:
    for tag in companyfacts["facts"]["us-gaap"].values():
        for fact in tag["units"]["USD"]:
            fact["form"] = "20-F"
    assert fiscal_years(companyfacts) == []
    with pytest.raises(NoAnnualReportError, match="20-F"):
        company_items(companyfacts)
    with pytest.raises(NoAnnualReportError):
        company_items({"cik": 9999999, "entityName": "Empty", "facts": {}})


def test_document_of_the_wrong_shape() -> None:
    with pytest.raises(EdgarDataError):
        fiscal_years(["not", "an", "object"])        # type: ignore[arg-type]
    with pytest.raises(EdgarDataError):
        fiscal_years({"facts": {"us-gaap": {"Assets": "oops"}}})


def test_items_from_tags_rules() -> None:
    # a reported zero for liabilities against a derived figure above 1% of assets is a wrong tag: use the derived one
    tags = {"Assets": 1000.0, "Liabilities": 0.0, "LiabilitiesAndStockholdersEquity": 1000.0, "StockholdersEquity": 400.0}
    assert items_from_tags(tags)["tl"] == 600.0
    # ... but a true zero stays zero
    assert items_from_tags({"Assets": 1000.0, "Liabilities": 0.0, "LiabilitiesAndStockholdersEquity": 1000.0,
                            "StockholdersEquity": 1000.0})["tl"] == 0.0
    # operating profit: the tag, else pre-tax income plus interest expense
    pretax = "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest"
    assert items_from_tags({pretax: 70.0, "InterestExpense": 30.0})["ebit"] == 100.0
    assert items_from_tags({pretax: 70.0})["ebit"] is None
    assert items_from_tags({"OperatingIncomeLoss": 55.0, pretax: 70.0, "InterestExpense": 30.0})["ebit"] == 55.0
    # borrowings: the combined tag first; else long-term (total, or its parts) plus short-term borrowings;
    # with no long-term total and no current maturities, the non-current part plus DebtCurrent
    assert items_from_tags({"DebtLongtermAndShorttermCombinedAmount": 9.0, "LongTermDebt": 5.0})["debt"] == 9.0
    assert items_from_tags({"LongTermDebt": 5.0, "ShortTermBorrowings": 2.0, "DebtCurrent": 99.0})["debt"] == 7.0
    assert items_from_tags({"LongTermDebtNoncurrent": 5.0, "DebtCurrent": 3.0, "ShortTermBorrowings": 2.0})["debt"] == 8.0
    assert items_from_tags({"LongTermDebtNoncurrent": 5.0, "LongTermDebtCurrent": 1.0, "DebtCurrent": 3.0})["debt"] == 6.0
    assert items_from_tags({})["debt"] is None                     # empty stays empty: never a zero
    # net income: the parent's figure first, the group's as a fallback; the previous year likewise
    assert items_from_tags({"ProfitLoss": 8.0}, {"NetIncomeLoss": 6.0, "ProfitLoss": 7.0}) | {} == \
        items_from_tags({"ProfitLoss": 8.0}) | {"ni_prev": 6.0}
    assert items_from_tags({"NetIncomeLoss": 9.0, "ProfitLoss": 8.0})["ni"] == 9.0


@pytest.mark.parametrize("given, expected", [(320193, "0000320193"), ("320193", "0000320193"),
                                              (" 0000320193 ", "0000320193"), ("CIK0000320193", "0000320193")])
def test_cik_is_normalised(given: Any, expected: str) -> None:
    assert normalise_cik(given) == expected


@pytest.mark.parametrize("bad", ["", "abc", "12345678901", "-5", "0", "12.5", "32 0193", True, None])
def test_bad_cik_is_refused_with_an_example(bad: Any) -> None:
    with pytest.raises(InvalidCikError, match="320193"):
        normalise_cik(bad)


# ---- part two: the HTTP client ---------------------------------------------------------------------------------------
class Clock:
    """A clock that only moves when the client sleeps; records every wait."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.waits: list[float] = []

    def time(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)
        self.now += seconds


def make_client(handler: Callable[[httpx.Request], httpx.Response], clock: Clock, **options: Any) -> EdgarClient:
    return EdgarClient(CONTACT, transport=httpx.MockTransport(handler), sleep=clock.sleep, clock=clock.time, **options)


def test_fetch_sends_the_contact_and_returns_items(companyfacts: dict[str, Any]) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=companyfacts)

    clock = Clock()
    with make_client(handler, clock) as client:
        company = fetch_company(9999999, client=client)
    assert len(seen) == 1 and str(seen[0].url) == URL
    assert CONTACT in seen[0].headers["user-agent"] and seen[0].headers["user-agent"].startswith("pdapp-research-demo/")
    assert company.items["ta"] == 5_000_000_000.0 and company.items["ni_prev"] == 180_000_000.0
    assert clock.waits == []


def test_contact_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch, companyfacts: dict[str, Any]) -> None:
    monkeypatch.setenv("SEC_CONTACT", "contact from the environment")
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["user-agent"])
        return httpx.Response(200, json=companyfacts)

    with EdgarClient(transport=httpx.MockTransport(handler)) as client:
        client.fetch_company(CIK)
    assert "contact from the environment" in seen[0]


def test_no_contact_no_request() -> None:
    with pytest.raises(MissingSecContactError, match="SEC_CONTACT"):
        fetch_company(320193)                      # would open a socket if it got any further; conftest forbids that
    with pytest.raises(MissingSecContactError, match="SEC_CONTACT"):
        EdgarClient("   ")
    with pytest.raises(MissingSecContactError, match="one line"):
        sec_contact("name\r\nX-Injected: 1")


def test_unknown_registrant_is_not_retried() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(404, text="Not Found")

    clock = Clock()
    with make_client(handler, clock) as client, pytest.raises(CompanyNotFoundError, match=CIK):
        client.fetch_company(CIK)
    assert len(calls) == 1 and clock.waits == []


def test_refusal_by_the_sec_is_not_retried_and_says_what_to_do() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(403, text="Request Rate Threshold Exceeded")

    with make_client(handler, Clock()) as client, pytest.raises(EdgarUnavailableError, match="SEC_CONTACT"):
        client.fetch_company(CIK)
    assert len(calls) == 1


def test_rate_limited_then_served(companyfacts: dict[str, Any]) -> None:
    answers = [httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(503),
               httpx.Response(200, json=companyfacts)]

    def handler(request: httpx.Request) -> httpx.Response:
        return answers.pop(0)

    clock = Clock()
    with make_client(handler, clock, min_interval=0.0) as client:
        company = client.fetch_company(CIK)
    assert company.period_end == dt.date(2024, 12, 31)
    assert clock.waits == [3.0, 2.0]               # the server's Retry-After, then the second step of the backoff


def test_retries_are_bounded_and_waits_grow() -> None:
    calls: list[int] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        return httpx.Response(503)

    clock = Clock()
    with make_client(handler, clock, min_interval=0.0, max_attempts=4, backoff=1.0) as client, \
            pytest.raises(EdgarUnavailableError, match="after 4 attempts"):
        client.fetch_company(CIK)
    assert len(calls) == 4
    assert clock.waits == [1.0, 2.0, 4.0]          # no wait after the last attempt


def test_wait_is_capped(companyfacts: dict[str, Any]) -> None:
    answers = [httpx.Response(429, headers={"Retry-After": "3600"}), httpx.Response(200, json=companyfacts)]
    clock = Clock()
    with make_client(lambda request: answers.pop(0), clock, min_interval=0.0, max_backoff=30.0) as client:
        client.fetch_company(CIK)
    assert clock.waits == [30.0]


def test_timeouts_and_network_errors_are_retried_then_reported() -> None:
    errors = [httpx.ReadTimeout("slow"), httpx.ConnectError("down"), httpx.ReadTimeout("slow")]

    def handler(request: httpx.Request) -> httpx.Response:
        raise errors.pop(0)

    clock = Clock()
    with make_client(handler, clock, min_interval=0.0, max_attempts=3) as client, \
            pytest.raises(EdgarUnavailableError, match="timed out"):
        client.fetch_company(CIK)
    assert errors == [] and clock.waits == [1.0, 2.0]


def test_requests_are_spaced(companyfacts: dict[str, Any]) -> None:
    clock = Clock()
    with make_client(lambda request: httpx.Response(200, json=companyfacts), clock, min_interval=0.25) as client:
        for _ in range(3):
            client.get_companyfacts(CIK)
    assert clock.waits == [0.25, 0.25]             # the first request goes at once, the next two wait their turn


def test_answer_that_is_not_json_or_not_an_object() -> None:
    with make_client(lambda request: httpx.Response(200, text="<html>busy</html>"), Clock()) as client, \
            pytest.raises(EdgarDataError, match="not JSON"):
        client.fetch_company(CIK)
    with make_client(lambda request: httpx.Response(200, json=[1, 2]), Clock()) as client, \
            pytest.raises(EdgarDataError, match="JSON object"):
        client.fetch_company(CIK)


def test_bad_cik_never_reaches_the_network() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise AssertionError("no request expected")

    with make_client(handler, Clock()) as client, pytest.raises(InvalidCikError):
        client.fetch_company("../../etc/passwd")


def test_fixture_is_untouched_by_parsing(companyfacts: dict[str, Any]) -> None:
    before = copy.deepcopy(companyfacts)
    company_items(companyfacts)
    assert companyfacts == before
