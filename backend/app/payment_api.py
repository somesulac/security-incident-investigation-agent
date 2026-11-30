"""Immutable payment reviews, isolated from customer DB investigation records."""
import hashlib
from uuid import UUID
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.datastructures import UploadFile
from .db import get_session, uid
from .models import PaymentReview, PaymentSource, PaymentChatTurn, Job
from .schemas import PaymentChatInput
from .config import settings
from .provider import check_configuration
from .assistant_control import assistant_enabled
from .payment_checks import ROLES, WORKFLOWS, evaluate, masked, parse_rows

router = APIRouter(prefix='/payment-reviews', tags=['Payment security'])


def output(review, detail=False):
    result = {'id': review.id, 'title': review.title, 'created_at': review.created_at,
              'workflow': review.result['workflow'], 'summary': review.result['summary'],
              'payment_count': review.result['payment_count']}
    if detail:
        result['result'] = review.result
        result['sources'] = review.manifest
    return result


@router.post('', status_code=201)
async def create(request: Request, session: Session = Depends(get_session)):
    async with request.form(max_files=11, max_fields=4) as form:
        if len(form.getlist('title')) > 1 or len(form.getlist('workflow')) > 1:
            raise HTTPException(422, 'Duplicate form fields')
        title, workflow = form.get('title', 'Payment security review'), form.get('workflow', 'all')
        key = request.headers.get('Idempotency-Key', '')
        if not isinstance(title, str) or not 1 <= len(title.strip()) <= 200 or not isinstance(workflow, str) or workflow not in WORKFLOWS:
            raise HTTPException(422, 'Supply a title (1–200 characters) and valid workflow')
        if not 1 <= len(key) <= 200:
            raise HTTPException(422, 'Supply an Idempotency-Key header (1–200 characters)')
        data, uploads, total = {}, [], 0
        digest = hashlib.sha256((title.strip() + '\0' + workflow).encode())
        for role in sorted(form.keys()):
            if role in ('title', 'workflow'):
                continue
            if role not in ROLES or len(form.getlist(role)) != 1 or not isinstance(form[role], UploadFile):
                raise HTTPException(422, 'Supply one file per supported evidence role')
            file = form[role]
            raw = await file.read(1_048_577)
            total += len(raw)
            if len(raw) > 1_048_576 or total > 4_194_304:
                raise HTTPException(413, 'Limit: 1 MiB per file and 4 MiB combined')
            name = (file.filename or '').replace('\\', '/').rsplit('/', 1)[-1]
            if not name or len(name) > 255:
                raise HTTPException(422, 'Supply a filename of at most 255 characters')
            try:
                data[role] = parse_rows(raw, name, role)
            except ValueError as exc:
                raise HTTPException(422, f'{role}: {exc}') from exc
            digest.update(role.encode() + b'\0' + name.encode() + b'\0' + raw)
            uploads.append((role, name, raw))
        if 'payments' not in data:
            raise HTTPException(422, 'A payments file is required')
        if sum(len(rows) for rows in data.values()) > 5000:
            raise HTTPException(422, 'Limit: 5,000 records across the entire review')
        fingerprint = digest.hexdigest()
        existing = session.scalar(select(PaymentReview).where(PaymentReview.idempotency_key == key))
        if existing:
            if existing.fingerprint != fingerprint:
                raise HTTPException(409, 'This request key already belongs to different evidence')
            return output(existing, True)
        try:
            result = evaluate(data, workflow)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        manifest = [{'role': role, 'filename': name, 'sha256': hashlib.sha256(raw).hexdigest(),
                     'size': len(raw), 'records': len(data[role])} for role, name, raw in uploads]
        review = PaymentReview(id=uid(), title=title.strip(), idempotency_key=key,
                               fingerprint=fingerprint, result=result, manifest=manifest)
        session.add(review)
        try:
            session.flush()
            for role, name, raw in uploads:
                session.add(PaymentSource(review_id=review.id, role=role, filename=name, content=raw))
            session.commit()
        except IntegrityError:
            session.rollback()
            existing = session.scalar(select(PaymentReview).where(PaymentReview.idempotency_key == key))
            if not existing or existing.fingerprint != fingerprint:
                raise HTTPException(409, 'Concurrent review conflict; retry with the same request key')
            return output(existing, True)
        return output(review, True)


@router.get('')
def directory(offset: int = Query(0, ge=0), limit: int = Query(12, ge=1, le=100), session: Session = Depends(get_session)):
    rows = session.scalars(select(PaymentReview).order_by(PaymentReview.created_at.desc(), PaymentReview.id.desc())
                           .offset(offset).limit(limit + 1)).all()
    return {'items': [output(r) for r in rows[:limit]], 'next_offset': offset + limit if len(rows) > limit else None}


@router.get('/{review_id}')
def review(review_id: UUID, session: Session = Depends(get_session)):
    row = session.get(PaymentReview, str(review_id))
    if not row:
        raise HTTPException(404, 'Payment review not found')
    return output(row, True)


@router.get('/{review_id}/sources/{role}/rows/{row_number}')
def source_row(review_id: UUID, role: str, row_number: int, session: Session = Depends(get_session)):
    source = session.scalar(select(PaymentSource).where(PaymentSource.review_id == str(review_id), PaymentSource.role == role))
    if not source or row_number < 1:
        raise HTTPException(404, 'Source row not found')
    rows = parse_rows(source.content, source.filename, source.role)
    if row_number > len(rows):
        raise HTTPException(404, 'Source row not found')
    # Never return peer identities/history, or arbitrary extra columns from uploads.
    values = safe_source_values(role, rows[row_number - 1])
    return {'filename': source.filename, 'role': role, 'row': row_number, 'values': values}


def safe_source_values(role, row):
    allowed = ROLES[role] | ({'authority_id', 'country', 'taxpayer_id', 'tax_period', 'assessment_ref', 'payment_route', 'scheduled_date'} if role == 'payments' else set())
    allowed |= {'tax_register': {'authorized_amount'}, 'bank_file': {'batch_id'}}.get(role, set())
    values = {k: v for k, v in row.items() if k in allowed}
    if role == 'beneficiary_history':
        values.pop('client_ref', None)
    for key in ('account', 'payer_account', 'taxpayer_id'):
        if key in values:
            values[key] = masked(values[key])
    return values


def chat_output(turn):
    fields = ('id', 'review_id', 'sequence', 'user_message', 'focus', 'status', 'provider', 'model', 'reply', 'error', 'created_at', 'completed_at')
    return {key: getattr(turn, key) for key in fields}


@router.get('/{review_id}/chat')
def payment_chat_history(review_id: UUID, session: Session = Depends(get_session)):
    if not session.get(PaymentReview, str(review_id)):
        raise HTTPException(404, 'Payment review not found')
    turns = session.scalars(select(PaymentChatTurn).where(PaymentChatTurn.review_id == str(review_id)).order_by(PaymentChatTurn.sequence)).all()
    configured = True
    try:
        check_configuration()
    except ValueError:
        configured = False
    cfg = settings()
    return {'items': [chat_output(t) for t in turns], 'assistant_enabled': assistant_enabled(),
            'configured': configured, 'turn_limit': 30, 'provider': cfg.provider,
            'model': cfg.openai_model if cfg.provider == 'openai' else 'deterministic-test'}


@router.post('/{review_id}/chat', status_code=202)
def payment_chat_send(review_id: UUID, body: PaymentChatInput, request: Request, session: Session = Depends(get_session)):
    saved = session.scalar(select(PaymentReview).where(PaymentReview.id == str(review_id)).with_for_update())
    if not saved:
        raise HTTPException(404, 'Payment review not found')
    key = request.headers.get('Idempotency-Key', '')
    if not 1 <= len(key) <= 200:
        raise HTTPException(422, 'Supply an Idempotency-Key header (1-200 characters)')
    if body.focus is not None and body.focus not in saved.result['checks']:
        raise HTTPException(422, 'Select a check included in this payment review')
    existing = session.scalar(select(PaymentChatTurn).where(PaymentChatTurn.review_id == saved.id, PaymentChatTurn.idempotency_key == key))
    if existing:
        if existing.user_message != body.message or existing.focus != body.focus:
            raise HTTPException(409, 'Request key belongs to a different question or check')
        return chat_output(existing)
    if not assistant_enabled():
        raise HTTPException(409, 'SIIA is paused. Payment checks and saved results remain available.')
    try:
        check_configuration()
    except ValueError as exc:
        raise HTTPException(503, 'Configure the AI provider to use SIIA.') from exc
    turns = session.scalars(select(PaymentChatTurn).where(PaymentChatTurn.review_id == saved.id)).all()
    if any(t.status in ('QUEUED', 'RUNNING') for t in turns):
        raise HTTPException(409, 'Wait for the current reply before sending another question')
    if len(turns) >= 30:
        raise HTTPException(409, 'This review has reached its 30-question limit')
    cfg = settings()
    turn = PaymentChatTurn(id=uid(), review_id=saved.id, sequence=len(turns) + 1, idempotency_key=key,
        user_message=body.message, focus=body.focus, provider=cfg.provider,
        model=cfg.openai_model if cfg.provider == 'openai' else 'deterministic-test')
    session.add(turn)
    session.add(Job(kind='payment_chat', target_id=turn.id))
    session.commit()
    return chat_output(turn)
