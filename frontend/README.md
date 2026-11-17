# Security Investigation frontend

React 19, TypeScript, Vite, React Router, Lucide icons, and responsive CSS. Implements the supplied two-screen reference against the real backend API. There is no frontend mock-data fallback.

## Start the complete application

Open Docker Desktop and wait for **Engine running**. In **Git Bash**, from repository root:

```bash
cd /c/Users/somesulac/Downloads/poc/security-incident-investigation-agent
bash scripts/start-demo.sh
```

This builds/starts the earlier `investigation-ui-check` project, waits for readiness, and explicitly enables a deterministic demo without model credentials:

```dotenv
PROVIDER=fake
ENABLE_FAKE_PROVIDER=true
```

For real AI investigations and conversation, create `.env` with `cp -n .env.example .env`, open it using `notepad.exe .env`, and set `OPENAI_API_KEY`/`OPENAI_MODEL`. Then use the real-provider script below. It selects OpenAI, disables fake replies, and keeps the same URLs. API keys belong only in backend environment variables, never in any `VITE_` variable.

```bash
# Start using your OpenAI key from .env:
bash scripts/start-ai.sh
docker compose -p investigation-ui-check ps --all
```

The demo opens at **http://127.0.0.1:15174**; API documentation is **http://127.0.0.1:18001/docs**. Docker Desktop must be running and the application containers must be started. nginx serves the production frontend, forwards `/api` to FastAPI, and provides SPA routing for direct incident URLs. Ports remain localhost-only. Generic Compose defaults, without the demo script or port overrides, are 5173/8000.

```bash
# Inspect startup problems:
docker compose -p investigation-ui-check logs --tail=100 frontend api worker migrate db
# Stop/start existing containers without deleting data:
docker compose -p investigation-ui-check stop
docker compose -p investigation-ui-check start
```

For a first walkthrough, enter “Review customer database access”, select `backend/fixtures/routine.csv` from the repository, and click Investigate. Open a finding's calculation and source file, answer the expected-access question, then add `backend/fixtures/export.json` and rerun. The explicit export can introduce an approval question while the first run stays available in history.

## Local frontend development

Requires Node 22.13+ and pnpm 11.25.0. Start the API and worker as described in root README. Then:

```bash
npm install --global pnpm@11.25.0
cd frontend
pnpm install --frozen-lockfile
pnpm dev
```

The default dev proxy forwards `/api` to `http://127.0.0.1:8000`. Override the backend target with `API_PROXY_TARGET`, or copy `.env.example` to `.env` here and set `VITE_API_BASE_URL` for a different API origin. Cross-origin access requires that origin in backend CORS settings. Docker uses a same-origin nginx proxy and needs no frontend CORS workaround.

```bash
# Example alternate development ports:
export API_PROXY_TARGET='http://127.0.0.1:18000'
pnpm dev --port 15173

# TypeScript validation and production bundle:
pnpm build
```

## Flow

Assistant-only pause/resume is available from repository-root Git Bash: `bash scripts/stop-assistant.sh` and `bash scripts/start-assistant.sh`. The UI polls the shared state and shows **Paused**, disables chat/refinement, and keeps saved replies readable. Investigations remain available. `bash scripts/assistant.sh status` reports state; pause persists across application restarts. For the optional real-command browser test, set `ASSISTANT_TEST_PROJECT=investigation-ui-polish` with that dedicated demo stack and `UI_BASE_URL` configured.

1. `/incidents/new`: enter a concern and select/drop files. Both mandatory fields have red asterisks and accessible required semantics. Optionally click **Refine with SIIA** to preview a clearer alert and evidence suggestions. **Use suggestion** applies it; **Keep my text** dismisses it. Nothing is applied automatically, and editing the draft discards stale suggestions. The helper sends only the description to the backend provider, with explicit demo labels and safe errors. Remove unwanted files before submission. Investigate creates the incident, uploads each file separately, then accepts a durable run. File rows distinguish selected files from uploads. On partial upload/start failure, use **Continue to saved evidence** to inspect successful uploads; refreshing can recover the saved incident within the same tab.
2. `/incidents/{id}?run={runId}`: polls server state, displays genuine stage progress, findings/citations, entities/time window, gaps, questions and source previews. Evidence references open versioned events; aggregate references expose calculation values, filters and links to input files. Raw original records are expandable, escaped text.
3. Review the highlighted rectangular **What we found** box below the progress steps, including its citations and expandable original alert. Select an answer, optionally add context, and Save answer. Then rerun to incorporate it. Additional evidence belongs to a new run. **Investigation history** names each saved run using the alert, its snapshot filenames, creation time and version. History and the latest successful results remain accessible even when a later run fails. A fake-provider run is explicitly labelled as a demonstration.

4. Click **Ask SIIA** to open the **SIIA** conversation panel for a completed run. A single shared timer changes the heading, jump button and message-author text between SIIA and SIAI every three seconds. Each change briefly rotates in; reduced-motion preferences remove the rotation while retaining the text changes. Accessible names stay SIIA. Send a question, inspect the reply's citations in the source panel, and ask a follow-up. Conversation history survives refresh; each run has its own history. Compact provider labels distinguish deterministic demo replies from OpenAI replies. Expand **Reply details & limitations** for retrieval coverage, prior-turn context and the model, or **About this conversation** for the selected investigation and how answers are used. Chat messages do not become saved approvals or alter completed findings. Replies are processed asynchronously, with visible queued/running/failed states and no mock fallback.

Missing baselines do not establish abnormality; the UI renders actual backend findings, not the mockup's example numbers. Source timestamps stay as supplied in previews; normalized times elsewhere are labelled UTC. Warnings and partial parsing remain visible.

## Browser checks

Use a dedicated synthetic-data API/database/worker with `PROVIDER=fake` and `ENABLE_FAKE_PROVIDER=true`. Tests create incidents and never delete existing ones. They require no paid provider calls.

```bash
cd frontend
pnpm exec playwright install chromium
# API/worker must be running on 8000. Playwright starts Vite automatically.
pnpm test:e2e

# Or use an already-running frontend (including Docker):
export UI_BASE_URL='http://127.0.0.1:15174'
pnpm test:e2e

# Optional installed Edge browser on Windows:
export PLAYWRIGHT_CHANNEL='msedge'
pnpm test:e2e
```

The tests cover full real-HTTP intake/investigation/source/answer/additional-upload/rerun/history, direct refresh, mobile layout, unsupported files, unknown IDs and a deliberately aborted network request. Browser console errors fail the main flow. Root CI builds the frontend and runs these tests with a PostgreSQL service and separate API/worker.
