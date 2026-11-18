import json
from pathlib import Path
from types import SimpleNamespace
import pytest
from sqlalchemy import select
from app.config import settings
from app.db import Session
from app.models import Run
from app.grounding import account_focus, facts, verified_summary, GroundingError
from app.parsing import parse
from app.provider import FakeProvider, validate_output, validate_chat_output, validate_report, grounding_repair_message
from app.schemas import ChatOutput
from test_backend import create, upload, run, drain, result


def targeted_case(client):
    description = ('Please carefully review the supplied customer database records and supporting logs, '
                   'verify approval and login context, and tell me about analyst_100.')
    incident = client.post('/incidents', json={'description': description}).json()['id']
    rows = ['timestamp,account,system,action,outcome,record_count']
    rows += ['2026-11-11T08:00:00Z,analyst_001,customer_db,SELECT,success,1'] * 190
    rows += ['2026-11-11T10:00:00Z,analyst_100,customer_db,SELECT,success,10'] * 10
    upload(client, incident, 'reads.csv', ('\n'.join(rows) + '\n').encode())
    upload(client, incident, 'exports.json', json.dumps([{'timestamp':'2026-11-11T14:00:00Z',
        'account':'analyst_100','system':'customer_db','action':'EXPORT','record_count':777,
        'bytes':7770,'approval':'not approved','outcome':'success'}]).encode())
    upload(client, incident, 'login.json', json.dumps([{'timestamp':'2026-11-11T09:00:00Z',
        'account':'analyst_100','system':'customer_db','action':'LOGIN','outcome':'failed'}]).encode())
    run_id = run(client, incident)
    drain()
    saved = result(client, incident, run_id)
    assert saved['status'] == 'COMPLETED', saved['error']
    with Session() as session:
        manifest = session.get(Run, run_id).manifest
    return incident, run_id, saved, manifest


def test_late_named_account_gets_complete_counts_exports_logins_and_scoped_citations(client):
    incident, run_id, saved, manifest = targeted_case(client)
    focus = manifest['focus']
    assert focus['accounts'] == ['analyst_100']
    values = focus['account_summaries']['analyst_100']
    assert values['event_count'] == 12 and manifest['aggregates']['event_count'] == 202
    assert values['action_totals']['SELECT']['record_count_total'] == 100
    assert values['action_totals']['EXPORT']['record_count_total'] == 777
    assert values['failed_events'] == 1 and values['export_approval_counts']['not_approved'] == 1
    assert {'SELECT','EXPORT','LOGIN'} <= {event['action'] for event in manifest['evidence']}
    assert manifest['references']['aggregate:account:analyst_100']['filters']['account'] == 'analyst_100'
    summary = saved['result']['summary']
    assert 'analyst_100: 12 recorded events' in summary
    assert 'SELECT: 100 recorded records' in summary and 'EXPORT: 777 recorded records' in summary
    assert '1 not approved' in summary and 'real person' in summary
    assert saved['result']['summary_origin'] == 'calculated-evidence-v2'
    assert saved['result']['focus']['accounts'] == ['analyst_100']
    assert saved['result']['observed_time_range']['start'].startswith('2026-11-11T09:00:00')
    assert saved['prompt_version'] == 'investigation-v2-grounded'
    assert len(json.dumps(manifest)) <= settings().context_chars


@pytest.mark.parametrize('claim', [
    'There is no evidence of export activity for analyst_100.',
    'For analyst_100 all events were successful.',
    'All exports by analyst_100 were approved.',
    'The activity was unusual.',
    'analyst_100 read 987654321 records.',
    'analyst_999 exported customer records.',
    'There is no evidence in the provided data of any download or export by an unknown person using the analyst_100 account.',
])
def test_unsupported_model_claims_are_rejected_even_with_valid_citations(client, claim):
    _, _, _, manifest = targeted_case(client)
    output = FakeProvider().generate(manifest)
    output.summary = claim
    output.summary_refs = ['aggregate:activity','aggregate:account:analyst_100']
    with pytest.raises(GroundingError):
        validate_output(output, manifest)
    chat = ChatOutput(answer=claim,citation_refs=output.summary_refs,limitations=[],suggested_followups=[])
    with pytest.raises(GroundingError):
        validate_chat_output(chat, manifest)


def test_account_totals_cannot_borrow_a_different_scope(client):
    _, _, _, manifest = targeted_case(client)
    output = FakeProvider().generate(manifest)
    output.summary = 'analyst_100 performed 202 events.'
    output.summary_refs = ['aggregate:activity']
    with pytest.raises(GroundingError):
        validate_output(output, manifest)


def test_unknown_account_does_not_match_similar_identifier(client):
    _, _, _, manifest = targeted_case(client)
    events = [SimpleNamespace(account='analyst_100')]
    focus = account_focus(events, 'Review analyst_10')
    assert focus['accounts'] == [] and focus['unmatched_accounts'] == ['analyst_10']
    manifest['focus'] = focus
    summary, refs = verified_summary(manifest)
    assert 'No matching account records were found for analyst_10' in summary


def test_scope_and_negative_approval_are_not_misread(client):
    from app.grounding import check_claim
    _, _, _, manifest = targeted_case(client)
    ref = ['aggregate:account:analyst_100']
    check_claim('All exports for analyst_100 were not approved.', ref, manifest)
    manifest['focus']['account_summaries']['analyst_100']['failed_events'] = 0
    check_claim('All events were successful.', ref, manifest)
    hint = grounding_repair_message(GroundingError('claim_conflicts_with_calculated_evidence'))
    assert 'cannot identify the person' in hint and 'recorded exports' in hint


def test_report_omits_unverified_interpretations_after_one_repair(client, monkeypatch):
    from app.schemas import FindingOutput
    original = FakeProvider.generate
    calls = []
    def bad_interpretation(self, manifest, repair=None):
        calls.append(repair)
        output = original(self, manifest, repair)
        output.summary = 'The activity was malicious.'  # Never used as the published summary.
        output.findings.append(FindingOutput(title='Unsupported conclusion', claim='The activity was malicious.',
            classification='observation', explanation='', citation_refs=['aggregate:activity'], limitations=[]))
        return output
    monkeypatch.setattr(FakeProvider, 'generate', bad_interpretation)
    _, _, saved, manifest = targeted_case(client)
    assert len(calls) == 2 and calls[1]
    output = saved['result']
    assert output['grounding']['filtered_findings'] == 1
    assert len(output['findings']) == 1 and 'Unsupported conclusion' not in str(output['findings'])
    assert 'was malicious' not in output['summary']
    assert any('omitted' in gap for gap in output['evidence_gaps'])
    raw = original(FakeProvider(), manifest)
    raw.findings[0].claim = 'The activity was malicious.'
    partial, count = validate_report(raw, manifest, allow_partial=True)
    assert count == 1 and partial.findings[0].title == 'Calculated activity totals'


def test_large_fixture_account_totals_match_independent_expected_values():
    directory = Path(__file__).parents[1] / 'fixtures' / 'large'
    expected = json.loads((directory / 'expected_totals.json').read_text())
    events = []
    for filename in expected['files']:
        rows, rejected, _ = parse((directory / filename).read_bytes(), Path(filename).suffix[1:])
        assert not rejected
        events.extend(SimpleNamespace(**row) for row in rows)
    focus = account_focus(events, 'Please check the provided logs carefully for the named account analyst_100 and its downloads')
    assert focus['accounts'] == ['analyst_100']
    result = facts([event for event in events if event.account == 'analyst_100'])
    assert result['action_totals']['SELECT']['record_count_total'] == expected['per_account']['analyst_100']['select_records']
    assert result['action_totals']['EXPORT']['record_count_total'] == expected['per_account']['analyst_100']['export_records']
    assert facts(events)['event_count'] == expected['event_count']


def test_main_instance_blocks_fake_provider(client, monkeypatch):
    incident = create(client)
    upload(client, incident)
    monkeypatch.setattr(settings(), 'app_instance', 'investigation-ui-check')
    assert client.get('/health/ready').status_code == 503
    response = client.post(f'/incidents/{incident}/investigations', json={})
    assert response.status_code == 503 and 'main application requires OpenAI' in response.text
