import { useEffect, useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { ArrowRight, CircleCheck, FileSearch, FolderOpen, Home, Menu, PanelLeftClose, PanelLeftOpen, ShieldCheck, UploadCloud, X } from 'lucide-react';
import type { ReactNode } from 'react';
import type { IncidentSummary } from './types';
import { api, message } from './api';
import { date, ErrorBox, Spinner } from './components';
import { SupportDialog, SupportPanel, useSupportContacts } from './SupportPanel';

export function Workspace({ children }: { children: ReactNode }) {
  const location = useLocation();
  const [collapsed, setCollapsed] = useState(() => localStorage.getItem('sidebar-collapsed') === 'true');
  const [mobile, setMobile] = useState(() => window.matchMedia('(max-width: 760px)').matches);
  const [open, setOpen] = useState(false);
  const [supportOpen, setSupportOpen] = useState(false);
  const contacts = useSupportContacts();
  useEffect(() => {
    const media = window.matchMedia('(max-width: 760px)');
    const change = () => { setMobile(media.matches); setOpen(false); };
    media.addEventListener('change', change);
    return () => media.removeEventListener('change', change);
  }, []);
  useEffect(() => { setOpen(false); }, [location.pathname]);
  useEffect(() => {
    if (!mobile || !open) return;
    const escape = (event: KeyboardEvent) => {
      if (event.key === 'Escape') { setOpen(false); requestAnimationFrame(() => document.getElementById('sidebar-toggle')?.focus()); }
      if (event.key === 'Tab') {
        const elements = Array.from(document.querySelectorAll<HTMLElement>('.sidebar a, .sidebar button, .mobile-nav-dismiss'));
        const first = elements[0], last = elements.at(-1);
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
        else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
      }
    };
    document.querySelector<HTMLElement>('.sidebar a')?.focus();
    document.addEventListener('keydown', escape);
    const previous = document.body.style.overflow; document.body.style.overflow = 'hidden';
    return () => { document.removeEventListener('keydown', escape); document.body.style.overflow = previous; };
  }, [mobile, open]);
  const review = location.pathname === '/investigations' || (location.pathname.startsWith('/incidents/') && location.pathname !== '/incidents/new');
  const payment = location.pathname.startsWith('/payments');
  const nav = [
    { label: 'Home', to: '/', icon: Home, active: location.pathname === '/' },
    { label: 'Customer DB', to: '/customer-db', icon: ShieldCheck, active: location.pathname === '/customer-db' },
    { label: 'Payment Security', to: '/payments', icon: CircleCheck, active: payment && location.pathname !== '/payments/new' },
    { label: payment ? 'Add Payment Evidence' : 'Add Evidence', to: payment ? '/payments/new' : '/incidents/new', icon: UploadCloud, active: payment ? location.pathname === '/payments/new' : location.pathname === '/incidents/new' },
    ...(!payment ? [{ label: 'Review Investigation', to: '/investigations', icon: FileSearch, active: review }] : []),
  ];
  const expanded = mobile ? open : !collapsed;
  function toggle() {
    if (mobile) setOpen(value => !value);
    else setCollapsed(value => { localStorage.setItem('sidebar-collapsed', String(!value)); return !value; });
  }
  return <div className={`app-shell workspace ${collapsed ? 'sidebar-collapsed' : ''} ${open ? 'sidebar-open' : ''}`}>
    <aside className="sidebar" id="workspace-navigation" aria-label="Workspace sidebar" inert={mobile && !open}>
      <Link to="/" className="sidebar-brand" aria-label="KPMG SOC home" onClick={() => setOpen(false)}><span className="workspace-emblem"><ShieldCheck size={25} /></span><span className="sidebar-copy">KPMG SOC<small>Security Operations Center</small></span></Link>
      <nav aria-label="Main navigation">{nav.map(item => <Link key={item.to} to={item.to} className={`sidebar-link ${item.active ? 'selected' : ''}`} aria-label={item.label} aria-current={item.active ? 'page' : undefined} title={item.label} onClick={() => setOpen(false)}><item.icon size={20} /><span className="sidebar-copy">{item.label}</span></Link>)}</nav>
      <SupportPanel contacts={contacts} onOpen={() => { setOpen(false); setSupportOpen(true); }} />
      <div className="sidebar-bottom"><ShieldCheck size={19} /><span className="sidebar-copy">KPMG OpenAI COE</span></div>
    </aside>
    {mobile && open && <button className="sidebar-backdrop" aria-label="Close navigation overlay" onClick={() => setOpen(false)} />}
    <div className="workspace-main" inert={mobile && open}>
      <header className="app-header"><button id="sidebar-toggle" className="navigation-toggle" aria-label={mobile ? 'Open navigation' : collapsed ? 'Expand sidebar' : 'Collapse sidebar'} aria-expanded={expanded} aria-controls="workspace-navigation" onClick={toggle}>{mobile ? <Menu size={21} /> : collapsed ? <PanelLeftOpen size={21} /> : <PanelLeftClose size={21} />}</button><Link to="/" className="brand"><span className="brand-mark"><ShieldCheck size={28} /></span><span>Security Incident Investigation Agent</span></Link><span className="header-workspace-label">ANALYST WORKSPACE</span></header>
      {children}
    </div>
    {mobile && open && <button className="mobile-nav-dismiss" aria-label="Close navigation" onClick={() => { setOpen(false); requestAnimationFrame(() => document.getElementById('sidebar-toggle')?.focus()); }}><X size={22} /></button>}
    {supportOpen && <SupportDialog contacts={contacts} onClose={() => { setSupportOpen(false); requestAnimationFrame(() => document.getElementById(mobile ? 'sidebar-toggle' : 'support-launcher')?.focus()); }} />}
  </div>;
}

export function HomePage() {
  const navigate = useNavigate();
  return <main className="home-page"><section className="usecase-intro"><span className="home-eyebrow">SECURITY OPERATIONS</span><h1>Choose your use case.</h1><p>Two focused workspaces. Start with the evidence behind your decision.</p></section>
    <section className="usecase-grid" aria-label="Use cases">
      <article className="usecase-card"><span className="usecase-number">01 / CUSTOMER DATA</span><ShieldCheck size={35} /><h2><Link to="/customer-db">Customer DB investigation <ArrowRight size={21} /></Link></h2><p>Investigate customer database access, reads and exports with cited findings and SIIA conversation.</p><label htmlFor="customer-workflow">Customer DB workflows</label><select id="customer-workflow" value="" onChange={e => { if (e.target.value) navigate(e.target.value); }}><option value="" disabled>Choose a customer DB workflow</option><option value="/customer-db">Open Customer DB</option><option value="/incidents/new">Add Evidence</option><option value="/investigations">Review Investigation</option></select><Link className="button primary" to="/customer-db">Open Customer DB <ArrowRight size={17} /></Link></article>
      <article className="usecase-card payment-usecase"><span className="usecase-number">02 / PAYMENT SECURITY</span><CircleCheck size={35} /><h2><Link to="/payments">Payment instruction assurance <ArrowRight size={21} /></Link></h2><p>Review tax payments, bank instructions, execution receipts, shared beneficiaries, batch totals and refunds.</p><label htmlFor="payment-workflow">Payment security workflows</label><select id="payment-workflow" value="" onChange={e => { if (e.target.value) navigate(e.target.value); }}><option value="" disabled>Choose a payment workflow</option><option value="/payments">Open Payment Security</option><option value="/payments/new?workflow=tax">Tax payment validation</option><option value="/payments/new?workflow=integrity">Approval-to-bank-file integrity</option><option value="/payments/new?workflow=collision">Cross-client beneficiary review</option><option value="/payments/new?workflow=settlement">Bank execution reconciliation</option><option value="/payments/new?workflow=obligation">Tax obligation balance check</option><option value="/payments/new?workflow=batch">Payment batch control totals</option><option value="/payments/new?workflow=refund">Refund destination verification</option><option value="/payments/new">Run all seven checks</option></select><Link className="button primary" to="/payments">Open Payment Security <ArrowRight size={17} /></Link></article>
    </section></main>;
}

export function CustomerDbPage() {
  return <main className="home-page"><section className="home-hero"><div><span className="home-eyebrow">SECURITY OPERATIONS</span><h1>Your investigation<br />starts with evidence.</h1><p>Turn alerts and activity logs into clear findings.<br className="desktop-break" /> Understand what happened, verify the source, and decide what comes next.</p><div className="home-actions"><Link className="button primary" to="/incidents/new">Add Evidence <ArrowRight size={17} /></Link><Link className="button secondary" to="/investigations">Review Investigation <FileSearch size={17} /></Link></div></div><div className="home-visual" aria-hidden="true"><div className="shield-orbit orbit-outer" /><div className="shield-orbit orbit-inner" /><div className="hero-shield"><ShieldCheck size={92} strokeWidth={1.2} /></div><span className="orbit-label label-finding"><CircleCheck size={15} /> Traceable findings</span></div></section>
    <section className="home-process" aria-label="Investigation workflow">{[
      { number: '01', icon: UploadCloud, title: 'Bring the evidence', text: 'Describe your concern and upload audit, export or login records.' },
      { number: '02', icon: FileSearch, title: 'Understand the activity', text: 'Review the analysis, follow source links and inspect missing context.' },
      { number: '03', icon: CircleCheck, title: 'Make an informed decision', text: 'Ask SIIA, add context and rerun when new evidence is available.' },
    ].map(item => <article key={item.number}><div className="process-top"><span>{item.number}</span><item.icon size={21} /></div><h2>{item.title}</h2><p>{item.text}</p></article>)}</section>
    <section className="home-recent"><div className="directory-heading"><div><h2>Recent investigations</h2><p>Continue reviewing your saved work.</p></div><Link to="/investigations" className="text-button">View all <ArrowRight size={15} /></Link></div><IncidentDirectory compact /></section>
  </main>;
}

export function ReviewPage() {
  return <main className="directory-page"><div className="directory-heading"><div><span className="home-eyebrow">INVESTIGATIONS</span><h1>Review Investigation</h1><p>Open a saved investigation to review its evidence, findings and conversation.</p></div><Link className="button primary" to="/incidents/new"><UploadCloud size={17} />Add Evidence</Link></div><IncidentDirectory /></main>;
}

function IncidentDirectory({ compact = false }: { compact?: boolean }) {
  const [items, setItems] = useState<IncidentSummary[]>([]);
  const [offset, setOffset] = useState(0);
  const [next, setNext] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [tick, setTick] = useState(0);
  const limit = compact ? 4 : 12;
  useEffect(() => {
    let alive = true; let timer: ReturnType<typeof setTimeout>;
    setLoading(true);
    async function refresh() {
      try { const response = await api.incidents(offset, limit); if (alive) { setItems(response.items); setNext(response.next_offset); setError(''); } }
      catch (err) { if (alive) setError(message(err)); }
      finally { if (alive) { setLoading(false); timer = setTimeout(refresh, 10000); } }
    }
    void refresh();
    return () => { alive = false; clearTimeout(timer); };
  }, [offset, limit, tick]);
  if (error) return <ErrorBox error={error} retry={() => setTick(value => value + 1)} />;
  if (loading) return <div className="directory-loading"><Spinner />Loading investigations…</div>;
  if (!items.length) return <div className="directory-empty"><FolderOpen size={34} /><h2>No investigations yet</h2><p>Add an alert and evidence to start your first investigation.</p><Link to="/incidents/new" className="button outline">Add Evidence <ArrowRight size={16} /></Link>{offset > 0 && <button className="text-button" onClick={() => setOffset(0)}>Return to first page</button>}</div>;
  return <><div className="incident-list">{items.map(item => {
    const pending = item.latest_run_status === 'QUEUED' || item.latest_run_status === 'RUNNING';
    const label = pending ? 'In progress' : item.latest_run_status === 'COMPLETED' ? 'Review needed' : item.latest_run_status === 'FAILED' ? 'Run failed' : 'Not started';
    return <Link className="incident-list-item" key={item.id} to={`/incidents/${item.id}${item.latest_run_id ? `?run=${item.latest_run_id}` : '?view=evidence'}`}><span className="incident-list-icon"><FileSearch size={21} /></span><div className="incident-list-content"><h3>{item.display_title || item.title}</h3><p>{item.description}</p><small>{date(item.created_at)}<span>Case {item.id.slice(0, 8)}</span>{item.provider === 'fake' && <span className="directory-demo">Test provider</span>}</small></div><span className={`badge ${pending ? 'blue' : item.latest_run_status === 'FAILED' ? 'red' : item.latest_run_status === 'COMPLETED' ? 'amber' : 'neutral'}`}>{label}</span><ArrowRight size={17} className="incident-open-arrow" /></Link>;
  })}</div>{!compact && <div className="directory-pagination"><button className="button secondary small-button" disabled={offset === 0} onClick={() => setOffset(Math.max(0, offset - limit))}>Previous</button><span>Page {Math.floor(offset / limit) + 1}</span><button className="button secondary small-button" disabled={next === null} onClick={() => { if (next !== null) setOffset(next); }}>Next</button></div>}</>;
}
