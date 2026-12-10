"""AI learning agent: usage cap, chat history, weekly reviews, quizzes, video embeddings, roadmap

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-10 10:43:18.898326
"""
from collections.abc import Sequence

import pgvector.sqlalchemy
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = '0006'
down_revision: str | None = '0005'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


OLD_KINDS = "kind IN ('create_path', 'flag_revision', 'set_goal', 'remember')"
NEW_KINDS = (
    "kind IN ('create_path', 'add_videos', 'flag_revision', 'set_goal', 'remember', "
    "'plan_revision', 'quiz')"
)
OLD_STATUSES = "status IN ('pending', 'confirmed', 'rejected', 'failed')"
NEW_STATUSES = "status IN ('pending', 'confirmed', 'rejected', 'failed', 'applied', 'undone')"
MEMORY_KINDS = "kind IN ('goal', 'weak_topic', 'session', 'pace', 'preference')"


def _swap_action_checks(kinds: str, statuses: str) -> None:
    op.drop_constraint(op.f("ck_ai_actions_kind"), "ai_actions", type_="check")
    op.drop_constraint(op.f("ck_ai_actions_status"), "ai_actions", type_="check")
    op.create_check_constraint("kind", "ai_actions", kinds)
    op.create_check_constraint("status", "ai_actions", statuses)


def upgrade() -> None:
    op.create_table('ai_conversations',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.Text(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_ai_conversations_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_conversations'))
    )
    op.create_index('ix_ai_conversations_user_updated', 'ai_conversations', ['user_id', 'updated_at'], unique=False)
    op.create_table('ai_usage',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('day', sa.Date(), nullable=False),
    sa.Column('count', sa.Integer(), server_default='0', nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_ai_usage_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'day', name=op.f('pk_ai_usage'))
    )
    op.create_table('ai_weekly_reviews',
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('week_start', sa.Date(), nullable=False),
    sa.Column('payload', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_ai_weekly_reviews_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('user_id', 'week_start', name=op.f('pk_ai_weekly_reviews'))
    )
    op.create_table('quiz_attempts',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('topic', sa.Text(), nullable=False),
    sa.Column('questions', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('sources', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('video_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
    sa.Column('score', sa.Integer(), nullable=True),
    sa.Column('total', sa.Integer(), nullable=False),
    sa.Column('weak_points', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('answered_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_quiz_attempts_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_quiz_attempts'))
    )
    op.create_index('ix_quiz_attempts_user_created', 'quiz_attempts', ['user_id', 'created_at'], unique=False)
    op.create_table('video_embeddings',
    sa.Column('video_id', sa.Uuid(), nullable=False),
    sa.Column('embed_model', sa.Text(), nullable=False),
    sa.Column('embedding', pgvector.sqlalchemy.vector.VECTOR(dim=768), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['video_id'], ['videos.id'], name=op.f('fk_video_embeddings_video_id_videos'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('video_id', name=op.f('pk_video_embeddings'))
    )
    op.create_index('ix_video_embeddings_embedding', 'video_embeddings', ['embedding'], unique=False, postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'})
    op.create_table('ai_messages',
    sa.Column('id', sa.Uuid(), server_default=sa.text('gen_random_uuid()'), nullable=False),
    sa.Column('conversation_id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('role', sa.Text(), nullable=False),
    sa.Column('content', sa.Text(), nullable=False),
    sa.Column('extra', postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint("role IN ('user', 'assistant')", name=op.f('ck_ai_messages_role')),
    sa.ForeignKeyConstraint(['conversation_id'], ['ai_conversations.id'], name=op.f('fk_ai_messages_conversation_id_ai_conversations'), ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], name=op.f('fk_ai_messages_user_id_users'), ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id', name=op.f('pk_ai_messages'))
    )
    op.create_index('ix_ai_messages_conversation_created', 'ai_messages', ['conversation_id', 'created_at'], unique=False)
    op.add_column('ai_actions', sa.Column('reason', sa.Text(), nullable=True))
    op.add_column('ai_memories', sa.Column('kind', sa.Text(), server_default='preference', nullable=False))
    op.add_column('ai_memories', sa.Column('embed_model', sa.Text(), nullable=True))
    op.add_column('ai_memories', sa.Column('embedding', pgvector.sqlalchemy.vector.VECTOR(dim=768), nullable=True))
    op.add_column('learning_paths', sa.Column('roadmap', postgresql.JSONB(astext_type=sa.Text()), nullable=True))
    op.create_check_constraint('kind', 'ai_memories', MEMORY_KINDS)
    _swap_action_checks(NEW_KINDS, NEW_STATUSES)


def downgrade() -> None:
    # Rows that only the new values allow cannot survive the old checks.
    op.execute("DELETE FROM ai_actions WHERE kind IN ('add_videos', 'plan_revision', 'quiz') "
               "OR status IN ('applied', 'undone')")
    _swap_action_checks(OLD_KINDS, OLD_STATUSES)
    op.drop_constraint(op.f("ck_ai_memories_kind"), 'ai_memories', type_='check')
    op.drop_column('learning_paths', 'roadmap')
    op.drop_column('ai_memories', 'embedding')
    op.drop_column('ai_memories', 'embed_model')
    op.drop_column('ai_memories', 'kind')
    op.drop_column('ai_actions', 'reason')
    op.drop_index('ix_ai_messages_conversation_created', table_name='ai_messages')
    op.drop_table('ai_messages')
    op.drop_index('ix_video_embeddings_embedding', table_name='video_embeddings', postgresql_using='hnsw', postgresql_ops={'embedding': 'vector_cosine_ops'})
    op.drop_table('video_embeddings')
    op.drop_index('ix_quiz_attempts_user_created', table_name='quiz_attempts')
    op.drop_table('quiz_attempts')
    op.drop_table('ai_weekly_reviews')
    op.drop_table('ai_usage')
    op.drop_index('ix_ai_conversations_user_updated', table_name='ai_conversations')
    op.drop_table('ai_conversations')
