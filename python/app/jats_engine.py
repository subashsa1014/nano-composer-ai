"""
Nano Composer AI — JATS/XML validation and editing engine.

This module intentionally depends on lxml for standards-based DTD, XML Schema,
Relax NG, and Schematron processing.  It never rewrites XML outside an explicit
approved edit operation.
"""

from __future__ import annotations

from copy import deepcopy
from dataclasses import asdict, dataclass
from io import BytesIO
from pathlib import Path
from typing import Iterable, Literal

from lxml import etree


Severity = Literal["error", "warning", "info"]
SchemaKind = Literal["dtd", "xsd", "relaxng", "schematron", "jats"]


@dataclass(frozen=True)
class XmlIssue:
    severity: Severity
    code: str
    message: str
    line: int | None = None
    column: int | None = None

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class XmlEdit:
    path: str
    operation: Literal["set_text", "set_attribute", "insert_before", "insert_after", "append"]
    value: str = ""
    name: str = ""
    namespace: str | None = None


class JatsXmlEngine:
    """Real, source-preserving JATS XML parser and schema validator."""

    def __init__(self, xml_source: str | bytes):
        if isinstance(xml_source, str):
            xml_source = xml_source.encode("utf-8")
        self.original = xml_source
        self.root: etree._Element
        self.tree = etree.parse(BytesIO(xml_source), etree.XMLParser(resolve_entities=False, no_network=True))
        self.root = self.tree.getroot()

    def xml(self, pretty_print: bool = True) -> str:
        return etree.tostring(
            self.root,
            encoding="unicode",
            pretty_print=pretty_print,
            xml_declaration=False,
        )

    def structural_issues(self) -> list[XmlIssue]:
        issues: list[XmlIssue] = []
        if self.root.tag.rsplit("}", 1)[-1] != "article":
            issues.append(XmlIssue("error", "JATS_ROOT", "Document root must be <article>", self.root.sourceline))

        if self.root.xpath("count(.//*[self::article-title]) = 0"):
            issues.append(XmlIssue("warning", "JATS_TITLE", "The article is missing an article title"))

        ids: dict[str, int] = {}
        for element in self.root.xpath("//*[@id]"):
            value = element.get("id")
            ids[value] = ids.get(value, 0) + 1
        for value, count in ids.items():
            if count > 1:
                issues.append(XmlIssue("error", "DUPLICATE_ID", f"Duplicate id '{value}' ({count} occurrences)"))

        all_ids = set(ids)
        for xref in self.root.xpath("//*[local-name()='xref'][@rid]"):
            rid = xref.get("rid", "")
            for target in rid.split():
                if target not in all_ids:
                    issues.append(XmlIssue("error", "BROKEN_REFERENCE", f"xref rid '{target}' has no matching id", xref.sourceline))
        return issues

    def validate_dtd(self, dtd_source: str | bytes) -> list[XmlIssue]:
        dtd = etree.DTD(BytesIO(dtd_source if isinstance(dtd_source, bytes) else dtd_source.encode()))
        valid = dtd.validate(self.tree)
        if valid:
            return []
        return [XmlIssue("error", "DTD", error.message, error.line or None, error.column or None)
                for error in dtd.error_log]

    def validate_xsd(self, xsd_source: str | bytes) -> list[XmlIssue]:
        xsd_bytes = xsd_source if isinstance(xsd_source, bytes) else xsd_source.encode()
        schema = etree.XMLSchema(etree.parse(BytesIO(xsd_bytes)))
        valid = schema.validate(self.tree)
        if valid:
            return []
        return [XmlIssue("error", "XSD", error.message, error.line or None, error.column or None)
                for error in schema.error_log]

    def validate_relax_ng(self, rng_source: str | bytes) -> list[XmlIssue]:
        rng_bytes = rng_source if isinstance(rng_source, bytes) else rng_source.encode()
        schema = etree.RelaxNG(etree.parse(BytesIO(rng_bytes)))
        valid = schema.validate(self.tree)
        if valid:
            return []
        return [XmlIssue("error", "RELAX_NG", error.message, error.line or None, error.column or None)
                for error in schema.error_log]

    def validate_schematron(self, sch_source: str | bytes) -> list[XmlIssue]:
        sch_bytes = sch_source if isinstance(sch_source, bytes) else sch_source.encode()
        schematron = etree.Schematron(etree.parse(BytesIO(sch_bytes)))
        valid = schematron.validate(self.tree)
        if valid:
            return []
        return [XmlIssue("error", "SCHEMATRON", error.message, error.line or None, error.column or None)
                for error in schematron.error_log]

    def xpath(self, expression: str) -> list[dict]:
        try:
            result = self.tree.xpath(expression)
        except etree.XPathEvalError as exc:
            raise ValueError(str(exc)) from exc

        if isinstance(result, (str, float, bool, int)):
            return [{"type": type(result).__name__, "value": result}]
        output = []
        for item in result:
            if isinstance(item, etree._Element):
                output.append({
                    "type": "element",
                    "tag": item.tag,
                    "line": item.sourceline,
                    "xml": etree.tostring(item, encoding="unicode"),
                })
            else:
                output.append({"type": type(item).__name__, "value": str(item)})
        return output

    def xslt(self, stylesheet: str | bytes) -> str:
        xslt_bytes = stylesheet if isinstance(stylesheet, bytes) else stylesheet.encode()
        transform = etree.XSLT(etree.parse(BytesIO(xslt_bytes)))
        return str(transform(self.tree))

    def edit(self, edit: XmlEdit) -> tuple["JatsXmlEngine", list[str]]:
        """Apply one approved edit to a deep copy and return undo history."""
        copied = deepcopy(self.root)
        targets = copied.xpath(edit.path)
        if not targets:
            raise ValueError(f"XPath target not found: {edit.path}")

        before = etree.tostring(copied, encoding="unicode")
        for target in targets:
            if not isinstance(target, etree._Element):
                raise ValueError("Edit target must resolve to an XML element")

            if edit.operation == "set_text":
                target.text = edit.value
            elif edit.operation == "set_attribute":
                if not edit.name:
                    raise ValueError("Attribute name is required")
                target.set(edit.name, edit.value)
            elif edit.operation == "append":
                child_name = f"{{{edit.namespace}}}{edit.name}" if edit.namespace and edit.name else (edit.name or "extension")
                child = etree.Element(child_name)
                child.text = edit.value
                target.append(child)
            elif edit.operation in ("insert_before", "insert_after"):
                parent = target.getparent()
                if parent is None:
                    raise ValueError("Cannot insert relative to document root")
                child_name = f"{{{edit.namespace}}}{edit.name}" if edit.namespace else (edit.name or "extension")
                child = etree.Element(child_name)
                child.text = edit.value
                parent_index = parent.index(target)
                parent.insert(parent_index + (edit.operation == "insert_after"), child)

        after = etree.tostring(copied, encoding="unicode")
        engine = JatsXmlEngine(after)
        engine.undo_xml = before
        return engine, [before, after]


class XmlEditHistory:
    def __init__(self):
        self._states: list[str] = []

    def push(self, xml: str) -> None:
        self._states.append(xml)

    def undo(self) -> str | None:
        if len(self._states) < 2:
            return None
        self._states.pop()
        return self._states[-1]


class SourcePreservingEditor:
    """Records approved edits and preserves unknown namespaces and extensions."""

    def __init__(self, xml_source: str):
        self.engine = JatsXmlEngine(xml_source)
        self.history = XmlEditHistory()
        self.history.push(self.engine.xml())

    def apply(self, edit: XmlEdit, approved: bool) -> str:
        if not approved:
            raise PermissionError("Source edits require explicit approval")
        self.engine, _ = self.engine.edit(edit)
        xml = self.engine.xml()
        self.history.push(xml)
        return xml

    def undo(self) -> str | None:
        xml = self.history.undo()
        if xml:
            self.engine = JatsXmlEngine(xml)
        return xml
