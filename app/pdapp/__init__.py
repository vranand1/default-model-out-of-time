"""pdapp: the application layer of a research default model built from public SEC filings.

Research demonstration, not credit advice: see :mod:`pdapp.caveat`.

The public names:

* :func:`load_model`, :func:`ratios_from_items`, :func:`score`, :func:`score_items` (:mod:`pdapp.model`)
* :func:`fetch_company` (:mod:`pdapp.edgar`)
* :func:`read_filing` (:mod:`pdapp.filing_reader`)
* :func:`write_memo` (:mod:`pdapp.memo`)
"""
from __future__ import annotations

__version__ = "0.1.0"

from .caveat import CAVEAT, CAVEAT_SHORT, DEFINITION  # noqa: E402
from .edgar import CompanyItems, EdgarClient, fetch_company  # noqa: E402
from .errors import PdAppError  # noqa: E402
from .filing_reader import FilingReading, Finding, read_filing  # noqa: E402
from .memo import MemoResult, write_memo  # noqa: E402
from .model import (Model, ScoreResult, load_model, ratios_from_items, score,  # noqa: E402
                    score_items)

__all__ = [
    "CAVEAT", "CAVEAT_SHORT", "DEFINITION", "CompanyItems", "EdgarClient", "FilingReading", "Finding",
    "MemoResult", "Model", "PdAppError", "ScoreResult", "__version__", "fetch_company", "load_model",
    "ratios_from_items", "read_filing", "score", "score_items", "write_memo",
]
