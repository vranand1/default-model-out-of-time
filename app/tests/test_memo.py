"""The credit note: the number guard, the retry, and the template that stands in when a draft cannot be used."""
from __future__ import annotations

import json
from decimal import Decimal
from typing import Any

import anthropic
import httpx2
import pytest

from pdapp import claude_client
from pdapp.memo import (MAX_WORDS, MIN_WORDS, SYSTEM_PROMPT, allowed_numbers, check_note, memo_facts, numbers_in,
                        template_note, write_memo)
from pdapp.model import INPUT_LABELS, Model, ScoreResult

# Made-up round figures, in dollars. Not a real company.
STEADY = {"ta": 5_000_000_000, "tl": 3_000_000_000, "ca": 1_800_000_000, "cl": 1_100_000_000,
          "debt": 1_500_000_000, "oll": 300_000_000, "oll_cur": 60_000_000, "ni": 250_000_000,
          "ni_prev": 200_000_000, "ebit": 450_000_000, "da": 150_000_000, "intexp": 80_000_000}


@pytest.fixture()
def result(model: Model) -> ScoreResult:
    return model.score_items(STEADY)


@pytest.fixture()
def facts(result: ScoreResult, model: Model) -> dict[str, Any]:
    return memo_facts(result, model)


def draft(facts: dict[str, Any], *, extra: str = "", caveat: str = "a research demonstration, not credit advice") -> str:
    """A note of the kind Claude is asked for, written only from the facts."""
    paper = facts["paper_test_results"]
    ranked = sorted(facts["inputs"], key=lambda i: abs(float(i["log_odds_contribution"])), reverse=True)
    lines = [f"{i['input']} {i['effect_on_odds_of_default']} the odds, multiplying them by {i['odds_multiplier']}."
             for i in ranked]
    return (
        f"The model gives this company a {facts['probability_percent']} per cent chance of a default event over the "
        f"next {facts['horizon_months']} months, which is {facts['probability_per_thousand_reports']} in every "
        f"{facts['per']} reports like it. The reports the model was built on averaged "
        f"{facts['average_per_thousand_in_the_reports_the_model_was_built_on']} in {facts['per']}.\n\n"
        + " ".join(lines) + f"{extra}\n\n"
        f"Please read this as {caveat}. When the author tested the model on {paper['test_years']}, the accuracy "
        f"ratio fell to {paper['accuracy_ratio_in_test_years']} ({paper['accuracy_ratio_interval']}) from "
        f"{paper['accuracy_ratio_on_left_out_development_rows']} on left-out development rows, defaults ran at "
        f"{paper['observed_defaults_over_predicted']} times the predicted number, and the calibration slope was "
        f"{paper['calibration_slope']}. The author's conclusion is that the model should be re-estimated before "
        f"anyone relies on it."
    )


# ---- the guard ---------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("text, expected", [
    ("0.65 (0.61 to 0.70)", ["0.65", "0.61", "0.70"]),
    ("7.76 per 1,000 reports", ["7.76", "1000"]),
    ("1,234,567.5 and 12,34", ["1234567.5", "12", "34"]),
    ("the 12-month horizon, 2020-2025", ["12", "2020", "2025"]),
    ("down -0.42, up +0.30, about 3.", ["0.42", "0.30", "3"]),
    ("six inputs and no digits", []),
])
def test_numbers_in(text: str, expected: list[str]) -> None:
    assert numbers_in(text) == [Decimal(value) for value in expected]


def test_allowed_numbers_are_the_ones_written_in_the_facts(facts: dict[str, Any]) -> None:
    allowed = allowed_numbers(facts)
    assert {Decimal("12"), Decimal("6"), Decimal("1000"), Decimal("2020"), Decimal("2025"), Decimal("0.65"),
            Decimal("0.61"), Decimal("0.70"), Decimal("0.745"), Decimal("1.14"), Decimal("0.793")} <= allowed
    assert Decimal(facts["probability_percent"]) in allowed
    assert Decimal("0.80") not in allowed                # the slope rounded differently is a different number
    assert Decimal("2026") not in allowed


def test_guard_accepts_a_note_made_only_of_the_facts(facts: dict[str, Any]) -> None:
    text = draft(facts)
    assert MIN_WORDS <= len(text.split()) <= MAX_WORDS
    assert check_note(text, facts) == []


def test_guard_names_every_number_that_is_not_in_the_facts(facts: dict[str, Any]) -> None:
    text = draft(facts, extra=" Roughly 35 in 100 such firms fail within 8 years.")
    assert check_note(text, facts) == ["numbers that are not in the facts: 100, 35, 8"]


def test_guard_rejects_a_figure_rounded_differently(facts: dict[str, Any]) -> None:
    text = draft(facts).replace(facts["paper_test_results"]["calibration_slope"], "0.8")
    assert check_note(text, facts) == ["numbers that are not in the facts: 0.8"]


def test_guard_checks_length_and_the_required_words(facts: dict[str, Any]) -> None:
    short = "This is a research demonstration, not credit advice."
    assert check_note(short, facts) == [f"8 words; the note must have {MIN_WORDS} to {MAX_WORDS}"]
    long = draft(facts) + " and so on" * 40
    assert any("the note must have" in problem for problem in check_note(long, facts))
    missing = draft(facts, caveat="a demonstration only")
    assert check_note(missing, facts) == ['the words "not credit advice" are missing']
    wrapped = draft(facts, caveat="a research demonstration, not\ncredit   advice")
    assert check_note(wrapped, facts) == []              # a line break inside the phrase does not hide it


# ---- the template ------------------------------------------------------------------------------------------------
def test_template_passes_the_guard_on_every_fixture_row(model: Model, parity_rows: list[dict[str, Any]]) -> None:
    lengths = []
    for row in parity_rows:
        row_facts = memo_facts(model.score_items(row["items"]), model)
        text = template_note(row_facts)
        assert check_note(text, row_facts) == [], row["id"]
        lengths.append(len(text.split()))
    assert MIN_WORDS <= min(lengths) and max(lengths) <= MAX_WORDS


@pytest.mark.parametrize("ratios", [
    {},                                                                                  # every input missing
    {name: -1e9 for name in INPUT_LABELS},                                               # every input at the low end
    {name: 1e9 for name in INPUT_LABELS},                                                # every input at the high end
    {"roa": 0.05},
    {"roa": -0.6, "leverage_xl": 1.4, "ebitda_debt": -0.3, "int_cover": -0.8, "wc_ta": -0.4, "ni_change": -1.0},
])
def test_template_passes_the_guard_at_the_extremes(model: Model, ratios: dict[str, float]) -> None:
    row_facts = memo_facts(model.score(ratios), model)
    text = template_note(row_facts)
    assert check_note(text, row_facts) == []
    assert "not credit advice" in text and "re-estimated before use" in text


def test_template_says_what_is_missing(model: Model) -> None:
    text = template_note(memo_facts(model.score({"roa": 0.05}), model))
    assert "(missing; odds times" in text and "could not be computed" in text
    assert "could not be computed" not in template_note(memo_facts(model.score_items(STEADY), model))


def test_facts_are_text_and_carry_the_papers_figures(facts: dict[str, Any], result: ScoreResult) -> None:
    json.dumps(facts)
    assert facts["paper_test_results"] == {
        "test_years": "2020-2025", "accuracy_ratio_in_test_years": "0.65", "accuracy_ratio_interval": "0.61 to 0.70",
        "accuracy_ratio_on_left_out_development_rows": "0.745", "observed_defaults_over_predicted": "1.14",
        "calibration_slope": "0.793", "conclusion": "the model should be re-estimated before use"}
    assert [i["input"] for i in facts["inputs"]] == [part.label for part in result.inputs]
    assert all(i["group"].endswith(" of 5") for i in facts["inputs"])
    assert not any("," in i["input"] for i in facts["inputs"])   # labels are listed with commas between them


# ---- the writer --------------------------------------------------------------------------------------------------
def test_no_key_gives_the_template_and_no_error(result: ScoreResult, model: Model) -> None:
    memo = write_memo(result, scoring_model=model)
    assert (memo.source, memo.model, memo.attempts) == ("template", None, 0)
    assert memo.problems == ("ANTHROPIC_API_KEY is not set",)
    assert MIN_WORDS <= memo.word_count <= MAX_WORDS
    assert check_note(memo.text, memo_facts(result, model)) == []


def test_template_on_request_never_calls_the_api(result: ScoreResult, model: Model, fake_claude: Any) -> None:
    client = fake_claude([])
    memo = write_memo(result, scoring_model=model, client=client, use_claude=False)
    assert memo.source == "template" and client.calls == []


def test_good_draft_is_used_as_written(result: ScoreResult, model: Model, facts: dict[str, Any],
                                       fake_claude: Any) -> None:
    text = draft(facts)
    client = fake_claude([text])
    memo = write_memo(result, scoring_model=model, client=client)
    assert (memo.text, memo.source, memo.model, memo.attempts, memo.problems) == (
        text, "claude", claude_client.DEFAULT_MODEL, 1, ())
    (call,) = client.calls
    assert call["system"] == SYSTEM_PROMPT
    assert call["output_config"] == {"effort": "medium"}             # prose: no JSON schema
    assert call["messages"][0]["content"] == "Facts:\n" + json.dumps(facts, indent=1)
    assert not {"temperature", "top_p", "top_k", "thinking", "tools"} & set(call)
    assert memo.to_dict() == {"text": text, "source": "claude", "model": claude_client.DEFAULT_MODEL, "attempts": 1,
                              "word_count": len(text.split()), "problems": []}


def test_invented_number_twice_falls_back_to_the_template(result: ScoreResult, model: Model, facts: dict[str, Any],
                                                          fake_claude: Any) -> None:
    bad = draft(facts, extra=" About 35 such companies fail each year.")
    client = fake_claude([bad, bad])
    memo = write_memo(result, scoring_model=model, client=client)
    assert (memo.source, memo.model, memo.attempts) == ("template", None, 2)
    assert memo.text == template_note(facts)
    assert "35 such companies" not in memo.text
    assert memo.problems == ("draft 1 rejected: numbers that are not in the facts: 35",
                             "draft 2 rejected: numbers that are not in the facts: 35")
    assert len(client.calls) == 2                                    # one draft, one retry, and no more
    first, second = (call["messages"][0]["content"] for call in client.calls)
    assert "rejected" not in first
    assert "numbers that are not in the facts: 35" in second         # the retry is told what was wrong
    assert check_note(memo.text, facts) == []


def test_bad_draft_then_good_draft(result: ScoreResult, model: Model, facts: dict[str, Any],
                                   fake_claude: Any) -> None:
    good = draft(facts)
    client = fake_claude([good.replace(facts["paper_test_results"]["calibration_slope"], "0.8"), good])
    memo = write_memo(result, scoring_model=model, client=client)
    assert (memo.text, memo.source, memo.attempts) == (good, "claude", 2)
    assert memo.problems == ("draft 1 rejected: numbers that are not in the facts: 0.8",)


def test_draft_of_the_wrong_length_is_retried(result: ScoreResult, model: Model, facts: dict[str, Any],
                                              fake_claude: Any) -> None:
    client = fake_claude(["Too short, and not credit advice.", draft(facts)])
    memo = write_memo(result, scoring_model=model, client=client)
    assert memo.source == "claude" and memo.attempts == 2
    assert "6 words" in memo.problems[0]


def _rate_limited() -> Exception:
    request = httpx2.Request("POST", "https://api.anthropic.com/v1/messages")
    return anthropic.RateLimitError("simulated", response=httpx2.Response(429, request=request), body=None)


@pytest.mark.parametrize("scripted, words", [
    (_rate_limited(), "rate-limiting"),
    ({"text": None, "stop_reason": "refusal"}, "declined"),
    ({"text": "The model gives", "stop_reason": "max_tokens"}, "cut off"),
])
def test_api_failure_falls_back_to_the_template_at_once(result: ScoreResult, model: Model, facts: dict[str, Any],
                                                        fake_claude: Any, scripted: Any, words: str) -> None:
    client = fake_claude([scripted])
    memo = write_memo(result, scoring_model=model, client=client)
    assert (memo.source, memo.attempts) == ("template", 1)
    assert memo.text == template_note(facts)
    assert len(memo.problems) == 1 and memo.problems[0].startswith("API call failed: ") and words in memo.problems[0]
    assert len(client.calls) == 1                                    # a failed call is not repeated


def test_model_override_reaches_the_request(result: ScoreResult, model: Model, facts: dict[str, Any],
                                            fake_claude: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("PDAPP_CLAUDE_MODEL", "claude-sonnet-5-5")
    client = fake_claude([draft(facts)])
    memo = write_memo(result, scoring_model=model, client=client)
    assert client.calls[0]["model"] == "claude-sonnet-5-5" and memo.model == "claude-sonnet-5-5"
