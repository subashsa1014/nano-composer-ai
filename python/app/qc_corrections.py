from __future__ import annotations

import base64
import difflib
from dataclasses import asdict, dataclass
from io import BytesIO
from typing import Iterable

from lxml import etree


@dataclass
class PdfCorrection:
    id: str
    kind: str
    before: str
    after: str
    confidence: float
    page: int | None = None
    method: str = "ai-text-match"
    approved: bool = False


class PdfCorrectionEngine:
    """Match corrected text to source text and produce explicit, reviewable edits."""

    def extract_pdf_text(self, pdf_data: str | bytes) -> list[str]:
        if isinstance(pdf_data, str):
            pdf_data = base64.b64decode(pdf_data)
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("PDF text extraction requires the pypdf dependency") from exc

        reader = PdfReader(BytesIO(pdf_data))
        return [page.extract_text() or "" for page in reader.pages]

    @staticmethod
    def _words(text: str) -> list[str]:
        return text.replace("\r", "").split()

    def compare(self, original: str, corrected: str) -> list[dict]:
        original_words = self._words(original)
        corrected_words = self._words(corrected)
        matcher = difflib.SequenceMatcher(a=original_words, b=corrected_words)
        corrections: list[dict] = []

        for index, (tag, i1, i2, j1, j2) in enumerate(matcher.get_opcodes(), start=1):
            if tag == "equal":
                continue
            before = " ".join(original_words[i1:i2])
            after = " ".join(corrected_words[j1:j2])
            kind = {"replace": "replace", "delete": "delete", "insert": "insert"}[tag]
            confidence = 0.99 if tag == "replace" and before and after else 0.95
            corrections.append(asdict(PdfCorrection(
                id=f"qc-{index}",
                kind=kind,
                before=before,
                after=after,
                confidence=confidence,
            )))
        return corrections

    def compare_pages(self, original_pages: Iterable[str], corrected_pages: Iterable[str]) -> list[dict]:
        original_pages = list(original_pages)
        corrected_pages = list(corrected_pages)
        corrections: list[dict] = []
        for page_index in range(max(len(original_pages), len(corrected_pages))):
            original = original_pages[page_index] if page_index < len(original_pages) else ""
            corrected = corrected_pages[page_index] if page_index < len(corrected_pages) else ""
            for correction in self.compare(original, corrected):
                correction["page"] = page_index + 1
                corrections.append(correction)
        return corrections

    @staticmethod
    def apply_to_xml(xml: str, corrections: Iterable[dict], approved_ids: Iterable[str] | None = None) -> tuple[str, int]:
        approved_set = set(approved_ids) if approved_ids is not None else None
        parser = etree.XMLParser(resolve_entities=False, no_network=True)
        root = etree.fromstring(xml.encode("utf-8"), parser)
        applied = 0

        for correction in corrections:
            if approved_set is not None and correction.get("id") not in approved_set:
                continue
            before = str(correction.get("before", "")).strip()
            after = str(correction.get("after", "")).strip()
            if not before and correction.get("kind") != "insert":
                continue

            for node in root.iter():
                if node.text:
                    replaced = node.text.replace(before, after) if correction.get("kind") != "delete" else node.text.replace(before, "")
                    if replaced != node.text:
                        node.text = replaced
                        applied += 1
                if node.tail:
                    replaced = node.tail.replace(before, after) if correction.get("kind") != "delete" else node.tail.replace(before, "")
                    if replaced != node.tail:
                        node.tail = replaced
                        applied += 1

        return etree.tostring(root, encoding="unicode", pretty_print=True), applied
