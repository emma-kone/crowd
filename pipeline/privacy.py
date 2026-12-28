"""Step 3. Replace every identity with a stable made-up ID and shift the dates."""

import hashlib
import hmac
import secrets
from pathlib import Path

import duckdb

SMALL_GROUP = 10  # fewer patients than this could be recognised
MAX_SHIFT_DAYS = 365


class Pseudonymizer:
    """Turns real values into made-up ones with a secret key (HMAC-SHA256).

    The same value always gives the same ID, so records still connect. Without the key
    nobody can rebuild the link, even by hashing every possible SSN.
    """

    def __init__(self, key: bytes):
        self._key = key

    def _digest(self, purpose: str, value: str) -> str:
        return hmac.new(self._key, f"{purpose}:{value}".encode(), hashlib.sha256).hexdigest()

    def token(self, kind: str, value: str) -> str:
        return f"{kind}_{self._digest(kind, value)[:16]}"

    def shift_days(self, patient: str) -> int:
        """1 to 365 days into the past, one number per patient. Never into the future."""
        return -1 - int(self._digest("shift", patient), 16) % MAX_SHIFT_DAYS


def load_key(path: Path) -> bytes:
    """Read the secret key, or create it on the first run. It is never committed."""
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(secrets.token_hex(32), encoding="ascii")
        path.chmod(0o600)
    return bytes.fromhex(path.read_text(encoding="ascii").strip())


def write_private(con: duckdb.DuckDBPyConnection, output: Path, pseudonymizer: Pseudonymizer) -> None:
    """Write the private database from the `clean` tables. Real values never leave memory."""
    con.create_function("token", pseudonymizer.token, ["VARCHAR", "VARCHAR"], "VARCHAR")
    con.create_function("shift_days", pseudonymizer.shift_days, ["VARCHAR"], "INTEGER")
    con.execute("CREATE TABLE people AS SELECT patient_id AS real_id, token('patient', patient_id) AS patient_id, "
                "shift_days(patient_id) AS shift FROM clean.patients")
    con.execute("""CREATE TABLE visits AS SELECT encounter AS real_id, token('visit', encounter) AS encounter_id FROM (
                       SELECT encounter FROM clean.conditions UNION SELECT encounter FROM clean.medications
                       UNION SELECT encounter FROM clean.observations) WHERE encounter IS NOT NULL""")
    con.execute("CREATE TABLE payers AS SELECT payer AS real_id, token('payer', payer) AS payer_id "
                "FROM (SELECT DISTINCT payer FROM clean.medications WHERE payer IS NOT NULL)")
    _hide_small_groups(con)

    # Rows are written in the order of the made-up IDs: the original order is a clue too.
    con.execute(f"ATTACH '{str(output).replace(chr(39), chr(39) * 2)}' AS private")
    con.execute("""CREATE TABLE private.patients AS
        SELECT p.patient_id, token('name', full_name) AS name_id, token('address', address) AS address_id,
               token('ssn', ssn) AS ssn_id, token('licence', licence) AS licence_id, token('passport', passport) AS passport_id,
               CASE WHEN age_latest < 90 THEN birth_date + shift END AS birth_date, death_date + shift AS death_date,
               sex, race, ethnicity, age_latest
        FROM clean.patients c JOIN people p ON p.real_id = c.patient_id ORDER BY p.patient_id""")
    con.execute("""CREATE TABLE private.conditions AS
        SELECT p.patient_id, encounter_id, code, name, start_date + shift AS start_date, stop_date + shift AS stop_date, age_at_start
        FROM clean.conditions c JOIN people p ON p.real_id = c.patient_id LEFT JOIN visits v ON v.real_id = encounter
        ORDER BY p.patient_id, start_date, code""")
    con.execute("""CREATE TABLE private.medications AS
        SELECT p.patient_id, encounter_id, payer_id, code, drug, ingredients, start_date + shift AS start_date,
               stop_date + shift AS stop_date, reason_code, age_at_start
        FROM clean.medications c JOIN people p ON p.real_id = c.patient_id LEFT JOIN visits v ON v.real_id = encounter
        LEFT JOIN payers y ON y.real_id = payer ORDER BY p.patient_id, start_date, code""")
    con.execute("""CREATE TABLE private.observations AS
        SELECT p.patient_id, encounter_id, code, name, value, value_text, unit, obs_date + shift AS obs_date, age_at_test
        FROM clean.observations c JOIN people p ON p.real_id = c.patient_id LEFT JOIN visits v ON v.real_id = encounter
        ORDER BY p.patient_id, obs_date, code""")


def _hide_small_groups(con: duckdb.DuckDBPyConnection) -> None:
    """Hide the values so rare that they would point to one person."""
    for column in ("race", "ethnicity"):
        rare = f"SELECT {column} FROM clean.patients GROUP BY 1 HAVING count(*) < {SMALL_GROUP}"
        con.execute(f"INSERT INTO row_log SELECT 'patients.csv', line, 'rare_race_grouped' FROM clean.patients WHERE {column} IN ({rare})")
        con.execute(f"UPDATE clean.patients SET {column} = 'other' WHERE {column} IN ({rare})")
    con.execute("INSERT INTO row_log SELECT 'patients.csv', line, 'birth_date_withheld' FROM clean.patients WHERE age_latest >= 90")

    con.execute(f"""CREATE TABLE rare_texts AS SELECT code, value_text FROM clean.observations WHERE value_text IS NOT NULL
                    GROUP BY ALL HAVING count(DISTINCT patient_id) < {SMALL_GROUP}""")
    con.execute("INSERT INTO row_log SELECT 'observations.csv', line, 'rare_text_withheld' "
                "FROM clean.observations JOIN rare_texts USING (code, value_text)")
    con.execute("UPDATE clean.observations SET value_text = '(withheld)' FROM rare_texts r "
                "WHERE observations.code = r.code AND observations.value_text = r.value_text")
