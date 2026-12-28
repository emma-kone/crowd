"""Step 1. Load the four CSV files into one store, keeping each row's line number."""

import csv
import tempfile
from pathlib import Path

import duckdb

# Only these columns are read. Anything else in the files is ignored, so an
# unexpected column can never travel to the output.
COLUMNS = {
    "patients": [
        "Id", "BIRTHDATE", "DEATHDATE", "SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "MAIDEN",
        "RACE", "ETHNICITY", "GENDER", "BIRTHPLACE", "ADDRESS", "CITY", "ZIP", "LAT", "LON",
    ],
    "conditions": ["START", "STOP", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION"],
    "medications": ["START", "STOP", "PATIENT", "PAYER", "ENCOUNTER", "CODE", "DESCRIPTION", "REASONCODE"],
    "observations": ["DATE", "PATIENT", "ENCOUNTER", "CODE", "DESCRIPTION", "VALUE", "UNITS", "TYPE"],
}


class DataFolderError(Exception):
    """The folder does not have the expected files or columns."""


def load(con: duckdb.DuckDBPyConnection, folder: Path) -> None:
    """Create raw_patients, raw_conditions, raw_medications, raw_observations and the row log."""
    con.execute("CREATE TABLE row_log (file VARCHAR, line BIGINT, rule VARCHAR)")
    for name, columns in COLUMNS.items():
        path = folder / f"{name}.csv"
        if not path.is_file():
            raise DataFolderError(f"{name}.csv is missing from {folder}")
        with path.open("rb") as file:
            header = [column.strip().strip('"') for column in file.readline().decode("utf-8-sig", errors="replace").split(",")]
        if missing := [column for column in columns if column not in header]:
            raise DataFolderError(f"{name}.csv has no column {', '.join(missing)}")
        _load_file(con, name, path, header, columns)


def _load_file(con: duckdb.DuckDBPyConnection, name: str, path: Path, header: list[str], columns: list[str]) -> None:
    malformed, empty = _unusable_lines(path, len(header))
    if malformed:
        con.execute("INSERT INTO row_log SELECT ?, unnest(?), 'malformed_line'", [f"{name}.csv", malformed])
    skipped = sorted([*malformed, *empty])

    # Every column is read as text: guessing types would hide bad values.
    with tempfile.TemporaryDirectory() as folder:
        source = _copy_without(skipped, path, Path(folder) / path.name) if skipped else path
        con.execute(
            f"""CREATE TABLE loaded AS SELECT * FROM read_csv(?, columns = {dict.fromkeys(header, 'VARCHAR')},
                header = true, delim = ',', quote = '"', escape = '"', auto_detect = false)""",
            [str(source)],
        )

    # Blank text becomes NULL. Skipped lines shift the ones after them, so the line
    # number is the row position plus the number of lines skipped before it.
    cleaned = ", ".join(f"nullif(trim({column}), '') AS {column}" for column in columns)
    all_columns = ", ".join(f'"{column}"' for column in header)
    con.execute(
        f"""CREATE TABLE raw_{name} AS
            WITH gaps AS (SELECT line - 1 - skipped AS position, max(skipped) AS skipped
                          FROM (SELECT line, row_number() OVER (ORDER BY line) AS skipped FROM (SELECT unnest(?::BIGINT[]) AS line))
                          GROUP BY 1),
                 numbered AS (SELECT *, rowid AS position,
                                     row_number() OVER (PARTITION BY {all_columns} ORDER BY rowid) AS copy
                              FROM loaded)
            SELECT position + 2 + coalesce(skipped, 0) AS line, copy, {cleaned}
            FROM numbered ASOF LEFT JOIN gaps USING (position)""",
        [skipped],
    )
    con.execute("DROP TABLE loaded")


def _unusable_lines(path: Path, width: int) -> tuple[list[int], list[int]]:
    """Line numbers that cannot be read as `width` columns, and those that are empty.

    Checked line by line, so that one stray quote cannot swallow the rows after it.
    """
    malformed, empty = [], []
    with path.open("rb") as file:
        for number, line in enumerate(file, 1):
            if not line.strip():
                empty.append(number)
            elif (line.count(b",") != width - 1 or b'"' in line or not line.isascii()) and not _is_readable(line, width):
                malformed.append(number)
    return malformed, empty


def _is_readable(line: bytes, width: int) -> bool:
    try:
        rows = list(csv.reader([line.decode("utf-8-sig")], strict=True))
    except (UnicodeDecodeError, csv.Error):
        return False
    return len(rows) == 1 and len(rows[0]) == width


def _copy_without(skipped: list[int], path: Path, copy: Path) -> Path:
    """Temporary copy with only the readable lines and one kind of line ending."""
    unwanted = set(skipped)
    with path.open("rb") as source, copy.open("wb") as target:
        target.writelines(line.rstrip(b"\r\n") + b"\n" for number, line in enumerate(source, 1) if number not in unwanted)
    return copy
