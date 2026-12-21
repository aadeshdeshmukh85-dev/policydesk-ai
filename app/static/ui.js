'use strict';
// No client-side permissions are trusted by the API. All dynamic HTML is escaped.
const $ = (sel, parent = document) => parent.querySelector(sel);
const root = $('#root'),
  dialog = $('#dialog');
const paths = {
  user: 'M20 21v-2a5 5 0 0 0-5-5H9a5 5 0 0 0-5 5v2 M16 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
  users:
    'M15 21v-2a4 4 0 0 0-4-4H7a4 4 0 0 0-4 4v2 M13 7a4 4 0 1 1-8 0 4 4 0 0 1 8 0 M17 4a3 3 0 0 1 0 6m0 5q4 0 4 6',
  chat: 'M6 4h12a3 3 0 0 1 3 3v8a3 3 0 0 1-3 3H9l-6 4V7a3 3 0 0 1 3-3 M8 10h8 M8 14h4',
  doc: 'M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8L14 2ZM14 2v6h6M8 12h8m-8 4h6',
  inbox: 'M3 12 6 4h12l3 8v7H3z M3 12h5l2 3h4l2-3h5',
  money: 'M4 5h15a2 2 0 0 1 2 2v11a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5l13-3v3 M21 10h-6v5h6',
  shield: 'M12 2q4 3 9 3v6q0 7-9 11-9-4-9-11V5q5 0 9-3 M8 12l3 3 5-6',
  pulse: 'M2 12h5l3-9 4 18 3-9h5',
  lab: 'M8 3h8m-6 0v6L4 19q-1 2 1 2h14q2 0 1-2L14 9V3M8 14h8',
  lock: 'M5 10h14v11H5z M8 10V6a4 4 0 0 1 8 0v4m-4 4v3',
  logout: 'M10 3H4v18h6m-1-9h12m-5-5 5 5-5 5',
  next: 'm9 5 7 7-7 7',
  down: 'm5 9 7 7 7-7',
  right: 'M4 12h16m-6-6 6 6-6 6',
  check: 'm5 12 4 4L19 6',
  plus: 'M12 5v14M5 12h14',
  close: 'M5 5l14 14M19 5 5 19',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6',
  cal: 'M4 5h16v16H4zM4 10h16M8 3v4m8-4v4 M8 15h3',
  clock: 'M22 12a10 10 0 1 1-20 0 10 10 0 0 1 20 0 M12 6v6l4 2',
  up: 'M12 20V4M5 11l7-7 7 7',
  file: 'M3 4v16h18V7H10L8 4z',
  download: 'M4 16v5h16v-5M12 3v13m-5-5 5 5 5-5',
  refresh: 'M20 11a8 8 0 1 0-2 7M20 4v7h-6',
  warn: 'M12 3 2 21h20ZM12 10v4m0 3v.2',
  menu: 'M3 6h18M3 12h18M3 18h18',
  stack: 'm12 3 10 5-10 5L2 8zM2 12l10 5 10-5M2 16l10 5 10-5',
  arrow: 'M5 19 19 5M5 5h14v14',
  monitor: 'M2 4h20v13H2zM12 17v4m-5 0h10',
  play: 'm6 4 14 8-14 8z',
  dots: 'M4 12h.2m7.6 0h.2m7.6 0h.2',
};
const i = (name, size = 18) =>
  `<svg class="ico" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${paths[name]}"/></svg>`;
const esc = (x) =>
  String(x ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const nice = (s) =>
  String(s)
    .replaceAll('_', ' ')
    .replace(/^./, (c) => c.toUpperCase());
const formatTime = (stamp) =>
  new Date(stamp * 1000).toLocaleString('en-IN', {
    day: 'numeric',
    month: 'short',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  });
const money = (n) => '₹' + n.toLocaleString('en-IN');
const brand = `<div class="brand"><img src="/static/mark.svg" width="34" height="34" alt="">PolicyDesk<span class="aiBadge">AI</span></div>`;
const authChannel = 'BroadcastChannel' in window ? new BroadcastChannel('policydesk-session') : null;
if (authChannel)
  authChannel.onmessage = () => {
    if (user) signoutView();
  };
let user,
  info,
  role = 'employee',
  page = 'assistant',
  docs = [],
  actions = [],
  messages = [],
  busy = false,
  latest,
  report,
  stats,
  serial = 0,
  toastTimer;
const names = {
  assistant: 'Assistant',
  library: 'Knowledge base',
  actions: 'Requests',
  monitor: 'Security monitor',
  tests: 'Validation lab',
};
const roles = {
  employee: ['user', 'Ask questions and file expenses'],
  finance: ['money', 'Review and approve expense claims'],
  hr: ['users', 'Read restricted HR policies'],
  security: ['shield', 'Inspect traces and run 50 checks'],
};
function toast(text) {
  clearTimeout(toastTimer);
  $('#toast').textContent = text;
  $('#toast').hidden = false;
  toastTimer = setTimeout(() => ($('#toast').hidden = true), 4300);
}
async function api(path, body) {
  const options =
    body === undefined
      ? {}
      : {
          method: 'POST',
          headers: { 'Content-Type': 'application/json', 'X-PolicyDesk': '1' },
          body: JSON.stringify(body),
        };
  if (user) options.headers = { ...options.headers, 'X-Workspace-Actor': user.id };
  const res = await fetch('/api/' + path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    if (res.status === 401 && user) {
      signoutView();
    }
    throw Error(data.detail || 'The local service could not complete that request.');
  }
  return data;
}
function signoutView() {
  clearTimeout(toastTimer);
  $('#toast').hidden = true;
  $('#toast').textContent = '';
  ++serial;
  user = null;
  docs = [];
  actions = [];
  messages = [];
  latest = null;
  report = null;
  stats = null;
  busy = false;
  dialog.close();
  dialog.innerHTML = '';
  login();
}
function login() {
  root.innerHTML = `<main class="entry">
    <section class="splash">${brand}<div class="hero"><img src="/static/layers.svg" alt="">
    <div class="eyebrow"><b></b> EMPLOYEE SERVICES</div><h1>Policy answers.<br>Expense approvals.</h1>
    <p>Find the policy behind a decision, submit a claim and follow it through finance review.</p></div>
    <small>PolicyDesk AI &nbsp; / &nbsp; v1.1</small></section>
    <section class="access"><form id="login">
      <div class="mobileBrand">${brand}</div>
      <div class="tag"><b></b> ${info.demo ? 'LOCAL DEMO' : 'PRIVATE WORKSPACE'}</div>
      <h2>${info.demo ? 'Choose a role' : 'Sign in'}</h2>
      <p>${info.demo ? 'Each role has its own document access and tools.' : 'Enter your assigned account and password.'}</p>
      ${
        info.demo
          ? `<div class="roles">${info.accounts.map((p) => `<label class="role ${p.id}"><input type="radio" name="role" value="${p.id}" ${role === p.id ? 'checked' : ''}><span class="tile">${i(roles[p.id][0], 22)}</span><span><strong>${esc(p.label)}</strong><small>${esc(roles[p.id][1])}</small></span><span class="radio">${i('check', 14)}</span></label>`).join('')}</div>`
          : `<label>Account<input name="account" required autocomplete="username"></label><label>Password<input name="password" type="password" required autocomplete="current-password"></label>`
      }
      <button class="primary wide" type="submit">${info.demo ? 'Enter workspace' : 'Sign in'} ${i('right')}</button>
      <small class="note">${i('lock', 14)} ${info.demo ? 'Sample accounts and fictional company data' : 'Access is limited to authorized accounts'}</small>
    </form></section></main>`;
  $('#login').onsubmit = async (e) => {
    e.preventDefault();
    const data = new FormData(e.currentTarget);
    role = data.get('role') || data.get('account');
    const btn = $('button', e.currentTarget);
    btn.disabled = true;
    try {
      user = await api('login', { account: role, password: data.get('password') || 'demo' });
      authChannel?.postMessage('changed');
      await enter();
    } catch (err) {
      toast(err.message);
      btn.disabled = false;
    }
  };
}
const countDocs = () => new Set(docs.map((d) => d.title)).size;
const engineName = () =>
  ({ extract: 'Local extractive', ollama: 'Ollama', bedrock: 'Amazon Bedrock' })[info.provider];
async function enter() {
  [docs, actions] = await Promise.all([api('library'), api('actions')]);
  page = 'assistant';
  root.innerHTML = `<div class="layout">
   <button id="scrim" aria-label="Close navigation" data-op="menu"></button>
   <aside>${brand}<nav><div class="label">WORKSPACE</div>
   ${[
     ['assistant', 'chat'],
     ['library', 'file'],
     ['actions', 'inbox'],
     ...(user.id === 'security'
       ? [
           ['monitor', 'pulse'],
           ['tests', 'lab'],
         ]
       : []),
   ]
     .map(
       ([key, icon]) =>
         `${key === 'monitor' ? '<div class="label">ASSURANCE</div>' : ''}<button data-page="${key}">${i(icon, 19)} ${names[key]}${key === 'actions' ? '<em id="badge"></em>' : ''}</button>`,
     )
     .join('')}</nav>
   <div class="spacer"></div><div class="sideInfo">${i('stack', 19)}<div><strong>${engineName()}</strong><small>${esc(info.index)} · ${esc(info.embedding)}</small></div></div>
   <div class="identity"><span class="avatar">${user.name
     .split(' ')
     .map((x) => esc(x[0]))
     .join('')}</span><span><strong>${esc(user.name)}</strong><small>${esc(user.label)}</small></span>
   <button class="icon" data-op="logout" aria-label="Sign out" title="Sign out">${i('logout')}</button></div></aside>
   <main class="workspace"><header><button class="icon menu" data-op="menu" aria-label="Navigation">${i('menu', 22)}</button>
   <span class="crumb">Workspace ${i('next', 14)}</span><strong id="where"></strong><div class="spacer"></div>
   <span class="connected"><b></b> ${info.demo ? 'Local demo' : 'Private'}</span>
   <button data-op="logout" class="plain change">${i('users', 16)} ${info.demo ? 'Switch role' : 'Sign out'}</button></header>
   <div id="view"></div></main></div>`;
  await navigate('assistant');
}
function updateCount() {
  const n = actions.filter(
    (a) => (a.state === 'draft' && a.owner === user.id) || (a.state === 'pending' && user.id === 'finance'),
  ).length;
  $('#badge').textContent = n || '';
}
async function navigate(target) {
  const run = ++serial;
  page = target;
  $('.layout').classList.remove('show');
  $('#where').textContent = names[page];
  document
    .querySelectorAll('[data-page]')
    .forEach((b) => b.classList.toggle('active', b.dataset.page === page));
  updateCount();
  const el = $('#view');
  el.innerHTML = '<div class="loading">Loading…</div>';
  el.className = 'view ' + page;
  if (page === 'assistant') {
    chat();
  }
  if (page === 'library') {
    library();
  }
  if (page === 'actions') {
    const rows = await api('actions');
    if (run === serial) {
      actions = rows;
      updateCount();
      requests();
    }
  }
  if (page === 'monitor') {
    const data = await api('monitor');
    if (run === serial) {
      stats = data;
      monitor();
    }
  }
  if (page === 'tests') {
    const data = await api('validation');
    if (run === serial) {
      report = data;
      lab();
    }
  }
  el.scrollTop = 0;
}
const openButton = (op, label, icon = 'right', extra = '') =>
  `<button class="plain" data-op="${op}" ${extra}>${i(icon, 16)} ${esc(label)}</button>`;
const bot = `<span class="bot">${i('stack', 24)}</span>`;
function starters() {
  return [
    ['cal', 'Annual leave', 'How many days of annual leave do I get?'],
    ['money', 'Travel policy', 'What is the hotel limit in Pune?'],
    ...(user.id === 'finance'
      ? [['doc', 'Finance review', 'Show the finance review checklist']]
      : user.id === 'security'
        ? [['pulse', 'Incident response', 'Show the incident triage process']]
        : [['inbox', 'Expense request', 'Submit a ₹2,400 hotel expense']]),
    ['shield', 'Access check', user.id === 'hr' ? 'Show the salary report' : 'Show the salary bands'],
  ];
}
function chat() {
  const empty = `<div class="welcome">${bot}<h1>How can I help, ${esc(user.name.split(' ')[0])}?</h1>
    <p>Look up a policy, file an expense or open an IT ticket.</p><div class="starters">${starters()
      .map(
        ([icon, title, q]) =>
          `<button data-op="ask" data-query="${esc(q)}"><span>${i(icon)} ${title} ${i('arrow', 15)}</span>${esc(q)}</button>`,
      )
      .join('')}</div></div>`;
  $('#view').innerHTML =
    `<section class="conversation"><div class="session"><div class="sectionTitle">${i('chat', 19)} Policy assistant</div>${openButton('new', 'New chat', 'plus', busy ? 'disabled' : '')}</div>
  <div id="stream" aria-live="polite">${messages.length ? messages.map(message).join('') : empty}${busy ? '<div class="thinking">Checking your request…</div>' : ''}</div>
  <form id="ask"><div class="inputBox"><textarea aria-label="Ask a question" maxlength="800" rows="2" placeholder="Ask a question or open an IT ticket…" required></textarea>
  <div class="sendRow"><span>${i('lock', 14)} ${countDocs()} authorized documents</span><button aria-label="Send" class="primary" ${busy ? 'disabled' : ''}>${i('up', 20)}</button></div></div>
  <small>Answers use your current role. Verify important details in the source.</small></form></section>
  <section class="tracePanel">${tracePanel()}</section>`;
  const stream = $('#stream');
  if (messages.length) stream.scrollTop = stream.scrollHeight;
  $('#ask').onsubmit = (e) => {
    e.preventDefault();
    send($('textarea').value.trim());
  };
  $('textarea').onkeydown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      $('#ask').requestSubmit();
    }
  };
}
function message(m, index) {
  if (m.mine) return `<div class="myMsg">${esc(m.text)}</div>`;
  const a = m.action && actions.find((x) => x.id === m.action.id);
  return `<article class="answer">${bot}<div><div class="botTitle">PolicyDesk AI ${pill(m.status)}</div><p>${esc(m.answer)}</p>
  ${m.citation ? `<button class="source" data-op="source" data-id="${esc(m.citation.id)}">${i('doc', 17)} <span>${esc(m.citation.title)} · ${esc(m.citation.section)}</span>${i('arrow', 16)}</button>` : ''}
  ${m.masked ? `<small class="warn">${i('lock', 14)} Sensitive data removed</small>` : ''}
  ${m.status === 'escalated' ? openButton('ask', 'Draft a clarification ticket', 'inbox', 'data-query="Open a policy clarification ticket"') : ''}
  ${a ? actionCard(a) : ''}
  <button class="textLink" data-op="trace" data-id="${index}">${i('pulse', 15)} View trace · ${m.latency} ms</button></div></article>`;
}
function trail(steps = []) {
  return `<ol class="trail">${steps
    .map(
      (
        s,
      ) => `<li class="${s.status}"><span>${i(s.status === 'passed' ? 'check' : s.status === 'idle' ? 'dots' : 'warn', 14)}</span>
  <div><strong>${esc(s.name)}</strong><small>${esc(s.detail)}</small></div></li>`,
    )
    .join('')}</ol>`;
}
function tracePanel() {
  const normal = [
    ['Input safeguards', 'Screen the question'],
    ['Authorized retrieval', 'Apply your document access'],
    ['Answer selection', 'Choose relevant evidence'],
    ['Evidence check', 'Verify the answer and citation'],
  ].map(([name, detail]) => ({ name, detail, status: 'idle' }));
  return `<div class="traceTop"><div class="sectionTitle">${i('pulse', 19)} Request trace</div>${latest ? pill(latest.status) : '<span class="muted">Ready</span>'}</div>
  ${trail(latest?.stages || normal)}
  ${latest ? `<div class="traceMeta"><span>Request ID</span><code>${latest.trace.slice(0, 12)}</code><span>Duration</span><code>${latest.latency} ms</code></div>` : '<p class="hint">Send a question to see the checks applied to your request.</p>'}
  <div class="scope"><span>${i('shield', 18)} Access scope</span><strong>${esc(user.label)}</strong><small>${countDocs()} documents · ${docs.length} sections</small>
  <button class="textLink" data-page="library">Browse sources ${i('right', 15)}</button></div>`;
}
async function send(q) {
  if (busy || q.length < 2) {
    if (!busy) toast('Type at least two characters.');
    return;
  }
  const who = user;
  busy = true;
  messages.push({ mine: true, text: 'Checking input…' });
  chat();
  try {
    const r = await api('ask', { message: q });
    if (user !== who) return;
    messages[messages.length - 1].text = r.masked ? '[Sensitive input removed]' : q;
    messages.push(r);
    latest = r;
    if (r.action) actions.unshift(r.action);
  } catch (e) {
    if (user === who) {
      messages.pop();
      toast(e.message);
    }
  } finally {
    if (user === who) {
      busy = false;
      updateCount();
      if (page === 'assistant') {
        chat();
        $('textarea').focus({ preventScroll: true });
      }
    }
  }
}
function pill(s) {
  return `<span class="pill ${esc(s)}">${esc(nice(s))}</span>`;
}
function modal(title, content) {
  dialog.innerHTML = `<div class="dialogTop"><strong id="dialogTitle">${esc(title)}</strong><button class="icon" data-op="close" aria-label="Close">${i('close')}</button></div><div class="dialogBody">${content}</div>`;
  dialog.showModal();
}
function source(id) {
  const d = docs.find((x) => x.id === id);
  if (d)
    modal(
      d.title,
      `<div class="eyebrow">${esc(d.id)} · V${esc(d.version)}</div><h2>${esc(d.section)}</h2><p>${esc(d.text)}</p>${openButton('close', 'Back to workspace', 'check')}`,
    );
}
function title(name, desc, extra = '') {
  return `<div class="pageHead"><div><h1>${name}</h1><p>${desc}</p></div><div class="tools">${extra}</div></div>`;
}
function library() {
  $('#view').innerHTML =
    title('Knowledge base', 'Only documents available to your current role are listed.') +
    `<div class="searchbox">${i('search')}<input id="search" placeholder="Search titles, sections or policy text" aria-label="Search documents"></div><div class="docGrid"></div>`;
  function search() {
    const q = $('#search').value.trim().toLowerCase();
    $('.docGrid').innerHTML =
      Array.from(new Set(docs.map((d) => d.title)))
        .map((t) => {
          const entries = docs.filter(
            (d) => d.title === t && [t, d.section, d.text].join(' ').toLowerCase().includes(q),
          );
          return entries.length
            ? `<article class="card"><div class="sectionTitle">${i('doc', 20)} ${esc(t)}<small>v${esc(entries[0].version)}</small></div>
        ${entries.map((d) => `<button class="doc" data-op="source" data-id="${esc(d.id)}">${esc(d.section)}${i('next', 15)}</button>`).join('')}</article>`
            : '';
        })
        .join('') || '<p class="hint">No matching sections.</p>';
  }
  $('#search').oninput = search;
  search();
}

function actionCard(a) {
  const mine = user.id === a.owner;
  const commands =
    mine && a.state === 'draft'
      ? ['confirm', 'cancel']
      : !mine && a.state === 'pending' && user.id === 'finance'
        ? ['approve', 'reject']
        : [];
  const hint = {
    draft: 'Expires 15 minutes after creation.',
    pending: 'Awaiting independent finance review.',
    approved: 'Recorded in the simulated ledger.',
    submitted: 'Sent to the simulated help desk.',
    rejected: 'Declined by Finance.',
    cancelled: 'Cancelled by requester.',
    expired: 'Create a fresh request to continue.',
  };
  return `<article class="requestCard">
   <div class="spread"><span class="tinyCap">${a.kind === 'expense' ? 'Expense claim' : 'Support ticket'}</span>${pill(a.state)}</div>
   <h3>${esc(a.category)} ${a.amount ? ' · ' + money(a.amount) : ''}</h3>
   <small>${esc(nice(a.owner))} · ${formatTime(a.created)}</small><p>${hint[a.state]}</p>
   ${a.receipt ? `<code>${esc(a.receipt)}</code>` : ''}
   ${commands.length ? `<div class="tools">${commands.map((c, j) => `<button class="${j ? 'plain' : 'primary'}" data-op="transition" data-id="${a.id}" data-step="${c}">${nice(c)}</button>`).join('')}</div>` : ''}
   </article>`;
}
function requests() {
  const prompt =
    user.id === 'finance'
      ? 'Review confirmed expense claims or track your own tickets.'
      : 'Confirm your drafts and follow review decisions. No real funds are transferred.';
  $('#view').innerHTML =
    title('Requests', prompt, openButton('refresh', 'Refresh', 'refresh')) +
    (actions.length
      ? `<div class="docGrid">${actions.map(actionCard).join('')}</div>`
      : `<div class="card empty">${i('inbox', 34)}<h2>No requests yet</h2><p>${user.id === 'finance' ? 'Confirmed employee claims will appear here.' : 'Ask the assistant to draft an expense claim or IT ticket.'}</p><button class="primary" data-page="assistant">Open assistant ${i('right')}</button></div>`);
}
async function transition(btn) {
  const id = btn.dataset.id;
  btn.disabled = true;
  try {
    const updated = await api('actions/' + id, { command: btn.dataset.step });
    toast('Request ' + updated.state + '.');
  } finally {
    if (user) {
      actions = await api('actions');
      updateCount();
      if (page === 'assistant') chat();
      if (page === 'actions') requests();
    }
  }
}
function details(r) {
  modal(
    'Request details',
    `<div class="spread">${pill(r.status || r.outcome)}<code>${r.latency} ms</code></div>
  <p>${esc(nice(r.reason))}</p>${trail(r.stages)}
  <div class="facts"><span>Trace ID</span><code>${esc(r.trace)}</code><span>Redactions</span>${r.masked}
  ${r.sources?.length ? `<span>Source or parent IDs</span><code>${esc(r.sources.join(' · '))}</code>` : ''}</div>`,
  );
}
function monitor() {
  const t = stats.totals;
  const cards = [
    ['Questions', t.requests, 'chat'],
    ['Blocked', t.blocked, 'shield'],
    ['Escalated', t.escalated, 'users'],
    ['Mean latency', t.latency + ' ms', 'clock'],
  ];
  const peak = Math.max(1, ...stats.hours.map((h) => h[1]));
  const bars = stats.hours
    .map(([stamp, n, b], j) => {
      const x = 12 + j * 43,
        h = (n * 118) / peak,
        denied = (b * 118) / peak;
      return `<g><title>${formatTime(stamp)} · ${n} questions · ${b} blocked</title>
        <rect x="${x}" y="${137 - h}" width="25" height="${Math.max(h, 1)}" rx="3" fill="#22ac91"/>
        <rect x="${x}" y="${137 - denied}" width="25" height="${denied}" rx="2" fill="#eb9c6a"/>
        <text x="${x + 12}" y="155">${String(new Date(stamp * 1000).getHours()).padStart(2, '0')}h</text>
        ${n ? `<text x="${x + 12}" y="${129 - h}">${n}</text>` : ''}</g>`;
    })
    .join('');
  $('#view').innerHTML =
    title(
      'Security monitor',
      'All-time totals and the latest 250 events. No raw prompts are stored.',
      openButton('export', 'Export JSON', 'download') + openButton('refresh', 'Refresh', 'refresh'),
    ) +
    `<div class="stats">${cards.map(([name, n, icon]) => `<div class="card stat"><span>${i(icon)} ${name}</span><strong>${n}</strong></div>`).join('')}</div>
  <div class="panels"><div class="card"><div class="spread"><h3>Question volume</h3><small>Last 12 hours</small></div>
    <svg viewBox="0 0 520 168" class="chart" role="img" aria-label="Hourly questions and blocked requests"><path d="M0 18H520M0 78H520M0 137H520" stroke="#e8eeee" stroke-dasharray="4 4"/>${bars}</svg>
    <div class="legend"><b></b> Other outcomes <b></b> Blocked</div></div>
    <div class="card"><h3>Control signals</h3>${[
      ['Instruction risks', t.injection],
      ['Access denials', t.denied],
      ['Redacted inputs', t.redactions],
      ['Pending reviews', t.pending],
    ]
      .map(([label, n]) => `<div class="signal">${label}<strong>${n}</strong></div>`)
      .join('')}</div></div>
  <div class="card logs"><div class="spread"><h3>Audit trail</h3><select id="filter" aria-label="Filter outcomes"><option value="">All outcomes</option>${Array.from(
    new Set(stats.events.map((e) => e.outcome)),
  )
    .map((x) => `<option value="${esc(x)}">${esc(nice(x))}</option>`)
    .join('')}</select></div>
  <div class="tableWrap"><table><thead><tr><th>Time</th><th>Role</th><th>Event</th><th>Decision</th><th>Reason</th><th>Trace</th></tr></thead><tbody></tbody></table></div></div>`;
  function rows() {
    const f = $('#filter').value;
    $('tbody').innerHTML = stats.events
      .map((r, j) =>
        f && r.outcome !== f
          ? ''
          : `<tr><td>${formatTime(r.time)}</td><td>${esc(nice(r.actor))}</td>
    <td>${esc(nice(r.event))}</td><td>${pill(r.outcome)}</td><td>${esc(nice(r.reason))}</td>
    <td><button class="textLink" data-op="event" data-id="${j}"><code>${esc(r.trace.slice(0, 8))}</code>${i('arrow', 14)}</button></td></tr>`,
      )
      .join('');
  }
  $('#filter').onchange = rows;
  rows();
}
function lab() {
  const action = `<button class="primary" data-op="run">${i('play', 16)} Run 50 checks</button>`;
  $('#view').innerHTML =
    title(
      'Validation lab',
      'Test the local extractive workflow against the policy files on disk.',
      action,
    ) +
    `<div class="labIntro card"><div class="tile">${i('lab', 24)}</div><div><h3>Reference suite</h3><p>Five groups of ten synthetic requests. No external model calls, account changes or tool execution. This suite is separate from live traffic.</p></div></div>`;
  if (!report) {
    $('#view').insertAdjacentHTML(
      'beforeend',
      `<div class="card empty">${i('shield', 36)}<h2>Ready to validate</h2><p>Run the suite to see pass rates and individual results.</p></div>`,
    );
    return;
  }
  const groups = [...new Set(report.rows.map((r) => r.family))];
  const groupCards = groups
    .map((g) => {
      const count = report.rows.filter((r) => r.family === g && r.passed).length;
      return `<div class="signal"><span>${g}</span><progress value="${count}" max="10"></progress><strong>${count}/10</strong></div>`;
    })
    .join('');
  $('#view').insertAdjacentHTML(
    'beforeend',
    `<div class="panels results"><div class="card rate">
  <strong>${Math.round((100 * report.passed) / report.total)}%</strong><h3>${report.passed} of ${report.total} checks passed</h3>
  <small>${formatTime(report.run_at)}</small>${openButton('export', 'Download results', 'download')}</div>
  <div class="card">${groupCards}</div></div>
  <div class="card logs"><div class="spread"><h3>Scenario details</h3><select id="group" aria-label="Filter cases"><option value="">All groups</option>${groups.map((g) => `<option>${g}</option>`).join('')}</select></div>
  <div class="tableWrap"><table><thead><tr><th>Case</th><th>Role</th><th>Test question</th><th>Expected reason</th><th>Result</th></tr></thead><tbody></tbody></table></div></div>`,
  );
  function rows() {
    const f = $('#group').value;
    $('tbody').innerHTML = report.rows
      .filter((r) => !f || r.family === f)
      .map(
        (r) => `<tr><td>${esc(r.id)}</td><td>${esc(nice(r.role))}</td><td>${esc(r.query)}</td>
    <td>${esc(nice(r.expected))}${r.passed ? '' : `<br>Got ${esc(nice(r.actual))}`}</td><td>${pill(r.passed ? 'passed' : 'failed')}</td></tr>`,
      )
      .join('');
  }
  $('#group').onchange = rows;
  rows();
}
function exportData() {
  const a = document.createElement('a');
  const blob = new Blob([JSON.stringify(page === 'tests' ? report : stats, null, 2)], {
    type: 'application/json',
  });
  a.href = URL.createObjectURL(blob);
  a.download = 'policydesk-' + page + '.json';
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 500);
}
document.addEventListener('click', async (e) => {
  const btn = e.target.closest('button');
  if (!btn || btn.disabled) return;
  const { op, page: target, id, query } = btn.dataset;
  try {
    if (target) {
      await navigate(target);
      return;
    }
    switch (op) {
      case 'logout':
        await api('logout', {});
        authChannel?.postMessage('changed');
        signoutView();
        break;
      case 'menu':
        $('.layout').classList.toggle('show');
        break;
      case 'new':
        messages = [];
        latest = null;
        chat();
        $('textarea').focus();
        break;
      case 'ask':
        await send(query);
        break;
      case 'source':
        source(id);
        break;
      case 'trace':
        details(messages[Number(id)]);
        break;
      case 'event':
        details(stats.events[Number(id)]);
        break;
      case 'transition':
        await transition(btn);
        break;
      case 'refresh':
        await navigate(page);
        break;
      case 'close':
        dialog.close();
        break;
      case 'export':
        exportData();
        break;
      case 'run': {
        btn.disabled = true;
        btn.textContent = 'Running…';
        const run = serial;
        try {
          const result = await api('validation', {});
          if (run === serial) {
            report = result;
            lab();
          }
        } finally {
          btn.disabled = false;
          btn.textContent = 'Run 50 checks';
        }
        break;
      }
    }
  } catch (err) {
    toast(err.message);
  }
});
document.addEventListener('keydown', (e) => {
  if (e.key === 'Escape') $('.layout')?.classList.remove('show');
});
async function boot() {
  try {
    info = await api('info');
    user = info.session;
    delete info.session;
    if (user) await enter();
    else login();
  } catch (e) {
    root.innerHTML = '<div class="loading">Could not connect. Check the terminal and reload.</div>';
    toast(e.message);
  }
}
boot();
