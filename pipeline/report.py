"""Step 5. Say what happened to every row, without copying any of them."""

import json
from pathlib import Path

import duckdb

from pipeline.cohort import Answer
from pipeline.ingest import COLUMNS
from pipeline.rules import RULES

# Rules that touch a whole column are counted here instead of being logged row by row.
_WHOLE_COLUMN = [
    ("medications", "time_removed", "true"),
    ("observations", "time_removed", "true"),
    ("medications", "generic_drug_name", "lower(written_name) IS DISTINCT FROM drug"),
    ("conditions", "blank_end_date", "STOP IS NULL"),
    ("medications", "blank_end_date", "STOP IS NULL"),
    ("observations", "blank_visit", "encounter IS NULL"),
    ("conditions", "after_death", "start_date > death_date"),
    ("medications", "after_death", "start_date > death_date"),
    ("observations", "after_death", "obs_date > death_date"),
]


def count_lines(con: duckdb.DuckDBPyConnection) -> dict[str, int]:
    """Rows received per file, before any cleaning (malformed lines included)."""
    return {
        name: con.execute(f"SELECT (SELECT count(*) FROM raw_{name}) + (SELECT count(*) FROM row_log WHERE file = ?)", [f"{name}.csv"]).fetchone()[0]
        for name in COLUMNS
    }


def build(con: duckdb.DuckDBPyConnection, received: dict[str, int], checks: dict, answer: Answer, question: str) -> dict:
    counts = con.execute("SELECT file, rule, count(*) FROM row_log GROUP BY ALL").fetchall()
    counts += [(f"{name}.csv", rule, con.execute(f"SELECT count(*) FROM clean.{name} WHERE {condition}").fetchone()[0])
               for name, rule, condition in _WHOLE_COLUMN]
    look_alikes = con.execute("SELECT count(*) - count(DISTINCT (patient_id, code, drug, start_date, stop_date)) FROM clean.medications").fetchone()[0]
    counts.append(("medications.csv", "look_alike", look_alikes))

    kept = {name: con.execute(f"SELECT count(*) FROM clean.{name}").fetchone()[0] for name in COLUMNS}
    order = list(RULES)
    return {
        "question": question,
        "answer": answer.model_dump(),
        "checks": checks,
        "files": [
            {"file": f"{name}.csv", "received": received[name], "kept": kept[name],
             **{action: sum(n for file, rule, n in counts if file == f"{name}.csv" and RULES[rule].action == action) for action in ("rejected", "removed")}}
            for name in COLUMNS
        ],
        "rules": [
            {"file": file, "rule": rule, "action": RULES[rule].action, "rows": rows, "why": RULES[rule].why}
            for file, rule, rows in sorted(counts, key=lambda c: (order.index(c[1]), c[0])) if rows
        ],
    }


def write(con: duckdb.DuckDBPyConnection, report: dict, folder: Path) -> list[Path]:
    """Write report.json, report.md and row_log.csv. Returns their paths."""
    paths = [folder / "report.json", folder / "report.md", folder / "row_log.csv"]
    paths[0].write_text(json.dumps(report, indent=2), encoding="utf-8")
    paths[1].write_text(to_markdown(report), encoding="utf-8")
    con.execute(f"COPY (SELECT file, line, action, rule FROM row_log JOIN rule_actions USING (rule) ORDER BY file, line) "
                f"TO '{str(paths[2]).replace(chr(39), chr(39) * 2)}' (HEADER)")
    return paths


def to_markdown(report: dict) -> str:
    answer, checks = report["answer"], report["checks"]
    lines = [
        "# Pipeline report", "", f"**{report['question']}**", "",
        f"Answer: **{answer['count'] if answer['status'] == 'ok' else 'refused, fewer than 10 patients'}**", "",
        "| Check | Result |", "|---|---|",
        f"| SQL on the clean data | {_shown(checks['sql_before_shift'])} |",
        f"| SQL on the private data, dates shifted | {_shown(checks['sql_after_shift'])} |",
        f"| Independent Python recount on the raw files | {_shown(checks['python_recount'])} |",
        f"| Real identities found in the outputs | {checks['leaks']} |", "",
        "## Rows per file", "", "| File | Received | Kept | Rejected | Removed |", "|---|--:|--:|--:|--:|",
        *(f"| {f['file']} | {f['received']:,} | {f['kept']:,} | {f['rejected']:,} | {f['removed']:,} |" for f in report["files"]), "",
        "## Rows per rule", "", "| File | Rule | Action | Rows | Why |", "|---|---|---|--:|---|",
        *(f"| {r['file']} | {r['rule']} | {r['action']} | {r['rows']:,} | {r['why']} |" for r in report["rules"]), "",
    ]
    return "\n".join(lines)


def _shown(count: int | None) -> str:
    return "under 10" if count is None else str(count)
