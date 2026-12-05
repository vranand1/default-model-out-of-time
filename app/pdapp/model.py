"""The two-stage default model, re-implemented from its two CSV files.

Stage 1 turns each ratio into a "transform value" with a lookup table (``transforms.csv``): the table has a few
groups of equal count, lowest ratio to highest, plus a group for a missing ratio. Stage 2 is a logit that weights
the transform values (``coefficients.csv``).

This module does not import the research scripts. It reproduces three of their functions from the files alone,
and the tests prove that it gives the same numbers:

* ``ratios()`` in ``ratios/build_ratios.py``  ->  :func:`ratios_from_items`
* ``apply_transform()`` in ``model/fit_model.py``  ->  :meth:`TransformTable.lookup`
* ``score()`` and ``p_of()`` in ``model/fit_model.py``  ->  :meth:`Model.score`

Nothing here keeps state between calls: :func:`load_model` returns an immutable :class:`Model`.
"""
from __future__ import annotations

import bisect
import csv
import logging
import math
import numbers
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Final, Mapping

from .errors import InvalidItemsError, ModelFileError

logger = logging.getLogger(__name__)

#: Environment variable that overrides the folder holding ``transforms.csv`` and ``coefficients.csv``.
MODEL_DIR_ENV: Final[str] = "PDAPP_MODEL_DIR"
TRANSFORMS_FILE: Final[str] = "transforms.csv"
COEFFICIENTS_FILE: Final[str] = "coefficients.csv"

#: Transform value of a missing ratio when the table has no missing group (``CONFIG["missing_unseen"]``): average risk.
MISSING_UNSEEN: Final[float] = 0.0

#: The line items the six ratios need, with the words shown to a user. Amounts in one currency unit throughout.
ITEM_LABELS: Final[dict[str, str]] = {
    "ta": "Total assets",
    "tl": "Total liabilities",
    "ca": "Current assets",
    "cl": "Current liabilities",
    "debt": "Borrowings (short-term plus long-term debt)",
    "oll": "Operating lease liabilities (total)",
    "oll_cur": "Operating lease liabilities (current part)",
    "ni": "Net income",
    "ni_prev": "Net income, previous year",
    "ebit": "Operating profit",
    "da": "Depreciation and amortisation",
    "intexp": "Interest expense",
}
ITEM_NAMES: Final[tuple[str, ...]] = tuple(ITEM_LABELS)

#: The model's inputs: a name for a reader, and the formula as ``build_ratios.py`` computes it.
INPUT_LABELS: Final[dict[str, str]] = {
    "roa": "Return on assets",
    "leverage_xl": "Leverage excluding leases",
    "ebitda_debt": "Bounded EBITDA to borrowings",
    "int_cover": "Bounded interest cover",
    "wc_ta": "Working capital to assets",
    "ni_change": "Bounded change in net income",
}
INPUT_FORMULAS: Final[dict[str, str]] = {
    "roa": "net income / (total assets - leases)",
    "leverage_xl": "(total liabilities - leases) / (total assets - leases)",
    "ebitda_debt": "EBITDA / (borrowings + |EBITDA|), EBITDA = operating profit + depreciation and amortisation",
    "int_cover": "operating profit / (interest expense + |operating profit|)",
    "wc_ta": "(current assets - (current liabilities - current leases)) / (total assets - leases)",
    "ni_change": "(net income - previous net income) / (|net income| + |previous net income|)",
}


# ---- stage 1: the lookup table of one ratio ----------------------------------------------------------------------
@dataclass(frozen=True)
class Group:
    """One row of a transform table. ``low`` and ``high`` are ``None`` for the missing group."""

    label: str
    low: float | None
    high: float | None
    rows: int
    flagged: int
    value: float


@dataclass(frozen=True)
class TransformTable:
    """The lookup table of one ratio: value groups from the lowest ratio to the highest, then the missing group.

    ``cuts`` are the boundaries between neighbouring groups: halfway between one group's highest development value
    and the next group's lowest. ``low`` and ``high`` are the ends of the table: the research caps every ratio at
    the 1st and 99th percentiles of the development rows before it builds the table, so the two ends are those
    cut-offs.
    """

    name: str
    groups: tuple[Group, ...]
    missing: Group | None
    cuts: tuple[float, ...]
    low: float
    high: float

    @property
    def missing_value(self) -> float:
        """Transform value of a missing ratio."""
        return self.missing.value if self.missing is not None else MISSING_UNSEEN

    def lookup(self, ratio: float | None) -> Group:
        """Return the group a ratio falls in.

        Boundaries are right-closed: a ratio equal to a boundary goes to the lower group. A ratio beyond either end
        of the table gets the end group. A missing ratio gets the missing group, or a group with the value 0.0
        (average risk) when the development rows had no missing value for this ratio.
        """
        if ratio is None:
            if self.missing is not None:
                return self.missing
            return Group(label="missing", low=None, high=None, rows=0, flagged=0, value=MISSING_UNSEEN)
        return self.groups[bisect.bisect_left(self.cuts, ratio)]


# ---- results -------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class InputContribution:
    """What one input adds to the score."""

    name: str
    label: str
    ratio: float | None          #: the ratio as computed; ``None`` when it cannot be computed
    out_of_range: str | None     #: "below" or "above" when the ratio lies outside the table's range, else ``None``
    group: str                   #: "1" (lowest ratios) to the number of groups, or "missing"
    group_low: float | None
    group_high: float | None
    transform: float             #: the group's transform value (log-odds against the development base rate)
    coefficient: float
    contribution: float          #: coefficient x transform value, in log-odds

    def to_dict(self) -> dict[str, Any]:
        """Plain dictionary, ready for JSON (a missing number is ``None``)."""
        return dict(self.__dict__)


@dataclass(frozen=True)
class ScoreResult:
    """The model's answer for one annual report."""

    probability: float           #: 12-month probability of a default event, between 0 and 1
    log_odds: float              #: constant plus the six contributions
    constant: float
    inputs: tuple[InputContribution, ...]

    @property
    def per_1000(self) -> float:
        """The probability as a number of defaults per 1,000 such reports."""
        return 1000.0 * self.probability

    @property
    def missing_inputs(self) -> tuple[str, ...]:
        """Names of the inputs that could not be computed and so took the missing group."""
        return tuple(i.name for i in self.inputs if i.ratio is None)

    def to_dict(self) -> dict[str, Any]:
        """Plain dictionary, ready for JSON."""
        return {
            "probability": self.probability,
            "probability_pct": 100.0 * self.probability,
            "per_1000": self.per_1000,
            "log_odds": self.log_odds,
            "constant": self.constant,
            "missing_inputs": list(self.missing_inputs),
            "inputs": [i.to_dict() for i in self.inputs],
        }


# ---- stage 2: the model ------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Model:
    """Transform tables and logit coefficients, as read from the two CSV files."""

    constant: float
    inputs: tuple[str, ...]
    coefficients: Mapping[str, float]
    tables: Mapping[str, TransformTable]
    source_dir: Path

    @property
    def development_rows(self) -> int:
        """Rows the tables were learned from (the groups of any one input add up to it)."""
        table = self.tables[self.inputs[0]]
        return sum(g.rows for g in table.groups) + (table.missing.rows if table.missing else 0)

    @property
    def development_flagged(self) -> int:
        """Flagged rows (reports followed by a default event within 365 days) among the development rows."""
        table = self.tables[self.inputs[0]]
        return sum(g.flagged for g in table.groups) + (table.missing.flagged if table.missing else 0)

    @property
    def base_rate(self) -> float:
        """Share of development rows that were flagged."""
        return self.development_flagged / self.development_rows

    def cap_ratios(self, ratios: Mapping[str, float | None]) -> dict[str, float | None]:
        """Clip each ratio to its table's range, as the research does before scoring.

        The research caps every ratio at the 1st and 99th percentiles of the development rows; the two cut-offs are
        the lowest and highest values in the table. Capping never changes a ratio's group, so :meth:`score` gives
        the same answer with or without it.
        """
        clean = _clean_mapping(ratios, self.inputs, "ratio", allow_non_finite=True)
        out: dict[str, float | None] = {}
        for name in self.inputs:
            value = clean[name]
            table = self.tables[name]
            out[name] = None if value is None else min(max(value, table.low), table.high)
        return out

    def score(self, ratios: Mapping[str, float | None]) -> ScoreResult:
        """Score one annual report from its six ratios.

        A ratio that is absent, ``None`` or not a finite number is treated as missing and takes the table's missing
        group, exactly as the research code does.

        Raises:
            InvalidItemsError: a name that is not a model input, or a value that is not a number.
        """
        clean = _clean_mapping(ratios, self.inputs, "ratio", allow_non_finite=True)
        parts: list[InputContribution] = []
        log_odds = self.constant
        for name in self.inputs:
            ratio = clean[name]
            table = self.tables[name]
            group = table.lookup(ratio)
            coefficient = self.coefficients[name]
            contribution = coefficient * group.value
            log_odds += contribution
            out_of_range = None
            if ratio is not None:
                out_of_range = "below" if ratio < table.low else "above" if ratio > table.high else None
            parts.append(InputContribution(
                name=name, label=INPUT_LABELS.get(name, name), ratio=ratio, out_of_range=out_of_range,
                group=group.label, group_low=group.low, group_high=group.high, transform=group.value,
                coefficient=coefficient, contribution=contribution))
        probability = 1.0 / (1.0 + math.exp(-log_odds))
        logger.debug("scored: log-odds %.6f, probability %.6f, missing inputs %s",
                     log_odds, probability, [p.name for p in parts if p.ratio is None])
        return ScoreResult(probability=probability, log_odds=log_odds, constant=self.constant, inputs=tuple(parts))

    def score_items(self, items: Mapping[str, float | None]) -> ScoreResult:
        """Compute the six ratios from line items and score them."""
        return self.score(ratios_from_items(items))

    def to_dict(self) -> dict[str, Any]:
        """The whole model as plain data (this is what the static calculator embeds)."""
        return {
            "constant": self.constant,
            "inputs": list(self.inputs),
            "coefficients": {k: self.coefficients[k] for k in self.inputs},
            "missing_unseen": MISSING_UNSEEN,
            "development_rows": self.development_rows,
            "development_flagged": self.development_flagged,
            "labels": {k: INPUT_LABELS.get(k, k) for k in self.inputs},
            "formulas": {k: INPUT_FORMULAS.get(k, "") for k in self.inputs},
            "tables": {k: _table_dict(self.tables[k]) for k in self.inputs},
        }


def _table_dict(table: TransformTable) -> dict[str, Any]:
    missing = table.missing
    return {
        "groups": [{"label": g.label, "low": g.low, "high": g.high, "rows": g.rows, "flagged": g.flagged,
                    "value": g.value} for g in table.groups],
        "missing": None if missing is None else {"label": "missing", "rows": missing.rows,
                                                 "flagged": missing.flagged, "value": missing.value},
    }


# ---- from line items to ratios ---------------------------------------------------------------------------------
def ratios_from_items(items: Mapping[str, float | None]) -> dict[str, float | None]:
    """The six ratios, computed from line items exactly as ``ratios()`` in ``build_ratios.py`` computes them.

    ``items`` may hold any of the names in :data:`ITEM_NAMES`; an absent name, ``None`` and NaN all mean
    "the report gives no figure". A ratio that cannot be computed is ``None``.

    The rules, as in the research:

    * an empty operating lease liability is read as zero, and leases are taken out of total assets, total
      liabilities and current liabilities;
    * a plain ratio needs a denominator above zero, otherwise it is missing;
    * the three bounded ratios divide by ``bottom + |top|`` and so lie between -1 and 1; they are missing when
      the bottom (borrowings, interest expense) is negative or when both parts are zero;
    * the ratios are returned as computed. The research then caps them at the table's range
      (:meth:`Model.cap_ratios`), which never changes the score.

    Raises:
        InvalidItemsError: an unknown item name, or a value that is not a finite number.
    """
    i = _clean_mapping(items, ITEM_NAMES, "line item", allow_non_finite=False)
    oll = i["oll"] if i["oll"] is not None else 0.0
    oll_cur = i["oll_cur"] if i["oll_cur"] is not None else 0.0
    ta_xl = _sub(i["ta"], oll)
    ebitda = _add(i["ebit"], i["da"])
    ratios = {
        "roa": _div(i["ni"], ta_xl),
        "leverage_xl": _div(_sub(i["tl"], oll), ta_xl),
        "ebitda_debt": _bounded(ebitda, i["debt"]),
        "int_cover": _bounded(i["ebit"], i["intexp"]),
        "wc_ta": _div(_sub(i["ca"], _sub(i["cl"], oll_cur)), ta_xl),
        "ni_change": _div(_sub(i["ni"], i["ni_prev"]), _add(_abs(i["ni"]), _abs(i["ni_prev"]))),
    }
    return {k: (v if v is not None and math.isfinite(v) else None) for k, v in ratios.items()}


def _add(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else a + b


def _sub(a: float | None, b: float | None) -> float | None:
    return None if a is None or b is None else a - b


def _abs(a: float | None) -> float | None:
    return None if a is None else abs(a)


def _div(top: float | None, bottom: float | None) -> float | None:
    """``top / bottom`` where ``bottom > 0``; missing wherever the bottom is zero, negative or missing."""
    if top is None or bottom is None or not bottom > 0:
        return None
    return top / bottom


def _bounded(top: float | None, bottom: float | None) -> float | None:
    """``top / (bottom + |top|)`` for ``bottom >= 0``: between -1 and 1, and +1 or -1 when the bottom is zero."""
    if top is None or bottom is None or not bottom >= 0:
        return None
    return _div(top, bottom + abs(top))


def _clean_mapping(values: Mapping[str, Any], allowed: tuple[str, ...], what: str, *,
                   allow_non_finite: bool) -> dict[str, float | None]:
    """Check names and values; return every allowed name with a float or ``None``."""
    if not isinstance(values, Mapping):
        raise InvalidItemsError(f"Expected a mapping of {what} names to numbers, got {type(values).__name__}.")
    unknown = sorted(str(k) for k in values if k not in allowed)
    if unknown:
        raise InvalidItemsError(
            f"Unknown {what} name(s): {', '.join(unknown)}. Use only: {', '.join(allowed)}.")
    out: dict[str, float | None] = {}
    for name in allowed:
        value = values.get(name)
        if value is None:
            out[name] = None
            continue
        if isinstance(value, bool) or not isinstance(value, numbers.Real):
            raise InvalidItemsError(
                f"The {what} '{name}' must be a number or empty, got {value!r}. "
                "Leave it out (or use null) when the report gives no figure.")
        number = float(value)
        if math.isnan(number):
            out[name] = None
        elif math.isinf(number):
            if not allow_non_finite:
                raise InvalidItemsError(f"The {what} '{name}' must be a finite number, got {value!r}.")
            out[name] = None
        else:
            out[name] = number
    return out


def format_significant(value: float, digits: int = 3) -> str:
    """``value`` to ``digits`` significant digits, never in exponent form (0.0000953 -> "0.0000953")."""
    if value == 0 or not math.isfinite(value):
        return "0" if value == 0 else str(value)
    decimals = max(0, digits - 1 - math.floor(math.log10(abs(value))))
    return f"{value:.{decimals}f}"


# ---- loading -----------------------------------------------------------------------------------------------------
def default_model_dir() -> Path:
    """The repository's ``model/`` folder, found relative to this file (``app/pdapp/`` -> repository root)."""
    return Path(__file__).resolve().parents[2] / "model"


def resolve_model_dir(model_dir: str | os.PathLike[str] | None = None) -> Path:
    """The folder to read: the argument, else the environment variable ``PDAPP_MODEL_DIR``, else the default."""
    if model_dir is not None:
        return Path(model_dir)
    from_env = os.environ.get(MODEL_DIR_ENV, "").strip()
    return Path(from_env) if from_env else default_model_dir()


def load_model(model_dir: str | os.PathLike[str] | None = None) -> Model:
    """Read ``transforms.csv`` and ``coefficients.csv`` and check that they belong together.

    Args:
        model_dir: folder holding the two files. Defaults to ``PDAPP_MODEL_DIR`` or the repository's ``model/``.

    Raises:
        ModelFileError: a file is missing or malformed, or the two files name different inputs.
    """
    folder = resolve_model_dir(model_dir)
    tables = _read_transforms(folder / TRANSFORMS_FILE)
    constant, coefficients = _read_coefficients(folder / COEFFICIENTS_FILE)
    inputs = tuple(coefficients)
    no_table = [k for k in inputs if k not in tables]
    no_coefficient = [k for k in tables if k not in coefficients]
    if no_table or no_coefficient:
        raise ModelFileError(
            f"{TRANSFORMS_FILE} and {COEFFICIENTS_FILE} in {folder} do not describe the same model: "
            f"inputs without a table: {no_table or 'none'}; tables without a coefficient: {no_coefficient or 'none'}. "
            "Re-run model/fit_model.py so that both files come from one fit.")
    logger.info("model loaded from %s: %d inputs (%s)", folder, len(inputs), ", ".join(inputs))
    return Model(constant=constant, inputs=inputs, coefficients=coefficients, tables=tables, source_dir=folder)


def score(ratios: Mapping[str, float | None], model: Model | None = None) -> ScoreResult:
    """Score six ratios. Loads the model from its default place when none is passed."""
    return (model or load_model()).score(ratios)


def score_items(items: Mapping[str, float | None], model: Model | None = None) -> ScoreResult:
    """Score line items. Loads the model from its default place when none is passed."""
    return (model or load_model()).score_items(items)


def _rows_of(path: Path, needed: tuple[str, ...]) -> list[dict[str, str]]:
    try:
        with path.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            rows = list(reader)
            header = reader.fieldnames or []
    except FileNotFoundError:
        raise ModelFileError(
            f"Model file not found: {path}. Point {MODEL_DIR_ENV} (or the model_dir argument) at the folder that "
            f"holds {TRANSFORMS_FILE} and {COEFFICIENTS_FILE}.") from None
    except (OSError, csv.Error, UnicodeDecodeError) as exc:
        raise ModelFileError(f"Cannot read {path}: {exc}") from exc
    lost = [c for c in needed if c not in header]
    if lost:
        raise ModelFileError(f"{path} lacks the column(s) {', '.join(lost)}; found {', '.join(header) or 'no header'}.")
    if not rows:
        raise ModelFileError(f"{path} has a header but no rows.")
    return rows


def _number(text: str, path: Path, what: str) -> float:
    try:
        value = float(text)
    except (TypeError, ValueError):
        raise ModelFileError(f"{path}: {what} is not a number: {text!r}.") from None
    if not math.isfinite(value):
        raise ModelFileError(f"{path}: {what} is not finite: {text!r}.")
    return value


def _read_transforms(path: Path) -> dict[str, TransformTable]:
    rows = _rows_of(path, ("input", "group", "low", "high", "rows", "flagged", "value"))
    by_input: dict[str, list[dict[str, str]]] = {}
    for row in rows:
        by_input.setdefault(row["input"].strip(), []).append(row)
    tables: dict[str, TransformTable] = {}
    for name, lines in by_input.items():
        groups: list[Group] = []
        bounds: list[tuple[float, float]] = []
        missing: Group | None = None
        for line in lines:
            label = line["group"].strip()
            where = f"input '{name}', group '{label}'"
            value = _number(line["value"], path, f"{where}: value")
            count = int(_number(line["rows"], path, f"{where}: rows"))
            flagged = int(_number(line["flagged"], path, f"{where}: flagged"))
            if not line["low"].strip() and not line["high"].strip():
                if missing is not None:
                    raise ModelFileError(f"{path}: input '{name}' has more than one missing group.")
                missing = Group(label="missing", low=None, high=None, rows=count, flagged=flagged, value=value)
                continue
            low = _number(line["low"], path, f"{where}: low")
            high = _number(line["high"], path, f"{where}: high")
            if low > high or (bounds and low <= bounds[-1][1]):
                raise ModelFileError(
                    f"{path}: {where}: groups must run from the lowest ratio to the highest without overlap.")
            groups.append(Group(label=label, low=low, high=high, rows=count, flagged=flagged, value=value))
            bounds.append((low, high))
        if not groups:
            raise ModelFileError(f"{path}: input '{name}' has no value group.")
        cuts = tuple((a[1] + b[0]) / 2 for a, b in zip(bounds, bounds[1:]))
        tables[name] = TransformTable(name=name, groups=tuple(groups), missing=missing, cuts=cuts,
                                      low=bounds[0][0], high=bounds[-1][1])
    return tables


def _read_coefficients(path: Path) -> tuple[float, dict[str, float]]:
    rows = _rows_of(path, ("term", "coefficient"))
    constant: float | None = None
    coefficients: dict[str, float] = {}
    for row in rows:
        term = row["term"].strip()
        value = _number(row["coefficient"], path, f"term '{term}': coefficient")
        if term == "const":
            constant = value
        elif term in coefficients:
            raise ModelFileError(f"{path}: the term '{term}' appears twice.")
        else:
            coefficients[term] = value
    if constant is None:
        raise ModelFileError(f"{path} has no 'const' term.")
    if not coefficients:
        raise ModelFileError(f"{path} has a constant but no input.")
    return constant, coefficients
