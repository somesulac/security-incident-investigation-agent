import { date } from './components';
import type { Evidence, Incident, Run } from './types';

const shorten = (value: string, length: number) => value.length > length ? value.slice(0, length - 1).trimEnd() + '…' : value;

// Snapshot filenames keep old investigations distinct from later uploads.
// The version also distinguishes reruns of identical evidence at the same time.
export function runName(run: Run, incident: Incident, files: Evidence[]) {
  const subject = shorten((incident.description || incident.title).replace(/\s+/g, ' ').trim(), 64);
  const names = run.evidence_snapshot.map(item => files.find(file => file.id === item.id)?.filename).filter((name): name is string => !!name);
  const sources = names.length ? names.slice(0, 2).map(name => shorten(name, 28)).join(' + ') + (names.length > 2 ? ` +${names.length - 2} more` : '') : `${run.evidence_snapshot.length} evidence files`;
  return `${sources} · v${run.sequence} · ${subject} · ${date(run.created_at)}`;
}
