# Milestone 10 — Enterprise access

## Delivered

- Local SQLite users with salted PBKDF2-SHA256 password verification.
- Roles: admin, editor, author, proofreader, producer and viewer.
- Permission checks for document, workflow, comment and change operations.
- Document comments with resolution state.
- Explicit change-tracking entries for creation and source revisions.
- Enterprise API endpoints for users, roles, comments and change history.

## Security boundary

This milestone provides local/embedded role data and permission helpers. A production server must integrate authenticated principals, TLS, session or token validation, and centralized authorization before deployment. No password or role claim from an HTTP request is trusted without a server-side identity provider.

## API

- `POST /enterprise/users`
- `GET /enterprise/users`
- `PUT /enterprise/users/{id}/role`
- `POST /projects/documents/{id}/comments`
- `GET /projects/documents/{id}/comments`
- `POST /projects/documents/{id}/comments/{comment_id}/resolve`
- `GET /projects/documents/{document_id}/changes`
