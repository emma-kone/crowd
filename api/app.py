"""HTTP endpoints. Every number that leaves goes through Dataset.answer."""

import json
import mimetypes
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api import assistant
from api.catalog import Catalog
from api.dataset import Dataset
from api.phrase import Phrase, understand
from demo.attacks import ATTACKS, Outcome, run_attack
from pipeline.cohort import Answer, Criterion, QuestionError
from pipeline.research_question import CRITERIA
from pipeline.run import DATABASE

WEB = Path(__file__).resolve().parent.parent / "web" / "dist"

# Some Windows machines declare .js as plain text, and browsers then refuse to run it.
mimetypes.add_type("text/javascript", ".js")


class Question(BaseModel):
    criteria: Annotated[list[Criterion], Field(max_length=12)] = []


class Sentence(BaseModel):
    text: Annotated[str, Field(max_length=500)]


class Arrival(BaseModel):
    newcomers: int


def create_app(output: Path) -> FastAPI:
    """App serving the private dataset found in `output` (the folder written by the pipeline)."""
    dataset = Dataset(output / DATABASE)
    report = json.loads((output / "report.json").read_text(encoding="utf-8"))
    app = FastAPI(title="Crowd", description="Counts patients without ever showing one.")

    @app.exception_handler(QuestionError)
    def explain(_: Request, problem: QuestionError) -> JSONResponse:
        return JSONResponse({"detail": str(problem)}, status_code=422)

    @app.get("/api/catalog")
    def get_catalog() -> Catalog:
        """Diagnoses, drugs and lab tests that can be searched."""
        return dataset.catalog

    @app.get("/api/example")
    def get_example() -> Question:
        """The hackathon question, to fill the screen on the first visit."""
        return Question(criteria=CRITERIA)

    @app.post("/api/count")
    def count(question: Question) -> Answer:
        """Number of patients matching every criterion, or a refusal under 10."""
        return dataset.answer(question.criteria)

    @app.post("/api/phrase")
    def read_phrase(sentence: Sentence) -> Phrase:
        """Criteria found in a sentence, with the words that were not understood."""
        return understand(sentence.text, dataset.catalog)

    @app.get("/api/assistant")
    def get_assistant() -> dict:
        """Whether the optional local AI is ready on this computer."""
        return {"available": assistant.available()}

    @app.post("/api/assistant/suggest")
    def suggest(sentence: Sentence) -> list[assistant.Suggestion]:
        """Criteria the local AI proposes for words the dictionary does not know."""
        return assistant.suggest(sentence.text, dataset.catalog)

    @app.get("/api/report")
    def get_report() -> dict:
        """What the pipeline did to every row."""
        return report

    @app.post("/api/demo/arrival")
    def arrival() -> Arrival:
        """Demo only: simulate a delivery of new made-up patients, in memory."""
        return Arrival(newcomers=dataset.simulate_arrival())

    @app.post("/api/demo/attacks/{attack}")
    def attack(attack: str) -> Outcome:
        """Demo only: send one bad input through the real code."""
        if attack not in ATTACKS:
            raise HTTPException(404, "Unknown attack")
        return run_attack(attack, dataset)

    if WEB.is_dir():
        app.mount("/", StaticFiles(directory=WEB, html=True))
    return app
