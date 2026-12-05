"""Parity with the research output on 300 development rows.

The fixture holds, for each row, what the research scripts computed: the line items, the six ratios as computed
and after the cut-offs, the transform values, the score and the probability. These tests recompute all of it
with the package, which never imports those scripts, and require agreement to 1e-9.
"""
from __future__ import annotations

import csv
import math
from typing import Any

import pytest

from pdapp.edgar import items_from_tags
from pdapp.model import ITEM_NAMES, Model, ratios_from_items

from conftest import REPO_DIR

TOLERANCE = 1e-9


def assert_same(got: dict[str, float | None], want: dict[str, float | None], where: str) -> None:
    """Same names, same missing values, and numbers within the tolerance."""
    assert set(got) == set(want), where
    for name, expected in want.items():
        value = got[name]
        if expected is None:
            assert value is None, f"{where}: {name} should be missing, got {value}"
        else:
            assert value is not None, f"{where}: {name} is missing, expected {expected}"
            assert math.isclose(value, expected, rel_tol=TOLERANCE, abs_tol=TOLERANCE), \
                f"{where}: {name} = {value!r}, research {expected!r}"


def test_fixture_is_300_development_rows_with_missing_inputs(parity: dict[str, Any], model: Model) -> None:
    rows = parity["rows"]
    assert len(rows) == 300
    assert len({row["id"] for row in rows}) == 300
    assert "development" in parity["meta"]["what"]
    assert "default_flag" not in str(rows[0].keys())
    for name in model.inputs:                       # every input is missing in some rows and present in others
        missing = sum(row["raw_ratios"][name] is None for row in rows)
        assert 0 < missing < len(rows), name
    assert sum(row["items"]["oll"] is not None for row in rows) >= 10      # the lease adjustment is exercised
    assert all(set(row["items"]) == set(ITEM_NAMES) for row in rows)


def test_every_group_of_every_table_is_reached(parity_rows: list[dict[str, Any]], model: Model) -> None:
    for name in model.inputs:
        seen = {model.score(row["raw_ratios"]).inputs[model.inputs.index(name)].group for row in parity_rows}
        expected = {g.label for g in model.tables[name].groups} | {"missing"}
        assert seen == expected, name


def test_ratios_from_items_equal_the_research_ratios_as_computed(parity_rows: list[dict[str, Any]]) -> None:
    for row in parity_rows:
        assert_same(ratios_from_items(row["items"]), row["raw_ratios"], row["id"])


def test_capped_ratios_equal_the_research_model_inputs(parity_rows: list[dict[str, Any]], model: Model) -> None:
    """The research caps each ratio at its cut-offs before scoring; cap_ratios does the same from the table's range."""
    changed = 0
    for row in parity_rows:
        raw = ratios_from_items(row["items"])
        capped = model.cap_ratios(raw)
        assert_same(capped, row["ratios"], row["id"])
        changed += capped != raw
    assert changed > 20          # the fixture really holds rows beyond the cut-offs


def test_table_range_is_the_research_cut_offs(model: Model) -> None:
    """The ends of each lookup table are the cut-offs that ratios/build_ratios.py wrote to cut_offs.csv."""
    with (REPO_DIR / "ratios" / "cut_offs.csv").open(newline="", encoding="utf-8") as handle:
        cut_offs = {row[""]: (float(row["low"]), float(row["high"])) for row in csv.DictReader(handle)}
    for name in model.inputs:
        assert (model.tables[name].low, model.tables[name].high) == cut_offs[name], name


def test_transform_values_equal_the_research_transform_values(parity_rows: list[dict[str, Any]], model: Model) -> None:
    for row in parity_rows:
        result = model.score(ratios_from_items(row["items"]))
        got = {part.name: part.transform for part in result.inputs}
        assert_same(got, row["transform"], row["id"])


def test_probability_equals_the_research_probability(parity_rows: list[dict[str, Any]], model: Model) -> None:
    worst = 0.0
    for row in parity_rows:
        result = model.score_items(row["items"])
        worst = max(worst, abs(result.probability - row["pd"]))
        assert abs(result.probability - row["pd"]) <= TOLERANCE, row["id"]
        assert abs(result.log_odds - row["log_odds"]) <= TOLERANCE, row["id"]
    assert worst <= 1e-12        # in practice the agreement is at the last bits of a double


def test_capping_never_changes_the_score(parity_rows: list[dict[str, Any]], model: Model) -> None:
    for row in parity_rows:
        raw = ratios_from_items(row["items"])
        assert model.score(raw).log_odds == model.score(model.cap_ratios(raw)).log_odds, row["id"]
        assert model.score(row["ratios"]).log_odds == model.score(raw).log_odds, row["id"]


def test_items_from_tags_equal_the_research_line_items(parity_rows: list[dict[str, Any]]) -> None:
    """The tag-to-item mapping used for SEC data gives the research line items on the same statement tags."""
    derived = substituted = 0
    for row in parity_rows:
        assert_same(items_from_tags(row["tags"], row["prev_tags"]), row["items"], row["id"])
        derived += row["item_flags"]["tl_derived"]
        substituted += row["item_flags"]["ebit_sub"]
    assert derived > 10 and substituted >= 4       # both fallbacks are exercised


def test_from_tags_to_probability(parity_rows: list[dict[str, Any]], model: Model) -> None:
    """The whole chain, statement tags to probability, against the research probability."""
    for row in parity_rows:
        result = model.score_items(items_from_tags(row["tags"], row["prev_tags"]))
        assert result.probability == pytest.approx(row["pd"], abs=TOLERANCE), row["id"]
