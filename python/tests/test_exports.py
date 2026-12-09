from pathlib import Path
from zipfile import ZipFile
from app.export_engine import create_epub, create_production_package, jats_to_html

XML = '<article><front><article-meta><title-group><article-title>Title</article-title></title-group></article-meta></front><body><sec><title>Intro</title><p>Hello &amp; welcome.</p></sec></body></article>'


def test_html_export_escapes_text():
    html = jats_to_html(XML)
    assert '<h1>Title</h1>' in html
    assert 'Hello &amp; welcome.' in html


def test_epub_has_standard_members(tmp_path: Path):
    output = create_epub(XML, tmp_path / 'book.epub')
    with ZipFile(output) as archive:
        assert archive.namelist()[0] == 'mimetype'
        assert archive.read('mimetype') == b'application/epub+zip'
        assert 'OEBPS/content.opf' in archive.namelist()


def test_production_package_contains_source_and_html(tmp_path: Path):
    output = create_production_package(XML, tmp_path / 'package.zip')
    with ZipFile(output) as archive:
        assert archive.read('article.xml').decode() == XML
        assert 'article.html' in archive.namelist()
