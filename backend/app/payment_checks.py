"""Bounded, deterministic payment checks. No bank actions or model decisions."""
import csv
import io
import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from .payment_extra import EXTRA_ROLES, EXTRA_WORKFLOWS, evaluate_extra

VERSION = 'payment-checks-v2'
ROLES = {
    'payments': {'payment_id', 'client_ref', 'beneficiary', 'account', 'amount', 'currency', 'purpose'},
    'tax_register': {'authority_id', 'country', 'account', 'currency', 'payment_route', 'taxpayer_id', 'tax_period', 'assessment_ref', 'valid_from', 'valid_to'},
    'approvals': {'payment_id', 'client_ref', 'beneficiary', 'account', 'amount', 'currency', 'status', 'approved_at', 'expires_at'},
    'bank_file': {'payment_id', 'client_ref', 'beneficiary', 'account', 'amount', 'currency', 'submitted_at'},
    'beneficiary_history': {'client_ref', 'account'},
    'shared_accounts': {'account', 'reason'},
}
ROLES.update(EXTRA_ROLES)
WORKFLOWS = {'tax', 'integrity', 'collision', 'all', *EXTRA_WORKFLOWS}


def account(value):
    return re.sub(r'[\s-]', '', value).upper()


def masked(value):
    value = account(value)
    return ('•••• ' + value[-4:]) if len(value) >= 8 else '••••'


def parse_rows(raw, filename, role):
    def unique_object(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError('Duplicate JSON keys')
            result[key] = value
        return result

    try:
        content = raw.decode('utf-8-sig')
        if filename.lower().endswith('.json'):
            rows = json.loads(content, parse_float=str, object_pairs_hook=unique_object)
            if not isinstance(rows, list) or any(not isinstance(row, dict) for row in rows):
                raise ValueError('JSON must be an array of objects')
        elif filename.lower().endswith('.csv'):
            reader = csv.DictReader(io.StringIO(content, newline=''), strict=True)
            headers = reader.fieldnames or []
            normalized = [h.strip().lower() for h in headers]
            if len(normalized) != len(set(normalized)):
                raise ValueError('Duplicate column names')
            from itertools import islice
            rows = list(islice(reader, 5001))
        else:
            raise ValueError('Choose a CSV or JSON file')
        if not rows or len(rows) > 5000:
            raise ValueError('Supply between 1 and 5,000 records per file')
        result = []
        for number, row in enumerate(rows, 1):
            if None in row or any(isinstance(v, (dict, list, bool)) or v is None for v in row.values()):
                raise ValueError(f'Record {number} has missing columns or non-scalar values')
            item = {str(k).strip().lower(): str(v).strip() for k, v in row.items()}
            if len(item) != len(row):
                raise ValueError(f'Record {number} has duplicate column names')
            missing = ROLES[role] - item.keys()
            if missing:
                raise ValueError(f'Missing columns: {", ".join(sorted(missing))}')
            if any(len(v) > 1000 for v in item.values()) or len(item) > 40:
                raise ValueError(f'Record {number} exceeds field limits')
            result.append(item)
        return result
    except (UnicodeError, json.JSONDecodeError, csv.Error) as exc:
        raise ValueError('File must contain valid UTF-8 CSV or a JSON array') from exc


def citation(role, index):
    return {'role': role, 'row': index + 1}


def instant(value):
    parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError('Timestamp requires a timezone offset')
    return parsed


def money(value):
    try:
        parsed = Decimal(value)
        if not parsed.is_finite() or parsed <= 0 or parsed.adjusted() > 15 or parsed.as_tuple().exponent < -4:
            raise ValueError('Invalid payment amount')
        return parsed
    except InvalidOperation as exc:
        raise ValueError('Invalid payment amount') from exc


def normalized(field, value):
    if not value:
        raise ValueError(f'{field} is empty')
    if field == 'account':
        result = account(value)
        if len(result) < 8 or not result.isascii() or not result.isalnum():
            raise ValueError('Invalid account identifier')
        return result
    if field == 'amount':
        return money(value)
    if field == 'currency':
        if not re.fullmatch('[A-Za-z]{3}', value):
            raise ValueError('Currency must be a three-letter code')
        return value.upper()
    if field == 'beneficiary':
        return ' '.join(value.casefold().split())
    return value


def summary(rows):
    counts = dict(Counter(row['status'] for row in rows))
    status = next((s for s in ('REVIEW', 'GAP', 'MATCH') if counts.get(s)), 'NOT_APPLICABLE')
    return {'status': status, 'counts': counts, 'records': len(rows)}


def evaluate(data, workflow='all'):
    payments = data['payments']
    payment_counts = Counter(p['payment_id'] for p in payments)
    if any(not p['payment_id'] or not p['client_ref'] for p in payments):
        raise ValueError('Every payment needs a payment_id and pseudonymous client_ref')
    if any(count > 1 for count in payment_counts.values()):
        raise ValueError('payment_id must be unique in the payments file')
    results = {key: [] for key in ('tax', 'integrity', 'collision', *EXTRA_WORKFLOWS)}
    enabled = list(results) if workflow == 'all' else [workflow]
    indexes = {}
    for role in ('approvals', 'bank_file'):
        index = defaultdict(list)
        for i, row in enumerate(data.get(role, [])):
            index[row['payment_id']].append((i, row))
        indexes[role] = index
    peers = defaultdict(set)
    for role in ('payments', 'beneficiary_history'):
        for p in data.get(role, []):
            try:
                key = normalized('account', p['account'])
            except ValueError:
                continue
            if p['client_ref']:
                peers[key].add(p['client_ref'])
    shared = {account(p['account']) for p in data.get('shared_accounts', []) if p['reason']}
    for i, p in enumerate(payments):
        base = {'payment_id': p['payment_id'], 'account': masked(p['account']), 'sources': [citation('payments', i)]}
        if 'tax' in enabled:
            row = dict(base, sources=list(base['sources']), status='GAP', reasons=[])
            if p['purpose'].casefold() != 'tax':
                row.update(status='NOT_APPLICABLE', reasons=['Payment is not marked as tax.'])
            else:
                required = ['authority_id', 'country', 'taxpayer_id', 'tax_period', 'assessment_ref', 'payment_route', 'scheduled_date']
                missing = [key for key in required if not p.get(key)]
                candidates = [(j, r) for j, r in enumerate(data.get('tax_register', []))
                              if r['authority_id'] == p.get('authority_id') and r['country'] == p.get('country')
                              and r['taxpayer_id'] == p.get('taxpayer_id') and r['tax_period'] == p.get('tax_period')
                              and r['assessment_ref'] == p.get('assessment_ref')]
                if missing:
                    row['reasons'] = ['Payment is missing: ' + ', '.join(missing)]
                elif not candidates:
                    row['reasons'] = ['No matching obligation in the supplied authority register.']
                elif len(candidates) > 1:
                    row['reasons'] = ['Multiple register entries match this obligation; resolve the ambiguity.']
                else:
                    j, r = candidates[0]
                    row['sources'].append(citation('tax_register', j))
                    try:
                        scheduled = date.fromisoformat(p['scheduled_date'])
                        start, end = date.fromisoformat(r['valid_from']), date.fromisoformat(r['valid_to'])
                        if end < start:
                            raise ValueError('Register validity ends before it starts')
                        differences = [f for f in ('account', 'currency', 'payment_route')
                                       if normalized(f, p[f]) != normalized(f, r[f])]
                        if not start <= scheduled <= end:
                            differences.append('validity window')
                        row.update(status='REVIEW' if differences else 'MATCH', reasons=[
                            'Different from supplied register: ' + ', '.join(differences) if differences else
                            'Destination, obligation reference, currency, route and date match the supplied register.'])
                    except ValueError as exc:
                        row['reasons'] = ['Cannot validate register/payment fields: ' + str(exc)]
            results['tax'].append(row)
        if 'integrity' in enabled:
            row = dict(base, sources=list(base['sources']), status='GAP', reasons=[])
            a, b = indexes['approvals'].get(p['payment_id'], []), indexes['bank_file'].get(p['payment_id'], [])
            if len(a) > 1 or len(b) > 1:
                row.update(status='REVIEW', reasons=['Duplicate approval or bank instructions for this payment ID.'])
            elif not a or not b:
                row['reasons'] = ['Supply one approval and one final bank instruction for this payment.']
            else:
                ai, approval = a[0]
                bi, bank = b[0]
                row['sources'] += [citation('approvals', ai), citation('bank_file', bi)]
                differences, invalid = [], []
                for field in ('client_ref', 'beneficiary', 'account', 'amount', 'currency'):
                    try:
                        original, approved, final = [normalized(field, r[field]) for r in (p, approval, bank)]
                        if not original == approved == final:
                            differences.append(field)
                    except ValueError:
                        invalid.append(field)
                if approval['status'].casefold() != 'approved':
                    differences.append('approval status')
                try:
                    approved_at, expires, submitted = [instant(v) for v in
                        (approval['approved_at'], approval['expires_at'], bank['submitted_at'])]
                    if not approved_at <= submitted <= expires:
                        differences.append('approval validity at submission')
                except ValueError:
                    invalid.append('timezone-aware approval/submission timestamps')
                reasons = []
                if differences:
                    reasons.append('Instruction mismatch: ' + ', '.join(differences))
                if invalid:
                    reasons.append('Missing or invalid: ' + ', '.join(invalid))
                row.update(status='REVIEW' if differences else 'GAP' if invalid else 'MATCH', reasons=reasons or [
                    'Payment details match the approval and final instruction; submission is within approval validity.'])
            results['integrity'].append(row)
        if 'collision' in enabled:
            row = dict(base, sources=list(base['sources']), status='GAP', reasons=[])
            try:
                key = normalized('account', p['account'])
                count = len(peers[key])
                row['distinct_client_count'] = count
                if key in shared:
                    row.update(status='MATCH', reasons=['Destination is listed as an expected shared account in the supplied exceptions.'])
                    row['sources'] += [citation('shared_accounts', j) for j, r in enumerate(data.get('shared_accounts', []))
                                       if account(r['account']) == key and r['reason']][:1]
                elif count > 1:
                    row.update(status='REVIEW', reasons=[f'Destination occurs across {count} distinct client references in the supplied records. Verify independently; shared use does not prove fraud.'])
                elif not data.get('beneficiary_history'):
                    row['reasons'] = ['No collision in this payment file; supply authorized beneficiary history for broader coverage.']
                else:
                    row.update(status='MATCH', reasons=['No cross-client collision in the supplied payment and history records.'])
            except ValueError:
                row['reasons'] = ['Account identifier is missing or invalid.']
            results['collision'].append(row)
    if 'integrity' in enabled:
        for payment_id, entries in indexes['bank_file'].items():
            if payment_id not in payment_counts:
                results['integrity'].append({'payment_id': payment_id or '(missing ID)', 'account': masked(entries[0][1]['account']),
                    'status': 'REVIEW', 'reasons': ['Bank instruction has no corresponding payment in the supplied payment list.'],
                    'sources': [citation('bank_file', entries[0][0])]})
    extra = evaluate_extra(data, set(enabled))
    for key in EXTRA_WORKFLOWS:
        results[key] = extra[key]
    checks = {key: {'summary': summary(results[key]), 'items': results[key]} for key in enabled}
    return {'rule_version': VERSION, 'workflow': workflow, 'payment_count': len(payments),
            'summary': summary([item for key in enabled for item in results[key]]), 'checks': checks,
            'limitations': ['Checks compare supplied records only; they do not establish bank-account ownership or independently authenticate an authority register.',
                            'Results do not release, block, submit or recall a bank payment.',
                            'Client references must be pseudonymous and supplied within one authorized workspace. Other client identities are not returned.']}
