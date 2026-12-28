"""Step 4. Count patients that match a list of criteria, without showing anyone.

`count_steps` does the SQL. `publish` decides which numbers may be shown.
"""

from collections.abc import Sequence
from typing import Annotated, Literal

import duckdb
from pydantic import BaseModel, ConfigDict, Field

from pipeline.privacy import SMALL_GROUP


class QuestionError(ValueError):
    """The question itself makes no sense (for example "after the drug" without a drug)."""


class _Criterion(BaseModel):
    model_config = ConfigDict(extra="forbid")


Choices = Annotated[list[Annotated[str, Field(min_length=1, max_length=100)]], Field(min_length=1, max_length=20)]


class Diagnosis(_Criterion):
    type: Literal["diagnosis"] = "diagnosis"
    codes: Choices  # SNOMED
    mode: Literal["any", "all"] = "any"


class Drug(_Criterion):
    type: Literal["drug"] = "drug"
    names: Choices  # generic ingredients
    mode: Literal["any", "all"] = "any"


class Lab(_Criterion):
    type: Literal["lab"] = "lab"
    code: str = Field(min_length=1, max_length=100)  # LOINC
    op: Literal[">", ">=", "<", "<="] = ">"
    value: float = Field(allow_inf_nan=False)
    when: Literal["any", "after_drug"] = "any"


class Age(_Criterion):
    type: Literal["age"] = "age"
    op: Literal[">=", "<"] = ">="
    value: int = Field(ge=0, le=90)
    when: Literal["latest", "drug_start"] = "latest"


class Sex(_Criterion):
    type: Literal["sex"] = "sex"
    value: Literal["female", "male"]


Criterion = Annotated[Diagnosis | Drug | Lab | Age | Sex, Field(discriminator="type")]


class Step(BaseModel):
    """Number of patients left after one criterion. `count` is None when it must stay hidden."""

    count: int | None


class Answer(BaseModel):
    status: Literal["ok", "refused"]
    count: int | None = None
    reason: Literal["small_group", "almost_everyone", "rare_choice"] | None = None
    total: int
    steps: list[Step] = []


def _matching(source: str, column: str, choices: list[str], mode: str) -> tuple[str, list]:
    """Patients with any, or all, of the chosen codes."""
    distinct = list(dict.fromkeys(choices))
    needed = len(distinct) if mode == "all" else 1
    return (f"SELECT patient_id FROM {source} WHERE list_contains(?, {column}) GROUP BY 1 HAVING count(DISTINCT {column}) >= ?",
            [distinct, needed])


_DRUGS = "(SELECT patient_id, start_date, age_at_start, unnest(ingredients) AS ingredient FROM medications)"


def _first_dose(drug: Drug) -> tuple[str, list]:
    """Day each patient started the treatment: the earliest start of any chosen drug,
    or the day the last one was added when all of them are required."""
    pick = "min" if drug.mode == "any" else "max"
    return (f"""SELECT patient_id, {pick}(day) AS day, {pick}(age) AS age FROM (
                    SELECT patient_id, ingredient, min(start_date) AS day, min(age_at_start) AS age
                    FROM {_DRUGS} WHERE list_contains(?, ingredient) GROUP BY ALL)
                GROUP BY 1 HAVING count(*) >= ?""",
            [drug.names, len(set(drug.names)) if drug.mode == "all" else 1])


def _sql(criterion: Criterion, first_drug: Drug | None) -> tuple[str, list]:
    """SELECT giving the patients that match one criterion, with its parameters."""
    if getattr(criterion, "when", None) in ("after_drug", "drug_start") and not first_drug:
        raise QuestionError("This criterion depends on a drug: add a drug first.")
    match criterion:
        case Diagnosis():
            return _matching("conditions", "code", criterion.codes, criterion.mode)
        case Drug():
            return _matching(_DRUGS, "ingredient", criterion.names, criterion.mode)
        case Lab(when="any"):
            return f"SELECT patient_id FROM observations WHERE code = ? AND value {criterion.op} ?", [criterion.code, criterion.value]
        case Lab():
            dose, parameters = _first_dose(first_drug)
            return (f"SELECT patient_id FROM observations JOIN ({dose}) USING (patient_id) "
                    f"WHERE code = ? AND value {criterion.op} ? AND obs_date > day",
                    [*parameters, criterion.code, criterion.value])
        case Age(when="latest"):
            return f"SELECT patient_id FROM patients WHERE age_latest {criterion.op} ?", [criterion.value]
        case Age():
            dose, parameters = _first_dose(first_drug)
            return f"SELECT patient_id FROM ({dose}) WHERE age {criterion.op} ?", [*parameters, criterion.value]
        case Sex():
            return "SELECT patient_id FROM patients WHERE sex = ?", [criterion.value]


def count_steps(con: duckdb.DuckDBPyConnection, criteria: Sequence[Criterion]) -> list[int]:
    """Exact counts: all patients, then those left after each criterion. For internal use only."""
    first_drug = next((c for c in criteria if isinstance(c, Drug)), None)
    queries = [_sql(criterion, first_drug) for criterion in criteria]
    counts, conditions = ["count(*)"], []
    for index, (query, _) in enumerate(queries):
        conditions.append(f"patient_id IN (SELECT patient_id FROM c{index})")
        counts.append(f"count(*) FILTER ({' AND '.join(conditions)})")
    with_clause = ", ".join(f"c{index} AS ({query})" for index, (query, _) in enumerate(queries))
    sql = f"{'WITH ' + with_clause if queries else ''} SELECT {', '.join(counts)} FROM patients"
    return list(con.execute(sql, [value for _, parameters in queries for value in parameters]).fetchone())


def publish(counts: list[int]) -> Answer:
    """Turn exact counts into what a researcher may see.

    A number is hidden when it is under 10, or when subtracting it from another visible
    number gives less than 10: "382 minus 379" would reveal a group of 3.
    """
    total, answer = counts[0], counts[-1]
    if len(counts) == 1:
        return Answer(status="ok", count=total, total=total) if total >= SMALL_GROUP else Answer(status="refused", reason="small_group", total=0)
    reason = "small_group" if answer < SMALL_GROUP else "almost_everyone" if total - answer < SMALL_GROUP else None

    shown = [total]
    must_differ_from = [] if reason else [answer]
    steps: list[Step] = []
    for count in counts[1:-1]:
        visible = count >= SMALL_GROUP and all(abs(count - other) >= SMALL_GROUP for other in [shown[-1], *must_differ_from])
        if visible:
            shown.append(count)
        steps.append(Step(count=count if visible else None))
    steps.append(Step(count=None if reason else answer))
    return Answer(status="refused" if reason else "ok", count=None if reason else answer, reason=reason, total=total, steps=steps)
