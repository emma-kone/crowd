"""Sentences are understood in both languages, and nothing is ignored in silence."""

import pytest

from api.phrase import understand


def read(text, catalog):
    phrase = understand(text, catalog)
    return [criterion.model_dump(exclude_defaults=True) for criterion in phrase.criteria], phrase.not_understood


FEMALE, METFORMIN = {"value": "female"}, {"names": ["metformin"]}


@pytest.mark.parametrize(("text", "expected"), [
    ("femmes sous metformine", [FEMALE, METFORMIN]),
    ("women on metformin", [FEMALE, METFORMIN]),
    ("obèses", [{"codes": ["162864005"]}]),
    ("BPCO", [{"codes": ["185086009", "87433001"]}]),
    ("stroke or gout", [{"codes": ["230690007", "90560007"]}]),
    ("stroke and gout", [{"codes": ["230690007"]}, {"codes": ["90560007"]}]),
    ("women over 60", [{"value": 61}, FEMALE]),
    ("moins de 40 ans", [{"op": "<", "value": 40}]),
    ("entre 40 et 60 ans", [{"value": 40}, {"op": "<", "value": 61}]),
    ("HbA1c au-dessus de 5,7 %", [{"code": "4548-4", "value": 5.7}]),
    ("HbA1c below 7%", [{"code": "4548-4", "op": "<", "value": 7.0}]),
    ("men and women with gout", [{"codes": ["90560007"]}]),
])
def test_understood(text, expected, catalog):
    assert read(text, catalog) == (expected, [])


@pytest.mark.parametrize(("text", "unknown"), [
    ("licornes diabétiques", ["licornes"]),
    ("obèses sans diabète", ["sans diabète"]),
    ("women not taking metformin", ["not taking metformin"]),
    ("gout in Boston", ["Boston"]),
])
def test_what_is_not_understood_is_reported(text, unknown, catalog):
    assert read(text, catalog)[1] == unknown


def test_research_question_as_a_sentence(catalog):
    from pipeline.research_question import CRITERIA, TEXT

    phrase = understand(TEXT, catalog)
    by_type = lambda criteria: sorted((c.model_dump() for c in criteria), key=lambda c: c["type"])
    assert by_type(phrase.criteria) == by_type(CRITERIA) and not phrase.not_understood


@pytest.mark.parametrize("sentence, reported", [
    ("femmes sous médicaments pour le cholestérol", "médicaments pour le cholestérol"),
    ("femmes prenant un traitement contre la tension", "traitement contre la tension"),
    ("women on cholesterol drugs", "cholesterol drugs"),
    ("women taking medicine for high blood pressure", "medicine for high blood pressure"),
])
def test_medicine_for_a_disease_is_not_the_disease(sentence, reported, catalog):
    phrase = understand(sentence, catalog)
    assert [criterion.type for criterion in phrase.criteria] == ["sex"]
    assert phrase.not_understood == [reported]


def test_family_word_means_all_its_drugs(catalog):
    assert set(understand("patients sous insuline", catalog).criteria[0].names) == {"insulin human", "insulin lispro"}


def test_sleeping_pills_are_not_the_pill(catalog):
    phrase = understand("women on sleeping pills", catalog)
    assert [criterion.type for criterion in phrase.criteria] == ["sex"]
    assert understand("women on the pill", catalog).criteria[1].type == "drug"
