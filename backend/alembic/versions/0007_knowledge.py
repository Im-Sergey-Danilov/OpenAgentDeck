"""knowledge bases

Revision ID: 0007
Revises: 0006
"""
from alembic import op
import pgvector.sqlalchemy
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = '0007'
down_revision = '0006'
branch_labels = None
depends_on = None


def _stamps():
    return [sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False)]


def upgrade() -> None:
    op.create_table(
        'knowledge_bases',
        sa.Column('id', sa.String(length=32), primary_key=True),
        sa.Column('owner_id', sa.String(length=32), sa.ForeignKey('users.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(length=255), nullable=False),
        sa.Column('description', sa.Text(), nullable=False),
        sa.Column('visibility', sa.String(length=16), nullable=False),
        sa.Column('group_ids', postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        *_stamps(),
    )
    op.create_index('ix_knowledge_bases_owner_id', 'knowledge_bases', ['owner_id'])
    op.create_table(
        'knowledge_files',
        sa.Column('id', sa.String(length=32), primary_key=True),
        sa.Column('base_id', sa.String(length=32), sa.ForeignKey('knowledge_bases.id', ondelete='CASCADE'), nullable=False),
        sa.Column('file_id', sa.String(length=32), sa.ForeignKey('files.id', ondelete='CASCADE'), nullable=False),
        sa.Column('filename', sa.String(length=512), nullable=False),
        sa.Column('status', sa.String(length=16), nullable=False),
        sa.Column('error', sa.Text(), nullable=False),
        sa.Column('chunks', sa.Integer(), nullable=False),
        *_stamps(),
        sa.UniqueConstraint('base_id', 'file_id'),
    )
    op.create_index('ix_knowledge_files_base_id', 'knowledge_files', ['base_id'])
    op.create_table(
        'knowledge_chunks',
        sa.Column('id', sa.String(length=32), primary_key=True),
        sa.Column('base_id', sa.String(length=32), sa.ForeignKey('knowledge_bases.id', ondelete='CASCADE'), nullable=False),
        sa.Column('knowledge_file_id', sa.String(length=32), sa.ForeignKey('knowledge_files.id', ondelete='CASCADE'), nullable=False),
        sa.Column('seq', sa.Integer(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('embedding_model', sa.String(length=255), nullable=False),
        sa.Column('embedding', pgvector.sqlalchemy.Vector(), nullable=True),
    )
    op.create_index('ix_knowledge_chunks_base_id', 'knowledge_chunks', ['base_id'])
    op.create_index('ix_knowledge_chunks_knowledge_file_id', 'knowledge_chunks', ['knowledge_file_id'])
    op.execute("CREATE INDEX ix_knowledge_chunks_fts ON knowledge_chunks USING gin (to_tsvector('simple', text))")


def downgrade() -> None:
    op.drop_table('knowledge_chunks')
    op.drop_table('knowledge_files')
    op.drop_table('knowledge_bases')
