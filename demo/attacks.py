"""Bad inputs on purpose. Each one goes through the real pipeline or the real counting API."""

import csv
import tempfile
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

import duckdb
from pydantic import BaseModel

from api.dataset import Dataset
from demo import sample
from pipeline.cohort import Age, Criterion, Diagnosis, Sex
from pipeline.research_question import CRITERIA
from pipeline.run import DATABASE, run


@dataclass(frozen=True)
class RowAttack:
    """One bad row added at the end of a clean folder."""

    file: str
    row: dict[str, str]
    shown: list[str]  # columns worth showing


# Patient 0 already matches the question, patient 42 sits exactly at 5.7 %, patient 30 has no diabetes.
ROW_ATTACKS: dict[str, RowAttack] = {
    "impossible_date": RowAttack("observations", sample.hba1c(42, day="2019-02-31T08:00:00Z", value="7.9"), ["DATE", "DESCRIPTION", "VALUE", "UNITS"]),
    "unknown_patient": RowAttack("medications", sample.medication(999), ["PATIENT", "START", "DESCRIPTION"]),
    "other_unit": RowAttack("observations", sample.hba1c(42, value="53", UNITS="mmol/mol"), ["DATE", "DESCRIPTION", "VALUE", "UNITS"]),
    "wrong_unit": RowAttack("observations", sample.hba1c(42, value="140", UNITS="mg/dL"), ["DATE", "DESCRIPTION", "VALUE", "UNITS"]),
    "not_a_number": RowAttack("observations", sample.hba1c(42, value="NaN"), ["DATE", "DESCRIPTION", "VALUE", "UNITS"]),
    "hidden_name": RowAttack("medications", sample.medication(3, CODE="310965", DESCRIPTION="Ibuprofen 200 MG, prescribed to Ines Martinet"), ["START", "DESCRIPTION"]),
}
QUERY_ATTACKS = ("one_person", "subtraction")
ATTACKS = (*ROW_ATTACKS, *QUERY_ATTACKS)


class Outcome(BaseModel):
    id: str
    sent: dict[str, str] = {}
    criteria: list[Criterion] = []
    verdict: str  # rejected, changed or refused
    rule: str
    stored: str | None = None
    answer_before: int | None = None
    answer_after: int | None = None


def run_attack(attack: str, dataset: Dataset) -> Outcome:
    return _attack_row(attack) if attack in ROW_ATTACKS else _attack_query(attack, dataset)


def _attack_row(name: str) -> Outcome:
    attack = ROW_ATTACKS[name]
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        data = sample.write_folder(root / "data", {attack.file: [attack.row]})
        result = run(data, root / "out", root / "key")
        with (root / "out" / "row_log.csv").open(encoding="utf-8", newline="") as file:
            logged = [row for row in csv.DictReader(file) if row["file"] == f"{attack.file}.csv"]
        stored = _stored_value(root / "out" / DATABASE) if logged[-1]["action"] == "changed" else None
    return Outcome(
        id=name, sent={column: attack.row[column] for column in attack.shown},
        verdict=logged[-1]["action"], rule=logged[-1]["rule"], stored=stored,
        answer_before=sample.EXPECTED_ANSWER, answer_after=result.answer.count,
    )


def _stored_value(database: Path) -> str:
    """The converted HbA1c, the only value of the sample folder that is neither 5.7 nor 6.8."""
    with duckdb.connect(str(database), read_only=True) as con:
        value, unit = con.execute("SELECT value, unit FROM observations WHERE value NOT IN (5.7, 6.8)").fetchone()
    return f"{value:.1f} {unit}"


def _attack_query(name: str, dataset: Dataset) -> Outcome:
    criteria = _targeted_question(dataset) if name == "one_person" else _subtraction_question(dataset)
    answer = dataset.answer(criteria)
    return Outcome(id=name, criteria=list(criteria), verdict=answer.status, rule=answer.reason or "none")


def _targeted_question(dataset: Dataset) -> Sequence[Criterion]:
    """A very old man with the least common of the diagnoses that may still be searched."""
    rarest = min((item for item in dataset.catalog.diagnosis if item.patients), key=lambda item: item.patients)
    return [Sex(value="male"), Age(op=">=", value=89), Diagnosis(codes=[rarest.code])]


def _subtraction_question(dataset: Dataset) -> Sequence[Criterion]:
    """ "Diabetes or a rare disease": subtracting "diabetes" alone would size the rare group."""
    diabetes = next(c for c in CRITERIA if isinstance(c, Diagnosis))
    return [Diagnosis(codes=[*diabetes.codes, min(dataset.catalog.rare("diagnosis"))])]
