import copy
import json
from pathlib import Path
import pytest
from app.payment_checks import evaluate, parse_rows

EXAMPLES = Path(__file__).parents[1] / 'fixtures' / 'payments'


@pytest.fixture
def records():
    return {p.stem: parse_rows(p.read_bytes(), p.name, p.stem) for p in EXAMPLES.glob('*.csv')}


def post_review(client, records, key='payment-test', workflow='all'):
    return client.post('/payment-reviews', data={'title': 'Synthetic payment review', 'workflow': workflow},
        files={role: (role + '.json', json.dumps(rows).encode(), 'application/json') for role, rows in records.items()},
        headers={'Idempotency-Key': key})


def test_expected_checks_and_exact_amounts(records):
    result = evaluate(records)
    assert result['payment_count'] == 3
    assert result['summary']['counts']['REVIEW'] == 6
    tax, integrity, collision = [result['checks'][key]['items'] for key in ('tax', 'integrity', 'collision')]
    assert [r['status'] for r in tax] == ['MATCH', 'REVIEW', 'NOT_APPLICABLE']
    assert [r['status'] for r in integrity] == ['MATCH', 'REVIEW', 'MATCH']
    assert collision[2]['status'] == 'REVIEW' and collision[2]['distinct_client_count'] == 2
    records['bank_file'][0]['amount'] = '1250.0000'
    assert evaluate(records, 'integrity')['checks']['integrity']['items'][0]['status'] == 'MATCH'
    records['bank_file'][0]['amount'] = '1250.0001'
    assert evaluate(records, 'integrity')['checks']['integrity']['items'][0]['status'] == 'REVIEW'


def test_missing_evidence_is_not_a_pass(records):
    result = evaluate({'payments': records['payments']})
    assert result['checks']['tax']['items'][0]['status'] == 'GAP'
    assert result['checks']['integrity']['summary']['status'] == 'GAP'
    assert result['checks']['collision']['items'][0]['status'] == 'GAP'


def test_ambiguous_register_and_invalid_dates(records):
    records['tax_register'].append(copy.deepcopy(records['tax_register'][0]))
    assert evaluate(records, 'tax')['checks']['tax']['items'][0]['status'] == 'GAP'
    records['tax_register'].pop()
    records['payments'][0]['scheduled_date'] = 'not a date'
    assert evaluate(records, 'tax')['checks']['tax']['items'][0]['status'] == 'GAP'


def test_integrity_rejects_expired_duplicate_unapproved_and_orphan_instructions(records):
    records['bank_file'][0]['submitted_at'] = '2027-01-01T10:00:00Z'
    assert evaluate(records, 'integrity')['checks']['integrity']['items'][0]['status'] == 'REVIEW'
    records['bank_file'].append(copy.deepcopy(records['bank_file'][0]))
    assert evaluate(records, 'integrity')['checks']['integrity']['items'][0]['status'] == 'REVIEW'
    records['bank_file'][-1]['payment_id'] = 'UNEXPECTED'
    records['approvals'][2]['status'] = 'pending'
    items = evaluate(records, 'integrity')['checks']['integrity']['items']
    assert items[2]['status'] == 'REVIEW' and items[-1]['payment_id'] == 'UNEXPECTED'
    assert items[-1]['status'] == 'REVIEW'


@pytest.mark.parametrize('amount', ['NaN', '-1', '0', '1e999', 'Infinity', '1.000001'])
def test_bad_amounts_and_naive_times_never_pass(records, amount):
    records['bank_file'][0]['amount'] = amount
    records['approvals'][0]['approved_at'] = '2026-11-28T10:00:00'
    assert evaluate(records, 'integrity')['checks']['integrity']['items'][0]['status'] == 'GAP'


def test_collision_exceptions_and_no_peer_identity(records):
    assert evaluate(records, 'collision')['checks']['collision']['items'][2]['status'] == 'REVIEW'
    records['shared_accounts'].append({'account': records['payments'][2]['account'], 'reason': 'Expected central treasury destination'})
    result = evaluate(records, 'collision')
    assert result['checks']['collision']['items'][2]['status'] == 'MATCH'
    assert 'client-private-peer' not in json.dumps(result)
    assert records['payments'][2]['account'] not in json.dumps(result)


def test_duplicate_payment_and_malformed_upload_rejected(client, records):
    records['payments'].append(copy.deepcopy(records['payments'][0]))
    assert post_review(client, records).status_code == 422
    assert client.post('/payment-reviews', data={'title': 'bad'}, headers={'Idempotency-Key': 'bad'},
                       files={'payments': ('bad.csv', b'payment_id,account\na,1,extra', 'text/csv')}).status_code == 422


def test_saved_review_idempotency_sources_privacy_and_case_isolation(client, records):
    response = post_review(client, records)
    assert response.status_code == 201, response.text
    saved = response.json()
    assert len(saved['sources']) == 11 and saved['result']['rule_version'] == 'payment-checks-v2'
    assert 'client-private-peer' not in response.text
    assert post_review(client, records).json()['id'] == saved['id']
    records['bank_file'][0]['amount'] = '1400'
    assert post_review(client, records).status_code == 409
    assert client.get(f"/payment-reviews/{saved['id']}").json() == saved
    assert client.get('/payment-reviews').json()['items'][0]['id'] == saved['id']
    assert client.get('/incidents').json()['items'] == []
    preview = client.get(f"/payment-reviews/{saved['id']}/sources/payments/rows/1").json()
    assert preview['values']['account'].startswith('••••')
    peer = client.get(f"/payment-reviews/{saved['id']}/sources/beneficiary_history/rows/1").json()
    assert 'client_ref' not in peer['values']
    assert client.get(f"/payment-reviews/{saved['id']}/sources/payments/rows/0").status_code == 404
    assert client.get('/payment-reviews/00000000-0000-0000-0000-000000000000/sources/payments/rows/1').status_code == 404


def test_workflow_selection_and_upload_limits(client, records):
    response = post_review(client, records, workflow='tax')
    assert response.status_code == 201 and list(response.json()['result']['checks']) == ['tax']
    response = client.post('/payment-reviews', headers={'Idempotency-Key': 'large'},
                          files={'payments': ('large.csv', b'x' * 1_048_577, 'text/csv')})
    assert response.status_code == 413
    assert post_review(client, records, key='other', workflow='not-a-workflow').status_code == 422


def test_execution_requires_settled_unique_receipt_and_matching_instruction(records):
    records['bank_receipts'][0]['status'] = 'pending'
    assert evaluate(records, 'settlement')['checks']['settlement']['items'][0]['status'] == 'GAP'
    records['bank_receipts'][0]['status'] = 'failed'
    assert evaluate(records, 'settlement')['checks']['settlement']['items'][0]['status'] == 'REVIEW'
    records['bank_receipts'][0]['status'] = 'settled'
    records['bank_receipts'][0]['receipt_id'] = records['bank_receipts'][1]['receipt_id']
    assert any('reuses' in r['reasons'][0] for r in evaluate(records, 'settlement')['checks']['settlement']['items'])


def test_obligation_counts_prior_settlements_and_prevents_repayment(records):
    items = evaluate(records, 'obligation')['checks']['obligation']['items']
    assert items[0]['status'] == 'REVIEW' and 'combined 1550.00' in items[0]['reasons'][0]
    records['tax_settlements'][0]['payment_id'] = 'PAY-100'
    assert 'already marked settled' in evaluate(records, 'obligation')['checks']['obligation']['items'][0]['reasons'][0]
    records['tax_settlements'][0]['status'] = 'pending'
    assert evaluate(records, 'obligation')['checks']['obligation']['items'][0]['status'] == 'GAP'
    records.pop('tax_settlements')
    assert evaluate(records, 'obligation')['checks']['obligation']['items'][0]['status'] == 'GAP'


def test_duplicate_json_keys_are_rejected():
    with pytest.raises(ValueError, match='Duplicate JSON keys'):
        parse_rows(b'[{"payment_id":"a","payment_id":"b"}]', 'payments.json', 'payments')


def test_batch_separates_currencies_and_catches_duplicate_or_missing_controls(records):
    assert evaluate(records, 'batch')['checks']['batch']['summary']['status'] == 'MATCH'
    records['bank_file'][0]['currency'] = 'USD'
    items = evaluate(records, 'batch')['checks']['batch']['items']
    assert len(items) == 2 and {r['status'] for r in items} == {'GAP', 'REVIEW'}
    records['bank_file'][0]['currency'] = 'INR'
    records['batch_controls'].append(copy.deepcopy(records['batch_controls'][0]))
    assert evaluate(records, 'batch')['checks']['batch']['items'][0]['status'] == 'REVIEW'


def test_refund_combined_limit_and_payer_destination(records):
    items = evaluate(records, 'refund')['checks']['refund']['items']
    assert [r['status'] for r in items] == ['MATCH', 'REVIEW']
    extra = copy.deepcopy(records['refund_instructions'][0])
    extra.update(refund_id='REF-NEW', amount='450.00')
    records['refund_instructions'].append(extra)
    assert 'exceed original funding' in evaluate(records, 'refund')['checks']['refund']['items'][0]['reasons'][0]


@pytest.mark.parametrize('workflow', ['settlement', 'obligation', 'batch', 'refund'])
def test_new_workflow_api_and_masked_funding(client, records, workflow):
    response = post_review(client, records, workflow=workflow)
    assert response.status_code == 201, response.text
    body = response.json()
    assert list(body['result']['checks']) == [workflow]
    preview = client.get(f"/payment-reviews/{body['id']}/sources/original_funding/rows/1").json()
    assert preview['values']['payer_account'].startswith('••••')
