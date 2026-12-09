from pathlib import Path
from tempfile import TemporaryDirectory
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
XML = '<article><front><article-meta><title-group><article-title>API title</article-title></title-group></article-meta></front><body><p>Text</p></body></article>'


def test_export_html_endpoint():
    response = client.post('/exports/html', json={'xml': XML})
    assert response.status_code == 200
    assert '<h1>API title</h1>' in response.json()['html']


def test_create_document_endpoint():
    response = client.post('/projects/documents', json={'project_id':'test','title':'Example','xml':XML})
    assert response.status_code == 200
    assert response.json()['version'] == 1


def test_workflow_requires_submission():
    response = client.post('/projects/documents/unknown/workflow', json={'action':'approve'})
    assert response.status_code == 404
