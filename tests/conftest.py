from pathlib import Path

import duckdb
import pytest

from api.catalog import Catalog, Item, _labels, drug_labels
from demo import sample
from pipeline.run import DATABASE, run


@pytest.fixture
def pipeline(tmp_path: Path):
    """Runs the whole pipeline on the sample folder plus extra rows. Gives the result and the database."""
    def run_with(extra: dict | None = None, key: str = "key"):
        data = sample.write_folder(tmp_path / "data", extra)
        result = run(data, tmp_path / "out", tmp_path / key)
        return result, duckdb.connect(str(tmp_path / "out" / DATABASE), read_only=True)
    return run_with


@pytest.fixture(scope="session")
def output(tmp_path_factory) -> Path:
    """One clean run shared by the read-only tests."""
    folder = tmp_path_factory.mktemp("shared")
    run(sample.write_folder(folder / "data"), folder / "out", folder / "key")
    return folder / "out"


@pytest.fixture(scope="module")
def catalog() -> Catalog:
    def items(labels: dict, **extra) -> list[Item]:
        return [Item(code=code, **label, patients=50, **extra) for code, label in labels.items()]
    return Catalog(total=500, diagnosis=items(_labels("diagnoses")), drug=items(drug_labels()), lab=items(_labels("labs"), typical=1.0, unit="%"))


def rows_of(result, rule: str) -> int:
    return sum(line["rows"] for line in result.report["rules"] if line["rule"] == rule)
