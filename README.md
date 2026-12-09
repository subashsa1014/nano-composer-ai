# Nano Composer AI

## Milestone 5 — Tauri 2 desktop shell

Milestone 5 adds the native Windows desktop integration layer:

- Tauri 2 application configuration
- Main-window lifecycle and native shell
- NSIS and MSI bundle targets
- Secure desktop command handlers
- Native text-file read/write commands
- Tauri API bridge for React
- Desktop capability and CSP configuration

### Web development

```bash
cd frontend
npm install
npm run dev
```

### Tauri development

```bash
cd frontend
npm install
npm run tauri:dev
```

The Tauri package requires Rust and Microsoft Visual C++ Build Tools on Windows.

### Windows installer build

```bash
cd frontend
npm install
npm run tauri:build
```

Build artifacts are emitted into `src-tauri/target/release/bundle/nsis` and `src-tauri/target/release/bundle/msi`.

### Backend

```bash
cd python
python -m venv .venv
.venv/bin/pip install -e '.[dev]'
uvicorn app.main:app --reload
```

### Tests

```bash
cd python
.venv/bin/python -m pytest

cd ../frontend
npm test
npm run build

cd ../src-tauri
cargo test
```
