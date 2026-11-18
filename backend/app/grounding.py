"""Full-snapshot facts, representative sampling and publication checks."""
import json
import re
from collections import Counter, defaultdict
from itertools import zip_longest

EXPORT_ACTIONS = {'export', 'database_export', 'data_export'}
ACCESS_ACTIONS = {'select', 'read', 'access', 'query'}
FAILURES = {'failed', 'failure', 'denied', 'error', 'blocked'}


class GroundingError(ValueError):
    pass


def approval_status(event):
    original = {str(k).lower(): str(v).strip().lower() for k, v in event.original.items()}
    statuses = set()
    for name in ('export_approved', 'approval', 'approved'):
        value = original.get(name)
        if value in {'true', 'yes', 'approved'}:
            statuses.add('approved')
        elif value in {'false', 'no', 'not approved', 'not_approved', 'unapproved'}:
            statuses.add('not_approved')
    return next(iter(statuses)) if len(statuses) == 1 else 'conflicting' if statuses else 'unknown'


def facts(events):
    stamps = sorted(e.timestamp.isoformat() for e in events if e.timestamp is not None)
    by_action = {}
    groups = defaultdict(list)
    for event in events:
        groups[event.action or 'Unspecified'].append(event)
    for action, group in sorted(groups.items()):
        by_action[action] = {'event_count': len(group),
            'record_count_total': sum(e.record_count or 0 for e in group),
            'record_count_present': sum(e.record_count is not None for e in group),
            'bytes_total': sum(e.bytes or 0 for e in group),
            'bytes_present': sum(e.bytes is not None for e in group)}
    exports = [e for e in events if (e.action or '').lower() in EXPORT_ACTIONS]
    approvals = dict.fromkeys(('approved', 'not_approved', 'unknown', 'conflicting'), 0)
    for event in exports:
        approvals[approval_status(event)] += 1
    return {'event_count': len(events), 'account_count': len({e.account for e in events if e.account}),
        'systems': sorted({e.system for e in events if e.system})[:100],
        'record_count_total': sum(e.record_count or 0 for e in events),
        'record_count_present': sum(e.record_count is not None for e in events),
        'bytes_total': sum(e.bytes or 0 for e in events), 'bytes_present': sum(e.bytes is not None for e in events),
        'actions': dict(Counter(e.action for e in events if e.action).most_common(20)),
        'accounts': dict(Counter(e.account for e in events if e.account).most_common(20)), 'group_limit': 20,
        'action_totals': by_action,
        'outcomes': dict(Counter(e.outcome or 'unspecified' for e in events)),
        'failed_events': sum((e.outcome or '').lower() in FAILURES for e in events),
        'observed_export': bool(exports),
        'observed_access': any((e.action or '').lower() in ACCESS_ACTIONS | EXPORT_ACTIONS for e in events),
        'export_approval_counts': approvals,
        'time_range': {'start': stamps[0] if stamps else None, 'end': stamps[-1] if stamps else None}}


def account_focus(events, query):
    available = sorted({e.account for e in events if e.account})
    matched = []
    for name in available:
        # Match the entire account anywhere in the request, allowing spaces for separators.
        pattern = r'[\s_-]*'.join(re.escape(part) for part in re.split(r'[\s_-]+', name))
        if re.search(r'(?<![\w@.])' + pattern + r'(?![\w@]|\.[\w])', query, re.I):
            matched.append(name)
    canonical = lambda name: re.sub(r'[\s_-]+', '_', name.casefold())
    requested = sorted({canonical(value) for value in re.findall(r'\banalyst[\s_-]*\d+\b', query, re.I)})
    missing = [name for name in requested if name not in {canonical(value) for value in matched}]
    return {'accounts': matched[:10], 'unmatched_accounts': missing[:10],
            'additional_account_count': max(0, len(matched) - 10)}


def representative_events(events):
    """Include each file/action, late records, explicit failures and export approval gaps."""
    groups = defaultdict(list)
    for event in events:
        groups[(event.evidence_id, event.action or '')].append(event)
    choices = []
    for group in groups.values():
        interesting = [e for e in group if (e.outcome or '').lower() in FAILURES or
                       ((e.action or '').lower() in EXPORT_ACTIONS and approval_status(e) != 'approved')]
        choices.append(interesting[:2] + [group[0], group[-1],
            max(group, key=lambda e: e.record_count or 0), max(group, key=lambda e: e.bytes or 0)])
    return [event for batch in zip_longest(*choices) for event in batch if event is not None]


def verified_summary(manifest):
    """The main UI summary is composed from calculated facts, not model prose."""
    total = manifest['aggregates']
    focus = manifest.get('focus', {})
    paragraphs = []
    references = ['aggregate:activity']
    if focus.get('unmatched_accounts'):
        paragraphs.append('No matching account records were found for ' + ', '.join(focus['unmatched_accounts']) +
                          ' in this investigation\'s uploaded evidence.')
    account_facts = focus.get('account_summaries', {})
    scopes = list(account_facts.items())[:3] if account_facts else [('Uploaded evidence', total)]
    for name, values in scopes:
        actions = ', '.join(f"{count:,} {action}" for action, count in values['actions'].items()) or 'actions not specified'
        text = f"{name}: {values['event_count']:,} recorded events ({actions})."
        if values.get('systems'):
            text += ' Systems: ' + ', '.join(values['systems'][:5]) + '.'
        window = values['time_range']
        if window['start']:
            text += f" Observed window: {window['start']} to {window['end']}."
        quantities = [f"{action}: {row['record_count_total']:,} recorded records" for action, row in values['action_totals'].items()
                      if row['record_count_present']]
        if quantities:
            text += ' Record counts by action: ' + '; '.join(quantities) + '.'
        if values['bytes_present']:
            text += f" Recorded byte total: {values['bytes_total']:,}."
        if values['observed_export']:
            approval = values['export_approval_counts']
            text += (' Export approval fields report ' + ', '.join(f"{approval[key]:,} {key.replace('_', ' ')}"
                      for key in ('approved', 'not_approved', 'unknown', 'conflicting') if approval[key]) + '.')
        else:
            text += ' No explicit export action is recorded in this scope.'
        if values['failed_events']:
            text += f" {values['failed_events']:,} events have a failed, denied, blocked or error outcome."
        if name in account_facts:
            references.append('aggregate:account:' + name)
        paragraphs.append(text)
    if account_facts:
        paragraphs.append(f"The full uploaded snapshot contains {total['event_count']:,} usable events across "
                          f"{total['account_count']:,} named accounts. Account figures above cover all matching records, not just retrieved samples.")
    else:
        paragraphs.append(f"The supplied evidence contains {total['event_count']:,} usable events across "
                          f"{total['account_count']:,} named accounts.")
    paragraphs.append('Record counts are activity totals, not distinct customers. No historical baseline comparison was performed. '
                      'The evidence alone does not establish unusual activity, malicious intent or the real person using an account.')
    return '\n\n'.join(paragraphs), references


def check_claim(text, refs, manifest):
    """Reject concrete contradictions and invented numbers before publication.

    This is a conservative fact check, not a proof of arbitrary natural-language meaning.
    """
    lower = text.lower()
    context = manifest['aggregates']
    focus = manifest.get('focus', {}).get('account_summaries', {})
    named = [name for name in focus if re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', text, re.I)]
    if len(named) == 1:
        context = focus[named[0]]
    elif len(focus) == 1 and not re.search(r'full snapshot|all accounts|across .{0,30}accounts', lower):
        context = next(iter(focus.values()))
    available = {name.casefold() for name in manifest.get('entities', {}).get('account', [])}
    mentioned = {name.casefold() for name in re.findall(r'\banalyst_\d+\b', text, re.I)}
    if mentioned - available and not re.search(r'not (?:found|present|established)|no matching|cannot (?:identify|determine|establish)', lower):
        raise GroundingError('account_not_present_in_evidence')
    if re.search(r'\bno (?:evidence|indication|events?|recorded|exports?|downloads?)[^.!?\n]{0,220}\b(?:unknown|unrecognized|unidentified) (?:persons?|people|users?|actors?)\b', lower):
        raise GroundingError('operator_identity_not_established')
    checks = [
        (context['observed_export'], r'\bno (?:evidence (?:of |for |indicates? )?)?(?:explicit )?export(?:s| actions?| activity)?\b'),
        (bool(context.get('failed_events')), r'\b(?:no (?:failed|failure|denied|error)|all (?:actions|events|operations) (?:were )?succe)'),
        (bool(context.get('export_approval_counts', {}).get('not_approved') or context.get('export_approval_counts', {}).get('unknown') or context.get('export_approval_counts', {}).get('conflicting')),
         r'\ball (?:(?!not\b|unapproved\b)\w+ ){0,4}(?:approved|authorized)\b'),
    ]
    if any(condition and re.search(pattern, lower) for condition, pattern in checks):
        raise GroundingError('claim_conflicts_with_calculated_evidence')
    if re.search(r'\b(?:is|was|were|are|confirmed|clearly) (?:an? )?(?:unusual|anomalous|malicious|exfiltration|compromised)\b', lower):
        raise GroundingError('unsupported_security_conclusion')
    # Numbers may come only from the cited source data, aggregates or analyst context.
    sources = []
    evidence = {item['ref']: item for item in manifest.get('evidence', [])}
    answers = {item['ref']: item for item in manifest.get('analyst_context', [])}
    for ref in refs:
        if len(named) == 1 and manifest['aggregates'].get('account_count', 0) > 1 and ref == 'aggregate:activity' and not re.search(r'full snapshot|all accounts|across .{0,30}accounts', lower):
            continue
        sources.append(evidence.get(ref) or answers.get(ref) or manifest['references'].get(ref, {}))
    number = r'(?<![\w])\d+(?:,\d{3})*(?:\.\d+)?'
    allowed = {value.replace(',', '') for value in re.findall(number, json.dumps(sources))}
    for value in re.findall(number, text):
        if value.replace(',', '') not in allowed:
            raise GroundingError('numeric_claim_missing_from_cited_evidence')
