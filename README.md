# Nano Composer AI

## Milestones

- 1–3: JATS XML parsing, validation, schemas, XPath/XSLT, approved edits
- 4: workstation UI, pagination module, vector PDF, quality checks
- 5: Tauri 2 shell and Windows packaging configuration
- 6: tables, math validation, references, optional Ollama QA suggestions
- 7: HTML/JATS/EPUB/production-package export, SQLite document versions, review workflow, audit log
- 8: enterprise identity, role-based access, comments and change tracking (planned baseline)
- 9: production preflight for source assets and generated PDF structure

## Python service

```bash
cd python
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -e '.[dev]' 
uvicorn app.main:app --reload
```

The API docs are served at `/docs`. See `docs/MILESTONE_9.md` for the production preflight scope.
