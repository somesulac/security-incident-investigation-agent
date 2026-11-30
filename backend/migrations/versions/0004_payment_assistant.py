"""Durable SIIA conversation scoped to one immutable payment review."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB

revision = '0004'
down_revision = '0003'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('payment_chat_turns',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('review_id', sa.String(36), sa.ForeignKey('payment_reviews.id'), nullable=False),
        sa.Column('sequence', sa.Integer, nullable=False),
        sa.Column('idempotency_key', sa.String(200), nullable=False),
        sa.Column('user_message', sa.Text, nullable=False),
        sa.Column('focus', sa.String(20)),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('provider', sa.String(30), nullable=False),
        sa.Column('model', sa.String(100), nullable=False),
        sa.Column('context', JSONB), sa.Column('reply', JSONB), sa.Column('error', JSONB),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('review_id', 'sequence'), sa.UniqueConstraint('review_id', 'idempotency_key'),
        sa.CheckConstraint("status IN ('QUEUED','RUNNING','COMPLETED','FAILED')"))
    op.create_index('ix_payment_chat_turns_review_id', 'payment_chat_turns', ['review_id'])
    op.create_index('one_active_payment_chat', 'payment_chat_turns', ['review_id'], unique=True,
                    postgresql_where=sa.text("status IN ('QUEUED','RUNNING')"))


def downgrade():
    op.drop_table('payment_chat_turns')
