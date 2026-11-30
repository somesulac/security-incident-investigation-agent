"""Separate immutable payment security reviews and original evidence."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '0003'
down_revision = '0002'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('payment_reviews',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('idempotency_key', sa.String(200), nullable=False, unique=True),
        sa.Column('fingerprint', sa.String(64), nullable=False),
        sa.Column('result', JSONB, nullable=False),
        sa.Column('manifest', JSONB, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    op.create_table('payment_sources',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('review_id', sa.String(36), sa.ForeignKey('payment_reviews.id'), nullable=False),
        sa.Column('role', sa.String(40), nullable=False),
        sa.Column('filename', sa.String(255), nullable=False),
        sa.Column('content', sa.LargeBinary, nullable=False),
        sa.UniqueConstraint('review_id', 'role'))
    op.create_index('ix_payment_sources_review_id', 'payment_sources', ['review_id'])


def downgrade():
    op.drop_table('payment_sources')
    op.drop_table('payment_reviews')
