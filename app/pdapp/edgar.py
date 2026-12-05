"""Line items of a registrant's latest fiscal year, from the SEC's "companyfacts" document.

The research panel (``panel/pull_all_facts.py`` and ``panel/build_panel.py``) turns one companyfacts document into
one row per fiscal year *as first reported*, and ``ratios/build_ratios.py`` turns the row's tags into line items.
This module follows the same rules without importing those scripts:

* only facts in US dollars from annual-report forms (the form name starts with ``10-K``) count;
* every filing that reports total assets is an annual-report filing; its balance-sheet date is the latest date it
  gives total assets for; filings that arrived before that date or more than 365 days after it are dropped;
* the first filing for a balance-sheet date (earliest filing date, then lowest filing id) supplies every figure of
  that fiscal year, so later restatements never enter;
* an income-statement figure counts only when its period ends on the balance-sheet date and lasts 330 to 380 days;
* the previous fiscal year is the registrant's row immediately before, if it ended 330 to 400 days earlier.

The network part is small: one GET per registrant, with a contact address in the User-Agent (the SEC requires one),
a timeout, a bounded number of retries with growing waits, and a minimum interval between requests.
"""
from __future__ import annotations

import logging
import os
import threading
import time
from dataclasses import dataclass, field
from datetime import date
from typing import Any, Callable, Final, Mapping

import httpx

from . import __version__
from .errors import (CompanyNotFoundError, EdgarDataError, EdgarUnavailableError, InvalidCikError,
                     MissingSecContactError, NoAnnualReportError)

logger = logging.getLogger(__name__)

#: Environment variable holding the contact address the SEC asks automated clients to send.
SEC_CONTACT_ENV: Final[str] = "SEC_CONTACT"
COMPANYFACTS_URL: Final[str] = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

# The panel's tag lists (panel/build_panel.py), unchanged.
INSTANT_TAGS: Final[tuple[str, ...]] = (
    "Assets", "AssetsCurrent", "Liabilities", "LiabilitiesCurrent", "StockholdersEquity",
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "LiabilitiesAndStockholdersEquity",
    "CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents",
    "RetainedEarningsAccumulatedDeficit", "AccountsReceivableNetCurrent", "InventoryNet", "AccountsPayableCurrent",
    "LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent", "DebtCurrent", "ShortTermBorrowings",
    "DebtLongtermAndShorttermCombinedAmount", "OperatingLeaseLiability", "OperatingLeaseLiabilityNoncurrent",
    "OperatingLeaseLiabilityCurrent")
FLOW_TAGS: Final[tuple[str, ...]] = (
    "Revenues", "SalesRevenueNet", "RevenueFromContractWithCustomerExcludingAssessedTax",
    "RevenueFromContractWithCustomerIncludingAssessedTax", "NetIncomeLoss", "ProfitLoss", "OperatingIncomeLoss",
    "InterestExpense", "InterestExpenseDebt", "InterestAndDebtExpense", "IncomeTaxExpenseBenefit",
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
    "NetCashProvidedByUsedInOperatingActivities", "InterestPaidNet", "PaymentsToAcquirePropertyPlantAndEquipment")
FULL_YEAR_DAYS: Final[tuple[int, int]] = (330, 380)       # a 52- or 53-week year; a transition period falls outside
MAX_FILING_LAG_DAYS: Final[int] = 365
PREVIOUS_YEAR_GAP_DAYS: Final[tuple[int, int]] = (330, 400)

#: The tags the model's line items are read from (a subset of the panel's tags).
ITEM_TAGS: Final[tuple[str, ...]] = (
    "Assets", "Liabilities", "LiabilitiesAndStockholdersEquity", "StockholdersEquity",
    "StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest", "AssetsCurrent", "LiabilitiesCurrent",
    "NetIncomeLoss", "ProfitLoss", "OperatingIncomeLoss",
    "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
    "InterestExpense", "InterestAndDebtExpense", "InterestExpenseDebt",
    "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
    "DebtLongtermAndShorttermCombinedAmount", "LongTermDebt", "LongTermDebtNoncurrent", "LongTermDebtCurrent",
    "ShortTermBorrowings", "DebtCurrent",
    "OperatingLeaseLiability", "OperatingLeaseLiabilityNoncurrent", "OperatingLeaseLiabilityCurrent")


# ---- from tags to line items (line_items() in ratios/build_ratios.py) -------------------------------------------
def _first_of(tags: Mapping[str, float | None], names: tuple[str, ...]) -> float | None:
    """Synonym tags: the first one that has a figure, in the stated order. Never adds them."""
    for name in names:
        value = tags.get(name)
        if value is not None:
            return value
    return None


def _sum_parts(*parts: float | None) -> float | None:
    """A total built from its parts: an empty part counts as zero if at least one part has a figure."""
    present = [p for p in parts if p is not None]
    return sum(present) if present else None


def _line_items(tags: Mapping[str, float | None]) -> tuple[dict[str, float | None], dict[str, bool]]:
    """Line items of one fiscal year, and two flags a reader should know about."""
    t = {k: (float(v) if v is not None else None) for k, v in tags.items()}
    get = t.get
    ta = get("Assets")

    equity_parent = get("StockholdersEquity")
    equity_total = get("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest")
    equity_for_derivation = equity_total if equity_total is not None else equity_parent
    liabilities_and_equity = get("LiabilitiesAndStockholdersEquity")
    tl_reported = get("Liabilities")
    tl_derived = (None if liabilities_and_equity is None or equity_for_derivation is None
                  else liabilities_and_equity - equity_for_derivation)
    # a reported zero against a derived figure above 1% of assets is treated as a wrong tag
    bad_zero = tl_reported == 0 and tl_derived is not None and ta is not None and tl_derived > 0.01 * ta
    use_derived = tl_reported is None or bad_zero
    tl = tl_derived if use_derived else tl_reported

    ni_parent = get("NetIncomeLoss")
    ni = ni_parent if ni_parent is not None else get("ProfitLoss")

    intexp = _first_of(t, ("InterestExpense", "InterestAndDebtExpense", "InterestExpenseDebt"))
    operating = get("OperatingIncomeLoss")
    pretax = get("IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest")
    ebit = operating if operating is not None else (None if pretax is None or intexp is None else pretax + intexp)
    da = _first_of(t, ("DepreciationDepletionAndAmortization", "DepreciationAndAmortization"))

    long_term = get("LongTermDebt")
    lt_total = long_term if long_term is not None else _sum_parts(get("LongTermDebtNoncurrent"), get("LongTermDebtCurrent"))
    has_lt_current = long_term is not None or get("LongTermDebtCurrent") is not None
    with_current = _sum_parts(lt_total, get("ShortTermBorrowings"))
    short_term = _first_of(t, ("DebtCurrent", "ShortTermBorrowings"))
    noncurrent_only = _sum_parts(get("LongTermDebtNoncurrent"), short_term)
    combined = get("DebtLongtermAndShorttermCombinedAmount")
    debt = combined if combined is not None else (with_current if has_lt_current else noncurrent_only)

    lease_total = get("OperatingLeaseLiability")
    oll = lease_total if lease_total is not None else _sum_parts(get("OperatingLeaseLiabilityNoncurrent"),
                                                                 get("OperatingLeaseLiabilityCurrent"))
    items: dict[str, float | None] = {
        "ta": ta, "tl": tl, "ca": get("AssetsCurrent"), "cl": get("LiabilitiesCurrent"), "debt": debt,
        "oll": oll, "oll_cur": get("OperatingLeaseLiabilityCurrent"), "ni": ni, "ni_prev": None,
        "ebit": ebit, "da": da, "intexp": intexp,
    }
    flags = {"tl_derived": bool(use_derived and tl_derived is not None),
             "ebit_sub": bool(operating is None and ebit is not None)}
    return items, flags


def items_from_tags(tags: Mapping[str, float | None],
                    prev_tags: Mapping[str, float | None] | None = None) -> dict[str, float | None]:
    """Line items from one fiscal year's tags, as ``line_items()`` in ``build_ratios.py`` reads them.

    Args:
        tags: statement figures of the fiscal year, named by their tag; an absent tag or ``None`` is "no figure".
        prev_tags: the same for the previous fiscal year as first reported; only net income is read from it.

    Returns:
        The names in :data:`pdapp.model.ITEM_NAMES`, each a float or ``None``. Empty stays empty: no tag is read
        as zero here (the ratio step reads an empty lease figure as zero).
    """
    items, _ = _line_items(tags)
    if prev_tags is not None:
        items["ni_prev"] = _line_items(prev_tags)[0]["ni"]
    return items


# ---- from companyfacts to fiscal years (pull_all_facts.py and build_panel.py) ------------------------------------
@dataclass(frozen=True)
class FiscalYear:
    """One fiscal year as the registrant's first annual report stated it (one panel row)."""

    period_end: date
    filed: date
    form: str
    accn: str
    lag_days: int
    flow_days: int | None                       #: length of the income period; ``None`` = no full-year figure
    tags: Mapping[str, float] = field(default_factory=dict)


@dataclass(frozen=True)
class CompanyItems:
    """Line items of the latest fiscal year as first reported, with where they came from."""

    cik: str
    name: str | None
    period_end: date
    filed: date
    form: str
    accn: str
    items: Mapping[str, float | None]
    previous_period_end: date | None            #: balance-sheet date of the year that ``ni_prev`` comes from
    notes: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        """Plain dictionary, ready for JSON."""
        return {
            "cik": self.cik, "name": self.name, "period_end": self.period_end.isoformat(),
            "filed": self.filed.isoformat(), "form": self.form, "accn": self.accn, "items": dict(self.items),
            "previous_period_end": self.previous_period_end.isoformat() if self.previous_period_end else None,
            "notes": list(self.notes),
        }


def normalise_cik(cik: int | str) -> str:
    """The registrant id as the SEC writes it: ten digits with leading zeros.

    Raises:
        InvalidCikError: not a positive whole number of at most ten digits.
    """
    text = str(cik).strip().upper()
    if text.startswith("CIK"):
        text = text[3:]
    if isinstance(cik, bool) or not text.isascii() or not text.isdigit() or len(text) > 10 or int(text) == 0:
        raise InvalidCikError(
            f"Not a registrant id: {cik!r}. Give the SEC's CIK number, 1 to 10 digits, for example 320193.")
    return text.zfill(10)


def _annual_facts(companyfacts: Mapping[str, Any], tag: str) -> list[tuple[str | None, str, str, str, str, float]]:
    """(start, end, filed, form, filing id, value) for each US-dollar fact of a tag from an annual-report form."""
    try:
        entries = companyfacts.get("facts", {}).get("us-gaap", {}).get(tag, {}).get("units", {}).get("USD", [])
    except AttributeError as exc:
        raise EdgarDataError(f"The companyfacts document has an unexpected structure at the tag {tag}.") from exc
    out = []
    for entry in entries:
        try:
            if not str(entry.get("form", "")).startswith("10-K"):
                continue
            out.append((entry.get("start"), str(entry["end"]), str(entry["filed"]), str(entry["form"]),
                        str(entry["accn"]), float(entry["val"])))
        except (AttributeError, KeyError, TypeError, ValueError):
            logger.debug("skipped a malformed %s fact: %r", tag, entry)
    return out


def _day(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise EdgarDataError(f"The companyfacts document holds a date that cannot be read: {text!r}.") from exc


def fiscal_years(companyfacts: Mapping[str, Any]) -> list[FiscalYear]:
    """One :class:`FiscalYear` per balance-sheet date, earliest first, each as its first annual report stated it.

    Returns an empty list when the registrant never reported total assets in an annual report.

    Raises:
        EdgarDataError: the document is not a companyfacts document.
    """
    if not isinstance(companyfacts, Mapping):
        raise EdgarDataError("The companyfacts document is not a JSON object.")
    assets = _annual_facts(companyfacts, "Assets")
    filings: dict[str, dict[str, str]] = {}
    for _start, end, filed, form, accn, _value in assets:
        filing = filings.setdefault(accn, {"form": form, "filed": filed, "period_end": end})
        if end > filing["period_end"]:
            filing["period_end"] = end
    first: dict[str, dict[str, Any]] = {}
    for accn, filing in filings.items():
        lag = (_day(filing["filed"]) - _day(filing["period_end"])).days
        if not 0 <= lag <= MAX_FILING_LAG_DAYS:
            logger.debug("filing %s dropped: filed %d days after its period end", accn, lag)
            continue
        current = first.get(filing["period_end"])
        if current is None or (filing["filed"], accn) < (current["filed"], current["accn"]):
            first[filing["period_end"]] = {**filing, "accn": accn, "lag_days": lag}
    if not first:
        return []

    wanted = {info["accn"] for info in first.values()}
    index: dict[tuple[str, str], dict[tuple[str | None, str], float]] = {}
    for tag in INSTANT_TAGS + FLOW_TAGS:
        for start, end, _filed, _form, accn, value in _annual_facts(companyfacts, tag):
            if accn in wanted:
                index.setdefault((accn, tag), {})[(start, end)] = value

    years: list[FiscalYear] = []
    for period_end in sorted(first):
        info = first[period_end]
        accn = info["accn"]
        tags: dict[str, float] = {}
        for tag in INSTANT_TAGS:
            for (_start, end), value in index.get((accn, tag), {}).items():
                if end == period_end:
                    tags[tag] = value
                    break
        flow_days: int | None = None
        for tag in FLOW_TAGS:
            for (start, end), value in index.get((accn, tag), {}).items():
                if end != period_end or not start:
                    continue
                days = (_day(end) - _day(start)).days
                if FULL_YEAR_DAYS[0] <= days <= FULL_YEAR_DAYS[1]:
                    tags[tag], flow_days = value, days          # the last matching fact wins, as in the panel
        years.append(FiscalYear(period_end=_day(period_end), filed=_day(info["filed"]), form=info["form"],
                                accn=accn, lag_days=info["lag_days"], flow_days=flow_days, tags=tags))
    return years


def company_items(companyfacts: Mapping[str, Any], cik: int | str | None = None) -> CompanyItems:
    """Line items of the latest fiscal year as first reported, plus the previous year's net income.

    Args:
        companyfacts: the parsed JSON document of the SEC's companyfacts API.
        cik: the registrant id; read from the document when omitted.

    Raises:
        NoAnnualReportError: no annual report with total assets that the panel rules accept.
        EdgarDataError: the document is not a companyfacts document.
    """
    years = fiscal_years(companyfacts)
    cik_text = normalise_cik(cik if cik is not None else companyfacts.get("cik", ""))
    name = companyfacts.get("entityName")
    if not years:
        raise NoAnnualReportError(
            f"Registrant {cik_text} ({name or 'name not given'}) has no annual report (form 10-K) with total assets "
            "in US dollars, filed within a year of its period end. Foreign filers (forms 20-F and 40-F) and "
            "registrants that never filed machine-readable statements cannot be scored from this source.")
    latest = years[-1]
    previous: FiscalYear | None = None
    if len(years) > 1:
        gap = (latest.period_end - years[-2].period_end).days
        if PREVIOUS_YEAR_GAP_DAYS[0] <= gap <= PREVIOUS_YEAR_GAP_DAYS[1]:
            previous = years[-2]
    items, flags = _line_items(latest.tags)
    if previous is not None:
        items["ni_prev"] = _line_items(previous.tags)[0]["ni"]
    notes: list[str] = []
    if latest.flow_days is None:
        notes.append("The latest annual report has no full-year income figures (often a transition period): the "
                     "inputs that need them are missing. The research sample leaves such reports out.")
    if previous is None:
        notes.append("No previous fiscal year 330 to 400 days earlier: the change in net income is missing.")
    if flags["tl_derived"]:
        notes.append("Total liabilities were derived as liabilities-and-equity minus total equity (no usable "
                     "Liabilities tag); the figure includes temporary equity.")
    if flags["ebit_sub"]:
        notes.append("Operating profit was not tagged: pre-tax income plus interest expense is used in its place.")
    if items["ta"] is not None and items["ta"] < 1_000_000:
        notes.append("Total assets are under 1 million US dollars: the research sample leaves such registrants out.")
    return CompanyItems(cik=cik_text, name=name if isinstance(name, str) else None, period_end=latest.period_end,
                        filed=latest.filed, form=latest.form, accn=latest.accn, items=items,
                        previous_period_end=previous.period_end if previous else None, notes=tuple(notes))


# ---- the network part ---------------------------------------------------------------------------------------------
def sec_contact(contact: str | None = None) -> str:
    """The contact address to send to the SEC: the argument, else the environment variable ``SEC_CONTACT``.

    Raises:
        MissingSecContactError: neither is set (or it holds characters that cannot go in a header).
    """
    value = (contact if contact is not None else os.environ.get(SEC_CONTACT_ENV, "")).strip()
    if not value:
        raise MissingSecContactError(
            f"Set the environment variable {SEC_CONTACT_ENV} to your contact e-mail address before fetching from "
            "the SEC. The SEC requires automated clients to identify themselves in the User-Agent header and "
            "refuses requests that do not.")
    if any(ord(ch) < 32 or ord(ch) > 126 for ch in value):
        raise MissingSecContactError(
            f"{SEC_CONTACT_ENV} must be plain printable text on one line (it is sent in a header).")
    return value


class EdgarClient:
    """A small, polite client for the SEC's companyfacts API.

    One instance keeps one connection pool and one rate limiter; share it between threads freely. Use it as a
    context manager, or call :meth:`close`.

    Args:
        contact: contact address for the User-Agent; defaults to the environment variable ``SEC_CONTACT``.
        timeout: seconds allowed for each request (connect, read and write each).
        max_attempts: requests sent before giving up (first try included).
        min_interval: least number of seconds between two requests (the SEC's stated limit is 10 per second).
        backoff: seconds waited after the first failure; doubles after each further failure, up to ``max_backoff``.
        transport: an ``httpx`` transport, for tests.
        sleep, clock: injected for tests.
    """

    def __init__(self, contact: str | None = None, *, timeout: float = 20.0, max_attempts: int = 4,
                 min_interval: float = 0.25, backoff: float = 1.0, max_backoff: float = 30.0,
                 transport: httpx.BaseTransport | None = None,
                 sleep: Callable[[float], None] = time.sleep,
                 clock: Callable[[], float] = time.monotonic) -> None:
        if max_attempts < 1:
            raise ValueError("max_attempts must be at least 1")
        self._user_agent = f"pdapp-research-demo/{__version__} ({sec_contact(contact)})"
        self._max_attempts = max_attempts
        self._min_interval = min_interval
        self._backoff = backoff
        self._max_backoff = max_backoff
        self._sleep = sleep
        self._clock = clock
        self._lock = threading.Lock()
        self._next_slot = 0.0
        self._http = httpx.Client(timeout=timeout, transport=transport, follow_redirects=False,
                                  headers={"User-Agent": self._user_agent, "Accept": "application/json"})

    def __enter__(self) -> "EdgarClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def close(self) -> None:
        """Release the connection pool."""
        self._http.close()

    def _wait_for_slot(self) -> None:
        """Block until this request may go: requests are at least ``min_interval`` seconds apart."""
        with self._lock:
            now = self._clock()
            slot = max(now, self._next_slot)
            self._next_slot = slot + self._min_interval
        if slot > now:
            self._sleep(slot - now)

    def _pause(self, attempt: int, retry_after: str | None) -> float:
        wait = min(self._max_backoff, self._backoff * 2 ** (attempt - 1))
        if retry_after:
            try:
                wait = min(self._max_backoff, max(wait, float(retry_after)))
            except ValueError:
                pass
        return wait

    def get_companyfacts(self, cik: int | str) -> dict[str, Any]:
        """Download and parse one registrant's companyfacts document.

        Raises:
            InvalidCikError: the id is not a CIK number.
            CompanyNotFoundError: the SEC has no facts for the id.
            EdgarUnavailableError: no usable answer within the retry budget.
            EdgarDataError: the answer is not JSON.
        """
        cik_text = normalise_cik(cik)
        url = COMPANYFACTS_URL.format(cik=cik_text)
        problem = "no attempt was made"
        for attempt in range(1, self._max_attempts + 1):
            self._wait_for_slot()
            started = self._clock()
            retry_after: str | None = None
            try:
                response = self._http.get(url)
            except httpx.TimeoutException:
                problem = "the request timed out"
            except httpx.HTTPError as exc:
                problem = f"network error ({type(exc).__name__})"
            else:
                status = response.status_code
                logger.info("SEC companyfacts CIK %s: HTTP %d in %.2fs (attempt %d of %d)",
                            cik_text, status, self._clock() - started, attempt, self._max_attempts)
                if status == 200:
                    try:
                        document = response.json()
                    except ValueError as exc:
                        raise EdgarDataError(f"The SEC's answer for CIK {cik_text} is not JSON.") from exc
                    if not isinstance(document, dict):
                        raise EdgarDataError(f"The SEC's answer for CIK {cik_text} is not a JSON object.")
                    return document
                if status == 404:
                    raise CompanyNotFoundError(
                        f"The SEC has no machine-readable facts for CIK {cik_text}. Check the number at "
                        "sec.gov/edgar/search; a registrant that never filed statements in XBRL has no document.")
                if status == 403:
                    raise EdgarUnavailableError(
                        "The SEC refused the request (HTTP 403). It does this to clients it cannot identify or "
                        f"that send more than 10 requests per second. Check that {SEC_CONTACT_ENV} holds a real "
                        "contact address and wait ten minutes before trying again.")
                if status != 429 and status < 500:
                    raise EdgarUnavailableError(f"The SEC answered HTTP {status} for CIK {cik_text}; not retried.")
                problem = f"HTTP {status}"
                retry_after = response.headers.get("Retry-After")
            if attempt < self._max_attempts:
                wait = self._pause(attempt, retry_after)
                logger.warning("SEC companyfacts CIK %s: %s; retrying in %.1fs (attempt %d of %d)",
                               cik_text, problem, wait, attempt, self._max_attempts)
                self._sleep(wait)
        raise EdgarUnavailableError(
            f"The SEC did not answer usefully for CIK {cik_text} after {self._max_attempts} attempts "
            f"(last problem: {problem}). Try again in a few minutes.")

    def fetch_company(self, cik: int | str) -> CompanyItems:
        """Line items of the registrant's latest fiscal year as first reported (see :func:`company_items`)."""
        cik_text = normalise_cik(cik)
        return company_items(self.get_companyfacts(cik_text), cik_text)


def fetch_company(cik: int | str, *, client: EdgarClient | None = None) -> CompanyItems:
    """Fetch a registrant from the SEC and return the latest fiscal year's line items as first reported.

    The result also carries the previous year's net income (``items["ni_prev"]``) when the registrant has a
    fiscal year 330 to 400 days earlier.

    Args:
        cik: the SEC registrant id (CIK), as a number or text.
        client: a client to reuse; a temporary one is made (and closed) when omitted.

    Raises:
        MissingSecContactError: ``SEC_CONTACT`` is not set.
        InvalidCikError, CompanyNotFoundError, NoAnnualReportError, EdgarUnavailableError, EdgarDataError.
    """
    if client is not None:
        return client.fetch_company(cik)
    with EdgarClient() as temporary:
        return temporary.fetch_company(cik)
