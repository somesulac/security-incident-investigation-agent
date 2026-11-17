import os
import time
from sqlalchemy import select
from app import worker
from app.assistant_control import assistant_enabled, set_assistant_enabled, pause_file, main
from app.db import Session
from app.models import ChatTurn
from app.provider import FakeProvider
from test_backend import drain, run, result
from test_conversation import ready_run, send, endpoint


def test_pause_blocks_new_calls_preserves_history_and_investigations(client):
    incident, run_id = ready_run(client)
    send(client, incident, run_id, key='completed')
    drain()
    before = client.get(endpoint(incident, run_id)).json()['items']
    set_assistant_enabled(False)
    assert client.get('/assistant/status').json() == {'enabled': False}
    history = client.get(endpoint(incident, run_id)).json()
    assert history['items'] == before and not history['can_chat'] and not history['assistant_enabled']
    assert send(client, incident, run_id, key='new').json()['error']['code'] == 'assistant_paused'
    assert send(client, incident, run_id, key='completed').status_code == 202  # Safe replay, no new call.
    assert client.post('/alerts/refine', json={'description': 'Review access'}).status_code == 409
    second = run(client, incident)
    drain()
    assert result(client, incident, second)['status'] == 'COMPLETED'
    assert client.get('/health/ready').status_code == 200
    set_assistant_enabled(True)
    assert client.get(endpoint(incident, run_id)).json()['can_chat']
    assert send(client, incident, run_id, key='resumed').status_code == 202
    drain()
    assert client.get(endpoint(incident, run_id)).json()['items'][-1]['status'] == 'COMPLETED'


def test_queued_reply_cancelled_without_provider_call(client, monkeypatch):
    incident, run_id = ready_run(client)
    send(client, incident, run_id)
    def unexpected(*args, **kwargs):
        raise AssertionError('Paused assistant must not call the provider')
    monkeypatch.setattr(FakeProvider, 'converse', unexpected)
    set_assistant_enabled(False)
    drain()
    turn = client.get(endpoint(incident, run_id)).json()['items'][0]
    assert turn['status'] == 'FAILED' and turn['error']['code'] == 'assistant_paused'


def test_paused_assistant_preserves_openai_investigation_analysis(client, monkeypatch):
    from unittest.mock import MagicMock
    import openai
    from app.config import settings
    from app.schemas import ModelOutput, FindingOutput
    from test_backend import create, upload

    cfg = settings()
    monkeypatch.setattr(cfg, 'provider', 'openai')
    monkeypatch.setattr(cfg, 'enable_fake_provider', False)
    monkeypatch.setattr(cfg, 'openai_api_key', 'test-key-not-real')
    summary = ('analyst_07 performed a SELECT on customer_db with 123 explicitly recorded '
               'records. Expected business use cannot be established without additional context.')
    output = ModelOutput(title='Customer database access review', summary=summary,
        summary_refs=['aggregate:activity'], findings=[FindingOutput(
            title='Database access recorded', claim='One SELECT event records 123 records.',
            classification='observation', explanation='Based on the supplied audit event.',
            citation_refs=['aggregate:activity'], limitations=['No historical baseline was supplied.'])],
        evidence_gaps=['Historical access baseline'], next_steps=['Verify the business purpose.'])
    sdk = MagicMock()
    sdk.responses.parse.return_value.output_parsed = output
    factory = MagicMock()
    factory.return_value.__enter__.return_value = sdk
    monkeypatch.setattr(openai, 'OpenAI', factory)
    def unexpected(*args, **kwargs):
        raise AssertionError('Assistant pause must not switch investigations to the fake provider')
    monkeypatch.setattr(FakeProvider, 'generate', unexpected)

    incident = create(client)
    upload(client, incident)
    set_assistant_enabled(False)
    run_id = run(client, incident)
    drain()
    completed = result(client, incident, run_id)
    assert completed['status'] == 'COMPLETED' and completed['provider'] == 'openai'
    assert 'analyst_07: 1 recorded events (1 SELECT)' in completed['result']['summary']
    assert 'SELECT: 123 recorded records' in completed['result']['summary']
    assert completed['result']['summary_origin'] == 'calculated-evidence-v2'
    assert completed['result']['summary_citations'][0]['kind'] == 'aggregate'
    assert not client.get(endpoint(incident, run_id)).json()['can_chat']
    assert client.post('/alerts/refine', json={'description': 'Review access'}).status_code == 409
    sdk.responses.parse.assert_called_once()
    assert sdk.responses.parse.call_args.kwargs['text_format'] is ModelOutput


def test_pause_during_call_allows_result_but_blocks_repair(client, monkeypatch):
    incident, run_id = ready_run(client)
    original = FakeProvider.converse
    def in_flight(self, context, repair=None):
        set_assistant_enabled(False)
        return original(self, context, repair)
    monkeypatch.setattr(FakeProvider, 'converse', in_flight)
    send(client, incident, run_id)
    drain()
    assert client.get(endpoint(incident, run_id)).json()['items'][0]['status'] == 'COMPLETED'
    set_assistant_enabled(True)
    called = []
    def needs_repair(self, context, repair=None):
        called.append(True)
        set_assistant_enabled(False)
        raise ValueError('invalid output')
    monkeypatch.setattr(FakeProvider, 'converse', needs_repair)
    send(client, incident, run_id, key='no-repair')
    drain()
    assert len(called) == 1
    with Session() as session:
        turn = session.scalar(select(ChatTurn).where(ChatTurn.idempotency_key == 'no-repair'))
        assert turn.error['code'] == 'assistant_paused'


def test_control_cli_is_idempotent_and_flag_survives_cleanup(client, monkeypatch, capsys):
    for action in ('stop', 'stop', 'status'):
        monkeypatch.setattr('sys.argv', ['assistant-control', action])
        main()
    assert 'SIIA assistant: paused' in capsys.readouterr().out
    assert not assistant_enabled()
    old = time.time() - 172800
    os.utime(pause_file(), (old, old))
    worker.reconcile_storage()
    assert not assistant_enabled()
    for action in ('start', 'start'):
        monkeypatch.setattr('sys.argv', ['assistant-control', action])
        main()
    assert assistant_enabled()
