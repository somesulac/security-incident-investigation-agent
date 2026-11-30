import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { ArrowLeft, ArrowRight, Check, Download, FileSearch, FileText, ShieldCheck, UploadCloud, X } from 'lucide-react';
import { message, request } from './api';
import { date, ErrorBox, Spinner } from './components';
import './payments.css';
import PaymentAssistant from './PaymentAssistant';

type Status = 'MATCH' | 'REVIEW' | 'GAP' | 'NOT_APPLICABLE';
type Workflow = 'tax' | 'integrity' | 'collision' | 'settlement' | 'obligation' | 'batch' | 'refund' | 'all';
type Summary = { status: Status; counts: Partial<Record<Status, number>>; records: number };
type SourceRef = { role: string; row: number };
type Item = { payment_id: string; account: string; status: Status; reasons: string[]; sources: SourceRef[]; distinct_client_count?: number };
type Review = { id: string; title: string; created_at: string; workflow: Workflow; payment_count: number; summary: Summary;
  result: { rule_version: string; limitations: string[]; checks: Partial<Record<Workflow, {summary: Summary; items: Item[]}>> };
  sources: {role: string; filename: string; sha256: string; size: number; records: number}[] };
type Preview = {filename: string; role: string; row: number; values: Record<string, string>};
const features = [
  {key: 'tax', title: 'Tax payment validation', text: 'Check the destination, taxpayer reference, period and payment route against your approved authority register.', icon: FileSearch},
  {key: 'integrity', title: 'Approval-to-bank-file integrity', text: 'Compare the requested payment, approved transaction and final bank instruction. Spot changed details and expired approvals.', icon: ShieldCheck},
  {key: 'collision', title: 'Cross-client beneficiary review', text: 'Find unexpected destinations shared by different client references, with explicit exceptions for legitimate shared accounts.', icon: Check},
  {key: 'settlement', title: 'Bank execution reconciliation', text: 'Compare recorded bank execution receipts with final instructions, including destination, amount, status and time order.', icon: FileSearch},
  {key: 'obligation', title: 'Tax obligation balance check', text: 'Compare requested payments and supplied prior settlements against the authorized amount for each tax obligation.', icon: ShieldCheck},
  {key: 'batch', title: 'Payment batch control totals', text: 'Reconcile instruction counts and decimal totals against independent controls, separately for each batch and currency.', icon: FileText},
  {key: 'refund', title: 'Refund destination verification', text: 'Match refund destinations to original payer accounts and check combined supplied refunds against original funding.', icon: Check},
] as const;
const roleInfo: Record<string, {title: string; help: string}> = {
  payments: {title: 'Payment instructions', help: 'Required. The payments you want to assess. Use pseudonymous client references.'},
  tax_register: {title: 'Approved authority register', help: 'Tax obligations, destination accounts and validity dates maintained by your team.'},
  approvals: {title: 'Approved transactions', help: 'Approved details and approval validity, including timezone-aware timestamps.'},
  bank_file: {title: 'Final bank instructions', help: 'CSV/JSON export of the instructions prepared for submission; no bank connection is made.'},
  beneficiary_history: {title: 'Authorized beneficiary history', help: 'Account and pseudonymous client reference pairs from this authorized workspace.'},
  shared_accounts: {title: 'Expected shared accounts', help: 'Legitimate shared destinations and a documented reason for each exception.'},
  bank_receipts: {title: 'Bank execution receipts', help: 'Recorded bank outcomes, receipt IDs and execution timestamps. Settled status must be explicit.'},
  tax_settlements: {title: 'Prior tax settlements', help: 'Historical payment IDs, tax obligation references and recorded settlement outcomes.'},
  batch_controls: {title: 'Independent batch controls', help: 'Expected instruction count and total by batch ID and currency, prepared independently of the bank file.'},
  refund_instructions: {title: 'Refund instructions', help: 'Refund IDs, original payment references and proposed return destinations.'},
  original_funding: {title: 'Original funding records', help: 'Original payer account, client reference, amount and currency for each funding transaction.'},
};
const statuses: Record<Status, string> = {MATCH: 'Matched supplied evidence', REVIEW: 'Review required', GAP: 'More evidence needed', NOT_APPLICABLE: 'Not applicable'};
const workflowName = (key: string) => features.find(f => f.key === key)?.title || 'All seven checks';
function Badge({status}: {status: Status}) { return <span className={`payment-status status-${status.toLowerCase()}`}>{statuses[status]}</span>; }

export function PaymentsPage() {
  const [items, setItems] = useState<Review[]>([]), [error, setError] = useState(''), [loading, setLoading] = useState(true);
  const [offset, setOffset] = useState(0), [next, setNext] = useState<number | null>(null), [tick, setTick] = useState(0);
  useEffect(() => { let alive = true; setLoading(true); request<{items: Review[]; next_offset: number | null}>(`/payment-reviews?offset=${offset}`).then(data => {if (alive) {setItems(data.items); setNext(data.next_offset); setError('');}}).catch(e => {if (alive) setError(message(e));}).finally(() => {if (alive) setLoading(false);}); return () => {alive = false;}; }, [offset, tick]);
  return <main className="directory-page payment-page"><Link className="back-link" to="/"><ArrowLeft size={15} /> All use cases</Link><div className="directory-heading"><div><span className="home-eyebrow">PAYMENT SECURITY</span><h1>Payment instruction assurance</h1><p>Check the instruction before your team makes the payment decision.</p></div><Link className="button primary" to="/payments/new">New payment review <ArrowRight size={17} /></Link></div>
    <section className="payment-features" aria-label="Payment checks">{features.map(f => <Link to={`/payments/new?workflow=${f.key}`} className="payment-feature" key={f.key}><f.icon size={25} /><h2>{f.title}</h2><p>{f.text}</p><span>Start check <ArrowRight size={15} /></span></Link>)}</section>
    <p className="payment-scope">Evidence comparisons support your review. They do not send, release or block bank payments.</p>
    <section><div className="directory-heading"><div><h2>Saved payment reviews</h2><p>Payment evidence and results are separate from Customer DB investigations.</p></div></div>
      {error ? <ErrorBox error={error} retry={() => setTick(t => t + 1)} /> : loading ? <p role="status"><Spinner /> Loading reviews…</p> : !items.length ? <div className="directory-empty"><FileText size={32}/><h2>No payment reviews yet</h2><p>Start a review with your own CSV/JSON records or a clearly labelled synthetic example.</p><Link className="button secondary" to="/payments/new">Add payment evidence</Link></div> : <div className="incident-list">{items.map(r => <Link className="incident-list-item" key={r.id} to={`/payments/${r.id}`}><span className="incident-list-icon"><ShieldCheck size={22}/></span><div className="incident-list-content"><h3>{r.title}</h3><p>{workflowName(r.workflow)} · {r.payment_count} payments</p><small>{date(r.created_at)}</small></div><Badge status={r.summary.status}/><ArrowRight size={17}/></Link>)}</div>}
      <div className="directory-pagination"><button className="button secondary" disabled={!offset || loading} onClick={() => setOffset(Math.max(0, offset - 12))}>Previous</button><span>Page {offset / 12 + 1}</span><button className="button secondary" disabled={next === null || loading} onClick={() => {if (next !== null) setOffset(next);}}>Next</button></div>
    </section></main>;
}

export function NewPaymentReview() {
  const [params] = useSearchParams(), navigate = useNavigate();
  const initial = params.get('workflow');
  const [workflow, setWorkflow] = useState<Workflow>(initial && features.some(f => f.key === initial) ? initial as Workflow : 'all');
  const [title, setTitle] = useState(''), [files, setFiles] = useState<Record<string, File>>({}), [error, setError] = useState(''), [busy, setBusy] = useState(false), [example, setExample] = useState(false);
  const key = useRef(crypto.randomUUID()), locked = useRef(false);
  const needed: Record<string, string[]> = {tax:['tax_register'], integrity:['approvals','bank_file'], collision:['beneficiary_history','shared_accounts'], settlement:['bank_file','bank_receipts'], obligation:['tax_register','tax_settlements'], batch:['bank_file','batch_controls'], refund:['refund_instructions','original_funding']};
  const roles = ['payments', ...(workflow === 'all' ? Object.keys(roleInfo).filter(k => k !== 'payments') : needed[workflow])];
  function changed() { key.current = crypto.randomUUID(); }
  async function loadExample() {
    setBusy(true); setError('');
    try {
      const selected = Object.keys(roleInfo);
      const entries = await Promise.all(selected.map(async role => {const response = await fetch(`/payment-examples/${role}.csv`); if (!response.ok) throw new Error('Could not load the example files.'); return [role, new File([await response.blob()], `${role}.csv`, {type: 'text/csv'})] as const;}));
      setFiles(Object.fromEntries(entries)); setTitle('Synthetic payment security example'); setExample(true); changed();
    } catch (e) {setError(message(e));} finally {setBusy(false);}
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault(); if (locked.current) return;
    if (!files.payments) {setError('Add a payment instructions file.'); return;}
    const selected = roles.filter(r => files[r]);
    if (selected.some(r => files[r].size > 1_048_576) || selected.reduce((n,r) => n + files[r].size, 0) > 4_194_304) {setError('Use files up to 1 MiB each and 4 MiB combined.'); return;}
    locked.current = true; setBusy(true); setError('');
    try {const body = new FormData(); body.append('title', title.trim()); body.append('workflow', workflow); selected.forEach(r => body.append(r, files[r])); const result = await request<Review>('/payment-reviews', {method:'POST', headers:{'Idempotency-Key':key.current}, body}); navigate(`/payments/${result.id}`);}
    catch (e) {setError(message(e));} finally {locked.current = false; setBusy(false);}
  }
  return <main className="directory-page payment-page"><Link className="back-link" to="/payments"><ArrowLeft size={15}/> Payment Security</Link><div className="directory-heading"><div><span className="home-eyebrow">ADD PAYMENT EVIDENCE</span><h1>Prepare a payment review</h1><p>Upload exports of the records your team is authorized to assess.</p></div><button className="button secondary" onClick={() => void loadExample()} disabled={busy}>Load synthetic example</button></div>
    <form className="payment-intake panel" onSubmit={submit}><div className="payment-fields"><div><label htmlFor="payment-title">Review title</label><input id="payment-title" value={title} onChange={e => {setTitle(e.target.value); changed();}} required maxLength={200} disabled={busy} placeholder="e.g. November tax payment review"/></div><div><label htmlFor="payment-check">Workflow</label><select id="payment-check" value={workflow} disabled={busy} onChange={e => {setWorkflow(e.target.value as Workflow); changed();}}><option value="all">All seven checks</option>{features.map(f => <option key={f.key} value={f.key}>{f.title}</option>)}</select></div></div>
      {example && <p className="notice">Synthetic example selected. These records illustrate matches, changed instructions and a shared destination.</p>}
      <div className="payment-upload-grid">{roles.map(role => <section className="payment-upload" key={role}><div><FileText size={20}/><h2>{roleInfo[role].title}{role === 'payments' && ' *'}</h2></div><p>{roleInfo[role].help}</p><label className="payment-file-label" htmlFor={`upload-${role}`}><UploadCloud size={18}/> {files[role]?.name || 'Choose CSV or JSON'}</label><input id={`upload-${role}`} type="file" accept=".csv,.json" disabled={busy} onChange={e => {const file = e.target.files?.[0]; if (file) {setFiles(old => ({...old, [role]:file})); setExample(false); changed();} e.target.value = '';}}/>
      <div className="payment-file-actions"><a href={`/payment-examples/${role}.csv`} download>Download example & columns <Download size={12}/></a>{files[role] && <button type="button" disabled={busy} aria-label={`Remove ${roleInfo[role].title}`} onClick={() => {setFiles(old => {const next = {...old}; delete next[role]; return next;}); changed();}}><X size={14}/>Remove</button>}</div></section>)}</div>
      <details className="payment-format-help"><summary>File requirements and evidence coverage</summary><p>CSV headers and JSON keys use the columns in the downloadable examples. Account numbers and references should be text to preserve leading zeros. Amounts use a decimal point without grouping separators. Approval and submission timestamps require a timezone offset; tax dates use YYYY-MM-DD. Limit: 1 MiB per file, 4 MiB and 5,000 records per review.</p><p>The authority register is supplied by your team and is not independently authenticated. Missing supporting files produce evidence gaps. Use pseudonymous client references consistently across files. Shared-account exceptions require a reason.</p></details>
      {error && <ErrorBox error={error}/>}<div className="payment-submit"><p>Checks run in code against these uploaded records. No bank actions are performed.</p><button className="button primary" disabled={busy || !files.payments}>{busy ? <Spinner/> : <ShieldCheck size={18}/>} {busy ? 'Checking evidence…' : 'Run payment checks'}</button></div>
    </form></main>;
}

export function PaymentReviewPage() {
  const {reviewId = ''} = useParams();
  const [review, setReview] = useState<Review | null>(null), [error, setError] = useState(''), [tick, setTick] = useState(0);
  const [tab, setTab] = useState(''), [filter, setFilter] = useState(''), [visible, setVisible] = useState(20);
  const [preview, setPreview] = useState<Preview | null>(null), [sourceError, setSourceError] = useState(''), [sourceBusy, setSourceBusy] = useState(false);
  const sourceSequence = useRef(0);
  useEffect(() => {let alive = true; setReview(null); setError(''); setPreview(null); sourceSequence.current++; request<Review>(`/payment-reviews/${encodeURIComponent(reviewId)}`).then(r => {if (alive) {setReview(r); setTab(Object.keys(r.result.checks)[0]);}}).catch(e => {if (alive) setError(message(e));}); return () => {alive = false; sourceSequence.current++;};}, [reviewId, tick]);
  async function source(ref: SourceRef) {const sequence = ++sourceSequence.current; setPreview(null); setSourceError(''); setSourceBusy(true); try {const row = await request<Preview>(`/payment-reviews/${reviewId}/sources/${ref.role}/rows/${ref.row}`); if (sequence === sourceSequence.current) setPreview(row);} catch(e) {if (sequence === sourceSequence.current) setSourceError(message(e));} finally {if (sequence === sourceSequence.current) setSourceBusy(false);}}
  function download() {if (!review) return; const url = URL.createObjectURL(new Blob([JSON.stringify(review, null, 2)], {type:'application/json'})); const a = document.createElement('a'); a.href = url; a.download = `payment-review-${review.id}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(url), 1000);}
  if (error) return <main className="directory-page"><ErrorBox error={error} retry={() => setTick(t => t + 1)}/><Link to="/payments">Back to payment reviews</Link></main>;
  if (!review) return <main className="directory-page" role="status"><Spinner/> Loading payment review…</main>;
  const check = review.result.checks[tab as Workflow], items = (check?.items || []).filter(r => !filter || r.payment_id.toLowerCase().includes(filter.toLowerCase()) || r.status.toLowerCase() === filter.toLowerCase());
  return <main className="directory-page payment-page"><Link className="back-link" to="/payments"><ArrowLeft size={15}/> Saved payment reviews</Link><div className="directory-heading"><div><span className="home-eyebrow">PAYMENT REVIEW</span><h1>{review.title}</h1><p>{review.payment_count} payments · {date(review.created_at)}</p></div><div className="payment-heading-actions"><button className="button secondary" onClick={download}><Download size={16}/> Export results</button><Link className="button primary" to={`/payments/new?workflow=${review.workflow}`}>New review <ArrowRight size={16}/></Link></div></div>
    <section className="payment-overview"><div><Badge status={review.summary.status}/><h2>What the supplied evidence shows</h2><p>{review.summary.counts.REVIEW || 0} checks need review · {review.summary.counts.GAP || 0} need more evidence · {review.summary.counts.MATCH || 0} match supplied records. Counts include grouped obligation and batch checks, not unique payments.</p></div><ShieldCheck size={46}/></section>
    <div className="payment-tabs" role="tablist" aria-label="Payment check results">{features.filter(f => review.result.checks[f.key]).map(({key}) => <button role="tab" aria-selected={tab === key} aria-controls="payment-results" id={`tab-${key}`} key={key} onClick={() => {setTab(key); setFilter(''); setVisible(20);}} className={tab === key ? 'selected' : ''}>{workflowName(key)} <Badge status={review.result.checks[key]!.summary.status}/></button>)}</div>
    <div className="payment-review-grid"><section className="panel" id="payment-results" role="tabpanel" aria-labelledby={`tab-${tab}`}><div className="payment-result-heading"><h2>{workflowName(tab)}</h2><label htmlFor="payment-filter">Filter payment ID or status</label><input id="payment-filter" value={filter} placeholder="Payment ID, REVIEW, GAP or MATCH" onChange={e => {setFilter(e.target.value); setVisible(20);}}/></div>
      <div className="payment-result-list">{items.slice(0, visible).map((item, index) => <article key={`${item.payment_id}-${index}`} className="payment-result"><div className="payment-result-title"><h3>{item.payment_id}</h3><Badge status={item.status}/></div><small>Destination {item.account}{item.distinct_client_count !== undefined && ` · ${item.distinct_client_count} distinct client references`}</small>{item.reasons.map((reason,i) => <p key={i}>{reason}</p>)}<div className="payment-citations">{item.sources.map(ref => <button type="button" className="citation" key={`${ref.role}-${ref.row}`} onClick={() => void source(ref)}><FileSearch size={13}/>{roleInfo[ref.role]?.title || ref.role} · record {ref.row}</button>)}</div></article>)}{!items.length && <p>No payment checks match this filter.</p>}</div>{visible < items.length && <button className="button secondary" onClick={() => setVisible(v => v + 20)}>Show more ({items.length - visible} remaining)</button>}
    </section><aside className="payment-evidence panel"><h2>Source evidence</h2><p>Account and taxpayer identifiers are masked. Peer client identities are not shown.</p><div aria-live="polite">{sourceBusy ? <p><Spinner/> Loading source…</p> : sourceError ? <ErrorBox error={sourceError}/> : preview ? <><h3>{preview.filename}</h3><small>Record {preview.row} · {roleInfo[preview.role]?.title}</small><dl>{Object.entries(preview.values).map(([key,value]) => <div key={key}><dt>{key.replaceAll('_',' ')}</dt><dd>{value || '(empty)'}</dd></div>)}</dl></> : <div className="payment-source-empty"><FileSearch size={30}/><p>Select a record link to inspect the supplied fields.</p></div>}</div></aside></div>
    <PaymentAssistant reviewId={review.id} focus={tab} focusName={workflowName(tab)} onSource={ref => {void source(ref); document.getElementById('payment-results')?.scrollIntoView({behavior:'smooth',block:'start'});}}/>
    <details className="payment-manifest panel"><summary>Evidence inventory and review limitations</summary><ul>{review.result.limitations.map(l => <li key={l}>{l}</li>)}</ul><p>Saved results are immutable. Add corrected records in a new review. Rules: {review.result.rule_version}.</p>{review.sources.map(s => <div key={s.role}><strong>{roleInfo[s.role]?.title}: {s.filename}</strong><span>{s.records} records · {s.size.toLocaleString()} bytes</span><code>SHA-256 {s.sha256}</code></div>)}</details>
  </main>;
}
