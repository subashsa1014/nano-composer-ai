# Nano Composer AI — Milestone 6

Milestone 6 adds table, mathematics, references, and assistant modules:

- JATS/CALS table structure diagnostics
- Matrix and XML table validation
- MathML root validation
- TeX/LaTeX brace and environment checks
- Conservative TeX-to-MathML text fallback
- Footnote id, duplicate footnote, and broken-reference inspection
- Deterministic QA suggestions
- Optional Ollama local-model assistance; never modifies XML

## API examples

```http
POST /tables/inspect-xml
POST /math/validate-mathml
POST /math/validate-tex
POST /math/tex-preview
POST /references/inspect
POST /qa/inspect
```

The implementation does not claim full LaTeX rendering or a complete CALS layout engine. Production typesetting of complex tables and equations is a future engine milestone.
