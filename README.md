# Nano Composer AI

## Milestones

- 1–3: JATS XML parsing, validation, schemas, XPath/XSLT, approved edits
- 4: workstation UI, pagination module, vector PDF, quality checks
- 5: Tauri 2 shell and Windows packaging configuration
- 6: tables, math validation, references, optional Ollama QA suggestions
- 7: HTML/JATS/EPUB/production-package export, SQLite document versions, review workflow, audit log
- 8: enterprise identity, role-based access, comments and change tracking (baseline)
- 9: production preflight for source assets and generated PDF structure
- 10: SQLite enterprise users, password verification, role permissions, comments and change history

## Security

- Passwords use salted PBKDF2-SHA256 verification and are never stored in plaintext.
- Desktop-local operations retain the `local` actor shortcut.
- Network deployments must place authenticated identity and authorization at the service boundary before exposing this API.
