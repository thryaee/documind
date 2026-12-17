# DocuMind — Permission-Aware Multi-Tenant RAG Platform

DocuMind is a secure, multi-tenant AI document intelligence platform. Organizations create a
private workspace, register employees, upload internal PDFs, control who can read each document,
and ask natural-language questions answered only from the documents each user is allowed to see —
with citations pointing at the exact document and page.

## Problem statement

Internal knowledge lives in long PDFs, employees waste time searching them manually, and not every
employee may read every document. Multi-tenant SaaS adds a second hard requirement: one
organization must never be able to read another organization's content — not even indirectly
through an AI-generated answer.

## Features

- Organization workspaces with invite-code join flow; the creator becomes ADMIN.
- Registration, login, JWT access tokens, bcrypt password hashing, current-user profile, logout.
- Roles: ADMIN, MANAGER, EMPLOYEE, enforced in the backend on every route.
- Document-level permissions: organization-wide, role-based, and specific-user grants (additive).
- PDF upload with content validation (magic bytes, size limit), server-generated storage names,
  no filesystem paths exposed to clients.
- Processing pipeline: PyMuPDF page-aware extraction, overlapping word-boundary chunking,
  embeddings stored in PostgreSQL `pgvector`.
- Permission-aware RAG: tenant + permission filters are applied **inside** the retrieval query
  before similarity ranking; the LLM only ever receives authorized context.
- Answers return citations (document id, name, page number, excerpt); clicking a citation opens the
  stored page text.
- Conversation history scoped per user and organization; delete conversations.
- Admin audit log page for logins, uploads, deletions, permission changes, views and questions.
- Provider-configurable AI: any OpenAI-compatible embeddings endpoint and chat endpoint. When no
  key is configured the app says so explicitly (retrieval citations only, no fake AI answers).
- React dashboard, documents, upload, permissions editor, chat, history, team and audit pages with
  loading/empty/error states driven by real API data.

## Architecture at a glance

```mermaid
flowchart LR
  subgraph Frontend [React + Vite SPA]
    UI[Pages: Dashboard / Documents / Chat / Team / Audit]
  end
  subgraph Backend [FastAPI]
    AUTH[Auth + JWT]
    DOCS[Document routes]
    CHAT[Chat routes]
    PERM[Permission service]
    PIPE[Background pipeline: extract → chunk → embed]
    RAG[RAG service]
    RETR[Permission-aware retrieval]
  end
  DB[(PostgreSQL + pgvector)]
  LLM{{Embeddings + LLM providers (OpenAI-compatible)}}
  STORE[(Local document storage service)]

  UI --> AUTH --> DB
  UI --> DOCS --> PERM --> DB
  DOCS --> PIPE --> STORE
  PIPE --> LLM
  PIPE --> DB
  UI --> CHAT --> RAG --> RETR --> DB
  RAG --> LLM
```

## RAG workflow

```mermaid
sequenceDiagram
  participant U as User (browser)
  participant API as FastAPI /api/chat/ask
  participant PS as Permission service
  participant RS as Retrieval service (pgvector)
  participant LLM as LLM provider
  U->>API: question + JWT
  API->>API: authenticate user → org + role from token
  API->>PS: permitted_document_ids(org, user, role)
  PS->>DB: permission rows for org-scoped docs
  API->>RS: search(org_id, permitted_ids, question_embedding)
  RS->>DB: SELECT chunks WHERE org AND document_id IN permitted ORDER BY embedding <=> query
  RS-->>API: only authorized chunks
  API->>LLM: question + authorized context
  LLM-->>API: grounded answer with citations
  API-->>U: answer + citations (document, page, excerpt)
```

## Database schema overview

| Table | Purpose | Key columns |
| --- | --- | --- |
| organizations | tenant root | id (uuid), name, invite_code (unique) |
| users | accounts | id, email (unique), bcrypt hash |
| organization_memberships | tenant boundary; one org per user (unique user_id) | org_id, user_id, role |
| documents | uploaded PDFs | org_id, owner_user_id, stored_filename, status (PENDING/PROCESSING/COMPLETED/FAILED) |
| document_permissions | additive grants | document_id, level (org/role/user), role, user_id |
| document_chunks | embeddings | document_id, **organization_id**, page_number, content, embedding (pgvector) |
| conversations / chat_messages | chat history | org_id, user_id; message role/content/citations |
| audit_logs | security events | org_id, user_id, event_type, resource ids, timestamp |

Every organization-owned row carries `organization_id`; queries are organization-scoped. Chunk
rows additionally denormalize `organization_id` so retrieval can filter tenants without a join.
Document deletion cascades to chunks and permissions.

## Technology stack

Backend: Python, FastAPI, SQLAlchemy 2, Pydantic v2, Alembic, PostgreSQL + pgvector, PyJWT,
bcrypt, PyMuPDF, httpx. Tests: pytest + FastAPI TestClient.
Frontend: React 18 (JavaScript, no TypeScript), Vite, React Router, Axios, Tailwind CSS.
Infra: Docker, Docker Compose, environment-variable configuration.

## Local development setup

Prerequisites: Python 3.11+ (3.13/3.14 also works for the SQLite-based test suite), Node 20,
and either Docker or a local PostgreSQL 16 with the pgvector extension.

1. Copy configuration: `cp .env.example .env` and set at least a strong `JWT_SECRET` and the
   Postgres `DATABASE_URL` credentials.
2. Install backend dependencies and run migrations:

```bash
cd backend
python -m pip install -r requirements.txt     # add psycopg2-binary if building from source
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

3. In a second terminal, start the frontend dev server (it proxies `/api` to port 8000):

```bash
cd frontend
npm install
npm run dev
```

Open http://localhost:5173, register an organization (you become ADMIN), and log in.

## Docker setup

```bash
cp .env.example .env
docker compose up --build
```

Services: PostgreSQL 16 + pgvector exposed on host port 5433 (5432 is kept free for
any locally installed PostgreSQL service; containers talk internally on 5432), backend on
http://localhost:8000 (migrations run automatically at container start), frontend on
http://localhost:8080 (nginx proxies `/api`).

## API overview

| Method & path | Purpose | Authorization |
| --- | --- | --- |
| POST /api/auth/register | create org (ADMIN) or join via invite code | public |
| POST /api/auth/login | obtain JWT | public |
| GET /api/auth/me | current user + role + org | bearer |
| POST /api/auth/logout | discard token client-side | bearer |
| GET /api/organizations/current | org info + invite code (admins) | member |
| GET /api/organizations/members | member list | member |
| POST /api/organizations/members | add existing account | ADMIN |
| PATCH /api/organizations/members/{id} | change role (keeps ≥1 admin) | ADMIN |
| POST /api/documents/upload | upload PDF, schedule pipeline | ADMIN/MANAGER |
| GET /api/documents | org-scoped listing filtered by permissions | member |
| GET /api/documents/stats | dashboard counters | member |
| GET /api/documents/{id} | detail incl. permissions | permitted only |
| DELETE /api/documents/{id} | delete doc + chunks + permissions | ADMIN/owner |
| GET/PUT /api/documents/{id}/permissions | read / replace permission set | view / ADMIN |
| GET /api/documents/{id}/chunks | stored page text (citation viewer) | permitted only |
| POST /api/chat/ask | permission-aware RAG answer + citations | member |
| GET /api/chat/conversations | own history (`?scope=org` for admins) | member |
| GET/DELETE /api/chat/conversations/{id} | open / delete conversation | owner or ADMIN |
| GET /api/audit-logs | organization audit trail | ADMIN |
| GET /api/health, /api/config | health and AI provider status | public |

Interactive docs: http://localhost:8000/docs

## Environment variables

See `.env.example`. Essentials:

- `DATABASE_URL`, `JWT_SECRET`
- `STORAGE_DIR`, `MAX_UPLOAD_MB`, `CHUNK_SIZE`, `CHUNK_OVERLAP`, `RETRIEVAL_TOP_K`
- `EMBEDDING_PROVIDER` (`local` offline fallback or `openai`), `EMBEDDING_MODEL`,
  `EMBEDDING_DIM` (must match the provider; 1536 for text-embedding-3-small),
  `EMBEDDING_BASE_URL`, `EMBEDDING_API_KEY`
- `LLM_PROVIDER` (`none` disables answer generation), `LLM_MODEL`, `LLM_BASE_URL`, `LLM_API_KEY`
- `CORS_ORIGINS`, and `VITE_API_URL` for the Vite dev server.

No secrets are ever committed or shipped to the frontend.

## How to run tests

```bash
cd backend
python -m pytest tests -v
```

The suite uses a temporary SQLite database and real PDFs generated with PyMuPDF, exercising
registration, login, uploads, permission enforcement, RAG flows and audit logging. On this
machine the full suite currently reports **25 passed**. Coverage highlights:

- Unauthenticated requests to protected APIs are rejected (401).
- A user cannot read, delete or re-permission another organization's document (404/403).
- Retrieval never returns another tenant's chunks: a cross-tenant question returns the explicit
  "couldn't find sufficient information" answer while the owning tenant retrieves its content.
- An employee cannot list/read/chunk-read a role-restricted document, cannot upload, and cannot
  change permissions; admins/managers/owners behave per policy.
- Conversations of other users are hidden from non-admin members; admins can open them.
- Non-PDF content and oversized/broken files are rejected or recorded as FAILED with an error
  message; deleted documents leave no retrievable chunks.
- Audit logs are admin-only and record login, register, upload, permission change, role change
  and question events without credentials.

## Screenshots

Captured from the running app (see `docs/screenshots/README.md` for filenames):

![Dashboard](docs/screenshots/dashboard.png)
![Documents](docs/screenshots/documents.png)
![Chat with citations](docs/screenshots/chat-citations.png)
![Permission editor](docs/screenshots/permissions.png)
![Team management](docs/screenshots/team.png)
![Audit logs](docs/screenshots/audit-logs.png)

## Implemented security controls (and honest limitations)

Controls: server-side JWT identity with single-membership tenant binding; organization-scoped
queries everywhere; permission filtering inside the retrieval SQL before ranking; content-based
PDF validation and uuid storage names (path traversal impossible by construction); bcrypt password
hashing; generic 500 responses without stack traces; admin-only audit logs free of secrets.

Limitations (documented, not hidden): JWTs are stateless with no server-side revocation; the MVP
uses FastAPI background tasks rather than a durable queue, so a crash mid-processing leaves a
document in PROCESSING/PENDING that can be deleted and re-uploaded; local filesystem storage is a
single-server artifact (the storage service interface exists so S3 can slot in); one organization
per user; no password reset/email verification; scanned image PDFs without a text layer are
rejected with a clear error; when `EMBEDDING_PROVIDER=local` the offline hashed embeddings make
retrieval lexical rather than semantic — the UI surfaces this status explicitly.

## Future improvements

Refresh tokens with rotation and revocation, S3/object storage with signed URLs, a task queue
(Celery/RQ) with retries and OCR fallback (Tesseract), hierarchical teams/groups permissions,
document versioning, streaming chat answers, per-question retrieval feedback, rate limiting and
2FA for admin accounts.
