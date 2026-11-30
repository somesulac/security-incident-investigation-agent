import type { Incident, IncidentSummary, Evidence, Run, Preview, ChatHistory, ChatTurn, AlertSuggestion } from './types';

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '/api').replace(/\/$/, '');
export class ApiError extends Error {
  constructor(public status: number, message: string, public code?: string) { super(message); }
}
export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_BASE + path, { ...init, signal: init.signal || AbortSignal.timeout(30000) });
  } catch (error) {
    if (error instanceof DOMException && error.name === 'AbortError') throw error;
    throw new ApiError(0, 'Cannot reach the API. Check your connection and that the backend is running.');
  }
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = Array.isArray(data?.detail) ? data.detail.map((d: { msg: string }) => d.msg).join('; ') : data?.detail;
    throw new ApiError(response.status, data?.error?.message || detail || `Request failed (${response.status}).`, data?.error?.code);
  }
  return data as T;
}
const json = (body: unknown): RequestInit => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
const root = (id: string) => `/incidents/${encodeURIComponent(id)}`;
export const api = {
  incidents: (offset = 0, limit = 12) => request<{items: IncidentSummary[]; next_offset: number | null}>(`/incidents?offset=${offset}&limit=${limit}`),
  assistantStatus: () => request<{enabled: boolean}>('/assistant/status'),
  refine: (description: string) => request<AlertSuggestion>('/alerts/refine', json({ description })),
  chatHistory: (id: string, run: string) => request<ChatHistory>(root(id) + '/investigations/' + encodeURIComponent(run) + '/chat'),
  chatSend: (id: string, run: string, message: string, key: string) => request<ChatTurn>(root(id) + '/investigations/' + encodeURIComponent(run) + '/chat', {
    ...json({ message }), headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key },
  }),
  create: (description: string) => request<Incident>('/incidents', json({ description })),
  incident: (id: string, signal?: AbortSignal) => request<Incident>(root(id), { signal }),
  evidence: (id: string, signal?: AbortSignal) => request<Evidence[]>(root(id) + '/evidence', { signal }),
  upload: (id: string, file: File) => { const body = new FormData(); body.append('file', file); return request<Evidence>(root(id) + '/evidence', { method: 'POST', body }); },
  runs: (id: string, signal?: AbortSignal) => request<Run[]>(root(id) + '/investigations', { signal }),
  run: (id: string, run: string, signal?: AbortSignal) => request<Run>(root(id) + '/investigations/' + encodeURIComponent(run), { signal }),
  start: (id: string, key: string) => request<Run>(root(id) + '/investigations', { ...json({}), headers: { 'Content-Type': 'application/json', 'Idempotency-Key': key } }),
  answer: (id: string, question: string, option: string, explanation: string) => request<{id: string}>(root(id) + '/questions/' + encodeURIComponent(question) + '/answers', json({ option, explanation: explanation || null, analyst_label: 'Local analyst' })),
  preview: (id: string, evidence: string, version: number | undefined, locator: string | undefined, offset: number, signal?: AbortSignal) => {
    const params = new URLSearchParams({ offset: String(offset), limit: '10' });
    if (version) params.set('version', String(version));
    if (locator) params.set('locator', locator);
    return request<Preview>(`${root(id)}/evidence/${encodeURIComponent(evidence)}/preview?${params}`, { signal });
  },
};
export const message = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong. Please try again.';
