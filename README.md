# Nano Composer AI

## Milestones

- 1–3: JATS XML parsing, validation, schemas, XPath/XSLT, approved edits
- 4: workstation UI, pagination module, vector PDF, quality checks
- 5: Tauri 2 shell and Windows packaging configuration
- 6: tables, math validation, references, optional Ollama QA suggestions
- 7: HTML/JATS/EPUB/production-package export, SQLite document versions, review workflow, audit log

## Python service

```bash
cd python
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e '.[dev]'
uvicorn app.main:app --reload
```

The API docs are served at `/docs`. See `docs/MILESTONE_7.md` and `docs/WINDOWS_INSTALLER.md` for current scope and packaging notes.
