"""Parameterized retrieval over the frozen snapshot; no model-generated SQL."""
import json
import re
from sqlalchemy import select, and_, or_, func
from .config import settings
from .models import Event, Chunk, Answer, Incident, Evidence
from .grounding import account_focus, facts, representative_events


def scope(run):
    return and_(Event.incident_id == run.incident_id, or_(*[
        and_(Event.evidence_id == e['id'], Event.version == e['version'])
        for e in run.evidence_snapshot if e.get('version')
    ]))


def event_dict(e):
    return {k: getattr(e, k) for k in ('id', 'evidence_id', 'version', 'locator', 'timestamp_text',
            'account', 'source_ip', 'destination_ip', 'system', 'action', 'resource', 'outcome', 'bytes', 'record_count')} | {
                'timestamp': e.timestamp.isoformat() if e.timestamp else None}


def context_present(events, actions, fields):
    relevant = [e for e in events if (e.action or '').lower() in actions]
    recognized = {'true', 'false', 'yes', 'no', 'approved', 'not approved', 'expected', 'not expected'}
    for event in relevant:
        original = {str(k).lower(): str(v).strip().lower() for k, v in event.original.items()}
        if not any(original.get(field) in recognized for field in fields):
            return False
    return bool(relevant)


class SQLRetriever:
    def retrieve(self, session, run, *, account=None, action=None, resource=None, start=None, end=None, query_text=None):
        cfg = settings()
        incident = session.get(Incident, run.incident_id)
        filters = [scope(run)]
        for column, value in ((Event.account, account), (Event.action, action), (Event.resource, resource)):
            if value is not None:
                filters.append(column == value)
        if start is not None:
            filters.append(Event.timestamp >= start)
        if end is not None:
            filters.append(Event.timestamp <= end)
        base = select(Event).where(*filters).order_by(Event.ordinal, Event.id)
        # The upload/record limits bound the complete deterministic dataset.
        events = session.scalars(base).all()
        query = query_text if query_text is not None else incident.description
        tokens = list(dict.fromkeys(re.findall(r'[\w@.:-]{3,}', query)))[:100]
        focus = account_focus(events, query)
        focused_events = [e for e in events if e.account in focus['accounts']]
        focus['account_summaries'] = {name: facts([e for e in focused_events if e.account == name]) for name in focus['accounts']}
        selected = representative_events(focused_events or events)
        if tokens:
            q = select(Event).join(Chunk, Chunk.event_id == Event.id).where(*filters)
            if focus['accounts']:
                q = q.where(Event.account.in_(focus['accounts']))
            if session.bind.dialect.name == 'postgresql':
                q = q.where(func.to_tsvector('simple', Chunk.content).op('@@')(
                    func.websearch_to_tsquery('simple', ' OR '.join(tokens[:20]))))
            else:  # Unit tests only. Production uses PostgreSQL FTS.
                q = q.where(or_(*[Chunk.content.contains(t, autoescape=True) for t in tokens]))
            selected.extend(session.scalars(q.order_by(Event.ordinal, Event.id).limit(cfg.retrieval_limit)).all())
        # Parameterized entity matches and deterministic surrounding events.
        entity_tokens = tokens
        if entity_tokens:
            q = base.where(or_(Event.account.in_(entity_tokens), Event.action.in_(entity_tokens),
                               Event.resource.in_(entity_tokens)))
            selected.extend(session.scalars(q.limit(cfg.retrieval_limit)).all())
        positions = {e.id: i for i, e in enumerate(events)}
        for event in list(selected):
            pos = positions[event.id]
            selected.extend(e for e in events[max(0, pos-1):pos+2] if e.evidence_id == event.evidence_id)
        selected.extend(focused_events or events)
        candidates = list({event.id: event for event in selected}.values())[:cfg.retrieval_limit * 4]
        chunks = {chunk.event_id: chunk for chunk in session.scalars(
            select(Chunk).where(Chunk.event_id.in_([event.id for event in candidates]))).all()}
        refs, retrieved, used = {}, [], 0
        for event in candidates:
            ref = 'event:' + event.id
            if ref in refs:
                continue
            chunk = chunks.get(event.id)
            item = event_dict(event) | {'ref': ref, 'content': chunk.content if chunk else ''}
            cost = len(json.dumps(item))
            if used + cost > cfg.context_chars or len(retrieved) >= cfg.retrieval_limit:
                continue
            used += cost
            retrieved.append(item)
            refs[ref] = {'kind': 'evidence', 'evidence_id': event.evidence_id, 'version': event.version,
                         'event_id': event.id, 'locator': event.locator}
        aggregates = facts(events) | {
            'export_approval_in_evidence': context_present(events, {'export', 'database_export', 'data_export'},
                                                         ('export_approved', 'approval', 'approved')),
            'access_expectation_in_evidence': context_present(events, {'select', 'read', 'access', 'query'},
                                                            ('access_expected', 'expected')),
        }
        provenance = {'kind': 'aggregate', 'algorithm': 'python-full-snapshot-v1',
                      'filters': {'incident_id': run.incident_id, 'snapshot': run.evidence_snapshot,
                                  'account': account, 'action': action, 'resource': resource,
                                  'start': str(start) if start else None, 'end': str(end) if end else None},
                      'values': aggregates, 'input_event_count': len(events)}
        refs['aggregate:activity'] = provenance
        for name, values in focus['account_summaries'].items():
            refs['aggregate:account:' + name] = {'kind': 'aggregate', 'algorithm': 'python-full-snapshot-v2',
                'filters': provenance['filters'] | {'account': name}, 'values': values,
                'input_event_count': values['event_count']}
        answers = []
        for answer in session.scalars(select(Answer).where(Answer.incident_id == run.incident_id,
                                                         Answer.id.in_(run.answer_ids))).all():
            from .models import Question
            question = session.get(Question, answer.question_id)
            answers.append({'ref': 'answer:' + answer.id, 'question': question.text,
                            'option': answer.option, 'explanation': answer.explanation,
                            'analyst_label': answer.analyst_label, 'label': 'unverified analyst context'})
            refs['answer:' + answer.id] = {'kind': 'analyst_context', 'answer_id': answer.id}
        entities = {key: sorted({getattr(e, key) for e in events if getattr(e, key)})[:100]
                    for key in ('account', 'system', 'source_ip', 'destination_ip', 'resource')}
        correlations = []
        for key in ('account', 'source_ip', 'system', 'resource'):
            groups = {}
            for e in events:
                value = getattr(e, key)
                if value:
                    groups.setdefault(value, set()).add(e.evidence_id)
            correlations.extend({'attribute': key, 'value': value, 'evidence_ids': sorted(ids),
                                 'meaning': 'shared attribute only; does not establish causality'}
                                for value, ids in sorted(groups.items()) if len(ids) > 1)
        manifest = {'concern': incident.description, 'evidence': retrieved, 'aggregates': aggregates,
                'aggregate_provenance': provenance, 'analyst_context': answers, 'references': refs,
                'entities': entities, 'focus': focus, 'correlations': correlations[:100],
                'timeline': [{'ref': i['ref'], **{k: i[k] for k in ('timestamp', 'timestamp_text', 'account', 'action')}}
                             for i in sorted(retrieved, key=lambda i: (i['timestamp'] is None, i['timestamp'] or '', i['id']))],
                'coverage': {'total_events': len(events), 'retrieved_events': len(retrieved),
                             'context_chars': used, 'retrieval_limit': cfg.retrieval_limit,
                             'context_limit': cfg.context_chars, 'warnings': run.warnings,
                             'absence_is_not_proof': True}}
        # Enforce the budget over the ENTIRE serialized model input, including
        # citation definitions, aggregates and analyst context, not samples alone.
        while len(json.dumps(manifest)) > cfg.context_chars and manifest['evidence']:
            removed = manifest['evidence'].pop()
            manifest['references'].pop(removed['ref'])
            manifest['timeline'] = [t for t in manifest['timeline'] if t['ref'] != removed['ref']]
        manifest['coverage']['retrieved_events'] = len(manifest['evidence'])
        if len(json.dumps(manifest)) > cfg.context_chars:
            raise ValueError('non_sample_context_exceeds_budget; narrow run inputs or increase context budget')
        return manifest
