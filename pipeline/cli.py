"""Command line: python -m pipeline --data <folder>"""

import argparse
import sys
import time
from pathlib import Path

from pipeline.ingest import DataFolderError
from pipeline.leak_check import LeakFound
from pipeline.run import ChecksDisagree, run

ROOT = Path(__file__).resolve().parent.parent


def main(arguments: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m pipeline", description="Turn raw patient CSV files into one clean, private dataset.")
    parser.add_argument("--data", type=Path, required=True, help="folder with patients.csv, conditions.csv, medications.csv and observations.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "out", help="where to write the private dataset and the report (default: out)")
    parser.add_argument("--key-file", type=Path, default=ROOT / ".secret" / "crowd.key", help="secret key for the made-up IDs, created on the first run")
    options = parser.parse_args(arguments)

    start = time.perf_counter()
    try:
        result = run(options.data, options.out, options.key_file, say=lambda step: print(f"  {step}...", flush=True))
    except (DataFolderError, LeakFound, ChecksDisagree) as problem:
        print(f"\nSTOPPED: {problem}", file=sys.stderr)
        return 1

    print(f"\n{result.report['question']}")
    print(f"ANSWER: {result.answer.count} patients" if result.answer.status == "ok" else "ANSWER: refused, fewer than 10 patients match")
    print("\nFile                received       kept  rejected   removed")
    for file in result.report["files"]:
        print(f"{file['file']:<18}{file['received']:>10,} {file['kept']:>10,} {file['rejected']:>9,} {file['removed']:>9,}")
    print(f"\nPrivate dataset and full report: {options.out}  ({time.perf_counter() - start:.0f} s)")
    return 0
