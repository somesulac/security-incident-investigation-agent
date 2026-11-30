import { useEffect, useRef, useState } from 'react';
import { MessageSquareText, Send } from 'lucide-react';
import { ApiError, message, request } from './api';
import { ErrorBox, Spinner } from './components';
import AssistantName from './AssistantName';

type Ref = {role: string; row: number};
type Turn = {id: string; user_message: string; status: string; provider: string; reply: null | {answer: string; citations: {ref: string; payment_id?: string; sources: Ref[]}[]; limitations: string[]; suggested_followups: string[]; coverage: {selected_checks: number; total_checks: number}}; error: null | {message: string}};
type History = {items: Turn[]; configured: boolean; assistant_enabled: boolean; turn_limit: number; provider: string};

export default function PaymentAssistant({reviewId, focus, focusName, onSource}: {reviewId: string; focus: string; focusName: string; onSource: (ref: Ref) => void}) {
  const [history, setHistory] = useState<History | null>(null), [text, setText] = useState(''), [error, setError] = useState(''), [sending, setSending] = useState(false), [tick, setTick] = useState(0);
  const lock = useRef(false), transcript = useRef<HTMLDivElement>(null);
  const path = `/payment-reviews/${encodeURIComponent(reviewId)}/chat`;
  useEffect(() => {let alive = true; let timer: ReturnType<typeof setTimeout>; setHistory(null); setError('');
    async function poll() {try {const result = await request<History>(path); if (alive) {setHistory(result); setError('');}} catch(e) {if (alive) setError(message(e));} finally {if (alive) timer = setTimeout(poll, 2000);}}
    void poll(); return () => {alive = false; clearTimeout(timer);};
  }, [path, tick]);
  const last = history?.items.at(-1), pending = history?.items.some(t => ['QUEUED','RUNNING'].includes(t.status));
  useEffect(() => {if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight;}, [last?.id,last?.status]);
  const disabled = sending || !!pending || !history?.configured || !history.assistant_enabled || history.items.length >= history.turn_limit;
  async function send(e: React.FormEvent) {e.preventDefault(); if (!text.trim() || disabled || lock.current) return; lock.current = true; setSending(true); setError('');
    const storageKey = `payment-chat:${reviewId}`, outgoing = text.trim();
    let retry: {message: string; focus: string; key: string} | null = null;
    try {retry = JSON.parse(sessionStorage.getItem(storageKey) || 'null');} catch { /* Ignore invalid local retry state. */ }
    const key = retry?.message === outgoing && retry?.focus === focus ? retry.key : crypto.randomUUID();
    sessionStorage.setItem(storageKey, JSON.stringify({message:outgoing,focus,key}));
    try {await request<Turn>(path, {method:'POST',headers:{'Content-Type':'application/json','Idempotency-Key':key},body:JSON.stringify({message:outgoing,focus})}); sessionStorage.removeItem(storageKey); setText(''); setTick(n => n + 1);}
    catch(e) {if (e instanceof ApiError && e.status > 0 && e.status < 500) sessionStorage.removeItem(storageKey); setError(message(e));} finally {setSending(false); lock.current = false;}
  }
  return <section className="panel conversation-panel payment-assistant" aria-label="Payment conversation with SIIA"><div className="section-heading"><MessageSquareText size={20}/><h2><AssistantName/> payment assistant</h2><span className="badge blue">{!history ? 'Connecting…' : !history.assistant_enabled ? 'Paused' : history.provider === 'fake' ? 'Test provider' : 'AI assistant'}</span></div><p className="chat-description">Ask about {focusName.toLowerCase()}. SIIA explains the saved checks; it cannot change flags or approve payments.</p>
    {history && (!history.configured || !history.assistant_enabled) && <p className="notice">{!history.assistant_enabled ? 'SIIA is paused. Saved messages and payment checks remain available.' : 'Configure the AI connection to ask SIIA. Saved payment results remain available.'}</p>}
    <div className="chat-transcript" ref={transcript} role="log" aria-label="Payment conversation messages" aria-live="polite">{history?.items.length === 0 && <div className="chat-empty"><MessageSquareText size={24}/><strong>Understand the flag and the evidence</strong><span>Ask what differs, which records support it, or what to verify next.</span></div>}{history?.items.map(turn => <div key={turn.id} className="chat-turn"><div className="chat-message user-message"><span className="chat-role">You</span><p>{turn.user_message}</p></div><div className="chat-message assistant-message"><span className="chat-role">SIIA · {turn.provider === 'fake' ? 'Test provider' : 'OpenAI'}</span>{turn.reply ? <><p>{turn.reply.answer}</p><div className="payment-citations">{turn.reply.citations.map(c => <span key={c.ref}>{c.sources.length ? c.sources.slice(0,4).map(s => <button type="button" key={`${s.role}-${s.row}`} className="citation" onClick={() => onSource(s)}>{c.payment_id || 'Evidence'} · {s.role.replaceAll('_',' ')} · record {s.row}</button>) : <span className="badge neutral">Calculated review summary</span>}</span>)}</div><details><summary>Evidence coverage and limitations</summary><p>{turn.reply.coverage.selected_checks} of {turn.reply.coverage.total_checks} check results included.</p><ul>{turn.reply.limitations.map(l => <li key={l}>{l}</li>)}</ul></details></> : ['QUEUED','RUNNING'].includes(turn.status) ? <p><Spinner/> {turn.status === 'QUEUED' ? 'Reply queued…' : 'Reviewing saved evidence…'}</p> : <p role="alert" className="danger-text">{turn.error?.message || 'Reply failed. Send your question again to retry.'}</p>}</div></div>)}</div>
    <div className="chat-suggestions">{(last?.reply?.suggested_followups || ['Why is PAY-102 flagged?', 'Which records support this result?', 'What should the payment team verify next?']).slice(0,3).map(q => <button key={q} disabled={disabled} onClick={() => setText(q)}>{q}</button>)}</div>
    <form className="chat-composer" onSubmit={send}><label htmlFor="payment-siia-question">Ask SIIA about this payment review</label><textarea id="payment-siia-question" rows={2} maxLength={2000} value={text} disabled={disabled} onChange={e => setText(e.target.value)} placeholder="e.g. Why is PAY-102 flagged in this check?"/><div className="chat-composer-footer"><span>{text.length}/2,000 · Focus: {focusName}</span><button className="button primary" disabled={disabled || !text.trim()}>{sending || pending ? <Spinner/> : <Send size={15}/>}Send question</button></div></form>{error && <ErrorBox error={error} retry={() => setTick(t => t + 1)}/>}</section>;
}
