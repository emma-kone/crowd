"""A second, independent answer to the research question.

Plain Python on the raw CSV files: no database, no code shared with the pipeline.
If this number differs from the SQL one, at least one of them is wrong.
"""

import csv
import math
from collections import defaultdict
from datetime import date
from pathlib import Path


def _read(folder: Path, name: str):
    with (folder / f"{name}.csv").open(encoding="utf-8-sig", errors="replace", newline="") as file:
        yield from csv.DictReader(file)


def _day(text: str | None) -> date | None:
    try:
        return date.fromisoformat((text or "").strip()[:10])
    except ValueError:
        return None


def _percent(value: str, unit: str) -> float | None:
    """HbA1c in %, or None when the result cannot be used."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    number = {"%": number, "mmol/mol": round(0.09148 * number + 2.152, 2)}.get((unit or "").strip(), math.nan)
    return number if 1 <= number <= 25 else None


def recount(folder: Path) -> int:
    births: dict[str, date] = {}
    for row in _read(folder, "patients"):
        if (birth := _day(row["BIRTHDATE"])) and birth <= date.today():
            births.setdefault((row["Id"] or "").strip().lower(), birth)

    def usable(patient: str, day: date | None) -> bool:
        return day is not None and patient in births and births[patient] <= day <= date.today()

    diabetic = {
        patient for row in _read(folder, "conditions")
        if (row["CODE"] or "").strip() == "44054006" and usable(patient := (row["PATIENT"] or "").strip().lower(), _day(row["START"]))
    }

    first_metformin: dict[str, date] = {}
    for row in _read(folder, "medications"):
        if "metformin" in (row["DESCRIPTION"] or "").lower():
            patient, day = (row["PATIENT"] or "").strip().lower(), _day(row["START"])
            if usable(patient, day):
                first_metformin[patient] = min(day, first_metformin.get(patient, day))

    def adult(patient: str) -> bool:
        birth, start = births[patient], first_metformin[patient]
        return start.year - birth.year - ((start.month, start.day) < (birth.month, birth.day)) >= 18

    high_days = defaultdict(list)
    for row in _read(folder, "observations"):
        if row["CODE"] == "4548-4":
            patient, day = (row["PATIENT"] or "").strip().lower(), _day(row["DATE"])
            if usable(patient, day) and (_percent(row["VALUE"], row["UNITS"]) or 0) > 5.7:
                high_days[patient].append(day)

    return sum(
        patient in diabetic and adult(patient) and any(day > start for day in high_days[patient])
        for patient, start in first_metformin.items()
    )
