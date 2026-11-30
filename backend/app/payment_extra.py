"""Additional payment-specific evidence reconciliation workflows."""
from collections import Counter, defaultdict
from decimal import Decimal

EXTRA_ROLES = {
    'bank_receipts': {'payment_id', 'client_ref', 'beneficiary', 'account', 'amount', 'currency', 'status', 'receipt_id', 'executed_at'},
    'tax_settlements': {'payment_id', 'authority_id', 'country', 'taxpayer_id', 'tax_period', 'assessment_ref', 'amount', 'currency', 'status'},
    'batch_controls': {'batch_id', 'currency', 'expected_count', 'expected_total'},
    'refund_instructions': {'refund_id', 'original_payment_id', 'client_ref', 'account', 'amount', 'currency'},
    'original_funding': {'original_payment_id', 'client_ref', 'payer_account', 'amount', 'currency'},
}
EXTRA_WORKFLOWS = ('settlement', 'obligation', 'batch', 'refund')


def evaluate_extra(data, enabled):
    from .payment_checks import citation, masked, normalized, money, instant
    output = {key: [] for key in EXTRA_WORKFLOWS}

    def item(identity, status, reason, refs, destination=''):
        return {'payment_id': identity, 'account': masked(destination), 'status': status,
                'reasons': [reason], 'sources': refs}

    def index(role, field):
        result = defaultdict(list)
        for i, row in enumerate(data.get(role, [])):
            result[row[field]].append((i, row))
        return result

    if 'settlement' in enabled:
        receipts, instructions = index('bank_receipts', 'payment_id'), index('bank_file', 'payment_id')
        for i, p in enumerate(data['payments']):
            refs = [citation('payments', i)]
            status, reason = 'GAP', 'Supply one final bank instruction and one bank execution receipt for this payment.'
            actual, expected = receipts[p['payment_id']], instructions[p['payment_id']]
            if len(actual) > 1 or len(expected) > 1:
                status, reason = 'REVIEW', 'Duplicate bank instruction or execution receipt; reconcile before accepting settlement.'
            elif actual and expected:
                ai, receipt = actual[0]
                ei, instruction = expected[0]
                refs += [citation('bank_receipts', ai), citation('bank_file', ei)]
                try:
                    differences = [f for f in ('client_ref', 'beneficiary', 'account', 'amount', 'currency')
                                   if normalized(f, receipt[f]) != normalized(f, instruction[f])]
                    instant(receipt['executed_at'])
                    instant(instruction['submitted_at'])
                    if instant(receipt['executed_at']) < instant(instruction['submitted_at']):
                        differences.append('execution before submission')
                    state = receipt['status'].casefold()
                    if not receipt['receipt_id']:
                        raise ValueError('Missing receipt identifier')
                    if differences or state in ('failed', 'rejected', 'reversed'):
                        status, reason = 'REVIEW', 'Execution requires review: ' + ', '.join(differences + ([state] if state != 'settled' else []))
                    elif state != 'settled':
                        reason = 'Receipt does not explicitly record settled status.'
                    else:
                        status, reason = 'MATCH', 'Supplied settled receipt matches the final bank instruction and recorded time order.'
                except ValueError as exc:
                    reason = 'Execution fields cannot be validated: ' + str(exc)
            output['settlement'].append(item(p['payment_id'], status, reason, refs, p['account']))
        current_ids = {p['payment_id'] for p in data['payments']}
        receipt_ids = Counter(r['receipt_id'] for r in data.get('bank_receipts', []))
        for i, r in enumerate(data.get('bank_receipts', [])):
            if r['payment_id'] not in current_ids or (r['receipt_id'] and receipt_ids[r['receipt_id']] > 1):
                output['settlement'].append(item(r['payment_id'] or '(missing ID)', 'REVIEW',
                    'Receipt is outside the current payment list or reuses a receipt identifier.', [citation('bank_receipts', i)], r['account']))

    if 'obligation' in enabled:
        fields = ('authority_id', 'country', 'taxpayer_id', 'tax_period', 'assessment_ref')
        def obligation(row):
            return tuple(row.get(f, '') for f in fields)
        current = defaultdict(list)
        for i, p in enumerate(data['payments']):
            if p['purpose'].casefold() == 'tax':
                current[obligation(p)].append((i, p))
        for key, group in current.items():
            first = group[0][1]
            identity = first['payment_id'] + (' + related payments' if len(group) > 1 else '')
            refs = [citation('payments', i) for i, _ in group][:20]
            entries = [(i, r) for i, r in enumerate(data.get('tax_register', [])) if obligation(r) == key]
            status, reason = 'GAP', 'Supply a unique obligation register entry with authorized_amount and a settlement-history file.'
            if all(key) and len(entries) == 1 and 'tax_settlements' in data:
                ri, register = entries[0]
                refs.append(citation('tax_register', ri))
                history = [(i, r) for i, r in enumerate(data['tax_settlements']) if obligation(r) == key and r['status'].casefold() == 'settled']
                refs += [citation('tax_settlements', i) for i, _ in history][:20]
                try:
                    if any(obligation(r) == key and r['status'].casefold() not in ('settled', 'failed', 'rejected') for r in data['tax_settlements']):
                        raise ValueError('Prior settlement status is unresolved')
                    cap = money(register.get('authorized_amount', ''))
                    currency = normalized('currency', register['currency'])
                    current_ids = {r['payment_id'] for _, r in group}
                    if any(normalized('currency', r['currency']) != currency for _, r in group + history):
                        raise ValueError('Currency differs from obligation register')
                    prior_ids = [r['payment_id'] for _, r in history]
                    if any(not identity for identity in prior_ids) or len(prior_ids) != len(set(prior_ids)):
                        status, reason = 'REVIEW', 'Historical settlement identifiers are missing or duplicated.'
                    elif current_ids.intersection(prior_ids):
                        status, reason = 'REVIEW', 'A requested payment is already marked settled for this obligation.'
                    else:
                        requested = sum((money(r['amount']) for _, r in group), Decimal(0))
                        settled = sum((money(r['amount']) for _, r in history), Decimal(0))
                        combined = requested + settled
                        status = 'REVIEW' if combined > cap else 'MATCH'
                        reason = f'{currency}: requested {requested}, previously settled {settled}, combined {combined}, supplied authorized amount {cap}. This compares supplied amounts; it does not calculate tax liability.'
                except ValueError as exc:
                    reason = 'Cannot establish obligation balance: ' + str(exc)
            output['obligation'].append(item(identity, status, reason, refs, first['account']))
        if not current:
            output['obligation'].append(item('Tax obligations', 'NOT_APPLICABLE', 'No payment is marked as tax.', []))

    if 'batch' in enabled:
        groups, controls = defaultdict(list), defaultdict(list)
        for i, row in enumerate(data.get('bank_file', [])):
            groups[(row.get('batch_id', ''), row['currency'].upper())].append((i, row))
        for i, row in enumerate(data.get('batch_controls', [])):
            controls[(row['batch_id'], row['currency'].upper())].append((i, row))
        for batch_key in sorted(set(groups) | set(controls)):
            batch_id, currency = batch_key
            rows, expected = groups[batch_key], controls[batch_key]
            refs = [citation('bank_file', i) for i, _ in rows][:20] + [citation('batch_controls', i) for i, _ in expected][:2]
            status, reason = 'GAP', 'Supply batch_id on final instructions and a unique control total for this batch/currency.'
            if len(expected) > 1:
                status, reason = 'REVIEW', 'Duplicate batch control records for the same batch and currency.'
            elif batch_id and len(expected) == 1:
                try:
                    count_text = expected[0][1]['expected_count']
                    if not count_text.isdigit():
                        raise ValueError('Expected count must be a nonnegative integer')
                    count, total = int(count_text), money(expected[0][1]['expected_total'])
                    amount = sum((money(r['amount']) for _, r in rows), Decimal(0))
                    normalized('currency', currency)
                    duplicate_ids = len({r['payment_id'] for _, r in rows}) != len(rows)
                    status = 'MATCH' if len(rows) == count and amount == total and not duplicate_ids else 'REVIEW'
                    reason = f'Batch {batch_id}, {currency}: {len(rows)} instructions / expected {count}; total {amount} / expected {total}.'
                    if duplicate_ids:
                        reason += ' Duplicate payment identifiers are present.'
                except ValueError as exc:
                    reason = 'Invalid batch evidence: ' + str(exc)
            output['batch'].append(item(batch_id or '(missing batch ID)', status, reason, refs))
        if not output['batch']:
            output['batch'].append(item('Bank batch', 'GAP', 'Supply final bank instructions and independent batch control totals.', []))

    if 'refund' in enabled:
        funding = index('original_funding', 'original_payment_id')
        refunds = data.get('refund_instructions', [])
        refund_ids = Counter(r['refund_id'] for r in refunds)
        for i, r in enumerate(refunds):
            originals = funding[r['original_payment_id']]
            refs = [citation('refund_instructions', i)]
            status, reason = 'GAP', 'Supply one original funding record for this refund.'
            if not r['refund_id'] or refund_ids[r['refund_id']] > 1 or len(originals) > 1:
                status, reason = 'REVIEW', 'Missing/duplicate refund identifier or ambiguous original funding record.'
            elif len(originals) == 1:
                oi, original = originals[0]
                refs.append(citation('original_funding', oi))
                try:
                    differences = []
                    if normalized('account', r['account']) != normalized('account', original['payer_account']):
                        differences.append('refund destination differs from original payer account')
                    if normalized('client_ref', r['client_ref']) != normalized('client_ref', original['client_ref']):
                        differences.append('client reference')
                    currency = normalized('currency', original['currency'])
                    related = [v for v in refunds if v['original_payment_id'] == r['original_payment_id']]
                    if any(normalized('currency', v['currency']) != currency for v in related):
                        differences.append('refund currency')
                        total = None
                    else:
                        total = sum((money(v['amount']) for v in related), Decimal(0))
                    paid = money(original['amount'])
                    if total is not None and total > paid:
                        differences.append('combined supplied refunds exceed original funding')
                    status = 'REVIEW' if differences else 'MATCH'
                    reason = 'Refund mismatch: ' + ', '.join(differences) if differences else f'Refund destination and client match original funding; supplied refunds total {total} of {paid} {currency}. Historical refunds outside the upload are not assessed.'
                except ValueError as exc:
                    reason = 'Invalid refund/funding evidence: ' + str(exc)
            output['refund'].append(item(r['refund_id'] or '(missing refund ID)', status, reason, refs, r['account']))
        if not refunds:
            output['refund'].append(item('Refunds', 'GAP', 'Supply refund instructions and original funding records.', []))
    return output
