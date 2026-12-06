"""A short plain-English credit note that explains one score.

Claude writes the note from a small table of facts: the probability, what each input does to the odds, and the
paper's own test results. The facts are rounded here, once, and passed as text, so the note and the guard see
the same figures.

The note is guarded in code before anyone reads it. A draft is accepted only if

* every number in it is one of the numbers in the facts (as rounded there),
* it has 120 to 180 words, and
* it says, in those words, that this is "not credit advice".

A draft that fails is sent back once with the reasons. If the second draft fails too, or the API cannot be used
(no key, an error, a refusal), the note is written by a fixed template from the same facts. The template needs
no API key and passes the same guard. Numbers spelled out as words ("six") are not checked.
"""
from __future__ import annotations

import json
import logging
import math
import re
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Final

from . import claude_client
from .caveat import PAPER
from .errors import ClaudeError, MissingApiKeyError
from .model import Model, ScoreResult, format_significant, load_model

logger = logging.getLogger(__name__)

MIN_WORDS: Final[int] = 120
MAX_WORDS: Final[int] = 180
REQUIRED_PHRASE: Final[str] = "not credit advice"
MAX_ATTEMPTS: Final[int] = 2          # one draft, one retry
EFFORT: Final[str] = "medium"

_NUMBER: Final[re.Pattern[str]] = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?")

SYSTEM_PROMPT: Final[str] = (
    "You write short notes that explain the output of a statistical default model to a reader who knows "
    "business but not statistics. The model is a research demonstration built from public SEC filings; its "
    "author tested it on later years, where its ranking weakened and refitting did not restore it, so the note must not "
    "read as a recommendation.\n\n"
    "The user's message holds the facts as JSON. Write one note of 130 to 170 words in plain English: two or "
    "three short paragraphs, no heading, no list, no markdown. Say what probability the model gives and how it "
    "compares with the average of the reports the model was built on. Say which inputs raise the odds of default "
    "and which lower them, and by how much, starting with the ones that matter most; the odds multiplier is the "
    "easiest figure for a reader (above 1 raises the odds, below 1 lowers them). Mention any input that was "
    "missing. Close with the caveats: say that this is a research demonstration, not credit advice (use the "
    "words \"not credit advice\"), and give the paper's test results from the facts.\n\n"
    "A program checks the note before anyone reads it and rejects it if it contains any number that is not in "
    "the facts, written as it is written there. So do not round, convert, add or subtract the figures, and do "
    "not introduce dates, counts or other numbers of your own. Reply with the note only."
)


@dataclass(frozen=True)
class MemoResult:
    """A credit note and how it was produced."""

    text: str
    source: str                      #: "claude" or "template"
    model: str | None                #: the Claude model that wrote the note; ``None`` for the template
    attempts: int                    #: drafts requested from Claude (0, 1 or 2)
    problems: tuple[str, ...] = ()   #: why drafts were rejected, or why the template was used

    @property
    def word_count(self) -> int:
        """Number of words in the note."""
        return len(self.text.split())

    def to_dict(self) -> dict[str, Any]:
        """Plain dictionary, ready for JSON."""
        return {"text": self.text, "source": self.source, "model": self.model, "attempts": self.attempts,
                "word_count": self.word_count, "problems": list(self.problems)}


# ---- the facts ---------------------------------------------------------------------------------------------------
def memo_facts(result: ScoreResult, scoring_model: Model) -> dict[str, Any]:
    """The figures a note may use, rounded once and written as text."""
    inputs = []
    for part in result.inputs:
        table = scoring_model.tables[part.name]
        effect = "raises" if part.contribution > 0 else "lowers" if part.contribution < 0 else "no effect"
        inputs.append({
            "input": part.label,
            "value": "missing" if part.ratio is None else f"{part.ratio:.2f}",
            "group": "missing" if part.group == "missing" else f"{part.group} of {len(table.groups)}",
            "effect_on_odds_of_default": effect,
            "odds_multiplier": f"{math.exp(part.contribution):.2f}",
            "log_odds_contribution": f"{part.contribution:+.2f}",
        })
    return {
        "horizon_months": "12",
        "number_of_inputs": str(len(result.inputs)),
        "probability_percent": format_significant(100.0 * result.probability),
        "probability_per_thousand_reports": format_significant(result.per_1000),
        "per": "1,000",
        "average_per_thousand_in_the_reports_the_model_was_built_on": format_significant(1000.0 * scoring_model.base_rate),
        "default_event_means": "bankruptcy, receivership, or assignment for the benefit of creditors, "
                               "after the filing date of the annual report",
        "inputs": inputs,
        "paper_test_results": {
            "test_years": str(PAPER["test_years"]),
            "accuracy_ratio_in_test_years": f"{PAPER['accuracy_ratio_test']:.3f}",
            "accuracy_ratio_interval": f"{PAPER['accuracy_ratio_test_low']:.3f} to "
                                       f"{PAPER['accuracy_ratio_test_high']:.3f}",
            "accuracy_ratio_on_left_out_development_rows": f"{PAPER['accuracy_ratio_development_left_out']:.3f}",
            "observed_defaults_over_predicted": f"{PAPER['level_observed_over_predicted']:.2f}",
            "calibration_slope": f"{PAPER['calibration_slope']:.3f}",
            "conclusion": "refitting on later years barely restored its ranking",
        },
    }


# ---- the guard ---------------------------------------------------------------------------------------------------
def numbers_in(text: str) -> list[Decimal]:
    """Every number written with digits in ``text``, without sign and without thousands separators."""
    return [Decimal(token.replace(",", "")) for token in _NUMBER.findall(text)]


def _strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, dict):
        return [s for v in value.values() for s in _strings(v)]
    if isinstance(value, (list, tuple)):
        return [s for v in value for s in _strings(v)]
    return []


def allowed_numbers(facts: dict[str, Any]) -> set[Decimal]:
    """The numbers a note may contain: those that appear in the values of the facts."""
    return {n for text in _strings(facts) for n in numbers_in(text)}


def check_note(text: str, facts: dict[str, Any]) -> list[str]:
    """Reasons to reject a note; an empty list means it passes."""
    problems: list[str] = []
    allowed = allowed_numbers(facts)
    strangers = sorted({str(n) for n in numbers_in(text) if n not in allowed})
    if strangers:
        problems.append("numbers that are not in the facts: " + ", ".join(strangers))
    words = len(text.split())
    if not MIN_WORDS <= words <= MAX_WORDS:
        problems.append(f"{words} words; the note must have {MIN_WORDS} to {MAX_WORDS}")
    if REQUIRED_PHRASE not in " ".join(text.lower().split()):
        problems.append(f'the words "{REQUIRED_PHRASE}" are missing')
    return problems


# ---- the template ------------------------------------------------------------------------------------------------
def _lower_first(label: str) -> str:
    """A label for the middle of a sentence: first letter lowered, unless the first word is an acronym."""
    return label if label[:2].isupper() else label[:1].lower() + label[1:]


def template_note(facts: dict[str, Any]) -> str:
    """A note written by a fixed template from the facts. Always passes :func:`check_note`."""
    def listed(effect: str) -> list[str]:
        return [f"{_lower_first(i['input'])} ({i['value']}; odds times {i['odds_multiplier']})"
                for i in facts["inputs"] if i["effect_on_odds_of_default"] == effect]

    up, down, flat = listed("raises"), listed("lowers"), listed("no effect")
    paper = facts["paper_test_results"]
    sentences = [
        f"The model puts the {facts['horizon_months']}-month probability of a default event at "
        f"{facts['probability_percent']} per cent, or {facts['probability_per_thousand_reports']} per {facts['per']} "
        f"reports like this one; the average for the reports it was built on was "
        f"{facts['average_per_thousand_in_the_reports_the_model_was_built_on']} per {facts['per']}.",
        ("Inputs that raise the odds of default: " + ", ".join(up) + ".") if up
        else "No input raises the odds of default.",
        ("Inputs that lower them: " + ", ".join(down) + ".") if down else "No input lowers them.",
    ]
    if flat:
        sentences.append("No effect: " + ", ".join(flat) + ".")
    if any(i["value"] == "missing" for i in facts["inputs"]):
        sentences.append("Inputs marked missing could not be computed and took the model's value for a missing figure.")
    sentences.append("A default event means bankruptcy, receivership or an assignment for the benefit of creditors "
                     "after the report is filed.")
    sentences.append(
        f"This is a research demonstration, not credit advice. In the paper's own test on {paper['test_years']} "
        f"the accuracy ratio was {paper['accuracy_ratio_in_test_years']} ({paper['accuracy_ratio_interval']}), "
        f"against {paper['accuracy_ratio_on_left_out_development_rows']} on left-out development rows; defaults "
        f"ran at {paper['observed_defaults_over_predicted']} times the predicted number and the calibration slope "
        f"was {paper['calibration_slope']}. " + paper["conclusion"].capitalize() + ".")
    return " ".join(sentences)


# ---- the writer --------------------------------------------------------------------------------------------------
def write_memo(result: ScoreResult, *, scoring_model: Model | None = None, client: Any | None = None,
               use_claude: bool = True, claude_model: str | None = None) -> MemoResult:
    """Write a note of 120 to 180 words that explains ``result``.

    Claude writes it when a client or ``ANTHROPIC_API_KEY`` is available and ``use_claude`` is true; every draft
    goes through :func:`check_note`. On a second failed draft, on any API error, or with no key, the fixed
    template is used instead. This function therefore always returns a note and never raises for a missing key.

    Args:
        result: the score to explain.
        scoring_model: the model that produced it (for the development average); loaded when omitted.
        client: an Anthropic client to reuse; one is made from ``ANTHROPIC_API_KEY`` when omitted.
        use_claude: pass ``False`` to get the template note without calling the API.
        claude_model: a Claude model id for this call.
    """
    facts = memo_facts(result, scoring_model or load_model())
    if not use_claude:
        return MemoResult(text=template_note(facts), source="template", model=None, attempts=0,
                          problems=("the template was requested",))
    if client is None:
        try:
            client = claude_client.make_client()
        except MissingApiKeyError:
            logger.info("no API key: the note is written by the template")
            return MemoResult(text=template_note(facts), source="template", model=None, attempts=0,
                              problems=(f"{claude_client.API_KEY_ENV} is not set",))

    facts_json = json.dumps(facts, indent=1)
    problems: list[str] = []
    attempts = 0
    feedback = ""
    for attempt in range(1, MAX_ATTEMPTS + 1):
        attempts = attempt
        try:
            reply = claude_client.complete(client, system=SYSTEM_PROMPT, effort=EFFORT, model=claude_model,
                                           user=f"Facts:\n{facts_json}{feedback}")
        except ClaudeError as exc:
            logger.warning("the note could not be written by Claude (%s): using the template", exc)
            problems.append(f"API call failed: {exc}")
            break
        found = check_note(reply.text, facts)
        if not found:
            logger.info("note written by %s on attempt %d", reply.model, attempt)
            return MemoResult(text=reply.text, source="claude", model=reply.model, attempts=attempts,
                              problems=tuple(problems))
        logger.warning("draft %d rejected: %s", attempt, "; ".join(found))
        problems.append(f"draft {attempt} rejected: " + "; ".join(found))
        feedback = ("\n\nA previous draft was rejected by the checking program for these reasons: "
                    + "; ".join(found) + ". Write the note again so that it passes.")
    return MemoResult(text=template_note(facts), source="template", model=None, attempts=attempts,
                      problems=tuple(problems))
