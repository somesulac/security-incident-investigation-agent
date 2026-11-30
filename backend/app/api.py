import hashlib
import json
from pathlib import Path
from uuid import UUID
from fastapi import FastAPI, Depends, File, UploadFile, Header, Query, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session as DBSession
from sqlalchemy.exc import SQLAlchemyError
from .config import settings
from .db import get_session, uid
from .models import Incident, Evidence, Event, Run, Job, Question, Answer, ChatTurn
from .schemas import IncidentInput, RunInput, AnswerInput, ChatInput, RefineInput, RefineOutput
from .storage import LocalStorage
from .provider import check_configuration, provider
from .limits import UploadBodyLimit
from .assistant_control import assistant_enabled
from starlette.datastructures import UploadFile as StarletteUploadFile

app = FastAPI(title='Security Incident Investigation POC', version='1.0.0')
app.add_middleware(CORSMiddleware, allow_origins=settings().cors_origins.split(','),
                   allow_methods=['GET', 'POST'], allow_headers=['Content-Type', 'Idempotency-Key'])
app.add_middleware(UploadBodyLimit)

from .payment_api import router as payment_router
app.include_router(payment_router)


class APIError(Exception):
    def __init__(self, status, code, message):
        self.status, self.code, self.message = status, code, message


@app.exception_handler(APIError)
async def api_error(request: Request, exc: APIError):
    return JSONResponse(status_code=exc.status, content={'error': {'code': exc.code, 'message': exc.message}})


@app.exception_handler(SQLAlchemyError)
async def database_error(request: Request, exc: SQLAlchemyError):
    return JSONResponse(status_code=503, content={'error': {'code': 'database_unavailable',
                        'message': 'Database operation failed; retry the request'}})


@app.exception_handler(OSError)
async def storage_error(request: Request, exc: OSError):
    return JSONResponse(status_code=503, content={'error': {'code': 'storage_unavailable',
                        'message': 'Evidence storage is unavailable'}})


def get_owned(session, model, key, incident_id=None, lock=False):
    q = select(model).where(model.id == str(key))
    if incident_id is not None:
        q = q.where(model.incident_id == str(incident_id))
    if lock:
        q = q.with_for_update()
    obj = session.scalar(q)
    if obj is None:
        raise APIError(404, 'not_found', 'Resource not found in this incident')
    return obj


def serialize(obj, exclude=()):
    return {col.name: getattr(obj, col.name) for col in obj.__table__.columns if col.name not in exclude}


@app.get('/health/live')
def live():
    return {'status': 'live'}


@app.get('/health/ready')
def ready(session: DBSession = Depends(get_session)):
    checks = {}
    try:
        session.execute(text('SELECT 1 FROM alembic_version'))
        checks['database'] = True
    except Exception:
        checks['database'] = False
    try:
        store = LocalStorage()
        probe = uid()
        store.path(probe).write_bytes(b'')
        store.delete(probe)
        checks['storage'] = True
    except OSError:
        checks['storage'] = False
    try:
        check_configuration()
        checks['provider_configuration'] = True
    except ValueError:
        checks['provider_configuration'] = False
    return JSONResponse(status_code=200 if all(checks.values()) else 503, content={'checks': checks})


@app.get('/assistant/status')
def assistant_status():
    return {'enabled': assistant_enabled()}


@app.post('/alerts/refine')
def refine_alert(body: RefineInput):
    from openai import OpenAIError
    if not assistant_enabled():
        raise APIError(409, 'assistant_paused', 'SIIA is paused. You can still investigate your original alert.')
    try:
        check_configuration()
    except ValueError:
        raise APIError(503, 'provider_not_configured', 'Connect the AI provider to use alert refinement.')
    try:
        output = RefineOutput.model_validate(provider().refine(body.description))
    except (OpenAIError, ValueError):
        raise APIError(502, 'refinement_failed', 'Could not refine the alert. Your original text is unchanged; try again.')
    cfg = settings()
    return output.model_dump() | {'provider': cfg.provider, 'model': cfg.openai_model if cfg.provider == 'openai' else 'deterministic-test'}


@app.post('/incidents', status_code=201)
def create_incident(body: IncidentInput, session: DBSession = Depends(get_session)):
    obj = Incident(title=body.title or 'Evidence review pending', description=body.description)
    session.add(obj)
    session.commit()
    return serialize(obj) | {'latest_run_id': None, 'latest_successful_run_id': None}


@app.get('/incidents/{incident_id}')
def incident(incident_id: UUID, session: DBSession = Depends(get_session)):
    obj = get_owned(session, Incident, incident_id)
    runs = session.scalars(select(Run).where(Run.incident_id == obj.id).order_by(Run.sequence.desc())).all()
    success = next((r for r in runs if r.status == 'COMPLETED'), None)
    return serialize(obj) | {'display_title': success.result['title'] if success else obj.title,
                            'latest_run_id': runs[0].id if runs else None,
                            'latest_successful_run_id': success.id if success else None}


@app.get('/incidents')
def list_incidents(offset: int = Query(0, ge=0), limit: int = Query(12, ge=1, le=100),
                   session: DBSession = Depends(get_session)):
    latest_sequence = select(Run.incident_id, func.max(Run.sequence).label('sequence')).group_by(Run.incident_id).subquery()
    latest = select(Run.incident_id, Run.id.label('run_id'), Run.status.label('run_status'),
                    Run.provider, Run.result['title'].as_string().label('result_title')).join(
        latest_sequence, (Run.incident_id == latest_sequence.c.incident_id) &
        (Run.sequence == latest_sequence.c.sequence)).subquery()
    rows = session.execute(select(Incident, latest.c.run_id, latest.c.run_status,
                                  latest.c.provider, latest.c.result_title).outerjoin(
        latest, Incident.id == latest.c.incident_id).order_by(
        Incident.created_at.desc(), Incident.id.desc()).offset(offset).limit(limit + 1)).all()
    return {'items': [serialize(obj) | {
        'display_title': result_title or (obj.title if obj.title != 'Evidence review pending' else obj.description[:120]),
        'latest_run_id': run_id, 'latest_run_status': status, 'provider': provider_name,
    } for obj, run_id, status, provider_name, result_title in rows[:limit]],
        'next_offset': offset + limit if len(rows) > limit else None}


async def single_file(request: Request):
    form = await request.form()
    files = [(k, v) for k, v in form.multi_items() if isinstance(v, StarletteUploadFile)]
    if len(files) != 1 or files[0][0] != 'file':
        raise APIError(422, 'single_file_required', 'Send exactly one multipart file field named file')


@app.post('/incidents/{incident_id}/evidence', status_code=201, dependencies=[Depends(single_file)])
def upload(incident_id: UUID, file: UploadFile = File(...), session: DBSession = Depends(get_session)):
    # Serialize uploads per incident: count limits remain correct under concurrency.
    obj = get_owned(session, Incident, incident_id, lock=True)
    count = session.scalar(select(func.count()).select_from(Evidence).where(Evidence.incident_id == obj.id))
    if count >= settings().max_files:
        raise APIError(409, 'file_count_limit', 'Incident file limit reached')
    filename = (file.filename or '').replace('\\', '/').split('/')[-1][:255]
    fmt = Path(filename).suffix.lower().lstrip('.')
    if fmt not in ('csv', 'json', 'jsonl', 'txt', 'log'):
        raise APIError(415, 'unsupported_format', 'Use CSV, JSON array, JSONL, TXT, or LOG')
    store, key, size, digest = LocalStorage(), uid(), 0, hashlib.sha256()
    committed = False
    try:
        with store.path(key + '.part').open('xb') as target:
            while chunk := file.file.read(65536):
                size += len(chunk)
                if size > settings().max_file_bytes:
                    raise APIError(413, 'file_too_large', 'Upload exceeds configured byte limit')
                digest.update(chunk)
                target.write(chunk)
            target.flush()
            import os
            os.fsync(target.fileno())
        if not size:
            raise APIError(422, 'empty_file', 'Evidence file is empty')
        store.publish(key)
        evidence = Evidence(id=uid(), incident_id=obj.id, filename=filename, storage_key=key,
                            format=fmt, sha256=digest.hexdigest(), size=size)
        session.add(evidence)
        session.flush()
        session.add(Job(kind='parse', target_id=evidence.id))
        session.commit()
        committed = True
        return serialize(evidence, ('storage_key',))
    finally:
        store.delete(key + '.part')
        if not committed:
            # A failed/uncertain commit may have succeeded server-side. Orphans are
            # reclaimed by a grace-period reconciler, never eagerly after commit.
            session.rollback()


@app.get('/incidents/{incident_id}/evidence')
def evidence_list(incident_id: UUID, session: DBSession = Depends(get_session)):
    get_owned(session, Incident, incident_id)
    return [serialize(e, ('storage_key',)) for e in session.scalars(select(Evidence).where(
        Evidence.incident_id == str(incident_id)).order_by(Evidence.created_at, Evidence.id)).all()]


@app.get('/incidents/{incident_id}/evidence/{evidence_id}')
def evidence_detail(incident_id: UUID, evidence_id: UUID, session: DBSession = Depends(get_session)):
    return serialize(get_owned(session, Evidence, evidence_id, incident_id), ('storage_key',))


@app.get('/incidents/{incident_id}/evidence/{evidence_id}/preview')
def preview(incident_id: UUID, evidence_id: UUID, offset: int = Query(0, ge=0),
            limit: int = Query(20, ge=1, le=100), version: int | None = Query(None, ge=1),
            locator: str | None = Query(None, max_length=80), session: DBSession = Depends(get_session)):
    e = get_owned(session, Evidence, evidence_id, incident_id)
    q = select(Event).where(Event.incident_id == str(incident_id), Event.evidence_id == e.id,
                            Event.version == (version or e.version))
    if locator:
        q = q.where(Event.locator == locator)
    rows = session.scalars(q.order_by(Event.ordinal).offset(offset).limit(limit + 1)).all()
    items, chars = [], 0
    for event in rows[:limit]:
        content = json.dumps(event.original, ensure_ascii=False)
        if chars + min(len(content), 8000) > 64000:
            break
        chars += min(len(content), 8000)
        items.append({'event_id': event.id, 'locator': event.locator, 'content': content[:8000],
                      'truncated': len(content) > 8000, 'version': event.version})
    return {'items': items, 'next_offset': offset + len(items) if len(rows) > len(items) else None,
            'status': e.status, 'warnings': e.warnings}


@app.post('/incidents/{incident_id}/investigations', status_code=202)
def investigate(incident_id: UUID, body: RunInput = RunInput(),
                idempotency_key: str | None = Header(None, min_length=1, max_length=200),
                session: DBSession = Depends(get_session)):
    obj = get_owned(session, Incident, incident_id, lock=True)
    canonical = {k: sorted(set(v)) if v is not None else None for k, v in body.model_dump().items()}
    fingerprint = hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()
    if idempotency_key:
        previous = session.scalar(select(Run).where(Run.incident_id == obj.id, Run.idempotency_key == idempotency_key))
        if previous:
            if previous.request_hash != fingerprint:
                raise APIError(409, 'idempotency_conflict', 'Key was used for a different request')
            return serialize(previous)
    try:
        check_configuration()
    except ValueError as exc:
        raise APIError(503, 'provider_unconfigured', str(exc))
    if session.scalar(select(Run.id).where(Run.incident_id == obj.id, Run.status.in_(['QUEUED', 'RUNNING']))):
        raise APIError(409, 'run_active', 'An investigation is already active')
    evidence = session.scalars(select(Evidence).where(Evidence.incident_id == obj.id)).all()
    answers = session.scalars(select(Answer).where(Answer.incident_id == obj.id)).all()
    if body.evidence_ids is not None:
        if not set(body.evidence_ids) <= {e.id for e in evidence}:
            raise APIError(404, 'evidence_not_found', 'Evidence does not belong to this incident')
        evidence = [e for e in evidence if e.id in body.evidence_ids]
    if body.answer_ids is not None:
        if not set(body.answer_ids) <= {a.id for a in answers}:
            raise APIError(404, 'answer_not_found', 'Answer does not belong to this incident')
        answers = [a for a in answers if a.id in body.answer_ids]
    if not evidence or all(e.status == 'FAILED' for e in evidence):
        raise APIError(422, 'no_evidence', 'Supply at least one usable or pending evidence file')
    sequence = (session.scalar(select(func.max(Run.sequence)).where(Run.incident_id == obj.id)) or 0) + 1
    run = Run(id=uid(), incident_id=obj.id, sequence=sequence, idempotency_key=idempotency_key,
              prompt_version='investigation-v2-grounded',
              request_hash=fingerprint, evidence_snapshot=[
                  {'id': e.id, 'version': e.version if e.status in ('READY', 'PARTIAL') else None}
                  for e in evidence],
              answer_ids=sorted(a.id for a in answers), provider=settings().provider,
              model=settings().openai_model if settings().provider == 'openai' else 'deterministic-test-v1')
    session.add(run)
    session.flush()
    session.add(Job(kind='investigate', target_id=run.id))
    session.commit()
    return serialize(run)


@app.get('/incidents/{incident_id}/investigations')
def run_list(incident_id: UUID, session: DBSession = Depends(get_session)):
    get_owned(session, Incident, incident_id)
    return [serialize(r, ('manifest', 'result')) for r in session.scalars(select(Run).where(
        Run.incident_id == str(incident_id)).order_by(Run.sequence.desc())).all()]


@app.get('/incidents/{incident_id}/investigations/{run_id}')
def run_detail(incident_id: UUID, run_id: UUID, session: DBSession = Depends(get_session)):
    return serialize(get_owned(session, Run, run_id, incident_id))


@app.post('/incidents/{incident_id}/questions/{question_id}/answers', status_code=201)
def answer(incident_id: UUID, question_id: UUID, body: AnswerInput, session: DBSession = Depends(get_session)):
    q = get_owned(session, Question, question_id, incident_id)
    if body.option not in q.options:
        raise APIError(422, 'invalid_option', 'Select one of the question options')
    obj = Answer(incident_id=str(incident_id), question_id=q.id, **body.model_dump())
    session.add(obj)
    session.commit()
    return serialize(obj)


@app.get('/incidents/{incident_id}/investigations/{run_id}/chat')
def chat_history(incident_id: UUID, run_id: UUID, after: int = Query(0, ge=0),
                 limit: int = Query(100, ge=1, le=100), session: DBSession = Depends(get_session)):
    run = get_owned(session, Run, run_id, incident_id)
    enabled = assistant_enabled()
    turns = session.scalars(select(ChatTurn).where(ChatTurn.incident_id == str(incident_id),
        ChatTurn.run_id == run.id, ChatTurn.sequence > after).order_by(ChatTurn.sequence).limit(limit + 1)).all()
    configured = True
    try:
        check_configuration()
    except ValueError:
        configured = False
    return {'items': [serialize(t, ('context', 'idempotency_key')) for t in turns[:limit]],
            'next_after': turns[limit - 1].sequence if len(turns) > limit else None,
            'provider': settings().provider,
            'model': settings().openai_model if settings().provider == 'openai' else 'deterministic-test-v1',
            'assistant_enabled': enabled,
            'configured': configured, 'can_chat': run.status == 'COMPLETED' and enabled, 'turn_limit': 100}


@app.post('/incidents/{incident_id}/investigations/{run_id}/chat', status_code=202)
def chat_send(incident_id: UUID, run_id: UUID, body: ChatInput,
              idempotency_key: str = Header(..., min_length=1, max_length=200),
              session: DBSession = Depends(get_session)):
    run = get_owned(session, Run, run_id, incident_id, lock=True)
    previous = session.scalar(select(ChatTurn).where(ChatTurn.run_id == run.id,
                                                   ChatTurn.idempotency_key == idempotency_key))
    if previous:
        if previous.user_message != body.message:
            raise APIError(409, 'idempotency_conflict', 'Key was used for a different message')
        return serialize(previous, ('context', 'idempotency_key'))
    if not assistant_enabled():
        raise APIError(409, 'assistant_paused', 'SIIA conversations are paused. Saved messages are still available.')
    if run.status != 'COMPLETED' or not run.manifest:
        raise APIError(409, 'run_not_completed', 'Complete an investigation before starting its conversation')
    try:
        check_configuration()
    except ValueError as exc:
        raise APIError(503, 'provider_unconfigured', str(exc))
    if session.scalar(select(ChatTurn.id).where(ChatTurn.run_id == run.id,
                                               ChatTurn.status.in_(['QUEUED', 'RUNNING']))):
        raise APIError(409, 'chat_active', 'Wait for the current reply before sending another message')
    count = session.scalar(select(func.count()).select_from(ChatTurn).where(ChatTurn.run_id == run.id))
    if count >= 100:
        raise APIError(409, 'chat_limit', 'This run reached its 100-message conversation limit')
    turn = ChatTurn(id=uid(), incident_id=run.incident_id, run_id=run.id, sequence=count + 1,
                    idempotency_key=idempotency_key, user_message=body.message,
                    provider=settings().provider,
                    model=settings().openai_model if settings().provider == 'openai' else 'deterministic-test-v1')
    session.add(turn)
    session.flush()
    session.add(Job(kind='chat', target_id=turn.id))
    session.commit()
    return serialize(turn, ('context', 'idempotency_key'))
