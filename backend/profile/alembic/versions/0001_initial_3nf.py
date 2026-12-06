"""Initial 3NF schema creation with pgvector extension and HNSW cosine index.

Revision ID: 0001_initial_3nf
Revises:
Create Date: 2026-12-01
"""

from __future__ import annotations

from alembic import op
from backend.profile import models as _models  # noqa: F401
from backend.shared.database import Base

revision = "0001_initial_3nf"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    Base.metadata.create_all(bind=bind)
    if bind.dialect.name == "postgresql":
        op.execute(
            "CREATE INDEX IF NOT EXISTS idx_card_chunks_embedding_hnsw "
            "ON card_chunks USING hnsw (embedding vector_cosine_ops)"
        )


def downgrade() -> None:
    bind = op.get_bind()
    Base.metadata.drop_all(bind=bind)
