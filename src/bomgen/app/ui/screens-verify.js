/* Screens: Checks and Build on bomgen.app.api (plan M10d).
   Checks lists the loader's located problems, then the engine's check report. Build writes the workbook
   the way `bomgen build` does. */
(function () {
  const { esc, S, ACTIONS, SCREENS, badge, banner, field, input, pageHead, dialog, closeDialog, toast, $ } = App;
  const real = () => S.backend === 'yes' && S.project && S.project.real && S.sub;
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  const editable = (html) => html.replace('data-dirty="1"', 'data-dirty="0"');
  const tail = (file) => String(file).split(/[\\/]/).slice(-2).join('/');
  /* A path wraps only after its separators. */
  const breakable = (path) => esc(path).replace(/([\\/])/g, '$1<wbr>');
  const kb = (n) => `${Math.max(1, Math.round(n / 1024))} KB`;
  const CHECKS = {
    sfp_slots: 'SFPs fit the port plans', dc_main: 'Main MCB covers the feed current', airflow: 'Fans cover the heat load',
    line_up: 'Line-up airflow', natural_convection: 'Natural convection', di_capacity: 'Digital inputs cover the hardwired points',
    library_version: 'Library version', branch_mcb: 'Branch MCB covers the device', dc_float: 'Rated for the battery float voltage',
    part_number: 'Part number on the BOM', external_ac: 'AC loose loads left out of the totals', l2_link: 'Link to the L2 switch', external_link: 'External link',
    duplicate_tag: 'Unique device tags', untagged_device: 'Devices carry a tag', document_number_placeholder: 'Document number typed',
    part_source: 'Power and inrush from a source', vendor_list: 'Parts on the vendor list', part_state: 'Parts released, not draft or obsolete',
    design_basis: 'Design basis', override: 'Overrides',  // ADR 0040
    supply: 'Parts take the station supply',  // plan M119
    sfp_choice: 'SFP choices in use',
    ac_main: 'Incoming AC MCB above its branches',
    sfp_make: 'SFPs of the host make',  // plan M121
    commodity_role: 'Cable manager and serial cable named in the library',  // plan N14
    fibre_cores: 'Patch panel cores cover the fibre links',  // plan N20
  };
  const open = (i) => i.status === 'warn' && !i.accepted;  // ADR 0036: an accepted warning is not open
  /* ADR 0040: a risky override warns until it has a reason; the reason is edited where the override is listed. */
  const reasonable = (i) => i.check === 'override' && (open(i) || !!(i.values && i.values.reason));

  /* One cached answer per (project file, substation id); a save, a change on disk and a build as issued reload it. */
  function cache(name, call) {
    const c = cache[name] || (cache[name] = { key: '', state: 'idle', data: null, error: null });
    const key = `${S.project.file}#${S.sub}`;
    if (c.key !== key) Object.assign(c, { key, state: 'idle', data: null, error: null });
    if (c.state === 'idle') {
      c.state = 'loading';
      const current = () => c.key === key;
      call().then((d) => { if (current()) { c.data = d; c.error = null; } }).catch((err) => { if (current()) { c.error = err; if (c.data) toast(err.message, 'error'); } })  // with no answer, the failure block says it (plan G2)
        .then(() => { if (current()) { c.state = 'loaded'; App.render(); } });
    }
    return c.state === 'loaded' || c.data ? c : null;  // a reload keeps showing the last answer
  }
  const reload = (name) => { if (cache[name]) cache[name].state = 'idle'; };
  App.onDiskChange(() => reload('target'));
  /* Plan G9: the checks are the shell's one answer, the one the rail and the status bar show; it runs them. */
  cache.checks = App.checks;
  /* Plan G2: while the cache holds an error the failure block stands in for the page, also while it retries. */
  const waiting = (title, c, lede, failed) => `<div class="page">${c && c.error ? pageHead(title) + App.failure({ ...failed, error: c.error, cache: c }) : pageHead(title, lede)}</div>`;

  /* ---------- Checks ---------- */
  let level = 'all'; let levelKey = ''; let running = false;
  SCREENS.checks = () => {
    if (!real()) return `<div class="page">${pageHead('Checks')}<div class="empty"><b>Open a substation first.</b></div></div>`;
    App.readiness();  // runs the checks when there is no answer for these files
    const c = App.checks;
    if (!c.data) return waiting('Checks', c, 'Loading the files and running the checks…', { title: 'Checks could not run', doing: 'running the checks', checks: false });
    if (levelKey !== c.key) { level = 'all'; levelKey = c.key; }  // each substation opens on every problem
    const rows = checkRows(c.data), passed = rows.filter((r) => r.state === 'pass').length;
    const counts = Object.fromEntries(FILTERS.map(([k, , s]) => [k, s ? rows.filter((r) => r.state === s).length : rows.length - passed]));
    if (!counts[level]) level = 'all';
    const shown = rows.filter((r) => (level === 'all' ? r.state !== 'pass' : r.state === FILTERS.find(([k]) => k === level)[2]));
    const busy = running || c.slow;  // docs/ui/states.md 5.1 Checking: the page keeps the last answer
    const empty = !rows.length ? 'The engine has nothing to check in this substation yet.' : `Nothing to read.${passed ? ` ${plural(passed, 'check')} passed.` : ''}`;
    return `<div class="page">${pageHead('Checks', 'Problems in the input files and the engine\'s own checks on the result.',
      `<button class="btn btn--secondary" data-action="checks-rerun" ${busy ? 'aria-busy="true" disabled' : ''}>${busy ? '<span class="spinner"></span>Checking…' : icon('refresh') + 'Run checks again'}</button>`)}
      ${checksBanner(c.data.readiness)}
      <div class="toolbar vf-mt-5"><h2>Checks</h2>
        ${!rows.length ? '' : FILTERS.filter(([k]) => counts[k]).map(([k, t]) => `<button class="chip" aria-pressed="${level === k}" data-action="checks-level" data-v="${k}">${t} ${counts[k]}</button>`).join('')}</div>
      ${!shown.length ? `<p class="muted">${empty}</p>` : `<div class="table-wrap"><table class="table"><thead><tr><th class="vf-w-112">State</th><th>Item</th><th>What it found</th><th class="vf-w-170"><span class="sr-only">Action</span></th></tr></thead><tbody>
        ${shown.map(checkRow).join('')}</tbody></table></div>
        ${level === 'all' && passed ? `<p class="muted small">${plural(passed, 'check')} passed.</p>` : ''}`}
      ${unusedTable(c.data.unused || [])}</div>`;
  };
  /* docs/ui/states.md sections 2 and 5.1 (polish-v07 C1 to C4): the loader's problems and the engine's checks in one
     table, by state, each named by its label and where it is, never by a key, a file or a panel id. */
  const STATES = {
    error: ['bad', 'Error', 'error', 'Blocks the build'], fail: ['bad', 'Failed', 'error', 'Do not issue'], warn: ['warn', 'Warning', 'warn', ''],
    accepted: ['info', 'Accepted', 'check', ''], skipped: ['plain', 'Skipped', 'info', ''], not_checked: ['plain', 'Not checked', 'help', ''], pass: ['ok', 'Passed', 'check', ''],
  };
  const ORDER = ['error', 'fail', 'warn', 'accepted', 'skipped', 'not_checked', 'pass'];
  const FILTERS = [['all', 'All'], ['errors', 'Errors', 'error'], ['failed', 'Failed', 'fail'], ['warnings', 'Warnings', 'warn'], ['skipped', 'Skipped', 'skipped'], ['accepted', 'Accepted', 'accepted'], ['passed', 'Passed', 'pass']];
  /* An engine item's two lines: what is checked, then its panel and, when no label says it, its subject. */
  const itemName = (i) => i.label || CHECKS[i.check] || i.check;
  const subjectOf = (i) => (i.label ? '' : i.subject_name || i.subject);  // ADR 0045: the name, else the key
  const itemWhere = (i) => [i.panel_name, subjectOf(i)].filter(Boolean).join(' · ');
  const named = (...parts) => parts.filter(Boolean).join(', ');
  /* polish-v07 N11.28: one line for a dialog, "PSA Cabinet - 001 · Main MCB rating" */
  const itemLine = (i) => [i.panel_name, itemName(i), subjectOf(i)].filter(Boolean).join(' · ');
  function checkRows(d) {
    const rows = d.problems.map((p, n) => {
      const to = App.whereToFix(p).label, what = named(p.label, p.where);  // no accessible name that names nothing
      return { state: p.level === 'error' ? 'error' : 'warn', item: p.label || p.where || 'Input files', where: p.label && p.where !== p.label ? p.where : '', message: App.problemText(p),
        action: `<button class="btn btn--secondary btn--sm" data-action="checks-goto" data-i="${n}"${what ? ` aria-label="${esc(`${to}: ${what}`)}"` : ''}>${esc(to)}</button>` };
    });
    /* polish-v07 N11.14: a stopped run says so in words. The engine's own text stays under it, as it often
       names what to fix ("busbar 'x' is not in the library catalogue"), and goes with Copy details. */
    const copy = d.engine.detail ? '<button class="btn btn--ghost btn--sm" aria-label="Copy details: Engine checks" data-action="checks-copy">Copy details</button>' : '';
    if (!d.engine.run) rows.push({ state: 'not_checked', item: 'Engine checks', where: '', message: d.engine.reason, sub: d.engine.detail || '', action: copy });
    else d.engine.items.forEach((i, n) => rows.push({ state: i.accepted ? 'accepted' : i.status, item: itemName(i), where: itemWhere(i), message: i.message, sub: i.accepted ? `Accepted: ${i.accepted}` : '', action: itemActions(i, n) }));
    return rows.map((r, n) => ({ ...r, n })).sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state) || a.n - b.n);
  }
  function checkRow(r) {
    const [kind, word, ic, sub] = STATES[r.state] || STATES.not_checked;
    return `<tr><td class="vf-state">${badge(kind, word, ic)}${sub ? `<span class="cell-sub">${sub}</span>` : ''}</td>
      <td class="wrap vf-top"><span class="vf-item">${esc(r.item)}</span>${r.where ? `<span class="cell-sub">${esc(r.where)}</span>` : ''}</td>
      <td class="wrap vf-top">${esc(r.message)}${r.sub ? `<span class="cell-sub">${esc(r.sub)}</span>` : ''}</td>
      <td class="vf-act">${r.action}</td></tr>`;
  }
  /* polish-v07 C10: each action's accessible name adds the item and where it is. */
  function itemActions(i, n) {
    const what = named(itemName(i), itemWhere(i)), aria = (text) => `aria-label="${esc(`${text}: ${what}`)}"`;
    const assumed = i.check === 'design_basis' && !!(i.values && i.values.assumed);  // states.md 6.5: confirming the value is the fix, so no Accept…
    const go = i.status === 'skipped' || assumed ? 'Go to Design basis' : 'Go to the field';  // plan G13, docs/ui/states.md 6.3
    const field = i.values && i.values.field ? `<button class="btn btn--secondary btn--sm" ${aria(go)} data-action="checks-field" data-loc="${esc(i.values.field)}">${go}</button>` : '';
    const reason = i.values && i.values.reason ? 'Edit the reason…' : 'Give a reason…';
    const own = reasonable(i) ? `<button class="btn btn--ghost btn--sm" ${aria(reason)} data-action="checks-reason" data-i="${n}">${reason}</button>`
      : open(i) && !assumed ? `<button class="btn btn--ghost btn--sm" ${aria('Accept…')} data-action="checks-accept" data-i="${n}">Accept…</button>` : '';
    return field && own ? `<div class="stack vf-gap-4">${field}${own}</div>` : field || own;
  }
  /* docs/ui/states.md 5.1: the readiness line, in the engine's state */
  function checksBanner(r) {
    const n = r.counts;
    if (r.state === 'blocked') return banner('bad', `<b>${plural(n.errors, 'error')} ${n.errors === 1 ? 'blocks' : 'block'} the build.</b> Fix ${n.errors === 1 ? 'it' : 'them'} below; the checks run again when you save.`);
    if (r.state === 'do_not_issue') return banner('bad', `<b>${plural(n.failed, 'check')} failed. Do not issue.</b> You can still build a draft.`, '<a class="btn btn--secondary btn--sm" href="#/build">Go to Build</a>');
    if (r.state === 'partly_checked') return banner('info', `<b>${plural(n.skipped, 'check')} skipped.</b> The others passed or are listed below. A skipped check says what it needs.`);
    return banner('ok', `<b>Ready.</b> No errors, no failed checks.${n.warnings ? ` ${plural(n.warnings, 'warning')} to read first.` : ''}`, '<a class="btn btn--primary btn--sm" href="#/build">Go to Build</a>');
  }
  /* ADR 0036: an acceptance no warning matches any more stays listed until removed; polish-v07 C12: by its Item. */
  const unusedTable = (list) => (!list.length ? '' : `<div class="toolbar vf-mt-6"><h2>Unused acceptances</h2></div>
    <p class="muted small">No warning matches these any more. They stay in the file until you remove them.</p>
    <div class="table-wrap vf-mt-3"><table class="table"><thead><tr><th>Item</th><th>Reason</th><th class="vf-w-110"><span class="sr-only">Action</span></th></tr></thead><tbody>
      ${list.map((a) => `<tr><td class="wrap">${esc(CHECKS[a.check] || a.check)}${itemWhere(a) ? `<span class="cell-sub">${esc(itemWhere(a))}</span>` : ''}</td><td class="wrap">${esc(a.reason)}</td><td><button class="btn btn--ghost btn--sm btn--del" aria-label="${esc(`Remove: ${named(CHECKS[a.check] || a.check, itemWhere(a))}`)}" data-action="checks-unaccept" data-i="${a.index}">${icon('trash')}Remove</button></td></tr>`).join('')}</tbody></table></div>`);
  const rechecked = (page) => { App.checked(page); reload('target'); App.render(); };
  ACTIONS['checks-accept'] = (el) => {
    const i = cache.checks.data.engine.items[+el.dataset.i];
    dialog({ title: 'Accept this warning?', body: `<div class="form"><p>${esc(itemLine(i))}: ${esc(i.message)}</p>
      ${field('Reason', editable(input('ac-reason', '', { placeholder: 'For example, agreed with the client on 2026-11-03' })), 'Saved with the substation and copied into the next issue record. The warning then no longer counts as open.')}
      ${field('Accepted by', editable(input('ac-by', '', { placeholder: 'Optional' })))}<div id="ac-err"></div></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="checks-accept-do" data-i="${el.dataset.i}">Accept warning</button>` });
    setTimeout(() => { const n = $('#ac-reason'); if (n) n.focus(); }, 0);
  };
  ACTIONS['checks-accept-do'] = (el) => {
    const i = cache.checks.data.engine.items[+el.dataset.i];
    Bridge.call('accept_warning', S.project.file, S.sub, i.check, i.panel_id, i.subject, $('#ac-reason').value, $('#ac-by').value || null)
      .then((page) => { closeDialog(); rechecked(page); toast('Warning accepted'); })
      .catch((e) => { const n = $('#ac-err'); if (n) n.innerHTML = banner('bad', esc(e.message)); });
  };
  ACTIONS['checks-reason'] = (el) => {
    const i = cache.checks.data.engine.items[+el.dataset.i];
    dialog({ title: 'Why this override?', body: `<div class="form"><p>${esc(itemLine(i))}: ${esc(i.message)}</p>
      ${field('Reason', editable(input('or-reason', (i.values && i.values.reason) || '', { placeholder: 'For example, the client feeds this panel at 6 A' })), 'Saved beside the override and printed on the Revision History sheet of the next issue. Empty removes it.')}<div id="or-err"></div></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="checks-reason-do" data-i="${el.dataset.i}">Save reason</button>` });
    setTimeout(() => { const n = $('#or-reason'); if (n) n.focus(); }, 0);
  };
  ACTIONS['checks-reason-do'] = (el) => {
    const i = cache.checks.data.engine.items[+el.dataset.i];
    Bridge.call('set_override_reason', S.project.file, S.sub, i.panel_id, i.subject, $('#or-reason').value)
      .then((page) => { closeDialog(); rechecked(page); toast('Reason saved'); })
      .catch((e) => { const n = $('#or-err'); if (n) n.innerHTML = banner('bad', esc(e.message)); });
  };
  ACTIONS['checks-unaccept'] = (el) => Bridge.call('remove_acceptance', S.project.file, S.sub, +el.dataset.i)
    .then((page) => { rechecked(page); toast('Acceptance removed', 'trash'); }).catch((e) => toast(e.message, 'error'));
  /* Plan M54: a design basis item leads to its field on Settings › Design basis. */
  ACTIONS['checks-field'] = (el) => { App.fix({ file: 'substation.yaml', location: el.dataset.loc }); };
  ACTIONS['checks-level'] = (el) => { level = el.dataset.v; App.render(); };
  ACTIONS['checks-rerun'] = () => {
    running = true; reload('target');
    App.recheck().then(() => { running = false; toast('Checks finished'); App.render(); });
    App.render();
  };
  ACTIONS['checks-goto'] = (el) => {
    App.fix(cache.checks.data.problems[+el.dataset.i]);
  };
  ACTIONS['checks-copy'] = () => {
    const e = cache.checks.data.engine, text = `${e.reason}\n${e.detail}`;
    const fallback = () => { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); };
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).catch(fallback).then(() => toast('Copied'));
  };

  /* ---------- Build ---------- */
  const B = { state: 'ready', result: null, error: null, name: null, folder: null, compare: false, previous: '', open: true, issue: null, recheck: false };
  /* Plan G11: the last result stands only while the inputs are the ones it was built from (the engine's
     fingerprint, `inputs`). After a change on disk, a save here or a visit to another screen, it stays hidden
     until the inputs are read again. Returns whether the result may be shown. */
  function settle(c) {
    if (c.state === 'loaded') {
      if (B.state === 'done' && B.result.inputs !== c.data.inputs) Object.assign(B, { state: 'ready', result: null });
      B.recheck = false;
    }
    return B.state !== 'done' || !B.recheck;
  }
  App.onDiskChange(() => { B.recheck = true; });
  window.addEventListener('hashchange', () => { if (App.route().a === 'build' && cache.target && cache.target.state === 'loaded') { B.recheck = true; reload('target'); App.render(); } });
  SCREENS.build = () => {
    if (!real()) return `<div class="page">${pageHead('Build')}<div class="empty"><b>Open a substation first.</b></div></div>`;
    const c = cache('target', () => Bridge.call('build_target', S.project.file, S.sub));
    if (!c || !c.data) return waiting('Build', cache.target, 'Reading the substation…', { title: 'Could not read the substation for the build', doing: 'reading the substation for the build' });
    const t = c.data;
    if (B.key !== c.key) Object.assign(B, { key: c.key, state: 'ready', result: null, error: null, name: t.file_name || '', auto: t.file_name, folder: t.folder, compare: false, previous: '' });
    if (B.auto !== t.file_name) { if (B.name === B.auto) B.name = t.file_name || ''; B.auto = t.file_name; }  // M170: a new rev renames the file, unless another name was typed
    const warnings = t.problems.filter((p) => p.level === 'warning').length + t.flags;
    const r = App.readiness(), errors = r.state === 'blocked' ? r.counts.errors : 0;  // plan G9: the rail's answer
    const busy = B.state === 'building', shown = settle(c), head = readinessLine(r);
    const line = [issueLine(t), assumedLine(App.checks.data)].filter(Boolean).join(' ');
    let result = '';
    if (busy) result = `<div class="stack vf-busy"><h3>Building…</h3><div class="progress progress--busy" role="progressbar" aria-label="Build progress"><i></i></div>
      <p class="muted small">Loading the inputs, running the engine, building the sheets, then writing the workbook. This takes a few seconds.</p></div>`;
    if (B.state === 'open') result = banner('bad', `<b>The file could not be written.</b> <span class="mono">${esc(B.name)}</span> is open in another program, such as Excel. Close it there and try again, or save under a different name.`,
      '<div class="row row--nowrap"><button class="btn btn--primary btn--sm" data-action="build-run">Try again</button><button class="btn btn--secondary btn--sm" data-action="build-rename">Save as new name</button></div>');
    if (B.state === 'failed') {  // M151: an engine stop is the sentence in words, then the engine's own text on its next line
      const m = B.error.message, cut = B.error.kind === 'engine' ? m.indexOf('\n') : -1;
      result = cut < 0 ? banner('bad', `<b>The workbook was not written.</b> ${esc(m)}`)
        : banner('bad', `<b>The workbook was not written.</b> ${esc(m.slice(0, cut))}<div class="small muted">${esc(m.slice(cut + 1))}</div>`, '<button class="btn btn--ghost btn--sm" data-action="build-copy">Copy details</button>');
    }
    if (B.state === 'done' && shown) result = done(B.result);
    return `<div class="page">${pageHead('Build', 'Write this substation\'s workbook once the checks are clear.')}
      ${head ? `<div id="b-readiness">${head}</div>` : ''}
      ${line ? `<p class="build-issue-line" aria-live="polite">${line}</p>` : ''}
      <div class="build-grid${head ? ' build-grid--after' : ''}">
      <div>
        <div class="form vf-form">
          ${field('File name', editable(input('b-name', B.name, { mono: true })), t.file_name ? (B.name === t.file_name ? 'From the pattern in Settings → Output.' : `The pattern in Settings → Output gives <span class="mono">${esc(t.file_name)}</span>.`) : 'The pattern in Settings → Output gives the name once the files load.')}
          ${field('Save in', `<div class="row row--nowrap">${editable(input('b-dir', B.folder, { mono: true }))}<button class="btn btn--secondary" data-action="build-folder">Browse…</button></div>`)}
          <div class="field" role="group" aria-labelledby="b-saved-label" aria-describedby="b-saved-note"><span class="label" id="b-saved-label">Optional sheets</span><span class="help" id="b-saved-note">Saved with this substation: every build includes these</span><div class="stack">
            <label class="switch"><input type="checkbox" id="b-summary" data-action="build-summary" data-dirty="0" ${t.include.includes('summary_bom') ? 'checked' : ''}>Add a Summary BOM sheet: every part totalled by ordering code, with where it is used</label>
            <label class="switch"><input type="checkbox" id="b-notes" data-action="build-notes" data-dirty="0" ${t.include.includes('notes') ? 'checked' : ''}>Add a Notes sheet: every row's note, which the BOM sheets never print</label>
            <label class="switch"><input type="checkbox" id="b-ieds" data-action="build-ieds" data-dirty="0" ${t.include.includes('ied_schedule') ? 'checked' : ''}>Add an IED Schedule sheet: the schedule's rows and ports per side, when Parts has a schedule</label></div></div>
          <div class="field" role="group" aria-labelledby="b-once-label" aria-describedby="b-once-note"><span class="label" id="b-once-label">This build</span><span class="help" id="b-once-note">This build only: not remembered</span><div class="stack"><label class="switch"><input type="checkbox" id="b-compare" data-action="build-compare" data-dirty="0" ${B.compare ? 'checked' : ''}>Highlight cells changed since the previous issue</label>
            ${record(t.issue.record)}
            <div class="row vf-indent"><input class="input input--mono vf-previous" id="b-previous" placeholder="Choose the previous issue (.xlsx)" value="${esc(B.previous.split(/[\\/]/).pop())}" title="${esc(B.previous)}" readonly ${B.compare ? '' : 'disabled'}><button class="btn btn--secondary btn--sm" data-action="build-previous" ${B.compare ? '' : 'disabled'}>Browse…</button></div>
            <label class="switch"><input type="checkbox" id="b-open" data-action="build-open-toggle" data-dirty="0" ${B.open ? 'checked' : ''}>Open the workbook when it is written</label></div></div>
        </div>
        ${buttons(t, errors, busy)}
        <div class="vf-mt-5" aria-live="polite">${result}</div>
      </div>
      <aside><h3>This workbook contains</h3>${t.sheets ? `<ul class="checklist vf-mt-3">${t.sheets.map((s) => `<li>${icon('preview')}<span>${s.cabinet ? `Sheet ${esc(s.name)}: ${esc(s.cabinet)}` : esc(s.name)}</span></li>`).join('')}</ul>` : '<p class="muted small vf-mt-2">The sheets are listed once the files load without errors.</p>'}
        <dl class="kv vf-kv"><dt>Library</dt><dd>${esc(t.library.name)} ${esc(t.library.version)}</dd><dt>Revision</dt><dd>${esc(t.revision || '—')}${t.issue.refusal ? ' (issued)' : ''}</dd><dt>Warnings</dt><dd>${warnings ? `${warnings} (do not block)` : 'None'}</dd></dl></aside></div></div>`;
  };
  /* Plan G9, docs/ui/states.md 5.5: the readiness line, from the same answer as Checks and the rail. */
  function readinessLine(r) {
    const n = r.counts || {}, to = '<a class="btn btn--secondary btn--sm" href="#/checks">Open Checks</a>';
    if (r.state === 'could_not_run') return App.failure({ title: 'Checks could not run', doing: 'running the checks', error: App.checks.error, cache: App.checks });
    if (r.state === 'blocked') return banner('bad', `<b>${plural(n.errors, 'error')} ${n.errors === 1 ? 'blocks' : 'block'} the build.</b> Fix ${n.errors === 1 ? 'it' : 'them'} under Checks, then come back.`, to);
    if (r.state === 'do_not_issue') return banner('bad', `<b>${plural(n.failed, 'check')} failed. Do not issue.</b> You can build a draft; Build as issued… will refuse.`, to);
    if (r.state === 'partly_checked') return banner('info', `<b>${plural(n.skipped, 'check')} skipped.</b> Build a draft to read the full report.`, to);
    if (r.state === 'not_checked') return banner('info', '<b>Not checked yet.</b> The build runs its own check report.', to);
    if (r.state === 'checking') return banner('info', '<b>Checking…</b>', to);
    return '';  // Ready: the issue line says the rest
  }
  /* Plan G11, docs/ui/states.md 5.5: the issue line, worded from the engine's facts. */
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  const day = (iso) => { const [y, m, d] = iso.split('-'); return `${+d} ${MONTHS[m - 1]} ${y}`; };
  function issueLine(t) {
    const i = t.issue, rev = `Rev ${esc(t.revision)}`;
    if (!t.revision) return '';
    if (i.issued) return `${rev} was issued on ${day(i.issued.date)}.${i.edited ? ' This substation was edited since.' : i.edited === false ? ' Nothing has changed since.' : ''}`;
    if (i.last) return `${rev}, not issued yet. Last issued: Rev ${esc(i.last.rev)}, ${day(i.last.date)}.`;
    return `${rev}. Not issued yet.`;
  }
  /* docs/ui/states.md 5.5 and 6.5 (plan N8): the design values the app filled in and nobody confirmed, counted by the
     Checks answer's design basis warning. It informs; a warning never blocks an issue. */
  const assumedLine = (d) => {
    const i = d && d.engine.run ? d.engine.items.find((x) => x.check === 'design_basis' && x.status === 'warn' && x.values && x.values.assumed) : null;
    return i ? `${plural(i.values.assumed, 'design value')} ${i.values.assumed === 1 ? 'is' : 'are'} still assumed.` : '';
  };
  /* Plan G11: each build says on the page what it does; a button that cannot be used says why beside it.
     polish-v07 L1.11: when blocked, the readiness banner says why, and the buttons are described by it. */
  function buttons(t, errors, busy) {
    const blocked = errors > 0, why = blocked ? ' b-readiness' : '';
    const does = t.issue.refusal ? `Rev ${esc(t.revision)} is already issued. Start the next revision to issue again.`
      : `Writes the workbook, then records ${t.revision ? `Rev ${esc(t.revision)}` : 'the register\'s revision'} as issued.`;
    return `<div class="build-actions">
      <button class="btn btn--primary" data-action="build-run" aria-describedby="b-draft-does${why}" ${blocked || busy ? 'disabled' : ''} ${busy ? 'aria-busy="true"' : ''}>${busy ? '<span class="spinner"></span>Building…' : icon('build') + 'Build a draft'}</button>
      <span class="muted small" id="b-draft-does">Writes the workbook to check or share. Nothing is recorded.</span>
      <button class="btn btn--secondary" data-action="build-issue" aria-describedby="b-issue-does${why}" ${blocked || busy || t.issue.refusal ? 'disabled' : ''} id="b-issue">Build as issued…</button>
      <span class="muted small" id="b-issue-does">${does}</span>${t.issue.refusal ? `
      <button class="btn btn--secondary" data-action="build-next-rev" aria-describedby="b-next-does" ${busy ? 'disabled' : ''} id="b-next-rev">Start the next revision…</button>
      <span class="muted small" id="b-next-does">Sets a new revision and issue date on each document of this substation.</span>` : ''}</div>`;
  }
  /* Plan G10, docs/ui/states.md 6.1: a failed check makes the result a red alert with the failures first. */
  function done(r) {
    const failed = r.checks.failed_count, notPass = r.checks.items.filter((i) => i.status !== 'pass');
    const toRead = failed ? notPass.filter((i) => i.status !== 'fail') : notPass;  // the failures are listed under the banner
    const changes = r.revisions ? r.revisions.changes.length : null;
    const facts = `<div class="small muted">${kb(r.size)} · ${plural(r.sheets.length, 'sheet')}${changes !== null ? ` · ${plural(changes, 'change')} marked since the previous issue` : ''}</div>`;
    const line = (i) => `<li class="${i.status === 'fail' ? 'bad' : ''}">${icon(i.status === 'fail' ? 'error' : i.status === 'skipped' ? 'info' : 'warn')}<span>${esc([i.panel_name, i.label || CHECKS[i.check] || i.check, i.label ? '' : i.subject_name || i.subject].filter(Boolean).join(' · '))}: ${esc(i.message)}</span></li>`;  // polish-v07 C13
    const head = failed
      ? `${banner('bad', `<b>Written with ${plural(failed, 'failed check')}. Do not issue.</b>${r.not_issued ? ` ${esc(r.not_issued)}` : ''} It was not opened because checks failed.${facts}`,
        '<div class="row row--nowrap"><button class="btn btn--secondary btn--sm" data-action="build-show">Show in folder</button><button class="btn btn--secondary btn--sm" data-action="build-open">Open workbook</button></div>')}
        <ul class="checklist build-failures">${r.checks.items.filter((i) => i.status === 'fail').map(line).join('')}</ul>`
      : banner('ok', `${r.issued ? `<b>Rev ${esc(r.issued.rev)} issued.</b> The next build compares with it.` : '<b>Draft written.</b>'}${facts}`,
        '<div class="row row--nowrap"><button class="btn btn--primary btn--sm" data-action="build-open">Open workbook</button><button class="btn btn--secondary btn--sm" data-action="build-show">Show in folder</button></div>');
    return `${head}
      <p class="mono small path-line">${breakable(r.path)}</p>
      <div class="row vf-gap-2"><button class="btn btn--secondary btn--sm" data-action="build-pdf">Export PDF…</button><button class="btn btn--ghost btn--sm" data-action="build-summary-csv">Export summary as CSV</button></div>
      ${r.record_warning ? banner('warn', `<b>Not compared with the recorded issue.</b> ${esc(r.record_warning)}`) : ''}
      <div class="stack vf-mt-4"><h3>Check report</h3>
        <p class="muted small">${plural(r.checks.items.length, 'check')}: ${r.checks.items.length - notPass.length} passed${notPass.length ? `, ${notPass.length} to read` : ''}. Saved next to the workbook as <span class="mono">.checks.json</span>.</p>
        ${toRead.length ? `<ul class="checklist">${toRead.slice(0, 6).map(line).join('')}</ul>${toRead.length > 6 ? '<a href="#/checks">All of them under Checks</a>' : ''}` : ''}</div>`;
  }
  const keep = () => { const n = $('#b-name'), d = $('#b-dir'); if (n) B.name = n.value.trim(); if (d) B.folder = d.value.trim(); };
  /* ADR 0036: with no previous issue chosen, the build compares with the latest recorded issue. */
  function record(r) {
    if (!r) return '';
    if (r.warning) return `<div class="vf-indent">${banner('warn', esc(r.warning))}</div>`;
    return `<p class="muted small vf-indent">Without a choice here, the build compares with Rev ${esc(r.rev)} as issued: <span class="mono">${esc(r.file)}</span>.</p>`;
  }
  function build(replace = false, issue = B.issue) {
    keep();
    B.state = 'building'; B.issue = issue; App.render();
    Bridge.call('build_workbook', S.project.file, S.sub, B.folder, B.name, B.compare && B.previous ? B.previous : null, replace, issue || null)
      .then((r) => {
        Object.assign(B, { state: 'done', result: r, issue: null });  // an issue writes the register: the shell sees it (plan G9)
        if (!r.checks.failed_count) toast(r.issued ? `Rev ${r.issued.rev} issued` : 'Draft written');  // a failed check: the alert says it
        if (r.issued) { reload('target'); App.preview.reload(); }
        if (B.open && !r.checks.failed_count) Bridge.call('open_file', r.path).catch((err) => toast(err.message, 'error'));
      })
      .catch((err) => {
        if (err.kind === 'file_exists') { B.state = 'ready'; confirmReplace(); return; }
        B.issue = null;
        Object.assign(B, { state: err.kind === 'file_open' ? 'open' : 'failed', error: err });
      })
      .then(() => App.render());
  }
  function confirmReplace() {
    dialog({ title: 'Replace the workbook?', body: `<p><span class="mono">${esc(B.name)}</span> is already in <span class="mono">${esc(B.folder)}</span>. Building replaces it.</p>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="build-replace">Replace</button>' });
  }
  ACTIONS['build-run'] = () => { if (B.compare && !B.previous) { toast('Choose the previous issue first, or turn highlighting off.', 'warn'); return; } build(false, null); };
  ACTIONS['build-replace'] = () => { closeDialog(); build(true); };
  ACTIONS['build-issue'] = () => {
    if (B.compare && !B.previous) { toast('Choose the previous issue first, or turn highlighting off.', 'warn'); return; }
    keep();
    const t = cache.target.data;
    // plan M79: read what this issue changes before it is written
    Bridge.call('issue_changes', S.project.file, S.sub, B.compare && B.previous ? B.previous : null)
      .then((c) => issueDialog(t, c)).catch((err) => toast(err.message, 'error'));
  };
  const KIND = { added: 'Added', changed: 'Changed', removed: 'Removed', marked: 'Marked' };
  function changeList(c) {
    const since = c.previous ? `since <span class="mono">${esc(c.previous)}</span>` : 'with no previous issue to compare with';
    if (!c.rows.length) return `<p class="muted small">No changes ${since}, and no row is marked as revised.</p>`;
    const rows = c.rows.map((r) => `<tr><td>${KIND[r.kind]}</td><td>${esc(r.sheet)}</td><td class="mono vf-nowrap">${esc(r.tag || '')}</td><td class="wrap">${esc(r.description || '')}</td><td class="wrap">${esc(r.detail || '')}</td></tr>`).join('');
    return `<p class="small"><b>${plural(c.rows.length, 'row')} to review</b>: the changes ${since}, then the rows marked as revised.</p>
      <div class="table-wrap vf-changes"><table class="table"><thead><tr><th>Change</th><th>Sheet</th><th>Tag</th><th>Description</th><th>Columns or reason</th></tr></thead><tbody>${rows}</tbody></table></div>`;
  }
  function issueDialog(t, c) {
    const assumed = assumedLine(App.checks.data);
    dialog({ title: `Build Rev ${esc(t.revision)} as issued`, body: `<div class="form"><p>Builds the workbook, then records Rev ${esc(t.revision)} with today's date, the file's fingerprint and the names in the register. Nothing is recorded if a check fails.</p>
      ${changeList(c)}
      ${assumed ? `<p class="small">${assumed}</p>` : ''}
      ${field('Description', editable(input('bi-desc', '', { placeholder: 'For example, Issued for approval' })), 'Printed on the Revision History sheet.')}<div id="bi-err"></div></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="build-issue-do">Build as issued</button>' });
    setTimeout(() => { const n = $('#bi-desc'); if (n) n.focus(); }, 0);
  }
  ACTIONS['build-issue-do'] = () => {
    const text = $('#bi-desc').value.trim();
    if (!text) { $('#bi-err').innerHTML = banner('bad', 'Describe the issue, for example Issued for approval.'); return; }
    closeDialog(); build(false, text);
  };
  /* M170, gap-closure N15: Start the next revision… gives each document of the substation a new revision and one
     issue date in one write, so Build as issued… can record again. The engine says what comes after a revision
     (null: the engineer types it) and refuses a revision already issued; Undo writes the register back. */
  let NR = null;
  function nextRevBody(d) {
    const rows = d.documents.map((x, i) => `<tr><td>${x.name !== x.doc_no ? `${esc(x.name)}<div class="small muted mono">${esc(x.doc_no)}</div>` : `<span class="mono">${esc(x.doc_no)}</span>`}</td><td class="mono">${esc(x.rev)}</td><td class="mono vf-nowrap">${esc(x.issue_date)}</td>
      <td><label class="sr-only" for="nr-rev-${i}">New revision, ${esc(x.name)}</label>${editable(input(`nr-rev-${i}`, x.next || '', { mono: true, placeholder: x.next ? '' : 'Type it' }))}</td></tr>`).join('');
    const ask = d.documents.filter((x) => !x.next).map((x) => `Rev ${esc(x.rev)}`);
    return `<div class="form"><p>Gives each document of this substation a new revision and issue date, so Build as issued… can record the next issue. The issues already recorded stay as they are.</p>
      <div class="table-wrap"><table class="table vf-next-rev"><caption class="sr-only">Documents of this substation</caption><thead><tr><th scope="col">Document</th><th scope="col">Rev now</th><th scope="col">Date now</th><th scope="col">New rev</th></tr></thead><tbody>${rows}</tbody></table></div>
      ${ask.length ? `<p class="small">Type the new revision where it is empty: the app cannot tell what comes after ${ask.join(', ')}.</p>` : ''}
      ${field('New issue date', editable(input('nr-date', d.today, { mono: true })), 'Written as YYYY-MM-DD. Today unless you change it; every document above gets this date.')}<div id="nr-err" aria-live="polite"></div></div>`;
  }
  ACTIONS['build-next-rev'] = () => App.nextRevision(S.sub);
  /* M180: Project › Documents opens it for the substation of a register band. after(reply, undone) runs once the
     start is written and once its Undo is; Build's puts the focus on the button that opened up. */
  App.nextRevision = (sub, after = (r, undone) => to(undone ? '#b-next-rev' : '#b-issue')) => Bridge.call('next_revision', S.project.file, sub).then((d) => {
    NR = { ...d, file: S.project.file, sub, after };
    dialog({ title: 'Start the next revision', body: nextRevBody(d),
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="build-next-rev-do">Start the next revision</button>' });
  }).catch((err) => toast(err.message, 'error'));
  /* The reply carries the Build target, so the page shows the new revision without reading it again. */
  function landed(key, target) {
    if (!cache.target || cache.target.key !== key) return;  // another substation by now
    Object.assign(cache.target, { data: target, state: 'loaded', error: null });
    App.preview.reload(); App.render();
  }
  const to = (sel) => { const b = $(sel); if (b && !b.disabled) b.focus(); };
  ACTIONS['build-next-rev-do'] = (el) => {
    const revs = Object.fromEntries(NR.documents.map((x, i) => [x.key, $(`#nr-rev-${i}`).value]));
    const { file, sub, after } = NR, key = `${file}#${sub}`;  // Build's cache key for that substation
    el.disabled = true; el.setAttribute('aria-busy', 'true');
    Bridge.call('start_next_revision', file, sub, revs, $('#nr-date').value)
      .then((r) => {
        closeDialog(); landed(key, r.target);
        after(r, false);  // on Build an id keeps the focus across the redraws that follow
        toast(`Next revision started: Rev ${r.target.revision}`, 'check', () => Bridge.call('restore_revisions', file, sub, r.before)
          .then((u) => { landed(key, u.target); after(u, true); toast(`Back to Rev ${u.target.revision}`, 'undo'); }).catch((err) => toast(err.message, 'error')));
      })
      .catch((err) => { el.disabled = false; el.removeAttribute('aria-busy'); $('#nr-err').innerHTML = banner('bad', esc(err.message)); });
  };
  ACTIONS['build-copy'] = () => {
    const text = B.error.message;
    const fallback = () => { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); };
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).catch(fallback).then(() => toast('Copied'));
  };
  ACTIONS['build-rename'] = () => { keep(); B.state = 'ready'; App.render(); const n = $('#b-name'); if (n) { n.focus(); n.select(); } };
  ACTIONS['build-folder'] = () => { keep(); Bridge.call('choose_folder').then((f) => { if (f) { B.folder = f; App.render(); } }).catch((err) => toast(err.message, 'error')); };
  ACTIONS['build-compare'] = (el) => { keep(); B.compare = el.checked; App.render(); };
  ACTIONS['build-open-toggle'] = (el) => { B.open = el.checked; };
  /* ADR 0035: the Summary BOM and the Notes sheet (M71) are saved output settings, so the next build keeps the choice. */
  /* polish-v07 N17.8: the switch saves at once, so a toast says what every build now does */
  const includeSheet = (key, sheet) => (el) => {
    keep();
    const rest = cache.target.data.include.filter((k) => k !== key);
    const value = el.checked ? [...rest, key] : rest.length ? rest : null;
    const on = el.checked;
    Bridge.call('set_substation_field', S.project.file, S.sub, ['output', 'include'], value)
      .then(() => { B.recheck = true; reload('target'); App.preview.reload(); App.render(); toast(`${sheet} ${on ? 'added to' : 'left out of'} every build`); })
      .catch((err) => { el.checked = !el.checked; toast(err.message, 'error'); });
  };
  ACTIONS['build-summary'] = includeSheet('summary_bom', 'Summary BOM sheet');
  ACTIONS['build-notes'] = includeSheet('notes', 'Notes sheet');
  ACTIONS['build-ieds'] = includeSheet('ied_schedule', 'IED Schedule sheet');  // plan M80
  ACTIONS['build-summary-csv'] = () => Bridge.call('export_summary_csv', S.project.file, S.sub)
    .then((r) => { if (r) toast(`Summary exported: ${r.lines} lines`); })
    .catch((err) => toast(err.message, 'error'));
  ACTIONS['build-previous'] = () => { keep(); Bridge.call('choose_file', 'xlsx').then((f) => { if (f) { B.previous = f; App.render(); } }).catch((err) => toast(err.message, 'error')); };
  ACTIONS['build-open'] = () => Bridge.call('open_file', B.result.path).catch((err) => toast(err.message, 'error'));
  /* plan M78, ADR 0039: the written workbook as a PDF next to it, built-in renderer by default */
  ACTIONS['build-pdf'] = () => Bridge.call('pdf_options', B.result.path).then((o) => {
    const sheets = o.sheets.map((s, i) => `<label class="check"><input type="checkbox" name="pdf-sheet" value="${i}" checked> <span>${esc(s)}</span></label>`).join('');
    dialog({ title: 'Export PDF', body: `<div class="form"><p>Prints the chosen sheets of the written workbook with their page setup, as <span class="mono">${esc(tail(o.file))}</span>.</p>
      <div class="field"><span class="label">Sheets</span><div class="stack vf-sheets">${sheets}</div></div>
      <div class="field"><span class="label">Renderer</span><div class="stack vf-gap-8">
        <label class="check"><input type="radio" name="pdf-engine" value="builtin" checked> <span><b>Built-in</b><span class="small muted vf-block">No Excel needed. Pages are close to Excel's; page breaks and fonts can differ slightly.</span></span></label>
        <label class="check"><input type="radio" name="pdf-engine" value="excel" ${o.excel ? 'disabled' : ''}> <span><b>Use Excel</b><span class="small muted vf-block">${esc(o.excel || 'Exact pages, printed by Excel on this PC.')}</span></span></label></div></div>
      ${o.exists ? banner('warn', `<b>${esc(tail(o.file))} is already there.</b> Exporting replaces it.`) : ''}<div id="pdf-err"></div></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="build-pdf-do">Export PDF</button>' });
    B.pdf = o;
  }).catch((err) => toast(err.message, 'error'));
  ACTIONS['build-pdf-do'] = (el) => {
    const picked = [...document.querySelectorAll('input[name="pdf-sheet"]:checked')].map((n) => B.pdf.sheets[+n.value]);
    if (!picked.length) { $('#pdf-err').innerHTML = banner('bad', 'Choose at least one sheet.'); return; }
    const engine = (document.querySelector('input[name="pdf-engine"]:checked') || {}).value || 'builtin';
    el.disabled = true; el.setAttribute('aria-busy', 'true'); el.innerHTML = '<span class="spinner"></span>Exporting…';
    Bridge.call('export_pdf', B.result.path, picked.length === B.pdf.sheets.length ? null : picked, engine, B.pdf.exists)
      .then((r) => { closeDialog(); toast(r.pages ? `PDF written: ${plural(r.pages, 'page')}` : 'PDF written'); Bridge.call('open_file', r.path).catch((err) => toast(err.message, 'error')); })
      .catch((err) => { el.disabled = false; el.removeAttribute('aria-busy'); el.textContent = 'Export PDF'; $('#pdf-err').innerHTML = banner('bad', esc(err.message)); });
  };
  ACTIONS['build-show'] = () => Bridge.call('show_in_folder', B.result.path).catch((err) => toast(err.message, 'error'));
})();
