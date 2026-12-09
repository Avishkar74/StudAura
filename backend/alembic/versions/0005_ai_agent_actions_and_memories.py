"""AI agent: proposed actions (activity feed) and memories

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-10 11:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0005'
down_revision: str | None = '0004'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table('ai_actions',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('kind', sa.Text(), nullable=False),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('summary', sa.Text(), nullable=False),
    sa.Column('status', sa.Text(), server_default='pending', nullable=False),
    sa.Column('result', sa.Text(), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('resolved_at', sa.DateTime(timezone=True), nullable=True),
    sa.CheckConstraint("kind IN ('create_path', 'flag_revision', 'set_goal', 'remember')", name=op.f('ck_ai_actions_kind')),
    sa.CheckConstraint("status IN ('pending', 'confirmed', 'rejected', 'failed')", name=op.f('ck_ai_actions_status')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_ai_actions_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_actions'))
    )
    op.create_index('ix_ai_actions_user_created', 'ai_actions', ['user_id', 'created_at'], unique=False)
    op.create_table('ai_memories',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('text', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('char_length(text) BETWEEN 1 AND 300', name=op.f('ck_ai_memories_text_length')),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_ai_memories_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_memories'))
    )
    op.create_index('ix_ai_memories_user_created', 'ai_memories', ['user_id', 'created_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_ai_memories_user_created', table_name='ai_memories')
    op.drop_table('ai_memories')
    op.drop_index('ix_ai_actions_user_created', table_name='ai_actions')
    op.drop_table('ai_actions')
