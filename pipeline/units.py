"""One unit per lab test.

Conversions are `value * factor + offset`. Tests that are not listed here keep
the unit most often used for them in the folder, and any other unit is rejected
rather than guessed.
"""

from collections import Counter
from collections.abc import Iterable
from typing import NamedTuple

# Different spellings of the same unit.
SPELLINGS = {
    "[iu]/l": "U/L", "iu/l": "U/L", "u/l": "U/L",
    "k/ul": "10*3/uL", "10^3/ul": "10*3/uL",
    "mmhg": "mm[Hg]", "ng/dl": "ng/dL", "g/dl": "g/dL", "mg/dl": "mg/dL",
    "percent": "%", "mmol/mol{hb}": "mmol/mol",
}


class LabTest(NamedTuple):
    unit: str
    conversions: dict[str, tuple[float, float]] = {}
    plausible: tuple[float, float] | None = None  # in the standard unit


_GLUCOSE = LabTest("mg/dL", {"mmol/L": (18.016, 0)})
_CREATININE = LabTest("mg/dL", {"umol/L": (1 / 88.42, 0)})
_CHOLESTEROL = LabTest("mg/dL", {"mmol/L": (38.67, 0)})
_CALCIUM = LabTest("mg/dL", {"mmol/L": (4.008, 0)})
_UREA = LabTest("mg/dL", {"mmol/L": (2.801, 0)})
_PROTEIN = LabTest("g/dL", {"g/L": (0.1, 0)}, plausible=(0, 20))

LAB_TESTS: dict[str, LabTest] = {
    # HbA1c: IFCC (mmol/mol) to NGSP (%), the official master equation.
    "4548-4": LabTest("%", {"mmol/mol": (0.09148, 2.152)}, plausible=(1, 25)),
    "2339-0": _GLUCOSE, "2345-7": _GLUCOSE,
    "38483-4": _CREATININE, "2160-0": _CREATININE,
    "2093-3": _CHOLESTEROL, "18262-6": _CHOLESTEROL, "2085-9": _CHOLESTEROL,
    "2571-8": LabTest("mg/dL", {"mmol/L": (88.57, 0)}),
    "49765-1": _CALCIUM, "17861-6": _CALCIUM,
    "6299-2": _UREA, "3094-0": _UREA,
    "2885-2": _PROTEIN, "10834-0": _PROTEIN, "1751-7": _PROTEIN, "718-7": LabTest("g/dL", {"g/L": (0.1, 0)}),
    "29463-7": LabTest("kg", {"[lb_av]": (0.45359237, 0), "lb": (0.45359237, 0), "g": (0.001, 0)}),
    "8302-2": LabTest("cm", {"[in_i]": (2.54, 0), "in": (2.54, 0), "m": (100, 0)}),
    "8310-5": LabTest("Cel", {"[degF]": (5 / 9, -160 / 9)}),
    # This test is by definition per 1.73 m2, some rows just do not repeat it.
    "33914-3": LabTest("mL/min/{1.73_m2}", {"mL/min": (1, 0)}),
}


class WrongLabel(NamedTuple):
    """Values from `low` to `high` cannot be in `written` units: they are in `actual` units."""

    code: str
    written: str
    low: float
    high: float
    actual: str


# In the Coherent data, the units of total protein and globulin are swapped in the
# same 12,773 panels: protein "68 g/dL" (blood would be solid) and globulin "2.7 g/L".
WRONG_LABELS = [
    WrongLabel("2885-2", "g/dL", 20, 200, "g/L"),
    WrongLabel("10834-0", "g/L", 0.5, 10, "g/dL"),
]


class UnitRule(NamedTuple):
    code: str
    written: str | None
    unit: str | None
    factor: float
    offset: float
    rule: str | None  # what to log, None when there is nothing to do


def spelling(unit: str | None) -> str | None:
    return SPELLINGS.get(unit.lower(), unit) if unit else None


def unit_rules(counts: Iterable[tuple[str, str | None, int]]) -> list[UnitRule]:
    """Decide what to do with each (test code, written unit) pair, given its number of rows."""
    counts = list(counts)
    usual: dict[str, Counter] = {}
    for code, written, rows in counts:
        usual.setdefault(code, Counter())[spelling(written)] += rows

    def decide(code: str, written: str | None) -> UnitRule:
        test = LAB_TESTS.get(code) or LabTest(usual[code].most_common(1)[0][0])
        unit = spelling(written)
        if unit == test.unit:
            return UnitRule(code, written, unit, 1, 0, None if written == unit else "unit_spelling")
        if unit is None:
            return UnitRule(code, written, None, 1, 0, "missing_unit")
        if unit not in test.conversions:
            return UnitRule(code, written, None, 1, 0, "unknown_unit")
        factor, offset = test.conversions[unit]
        rule = "unit_spelling" if (factor, offset) == (1, 0) else "unit_converted"
        return UnitRule(code, written, test.unit, factor, offset, rule)

    return [decide(code, written) for code, written, _ in counts]
