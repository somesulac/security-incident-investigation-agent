# Payment instruction assurance

The second use case is separate from Customer DB investigations. Its deterministic rules do not use an LLM and do not submit, block, release or recall bank payments. There is no claim that these workflows are exclusive to this product.

## API

- `POST /payment-reviews`: multipart `title`, `workflow` (`tax`, `integrity`, `collision`, `settlement`, `obligation`, `batch`, `refund`, `all`) and one CSV/JSON file per role (up to eleven). `payments` is mandatory as the review context. Header `Idempotency-Key` is required. Equivalent retries return the saved review; changed evidence under the same key returns 409. A new key creates a new immutable review.
- `GET /payment-reviews?offset=0&limit=12`: separate saved review directory; returns `items` and `next_offset`.
- `GET /payment-reviews/{id}`: saved results, rule version and file manifest (filename, SHA-256, original byte size, record count).
- `GET /payment-reviews/{id}/sources/{role}/rows/{row}`: a 1-based parsed record, masked account/taxpayer identifiers and whitelisted fields. CSV references count logical data records, not physical lines. History previews omit peer client references. Original bytes are retained transactionally in PostgreSQL and are not exposed through a raw-download endpoint.

Limits: CSV or JSON array, UTF-8 (optional BOM), 1 MiB per file, 4 MiB combined, 5,000 records combined, 40 columns per record, 1,000 characters per value. Reject malformed input rather than silently dropping records. File uploads are data only. Do not place secrets or real personal data in committed examples.

## Evidence roles

The downloadable synthetic files in `frontend/public/payment-examples/` define the headers. JSON keys use the same names. Account IDs and references should be strings to retain leading zeros. Decimal amounts must be positive, finite and have at most four decimal places. Currency uses a three-letter code. Dates use `YYYY-MM-DD`; approval and submission timestamps require an explicit timezone offset.

| Role | Required columns |
| --- | --- |
| payments | payment_id, client_ref, beneficiary, account, amount, currency, purpose |
| tax_register | authority_id, country, account, currency, payment_route, taxpayer_id, tax_period, assessment_ref, valid_from, valid_to |
| approvals | payment_id, client_ref, beneficiary, account, amount, currency, status, approved_at, expires_at |
| bank_file | payment_id, client_ref, beneficiary, account, amount, currency, submitted_at |
| beneficiary_history | client_ref, account |
| shared_accounts | account, reason |
| bank_receipts | payment_id, client_ref, beneficiary, account, amount, currency, status, receipt_id, executed_at |
| tax_settlements | payment_id, authority_id, country, taxpayer_id, tax_period, assessment_ref, amount, currency, status |
| batch_controls | batch_id, currency, expected_count, expected_total |
| refund_instructions | refund_id, original_payment_id, client_ref, account, amount, currency |
| original_funding | original_payment_id, client_ref, payer_account, amount, currency |

Tax payments additionally need authority_id, country, taxpayer_id, tax_period, assessment_ref, payment_route and scheduled_date in `payments`. Register matches use the complete obligation identity, then compare account, currency, payment route and date validity. Ambiguous entries are gaps. Other purposes are not applicable to the tax check. The uploaded register is not independently authenticated and the rules do not calculate tax liability or give tax advice.

Integrity matches payment ID, compares client reference/beneficiary/account/amount/currency across all three records and verifies `status=approved` plus timezone-aware approval validity at the recorded submission time. Missing records are gaps; duplicates and unlisted bank instructions require review. These checks inspect exported instructions; they do not verify what a bank ultimately executed. Amount comparison uses Decimal. Account comparison removes whitespace/hyphens and folds case without discarding leading zeros. Beneficiary comparison folds case/whitespace; other reference values are exact.

Collision checks group normalized accounts across the supplied current payments and authorized history. More than one distinct pseudonymous client reference requires review unless an explicit shared-account exception includes a reason. It does not infer malicious intent or use global data. Other clients' identities are not included in results. A review without history can identify within-file collisions but reports gaps when broader evidence is absent.

## Result semantics

Additional workflows: execution reconciliation requires a unique receipt explicitly marked `settled`, checks fields against the final bank instruction, checks time order and flags reused receipt IDs/unlisted payments. Obligation balances require `authorized_amount` on the register and a supplied tax settlement history; they sum current requests plus prior settled payments using Decimal, reject repeated settlement IDs and flag already-settled current IDs. This does not establish the actual tax liability or complete settlement history. Batch totals require `batch_id` on bank instructions and independently prepared controls, with separate currency groups. Refund checks compare client/currency/destination against original funding and sum all supplied refunds per original payment; refunds outside the uploaded evidence are not assessed.

`MATCH`: matched the supplied records for this check. `REVIEW`: explicit mismatch, duplicate, unlisted instruction or unexpected shared destination. `GAP`: missing, ambiguous or invalid evidence prevents a conclusion. `NOT_APPLICABLE`: payment is outside the selected check's purpose. Overall precedence: REVIEW, GAP, MATCH, NOT_APPLICABLE. Summary counts include grouped obligations and batches, not distinct payments. Rerun by creating a new review; no endpoint changes completed results.

## Synthetic example expectations

Three payments and eleven input files produce six REVIEW outcomes: PAY-101 tax destination, PAY-101 changed final instruction, PAY-102 cross-client account collision, PAY-102 execution amount mismatch, PAY-100 obligation amount exceeded, and REF-101 wrong refund destination. Batch controls match. The example has seventeen check results: ten MATCH, six REVIEW and one NOT_APPLICABLE. The example bank/authority names and account IDs are fictional. Dates are intentionally fixed so example outcomes remain reproducible. Identical synthetic inputs are supplied in `backend/fixtures/payments` for standalone backend/container tests.

## SIIA payment assistant

Migration 0004 adds review-scoped `payment_chat_turns`. `GET /payment-reviews/{id}/chat` returns saved turns and assistant/configuration status. `POST` on the same path accepts `{message, focus}` plus an Idempotency-Key and queues a durable `payment_chat` job. Focus must be one of this review's checks. One active question and thirty total questions per review are allowed. Equivalent retries replay the existing turn; changed questions under the same key return 409.

The assistant uses up to twelve relevant check results plus masked, whitelisted cited source fields, bounded by the context-character budget. Prior six completed turns are conversation only. Calculated bank instruction/receipt differences are supplied by code. Responses require structured output, scoped citations and numerical validation, with one repair per attempt. Worker leases, recovery, retry limits and publication fencing apply. Messages remain separate from immutable check results. SIIA cannot approve payments, change flags or perform bank actions. Shared pause/resume controls apply. No provider failure falls back to a test response.

The main application uses the configured OpenAI provider. A live check on 29 November 2026 returned an authentication error: configure valid backend credentials/model access for real replies. Deterministic/mocked tests validate processing and controls, not real model output quality.

## Storage and deployment

Migration 0003 adds `payment_reviews` and `payment_sources`; existing incident/run data is unchanged. Raw source bytes, hashes and calculated results publish in one database transaction. No additional dependencies or credentials are required for the seven deterministic checks. SIIA requires the configured AI provider. The existing localhost/no-authentication limitation applies; privacy-aware result shaping is not access control.
