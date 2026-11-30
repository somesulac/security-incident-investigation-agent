import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, Route, Routes, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { AlertCircle, ArrowLeft, ArrowRight, Check, CircleHelp, Clock3, Database, FileSearch, FileText, Info, MessageSquareText, Plus, RotateCw, ShieldCheck, UploadCloud, UserRound, X } from 'lucide-react';
import { api, ApiError, message } from './api';
import { CitationButtons, date, ErrorBox, Notice, Progress, SourcePanel, Spinner, Uploader } from './components';
import type { Citation, Evidence, Incident, Question, Run } from './types';
import Conversation from './Conversation';
import { runName } from './runLabels';
import AssistantName, { AssistantNameProvider } from './AssistantName';
import AlertRefiner from './AlertRefiner';
import { CustomerDbPage, HomePage, ReviewPage, Workspace } from './Workspace';
import { PaymentsPage, NewPaymentReview, PaymentReviewPage } from './Payments';

export default function App() {
  return <AssistantNameProvider><Workspace>
    <Routes><Route path="/" element={<HomePage />} /><Route path="/customer-db" element={<CustomerDbPage />} /><Route path="/payments" element={<PaymentsPage />} /><Route path="/payments/new" element={<NewPaymentReview />} /><Route path="/payments/:reviewId" element={<PaymentReviewPage />} /><Route path="/investigations" element={<ReviewPage />} /><Route path="/incidents/new" element={<NewInvestigation />} /><Route path="/incidents/:incidentId" element={<Investigation />} /><Route path="*" element={<main className="intake-page"><ErrorBox error="This page does not exist." /><Link to="/" className="text-button">Choose a use case <ArrowRight size={16} /></Link></main>} /></Routes>
  </Workspace></AssistantNameProvider>;
}
function Steps({ review = false }: { review?: boolean }) {
  return <nav className="journey" aria-label="Workflow"><span className={!review ? 'current' : 'past'}><b>{review ? <Check size={15} /> : '01'}</b>Add evidence</span><span className="journey-line" /><span className={review ? 'current' : ''}><b>02</b>Review investigation</span></nav>;
}

function NewInvestigation() {
  const navigate = useNavigate();
  const [description, setDescription] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const submitting = useRef(false);
  const input = useRef<HTMLInputElement>(null);
  const createdId = useRef<string | null>(null);
  const [staged, setStaged] = useState<{key: string; file: File; status?: string}[]>([]);
  const [drag, setDrag] = useState(false);
  useEffect(() => {
    const draft = sessionStorage.getItem('draft-incident');
    if (draft) { sessionStorage.removeItem('draft-incident'); navigate(`/incidents/${draft}?view=evidence`, { replace: true }); }
  }, [navigate]);
  function addFiles(incoming: FileList) {
    const files = Array.from(incoming);
    if (busy) return;
    if (files.some(f => !/\.(csv|json|jsonl|txt|log)$/i.test(f.name))) { setError('Choose CSV, JSON, JSONL, TXT, or LOG files.'); return; }
    if (files.some(f => !f.size)) { setError('Empty files cannot be uploaded.'); return; }
    setError('');
    setStaged(old => [...old, ...files.map(file => ({ key: crypto.randomUUID(), file }))]);
  }
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    if (submitting.current) return;
    if (createdId.current) { sessionStorage.removeItem('draft-incident'); navigate(`/incidents/${createdId.current}?view=evidence`); return; }
    if (!description.trim()) { setError('Add an alert or concern to get started.'); return; }
    if (!staged.length) { setError('Add at least one evidence file.'); return; }
    submitting.current = true; setBusy(true); setError('');
    try {
      const incident = await api.create(description.trim());
      createdId.current = incident.id;
      sessionStorage.setItem('draft-incident', incident.id);
      for (const item of staged) {
        setStaged(old => old.map(f => f.key === item.key ? { ...f, status: 'Uploading…' } : f));
        await api.upload(incident.id, item.file);
        setStaged(old => old.map(f => f.key === item.key ? { ...f, status: 'Uploaded · Processing evidence' } : f));
      }
      const key = crypto.randomUUID();
      sessionStorage.setItem(`investigate-key:${incident.id}`, key);
      const run = await api.start(incident.id, key);
      sessionStorage.removeItem(`investigate-key:${incident.id}`);
      sessionStorage.removeItem('draft-incident');
      navigate(`/incidents/${incident.id}?run=${run.id}`);
    } catch (err) { setError(message(err)); setStaged(old => old.map(f => f.status === 'Uploading…' ? { ...f, status: 'Upload failed · Review saved evidence' } : f)); } finally { submitting.current = false; setBusy(false); }
  }
  return <main className="intake-page"><Steps /><div className="intake-card">
    <div className="intro-icon"><ShieldCheck size={28} strokeWidth={1.7} /></div>
    <h1>What needs investigating?</h1><p className="subtitle">Add an alert and supporting logs.</p>
    <form onSubmit={submit}><label htmlFor="concern">Alert or concern <span className="required-marker" aria-hidden="true">*</span></label><textarea id="concern" required value={description} onChange={e => setDescription(e.target.value)} maxLength={5000} rows={3} placeholder="e.g. Possible unusual customer database access" autoFocus disabled={busy || !!createdId.current} aria-describedby="concern-help" />
      <div className="field-meta" id="concern-help"><span>{description.length.toLocaleString()}/5,000</span></div>
      <AlertRefiner description={description} disabled={busy || !!createdId.current} onApply={value => { setDescription(value); document.getElementById('concern')?.focus(); }} />
      <div className="label-row"><label htmlFor="evidence-files">Evidence <span className="required-marker" aria-hidden="true">*</span></label></div>
      <input id="evidence-files" ref={input} className="visually-hidden" type="file" aria-label="Upload evidence files" aria-required="true" multiple accept=".csv,.json,.jsonl,.txt,.log" disabled={busy || !!createdId.current} onChange={e => { if (e.target.files) addFiles(e.target.files); e.target.value = ''; }} />
      <button type="button" className={`dropzone ${drag ? 'dragging' : ''}`} disabled={busy || !!createdId.current} onClick={() => input.current?.click()} onDragOver={e => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={e => { e.preventDefault(); setDrag(false); if (!createdId.current) addFiles(e.dataTransfer.files); }}><UploadCloud size={42} strokeWidth={1.6} /><strong>Drop logs or alerts here</strong><span>or <span className="link">browse files</span></span><small>CSV, JSON, JSONL, TXT, LOG</small></button>
      <div className="file-list" aria-live="polite">{staged.map(item => <div className="file-row" key={item.key}><FileText size={24} strokeWidth={1.7} /><div className="file-text"><strong>{item.file.name}</strong><small>{item.status || 'Selected · Ready to upload'}</small></div>{item.status === 'Uploading…' ? <Spinner /> : item.status?.startsWith('Upload failed') ? <AlertCircle className="danger-text" size={20} /> : item.status ? <Check className="success-icon" size={20} /> : <button type="button" className="staged-remove" disabled={busy} aria-label={`Remove ${item.file.name}`} onClick={() => setStaged(old => old.filter(f => f.key !== item.key))}><X size={17} /></button>}</div>)}</div>
      {error && <ErrorBox error={error} />}
      {createdId.current && error && <p className="small muted">Your incident and successful uploads are saved. Continue to review uploaded evidence before retrying.</p>}
      <div className="form-bottom"><button className="button primary" disabled={busy || (!staged.length && !createdId.current)}>{busy && <Spinner />}{createdId.current && !busy ? 'Continue to saved evidence' : busy ? 'Preparing investigation…' : 'Investigate'} <ArrowRight size={18} /></button></div>
    </form>
  </div></main>;
}

function Investigation() {
  const { incidentId = '' } = useParams();
  const [params, setParams] = useSearchParams();
  const [incident, setIncident] = useState<Incident | null>(null);
  const [files, setFiles] = useState<Evidence[]>([]);
  const [runs, setRuns] = useState<Run[]>([]);
  const [selected, setSelected] = useState<Run | null>(null);
  const [latestSuccess, setLatestSuccess] = useState<Run | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [loadError, setLoadError] = useState('');
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [showUpload, setShowUpload] = useState(false);
  const [citation, setCitation] = useState<Citation | null>(null);
  const [tick, setTick] = useState(0);
  const actionLock = useRef(false);
  const keyRef = useRef<string | null>(null);
  const requestedRun = params.get('run');
  const evidenceView = params.get('view') === 'evidence';
  const sourceRef = useRef<HTMLDivElement>(null);
  const conversationRef = useRef<HTMLDivElement>(null);

  const refresh = useCallback(async (signal?: AbortSignal) => {
    // Ignore stale responses on navigation. Let bounded requests finish rather
    // than aborting a response body while the browser is consuming it.
    const [next, evidence, history] = await Promise.all([api.incident(incidentId), api.evidence(incidentId), api.runs(incidentId)]);
    if (signal?.aborted) return;
    const runId = requestedRun || next.latest_run_id;
    const [current, previous] = await Promise.all([
      runId ? api.run(incidentId, runId) : null,
      next.latest_successful_run_id && next.latest_successful_run_id !== runId ? api.run(incidentId, next.latest_successful_run_id) : null,
    ]);
    if (signal?.aborted) return;
    setIncident(next); setFiles(evidence); setRuns(history); setSelected(current); setLatestSuccess(previous); setLoadError('');
  }, [incidentId, requestedRun]);

  useEffect(() => {
    const controller = new AbortController(); let alive = true; let timer: ReturnType<typeof setTimeout>;
    setLoading(true);
    async function poll() {
      try { await refresh(controller.signal); }
      catch (err) { if (alive) setLoadError(message(err)); }
      finally { if (alive) { setLoading(false); timer = setTimeout(poll, 2500); } }
    }
    void poll();
    return () => { alive = false; controller.abort(); clearTimeout(timer); };
  }, [refresh, tick]);
  useEffect(() => { setCitation(null); }, [selected?.id]);

  const active = runs.find(r => r.status === 'RUNNING' || r.status === 'QUEUED');
  const usable = files.some(f => f.status !== 'FAILED');
  const pendingFiles = files.some(f => f.status === 'UPLOADED' || f.status === 'PROCESSING');
  const displayRun = selected?.result ? selected : latestSuccess;
  const result = displayRun?.result;
  const isHistory = !!requestedRun && requestedRun !== incident?.latest_run_id;
  const selectCitation = (c: Citation) => {
    setCitation(c);
    if (window.innerWidth < 900) setTimeout(() => sourceRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' }), 50);
  };

  async function start() {
    if (actionLock.current) return;
    actionLock.current = true; setBusy(true); setError('');
    keyRef.current = keyRef.current || sessionStorage.getItem(`investigate-key:${incidentId}`) || crypto.randomUUID();
    sessionStorage.setItem(`investigate-key:${incidentId}`, keyRef.current);
    try {
      const run = await api.start(incidentId, keyRef.current);
      sessionStorage.removeItem(`investigate-key:${incidentId}`); keyRef.current = null;
      if (selected?.result) setLatestSuccess(selected);
      setRuns(old => [run, ...old.filter(r => r.id !== run.id)]);
      setSelected(run); setParams({ run: run.id }); setShowUpload(false);
      setTick(n => n + 1);
    } catch (err) {
      if (err instanceof ApiError && err.status !== 0 && err.status < 500) {
        sessionStorage.removeItem(`investigate-key:${incidentId}`); keyRef.current = null;
      }
      if (err instanceof ApiError && err.code === 'run_active') { await refresh(); setParams({}); }
      setError(message(err));
    } finally { actionLock.current = false; setBusy(false); }
  }

  if (loading && !incident) return <main className="intake-page"><div className="state-card"><Spinner /><p>Loading your investigation…</p></div></main>;
  if (!incident) return <main className="intake-page"><ErrorBox error={loadError || 'Investigation not found.'} retry={() => setTick(n => n + 1)} /><Link className="text-button" to="/incidents/new"><ArrowLeft size={16} /> Start a new investigation</Link></main>;

  const addEvidence = !runs.length || evidenceView;
  return <main className={addEvidence ? 'intake-page' : 'review-page'}><Steps review={!addEvidence} />
    {loadError && <ErrorBox error={loadError} retry={() => setTick(n => n + 1)} />}
    {addEvidence ? <div className="intake-card evidence-intake"><h1>What needs investigating?</h1><p className="subtitle">Add an alert and supporting logs.</p>
      <label>Alert or concern</label><div className="saved-concern">{incident.description}</div>
      <div className="label-row"><label>Evidence</label><span className="muted small">{files.length} {files.length === 1 ? 'file' : 'files'} uploaded</span></div>
      <Uploader incidentId={incidentId} files={files} onUploaded={() => refresh()} onBusy={setUploading} />
      {error && <ErrorBox error={error} />}
      <div className="intake-actions"><button className="button primary" onClick={start} disabled={!usable || busy || uploading || !!active}>{busy && <Spinner />}Investigate <ArrowRight size={18} /></button>{pendingFiles && <span className="muted small">Processing evidence…</span>}</div>
    </div> : <>
      <div className="review-topline"><Link className="back-link" to="/incidents/new"><ArrowLeft size={15} /> New investigation</Link>{result && <button className="text-button chat-jump" aria-label="Ask SIIA" onClick={() => conversationRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' })}><MessageSquareText size={14} />Ask <AssistantName /></button>}<label className="history-select">Investigation history<select aria-label="Investigation history" title={selected ? runName(selected, incident, files) : undefined} value={selected?.id || ''} onChange={e => { setParams({ run: e.target.value }); setCitation(null); }}>{runs.map(r => <option key={r.id} value={r.id}>{runName(r, incident, files)} · {r.status.toLowerCase()}</option>)}</select></label></div>
      <div className="review-heading"><div><div className="breadcrumb"><span>Investigation</span><span>/</span><span>Evidence review</span></div><div className="title-row"><h1>{result?.title || incident.display_title || incident.title}</h1><span className={`badge ${selected?.status === 'FAILED' ? 'red' : selected?.status === 'COMPLETED' ? 'amber' : 'blue'}`}>{selected?.status === 'COMPLETED' ? 'Review needed' : selected?.status === 'FAILED' ? 'Run failed' : 'Investigating'}</span></div></div><button className="button secondary rerun" disabled={!!active || busy || uploading || !usable} onClick={start}>{busy ? <Spinner /> : <RotateCw size={16} />}Rerun investigation</button></div>
      {error && <ErrorBox error={error} />}
      {isHistory && selected && <Notice><span className="history-notice">Viewing saved investigation: {runName(selected, incident, files)}</span><button className="text-button" onClick={() => setParams({})}>Return to latest investigation <ArrowRight size={14} /></button></Notice>}
      {(displayRun?.provider || selected?.provider) === 'fake' && <div className="demo-banner"><Info size={15} /><span>Test-provider result</span></div>}
      {selected && <Progress run={selected} />}
      {selected?.status === 'FAILED' && <ErrorBox error={`${selected.error?.message || selected.error?.code || 'The investigation failed.'}${latestSuccess ? ' The last successful results are shown below.' : ' Check the backend configuration, then rerun.'}`} />}
      {active && <Notice><span className="inline"><Spinner />{active.status === 'QUEUED' ? 'Investigation queued.' : 'Investigation in progress.'}</span>{result && ' Previous results are shown below.'}</Notice>}
      {result && <>
        <section className="review-summary" aria-labelledby="analysis-heading"><div className="section-heading"><FileSearch size={19} /><h2 id="analysis-heading">What we found</h2></div><p>{result.summary}</p><CitationButtons citations={result.summary_citations} files={files} onSelect={selectCitation} /><details className="original-alert"><summary>Original alert</summary><p>{incident.description}</p></details></section>
        <div className="entity-strip"><div><Database size={16} /><span><small>Systems</small>{result.entities.system?.join(', ') || 'Not established'}</span></div><div><UserRound size={16} /><span><small>Accounts</small>{result.focus?.accounts.length ? result.focus.accounts.join(', ') : result.focus?.unmatched_accounts.length ? 'No matching account in evidence' : result.entities.account?.join(', ') || 'Not established'}</span></div><div><Clock3 size={16} /><span><small>Observed window · UTC</small>{date(result.observed_time_range.start)}{result.observed_time_range.end && result.observed_time_range.end !== result.observed_time_range.start ? ` — ${date(result.observed_time_range.end)}` : ''}</span></div></div>
      </>}
      {!result && <section className="alert-context" aria-label="Original alert"><h2>Original alert</h2><p>{incident.description}</p></section>}
      <div className="review-grid"><div className="findings-column">
        <section className="panel findings-panel"><div className="section-heading"><h2>Findings</h2>{result && <span className="count-badge">{result.findings.length}</span>}</div>
          {!result && <div className="findings-pending"><span className="pending-orbit"><FileSearch size={28} /></span><h3>Analyzing evidence</h3><p>Findings will appear here when ready.</p><div className="skeleton" /><div className="skeleton short" /></div>}
          {result?.findings.map(finding => <article className="finding" key={finding.id}><span className="finding-dot" /><div className="finding-body"><div className="finding-title"><h3>{finding.title}</h3><span className="classification">{finding.classification}</span></div><p>{finding.claim}</p><CitationButtons citations={finding.citations} files={files} onSelect={selectCitation} /><details><summary>Explanation & limitations</summary><p>{finding.explanation}</p><ul>{finding.limitations.map(l => <li key={l}>{l}</li>)}</ul></details></div></article>)}
          {result?.questions.map(q => <AnswerCard key={`${displayRun?.id}:${q.id}`} question={q} incidentId={incidentId} onSaved={() => setTick(n => n + 1)} />)}
        </section>
        {displayRun?.result && <div ref={conversationRef} className="conversation-anchor"><Conversation key={displayRun.id} incidentId={incidentId} runId={displayRun.id} investigationName={runName(displayRun, incident, files)} files={files} onSelect={selectCitation} /></div>}
        {!!result?.analyst_context.length && <section className="panel"><h2>Analyst context</h2><p className="muted small">Provided by a local analyst; separate from source evidence.</p>{result.analyst_context.map(a => <div className="analyst-answer" key={a.ref}><strong>{a.question}</strong><p>{a.option}{a.explanation ? ` · ${a.explanation}` : ''}</p><small>{a.analyst_label} · Unverified context</small></div>)}</section>}
        {!!result?.next_steps.length && <section className="panel next-steps"><h2>Suggested next steps</h2><ol>{result.next_steps.map(step => <li key={step}>{step}</li>)}</ol></section>}
        {!!result?.timeline.length && <details className="panel timeline"><summary>Activity timeline <span className="muted small">Retrieved events only</span></summary><div className="timeline-items">{result.timeline.map((event, i) => <div key={`${event.ref}:${i}`}><Clock3 size={15} /><span><strong>{event.action || 'Unstructured event'}</strong><small>{event.account || 'Account not established'} · {event.timestamp ? date(event.timestamp) : `${event.timestamp_text || 'Timestamp unavailable'} · timezone not established`}</small></span>{displayRun?.manifest?.references[event.ref] && <button className="text-button" onClick={() => selectCitation(displayRun.manifest!.references[event.ref])}>Source <ArrowRight size={13} /></button>}</div>)}</div></details>}
        {((selected?.warnings.length || 0) > 0 || (result?.warnings.length || 0) > 0) && <details className="panel coverage"><summary>Coverage & processing warnings</summary><ul>{[...new Set([...(selected?.warnings || []), ...(result?.warnings || [])])].map(w => <li key={w}>{w}</li>)}</ul></details>}
        {result && <p className="coverage-note"><Info size={14} />{result.coverage.retrieved_events} of {result.coverage.total_events} usable events retrieved. Calculations cover the full run snapshot; missing context is not proof of absence.</p>}
      </div><aside className="evidence-column">
        <div ref={sourceRef}>{displayRun && <SourcePanel incidentId={incidentId} citation={citation} files={files} run={displayRun} onSelect={selectCitation} />}</div>
        <section className="panel gaps-panel"><h2>Evidence gaps</h2>{result?.evidence_gaps.length ? <ul className="gap-list">{result.evidence_gaps.map(gap => <li key={gap}><span className="hollow-dot" />{gap}</li>)}</ul> : <p className="muted small">{result ? 'No additional gaps identified in this run.' : 'Evidence gaps will appear after analysis.'}</p>}
          <button className="button outline full-width" onClick={() => setShowUpload(v => !v)} aria-expanded={showUpload}><Plus size={18} />{showUpload ? 'Hide uploads' : 'Add evidence'}</button>
          {showUpload && <div className="additional-upload"><Uploader incidentId={incidentId} files={files} onUploaded={() => refresh()} onBusy={setUploading} compact disabled={uploading} /><p className="small muted">Added evidence is included in a new run. Completed findings stay unchanged.</p></div>}
        </section>
        {!showUpload && <details className="panel source-inventory"><summary>Evidence files <span className="count-badge">{files.length}</span></summary>{files.map(f => <button className="source-link" key={f.id} disabled={!f.version} onClick={() => selectCitation({ kind: 'evidence', evidence_id: f.id, version: f.version })}><FileText size={16} /><span>{f.filename}<small>{f.status.toLowerCase()}</small></span><ArrowRight size={14} /></button>)}</details>}
      </aside></div>
      <div className="incident-meta"><span>Incident {incident.id}</span><span>Created {date(incident.created_at)}</span><span>Status: {incident.status}</span></div>
    </>}
  </main>;
}

function AnswerCard({ question, incidentId, onSaved }: { question: Question; incidentId: string; onSaved: () => void }) {
  const savedKey = `answer:${incidentId}:${question.id}`;
  const [selected, setSelected] = useState('');
  const [explanation, setExplanation] = useState('');
  const [saved, setSaved] = useState(() => sessionStorage.getItem(savedKey) || '');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function submit() {
    if (busy || !selected) return;
    setBusy(true); setError('');
    try { await api.answer(incidentId, question.id, selected, explanation); setSaved(selected); sessionStorage.setItem(savedKey, selected); onSaved(); }
    catch (err) { setError(message(err)); } finally { setBusy(false); }
  }
  return <div className={`question-card ${saved ? 'answered' : ''}`}><CircleHelp size={25} className="question-icon" /><div><h3>{saved ? 'Your input has been saved' : 'One question needs your input'}</h3><p>{question.text}</p>
    {saved ? <><span className="answer-saved"><Check size={15} /> {saved}</span><p className="small muted">Rerun the investigation to incorporate your answer.</p></> : <>
      <div className="answer-options" role="group" aria-label={question.text}>{question.options.map(option => <button key={option} className={`button option ${selected === option ? 'selected' : ''}`} onClick={() => setSelected(option)} disabled={busy} aria-pressed={selected === option}>{option}</button>)}</div>
      {selected && <div className="answer-form"><label htmlFor={`context-${question.id}`}>Additional context <span className="muted">(optional)</span></label><textarea id={`context-${question.id}`} rows={2} maxLength={5000} placeholder="Add any useful business context…" value={explanation} onChange={e => setExplanation(e.target.value)} disabled={busy} /><button className="button primary small-button" onClick={submit} disabled={busy}>{busy ? <Spinner /> : <Check size={15} />}Save answer</button></div>}
    </>}{error && <ErrorBox error={error} />}
  </div></div>;
}
