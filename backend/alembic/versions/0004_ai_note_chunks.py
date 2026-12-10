"""AI: pgvector, note_chunks, users.ai_opt_in

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-10 10:00:00.000000
"""
from collections.abc import Sequence

import pgvector.sqlalchemy
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0004'
down_revision: str | None = '0003'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Available on Supabase and in the pgvector/pgvector image used by compose and CI.
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.add_column(
        'users', sa.Column('ai_opt_in', sa.Boolean(), server_default=sa.false(), nullable=False)
    )
    op.create_table(
        'note_chunks',
        sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
        sa.Column('user_id', sa.Uuid(), nullable=False),
        sa.Column('video_id', sa.Uuid(), nullable=False),
        sa.Column('chunk_index', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('note_revision', sa.Integer(), nullable=False),
        sa.Column('embed_model', sa.Text(), nullable=False),
        sa.Column('embedding', pgvector.sqlalchemy.Vector(dim=768), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_note_chunks_user_id_users'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['video_id'], ['videos.id'], name=op.f('fk_note_chunks_video_id_videos')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_note_chunks')),
        sa.UniqueConstraint('user_id', 'video_id', 'chunk_index', name=op.f('uq_note_chunks_user_id')),
    )
    op.create_index(
        'ix_note_chunks_embedding', 'note_chunks', ['embedding'], unique=False,
        postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'},
    )


def downgrade() -> None:
    op.drop_index('ix_note_chunks_embedding', table_name='note_chunks', postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'})
    op.drop_table('note_chunks')
    op.drop_column('users', 'ai_opt_in')
    # The vector extension stays: other objects may use it.
