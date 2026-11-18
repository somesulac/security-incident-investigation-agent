# Approved two-screen integration

## Workspace case directory

`GET /incidents?offset=0&limit=12` supports Home and Review Investigation. Offset is nonnegative and limit is 1–100. It returns `{items, next_offset}` in descending incident creation-time/ID order. Items include incident metadata, a display title, latest run ID/status and provider. Draft cases have null run fields. The query selects the latest run's title without returning full results, manifests or source data. No write or migration is involved. This shares the existing localhost POC access model; it does not introduce authentication or user ownership.

## Assistant-only control

Git Bash `scripts/stop-assistant.sh` / `scripts/start-assistant.sh` run `python -m app.assistant_control stop|start` inside the API container. `scripts/assistant.sh status` reports state. A `.assistant-paused` marker in the API/worker shared storage volume persists across restarts; it is not evidence and storage reconciliation does not remove it. No containers restart and provider settings do not change.

`GET /assistant/status` returns `{"enabled":true|false}`. Chat-history responses additionally include `assistant_enabled`; `can_chat` is false when paused. New chat submissions and alert refinements return 409 `assistant_paused`. Idempotent chat replays can still retrieve an already accepted turn. The worker checks the marker before dispatching queued chat and before repair calls; paused turns become FAILED with `assistant_paused` without a provider call. Calls already in progress may finish and publish their result. Investigation processing is unaffected. The browser polls status and preserves readable history while disabling assistant inputs. Control is terminal-only; no HTTP write endpoint changes this global local-POC switch.

## Alert drafting helper

`POST /alerts/refine` accepts `{"description":"Someone downloaded customer data."}` (trimmed, 1–5,000 characters). Returns `refined_alert`, `suggested_evidence` (up to five evidence types), `provider` and `model`. It is a synchronous, bounded preview request with at most one model call, a maximum 20-second provider timeout, no automatic retry, no file access and no database writes. Missing provider configuration returns 503; provider failures/refusals or invalid structured outputs return a safe 502. The original draft must remain unchanged until the user chooses **Use suggestion**; **Keep my text** dismisses the preview. Editing the original invalidates pending suggestions. Display the explicit demo-provider label; never fall back to demo after OpenAI fails. The OpenAI path uses [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs) with `store=False`, keeps the configured model, treats the input as untrusted and requests no invented source facts. Suggested evidence types are collection suggestions, not claims that those files exist.

## Conversation extension

The later conversation request adds `GET` and `POST /incidents/{incident_id}/investigations/{run_id}/chat`. Conversation is available for completed runs. The run and incident must match. Chats never modify completed findings, evidence or formal analyst answers.

POST requires an `Idempotency-Key` header and JSON `{"message":"Is this activity unusual?"}` (trimmed, 1–2,000 characters). It durably stores a turn/job and returns 202 with `id`, `incident_id`, `run_id`, `sequence`, `user_message`, `status`, `provider`, `model`, `prompt_version`, `created_at`, `completed_at`, `reply`, and `error`. Same-key/same-message replay returns that turn with 202; conflicting reuse returns 409. One pending reply per run and at most 100 turns per run are enforced under a run row lock and database constraints. Missing configuration is 503; unknown or cross-incident resources are 404; invalid input remains FastAPI 422.

GET returns `items`, `next_after`, current `provider`/`model`, `configured`, `can_chat`, and `turn_limit`. Poll every two seconds while a turn is QUEUED/RUNNING. `after` is an exclusive sequence cursor (default 0); `limit` is 1–100 (default 100). Failed turns expose a safe error and null reply. Completed replies contain `answer`, `citations`, `limitations`, `suggested_followups`, `coverage`, and `history_turns_included`. Citations use the existing evidence/aggregate/analyst-context formats and source-preview navigation. Display all model/user text as escaped plain text.

Each turn reuses the selected run's frozen evidence/answer membership, retrieving against the current question with parameterized SQL/FTS. It includes up to six prior completed turns from that same run, pruned further to the configured context limit. The complete generation context is persisted privately before calling the provider and reused on retries. Schema and current-manifest citation keys are checked before atomic publication. The durable worker supplies leases, fencing, bounded retries and one structured repair attempt. Chat conversation text is explicitly untrusted context, never a source fact or saved approval. Adding evidence or recording an analyst answer still requires a new run to update findings.

Real-provider conversation uses OpenAI Responses structured outputs with `store=False` and locally managed, bounded history. Official references: [structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs), [conversation state](https://developers.openai.com/api/docs/guides/conversation-state). The fake adapter is explicit and never used as fallback.

Base URL `http://127.0.0.1:8000`. JSON unless noted. Interactive OpenAPI is `/docs`, schema `/openapi.json`. Render all filenames, evidence, findings, and analyst text as escaped text. This local synthetic-data POC has no authentication. Incident scoping prevents cross-incident references; it is not user access control.

## Left: Add evidence

1. Create an incident with the alert/concern. Title is now optional, an additive change; existing title-plus-description clients still work.

```http
POST /incidents
Content-Type: application/json

{"description":"Review customer database access by analyst_07"}
```

201 response shape (IDs/timestamps below are illustrative):

```json
{"id":"e848b0ae-e042-454f-b69f-40e492535b5a","title":"Evidence review pending","description":"Review customer database access by analyst_07","status":"OPEN","created_at":"2026-11-16T05:00:00Z","latest_run_id":null,"latest_successful_run_id":null}
```

2. Upload each selected file separately as multipart field `file`. Never send a filesystem path. Show the returned evidence ID/status on that file's row. On retry after an uncertain upload response, refresh the evidence list before uploading again; uploads are not idempotent. SHA-256 can identify repeated bytes, but distinct uploads remain separate sources and both count if included in a run.

```javascript
const form = new FormData();
form.append('file', file);
const response = await fetch(`${base}/incidents/${incidentId}/evidence`, {
  method: 'POST', body: form
}); // Let the browser set Content-Type and its boundary.
```

201 response fields: `id`, `incident_id`, `filename`, `format`, `sha256`, `size`, `status`, `version`, `parser_version`, `parsed_count`, `rejected_count`, `warnings`, `error`, `created_at`. No storage path is returned. New uploads have `UPLOADED`, version `0`, counts `0`, empty warnings, null parser/error. Poll `GET /incidents/{id}/evidence` every 1–2 seconds; states progress through `PROCESSING` to `READY`, `PARTIAL`, or `FAILED`. Display partial counts and warnings, not a generic success check. The request can be accepted before parsing finishes.

Default limits: 20 files per incident, 5 MiB per file, 20,000 logical records per file. Multipart body is limited while streaming to file limit + 64 KiB metadata overhead. Use at most two concurrent upload requests in the UI; server count enforcement serializes persistence per incident. Failed files count toward the limit. Formats: `.csv`, `.json` (array of objects), `.jsonl`, `.txt`, `.log`, strict UTF-8. Extensions select the parser; malformed contents are rejected during processing. Files cannot be executed or fetched as URLs.

3. **Investigate** starts a run. Persist a new idempotency key for this button action; reuse it on network retries.

```http
POST /incidents/{incident_id}/investigations
Idempotency-Key: local-ui-action-1
Content-Type: application/json

{}
```

202 returns the full run object. Empty body `{}` includes all evidence and answers existing when accepted. To choose a subset, send `{"evidence_ids":["..."],"answer_ids":["..."]}`. An omitted list means all current members; an empty answer list means none. Empty evidence is invalid. Membership freezes on acceptance; pending evidence binds its completed version before retrieval. Later uploads/answers require a new run. Equivalent idempotent replay returns the same run with 202, including if already completed. Reusing the key with different explicit input is 409. A second active run is 409. Refresh/retry the existing run rather than issuing another start.

## Right: Review investigation

Poll `GET /incidents/{incident_id}/investigations/{run_id}` every 1–2 seconds until `COMPLETED` or `FAILED`. The run has:

```json
{
  "id":"run UUID","incident_id":"incident UUID","sequence":1,
  "idempotency_key":"local-ui-action-1","request_hash":"SHA-256",
  "status":"RUNNING","stage":"ACTIVITY_ANALYSIS",
  "evidence_snapshot":[{"id":"evidence UUID","version":1,"parser_version":"parser-v1"}],
  "answer_ids":[],"warnings":[],"manifest":null,"result":null,"error":null,
  "provider":"openai","model":"configured model","prompt_version":"investigation-v1",
  "created_at":"UTC ISO timestamp","started_at":"UTC ISO timestamp","completed_at":null
}
```

Stages: `EVIDENCE_PROCESSING`, `ACTIVITY_ANALYSIS`, `FINDINGS`. Show stage-based progress; do not infer precise percentages. `FINDINGS` means generation/validation is underway; only `COMPLETED` means ready. Run statuses: `QUEUED`, `RUNNING`, `COMPLETED`, `FAILED`. Failed runs contain a safe error code and no partial result. Pending file timeout can exclude files; display all run warnings. If no usable events remain the run fails.

Completed `result` includes:

- `title`, `summary`, `summary_citations`.
- `observed_time_range: {start,end}` in UTC where known; `entities` arrays for account, system, source/destination IP and resource. Ambiguous times retain original text in the timeline and preview.
- `timeline` with manifest reference keys, original and UTC timestamps, account/action. This timeline is retrieved context, not the complete source dataset. `correlations` describe explicit shared attributes across files, without asserting causality.
- `findings`: `id`, `title`, `claim`, `classification` (`observation`/`hypothesis`), `explanation`, `limitations`, `citations`.
- `evidence_gaps`, `questions`, `next_steps`, `coverage`, `warnings`, and labelled `analyst_context`.

Use real result values, never the mockup's illustrative record count/title. Show “Review needed” as UI review guidance, separate from the incident's persistent `OPEN` status.

### Citation-to-source navigation

An evidence citation is:

```json
{"kind":"evidence","evidence_id":"UUID","version":1,"event_id":"UUID","locator":"row:2"}
```

Open `GET /incidents/{incident_id}/evidence/{evidence_id}/preview?version=1&locator=row%3A2`. Without locator, page with `offset=0&limit=20`; max limit 100. Response: `{"items":[{"event_id":"UUID","locator":"row:2","content":"JSON-serialized original record","truncated":false,"version":1}],"next_offset":null,"status":"READY","warnings":[]}`. Follow `next_offset` until null. Each content item is capped at 8,000 characters; total page content at 64,000. Truncation is explicit. Preview is a source representation, not a browser download of original bytes; immutable originals are stored with checksums for backend verification. Rejected records remain in those original bytes but have no normalized preview event.

Locator conventions: CSV `row:1` is the first logical DATA record, excluding the header; quoted multiline cells remain one record. JSON `/0` is the first array object (JSON pointer). JSONL `line:1` uses physical 1-based line numbers including skipped blank lines. Text `lines:1-1` identifies a physical line; no unsupported structured extraction is inferred.

Computed claims use an aggregate citation:

```json
{"kind":"aggregate","algorithm":"python-full-snapshot-v1","filters":{"incident_id":"UUID","snapshot":[{"id":"UUID","version":1,"parser_version":"parser-v1"}],"account":null,"action":null,"resource":null,"start":null,"end":null},"values":{"event_count":3,"record_count_total":250,"record_count_present":3,"bytes_total":0,"bytes_present":0,"actions":{"SELECT":3},"accounts":{"analyst_07":3},"group_limit":20,"observed_export":false,"observed_access":true,"time_range":{"start":"UTC ISO timestamp","end":"UTC ISO timestamp"}},"input_event_count":3}
```

Show the formula/provenance and links to the citation's snapshot evidence previews. `record_count_total` sums only explicit nonnegative integer counts, not an inferred number of exported records. Present-field counts distinguish missing values from zero. Action/account breakdowns are capped at the top 20 groups; overall counts/totals/time range cover the complete usable snapshot. Entities/correlations and retrieved timeline are bounded. A citation to analyst context is `{"kind":"analyst_context","answer_id":"UUID"}`; resolve it through the run's `manifest.analyst_context` and label it as analyst-provided, unverified context.

### Focused answers and reruns

Render `result.questions` as returned. Explicit export events can produce approval options **Approved**, **Not approved**, **Unknown**. Access events produce **Expected**, **Not expected**, **Unknown**. Large read counts alone do not trigger export approval questions. Questions are deterministic and limited to one relevant unresolved context question per run. An existing answer, including Unknown, prevents repeating that same question; a newly observed export can still require its own approval question. When every relevant source event explicitly supplies recognized `export_approved`/`approval`/`approved` or `access_expected`/`expected` context, the matching question is omitted. These source attributes remain evidence assertions, not independent proof of approval.

```http
POST /incidents/{incident_id}/questions/{question_id}/answers
Content-Type: application/json

{"option":"Unknown","explanation":"Checking with the database owner","analyst_label":"Local analyst"}
```

201 returns `id`, `incident_id`, `question_id`, `option`, `explanation`, `analyst_label`, `created_at`. The label is metadata, not authenticated identity. Answers are append-only and never rewrite completed findings. Additional uploads use the same upload endpoint. Then start a new investigation with a **new** idempotency key.

`GET /incidents/{id}` returns `latest_run_id`, `latest_successful_run_id`, and `display_title` from the latest successful result. A failed rerun must not hide the earlier successful review. `GET /incidents/{id}/investigations` lists run metadata in descending sequence; fetch individual runs for results/history. Original description/title are preserved; `display_title` follows evidence-derived results.

## Errors and readiness

Nonvalidation errors use `{"error":{"code":"run_active","message":"An investigation is already active"}}`. FastAPI input errors retain `{"detail":[...]}`. Statuses: 201 creation; 202 accepted/replayed run; 404 unknown or wrong-incident resource; 409 active run, file-count or idempotency conflict; 413 byte/body limit; 415 format; 422 invalid input, invalid option or no usable evidence; 503 configuration/database/storage unavailable. A model failure after acceptance appears as a terminal failed run, not an HTTP success with fabricated findings. Run errors include a machine-readable code and safe message. Provider errors are sanitized to avoid persisting sensitive provider response text.

`GET /health/live` checks API liveness. `GET /health/ready` checks database/migration availability, writable evidence storage, and provider configuration without making a paid request. It does not verify model access or worker liveness. Poll run progress for worker activity.

## Calculated summary and account focus (v2)

New runs use `prompt_version: investigation-v2-grounded`. `result.summary_origin` is `calculated-evidence-v2`: the primary summary is composed from full-snapshot calculations, independently of model prose. `result.focus` includes `accounts` and `unmatched_accounts`. Account-specific counts/time ranges and summary citations use `aggregate:account:<account>` with `filters.account` and `algorithm: python-full-snapshot-v2`; global totals use `aggregate:activity`. `values.action_totals` separates per-action events, records and bytes; approval counts preserve unknown/conflicting fields. The observed time range is scoped to matching accounts when present. Completed earlier runs remain unchanged.

Findings and conversation replies undergo citation checks plus conservative rejection of unsupported numbers, certain aggregate contradictions and unsupported security conclusions. One repair attempt is allowed. Investigation reports omit still-unverified findings and expose the omission through `evidence_gaps`, `warnings` and `result.grounding.filtered_findings`, retaining calculated facts and supported findings. If every model finding is omitted, an explicitly calculated observation is supplied. Invalid citations/schema still fail the run; chat grounding failures use `unsupported_model_claim`. The report title is derived from evidence account/system names, and unused model summary prose is never published. This is not a complete semantic proof. Model context is still bounded. Alert refinement explicitly corrects ordinary prose spelling/grammar and preserves exact identifiers. Main project `investigation-ui-check` rejects the fake provider; `start-demo.sh` uses a separate project and ports.
