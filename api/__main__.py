"""Start the web interface: python -m api"""

import argparse
import sys
from pathlib import Path

import uvicorn

from api import assistant
from api.app import create_app
from pipeline.cli import ROOT
from pipeline.run import DATABASE


def main() -> int:
    parser = argparse.ArgumentParser(prog="python -m api", description="Serve the counting API and the web interface.")
    parser.add_argument("--out", type=Path, default=ROOT / "out", help="folder written by python -m pipeline")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--with-ai", action="store_true", help="download the optional local AI model first (needs Ollama)")
    options = parser.parse_args()
    if not (options.out / DATABASE).exists():
        print(f"No private dataset in {options.out}. Run first: python -m pipeline --data <folder>", file=sys.stderr)
        return 1
    if options.with_ai:
        print(f"Preparing the local AI model {assistant.MODEL} (about 2 GB the first time)...", flush=True)
        try:
            assistant.prepare()
        except OSError:
            print("Ollama does not answer: install it from https://ollama.com, then try again. Starting without AI.", file=sys.stderr)
    print(f"Open http://127.0.0.1:{options.port}")
    uvicorn.run(create_app(options.out), host="127.0.0.1", port=options.port, log_level="warning")
    return 0


raise SystemExit(main())
