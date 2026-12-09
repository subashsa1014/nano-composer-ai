# Nano Composer AI

## Milestone 3 — XML Schema and Source Editing

This milestone adds standards-based validation and approval-gated editing:

- DTD validation with `lxml.etree.DTD`
- XSD 1.0 validation with `lxml.etree.XMLSchema`
- Relax NG validation with `lxml.etree.RelaxNG`
- Schematron validation with `lxml.etree.Schematron`
- XPath evaluation and XSLT transformation
- XPath-based approved XML edits
- Undo/redo history
- Source-preserving unknown-extension handling
- Duplicate-ID and broken-reference structural checks

### Run the Python service

```bash
cd python
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
uvicorn app.main:app --reload
```

API documentation is available at `http://127.0.0.1:8000/docs`.

### Test

```bash
cd python
.venv/bin/python -m pytest

cd rust/xml-analyzer
cargo test
```

### Honest scope

The service provides real DTD/XSD/Relax NG/Schematron processing for supplied schemas. JATS DTD package assets are not bundled, and Relax NG or Schematron convenience presets should be supplied by the user or configured publishing profile. Text editing and source undo are functional through the API; a desktop XML editor UI remains a separate composition milestone.
