from dataclasses import asdict, dataclass
from lxml import etree
from typing import Literal


@dataclass
class TableIssue:
    severity: Literal["error", "warning"]
    code: str
    message: str


class CalsTableEngine:
    """Validates JATS and CALS table structure and reports layout risks."""

    def inspect_xml(self, xml: str) -> list[dict]:
        issues: list[TableIssue] = []
        try:
            root = etree.fromstring(xml.encode("utf-8"))
        except etree.XMLSyntaxError as exc:
            return [asdict(TableIssue("error", "TABLE_XML", str(exc)))]

        tables = root.xpath("//*[local-name()='table'] | //*[local-name()='informaltable']")
        if not tables:
            return []

        for index, table in enumerate(tables, 1):
            rows = table.xpath(".//*[local-name()='row']")
            if not rows:
                issues.append(TableIssue("warning", "TABLE_NO_ROWS", f"Table {index} has no row elements"))
            for row_index, row in enumerate(rows, 1):
                cells = row.xpath("./*[local-name()='entry']")
                if not cells:
                    issues.append(TableIssue("warning", "TABLE_EMPTY_ROW", f"Table {index} row {row_index} has no entries"))

            if not table.xpath(".//*[local-name()='tbody']"):
                issues.append(TableIssue("warning", "TABLE_NO_TBODY", f"Table {index} has no table body"))

        return [asdict(issue) for issue in issues]

    def inspect_matrix(self, rows: list[list[str]]) -> list[dict]:
        if not rows:
            return [asdict(TableIssue("error", "TABLE_EMPTY", "Table has no rows"))]
        width = len(rows[0])
        for index, row in enumerate(rows, 1):
            if len(row) != width:
                return [asdict(TableIssue("error", "TABLE_COLUMN_MISMATCH", f"Row {index} does not match the table width"))]
        return []
