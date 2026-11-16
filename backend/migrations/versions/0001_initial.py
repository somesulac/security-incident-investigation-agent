"""Initial immutable POC schema."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql as pg

revision = '0001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    # Frozen schema below; deliberately independent of live application metadata.
    op.create_table('incidents', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('title', sa.String(200), nullable=False), sa.Column('description', sa.Text, nullable=False),
        sa.Column('status', sa.String(20), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status = 'OPEN'"))
    op.create_table('evidence', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('incident_id', sa.String(36), sa.ForeignKey('incidents.id'), nullable=False),
        sa.Column('filename', sa.String(255), nullable=False), sa.Column('storage_key', sa.String(36), nullable=False, unique=True),
        sa.Column('format', sa.String(10), nullable=False), sa.Column('sha256', sa.String(64), nullable=False),
        sa.Column('size', sa.BigInteger, nullable=False), sa.Column('status', sa.String(20), nullable=False),
        sa.Column('version', sa.Integer, nullable=False), sa.Column('parser_version', sa.String(40)),
        sa.Column('parsed_count', sa.Integer, nullable=False), sa.Column('rejected_count', sa.Integer, nullable=False),
        sa.Column('warnings', pg.JSONB, nullable=False), sa.Column('error', sa.Text),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("status IN ('UPLOADED','PROCESSING','READY','PARTIAL','FAILED')"))
    op.create_table('events', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('incident_id', sa.String(36), sa.ForeignKey('incidents.id'), nullable=False),
        sa.Column('evidence_id', sa.String(36), sa.ForeignKey('evidence.id'), nullable=False),
        sa.Column('version', sa.Integer, nullable=False), sa.Column('ordinal', sa.Integer, nullable=False),
        sa.Column('locator', sa.String(80), nullable=False), sa.Column('timestamp', sa.DateTime(timezone=True)),
        sa.Column('timestamp_text', sa.Text), sa.Column('account', sa.String(500)), sa.Column('source_ip', sa.String(100)),
        sa.Column('destination_ip', sa.String(100)), sa.Column('system', sa.String(500)), sa.Column('action', sa.String(500)),
        sa.Column('resource', sa.Text), sa.Column('outcome', sa.String(500)), sa.Column('bytes', sa.BigInteger),
        sa.Column('record_count', sa.BigInteger), sa.Column('original', pg.JSONB, nullable=False),
        sa.UniqueConstraint('evidence_id', 'version', 'locator'))
    op.create_table('chunks', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('incident_id', sa.String(36), sa.ForeignKey('incidents.id'), nullable=False),
        sa.Column('evidence_id', sa.String(36), sa.ForeignKey('evidence.id'), nullable=False),
        sa.Column('event_id', sa.String(36), sa.ForeignKey('events.id'), nullable=False, unique=True),
        sa.Column('version', sa.Integer, nullable=False), sa.Column('content', sa.Text, nullable=False))
    op.create_table('runs', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('incident_id', sa.String(36), sa.ForeignKey('incidents.id'), nullable=False),
        sa.Column('sequence', sa.Integer, nullable=False), sa.Column('idempotency_key', sa.String(200)),
        sa.Column('request_hash', sa.String(64), nullable=False), sa.Column('status', sa.String(20), nullable=False),
        sa.Column('stage', sa.String(30), nullable=False), sa.Column('evidence_snapshot', pg.JSONB, nullable=False),
        sa.Column('answer_ids', pg.JSONB, nullable=False), sa.Column('warnings', pg.JSONB, nullable=False),
        sa.Column('manifest', pg.JSONB), sa.Column('result', pg.JSONB), sa.Column('error', pg.JSONB),
        sa.Column('provider', sa.String(30), nullable=False), sa.Column('model', sa.String(100), nullable=False),
        sa.Column('prompt_version', sa.String(40), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('started_at', sa.DateTime(timezone=True)), sa.Column('completed_at', sa.DateTime(timezone=True)),
        sa.UniqueConstraint('incident_id', 'sequence'), sa.UniqueConstraint('incident_id', 'idempotency_key'),
        sa.CheckConstraint("status IN ('QUEUED','RUNNING','COMPLETED','FAILED')"))
    op.create_index('one_active_run', 'runs', ['incident_id'], unique=True,
                    postgresql_where=sa.text("status IN ('QUEUED','RUNNING')"))
    op.create_table('jobs', sa.Column('id', sa.String(36), primary_key=True), sa.Column('kind', sa.String(20), nullable=False),
        sa.Column('target_id', sa.String(36), nullable=False), sa.Column('status', sa.String(20), nullable=False),
        sa.Column('attempts', sa.Integer, nullable=False), sa.Column('available_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('lease_until', sa.DateTime(timezone=True)), sa.Column('token', sa.String(36)), sa.Column('error', sa.Text),
        sa.UniqueConstraint('kind', 'target_id'))
    op.create_table('findings', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('run_id', sa.String(36), sa.ForeignKey('runs.id'), nullable=False), sa.Column('content', pg.JSONB, nullable=False))
    op.create_table('citations', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('finding_id', sa.String(36), sa.ForeignKey('findings.id'), nullable=False), sa.Column('content', pg.JSONB, nullable=False))
    op.create_table('questions', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('incident_id', sa.String(36), sa.ForeignKey('incidents.id'), nullable=False),
        sa.Column('run_id', sa.String(36), sa.ForeignKey('runs.id'), nullable=False),
        sa.Column('text', sa.Text, nullable=False), sa.Column('options', pg.JSONB, nullable=False))
    op.create_table('answers', sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('incident_id', sa.String(36), sa.ForeignKey('incidents.id'), nullable=False),
        sa.Column('question_id', sa.String(36), sa.ForeignKey('questions.id'), nullable=False),
        sa.Column('option', sa.String(100), nullable=False), sa.Column('explanation', sa.Text),
        sa.Column('analyst_label', sa.String(200), nullable=False), sa.Column('created_at', sa.DateTime(timezone=True), nullable=False))
    for table, cols in {'evidence': ['incident_id'], 'events': ['incident_id', 'evidence_id', 'timestamp', 'account', 'action'],
        'chunks': ['incident_id', 'evidence_id'], 'runs': ['incident_id'], 'jobs': ['status', 'available_at'],
        'findings': ['run_id'], 'citations': ['finding_id'], 'questions': ['incident_id', 'run_id'],
        'answers': ['incident_id', 'question_id']}.items():
        for col in cols:
            op.create_index(f'ix_{table}_{col}', table, [col])
    op.execute("CREATE INDEX chunks_fts ON chunks USING gin (to_tsvector('simple', content))")


def downgrade():
    for table in ('answers', 'questions', 'citations', 'findings', 'jobs', 'runs', 'chunks', 'events', 'evidence', 'incidents'):
        op.drop_table(table)
