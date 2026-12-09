"""Export JATS XML to practical deliverables without rasterizing pages."""
from __future__ import annotations

from html import escape
from pathlib import Path
from uuid import uuid4
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree


def _article(xml: str):
    parser = etree.XMLParser(resolve_entities=False, no_network=True)
    return etree.fromstring(xml.encode("utf-8"), parser=parser)


def _text(element) -> str:
    return " ".join(" ".join(element.itertext()).split())


def jats_to_html(xml: str, title_override: str | None = None) -> str:
    root = _article(xml)
    title_nodes = root.xpath("//*[local-name()='article-title']")
    title = title_override or (_text(title_nodes[0]) if title_nodes else "Untitled article")
    parts = ["<!doctype html>", '<html lang="en"><head><meta charset="utf-8">',
             f"<title>{escape(title)}</title></head><body>", f"<h1>{escape(title)}</h1>"]
    body_nodes = root.xpath("//*[local-name()='body']")
    source = body_nodes[0] if body_nodes else root
    for node in source.iter():
        kind = etree.QName(node).localname.lower()
        if kind == "title" and _text(node):
            parts.append(f"<h2>{escape(_text(node))}</h2>")
        elif kind in {"p", "abstract"} and _text(node):
            tag = "p"
            parts.append(f"<{tag}>{escape(_text(node))}</{tag}>")
    parts.append("</body></html>")
    return "\n".join(parts)


def create_epub(xml: str, output: Path, title: str | None = None) -> Path:
    html = jats_to_html(xml, title)
    root = _article(xml)
    title_nodes = root.xpath("//*[local-name()='article-title']")
    book_title = title or (_text(title_nodes[0]) if title_nodes else "Untitled article")
    identifier = f"urn:uuid:{uuid4()}"
    container = '''<?xml version="1.0" encoding="UTF-8"?>
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/></rootfiles></container>'''
    opf = f'''<?xml version="1.0" encoding="UTF-8"?>
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="bookid"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="bookid">{escape(identifier)}</dc:identifier><dc:title>{escape(book_title)}</dc:title><dc:language>en</dc:language></metadata><manifest><item id="chapter" href="chapter.xhtml" media-type="application/xhtml+xml"/><item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/></manifest><spine><itemref idref="chapter"/></spine></package>'''
    nav = f'''<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><head><title>Contents</title></head><body><nav epub:type="toc"><h1>Contents</h1><ol><li><a href="chapter.xhtml">{escape(book_title)}</a></li></ol></nav></body></html>'''
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w") as archive:
        archive.writestr("mimetype", "application/epub+zip", compress_type=0)
        archive.writestr("META-INF/container.xml", container, compress_type=ZIP_DEFLATED)
        archive.writestr("OEBPS/content.opf", opf, compress_type=ZIP_DEFLATED)
        archive.writestr("OEBPS/chapter.xhtml", html.replace("<!doctype html>", "").replace("<html lang=\"en\">", '<html xmlns="http://www.w3.org/1999/xhtml" lang="en">'), compress_type=ZIP_DEFLATED)
        archive.writestr("OEBPS/nav.xhtml", nav, compress_type=ZIP_DEFLATED)
    return output


def create_production_package(xml: str, output: Path, title: str | None = None) -> Path:
    root = _article(xml)
    title_nodes = root.xpath("//*[local-name()='article-title']")
    name = title or (_text(title_nodes[0]) if title_nodes else "Untitled article")
    html = jats_to_html(xml, name)
    manifest = f"title: {name}\nformat: nano-composer-production-package\nsource: article.xml\n"
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as archive:
        archive.writestr("article.xml", xml)
        archive.writestr("article.html", html)
        archive.writestr("manifest.txt", manifest)
    return output
