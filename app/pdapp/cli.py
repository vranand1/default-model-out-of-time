"""Command line: ``python -m pdapp <command>``.

    python -m pdapp score --items items.json          score line items from a JSON file ("-" reads standard input)
    python -m pdapp company --cik 320193              fetch a registrant from the SEC and score it (needs SEC_CONTACT)
    python -m pdapp read-filing --file text.txt       find statements of distress in filing text (needs an API key)
    python -m pdapp memo --items items.json           a short note on the score (template without an API key)
    python -m pdapp serve                             run the web server on 127.0.0.1:8000

Add ``--json`` for machine output and ``-v`` for debug logging. Results go to standard output; log lines and
error messages go to standard error.

Exit codes: 0 success; 2 the input is not usable (bad arguments, file, JSON, line item or CIK); 3 a setting is
missing (SEC_CONTACT, ANTHROPIC_API_KEY, the model files); 4 an outside service failed (the SEC or the Anthropic
API); 1 anything else.
"""
from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Any, Sequence, TextIO

from . import __version__, claude_client
from .caveat import CAVEAT, DEFINITION
from .edgar import fetch_company
from .errors import (ClaudeError, ConfigurationError, EdgarError, FilingTextError, InvalidCikError,
                     InvalidItemsError, ModelFileError, NoAnnualReportError, CompanyNotFoundError, PdAppError)
from .filing_reader import CATEGORIES, FilingReading, read_filing
from .memo import MemoResult, write_memo
from .model import ITEM_LABELS, Model, ScoreResult, format_significant, load_model

logger = logging.getLogger("pdapp.cli")

EXIT_OK, EXIT_ERROR, EXIT_INPUT, EXIT_CONFIG, EXIT_UPSTREAM = 0, 1, 2, 3, 4


class InputFileError(PdAppError):
    """A file given on the command line cannot be read or does not hold what is expected."""


# ---- reading input -----------------------------------------------------------------------------------------------
def _read_text(path: str, what: str) -> str:
    if path == "-":
        return sys.stdin.read()
    try:
        return Path(path).read_text(encoding="utf-8")
    except FileNotFoundError:
        raise InputFileError(f"The {what} file does not exist: {path}") from None
    except (OSError, UnicodeDecodeError) as exc:
        raise InputFileError(f"The {what} file cannot be read ({path}): {exc}") from exc


def load_items(path: str) -> dict[str, Any]:
    """Line items from a JSON file: either the items themselves or an object with an ``items`` key."""
    try:
        document = json.loads(_read_text(path, "items"))
    except json.JSONDecodeError as exc:
        raise InputFileError(f"The items file is not valid JSON ({path}): {exc}") from exc
    if isinstance(document, dict) and isinstance(document.get("items"), dict):
        document = document["items"]
    if not isinstance(document, dict):
        raise InputFileError(
            'The items file must hold a JSON object such as {"ta": 1000, "tl": 600, "ni": 50}. '
            f"Allowed names: {', '.join(ITEM_LABELS)}.")
    return document


# ---- writing output ----------------------------------------------------------------------------------------------
def _num(value: float | None, pattern: str = "{:,.3f}") -> str:
    return "missing" if value is None else pattern.format(value)


def format_score(result: ScoreResult, model: Model) -> str:
    """The score as a small text table, with the caveat."""
    lines = [
        f"12-month probability of a default event: {format_significant(100 * result.probability)}% "
        f"({format_significant(result.per_1000)} per 1,000)",
        f"Average of the reports the model was built on: {format_significant(1000 * model.base_rate)} per 1,000",
        "",
        f"{'Input':<32}{'Ratio':>10}{'Group':>10}{'Transform':>11}{'Coefficient':>13}{'Contribution':>14}",
    ]
    for part in result.inputs:
        group = "missing" if part.group == "missing" else f"{part.group} of {len(model.tables[part.name].groups)}"
        mark = "" if part.out_of_range is None else " *"
        lines.append(f"{part.label:<32}{_num(part.ratio) + mark:>10}{group:>10}{part.transform:>+11.3f}"
                     f"{part.coefficient:>13.3f}{part.contribution:>+14.3f}")
    lines.append(f"{'Constant':<76}{result.constant:>+14.3f}")
    lines.append(f"{'Log-odds (sum)':<76}{result.log_odds:>+14.3f}")
    if any(p.out_of_range for p in result.inputs):
        lines.append("* outside the range of the reports the model was built on; scored as the end group")
    lines += ["", CAVEAT, DEFINITION]
    return "\n".join(lines)


def format_reading(reading: FilingReading) -> str:
    """The filing reader's result as text."""
    lines = [f"Read by {reading.model}. Findings with a quote found in the text: {reading.verified_count}; "
             f"rejected (quote not found): {reading.rejected_count}.", ""]
    for key in CATEGORIES:
        hits = [f for f in reading.findings if f.category == key]
        lines.append(f"[{'x' if hits else ' '}] {key}")
        for finding in hits:
            lines.append(f"      {finding.summary}")
            lines.append(f"      \"{' '.join(finding.quote.split())}\"")
    if reading.rejected:
        lines += ["", "Rejected, do not rely on these (the quote is not in the text as written):"]
        lines += [f"  - {f.category}: {f.summary} ({f.rejection_reason})" for f in reading.rejected]
    lines += ["", "These findings are not part of the model's probability. The summaries are the model's own words; "
                  "the quotes were checked against the text."]
    return "\n".join(lines)


def format_memo(memo: MemoResult) -> str:
    """The note, and who wrote it."""
    writer = memo.model if memo.source == "claude" else "the fixed template"
    lines = [memo.text, "", f"({memo.word_count} words, written by {writer})"]
    lines += [f"  note: {problem}" for problem in memo.problems]
    return "\n".join(lines)


def _emit(out: TextIO, as_json: bool, document: dict[str, Any], text: str) -> None:
    out.write((json.dumps(document, indent=2) if as_json else text) + "\n")


# ---- commands ----------------------------------------------------------------------------------------------------
def _cmd_score(args: argparse.Namespace, out: TextIO) -> int:
    model = load_model(args.model_dir)
    result = model.score_items(load_items(args.items))
    _emit(out, args.json, {"score": result.to_dict(), "caveat": CAVEAT, "definition": DEFINITION},
          format_score(result, model))
    return EXIT_OK


def _cmd_company(args: argparse.Namespace, out: TextIO) -> int:
    model = load_model(args.model_dir)
    company = fetch_company(args.cik)
    result = model.score_items(dict(company.items))
    header = [f"{company.name or 'Name not given'} (CIK {company.cik})",
              f"Fiscal year ended {company.period_end:%Y-%m-%d}, as first reported in form {company.form} "
              f"filed {company.filed:%Y-%m-%d} (filing {company.accn})", ""]
    header += [f"  {ITEM_LABELS[name]:<46}{_num(value, '{:,.0f}'):>22}" for name, value in company.items.items()]
    header += [f"  note: {note}" for note in company.notes] + [""]
    _emit(out, args.json,
          {"company": company.to_dict(), "score": result.to_dict(), "caveat": CAVEAT, "definition": DEFINITION},
          "\n".join(header) + "\n" + format_score(result, model))
    return EXIT_OK


def _cmd_read_filing(args: argparse.Namespace, out: TextIO) -> int:
    reading = read_filing(_read_text(args.file, "filing text"))
    _emit(out, args.json, {"reading": reading.to_dict()}, format_reading(reading))
    return EXIT_OK


def _cmd_memo(args: argparse.Namespace, out: TextIO) -> int:
    model = load_model(args.model_dir)
    result = model.score_items(load_items(args.items))
    memo = write_memo(result, scoring_model=model, use_claude=not args.template)
    _emit(out, args.json, {"memo": memo.to_dict(), "score": result.to_dict(), "caveat": CAVEAT},
          format_memo(memo))
    return EXIT_OK


def _cmd_serve(args: argparse.Namespace, out: TextIO) -> int:
    import uvicorn

    from .server import create_app

    # One line per request comes from the application itself (method, path, status, time; no client address and
    # no body), so uvicorn's own access log is turned off.
    logging.getLogger("pdapp").setLevel(logging.DEBUG if args.verbose else logging.INFO)
    uvicorn.run(create_app(model=load_model(args.model_dir)), host=args.host, port=args.port,
                log_level="debug" if args.verbose else "info", access_log=False)
    return EXIT_OK


# ---- the parser --------------------------------------------------------------------------------------------------
def build_parser() -> argparse.ArgumentParser:
    """The argument parser. ``--json``, ``-v`` and ``--model-dir`` work before or after the command."""
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", default=argparse.SUPPRESS, help="print JSON instead of text")
    common.add_argument("-v", "--verbose", action="store_true", default=argparse.SUPPRESS, help="debug logging")
    common.add_argument("--model-dir", default=argparse.SUPPRESS, metavar="DIR",
                        help="folder with transforms.csv and coefficients.csv (default: the repository's model/)")

    parser = argparse.ArgumentParser(
        prog="python -m pdapp",
        description="A research default model built from public SEC filings. " + CAVEAT)
    parser.add_argument("--version", action="version", version=f"pdapp {__version__}")
    parser.add_argument("--json", action="store_true", help="print JSON instead of text")
    parser.add_argument("-v", "--verbose", action="store_true", help="debug logging")
    parser.add_argument("--model-dir", default=None, metavar="DIR",
                        help="folder with transforms.csv and coefficients.csv (default: the repository's model/)")
    commands = parser.add_subparsers(dest="command", required=True, metavar="command")

    score = commands.add_parser("score", parents=[common], help="score line items from a JSON file")
    score.add_argument("--items", required=True, metavar="FILE", help='JSON file of line items, or "-" for standard input')
    score.set_defaults(run=_cmd_score)

    company = commands.add_parser("company", parents=[common], help="fetch a registrant from the SEC and score it")
    company.add_argument("--cik", required=True, help="the SEC registrant id (CIK), for example 320193")
    company.set_defaults(run=_cmd_company)

    reading = commands.add_parser("read-filing", parents=[common],
                                  help="find statements of distress in filing text, each with a checked quote")
    reading.add_argument("--file", required=True, metavar="FILE", help='text file to read, or "-" for standard input')
    reading.set_defaults(run=_cmd_read_filing)

    memo = commands.add_parser("memo", parents=[common], help="write a short note that explains the score")
    memo.add_argument("--items", required=True, metavar="FILE", help='JSON file of line items, or "-" for standard input')
    memo.add_argument("--template", action="store_true", help="use the fixed template; do not call the Anthropic API")
    memo.set_defaults(run=_cmd_memo)

    serve = commands.add_parser("serve", parents=[common], help="run the web server")
    serve.add_argument("--host", default="127.0.0.1", help="address to listen on (default 127.0.0.1)")
    serve.add_argument("--port", type=int, default=8000, help="port to listen on (default 8000)")
    serve.set_defaults(run=_cmd_serve)
    return parser


def exit_code_for(exc: PdAppError) -> int:
    """The process exit code for one of the package's exceptions."""
    if isinstance(exc, (InputFileError, InvalidItemsError, InvalidCikError, FilingTextError,
                        CompanyNotFoundError, NoAnnualReportError)):
        return EXIT_INPUT
    if isinstance(exc, (ConfigurationError, ModelFileError)):
        return EXIT_CONFIG
    if isinstance(exc, (EdgarError, ClaudeError)):
        return EXIT_UPSTREAM
    return EXIT_ERROR


def main(argv: Sequence[str] | None = None, *, out: TextIO | None = None, err: TextIO | None = None) -> int:
    """Run the command line and return the exit code. ``out`` and ``err`` default to the standard streams."""
    out = out or sys.stdout
    err = err or sys.stderr
    args = build_parser().parse_args(argv)
    logging.basicConfig(level=logging.DEBUG if args.verbose else logging.WARNING, stream=err, force=True,
                        format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    if args.verbose:
        logger.debug("pdapp %s; Claude model %s", __version__, claude_client.model_id())
    try:
        return int(args.run(args, out))
    except PdAppError as exc:
        logger.debug("failed", exc_info=True)
        err.write(f"error: {exc}\n")
        return exit_code_for(exc)
    except KeyboardInterrupt:
        err.write("interrupted\n")
        return 130
    except Exception as exc:  # the last line of defence: a traceback only with -v
        logger.debug("unexpected failure", exc_info=True)
        err.write(f"error: unexpected {type(exc).__name__}: {exc} (run with -v for the traceback)\n")
        return EXIT_ERROR
