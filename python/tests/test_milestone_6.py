from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_table_xml_validation():
    xml = '<article><table-wrap><table><tbody><row><entry>A</entry></row></tbody></table></table-wrap></article>'
    response = client.post('/tables/inspect-xml', json={'xml': xml})
    assert response.status_code == 200
    assert response.json()['valid'] is True


def test_mathml_validation():
    response = client.post('/math/validate-mathml', json={'mathml': '<math xmlns="http://www.w3.org/1998/Math/MathML"><mi>x</mi></math>'})
    assert response.status_code == 200
    assert response.json()['valid'] is True


def test_tex_validation():
    response = client.post('/math/validate-tex', json={'tex': r'\\frac{a}{b}'})
    assert response.status_code == 200
    assert response.json()['valid'] is True


def test_reference_inspection():
    xml = '<article><body><p><xref rid="missing">1</xref></p><fn id="fn1"><p>Note</p></fn></body></article>'
    response = client.post('/references/inspect', json={'xml': xml})
    assert response.status_code == 200
    assert any(issue['code'] == 'BROKEN_REFERENCE' for issue in response.json()['issues'])


def test_ai_suggestions_require_no_source_change():
    response = client.post('/qa/inspect', json={'xml': '<article/>', 'use_ollama': False})
    assert response.status_code == 200
    assert 'suggestions' in response.json()
