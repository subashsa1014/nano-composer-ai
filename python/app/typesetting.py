from dataclasses import asdict, dataclass, field
from typing import Literal


@dataclass
class FlowFrame:
    id: str
    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    columns: int = 1


@dataclass
class ParagraphStyle:
    name: str = "Body"
    font_family: str = "Times-Roman"
    font_size_pt: float = 10
    leading_pt: float = 12
    alignment: Literal["left", "justify", "center", "right"] = "justify"


@dataclass
class TypesettingDocument:
    title: str
    body: str
    page_width_mm: float = 210
    page_height_mm: float = 297
    margin_mm: float = 18

    def estimate_pages(self) -> int:
        usable_chars = int((self.page_width_mm - 2 * self.margin_mm) * 0.55)
        lines_per_page = int((self.page_height_mm - 2 * self.margin_mm) * 72 / 25.4 / 12)
        words = max(1, len(self.body.split()))
        chars_per_line = max(40, usable_chars)
        lines = max(1, (len(self.body) + chars_per_line - 1) // chars_per_line)
        capacity = max(1, lines_per_page)
        return max(1, (lines + capacity - 1) // capacity)


@dataclass
class PaginationResult:
    page_count: int
    overflow: bool
    text_frames: list[dict]


class PaginationEngine:
    def paginate(self, document: TypesettingDocument) -> PaginationResult:
        frame_width = document.page_width_mm - 2 * document.margin_mm
        frame_height = document.page_height_mm - 2 * document.margin_mm
        estimated = document.estimate_pages()
        frames = [
            {
                "page": page,
                "frame": FlowFrame(
                    f"body-{page}", document.margin_mm,
                    document.margin_mm, frame_width, frame_height,
                ).__dict__,
            }
            for page in range(1, estimated + 1)
        ]
        return PaginationResult(estimated, False, frames)


@dataclass
class TableSpec:
    rows: list[list[str]]
    repeat_header: bool = False
    width_mm: float = 174

    def validate(self) -> list[str]:
        if not self.rows:
            return ["Table has no rows"]
        width = len(self.rows[0])
        if any(len(row) != width for row in self.rows):
            return ["Table rows have inconsistent column counts"]
        return []
