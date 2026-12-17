"""Initial DocuMind schema.

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-17

The tables are created from the single authoritative SQLAlchemy metadata in
``app.models`` so models and schema can never drift apart. On PostgreSQL the
pgvector extension is created first; the DocumentChunk.embedding column then
becomes a native ``vector`` column of dimension EMBEDDING_DIM.
"""

import os
import sys

from alembic import op

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    from app.models import Base

    Base.metadata.create_all(bind=bind)


def downgrade() -> None:
    bind = op.get_bind()
    from app.models import Base

    Base.metadata.drop_all(bind=bind)
