/* App state, shared components, shell rendering and routing. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  const S = {
    theme: 'light',            // light | dark | system
    firstRun: false,           // true: nothing installed yet, no projects
    launch: 'normal',          // normal | bomproj (app was started by double-clicking a .bomproj file)
    proj: 'ep132',             // open project id, or null
    sub: 'gis01',              // open substation id, or null
    checks: 'errors',          // errors | clean
    dirty: false,
    changed: new Set(),        // ids of the fields changed since the last save
    invalid: new Set(),        // ids of the fields that fail validation
    importScenario: 'ok',
    importStep: 'choose',      // choose | review | importing | done
    libTab: 'import',
    build: 'ready',            // ready | building | success | locked
    buildStep: 0,
    tab: { project: 'info', settings: 'general', panel: 'devices', panels: 'board', lib: 'overview', preview: 'psa1', libdetail: 'overview', panelsel: 'psa1' },
    layout: { overrides: [], removed: [], history: [], selected: '', openOverrides: false },
    selectedDevice: 'RST2228-L1-24MM',
    yamlError: true,
    density: 'default',
    dbConfirmed: new Set(),    // design basis values the engineer has confirmed in this session
    designBasis: 'confirmed'   // confirmed | assumed (N8: a new substation starts with its design basis filled in and marked Assumed)
  };
  const ACTIONS = {};
  const SCREENS = {};
  const counts = () => ({ errors: S.checks === 'errors' ? DB.problems.filter((p) => p.sev === 'error').length : 0, warnings: DB.problems.filter((p) => p.sev === 'warning').length + (assumedLeft().length ? 1 : 0) });
  /* N8: the substation whose design basis a new one was filled in from */
  const designBasisFrom = () => 'GIS Substation 01';
  const BASIS = [['dc', 'DC supply voltage', 'DC voltage'], ['ac', 'AC supply voltage', 'AC voltage'], ['sync', 'Time synchronisation', 'time sync'], ['scope', 'Purdue scope', 'Purdue scope'], ['vendor', 'Vendor list', 'vendor list']];
  const assumedLeft = () => (S.designBasis === 'assumed' ? BASIS.filter(([k]) => !S.dbConfirmed.has(k)) : []);

  const isBlank = () => { const x = curSub(); return !!(x && x.blank); };
  const clearEdits = () => { S.dirty = false; S.changed.clear(); S.invalid.clear(); };

  /* ---------- components ---------- */
  const badge = (kind, text, ic) => `<span class="badge badge--${kind}">${ic ? icon(ic) : ''}${esc(text)}</span>`;
  const verified = (v) => ({ confirmed: badge('ok', 'Confirmed', 'check'), partial: badge('warn', 'Partial', 'info'), unverified: badge('plain', 'Unverified', 'info') }[v]);
  const banner = (kind, body, actions = '') => `<div class="banner banner--${kind}" role="${kind === 'bad' ? 'alert' : 'status'}">${icon({ bad: 'error', warn: 'warn', ok: 'check', info: 'info' }[kind])}<div class="grow">${body}</div>${actions}</div>`;
  const tabs = (group, items, active, label) =>
    `<div class="tabs" role="tablist" aria-label="${esc(label)}">${items.map(([id, text, extra]) =>
      `<button role="tab" id="tab-${group}-${id}" aria-selected="${id === active}" tabindex="${id === active ? 0 : -1}" data-action="tab" data-group="${group}" data-value="${id}">${esc(text)}${extra || ''}</button>`).join('')}</div>`;
  const field = (label, control, help = '', err = '') => {
    const id = (control.match(/\sid="([^"]+)"/) || [])[1];
    const desc = [help && id ? `${id}-help` : '', err && id ? `${id}-err` : ''].filter(Boolean).join(' ');
    const ctl = desc && !/aria-describedby=/.test(control) ? control.replace(/<(input|select|textarea)\b/, `<$1 aria-describedby="${desc}"`) : control;
    return `<div class="field"><label${id ? ` for="${id}"` : ''}>${label}</label>${ctl}${help ? `<span class="help"${id ? ` id="${id}-help"` : ''}>${help}</span>` : ''}${err ? `<span class="err"${id ? ` id="${id}-err"` : ''}>${icon('error')}<span>${err}</span></span>` : ''}</div>`;
  };
  const input = (id, value, o = {}) => `<input class="input ${o.mono ? 'input--mono' : ''} ${o.num ? 'input--num' : ''}" id="${id}" value="${esc(value)}" ${o.readonly ? 'readonly' : ''} ${o.invalid ? 'aria-invalid="true"' : ''} ${o.placeholder ? `placeholder="${esc(o.placeholder)}"` : ''} data-dirty="1">`;
  const select = (id, opts, value, o = {}) => `<select class="select ${o.cls || ''}" id="${id}" ${o.invalid ? 'aria-invalid="true"' : ''} data-dirty="1">${opts.map((x) => { const [v, t] = Array.isArray(x) ? x : [x, x]; return `<option value="${esc(v)}" ${v === value ? 'selected' : ''}>${esc(t)}</option>`; }).join('')}</select>`;
  const pageHead = (title, lede = '', actions = '', crumbs = '') => `<div class="page-head"><div>${crumbs ? `<div class="crumbs">${crumbs}</div>` : ''}<h1>${title}</h1>${lede ? `<p class="lede">${lede}</p>` : ''}</div>${actions ? `<div class="actions">${actions}</div>` : ''}</div>`;
  const illus = () => `<span class="illus">${icon('info')}Illustrative data for the design prototype</span>`;

  /* The save bar: appears at the foot of a form page while it has unsaved changes. It names what will be written. */
  /* A form route saves with the save bar. Lists, the board and read-only pages do not. */
  const isFormRoute = () => { const { a, b } = route(); if (a === 'library') return b === 'device'; if (a === 'panels') return !!b; if (a === 'project') return !['substations', 'share'].includes(S.tab.project); return ['settings', 'network', 'parts', 'loose'].includes(a); };
  function saveBar() {
    if (!S.dirty) return '';
    const n = Math.max(S.changed.size, 1), bad = S.invalid.size;
    const lib = route().a === 'library';
    const file = ({ project: 'project.yaml', settings: 'substation.yaml', network: 'substation.yaml', parts: 'substation.yaml', panels: 'the panel file' })[route().a] || 'the file';
    return `<div class="savebar${bad ? ' savebar--bad' : ''}" role="region" aria-label="Unsaved changes">
      <span class="savebar-msg">${bad ? `${icon('error')}<b>${bad} ${bad === 1 ? 'field needs' : 'fields need'} fixing</b> before you can save.` : `<span class="dot dot--warn" aria-hidden="true"></span><b>${n} unsaved ${n === 1 ? 'change' : 'changes'}</b> · ${lib ? 'added to the library\'s pending changes' : 'saved to ' + file}`}</span>
      <span class="sp"></span>
      <button class="btn btn--secondary" data-action="discard">Discard</button>
      <button class="btn btn--primary" data-action="save-all" ${bad ? 'disabled' : ''}>${icon('save')}${lib ? 'Save device' : 'Save changes'} <kbd class="kbd">Ctrl+S</kbd></button></div>`;
  }


  /* N9 (M127): the one key map of the Panels board and Panel layout, and the one place it is shown */
  const KEYMAP = [['Enter or Space', 'Select the unit, or clear the selection'], ['Alt + ↑ or ↓', 'Move it up or down one place'], ['Alt + ← or →', 'Move it to the next panel (a pair to the next pair)'], ['P', 'Pin it where it is'], ['U', 'Unpin it'], ['O', 'Open its row on Parts'], ['Delete', 'Delete it from the BOM (a pair goes together)'], ['Ctrl + Z', 'Undo the last change'], ['Esc', 'Cancel a drag, or clear the selection'], ['?', 'Show these keys']];
  const keysButton = () => `<span class="keys-wrap"><button class="btn btn--ghost btn--sm" data-action="keys-toggle" aria-haspopup="dialog" aria-expanded="false" aria-keyshortcuts="Shift+/">${icon('keys')}Keys</button></span>`;
  function keysToggle(open) {
    const old = $('.keys-pop'); const btn = $('[data-action="keys-toggle"]');
    if (old && open !== true) { old.remove(); if (btn) { btn.setAttribute('aria-expanded', 'false'); btn.focus(); } return; }
    if (old || !btn) return;
    btn.parentElement.insertAdjacentHTML('beforeend', `<div class="keys-pop" role="dialog" aria-label="Keys for the racks"><h3>Keys, with a unit selected</h3><dl class="keys-list">${KEYMAP.map(([k, t]) => `<dt>${k.split(' ').map((x) => (/^(or|\+)$/.test(x) ? x : `<kbd class="kbd">${x}</kbd>`)).join(' ')}</dt><dd>${t}</dd>`).join('')}</dl><p class="muted small" style="margin-top:var(--space-3)">The same keys work on the Panels board and on Panel layout. Drag a unit to move it; hold Alt to move one unit of a pair.</p></div>`);
    btn.setAttribute('aria-expanded', 'true');
  }
  ACTIONS['keys-toggle'] = () => keysToggle();
  document.addEventListener('keydown', (e) => {
    const rack = /^#\/(panels|device-preview)/.test(location.hash) && !/^#\/panels\/\w/.test(location.hash);
    if (e.key === 'Escape' && $('.keys-pop')) { e.stopPropagation(); keysToggle(); }
    else if (rack && e.key === '?' && !e.target.closest('input, textarea, select') && !$('#overlay .dialog')) { e.preventDefault(); keysToggle(); }
  }, true);
  document.addEventListener('click', (e) => { if (!e.target.closest('.keys-wrap')) { const o = $('.keys-pop'); if (o) { o.remove(); const b = $('[data-action="keys-toggle"]'); if (b) b.setAttribute('aria-expanded', 'false'); } } });

  /* ---------- overlay: dialog, toast ---------- */
  let lastFocus = null;
  function dialog({ title, body, actions }) {
    lastFocus = document.activeElement;
    const ov = $('#overlay');
    ov.innerHTML = `<div class="scrim" data-action="scrim"><div class="dialog" role="dialog" aria-modal="true" aria-labelledby="dlg-title"><h2 id="dlg-title">${title}</h2><div class="body">${body}</div><div class="foot">${actions}</div></div></div>`;
    /* G4: a dialog with a field opens in its first field and Enter presses the primary action; one without keeps Cancel */
    const first = $('.dialog input:not([type="checkbox"]):not([type="radio"]), .dialog select', ov) || $('.dialog .btn--primary, .dialog .btn', ov);
    first && first.focus();
  }
  document.addEventListener('keydown', (e) => {
    const f = e.target; if (e.key !== 'Enter' || e.defaultPrevented || !f.closest || !f.closest('.dialog') || f.tagName !== 'INPUT' || ['checkbox', 'radio'].includes(f.type)) return;
    const go = $('.dialog .foot .btn--primary'); if (go && !go.disabled) { e.preventDefault(); go.click(); }
  });
  function closeDialog() { $('#overlay').innerHTML = ''; if (lastFocus && lastFocus.focus) lastFocus.focus(); }
  function toast(text, ic = 'check', undo = null) {
    const t = document.createElement('div'); t.className = 'toast'; t.innerHTML = `${icon(ic)}<span>${esc(text)}</span>${undo ? '<button class="toast-btn" data-toast-undo>Undo</button>' : ''}`;
    if (undo) t.querySelector('[data-toast-undo]').addEventListener('click', () => { undo(); t.remove(); });
    $('#toasts').appendChild(t); setTimeout(() => t.remove(), undo ? 8000 : 3600);
  }

  /* ---------- shell ---------- */
  const route = () => {
    const [, a = 'home', b = '', c = ''] = location.hash.split('/');
    return { a, b, c };
  };
  const go = (hash) => { if (location.hash === hash) render(); else location.hash = hash; };
  const curProject = () => DB.projects.find((p) => p.id === S.proj) || null;
  const curSub = () => { const p = curProject(); return p ? p.substations.find((s) => s.id === S.sub) || null : null; };
  const hasProject = () => !S.firstRun && !!curProject();
  const hasSub = () => hasProject() && !!curSub();

  function renderBar() {
    const p = curProject(), s = curSub();
    $('#bar').innerHTML = `
      <div class="brand"><span class="brand-mark" aria-hidden="true"><i></i><i></i><i></i></span>BOM Generator</div>
      ${hasProject() ? `<span class="bar-divider"></span><div class="bar-project"><b>${esc(p.name)}</b><span>${s ? esc(s.name) : 'No substation open'}</span></div>` : ''}
      <div class="bar-spacer"></div>
      <a class="bar-btn" href="#/library" style="text-decoration:none" aria-label="Device library ${S.firstRun ? 'not installed' : DB.library.name + ' ' + DB.library.version}">
        <span class="dot ${S.firstRun ? 'dot--bad' : 'dot--ok'}" aria-hidden="true"></span>${S.firstRun ? 'No library installed' : `${esc(DB.library.name)} ${esc(DB.library.version)}`}</a>
      <button class="bar-btn bar-btn--icon" data-action="theme" aria-label="Theme: ${S.theme}. Change theme" title="Theme: ${S.theme}">${icon(S.theme === 'dark' ? 'moon' : 'sun')}</button>
      <button class="bar-btn bar-btn--icon" data-action="help" aria-label="Help" title="Help">${icon('help')}</button>`;
  }
  function navItem(href, ic, label, tail = '', tailCls = '', disabled = false, cur = false) {
    return `<a href="${disabled ? '#' : href}" ${cur ? 'aria-current="page"' : ''} ${disabled ? 'aria-disabled="true" tabindex="-1" style="opacity:.45;pointer-events:none"' : ''}>${icon(ic)}<span>${label}</span>${tail ? `<span class="tail ${tailCls}">${tail}</span>` : ''}</a>`;
  }
  function renderNav() {
    const r = route().a, c = counts(), np = hasProject(), ns = hasSub(), p = curProject();
    const partsNew = isBlank() || S.partsState === 'new', partsBad = ['invalid', 'missing'].includes(S.partsState);
    const buildTail = !ns ? '' : c.errors ? `${icon('error')}Blocked` : `${icon('check')}Ready`;
    const projTail = !np ? '' : p.status === 'bad' ? `${icon('error')}${p.statusText}` : p.status === 'warn' ? `${icon('warn')}1` : `${icon('check')}`;
    const switcher = np ? `<div class="nav-switch"><label class="sr-only" for="sub-switch">Substation</label><select class="select" id="sub-switch" data-action="sub-switch">${S.sub ? '' : '<option value="">Choose a substation…</option>'}${p.substations.map((x) => `<option value="${x.id}" ${x.id === S.sub ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select></div>` : '';
    $('#nav').innerHTML = `
      ${navItem('#/home', 'home', 'Home', '', '', false, r === 'home')}
      ${navItem('#/library', 'library', 'Library', S.firstRun ? '' : DB.library.version, '', false, r === 'library')}
      ${np ? `<div class="nav-group">Project</div>
      ${navItem('#/project', 'project', esc(p.name.replace(' (example)', '')), projTail, p.status === 'bad' ? 'bad' : p.status === 'warn' ? 'warn' : 'ok', false, r === 'project')}
      <div class="nav-group">Substation</div>${switcher}
      ${navItem('#/settings', 'file', 'Settings', ns ? icon('check') : '', 'ok', !ns, r === 'settings')}
      ${navItem('#/parts', 'parts', 'Parts', ns ? (partsNew ? `${icon('warn')}Not set up` : partsBad ? `${icon('error')}1 error` : icon('check')) : '', partsNew ? 'warn' : partsBad ? 'bad' : 'ok', !ns, r === 'parts' || r === 'network')}
      ${navItem('#/device-preview', 'elevation', 'Panel layout', '', '', !ns || partsNew, r === 'device-preview')}
      ${navItem('#/panels', 'panels', 'Panels', ns ? String(isBlank() ? 0 : DB.panels.length) : '', '', !ns, r === 'panels')}
      ${navItem('#/loose', 'pkg', 'Loose material', ns ? String(isBlank() ? 0 : (DB.sub.loose || []).length) : '', '', !ns, r === 'loose')}
      <div class="nav-group">Verify and issue</div>
      ${navItem('#/checks', 'checks', 'Checks', ns ? (c.errors ? `${icon('error')}${c.errors} errors` : `${icon('check')}Clear`) : '', c.errors ? 'bad' : 'ok', !ns, r === 'checks')}
      ${navItem('#/preview', 'preview', 'Workbook preview', '', '', !ns, r === 'preview')}
      ${navItem('#/build', 'build', 'Build', buildTail, c.errors ? 'bad' : 'ok', !ns, r === 'build')}` : ''}
      <div class="nav-foot">App 0.2.0<br>Works offline. Nothing leaves this PC.</div>`;
  }
  function renderStatus() {
    const c = counts(), ns = hasSub(), np = hasProject(), p = curProject();
    $('#status').innerHTML = ns ? `
      <span>${S.dirty ? `<b style="color:var(--color-warning)">Unsaved changes</b>` : `Substation saved ${esc(DB.sub.savedAt)}`}</span>
      <span class="mono" style="font-size:12px">${esc(DB.sub.path)}</span>
      <span class="sp"></span>
      <button data-action="goto" data-to="#/checks" aria-label="${c.errors} errors, ${c.warnings} warnings in ${esc(curSub().name)}. Open checks">
        ${c.errors ? `<span class="bad">${icon('error')} ${c.errors} errors</span>` : `<span class="ok">${icon('check')} No errors</span>`}
        <span>${icon('warn')} ${c.warnings} warnings</span></button>`
      : np ? `<span>${esc(p.path)}</span><span class="sp"></span><span>${p.substations.length} substations</span>`
      : `<span>No project open</span><span class="sp"></span><span>${S.firstRun ? 'Library: none installed' : ''}</span>`;
  }
  function renderMain() {
    const { a } = route();
    const key = ({ home: 'home', project: 'project', settings: 'settings', network: 'parts', parts: 'parts', 'device-preview': 'device-preview', panels: 'panels', loose: 'loose', library: 'library', checks: 'checks', preview: 'preview', build: 'build' })[a] || 'home';
    const needsProject = key === 'project', needsSub = ['settings', 'network', 'parts', 'device-preview', 'panels', 'loose', 'checks', 'preview', 'build'].includes(key);
    const m = $('#main');
    m.innerHTML = (needsProject && !hasProject()) || (needsSub && !hasSub()) ? SCREENS.home() : SCREENS[key]();
    if (isFormRoute()) m.insertAdjacentHTML('beforeend', saveBar());
    if (SCREENS[key + 'After']) SCREENS[key + 'After']();
    document.title = 'BOM Generator — design prototype';
  }
  function renderProto() {
    const open = $('#proto-panel') !== null;
    $('#proto').innerHTML = `<button data-action="proto" aria-expanded="${open}">Prototype states</button>${open ? protoPanel() : ''}`;
  }
  function protoPanel() {
    const sel = (id, label, opts, v) => `<div class="field"><label for="${id}">${label}</label><select class="select" id="${id}" data-action="proto-set" data-key="${id}">${opts.map(([val, t]) => `<option value="${val}" ${val === v ? 'selected' : ''}>${t}</option>`).join('')}</select></div>`;
    return `<div class="proto-panel" id="proto-panel">
      <h4>Prototype controls (not part of the app)</h4>
      ${sel('firstRun', 'Installation', [['false', 'Library installed, projects exist'], ['true', 'First run: nothing installed']], String(S.firstRun))}
      ${sel('launch', 'How the app started', [['normal', 'Normally'], ['bomproj', 'By opening a .bomproj file']], S.launch)}
      ${sel('checks', 'Validation', [['errors', '2 errors, 4 warnings'], ['clean', 'No errors, 4 warnings']], S.checks)}
      ${sel('importScenario', 'Library package', Object.entries(DB.importScenarios).map(([k, v]) => [k, v.label]), S.importScenario)}
      ${sel('build', 'Build result', [['ready', 'Ready'], ['building', 'Building'], ['success', 'Success'], ['locked', 'Failed: file open in Excel']], S.build)}
      ${sel('partsState', 'Parts page (M22)', [['clean', 'Set up, one row focused (N10)'], ['draft', 'Unsaved draft on two rows (N10)'], ['new', 'New substation'], ['invalid', 'An invalid override'], ['missing', 'A part not in the library'], ['many', '24 rows']], S.partsState || 'clean')}
      ${sel('designBasis', 'Design basis (N8)', [['confirmed', 'Confirmed'], ['assumed', 'Five values assumed']], S.designBasis)}
      ${sel('previewState', 'Panel layout (M22)', [['clean', 'Placed, two warnings'], ['overflow', 'A panel overflows'], ['nowaist', 'KVM cannot sit at waist height'], ['error', 'Engine error'], ['unsaved', 'Unsaved changes on Parts']], S.previewState || 'clean')}
      ${sel('pickerState', 'Part picker and where used (N19, proposed)', [['', 'Choose a state…'], ['figures', 'Library: figures and sources'], ['used', 'Library: where used'], ['used-brought', 'Library: where used, brought by a part'], ['used-none', 'Library: where used, nothing'], ['row', 'Part picker on a Parts row'], ['others', 'Picker: parts not offered, with reasons'], ['code', 'Picker: found by ordering code'], ['nomatch', 'Picker: no match'], ['dialog', 'Picker in Add a hand-written panel']], '')}
      ${sel('n2State', 'Library list: search, filters, sort (N2, proposed)', [['', 'Choose a state…'], ['plain', 'The list, in the library’s order'], ['search', 'Search: every word (moxa 24-port)'], ['code', 'Search: an ordering code'], ['spec', 'Filters open: 24+ ports, MM, 125 V DC, −40 °C'], ['sorted', 'Sorted by ports, L2 only'], ['nomatch', 'No part matches'], ['narrow', 'A 960 px window: the list, a row opens the detail']], '')}
      ${sel('keysState', 'Keys and words (D7, N16, proposed)', [['', 'Choose a state…'], ['keys', 'Keys, opened on Library'], ['board', 'Keys, opened on Panels'], ['words', 'Words']], '')}
      ${sel('n12State', 'Device editor fields (N12, proposed)', [['', 'Choose a state…'], ['electrical', 'Electrical: input range, inrush duration'], ['identity', 'Identity: tag pattern, note'], ['cable', 'Ports and mounting: a cable’s media and length'], ['errors', 'The four validation messages']], '')}
      ${sel('density', 'Table density', [['default', 'Default (28 px rows)'], ['comfort', 'Comfortable (36 px rows)']], S.density)}
    </div>`;
  }
  function render() {
    document.documentElement.dataset.theme = S.theme === 'system' ? (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light') : S.theme;
    document.documentElement.classList.toggle('comfort', S.density === 'comfort');
    renderBar(); renderNav(); renderStatus(); renderMain(); renderProto();
    document.title = 'BOM Generator — design prototype';
  }

  /* ---------- events ---------- */
  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-action]'); if (!el) return;
    const name = el.dataset.action;
    if (name === 'scrim' && e.target !== el) return;
    if (ACTIONS[name]) { ACTIONS[name](el, e); }
  });
  /* Any edited field marks the page dirty. A number field that is not a number is invalid until it is fixed. */
  const refreshBar = () => { const b = $('.savebar'), m = $('#main'); if (b) b.remove(); if (S.dirty && m && m.querySelector('.page') && isFormRoute()) m.insertAdjacentHTML('beforeend', saveBar()); };
  document.addEventListener('input', (e) => {
    const t = e.target; if (!t.dataset || !t.dataset.dirty) return;
    const id = t.id || t.name || 'field'; if (!t.closest('.dialog') && !t.dataset.libEdit) { S.dirty = true; S.changed.add(id); }
    if (t.classList.contains('input--num') || t.classList.contains('ctl') && t.classList.contains('input--num')) {
      const ok = t.value === '' || /^\d+(\.\d+)?$/.test(t.value.trim());
      t.setAttribute('aria-invalid', String(!ok)); ok ? S.invalid.delete(id) : S.invalid.add(id);
      const er = document.getElementById(id + '-err'); if (er) er.hidden = ok && t.value !== '';
    }
    renderStatus(); refreshBar();
  });
  document.addEventListener('change', (e) => { const t = e.target; if (t.dataset && t.dataset.dirty && !t.closest('.dialog') && !t.dataset.libEdit && (t.tagName === 'SELECT' || t.type === 'checkbox')) { S.dirty = true; S.changed.add(t.id || t.name || 'field'); renderStatus(); refreshBar(); } });
  /* Leaving a page with unsaved changes asks first. */
  document.addEventListener('click', (e) => {
    const a = e.target.closest('a[href^="#/"]'); if (!a || !S.dirty) return;
    const to = a.getAttribute('href'); const same = (h) => h.split('/').slice(0, 2).join('/');
    if (same(to) === same(location.hash)) return;
    e.preventDefault(); ACTIONS['leave-ask'](null, null, to);
  }, true);
  ACTIONS['leave-ask'] = (el, ev, to) => dialog({ title: 'Save your changes?', body: `<p>${Math.max(S.changed.size, 1)} ${S.changed.size > 1 ? 'changes are' : 'change is'} not saved yet. ${S.invalid.size ? 'Some fields still need fixing, so they cannot be saved.' : ''}</p>`, actions: `<button class="btn btn--ghost" data-action="close">Keep editing</button><button class="btn btn--secondary" data-action="leave-discard" data-to="${esc(to)}">Discard changes</button><button class="btn btn--primary" data-action="leave-save" data-to="${esc(to)}" ${S.invalid.size ? 'disabled' : ''}>Save and leave</button>` });
  ACTIONS['leave-discard'] = (el) => { closeDialog(); clearEdits(); go(el.dataset.to); };
  ACTIONS['leave-save'] = (el) => { closeDialog(); clearEdits(); toast('Saved'); go(el.dataset.to); };
  ACTIONS.discard = () => { clearEdits(); render(); toast('Changes discarded', 'info'); };
  ACTIONS['save-all'] = () => { if (S.invalid.size) return; const n = Math.max(S.changed.size, 1); clearEdits(); render(); toast(`Saved ${n} ${n === 1 ? 'change' : 'changes'}`); };
  document.addEventListener('change', (e) => { const el = e.target.closest('[data-action="proto-set"]'); if (el) ACTIONS['proto-set'](el, e); const g = e.target.closest('select[data-action="grp"]'); if (g) ACTIONS.grp(g); const sw = e.target.closest('select[data-action="sub-switch"]'); if (sw) ACTIONS['sub-switch'](sw); });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && $('#overlay').innerHTML) { e.preventDefault(); closeDialog(); }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') { e.preventDefault(); if (S.dirty) ACTIONS['save-all'](); }
    if (e.key === 'Tab' && $('#overlay .dialog')) {
      const f = $$('#overlay button, #overlay input, #overlay select, #overlay a[href]').filter((x) => !x.disabled);
      if (!f.length) return; const first = f[0], last = f[f.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    }
    const t = e.target.closest && e.target.closest('[role="tab"]');
    if (t && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) {
      const list = $$('[role="tab"]', t.parentElement); const i = list.indexOf(t);
      const n = list[(i + (e.key === 'ArrowRight' ? 1 : list.length - 1)) % list.length]; n.click(); setTimeout(() => { const nn = document.getElementById(n.id); nn && nn.focus(); }, 0);
    }
  });

  ACTIONS.tab = (el) => { S.tab[el.dataset.group] = el.dataset.value; if (el.dataset.group === 'project') history.replaceState(null, '', '#/project/' + el.dataset.value); if (el.dataset.group === 'settings') history.replaceState(null, '', '#/settings/' + el.dataset.value); if (el.dataset.group === 'panel') history.replaceState(null, '', '#/panels/' + route().b + '/' + el.dataset.value); const keep = $('#main').scrollTop; renderMain(); $('#main').scrollTop = keep; const nt = document.getElementById(el.id); nt && nt.focus(); };
  ACTIONS.goto = (el) => go(el.dataset.to);
  ACTIONS['sub-switch'] = (el) => { S.sub = el.value || null; clearEdits(); S.layout = { overrides: [], removed: [], history: [], selected: '', openOverrides: false }; const { a } = route(); go(['settings', 'parts', 'device-preview', 'panels', 'checks', 'preview', 'build'].includes(a) ? '#/' + a : '#/panels'); };
  ACTIONS.theme = () => { S.theme = { light: 'dark', dark: 'system', system: 'light' }[S.theme]; render(); toast(`Theme: ${S.theme}`, 'info'); };
  ACTIONS.help = () => dialog({ title: 'Help', body: '<p>Prototype only. In the app this opens the user guide.</p>', actions: '<button class="btn btn--primary" data-action="close">Close</button>' });
  ACTIONS.close = () => closeDialog();
  ACTIONS.scrim = () => closeDialog();
  ACTIONS.proto = () => { const p = $('#proto-panel'); if (p) $('#proto').innerHTML = `<button data-action="proto" aria-expanded="false">Prototype states</button>`; else $('#proto').innerHTML = `<button data-action="proto" aria-expanded="true">Prototype states</button>${protoPanel()}`; };
  ACTIONS['proto-set'] = (el) => {
    const k = el.dataset.key; S[k] = k === 'firstRun' ? el.value === 'true' : el.value;
    if (k === 'importScenario') { S.importStep = 'review'; S.libTab = 'import'; go('#/library/import'); }
    if (k === 'build') { S.buildStep = S.build === 'building' ? 2 : 0; go('#/build'); }
    if (k === 'firstRun' || k === 'launch') go('#/home');
    if (k === 'partsState') { S.pp = null; App.clearEdits(); go('#/parts'); }
    if (k === 'previewState') { S.dp = null; go('#/device-preview'); }
    if (k === 'n2State') { S.n2State = ''; if (el.value) App.protoN2(el.value); }
    if (k === 'keysState') { S.keysState = ''; if (el.value) App.protoKeys(el.value); }
    if (k === 'n12State') { S.n12State = ''; if (el.value) App.protoN12(el.value); }
    if (k === 'pickerState') S.libN2 = false;
    if (k === 'pickerState') { S.pickerState = ''; if (el.value) App.protoPicker(el.value); }
    if (k === 'designBasis') { S.dbConfirmed = new Set(); go('#/settings/basis'); }
    render(); const p = $('#proto-panel'); if (!p) ACTIONS.proto();
  };
  window.addEventListener('hashchange', () => { render(); $('#main').scrollTop = 0; });

  window.App = { keysButton, designBasisFrom, BASIS, assumedLeft, isBlank, clearEdits, saveBar, $, $$, esc, S, ACTIONS, SCREENS, counts, badge, verified, banner, tabs, field, input, select, pageHead, illus, dialog, closeDialog, toast, go, render, route, hasProject, hasSub, curProject, curSub, renderStatus };
})();
