"""The API counts, refuses and explains itself."""

import pytest
from fastapi.testclient import TestClient

from api.app import create_app
from demo import sample
from pipeline.privacy import SMALL_GROUP

METFORMIN = {"type": "drug", "names": ["metformin"]}


@pytest.fixture
def client(output):
    return TestClient(create_app(output))


def ask(client, *criteria):
    response = client.post("/api/count", json={"criteria": list(criteria)})
    assert response.status_code == 200, response.text
    return response.json()


def test_research_question(client):
    assert ask(client, *client.get("/api/example").json()["criteria"])["count"] == sample.EXPECTED_ANSWER


def test_count_by_diagnosis_lab_and_sex(client):
    assert ask(client, {"type": "diagnosis", "codes": ["44054006"]})["reason"] == "almost_everyone"  # 54 of 60
    assert ask(client, {"type": "sex", "value": "female"})["count"] == 30
    assert ask(client, {"type": "lab", "code": "4548-4", "op": "<", "value": 6})["reason"] == "small_group"  # 6 patients


def test_unknown_and_rare_codes_are_refused_the_same_way(client):
    unknown = ask(client, {"type": "diagnosis", "codes": ["does-not-exist"]})
    rare = ask(client, {"type": "diagnosis", "codes": ["195967001"]})
    assert unknown == rare and unknown["reason"] == "rare_choice"


@pytest.mark.parametrize("criterion", [
    {"type": "lab", "code": "4548-4", "op": "> 0 OR 1=1 --", "value": 1},
    {"type": "lab", "code": "4548-4", "op": ">", "value": "abc"},
    {"type": "age", "value": -1},
    {"type": "drug", "names": []},
    {"type": "zip", "value": "01101"},
    {"type": "lab", "code": "4548-4", "value": 5.7, "when": "after_drug"},  # after which drug?
])
def test_invalid_questions(client, criterion):
    assert client.post("/api/count", json={"criteria": [criterion]}).status_code == 422


def test_update_never_reveals_a_small_change(client):
    """Ask, add newcomers, ask again: the number is either unchanged or moved by 10 or more."""
    question = client.get("/api/example").json()["criteria"]
    last = ask(client, *question)["count"]
    for _ in range(6):
        client.post("/api/demo/arrival")
        count = ask(client, *reversed(question))["count"]  # another order is the same question
        assert count == last or abs(count - last) >= SMALL_GROUP
        last = count


def test_catalog_hides_small_numbers(client):
    catalog = client.get("/api/catalog").json()
    assert all(item["patients"] is None or item["patients"] >= SMALL_GROUP for kind in ("diagnosis", "drug", "lab") for item in catalog[kind])


def test_web_interface_is_served_as_javascript(client):
    """The built interface ships with the project, so the jury does not need Node."""
    page = client.get("/").text
    script = page.split('src="')[1].split('"')[0]
    assert client.get(script).headers["content-type"].startswith("text/javascript")
