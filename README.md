# Nano Composer AI

## Milestone status

- 1–3: repository, JATS/XML, schema validation and editing
- 4: workstation UI, pagination, vector PDF, quality checks
- 5: Tauri 2 shell and Windows installer configuration
- 6: tables, mathematics, references, and local AI-assisted QA

## Installation

```bash
cd python
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
uvicorn app.main:app --reload

cd ../frontend
npm install
npm run dev
```

See `docs/MILESTONE_6.md` and `docs/WINDOWS_INSTALLER.md` for implementation scope and Windows build requirements.
