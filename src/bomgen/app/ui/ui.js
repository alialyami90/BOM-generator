/* App state, shared components, shell rendering and routing. */
(function () {
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const esc = (v) => String(v).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  const S = {
    theme: 'system',           // light | dark | system (follows Windows); the chosen one is in app_info
    firstRun: false,           // true: nothing installed yet, no projects
    launch: 'normal',          // normal | bomproj (app was started by double-clicking a .bomproj file)
    proj: null,                // open project id, or null
    sub: null,                 // open substation id, or null
    dirty: false,
    libTab: 'import',
    tab: { project: 'info', settings: 'general', panel: 'devices', panels: 'board', lib: 'overview', preview: 'psa1', libdetail: 'overview', panelsel: 'psa1' },
    selectedDevice: '',
    density: 'default',
    backend: 'unknown',        // unknown | yes | no (no bridge: the app says so, see noBackend)
    project: null,             // the open project's page from open_project, shaped for the screens
    app: null,                 // app_info from Python: version, project_file, workspace, libraries
    library: null,             // the active library { name, version }, or null
    launchFile: ''             // file name of the .bomproj the app was started with
  };
  const ACTIONS = {};
  const SCREENS = {};
  /* The theme is Windows' own until the engineer chooses one; the choice is kept in the app's settings (plan N16). */
  const THEMES = { light: 'Light', dark: 'Dark', system: 'Follows Windows' };
  const windowsDark = matchMedia('(prefers-color-scheme: dark)');
  const shownTheme = () => (S.theme === 'system' ? (windowsDark.matches ? 'dark' : 'light') : S.theme);
  windowsDark.addEventListener('change', () => { if (S.theme === 'system') render(); });
  /* Real state from bomgen.app.api.app_info. */
  function setAppInfo(info) {
    S.backend = 'yes';
    S.app = info;
    if (info.theme) S.theme = info.theme;
    const active = info.libraries.find((l) => l.active);
    S.library = active ? { name: active.name, version: active.active } : null;
    S.firstRun = info.libraries.length === 0;  // installed but broken is not a first run
    S.launch = info.project_file ? 'bomproj' : 'normal';
    S.launchFile = info.project_file ? info.project_file.split(/[\\/]/).pop() : '';
    render();
    info.libraries.filter((l) => l.problem).forEach((l) => toast(`Library ${l.name} needs attention: ${l.problem}`, 'warn'));
  }
  const lib = () => S.library || { name: '', version: '' };
  const noActive = () => !!S.app && !S.library;  // libraries installed, none usable (see the toast)

  /* ---------- components ---------- */
  const badge = (kind, text, ic) => `<span class="badge badge--${kind}">${ic ? icon(ic) : ''}${esc(text)}</span>`;
  const verified = (v) => ({ confirmed: badge('ok', 'Confirmed', 'check'), partial: badge('plain', 'Partial', 'info'), unverified: badge('plain', 'Unverified', 'info') }[v]);
  const banner = (kind, body, actions = '') => `<div class="banner banner--${kind}" role="${kind === 'bad' ? 'alert' : 'status'}">${icon({ bad: 'error', warn: 'warn', ok: 'check', info: 'info' }[kind])}<div class="grow">${body}</div>${actions}</div>`;
  const tabs = (group, items, active, label) =>
    `<div class="tabs" role="tablist" aria-label="${esc(label)}">${items.map(([id, text, extra, tip]) =>
      `<button role="tab" id="tab-${group}-${id}"${tip ? ` title="${esc(tip)}"` : ''} aria-selected="${id === active}" tabindex="${id === active ? 0 : -1}" data-action="tab" data-group="${group}" data-value="${id}">${esc(text)}${extra || ''}</button>`).join('')}</div>`;
  const field = (label, control, help = '', err = '') => {
    const id = (control.match(/\sid="([^"]+)"/) || [])[1];
    const desc = [help && id ? `${id}-help` : '', err && id ? `${id}-err` : ''].filter(Boolean).join(' ');
    const ctl = desc && !/aria-describedby=/.test(control) ? control.replace(/<(input|select|textarea)\b/, `<$1 aria-describedby="${desc}"`) : control;
    return `<div class="field"><label${id ? ` for="${id}"` : ''}>${label}</label>${ctl}${help ? `<span class="help"${id ? ` id="${id}-help"` : ''}>${help}</span>` : ''}${err ? `<span class="err"${id ? ` id="${id}-err"` : ''}>${icon('error')}<span>${err}</span></span>` : ''}</div>`;
  };
  /* Changed marker (components.md): a warning dot before the label, or at the start of an edited cell, never the revision yellow. */
  const CHG = '<span class="chg" aria-hidden="true"></span><span class="sr-only">changed</span>';
  const changedField = (html) => html.replace(/^<div class="field">(<label[^>]*>)/, `<div class="field is-changed">$1${CHG}`);
  const changedCell = (on) => (on ? [' class="is-changed"', CHG] : ['', '']);
  /* Derived value (components.md "Derived value", plan M48): the value shown, the muted rule it came from, a click to
     change it, the override dot and the automatic value with a reset when overridden. The screen owns the edit state:
     `editing` swaps in its `control`, `edit` and `reset` name its actions. */
  const derived = (key, o) => {
    const rule = o.rule ? `<span class="dv-rule">${esc(o.rule)}</span>` : '';
    if (o.editing) return `<span class="dv is-editing"><label class="dv-label" for="${o.id}">${o.label}</label>${o.control}${rule}</span>`;
    const ov = o.overridden, auto = o.autoLabel || 'Automatic';
    return `<span class="dv${ov ? ' is-ov' : ''}${o.bad ? ' is-bad' : ''}"><button class="dv-btn" data-action="${o.edit}" data-key="${key}" aria-label="${o.label} ${esc(o.shown)}${ov ? `, overridden; ${auto.toLowerCase()} ${esc(o.auto)}` : ''}${o.changed ? ', not saved' : ''}. Change">
        <span class="dv-label">${o.changed ? '<span class="chg" aria-hidden="true"></span>' : ''}${o.label}</span><span class="dv-val">${ov ? '<i class="ov-dot" aria-hidden="true"></i>' : ''}${esc(o.shown)}</span></button>${ov ? `<span class="dv-lib">${auto} ${esc(o.auto)}</span><button class="btn btn--ghost btn--icon btn--xs" data-action="${o.reset}" data-key="${key}" aria-label="${o.resetLabel || `Use the ${auto.toLowerCase()} ${esc(o.auto)}`}" title="${o.resetTitle || `Use ${auto.toLowerCase()}`}">${icon('undo')}</button>` : ''}${rule}</span>`;
  };
  /* The save bar's invalid line: one control that moves focus to the first invalid field (components.md "Save bar"). */
  const fixLine = (action, bad) => `<button class="savebar-fix" data-action="${action}">${icon('error')}<span><b>${bad} ${bad === 1 ? 'field needs' : 'fields need'} fixing</b> before you can save.</span></button>`;
  const input = (id, value, o = {}) => `<input class="input ${o.mono ? 'input--mono' : ''} ${o.num ? 'input--num' : ''}" id="${id}" value="${esc(value)}" ${o.readonly ? 'readonly' : ''} ${o.invalid ? 'aria-invalid="true"' : ''} ${o.placeholder ? `placeholder="${esc(o.placeholder)}"` : ''} data-dirty="1">`;
  const select = (id, opts, value, o = {}) => `<select class="select ${o.cls || ''}" id="${id}" ${o.invalid ? 'aria-invalid="true"' : ''} data-dirty="1">${opts.map((x) => { const [v, t] = Array.isArray(x) ? x : [x, x]; return `<option value="${esc(v)}" ${v === value ? 'selected' : ''}>${esc(t)}</option>`; }).join('')}</select>`;
  /* `note`: one muted line under the lede, the same place on every page (what the app cannot do yet). */
  const pageHead = (title, lede = '', actions = '', crumbs = '', note = '') => `<div class="page-head"><div class="page-head-main">${crumbs ? `<div class="crumbs">${crumbs}</div>` : ''}<h1>${title}</h1>${lede ? `<p class="lede">${lede}</p>` : ''}${note ? `<p class="page-note" title="${esc(note)}">${icon('info')}<span>${esc(note)}</span></p>` : ''}</div>${actions ? `<div class="actions">${actions}</div>` : ''}</div>`;

  /* Import reviews (library and project): every check; after a failure the later ones collapse to one line. */
  const CHECK = { ok: ['ok', 'check'], warning: ['warn', 'warn'], failed: ['bad', 'error'], skipped: ['info', 'info'] };
  function checkList(checks) {
    const failed = checks.some((c) => c.status === 'failed');
    const item = (cls, ic, label, detail) => `<li class="${cls}">${icon(ic)}<span class="cl-text">${esc(label)}${detail ? `<span class="cell-sub">${esc(detail)}</span>` : ''}</span></li>`;
    const shown = failed ? checks.filter((c) => c.status !== 'skipped') : checks;
    const skipped = checks.length - shown.length;
    return shown.map((c) => {
      if (c.id === 'signature' && c.status === 'skipped') return item('info', 'info', 'Signature: Skipped. Packages are not signed.', c.detail);
      const [cls, ic] = CHECK[c.status];
      return item(cls, ic, c.label, c.detail);
    }).join('') + (skipped ? `<li class="info">${icon('info')}<span>${skipped} later ${skipped === 1 ? 'check' : 'checks'}: Not checked</span></li>` : '');
  }

  /* ---------- overlay: dialog, toast ---------- */
  let lastFocus = null;
  const BEHIND = '#bar, .shell, #status';  // the page behind a dialog is inert while it is open (plan G4)
  function dialog({ title, body, actions, cls = '' }) {  // cls: a variant, such as dialog--ref
    lastFocus = document.activeElement;
    const ov = $('#overlay');
    ov.innerHTML = `<div class="scrim" data-action="scrim"><div class="dialog${cls ? ` ${cls}` : ''}" role="dialog" aria-modal="true" aria-labelledby="dlg-title"><h2 id="dlg-title">${title}</h2><div class="body">${body}</div><div class="foot">${actions}</div></div></div>`;
    $$(BEHIND).forEach((el) => { el.inert = true; });
    // a dialog with a field opens with the caret in it; one without keeps its first button, which is Cancel on a delete (plan G4)
    const first = $('.dialog .body input:not([type=hidden]):not([type=checkbox]):not([type=radio]):not([type=file]):not([disabled]), .dialog .body textarea:not([disabled])', ov) || $('.dialog .btn--primary, .dialog .btn', ov);
    first && first.focus();
  }
  function closeDialog() { const ov = $('#overlay'); ov.innerHTML = ''; delete ov.dataset.typed; $$(BEHIND).forEach((el) => { el.inert = false; }); if (lastFocus && lastFocus.focus) lastFocus.focus(); }
  /* The toasts' lane (polish-v07 L1.13): at most three at once, the oldest that is not an error going first; and
     the end of the page scrolls clear of them, as #main is padded by what the stack covers of it. */
  function toastLane() {
    const box = $('#toasts'), main = $('#main'), all = [...box.querySelectorAll('.toast')];
    if (all.length > 3) (all.find((x) => x.getAttribute('role') !== 'alert') || all[0]).remove();
    const over = box.querySelectorAll('.toast').length ? main.getBoundingClientRect().bottom - box.getBoundingClientRect().top : 0;
    main.style.paddingBottom = over > 0 ? `${Math.ceil(over) + 24}px` : '';
  }
  function toast(text, ic = 'check', undo = null) {
    const sticky = ic === 'error';  // an error stays until it is dismissed (plan G3)
    const t = document.createElement('div'); t.className = 'toast'; if (sticky) t.setAttribute('role', 'alert');
    t.innerHTML = `${icon(ic)}<span>${esc(text)}</span>${undo ? '<button class="toast-btn" data-toast-undo>Undo</button>' : ''}${sticky ? `<button class="toast-btn toast-btn--close" data-toast-close aria-label="Dismiss">${icon('x')}</button>` : ''}`;
    const gone = () => { t.remove(); toastLane(); };
    if (undo) t.querySelector('[data-toast-undo]').addEventListener('click', () => { undo(); gone(); });
    $('#toasts').appendChild(t); toastLane();
    if (sticky) { t.querySelector('[data-toast-close]').addEventListener('click', gone); return; }
    // the others go by themselves; the time left is kept while the pointer or the focus is on the toast
    let left = undo ? 8000 : 3600, since = 0, timer = null;
    const run = () => { if (timer === null) { since = Date.now(); timer = setTimeout(gone, left); } };
    const hold = () => { if (timer !== null) { clearTimeout(timer); timer = null; left -= Date.now() - since; } };
    const free = (e) => { if (!t.matches(':hover') && !t.contains(e.type === 'focusout' ? e.relatedTarget : document.activeElement)) run(); };
    t.addEventListener('mouseenter', hold); t.addEventListener('focusin', hold);
    t.addEventListener('mouseleave', free); t.addEventListener('focusout', free);
    run();
  }

  /* ---------- shell ---------- */
  const route = () => {
    const [, a = 'home', b = '', c = ''] = location.hash.split('/');
    return { a, b, c };
  };
  const go = (hash) => { if (location.hash === hash) render(); else location.hash = hash; };
  const curProject = () => S.project;
  const curSub = () => { const p = curProject(); return p ? p.substations.find((s) => s.id === S.sub) || null : null; };
  const hasProject = () => !S.firstRun && !!curProject();
  const hasSub = () => hasProject() && !!curSub();

  function renderBar() {
    const p = curProject(), s = curSub();
    $('#bar').innerHTML = `
      <div class="brand"><span class="brand-mark" aria-hidden="true">${"<i></i>".repeat(6)}</span>BOM Generator</div>
      ${hasProject() ? `<span class="bar-divider"></span><div class="bar-project"><b title="${esc(p.name)}">${esc(p.name)}</b><span>${s ? esc(s.name) : 'No substation open'}</span></div>` : ''}
      <div class="bar-spacer"></div>
      <a class="bar-btn" href="#/library" aria-label="Device library ${S.backend !== 'yes' ? 'unknown' : S.firstRun ? 'not installed' : noActive() ? 'needs attention' : esc(lib().name + ' ' + lib().version)}">
        <span class="dot ${S.backend !== 'yes' || S.firstRun || noActive() ? 'dot--bad' : 'dot--ok'}" aria-hidden="true"></span>${S.backend !== 'yes' ? 'Library unknown' : S.firstRun ? 'No library installed' : noActive() ? 'No active library' : `${esc(lib().name)} ${esc(lib().version)}`}</a>
      ${ACTIONS.help ? `<button class="bar-btn bar-btn--icon" data-action="help" aria-label="Keys and words" title="Keys and words" aria-keyshortcuts="?">${icon('help')}</button>` : ''}
      <button class="bar-btn bar-btn--icon" data-action="theme" aria-label="Theme: ${THEMES[S.theme]}. Change theme" title="Theme: ${THEMES[S.theme]}">${icon(shownTheme() === 'dark' ? 'moon' : 'sun')}</button>`;
  }
  /* tip: the tail's tooltip; name: what the item's accessible name adds after its label (plan G9) */
  function navItem(href, ic, label, tail = '', tailCls = '', disabled = false, cur = false, tip = '', name = '', full = '') {  // full: the label uncut, for its tooltip
    return `<a href="${disabled ? '#' : href}"${name ? ` aria-label="${esc(label)}: ${esc(name)}"` : ''} ${cur ? 'aria-current="page"' : ''} ${disabled ? `aria-disabled="true" tabindex="-1"${typeof disabled === 'string' ? ` aria-describedby="${disabled}"` : ''}` : ''}>${icon(ic)}<span${full ? ` title="${esc(full)}"` : ''}>${label}</span>${tail ? `<span class="tail ${tailCls}"${tip ? ` title="${esc(tip)}"` : ''}>${tail}</span>` : ''}</a>`;
  }
  function renderNav() {
    const r = route().a, np = hasProject(), p = curProject();
    const ns = hasSub(), off = !ns && 'nav-why';  // greyed with no substation: the line under the switcher says why (plan N16)
    const noParts = () => { const sp = App.sub && App.sub.peek(); return !!sp && !!sp.equipment && !sp.equipment.length; };  // Panel layout waits for the first parts
    /* APP-24: "Not set up" until the first parts; else a count of rows whose part the library lacks, as on Checks */
    const unknown = () => { const sp = App.sub && App.sub.peek(); return sp && sp.parts ? sp.parts.rows.filter((x) => x.part_id && !x.known).length : 0; };
    const partsTail = !ns ? '' : noParts() ? `${icon('warn')}Not set up` : unknown() ? `${icon('error')}${unknown()} ${unknown() === 1 ? 'error' : 'errors'}` : '';
    /* docs/ui/states.md 5.2: Build's tail is the readiness word, Checks' the most serious count */
    const rd = ns ? readiness() : null, counts = rd ? counted(rd.counts) : [], line = counts.map((x) => x.text).join(', ');
    const moved = !!rd && rd.state === 'not_checked' && checks.moved;
    const [bic, bword, bcls] = rd ? READY[rd.state] : [];
    const buildTip = !rd ? '' : moved ? MOVED : [bword, line].filter(Boolean).join(', ');
    const ran = !!rd && ['blocked', 'do_not_issue', 'partly_checked', 'ready'].includes(rd.state);
    const [cic, cword, ccls] = !rd ? [] : counts.length ? [counts[0].ic, counts[0].text, counts[0].cls] : ran ? ['check', 'Passed', 'ok']
      : rd.state === 'could_not_run' ? ['error', 'Could not run', 'bad'] : READY[rd.state];
    const checksTip = !rd ? '' : moved ? MOVED : line || cword;
    const projTail = !np ? '' : p.status === 'ok' ? `${icon('check')}<span class="sr-only">${esc(p.statusText)}</span>` : `${icon(p.status === 'bad' ? 'error' : 'warn')}${esc(p.statusText)}`;  // states.md 5.2: the count in words; the tick is named
    const switcher = np ? `<div class="nav-switch"><label class="sr-only" for="sub-switch">Substation</label><select class="select" id="sub-switch" data-action="sub-switch">${S.sub ? '' : '<option value="">Choose a substation…</option>'}${p.substations.map((x) => `<option value="${x.id}" ${x.id === S.sub ? 'selected' : ''}>${esc(x.name)}</option>`).join('')}</select></div>` : '';
    $('#nav').innerHTML = `
      ${navItem('#/home', 'home', 'Home', '', '', false, r === 'home')}
      ${navItem('#/library', 'library', 'Library', '', '', false, r === 'library')}
      ${np ? `<div class="nav-group">Project</div>
      ${navItem('#/project', 'project', esc(p.name), projTail, p.status === 'bad' ? 'bad' : p.status === 'warn' ? 'warn' : 'ok', false, r === 'project', '', '', p.name)}
      <div class="nav-group">Substation</div>${switcher}${off ? '<div class="nav-why" id="nav-why">Choose a substation to open these pages.</div>' : ''}
      ${navItem('#/settings', 'sliders', 'Settings', '', 'ok', off, r === 'settings')}
      ${navItem('#/parts', 'parts', 'Parts', partsTail, partsTail ? (noParts() ? 'warn' : 'bad') : 'ok', off, r === 'parts')}
      ${navItem('#/device-preview', 'elevation', 'Panel layout', ns && noParts() ? 'Needs parts' : '', '', off || noParts(), r === 'device-preview')}
      ${navItem('#/panels', 'panels', 'Panels', ns ? esc(App.panelCount && App.panelCount() != null ? App.panelCount() : curSub().panels) : '', '', off, r === 'panels')}
      ${navItem('#/loose', 'pkg', 'Loose material', App.looseCount && App.looseCount() != null ? String(App.looseCount()) : '', '', off, r === 'loose')}
      ${navItem('#/spares', 'spares', 'Spares', '', '', off, r === 'spares')}
      <div class="nav-group">Verify and issue</div>
      ${navItem('#/checks', 'checks', 'Checks', rd ? `${mark(cic)}${cword}` : '', ccls || '', off, r === 'checks', checksTip, moved ? `${cword}. ${MOVED}` : checksTip)}
      ${navItem('#/preview', 'preview', 'Workbook preview', '', '', off, r === 'preview')}
      ${navItem('#/build', 'build', 'Build', rd ? `${mark(bic)}${bword}` : '', `${bcls || ''} tail--wrap`, off, r === 'build', buildTip, moved ? `${bword}. ${MOVED}` : buildTip)}` : ''}
      <div class="nav-foot">App ${S.app ? esc(S.app.version) : ''}<br>Works offline. Nothing leaves this PC.</div>`;
  }
  const saveState = () => (unsaved() ? `<span class="warn">${icon('warn')} Unsaved changes</span>` : '');
  function renderStatus() {
    const ns = hasSub(), np = hasProject(), p = curProject();
    $('#status').innerHTML = S.backend === 'no' ? `<span class="bad">${icon('error')} Engine not reachable</span>`
      : ns ? `${saveState()}<span class="status-path mono" title="${esc(curSub().file)}">${esc(curSub().file)}</span><span class="sp"></span>${checksButton()}`
      : np ? `${saveState()}<span class="status-path" title="${esc(p.path)}">${esc(p.path)}</span><span class="sp"></span><span>${p.substations.length} ${p.substations.length === 1 ? 'substation' : 'substations'}</span>`
      : `<span>No project open</span><span class="sp"></span><span>${S.firstRun ? 'Library: none installed' : ''}</span>`;
  }
  /* No bridge: the UI must never stand in for the engine, so every page says so (audit 2026-10-30, finding 1). */
  const noBackend = () => `<div class="page">${pageHead('BOM Generator could not reach its engine', 'The window opened, but the part of the app that reads projects and builds workbooks did not answer.')}
      <div class="empty"><h3>Nothing can be shown or saved until it does.</h3><p>Close this window and start BOM Generator again from the Start menu. If this keeps happening, run the installer again; the repair keeps your projects and libraries.</p>
      <div class="row"><button class="btn btn--primary" data-action="retry-backend">${icon('refresh')}Try again</button></div></div></div>`;
  /* ---------- focus across a redraw (plan G5) ----------
     A redraw replaces the page's elements. What the person is in the middle of survives it: the focused control, its
     caret, and text typed since the control was drawn. And a change does not redraw in the middle of the gesture that
     caused it: Tab is still moving the focus, and a click's button has to be there when the pointer comes up. */
  function holdFocus(m) {
    const el = document.activeElement;
    if (!el || !el.id || !m.contains(el)) return null;
    const text = typeof el.value === 'string' && typeof el.defaultValue === 'string';
    return { id: el.id, typed: text && el.value !== el.defaultValue ? el.value : null, start: text ? el.selectionStart : null, end: text ? el.selectionEnd : null };
  }
  function giveFocus(m, held) {
    const el = held && document.getElementById(held.id);
    if (!el || el.disabled || !m.contains(el)) return;
    if (held.typed != null) el.value = held.typed;
    el.focus({ preventScroll: true });
    if (held.start != null) { try { el.setSelectionRange(held.start, held.end); } catch (err) { /* a number field has no caret to set */ } }
  }
  let pointerDown = false, redrawDue = false;
  const redraw = () => { if (redrawDue && !pointerDown) { redrawDue = false; render(); } };
  const renderSoon = () => {  // 400 ms: a release that never comes (it happened outside the window) must not hold the page
    redrawDue = true; setTimeout(redraw, 0);
    if (pointerDown) setTimeout(() => { pointerDown = false; redraw(); }, 400);
  };
  document.addEventListener('pointerdown', () => { pointerDown = true; }, true);
  ['pointerup', 'pointercancel'].forEach((type) => document.addEventListener(type, () => { pointerDown = false; setTimeout(redraw, 0); }, true));
  /* A screen's name in the window title, as the rail shows it (plan N16). */
  const TITLES = { home: 'Home', library: 'Library', project: 'Project', settings: 'Settings', parts: 'Parts', 'device-preview': 'Panel layout', panels: 'Panels', loose: 'Loose material', spares: 'Spares', checks: 'Checks', preview: 'Workbook preview', build: 'Build' };
  function renderMain() {
    const { a } = route();
    if (a === 'network') { location.replace('#/parts'); return; }  // Network became Parts (M23)
    if (S.backend === 'no') { $('#main').innerHTML = noBackend(); document.title = 'BOM Generator'; return; }
    const key = ({ home: 'home', project: 'project', settings: 'settings', parts: 'parts', 'device-preview': 'device-preview', panels: 'panels', loose: 'loose', spares: 'spares', library: 'library', checks: 'checks', preview: 'preview', build: 'build' })[a] || 'home';
    const needsProject = key === 'project', needsSub = ['settings', 'parts', 'device-preview', 'panels', 'loose', 'spares', 'checks', 'preview', 'build'].includes(key);
    const m = $('#main'), held = holdFocus(m);
    const home = (needsProject && !hasProject()) || (needsSub && !hasSub());
    m.innerHTML = home ? SCREENS.home() : SCREENS[key]();
    if (SCREENS[key + 'After']) SCREENS[key + 'After']();
    if (disk) { const page = m.querySelector('.page'); if (page) page.insertAdjacentHTML('afterbegin', diskBanner()); }
    const h1 = $('#main h1');  // a screen change puts the focus on the heading; its id lets a redraw keep it there
    if (h1 && !h1.id) { h1.id = 'page-title'; h1.tabIndex = -1; }
    giveFocus(m, held);
    if (fixing) {  // the field a problem leads to, once its page has loaded
      if (fixing.screen !== a) fixing = null;
      else { const el = m.querySelector(fixing.focus); if (el) { fixing = null; el.scrollIntoView({ block: 'center' }); el.focus(); } }
    }
    // a strip wider than the page scrolls; keep the selected tab whole
    // (sideways only, so a re-render never moves the page)
    m.querySelectorAll('.tabs [role="tab"][aria-selected="true"]').forEach((t) => {
      const strip = t.parentElement, s = strip.getBoundingClientRect(), r = t.getBoundingClientRect();
      if (r.left < s.left) strip.scrollLeft -= s.left - r.left;
      else if (r.right > s.right) strip.scrollLeft += r.right - s.right;
    });
    settleFailure();
    document.title = [TITLES[home ? 'home' : key], home ? '' : needsSub ? curSub().name : needsProject ? curProject().name : '', 'BOM Generator'].filter(Boolean).join(' · ');
  }
  function render() {
    document.documentElement.dataset.theme = shownTheme();
    document.documentElement.classList.toggle('comfort', S.density === 'comfort');
    renderBar(); renderNav(); renderStatus(); renderMain();
  }

  /* ---------- events ---------- */
  document.addEventListener('click', (e) => {
    const el = e.target.closest('[data-action]'); if (!el) return;
    if (el.tagName === 'SELECT') return;  // a select acts on change: the click that opens its list is no choice (M82)
    const name = el.dataset.action;
    if (name === 'scrim' && e.target !== el) return;
    if (ACTIONS[name]) { ACTIONS[name](el, e); }
  });
  document.addEventListener('input', (e) => { if (e.target.dataset && e.target.dataset.dirty && !S.dirty) { S.dirty = true; renderStatus(); } });
  document.addEventListener('input', (e) => { if (e.target.closest && e.target.closest('#overlay')) $('#overlay').dataset.typed = '1'; });  // see ACTIONS.scrim
  document.addEventListener('change', (e) => { const sel = e.target.closest('select[data-action]'); if (sel && ACTIONS[sel.dataset.action]) ACTIONS[sel.dataset.action](sel); });
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && $('#overlay').innerHTML) { e.preventDefault(); closeDialog(); }
    // Enter in a dialog's text field presses its main button; a delete dialog has none, and a field that took the key itself (the part picker's search) keeps it (plan G4)
    if (e.key === 'Enter' && !e.isComposing && !e.defaultPrevented && e.target.tagName === 'INPUT' && !['checkbox', 'radio', 'file'].includes(e.target.type) && e.target.closest('#overlay')) {
      const main = $('#overlay .dialog .foot .btn--primary');
      if (main && !main.disabled) { e.preventDefault(); main.click(); }
    }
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

  /* ---------- row menu (components.md "Row menu", polish-v07 N17.12) ----------
     A "⋯" button and its menu, drawn open while its id is the open one; one is open at a time. Opening puts the focus
     on the first item that is on; ↑ ↓ move (and wrap), Home and End jump, Enter or Space act (the items are buttons),
     Esc closes and gives the focus back to the button. A click elsewhere, a scroll of the page or leaving the screen
     closes it. Each listener returns at once while no menu is open, so it never acts on another screen.
     items: { text, action, data, icon, danger, disabled: true or the reason, key: 'Alt+↑' (the key that does the same,
     shown at the item's end) } or '-' for a rule; off: why the button is off. */
  const RM = { open: null, at: '' };  // the open menu's button id; where the page was scrolled once it was in view
  const rmScroll = () => `${$('#main').scrollTop} ${window.scrollY}`;
  function rowMenu(id, label, items, off) {
    let n = 0;
    const item = (it) => {
      if (it === '-') return '<hr>';
      const why = typeof it.disabled === 'string' ? it.disabled : '';
      const data = Object.entries(it.data || {}).map(([k, v]) => ` data-${k}="${esc(v)}"`).join('');
      const keys = it.key ? ` aria-keyshortcuts="${esc(it.key.replace('↑', 'ArrowUp').replace('↓', 'ArrowDown'))}"` : '';  // plan Q178 (2): the key that does the same
      return `<button role="menuitem" id="${esc(id)}-item-${n++}"${it.danger ? ' class="danger"' : ''} data-action="${it.action}"${data}${keys}${it.disabled ? ` disabled${why ? ` title="${esc(why)}"` : ''}` : ''}>${it.icon ? icon(it.icon) : ''}${esc(it.text)}${why ? `<span class="muted small">${esc(why)}</span>` : ''}${it.key ? `<kbd class="kbd menu-key">${esc(it.key)}</kbd>` : ''}</button>`;
    };
    if (off && RM.open === id) RM.open = null;  // a button that is off has no menu open
    const open = RM.open === id;
    return `<div class="prow-menu-wrap"><button class="btn btn--ghost btn--icon btn--sm" id="${esc(id)}" data-action="row-menu" aria-haspopup="menu" aria-expanded="${open}" aria-label="${esc(label)}"${off ? ` disabled title="${esc(off)}"` : ''}>${icon('dots')}</button>${open ? `<div class="menu prow-menu" role="menu" id="${esc(id)}-menu" aria-label="${esc(label)}">${items.map(item).join('')}</div>` : ''}</div>`;
  }
  const rmItems = () => { const on = []; for (let n = 0, el; (el = document.getElementById(`${RM.open}-item-${n}`)); n++) if (!el.disabled) on.push(el); return on; };
  const rmDraw = () => { const m = $('#main'), y = m.scrollTop; render(); m.scrollTop = y; };
  const rmFocus = (el) => { if (el) { el.focus({ preventScroll: true }); RM.at = rmScroll(); } };
  function rmClose(back) {
    const id = RM.open; RM.open = null; rmDraw();
    if (back) { const b = document.getElementById(id); if (b) b.focus(); }
  }
  ACTIONS['row-menu'] = (el) => {
    if (RM.open === el.id) { rmClose(true); return; }
    RM.open = el.id; rmDraw();
    const menu = document.getElementById(`${el.id}-menu`); if (menu) menu.scrollIntoView({ block: 'nearest' });
    RM.at = rmScroll(); rmFocus(rmItems()[0]);
  };
  document.addEventListener('keydown', (e) => {
    if (!RM.open) return;
    const at = (e.target && e.target.id) || '', inMenu = at.startsWith(`${RM.open}-item-`);
    if (!inMenu && at !== RM.open) return;
    if (e.key === 'Escape') { e.preventDefault(); rmClose(true); return; }
    const on = inMenu ? rmItems() : [], i = on.findIndex((x) => x.id === at);
    const to = { ArrowDown: i + 1, ArrowUp: i - 1, Home: 0, End: on.length - 1 }[e.key];
    if (to === undefined || !on.length) return;
    e.preventDefault(); rmFocus(on[(to + on.length) % on.length]);
  });
  document.addEventListener('click', (e) => { if (RM.open && !(e.target.closest && e.target.closest('[data-action="row-menu"]'))) queueMicrotask(() => { if (RM.open) rmClose(false); }); });
  document.addEventListener('scroll', () => { if (RM.open && rmScroll() !== RM.at) rmClose(false); }, true);
  window.addEventListener('hashchange', () => { RM.open = null; });  // before the render's listener below

  /* ---------- where to fix a located problem (APP-7; the M32 design brief) ---------- */
  /* One action per problem: its label, the page that holds the value, and the control to focus there. */
  let fixing = null;  // { screen, focus } until that page has drawn the control
  const SETTINGS_TAB = { substation: 'general', output: 'output', document: 'output', calculations: 'documents', constants: 'constants' };
  const PANEL_TAB = { enclosure: 'enclosure', devices: 'devices', port_plans: 'ports', options: 'options', document: 'document' };
  function whereToFix(p) {
    const file = String(p.file || ''), loc = String(p.location || ''), id = (x) => `[id="${x}"]`;
    const line = { label: 'Show the line', hash: '#/settings/yaml', focus: null, line: p.line || null };
    const own = /[\\/]panels[\\/]([^\\/]+)\.yaml$/.exec(file);
    if (own) return { label: 'Open the panel', hash: `#/panels/${own[1]}/${PANEL_TAB[loc.split(/[.[]/)[0]] || 'yaml'}`, focus: null };
    if (!/substation\.yaml$/.test(file)) return { label: 'Open the project', hash: '#/project', focus: null };
    const [head, rest = ''] = loc.split(/\.(.*)/s), key = rest.split(/[.[]/)[0];
    let m;
    if ((m = /^equipment\[(\d+)\]\.(l2_ports|l2_speed|l2_media)$/.exec(loc))) return { label: 'Go to the row', hash: '#/parts', focus: id(`p-l.${m[1]}.${m[2]}`) };  // M46
    if ((m = /^equipment\[(\d+)\]/.exec(loc))) return { label: 'Go to the row', hash: '#/parts', focus: id(`p-e.${m[1]}.part_id`) };
    if (head === 'network') return { label: 'Go to the field', hash: '#/parts', focus: id(`p-n.${key}`) };
    if (head === 'spares') return { label: 'Go to the field', hash: '#/parts', focus: id(`p-s.${key}`) };
    if (head === 'catalogue_choice') return { label: 'Go to the field', hash: '#/parts', focus: id(`p-b.${key}`) };
    if (head === 'generated_panels') {
      const n = (m = /^options_by_panel\[(\d+)\]\.(\w+)/.exec(rest)) ? Number(m[1]) : 1;
      const panel = App.generatedPanelId ? App.generatedPanelId(n) : null, base = `#/panels/${panel}`;
      if (!panel) return line;  // no layout to open while the files have errors
      if (m) return { label: 'Open the panel', hash: `${base}/options`, focus: id(`pe-o.${n}.${m[2]}`), scope: 'own' };
      if (key === 'options') { const k = rest.split('.')[1]; return { label: 'Open the panel', hash: `${base}/options`, focus: k ? id(`pe-o.all.${k}`) : null, scope: 'all' }; }
      if (key === 'enclosure') { const k = rest.split('.').slice(1).join('.'); return { label: 'Open the panel', hash: `${base}/enclosure`, focus: k ? id(`pe-e.${k}`) : null }; }
      if (key === 'document') return { label: 'Open the panel', hash: `${base}/document`, focus: id('pe-doc') };
      if (['cabinet_name', 'cabinet_number', 'tag_prefix', 'sheet_name'].includes(key)) return { label: 'Open the panel', hash: `${base}/enclosure`, focus: id(`pe-g.${key}`) };
      return line;
    }
    if (head === 'design_basis' && (m = /^spares_policy\.family_percent\.(\w+)/.exec(rest))) return { label: 'Go to the field', hash: '#/settings/basis', focus: id(`st-db_spares_family_percent_${m[1]}`) };  // plan M175
    if (head === 'design_basis' && (m = /^(spares_policy|cables)\.(\w+)(?:\.(\w+))?/.exec(rest))) {  // plan M123: the spares and cord fields
      const f = m[1] === 'cables' ? `cables_${m[2]}` : m[2] === 'minimum_per_part' ? 'spares_minimum' : m[2] === 'percent' && m[3] ? `spares_percent_${m[3]}` : null;
      return { label: 'Go to the field', hash: '#/settings/basis', focus: f ? id(`st-db_${f}`) : '#db-spares' };
    }
    if (head === 'design_basis') {  // ADR 0031: the Design basis tab's st-db_* fields
      const f = key === 'tagging' ? rest.split('.').slice(1).join('_').replace('first_numbers_', 'first_') : key;
      return { label: 'Go to the field', hash: '#/settings/basis', focus: id(`st-db_${f}`) };
    }
    if (loc === 'equipment') return { label: 'Open Parts', hash: '#/parts', focus: null };
    if (loc === 'panels') return { label: 'Open Panels', hash: '#/panels', focus: null };
    if (head === 'layout') return { label: 'Open the board', hash: '#/panels', focus: null, changes: true };
    if (head === 'loose_material') return { label: 'Open loose material', hash: '#/loose', focus: null };
    const tab = SETTINGS_TAB[head];
    if (!tab) return line;
    const field = head === 'substation' ? 'st-name' : head === 'document' ? 'st-document' : head === 'output' ? (key === 'sheet_names' ? `st-sheet_${rest.split('.')[1]}` : 'st-file_name')
      : head === 'calculations' ? `st-calc_${key}` : `st-c_${key}`;
    return { label: 'Go to the field', hash: `#/settings/${tab}`, focus: id(field) };
  }
  /* A banner's buttons for a page that cannot show: the first error's fix, and Checks. */
  let fixable = null;
  const fixButtons = (problems) => {
    fixable = (problems || []).find((p) => p.level === 'error') || null;
    const to = fixable ? whereToFix(fixable).label : '', what = fixable ? [fixable.label, fixable.where].filter(Boolean).join(', ') : '';  // polish-v07 C10
    return `${fixable ? `<button class="btn btn--primary btn--sm" data-action="fix-first"${what ? ` aria-label="${esc(`${to}: ${what}`)}"` : ''}>${esc(to)}</button>` : ''}<a class="btn btn--secondary btn--sm" href="#/checks">Open checks</a>`;
  };
  ACTIONS['fix-first'] = () => { if (fixable) fix(fixable); };
  /* Opens where a problem is fixed and focuses the control once the page draws it. */
  function fix(p, to) {  // to: a place given directly, instead of the problem's
    const f = to || whereToFix(p);
    if (f.scope) S.optScope = f.scope;
    if (f.changes && App.panelsShowChanges) App.panelsShowChanges();
    fixing = f.focus ? { screen: f.hash.split('/')[1], focus: f.focus } : f.line ? { screen: 'settings', focus: `.code .src > div:nth-child(${f.line})` } : null;
    if (f.hash.startsWith('#/settings/')) S.tab.settings = f.hash.split('/')[2];
    if (location.hash === f.hash) render(); else go(f.hash);
  }

  /* ---------- a page whose data could not be read (components.md "Failure block", plan G2) ----------
     A page draws the block while its cache holds an error. o: { title, doing ("reading the substation"), error,
     cache: the page's { key, state, error }, checks: false on Checks }. Retry sets the cache back to idle and
     renders; leaving the page forgets the failure. The screen shows words only: a located problem's message
     with Go to the field, or a fixed sentence; the error's kind and text go to Copy details. */
  let failing = null, drawn = null;  // the block on screen, and the one the render in progress draws
  /* A located problem's message; one no screen names by a label (a typo in a hand-edited file) leads with its key as written. */
  const problemText = (p) => (p.label === null && p.location ? `${p.location}: ${p.message}` : p.message);
  function failure(o) {
    const err = o.error || {}, problem = (err.problems || []).find((p) => p.level !== 'warning') || null;
    const to = problem && whereToFix(problem), busy = o.cache.state === 'loading', at = document.activeElement;
    const message = problem ? problemText(problem)
      : err.kind === 'io' ? `A file could not be read while ${o.doing}. Nothing was changed. Check that the project folder is still there, then try again.`
        : `Something went wrong inside the app while ${o.doing}. Nothing was changed. Try again, and if it happens again copy the details and send them to the person who supports this app.`;
    const details = [o.title, `kind: ${err.kind || 'unknown'}`, `message: ${err.message || ''}`, ...(err.details ? [`details: ${err.details}`] : []),  // N11.16: the exception's text
      ...(err.problems || []).map((p) => `${p.file || ''}${p.line ? `:${p.line}` : ''} ${p.location || ''}: ${p.message}`)].join('\n');
    const named = problem ? [problem.label, problem.where].filter(Boolean).join(', ') : '';  // polish-v07 C10: the field and where, in words
    drawn = { screen: route().a, key: o.cache.key, cache: o.cache, title: o.title, problem, details, busy, held: at && /^failure/.test(at.id || '') ? at.id : null };
    const fresh = !failing || failing.screen !== drawn.screen || failing.key !== drawn.key;  // a redraw re-inserts the block: announce it once
    return `<div class="failure" id="failure"${fresh ? ' role="alert"' : ''} tabindex="-1">
      <h2 class="failure-title" id="failure-title">${icon('error')}<span>${esc(o.title)}</span></h2>
      <p class="failure-msg" id="failure-msg">${esc(message)}</p>
      <div class="failure-actions">${to ? `<button class="btn btn--primary" id="failure-go" data-action="failure-go"${named ? ` aria-label="${esc(`${to.label}: ${named}`)}"` : ''} aria-describedby="failure-msg">${esc(to.label)}</button>` : ''}<button class="btn ${to ? 'btn--secondary' : 'btn--primary'}" id="failure-retry" data-action="failure-retry"${busy ? ' aria-busy="true" aria-disabled="true"><span class="spinner"></span>Trying again…' : `>${icon('refresh')}Retry`}</button>${o.checks === false ? '' : '<a class="btn btn--secondary" href="#/checks">Open Checks</a>'}<button class="btn btn--ghost" id="failure-copy" data-action="failure-copy">${icon('copy')}Copy details</button></div></div>`;
  }
  const say = (text) => {  // a polite live region that outlives the page's redraws
    let n = $('#failure-live');
    if (!n) { n = document.createElement('div'); n.id = 'failure-live'; n.className = 'sr-only'; n.setAttribute('aria-live', 'polite'); document.body.appendChild(n); }
    n.textContent = text;
  };
  const focusOn = (id) => { const el = $(`#${id}`); if (el) el.focus(); };
  const still = (title) => (/^Could not/.test(title) ? title.replace('Could not', 'Still could not') : title.replace(' could not', ' still could not'));  // "Checks still could not run"
  /* After each render: the focus and the announcements of the block's states. */
  function settleFailure() {
    const was = failing, now = drawn; failing = now; drawn = null;
    if (!now) {  // Recovered: the page replaces the block, and its heading takes the focus
      if (was && was.screen === route().a && was.key === was.cache.key && !was.cache.error) { const h = $('#main h1'); if (h) { h.tabIndex = -1; h.focus(); } }
      return;
    }
    if (!was || was.screen !== now.screen || was.key !== now.key) { const at = document.activeElement; if (!$('#main').contains(at) || at === $('#main h1')) focusOn('failure'); return; }  // Failed, on a page just opened (its heading has the focus after a screen change)
    if (now.busy !== was.busy) { focusOn('failure-retry'); say(now.busy ? 'Trying again.' : `${still(now.title)}.`); return; }  // Retrying, Failed again
    if (now.held) focusOn(now.held);  // any other redraw keeps the focus in the block
  }
  window.addEventListener('hashchange', () => {  // before the render's listener: leaving forgets the failure
    if (!failing || route().a === failing.screen) return;
    const { cache: c, key } = failing; failing = null;
    if (c.key !== key) return;  // the cache already holds another substation's answer
    c.error = null; if (c.state === 'loaded') c.state = 'idle';
  });
  ACTIONS['failure-retry'] = () => { if (failing && failing.cache.state !== 'loading') { failing.cache.state = 'idle'; render(); } };
  ACTIONS['failure-go'] = () => { if (failing && failing.problem) fix(failing.problem); };
  ACTIONS['failure-copy'] = () => {
    const text = failing ? failing.details : '';
    const fallback = () => { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); };
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).catch(fallback).then(() => toast('Copied'));
  };
  const switchTo = (id) => { S.sub = id || null; S.dirty = false; const { a } = route(); go(['settings', 'parts', 'device-preview', 'panels', 'loose', 'spares', 'checks', 'preview', 'build'].includes(a) ? '#/' + a : '#/panels'); };
  ACTIONS['sub-switch'] = (el) => {
    const value = el.value;
    el.value = S.sub || '';  // the switch waits for the dialog's answer
    if (leaving(() => switchTo(value))) return;
    switchTo(value);
  };
  ACTIONS.theme = () => {
    S.theme = { light: 'dark', dark: 'system', system: 'light' }[S.theme]; render(); toast(`Theme: ${THEMES[S.theme]}`, 'info');
    Bridge.call('set_theme', S.theme).catch(() => {});  // kept for the next start; without Python it lasts this session
  };
  ACTIONS.close = () => closeDialog();
  ACTIONS['retry-backend'] = () => { S.backend = 'unknown'; render(); Bridge.call('app_info').then(setAppInfo).catch((err) => { if (err.kind === 'no_backend') { S.backend = 'no'; render(); } else toast(`Could not read the app's state: ${err.message}`, 'error'); }); };
  ACTIONS.scrim = () => { if (!$('#overlay').dataset.typed) closeDialog(); };  // a click beside the dialog keeps what was typed (plan G4)
  /* Leaving a form page with unsaved changes asks first (editing.md "Leaving with unsaved changes").
     Each draft form adds a guard; `leaving(then)` opens the first dirty one's dialog and returns true. */
  const GUARDS = [];
  const unsaved = () => GUARDS.some((g) => g.screen === route().a && g.dirty());
  const leaving = (then) => { const g = GUARDS.find((x) => x.screen === route().a && x.dirty()); if (!g) return false; g.ask(then); return true; };
  let here = location.hash;
  window.addEventListener('hashchange', () => {
    const was = here; here = location.hash;
    const to = location.hash, from = was.split('/')[1] || 'home';
    if (from !== route().a && GUARDS.some((g) => g.screen === from && g.dirty())) {
      history.replaceState(null, '', was); here = was;  // stay until the dialog answers
      leaving(() => go(to)); return;
    }
    closeDialog(); render(); $('#main').scrollTop = 0;
    if (from !== route().a && !$('#main').contains(document.activeElement)) {  // another screen: a screen reader hears its heading (plan N16)
      const h1 = $('#main h1'); if (h1) h1.focus({ preventScroll: true });
    }
  });

  /* ---------- a file changed behind the app (docs/ui/editing.md "When the file changes behind the app", APP-25) ----------
     The stamps are read when the window loses focus and again when it comes back; the app's own calls in between
     (a file dialog that then writes) make the check skip, so only someone else's change counts. */
  const RELOAD = [];
  const onDiskChange = (f) => { RELOAD.push(f); };  // each screen drops what it read; may return a promise
  const reloadAll = () => Promise.all(RELOAD.map((f) => f())).then(() => render());
  let stamps = null, disk = null, calls = 0, busy = 0;
  const call = Bridge.call;
  Bridge.call = (name, ...args) => {
    if (name === 'file_stamps') return call(name, ...args);
    calls += 1; busy += 1;
    return call(name, ...args).finally(() => { busy -= 1; if (!busy) setTimeout(watch, 0); });  // a save? (plan G9)
  };
  const projectFile = () => (hasProject() && S.project.file) || null;
  window.addEventListener('blur', () => {
    const file = projectFile(), at = calls, quiet = !busy;
    stamps = null;
    if (file) call('file_stamps', file).then((s) => { stamps = { file, s, at, quiet }; }).catch(() => {});
  });
  window.addEventListener('focus', () => {
    const before = stamps; stamps = null;
    if (!before || !before.quiet || before.at !== calls || projectFile() !== before.file) return;
    call('file_stamps', before.file).then((now) => {
      if (calls !== before.at) return;
      const names = [...new Set(Object.keys({ ...before.s, ...now }).filter((k) => before.s[k] !== now[k]).map((k) => k.split('/').pop()))];
      if (!names.length) return;
      stale();
      if (unsaved()) { disk = { names }; render(); return; }
      reloadAll().then(() => toast(`${diskNames(names)} changed on disk. Reloaded.`, 'refresh'));
    }).catch(() => {});
  });
  const diskNames = (names) => (names.length > 2 ? `${names.slice(0, 2).join(', ')} and ${names.length - 2} more` : names.join(' and '));
  const diskBanner = () => `<div class="disk-banner mb-4">${banner('warn', `<b>${esc(diskNames(disk.names))} changed on disk since you opened ${disk.names.length === 1 ? 'it' : 'them'}.</b> Your unsaved changes are still on this page.`,
    '<button class="btn btn--secondary btn--sm" data-action="disk-reload">Reload (lose my changes)</button><button class="btn btn--secondary btn--sm" data-action="disk-keep">Keep mine (overwrite the file)</button>')}</div>`;
  ACTIONS['disk-reload'] = () => { GUARDS.filter((g) => g.screen === route().a).forEach((g) => g.reset()); disk = null; S.dirty = false; reloadAll().then(() => toast('Reloaded from disk', 'refresh')); };
  ACTIONS['disk-keep'] = () => { disk = null; render(); toast('Your changes stay. Saving writes them over the file.', 'info'); };
  window.addEventListener('hashchange', () => { if (disk && !unsaved()) disk = null; });

  /* ---------- readiness of the open substation (docs/ui/states.md 4, 5.2 and 5.3; plan G9) ----------
     The engine decides it (`readiness` in each run_checks answer); the shell keeps the last answer and says Not
     checked, Checking… or Checks could not run while it has none. The checks run once a substation opens and again
     after every save (decision D1 (a)). A save is any call after which the project's files changed: once the bridge
     is quiet, the Bridge.call wrapper above reads the file stamps (`watch`). So no screen runs the checks itself, and
     an unsaved draft, which writes nothing, changes nothing here. Checks and Build draw from this same answer. */
  const checks = { key: '', state: 'idle', data: null, error: null, slow: false, moved: false };
  let runs = 0, seen = null;  // the newest run; the stamps of the files it checks
  const subKey = () => (S.backend === 'yes' && hasSub() && S.project.real ? `${S.project.file}#${S.sub}` : '');
  const shown = () => { if (['checks', 'build'].includes(route().a)) render(); else { renderNav(); renderStatus(); } };  // conflict C8
  function recheck() {  // resolves once the answer is in
    const key = subKey();
    if (!key) return Promise.resolve();
    const n = ++runs, file = S.project.file;
    if (checks.key !== key) Object.assign(checks, { key, data: null, error: null, moved: false });
    Object.assign(checks, { state: 'loading', slow: false });
    setTimeout(() => { if (n === runs && checks.state === 'loading') { checks.slow = true; shown(); } }, 300);
    call('file_stamps', file).then((s) => { if (n === runs) seen = { key, s: JSON.stringify(s) }; }).catch(() => {});
    return call('run_checks', file, S.sub)
      .then((d) => { if (n === runs) Object.assign(checks, { data: d, error: null }); })
      .catch((err) => { if (n === runs) Object.assign(checks, { data: null, error: err }); })  // the old counts go
      .then(() => { if (n === runs) { Object.assign(checks, { state: 'loaded', slow: false, moved: false }); shown(); } });
  }
  function watch() {
    const key = subKey();
    if (busy || !key || checks.key !== key) return;
    call('file_stamps', S.project.file).then((s) => {
      if (busy || subKey() !== key || (seen && seen.key === key && seen.s === JSON.stringify(s))) return;
      recheck();
    }).catch(() => {});
  }
  /* An endpoint that answers with the checks page (accepting a warning) gives the answer directly. */
  const checked = (page) => { runs += 1; Object.assign(checks, { key: subKey(), state: 'loaded', data: page, error: null, slow: false, moved: false }); };
  const stale = () => { if (!subKey()) return; Object.assign(checks, { data: null, error: null }); recheck(); checks.moved = true; };  // the files changed behind the app
  /* The open substation's readiness, { state, counts }: the engine's, or the shell's own while it has no answer. */
  function readiness() {
    const key = subKey();
    if (!key) return null;
    if (checks.key !== key || checks.state === 'idle') recheck();
    if (checks.slow) return { state: 'checking' };
    if (checks.error) return { state: 'could_not_run' };
    if (!checks.data) return { state: 'not_checked' };
    return checks.data.readiness;
  }
  const READY = { blocked: ['error', 'Blocked', 'bad'], do_not_issue: ['error', 'Do not issue', 'bad'], partly_checked: ['info', 'Partly checked', ''],
    ready: ['check', 'Ready', 'ok'], not_checked: ['help', 'Not checked', ''], checking: ['', 'Checking…', ''], could_not_run: ['error', 'Checks could not run', 'bad'] };
  const MOVED = 'The files changed. The checks run again.';
  const COUNTED = [['errors', 'error', 'error', 'bad'], ['failed', 'failed', 'error', 'bad'], ['warnings', 'warning', 'warn', 'warn'], ['skipped', 'skipped', 'info', '']];
  /* The count line's parts, most serious first, zero counts left out; failed and skipped take no s (states.md 2). */
  const counted = (c) => COUNTED.filter(([k]) => c && c[k]).map(([k, one, ic, cls]) => ({ text: `${c[k]} ${one}${c[k] === 1 || !['error', 'warning'].includes(one) ? '' : 's'}`, ic, cls }));
  const mark = (ic) => (ic ? icon(ic) : '<span class="spinner" aria-hidden="true"></span>');
  /* The status bar's button to Checks (states.md 5.3): the count line, or the readiness word when there is nothing to count. */
  function checksButton() {
    const rd = readiness();
    if (!rd) return '';
    const counts = counted(rd.counts), w = counts.find((x) => x.ic === 'warn');
    const [ic, text, cls] = rd.state === 'ready' ? ['check', `Ready${w ? ` · ${w.text}` : ''}`, 'ok']
      : counts.length ? [counts[0].ic, counts.map((x) => x.text).join(' · '), counts[0].cls] : READY[rd.state];
    const left = GUARDS.filter((g) => g.screen === route().a && g.dirty()).reduce((t, g) => t + g.changes(), 0);
    const tip = rd.state === 'not_checked' && checks.moved ? MOVED
      : left ? `These checks ran on the saved files. ${left} ${left === 1 ? 'change is' : 'changes are'} not saved.` : '';
    return `<a class="status-checks" href="#/checks" aria-label="Checks: ${esc(text.replace(/ · /g, ', '))}. Open Checks."${tip ? ` title="${esc(tip)}"` : ''}><span class="status-checks-mark ${cls}">${mark(ic)}</span>${esc(text)}</a>`;
  }

  /* ---------- keyboard: F6 moves between the rail, the page and the status bar; Ctrl+O opens a project (APP-27) ---------- */
  document.addEventListener('keydown', (e) => {
    if (e.key === 'F6') {
      e.preventDefault();
      const regions = ['#nav', '#main', '#status'].map((x) => $(x)).filter(Boolean), at = regions.findIndex((r) => r.contains(document.activeElement));
      const n = regions.length, next = regions[at < 0 ? (e.shiftKey ? n - 1 : 0) : (at + (e.shiftKey ? n - 1 : 1)) % n];
      const first = next.id === 'main' ? null : next.querySelector('a[href]:not([aria-disabled="true"]), button:not([disabled]), select, input');
      if (!first) next.setAttribute('tabindex', '-1');
      (first || next).focus();
    }
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'o' && !$('#overlay').innerHTML && S.backend !== 'no') {
      e.preventDefault();
      const open = () => ACTIONS['open-project'] && ACTIONS['open-project']();
      if (!leaving(open)) open();
    }
  });

  /* ---------- a form drafted on the page and saved together (docs/ui/editing.md) ----------
     Each field is read on change and checked by the model; the draft holds only what differs from the file.
     o: { prefix (control ids are prefix + key), screen (route), file, label, spec(key) -> [path, kind] or null,
          saved(key), check(path, value) -> Promise of a message, write(path, value) -> Promise of the page, done(page, keys) } */
  function toModel(kind, raw) {  // [value for the file, or null to remove the key; a message when it cannot be read]
    const t = String(raw == null ? '' : raw).trim();
    if (!t) return [null, null];
    if (kind === 'text' || kind === 'choice') return [t, null];
    if (kind === 'bool') return [t === 'true', null];
    if (kind === 'list') return [t.split(/[\s,]+/).filter(Boolean), null];  // e.g. L1,L2 or A,B
    if (kind === 'lines') return [t.split('\n').map((x) => x.trim()).filter(Boolean), null];  // one entry per line
    if (kind === 'int') return /^\d+$/.test(t) ? [Number(t), null] : [null, 'Enter a whole number, for example 2.'];
    if (kind === 'num') return /^-?\d+(\.\d+)?$/.test(t) ? [Number(t), null] : [null, 'Enter a number, for example 1.3.'];
    return /^\d+(\.\d+)?$/.test(t) ? [Math.round(Number(t) * 10) / 1000, null] : [null, 'Enter a percentage, for example 20.'];
  }
  function draftForm(o) {
    const D = { draft: {}, errors: {}, saving: false };
    const n = (x) => Object.keys(x).length;
    D.shown = (key) => (key in D.draft ? D.draft[key] : o.saved(key));
    D.mark = (key, html) => (key in D.draft ? changedField(html) : html);
    D.err = (key) => (D.errors[key] ? esc(D.errors[key]) : '');
    D.dirty = () => n(D.draft) > 0;
    D.reset = () => { D.draft = {}; D.errors = {}; };
    D.set = (key, typed) => {  // a typed value; returns the value for the file, or undefined when it cannot be read
      const sp = o.spec(key), was = o.saved(key);
      if (String(typed).trim() === String(was == null ? '' : was)) { delete D.draft[key]; delete D.errors[key]; return undefined; }
      D.draft[key] = typed;
      const [value, local] = toModel(sp[1], typed);
      if (local) { D.errors[key] = local; return undefined; }
      delete D.errors[key];
      return value;
    };
    D.bar = () => {
      const c = n(D.draft), bad = n(D.errors);
      if (!c && !D.saving) return '';
      return `<div class="savebar${bad ? ' savebar--bad' : ''}" role="region" aria-label="Unsaved changes"><span class="savebar-msg">${D.saving ? '<span class="spinner"></span><b>Saving…</b>' : bad ? fixLine(`${o.prefix}first-bad`, bad) : `<span class="dot dot--warn" aria-hidden="true"></span><b>${c} unsaved change${c === 1 ? '' : 's'}</b> · saved to ${esc(o.file)}`}</span>
        <span class="sp"></span><button class="btn btn--secondary" data-action="${o.prefix}discard" ${D.saving ? 'disabled' : ''}>Discard</button><button class="btn btn--primary" data-action="${o.prefix}save" ${D.saving || bad ? 'disabled' : ''}>${icon('save')}${esc(o.label)} <kbd class="kbd">Ctrl+S</kbd></button></div>`;
    };
    D.apply = (key, typed) => {  // draft a typed value and ask the engine about it, as a field change does
      const sp = o.spec(key), value = D.set(key, typed);
      if (!sp || value == null) return;  // unchanged, unreadable or emptied (removed on save)
      o.check(sp[0], value).then((msg) => {
        if (D.draft[key] !== typed || (D.errors[key] || null) === (msg || null)) return;  // nothing to show
        if (msg) D.errors[key] = msg; else delete D.errors[key];
        renderSoon();
      }).catch(() => {});
    };
    document.addEventListener('change', (e) => {
      const id = e.target.id || '';
      if (!id.startsWith(o.prefix) || route().a !== o.screen) return;
      const key = id.slice(o.prefix.length);
      if (!o.spec(key)) return;
      D.apply(key, e.target.type === 'checkbox' ? String(e.target.checked) : e.target.value);
      renderSoon();
    });
    ACTIONS[o.prefix + 'first-bad'] = () => {  // the first refused field on the page
      const key = Object.keys(D.errors).find((k) => document.getElementById(o.prefix + k)), el = key && document.getElementById(o.prefix + key);
      if (el) { el.scrollIntoView({ block: 'center' }); el.focus(); }
    };
    ACTIONS[o.prefix + 'discard'] = () => { D.reset(); S.dirty = false; render(); toast('Changes discarded', 'undo'); };
    D.save = () => {  // resolves true once every change is written
      const keys = Object.keys(D.draft);
      if (D.saving || !keys.length || n(D.errors)) return Promise.resolve(false);
      D.saving = true; render();
      let page = null;
      const next = (i) => {
        if (i === keys.length) return Promise.resolve();
        const key = keys[i], [path, kind] = o.spec(key);
        return o.write(path, toModel(kind, D.draft[key])[0]).then((r) => { page = r; delete D.draft[key]; return next(i + 1); })
          .catch((err) => { D.errors[key] = err.message; throw err; });
      };
      return next(0).then(() => { toast(`Saved ${keys.length} change${keys.length === 1 ? '' : 's'} to ${o.file}`, 'check'); S.dirty = false; return true; })
        .catch(() => { toast('Not saved: a value was refused. It is marked on the page.', 'error'); return false; })
        .then((ok) => { D.saving = false; if (page) o.done(page, keys); render(); return ok; });
    };
    ACTIONS[o.prefix + 'save'] = () => { D.save(); };
    let then = null;  // where the person was going when the leave dialog opened
    GUARDS.push({ screen: o.screen, dirty: () => D.dirty() && !D.saving, changes: () => n(D.draft), reset: () => D.reset(), ask: (next) => {
      then = next;
      const c = n(D.draft), bad = n(D.errors), why = bad ? `${bad} ${bad === 1 ? 'field needs' : 'fields need'} fixing before you can save.` : '';
      dialog({ title: 'Save the changes first?', body: `<p>You have ${c} unsaved change${c === 1 ? '' : 's'} on this page. They are saved to ${esc(o.file)}.</p>${bad ? `<p class="small leave-why" id="${o.prefix}leave-why">${icon('error')}${esc(why)}</p>` : ''}`,
        actions: `<button class="btn btn--secondary" data-action="close">Keep editing</button><button class="btn btn--secondary" data-action="${o.prefix}leave-discard">Discard changes</button><button class="btn btn--primary" data-action="${o.prefix}leave-save" ${bad ? `disabled aria-describedby="${o.prefix}leave-why" title="${esc(why)}"` : ''}>${icon('save')}Save and leave</button>` });
    } });
    const leave = () => { const t = then; then = null; if (t) t(); };
    ACTIONS[o.prefix + 'leave-discard'] = () => { closeDialog(); D.reset(); S.dirty = false; leave(); };
    ACTIONS[o.prefix + 'leave-save'] = () => { closeDialog(); D.save().then((ok) => { if (ok) leave(); }); };
    document.addEventListener('keydown', (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's' && route().a === o.screen && D.dirty()) {
        e.preventDefault(); if (document.activeElement) document.activeElement.blur(); queueMicrotask(ACTIONS[o.prefix + 'save']);
      }
    });
    return D;
  }

  window.App = { onDiskChange, $, $$, esc, S, ACTIONS, SCREENS, badge, verified, banner, tabs, field, input, select, pageHead, dialog, closeDialog, toast, go, render, renderSoon, setAppInfo, checkList, route, hasProject, hasSub, curProject, curSub, renderStatus, draftForm, rowMenu, derived, changedField, changedCell, fixLine, whereToFix, fix, fixButtons, failure, checks, readiness, recheck, checked, problemText };
  /* plan N10: the control a fix will focus, so Parts opens the row it is in before the page draws */
  window.App.fixTarget = () => (fixing ? fixing.focus : null);
})();
