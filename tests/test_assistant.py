"""The optional local AI, with a fake model: its mistakes must never reach the researcher."""

import json

import pytest

from api import assistant
from api.assistant import suggest


@pytest.fixture
def model(monkeypatch):
    """Sets what the model answers, and records what it was sent."""
    sent = []

    def answers(**content):
        def call(path, body=None, timeout=0):
            sent.append(body)
            return {"message": {"content": json.dumps(content)}}
        monkeypatch.setattr(assistant, "_call", call)
        return sent
    return answers


def test_everything_works_without_ollama(monkeypatch, catalog):
    def refuse(*_, **__):
        raise ConnectionRefusedError
    monkeypatch.setattr(assistant, "_call", refuse)
    assert not assistant.available()
    assert suggest("women with zucchero", catalog) == []


def test_family_becomes_its_exact_drugs(model, catalog):
    model(terms=["statins"])
    [criterion] = suggest("médicaments contre le cholestérol", catalog)
    assert set(criterion.names) == {"simvastatin", "atorvastatin"}


def test_suggestion_must_exist_in_the_catalog(model, catalog):
    model(terms=["Type 2 diabetes", "Dragon pox"])
    assert [criterion.codes for criterion in suggest("femmes malades du zucchero", catalog)] == [["44054006"]]


def test_same_disease_is_suggested_once(model, catalog):
    model(terms=["Heart attack", "Myocardial infarction", "heart attack"])
    assert len(suggest("zucchero", catalog)) == 1


def test_negation_is_never_turned_into_a_criterion(model, catalog):
    sent = model(terms=["Type 2 diabetes"])
    assert suggest("femmes sans diabète", catalog) == []
    assert not sent


def test_nonsense_answer_is_ignored(model, catalog):
    model(other=1)
    assert suggest("women with zucchero", catalog) == []
