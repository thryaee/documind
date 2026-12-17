"""Embedding column type.

On PostgreSQL the column is a native pgvector ``vector`` column (with the
dimension taken from settings). On other dialects (used only for the test suite)
the embedding is stored as JSON. Retrieval always filters by organization and
permitted document ids inside the query itself, regardless of dialect.
"""

from sqlalchemy import types

from app.core.config import settings

try:  # pragma: no cover - exercised implicitly in Postgres environments
    from pgvector.sqlalchemy import Vector
except Exception:  # pragma: no cover
    Vector = None


def embedding_column(nullable: bool = True):
    if Vector is not None:
        return types.JSON().with_variant(Vector(settings.EMBEDDING_DIM), "postgresql")
    return types.JSON()
