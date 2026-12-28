"""Terminal demo: python -m demo"""

import argparse
import sys
from pathlib import Path

from api.dataset import Dataset
from demo.attacks import ATTACKS, run_attack
from pipeline.cli import ROOT
from pipeline.research_question import CRITERIA, TEXT
from pipeline.run import DATABASE


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m demo", description="Answer the research question, then try to break the pipeline.")
    parser.add_argument("--out", type=Path, default=ROOT / "out", help="folder written by python -m pipeline")
    database = parser.parse_args().out / DATABASE
    if not database.exists():
        print(f"{database} does not exist yet. Run first: python -m pipeline --data <folder>", file=sys.stderr)
        return 1

    dataset = Dataset(database)
    answer = dataset.answer(CRITERIA)
    print(f"{TEXT}\n  -> {answer.count if answer.status == 'ok' else 'refused'}\n\nBad inputs")
    for name in ATTACKS:
        outcome = run_attack(name, dataset)
        print(f"\n{name}")
        print(f"  sent     {outcome.sent or [c.model_dump() for c in outcome.criteria]}")
        print(f"  verdict  {outcome.verdict} ({outcome.rule}){f', stored as {outcome.stored}' if outcome.stored else ''}")
        if outcome.answer_after is not None:
            print(f"  answer   {outcome.answer_before} before, {outcome.answer_after} after")
    return 0


raise SystemExit(main())
