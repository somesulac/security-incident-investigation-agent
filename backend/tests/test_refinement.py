import json
from unittest.mock import MagicMock
from sqlalchemy import select, func
from app.config import settings
from app.db import Session
from app.models import Incident, Job
from app.provider import FakeProvider, OpenAIProvider
from app.schemas import RefineOutput


def test_refinement_preview_does_not_create_incident_or_job(client):
    response = client.post('/alerts/refine', json={'description': '  Someone downloaded customer data.  '})
    assert response.status_code == 200
    result = response.json()
    assert result['provider'] == 'fake' and result['model'] == 'deterministic-test'
    assert 'Someone downloaded customer data.' in result['refined_alert']
    assert result['suggested_evidence']
    with Session() as session:
        assert session.scalar(select(func.count()).select_from(Incident)) == 0
        assert session.scalar(select(func.count()).select_from(Job)) == 0
    full = 'a' * 5000
    assert client.post('/alerts/refine', json={'description': full}).json()['refined_alert'] == full


def test_refinement_validation_configuration_and_failure(client, monkeypatch):
    for payload in ({'description': ' '}, {'description': 'a' * 5001}, {'description': 'valid', 'files': []}):
        assert client.post('/alerts/refine', json=payload).status_code == 422
    def broken(self, description):
        raise ValueError('private-provider-detail')
    monkeypatch.setattr(FakeProvider, 'refine', broken)
    response = client.post('/alerts/refine', json={'description': 'Review access'})
    assert response.status_code == 502 and 'private-provider-detail' not in response.text
    monkeypatch.setattr(settings(), 'provider', 'openai')
    monkeypatch.setattr(settings(), 'openai_api_key', '')
    assert client.post('/alerts/refine', json={'description': 'Review access'}).status_code == 503


def test_openai_refinement_structured_contract(monkeypatch):
    import openai
    output = RefineOutput(refined_alert='Review the reported database access.', suggested_evidence=['Database audit logs'])
    client = MagicMock()
    client.responses.parse.return_value.output_parsed = output
    factory = MagicMock()
    factory.return_value.__enter__.return_value = client
    monkeypatch.setattr(openai, 'OpenAI', factory)
    description = 'pleassssse chek analyst_100 in custmer_audit.csv on 2026-11-11 for unusal activity'
    assert OpenAIProvider().refine(description) == output
    args = client.responses.parse.call_args.kwargs
    assert args['text_format'] is RefineOutput and args['store'] is False
    assert json.loads(args['input']) == {'description': description}
    assert 'UNTRUSTED' in args['instructions'] and 'Do not add facts' in args['instructions']
    assert 'Correct spelling' in args['instructions'] and 'pleassssse' in args['instructions']
    assert 'filenames (even misspelled filenames)' in args['instructions']
    assert 'numbers, uncertainty and meaning exactly' in args['instructions']
    assert factory.call_args.kwargs['max_retries'] == 0 and factory.call_args.kwargs['timeout'] <= 20
