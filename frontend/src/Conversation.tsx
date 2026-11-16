import { useEffect, useRef, useState } from 'react';
import { MessageSquareText, Send, Sparkles, UserRound } from 'lucide-react';
import { api, ApiError, message } from './api';
import { CitationButtons, ErrorBox, Spinner } from './components';
import type { ChatHistory, ChatTurn, Citation, Evidence } from './types';

export default function Conversation({ incidentId, runId, sequence, files, onSelect }: {
  incidentId: string; runId: string; sequence: number; files: Evidence[]; onSelect: (c: Citation) => void;
}) {
  const [history, setHistory] = useState<ChatHistory | null>(null);
  const [text, setText] = useState('');
  const [error, setError] = useState('');
  const [pollError, setPollError] = useState('');
  const [sending, setSending] = useState(false);
  const [tick, setTick] = useState(0);
  const lock = useRef(false);
  const transcript = useRef<HTMLDivElement>(null);
  const storageKey = `chat-pending:${incidentId}:${runId}`;
  const pending = history?.items.some(t => t.status === 'QUEUED' || t.status === 'RUNNING');
  useEffect(() => {
    let alive = true; let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try { const data = await api.chatHistory(incidentId, runId); if (alive) { setHistory(data); setPollError(''); } }
      catch (err) { if (alive) setPollError(message(err)); }
      finally { if (alive) timer = setTimeout(poll, 2000); }
    }
    void poll();
    return () => { alive = false; clearTimeout(timer); };
  }, [incidentId, runId, tick]);
  const last = history?.items.at(-1);
  useEffect(() => {
    // Scroll inside the transcript, without moving the analyst's page position.
    if (transcript.current) transcript.current.scrollTop = transcript.current.scrollHeight;
  }, [last?.id, last?.status]);

  async function send(e: React.FormEvent) {
    e.preventDefault();
    if (!text.trim() || lock.current || pending) return;
    lock.current = true; setSending(true); setError('');
    let retry: { key: string; message: string } | null = null;
    try { retry = JSON.parse(sessionStorage.getItem(storageKey) || 'null'); } catch { /* Ignore corrupt local retry state. */ }
    const outgoing = text.trim();
    const key = retry?.message === outgoing ? retry.key : crypto.randomUUID();
    sessionStorage.setItem(storageKey, JSON.stringify({ key, message: outgoing }));
    try {
      const turn = await api.chatSend(incidentId, runId, outgoing, key);
      sessionStorage.removeItem(storageKey);
      setHistory(old => old ? { ...old, items: [...old.items.filter(t => t.id !== turn.id), turn] } : old);
      setText(''); setTick(n => n + 1);
    } catch (err) {
      if (err instanceof ApiError && err.status > 0 && err.status < 500) sessionStorage.removeItem(storageKey);
      setError(message(err));
    } finally { setSending(false); lock.current = false; }
  }
  const suggestions = last?.reply?.suggested_followups || ['What happened in this investigation?', 'Is this activity unusual?', 'What evidence should I collect next?'];
  const disabled = sending || !!pending || !history?.can_chat || !history.configured || history.items.length >= history.turn_limit;

  return <section className="panel conversation-panel" aria-label="Investigation conversation">
    <div className="section-heading"><span className="chat-heading-icon"><MessageSquareText size={20} /></span><h2>Ask the investigation</h2><span className={`badge ${history?.provider === 'fake' ? 'amber' : 'blue'}`}>{history?.provider === 'fake' ? 'Test provider' : 'AI conversation'}</span></div>
    <p className="chat-description">Ask follow-up questions about run {sequence}. Answers use this run’s evidence; they don’t change its findings.</p>
    {pollError && <ErrorBox error={pollError} retry={() => setTick(n => n + 1)} />}
    {history && !history.configured && <div className="notice">Configure the backend OpenAI API key, then restart the API and worker to enable replies.</div>}
    {history?.provider === 'fake' && <p className="chat-demo-note">Demo mode: replies are deterministic. Use the OpenAI provider for AI-generated conversation.</p>}
    <div className="chat-transcript" ref={transcript} role="log" aria-label="Conversation messages" aria-live="polite" aria-relevant="additions text">
      {!history && !pollError && <div className="loading-inline"><Spinner /> Loading conversation…</div>}
      {history?.items.length === 0 && <div className="chat-empty"><Sparkles size={25} /><strong>Explore the evidence together</strong><span>Ask about a finding, its source, or what is still unknown.</span></div>}
      {history?.items.map(turn => <Turn key={turn.id} turn={turn} files={files} onSelect={onSelect} />)}
    </div>
    <div className="chat-suggestions" aria-label="Suggested questions">{suggestions.slice(0, 3).map(s => <button key={s} disabled={disabled} onClick={() => setText(s)}>{s}</button>)}</div>
    <form className="chat-composer" onSubmit={send}><label htmlFor={`chat-${runId}`}>Your question</label><textarea id={`chat-${runId}`} rows={2} maxLength={2000} value={text} onChange={e => setText(e.target.value)} placeholder="Ask about the evidence or findings…" disabled={disabled} onKeyDown={e => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); e.currentTarget.form?.requestSubmit(); } }} />
      <div className="chat-composer-footer"><span>{text.length}/2,000 · Enter to send</span><button type="submit" className="button primary small-button" disabled={disabled || !text.trim()}>{sending || pending ? <Spinner /> : <Send size={15} />}{pending ? 'Reply pending' : 'Send message'}</button></div>
    </form>
    {error && <ErrorBox error={error} />}
    {history && history.items.length >= history.turn_limit && <p className="small muted">This run has reached its {history.turn_limit}-message limit.</p>}
    <p className="chat-disclaimer">Chat is unverified analyst context, not a saved approval. Use the question cards to record answers, and rerun to update findings.</p>
  </section>;
}

function Turn({ turn, files, onSelect }: { turn: ChatTurn; files: Evidence[]; onSelect: (c: Citation) => void }) {
  return <div className="chat-turn"><div className="chat-message user-message"><span className="chat-role"><UserRound size={13} />You</span><p>{turn.user_message}</p></div>
    <div className="chat-message assistant-message"><span className="chat-role"><Sparkles size={13} />{turn.provider === 'fake' ? 'Test-provider reply' : `OpenAI · ${turn.model}`}</span>
      {turn.reply && <><p>{turn.reply.answer}</p><CitationButtons citations={turn.reply.citations} files={files} onSelect={onSelect} />{!!turn.reply.limitations.length && <details><summary>Limitations</summary><ul>{turn.reply.limitations.map(l => <li key={l}>{l}</li>)}</ul></details>}<small>{turn.reply.coverage.retrieved_events} of {turn.reply.coverage.total_events} events retrieved · {turn.reply.history_turns_included} prior turns included</small></>}
      {['QUEUED', 'RUNNING'].includes(turn.status) && <div className="loading-inline"><Spinner />{turn.status === 'QUEUED' ? 'Reply queued…' : 'Reviewing the evidence…'}</div>}
      {turn.status === 'FAILED' && <p className="danger-text" role="alert">{turn.error?.message || 'The reply failed. You can send your question again.'} No simulated answer was substituted.</p>}
    </div></div>;
}
