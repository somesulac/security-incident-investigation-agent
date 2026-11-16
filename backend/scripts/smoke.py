"""Live API smoke, with saved references for a second check after service restart."""
import argparse
import json
import time
from pathlib import Path
import httpx


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--base-url', default='http://127.0.0.1:8000')
    parser.add_argument('--state', default='.test-smoke.json')
    parser.add_argument('--verify-persistence', action='store_true')
    args = parser.parse_args()
    with httpx.Client(base_url=args.base_url, timeout=30) as client:
        # Restart commands return before PostgreSQL recovery and API connection
        # pools necessarily become ready. Wait without making a model request.
        ready_deadline = time.monotonic() + 60
        while time.monotonic() < ready_deadline:
            try:
                if client.get('/health/ready').status_code == 200:
                    break
            except httpx.TransportError:
                pass
            time.sleep(1)
        else:
            raise RuntimeError('API readiness did not recover within 60 seconds')

        def request(method, path, **kwargs):
            response = client.request(method, path, **kwargs)
            response.raise_for_status()
            return response.json()

        if args.verify_persistence:
            saved = json.loads(Path(args.state).read_text())
            prefix = '/incidents/' + saved['incident_id']
            assert request('GET', prefix)['latest_successful_run_id'] == saved['runs'][-1]
            for run_id in saved['runs']:
                assert request('GET', prefix + '/investigations/' + run_id)['status'] == 'COMPLETED'
            assert request('GET', prefix + '/evidence/' + saved['evidence_id'] + '/preview')['items']
            print('PASS: both completed runs and evidence persist after restart')
            return
        incident = request('POST', '/incidents', json={'description': 'Review analyst_07 customer_db access'})
        prefix = '/incidents/' + incident['id']
        fixture = Path(__file__).parents[1] / 'fixtures' / 'routine.csv'
        evidence = request('POST', prefix + '/evidence', files={'file': ('routine.csv', fixture.read_bytes())})
        runs = []
        for n in range(2):
            run = request('POST', prefix + '/investigations', json={}, headers={'Idempotency-Key':f'smoke-{n}'})
            runs.append(run['id'])
            deadline = time.monotonic() + 240
            while time.monotonic() < deadline:
                run = request('GET', prefix + '/investigations/' + run['id'])
                if run['status'] in ('FAILED', 'COMPLETED'):
                    break
                time.sleep(0.5)
            assert run['status'] == 'COMPLETED', run.get('error')
            citation = run['result']['findings'][0]['citations'][0]
            if citation['kind'] == 'aggregate':
                source = citation['filters']['snapshot'][0]
                preview = request('GET', prefix + f"/evidence/{source['id']}/preview", params={'version':source['version']})
            else:
                preview = request('GET', prefix + f"/evidence/{citation['evidence_id']}/preview",
                                  params={'version':citation['version'], 'locator':citation['locator']})
            assert preview['items']
            if n == 0 and run['result']['questions']:
                q = run['result']['questions'][0]
                request('POST', prefix + f"/questions/{q['id']}/answers", json={'option':'Unknown'})
        saved = {'incident_id': incident['id'], 'evidence_id': evidence['id'], 'runs':runs}
        Path(args.state).write_text(json.dumps(saved))
        print('PASS: create/upload/investigate/cited-preview/answer/rerun/history; saved', args.state)


if __name__ == '__main__':
    main()
