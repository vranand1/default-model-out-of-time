"""The command line: what it prints, where it prints it, and the exit code for each kind of failure."""
from __future__ import annotations

import io
import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from pdapp import cli
from pdapp.edgar import company_items
from pdapp.errors import EdgarUnavailableError
from pdapp.model import INPUT_LABELS, Model

from conftest import APP_DIR, SETTINGS
from test_memo import STEADY


def run(*argv: str) -> tuple[int, str, str]:
    """Run the command line in this process; return the exit code and what went to each stream."""
    out, err = io.StringIO(), io.StringIO()
    code = cli.main(list(argv), out=out, err=err)
    return code, out.getvalue(), err.getvalue()


@pytest.fixture()
def items_file(tmp_path: Path) -> str:
    path = tmp_path / "items.json"
    path.write_text(json.dumps(STEADY), encoding="utf-8")
    return str(path)


def write(tmp_path: Path, name: str, text: str) -> str:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return str(path)


# ---- score -------------------------------------------------------------------------------------------------------
def test_score_prints_a_table_and_the_caveat(items_file: str, model: Model) -> None:
    code, out, err = run("score", "--items", items_file)
    assert (code, err) == (0, "")
    assert out.startswith("12-month probability of a default event: ")
    for label in INPUT_LABELS.values():
        assert label in out
    assert "Research demonstration, not credit advice." in out and "not the ranking" in out
    assert "0.654 (0.606 to 0.701)" in out


def test_score_json_matches_the_model(items_file: str, model: Model) -> None:
    code, out, _ = run("score", "--items", items_file, "--json")
    document = json.loads(out)
    assert code == 0 and document["score"] == model.score_items(STEADY).to_dict()
    assert "not credit advice" in document["caveat"]
    assert run("--json", "score", "--items", items_file)[1] == out       # the flag works on either side


def test_score_matches_the_research_rows(tmp_path: Path, parity_rows: list[dict[str, Any]]) -> None:
    for row in parity_rows[::30]:
        path = write(tmp_path, "row.json", json.dumps({"items": row["items"]}))   # the wrapped form is accepted too
        code, out, _ = run("score", "--items", path, "--json")
        assert code == 0 and abs(json.loads(out)["score"]["probability"] - row["pd"]) <= 1e-9, row["id"]


def test_items_from_standard_input(monkeypatch: pytest.MonkeyPatch, model: Model) -> None:
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps({"ta": 1000, "tl": 600})))
    code, out, _ = run("score", "--items", "-", "--json")
    assert code == 0 and json.loads(out)["score"]["missing_inputs"] == ["roa", "ebitda_debt", "int_cover", "wc_ta",
                                                                         "ni_change"]


@pytest.mark.parametrize("text, words", [
    (None, "does not exist"),
    ('{"ta": 1000,', "not valid JSON"),
    ("[1, 2, 3]", "must hold a JSON object"),
    ('{"ta": 1000, "revenue": 5}', "Unknown line item name(s): revenue. Use only: ta, tl"),
    ('{"ta": "a lot"}', "must be a number or empty"),
    ('{"ta": true}', "must be a number or empty"),
])
def test_unusable_items_exit_2_with_a_message(tmp_path: Path, text: str | None, words: str) -> None:
    path = str(tmp_path / "absent.json") if text is None else write(tmp_path, "bad.json", text)
    code, out, err = run("score", "--items", path)
    assert (code, out) == (2, "")
    assert err.startswith("error: ") and words in err and "Traceback" not in err


def test_bad_arguments_exit_2() -> None:
    for argv in (["score"], ["nothing"], []):
        with pytest.raises(SystemExit) as caught:
            cli.main(argv, out=io.StringIO(), err=io.StringIO())
        assert caught.value.code == 2


def test_missing_model_files_exit_3(items_file: str, tmp_path: Path) -> None:
    code, _, err = run("score", "--items", items_file, "--model-dir", str(tmp_path))
    assert code == 3 and "transforms.csv" in err


def test_verbose_logs_to_standard_error_only(items_file: str) -> None:
    code, out, err = run("-v", "score", "--items", items_file)
    assert code == 0 and "DEBUG pdapp.cli: pdapp " in err and "claude-opus-5-5" in err
    assert "DEBUG" not in out


# ---- company -----------------------------------------------------------------------------------------------------
def test_company_without_a_contact_exits_3() -> None:
    code, out, err = run("company", "--cik", "320193")
    assert (code, out) == (3, "") and "SEC_CONTACT" in err


def test_company_with_a_bad_id_exits_2(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SEC_CONTACT", "unit-test contact")
    code, _, err = run("company", "--cik", "apple")
    assert code == 2 and "for example 320193" in err


def test_company_output(monkeypatch: pytest.MonkeyPatch, companyfacts: dict[str, Any], model: Model) -> None:
    monkeypatch.setattr(cli, "fetch_company", lambda cik: company_items(companyfacts, cik))
    code, out, _ = run("company", "--cik", "9999999")
    assert code == 0
    assert "Example Widgets Corp" in out and "(CIK 0009999999)" in out
    assert "Fiscal year ended 2024-12-31, as first reported in form 10-K filed 2025-02-25" in out
    assert "5,000,000,000" in out and "note: Total liabilities were derived" in out
    assert "not credit advice" in out
    document = json.loads(run("company", "--cik", "9999999", "--json")[1])
    assert document["company"]["items"]["ni_prev"] == 180_000_000
    assert document["score"] == model.score_items(document["company"]["items"]).to_dict()


def test_sec_failure_exits_4(monkeypatch: pytest.MonkeyPatch) -> None:
    def fail(cik: str) -> None:
        raise EdgarUnavailableError("The SEC did not answer usefully after 4 attempts.")

    monkeypatch.setattr(cli, "fetch_company", fail)
    code, _, err = run("company", "--cik", "320193")
    assert code == 4 and err == "error: The SEC did not answer usefully after 4 attempts.\n"


# ---- read-filing -------------------------------------------------------------------------------------------------
FILING = "Our recurring losses raise substantial doubt about our ability to continue as a going concern.\n"


def test_read_filing_without_a_key_exits_3(tmp_path: Path) -> None:
    code, out, err = run("read-filing", "--file", write(tmp_path, "text.txt", FILING))
    assert (code, out) == (3, "") and "ANTHROPIC_API_KEY" in err


def test_read_filing_input_problems_exit_2(tmp_path: Path) -> None:
    assert run("read-filing", "--file", str(tmp_path / "absent.txt"))[0] == 2
    code, _, err = run("read-filing", "--file", write(tmp_path, "empty.txt", "\n\n"))
    assert code == 2 and "empty" in err


def test_read_filing_output(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_claude: Any) -> None:
    quote = "raise substantial doubt about our ability to continue as a going concern"
    answer = json.dumps({"findings": [
        {"category": "going_concern", "summary": "Management doubts the company can continue.", "quote": quote},
        {"category": "missed_payment", "summary": "An interest payment was missed.",
         "quote": "We did not make the interest payment due in March."}]})
    monkeypatch.setattr("pdapp.claude_client.make_client", lambda: fake_claude([answer, answer]))
    path = write(tmp_path, "text.txt", FILING)
    code, out, _ = run("read-filing", "--file", path)
    assert code == 0
    assert "Findings with a quote found in the text: 1; rejected (quote not found): 1." in out
    assert "[x] going_concern" in out and "[ ] missed_payment" in out and f'"{quote}"' in out
    assert "Rejected, do not rely on these" in out
    reading = json.loads(run("read-filing", "--file", path, "--json")[1])["reading"]
    assert (reading["verified_count"], reading["rejected_count"]) == (1, 1)


def test_api_failure_exits_4(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fake_claude: Any) -> None:
    monkeypatch.setattr("pdapp.claude_client.make_client",
                        lambda: fake_claude([{"text": None, "stop_reason": "refusal"}]))
    code, _, err = run("read-filing", "--file", write(tmp_path, "text.txt", FILING))
    assert code == 4 and "declined" in err


# ---- memo --------------------------------------------------------------------------------------------------------
def test_memo_without_a_key_uses_the_template(items_file: str) -> None:
    code, out, err = run("memo", "--items", items_file)
    assert (code, err) == (0, "")
    assert "not credit advice" in out and "written by the fixed template" in out
    assert "note: ANTHROPIC_API_KEY is not set" in out
    document = json.loads(run("memo", "--items", items_file, "--template", "--json")[1])
    assert document["memo"]["source"] == "template" and 120 <= document["memo"]["word_count"] <= 180
    assert document["memo"]["problems"] == ["the template was requested"]
    assert "not credit advice" in document["caveat"]


# ---- the files the README's quick start uses ---------------------------------------------------------------------
def test_example_files_work(monkeypatch: pytest.MonkeyPatch, fake_claude: Any) -> None:
    code, out, _ = run("score", "--items", str(APP_DIR / "examples" / "items.json"))
    assert code == 0 and "per 1,000" in out and "missing" not in out
    quote = ("These conditions raise substantial doubt about our ability to continue as a going concern within one "
             "year after the date these financial statements are issued.")      # spans two line breaks in the file
    answer = json.dumps({"findings": [{"category": "going_concern", "summary": "Going-concern doubt.", "quote": quote}]})
    monkeypatch.setattr("pdapp.claude_client.make_client", lambda: fake_claude([answer]))
    code, out, _ = run("read-filing", "--file", str(APP_DIR / "examples" / "filing_text.txt"))
    assert code == 0 and "[x] going_concern" in out and "rejected (quote not found): 0" in out


# ---- as a program ------------------------------------------------------------------------------------------------
def test_python_dash_m_pdapp(items_file: str, tmp_path: Path, model: Model) -> None:
    env = {name: value for name, value in os.environ.items() if name not in SETTINGS}

    def program(*argv: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, "-m", "pdapp", *argv], cwd=APP_DIR, env=env, capture_output=True,
                              text=True, timeout=120, check=False)

    done = program("score", "--items", items_file, "--json")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["score"]["probability"] == model.score_items(STEADY).probability
    missing = program("score", "--items", str(tmp_path / "absent.json"))
    assert missing.returncode == 2 and missing.stdout == "" and missing.stderr.startswith("error: ")
    assert program("company", "--cik", "320193").returncode == 3         # no contact set: no request is made
    assert program("--version").stdout.startswith("pdapp ")
