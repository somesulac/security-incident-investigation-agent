"""Validate and upload generated large fixtures to a dedicated fake-provider test stack."""
import argparse
import hashlib
import json
import time
from pathlib import Path
from uuid import uuid4

import httpx
from app.parsing import parse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base-url', default='http://127.0.0.1:18002')
    args = parser.parse_args()
    directory = Path(__file__).resolve().parents[1] / 'fixtures' / 'large'
    expected = json.loads((directory / 'expected_totals.json').read_text(encoding='utf-8'))
    rows = []
    for filename, meta in expected['files'].items():
        data = (directory / filename).read_bytes()
        parsed, rejected, warnings = parse(data, Path(filename).suffix[1:])
        assert len(data) == meta['size_bytes'] and hashlib.sha256(data).hexdigest() == meta['sha256']
        assert len(parsed) == meta['events'] and rejected == 0 and not warnings, (filename, warnings)
        rows.extend(parsed)
    assert len({row['original']['event_id'] for row in rows}) == expected['event_count']
    assert len({row['account'] for row in rows}) == expected['analyst_count']
    assert sum(row['record_count'] or 0 for row in rows) == expected['record_count_total']
    assert sum(row['bytes'] or 0 for row in rows) == expected['bytes_total']
    print('PASS: actual application parser, file checksums, unique event IDs, 100 accounts and independent totals', flush=True)

    with httpx.Client(base_url=args.base_url, timeout=30) as client:
        def request(method, path, **kwargs):
            response = client.request(method, path, **kwargs)
            response.raise_for_status()
            return response.json()

        request('GET', '/health/ready')
        incident = request('POST', '/incidents', json={'description':
            'Investigate analyst_042 and analyst_087 activity in customer_db on 11 November 2026. '
            'Identify exports, login evidence, approval status and missing context.'})
        prefix = '/incidents/' + incident['id']
        for filename in expected['files']:
            request('POST', prefix + '/evidence', files={'file': (filename, (directory / filename).read_bytes())})
        started = time.monotonic()
        run = request('POST', prefix + '/investigations', json={}, headers={'Idempotency-Key': str(uuid4())})
        assert run['provider'] == 'fake', 'Use only a dedicated explicitly enabled fake-provider test stack'
        deadline, previous = started + 600, None
        while time.monotonic() < deadline:
            run = request('GET', prefix + '/investigations/' + run['id'])
            phase = (run['status'], run['stage'])
            if phase != previous:
                print('Progress:', *phase, flush=True)
                previous = phase
            if run['status'] in ('COMPLETED', 'FAILED'):
                break
            time.sleep(2)
        assert run['status'] == 'COMPLETED', run.get('error')
        aggregates = run['manifest']['aggregates']
        for key in ('event_count', 'record_count_total', 'bytes_total', 'actions'):
            assert aggregates[key] == expected[key], (key, aggregates[key], expected[key])
        citation = run['result']['findings'][0]['citations'][0]
        assert citation['kind'] == 'aggregate' and citation['input_event_count'] == expected['event_count']
        assert len(run['result']['entities']['account']) == expected['analyst_count']
        assert run['result']['coverage']['retrieved_events'] <= 60
        for name in ('analyst_042', 'analyst_087'):
            assert any(row['account'] == name and row['action'] == 'EXPORT' for row in run['manifest']['evidence']), name
        for evidence in request('GET', prefix + '/evidence'):
            assert evidence['status'] == 'READY'
            assert evidence['parsed_count'] == expected['files'][evidence['filename']]['events']
        state = dict(incident_id=incident['id'], run_id=run['id'], elapsed_seconds=round(time.monotonic() - started, 1),
                     event_count=aggregates['event_count'], retrieved_events=run['result']['coverage']['retrieved_events'])
        (directory.parents[2] / '.test-large-smoke.json').write_text(json.dumps(state), encoding='utf-8')
        print('PASS: live PostgreSQL parsing, complete investigation totals, citations and targeted export retrieval:', json.dumps(state), flush=True)


if __name__ == '__main__':
    main()
