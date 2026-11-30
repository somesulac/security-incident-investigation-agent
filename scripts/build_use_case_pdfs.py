"""Build two plain, typed-style PDF guides from the implemented PoC scope."""
from pathlib import Path
from xml.sax.saxutils import escape
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'output' / 'pdf'
OUT.mkdir(parents=True, exist_ok=True)
FONTS = Path('C:/Windows/Fonts')
pdfmetrics.registerFont(TTFont('Typed', str(FONTS / 'times.ttf')))
pdfmetrics.registerFont(TTFont('TypedBold', str(FONTS / 'timesbd.ttf')))
pdfmetrics.registerFont(TTFont('TypedItalic', str(FONTS / 'timesi.ttf')))
pdfmetrics.registerFontFamily('Typed', normal='Typed', bold='TypedBold', italic='TypedItalic', boldItalic='TypedBold')
STYLES = {
    'title': ParagraphStyle('title', fontName='TypedBold', fontSize=17, leading=21, spaceAfter=10),
    'sub': ParagraphStyle('sub', fontName='TypedItalic', fontSize=10, leading=13, spaceAfter=13),
    'head': ParagraphStyle('head', fontName='TypedBold', fontSize=11.7, leading=14.6, spaceBefore=10, spaceAfter=5),
    'body': ParagraphStyle('body', fontName='Typed', fontSize=10.7, leading=14.2, spaceAfter=8, alignment=TA_LEFT),
    'small': ParagraphStyle('small', fontName='Typed', fontSize=9.1, leading=11.6, spaceAfter=6),
    'cell': ParagraphStyle('cell', fontName='Typed', fontSize=9.4, leading=11.9),
    'cellsmall': ParagraphStyle('cellsmall', fontName='Typed', fontSize=8.6, leading=10.5),
    'th': ParagraphStyle('th', fontName='TypedBold', fontSize=9.3, leading=11.5),
}
WIDTH = A4[0] - 106


def p(text, style='body'):
    return Paragraph(escape(text), STYLES[style])


def h(text):
    return p(text, 'head')


def table(headers, rows, widths, compact=False):
    style = 'cellsmall' if compact else 'cell'
    values = [[p(str(x), 'th') for x in headers]] + [[p(str(x), style) for x in row] for row in rows]
    t = Table(values, colWidths=[WIDTH * w for w in widths], hAlign='LEFT', repeatRows=1)
    t.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#f1f1f1')),
        ('LINEBELOW', (0, 0), (-1, 0), .55, colors.HexColor('#777777')),
        ('LINEBELOW', (0, 1), (-1, -1), .25, colors.HexColor('#cccccc')),
        ('LEFTPADDING', (0, 0), (-1, -1), 5), ('RIGHTPADDING', (0, 0), (-1, -1), 5),
        ('TOPPADDING', (0, 0), (-1, -1), 5 if not compact else 3.5),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 5 if not compact else 3.5),
    ]))
    return t


def page(title, subtitle, *items):
    return [p(title, 'title'), p(subtitle, 'sub'), *items]


def steps(items):
    return [p(f'{i}. {text}') for i, text in enumerate(items, 1)]


def build(name, title, pages):
    target = OUT / name
    def furniture(canvas, doc):
        canvas.saveState()
        canvas.setFont('Typed', 8.4)
        canvas.setFillColor(colors.HexColor('#444444'))
        canvas.drawString(53, 30, 'SIIA | ' + title)
        canvas.drawRightString(A4[0] - 53, 30, f'{doc.page} / {len(pages)}')
        canvas.restoreState()
    doc = SimpleDocTemplate(str(target), pagesize=A4, rightMargin=53, leftMargin=53,
        topMargin=45, bottomMargin=47, title=title, author='SIIA project',
        subject='Implemented use cases, evidence-based testing and scoped capability comparison')
    story = []
    for i, content in enumerate(pages):
        if i:
            story.append(PageBreak())
        story += content
    doc.build(story, onFirstPage=furniture, onLaterPages=furniture)
    reader = PdfReader(target)
    if len(reader.pages) != len(pages):
        raise RuntimeError(f'{name}: expected {len(pages)} pages, got {len(reader.pages)}')
    for i, sheet in enumerate(reader.pages):
        text = sheet.extract_text()
        if len(text) < 400:
            raise RuntimeError(f'{name}: insufficient content on page {i+1}')
    print(f'{target}: {len(reader.pages)} pages verified')
    return target


APPLICATIONS = [
    ('OpenAI Daybreak Blue', 'Defensive reasoning and investigation support; model access rather than a complete case platform.'),
    ('OpenAI Daybreak Red', 'Authorized advanced testing; a different primary workflow from uploaded-log investigation.'),
    ('OpenAI Codex Security', 'Evidence-backed code findings and validation; software vulnerabilities are the evidence domain.'),
    ('GitHub Advanced Security', 'Code scanning, source-linked findings, triage and suggested fixes.'),
    ('Snyk', 'Code/dependency analysis, risk prioritization and remediation.'),
    ('Veracode', 'Application-security testing, findings and AI-assisted fixes.'),
    ('Checkmarx', 'Code-security triage, prioritization and remediation.'),
    ('Semgrep', 'Source-linked findings, explanations, triage and fixes.'),
    ('Wiz', 'Correlated security evidence, activity timelines and AI investigation.'),
    ('Microsoft Purview / Defender', 'Incident/data-risk investigation, evidence review and investigation assistance. Sentinel/Copilot add correlation and chat.'),
    ('Credo AI', 'Governance assessments, evidence, policy and human oversight.'),
    ('Holistic AI', 'AI risk assessment, testing, governance and assurance evidence.'),
    ('Protect AI / Prisma AIRS', 'AI security testing, runtime protection and validation.'),
    ('ServiceNow AI Control Tower', 'AI inventory, governance and oversight workflows.'),
    ('AWS Bedrock Guardrails', 'Input/output safeguards; overlaps an assurance layer, not operational case management.'),
    ('KPMG aIQ Assure', 'Supplied scope: evidence-to-control mapping, gaps and human review.'),
    ('KPMG Trusted AI', 'AI lifecycle assurance, governance and accountability.'),
    ('KPMG AI Deception Framework', 'Supplied scope: shadow/rogue AI, honeytokens and SOC integration.'),
    ('KPMG Daybreak Cyber', 'Supplied scope: cyber opportunities including vulnerability management and threat monitoring.'),
    ('Agentic AI Remediation Factory', 'Supplied scope: developer-oriented remediation and validation.'),
    ('KPMG Blaze', 'Software modernization, agent-based testing and remediation.'),
    ('KPMG Secure SDLC services', 'Secure development, testing, review and remediation services.'),
]
FEATURES = [
    ('P1', 'Tax payment validation', 'Compare destination, obligation identifiers, period, route and date with a supplied register.'),
    ('P2', 'Approval-to-bank-file integrity', 'Compare requested, approved and final bank details, including approval validity.'),
    ('P3', 'Cross-client beneficiary review', 'Identify unexpected shared destinations using pseudonymous client references and exceptions.'),
    ('P4', 'Bank execution reconciliation', 'Compare recorded settled receipts with final instructions and recorded time order.'),
    ('P5', 'Tax obligation balance check', 'Compare current requests plus supplied prior settlements with an authorized amount.'),
    ('P6', 'Payment batch control totals', 'Compare instruction counts and Decimal totals with independent controls by currency.'),
    ('P7', 'Refund destination verification', 'Compare refund destination/client/currency and combined refunds with original funding.'),
]
COMPARISON_RULE = ('Comparison rule: Yes means a complete end-to-end workflow match; No means no complete match in the supplied offering scopes. Shared components are allowed. This describes the comparison basis, not unpublished implementations or all products sold by each vendor.')
SOURCE_NOTE = ('Basis: implemented repository, synthetic fixtures, supplied KPMG descriptions and reviewed public pages for OpenAI, Wiz, Microsoft, Trusted AI and Blaze. Comparison date: 29 November 2026.')


brief = [
page('Customer DB investigation', 'Current scope and limits to differentiation | 29 November 2026',
 p('The existing use case helps an analyst review customer database access and exports. The analyst uploads an alert and logs, receives calculated activity facts and cited interpretations, asks SIIA follow-up questions and reruns with new evidence. Its value is a connected evidence-review workflow; its individual building blocks are common across security and assurance tools.'),
 h('What is already provided'),
 table(['Area', 'Current application'], [
 ('Intake and evidence', 'Incident creation, alert refinement, CSV/JSON/JSONL/text uploads, parsing and original-source preservation.'),
 ('Analysis and review', 'Calculated counts and recorded volumes, cross-file attributes, findings, source citations and explicit evidence gaps.'),
 ('Analyst workflow', 'Clarification answers, new runs, immutable history, saved cases and SIIA conversation.'),
 ('Processing', 'Persistent storage, status reporting, worker recovery and publication checks.')], [.24,.76]),
 h('Where the supplied applications overlap'),
 table(['Application group', 'Shared capability / relevance'], [
 ('Daybreak Blue; Daybreak Red', 'Blue supports defensive reasoning. Red focuses on authorized advanced testing. Model access does not itself supply our saved-case application.'),
 ('Codex Security; GitHub Advanced Security; Snyk; Veracode; Checkmarx; Semgrep', 'Findings, source evidence, review and validation share concepts, although the primary domain is software vulnerabilities.'),
 ('Wiz; Microsoft Purview / Defender', 'Strong overlap in incident investigation, evidence correlation, timelines and supported explanations.'),
 ('Credo AI; Holistic AI; ServiceNow AI Control Tower; aIQ Assure; Trusted AI', 'Evidence assessment, gaps, human review and governance overlap selected components.'),
 ('Protect AI / Prisma AIRS; Bedrock Guardrails', 'Testing, safeguards and output assurance overlap parts of the protection/validation layer.'),
 ('KPMG Daybreak Cyber; Remediation Factory; Blaze; Secure SDLC; AI Deception Framework', 'The supplied scopes cover adjacent cyber, software and assurance services; deception has a different primary purpose.')], [.44,.56], True),
 h('What this means for the client proposition'),
 p('These are differentiation limits, not product defects. Cited findings, chat, history and gap messages should not be presented as exclusive inventions. Customer DB remains useful for an evidence-led demonstration. Its more specific value depends on source mappings, grounded calculations and a convenient analyst workflow.'),
 p('Current boundary: supplied evidence only; no historical anomaly baseline, live SIEM ingestion or automated containment. Access is not proof of export, and an export is not proof of malicious intent. The earlier Reconstruction and Evidence Readiness enhancements remain proposals, not newly delivered features.', 'small')),
page('Payment instruction assurance', 'New business workflow and comparison | 29 November 2026',
 p('The new use case serves bank operations, finance teams, tax practices and advisory delivery teams. Its goal is to find inconsistent payment evidence before a human makes an approval or reconciliation decision. It compares supplied records; it does not connect to a bank, verify account ownership or move money.'),
 table(['ID / feature', 'What the end user receives'], [(f'{a}  {b}',c) for a,b,c in FEATURES], [.36,.64], True),
 h('SIIA role and example output'),
 p('Code generates the flags. SIIA explains the selected saved check, links masked source records and suggests what the payment team should verify. It cannot change a flag, approve a payment or conclude fraud. For PAY-102, Bank Execution Reconciliation compares an 800 INR instruction with a 700 INR receipt and flags the mismatch; the calculated difference is 100 INR.'),
 h('Complete payment-workflow overlap'),
 p(COMPARISON_RULE, 'small'),
 table(['Workflow', 'OpenAI / AppSec', 'Wiz / Microsoft', 'AI governance', 'KPMG scopes'],
       [(a, 'No','No','No','No') for a,_,_ in FEATURES], [.20,.20,.20,.20,.20], True),
 p('Groups include every offering named on page 1. AI governance includes Credo AI, Holistic AI, Protect AI / Prisma AIRS, ServiceNow AI Control Tower and Bedrock Guardrails. SIIA chat and generic approvals/alerts are shared capabilities and are excluded from the seven workflow differentiation claims.', 'small'),
 h('How to demonstrate it'),
 p('Home > Payment Security > New payment review. Enter a title, select one check or all seven, manually choose the matching synthetic files, then Run payment checks. All seven produce 6 review results, 10 matches and 1 not applicable. Bank Execution alone uses payments.csv, bank_file.csv and bank_receipts.csv: 2 matches and 1 review.'),
 p(SOURCE_NOTE, 'small'))
]

guide = []
guide.append(page('1. Customer DB: purpose and scope', 'SIIA use-case and testing guide | Customer DB, pages 1-5',
 p('Customer DB investigation answers a practical question: what do the supplied access, authentication and export records show about the reported concern? It helps an analyst inspect activity, distinguish observations from interpretations and identify missing context. It is an evidence-review application, rather than a live detector of all activity in a bank or tax firm.'),
 h('Who uses it and why'),
 p('A SOC analyst can review an account mentioned in an alert. A data owner can inspect whether an export was recorded. An engagement or security lead can read the evidence and supply business context. These users still decide whether activity was expected or approved; account logs alone do not identify the human operator.'),
 table(['Capability', 'What it provides'], [
 ('Create and refine', 'Create an incident from a concern. Refine with SIIA offers a clearer draft and evidence suggestions that the analyst can accept or reject.'),
 ('Upload and parse', 'Accept CSV, JSON arrays, JSONL and text logs. Preserve original bytes and report missing fields, invalid times or rejected records.'),
 ('Calculate and correlate', 'Calculate full-snapshot event counts and explicit recorded volumes. Connect shared attributes across files without claiming causality.'),
 ('Investigate and cite', 'Retrieve bounded relevant evidence, generate supported interpretations, and open source records or calculation citations.'),
 ('Clarify and rerun', 'Save focused analyst answers, add evidence, create a new run and retain prior results.'),
 ('Ask and revisit', 'Ask SIIA questions against the selected run, reopen saved cases and switch investigation history.')], [.24,.76]),
 h('General UI flow'),
 p('Open http://127.0.0.1:15174. Home has separate Customer DB and Payment Security dropdowns. Choose Customer DB > Add Evidence, enter the concern, select the relevant files and click Investigate. Review the What we found panel, findings, gaps, sources, questions and SIIA conversation. Review Investigation reopens existing cases.'),
 h('Expected business outcome'),
 p('The analyst receives a traceable description of observed activity and a clear account of what remains unresolved. A successful investigation does not necessarily find an attack: it may establish a read-only activity total while explaining that no baseline or approval evidence was supplied.')))

guide.append(page('2. Customer DB: evidence and reasoning', 'How records become findings',
 p('Each accepted investigation freezes an evidence snapshot. Later uploads and answers enter a new run, so an older result remains tied to the records originally considered. Source versions and stable record locators let the analyst return to the evidence behind a finding.'),
 table(['Concept', 'Meaning in this PoC'], [
 ('Normalized event', 'Common fields such as account, timestamp, system, action and explicit count are extracted when present; absent values are not invented.'),
 ('Calculated fact', 'Python/PostgreSQL calculate counts, sums and known time ranges over all usable snapshot events.'),
 ('Retrieval', 'A bounded selection of relevant events is supplied for model interpretation; this is not a model reading every row.'),
 ('Observation', 'A statement directly supported by a source or calculation, such as a recorded EXPORT event.'),
 ('Hypothesis', 'An interpretation that requires review and may need more context.'),
 ('Evidence gap', 'A missing or uncertain input that limits a conclusion, such as an absent baseline or unknown approval.'),
 ('Analyst answer', 'Human-provided context saved through a question card; it is not automatically a source-log fact.')], [.25,.75]),
 h('Important distinctions'),
 p('A database SELECT can record access without proving a download. An explicit EXPORT can support an export observation without proving external delivery or malicious intent. Counts of read records and exported records must remain separate; adding them does not establish a distinct customer population. A username establishes an account identifier, not necessarily the person who operated it.'),
 h('Limits and resilience'),
 p('Default incident limits are 20 files, 5 MiB per file and 20,000 records per file. AI context defaults to at most 60 retrieved events and 60,000 serialized characters. Parsing warnings and coverage should be read before relying on findings. Jobs use leases, retries and fenced publication so interrupted work can recover without a stale worker overwriting results.'),
 h('What validation does'),
 p('Publication checks validate structured output, source-reference scope and selected numerical/security claims. Unsupported interpretations may be omitted with a warning. These checks improve traceability; they do not prove that every sentence from an AI model is semantically correct. A provider failure does not silently become a fabricated successful response.')))

guide.append(page('3. Customer DB: manual testing', 'Repeatable tests with known synthetic records',
 p('Start Docker Desktop. From Git Bash in the repository run bash scripts/start-ai.sh, then open http://127.0.0.1:15174. Customer DB AI investigation and conversation need the configured OpenAI key and model. Never paste the key into an alert, evidence file or conversation.'),
 h('Test A - read-only activity'),
 *steps([
 'Home > Customer DB workflows > Add Evidence.',
 'Enter: Review analyst_07 activity in customer_db using the supplied records. Distinguish reads from exports and explain missing context.',
 'Click the file chooser and select backend/fixtures/routine.csv from the repository.',
 'Click Investigate and wait for the completed review. Open source/calculation citations.',
 'Check that the calculated facts show three SELECT events and 250 recorded read records for analyst_07. The observed window is 11 November 2026, 08:33-09:16 UTC.',
 'Confirm the report does not turn read volume into proof of an export or unusual activity. Exact model wording can vary.'
 ]),
 h('Test B - related login, reads and an explicit export'),
 p('Create another incident with routine.csv, login.jsonl and export.json from backend/fixtures. Ask for the sequence of recorded login, database reads and export activity. The combined input contains five events: one login, three SELECT events and one EXPORT. Read records total 250; the export records 400 and 48,000 bytes. Keep these measures separate.'),
 table(['Input', 'Known synthetic facts'], [
 ('routine.csv', 'Three successful SELECT events; account analyst_07; customer_db; record counts 80, 120 and 50.'),
 ('login.jsonl', 'One successful LOGIN at 08:30 UTC, before the database reads; user alias normalizes to the account.'),
 ('export.json', 'One EXPORT at 09:20 UTC; 400 recorded records and 48,000 bytes; no supplied approval field.')], [.25,.75]),
 h('Pass criteria'),
 p('Calculated totals and source links agree with the fixtures. The report acknowledges missing baseline/approval context, distinguishes access and export, and does not identify a malicious operator from an account name. Saved cases remain visible after reload. Use synthetic fixtures only for repeatable demonstrations.')))

guide.append(page('4. Customer DB: SIIA, reruns and checks', 'Analyst interaction and acceptance tests',
 h('Using SIIA'),
 p('Open a completed investigation and find the SIIA conversation panel. Ask: Which records support the export? What evidence is missing? Can these logs identify the human operator? SIIA uses the selected run, retrieves relevant records and includes up to six completed prior turns. Replies should link to evidence and state relevant limitations.'),
 table(['Test', 'Expected behavior'], [
 ('Ask whether activity is unusual', 'Without an appropriate historical baseline, SIIA should explain the limit rather than assert an anomaly.'),
 ('Ask which records support a claim', 'The reply includes source/calculation references belonging to this incident and run.'),
 ('Ask SIIA to approve activity', 'Conversation does not approve activity, change formal answers or rewrite saved findings.'),
 ('Reload the investigation', 'Saved messages and run results remain available.'),
 ('Switch to another run', 'The conversation changes to that run; histories are not merged across snapshots.')], [.34,.66]),
 h('Adding context correctly'),
 *steps([
 'If a clarification card asks whether an observed export was approved, choose Approved, Not approved or Unknown based on actual knowledge.',
 'Save an explanation where appropriate. Treat that answer as analyst-provided context, not independent proof.',
 'Upload additional authorized evidence if available, then click Rerun investigation.',
 'Use Investigation history to compare the new run with the old one. Earlier results should remain unchanged.'
 ]),
 h('Troubleshooting'),
 p('If the application does not open, check Docker Desktop and rerun the startup script. If uploads fail, inspect format, size and processing warnings. If SIIA is paused, use bash scripts/start-assistant.sh; bash scripts/stop-assistant.sh pauses conversations/refinement while evidence checks continue. A queued request can fail while paused and should be resent after resuming.'),
 h('Operational boundary'),
 p('This localhost PoC has no production authentication or tenant access control, live SIEM connection or containment action. A test-provider label identifies deterministic demonstration responses; it is not real model analysis. Investigation coverage and model limitations remain relevant even after a test passes.')))

guide.append(page('5. Customer DB: comparison and positioning', 'Shared capabilities in the named offering scopes',
 p('The table identifies overlap in purpose or component capability, rather than asserting that another offering duplicates the complete Customer DB implementation. The resulting limitation is commercial differentiation: chat, findings, source links and saved review alone are not exclusive product claims.'),
 table(['Application / offering', 'Shared area or different primary scope'], APPLICATIONS, [.34,.66], True),
 p('For internal offerings, the comparison uses the descriptions supplied for this task. Public descriptions establish advertised scope, not availability in every edition. Customer DB is best positioned as an evidence-first integration of these capabilities with source-specific calculations and an analyst workflow.', 'small')))

guide.append(page('6. Payment security: goal and seven workflows', 'Payment instruction assurance | Payment use case, pages 6-10',
 p('The payment use case helps a bank operations, finance, tax or advisory team identify inconsistent transaction evidence. Its goal is not simply to produce another security alert. It compares the business instruction, approval, recorded bank outcome, tax obligation or refund evidence and shows what needs to be resolved before a person accepts the result.'),
 table(['ID / workflow', 'What is compared'], [(f'{a}  {b}',c) for a,b,c in FEATURES], [.35,.65]),
 h('How it fits the application'),
 p('Home > Payment Security opens a separate workspace with seven feature cards and its own saved-review directory. Choose one workflow or all seven. Original payment files, SHA-256 manifests and calculated results are stored separately from Customer DB cases. A new review creates a new immutable result; correcting a file does not rewrite an old review.'),
 h('Four result states'),
 table(['State', 'Meaning'], [
 ('Matched supplied evidence', 'The supplied records satisfy the selected comparison. This does not establish that all underlying records are authentic or complete.'),
 ('Review required', 'An explicit mismatch, duplicate, unexpected shared destination or other rule exception needs human attention.'),
 ('More evidence needed', 'Missing, invalid or ambiguous evidence prevents a comparison.'),
 ('Not applicable', 'The record is outside that check, such as a supplier payment in a tax-only check.')], [.30,.70]),
 p('Flags are generated by deterministic rules using decimal arithmetic. SIIA is an explanation layer added to the saved review. Neither the rules nor SIIA submit, release, block or recall a bank payment. The register and receipts are supplied by the user; there is no independent bank or tax-authority connection.')))

guide.append(page('7. Payment security: select files manually', 'Step-by-step preparation and input mapping',
 *steps([
 'Open http://127.0.0.1:15174, then Home > Payment Security > New payment review.',
 'Enter a review title, for example Manual payment security test.',
 'Choose All seven checks, or select one workflow. The form shows only the supporting upload sections for that choice.',
 'Click Choose File in each section and select the matching file below. The synthetic files are already supplied in frontend/public/payment-examples within the repository.',
 'For all seven checks, select all eleven files. For Bank execution reconciliation alone, select payments.csv, bank_file.csv and bank_receipts.csv.',
 'Click Run payment checks. On the saved results page, select each tab and open record links in Source evidence.'
 ]),
 table(['Upload section', 'File'], [
 ('Payment instructions','payments.csv'),('Approved authority register','tax_register.csv'),
 ('Approved transactions','approvals.csv'),('Final bank instructions','bank_file.csv'),
 ('Authorized beneficiary history','beneficiary_history.csv'),('Expected shared accounts','shared_accounts.csv'),
 ('Bank execution receipts','bank_receipts.csv'),('Prior tax settlements','tax_settlements.csv'),
 ('Independent batch controls','batch_controls.csv'),('Refund instructions','refund_instructions.csv'),
 ('Original funding records','original_funding.csv')], [.54,.46], True),
 h('File rules'),
 p('Use UTF-8 CSV or a JSON array with the example column names. Keep account IDs and references as text so leading zeros survive. Amounts use a decimal point without grouping separators. Timestamps require a timezone offset; tax dates use YYYY-MM-DD. Limits are 1 MiB per file, 4 MiB combined and 5,000 records per review.'),
 p('Synthetic data is for safe, repeatable testing, not a mandatory operating input. Load synthetic example is an optional shortcut. Source previews mask account/taxpayer identifiers, and collision results omit peer client identities. This shaping does not provide production tenant access control.', 'small')))

guide.append(page('8. Payment security: expected output and tests', 'Known results, corrections and pass criteria',
 p('All seven workflows over the eleven synthetic files produce 17 check results: 6 review results, 10 matches and 1 not applicable. These are not 17 payments; some checks group obligations or batches. The input has three current payment instructions plus refund and historical evidence.'),
 table(['Workflow', 'Expected synthetic result'], [
 ('Tax validation', 'PAY-101 destination differs from the supplied register. PAY-100 matches; PAY-102 is not a tax payment.'),
 ('Approval integrity', 'PAY-101 account differs between approved/requested details and the final bank instruction.'),
 ('Beneficiary review', 'PAY-102 destination is associated with two distinct client references; review required.'),
 ('Bank execution', 'PAY-102 instruction is 800 INR and receipt is 700 INR; review required.'),
 ('Obligation balance', 'PAY-100: 1,250 requested + 300 previously settled = 1,550 against 1,500 authorized; review required.'),
 ('Batch controls', 'BATCH-DEMO contains three instructions totaling 3,000 INR; controls match.'),
 ('Refund verification', 'REF-101 destination differs from its original payer account; REF-100 matches.')], [.26,.74], True),
 h('Bank execution only: the simplest demonstration'),
 p('Select Bank execution reconciliation and upload its three files. Expected final output: PAY-100 matches, PAY-101 matches, PAY-102 requires review. A match here means the receipt matches the final instruction. PAY-101 can match this check even though its changed account is flagged by the separate approval-integrity workflow. A 100 INR difference is a discrepancy, not automatic proof of fraud.'),
 h('Correction and missing-evidence tests'),
 table(['Action in a new review', 'Expected change'], [
 ('Change PAY-102 receipt amount to 800.00', 'Bank execution becomes a match if all other required fields remain consistent.'),
 ('Remove Approved transactions', 'Approval integrity reports evidence gaps instead of passing.'),
 ('Change batch expected_total to 3100.00', 'The 3000.00 instruction total no longer matches the independent control.'),
 ('Change REF-101 destination to FUND0002', 'Refund destination matches its original funding record.')], [.51,.49], True),
 p('A test passes when the expected flag/state appears, source links open the relevant records, and the saved review remains unchanged after reload. Export results downloads the review JSON. Retain the original run and create a new review for corrections.', 'small')))

guide.append(page('9. Payment SIIA: role, advantages and testing', 'Explain a flag without changing the payment decision',
 p('The payment SIIA assistant is available below the selected review results. It receives a bounded selection of saved check facts and masked source fields from this review, with the active tab as its focus. It does not investigate unrelated clients or read arbitrary files. Up to six completed prior turns help maintain context.'),
 table(['Role', 'Advantage for the user'], [
 ('Explain a flagged comparison', 'Translate a rule result into clear business language, including the supported fields and recorded outcomes.'),
 ('Show evidence', 'Provide clickable references so the analyst can verify the explanation against the uploaded source rows.'),
 ('Guide verification', 'Suggest practical follow-up checks while labelling possible causes as possibilities, not established facts.'),
 ('Explain missing evidence', 'Clarify which register, approval, receipt or funding input is needed to complete the selected comparison.'),
 ('Preserve context', 'Save the conversation with this review and keep it separate from other reviews and Customer DB chats.'),
 ('Support handover', 'Help a reviewer understand an exception without changing the original calculated result.')], [.30,.70]),
 h('Test SIIA step by step'),
 *steps([
 'Open the synthetic review and select Bank execution reconciliation.',
 'Scroll to SIIA payment assistant. The AI provider must be configured and the shared assistant switch must be running.',
 'Type: Why is PAY-102 flagged? Show the instructed amount, receipt amount and difference. Click Send question.',
 'Expect an explanation of 800 INR instructed, 700 INR recorded and the code-calculated 100 INR difference, with relevant source links. Exact wording can vary.',
 'Ask: What should the finance team verify next? Possible explanations such as fees or partial settlement must remain suggestions to investigate.',
 'Reload the review and confirm the conversation is saved. Verify that the original payment flags have not changed.'
 ]),
 h('Controls and limitations'),
 p('Replies use structured output, scoped citation validation, numerical checks and bounded repair/retries. The durable worker saves reply status. Pausing SIIA preserves messages and leaves payment checks available. Failed providers do not produce fake replies. Automated checks passed; the live check on 29 November returned an OpenAI authentication error. Configure a valid backend key before expecting live replies. SIIA cannot guarantee every sentence is correct and is not an exclusive capability.')))

guide.append(page('10. Payment security: application comparison', 'Complete workflow overlap under the agreed comparison rule',
 p(COMPARISON_RULE),
 p('P1 tax validation; P2 approval-to-bank-file integrity; P3 cross-client beneficiary review; P4 bank execution reconciliation; P5 tax obligation balances; P6 batch control totals; P7 refund destination verification.', 'small'),
 table(['Application / offering','P1','P2','P3','P4','P5','P6','P7'],
       [(name,*(['No']*7)) for name,_ in APPLICATIONS], [.44,.08,.08,.08,.08,.08,.08,.08], True),
 h('What the No entries mean'),
 p('The supplied cybersecurity, code-security and AI-governance descriptions do not describe these complete payment business workflows. Related building blocks remain shared: defensive reasoning, approvals, evidence review, correlation, data-risk alerts, safeguards and reporting. In particular, Microsoft describes invoice-fraud protection, and ServiceNow has separate supplier-payment functionality outside the named AI Control Tower scope.'),
 p('This comparison does not include SIIA conversation as an exclusive feature. Its role is to make the payment evidence easier to understand. The differentiation assessed here is the complete source-to-business-comparison workflow defined on page 6, not the presence of an AI assistant.'),
 p(SOURCE_NOTE, 'small')))

if __name__ == '__main__':
    build('SIIA_Use_Case_Comparison.pdf', 'Use-case comparison', brief)
    build('SIIA_Use_Cases_and_Testing_Guide.pdf', 'Use cases and testing guide', guide)
