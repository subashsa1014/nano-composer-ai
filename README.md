# Nano Composer AI

Nano Composer AI is an original modular publishing application repository.

## Implemented milestones

- XML parsing and JATS structural diagnostics
- DTD, XSD, Relax NG, and Schematron validation adapters
- XPath and XSLT processing
- Approval-gated XML edits and undo history
- Publishing workstation React UI shell
- Independent pagination estimates and text frames
- Table validation
- Vector PDF composition through ReportLab
- Automated quality checks

## Running

```bash
cd python
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
uvicorn app.main:app --reload

cd ../frontend
npm install
npm run dev
```

## Testing

```bash
cd python
.venv/bin/python -m pytest
cd ../frontend
npm test
npm run build
```

## Scope

The desktop shell is web-technology based and intended for Tauri packaging. The vector PDF engine is implemented. Advanced automatic kerning, hyphenation, CALS rowspan/layout, equation typesetting, and full production workflow are engine modules planned for subsequent detailed milestones and are not claimed here as complete.
