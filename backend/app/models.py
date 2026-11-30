from datetime import datetime
from sqlalchemy import String, Text, Integer, BigInteger, LargeBinary, DateTime, ForeignKey, JSON, Index, UniqueConstraint, CheckConstraint, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base, now, uid

J = JSON().with_variant(JSONB, 'postgresql')


class PaymentReview(Base):
    __tablename__ = 'payment_reviews'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    title: Mapped[str] = mapped_column(String(200))
    idempotency_key: Mapped[str] = mapped_column(String(200), unique=True)
    fingerprint: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(J)
    manifest: Mapped[list] = mapped_column(J)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class PaymentSource(Base):
    __tablename__ = 'payment_sources'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    review_id: Mapped[str] = mapped_column(ForeignKey('payment_reviews.id'), index=True)
    role: Mapped[str] = mapped_column(String(40))
    filename: Mapped[str] = mapped_column(String(255))
    content: Mapped[bytes] = mapped_column(LargeBinary)
    __table_args__ = (UniqueConstraint('review_id', 'role'),)


class PaymentChatTurn(Base):
    __tablename__ = 'payment_chat_turns'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    review_id: Mapped[str] = mapped_column(ForeignKey('payment_reviews.id'), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str] = mapped_column(String(200))
    user_message: Mapped[str] = mapped_column(Text)
    focus: Mapped[str | None] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default='QUEUED')
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(100))
    context: Mapped[dict | None] = mapped_column(J)
    reply: Mapped[dict | None] = mapped_column(J)
    error: Mapped[dict | None] = mapped_column(J)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint('review_id', 'sequence'), UniqueConstraint('review_id', 'idempotency_key'),
        CheckConstraint("status IN ('QUEUED','RUNNING','COMPLETED','FAILED')"),
        Index('one_active_payment_chat', 'review_id', unique=True,
              postgresql_where=text("status IN ('QUEUED','RUNNING')"),
              sqlite_where=text("status IN ('QUEUED','RUNNING')")),
    )


class Incident(Base):
    __tablename__ = 'incidents'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default='OPEN')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (CheckConstraint("status = 'OPEN'"),)


class Evidence(Base):
    __tablename__ = 'evidence'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    incident_id: Mapped[str] = mapped_column(ForeignKey('incidents.id'), index=True)
    filename: Mapped[str] = mapped_column(String(255))
    storage_key: Mapped[str] = mapped_column(String(36), unique=True)
    format: Mapped[str] = mapped_column(String(10))
    sha256: Mapped[str] = mapped_column(String(64))
    size: Mapped[int] = mapped_column(BigInteger)
    status: Mapped[str] = mapped_column(String(20), default='UPLOADED')
    version: Mapped[int] = mapped_column(Integer, default=0)
    parser_version: Mapped[str | None] = mapped_column(String(40))
    parsed_count: Mapped[int] = mapped_column(Integer, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, default=0)
    warnings: Mapped[list] = mapped_column(J, default=list)
    error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    __table_args__ = (CheckConstraint("status IN ('UPLOADED','PROCESSING','READY','PARTIAL','FAILED')"),)


class Event(Base):
    __tablename__ = 'events'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    incident_id: Mapped[str] = mapped_column(ForeignKey('incidents.id'), index=True)
    evidence_id: Mapped[str] = mapped_column(ForeignKey('evidence.id'), index=True)
    version: Mapped[int] = mapped_column(Integer)
    ordinal: Mapped[int] = mapped_column(Integer)
    locator: Mapped[str] = mapped_column(String(80))
    timestamp: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), index=True)
    timestamp_text: Mapped[str | None] = mapped_column(Text)
    account: Mapped[str | None] = mapped_column(String(500), index=True)
    source_ip: Mapped[str | None] = mapped_column(String(100))
    destination_ip: Mapped[str | None] = mapped_column(String(100))
    system: Mapped[str | None] = mapped_column(String(500))
    action: Mapped[str | None] = mapped_column(String(500), index=True)
    resource: Mapped[str | None] = mapped_column(Text)
    outcome: Mapped[str | None] = mapped_column(String(500))
    bytes: Mapped[int | None] = mapped_column(BigInteger)
    record_count: Mapped[int | None] = mapped_column(BigInteger)
    original: Mapped[dict] = mapped_column(J)
    __table_args__ = (UniqueConstraint('evidence_id', 'version', 'locator'),)


class Chunk(Base):
    __tablename__ = 'chunks'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    incident_id: Mapped[str] = mapped_column(ForeignKey('incidents.id'), index=True)
    evidence_id: Mapped[str] = mapped_column(ForeignKey('evidence.id'), index=True)
    event_id: Mapped[str] = mapped_column(ForeignKey('events.id'), unique=True)
    version: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    __table_args__ = (Index('chunks_fts', text("to_tsvector('simple', content)"), postgresql_using='gin'),)


class Run(Base):
    __tablename__ = 'runs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    incident_id: Mapped[str] = mapped_column(ForeignKey('incidents.id'), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str | None] = mapped_column(String(200))
    request_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(20), default='QUEUED')
    stage: Mapped[str] = mapped_column(String(30), default='EVIDENCE_PROCESSING')
    evidence_snapshot: Mapped[list] = mapped_column(J)
    answer_ids: Mapped[list] = mapped_column(J)
    warnings: Mapped[list] = mapped_column(J, default=list)
    manifest: Mapped[dict | None] = mapped_column(J)
    result: Mapped[dict | None] = mapped_column(J)
    error: Mapped[dict | None] = mapped_column(J)
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(40), default='investigation-v1')
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint('incident_id', 'sequence'), UniqueConstraint('incident_id', 'idempotency_key'),
        CheckConstraint("status IN ('QUEUED','RUNNING','COMPLETED','FAILED')"),
        Index('one_active_run', 'incident_id', unique=True,
              postgresql_where=text("status IN ('QUEUED','RUNNING')"),
              sqlite_where=text("status IN ('QUEUED','RUNNING')")),
    )


class Job(Base):
    __tablename__ = 'jobs'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    kind: Mapped[str] = mapped_column(String(20))
    target_id: Mapped[str] = mapped_column(String(36))
    status: Mapped[str] = mapped_column(String(20), default='QUEUED', index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    available_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now, index=True)
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    token: Mapped[str | None] = mapped_column(String(36))
    error: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (UniqueConstraint('kind', 'target_id'),)


class Finding(Base):
    __tablename__ = 'findings'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    run_id: Mapped[str] = mapped_column(ForeignKey('runs.id'), index=True)
    content: Mapped[dict] = mapped_column(J)


class Citation(Base):
    __tablename__ = 'citations'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    finding_id: Mapped[str] = mapped_column(ForeignKey('findings.id'), index=True)
    content: Mapped[dict] = mapped_column(J)


class Question(Base):
    __tablename__ = 'questions'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    incident_id: Mapped[str] = mapped_column(ForeignKey('incidents.id'), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey('runs.id'), index=True)
    text: Mapped[str] = mapped_column(Text)
    options: Mapped[list] = mapped_column(J)


class Answer(Base):
    __tablename__ = 'answers'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    incident_id: Mapped[str] = mapped_column(ForeignKey('incidents.id'), index=True)
    question_id: Mapped[str] = mapped_column(ForeignKey('questions.id'), index=True)
    option: Mapped[str] = mapped_column(String(100))
    explanation: Mapped[str | None] = mapped_column(Text)
    analyst_label: Mapped[str] = mapped_column(String(200))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class ChatTurn(Base):
    __tablename__ = 'chat_turns'
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=uid)
    incident_id: Mapped[str] = mapped_column(ForeignKey('incidents.id'), index=True)
    run_id: Mapped[str] = mapped_column(ForeignKey('runs.id'), index=True)
    sequence: Mapped[int] = mapped_column(Integer)
    idempotency_key: Mapped[str] = mapped_column(String(200))
    user_message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(20), default='QUEUED')
    provider: Mapped[str] = mapped_column(String(30))
    model: Mapped[str] = mapped_column(String(100))
    prompt_version: Mapped[str] = mapped_column(String(40), default='conversation-v1')
    context: Mapped[dict | None] = mapped_column(J)
    reply: Mapped[dict | None] = mapped_column(J)
    error: Mapped[dict | None] = mapped_column(J)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    __table_args__ = (
        UniqueConstraint('run_id', 'sequence'), UniqueConstraint('run_id', 'idempotency_key'),
        CheckConstraint("status IN ('QUEUED','RUNNING','COMPLETED','FAILED')"),
        Index('one_active_chat_turn', 'run_id', unique=True,
              postgresql_where=text("status IN ('QUEUED','RUNNING')"),
              sqlite_where=text("status IN ('QUEUED','RUNNING')")),
    )
