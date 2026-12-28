"""Writes a small data folder with the same layout as the real one, and invented people.

60 patients take metformin and have type 2 diabetes. By construction, exactly 30 of them match
the research question; the others miss it for one precise reason each.
"""

import csv
import uuid
from pathlib import Path

HEADERS = {
    "patients": "Id,BIRTHDATE,DEATHDATE,SSN,DRIVERS,PASSPORT,PREFIX,FIRST,LAST,SUFFIX,MAIDEN,MARITAL,RACE,ETHNICITY,GENDER,BIRTHPLACE,"
                "ADDRESS,CITY,STATE,COUNTY,ZIP,LAT,LON,HEALTHCARE_EXPENSES,HEALTHCARE_COVERAGE",
    "conditions": "START,STOP,PATIENT,ENCOUNTER,CODE,DESCRIPTION",
    "medications": "START,STOP,PATIENT,PAYER,ENCOUNTER,CODE,DESCRIPTION,BASE_COST,PAYER_COVERAGE,DISPENSES,TOTALCOST,REASONCODE,REASONDESCRIPTION",
    "observations": "DATE,PATIENT,ENCOUNTER,CODE,DESCRIPTION,VALUE,UNITS,TYPE",
}
FIRST_NAMES = ["Awa", "Lena", "Marco", "Ines", "Tomas", "Yuki", "Nadia", "Oscar", "Priya", "Ivan"]
LAST_NAMES = ["Martinet", "Kowalski", "Haddad", "Okafor", "Lindqvist", "Tanaka"]
METFORMIN = "24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet"
HBA1C = "Hemoglobin A1c/Hemoglobin.total in Blood"
EXPECTED_ANSWER = 30


def fake_id(*parts: object) -> str:
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, "-".join(map(str, parts))))


def patient(number: int, **changes: str) -> dict[str, str]:
    row = {
        "Id": fake_id("patient", number), "BIRTHDATE": f"{1950 + number % 30}-03-15", "SSN": f"999-{10 + number}-{2000 + number}",
        "DRIVERS": f"S9990{number:04}", "PASSPORT": f"X7770{number:04}X", "PREFIX": "Dr.",
        "FIRST": FIRST_NAMES[number % 10], "LAST": LAST_NAMES[number // 10 % 6], "RACE": "white", "ETHNICITY": "nonhispanic",
        "GENDER": "FM"[number % 2], "BIRTHPLACE": "Springfield", "ADDRESS": f"{100 + number} Larkspur Lane", "CITY": "Springfield",
        "STATE": "Massachusetts", "COUNTY": "Hampden County", "ZIP": "01101", "LAT": f"42.10{number:06}", "LON": f"-72.50{number:06}",
    }
    return row | changes


def condition(number: int, code: str = "44054006", name: str = "Diabetes", start: str = "2009-05-04") -> dict[str, str]:
    return {"START": start, "PATIENT": fake_id("patient", number), "ENCOUNTER": fake_id("visit", number), "CODE": code, "DESCRIPTION": name}


def medication(number: int, start: str = "2010-06-01T09:30:00Z", **changes: str) -> dict[str, str]:
    return {"START": start, "PATIENT": fake_id("patient", number), "PAYER": fake_id("payer"), "ENCOUNTER": fake_id("visit", number),
            "CODE": "860975", "DESCRIPTION": METFORMIN, "BASE_COST": "12.50", "DISPENSES": "1", "TOTALCOST": "12.50"} | changes


def hba1c(number: int, day: str = "2011-06-01T09:30:00Z", value: str = "6.8", **changes: str) -> dict[str, str]:
    return {"DATE": day, "PATIENT": fake_id("patient", number), "ENCOUNTER": fake_id("visit", number, day), "CODE": "4548-4",
            "DESCRIPTION": HBA1C, "VALUE": value, "UNITS": "%", "TYPE": "numeric"} | changes


def folder_rows() -> dict[str, list[dict[str, str]]]:
    rows = {
        "patients": [patient(n) for n in range(60)],
        "conditions": [condition(n) for n in range(60) if n not in range(30, 36)],     # 6 without diabetes
        "medications": [medication(n) for n in range(60)],
        "observations": [],
    }
    for n in range(60):
        if n in range(36, 42):
            rows["observations"].append(hba1c(n, "2010-06-01T23:59:00Z"))              # 6 tested on the first day itself
        elif n in range(42, 48):
            rows["observations"].append(hba1c(n, value="5.7"))                         # 6 exactly at the limit
        elif n in range(48, 54):
            rows["observations"].append(hba1c(n, "2009-06-01T09:30:00Z"))              # 6 tested before the drug
        else:
            rows["observations"].append(hba1c(n))
    for n in range(54, 60):
        rows["patients"][n]["BIRTHDATE"] = "1992-06-02"                                # 6 one day short of 18
    rows["patients"][0]["BIRTHDATE"] = "1992-06-01"                                    # turns 18 on the very day: counts
    return rows


def write_folder(folder: Path, extra: dict[str, list[dict[str, str]]] | None = None) -> Path:
    """Write the four files, with optional extra rows added at the end of each."""
    folder.mkdir(parents=True, exist_ok=True)
    for name, rows in folder_rows().items():
        with (folder / f"{name}.csv").open("w", encoding="utf-8", newline="") as file:
            writer = csv.DictWriter(file, HEADERS[name].split(","), lineterminator="\n")
            writer.writeheader()
            writer.writerows([*rows, *(extra or {}).get(name, [])])
    return folder
