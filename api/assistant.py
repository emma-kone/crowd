"""Optional local AI (Ollama on this computer). Everything works without it.

It only translates everyday words into medical terms. It never counts and never sees a patient
or a total. A term must exist in the catalog to be suggested, and the user decides.
"""

import json
import os
import urllib.request

from api.catalog import Catalog, drug_families
from api.phrase import is_negation, names_medicine, understand
from pipeline.cohort import Criterion, Diagnosis, Drug, Lab

URL = "http://127.0.0.1:11434/api"
MODEL = os.environ.get("CROWD_AI_MODEL", "llama3.2:3b")

TRANSLATE = (
    "A researcher describes patients in everyday words, in any language. Translate the health problem or treatment they "
    "mean into standard English medical terms: a disease, a generic drug or a lab test. "
    "Give 1 to 3 short terms, most likely first. Give an empty list when the unknown words are not medical."
)
CHOOSE_FAMILY = (
    "A researcher describes the medicines patients take, in everyday words, in any language. "
    "Choose the one family of drugs used for that purpose. Give an empty list when no family fits.\nFamilies:\n"
)

Suggestion = Diagnosis | Drug | Lab


def _call(path: str, body: dict | None = None, timeout: float = 90) -> dict:
    data = None if body is None else json.dumps(body).encode()
    request = urllib.request.Request(f"{URL}/{path}", data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.load(response)


def available() -> bool:
    try:
        return MODEL in [model["name"] for model in _call("tags", timeout=1)["models"]]
    except (OSError, ValueError, KeyError):
        return False


def prepare() -> None:
    """Download the model once. Ollama must be installed and running."""
    if not available():
        _call("pull", {"model": MODEL, "stream": False}, timeout=3600)


def _ask(system: str, user: str, field: str, kind: dict):
    """One question to the model, answered as JSON. None when it fails or answers nonsense."""
    schema = {"type": "object", "properties": {field: kind}, "required": [field]}
    try:
        answer = _call("chat", {
            "model": MODEL, "stream": False, "format": schema, "keep_alive": "30m",
            "options": {"temperature": 0, "num_predict": 200},
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        })
        return json.loads(answer["message"]["content"])[field]
    except (OSError, ValueError, KeyError, TypeError):
        return None


def suggest(sentence: str, catalog: Catalog) -> list[Suggestion]:
    """Criteria for the words of a sentence the dictionary does not know. The user decides whether to use them."""
    read = understand(sentence, catalog)
    for words in filter(is_negation, read.not_understood):  # "without asthma" must never become "asthma"
        sentence = sentence.replace(words, "")
    unknown = [words for words in read.not_understood if not is_negation(words)]
    if not unknown:
        return []
    # For "medicine for...", the model picks among our families: left free, it answered with the disease.
    medicine = any(map(names_medicine, unknown))
    term = {"type": "string", "enum": list(drug_families())} if medicine else {"type": "string"}
    families = "\n".join(f"{name}: {family['use']}" for name, family in drug_families().items())
    terms = _ask(CHOOSE_FAMILY + families if medicine else TRANSLATE,
                 f"Sentence: {sentence}\nUnknown words: {', '.join(unknown)}",
                 "terms", {"type": "array", "items": term, "maxItems": 1 if medicine else 3})
    suggestions: list[Suggestion] = []
    for term in terms if isinstance(terms, list) else []:
        for criterion in understand(str(term)[:100], catalog).criteria:
            known = {code for other in suggestions + read.criteria for code in _codes(other)}
            if isinstance(criterion, Suggestion) and known.isdisjoint(_codes(criterion)):
                suggestions.append(criterion)
    return suggestions[:3]


def _codes(criterion: Criterion) -> set[str]:
    match criterion:
        case Diagnosis():
            return set(criterion.codes)
        case Drug():
            return set(criterion.names)
        case Lab():
            return {criterion.code}
    return set()
