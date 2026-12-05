"""The caveat that travels with every probability, and the paper's own test results it rests on.

The numbers are the paper's (see the repository's post): they are stated here once so that the command line,
the web server, the note writer and the static calculator all print the same words.
"""
from __future__ import annotations

from typing import Final

#: Results of the paper's out-of-time test. Keys are stable; values are as printed in the paper.
PAPER: Final[dict[str, float | str]] = {
    "test_years": "2020-2025",
    "accuracy_ratio_test": 0.65,
    "accuracy_ratio_test_low": 0.61,
    "accuracy_ratio_test_high": 0.70,
    "accuracy_ratio_development_left_out": 0.745,
    "level_observed_over_predicted": 1.14,
    "calibration_slope": 0.793,
}

CAVEAT_SHORT: Final[str] = "Research demonstration, not credit advice."

#: The paper's test results in one sentence, and its conclusion.
CAVEAT_DETAIL: Final[str] = (
    "In the paper's own out-of-time test (2020-2025) the model's accuracy ratio was 0.65 (0.61 to 0.70), against "
    "0.745 on left-out development rows; observed defaults were 1.14 times the predicted number and the "
    "calibration slope was 0.793. The paper concludes that the model should be re-estimated before use."
)

#: The full caveat: printed wherever a probability is shown.
CAVEAT: Final[str] = f"{CAVEAT_SHORT} {CAVEAT_DETAIL}"

DEFINITION: Final[str] = (
    "The probability is the 12-month probability that a default event (bankruptcy, receivership, or assignment "
    "for the benefit of creditors) follows the filing date of an annual report."
)

POPULATION: Final[str] = (
    "The model was estimated on annual reports that non-financial SEC registrants with total assets of at least "
    "1 million US dollars filed from 2012 to 2018."
)
