"""The answer is right, on a folder built so that the right answer is known."""

import pytest

from demo import sample
from pipeline.cohort import count_steps
from pipeline.recount import recount
from pipeline.research_question import CRITERIA
from tests.conftest import rows_of


def test_answer_on_a_folder_with_different_patients(pipeline):
    """Leaves out: no diabetes, tested the same day, exactly 5.7, tested before, 17 years old."""
    result, _ = pipeline()
    assert result.answer.count == sample.EXPECTED_ANSWER


def test_independent_recount_agrees(tmp_path):
    assert recount(sample.write_folder(tmp_path)) == sample.EXPECTED_ANSWER


def test_date_shift_does_not_change_the_answer(pipeline):
    """A new key gives new shifts and new IDs, but the same answer from the private database."""
    ids = []
    for key in ("first", "second"):
        _, con = pipeline(key=key)
        assert count_steps(con, CRITERIA)[-1] == sample.EXPECTED_ANSWER
        ids.append(con.execute("SELECT min(patient_id) FROM patients").fetchone())
        con.close()
    assert ids[0] != ids[1]


def test_exact_duplicate_is_removed_once(pipeline):
    row = sample.hba1c(0)
    result, con = pipeline({"observations": [row, row]})
    assert rows_of(result, "exact_duplicate") == 2
    assert con.execute("SELECT count(*) FROM observations").fetchone()[0] == 60


def test_earliest_metformin_row_wins(pipeline):
    """Patient 36 was tested on the start day. An earlier prescription makes that test count."""
    result, _ = pipeline({"medications": [sample.medication(36, start="2010-01-01T00:00:00Z")]})
    assert result.answer.count == sample.EXPECTED_ANSWER + 1


@pytest.mark.parametrize(("value", "unit", "stored"), [("53", "mmol/mol", 7.0), ("7.0", "%", 7.0)])
def test_hba1c_units(pipeline, value, unit, stored):
    _, con = pipeline({"observations": [sample.hba1c(42, value=value, UNITS=unit)]})
    assert con.execute("SELECT value, unit FROM observations WHERE value NOT IN (5.7, 6.8)").fetchone() == (stored, "%")


def test_swapped_protein_label_is_corrected(pipeline):
    protein = sample.hba1c(1, value="68", CODE="2885-2", DESCRIPTION="Protein", UNITS="g/dL")
    result, con = pipeline({"observations": [protein]})
    assert con.execute("SELECT value, unit FROM observations WHERE code = '2885-2'").fetchone() == (6.8, "g/dL")
    assert rows_of(result, "unit_label_corrected") == 1


def test_end_before_start_keeps_the_start(pipeline):
    result, con = pipeline({"medications": [sample.medication(1, CODE="314076", DESCRIPTION="lisinopril 10 MG Oral Tablet", STOP="2001-01-01T00:00:00Z")]})
    assert con.execute("SELECT drug, stop_date FROM medications WHERE code = '314076'").fetchone() == ("lisinopril", None)
    assert rows_of(result, "bad_end_date_blanked") == 1


def test_every_row_is_accounted_for(pipeline):
    bad = [sample.hba1c(0, day="2019-13-01"), sample.hba1c(0), sample.hba1c(999), sample.hba1c(0, value="")]
    result, _ = pipeline({"observations": bad})
    for file in result.report["files"]:
        assert file["received"] == file["kept"] + file["rejected"] + file["removed"]
