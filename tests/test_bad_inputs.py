"""Each bad input gets the right answer, and the reason is written down without the content."""

import pytest

from demo import sample
from demo.attacks import ATTACKS, run_attack
from pipeline.cli import main
from tests.conftest import rows_of

EXPECTED = {
    "impossible_date": ("rejected", "impossible_date"),
    "unknown_patient": ("rejected", "unknown_patient"),
    "other_unit": ("changed", "unit_converted"),
    "wrong_unit": ("rejected", "unknown_unit"),
    "not_a_number": ("rejected", "not_a_number"),
    "hidden_name": ("rejected", "identity_in_text"),
    "one_person": ("refused", "small_group"),
    "subtraction": ("refused", "rare_choice"),
}


@pytest.mark.parametrize("name", ATTACKS)
def test_demo_attacks(name, output):
    from api.dataset import Dataset
    from pipeline.run import DATABASE

    outcome = run_attack(name, Dataset(output / DATABASE))
    assert (outcome.verdict, outcome.rule) == EXPECTED[name]


@pytest.mark.parametrize(("file", "row", "rule"), [
    ("observations", sample.hba1c(0, day="31/12/2015"), "impossible_date"),
    ("observations", sample.hba1c(0, day="2999-01-01"), "impossible_date"),
    ("observations", sample.hba1c(0, day="1901-01-01"), "before_birth"),
    ("observations", sample.hba1c(0, value=""), "missing_required"),
    ("observations", sample.hba1c(0, UNITS=""), "missing_unit"),
    ("observations", sample.hba1c(0, value="68"), "impossible_value"),
    ("observations", sample.hba1c(0, value="high", TYPE="text"), "not_a_number"),
    ("medications", sample.medication(0, start=""), "missing_required"),
    ("medications", sample.medication(0, CODE="1", DESCRIPTION=""), "missing_required"),
    ("medications", sample.medication(0, DESCRIPTION="Metformin for Martinet, AWA"), "identity_in_text"),
    ("medications", sample.medication(0, REASONCODE="999-10-2000"), "identity_in_text"),
    ("conditions", sample.condition(0, code=""), "missing_required"),
    ("patients", sample.patient(70, BIRTHDATE="1980-02-30"), "impossible_date"),
    ("patients", sample.patient(0, FIRST="Someone", LAST="Else"), "conflicting_patient"),
])
def test_bad_row_is_rejected(pipeline, file, row, rule):
    result, _ = pipeline({file: [row]})
    assert rows_of(result, rule) == 1
    assert result.answer.count == sample.EXPECTED_ANSWER


def test_malformed_lines_keep_the_right_line_numbers(tmp_path):
    """Mixed line endings, an empty line and a stray quote must not hide the rows after them."""
    data = sample.write_folder(tmp_path / "data")
    with (data / "conditions.csv").open("ab") as file:
        file.write(b"only,three,columns\r\n\n2009-01-01,,nobody,,1,Unknown patient\n"
                   b'2009-01-01,,"nobody,,1,Stray quote\n2009-01-01,,nobody,,1,\xe9 is not UTF-8\n2009-01-01,,nobody,,1,"Last, row"\n')
    main(["--data", str(data), "--out", str(tmp_path / "out"), "--key-file", str(tmp_path / "key")])
    log = (tmp_path / "out" / "row_log.csv").read_text(encoding="utf-8")
    logged = [tuple(line.split(",")[1::2]) for line in log.splitlines() if line.startswith("conditions.csv")]
    assert logged == [("56", "malformed_line"), ("58", "unknown_patient"), ("59", "malformed_line"),
                      ("60", "malformed_line"), ("61", "unknown_patient")]


@pytest.mark.parametrize("break_folder", [
    lambda data: (data / "medications.csv").unlink(),
    lambda data: (data / "medications.csv").write_text("START,WRONG\n", encoding="utf-8"),
])
def test_wrong_folder_gives_a_clear_message(tmp_path, capsys, break_folder):
    data = sample.write_folder(tmp_path / "data")
    break_folder(data)
    assert main(["--data", str(data), "--out", str(tmp_path / "out"), "--key-file", str(tmp_path / "key")]) == 1
    assert "STOPPED: medications.csv" in capsys.readouterr().err


def test_empty_files_are_refused_not_crashed(tmp_path, capsys):
    data = tmp_path / "data"
    data.mkdir()
    for name, header in sample.HEADERS.items():
        (data / f"{name}.csv").write_text(header + "\n", encoding="utf-8")
    assert main(["--data", str(data), "--out", str(tmp_path / "out"), "--key-file", str(tmp_path / "key")]) == 0
    assert "refused" in capsys.readouterr().out
