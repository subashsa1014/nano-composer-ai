from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_validate():
    response = client.post("/jats/validate", json={"xml": "<article><front><article-meta><title-group><article-title>A</article-title></title-group></article-meta></front></article>"})
    assert response.status_code == 200


def test_typesetting_paginate():
    response = client.post("/typesetting/paginate", json={"title": "Test", "body": "Paragraph " * 500})
    assert response.status_code == 200
    assert response.json()["pageCount"] >= 1


def test_table_validation():
    response = client.post("/tables/validate", json={"rows": [["A", "B"], ["C", "D"]]})
    assert response.status_code == 200
    assert response.json()["valid"] is True


def test_unapproved_edit_rejected():
    response = client.post("/jats/edit", json={"xml": "<article/>", "path": "/article", "operation": "set_text", "approved": False})
    assert response.status_code == 403
