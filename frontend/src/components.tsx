import { useEffect, useRef, useState } from 'react';
import { AlertCircle, ArrowRight, Check, CheckCircle2, ChevronLeft, ChevronRight, FileText, Info, LoaderCircle, UploadCloud, X } from 'lucide-react';
import { api, message } from './api';
import type { Citation, Evidence, Preview, Run } from './types';

export const Spinner = () => <LoaderCircle className="spin" size={18} aria-hidden="true" />;
export const ErrorBox = ({ error, retry }: { error: string; retry?: () => void }) => <div className="notice error" role="alert"><AlertCircle size={19} /><div>{error}{retry && <button className="text-button" onClick={retry}>Try again <ArrowRight size={14} /></button>}</div></div>;
export const Notice = ({ children }: { children: React.ReactNode }) => <div className="notice"><Info size={18} /><div>{children}</div></div>;
export const date = (value: string | null | undefined) => value ? new Intl.DateTimeFormat(undefined, { dateStyle: 'medium', timeStyle: 'short', timeZone: 'UTC' }).format(new Date(value)) + ' UTC' : 'Not established';
export const size = (bytes: number) => bytes < 1024 ? `${bytes} B` : bytes < 1048576 ? `${(bytes / 1024).toFixed(1)} KB` : `${(bytes / 1048576).toFixed(1)} MB`;

type LocalUpload = { key: string; file: File; status: 'waiting' | 'uploading' | 'error'; error?: string };
export function Uploader({ incidentId, files, onUploaded, onBusy, compact = false, disabled = false }: {
  incidentId: string; files: Evidence[]; onUploaded: () => Promise<void> | void; onBusy?: (busy: boolean) => void; compact?: boolean; disabled?: boolean;
}) {
  const input = useRef<HTMLInputElement>(null);
  const queueLock = useRef(false);
  const [queue, setQueue] = useState<LocalUpload[]>([]);
  const [drag, setDrag] = useState(false);
  const [error, setError] = useState('');
  const update = (key: string, patch: Partial<LocalUpload>) => setQueue(old => old.map(f => f.key === key ? { ...f, ...patch } : f));

  async function send(items: LocalUpload[]) {
    if (queueLock.current) return;
    queueLock.current = true;
    onBusy?.(true);
    try {
      // One request per file, sequentially: unambiguous status and bounded concurrency.
      for (const item of items) {
        update(item.key, { status: 'uploading', error: undefined });
        try {
          await api.upload(incidentId, item.file);
          setQueue(old => old.filter(f => f.key !== item.key));
          await onUploaded();
        } catch (err) { update(item.key, { status: 'error', error: message(err) }); }
      }
    } finally { queueLock.current = false; onBusy?.(false); }
  }
  function select(incoming: FileList | File[]) {
    setError('');
    const selected = Array.from(incoming);
    if (disabled || queueLock.current) return;
    if (selected.some(f => !/\.(csv|json|jsonl|txt|log)$/i.test(f.name))) { setError('Choose CSV, JSON, JSONL, TXT, or LOG files.'); return; }
    if (selected.some(f => f.size === 0)) { setError('Empty files cannot be uploaded.'); return; }
    const items: LocalUpload[] = selected.map(file => ({ key: crypto.randomUUID(), file, status: 'waiting' }));
    setQueue(old => [...old, ...items]);
    void send(items);
  }
  return <div className={compact ? 'uploader compact' : 'uploader'}>
    <input ref={input} type="file" multiple accept=".csv,.json,.jsonl,.txt,.log" className="visually-hidden" aria-label="Upload evidence files" disabled={disabled || queueLock.current} onChange={e => { if (e.target.files) select(e.target.files); e.target.value = ''; }} />
    <button type="button" className={`dropzone ${drag ? 'dragging' : ''}`} disabled={disabled || queueLock.current}
      onClick={() => input.current?.click()}
      onDragOver={e => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)}
      onDrop={e => { e.preventDefault(); setDrag(false); select(e.dataTransfer.files); }}>
      <UploadCloud size={compact ? 24 : 42} strokeWidth={1.6} />
      <strong>{compact ? 'Add more evidence' : 'Drop logs or alerts here'}</strong>
      <span>or <span className="link">browse files</span></span>
      {!compact && <small>CSV, JSON, JSONL, TXT, LOG</small>}
    </button>
    {error && <ErrorBox error={error} />}
    <div className="file-list" aria-live="polite">
      {queue.map(item => <div className="file-row" key={item.key}><FileText size={23} /><div className="file-text"><strong>{item.file.name}</strong><small className={item.error ? 'danger-text' : ''}>{item.error || (item.status === 'uploading' ? 'Uploading…' : 'Waiting to upload…')}</small>
        {item.status === 'error' && <small>Refresh the evidence list before retrying an uncertain upload.</small>}</div>
        {item.status === 'error' ? <button type="button" className="icon-button" aria-label={`Dismiss ${item.file.name}`} onClick={() => setQueue(old => old.filter(f => f.key !== item.key))}><X size={17} /></button> : <Spinner />}</div>)}
      {files.map(file => <EvidenceRow key={file.id} file={file} />)}
    </div>
    {queue.some(item => item.status === 'error') && <button className="text-button" type="button" onClick={() => void onUploaded()}>Refresh evidence list</button>}
  </div>;
}

export function EvidenceRow({ file }: { file: Evidence }) {
  const good = file.status === 'READY';
  const pending = ['UPLOADED', 'PROCESSING'].includes(file.status);
  return <div className={`file-row ${file.status === 'FAILED' ? 'failed' : ''}`}>
    <FileText size={24} strokeWidth={1.7} /><div className="file-text"><strong>{file.filename}</strong><small>{size(file.size)} · {good ? `Ready · ${file.parsed_count.toLocaleString()} records` : file.status === 'PARTIAL' ? `${file.parsed_count} parsed · ${file.rejected_count} rejected` : file.status === 'FAILED' ? file.error || 'Processing failed' : 'Uploaded · Processing evidence'}</small>
      {!!file.warnings.length && <details><summary>{file.warnings.length} processing {file.warnings.length === 1 ? 'warning' : 'warnings'}</summary><ul>{file.warnings.map(w => <li key={w}>{w}</li>)}</ul></details>}</div>
    {pending ? <Spinner /> : good ? <CheckCircle2 className="success-icon" size={22} /> : <AlertCircle className={file.status === 'FAILED' ? 'danger-text' : 'amber-text'} size={22} />}
  </div>;
}

export function Progress({ run }: { run: Run }) {
  const stages = ['EVIDENCE_PROCESSING', 'ACTIVITY_ANALYSIS', 'FINDINGS'];
  const labels = ['Evidence processed', 'Activity analyzed', 'Findings ready'];
  const current = stages.indexOf(run.stage);
  return <ol className="progress" aria-label="Investigation progress">{stages.map((stage, i) => {
    const complete = run.status === 'COMPLETED' || i < current;
    const active = i === current && !['COMPLETED', 'FAILED'].includes(run.status);
    return <li key={stage} className={`${complete ? 'complete' : ''} ${active ? 'active' : ''}`} aria-current={active ? 'step' : undefined}>
      <span className="progress-dot">{complete ? <Check size={17} /> : active ? <LoaderCircle className="spin" size={17} /> : i + 1}</span><span>{labels[i]}</span>
    </li>;
  })}</ol>;
}

export function CitationButtons({ citations, files, onSelect }: { citations: Citation[]; files: Evidence[]; onSelect: (citation: Citation) => void }) {
  return <div className="citation-list">{citations.map((c, i) => <button type="button" className="citation" key={i} onClick={() => onSelect(c)}><FileText size={14} />{c.kind === 'aggregate' ? typeof c.filters?.account === 'string' ? `Calculated for ${c.filters.account}` : 'Calculated from evidence' : c.kind === 'analyst_context' ? 'Analyst context' : `${files.find(f => f.id === c.evidence_id)?.filename || 'Source evidence'} · ${c.locator}`}</button>)}</div>;
}

export function SourcePanel({ incidentId, citation, files, run, onSelect }: {
  incidentId: string; citation: Citation | null; files: Evidence[]; run: Run; onSelect: (c: Citation) => void;
}) {
  const [preview, setPreview] = useState<Preview | null>(null);
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);
  const [retry, setRetry] = useState(0);
  useEffect(() => { setOffset(0); }, [citation]);
  useEffect(() => {
    setPreview(null); setError('');
    if (!citation?.evidence_id || citation.kind !== 'evidence') return;
    let live = true;
    setLoading(true);
    api.preview(incidentId, citation.evidence_id, citation.version, citation.locator, offset)
      .then(data => { if (live) setPreview(data); }).catch(err => { if (live) setError(message(err)); }).finally(() => { if (live) setLoading(false); });
    return () => { live = false; };
  }, [incidentId, citation, offset, retry]);
  const file = files.find(f => f.id === citation?.evidence_id);
  const answer = (run.result?.analyst_context || []).find(a => a.ref === `answer:${citation?.answer_id}`);
  return <section className="source-panel panel" aria-label="Source evidence">
    <div className="section-heading"><h2>Source evidence</h2></div>
    {!citation && <div className="source-empty"><FileText size={34} /><strong>Follow the evidence</strong><p>Select a finding’s source to inspect the original event or calculation.</p></div>}
    {citation?.kind === 'aggregate' && <div className="aggregate">
      <div className="source-name"><span className="small-icon"><FileText size={18} /></span><strong>Activity calculation</strong></div>
      <p className="muted small">Calculated over {citation.input_event_count?.toLocaleString()} usable events in this run’s frozen evidence snapshot.</p>
      {typeof citation.filters?.account === 'string' && <p className="small">Account: <strong>{citation.filters.account}</strong></p>}
      <dl className="aggregate-values">{Object.entries(citation.values || {}).filter(([,v]) => typeof v === 'number').map(([k,v]) => <div key={k}><dt>{k.replaceAll('_', ' ')}</dt><dd>{Number(v).toLocaleString()}</dd></div>)}</dl>
      <h3>Input sources</h3><div className="source-links">{citation.filters?.snapshot.filter(s => s.version).map(s => <button key={s.id} className="source-link" onClick={() => onSelect({ kind: 'evidence', evidence_id: s.id, version: s.version || undefined })}><FileText size={16} /><span>{files.find(f => f.id === s.id)?.filename || s.id}</span><ArrowRight size={15} /></button>)}</div>
      <details className="provenance"><summary>Calculation & filters</summary><pre>{JSON.stringify({ algorithm: citation.algorithm, filters: citation.filters, values: citation.values }, null, 2)}</pre></details>
    </div>}
    {citation?.kind === 'analyst_context' && <div className="context-box"><span className="badge amber">Analyst-provided context</span><p>{answer?.question}</p><strong>{answer?.option || 'Answer unavailable'}</strong><p>{answer?.explanation}</p><small>{answer?.analyst_label} · Unverified context</small></div>}
    {citation?.kind === 'evidence' && <>
      <div className="source-name"><FileText size={20} /><strong>{file?.filename || 'Source file'}</strong></div>
      <div className="source-meta"><span className="badge blue">Version {citation.version || file?.version}</span>{citation.locator && <span className="badge neutral">{citation.locator}</span>}</div>
      {loading && <div className="loading-inline"><Spinner /> Loading source…</div>}
      {error && <ErrorBox error={error} retry={() => setRetry(n => n + 1)} />}
      <div className="preview-events">{preview?.items.map(item => <SourceRecord key={item.event_id} item={item} />)}</div>
      {preview && !preview.items.length && <p className="muted small">No parsed records at this source location.</p>}
      {preview && (offset > 0 || preview.next_offset !== null) && <div className="pagination"><button className="icon-button" disabled={offset === 0} aria-label="Previous source page" onClick={() => setOffset(Math.max(0, offset - 10))}><ChevronLeft size={18} /></button><span>From record {offset + 1}</span><button className="icon-button" disabled={preview.next_offset === null} aria-label="Next source page" onClick={() => setOffset(preview.next_offset!)}><ChevronRight size={18} /></button></div>}
    </>}
  </section>;
}
function pretty(value: string) { try { return JSON.stringify(JSON.parse(value), null, 2); } catch { return value; } }

function SourceRecord({ item }: { item: Preview['items'][number] }) {
  let original: Record<string, unknown> = {};
  try { original = JSON.parse(item.content); } catch { /* Truncated original remains viewable below. */ }
  const get = (...keys: string[]) => String(keys.map(k => original[k]).find(v => v !== null && v !== undefined && v !== '') || '');
  return <details className="event-preview"><summary><span className="locator">{item.locator}</span><span className="event-overview"><strong>{get('account', 'user', 'username', 'system') || 'Source event'}</strong><small>{get('timestamp', 'time', '@timestamp', 'event_time') || 'Timestamp not established'}</small></span><span className="event-action">{get('action', 'operation', 'event_type') || 'LOG'}</span></summary><pre>{pretty(item.content)}</pre>{item.truncated && <span className="small amber-text">Preview truncated; original bytes are preserved.</span>}</details>;
}
