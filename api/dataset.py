"""The private dataset, loaded in memory and only reachable through protected counts."""

import json
import random
import threading
from collections.abc import Sequence
from pathlib import Path

import duckdb

from api import catalog
from pipeline.cohort import Age, Answer, Criterion, Diagnosis, Drug, Lab, count_steps, publish
from pipeline.privacy import SMALL_GROUP

_TABLES = {
    "patients": "patient_id, sex, race, ethnicity, age_latest",
    "conditions": "patient_id, code, name, start_date, age_at_start",
    "medications": "patient_id, ingredients, start_date, age_at_start",
    "observations": "patient_id, code, name, value, unit, obs_date",
}


class Dataset:
    def __init__(self, database: Path):
        self._con = duckdb.connect()
        self._con.execute(f"ATTACH '{str(database).replace(chr(39), chr(39) * 2)}' AS source (READ_ONLY)")
        for table, columns in _TABLES.items():
            self._con.execute(f"CREATE TABLE {table} AS SELECT {columns} FROM source.{table}")
        self._con.execute("DETACH source")
        self._published: dict[str, int] = {}
        self._lock = threading.Lock()
        self.catalog = catalog.build(self._con)

    def answer(self, criteria: Sequence[Criterion]) -> Answer:
        """Protected count for a list of criteria, all required at once."""
        if self._uses_rare_choice(criteria):
            return Answer(status="refused", reason="rare_choice", total=self.catalog.total,
                          steps=[{"count": None} for _ in criteria])
        with self._lock:
            counts = count_steps(self._con, criteria)
            return publish([self._stable(criteria[:size], count) for size, count in enumerate(counts)])

    def _uses_rare_choice(self, criteria: Sequence[Criterion]) -> bool:
        """A choice held by fewer than 10 patients is refused even inside an "at least one" list:
        "A or rare B" minus "A" would give the size of the small group."""
        used = {"diagnosis": set(), "drug": set(), "lab": set()}
        for criterion in criteria:
            match criterion:
                case Diagnosis():
                    used["diagnosis"].update(criterion.codes)
                case Drug():
                    used["drug"].update(criterion.names)
                case Lab():
                    used["lab"].add(criterion.code)
        return any(codes & self.catalog.rare(kind) or codes - self.catalog.codes(kind) for kind, codes in used.items())

    def _stable(self, criteria: Sequence[Criterion], count: int) -> int:
        """Keep the last published number while new data changes it by less than 10,
        otherwise asking the same question before and after an update reveals the newcomers."""
        depends_on_drug = any(isinstance(c, (Lab, Age)) and c.when in ("after_drug", "drug_start") for c in criteria)
        first_drug = next((_key(c) for c in criteria if isinstance(c, Drug)), None) if depends_on_drug else None
        key = json.dumps([sorted({_key(c) for c in criteria}), first_drug])
        previous = self._published.get(key)
        if previous is None or abs(count - previous) >= SMALL_GROUP:
            self._published[key] = previous = count
        return previous

    def simulate_arrival(self) -> int:
        """For the demo: add 60 to 120 made-up patients, copied from random private rows, in memory only."""
        with self._lock:
            newcomers = random.randint(60, 120)
            batch = f"_new{random.getrandbits(48):012x}"
            self._con.execute(f"CREATE OR REPLACE TEMP TABLE copied AS SELECT patient_id FROM patients USING SAMPLE reservoir({newcomers} ROWS)")
            for table in _TABLES:
                self._con.execute(f"INSERT INTO {table} SELECT * REPLACE (patient_id || ? AS patient_id) FROM {table} SEMI JOIN copied USING (patient_id)", [batch])
            self.catalog = catalog.build(self._con)
            return self._con.execute("SELECT count(*) FROM copied").fetchone()[0]


def _key(criterion: Criterion) -> str:
    fields = criterion.model_dump()
    return json.dumps({name: sorted(set(value)) if isinstance(value, list) else value for name, value in fields.items()}, sort_keys=True)
