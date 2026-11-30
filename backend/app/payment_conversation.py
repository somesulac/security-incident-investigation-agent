"""Evidence-bounded payment explanations, handled by the durable worker."""
import json
import re
from decimal import Decimal
from sqlalchemy import select
from .db import Session, now
from .models import PaymentReview, PaymentSource, PaymentChatTurn
from .config import settings
from .assistant_control import assistant_enabled
from .payment_checks import parse_rows, money
from .schemas import ChatOutput
from .provider import provider


def build_context(session, turn, review):
    from .payment_api import safe_source_values
    source_data = {s.role: parse_rows(s.content, s.filename, s.role) for s in
                   session.scalars(select(PaymentSource).where(PaymentSource.review_id == review.id))}
    candidates = []
    for check, content in review.result['checks'].items():
        if turn.focus and check != turn.focus:
            continue
        for i, row in enumerate(content['items']):
            score = (10 if row['payment_id'].casefold() in turn.user_message.casefold() else 0) + (2 if row['status'] == 'REVIEW' else 0)
            candidates.append((score, check, i, row))
    candidates.sort(key=lambda value: -value[0])
    refs = {'summary': {'label': 'Calculated review summary', 'summary': review.result['summary'], 'sources': []}}
    for _, check, index, row in candidates[:12]:
        content = {k: v for k, v in row.items() if k != 'sources'}
        content.update(check=check, sources=[])
        for ref in row['sources'][:6]:
            rows = source_data.get(ref['role'], [])
            if 1 <= ref['row'] <= len(rows):
                content['sources'].append(ref | {'values': safe_source_values(ref['role'], rows[ref['row'] - 1])})
        by_role = {s['role']: s['values'] for s in content['sources']}
        if check == 'settlement' and 'bank_file' in by_role and 'bank_receipts' in by_role:
            expected, actual = by_role['bank_file'], by_role['bank_receipts']
            try:
                if expected['currency'].upper() == actual['currency'].upper():
                    content['calculated_amount_difference'] = str(abs(money(expected['amount']) - money(actual['amount'])))
            except ValueError:
                pass
        refs[f'check:{check}:{index}'] = content
    history = session.scalars(select(PaymentChatTurn).where(PaymentChatTurn.review_id == review.id,
        PaymentChatTurn.status == 'COMPLETED', PaymentChatTurn.sequence < turn.sequence)
        .order_by(PaymentChatTurn.sequence.desc()).limit(6)).all()
    context = {'review_id': review.id, 'question': turn.user_message, 'focus': turn.focus,
        'rule_version': review.result['rule_version'], 'references': refs, 'limitations': review.result['limitations'],
        'history': [{'user': t.user_message, 'assistant': t.reply['answer'], 'label': 'Conversation, not source evidence'} for t in reversed(history)],
        'coverage': {'selected_checks': len(refs) - 1, 'total_checks': sum(len(c['items']) for c in review.result['checks'].values())}}
    while len(json.dumps(context)) > settings().context_chars and context['history']:
        context['history'].pop(0)
    while len(json.dumps(context)) > settings().context_chars and len(refs) > 2:
        refs.pop(next(reversed(refs)))
    context['coverage']['selected_checks'] = len(refs) - 1
    if len(json.dumps(context)) > settings().context_chars:
        raise ValueError('non_sample_context_exceeds_budget')
    return context


def numbers(text):
    return {Decimal(v.replace(',', '')) for v in re.findall(r'(?<![A-Za-z])\d[\d,]*(?:\.\d+)?', text)}


def validate_reply(value, context):
    reply = ChatOutput.model_validate(value)
    refs = context['references']
    if any(key not in refs for key in reply.citation_refs):
        raise ValueError('Payment citation is outside this review context')
    supported = json.dumps([refs[key] for key in reply.citation_refs])
    if not numbers(reply.answer).issubset(numbers(supported)):
        raise ValueError('Use only numbers present in the cited saved facts')
    if re.search(r'\b(confirmed fraud|definitely fraudulent|safe to release|approved for release|payment was blocked by SIIA)\b', reply.answer, re.I):
        raise ValueError('Do not claim fraud, payment approval or bank actions')
    return reply


def process_payment_chat(job_id, token, target):
    from .worker import fence, utc
    from .conversation import cancel_paused_turn
    with Session.begin() as session:
        job = fence(session, job_id, token)
        turn = session.get(PaymentChatTurn, target)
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
        review = session.get(PaymentReview, turn.review_id)
        if not review:
            raise ValueError('no_usable_evidence')
        turn.status = 'RUNNING'
        if turn.context is None:
            turn.context = build_context(session, turn, review)
        context = turn.context
    repair = None
    for attempt in range(2):
        if not assistant_enabled():
            with Session.begin() as session:
                cancel_paused_turn(fence(session, job_id, token), session.get(PaymentChatTurn, target))
            return
        try:
            reply = validate_reply(provider().payment_converse(context, repair), context)
            break
        except ValueError:
            if attempt:
                raise
            repair = 'Use only supplied reference keys, numbers and recorded outcomes. Do not infer fraud, approval or bank actions.'
    with Session.begin() as session:
        job = fence(session, job_id, token)
        turn = session.get(PaymentChatTurn, target)
        if (now() - utc(turn.created_at)).total_seconds() > settings().run_timeout_seconds:
            raise ValueError('run_runtime_limit')
        payload = reply.model_dump()
        payload['citations'] = [dict(ref=key, **context['references'][key]) for key in payload.pop('citation_refs')]
        payload['coverage'] = context['coverage']
        payload['history_turns_included'] = len(context['history'])
        turn.reply, turn.status, turn.completed_at, turn.error = payload, 'COMPLETED', now(), None
        job.status = 'DONE'
