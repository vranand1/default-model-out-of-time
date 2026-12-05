"""Build ``tests/fixtures/parity_rows.json``: development rows of the research output, for the parity tests.

    python tools/build_fixture.py --research-dir PATH/TO/RESEARCH/FOLDER

The research folder is the one that holds ``ratios/ratios.parquet``, ``model/scored.parquet`` and
``panel/data/panel.parquet`` (in the public repository: its root). The script only reads.

What goes into the fixture, for each sampled row:

* ``tags``       the statement tags of the row that the line items are read from (panel columns);
* ``prev_tags``  the two net-income tags of the registrant's previous fiscal year, as first reported
                 (the panel row 330 to 400 days earlier), which the research reads for the change in net income;
* ``items``      the research line items (``item_*`` columns) plus ``ni_prev``;
* ``raw_ratios`` the six ratios as computed (``raw_*`` columns);
* ``ratios``     the six ratios after the research cut-offs (the model's inputs);
* ``transform``, ``log_odds``, ``pd``   the research transform values, score and probability.

The seal. Only rows with ``split == "development"`` are read past the first filter, and the default flag column is
never loaded: no flag of any row, and no figure of a gap or test row, can reach the fixture.

The sample is drawn with a fixed seed. A few small strata are taken first so that every branch of the arithmetic
is exercised (every row with a lease figure; rows with each input missing, below and above the table's range;
zero and negative borrowings and interest; derived liabilities; amended and transition reports), then the rest is
a simple random sample of the remaining development rows.

Before writing, the script checks the package against every development row, not only the sampled ones,
and prints the largest differences.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pyarrow.parquet as pq

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

from pdapp.edgar import ITEM_TAGS, items_from_tags  # noqa: E402
from pdapp.model import ITEM_NAMES, load_model, ratios_from_items  # noqa: E402

logger = logging.getLogger("build_fixture")

SEED = 20261205
N_ROWS = 300
ID_COLUMNS = ["cik", "period_end"]
ITEMS_IN_PARQUET = [n for n in ITEM_NAMES if n != "ni_prev"]


def _clean(value: object) -> float | None:
    """A float, or None for an empty cell (JSON has no NaN)."""
    if value is None:
        return None
    number = float(value)  # type: ignore[arg-type]
    return None if math.isnan(number) else number


def load_development_rows(research: Path) -> pd.DataFrame:
    """Development rows with tags, items, ratios, the research score, and the previous year's net-income tags."""
    ratios_path = research / "ratios" / "ratios.parquet"
    scored_path = research / "model" / "scored.parquet"
    panel_path = research / "panel" / "data" / "panel.parquet"
    model = load_model()
    inputs = list(model.inputs)

    available = set(pq.read_schema(ratios_path).names)
    tags = [t for t in ITEM_TAGS if t in available]
    columns = (ID_COLUMNS + ["form", "split"] + tags + [f"item_{n}" for n in ITEMS_IN_PARQUET]
               + ["item_tl_derived", "item_ebit_sub"] + [f"raw_{k}" for k in inputs] + inputs)
    rows = pd.read_parquet(ratios_path, columns=columns)                 # the default flag is not in `columns`
    rows = rows[rows["split"] == "development"].reset_index(drop=True)

    scored = pd.read_parquet(scored_path, columns=ID_COLUMNS + ["split", "score", "pd"] + [f"T_{k}" for k in inputs])
    scored = scored[scored["split"] == "development"].drop(columns="split")
    rows = rows.merge(scored, on=ID_COLUMNS, how="left", validate="one_to_one")
    if rows["pd"].isna().any():
        raise SystemExit("A development row of ratios.parquet has no probability in scored.parquet.")

    # the previous fiscal year as first reported: the registrant's panel row 330 to 400 days earlier
    panel = pd.read_parquet(panel_path, columns=ID_COLUMNS + ["NetIncomeLoss", "ProfitLoss"])
    panel = panel.sort_values(ID_COLUMNS).reset_index(drop=True)
    gap = (panel["period_end"] - panel.groupby("cik")["period_end"].shift(1)).dt.days
    previous = panel.groupby("cik")[["NetIncomeLoss", "ProfitLoss"]].shift(1).where(gap.between(330, 400))
    previous.columns = ["prev_NetIncomeLoss", "prev_ProfitLoss"]
    panel = pd.concat([panel[ID_COLUMNS], previous], axis=1)
    rows = rows.merge(panel, on=ID_COLUMNS, how="left", validate="one_to_one")
    rows["item_ni_prev"] = rows["prev_NetIncomeLoss"].fillna(rows["prev_ProfitLoss"])
    rows = rows.sort_values(ID_COLUMNS).reset_index(drop=True)
    rows.attrs["tags"] = tags
    rows.attrs["inputs"] = inputs
    return rows


def record(row: pd.Series, tags: list[str], inputs: list[str]) -> dict:
    """One fixture entry."""
    return {
        "id": f"{row['cik']}|{row['period_end']:%Y-%m-%d}",
        "form": row["form"],
        "tags": {t: float(row[t]) for t in tags if not pd.isna(row[t])},
        "prev_tags": {t: float(row[f"prev_{t}"]) for t in ("NetIncomeLoss", "ProfitLoss")
                      if not pd.isna(row[f"prev_{t}"])},
        "items": {n: _clean(row[f"item_{n}"]) for n in ITEM_NAMES},
        "item_flags": {"tl_derived": bool(row["item_tl_derived"] == 1), "ebit_sub": bool(row["item_ebit_sub"] == 1)},
        "raw_ratios": {k: _clean(row[f"raw_{k}"]) for k in inputs},
        "ratios": {k: _clean(row[k]) for k in inputs},
        "transform": {k: float(row[f"T_{k}"]) for k in inputs},
        "log_odds": float(row["score"]),
        "pd": float(row["pd"]),
    }


def check_all(rows: pd.DataFrame) -> dict[str, float]:
    """Largest difference between the package and the research over every development row."""
    model = load_model()
    tags, inputs = rows.attrs["tags"], rows.attrs["inputs"]
    worst = {"items": 0.0, "raw_ratios": 0.0, "capped_ratios": 0.0, "log_odds": 0.0, "pd": 0.0}
    mismatched_missing = 0
    for _, row in rows.iterrows():
        entry = record(row, tags, inputs)
        mine = ratios_from_items(entry["items"])
        capped = model.cap_ratios(mine)
        result = model.score(mine)
        derived = items_from_tags(entry["tags"], entry["prev_tags"])
        for group, got, want in (("items", derived, entry["items"]), ("raw_ratios", mine, entry["raw_ratios"]),
                                 ("capped_ratios", capped, entry["ratios"])):
            for key, expected in want.items():
                value = got[key]
                if (value is None) != (expected is None):
                    mismatched_missing += 1
                elif value is not None:
                    scale = max(1.0, abs(expected)) if group == "items" else 1.0
                    worst[group] = max(worst[group], abs(value - expected) / scale)
        worst["log_odds"] = max(worst["log_odds"], abs(result.log_odds - entry["log_odds"]))
        worst["pd"] = max(worst["pd"], abs(result.probability - entry["pd"]))
    worst["mismatched_missing"] = float(mismatched_missing)
    return worst


def sample(rows: pd.DataFrame, n: int, seed: int) -> tuple[pd.DataFrame, dict[str, int]]:
    """A stratified sample with a fixed seed: small strata first, then a simple random sample."""
    model = load_model()
    inputs = rows.attrs["inputs"]
    rng = np.random.default_rng(seed)
    chosen: list[int] = []
    counts: dict[str, int] = {}

    def take(name: str, mask: pd.Series, k: int | None) -> None:
        pool = [i for i in rows.index[mask.to_numpy()] if i not in set(chosen)]
        picked = pool if k is None or len(pool) <= k else sorted(rng.choice(pool, size=k, replace=False).tolist())
        chosen.extend(picked)
        counts[name] = len(picked)

    take("lease figure present", rows["item_oll"].notna() | rows["item_oll_cur"].notna(), None)
    for k in inputs:
        table = model.tables[k]
        take(f"{k} missing", rows[f"raw_{k}"].isna(), 4)
        take(f"{k} below the table's range", rows[f"raw_{k}"] < table.low, 4)
        take(f"{k} above the table's range", rows[f"raw_{k}"] > table.high, 4)
    take("borrowings zero", rows["item_debt"] == 0, 4)
    take("borrowings negative", rows["item_debt"] < 0, 4)
    take("interest expense zero", rows["item_intexp"] == 0, 4)
    take("interest expense negative", rows["item_intexp"] < 0, 4)
    take("total liabilities derived", rows["item_tl_derived"] == 1, 4)
    take("operating profit substituted", rows["item_ebit_sub"] == 1, 4)
    take("amended or transition report", rows["form"] != "10-K", 4)
    n_missing = rows[[f"raw_{k}" for k in inputs]].isna().sum(axis=1)
    take("all six inputs present", n_missing == 0, 10)
    take("three or more inputs missing", n_missing >= 3, 6)
    take("simple random sample of the rest", pd.Series(True, index=rows.index), n - len(chosen))
    if len(chosen) != n or len(set(chosen)) != n:
        raise SystemExit(f"Expected {n} distinct rows, drew {len(set(chosen))}.")
    return rows.loc[sorted(chosen)], counts


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--research-dir", required=True, type=Path,
                        help="folder holding ratios/ratios.parquet, model/scored.parquet and panel/data/panel.parquet")
    parser.add_argument("--out", type=Path, default=APP_DIR / "tests" / "fixtures" / "parity_rows.json")
    parser.add_argument("--rows", type=int, default=N_ROWS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--skip-full-check", action="store_true", help="do not check every development row first")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    rows = load_development_rows(args.research_dir)
    logger.info("development rows: %d", len(rows))
    full_check: dict[str, float] | None = None
    if not args.skip_full_check:
        full_check = check_all(rows)
        logger.info("largest differences over all %d development rows: %s", len(rows), full_check)
    picked, counts = sample(rows, args.rows, args.seed)
    tags, inputs = rows.attrs["tags"], rows.attrs["inputs"]
    entries = [record(row, tags, inputs) for _, row in picked.iterrows()]
    document = {
        "meta": {
            "what": "Development rows (split == development) of the research output, for the parity tests.",
            "built": dt.date.today().isoformat(),
            "built_by": "tools/build_fixture.py",
            "seed": args.seed,
            "rows": len(entries),
            "development_rows_in_source": int(len(rows)),
            "strata": counts,
            "rows_with_input_missing": {k: sum(e["raw_ratios"][k] is None for e in entries) for k in inputs},
            "full_check_largest_differences": full_check,
            "note": "No default flag is stored. ratios = raw_ratios after the research cut-offs.",
        },
        "rows": entries,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(document, indent=1) + "\n", encoding="utf-8")
    logger.info("wrote %s: %d rows; strata %s", args.out.name, len(entries), counts)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
