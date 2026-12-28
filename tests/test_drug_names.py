import pytest

from pipeline.drug_names import ingredients


@pytest.mark.parametrize(("raw", "generic"), [
    ("24 HR Metformin hydrochloride 500 MG Extended Release Oral Tablet", ["metformin"]),
    ("amLODIPine 2.5 MG Oral Tablet", ["amlodipine"]),
    ("Acetaminophen 325 MG / oxyCODONE Hydrochloride 5 MG Oral Tablet", ["acetaminophen", "oxycodone"]),
    ("NDA020503 200 ACTUAT Albuterol 0.09 MG/ACTUAT Metered Dose Inhaler", ["albuterol"]),
    ("Yaz 28 Day Pack", ["drospirenone", "ethinyl estradiol"]),
    ("Sodium Chloride 9 MG/ML Injectable Solution", ["sodium chloride"]),
    ("Insulin Lispro 100 UNT/ML Injectable Solution [Humalog]", ["insulin lispro"]),
    ("Something New 5 MG Oral Tablet", ["something new"]),
])
def test_generic_names(raw, generic):
    assert ingredients(raw) == generic
