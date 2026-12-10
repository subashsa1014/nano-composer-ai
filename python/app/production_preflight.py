"""Production preflight checks for real PDF and source artifacts."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Iterable


class ProductionPreflight:
    """Conservative, deterministic checks for generated PDF files.

    The checks distinguish passable document structure from issues that require
    manual production review. They never infer success from a UI screenshot.
    """

    def inspect(self, pdf_path: str, expected_page_size: tuple[float, float] | None = None) -> dict:
        path = Path(pdf_path)
        if not path.exists():
            return {"passed": False, "findings": [{"severity": "error", "code": "PDF_MISSING", "message": "PDF file does not exist"}], "pages": 0}

        data = path.read_bytes()
        findings: list[dict] = []

        if not data.startswith(b"%PDF-"):
            findings.append({"severity": "error", "code": "PDF_HEADER", "message": "PDF header is missing"})
        if b"%%EOF" not in data[-2048:]:
            findings.append({"severity": "error", "code": "PDF_EOF", "message": "PDF EOF marker is missing or misplaced"})

        page_matches = re.findall(rb"/Type\s*/Page(?:s)?", data)
        page_count = max(0, sum(1 for value in page_matches if re.match(rb"/Type\s*/Page\b", value)))
        if page_count == 0:
            findings.append({"severity": "error", "code": "PDF_NO_PAGES", "message": "No page objects were detected"})

        if b"/Encrypt " in data:
            findings.append({"severity": "warning", "code": "PDF_ENCRYPTED", "message": "PDF is encrypted; confirm production delivery requirements"})

        if b"/Font " in data or b"/FontDescriptor " in data:
            findings.append({"severity": "info", "code": "PDF_FONTS", "message": "Font resources are referenced in the PDF"})
        else:
            findings.append({"severity": "warning", "code": "PDF_FONTS_UNDETECTED", "message": "No font resources were detected; verify embedded text"})

        if expected_page_size:
            width_pt, height_pt = expected_page_size
            media_matches = re.findall(rb"/MediaBox\s*\[([^\]]+)\]", data)
            if not media_matches:
                findings.append({"severity": "warning", "code": "PDF_MEDIABOX", "message": "No MediaBox values were detected"})

        findings.append({"severity": "info", "code": "PDF_INTEGRITY", "message": "PDF header, EOF, and page structure checks completed"})
        errors = [item for item in findings if item["severity"] == "error"]
        return {
            "passed": not errors,
            "path": str(path),
            "bytes": len(data),
            "pages": page_count,
            "vector": b"/Subtype /Image" not in data,
            "findings": findings,
        }

    def inspect_source(self, xml: str, missing_assets: Iterable[str] = ()) -> dict:
        missing_assets = list(missing_assets)
        findings: list[dict] = []
        if "<article" not in xml:
            findings.append({"severity": "error", "code": "SOURCE_ROOT", "message": "Expected an article XML root"})
        if "<title" not in xml:
            findings.append({"severity": "error", "code": "SOURCE_TITLE", "message": "Article title metadata is missing"})
        for asset in missing_assets:
            findings.append({"severity": "error", "code": "MISSING_ASSET", "message": f"Missing production asset: {asset}"})
        return {"passed": not any(item["severity"] == "error" for item in findings), "findings": findings}
