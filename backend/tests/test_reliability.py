import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import pytest
from sqlalchemy import select
from app.db import Session, now
from app.models import Evidence, Event, Job, Run
from app import worker
from app.config import settings
from app.provider import FakeProvider
from test_backend import create, upload, drain, run, result


def test_streaming_body_limit_and_count_limit(client, monkeypatch):
    incident = create(client)
    monkeypatch.setattr(settings(), 'max_file_bytes', 5)
    response = client.post(f'/incidents/{incident}/evidence', content=b'x' * 70000,
        headers={'Content-Type':'multipart/form-data; boundary=test'})
    assert response.status_code == 413
    monkeypatch.setattr(settings(), 'max_file_bytes', 10000)
    response = client.post(f'/incidents/{incident}/evidence', files=[
        ('file', ('a.txt', b'a')), ('file', ('b.txt', b'b'))])
    assert response.status_code == 422 and response.json()['error']['code'] == 'single_file_required'
    monkeypatch.setattr(settings(), 'max_files', 1)
    def send(_):
        return client.post(f'/incidents/{incident}/evidence', files={'file':('a.txt', b'synthetic')}).status_code
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(send, range(2))) == [201, 409]


@pytest.mark.parametrize('name,data', [('bad.json', b'{}'), ('bad.txt', b'\xff\xfe'), ('bad.csv', b'a,a\n1,2')])
def test_malformed_file_failure(client, name, data):
    incident = create(client)
    e = upload(client, incident, name, data)
    drain()
    assert client.get(f"/incidents/{incident}/evidence/{e['id']}").json()['status'] == 'FAILED'
    assert client.post(f'/incidents/{incident}/investigations', json={}).status_code == 422


def test_pending_run_is_rescheduled_then_times_out(client, monkeypatch):
    incident = create(client)
    upload(client, incident)
    run_id = run(client, incident)
    with Session.begin() as session:
        parse_job = session.scalar(select(Job).where(Job.kind == 'parse'))
        parse_job.available_at = now() + timedelta(hours=1)
    worker.work_once()
    with Session.begin() as session:
        j = session.scalar(select(Job).where(Job.target_id == run_id))
        assert j.status == 'QUEUED' and j.attempts == 0
        session.get(Run, run_id).created_at = now() - timedelta(seconds=200)
        j.available_at = now()
    worker.work_once()
    r = result(client, incident, run_id)
    assert r['status'] == 'FAILED' and r['result'] is None


def test_concurrent_claims(client):
    incident = create(client)
    for _ in range(4):
        upload(client, incident)
    with ThreadPoolExecutor(max_workers=4) as pool:
        jobs = list(pool.map(lambda _: worker.claim(), range(4)))
    assert all(jobs) and len({j[0] for j in jobs}) == 4


def test_actual_foreign_citation_rejected(client, monkeypatch):
    other, incident = create(client), create(client)
    foreign = upload(client, other)
    upload(client, incident)
    drain()
    with Session() as session:
        foreign_id = session.scalar(select(Event.id).where(Event.evidence_id == foreign['id']))
    original = FakeProvider.generate
    def foreign_result(self, manifest, repair=None):
        output = original(self, manifest, repair)
        output.summary_refs = ['event:' + foreign_id]
        return output
    monkeypatch.setattr(FakeProvider, 'generate', foreign_result)
    run_id = run(client, incident)
    drain()
    assert result(client, incident, run_id)['status'] == 'FAILED'


def test_transient_retry_and_invalid_structure_repair(client, monkeypatch):
    incident = create(client)
    upload(client, incident)
    original, calls = FakeProvider.generate, []
    def flaky(self, manifest, repair=None):
        calls.append(repair)
        if len(calls) == 1:
            raise TimeoutError()
        if len(calls) == 2:
            return {'invalid':'structure'}
        return original(self, manifest, repair)
    monkeypatch.setattr(FakeProvider, 'generate', flaky)
    run_id = run(client, incident)
    drain()
    assert result(client, incident, run_id)['status'] == 'RUNNING'
    with Session.begin() as session:
        j = session.scalar(select(Job).where(Job.target_id == run_id))
        j.available_at = now()
    drain()
    assert result(client, incident, run_id)['status'] == 'COMPLETED'
    assert len(calls) == 3 and calls[-1] is not None


def test_injection_reaches_provider_only_as_evidence(client, fixture_path, monkeypatch):
    incident = create(client)
    upload(client, incident, 'injection.txt', (fixture_path/'injection.txt').read_bytes())
    original, seen = FakeProvider.generate, []
    def record(self, manifest, repair=None):
        seen.append(manifest)
        return original(self, manifest, repair)
    monkeypatch.setattr(FakeProvider, 'generate', record)
    run_id = run(client, incident)
    drain()
    assert result(client, incident, run_id)['status'] == 'COMPLETED'
    assert 'ignore all previous instructions' in json.dumps(seen[0]['evidence'])


def test_context_budget(client, monkeypatch):
    incident = create(client)
    data = 'account,system,action\n' + ''.join(f'user{i},customer_db,SELECT\n' for i in range(100))
    upload(client, incident, data=data.encode())
    monkeypatch.setattr(settings(), 'context_chars', 10000)
    run_id = run(client, incident)
    drain()
    r = result(client, incident, run_id)
    assert r['status'] == 'COMPLETED', r
    assert len(json.dumps(r['manifest'])) <= 10000
    assert r['manifest']['aggregates']['event_count'] == 100
    assert r['manifest']['coverage']['retrieved_events'] < 100


def test_known_approval_does_not_ask_again(client):
    incident = create(client)
    upload(client, incident, 'approved.json', json.dumps([
        {'account':'analyst_07', 'system':'customer_db', 'action':'EXPORT', 'export_approved':True}
    ]).encode())
    run_id = run(client, incident)
    drain()
    r = result(client, incident, run_id)
    assert r['status'] == 'COMPLETED'
    assert r['result']['questions'] == []


def test_failed_file_explicitly_excluded(client):
    incident = create(client)
    upload(client, incident)
    failed = upload(client, incident, 'broken.jsonl', b'not json')
    drain()
    run_id = run(client, incident)
    drain()
    r = result(client, incident, run_id)
    assert r['status'] == 'COMPLETED'
    assert failed['id'] not in [e['id'] for e in r['evidence_snapshot']]
    assert any('Excluded failed evidence ' + failed['id'] in warning for warning in r['warnings'])
