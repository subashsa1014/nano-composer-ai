from dataclasses import asdict, dataclass
from lxml import etree
import re


@dataclass
class MathIssue:
    severity: str
    code: str
    message: str


class MathEngine:
    """MathML well-formedness and lightweight TeX structure validation."""

    def validate_mathml(self, mathml: str) -> list[dict]:
        try:
            root = etree.fromstring(mathml.encode("utf-8"))
        except etree.XMLSyntaxError as exc:
            return [asdict(MathIssue("error", "MATHML_XML", str(exc)))]
        if root.tag.rsplit("}", 1)[-1] != "math":
            return [asdict(MathIssue("error", "MATHML_ROOT", "MathML root must be <math>"))]
        return []

    def validate_tex(self, tex: str) -> list[dict]:
        issues = []
        if tex.count("{") != tex.count("}"):
            issues.append(asdict(MathIssue("error", "TEX_BRACES", "Unbalanced TeX braces")))
        if tex.count("\\begin{") != tex.count("\\end{"):
            issues.append(asdict(MathIssue("error", "TEX_ENVIRONMENT", "Unbalanced TeX begin/end environment")))
        if not tex.strip():
            issues.append(asdict(MathIssue("error", "TEX_EMPTY", "Equation source is empty")))
        return issues

    def tex_to_mathml(self, tex: str) -> str:
        """Safe fallback: wraps valid source in MathML without claiming full TeX translation."""
        issues = self.validate_tex(tex)
        if issues:
            raise ValueError(issues[0]["message"])
        escaped = (tex.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        return f'<math xmlns="http://www.w3.org/1998/Math/MathML"><mtext>{escaped}</mtext></math>'
