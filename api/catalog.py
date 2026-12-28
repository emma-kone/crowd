"""The searchable lists behind the menus: diagnoses, drugs and lab tests, in English and French."""

import csv
from pathlib import Path
from typing import Literal

import duckdb
from pydantic import BaseModel

from pipeline.privacy import SMALL_GROUP

_REFERENCE = Path(__file__).parent / "reference"

Kind = Literal["diagnosis", "drug", "lab"]


class Item(BaseModel):
    code: str
    en: str
    fr: str
    synonyms: list[str] = []
    patients: int | None  # None: fewer than 10, zero included
    unit: str | None = None
    typical: float | None = None  # median result, a sensible starting threshold


class Catalog(BaseModel):
    total: int
    diagnosis: list[Item]
    drug: list[Item]
    lab: list[Item]

    def rare(self, kind: Kind) -> set[str]:
        return {item.code for item in getattr(self, kind) if item.patients is None}

    def codes(self, kind: Kind) -> set[str]:
        return {item.code for item in getattr(self, kind)}


def _labels(name: str) -> dict[str, dict]:
    with (_REFERENCE / f"{name}.csv").open(encoding="utf-8", newline="") as file:
        return {
            row["code"]: {"en": row["en"], "fr": row["fr"], "synonyms": _split(row["synonyms"])}
            for row in csv.DictReader(file, delimiter="|")
        }


def drug_families() -> dict[str, dict]:
    """ "statin", "antibiotic"...: written by hand, so that a word always means the same drugs."""
    with (_REFERENCE / "drug_families.csv").open(encoding="utf-8", newline="") as file:
        return {
            row["en"]: {"names": [row["en"], row["fr"], *_split(row["synonyms"])], "use": row["use"], "drugs": _split(row["drugs"])}
            for row in csv.DictReader(file, delimiter="|")
        }


def _split(text: str) -> list[str]:
    return [part.strip() for part in text.split(",") if part.strip()]


def drug_labels() -> dict[str, dict]:
    """Drug names, each one also found by the names of its families."""
    labels = _labels("drugs")
    for family in drug_families().values():
        for drug in family["drugs"]:
            labels[drug]["synonyms"] += family["names"]
    return labels


_QUERIES = {
    "diagnosis": "SELECT code, any_value(name), count(DISTINCT patient_id), NULL, NULL FROM conditions GROUP BY code",
    "drug": """SELECT ingredient, any_value(ingredient), count(DISTINCT patient_id), NULL, NULL
               FROM (SELECT patient_id, unnest(ingredients) AS ingredient FROM medications) GROUP BY ingredient""",
    "lab": """SELECT code, any_value(name), count(DISTINCT patient_id), mode(unit), median(value)
              FROM observations WHERE value IS NOT NULL GROUP BY code""",
}
_LABELS = {"diagnosis": lambda: _labels("diagnoses"), "drug": drug_labels, "lab": lambda: _labels("labs")}


def build(con: duckdb.DuckDBPyConnection) -> Catalog:
    """Lists come from the data. Labels we know but that are absent from the data are listed
    as "fewer than 10" too, so the menu does not tell 0 patients from 9."""
    def items(kind: Kind) -> list[Item]:
        labels = _LABELS[kind]()
        found: dict[str, Item] = {}
        for code, name, patients, unit, typical in con.execute(_QUERIES[kind]).fetchall():
            common = patients >= SMALL_GROUP
            found[code] = Item(
                code=code, **labels.get(code, {"en": name or code, "fr": name or code}),
                patients=patients if common else None,
                unit=unit, typical=round(typical, 1) if common and typical is not None else None,
            )
        absent = [Item(code=code, **label, patients=None) for code, label in labels.items() if code not in found]
        return [*found.values(), *absent]

    total = con.execute("SELECT count(*) FROM patients").fetchone()[0]
    return Catalog(total=total, diagnosis=items("diagnosis"), drug=items("drug"), lab=items("lab"))
