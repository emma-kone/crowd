"""Step 2. Clean the raw tables: one date format, generic drug names, one unit per test.

Each `_clean_*` function gives every row a `problem` (or none), logs the bad rows and
keeps the good ones in the `clean` schema, still with real identities, in memory only.
"""

import duckdb

from pipeline.drug_names import ingredients
from pipeline.leak_check import IdentityScanner
from pipeline.units import LAB_TESTS, WRONG_LABELS, unit_rules

# Free text that ends up in the output, where somebody could hide a name.
TEXT_COLUMNS = {
    "conditions": ["CODE", "DESCRIPTION"],
    "medications": ["CODE", "DESCRIPTION", "REASONCODE"],
    "observations": ["CODE", "DESCRIPTION", "VALUE", "UNITS"],
}


def normalize(con: duckdb.DuckDBPyConnection, scanner: IdentityScanner) -> None:
    con.execute("CREATE SCHEMA clean")
    # "2019-02-31" and "31/02/2019" both give NULL. Times and time zones are ignored on purpose.
    con.execute(r"""CREATE MACRO to_day(text) AS
        CASE WHEN regexp_full_match(text, '\d{4}-\d{2}-\d{2}([T ].*)?') THEN try_cast(text[1:10] AS DATE) END""")
    con.execute("""CREATE MACRO age_on(birth, on_day) AS
        year(on_day) - year(birth) - CASE WHEN month(on_day) * 100 + day(on_day) < month(birth) * 100 + day(birth) THEN 1 ELSE 0 END""")
    _find_hidden_identities(con, scanner)
    _clean_patients(con)
    _clean_conditions(con)
    _clean_medications(con)
    _clean_observations(con)
    _set_latest_age(con)


def scanner_for(con: duckdb.DuckDBPyConnection) -> IdentityScanner:
    """Scanner that knows every identity of the raw patients file, rejected rows included."""
    rows = con.execute("SELECT * FROM raw_patients")
    names = [column[0] for column in rows.description]
    return IdentityScanner(dict(zip(names, row)) for row in rows.fetchall())


def _find_hidden_identities(con: duckdb.DuckDBPyConnection, scanner: IdentityScanner) -> None:
    con.execute("CREATE TABLE hidden_identities (file VARCHAR, value VARCHAR)")
    for name, columns in TEXT_COLUMNS.items():
        values = con.execute(" UNION ".join(f"SELECT {c} FROM raw_{name} WHERE {c} IS NOT NULL" for c in columns)).fetchall()
        if found := [(name, value) for (value,) in values if scanner.finds(value)]:
            con.executemany("INSERT INTO hidden_identities VALUES (?, ?)", found)


def _has_identity(name: str) -> str:
    values = f"(SELECT value FROM hidden_identities WHERE file = '{name}')"
    return "(" + " OR ".join(f"coalesce({column}, '') IN {values}" for column in TEXT_COLUMNS[name]) + ")"


def _log_and_keep(con: duckdb.DuckDBPyConnection, name: str, columns: str) -> None:
    """Log the rows of `checked` that have a problem, keep the others as clean.<name>."""
    con.execute(f"INSERT INTO row_log SELECT '{name}.csv', line, problem FROM checked WHERE problem IS NOT NULL")
    con.execute(f"CREATE TABLE clean.{name} AS SELECT line, {columns} FROM checked WHERE problem IS NULL")
    con.execute("DROP TABLE checked")


def _log(con: duckdb.DuckDBPyConnection, name: str, rule: str, condition: str) -> None:
    con.execute(f"INSERT INTO row_log SELECT '{name}.csv', line, '{rule}' FROM clean.{name} WHERE {condition}")


def _clean_patients(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("""CREATE TABLE checked AS
        SELECT *, to_day(BIRTHDATE) AS birth_date, to_day(DEATHDATE) AS death_date,
            CASE WHEN copy > 1 THEN 'exact_duplicate'
                 WHEN Id IS NULL OR BIRTHDATE IS NULL THEN 'missing_required'
                 WHEN birth_date IS NULL OR birth_date > current_date THEN 'impossible_date'
                 WHEN row_number() OVER (PARTITION BY lower(Id) ORDER BY line) > 1 THEN 'conflicting_patient'
            END AS problem
        FROM raw_patients""")
    _log_and_keep(con, "patients", """
        lower(Id) AS patient_id, concat_ws(' ', FIRST, LAST, MAIDEN) AS full_name, concat_ws(' ', ADDRESS, CITY, ZIP) AS address,
        SSN AS ssn, DRIVERS AS licence, PASSPORT AS passport, birth_date, DEATHDATE AS raw_death,
        CASE WHEN death_date >= birth_date THEN death_date END AS death_date,
        CASE upper(GENDER) WHEN 'F' THEN 'female' WHEN 'M' THEN 'male' ELSE 'unknown' END AS sex,
        lower(coalesce(RACE, 'unknown')) AS race, lower(coalesce(ETHNICITY, 'unknown')) AS ethnicity""")
    _log(con, "patients", "bad_end_date_blanked", "raw_death IS NOT NULL AND death_date IS NULL")


def _check_events(con: duckdb.DuckDBPyConnection, name: str, date: str, missing: str, extra_columns: str = "", extra_checks: str = "") -> None:
    """Checks shared by the three event files, in order: the first problem found is the one logged."""
    con.execute(f"""CREATE TABLE checked AS
        SELECT r.*, to_day({date}) AS start_date, birth_date, death_date, lower(PATIENT) AS patient_id {extra_columns},
            CASE WHEN copy > 1 THEN 'exact_duplicate'
                 WHEN PATIENT IS NULL OR {date} IS NULL OR {missing} THEN 'missing_required'
                 WHEN {_has_identity(name)} THEN 'identity_in_text'
                 WHEN birth_date IS NULL THEN 'unknown_patient'
                 WHEN start_date IS NULL OR start_date > current_date THEN 'impossible_date'
                 WHEN start_date < birth_date THEN 'before_birth'
                 {extra_checks}
            END AS problem
        FROM raw_{name} r LEFT JOIN clean.patients p ON p.patient_id = lower(r.PATIENT)""")


_STOP = "STOP, CASE WHEN to_day(STOP) >= start_date THEN to_day(STOP) END AS stop_date"
_AGE = "least(age_on(birth_date, start_date), 90)"  # 90 means "90 or over"


def _clean_conditions(con: duckdb.DuckDBPyConnection) -> None:
    _check_events(con, "conditions", "START", missing="CODE IS NULL")
    _log_and_keep(con, "conditions", f"""patient_id, ENCOUNTER AS encounter, CODE AS code,
        mode(DESCRIPTION) OVER (PARTITION BY CODE) AS name, start_date, {_STOP}, {_AGE} AS age_at_start, death_date""")
    _log(con, "conditions", "bad_end_date_blanked", "STOP IS NOT NULL AND stop_date IS NULL")


def _clean_medications(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE TABLE drug_names (raw_name VARCHAR, ingredients VARCHAR[])")
    descriptions = con.execute("SELECT DISTINCT DESCRIPTION FROM raw_medications WHERE DESCRIPTION IS NOT NULL").fetchall()
    if descriptions:
        con.executemany("INSERT INTO drug_names VALUES (?, ?)", [(text, ingredients(text)) for (text,) in descriptions])
    con.execute("CREATE TABLE drug_codes AS SELECT CODE, mode(DESCRIPTION) AS usual_name FROM raw_medications "
                "WHERE CODE IS NOT NULL AND DESCRIPTION IS NOT NULL GROUP BY 1")

    known_code = "CODE IN (SELECT CODE FROM drug_codes)"
    _check_events(con, "medications", "START", missing=f"(DESCRIPTION IS NULL AND NOT coalesce({known_code}, false))")
    con.execute("ALTER TABLE checked ADD COLUMN name VARCHAR")
    con.execute("UPDATE checked SET name = coalesce(checked.DESCRIPTION, (SELECT usual_name FROM drug_codes d WHERE d.CODE = checked.CODE))")
    con.execute("CREATE TABLE named AS SELECT * FROM checked LEFT JOIN drug_names n ON n.raw_name = checked.name")
    con.execute("DROP TABLE checked; ALTER TABLE named RENAME TO checked")
    _log_and_keep(con, "medications", f"""patient_id, ENCOUNTER AS encounter, PAYER AS payer, CODE AS code,
        DESCRIPTION AS written_name, array_to_string(ingredients, ' / ') AS drug, ingredients, start_date, {_STOP},
        REASONCODE AS reason_code, {_AGE} AS age_at_start, death_date""")
    _log(con, "medications", "bad_end_date_blanked", "STOP IS NOT NULL AND stop_date IS NULL")
    _log(con, "medications", "drug_name_filled", "written_name IS NULL")


def _clean_observations(con: duckdb.DuckDBPyConnection) -> None:
    con.execute("CREATE TABLE wrong_labels (code VARCHAR, written VARCHAR, low DOUBLE, high DOUBLE, actual VARCHAR)")
    con.executemany("INSERT INTO wrong_labels VALUES (?, ?, ?, ?, ?)", WRONG_LABELS)
    con.execute("CREATE TABLE limits (code VARCHAR, low DOUBLE, high DOUBLE)")
    con.executemany("INSERT INTO limits VALUES (?, ?, ?)", [(code, *test.plausible) for code, test in LAB_TESTS.items() if test.plausible])

    # A test we know to be numeric stays numeric even if its TYPE column says otherwise.
    con.execute(f"""CREATE TABLE measured AS
        SELECT o.* REPLACE (CASE WHEN lower(UNITS) = 'null' THEN NULL ELSE UNITS END AS UNITS),
               lower(coalesce(TYPE, '')) = 'numeric' OR o.CODE IN {tuple(LAB_TESTS)} AS is_number,
               try_cast(VALUE AS DOUBLE) AS raw_value, w.actual IS NOT NULL AS wrong_label,
               coalesce(w.actual, nullif(UNITS, 'null')) AS written_unit
        FROM raw_observations o LEFT JOIN wrong_labels w
          ON w.code = o.CODE AND w.written = UNITS AND try_cast(VALUE AS DOUBLE) BETWEEN w.low AND w.high""")
    con.execute("DROP TABLE raw_observations; ALTER TABLE measured RENAME TO raw_observations")

    con.execute("CREATE TABLE unit_rules (code VARCHAR, written VARCHAR, unit VARCHAR, factor DOUBLE, shift DOUBLE, rule VARCHAR)")
    counts = con.execute("SELECT CODE, written_unit, count(*) FROM raw_observations WHERE is_number AND CODE IS NOT NULL GROUP BY ALL ORDER BY ALL").fetchall()
    if counts:
        con.executemany("INSERT INTO unit_rules VALUES (?, ?, ?, ?, ?, ?)", unit_rules(counts))
    con.execute("""CREATE TABLE converted AS
        SELECT o.*, u.unit AS unit, u.rule AS unit_rule, raw_value * u.factor + u.shift AS amount, l.low, l.high
        FROM raw_observations o
        LEFT JOIN unit_rules u ON o.is_number AND u.code = o.CODE AND u.written IS NOT DISTINCT FROM o.written_unit
        LEFT JOIN limits l ON l.code = o.CODE""")
    con.execute("DROP TABLE raw_observations; ALTER TABLE converted RENAME TO raw_observations")

    _check_events(con, "observations", "DATE", missing="CODE IS NULL OR VALUE IS NULL", extra_checks="""
                 WHEN is_number AND (raw_value IS NULL OR NOT isfinite(raw_value)) THEN 'not_a_number'
                 WHEN unit_rule IN ('missing_unit', 'unknown_unit') THEN unit_rule
                 WHEN amount NOT BETWEEN low AND high THEN 'impossible_value'""")
    _log_and_keep(con, "observations", f"""patient_id, ENCOUNTER AS encounter, CODE AS code,
        CASE WHEN is_number THEN mode(DESCRIPTION) OVER (PARTITION BY CODE) ELSE DESCRIPTION END AS name,
        CASE WHEN unit_rule = 'unit_converted' THEN round(amount, 2) ELSE amount END AS value,
        CASE WHEN NOT is_number THEN VALUE END AS value_text, unit, unit_rule, wrong_label,
        start_date AS obs_date, {_AGE} AS age_at_test, death_date""")
    _log(con, "observations", "unit_label_corrected", "wrong_label")
    _log(con, "observations", "unit_converted", "unit_rule = 'unit_converted' AND NOT wrong_label")
    _log(con, "observations", "unit_spelling", "unit_rule = 'unit_spelling'")


def _set_latest_age(con: duckdb.DuckDBPyConnection) -> None:
    """Age at death, or on the last day of data for patients still alive (90 means 90 or over)."""
    con.execute("ALTER TABLE clean.patients ADD COLUMN age_latest INTEGER")
    con.execute(f"""UPDATE clean.patients SET age_latest = least(90, age_on(birth_date, greatest(birth_date, coalesce(death_date, (
        SELECT max(day) FROM (SELECT max(start_date) AS day FROM clean.conditions UNION ALL SELECT max(start_date) FROM clean.medications
                              UNION ALL SELECT max(obs_date) FROM clean.observations)), birth_date))))""")
