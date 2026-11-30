# Payment security: UI flow and synthetic testing

## Start and navigate

Run `bash scripts/start-ai.sh` from Git Bash in the repository, with Docker Desktop running. Open http://127.0.0.1:15174. The existing Customer DB workflow uses the configured OpenAI provider. Payment checks use deterministic code and make no model calls.

Home has two dropdowns and two workspace links:

1. **Customer DB workflows** -> Open Customer DB, Add Evidence or Review Investigation. Existing saved investigations and URLs remain available.
2. **Payment security workflows** -> Open Payment Security, choose one of seven checks, or run all seven.
3. The payment workspace has seven feature cards and its own saved-review directory. It does not mix payment records into Customer DB case history.

## Run the synthetic example

1. Open Payment Security -> New payment review.
2. Click **Load synthetic example**. The title and eleven evidence files are populated, with a visible synthetic-data notice.
3. Leave Workflow on **All seven checks**, or choose one workflow to see only its inputs and results.
4. Click **Run payment checks**. Results are calculated from the uploaded records and saved.
5. Switch between the seven check tabs. Read each reason and click its record links to inspect masked source fields.
6. Expand **Evidence inventory and review limitations** for filenames, SHA-256 hashes, record counts and rule version.
7. Export results if needed. Reload the page, then return through Saved payment reviews to confirm persistence.

Synthetic data is useful for repeatable testing; users can upload their own authorized records using the same columns. It is not required to operate the workflow. This unauthenticated localhost POC should be demonstrated with synthetic records.

## Expected results

| Workflow | Expected synthetic outcome |
| --- | --- |
| Tax payment validation | PAY-100 matches; PAY-101 destination differs from register; PAY-102 is not a tax payment. |
| Approval-to-bank-file integrity | PAY-100 and PAY-102 match; PAY-101 final account differs. |
| Cross-client beneficiary review | PAY-102 destination appears under two distinct client references and requires review. Peer identities are omitted. |
| Bank execution reconciliation | PAY-102 receipt is 700 INR against an 800 INR instruction and requires review. |
| Tax obligation balance check | PAY-100: 1,250 requested + 300 previously settled = 1,550 against 1,500 authorized; review required. PAY-101 is within its supplied amount. |
| Payment batch control totals | BATCH-DEMO: three instructions totaling 3,000 INR; controls match. A matching total does not clear account mismatches in other tabs. |
| Refund destination verification | REF-100 matches the original payer; REF-101 proposes a different destination and requires review. |

Overall: **6 review results, 10 matches and 1 not applicable**. These are 17 check results, not 17 payments. No money is transferred, blocked or recalled.

## Ask SIIA about a payment flag

Open the saved review, select Bank execution reconciliation, then scroll to SIIA payment assistant. Ask `Why is PAY-102 flagged? Explain the instructed amount, receipt amount and difference.` With a valid AI connection, expect the supplied 800/700 amounts and code-calculated 100 difference, supporting record links and limitations. Ask what to verify next; suggested causes are not established facts. Reload to verify saved conversation. Original calculated checks must remain unchanged. The live credential check on 29 November 2026 returned an authentication error; update the backend AI configuration before expecting real replies. Payment checks remain usable without AI.

## Change the example to test behavior

Download examples from the intake cards. Make edits locally and upload the changed file in a **new review**. Prior reviews remain unchanged.

| Test | Change | Expected result |
| --- | --- | --- |
| Correct tax destination | Change PAY-101 account in payments.csv to TAX000009 | Its tax validation matches the register. Integrity still reflects the independently uploaded approval/bank details. |
| Missing approval evidence | Remove Approved transactions before running | Integrity reports evidence gaps. |
| Expired approval | Put a submitted_at later than expires_at | Integrity requires review. |
| Expected shared payee | Add PAY000333 with a reason to shared_accounts.csv | PAY-102 collision is accepted as a supplied exception; other checks remain independent. |
| Correct bank execution | Set PAY-102 receipt amount to 800.00 | Execution reconciliation matches. |
| Correct obligation evidence | Change DEMO-TAX-A authorized_amount to 1600.00 | Obligation balance matches the new supplied cap; this is not an independent liability calculation. |
| Wrong batch controls | Change expected_total from 3000.00 to 3100.00 | Batch check requires review. |
| Correct refund destination | Change REF-101 account to FUND0002 | Refund destination check matches. |
| Excessive combined refunds | Add a second REF-100 funding-linked refund so combined refunds exceed 500 | Refund checks require review. |
| Invalid amount or time | Use NaN or a timestamp without a timezone | The affected check cannot match; missing/invalid evidence is reported. |
| Mobile navigation | Use a 390px-wide viewport, choose each use case and open a review | Dropdowns, intake and results remain usable without horizontal overflow. |

## Automated verification

Backend tests require a dedicated PostgreSQL database whose name contains `poc_test`, with migrations applied. They truncate application tables in that isolated database only. From backend, use the existing test setup and run `python -m pytest -q tests`. Payment test fixtures are bundled under `backend/fixtures/payments`.

Frontend: run `pnpm build`. With the updated app running, from frontend set `UI_BASE_URL=http://127.0.0.1:15174` and `PLAYWRIGHT_CHANNEL=msedge`, then run `pnpm exec playwright test tests/payments.spec.ts`. These workflows use real HTTP, synthetic data and no paid AI calls. They create explicitly titled synthetic payment reviews.

## Comparison interpretation

The user-defined comparison rule is Yes for complete end-to-end workflow overlap and No when there is no complete workflow match in the supplied offering scopes. Partial/shared functionality is acceptable. Generic approvals, alerts, source links, persistence and exports remain supporting capabilities. See the [application-by-application comparison](PAYMENT_COMPARISON.md) for all seven payment workflows against the named offerings.
