from sqlalchemy import update
from app.db import Session
from app.models import Incident
from test_backend import create, upload, drain, run


def test_directory_empty_pagination_validation_and_safe_fields(client):
    assert client.get('/incidents').json() == {'items': [], 'next_offset': None}
    first = client.post('/incidents', json={'description': 'First concern'}).json()
    second = client.post('/incidents', json={'description': 'Second concern'}).json()
    with Session.begin() as session:
        session.execute(update(Incident).where(Incident.id == first['id']).values(created_at='2026-01-01T00:00:00Z'))
    response = client.get('/incidents?limit=1').json()
    assert response['next_offset'] == 1
    row = response['items'][0]
    assert row['id'] == second['id'] and row['display_title'] == 'Second concern'
    assert row['latest_run_id'] is None and row['latest_run_status'] is None
    assert 'result' not in row and 'storage_key' not in row
    response = client.get('/incidents?offset=1&limit=1').json()
    assert response['items'][0]['id'] == first['id'] and response['next_offset'] is None
    for query in ('offset=-1', 'limit=0', 'limit=101'):
        assert client.get('/incidents?' + query).status_code == 422


def test_directory_uses_latest_run_without_overwriting_previous_results(client):
    incident = create(client)
    upload(client, incident)
    first = run(client, incident)
    row = client.get('/incidents').json()['items'][0]
    assert row['latest_run_id'] == first and row['latest_run_status'] == 'QUEUED'
    drain()
    row = client.get('/incidents').json()['items'][0]
    assert row['latest_run_status'] == 'COMPLETED' and row['provider'] == 'fake'
    assert row['display_title'] == 'analyst_07 activity review'
    before = client.get(f'/incidents/{incident}/investigations/{first}').json()['result']
    second = run(client, incident)
    row = client.get('/incidents').json()['items'][0]
    assert row['latest_run_id'] == second and row['latest_run_status'] == 'QUEUED'
    assert client.get(f'/incidents/{incident}/investigations/{first}').json()['result'] == before
