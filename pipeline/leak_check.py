"""The last gate: search every output for real identities, and block publication if one is found.

The same scanner also runs on the medical text fields when files come in, so a name
hidden in a drug description is stopped at the door, and the gate proves it at the exit.
"""

import re
import unicodedata
from collections.abc import Iterable, Iterator
from pathlib import Path

import duckdb

TOKEN = re.compile(r"^[a-z]+_[0-9a-f]{16}$")
_DIGITS = re.compile(r"\d+")
_WORD = re.compile(r"\w+")


class LeakFound(Exception):
    """Real identities were found in the output. The message never repeats them."""


def words(text: str) -> tuple[str, ...]:
    """Lowercase words without accents: "José-Luis" becomes ("jose", "luis")."""
    plain = unicodedata.normalize("NFD", text.lower())
    return tuple(_WORD.findall("".join(c for c in plain if not unicodedata.combining(c))))


class IdentityScanner:
    """Finds real names, addresses and ID numbers inside any text.

    Each identity is a short sequence of words. A family name alone is only searched
    when it carries digits (as in "Martinet123"): plain surnames are also medical
    words ("Murphy's sign", "white oak"), so those need the first name next to them.
    """

    def __init__(self, patients: Iterable[dict[str, str | None]]):
        self.identities: set[tuple[str, ...]] = set()
        for patient in patients:
            self.identities.update(filter(None, self._identities_of(patient)))
        self.lengths: dict[str, set[int]] = {}
        for identity in self.identities:
            self.lengths.setdefault(identity[0], set()).add(len(identity))

    @staticmethod
    def _identities_of(patient: dict[str, str | None]) -> Iterator[tuple[str, ...]]:
        first = words(patient["FIRST"] or "")
        for family in (words(patient["LAST"] or ""), words(patient["MAIDEN"] or "")):
            if first and family:
                without_digits = [tuple(filter(None, (_DIGITS.sub("", w) for w in name))) for name in (first, family)]
                for given, surname in ((first, family), without_digits):
                    if given and surname:
                        yield given + surname
                        yield surname + given
        for name in (patient["FIRST"], patient["LAST"], patient["MAIDEN"]):
            if name and _DIGITS.search(name):
                yield words(name)
        for column in ("Id", "SSN", "DRIVERS", "PASSPORT"):
            number = words(patient[column] or "")
            if len("".join(number)) >= 6:
                yield number
                yield ("".join(number),)
        for column in ("LAT", "LON"):
            coordinate = words(patient[column] or "")
            if len("".join(coordinate)) >= 8:
                yield coordinate
        address = words(patient["ADDRESS"] or "")
        if len(address) >= 2:
            yield address[:3]  # "12 Example Street": enough to find the house

    def finds(self, text: str) -> bool:
        found = words(text)
        return any(
            found[start : start + length] in self.identities
            for start, word in enumerate(found)
            for length in self.lengths.get(word, ())
        )


def check_database(con: duckdb.DuckDBPyConnection, catalog: str, scanner: IdentityScanner) -> list[str]:
    """Places (table.column) of the output database where a real identity appears."""
    text_columns = con.execute(
        """SELECT table_name, column_name FROM duckdb_columns()
           WHERE database_name = ? AND data_type LIKE 'VARCHAR%' ORDER BY ALL""",
        [catalog],
    ).fetchall()
    leaks = []
    for table, column in text_columns:
        is_list = con.execute(f"SELECT typeof({column}) LIKE '%[]' FROM {catalog}.{table} LIMIT 1").fetchone()
        value = f"array_to_string({column}, ' / ')" if is_list and is_list[0] else column
        values = con.execute(f"SELECT DISTINCT {value} FROM {catalog}.{table} WHERE {column} IS NOT NULL").fetchall()
        if any(not TOKEN.match(value) and scanner.finds(value) for (value,) in values):
            leaks.append(f"{table}.{column}")
    return leaks


def check_files(paths: Iterable[Path], scanner: IdentityScanner) -> list[str]:
    """Names of the text files where a real identity appears."""
    return [path.name for path in paths if scanner.finds(path.read_text(encoding="utf-8"))]
