import copy
import json
from unittest.mock import MagicMock
import pytest
from sqlalchemy import select
from app import worker
from app.db import Session
from app.config import settings
from app.models import PaymentChatTurn
from app.provider import FakeProvider, OpenAIProvider
from app.schemas import ChatOutput
from app.assistant_control import set_assistant_enabled
from app.payment_conversation import validate_reply
from test_payment_reviews import records, post_review


def send(client, review, key='question-1', message='Why is PAY-102 flagged?', focus='settlement'):
    return client.post(f'/payment-reviews/{review}/chat', json={'message':message,'focus':focus}, headers={'Idempotency-Key':key})


def drain():
    for _ in range(20):
        if not worker.work_once():
            return
    raise AssertionError('Worker did not drain')


def test_scoped_conversation_calculations_citations_history_and_immutable_results(client, records):
    review = post_review(client, records).json()
    rid = review['id']
    created = send(client, rid)
    assert created.status_code == 202
    assert send(client, rid).json()['id'] == created.json()['id']
    assert send(client, rid, message='Different').status_code == 409
    assert send(client, rid, key='busy').status_code == 409
    drain()
    history = client.get(f'/payment-reviews/{rid}/chat').json()
    turn = history['items'][0]
    assert turn['status'] == 'COMPLETED', turn
    assert '100.00' in turn['reply']['answer']
    assert '800.00' in turn['reply']['answer'] and '700.00' in turn['reply']['answer']
    assert 'context' not in turn and 'client-private-peer' not in json.dumps(turn)
    assert 'PAY000333' not in json.dumps(turn)
    assert turn['reply']['citations'][0]['sources']
    assert send(client, rid, key='second', message='Which records support that?').status_code == 202
    drain()
    history = client.get(f'/payment-reviews/{rid}/chat').json()
    assert history['items'][1]['reply']['history_turns_included'] == 1
    assert client.get(f'/payment-reviews/{rid}').json() == review
    other = post_review(client, records, key='second-review').json()['id']
    assert client.get(f'/payment-reviews/{other}/chat').json()['items'] == []


def test_invalid_focus_pause_config_and_unknown_review(client, records, monkeypatch):
    rid = post_review(client, records, workflow='settlement').json()['id']
    assert send(client, rid, focus='tax').status_code == 422
    assert send(client, rid, message=' ').status_code == 422
    assert send(client, '00000000-0000-0000-0000-000000000000').status_code == 404
    set_assistant_enabled(False)
    assert send(client, rid).status_code == 409
    assert client.get(f'/payment-reviews/{rid}/chat').json()['assistant_enabled'] is False
    set_assistant_enabled(True)
    monkeypatch.setattr(settings(), 'provider', 'openai')
    monkeypatch.setattr(settings(), 'openai_api_key', '')
    assert send(client, rid).status_code == 503


def test_queued_assistant_pause_and_provider_errors_do_not_change_results(client, records, monkeypatch):
    review = post_review(client, records).json()
    send(client, review['id'])
    set_assistant_enabled(False)
    drain()
    assert client.get(f"/payment-reviews/{review['id']}/chat").json()['items'][0]['status'] == 'FAILED'
    set_assistant_enabled(True)
    def invalid(self, context, repair=None):
        return ChatOutput(answer='Unsupported claim',citation_refs=['foreign-review'],limitations=[],suggested_followups=[])
    monkeypatch.setattr(FakeProvider, 'payment_converse', invalid)
    send(client, review['id'], key='bad')
    drain()
    assert client.get(f"/payment-reviews/{review['id']}/chat").json()['items'][1]['status'] == 'FAILED'
    assert client.get(f"/payment-reviews/{review['id']}").json() == review


def test_claim_guard_and_context_excludes_other_review(client, records):
    rid = post_review(client, records).json()['id']
    send(client, rid)
    drain()
    with Session() as session:
        turn = session.scalar(select(PaymentChatTurn).where(PaymentChatTurn.review_id == rid))
        context = copy.deepcopy(turn.context)
    assert context['review_id'] == rid
    key = next(k for k in context['references'] if k != 'summary')
    with pytest.raises(ValueError):
        validate_reply(ChatOutput(answer='Difference 999999999',citation_refs=[key],limitations=[],suggested_followups=[]),context)
    with pytest.raises(ValueError):
        validate_reply(ChatOutput(answer='This is confirmed fraud',citation_refs=[key],limitations=[],suggested_followups=[]),context)


def test_payment_openai_structured_contract(monkeypatch):
    sdk = MagicMock()
    expected = ChatOutput(answer='Explain the saved mismatch.',citation_refs=['summary'],limitations=[],suggested_followups=[])
    sdk.__enter__.return_value.responses.parse.return_value.output_parsed = expected
    monkeypatch.setattr('openai.OpenAI', lambda **kwargs: sdk)
    assert OpenAIProvider().payment_converse({'references':{'summary':{}}}) == expected
    call = sdk.__enter__.return_value.responses.parse.call_args.kwargs
    assert call['store'] is False and call['text_format'] is ChatOutput


def test_authentication_failure_is_clear_and_terminal(client, records, monkeypatch):
    rid = post_review(client, records).json()['id']
    def rejected(self, context, repair=None):
        raise type('AuthenticationError', (Exception,), {})('Do not persist provider detail')
    monkeypatch.setattr(FakeProvider, 'payment_converse', rejected)
    send(client, rid)
    drain()
    turn = client.get(f'/payment-reviews/{rid}/chat').json()['items'][0]
    assert turn['status'] == 'FAILED' and turn['error']['code'] == 'provider_authentication_failed'
    assert 'Do not persist' not in json.dumps(turn)
