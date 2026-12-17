# DocuMind Architecture

## Goals driving the design

1. Tenant isolation that cannot be bypassed by the frontend or by clever API calls.
2. Permission-aware retrieval: unauthorized document content must never reach the LLM, so it can
   never leak into an answer.
3. Provider independence for embeddings and LLMs, with honest "not configured" behavior instead of
   mock AI output.
4. A modular layout where each concern (auth, permissions, storage, PDF processing, retrieval, RAG
   orchestration) is one service with a single responsibility.

## Layout

```
backend/app
├── api/            # thin HTTP layer: routes, deps, request/response schemas live in schemas/
├── core/           # settings, JWT/bcrypt helpers, uuid coercion
├── db/             # engine/session, declarative base, pgvector-aware embedding column
├── models/         # SQLAlchemy models, one file per aggregate
├── schemas/        # Pydantic request/response contracts
├── services/       # auth, permissions, documents, pdf, embeddings, retrieval, rag, audit
└── utils/storage   # storage service abstraction (local FS today, S3-shaped interface)
frontend/src
├── components/     # reusable UI (badges, cards, modals, citation list)
├── context/        # auth context (token + user state)
├── hooks/          # useAsync data-fetching hook
├── layouts/        # sidebar/topbar application shell
├── pages/          # one file per route
└── services/api.js # single axios client with JWT interceptor
```

## Multi-tenancy model

Every organization-owned row carries `organization_id`, and every API handler resolves the tenant
from the authenticated membership, never from a client payload. The membership table enforces one
organization per user (`uq_membership_single_org_per_user`), which makes the user → organization
edge unambiguous for the whole MVP and removes an entire class of "which tenant is this request
for?" bugs. Documents and chunks are created with the owner's organization id; conversation rows
likewise. Listing endpoints filter by `organization_id` first, then by permission visibility.
Cross-tenant lookups intentionally return 404 rather than 403 so document and conversation
existence is not leaked to outsiders.

## Identity and roles

Passwords are hashed with bcrypt (cost 12). Access tokens are short-lived HS256 JWTs whose only
claim is the user id; every request re-derives user, organization and role from the database
through `get_auth_context`. Roles are ADMIN / MANAGER / EMPLOYEE with these capabilities:

- ADMIN: manage members and roles, view all org documents, upload/delete, manage permissions,
  read any conversation in the org, read audit logs.
- MANAGER: upload, read documents permitted to the role/owner/org grants, chat.
- EMPLOYEE: read only explicitly permitted documents, chat.

Role escalation is guarded by the "at least one admin" rule on role updates.

## Document permission model

`document_permissions` rows are additive grants of three levels:

- `org` — every member of the organization;
- `role` — members holding a specific role;
- `user` — one named member (validated to belong to the document's organization).

Access resolution (`permission_service.can_view_document` and `permitted_document_ids`):
admins pass unconditionally within their organization; owners pass for their documents; otherwise
any single matching grant row passes. No rows ⇒ owner + admins only. Because grants are additive
and checked in SQL, there is no precedence ambiguity: union semantics with an admin/owner
override. The permission PUT replaces the full row set transactionally and validates role names
and user membership before writing.

## Processing pipeline

Upload route → storage validation (magic `%PDF-` bytes, size cap) → uuid4-hex filename written
under `STORAGE_DIR` → `documents` row (PENDING) → FastAPI BackgroundTask runs
`document_service.process_document` in its own session: PyMuPDF extraction keeps 1-based page
numbers, whitespace-normalized text is chunked on word boundaries with `CHUNK_SIZE` characters and
`CHUNK_OVERLAP` overlap per page, embeddings are generated per chunk and inserted with
`organization_id`, `document_id`, page and index metadata, then the document moves to COMPLETED.
Any exception marks the row FAILED with a truncated error message and writes a
`document.process_failed` audit entry — failed documents are never reported as processed.

## Permission-aware retrieval (the security core)

`retrieval_service.search` receives the organization id, the set of permitted document ids
computed by the permission service, and the embedded question. On PostgreSQL it executes a single
query shaped like:

```sql
SELECT chunk fields, documents.filename
FROM document_chunks c JOIN documents d ON d.id = c.document_id
WHERE c.organization_id = :org_id
  AND d.status = 'COMPLETED'
  AND c.document_id = ANY(:permitted_doc_ids)
  AND c.embedding IS NOT NULL
ORDER BY c.embedding <=> CAST(:qvec AS vector)
LIMIT :top_k;
```

Both the tenant filter and the permission filter are predicates of that statement, so
unauthorized rows are filtered out by the database before similarity ranking — never filtered
after retrieval in application code. The portable path used by the SQLite test suite applies the
identical predicates through SQLAlchemy and computes cosine similarity only over rows that already
passed both filters. Consequently the LLM prompt can only contain authorized excerpts; the
system prompt additionally forbids answering outside the supplied context and instructs the model
to answer with the explicit insufficient-information sentence when nothing relevant was retrieved.
Citations are built strictly from retrieved chunk rows (document id/name, page, truncated excerpt),
so fabricated citations are structurally impossible.

## Provider configuration

`embedding_service` and `llm_service` talk to any OpenAI-compatible endpoint via `httpx`,
configured purely by environment variables. `EMBEDDING_PROVIDER=local` selects a deterministic
hashed bag-of-words embedding so the whole retrieval pipeline remains functional and testable
without credentials (surfaced as "local fallback" in the UI and `/api/config`). With
`LLM_PROVIDER=none`, `rag_service` returns an explicit setup message while still returning real
retrieval citations; provider failures produce a clear error prefix, never a fabricated answer.

## Data design notes

- UUID primary keys everywhere; path/string ids are coerced via `parse_uuid` before hitting the
  persistence layer.
- `document_chunks.organization_id` is denormalized to keep tenant filtering single-table.
- Deleting a document removes its chunks and permission rows explicitly (and via cascades) so no
  orphaned embeddings survive.
- Chat messages store citation JSON alongside the assistant answer for replay in history.
- Audit rows store ids, event types and short labels only — never credentials or document text.

## Migrations

Alembic's single initial revision creates the pgvector extension (PostgreSQL only) and builds the
schema from the authoritative SQLAlchemy metadata, so the migration cannot drift from the models.
Run `alembic upgrade head` from `backend/`; containers do this automatically before serving.

## Deliberate MVP trade-offs

Background tasks instead of a queue (documented failure mode: interrupted processing leaves a
non-completed status visible to admins); local storage behind an S3-shaped interface; single
organization per user; stateless JWTs without revocation. Each trade-off is isolated behind a
service boundary so replacing it does not touch route logic.
