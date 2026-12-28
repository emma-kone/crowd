"""Runs the steps in order and publishes the result only if every check passes."""

import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import duckdb

from pipeline import ingest, leak_check, normalize, privacy, report, research_question
from pipeline.cohort import Answer, count_steps
from pipeline.recount import recount
from pipeline.rules import RULES

DATABASE = "clinical_private.duckdb"


class ChecksDisagree(Exception):
    """The independent answers differ, so the result cannot be trusted."""


@dataclass
class Result:
    answer: Answer
    report: dict


def run(data: Path, output: Path, key_file: Path, say: Callable[[str], None] = lambda _: None) -> Result:
    """Clean `data`, write the private dataset and its report to `output`.

    Everything is first written to a temporary folder. It only moves to `output`
    once the answers agree and the leak check finds nothing.
    """
    output.mkdir(parents=True, exist_ok=True)
    draft = Path(tempfile.mkdtemp(prefix=".draft-", dir=output))
    con = duckdb.connect()  # in memory: real identities never touch the disk
    try:
        say("Loading the four files")
        ingest.load(con, data)
        received = report.count_lines(con)

        say("Cleaning dates, drug names, units, repeated and orphan rows")
        scanner = normalize.scanner_for(con)
        normalize.normalize(con, scanner)

        say("Replacing identities and shifting dates")
        privacy.write_private(con, draft / DATABASE, privacy.Pseudonymizer(privacy.load_key(key_file)))

        say("Answering the research question three ways")
        before = _count(con, "memory.clean")
        after = _count(con, "private.main")
        independent = recount(data)
        if not before == after == independent:
            raise ChecksDisagree("The three answers to the research question differ. Nothing was published.")
        total = con.execute("SELECT count(*) FROM private.patients").fetchone()[0]
        enough = before >= privacy.SMALL_GROUP
        answer = Answer(status="ok" if enough else "refused", count=before if enough else None,
                        reason=None if enough else "small_group", total=total)

        say("Searching every output for real names, addresses and ID numbers")
        visible = answer.count
        checks = {"sql_before_shift": visible, "sql_after_shift": visible, "python_recount": visible, "leaks": 0}
        con.execute("CREATE TABLE rule_actions (rule VARCHAR, action VARCHAR)")
        con.executemany("INSERT INTO rule_actions VALUES (?, ?)", [(name, rule.action) for name, rule in RULES.items()])
        summary = report.build(con, received, checks, answer, research_question.TEXT)
        files = report.write(con, summary, draft)
        if leaks := leak_check.check_database(con, "private", scanner) + leak_check.check_files(files, scanner):
            raise leak_check.LeakFound(f"Real identities found in {', '.join(leaks)}. Nothing was published.")

        con.execute("USE memory; DETACH private")
        for path in draft.iterdir():
            path.replace(output / path.name)
        return Result(answer, summary)
    finally:
        con.close()
        shutil.rmtree(draft, ignore_errors=True)


def _count(con: duckdb.DuckDBPyConnection, schema: str) -> int:
    con.execute(f"USE {schema}")
    count = count_steps(con, research_question.CRITERIA)[-1]
    con.execute("USE memory.main")
    return count
