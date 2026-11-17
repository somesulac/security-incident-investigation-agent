"""Reproducible synthetic evidence. Run from Git Bash: python scripts/generate_large_fixtures.py."""
import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path


def generate(read_count=10000):
    if not 1000 <= read_count <= 20000:
        raise ValueError('Choose 1,000 to 20,000 database records (the parser limit per file).')
    start = datetime(2026, 11, 11, 8, tzinfo=timezone.utc)

    def event(analyst, when, action, system='customer_db', outcome='success', **extra):
        return dict(timestamp=when.isoformat().replace('+00:00', 'Z'), account=f'analyst_{analyst:03}',
                    source_ip=f'192.0.2.{analyst}', system=system, action=action,
                    resource='customers' if system == 'customer_db' else 'identity_session',
                    outcome=outcome, **extra)

    reads = []
    for index in range(read_count):
        analyst, cycle = index % 100 + 1, index // 100
        amount = 500 if analyst == 42 and index >= read_count * .8 else 10 + (cycle * 7 + analyst * 3) % 91
        reads.append(event(analyst, start + timedelta(seconds=index * 2), 'SELECT',
                           record_count=amount, event_id=f'read-{index + 1:05}'))
    # Keep exports after all reads, including when a larger row count is requested.
    export_start = max(start.replace(hour=14), start + timedelta(seconds=read_count * 2 + 60))
    exports = []
    for analyst in range(1, 101):
        amount = 12000 if analyst == 42 else 4000 if analyst == 87 else 50 + analyst * 37 % 451
        approval = 'not approved' if analyst == 42 else '' if analyst == 87 else 'approved'
        exports.append(event(analyst, export_start + timedelta(minutes=analyst - 1), 'EXPORT',
                             record_count=amount, bytes=amount * 120, approval=approval,
                             approval_ticket=f'DEMO-REQ-{analyst:03}' if approval == 'approved' else '',
                             event_id=f'export-{analyst:03}'))
    for number, amount in enumerate((8000, 5000), 1):
        exports.append(event(42, export_start + timedelta(minutes=42 + number * 15), 'EXPORT',
                             record_count=amount, bytes=amount * 120, approval='not approved',
                             approval_ticket='', event_id=f'export-042-extra-{number}'))
    for item in exports:
        if item['account'] in {'analyst_042', 'analyst_087'}:
            item['source_ip'] = '203.0.113.' + str(int(item['account'][-3:]))
    exports.sort(key=lambda item: (item['timestamp'], item['event_id']))
    logins = []
    logout_time = max(start.replace(hour=18), export_start + timedelta(hours=3))
    for analyst in range(1, 101):
        logins.extend((event(analyst, start - timedelta(minutes=10), 'LOGIN', 'identity', event_id=f'login-{analyst:03}'),
                       event(analyst, logout_time, 'LOGOUT', 'identity', event_id=f'logout-{analyst:03}')))
    for number in range(3):
        item = event(42, start - timedelta(minutes=20 - number), 'LOGIN', 'identity', outcome='failure',
                     event_id=f'failed-login-042-{number + 1}')
        item['source_ip'] = '198.51.100.42'
        logins.append(item)
    for analyst in (42, 87):
        item = event(analyst, export_start - timedelta(minutes=5), 'LOGIN', 'identity',
                     event_id=f'new-ip-login-{analyst:03}')
        item['source_ip'] = f'203.0.113.{analyst}'
        logins.append(item)
    logins.sort(key=lambda item: (item['timestamp'], item['event_id']))
    return {'database_access.csv': reads, 'database_exports.json': exports, 'authentication.jsonl': logins}


def write(read_count):
    directory = Path(__file__).resolve().parents[1] / 'backend' / 'fixtures' / 'large'
    directory.mkdir(parents=True, exist_ok=True)
    datasets = generate(read_count)
    for filename, rows in datasets.items():
        path = directory / filename
        with path.open('w', encoding='utf-8', newline='') as stream:
            if path.suffix == '.csv':
                writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator='\n')
                writer.writeheader()
                writer.writerows(rows)
            elif path.suffix == '.jsonl':
                stream.write(''.join(json.dumps(row, separators=(',', ':')) + '\n' for row in rows))
            else:
                stream.write(json.dumps(rows, indent=2) + '\n')
        if path.stat().st_size > 5242880:
            raise ValueError(f'{filename} exceeds the default upload size limit')
    all_rows = [row for rows in datasets.values() for row in rows]
    per_account = defaultdict(lambda: dict(events=0, select_records=0, export_records=0, export_events=0))
    for row in all_rows:
        totals = per_account[row['account']]
        totals['events'] += 1
        if row['action'] == 'SELECT':
            totals['select_records'] += row['record_count']
        if row['action'] == 'EXPORT':
            totals['export_records'] += row['record_count']
            totals['export_events'] += 1
    expected = dict(synthetic=True, analyst_count=len(per_account), event_count=len(all_rows),
                    record_count_total=sum(row.get('record_count', 0) for row in all_rows),
                    bytes_total=sum(row.get('bytes', 0) for row in all_rows),
                    actions=dict(Counter(row['action'] for row in all_rows)),
                    per_account=dict(sorted(per_account.items())), files={})
    for filename, rows in datasets.items():
        data = (directory / filename).read_bytes()
        expected['files'][filename] = dict(events=len(rows), size_bytes=len(data), sha256=hashlib.sha256(data).hexdigest())
    (directory / 'expected_totals.json').write_text(json.dumps(expected, indent=2) + '\n', encoding='utf-8')
    focus = expected['per_account']['analyst_042']
    guide = f'''# Large synthetic investigation dataset

Fictional activity on 11 November 2026 for analyst_001 through analyst_100.
Reserved documentation IP addresses only. No real people, customer data, or credentials.

## Upload these three files together

| Evidence file | Events | Purpose |
| --- | ---: | --- |
| database_access.csv | {read_count:,} | SELECT activity across 100 analysts; analyst_042 has higher recorded read volumes late in this supplied window |
| database_exports.json | 102 | Exports across all analysts, including three exports by analyst_042 |
| authentication.jsonl | 205 | Logins/logouts, three failed logins, and later successful logins from different IPs |

Start a new investigation and upload all three. Paste this alert:

> Investigate analyst_042 and analyst_087 activity in customer_db on 11 November 2026. Identify their exports, supporting login evidence, approval status, and missing context. Separate observations from hypotheses.

Do NOT upload this README or expected_totals.json. They contain test answers, not incident evidence.
Uploading just the CSV tests database reads; upload all three to test cross-file evidence.

## Known answers for the tester

- Total usable events across all three files: **{len(all_rows):,}**.
- Accounts: **100**. Every account has database, export and authentication activity.
- Combined explicit read/export count: **{expected['record_count_total']:,}**. This is not a unique-customer count.
- Total recorded bytes: **{expected['bytes_total']:,}**, supplied on export events only.
- analyst_042: **{focus['select_records']:,} read records** and **25,000 exported records across 3 events**.
- analyst_042 export records explicitly declare `approval: "not approved"`. This is a claim in the synthetic source, not proof of malicious intent.
- analyst_087: **4,000 exported records**, with approval left unknown.
- Other analyst export events include fictional approved-ticket identifiers.
- Three failed logins for analyst_042 precede a successful login. Later login/export source IPs are shared for analyst_042 and analyst_087. Shared attributes do not establish causality or compromise.
- There is no historical baseline. Within-window differences do not establish historically unusual activity.
- Account-by-account expected totals and file checksums are in expected_totals.json.

## Conversation questions

1. What evidence connects analyst_042 to the customer database exports?
2. What do the source records say about analyst_042 export approval?
3. Is analyst_087 export approval established?
4. Which login records share the export source IPs?
5. What context is still missing before deciding whether this was malicious?

OpenAI mode answers questions; demo mode returns fixed test replies. Retrieval remains bounded
(60 events by default); the AI does not read every row. Overall totals cover all usable snapshot
events. Account breakdowns are capped at 20 groups, so do not assume an exhaustive account ranking
from a retrieved sample. Use expected_totals.json for independent verification.

## Regenerate from Git Bash

```bash
python scripts/generate_large_fixtures.py
# Optional, up to 20,000 CSV records per file:
python scripts/generate_large_fixtures.py --rows 15000
```

Run from the repository root with Python 3.10+. Regeneration replaces only the generated files
in this folder. It does not upload data or alter the application database.
'''
    (directory / 'README.md').write_text(guide, encoding='utf-8')
    print(json.dumps({key: value for key, value in expected.items() if key != 'per_account'}, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rows', type=int, default=10000)
    args = parser.parse_args()
    write(args.rows)
