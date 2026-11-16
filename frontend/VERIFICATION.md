# Frontend verification

## CI runner compatibility

Pinned `.github/workflows/development.yml` to `ubuntu-24.04` after a reported browser installation failure on Ubuntu 26.04. The pinned Playwright 1.56.1 recognizes Ubuntu 24.04 as supported, while its platform detection marks 26.04 unsupported. The browser installation command and dependency lockfile are unchanged. Checked the workflow diff and whitespace locally; the corrected GitHub Actions run has not been executed from this workspace.

## Conversation extension

Added **Ask the investigation**, with a discoverable **Ask a follow-up question** jump action. The run-scoped panel persists multi-turn conversations through the backend, displays queued/running/failed states, shows provider labels, preserves a retry idempotency key, and opens reply citations in the source panel. It renders all conversation content as escaped text. Chat does not save approvals or modify findings.

The new frontend passed strict TypeScript and production Vite build inside Docker (approximately 269 kB JavaScript / 85 kB gzip and 28 kB CSS / 7 kB gzip). The updated **three browser tests passed in 38.1 seconds** against the production nginx/API/worker/PostgreSQL stack. The main test sends two messages, verifies the prior-turn context counter, opens chat citations, reloads to confirm both replies remain, and switches to a new run to confirm its history starts empty. It also exercises the existing findings/questions/uploads/reruns and mobile source inspection. A conversation screenshot was inspected separately. Backend suite: **37 passed**.

Verification used the explicitly enabled deterministic provider. Real OpenAI conversation is implemented but unverified without credentials. `scripts/start-ai.sh` is the Git Bash entry point for a backend key stored in root `.env`; it forces OpenAI and disables fake replies. `scripts/start-demo.sh` remains an explicitly fake demonstration. Existing records made under the test provider remain labelled as test replies after a configuration change.

Restarted frontend, API, worker and database after the chat test, preserving all volumes. The count/checksum of both completed conversation turns was identical before and after restart (`2:ecb334d70e3ae29767bee6164ad5e97f`), and API readiness reported healthy database/storage/provider configuration. Inspected the desktop conversation screenshot. Documentation links, Git Bash script syntax, and `git diff --check` passed.

16 November 2026, Asia/Calcutta.

Startup follow-up: Docker Engine was available but the database container had exited with code 255 after an engine restart. Restarted the database without removing its volume and added `restart: unless-stopped` for the database. The frontend then returned HTTP 200 and `/health/ready` reported database, storage and provider configuration healthy. Current startup instructions in both READMEs use Git Bash and `bash scripts/start-demo.sh`, which explicitly enables the fake provider, retains the prior Compose project/ports, and waits for both API and frontend readiness. Historical PowerShell command records below describe earlier verification; use the README Git Bash commands for startup.

## Checks performed

- Locked React 19.1.0, React DOM, React Router, Lucide icons, TypeScript, Vite and Playwright dependencies with pnpm 11.25.0. Only esbuild's required build script is enabled in `pnpm-workspace.yaml`.
- TypeScript strict validation and Vite production build passed. The final bundle is approximately 262 kB JavaScript / 83 kB gzip, plus 25 kB CSS / 6.4 kB gzip. No remote fonts or image services are needed.
- Ran browser checks in headless Microsoft Edge against a real localhost Vite proxy, FastAPI process, separate worker, and isolated PostgreSQL 18 test cluster. The backend fake provider was explicitly enabled and visibly labelled in the UI; no frontend API mock fallback was used.
- The three browser tests passed for the full investigation flow, mobile intake/unsupported files, and unknown-incident/network errors. A network failure is deliberately injected only in the error-state test. The main flow includes original source inspection, saved clarification, additional evidence, rerun, run history, and reload of direct incident URLs.
- Inspected generated desktop intake/review and 390 px mobile screenshots. Source previews were refined to compact expandable event rows so gaps and clarification remain easy to reach. Mobile intake had no horizontal overflow.
- A follow-up test caught an intermittent browser request-cancellation error during history navigation. Polling/source effects now ignore stale responses while letting bounded requests finish. The main browser flow then passed **three consecutive repetitions** in 1.2 minutes; console errors remain assertions, not ignored exceptions.
- The frontend Docker image built successfully with Node 22, pnpm frozen lockfile, a TypeScript/Vite build stage, and nginx 1.28 runtime. Compose syntax validated with localhost-only frontend/API ports and a same-origin `/api` reverse proxy.
- The full Docker stack also started successfully with PostgreSQL 17.4 and Python 3.12.10. The migration service exited 0, the database became healthy, and the API smoke passed. The backend regression suite ran in a separate Docker `poc_test` database: **29 passed** in 19.32 seconds. No demonstration database or volumes were deleted.
- Final browser suite against the **production nginx frontend in Docker** at `http://127.0.0.1:15174`: **3 passed in 47.0 seconds**, including desktop investigation, mobile review/source inspection, mobile intake/unsupported formats, direct refresh/history, and actionable network/not-found errors. Browser requests used nginx's `/api` proxy to the container API/worker/PostgreSQL 17 stack. The tested final build passed TypeScript and Vite inside Docker.
- Restarted frontend, API, worker and database without deleting volumes, then ran `scripts.smoke --base-url http://127.0.0.1:18001 --state .test-docker-smoke.json --verify-persistence`: **PASS**, both completed runs and source evidence remained available. The smoke script now waits for readiness to recover after a restart instead of racing database recovery.

The verified Docker demonstration was left running under project `investigation-ui-check` on localhost frontend port **15174** and API port **18001**, using the explicitly enabled fake provider. Separate host test servers and the temporary PostgreSQL 18 cluster were stopped, preserving their data. Stop this demonstration without removing volumes:

```powershell
docker compose -p investigation-ui-check stop
```

Restart those existing containers with their saved environment/ports:

```powershell
docker compose -p investigation-ui-check start
```

Local browser command (the existing default ports were occupied, so independent test ports were used):

```powershell
$env:API_PROXY_TARGET='http://127.0.0.1:18000'
# Start Vite in another terminal:
pnpm dev --port 15173
$env:UI_BASE_URL='http://127.0.0.1:15173'
$env:PLAYWRIGHT_CHANNEL='msedge'
pnpm test:e2e
```

The installed Node runtime and pnpm entry point were invoked by absolute path on this host because Node/pnpm were not initially on PATH. The host build needed permission beyond the Windows filesystem sandbox so esbuild could resolve the project path. The equivalent frozen install/build also succeeded inside the Linux Docker build.

## Scope and limits

- Real OpenAI output quality remains unverified without provider credentials. Test-provider results must not be represented as real AI analysis.
- This is a synthetic localhost POC without user authentication. It provides structured clarification and reruns, not free-form chat.
- Browser answer-confirmation state and interrupted-intake recovery use session storage for the current tab. Durable analyst answers and run inputs are stored by the backend; a new run incorporates those answers. No original source bytes are stored in browser session storage.
- Source previews are bounded and escaped text; original JSON is expandable. All model text, filenames, and analyst text use React text rendering.

See README.md for startup and browser-test prerequisites. Backend behavior and its separate test suite are recorded in `../backend/VERIFICATION.md`.
