from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_production_preflight_pdf_missing():
    response = client.post('/production/preflight', json={'pdf_path':'missing.pdf','xml':'<article><title>Test</title></article>'})
    assert response.status_code == 200
    assert response.json()['passed'] is False
    assert any(item['code'] == 'PDF_MISSING' for item in response.json()['findings'])
