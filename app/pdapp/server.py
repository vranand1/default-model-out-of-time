"""The web server: a small JSON API around the model, and the static calculator at ``/``.

    python -m pdapp serve                      # http://127.0.0.1:8000
    uvicorn --factory pdapp.server:create_app  # the same, with uvicorn's own options

Endpoints

* ``POST /api/score``          line items in, the score out
* ``GET  /api/company/{cik}``  fetch a registrant's latest fiscal year from the SEC and score it
* ``POST /api/read-filing``    filing text in, verified findings out (needs an Anthropic API key)
* ``POST /api/memo``           line items in, a short note out (needs a key, unless ``use_template`` is true)
* ``GET  /healthz``            liveness, and which optional settings are present
* ``GET  /``                   the static calculator page

Every response that carries a probability also carries the caveat. Errors are JSON objects with a stable
``error`` code and a ``message`` a person can act on. Request bodies are never logged.
"""
from __future__ import annotations

import logging
import math
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Annotated, Any, AsyncIterator, Awaitable, Callable

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, Response
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from . import __version__, claude_client
from .caveat import CAVEAT, DEFINITION
from .edgar import SEC_CONTACT_ENV, EdgarClient, normalise_cik
from .errors import (ClaudeError, CompanyNotFoundError, ConfigurationError, EdgarError, FilingTextError,
                     InvalidCikError, InvalidItemsError, NoAnnualReportError, PdAppError)
from .filing_reader import MAX_TEXT_CHARS, read_filing
from .memo import write_memo
from .model import ITEM_LABELS, Model, load_model

logger = logging.getLogger(__name__)

#: Sent with the calculator page: the browser itself then refuses to send what is typed anywhere.
CALCULATOR_CSP = ("default-src 'none'; script-src 'unsafe-inline'; "
                  "style-src 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; "
                  "base-uri 'none'; form-action 'none'")


def default_calculator_path() -> Path:
    """The generated calculator page, found relative to this file."""
    return Path(__file__).resolve().parents[1] / "calculator" / "index.html"


# ---- request bodies ----------------------------------------------------------------------------------------------
def _amount(value: Any) -> float | None:
    """A line item: a finite number, or null for "the report gives no figure"."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("must be a number, or null when the report gives no figure")
    if not math.isfinite(value):
        raise ValueError("must be a finite number")
    return float(value)


Amount = Annotated[float | None, BeforeValidator(_amount)]


class Items(BaseModel):
    """Line items of one annual report, all in the same currency unit. Leave out what the report does not give."""

    model_config = ConfigDict(extra="forbid")

    ta: Amount = Field(default=None, description=ITEM_LABELS["ta"])
    tl: Amount = Field(default=None, description=ITEM_LABELS["tl"])
    ca: Amount = Field(default=None, description=ITEM_LABELS["ca"])
    cl: Amount = Field(default=None, description=ITEM_LABELS["cl"])
    debt: Amount = Field(default=None, description=ITEM_LABELS["debt"])
    oll: Amount = Field(default=None, description=ITEM_LABELS["oll"])
    oll_cur: Amount = Field(default=None, description=ITEM_LABELS["oll_cur"])
    ni: Amount = Field(default=None, description=ITEM_LABELS["ni"])
    ni_prev: Amount = Field(default=None, description=ITEM_LABELS["ni_prev"])
    ebit: Amount = Field(default=None, description=ITEM_LABELS["ebit"])
    da: Amount = Field(default=None, description=ITEM_LABELS["da"])
    intexp: Amount = Field(default=None, description=ITEM_LABELS["intexp"])


class ScoreRequest(BaseModel):
    """Body of ``POST /api/score``."""

    model_config = ConfigDict(extra="forbid")
    items: Items


class FilingRequest(BaseModel):
    """Body of ``POST /api/read-filing``."""

    model_config = ConfigDict(extra="forbid")
    text: str = Field(description="Filing text to read, for example the liquidity and debt paragraphs of a 10-K.")


class MemoRequest(BaseModel):
    """Body of ``POST /api/memo``."""

    model_config = ConfigDict(extra="forbid")
    items: Items
    use_template: bool = Field(default=False, description="Write the note with the fixed template; needs no API key.")


# ---- helpers -----------------------------------------------------------------------------------------------------
def _error(status: int, code: str, message: str, **extra: Any) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": code, "message": message, **extra})


def _status_for(exc: PdAppError) -> tuple[int, str]:
    """HTTP status and error code for one of the package's exceptions."""
    if isinstance(exc, ConfigurationError):
        return 503, "not_configured"
    if isinstance(exc, InvalidCikError):
        return 400, "invalid_cik"
    if isinstance(exc, (InvalidItemsError, FilingTextError)):
        return 422, "invalid_request"
    if isinstance(exc, CompanyNotFoundError):
        return 404, "company_not_found"
    if isinstance(exc, NoAnnualReportError):
        return 404, "no_annual_report"
    if isinstance(exc, EdgarError):
        return 502, "sec_unavailable"
    if isinstance(exc, ClaudeError):
        return 502, "claude_unavailable"
    return 500, "internal_error"


class _LazyEdgar:
    """Makes the SEC client on first use, so the server starts without ``SEC_CONTACT`` and shares one rate limiter."""

    def __init__(self, client: Any | None) -> None:
        self._client = client
        self._owned = client is None
        self._lock = threading.Lock()

    def get(self) -> Any:
        with self._lock:
            if self._client is None:
                self._client = EdgarClient()
            return self._client

    def close(self) -> None:
        with self._lock:
            if self._owned and self._client is not None:
                self._client.close()
                self._client = None


# ---- the application ---------------------------------------------------------------------------------------------
def create_app(*, model: Model | None = None, edgar_client: Any | None = None,
               claude_client_factory: Callable[[], Any] | None = None,
               calculator_path: str | os.PathLike[str] | None = None) -> FastAPI:
    """Build the application. Everything it depends on can be passed in, which is how the tests run it.

    Args:
        model: the scoring model; loaded from its default place when omitted.
        edgar_client: an object with ``fetch_company(cik)``; an :class:`pdapp.edgar.EdgarClient` is made on first
            use when omitted (and needs ``SEC_CONTACT``).
        claude_client_factory: returns an Anthropic client; defaults to one made from ``ANTHROPIC_API_KEY``.
        calculator_path: the static page served at ``/``.

    Raises:
        ModelFileError: the model files cannot be read.
    """
    scoring_model = model or load_model()
    edgar = _LazyEdgar(edgar_client)
    make_claude = claude_client_factory or claude_client.make_client
    page_path = Path(calculator_path) if calculator_path is not None else default_calculator_path()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        edgar.close()

    app = FastAPI(
        title="Default model out of time: research demonstration",
        description=f"{CAVEAT} {DEFINITION}",
        version=__version__,
        lifespan=lifespan,
        # The only page this server sends is the calculator. FastAPI's two documentation pages load scripts and
        # styles from a third-party host, so they are off; the description of the API stays at /openapi.json.
        docs_url=None,
        redoc_url=None,
    )

    @app.middleware("http")
    async def log_requests(request: Request, call_next: Callable[[Request], Awaitable[Response]]) -> Response:
        started = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception:
            logger.exception("%s %s failed after %.0f ms", request.method, request.url.path,
                             1000 * (time.perf_counter() - started))
            return _error(500, "internal_error", "The server hit an unexpected error. It has been logged.")
        logger.info("%s %s -> %d in %.0f ms", request.method, request.url.path, response.status_code,
                    1000 * (time.perf_counter() - started))
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_request(_: Request, exc: RequestValidationError) -> JSONResponse:
        details = []
        for err in exc.errors():
            where = ".".join(str(part) for part in err.get("loc", ()) if part != "body") or "body"
            problem = str(err.get("msg", "invalid")).removeprefix("Value error, ")
            if err.get("type") == "extra_forbidden":
                problem = "unknown field"
            elif err.get("type") == "json_invalid":
                where, problem = "body", f"not valid JSON (at character {where})"
            details.append({"field": where, "problem": problem})
        summary = "; ".join(f"{d['field']}: {d['problem']}" for d in details)
        hint = ""
        if any(d["field"] == "items" and d["problem"] == "Field required" for d in details):
            hint = ' Send the line items inside an object named "items", for example {"items": {"ta": 1000, "tl": 600}}.'
        return _error(422, "invalid_request", f"The request is not valid. {summary}.{hint}", details=details,
                      allowed_items=list(ITEM_LABELS))

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {404: "not_found", 405: "method_not_allowed"}.get(exc.status_code, "http_error")
        return _error(exc.status_code, code, str(exc.detail))

    @app.exception_handler(PdAppError)
    async def package_error(request: Request, exc: PdAppError) -> JSONResponse:
        status, code = _status_for(exc)
        logger.warning("%s %s: %s: %s", request.method, request.url.path, type(exc).__name__, exc)
        return _error(status, code, str(exc))

    def scored(items: dict[str, float | None]) -> dict[str, Any]:
        return {"score": scoring_model.score_items(items).to_dict(), "caveat": CAVEAT, "definition": DEFINITION}

    @app.get("/healthz")
    def healthz() -> dict[str, Any]:
        """Liveness, and which optional settings are present (never their values)."""
        return {
            "status": "ok",
            "version": __version__,
            "model_inputs": list(scoring_model.inputs),
            "claude_configured": claude_client_factory is not None or claude_client.api_key_configured(),
            "claude_model": claude_client.model_id(),
            "sec_contact_configured": edgar_client is not None or bool(os.environ.get(SEC_CONTACT_ENV, "").strip()),
        }

    @app.post("/api/score")
    def api_score(body: ScoreRequest) -> dict[str, Any]:
        """Score one annual report from its line items."""
        return scored(body.items.model_dump())

    @app.get("/api/company/{cik}")
    def api_company(cik: str) -> dict[str, Any]:
        """Fetch a registrant's latest fiscal year (as first reported) from the SEC and score it."""
        cik_text = normalise_cik(cik)                # a bad id is a 400 whether or not the SEC contact is set
        company = edgar.get().fetch_company(cik_text)
        return {"company": company.to_dict(), **scored(dict(company.items))}

    @app.post("/api/read-filing")
    def api_read_filing(body: FilingRequest) -> Any:
        """Find statements of distress in filing text; every quote is checked against the text."""
        if len(body.text) > MAX_TEXT_CHARS:
            return _error(413, "text_too_long",
                          f"The text has {len(body.text):,} characters; the limit is {MAX_TEXT_CHARS:,}. "
                          "Send the sections that matter instead of the whole filing.")
        if not body.text.strip():
            return _error(422, "invalid_request", "The request is not valid. text: must not be empty.")
        reading = read_filing(body.text, client=make_claude())
        return {"reading": reading.to_dict(),
                "note": "These findings are not part of the model's probability. Each quote was found in the text "
                        "you sent; the summaries are the model's own words."}

    @app.post("/api/memo")
    def api_memo(body: MemoRequest) -> dict[str, Any]:
        """Write a short note that explains the score of the line items."""
        items = body.items.model_dump()
        result = scoring_model.score_items(items)
        if body.use_template:
            memo = write_memo(result, scoring_model=scoring_model, use_claude=False)
        else:
            memo = write_memo(result, scoring_model=scoring_model, client=make_claude())
        return {"memo": memo.to_dict(), **scored(items)}

    @app.get("/", response_class=HTMLResponse, include_in_schema=False)
    def calculator() -> Response:
        """The static calculator page."""
        try:
            page = page_path.read_text(encoding="utf-8")
        except OSError:
            return _error(404, "calculator_missing",
                          "The calculator page has not been generated. Run: python tools/build_calculator.py")
        return HTMLResponse(page, headers={"Content-Security-Policy": CALCULATOR_CSP,
                                           "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"})

    return app
