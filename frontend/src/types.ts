export type Evidence = {
  id: string; incident_id: string; filename: string; format: string; size: number; sha256: string;
  status: 'UPLOADED' | 'PROCESSING' | 'READY' | 'PARTIAL' | 'FAILED'; version: number;
  parsed_count: number; rejected_count: number; warnings: string[]; error: string | null;
};
export type AlertSuggestion = {refined_alert: string; suggested_evidence: string[]; provider: string; model: string};
export type Incident = {
  id: string; title: string; description: string; status: string; created_at: string;
  display_title?: string; latest_run_id: string | null; latest_successful_run_id: string | null;
};
export type IncidentSummary = Omit<Incident, 'latest_successful_run_id'> & {
  latest_run_status: Run['status'] | null; provider: string | null;
};
export type Snapshot = { id: string; version: number | null; parser_version?: string };
export type Citation = {
  kind: 'evidence' | 'aggregate' | 'analyst_context'; evidence_id?: string; version?: number;
  event_id?: string; locator?: string; answer_id?: string; algorithm?: string;
  filters?: { snapshot: Snapshot[]; [key: string]: unknown }; values?: Record<string, unknown>;
  input_event_count?: number;
};
export type Finding = {
  id: string; title: string; claim: string; classification: 'observation' | 'hypothesis';
  explanation: string; limitations: string[]; citations: Citation[];
};
export type Question = { id: string; text: string; options: string[] };
export type AnalystContext = {
  ref: string; question: string; option: string; explanation?: string; analyst_label: string; label: string;
};
export type Run = {
  id: string; incident_id: string; sequence: number;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED';
  stage: 'EVIDENCE_PROCESSING' | 'ACTIVITY_ANALYSIS' | 'FINDINGS';
  created_at: string; started_at: string | null; completed_at: string | null;
  provider: string; model: string; warnings: string[]; error: { code: string; message?: string } | null;
  evidence_snapshot: Snapshot[]; answer_ids: string[];
  manifest?: { analyst_context: AnalystContext[]; references: Record<string, Citation> } | null;
  result?: {
    title: string; summary: string; summary_citations: Citation[];
    summary_origin?: string;
    focus?: {accounts: string[]; unmatched_accounts: string[]};
    findings: Finding[]; evidence_gaps: string[]; questions: Question[]; next_steps: string[];
    observed_time_range: { start: string | null; end: string | null };
    entities: Record<string, string[]>; warnings: string[]; analyst_context: AnalystContext[];
    coverage: { total_events: number; retrieved_events: number; warnings: string[] };
    timeline: { ref: string; timestamp: string | null; timestamp_text: string | null; account: string | null; action: string | null }[];
    correlations: { attribute: string; value: string; evidence_ids: string[]; meaning: string }[];
  } | null;
};
export type Preview = {
  items: { event_id: string; locator: string; content: string; truncated: boolean; version: number }[];
  next_offset: number | null; status: Evidence['status']; warnings: string[];
};

export type ChatTurn = {
  id: string; incident_id: string; run_id: string; sequence: number; user_message: string;
  status: 'QUEUED' | 'RUNNING' | 'COMPLETED' | 'FAILED'; provider: string; model: string;
  created_at: string; completed_at: string | null; error: {code: string; message?: string} | null;
  reply: null | { answer: string; citations: Citation[]; limitations: string[]; suggested_followups: string[];
    coverage: {retrieved_events: number; total_events: number}; history_turns_included: number };
};
export type ChatHistory = {items: ChatTurn[]; next_after: number | null; provider: string; model: string;
  configured: boolean; assistant_enabled: boolean; can_chat: boolean; turn_limit: number};
