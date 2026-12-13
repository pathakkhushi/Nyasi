import React, { useEffect, useMemo, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const API = import.meta.env.VITE_API || 'http://localhost:8000/api/v1';
type User = { id: number; email: string; role: string; org_id: number };
type Row = Record<string, any>;

function App() {
  const [token, setToken] = useState(localStorage.token || '');
  const [user, setUser] = useState<User | null>(null);
  const [page, setPage] = useState('Dashboard');
  const [data, setData] = useState<any>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const [authMode, setAuthMode] = useState<'login' | 'signup'>('login');
  const [form, setForm] = useState({ org_name: '', email: '', password: '' });
  const [assessment, setAssessment] = useState<any>(null);
  const [tab, setTab] = useState('');
  const [members, setMembers] = useState<Row[]>([]);
  const [orgName, setOrgName] = useState('');

  const notify = (s: string) => { setMsg(s); window.setTimeout(() => setMsg(''), 3000); };
  const call = async (path: string, options: RequestInit = {}) => {
    const response = await fetch(API + path, { ...options, headers: { ...(options.body instanceof FormData ? {} : { 'Content-Type': 'application/json' }), ...(token ? { Authorization: `Bearer ${token}` } : {}), ...options.headers } });
    const json = response.status === 204 ? null : await response.json();
    if (!response.ok) throw Error(json?.detail || json?.message || 'Request failed');
    return json;
  };
  useEffect(() => { if (token) call('/me').then(setUser).catch(() => { localStorage.removeItem('token'); setToken(''); setUser(null); }); }, [token]);
  useEffect(() => { if (user && ['Administrator', 'DPO'].includes(user.role)) call('/users').then(setMembers).catch(() => {}); }, [user, token]);
  const load = async () => {
    if (!token || !user) return;
    const paths: Record<string, string> = { Dashboard: '/dashboard', Controls: '/controls', Assessments: '/assessments', Review: '/assessments', 'Gaps and Tasks': '/tasks', RoPA: '/ropa', Risks: '/risks', Requests: '/requests', Breaches: '/breaches', Evidence: '/evidence', Reports: '/assessments', 'Audit Log': '/audit', Admin: '/users' };
    setBusy(true);
    try {
      setData(await call(paths[page] || '/dashboard'));
      if (page === 'Admin') { const org = await call('/organization'); setOrgName(org.name); }
    } catch (e: any) { notify(e.message); }
    finally { setBusy(false); }
  };
  useEffect(() => { load(); }, [page, token, user]);
  const auth = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const response = await fetch(API + (authMode === 'signup' ? '/auth/signup' : '/auth/login'), { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(form) });
      const result = await response.json(); if (!response.ok) throw Error(result.detail || 'Could not sign in');
      localStorage.token = result.access_token; setToken(result.access_token); setUser(result.user);
    } catch (e: any) { notify(e.message); }
  };
  const saveAnswer = async (answer: Row) => {
    try { await call(`/assessments/${assessment.id}/answers/${answer.control_id}`, { method: 'PUT', body: JSON.stringify({ maturity: answer.maturity, note: answer.note, na: answer.na }) }); setAssessment(await call(`/assessments/${assessment.id}`)); notify('Answer saved'); }
    catch (e: any) { notify(e.message); }
  };
  const createAssessment = async () => {
    try { const created = await call('/assessments', { method: 'POST', body: JSON.stringify({ title: `Readiness review · ${new Date().toLocaleDateString()}` }) }); setAssessment(await call(`/assessments/${created.id}`)); setPage('Assessments'); }
    catch (e: any) { notify(e.message); }
  };
  const download = async (path: string, filename: string) => {
    try { const res = await fetch(API + path, { headers: { Authorization: `Bearer ${token}` } }); if (!res.ok) { const j = await res.json(); throw Error(j.detail || 'Download failed'); } const url = URL.createObjectURL(await res.blob()); const a = document.createElement('a'); a.href = url; a.download = filename; a.click(); URL.revokeObjectURL(url); }
    catch (e: any) { notify(e.message); }
  };
  const logout = () => { localStorage.removeItem('token'); setToken(''); setUser(null); setAssessment(null); };
  const menu = ['Dashboard', 'Controls', 'Assessments', 'Review', 'Gaps and Tasks', 'RoPA', 'Risks', 'Requests', 'Breaches', 'Evidence', 'Reports', 'Audit Log', 'Admin'];
  const allowed = menu.filter(x => x !== 'Admin' || user?.role === 'Administrator').filter(x => x !== 'Review' || ['Administrator', 'DPO', 'Auditor'].includes(user?.role || '')).filter(x => !['RoPA', 'Risks', 'Requests', 'Breaches'].includes(x) || ['Administrator', 'DPO', 'Auditor'].includes(user?.role || '')).filter(x => x !== 'Audit Log' || ['Administrator', 'DPO', 'Auditor'].includes(user?.role || ''));
  const domains = data?.domains || {};

  if (!token || !user) return <main className="auth"><Brand/><section className="authcard"><p className="eyebrow">ORGANISATIONAL PRIVACY GOVERNANCE</p><h1>{authMode === 'login' ? 'Welcome back' : 'Create your workspace'}</h1><p className="muted">Assess, assign, and track your privacy readiness.</p><form onSubmit={auth}>{authMode === 'signup' && <label>Organisation name<input required minLength={2} value={form.org_name} onChange={e => setForm({ ...form, org_name: e.target.value })}/></label>}<label>Work email<input type="email" required value={form.email} onChange={e => setForm({ ...form, email: e.target.value })}/></label><label>Password<input type="password" minLength={10} required value={form.password} onChange={e => setForm({ ...form, password: e.target.value })}/></label><button className="primary">{authMode === 'login' ? 'Sign in' : 'Create organisation'}</button></form><button className="link" onClick={() => setAuthMode(authMode === 'login' ? 'signup' : 'login')}>{authMode === 'login' ? 'New to Nyasi? Create an organisation' : 'Already registered? Sign in'}</button><p className="tiny">No email verification is configured. Use a unique, secure password.</p></section>{msg && <div className="toast">{msg}</div>}</main>;

  const openAssessment = async (id: number) => { try { setAssessment(await call(`/assessments/${id}`)); } catch (e: any) { notify(e.message); } };
  const decide = async (id: number, decision: 'approve' | 'return') => { try { await call(`/assessments/${id}/review?decision=${decision}`, { method: 'POST' }); notify(decision === 'approve' ? 'Assessment approved' : 'Assessment returned'); setAssessment(null); load(); } catch (e: any) { notify(e.message); } };
  const ratings = ['Not implemented', 'Ad hoc', 'Defined', 'Implemented', 'Monitored'];
  const domainsInAssessment = assessment ? [...new Set(assessment.answers.map((a: Row) => a.domain))] as string[] : [];
  if (assessment && !tab && domainsInAssessment.length) setTab(domainsInAssessment[0]);

  const assessmentView = () => {
    if (!assessment) return <><Header title={page} subtitle={page === 'Review' ? 'Review submitted assessments and record a decision.' : 'Draft, resume, and submit your readiness assessment.'} action={['Administrator', 'DPO'].includes(user.role) ? <button className="primary" onClick={createAssessment}>＋ New assessment</button> : null}/><div className="panel"><Table rows={data || []} cols={['title', 'status', 'score', 'created_at']} action={(row: Row) => openAssessment(row.id)}/></div></>;
    const isReview = assessment.status === 'Submitted' && ['Administrator', 'DPO'].includes(user.role);
    const editable = ['Draft', 'Returned'].includes(assessment.status) && ['Administrator', 'DPO', 'Control Owner'].includes(user.role);
    const progress = assessment.answers.filter((a: Row) => a.na || a.maturity !== null).length;
    return <><Header title={assessment.title} subtitle={`Assessment · ${assessment.status}`} action={isReview ? <><button className="subtle" onClick={() => decide(assessment.id, 'return')}>Return for changes</button> <button className="primary" onClick={() => decide(assessment.id, 'approve')}>Approve assessment</button></> : editable && ['Administrator', 'DPO'].includes(user.role) ? <button className="primary" onClick={async () => { try { const r = await call(`/assessments/${assessment.id}/submit`, { method: 'POST' }); setAssessment({ ...assessment, status: r.status, snapshot: r.snapshot, score: r.snapshot.overall }); notify('Assessment submitted for review'); } catch (e: any) { notify(e.message); } }}>Submit for review</button> : null}/>{editable && <div className="progress"><i style={{ width: `${progress / Math.max(assessment.answers.length, 1) * 100}%` }}/></div>}<div className="tabs">{domainsInAssessment.map(d => <button key={d} className={tab === d ? 'active' : ''} onClick={() => setTab(d)}>{d}</button>)}</div>{assessment.answers.filter((a: Row) => a.domain === tab).map((a: Row) => <article className="panel control" key={a.control_id}><div className="split"><div><small className="code">{a.code}</small><h3>{a.title}</h3><p className="muted">{a.guidance}</p></div><span className="chip">Weight {a.weight}</span></div>{editable && <><div className="ratings">{ratings.map((label, i) => <button key={label} className={a.maturity === i ? 'selected' : ''} onClick={() => saveAnswer({ ...a, maturity: i, na: false })}><b>{i}</b>{label}</button>)}</div><div className="answer"><input placeholder="Notes and evidence references" value={a.note || ''} onChange={e => setAssessment({ ...assessment, answers: assessment.answers.map((q: Row) => q.control_id === a.control_id ? { ...q, note: e.target.value } : q) })}/><button className="subtle" onClick={() => saveAnswer(a)}>Save</button><label className="na"><input type="checkbox" checked={a.na} onChange={e => saveAnswer({ ...a, na: e.target.checked, maturity: null })}/> Not applicable</label></div>{user.role !== 'Control Owner' && <label className="na">Assign owner <select value={a.owner_id || ''} onChange={e => assignOwner(a, e.target.value ? Number(e.target.value) : null)}><option value="">Unassigned</option>{members.filter(m => m.role === 'Control Owner' && m.active).map(m => <option key={m.id} value={m.id}>{m.email}</option>)}</select></label>}</>}{assessment.snapshot && <p className="muted">Score snapshot: {assessment.snapshot.overall}% · maturity {a.maturity ?? 'N/A'}/4</p>}</article>)}</>;
  };
  const assignOwner = async (answer: Row, owner_id: number | null) => { try { await call(`/assessments/${assessment.id}/answers/${answer.control_id}`, { method: 'PUT', body: JSON.stringify({ maturity: answer.maturity, note: answer.note, na: answer.na, owner_id }) }); setAssessment(await call(`/assessments/${assessment.id}`)); notify('Control assignment saved'); } catch (e: any) { notify(e.message); } };

  const dashboard = () => { const score = data?.overall || 0; const gaps = (data?.gaps || []).filter((x: Row) => x.maturity <= 2); return <><Header title="Privacy readiness, in focus." subtitle="A clear view of your controls, gaps, and next steps." action={['Administrator', 'DPO'].includes(user.role) ? <button className="primary" onClick={createAssessment}>＋ New assessment</button> : null}/><div className="grid metrics"><article className="panel scorepanel"><div><p className="eyebrow">OVERALL READINESS</p><div className="ring" style={{ '--pct': `${score * 3.6}deg` } as React.CSSProperties}><div><strong>{score.toFixed(0)}<small>%</small></strong><small>readiness</small></div></div></div><div className="scorefoot"><span className="chip">{score < 40 ? 'Critical' : score < 60 ? 'Developing' : score < 80 ? 'Established' : 'Mature'}</span><span>Project indicator · v1</span></div></article><article className="panel"><p className="eyebrow">DOMAIN SCORES</p>{Object.entries(domains).length ? <DomainBars domains={domains}/> : <Empty text="Submit an assessment to see domain scores."/>}</article><article className="panel stat"><p className="eyebrow">OPEN GAPS</p><strong>{gaps.length}</strong><span>Controls at maturity 0–2</span></article><article className="panel stat"><p className="eyebrow">REMEDIATION TASKS</p><strong>{data?.tasks?.open || 0}</strong><span>{data?.tasks?.done || 0} completed</span></article></div><div className="panel"><div className="panelhead"><div><p className="eyebrow">ASSESSMENT HISTORY</p><h2>Recent reviews</h2></div></div>{data?.assessments?.length ? <><ScoreTrend rows={data.assessments}/><Table rows={data.assessments} cols={['title', 'status', 'score', 'date']} action={(r: Row) => openAssessment(r.id)}/></> : <Empty text="Your assessment history will appear here."/>}</div>{gaps.length > 0 && <div className="panel"><p className="eyebrow">SUGGESTED ACTIONS</p>{gaps.slice(0, 5).map((g: Row) => <p key={g.id} className="suggest">{g.id} · {g.domain}: {g.guidance || 'Revisit the control guidance, identify the responsible owner, and record operating evidence.'} <small>Suggestion, needs human review</small></p>)}</div>}</>; };

  const recordsPage = () => {
    const rows: Row[] = data || [];
    const config: Record<string, [string, string[]]> = { 'Gaps and Tasks': ['/tasks', ['id', 'title', 'priority', 'status', 'due_date']], RoPA: ['/ropa', ['activity', 'purpose', 'personal_data_categories', 'retention_period']], Risks: ['/risks', ['description', 'likelihood', 'impact', 'rating', 'status']], Requests: ['/requests', ['type', 'received_date', 'status', 'resolution']], Breaches: ['/breaches', ['facts', 'severity', 'containment_actions', 'review_notes']] };
    const [path, cols] = config[page];
    const recordKind = page === 'Gaps and Tasks' ? 'task' : page === 'RoPA' ? 'ropa' : page === 'Risks' ? 'risk' : page === 'Requests' ? 'request' : 'breach';
    const add = async () => {
      const name = prompt(page === 'Gaps and Tasks' ? 'Task title' : page === 'RoPA' ? 'Processing activity' : page === 'Risks' ? 'Risk description' : page === 'Requests' ? 'Request type (access, correction, erasure, grievance, nomination)' : 'Incident facts'); if (!name) return;
      const kind = recordKind;
      let owner_id: number | null = null;
      if (kind === 'task') { const ownerEmail = prompt(`Owner email (optional): ${members.filter(m => m.role === 'Control Owner' && m.active).map(m => m.email).join(', ')}`); owner_id = members.find(m => m.email === ownerEmail && m.role === 'Control Owner')?.id || null; }
      const record: Row = kind === 'task' ? { title: name, status: 'Open', priority: 'Medium', owner_id, comments: '' } : kind === 'ropa' ? { activity: name, purpose: '', personal_data_categories: '', data_principal_categories: '', retention_period: '', processor_details: '', cross_border_transfer: '' } : kind === 'risk' ? { description: name, likelihood: 3, impact: 3, rating: 9, treatment_action: '', status: 'Open' } : kind === 'request' ? { type: name.toLowerCase(), received_date: new Date().toISOString().slice(0, 10), status: 'Open', correspondence_notes: '', resolution: '' } : { facts: name, severity: 'Unassessed', timeline: [], containment_actions: '', review_notes: '', draft_notification: '' };
      try { await call(path, { method: 'POST', body: JSON.stringify({ kind, data: record }) }); load(); } catch (e: any) { notify(e.message); }
    };
    const update = async (row: Row, status: string) => { const { id, ...record } = row; try { await call(`/records/${id}`, { method: 'PUT', body: JSON.stringify({ kind: 'task', data: { ...record, status } }) }); load(); notify('Task updated'); } catch (e: any) { notify(e.message); } };
    const remove = async (row: Row) => { if (!confirm('Delete this record?')) return; try { await call(`/records/${row.id}`, { method: 'DELETE' }); load(); notify('Record deleted'); } catch (e: any) { notify(e.message); } };
    const edit = async (row: Row) => {
      const updated: Row = { ...row }; delete updated.id;
      for (const key of Object.keys(updated)) {
        const current = updated[key]; const raw = prompt(`Edit ${key}${Array.isArray(current) ? ' (JSON)' : ''}`, current == null ? '' : typeof current === 'object' ? JSON.stringify(current) : String(current));
        if (raw === null) return;
        try { updated[key] = Array.isArray(current) ? JSON.parse(raw) : typeof current === 'number' ? Number(raw) : raw === '' && current == null ? null : raw; }
        catch { notify(`Invalid value for ${key}`); return; }
      }
      try { await call(`/records/${row.id}`, { method: 'PUT', body: JSON.stringify({ kind: recordKind, data: updated }) }); load(); notify('Record updated'); } catch (e: any) { notify(e.message); }
    };
    return <><Header title={page} subtitle={page === 'Requests' ? 'Verify applicable timelines with legal counsel.' : page === 'Breaches' ? 'Notification obligations are decided by a human.' : 'Organisation-scoped records and activity.'} action={['Administrator', 'DPO'].includes(user.role) ? <button className="primary" onClick={add}>＋ Add record</button> : null}/><div className="panel">{rows.length ? <><Table rows={rows} cols={cols}/>{rows.map(r => <div className="panelhead" key={r.id}><span className="muted">{r.title || r.activity || r.description || r.facts || r.type} · #{r.id}</span>{page === 'Gaps and Tasks' && r.status !== 'Done' && <button className="subtle" onClick={() => update(r, r.status === 'Open' ? 'In Progress' : 'Done')}>{r.status === 'Open' ? 'Start task' : 'Mark done'}</button>}{['Administrator', 'DPO'].includes(user.role) && <><button className="subtle" onClick={() => edit(r)}>Edit</button><button className="subtle" onClick={() => remove(r)}>Delete</button></>}</div>)}</> : <Empty text={`No ${page.toLowerCase()} yet. Add a record to get started.`}/>}</div></>;
  };
  const controlsPage = () => <><Header title="Controls" subtitle="Sample dataset, requires review against official legal texts."/><div className="panel"><Table rows={data || []} cols={['code', 'domain', 'title', 'weight', 'active']} action={user.role === 'Administrator' ? async r => { const active = !r.active; const value = prompt('Control weight (0.1–100)', String(r.weight)); if (value === null) return; try { await call(`/controls/${r.id}?active=${active}&weight=${Number(value)}`, { method: 'PUT' }); load(); } catch (e: any) { notify(e.message); } } : undefined}/><p className="tiny">Administrator: select a control row to toggle it and configure its weight.</p></div></>;
  const usersPage = () => <><Header title="Administration" subtitle="Organisation profile and team access."/><div className="panel"><p className="eyebrow">ORGANISATION</p><div className="answer"><input value={orgName} onChange={e => setOrgName(e.target.value)}/><button className="subtle" onClick={async () => { try { await call('/organization', { method: 'PUT', body: JSON.stringify({ name: orgName }) }); notify('Organisation updated'); } catch (e: any) { notify(e.message); } }}>Save profile</button></div></div><div className="panel"><div className="panelhead"><p className="eyebrow">TEAM MEMBERS</p><button className="primary" onClick={async () => { const email = prompt('Work email'); if (!email) return; const password = prompt('Temporary password (10+ characters)') || ''; const role = prompt('Role: DPO, Control Owner, or Auditor') || 'DPO'; try { await call('/users', { method: 'POST', body: JSON.stringify({ email, password, role }) }); load(); } catch (e: any) { notify(e.message); } }}>＋ Add user</button></div>{data && <Table rows={data} cols={['email', 'role', 'active']} action={async r => { if (!confirm(`Deactivate ${r.email}?`)) return; try { await call(`/users/${r.id}?active=false`, { method: 'PUT' }); load(); } catch (e: any) { notify(e.message); } }}/>}</div></>;
  const evidencePage = () => <><Header title="Evidence" subtitle="Protected local storage · SHA-256 checked on download."/><div className="panel"><label className="upload">Upload evidence (PDF, PNG/JPG, TXT, DOCX, XLSX)<input type="file" onChange={async e => { const file = e.target.files?.[0]; if (!file) return; const body = new FormData(); body.append('file', file); const taskId = prompt('Task ID to attach this evidence to (optional)'); if (taskId) body.append('task_id', taskId); try { await call('/evidence', { method: 'POST', body }); notify('Evidence uploaded'); load(); } catch (x: any) { notify(x.message); } }}/></label>{data?.length ? <div className="overflow"><table><thead><tr><th>Name</th><th>Task ID</th><th>SHA-256</th><th>Size</th><th/></tr></thead><tbody>{data.map((r: Row) => <tr key={r.id}><td>{r.name}</td><td>{r.task_id ?? '—'}</td><td>{r.sha256}</td><td>{r.size}</td><td><button className="subtle" onClick={() => download(`/evidence/${r.id}`, r.name)}>Download</button></td></tr>)}</tbody></table></div> : <Empty text="Evidence uploads will appear here."/>}</div></>;
  const reportsPage = () => { const approved = (data || []).filter((a: Row) => a.status === 'Approved'); return <><Header title="Reports" subtitle="Download approved assessment snapshots as PDF."/><div className="panel">{approved.length ? <Table rows={approved} cols={['title', 'status', 'score', 'created_at']} action={r => download(`/reports/${r.id}.pdf`, `nyasi-report-${r.id}.pdf`)}/> : <Empty text="Approve an assessment to make its report available."/>}<p className="tiny">Decision-support tool only. Not a legal certification or legal advice.</p></div></>; };
  const auditPage = () => <><Header title="Audit log" subtitle="Append-only activity recorded by the backend."/><div className="panel">{data?.length ? <Table rows={data} cols={['action', 'detail', 'user_id', 'created_at']}/> : <Empty text="No audit events yet."/>}</div></>;
  const view = () => page === 'Dashboard' ? dashboard() : page === 'Assessments' || page === 'Review' ? assessmentView() : page === 'Controls' ? controlsPage() : page === 'Admin' ? usersPage() : page === 'Evidence' ? evidencePage() : page === 'Reports' ? reportsPage() : page === 'Audit Log' ? auditPage() : recordsPage();
  const icons = ['◈', '▦', '◷', '✓', '⌁', '▤', '◇', '◎', '◉', '⊙', '▧', '≡', '⚙'];
  return <div className="app"><aside className="sidebar"><Brand/><div className="org"><span className="avatar">{user.email[0].toUpperCase()}</span><div><b>{user.role}</b><small>{user.email}</small></div><button title="Sign out" onClick={logout}>↗</button></div><p className="eyebrow navtitle">WORKSPACE</p><nav>{allowed.map(n => <button key={n} className={page === n ? 'navactive' : ''} onClick={() => { setPage(n); setAssessment(null); setTab(''); }}><span>{icons[menu.indexOf(n)]}</span>{n}</button>)}</nav><div className="sidefoot">DECISION SUPPORT · V1<br/>DPDP ACT, 2023</div></aside><main className="content">{view()}{busy && <div className="skeleton"/>}</main>{msg && <div className="toast">{msg}</div>}</div>;
}
function Brand() { return <div className="brand"><span className="mark">N</span><div><b>NYASI</b><small>DPDP READINESS</small></div></div>; }
function Header({ title, subtitle, action }: { title: string; subtitle: string; action?: React.ReactNode }) { return <div className="welcome"><div><p className="eyebrow">WORKSPACE / READINESS</p><h1>{title}</h1><p className="muted">{subtitle}</p></div>{action}</div>; }
function Empty({ text }: { text: string }) { return <div className="empty">◌<p>{text}</p></div>; }
function DomainBars({ domains }: { domains: Record<string, { score: number }> }) { const items = Object.entries(domains); const width = 340, row = 27, height = items.length * row + 8; return <svg role="img" aria-label="Domain readiness scores" viewBox={`0 0 ${width} ${height}`} width="100%" height={Math.min(height, 190)}>{items.map(([name, value], i) => <g key={name} transform={`translate(0 ${i * row + 4})`}><text x="0" y="12" fill="#B7B4AE" fontSize="9">{name.length > 24 ? name.slice(0, 22) + '…' : name}</text><rect x="0" y="16" width="270" height="5" rx="3" fill="#726E6845"/><rect x="0" y="16" width={270 * Math.max(0, Math.min(100, value.score)) / 100} height="5" rx="3" fill="#B7B4AE"/><text x="280" y="21" fill="#B7B4AE" fontSize="9">{value.score}%</text></g>)}</svg>; }
function ScoreTrend({ rows }: { rows: Row[] }) { const values = rows.filter(x => x.score !== null && x.score !== undefined).slice(-8); if (values.length < 2) return null; const points = values.map((x, i) => `${12 + i * 48},${75 - (Math.max(0, Math.min(100, x.score)) * .58)}`).join(' '); return <svg role="img" aria-label="Assessment score trend" viewBox={`0 0 ${Math.max(96, values.length * 48 + 24)} 88`} width="100%" height="88"><line x1="10" y1="75" x2={values.length * 48 + 8} y2="75" stroke="#726E68" strokeWidth="1"/><polyline points={points} fill="none" stroke="#B7B4AE" strokeWidth="2"/>{values.map((x, i) => <g key={x.id}><circle cx={12 + i * 48} cy={75 - (Math.max(0, Math.min(100, x.score)) * .58)} r="3" fill="#B7B4AE"/><text x={7 + i * 48} y="87" fill="#726E68" fontSize="8">{x.score}%</text></g>)}</svg>; }
function Table({ rows, cols, action }: { rows: Row[]; cols: string[]; action?: (r: Row) => void }) { return <div className="overflow"><table><thead><tr>{cols.map(c => <th key={c}>{c.replace('_', ' ')}</th>)}{action && <th>Action</th>}</tr></thead><tbody>{rows.map((r, i) => <tr key={r.id || i}>{cols.map(c => <td key={c}>{c === 'status' ? <span className="chip">{String(r[c] ?? '—')}</span> : c === 'active' ? (r[c] ? 'Active' : 'Inactive') : typeof r[c] === 'number' && c === 'score' ? `${r[c]}%` : String(r[c] ?? '—')}</td>)}{action && <td><button className="subtle" onClick={() => action(r)}>Open / edit →</button></td>}</tr>)}</tbody></table></div>; }

createRoot(document.getElementById('root')!).render(<App/>);
