"""Durable PostgreSQL queue. All publications fence on the current lease token."""
import hashlib
import json
import logging
import threading
import time
from datetime import timedelta, timezone
from sqlalchemy import select, or_, and_, update, case
from .config import settings
from .db import Session, now, uid
from .models import Job, Run, Evidence, Event, Chunk, Finding, Citation, Question, ChatTurn
from .parsing import parse, VERSION
from .storage import LocalStorage
from .retrieval import SQLRetriever
from .provider import provider, validate_report, grounding_repair_message
from .grounding import GroundingError, verified_summary

log = logging.getLogger(__name__)


class LostLease(Exception):
    pass


def utc(value):
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def fence(session, job_id, token):
    job = session.scalar(select(Job).where(Job.id == job_id).with_for_update())
    if not job or job.status != 'RUNNING' or job.token != token or utc(job.lease_until) <= now():
        raise LostLease()
    return job


def fail_target(session, job, code, message=None):
    if job.kind == 'parse':
        e = session.get(Evidence, job.target_id)
        if e and e.status not in ('READY', 'PARTIAL'):
            e.status, e.error = 'FAILED', message or code
    elif job.kind in ('chat', 'payment_chat'):
        from .models import PaymentChatTurn
        turn = session.get(PaymentChatTurn if job.kind == 'payment_chat' else ChatTurn, job.target_id)
        if turn and turn.status != 'COMPLETED':
            turn.status, turn.error, turn.completed_at = 'FAILED', {'code': code, 'message': message or code}, now()
    else:
        run = session.get(Run, job.target_id)
        if run and run.status != 'COMPLETED':
            run.status, run.error, run.completed_at = 'FAILED', {'code': code, 'message': message or code}, now()


def safe_failure(exc):
    if type(exc).__name__ in ('AuthenticationError', 'PermissionDeniedError'):
        return 'provider_authentication_failed', 'The AI provider rejected the configured credentials or model access. Update the backend AI configuration, then send your question again. Saved checks are unchanged.'
    if isinstance(exc, GroundingError):
        return 'unsupported_model_claim', 'The response contained claims that could not be verified against the cited evidence. No new findings were published; rerun or add the missing evidence.'
    known = {
        'no_usable_evidence': 'No included evidence became usable before the evidence wait timeout.',
        'no_usable_events': 'The included evidence has no usable normalized events.',
        'run_runtime_limit': 'The investigation exceeded the configured runtime limit.',
        'evidence_checksum_mismatch': 'Stored evidence failed its checksum check.',
        'provider_configuration_changed_since_acceptance': 'Provider/model configuration changed after this run was accepted.',
        'record limit exceeded': 'The evidence exceeds the configured record limit.',
        'JSON must be an array of event objects': 'JSON evidence must be an array of event objects.',
        'CSV requires distinct column headers': 'CSV evidence requires distinct column headers.',
    }
    raw = str(exc)
    if raw in known:
        return raw.replace(' ', '_'), known[raw]
    if raw.startswith('non_sample_context_exceeds_budget'):
        return 'context_budget_exceeded', 'Narrow run inputs or increase the configured model context budget.'
    if isinstance(exc, UnicodeError):
        return 'invalid_utf8', 'Evidence must contain valid UTF-8 text.'
    if isinstance(exc, ValueError):
        return 'invalid_processing_output', 'Evidence parsing, model schema, or citation validation failed.'
    return type(exc).__name__, 'Processing failed; inspect configuration/dependency availability and retry.'


def claim():
    with Session.begin() as session:
        q = select(Job).where(or_(and_(Job.status == 'QUEUED', Job.available_at <= now()),
                                  and_(Job.status == 'RUNNING', Job.lease_until < now())))
        # Parse jobs first so accepted runs do not starve their evidence.
        job = session.scalar(q.order_by(case((Job.kind == 'parse', 0), else_=1), Job.available_at, Job.id)
                             .with_for_update(skip_locked=True).limit(1))
        if not job:
            return None
        if job.attempts >= settings().max_job_attempts:
            job.status = 'FAILED'
            fail_target(session, job, 'retry_limit_exceeded')
            return None
        job.status, job.token = 'RUNNING', uid()
        job.attempts += 1
        job.lease_until = now() + timedelta(seconds=settings().lease_seconds)
        return job.id, job.token, job.kind, job.target_id


def heartbeat(job_id, token, stop):
    while not stop.wait(settings().lease_seconds / 3):
        try:
            with Session.begin() as session:
                changed = session.execute(update(Job).where(Job.id == job_id, Job.token == token,
                    Job.status == 'RUNNING', Job.lease_until > now()).values(
                        lease_until=now() + timedelta(seconds=settings().lease_seconds)))
                if not changed.rowcount:
                    return
        except Exception:
            return  # Expiration and publication fencing handle a lost connection.


def process_evidence(job_id, token, target):
    with Session.begin() as session:
        fence(session, job_id, token)
        evidence = session.get(Evidence, target)
        if evidence.status in ('READY', 'PARTIAL', 'FAILED'):
            session.get(Job, job_id).status = 'DONE'
            return
        evidence.status = 'PROCESSING'
        key, fmt, checksum = evidence.storage_key, evidence.format, evidence.sha256
    data = LocalStorage().read(key)
    if hashlib.sha256(data).hexdigest() != checksum:
        raise ValueError('evidence_checksum_mismatch')
    rows, rejected, warnings = parse(data, fmt, settings().max_records, settings().default_timezone)
    with Session.begin() as session:
        job = fence(session, job_id, token)
        e = session.get(Evidence, target)
        version = e.version + 1
        for row in rows:
            event = Event(id=uid(), incident_id=e.incident_id, evidence_id=e.id, version=version, **row)
            session.add(event)
            session.flush()
            session.add(Chunk(incident_id=e.incident_id, evidence_id=e.id, version=version,
                              event_id=event.id, content=json.dumps(row['original'], ensure_ascii=False)))
        e.version, e.parser_version = version, VERSION
        e.parsed_count, e.rejected_count, e.warnings = len(rows), rejected, warnings
        e.status = ('PARTIAL' if rejected else 'READY') if rows else 'FAILED'
        e.error = None if rows else 'no_usable_records'
        job.status = 'DONE'


def prepare_run(job_id, token, target):
    with Session.begin() as session:
        job = fence(session, job_id, token)
        run = session.get(Run, target)
        if run.status in ('COMPLETED', 'FAILED'):
            job.status = 'DONE'
            return None
        run.status = 'RUNNING'
        run.started_at = run.started_at or now()
        age = (now() - utc(run.created_at)).total_seconds()
        if age > settings().run_timeout_seconds:
            raise ValueError('run_runtime_limit')
        if run.manifest:
            return run.manifest
        pending = []
        snapshot, warnings = [], []
        for item in run.evidence_snapshot:
            e = session.get(Evidence, item['id'])
            if e.status in ('UPLOADED', 'PROCESSING') and item['version'] is None:
                pending.append(e.id)
            elif e.status == 'FAILED' and item['version'] is None:
                warnings.append(f'Excluded failed evidence {e.id}: {e.error}')
            else:
                snapshot.append({'id': e.id, 'version': item['version'] or e.version,
                                 'parser_version': e.parser_version})
                warnings.extend(f'{e.id}: {w}' for w in e.warnings)
        if pending and age < settings().evidence_wait_seconds:
            job.status, job.token, job.lease_until = 'QUEUED', None, None
            job.available_at = now() + timedelta(seconds=2)
            job.attempts -= 1  # Waiting is not a failed execution attempt.
            return None
        if pending:
            warnings.append('Evidence wait timeout; excluded pending files: ' + ', '.join(pending))
        if not snapshot:
            raise ValueError('no_usable_evidence')
        run.evidence_snapshot, run.warnings = snapshot, warnings
        run.stage = 'ACTIVITY_ANALYSIS'
    with Session.begin() as session:
        fence(session, job_id, token)
        run = session.get(Run, target)
        manifest = SQLRetriever().retrieve(session, run)
        if not manifest['aggregates']['event_count']:
            raise ValueError('no_usable_events')
        run.manifest, run.stage = manifest, 'FINDINGS'
        return manifest


def investigate(job_id, token, target):
    manifest = prepare_run(job_id, token, target)
    if manifest is None:
        return
    with Session() as session:
        run = session.get(Run, target)
        if run.provider != settings().provider or (run.provider == 'openai' and run.model != settings().openai_model):
            raise ValueError('provider_configuration_changed_since_acceptance')
    # At most two structured calls per attempt: initial + bounded validation repair.
    adapter, repair = provider(), None
    for attempt in range(2):
        try:
            generated = adapter.generate(manifest, repair)
            result, rejected = validate_report(generated, manifest)
            break
        except ValueError as exc:
            if attempt:
                if not isinstance(exc, GroundingError):
                    raise
                result, rejected = validate_report(generated, manifest, allow_partial=True)
                break
            repair = grounding_repair_message(exc) if isinstance(exc, GroundingError) else 'Use the exact schema and supplied citation reference keys.'
    with Session.begin() as session:
        job = fence(session, job_id, token)
        run = session.get(Run, target)
        if (now() - utc(run.created_at)).total_seconds() > settings().run_timeout_seconds:
            raise ValueError('run_runtime_limit')
        payload = result.model_dump()
        # The primary summary is computed over all matching records, never a model's sample impression.
        payload['summary'], summary_refs = verified_summary(manifest)
        payload.pop('summary_refs')
        payload['summary_citations'] = [manifest['references'][r] for r in summary_refs]
        payload['summary_origin'] = 'calculated-evidence-v2'
        payload['grounding'] = {'filtered_findings': rejected, 'summary': 'calculated'}
        if rejected:
            run.warnings = list(run.warnings) + ['Some AI interpretations failed verification and were omitted; calculated evidence totals remain available.']
        for finding in payload['findings']:
            refs = finding.pop('citation_refs')
            finding['id'] = uid()
            finding['citations'] = [manifest['references'][r] for r in refs]
            session.add(Finding(id=finding['id'], run_id=run.id, content=finding))
            session.flush()
            for citation in finding['citations']:
                session.add(Citation(finding_id=finding['id'], content=citation))
        # Focused deterministic questions avoid asking about an export based on access volume.
        focused = manifest.get('focus', {}).get('account_summaries', {})
        relevant = list(focused.values()) or [manifest['aggregates']]
        exported = any(values['observed_export'] for values in relevant)
        accessed = any(values['observed_access'] for values in relevant)
        questions = []
        relevant_question = 'Was the observed export approved?' if exported else 'Was the observed access expected?'
        answered = any(a['question'] == relevant_question for a in manifest['analyst_context'])
        context_in_evidence = (all(not (values['export_approval_counts']['unknown'] or values['export_approval_counts']['conflicting'])
                                  for values in relevant) if exported else manifest['aggregates']['access_expectation_in_evidence'])
        if accessed and not answered and not context_in_evidence:
            text = 'Was the observed export approved?' if exported else 'Was the observed access expected?'
            options = ['Approved', 'Not approved', 'Unknown'] if exported else ['Expected', 'Not expected', 'Unknown']
            question = Question(id=uid(), incident_id=run.incident_id, run_id=run.id, text=text, options=options)
            session.add(question)
            questions.append({'id': question.id, 'text': text, 'options': options})
        payload.update(questions=questions, observed_time_range=manifest['aggregates']['time_range'],
                       entities=manifest['entities'], timeline=manifest['timeline'], correlations=manifest['correlations'],
                       coverage=manifest['coverage'], warnings=run.warnings,
                       analyst_context=manifest['analyst_context'])
        payload['focus'] = {key: manifest.get('focus', {}).get(key, []) for key in ('accounts', 'unmatched_accounts')}
        if focused:
            starts = [values['time_range']['start'] for values in relevant if values['time_range']['start']]
            ends = [values['time_range']['end'] for values in relevant if values['time_range']['end']]
            payload['observed_time_range'] = {'start': min(starts) if starts else None, 'end': max(ends) if ends else None}
        run.result, run.status, run.completed_at, run.error = payload, 'COMPLETED', now(), None
        job.status = 'DONE'


def work_once():
    item = claim()
    if not item:
        return False
    job_id, token, kind, target = item
    stop = threading.Event()
    pulse = threading.Thread(target=heartbeat, args=(job_id, token, stop), daemon=True)
    pulse.start()
    try:
        if kind == 'payment_chat':
            from .payment_conversation import process_payment_chat
            process_payment_chat(job_id, token, target)
        elif kind == 'chat':
            from .conversation import process_chat
            process_chat(job_id, token, target)
        else:
            (process_evidence if kind == 'parse' else investigate)(job_id, token, target)
    except LostLease:
        pass
    except Exception as exc:
        # Never persist/log provider exception messages: they may contain raw evidence.
        code, message = safe_failure(exc)
        try:
            with Session.begin() as session:
                job = fence(session, job_id, token)
                job.error = code
                if job.attempts >= settings().max_job_attempts or isinstance(exc, (ValueError, UnicodeError)) or code == 'provider_authentication_failed':
                    job.status = 'FAILED'
                    fail_target(session, job, code, message)
                else:
                    job.status, job.token, job.lease_until = 'QUEUED', None, None
                    job.available_at = now() + timedelta(seconds=min(2 ** job.attempts, 30))
        except LostLease:
            pass
    finally:
        stop.set()
        pulse.join(timeout=2)
    return True


def reconcile_storage():
    """Grace period prevents deleting files between atomic rename and DB commit."""
    store = LocalStorage()
    with Session() as session:
        referenced = set(session.scalars(select(Evidence.storage_key)).all())
    for path in store.root.iterdir():
        if path.is_file() and path.name not in referenced and time.time() - path.stat().st_mtime > 86400:
            try:
                store.delete(path.name)
            except ValueError:
                pass  # Never remove an unknown filename.


def main():
    logging.basicConfig(level=logging.INFO)
    reconcile_storage()
    while True:
        try:
            if not work_once():
                time.sleep(1)
        except Exception as exc:
            log.error('Worker cycle failed (%s)', type(exc).__name__)
            time.sleep(2)


if __name__ == '__main__':
    main()
