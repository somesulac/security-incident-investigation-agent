import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, ExternalLink, Headphones, Mail, Phone, X } from 'lucide-react';

type SupportContacts = { email: string; phone: string; portalUrl: string; placeholder: boolean };
const emptyContacts: SupportContacts = { email: '', phone: '', portalUrl: '', placeholder: false };

export function useSupportContacts() {
  const [contacts, setContacts] = useState<SupportContacts>(emptyContacts);
  useEffect(() => {
    let alive = true;
    async function load() {
      try {
        const response = await fetch(`${import.meta.env.BASE_URL}support.json`, { signal: AbortSignal.timeout(10000) });
        if (!response.ok) return;
        const value = await response.json();
        const email = typeof value.email === 'string' && /^[^\s@<>]+@[^\s@<>]+\.[^\s@<>]+$/.test(value.email.trim()) ? value.email.trim() : '';
        const phone = typeof value.phone === 'string' && /^\+?[\d ()-]{5,40}$/.test(value.phone.trim()) ? value.phone.trim() : '';
        let portalUrl = '';
        if (typeof value.portalUrl === 'string' && value.portalUrl.trim()) {
          const url = new URL(value.portalUrl);
          if (['https:', 'http:'].includes(url.protocol) && !url.username && !url.password) portalUrl = url.href;
        }
        if (alive) setContacts({ email, phone, portalUrl, placeholder: value.placeholder === true });
      } catch { /* Unconfigured contacts stay explicitly unavailable. */ }
    }
    void load();
    return () => { alive = false; };
  }, []);
  return contacts;
}

export function SupportPanel({ contacts, onOpen }: { contacts: SupportContacts; onOpen: () => void }) {
  const configured = contacts.email || contacts.phone || contacts.portalUrl;
  return <section className="sidebar-support" aria-label="Contact and support">
    <div className="sidebar-copy support-card-heading"><Headphones size={18} /><h2>Contact &amp; Support</h2></div>
    <div className="sidebar-copy support-card-content"><p>Need help with an investigation?</p>
      {contacts.email && (contacts.placeholder ? <div className="support-contact"><Mail size={14} /><span>{contacts.email}</span></div> : <a href={`mailto:${contacts.email}`} className="support-contact"><Mail size={14} /><span>{contacts.email}</span></a>)}
      {contacts.phone && (contacts.placeholder ? <div className="support-contact"><Phone size={14} /><span>{contacts.phone}</span></div> : <a href={`tel:${contacts.phone.replace(/[ ()-]/g, '')}`} className="support-contact"><Phone size={14} /><span>{contacts.phone}</span></a>)}
      {contacts.portalUrl && (contacts.placeholder ? <div className="support-contact"><ExternalLink size={14} /><span>{new URL(contacts.portalUrl).hostname}</span></div> : <a href={contacts.portalUrl} target="_blank" rel="noopener noreferrer" className="support-contact"><ExternalLink size={14} /><span>Support portal</span></a>)}
      {!configured && <small className="support-pending">Support contact details not configured.</small>}
    </div>
    <button id="support-launcher" className="support-launcher" title="Contact & Support" aria-label="Contact & Support" aria-haspopup="dialog" onClick={onOpen}><Headphones className="support-rail-icon" size={20} /><span className="sidebar-copy">Quick help &amp; contacts</span><ArrowRight className="sidebar-copy" size={15} /></button>
  </section>;
}

export function SupportDialog({ contacts, onClose }: { contacts: SupportContacts; onClose: () => void }) {
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => { dialog.current?.showModal(); }, []);
  return <dialog ref={dialog} className="support-dialog" aria-labelledby="support-dialog-title" onCancel={event => { event.preventDefault(); onClose(); }} onClick={event => { if (event.target === event.currentTarget) { const rect = event.currentTarget.getBoundingClientRect(); if (event.clientX < rect.left || event.clientX > rect.right || event.clientY < rect.top || event.clientY > rect.bottom) onClose(); } }}>
    <header className="support-dialog-header"><div><span className="home-eyebrow">KPMG SOC</span><h2 id="support-dialog-title">Contact &amp; Support</h2><p>Help with your investigation, evidence and SIIA.</p></div><button className="icon-button" aria-label="Close support" onClick={onClose}><X size={20} /></button></header>
    <section className="support-contact-list" aria-label="Support contacts">
      <div><Mail size={18} /><span><strong>Email support</strong>{contacts.email ? contacts.placeholder ? <span>{contacts.email}</span> : <a href={`mailto:${contacts.email}`}>{contacts.email}</a> : <small>Not configured</small>}</span></div>
      <div><Phone size={18} /><span><strong>Phone support</strong>{contacts.phone ? contacts.placeholder ? <span>{contacts.phone}</span> : <a href={`tel:${contacts.phone.replace(/[ ()-]/g, '')}`}>{contacts.phone}</a> : <small>Not configured</small>}</span></div>
      <div><ExternalLink size={18} /><span><strong>Helpdesk</strong>{contacts.portalUrl ? contacts.placeholder ? <span>{new URL(contacts.portalUrl).hostname}</span> : <a href={contacts.portalUrl} target="_blank" rel="noopener noreferrer">Open support portal <ExternalLink size={12} /></a> : <small>Not configured</small>}</span></div>
    </section>
    <section className="support-guide"><h3>Getting started</h3><ol><li><strong>Add evidence.</strong> Describe the concern, attach your logs and select Investigate.</li><li><strong>Review findings.</strong> Read What we found and open citations to inspect the original records.</li><li><strong>Resolve missing context.</strong> Save relevant answers or add evidence, then rerun. Ask SIIA follow-up questions.</li></ol></section>
    <section className="support-faq" aria-label="Troubleshooting"><h3>Common questions</h3><details><summary>Why is this a test-provider result?</summary><p>The run used the test provider. Ask your administrator to enable OpenAI, then rerun the investigation to generate AI analysis.</p></details><details><summary>Why is SIIA paused?</summary><p>Your administrator can resume chat and alert refinement. Investigations and saved analysis remain available while SIIA is paused.</p></details><details><summary>What should I include when requesting help?</summary><p>Include the case ID, the error message, when it happened and the steps that produced the issue.</p></details></section>
    <footer className="support-dialog-actions"><Link to="/incidents/new" onClick={onClose} className="button outline">Add Evidence <ArrowRight size={15} /></Link><Link to="/investigations" onClick={onClose} className="button secondary">Review Investigation</Link></footer>
  </dialog>;
}
