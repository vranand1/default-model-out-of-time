"""The filing reader with a stand-in client: the quote check, the request it sends, and every way it can fail."""
from __future__ import annotations

import json
from typing import Any

import anthropic
import httpx2
import pytest

from pdapp import claude_client
from pdapp.errors import (ClaudeRefusalError, ClaudeRequestError, ClaudeResponseError, FilingTextError,
                          MissingApiKeyError)
from pdapp.filing_reader import (CATEGORIES, MAX_TEXT_CHARS, RESPONSE_SCHEMA, normalise_whitespace, read_filing,
                                 verify_findings)

# A made-up liquidity note. The line breaks and double spaces are deliberate: quotes are compared after
# whitespace is collapsed.
TEXT = """Liquidity and Capital Resources

Our recurring losses from operations and negative cash flows raise substantial doubt
about our ability to continue as a going concern   within one year after the date these
financial statements are issued.

As of December 31, we were not in compliance with the leverage covenant under our credit agreement.
On March 3, the lenders agreed to a forbearance agreement that expires on June 30.

Our 9.5% senior notes, with an aggregate principal amount of $240 million, mature on November 15 of next year.
We believe we were in compliance with all other covenants.
"""

GOING_CONCERN = ("Our recurring losses from operations and negative cash flows raise substantial doubt about our "
                 "ability to continue as a going concern within one year after the date these financial statements "
                 "are issued.")
COVENANT = "we were not in compliance with the leverage covenant under our credit agreement"
MATURITY = "Our 9.5% senior notes, with an aggregate principal amount of $240 million, mature on November 15 of next year."


def reply(*findings: dict[str, str]) -> str:
    return json.dumps({"findings": list(findings)})


def finding(category: str, quote: str, summary: str = "A one-sentence summary.") -> dict[str, str]:
    return {"category": category, "summary": summary, "quote": quote}


# ---- the quote check ---------------------------------------------------------------------------------------------
def test_verbatim_quotes_are_verified_across_line_breaks(fake_claude: Any) -> None:
    client = fake_claude([reply(finding("going_concern", GOING_CONCERN), finding("covenant", COVENANT),
                                finding("near_term_maturity", MATURITY))])
    reading = read_filing(TEXT, client=client)
    assert (reading.verified_count, reading.rejected_count) == (3, 0)
    assert reading.flags == {"going_concern": True, "covenant": True, "missed_payment": False,
                             "distressed_exchange": False, "near_term_maturity": True}
    assert all(f.verified and f.rejection_reason is None for f in reading.findings)
    assert all(normalise_whitespace(f.quote) in normalise_whitespace(TEXT) for f in reading.findings)


def test_quote_that_is_not_in_the_text_is_rejected_and_sets_no_flag(fake_claude: Any) -> None:
    invented = "The company failed to make the interest payment due on its senior notes on April 1."
    client = fake_claude([reply(finding("going_concern", GOING_CONCERN), finding("missed_payment", invented))])
    reading = read_filing(TEXT, client=client)
    assert (reading.verified_count, reading.rejected_count) == (1, 1)
    assert [f.category for f in reading.findings] == ["going_concern"]
    rejected = reading.rejected[0]
    assert rejected.category == "missed_payment" and not rejected.verified
    assert rejected.rejection_reason == "the quote is not in the text"
    assert reading.flags["missed_payment"] is False                 # a rejected finding never sets a flag
    document = reading.to_dict()
    assert document["verified_count"] == 1 and document["rejected_count"] == 1
    assert document["rejected"][0]["quote"] == invented
    json.dumps(document)


@pytest.mark.parametrize("quote, reason", [
    ("raise substantial doubt ... as a going concern", "not in the text"),                  # an ellipsis joins two parts
    ("Our recurring losses raise substantial doubt about our ability to continue", "not in the text"),   # words dropped
    (GOING_CONCERN.replace("substantial", "Substantial"), "not in the text"),               # case changed
    ("going concern", "shorter than"),                                                      # proves nothing
    ("", "shorter than"),
])
def test_altered_or_trivial_quotes_are_rejected(fake_claude: Any, quote: str, reason: str) -> None:
    reading = read_filing(TEXT, client=fake_claude([reply(finding("going_concern", quote))]))
    assert reading.verified_count == 0 and reading.rejected_count == 1
    assert reason in reading.rejected[0].rejection_reason
    assert not any(reading.flags.values())


def test_malformed_findings_are_rejected_one_by_one() -> None:
    raw = [finding("going_concern", GOING_CONCERN), finding("bankruptcy_rumour", COVENANT), "not an object",
           {"category": "covenant", "summary": None, "quote": COVENANT}, finding("going_concern", GOING_CONCERN)]
    verified, rejected = verify_findings(raw, TEXT)
    assert len(verified) == 1                                       # the repeated finding is kept once
    assert sorted(f.rejection_reason for f in rejected) == [
        "category, summary and quote must all be text", "the finding is not an object",
        "unknown category 'bankruptcy_rumour'"]


def test_no_findings_is_a_valid_answer(fake_claude: Any) -> None:
    reading = read_filing("We have no debt and ample cash.", client=fake_claude([reply()]))
    assert (reading.verified_count, reading.rejected_count) == (0, 0) and not any(reading.flags.values())


# ---- the request -------------------------------------------------------------------------------------------------
def test_request_shape(fake_claude: Any) -> None:
    client = fake_claude([reply()])
    reading = read_filing(TEXT, client=client)
    (call,) = client.calls
    assert call["endpoint"] == "beta"                               # refusal fallback is on by default
    assert call["betas"] == [claude_client.FALLBACK_BETA] and call["fallbacks"] == "default"
    assert call["model"] == claude_client.DEFAULT_MODEL == "claude-opus-5-5"
    assert call["max_tokens"] == claude_client.MAX_TOKENS
    assert call["output_config"] == {"effort": "high", "format": {"type": "json_schema", "schema": RESPONSE_SCHEMA}}
    assert call["messages"] == [{"role": "user", "content": f"<filing_text>\n{TEXT}\n</filing_text>"}]
    for key in CATEGORIES:
        assert key in call["system"]
    # nothing the chosen model rejects: no sampling parameters, no forced tool call, no thinking budget, no prefill
    assert not {"temperature", "top_p", "top_k", "tool_choice", "tools", "thinking"} & set(call)
    assert reading.model == "claude-opus-5-5"


def test_schema_is_one_the_api_accepts() -> None:
    """Structured outputs need additionalProperties false on every object and every property required."""
    def check(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("type") == "object":
                assert node["additionalProperties"] is False
                assert sorted(node["required"]) == sorted(node["properties"])
            assert not {"minLength", "maxLength", "minimum", "maximum", "minItems"} & set(node)
            for value in node.values():
                check(value)
        elif isinstance(node, list):
            for value in node:
                check(value)

    check(RESPONSE_SCHEMA)
    assert RESPONSE_SCHEMA["properties"]["findings"]["items"]["properties"]["category"]["enum"] == list(CATEGORIES)


def test_model_and_fallback_settings(fake_claude: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PDAPP_CLAUDE_MODEL", "claude-sonnet-5-5")
    monkeypatch.setenv("PDAPP_CLAUDE_FALLBACKS", "off")
    client = fake_claude([reply(), reply()])
    read_filing(TEXT, client=client)
    assert client.calls[0]["endpoint"] == "messages" and client.calls[0]["model"] == "claude-sonnet-5-5"
    assert "betas" not in client.calls[0] and "fallbacks" not in client.calls[0]
    read_filing(TEXT, client=client, model="claude-haiku-5-5")      # an argument wins over the variable
    assert client.calls[1]["model"] == "claude-haiku-5-5"


def test_reply_with_a_thinking_block_first(fake_claude: Any) -> None:
    client = fake_claude([{"text": reply(finding("covenant", COVENANT)), "thinking_first": True}])
    assert read_filing(TEXT, client=client).verified_count == 1


# ---- failures ----------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text", ["", "   \n\t "])
def test_empty_text_is_refused_before_any_call(fake_claude: Any, text: str) -> None:
    client = fake_claude([])
    with pytest.raises(FilingTextError, match="empty"):
        read_filing(text, client=client)
    assert client.calls == []


def test_too_long_text_is_refused_not_cut(fake_claude: Any) -> None:
    client = fake_claude([])
    with pytest.raises(FilingTextError, match="Nothing was sent"):
        read_filing("x" * (MAX_TEXT_CHARS + 1), client=client)
    assert client.calls == []


def test_no_key_is_a_clear_error() -> None:
    with pytest.raises(MissingApiKeyError, match="ANTHROPIC_API_KEY"):
        read_filing(TEXT)


def test_key_is_read_only_from_the_environment_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-placeholder-not-a-key")
    client = claude_client.make_client()
    assert client.api_key == "test-placeholder-not-a-key"
    assert claude_client.api_key_configured()


def test_refusal_and_cut_off_replies(fake_claude: Any) -> None:
    with pytest.raises(ClaudeRefusalError, match="declined"):
        read_filing(TEXT, client=fake_claude([{"text": None, "stop_reason": "refusal"}]))
    with pytest.raises(ClaudeResponseError, match="cut off"):
        read_filing(TEXT, client=fake_claude([{"text": '{"findings": [', "stop_reason": "max_tokens"}]))
    with pytest.raises(ClaudeResponseError, match="not valid JSON"):
        read_filing(TEXT, client=fake_claude(["I could not find anything."]))
    with pytest.raises(ClaudeResponseError, match="no list of findings"):
        read_filing(TEXT, client=fake_claude(['{"result": []}']))
    with pytest.raises(ClaudeResponseError, match="no text"):
        read_filing(TEXT, client=fake_claude([{"text": None}]))


def _status_error(cls: type, status: int) -> Exception:
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    return cls("simulated", response=httpx2.Response(status, request=request), body=None)


@pytest.mark.parametrize("error, status, words", [
    (_status_error(anthropic.AuthenticationError, 401), 401, "ANTHROPIC_API_KEY"),
    (_status_error(anthropic.PermissionDeniedError, 403), 403, "PDAPP_CLAUDE_MODEL"),
    (_status_error(anthropic.NotFoundError, 404), 404, "PDAPP_CLAUDE_MODEL"),
    (_status_error(anthropic.BadRequestError, 400), 400, "PDAPP_CLAUDE_FALLBACKS=off"),
    (_status_error(anthropic.RateLimitError, 429), 429, "rate-limiting"),
    (_status_error(anthropic.InternalServerError, 500), 500, "HTTP 500"),
    (anthropic.APIConnectionError(request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")), None,
     "Could not reach"),
    (anthropic.APITimeoutError(request=httpx2.Request("POST", "https://api.anthropic.com/v1/messages")), None,
     "Could not reach"),
])
def test_api_errors_become_messages_a_person_can_act_on(fake_claude: Any, error: Exception, status: int | None,
                                                         words: str) -> None:
    with pytest.raises(ClaudeRequestError, match=words) as caught:
        read_filing(TEXT, client=fake_claude([error]))
    assert caught.value.status_code == status
