from dataclasses import asdict, dataclass
from lxml import etree


@dataclass
class ReferenceIssue:
    severity: str
    code: str
    message: str


class FootnoteReferenceEngine:
    def inspect(self, xml: str) -> list[dict]:
        issues: list[ReferenceIssue] = []
        try:
            root = etree.fromstring(xml.encode("utf-8"))
        except etree.XMLSyntaxError as exc:
            return [asdict(ReferenceIssue("error", "REFERENCE_XML", str(exc)))]

        fn_ids: dict[str, int] = {}
        for fn in root.xpath("//*[local-name()='fn'][@id]"):
            value = fn.get("id")
            fn_ids[value] = fn_ids.get(value, 0) + 1
        for value, count in fn_ids.items():
            if count > 1:
                issues.append(ReferenceIssue("error", "DUPLICATE_FOOTNOTE", f"Duplicate footnote id '{value}'"))

        refs = root.xpath("//*[local-name()='xref'][@rid]")
        for ref in refs:
            rid = ref.get("rid", "")
            for target in rid.split():
                if not root.xpath(f"//*[@id=$target]", target=target):
                    issues.append(ReferenceIssue("error", "BROKEN_REFERENCE", f"Reference '{target}' has no target",))

        for fn in root.xpath("//*[local-name()='fn']"):
            fn_id = fn.get("id")
            if not fn_id:
                issues.append(ReferenceIssue("warning", "FOOTNOTE_ID", "A footnote is missing an id"))
                continue
            xrefs = root.xpath("//*[local-name()='xref'][@rid]", rid=None)
            if not any(fn_id in (xref.get("rid") or "").split() for xref in xrefs):
                issues.append(ReferenceIssue("warning", "UNREFERENCED_FOOTNOTE", f"Footnote '{fn_id}' is not referenced"))
        return [asdict(issue) for issue in issues]
