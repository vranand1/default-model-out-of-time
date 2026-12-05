"""The scoring rules one at a time: group boundaries, missing values, the range, the ratio repairs, the loader."""
from __future__ import annotations

import csv
import json
import math
import sys
from pathlib import Path

import pytest

import pdapp
from pdapp.errors import InvalidItemsError, ModelFileError
from pdapp.model import (ITEM_NAMES, MISSING_UNSEEN, Model, format_significant, load_model, ratios_from_items,
                         score, score_items)

from conftest import APP_DIR, REPO_DIR

EXAMPLE = {"ta": 1000, "tl": 600, "ca": 400, "cl": 250, "debt": 300, "ni": 50, "ni_prev": 40, "ebit": 90,
           "da": 30, "intexp": 15}


# ---- the lookup table --------------------------------------------------------------------------------------------
def test_boundary_is_halfway_and_right_closed(model: Model) -> None:
    for name in model.inputs:
        table = model.tables[name]
        for lower, upper, cut in zip(table.groups, table.groups[1:], table.cuts):
            assert cut == (lower.high + upper.low) / 2
            assert table.lookup(cut) is lower                               # equal to the boundary: lower group
            assert table.lookup(math.nextafter(cut, math.inf)) is upper     # just above it: upper group
            assert table.lookup(lower.high) is lower and table.lookup(upper.low) is upper


def test_beyond_the_ends_takes_the_end_group(model: Model) -> None:
    for name in model.inputs:
        table = model.tables[name]
        assert table.lookup(table.low - 1e6) is table.groups[0]
        assert table.lookup(table.high + 1e6) is table.groups[-1]
    result = model.score({"roa": -50.0, "leverage_xl": 900.0})
    by_name = {part.name: part for part in result.inputs}
    assert (by_name["roa"].group, by_name["roa"].out_of_range) == ("1", "below")
    assert (by_name["leverage_xl"].group, by_name["leverage_xl"].out_of_range) == ("5", "above")
    inside = model.score({"roa": 0.05})
    assert inside.inputs[0].out_of_range is None


@pytest.mark.parametrize("empty", [None, float("nan"), float("inf"), float("-inf"), "absent"])
def test_missing_ratio_takes_the_missing_group(model: Model, empty: object) -> None:
    ratios = {} if empty == "absent" else {name: empty for name in model.inputs}
    result = model.score(ratios)                                            # type: ignore[arg-type]
    assert result.missing_inputs == model.inputs
    for part in result.inputs:
        assert part.group == "missing" and part.ratio is None
        assert part.transform == model.tables[part.name].missing.value      # type: ignore[union-attr]
    expected = model.constant + sum(model.coefficients[k] * model.tables[k].missing.value   # type: ignore[union-attr]
                                    for k in model.inputs)
    assert result.log_odds == pytest.approx(expected, abs=1e-12)


def test_table_without_a_missing_group_gives_average_risk(tmp_path: Path) -> None:
    """The research rule: where the development rows had no missing value, a missing ratio gets 0.0."""
    (tmp_path / "transforms.csv").write_text(
        "input,group,low,high,rows,flagged,value\nx,1,0.0,1.0,50,1,-0.5\nx,2,2.0,3.0,50,3,0.7\n", encoding="utf-8")
    (tmp_path / "coefficients.csv").write_text("term,coefficient\nconst,-3.0\nx,2.0\n", encoding="utf-8")
    small = load_model(tmp_path)
    assert small.tables["x"].missing is None and small.tables["x"].missing_value == MISSING_UNSEEN == 0.0
    assert small.score({}).log_odds == -3.0
    assert small.score({"x": 1.5}).log_odds == pytest.approx(-3.0 + 2.0 * -0.5)     # on the boundary: lower group
    assert small.score({"x": 1.5000001}).log_odds == pytest.approx(-3.0 + 2.0 * 0.7)
    assert small.base_rate == 4 / 100


# ---- the score ---------------------------------------------------------------------------------------------------
def test_score_is_constant_plus_coefficient_times_transform(model: Model) -> None:
    result = model.score_items(EXAMPLE)
    for part in result.inputs:
        assert part.contribution == part.coefficient * part.transform
        assert part.coefficient == model.coefficients[part.name]
    assert result.log_odds == pytest.approx(result.constant + sum(p.contribution for p in result.inputs), abs=1e-12)
    assert result.probability == pytest.approx(1 / (1 + math.exp(-result.log_odds)), abs=1e-15)
    assert result.per_1000 == 1000 * result.probability
    assert json.loads(json.dumps(result.to_dict()))["probability"] == result.probability


def test_score_against_an_independent_reading_of_the_csv_files(model: Model) -> None:
    """A second, deliberately naive implementation (linear scan of the CSV rows) gives the same number."""
    ratios = ratios_from_items(EXAMPLE)
    with (REPO_DIR / "model" / "coefficients.csv").open(newline="") as handle:
        coefficient = {row["term"]: float(row["coefficient"]) for row in csv.DictReader(handle)}
    with (REPO_DIR / "model" / "transforms.csv").open(newline="") as handle:
        table_rows = list(csv.DictReader(handle))
    z = coefficient["const"]
    for name, ratio in ratios.items():
        groups = [r for r in table_rows if r["input"] == name and r["low"] != ""]
        chosen = groups[-1]
        for this, following in zip(groups, groups[1:]):
            if ratio <= (float(this["high"]) + float(following["low"])) / 2:
                chosen = this
                break
        z += coefficient[name] * float(chosen["value"])
    assert model.score(ratios).log_odds == pytest.approx(z, abs=1e-12)


def test_module_level_helpers_load_the_default_model(model: Model) -> None:
    assert score_items(EXAMPLE).probability == model.score_items(EXAMPLE).probability
    assert score(ratios_from_items(EXAMPLE)).probability == model.score_items(EXAMPLE).probability
    assert pdapp.score_items(EXAMPLE, model).log_odds == model.score_items(EXAMPLE).log_odds


def test_base_rate_comes_from_the_tables(model: Model) -> None:
    assert (model.development_rows, model.development_flagged) == (28093, 218)
    for name in model.inputs:                       # every input's groups add up to the same sample
        table = model.tables[name]
        assert sum(g.rows for g in table.groups) + table.missing.rows == 28093      # type: ignore[union-attr]
    assert format_significant(1000 * model.base_rate) == "7.76"


# ---- from line items to ratios -----------------------------------------------------------------------------------
def test_plain_example() -> None:
    assert ratios_from_items(EXAMPLE) == pytest.approx({
        "roa": 0.05, "leverage_xl": 0.6, "ebitda_debt": 120 / 420, "int_cover": 90 / 105, "wc_ta": 0.15,
        "ni_change": 10 / 90})


def test_leases_are_taken_out_of_assets_liabilities_and_current_liabilities() -> None:
    with_leases = ratios_from_items({**EXAMPLE, "oll": 200, "oll_cur": 50})
    assert with_leases["roa"] == pytest.approx(50 / 800)
    assert with_leases["leverage_xl"] == pytest.approx(400 / 800)
    assert with_leases["wc_ta"] == pytest.approx((400 - (250 - 50)) / 800)
    # an empty lease figure is read as no lease; an empty current part likewise
    assert ratios_from_items({**EXAMPLE, "oll": None}) == ratios_from_items(EXAMPLE)
    assert ratios_from_items({**EXAMPLE, "oll": 200})["wc_ta"] == pytest.approx(150 / 800)


def test_denominator_must_be_above_zero() -> None:
    assert ratios_from_items({**EXAMPLE, "ta": 0})["roa"] is None
    assert ratios_from_items({**EXAMPLE, "ta": 100, "oll": 100})["leverage_xl"] is None      # assets less leases = 0
    assert ratios_from_items({**EXAMPLE, "ta": 100, "oll": 150})["wc_ta"] is None            # ... or negative
    assert ratios_from_items({"ni": 0, "ni_prev": 0})["ni_change"] is None                   # 0 / 0


def test_bounded_ratios() -> None:
    def one(**changes: float | None) -> dict[str, float | None]:
        return ratios_from_items({**EXAMPLE, **changes})

    assert one(debt=0)["ebitda_debt"] == 1.0                    # no borrowings, positive EBITDA: the upper limit
    assert one(debt=0, ebit=-200)["ebitda_debt"] == -1.0        # no borrowings, negative EBITDA: the lower limit
    assert one(debt=0, ebit=-30)["ebitda_debt"] is None         # EBITDA exactly zero and no borrowings: 0 / 0
    assert one(debt=-1)["ebitda_debt"] is None                  # negative borrowings: not a figure to divide by
    assert one(intexp=0)["int_cover"] == 1.0
    assert one(intexp=-5)["int_cover"] is None
    assert one(ebit=-90)["int_cover"] == pytest.approx(-90 / 105)
    assert one(da=None)["ebitda_debt"] is None                  # EBITDA needs both parts
    assert one(ni=-50, ni_prev=40)["ni_change"] == -1.0         # profit to loss: the lower limit
    assert one(ni=50, ni_prev=-40)["ni_change"] == 1.0
    for value in ratios_from_items({**EXAMPLE, "ebit": 1e300, "da": 1e300}).values():
        assert value is None or math.isfinite(value)


def test_missing_items_make_missing_ratios() -> None:
    assert ratios_from_items({}) == dict.fromkeys(["roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta",
                                                   "ni_change"])
    assert ratios_from_items({**EXAMPLE, "ni_prev": float("nan")})["ni_change"] is None
    only_assets = ratios_from_items({"ta": 100.0})
    assert all(v is None for v in only_assets.values())


@pytest.mark.parametrize("bad, message", [
    ({"total_assets": 5}, "Unknown line item"),
    ({"ta": "1000"}, "must be a number"),
    ({"ta": True}, "must be a number"),
    ({"ta": float("inf")}, "finite"),
    ([1, 2, 3], "mapping"),
])
def test_unusable_items_are_refused_with_a_reason(bad: object, message: str) -> None:
    with pytest.raises(InvalidItemsError, match=message):
        ratios_from_items(bad)                                  # type: ignore[arg-type]


def test_unknown_ratio_name_is_refused(model: Model) -> None:
    with pytest.raises(InvalidItemsError, match="neg_equity"):
        model.score({"neg_equity": 1.0})


def test_item_names_are_the_documented_twelve() -> None:
    assert ITEM_NAMES == ("ta", "tl", "ca", "cl", "debt", "oll", "oll_cur", "ni", "ni_prev", "ebit", "da", "intexp")


# ---- the loader --------------------------------------------------------------------------------------------------
def test_model_has_the_six_inputs_in_the_paper(model: Model) -> None:
    assert model.inputs == ("roa", "leverage_xl", "ebitda_debt", "int_cover", "wc_ta", "ni_change")
    assert all(len(model.tables[k].groups) == 5 and model.tables[k].missing is not None for k in model.inputs)


def test_model_dir_from_the_environment(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("PDAPP_MODEL_DIR", str(tmp_path))
    with pytest.raises(ModelFileError, match="PDAPP_MODEL_DIR"):
        load_model()
    assert load_model(REPO_DIR / "model").inputs                # an explicit argument wins over the variable


def test_broken_model_files_are_reported(tmp_path: Path) -> None:
    transforms = "input,group,low,high,rows,flagged,value\nx,1,0.0,1.0,50,1,-0.5\nx,missing,,,5,0,0.1\n"
    (tmp_path / "transforms.csv").write_text(transforms, encoding="utf-8")
    with pytest.raises(ModelFileError, match="not found"):
        load_model(tmp_path)
    (tmp_path / "coefficients.csv").write_text("term,coefficient\nconst,-3\ny,1\n", encoding="utf-8")
    with pytest.raises(ModelFileError, match="do not describe the same model"):
        load_model(tmp_path)
    (tmp_path / "coefficients.csv").write_text("term,coefficient\nx,1\n", encoding="utf-8")
    with pytest.raises(ModelFileError, match="const"):
        load_model(tmp_path)
    (tmp_path / "coefficients.csv").write_text("term,coefficient\nconst,-3\nx,abc\n", encoding="utf-8")
    with pytest.raises(ModelFileError, match="not a number"):
        load_model(tmp_path)
    (tmp_path / "coefficients.csv").write_text("term,coefficient\nconst,-3\nx,1\n", encoding="utf-8")
    (tmp_path / "transforms.csv").write_text(transforms + "x,2,0.5,2.0,50,1,0.3\n", encoding="utf-8")
    with pytest.raises(ModelFileError, match="without overlap"):
        load_model(tmp_path)
    (tmp_path / "transforms.csv").write_text("input,group,low\nx,1,0\n", encoding="utf-8")
    with pytest.raises(ModelFileError, match="lacks the column"):
        load_model(tmp_path)


def test_package_does_not_import_the_research_scripts() -> None:
    """The scoring is re-implemented from the two CSV files; the research code is never loaded."""
    assert not {"fit_model", "build_ratios", "build_panel"} & set(sys.modules)
    for path in (APP_DIR / "pdapp").glob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "import fit_model" not in source and "import build_ratios" not in source, path.name
        assert "sys.path" not in source, path.name


@pytest.mark.parametrize("value, text", [(0.0000953, "0.0000953"), (4.2149, "4.21"), (42.149, "42.1"),
                                          (1000.0, "1000"), (7.7599, "7.76"), (0.0, "0")])
def test_format_significant(value: float, text: str) -> None:
    assert format_significant(value) == text
