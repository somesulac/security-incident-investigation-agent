import json
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
import pytest
from sqlalchemy import select, func
from app.db import Session, now, uid
from app.models import Job, Run, Event, Evidence
from app import worker
from app.parsing import parse
from app.provider import FakeProvider, validate_output
from app.config import settings


def create(client):
    response = client.post('/incidents', json={'description': 'Review customer_db access by analyst_07'})
    assert response.status_code == 201, response.text
    return response.json()['id']


def upload(client, incident, name='events.csv', data=None):
    if data is None:
        data = b'timestamp,account,system,action,record_count\n2026-11-11T09:00:00Z,analyst_07,customer_db,SELECT,123\n'
    response = client.post(f'/incidents/{incident}/evidence', files={'file': (name, data)})
    assert response.status_code == 201, response.text
    return response.json()


def drain():
    for _ in range(20):
        if not worker.work_once():
            return
    raise AssertionError('queue did not drain')


def run(client, incident, body=None, key=None):
    response = client.post(f'/incidents/{incident}/investigations', json=body or {},
                           headers={'Idempotency-Key': key} if key else {})
    assert response.status_code == 202, response.text
    return response.json()['id']


def result(client, incident, run_id):
    response = client.get(f'/incidents/{incident}/investigations/{run_id}')
    assert response.status_code == 200
    return response.json()


def test_incident_validation_and_persistence(client):
    for body in ({'description': ' '}, {'title': '', 'description': 'ok'}, {'description': 'x'*5001}):
        response = client.post('/incidents', json=body)
        assert response.status_code == 422 and 'detail' in response.json()
    response = client.post('/incidents', json={'title': ' title ', 'description': ' concern '})
    assert response.json()['title'] == 'title'
    assert client.get('/incidents/' + response.json()['id']).json()['description'] == 'concern'
    assert client.get('/incidents/' + uid()).status_code == 404


@pytest.mark.parametrize('name,count,status', [('routine.csv',3,'READY'), ('export.json',1,'READY'),
    ('login.jsonl',1,'READY'), ('partial.jsonl',2,'PARTIAL'), ('injection.txt',3,'READY')])
def test_formats(client, fixture_path, name, count, status):
    incident = create(client)
    e = upload(client, incident, name, (fixture_path / name).read_bytes())
    assert e['status'] == 'UPLOADED' and 'storage_key' not in e
    drain()
    detail = client.get(f"/incidents/{incident}/evidence/{e['id']}").json()
    assert (detail['status'], detail['parsed_count']) == (status, count)
    if status == 'PARTIAL':
        assert detail['rejected_count'] == 1
        assert any('timezone unknown' in w for w in detail['warnings'])
    preview = client.get(f"/incidents/{incident}/evidence/{e['id']}/preview?limit=1").json()
    assert len(preview['items']) == 1
    if count > 1:
        assert preview['next_offset'] == 1
    locator = preview['items'][0]['locator']
    assert client.get(f"/incidents/{incident}/evidence/{e['id']}/preview", params={'locator':locator}).json()['items'][0]['locator'] == locator


def test_upload_rejections(client, monkeypatch):
    incident = create(client)
    assert client.post(f'/incidents/{incident}/evidence', files={'file':('bad.zip',b'x')}).status_code == 415
    monkeypatch.setattr(settings(), 'max_file_bytes', 3)
    assert client.post(f'/incidents/{incident}/evidence', files={'file':('large.txt',b'xxxx')}).status_code == 413
    assert client.get(f'/incidents/{incident}/evidence').json() == []


def test_retrieval_aggregate_citations_and_reruns(client, fixture_path, monkeypatch):
    incident, other = create(client), create(client)
    e = upload(client, incident, 'routine.csv', (fixture_path/'routine.csv').read_bytes())
    upload(client, other, data=b'account,system,action,record_count\nsecret,other_db,EXPORT,999999\n')
    run_id = run(client, incident, key='first')
    assert run(client, incident, key='first') == run_id
    assert client.post(f'/incidents/{incident}/investigations', json={'evidence_ids': []}, headers={'Idempotency-Key':'first'}).status_code == 409
    assert client.post(f'/incidents/{incident}/investigations', json={}).status_code == 409
    seen = []
    original = FakeProvider.generate
    def recording(self, manifest, repair=None):
        seen.append(manifest)
        return original(self, manifest, repair)
    monkeypatch.setattr(FakeProvider, 'generate', recording)
    drain()
    first = result(client, incident, run_id)
    assert first['status'] == 'COMPLETED', first
    assert seen[0]['aggregates']['record_count_total'] == 250
    assert seen[0]['evidence'] and all(i['evidence_id'] == e['id'] for i in seen[0]['evidence'])
    assert 'other_db' not in json.dumps(seen)
    assert 'baseline' in json.dumps(first['result']['evidence_gaps']).lower()
    assert first['result']['questions'][0]['text'] == 'Was the observed access expected?'
    q = first['result']['questions'][0]
    answer = client.post(f"/incidents/{incident}/questions/{q['id']}/answers", json={'option':'Expected'}).json()
    assert client.post(f"/incidents/{other}/questions/{q['id']}/answers", json={'option':'Expected'}).status_code == 404
    assert client.post(f"/incidents/{incident}/questions/{q['id']}/answers", json={'option':'Approved'}).status_code == 422
    upload(client, incident, 'export.json', (fixture_path/'export.json').read_bytes())
    second_id = run(client, incident)
    drain()
    second = result(client, incident, second_id)
    assert second['status'] == 'COMPLETED', second
    assert answer['id'] in second['answer_ids']
    assert len(second['evidence_snapshot']) == 2
    assert result(client, incident, run_id)['result'] == first['result']
    assert client.get(f'/incidents/{incident}').json()['latest_successful_run_id'] == second_id
    assert client.get(f'/incidents/{other}/investigations/{run_id}').status_code == 404
    assert client.get(f"/incidents/{other}/evidence/{e['id']}/preview").status_code == 404


def test_snapshot_excludes_later_upload(client):
    incident = create(client)
    first = upload(client, incident)
    run_id = run(client, incident)
    upload(client, incident, 'later.csv', b'account,action,record_count\nother,EXPORT,999\n')
    drain()
    r = result(client, incident, run_id)
    assert r['status'] == 'COMPLETED'
    assert [e['id'] for e in r['evidence_snapshot']] == [first['id']]
    assert r['manifest']['aggregates']['record_count_total'] == 123


def test_export_options(client, fixture_path):
    incident = create(client)
    upload(client, incident, 'export.json', (fixture_path/'export.json').read_bytes())
    run_id = run(client, incident)
    drain()
    assert result(client, incident, run_id)['result']['questions'][0]['options'] == ['Approved','Not approved','Unknown']


@pytest.mark.parametrize('reference', ['event:missing', 'answer:foreign', 'aggregate:invented'])
def test_invalid_citations(client, reference, monkeypatch):
    incident = create(client)
    upload(client, incident)
    original = FakeProvider.generate
    def invalid(self, manifest, repair=None):
        obj = original(self, manifest, repair)
        obj.findings[0].citation_refs = [reference]
        return obj
    monkeypatch.setattr(FakeProvider, 'generate', invalid)
    run_id = run(client, incident)
    drain()
    r = result(client, incident, run_id)
    assert r['status'] == 'FAILED' and r['result'] is None


def test_job_recovery_and_fencing(client):
    incident = create(client)
    e = upload(client, incident)
    job_id, stale_token, _, target = worker.claim()
    with Session.begin() as session:
        session.get(Job, job_id).lease_until = now() - timedelta(seconds=1)
    current = worker.claim()
    assert current[0] == job_id and current[1] != stale_token
    with pytest.raises(worker.LostLease):
        worker.process_evidence(job_id, stale_token, target)
    worker.process_evidence(current[0], current[1], target)
    with Session.begin() as session:
        job = session.get(Job, job_id)
        job.status, job.available_at = 'QUEUED', now()
    drain()
    with Session() as session:
        assert session.scalar(select(func.count()).select_from(Event).where(Event.evidence_id == e['id'])) == 1


def test_concurrent_run_submission(client):
    incident = create(client)
    upload(client, incident)
    def submit(_):
        return client.post(f'/incidents/{incident}/investigations', json={}).status_code
    with ThreadPoolExecutor(max_workers=4) as pool:
        codes = list(pool.map(submit, range(4)))
    assert sorted(codes) == [202,409,409,409]


def test_missing_config_and_provider_timeout(client, monkeypatch):
    incident = create(client)
    upload(client, incident)
    cfg = settings()
    monkeypatch.setattr(cfg, 'provider', 'openai')
    monkeypatch.setattr(cfg, 'openai_api_key', '')
    assert client.post(f'/incidents/{incident}/investigations', json={}).status_code == 503
    monkeypatch.setattr(cfg, 'provider', 'fake')
    monkeypatch.setattr(cfg, 'max_job_attempts', 1)
    def timeout(*args, **kwargs):
        raise TimeoutError('raw sensitive text must not be stored')
    monkeypatch.setattr(FakeProvider, 'generate', timeout)
    run_id = run(client, incident)
    drain()
    r = result(client, incident, run_id)
    assert r['status'] == 'FAILED' and r['result'] is None
    assert 'sensitive' not in json.dumps(r)


def test_parser_locators_and_timezone():
    rows, rejected, _ = parse(b'a,b\n"multi\nline",ok\n', 'csv')
    assert rows[0]['locator'] == 'row:1' and rejected == 0
    rows, _, _ = parse(b'[{"timestamp":"2026-11-11T09:00:00+05:30"}]', 'json')
    assert rows[0]['locator'] == '/0'
    assert rows[0]['timestamp'].hour == 3
    rows, _, warnings = parse(b'{"timestamp":"2026-11-11T09:00:00"}', 'jsonl')
    assert rows[0]['timestamp'] is None and any('timezone unknown' in w for w in warnings)
    with pytest.raises(ValueError):
        parse(b'{"not":"array"}', 'json')
