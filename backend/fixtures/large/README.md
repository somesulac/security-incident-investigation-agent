# Large synthetic investigation dataset

Fictional activity on 11 November 2026 for analyst_001 through analyst_100.
Reserved documentation IP addresses only. No real people, customer data, or credentials.

## Upload these three files together

| Evidence file | Events | Purpose |
| --- | ---: | --- |
| database_access.csv | 10,000 | SELECT activity across 100 analysts; analyst_042 has higher recorded read volumes late in this supplied window |
| database_exports.json | 102 | Exports across all analysts, including three exports by analyst_042 |
| authentication.jsonl | 205 | Logins/logouts, three failed logins, and later successful logins from different IPs |

Start a new investigation and upload all three. Paste this alert:

> Investigate analyst_042 and analyst_087 activity in customer_db on 11 November 2026. Identify their exports, supporting login evidence, approval status, and missing context. Separate observations from hypotheses.

Do NOT upload this README or expected_totals.json. They contain test answers, not incident evidence.
Uploading just the CSV tests database reads; upload all three to test cross-file evidence.

## Known answers for the tester

- Total usable events across all three files: **10,307**.
- Accounts: **100**. Every account has database, export and authentication activity.
- Combined explicit read/export count: **614,838**. This is not a unique-customer count.
- Total recorded bytes: **6,704,640**, supplied on export events only.
- analyst_042: **14,153 read records** and **25,000 exported records across 3 events**.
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
