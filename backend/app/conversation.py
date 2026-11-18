"""Run-scoped evidence retrieval and durable, fenced conversational replies."""
import json
from sqlalchemy import select
from .config import settings
from .db import Session, now
from .models import ChatTurn, Run
from .provider import provider, validate_chat_output, grounding_repair_message
from .retrieval import SQLRetriever
from .assistant_control import assistant_enabled
from .grounding import GroundingError, verified_summary


def cancel_paused_turn(job, turn):
    turn.status, turn.completed_at = 'FAILED', now()
    turn.error = {'code': 'assistant_paused', 'message': 'SIIA was paused before this reply. Resume the assistant and send your question again.'}
    job.status = 'DONE'


def build_context(session, turn, run):
    manifest = SQLRetriever().retrieve(session, run, query_text=turn.user_message)
    history = session.scalars(select(ChatTurn).where(ChatTurn.run_id == run.id,
        ChatTurn.incident_id == turn.incident_id, ChatTurn.status == 'COMPLETED',
        ChatTurn.sequence < turn.sequence).order_by(ChatTurn.sequence.desc()).limit(6)).all()
    context = {
        'run_id': run.id, 'run_sequence': run.sequence, 'question': turn.user_message,
        'manifest': manifest,
        'investigation_summary': verified_summary(manifest)[0][:4000],
        'findings_label': 'Previous model interpretations, not source evidence. Recheck against current calculated facts.',
        'findings': [{'title': f['title'], 'claim': f['claim'][:1000], 'classification': f['classification']}
                     for f in (run.result or {}).get('findings', [])][:20],
        'history': [{'user': t.user_message, 'assistant': t.reply['answer'][:3000],
                     'provider': t.provider, 'label': 'Conversation only; not source evidence'}
                    for t in reversed(history)],
        'history_limit': 6,
    }
    maximum = settings().context_chars
    while len(json.dumps(context)) > maximum and context['history']:
        context['history'].pop(0)
    while len(json.dumps(context)) > maximum and manifest['evidence']:
        removed = manifest['evidence'].pop()
        manifest['references'].pop(removed['ref'])
        manifest['timeline'] = [t for t in manifest['timeline'] if t['ref'] != removed['ref']]
    manifest['coverage']['retrieved_events'] = len(manifest['evidence'])
    if len(json.dumps(context)) > maximum:
        raise ValueError('non_sample_context_exceeds_budget')
    return context


def process_chat(job_id, token, target):
    # Import here to avoid coupling the queue's foundational lease helpers to chat.
    from .worker import fence, utc
    with Session.begin() as session:
        job = fence(session, job_id, token)
        turn = session.get(ChatTurn, target)
        if turn.status in ('COMPLETED', 'FAILED'):
            job.status = 'DONE'
            return
        if not assistant_enabled():
            cancel_paused_turn(job, turn)
            return
        if (now() - utc(turn.created_at)).total_seconds() > settings().run_timeout_seconds:
            raise ValueError('run_runtime_limit')
        if turn.provider != settings().provider or (turn.provider == 'openai' and turn.model != settings().openai_model):
            raise ValueError('provider_configuration_changed_since_acceptance')
        run = session.get(Run, turn.run_id)
        if not run or run.incident_id != turn.incident_id or run.status != 'COMPLETED':
            raise ValueError('no_usable_evidence')
        turn.status = 'RUNNING'
        if turn.context is None:
            turn.context = build_context(session, turn, run)
        context = turn.context
    adapter, repair = provider(), None
    for attempt in range(2):
        # Recheck immediately before each provider call, including a repair.
        if not assistant_enabled():
            with Session.begin() as session:
                cancel_paused_turn(fence(session, job_id, token), session.get(ChatTurn, target))
            return
        try:
            output = validate_chat_output(adapter.converse(context, repair), context['manifest'])
            break
        except ValueError as exc:
            if attempt:
                raise
            repair = grounding_repair_message(exc) if isinstance(exc, GroundingError) else 'Use the exact ChatOutput schema and supplied citation reference keys.'
    with Session.begin() as session:
        job = fence(session, job_id, token)
        turn = session.get(ChatTurn, target)
        if (now() - utc(turn.created_at)).total_seconds() > settings().run_timeout_seconds:
            raise ValueError('run_runtime_limit')
        reply = output.model_dump()
        reply['citations'] = [context['manifest']['references'][r] for r in reply.pop('citation_refs')]
        reply['coverage'] = context['manifest']['coverage']
        reply['history_turns_included'] = len(context['history'])
        turn.reply, turn.status, turn.completed_at, turn.error = reply, 'COMPLETED', now(), None
        job.status = 'DONE'
