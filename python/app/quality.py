from dataclasses import asdict, dataclass
from typing import Literal


@dataclass
class QaFinding:
    severity: Literal["error", "warning", "info"]
    code: str
    message: str


class QualityAssurance:
    def inspect(self, xml: str, body: str = "", missing_assets: list[str] | None = None) -> list[dict]:
        findings = []
        missing_assets = missing_assets or []
        if "<title" not in xml:
            findings.append(QaFinding("error", "MISSING_TITLE", "Document metadata or article title is missing"))
        if "doi" not in xml.lower():
            findings.append(QaFinding("warning", "MISSING_DOI", "Document DOI metadata was not found"))
        if missing_assets:
            for asset in missing_assets:
                findings.append(QaFinding("error", "MISSING_FIGURE", f"Missing figure asset: {asset}"))
        if len(body) > 100000:
            findings.append(QaFinding("warning", "TEXT_LENGTH", "Document is large enough to require overflow review"))
        return [asdict(item) for item in findings]
