"""No identity in the outputs, stable made-up IDs, consistent shifts, protected counts."""

import duckdb
import pytest

from demo import sample
from pipeline import privacy
from pipeline.cohort import publish
from pipeline.leak_check import IdentityScanner, LeakFound
from pipeline.privacy import Pseudonymizer
from pipeline.run import DATABASE, run


def test_no_raw_identity_in_any_output(output):
    """Raw bytes of every output file, searched without the pipeline's own scanner."""
    everything = b"".join(path.read_bytes() for path in output.iterdir())
    for person in sample.folder_rows()["patients"]:
        for column in ("Id", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "ADDRESS", "CITY", "ZIP", "LAT", "LON"):
            assert person[column].encode() not in everything, column


def test_gate_blocks_publication_when_a_name_slips_through(tmp_path, monkeypatch):
    """Break the privacy step on purpose: the last gate must still stop everything."""
    monkeypatch.setattr(Pseudonymizer, "token", lambda self, kind, value: value)
    with pytest.raises(LeakFound) as leak:
        run(sample.write_folder(tmp_path / "data"), tmp_path / "out", tmp_path / "key")
    assert list((tmp_path / "out").iterdir()) == []
    assert "Martinet" not in str(leak.value)


def test_ids_are_stable_and_need_the_key():
    first, second = Pseudonymizer(b"a" * 32), Pseudonymizer(b"b" * 32)
    assert first.token("ssn", "999-10-2000") == first.token("ssn", "999-10-2000")
    assert first.token("ssn", "999-10-2000") != second.token("ssn", "999-10-2000")
    assert first.token("ssn", "x") != first.token("passport", "x")


def test_key_is_created_once(tmp_path):
    assert privacy.load_key(tmp_path / "new" / "key") == privacy.load_key(tmp_path / "new" / "key")


def test_same_shift_in_all_four_files(tmp_path):
    """For each patient, every date of the four files moved by the same number of days."""
    data = sample.write_folder(tmp_path / "data")
    run(data, tmp_path / "out", tmp_path / "key")
    names = Pseudonymizer(privacy.load_key(tmp_path / "key"))
    con = duckdb.connect(str(tmp_path / "out" / DATABASE), read_only=True)
    raw = {row["Id"]: row["BIRTHDATE"] for row in sample.folder_rows()["patients"]}
    for real_id, birth in raw.items():
        shifts = con.execute(
            """SELECT birth_date - ?::DATE, any_value(m.start_date) - DATE '2010-06-01', names.shift FROM patients
               JOIN medications m USING (patient_id), (SELECT ? AS shift) names WHERE patient_id = ? GROUP BY ALL""",
            [birth, names.shift_days(real_id), names.token("patient", real_id)],
        ).fetchone()
        assert len(set(shifts)) == 1 and -365 <= shifts[0] <= -1
    starts = con.execute("""SELECT DISTINCT m.start_date - c.start_date FROM medications m JOIN conditions c USING (patient_id)""").fetchall()
    assert starts == [(393,)]  # 2010-06-01 minus 2009-05-04, for everyone


@pytest.mark.parametrize(("text", "found"), [
    ("prescribed to Awa Martinet", True), ("MARTINET, awa", True), ("Awà Martinet", True), ("Martinet123", True),
    ("SSN 999-10-2000", True), ("999102000", True), ("lives at 12 Larkspur Lane", True),
    ("Awa", False), ("Positive Martinet's sign", False), ("999-10-2001", False), ("Metformin 500 MG", False),
])
def test_scanner(text, found):
    person = {column: None for column in ("Id", "DRIVERS", "PASSPORT", "MAIDEN", "LAT", "LON")}
    scanner = IdentityScanner([
        person | {"FIRST": "Awa", "LAST": "Martinet", "SSN": "999-10-2000", "ADDRESS": "12 Larkspur Lane"},
        person | {"FIRST": "Awa456", "LAST": "Martinet123", "SSN": None, "ADDRESS": None},
    ])
    assert scanner.finds(text) is found


@pytest.mark.parametrize("size", range(10))
def test_zero_to_nine_look_the_same(size):
    assert publish([500, size]) == publish([500, 0])


def test_gaps_under_ten_are_hidden():
    steps = lambda *counts: [step.count for step in publish(list(counts)).steps]
    assert steps(500, 380, 379, 200) == [380, None, 200]
    assert steps(500, 205, 200) == [None, 200]        # the answer wins over the step before it
    assert steps(500, 495, 300) == [None, 300]        # 500 minus 495 would reveal 5 people
    assert steps(500, 100, 8, 3) == [100, None, None]


def test_almost_everyone_is_refused():
    assert publish([500, 495]).reason == "almost_everyone"
