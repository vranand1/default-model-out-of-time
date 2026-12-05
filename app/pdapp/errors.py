"""Exception classes of the package.

Every error a caller can act on has its own class, and every message says what to do next.
The command line and the web server map these classes to exit codes and HTTP status codes.
"""
from __future__ import annotations


class PdAppError(Exception):
    """Base class of every error this package raises on purpose."""


# ---- the model files and the inputs --------------------------------------------------------------------------
class ModelFileError(PdAppError):
    """A model CSV is missing, unreadable or inconsistent with the other one."""


class InvalidItemsError(PdAppError, ValueError):
    """The line items (or ratios) passed in are not usable: an unknown name or a value that is not a finite number."""


# ---- configuration -------------------------------------------------------------------------------------------
class ConfigurationError(PdAppError):
    """A setting the feature needs (an environment variable) is not present."""


class MissingSecContactError(ConfigurationError):
    """SEC_CONTACT is not set, so no request may be sent to the SEC."""


class MissingApiKeyError(ConfigurationError):
    """ANTHROPIC_API_KEY is not set, so no request may be sent to the Anthropic API."""


# ---- SEC EDGAR -----------------------------------------------------------------------------------------------
class InvalidCikError(PdAppError, ValueError):
    """The registrant id is not a whole number of at most ten digits."""


class EdgarError(PdAppError):
    """Base class of the errors raised while fetching or reading SEC data."""


class CompanyNotFoundError(EdgarError):
    """The SEC has no machine-readable facts for this registrant id (HTTP 404)."""


class NoAnnualReportError(EdgarError):
    """The registrant has facts, but none from an annual report that the panel rules accept."""


class EdgarUnavailableError(EdgarError):
    """The SEC did not answer usefully within the retry budget (network error, 403, 429 or 5xx)."""


class EdgarDataError(EdgarError):
    """The SEC answered, but the document does not have the expected structure."""


# ---- the Anthropic API ---------------------------------------------------------------------------------------
class ClaudeError(PdAppError):
    """Base class of the errors raised while calling the Anthropic API."""


class ClaudeRequestError(ClaudeError):
    """The API call failed (rejected request, authentication, rate limit, server or network error)."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ClaudeRefusalError(ClaudeError):
    """The model declined the request (stop reason "refusal")."""


class ClaudeResponseError(ClaudeError):
    """The call succeeded, but the reply cannot be used (cut off, empty, or not the requested structure)."""


class FilingTextError(PdAppError, ValueError):
    """The filing text is empty or too long to send in one request."""
