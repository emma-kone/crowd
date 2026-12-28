"""The question asked by the hackathon, written as criteria like any other search."""

from pipeline.cohort import Age, Criterion, Diagnosis, Drug, Lab

TEXT = ("How many patients aged 18 or over when they started metformin, with type 2 diabetes, "
        "had at least one HbA1c above 5.7% after their first metformin date?")

CRITERIA: list[Criterion] = [
    Diagnosis(codes=["44054006"]),
    Drug(names=["metformin"]),
    Age(op=">=", value=18, when="drug_start"),
    Lab(code="4548-4", op=">", value=5.7, when="after_drug"),
]
