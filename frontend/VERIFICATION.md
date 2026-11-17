# Frontend verification

## Real investigation summary restored — 17 November 2026

The generic summary regression came from API/worker running the explicitly fake provider instead of the OpenAI configuration in `.env`. Restored the running services to OpenAI with fake disabled and retained data and assistant state. Existing saved demo runs are immutable; a rerun generates a new AI analysis.

A real OpenAI investigation of bundled `routine.csv` completed successfully. A focused browser check opened that run and verified the **What we found** region includes analyst_07 and the correct 250-record total, all three progress icons are complete, no demo banner appears, and no page errors occur. Main frontend returned HTTP 200 and API readiness passed. Backend suite including the new mocked-OpenAI/assistant-pause regression: **45 passed**. No frontend rendering change was required for this repair.

## Assistant-only commands — 17 November 2026

Added live pause indicators and disabled controls for **Refine with SIIA** and **SIIA** chat. Existing messages remain readable. The **What we found** analysis below the green progress icons is independent of this switch. Git Bash stop/start/status scripts control the shared backend marker without stopping containers or changing providers.

The Docker TypeScript/Vite build passed. **44 backend tests** and **four browser workflows** passed against isolated test storage/database and the dedicated fake-provider Docker stack. The new optional browser workflow executes actual Git Bash controls, verifies refinement is disabled, completes an investigation while paused, then resumes and receives a test-provider chat reply. The other workflows verify existing investigation, source, history, mobile and error handling. No paid OpenAI call or live-model quality claim is involved. Shell syntax checks passed.

The focused browser workflow passed again after adding explicit assertions for all three green progress icons and the **What we found** analysis while paused. The exact stop/start wrapper scripts also passed on the isolated stack. Promoted the tested API, worker and frontend images to the main local application, retaining its running configuration (verified identical Compose configuration hashes), ports and volumes. Main frontend returned HTTP 200; readiness reported healthy database/storage/provider configuration; API and worker both reported the assistant enabled. The temporary test stack was stopped with volumes preserved. Existing provider mode was retained; no real model request was made.

## Alert drafting helper

Added **Refine with SIIA** beside the initial alert draft, a bounded provider-backed rewrite preview, evidence collection suggestions, and explicit **Use suggestion** / **Keep my text** actions. The original draft is never changed automatically; editing it invalidates pending replies. Empty drafts disable refinement. Demo output is labelled; failures preserve the draft without substituting a fake OpenAI answer. The endpoint reads no evidence and creates no incident/job. No migration or dependency change was needed.

Docker TypeScript/Vite build passed. All 40 backend tests passed against the dedicated `poc_test` database, including validation, no database writes, safe failure/configuration errors and a mocked OpenAI structured-output contract. All three browser workflows passed against the separate fake-provider stack, including mobile preview/dismiss/apply and original draft preservation. Inspected the mobile preview screenshot. No paid OpenAI request was made; live model quality is not evaluated by these checks. API usage follows the [official structured-output guide](https://developers.openai.com/api/docs/guides/structured-outputs).

## Live SIIA/SIAI switching and large dataset

Replaced the CSS-only suffix loop with a shared three-second React timer that changes the actual IA/AI text in the heading, jump action and every assistant author label. This addresses the previous design's static message labels and motion preference disabling the loop. Reduced-motion users now get text alternation without the decorative rotation. Accessible names remain stable. Existing stored messages are preserved.

Docker TypeScript/Vite build passed. All three browser workflows passed in 1.4 minutes. The updated check waits for real IA-to-AI changes, then repeats under reduced motion; it does not manually seek CSS animation frames. The tested frontend image was promoted to the running localhost application without changing its backend or AI provider.

Added a reproducible 10,000-row CSV covering 100 analysts, plus 102 JSON export events and 205 JSONL authentication events in `backend/fixtures/large`. The guide and independent expected totals are tester-only files, not evidence uploads. `scripts.scale_smoke` validated checksums, unique event IDs and actual application parsing, then uploaded the evidence to the isolated fake-provider Docker stack. All 10,307 events parsed without rejection or warnings; the completed run matched the expected 614,838 explicit records and 6,704,640 export bytes. Targeted export evidence for analyst_042 and analyst_087 was retrieved. The run completed in 42.7 seconds on this local test, with 23 retrieved events under the context budget. This is one local demo-provider check, not a production benchmark or real-OpenAI quality evaluation. No existing user data or database volumes were deleted.

## Required fields and SIIA wordmark

Marked the first-page alert and evidence upload with red asterisks. The alert uses native required validation; the staged file input exposes `aria-required` while retaining application validation because its native value is cleared after files are staged. Replaced Ava's UI labels with SIIA. A reusable CSS wordmark keeps SI fixed and flips the suffix IA/AI on a ten-second cycle, displaying SIIA then SIAI. Accessible names stay SIIA, and reduced-motion preferences disable the flip. Message author labels remain static for readability.

The Docker TypeScript/Vite production build passed. All three Playwright workflows passed in 59.1 seconds against the separate fake-provider Docker stack. The main workflow checks required semantics and asterisks, both held animation transforms, a stable accessible name with reduced motion, and existing evidence/conversation/history behavior. Inspected the SIIA and SIAI screenshots and the intake screen. No backend changes or paid model requests were needed.

## UI clarity and Ava

Removed repeated synthetic-data instructions, marketing captions and the source-panel slogan. Renamed the conversation UI and assistant message labels to **Ava**, with an **Ask Ava** jump action. Moved the analysis into a blue-tinted rectangular **What we found** box immediately below progress, retaining citations and placing the original alert in expandable details. Investigation history now identifies snapshot filenames, version, alert and UTC creation time; its names remain stable after additional uploads. Reply provenance and conversation scope are available in expandable details, while demo-provider labels remain explicit.

Strict TypeScript and Vite production builds passed in Docker. All three existing Playwright workflows passed against a separate `investigation-ui-polish` Docker project using the explicitly enabled fake provider. Checks cover the highlighted box after three completed progress steps, Ava, cited sources, conversations and reload, snapshot-specific history labels across reruns, mobile layout, upload validation and network errors. Desktop and mobile screenshots were inspected. No paid AI requests were made and no existing investigation data was used or removed. Backend code and contracts did not change.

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
