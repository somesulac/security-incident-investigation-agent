import { useEffect, useRef, useState } from 'react';
import { Check, MessageSquareText } from 'lucide-react';
import { api, message } from './api';
import { ErrorBox, Spinner } from './components';
import type { AlertSuggestion } from './types';

export default function AlertRefiner({ description, disabled, onApply }: {
  description: string; disabled: boolean; onApply: (value: string) => void;
}) {
  const [suggestion, setSuggestion] = useState<AlertSuggestion | null>(null);
  const [working, setWorking] = useState(false);
  const [error, setError] = useState('');
  const [enabled, setEnabled] = useState<boolean | null>(null);
  useEffect(() => {
    let alive = true; let timer: ReturnType<typeof setTimeout>;
    async function poll() {
      try { const status = await api.assistantStatus(); if (alive) setEnabled(status.enabled); }
      catch { if (alive) setEnabled(null); }
      finally { if (alive) timer = setTimeout(poll, 2500); }
    }
    void poll();
    return () => { alive = false; clearTimeout(timer); };
  }, []);
  const request = useRef(0);
  useEffect(() => {
    request.current += 1; setSuggestion(null); setError(''); setWorking(false);
    return () => { request.current += 1; };
  }, [description, disabled, enabled]);

  async function refine() {
    if (working || disabled || !enabled || !description.trim()) return;
    const current = ++request.current;
    setWorking(true); setError(''); setSuggestion(null);
    try {
      const result = await api.refine(description.trim());
      if (request.current === current) setSuggestion(result);
    } catch (err) {
      if (request.current === current) setError(message(err));
    } finally { if (request.current === current) setWorking(false); }
  }
  return <section className="alert-refiner" aria-label="Alert drafting assistant">
    <div className="refiner-heading"><div><h2><MessageSquareText size={16} />Help describe this incident</h2><p>{enabled === false ? 'SIIA is paused. You can still investigate your alert.' : 'Make your concern a clearer investigation request.'}</p></div><button type="button" className="button outline small-button" onClick={refine} disabled={disabled || working || !enabled || !description.trim()}>{working ? <Spinner /> : <MessageSquareText size={15} />}{working ? 'Refining…' : 'Refine with SIIA'}</button></div>
    <div aria-live="polite">
      {error && <ErrorBox error={error} />}
      {suggestion && <div className="alert-suggestion"><div className="section-heading"><h3>Suggested alert</h3><span className={`badge ${suggestion.provider === 'fake' ? 'amber' : 'blue'}`} title={suggestion.model}>{suggestion.provider === 'fake' ? 'Test suggestion' : 'OpenAI'}</span></div><p>{suggestion.refined_alert}</p><h3>Suggested evidence</h3><ul>{suggestion.suggested_evidence.map((item, index) => <li key={index}>{item}</li>)}</ul><div className="refiner-actions"><button type="button" className="button primary small-button" disabled={disabled} onClick={() => { onApply(suggestion.refined_alert); setSuggestion(null); }}><Check size={15} />Use suggestion</button><button type="button" className="button secondary small-button" onClick={() => setSuggestion(null)}>Keep my text</button></div></div>}
    </div>
  </section>;
}
