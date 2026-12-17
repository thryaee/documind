"""Permission-aware semantic retrieval.

Security invariant: the tenant filter (organization id) and permission filter
(only ids from ``permitted_document_ids``) are applied inside the retrieval
query itself, before any similarity ranking, so unauthorized chunks are never
materialized.
"""

import math
import uuid

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import engine
from app.models import DOC_COMPLETED, DocumentChunk

_FIELDS = (
    "c.id AS chunk_id, c.document_id AS document_id, d.filename AS document_name, "
    "c.page_number AS page_number, c.chunk_index AS chunk_index, c.content AS content"
)


def _postgres_search(
    db: Session,
    org_id: uuid.UUID,
    permitted_ids: set[uuid.UUID],
    query_embedding: list[float],
    top_k: int,
) -> list[dict]:
    sql = text(
        f"SELECT {_FIELDS} FROM document_chunks c "
        "JOIN documents d ON d.id = c.document_id "
        "WHERE c.organization_id = CAST(:org_id AS uuid) AND d.status = :status "
        "AND c.document_id = ANY(CAST(:doc_ids AS uuid[])) "
        "AND c.embedding IS NOT NULL "
        "ORDER BY c.embedding <=> CAST(:qvec AS vector) ASC LIMIT :k"
    )
    vec_str = "[" + ",".join(repr(float(v)) for v in query_embedding) + "]"
    rows = db.execute(
        sql,
        {
            "org_id": str(org_id),
            "status": DOC_COMPLETED,
            "doc_ids": [str(i) for i in permitted_ids],
            "qvec": vec_str,
            "k": top_k,
        },
    ).mappings()
    return [dict(row) for row in rows]


def _cosine(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a)) or 1.0
    nb = math.sqrt(sum(x * x for x in b)) or 1.0
    return dot / (na * nb)


def _portable_search(
    db: Session,
    org_id: uuid.UUID,
    permitted_ids: set[uuid.UUID],
    query_embedding: list[float],
    top_k: int,
) -> list[dict]:
    # Test-suite path (SQLite). Tenant + permission filters are still applied
    # inside the query before any similarity computation happens.
    stmt = (
        db.query(DocumentChunk)
        .join(DocumentChunk.document)
        .filter(
            DocumentChunk.organization_id == org_id,
            DocumentChunk.document_id.in_(list(permitted_ids)),
            DocumentChunk.embedding.isnot(None),
        )
    )
    scored = []
    for chunk in stmt.all():
        similarity = _cosine(query_embedding, list(chunk.embedding))
        scored.append((similarity, chunk))
    scored.sort(key=lambda pair: pair[0], reverse=True)
    results = []
    for _, chunk in scored[:top_k]:
        results.append(
            {
                "chunk_id": chunk.id,
                "document_id": chunk.document_id,
                "document_name": chunk.document.filename,
                "page_number": chunk.page_number,
                "chunk_index": chunk.chunk_index,
                "content": chunk.content,
                "similarity": _round4(_similarity_score(query_embedding, chunk)),
            }
        )
    return results


def _round4(value):
    return round(float(value), 4)


def _similarity_score(query_embedding, chunk):
    return _cosine(query_embedding, list(chunk.embedding))


def search(
    db: Session,
    org_id: uuid.UUID,
    permitted_ids: set[uuid.UUID],
    query_embedding: list[float],
    top_k: int | None = None,
) -> list[dict]:
    if not permitted_ids:
        return []
    k = top_k or settings.RETRIEVAL_TOP_K
    if engine.dialect.name == "postgresql":
        rows = _postgres_search(db, org_id, permitted_ids, query_embedding, k)
        for row in rows:
            row["similarity"] = None
        return rows
    return _portable_search(db, org_id, permitted_ids, query_embedding, k)
