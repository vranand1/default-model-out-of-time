"""Generate the static calculator, ``calculator/index.html``, from the model's two CSV files.

    python tools/build_calculator.py            # write calculator/index.html, dated today
    python tools/build_calculator.py --check    # exit 1 if the page no longer matches the CSV files

The page is one file with inline CSS and JavaScript and no build step. This script fills three things into
``tools/calculator_template.html``:

* the transform tables and coefficients, as JSON read by the page (from ``model/transforms.csv`` and
  ``model/coefficients.csv``, through the same loader the Python package uses);
* the scoring code, copied from ``tools/calculator_core.js`` (the JavaScript parity test runs this copy);
* the caveat and definition, from ``pdapp/caveat.py``, and the date of generation.

The page is copied into a Jekyll site, so the script refuses to write a page that contains the two character
sequences Liquid treats as markup.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import logging
import re
import sys
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP_DIR))

from pdapp.caveat import CAVEAT_DETAIL, DEFINITION, POPULATION  # noqa: E402
from pdapp.model import Model, load_model  # noqa: E402

logger = logging.getLogger("build_calculator")

TEMPLATE = APP_DIR / "tools" / "calculator_template.html"
CORE_JS = APP_DIR / "tools" / "calculator_core.js"
OUTPUT = APP_DIR / "calculator" / "index.html"
LIQUID_MARKERS = ("{" + "{", "{" + "%")           # written apart so this file passes the same check
# The three links at the top of the page. They are the only links that leave it.
ARTICLE_URL = "https://vranand1.github.io/2026/12/05/default-model-three-data-traps.html"
PAPER_URL = "https://vranand1.github.io/Download/default-model-out-of-time.pdf"
REPO_URL = "https://github.com/vranand1/default-model-out-of-time"
MODEL_BLOCK = re.compile(r'<script type="application/json" id="pd-model">(.*?)</script>', re.S)
CORE_BLOCK = re.compile(r"/\* PDCALC-CORE-BEGIN \*/.*?/\* PDCALC-CORE-END \*/", re.S)


def model_json(model: Model) -> str:
    """The model as compact JSON that is safe inside a script element."""
    return json.dumps(model.to_dict(), separators=(",", ":"), allow_nan=False).replace("</", "<\\/")


def render(model: Model, generated: dt.date) -> str:
    """The whole page as text."""
    core = CORE_JS.read_text(encoding="utf-8").strip()
    if not CORE_BLOCK.fullmatch(core):
        raise SystemExit(f"{CORE_JS.name} must begin and end with the PDCALC-CORE markers.")
    replacements = {
        "__CAVEAT_DETAIL__": html.escape(CAVEAT_DETAIL, quote=False),
        "__DEFINITION__": html.escape(DEFINITION, quote=False),
        "__POPULATION__": html.escape(POPULATION, quote=False),
        "__GENERATED_ISO__": generated.isoformat(),
        "__GENERATED_DATE__": f"{generated.day} {generated:%B %Y}",
        "__DEVELOPMENT_ROWS__": f"{model.development_rows:,}",
        "__DEVELOPMENT_FLAGGED__": f"{model.development_flagged:,}",
        "__ARTICLE_URL__": html.escape(ARTICLE_URL),
        "__PAPER_URL__": html.escape(PAPER_URL),
        "__REPO_URL__": html.escape(REPO_URL),
        "__MODEL_JSON__": model_json(model),
        "__CORE_JS__": core,
    }
    page = TEMPLATE.read_text(encoding="utf-8")
    for token, value in replacements.items():
        if token not in page:
            raise SystemExit(f"The template has no {token} token.")
        page = page.replace(token, value)
    left = sorted(set(re.findall(r"__[A-Z_]+__", page)))
    if left:
        raise SystemExit(f"Tokens left unfilled in the page: {', '.join(left)}")
    for marker in LIQUID_MARKERS:
        if marker in page:
            where = page.count("\n", 0, page.index(marker)) + 1
            raise SystemExit(f"The page contains {marker!r} (line {where}), which Jekyll would read as Liquid markup. "
                             "Rewrite that line of the template or of the core script.")
    return page


def embedded_model(page: str) -> dict:
    """The model data found in a generated page."""
    match = MODEL_BLOCK.search(page)
    if not match:
        raise SystemExit("The page holds no model data block.")
    return json.loads(match.group(1))


def embedded_core(page: str) -> str:
    """The scoring code found in a generated page."""
    match = CORE_BLOCK.search(page)
    if not match:
        raise SystemExit("The page holds no scoring code block.")
    return match.group(0)


def is_current(model: Model, output: Path = OUTPUT) -> bool:
    """True when the page on disk holds this model's data and the current scoring code."""
    if not output.exists():
        return False
    page = output.read_text(encoding="utf-8")
    return (embedded_model(page) == json.loads(model_json(model))
            and embedded_core(page) == CORE_JS.read_text(encoding="utf-8").strip())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--model-dir", default=None, help="folder with the two CSV files (default: the repository's model/)")
    parser.add_argument("--out", type=Path, default=OUTPUT, help="where to write the page")
    parser.add_argument("--date", type=dt.date.fromisoformat, default=None,
                        help="generation date to print on the page, YYYY-MM-DD (default: today)")
    parser.add_argument("--check", action="store_true", help="write nothing; exit 1 if the page is out of date")
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    model = load_model(args.model_dir)
    if args.check:
        current = is_current(model, args.out)
        logger.info("%s is %s", args.out.name, "up to date" if current else "OUT OF DATE: run tools/build_calculator.py")
        return 0 if current else 1
    page = render(model, args.date or dt.date.today())
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(page, encoding="utf-8")
    logger.info("wrote %s (%d bytes) from %s", args.out.name, len(page.encode("utf-8")), model.source_dir.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
