# Security Incident Investigation POC

## Two use cases

Home offers two workflow dropdowns and separate entry pages:

- **Customer DB investigation** (`/customer-db`): the existing evidence upload, AI investigation, citations, questions, conversation and saved history. Existing `/incidents/*` links continue to work.
- **Payment instruction assurance** (`/payments`): separate intake and saved reviews for seven workflows: tax-payment validation, approval-to-bank-file integrity, cross-client beneficiary review, bank execution reconciliation, tax obligation balances, batch control totals and refund verification. Run one workflow or all seven. Download the example columns from intake or explicitly load the synthetic example.

Payment checks calculate results in code; they do not call the AI provider or connect to a bank. They compare user-supplied records, including an authority register maintained by the user's team. A match is not independent account-ownership verification, proof that a register is authentic, or payment authorization. Results are immutable and stored separately from customer DB investigations. These are application-specific workflows; no product-exclusivity claim is made.

The payment review now includes a **SIIA payment assistant**. It explains the active check using saved results and masked source fields, links supporting records and preserves review-scoped conversation history. It uses the configured AI provider and shared assistant pause/resume setting; it does not generate/change payment flags or approve transactions. Migration 0004 adds durable conversation storage. Real replies require valid provider credentials; the latest live verification returned an authentication error, while deterministic/mocked tests passed.

See [payment workflow contracts and evidence formats](backend/PAYMENTS.md) and the [UI and synthetic-data testing guide](PAYMENT_TESTING.md). Startup applies migration `0003`, adding payment review/source tables without changing existing cases. The localhost POC still has no authentication; use synthetic data. Peer client references are omitted from collision results and history previews, but this is not multi-tenant access control.

React frontend and Python/FastAPI backend for **Add evidence → Review investigation**, based on the supplied UI reference. PostgreSQL stores incidents, source versions, normalized events, retrieval chunks, durable jobs, run snapshots, findings/citations, questions and analyst answers. A separate worker parses uploads and runs bounded retrieval-augmented investigations.

## Run locally

The UI opens on **Home** with a collapsible sidebar for **Home**, **Add Evidence**, and **Review Investigation**. Review Investigation lists persisted cases and opens their saved findings, source evidence and SIIA conversation. The workspace uses a dark navy/cyan theme, the **Security Incident Investigation Agent** name and a shield/check icon. Existing direct investigation URLs continue working.

Open Docker Desktop and wait until it shows **Engine running**. Docker Desktop being open does not automatically start this application's containers. Run the following in **Git Bash**:

```bash
cd /c/Users/somesulac/Downloads/poc/security-incident-investigation-agent
bash scripts/start-ai.sh
```

The script starts the OpenAI-powered `investigation-ui-check` project, waits for readiness and preserves existing data. Configure `OPENAI_API_KEY` and `OPENAI_MODEL` in `.env` first (`cp -n .env.example .env`, then `notepad.exe .env`). Keys stay on the backend.
Open **http://127.0.0.1:15174** after the script reports it is ready. API docs: **http://127.0.0.1:18001/docs**.

```bash
# Check status or inspect errors:
docker compose -p investigation-ui-check ps --all
docker compose -p investigation-ui-check logs --tail=100 frontend api worker migrate db

# Stop without removing data; start existing containers again later:
docker compose -p investigation-ui-check stop
docker compose -p investigation-ui-check start
```

`ERR_CONNECTION_REFUSED` means there is no reachable server on that port. Check Docker Engine, container status, and the published port before reopening the URL. `migrate` exiting with code 0 is expected; frontend, api, worker and db should be running.

For **real AI**, use a separate Git Bash terminal and configure `.env` without overwriting an existing one:

```bash
cp -n .env.example .env
notepad.exe .env
# Set OPENAI_API_KEY and OPENAI_MODEL in .env. Keep the key on your computer.
bash scripts/start-ai.sh
```

`start-ai.sh` selects OpenAI for both investigations and conversation, disables the fake provider, and uses the same 15174/18001 URLs. `start-demo.sh` starts a separate `investigation-ui-demo` test project on frontend 15175/API 18002/database 55434. It cannot replace the main project. The main project also rejects the fake provider at runtime. Test responses remain labelled as test-provider results. The generic Compose defaults remain ports 5173/8000 unless overridden. See [frontend setup and browser checks](frontend/README.md). Docker-only startup needs no host Node/Python installation. Liveness: `/health/live`; readiness: `/health/ready`. Optional API smoke and persistence check (requires host Python):

```bash
python -m venv .venv
source .venv/Scripts/activate
pip install -r backend/requirements.lock
python backend/scripts/smoke.py --base-url http://127.0.0.1:18001
docker compose -p investigation-ui-check restart frontend api worker db
python backend/scripts/smoke.py --base-url http://127.0.0.1:18001 --verify-persistence
```

Keep named volumes. `docker compose -p investigation-ui-check down` preserves them; adding `-v` deletes evidence/history. Compose runs Alembic before API/worker startup. Configure through [.env.example](.env.example). `requirements.txt` pins direct dependencies; `requirements.lock` also pins tested transitive versions. No credentials are committed.

Without Docker, create a local database, activate the environment, and use separate API/worker terminals with the same configuration:

```bash
export DATABASE_URL='postgresql+psycopg://USER:PASSWORD@127.0.0.1:5432/investigator'
export STORAGE_DIR='C:/absolute/local/evidence'
# Set provider settings as above in each terminal.
cd backend
alembic upgrade head
uvicorn app.api:app --host 127.0.0.1 --port 8000 --no-access-log
# Separate terminal, same environment and working directory:
python -m app.worker
# Third terminal from repository root:
python backend/scripts/smoke.py
```

Settings also loads a `.env` from the process working directory. Use URL-escaped database credentials. The Compose password default is for this localhost POC only. Optional `DEFAULT_TIMEZONE` interprets naive timestamps; without it they remain unknown. Add it to the shared Compose environment if needed.

## View stored data in desktop pgAdmin

The Docker database is available at `127.0.0.1:55433` (override with `DB_PORT`). Apply this port mapping to an existing stack from Git Bash without changing its provider or frontend/API ports:

```bash
docker compose -p investigation-ui-check up -d --no-deps db
```

Register a server in desktop pgAdmin named `Investigation POC`. Use host `127.0.0.1`, port `55433`, maintenance database `investigator`, username `investigator`, and your `POSTGRES_PASSWORD` from `.env` (default `local-only`). The database password is separate from any pgAdmin master password. Expand **Databases > investigator > Schemas > public > Tables**. Right-click a table and choose **View/Edit Data > First 100 Rows**, or open the database's **Query Tool**:

```sql
SELECT id, title, status, created_at FROM incidents ORDER BY created_at DESC LIMIT 20;
SELECT id, incident_id, sequence, status, provider, result FROM runs ORDER BY created_at DESC LIMIT 20;
SELECT filename, status, parsed_count, rejected_count FROM evidence ORDER BY created_at DESC LIMIT 20;
SELECT user_message, status, reply FROM chat_turns ORDER BY created_at DESC LIMIT 20;
```

The named database volume preserves existing records when the database container is recreated for port changes. Original upload bytes reside in the separate evidence volume. Saved investigations are not automatically used as a historical baseline.

## API and approved screens

[Frontend integration guide](backend/INTEGRATION.md) provides exact contracts, progress rendering, polling, source navigation, questions and rerun/history behavior. OpenAPI is `/openapi.json`; a generated snapshot is [backend/openapi.json](backend/openapi.json).

- **Left:** `POST /incidents` with description; upload each multipart `file` separately to `/incidents/{id}/evidence`; poll per-file status; `POST /incidents/{id}/investigations` with an idempotency key. Optional title is an additive change preserving title-plus-description clients.
- **Right:** poll `/incidents/{id}/investigations/{run_id}`; render evidence-derived title/entities/time range, cited findings, gaps/warnings and questions. Source previews use evidence IDs, versions and stable locators. Submit `/incidents/{id}/questions/{question_id}/answers`, add evidence, and start a new run. Earlier results remain immutable; `latest_successful_run_id` keeps them visible after failed reruns.

Defaults: 20 files/incident, 5 MiB/file, 20,000 records/file, 60 retrieved events and 60,000 serialized model-context characters. One active run per incident; recommended UI upload concurrency is two. Overall counts/totals cover all usable snapshot events. Action/account breakdowns are capped at 20 groups, entities at 100 per field, correlations at 100. Coverage reports retrieval limits and parsing warnings.

## Evidence and retrieval

`app/storage.py` provides a storage protocol and persistent local implementation. UUID keys prevent filename path traversal. Streaming body/file limits apply. Uploads preserve original bytes and SHA-256; metadata and parse jobs commit together after atomic file publication. Crash-created orphan/partial files older than 24 hours are reconciled on worker startup. Uncertain commits never eagerly delete possibly referenced evidence.

`app/parsing.py` implements CSV, JSON arrays, JSONL and strict UTF-8 text. Common aliases: user/username → account, src_ip → source IP, operation → action, rows_read/records → explicit count, application/database → system. See `ALIASES` for the full mapping. Unsupported schemas preserve searchable original content with limitations. Text retains physical line references without inventing event fields. Missing/invalid values and ambiguous times are reported. Partial parsing reports recovered/rejected counts; malformed records remain in original bytes but have no normalized preview event.

`app/retrieval.py` is the explicit retrieval boundary. Parsing indexes one chunk per event. Retrieval combines incident/version-scoped SQL, parameterized entity/action/resource/time filters, PostgreSQL full-text search with a GIN expression index, deduplication, neighboring events and bounded fallback context. A run persists its manifest before generation, including references, exact aggregates/provenance, selected events, analyst context and coverage. No model-generated SQL is accepted. PostgreSQL/Python calculate counts, explicit volume sums and known-time ranges over the complete usable snapshot. Shared attributes correlate files without establishing causality.

`app/provider.py` uses OpenAI `client.responses.parse(..., text_format=ModelOutput)` and validates references against the scoped retrieval manifest. SDK usage was checked against [official Structured Outputs documentation](https://developers.openai.com/api/docs/guides/structured-outputs). Model, timeout and output limits are configurable. At most one repair call is allowed per attempt; transient failures receive bounded retries. Publication checks validate schema, citation scope, numeric claims against cited values, several contradictions with calculated facts and unsupported security conclusions. One repair attempt is allowed. Investigation findings that still fail grounding checks are omitted with a visible evidence gap and processing warning; calculated summary facts and supported findings remain available. If no model interpretation passes, an explicitly calculated observation is shown. Invalid citations/schema still fail the run. Chat replies that fail grounding remain errors rather than publishing an unsupported answer. These checks do not prove arbitrary natural-language entailment or eliminate all model errors. Evidence is untrusted data; the provider has no tools and cannot execute files or fetch URLs.

Focused deterministic questions depend on observed actions. Explicit exports can ask approval with Approved/Not approved/Unknown; observed access asks whether expected. Read volume alone does not establish export, unusual behavior or malicious intent. Baseline gaps remain limitations; the fake provider always states that no baseline comparison was performed. Analyst labels are unauthenticated metadata. This synthetic localhost POC has no user authentication; incident scoping is not access control.

## Durable processing

`app/worker.py` uses PostgreSQL `FOR UPDATE SKIP LOCKED`, leases, heartbeats, attempt limits and expired-lease recovery. Publication checks the current lease token under a row lock; stale workers cannot overwrite results. Parse delivery and finding publication are idempotent. Findings/citations/questions and completed status publish atomically. An incident lock and partial unique index prevent concurrent active runs. Equivalent idempotent retries return 202 with the original run, even after uploads change.

Accepted runs freeze evidence/answer membership. Pending evidence is awaited through delayed durable rescheduling; versions bind before retrieval. Partial/failed coverage is explicit; no usable events fails clearly. Runtime is bounded (default 10 minutes from acceptance); pending-file timeout is 3 minutes. Provider/model changes after acceptance fail the run instead of mislabelling provenance. Restarted workers resume persisted state. A crash after a model request but before commit may repeat the paid request; local publication remains idempotent, external billing cannot be exactly once.

## Verification

Tests require an isolated PostgreSQL database named with `poc_test`; they **truncate that database's application tables**. From `backend/`:

```bash
export DATABASE_URL='postgresql+psycopg://poc_test:PASSWORD@127.0.0.1:5432/poc_test'
export TEST_DATABASE_URL="$DATABASE_URL"
alembic upgrade head
python -m pytest -q tests
```

GitHub Actions installs the lock, migrates a clean PostgreSQL service and runs tests. Synthetic fixtures cover routine access without baseline, explicit export with unknown approval, related login/access files, partial parsing and embedded malicious instructions. Contract tests use real SQL/FTS with the fake provider; no paid requests.

## Investigation conversation

Pause or resume only the SIIA assistant from **Git Bash**, while the application is running:

```bash
bash scripts/stop-assistant.sh
bash scripts/start-assistant.sh
# Check its current state:
bash scripts/assistant.sh status
```

These commands control conversations and alert refinement across the app. They do not change the AI provider or stop investigations, uploads, the UI, API, worker or database. The **What we found** analysis box below the green progress icons continues to work. New assistant requests are blocked while paused. The worker cancels queued replies it encounters without calling the provider; resend those questions after resuming. Requests already sent to the provider may finish. Saved messages remain readable. The pause state persists in the shared local evidence volume across container/application restarts, so use `start-assistant.sh` to resume after restarting. UI controls update automatically within a few seconds. Set `COMPOSE_PROJECT_NAME` to target an alternate stack.

If **What we found** shows only “The supplied evidence contains ... usable events. Interpretation requires context.” with a test-provider label, that run used the test provider. Run `bash scripts/start-ai.sh` to restore real AI investigations, then click **Rerun investigation**. Saved test-provider results remain unchanged in history. `start-assistant.sh` only resumes chat/refinement; it does not select OpenAI. To pause chat/refinement while retaining real AI analysis, use `stop-assistant.sh` after starting in AI mode.

On the first page, enter your concern and click **Refine with SIIA** for a clearer draft and suggested evidence types. Review the preview, then choose **Use suggestion** or **Keep my text**. It uses only your description, creates no incident, and reads no files. Editing the description invalidates pending suggestions. Test mode labels the deterministic preview; OpenAI failures preserve the original without a fake fallback. The helper uses the same backend provider/key/model as investigations.

After a run completes, click **Ask SIIA** or scroll to the **SIIA** conversation panel. A shared three-second timer swaps the final IA/AI letters in the heading, jump button and message authors. The wordmark alternates SIIA and SIAI with a brief rotation; reduced-motion preferences suppress the rotation while the text continues alternating. Ask questions such as “Is this activity unusual?”, “Which records support this finding?” or “What evidence is missing?”. The chat uses the selected run's evidence snapshot, retrieves relevant events for each question, and includes up to six prior completed turns. Replies include validated source/calculation links, limitations, and suggested follow-ups. PostgreSQL stores the conversation, so it survives reloads and service restarts. Switching runs switches conversations.

For a larger test, use the three evidence files in [backend/fixtures/large](backend/fixtures/large/README.md): **10,000 database records across 100 analysts**, 102 export events and 205 authentication events. The guide includes an alert, known cases and sample questions. Keep `expected_totals.json` and the guide out of uploads: they contain test answers. Regenerate from Git Bash with `python scripts/generate_large_fixtures.py`. The dataset contains no historical baseline, and AI retrieval remains bounded rather than reviewing every row.

The review screen highlights the analysis in a rectangular **What we found** panel directly below the progress steps, with citations and an expandable original alert. **Investigation history** labels combine the alert, snapshot source filenames, creation time and version, keeping older snapshots distinguishable after new uploads. Repeated demo instructions and promotional captions have been removed; test-provider labels and evidence coverage remain visible or available in details.

Replies run in the durable worker with bounded retries, timeouts and citation validation. No real-provider failure falls back to a fake answer. Chat does not change evidence, approve activity or rewrite findings; save formal analyst answers through the existing question cards and rerun to incorporate new evidence/context. The fake provider can demonstrate the interface, but only the configured OpenAI provider generates real conversational answers. API keys are backend-only.

See [backend verification](backend/VERIFICATION.md) and [frontend verification](frontend/VERIFICATION.md) for actual checks and limitations. Production deployment/access control, SIEM connectors and containment are outside scope. Shared instructions and foundation/UI briefs were located in the ancestor Downloads directory, outside the repository. Their incident contract and approved UI behavior were checked against this implementation; the supplied backend prompt and subsequent frontend/conversation requests extend their earlier scope.

## Grounded investigation results

The main **What we found** paragraph is now calculated from all usable records in the frozen run snapshot. When the concern names an account, its counts, reads, exports, failed outcomes, explicit approval fields and observed window are calculated separately and linked through an account-filtered calculation citation. These are activity totals, not distinct customers or proof of the human operator. No historical baseline comparison is inferred. Retrieval prioritizes the requested account and representative records from each file/action before bounded full-text matches; it still sends at most 60 events/60,000 serialized characters to the model. Model findings remain interpretations requiring review.

Alert refinement explicitly corrects spelling, repeated letters and grammar while preserving account IDs, filenames, IP addresses, dates and numbers. The preview is never applied automatically. The fake test adapter does not perform language correction. OpenAI errors never fall back to that adapter.

Existing completed results remain immutable: rerun an investigation to obtain the revised summary and findings. Conversations use calculated evidence context rather than treating an earlier model summary as source evidence.
