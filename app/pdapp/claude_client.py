"""Shared plumbing for the two features that call the Anthropic API (the filing reader and the note writer).

One place decides the model, reads the key, sends the request, and turns the SDK's errors and stop reasons into
this package's exceptions. Both features send a single request with no tools.

Choices, and why:

* The model id is one constant, :data:`DEFAULT_MODEL`, which the environment variable ``PDAPP_CLAUDE_MODEL``
  overrides.
* The key is read only from ``ANTHROPIC_API_KEY`` and passed to the client explicitly, so no other credential on
  the machine is picked up by accident.
* Thinking is left to the model (adaptive is the default on the chosen model); depth is set with ``effort``.
* A structured reply is requested with ``output_config.format`` (a JSON schema), not with a forced tool call.
* Requests opt in to the API's server-side refusal fallback (``fallbacks="default"`` with its beta header): if the
  model's safety classifiers decline a request, the API re-runs it on the fallback model it recommends. Set
  ``PDAPP_CLAUDE_FALLBACKS=off`` to send a plain request instead.
* The SDK already retries the errors a retry can help (rate limits, overload, timeouts), so there is no retry loop here.
"""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from typing import Any, Final

from .errors import ClaudeRefusalError, ClaudeRequestError, ClaudeResponseError, MissingApiKeyError

logger = logging.getLogger(__name__)

#: The Claude model both features use, unless ``PDAPP_CLAUDE_MODEL`` names another.
DEFAULT_MODEL: Final[str] = "claude-opus-5-5"
MODEL_ENV: Final[str] = "PDAPP_CLAUDE_MODEL"
API_KEY_ENV: Final[str] = "ANTHROPIC_API_KEY"
FALLBACKS_ENV: Final[str] = "PDAPP_CLAUDE_FALLBACKS"
FALLBACK_BETA: Final[str] = "server-side-fallback-2026-07-01"
MAX_TOKENS: Final[int] = 16000            # a ceiling (thinking included), not a target
REQUEST_TIMEOUT_SECONDS: Final[float] = 300.0


@dataclass(frozen=True)
class Reply:
    """The usable part of one API response."""

    text: str
    model: str                 #: the model that produced the text (the fallback model, if one answered)
    request_id: str | None


def model_id() -> str:
    """The model to call: ``PDAPP_CLAUDE_MODEL`` if set, else :data:`DEFAULT_MODEL`."""
    return os.environ.get(MODEL_ENV, "").strip() or DEFAULT_MODEL


def api_key_configured() -> bool:
    """True when ``ANTHROPIC_API_KEY`` holds a value."""
    return bool(os.environ.get(API_KEY_ENV, "").strip())


def fallbacks_enabled() -> bool:
    """True unless ``PDAPP_CLAUDE_FALLBACKS`` is set to off, 0, false or no."""
    return os.environ.get(FALLBACKS_ENV, "on").strip().lower() not in {"off", "0", "false", "no"}


def make_client() -> Any:
    """An Anthropic client that uses the key in ``ANTHROPIC_API_KEY``.

    Raises:
        MissingApiKeyError: the variable is not set.
    """
    key = os.environ.get(API_KEY_ENV, "").strip()
    if not key:
        raise MissingApiKeyError(
            f"Set the environment variable {API_KEY_ENV} to an Anthropic API key to use this feature. "
            "The score itself, the static calculator and the template note need no key.")
    import anthropic

    return anthropic.Anthropic(api_key=key, timeout=REQUEST_TIMEOUT_SECONDS)


def complete(client: Any, *, system: str, user: str, effort: str,
             json_schema: dict[str, Any] | None = None, model: str | None = None) -> Reply:
    """Send one request and return the reply's text.

    Args:
        client: an ``anthropic.Anthropic`` client (or an object with the same ``messages`` interface, in tests).
        system: the system prompt.
        user: the user message.
        effort: ``low``, ``medium``, ``high``, ``xhigh`` or ``max``.
        json_schema: when given, the reply is constrained to this JSON schema and ``text`` is the JSON document.
        model: overrides :func:`model_id`.

    Raises:
        ClaudeRequestError: the API rejected the request or could not be reached.
        ClaudeRefusalError: the model declined the request.
        ClaudeResponseError: the reply was cut off or holds no text.
    """
    import anthropic

    chosen = model or model_id()
    output_config: dict[str, Any] = {"effort": effort}
    if json_schema is not None:
        output_config["format"] = {"type": "json_schema", "schema": json_schema}
    request: dict[str, Any] = {
        "model": chosen,
        "max_tokens": MAX_TOKENS,
        "system": system,
        "messages": [{"role": "user", "content": user}],
        "output_config": output_config,
    }
    use_fallbacks = fallbacks_enabled()
    try:
        if use_fallbacks:
            response = client.beta.messages.create(betas=[FALLBACK_BETA], fallbacks="default", **request)
        else:
            response = client.messages.create(**request)
    except anthropic.AuthenticationError as exc:
        raise ClaudeRequestError(f"The Anthropic API rejected the key (HTTP 401). Check {API_KEY_ENV}.",
                                 status_code=401) from exc
    except anthropic.PermissionDeniedError as exc:
        raise ClaudeRequestError(
            f"The key may not use the model '{chosen}' (HTTP 403): {exc.message}. "
            f"Choose another model with {MODEL_ENV}.", status_code=403) from exc
    except anthropic.NotFoundError as exc:
        raise ClaudeRequestError(
            f"The model '{chosen}' was not found (HTTP 404). Check {MODEL_ENV}.", status_code=404) from exc
    except anthropic.BadRequestError as exc:
        hint = (f" If the message names the anthropic-beta header or 'fallbacks', set {FALLBACKS_ENV}=off."
                if use_fallbacks else "")
        raise ClaudeRequestError(f"The Anthropic API rejected the request (HTTP 400): {exc.message}.{hint}",
                                 status_code=400) from exc
    except anthropic.RateLimitError as exc:
        raise ClaudeRequestError("The Anthropic API is still rate-limiting after the SDK's retries (HTTP 429). "
                                 "Try again later.", status_code=429) from exc
    except anthropic.APIStatusError as exc:
        raise ClaudeRequestError(f"The Anthropic API answered HTTP {exc.status_code}: {exc.message}",
                                 status_code=exc.status_code) from exc
    except anthropic.APIConnectionError as exc:
        raise ClaudeRequestError("Could not reach the Anthropic API (network error or timeout). "
                                 "Check the connection and try again.") from exc

    request_id = getattr(response, "_request_id", None)
    answered_by = getattr(response, "model", None) or chosen
    stop_reason = getattr(response, "stop_reason", None)
    logger.info("Anthropic API: model %s, stop reason %s, request id %s", answered_by, stop_reason, request_id)
    if stop_reason == "refusal":
        raise ClaudeRefusalError(
            "The model declined the request (stop reason 'refusal'). Nothing was read from its reply.")
    if stop_reason == "max_tokens":
        raise ClaudeResponseError(
            f"The reply was cut off at the output limit of {MAX_TOKENS} tokens. Send a shorter text.")
    texts = [block.text for block in response.content if getattr(block, "type", None) == "text"]
    text = (texts[0] if json_schema is not None and texts else "".join(texts)).strip()
    if not text:
        raise ClaudeResponseError("The reply holds no text.")
    return Reply(text=text, model=answered_by, request_id=request_id)
