from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_validate_endpoint():
    response = client.post("/jats/validate", json={"xml": "<article><front/></article>"})
    assert response.status_code == 200
    assert "issues" in response.json()


def test_repair_suggestions_are_unapproved():
    response = client.post("/jats/repair-suggestions", json={"xml": "<article/>"})
    assert response.status_code == 200
    assert all(not item["approved"] for item in response.json()["suggestions"])


def test_unapproved_edit_is_rejected():
    response = client.post("/jats/edit", json={
        "xml": "<article/>",
        "path": "/article",
        "operation": "set_text",
        "approved": False,
    })
    assert response.status_code == 403


def test_xpath_endpoint():
    response = client.post("/jats/xpath", json={
        "xml": "<article><body><p/></body></article>",
        "expression": "//p",
    })
    assert response.status_code == 200
    assert response.json()["results"][0]["tag"] == "p"
