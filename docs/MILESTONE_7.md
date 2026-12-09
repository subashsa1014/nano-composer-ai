# Milestone 7 — Export, versioning, workflow, and production

## Deliverables

- HTML conversion from JATS with escaped text and article structure.
- EPUB 3 archive generation with required uncompressed `mimetype`, package metadata, navigation, and XHTML chapter.
- Production package ZIP containing original JATS, generated HTML, and manifest.
- SQLite-backed document storage, immutable revision snapshots, and optimistic version checks.
- Draft → in review → approved / changes requested workflow transitions.
- Append-only audit events for document, workflow, and production events.

## API

- `POST /exports/html`, `/exports/jats`, `/exports/epub`, `/exports/package`
- `POST /projects/documents`, `GET /projects/documents/{id}`
- `PUT /projects/documents/{id}` with `expected_version`
- `GET /projects/documents/{id}/revisions`
- `POST /projects/documents/{id}/workflow` with `submit`, `approve`, or `request_changes`
- `GET /projects/documents/{id}/audit`

The database location is configured with `NANO_COMPOSER_DB` (defaults to `nano-composer.sqlite3`). Artifacts are generated under the service working directory's `artifacts/` folder.

## Scope and security

This milestone provides local SQLite workflow primitives, not organization-wide identity, authorization, or distributed locking. API actors are audit labels and must be authenticated by a deployment gateway before multi-user use. HTML export preserves article text and basic section/paragraph structure; it is not a full JATS-to-HTML stylesheet implementation. EPUB and production archives are generated files, not a claim of publisher certification.

## Tests

Run `python -m pytest` from `python/` to exercise export archives, database versioning, workflow transitions, and API routes.
