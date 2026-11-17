# Verification record

## Restored real investigation analysis — 17 November 2026

Diagnosed the generic **What we found** text as a runtime provider mismatch: API and worker were explicitly running `fake`/`true`, although root `.env` specified `openai`/`false`. The latest saved demo runs contained the exact deterministic template; older OpenAI runs contained detailed analysis. Restored API and worker to OpenAI with fake mode disabled, keeping evidence, completed runs, ports, model and assistant pause state. No investigation prompt or result rendering change was necessary.

Added a regression test exercising the actual OpenAI investigation adapter with a mocked SDK while the assistant is paused. It verifies detailed structured summary preservation, resolved citations, no fake-provider generation, and refinement/chat remaining blocked. Complete suite: **45 passed**, one existing deprecation warning, using the dedicated `poc_test` database.

One live OpenAI verification used the bundled three-row `routine.csv` in a separately named verification incident. It completed with a detailed account/system/action/time-window summary, the correct total of 250 explicitly recorded records, four summary citations, and appropriate missing-baseline limitations. No existing run was overwritten. API/worker report `openai` with fake disabled; readiness and frontend HTTP checks passed. This establishes one successful real-model investigation, not general model-quality assurance.

## Assistant-only pause and resume — 17 November 2026

Added terminal-only Git Bash controls for chat and alert refinement using a shared persistent storage marker. Investigations, readiness and stored conversation history remain available while paused. New assistant calls return `409 assistant_paused`; queued chat checks the marker before provider calls and repair attempts. Requests already dispatched may finish. No schema migration, provider switch or dependency change is involved.

The complete container suite passed **44 tests** in the dedicated `poc_test` database (one existing Starlette/AnyIO deprecation warning). New tests cover safe idempotent replay, blocked chat/refinement, successful investigations while paused, resume, cancellation without provider calls, pause during an in-flight reply/repair, idempotent CLI actions, and storage cleanup preserving the marker. OpenAPI was regenerated. These are deterministic-provider/mocked checks; no paid OpenAI request was made.

## Conversation extension verification

The user subsequently requested conversational AI. Added persistent `chat_turns`, revision `0002`, run-scoped chat endpoints, question-aware SQL/FTS retrieval, a bounded OpenAI Responses structured-output conversation adapter, and durable fenced worker processing. Completed investigation results remain unchanged by chat. No API key was available for a paid real-provider smoke; real model output quality remains unverified.

Checked current structured-output and conversation-state usage against official OpenAI documentation. In a dedicated Docker `poc_test` database, migrated `0001 → 0002` and ran the complete backend suite: **37 passed**, one Starlette/AnyIO deprecation warning, in **16.68 seconds**. `alembic check` returned `No new upgrade operations detected.` The eight added tests cover multi-turn history, exact aggregates and retrieved evidence passed to the provider, immutable findings, source/run/incident isolation, pagination, input/configuration validation, idempotent replay, concurrent sends, expired-lease fencing/duplicate delivery, rejected foreign citations, malicious question text kept as context, provider failure without fallback, and a mocked OpenAI SDK structured-call contract. The SDK test makes no network request and does not establish actual model behavior.

The application Compose migration succeeded against its retained data; the updated OpenAPI snapshot includes the chat endpoints. Git Bash `start-ai.sh` passed syntax validation; a real-key startup was not performed. The explicitly fake `start-demo.sh` built and started the new code successfully. See the frontend verification record for the browser conversation flow.

Performed 16 November 2026, Asia/Calcutta.

## Verified

- Installed pinned direct dependencies into ignored workspace `.python-deps`; generated `requirements.lock` from resolved packages. Host Python was the installed pgAdmin embedded Python 3.13.14. `scripts/dev_runner.py` adds local dependency/backend paths for this embedded interpreter, which ignores PYTHONPATH. Standard Python users should use the README virtual environment commands.
- Initialized a **new, isolated** PostgreSQL 18.6 cluster at ignored `.test-postgres`, localhost port 55432, database/user `poc_test`. No pre-existing databases or volumes were cleared. The test suite truncates only this designated test database. The normal Compose target is PostgreSQL 17.4.
- Ran `alembic upgrade head` against the clean database: passed. The initial revision creates all application tables and indexes, including PostgreSQL full-text GIN and active-run uniqueness.
- Ran the PostgreSQL API/parser/retrieval/worker suite: **29 passed** in 25.92 seconds, one Starlette/AnyIO deprecation warning. Final invocation from repository root:

```powershell
$env:TEST_DATABASE_URL='postgresql+psycopg://poc_test@127.0.0.1:55432/poc_test'
& 'C:\Program Files\PostgreSQL\18\pgAdmin 4\python\python.exe' backend/scripts/dev_runner.py pytest -q backend/tests
```

Tests cover validation/persistence; all source formats; malformed/partial parsing; exact locator previews; file/count/stream limits and single-file enforcement; concurrent upload/run/claim behavior; real SQL/FTS retrieval supplied to fake generation; aggregate correctness; incident/run snapshot isolation; nonexistent and actual cross-incident citations; baseline gaps; explicit export options; suppressing questions when source context is already present; explicit exclusion of failed files; answer ownership/validation; rerun history; duplicate delivery; expired lease fencing/recovery; durable pending-evidence rescheduling and timeout; provider timeout/retry; structured repair; invalid output terminal failure; missing credentials; context budgets; and injection text passed only as data.

- Started the FastAPI HTTP server and a **separate worker process** using fake-provider settings and persistent workspace storage:

```powershell
$env:DATABASE_URL='postgresql+psycopg://poc_test@127.0.0.1:55432/poc_test'
$env:PROVIDER='fake'
$env:ENABLE_FAKE_PROVIDER='true'
$env:STORAGE_DIR="$PWD\.test-storage"
# In separate terminals:
& 'C:\Program Files\PostgreSQL\18\pgAdmin 4\python\python.exe' backend/scripts/dev_runner.py uvicorn app.api:app --host 127.0.0.1 --port 18000 --no-access-log
& 'C:\Program Files\PostgreSQL\18\pgAdmin 4\python\python.exe' backend/scripts/dev_runner.py app.worker
# Smoke client:
& 'C:\Program Files\PostgreSQL\18\pgAdmin 4\python\python.exe' backend/scripts/dev_runner.py scripts.smoke --base-url http://127.0.0.1:18000
```

Result: `PASS: create/upload/investigate/cited-preview/answer/rerun/history`. It creates an incident, uploads synthetic CSV, starts/polls a run, resolves a finding's aggregate source to a versioned preview, submits Unknown, reruns, and saves both run references to ignored `.test-smoke.json`.

- Stopped API/worker, restarted the isolated PostgreSQL cluster with `pg_ctl ... -m fast -w restart`, restarted API, and ran:

```powershell
& 'C:\Program Files\PostgreSQL\18\pgAdmin 4\python\python.exe' backend/scripts/dev_runner.py scripts.smoke --base-url http://127.0.0.1:18000 --verify-persistence
```

Result: `PASS: both completed runs and evidence persist after restart`. No database/evidence storage was removed. Subsequent isolated tests reset the test database by design; the ignored smoke state is a record of that prior run, not permanent demonstration data.

- Generated the committed OpenAPI snapshot with `scripts.export_openapi` and validated `docker compose config --quiet` successfully.
- `alembic check` passed: `No new upgrade operations detected.` Local Markdown documentation links passed an existence check.
- `git diff --check` passed (Git only reports local LF/CRLF conversion notices).

## Unverified / limitations

- **Real OpenAI calls and output quality:** no OPENAI_API_KEY was available. Fake-provider contract success is not real-model verification. The adapter uses the official documented Responses structured-output API, configured timeouts/output caps, and no automatic fallback. Mechanical citation checks do not prove a model interpretation is supported semantically.
- **Container verification update after the frontend request:** the earlier Docker registry DNS failure was resolved on retry. The complete Compose application built and started under project `investigation-ui-check`, with frontend port 15174 and API port 18001. The backend image installed the frozen lock on Python 3.12.10, migration exited 0, and PostgreSQL 17.4 became healthy. The API smoke flow passed through those containers. A separate `poc_test` database was created inside the isolated project, migrated, and used for a Linux container regression run: **29 passed**, one Starlette/AnyIO deprecation warning, in 19.32 seconds. The application demonstration database was preserved. Frontend Docker/browser and restart checks are recorded in `../frontend/VERIFICATION.md`.
- **Frontend integration update:** React frontend implementation was subsequently requested and added. See `../frontend/README.md` for the working screen flow, Docker start commands, and real-HTTP browser tests.
- **Deployment:** localhost synthetic-data POC only. No authenticated identity or cross-user access control, no SIEM/containment/chat. Readiness checks configuration/storage/database, not a paid model request or worker liveness.

The foundation briefs were found in `C:\Users\somesulac\Downloads\docs` during the final ancestor-instruction audit. They were read and checked for compatibility. The additive description-only incident input and latest-run/display-title response fields are documented in INTEGRATION.md.
