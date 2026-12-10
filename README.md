# Nano Composer AI

Run the publishing API:

```bash
cd python
python -m pip install -e '.[dev]'
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Run the desktop frontend:

```bash
cd frontend
npm install
npm run dev
```

Run tests:

```bash
cd python && python -m pytest
cd ../frontend && npm test && npm run build
```

The desktop shell can be started with `npm run tauri:dev` from `frontend`.

## Current scope

The repository includes real JATS parsing and validation, approved XML edits, vector ReportLab PDF composition, HTML/JATS/EPUB/package exports, SQLite project/revision storage, role and comment operations, and production preflight. Build and platform-specific distribution artifacts are not produced by source inspection alone.
