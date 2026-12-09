from lxml import etree
from app.jats_engine import JatsXmlEngine, XmlEdit, SourcePreservingEditor


XML = """<article xmlns="http://jats.nlm.nih.gov"><front><article-meta><title-group><article-title>Test</article-title></title-group></article-meta></front><body><p id="p1">Hello <xref rid="missing">world</xref></p><p id="p1">Again</p></body></article>"""


def test_structural_validation():
    engine = JatsXmlEngine(XML)
    issues = engine.structural_issues()
    codes = {issue.code for issue in issues}
    assert "DUPLICATE_ID" in codes
    assert "BROKEN_REFERENCE" in codes


def test_xpath():
    engine = JatsXmlEngine(XML)
    results = engine.xpath("//*[local-name()='article-title']")
    assert results[0]["tag"] .endswith("}article-title") or results[0]["tag"] == "article-title"


def test_xsd_validation():
    xsd = """<xs:schema xmlns:xs="http://www.w3.org/2001/XMLSchema" elementFormDefault="unqualified"><xs:element name="article" type="xs:anyType"/></xs:schema>"""
    issues = JatsXmlEngine("<article/>").validate_xsd(xsd)
    assert isinstance(issues, list)


def test_approved_edit_preserves_unknown_extension():
    xml = '<article><body><vendor:panel xmlns:vendor="urn:vendor" vendor:name="keep"/></body></article>'
    editor = SourcePreservingEditor(xml)
    updated = editor.apply(XmlEdit("//*[local-name()='body']", "append", "1", "extra", "urn:extra"), True)
    assert 'vendor:panel' in updated or 'vendor:panel' in updated
    assert "urn:vendor" in updated


def test_edit_requires_approval():
    editor = SourcePreservingEditor("<article/>")
    try:
        editor.apply(XmlEdit("/article", "set_text", "changed"), False)
    except PermissionError:
        return
    raise AssertionError("Unapproved edit must be rejected")
