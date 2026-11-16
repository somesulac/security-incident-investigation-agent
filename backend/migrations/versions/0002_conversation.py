"""Persistent run-scoped conversation turns, handled by the durable worker."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = '0002'
down_revision = '0001'
branch_labels = None
depends_on = None


def upgrade():
    op.create_table('chat_turns',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('incident_id', sa.String(36), sa.ForeignKey('incidents.id'), nullable=False),
        sa.Column('run_id', sa.String(36), sa.ForeignKey('runs.id'), nullable=False),
        sa.Column('sequence', sa.Integer, nullable=False),
        sa.Column('idempotency_key', sa.String(200), nullable=False),
        sa.Column('user_message', sa.Text, nullable=False),
        sa.Column('status', sa.String(20), nullable=False),
        sa.Column('provider', sa.String(30), nullable=False),
        sa.Column('model', sa.String(100), nullable=False),
        sa.Column('prompt_version', sa.String(40), nullable=False),
        sa.Column('context', pg.JSONB), sa.Column('reply', pg.JSONB), sa.Column('error', pg.JSONB),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('completed_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('run_id', 'sequence'), sa.UniqueConstraint('run_id', 'idempotency_key'),
        sa.CheckConstraint("status IN ('QUEUED','RUNNING','COMPLETED','FAILED')"))
    op.create_index('ix_chat_turns_incident_id', 'chat_turns', ['incident_id'])
    op.create_index('ix_chat_turns_run_id', 'chat_turns', ['run_id'])
    op.create_index('one_active_chat_turn', 'chat_turns', ['run_id'], unique=True,
                    postgresql_where=sa.text("status IN ('QUEUED','RUNNING')"))


def downgrade():
    op.drop_table('chat_turns')
