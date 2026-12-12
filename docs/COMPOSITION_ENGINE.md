# Composition engine scope

The pagination service uses ReportLab Platypus for real font-metric-based paragraph wrapping and frame overflow. It supports configurable page size, margins, columns, gutters, paragraph typography, a simple running header/footer, and deterministic PDF-layout measurement. Tests exercise multi-page and multi-column flow.

The manuscript workspace accepts JATS XML directly and imports basic Microsoft Word `.docx` structure (title, headings, paragraphs, and tables) into editable JATS before quality checks and PDF composition. Embedded Word images are reported as import warnings and must be added to the JATS source separately. QC findings are informational until reviewed; matched proof corrections still require explicit approval before changing source XML.

This implementation is a functional baseline, not a claim of feature parity with 3B2 or other commercial composition systems. Advanced float placement, sophisticated widow/orphan and keep rules, master-page scripting, automatic balancing, complex-script shaping, prepress certification, and broad real-world JATS templates remain separate work and require dedicated test fixtures and production validation.
