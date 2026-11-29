/* Screens: Home (all projects) and the Project page (overview, substations, documents, backup and share),
   on bomgen.app.api (plan M10b). */
(function () {
  const { esc, S, ACTIONS, SCREENS, badge, banner, tabs, field, input, select, pageHead, dialog, closeDialog, toast, go, $, curProject } = App;
  const ro = (html) => html.replace('data-dirty="1"', 'readonly').replace('class="input', 'class="ctl input');
  const fail = (err) => toast(err.kind === 'no_backend' ? 'This works in the app, not in a browser.' : err.message, 'error');
  const day = (iso) => (iso ? String(iso).replace('T', ' ').slice(0, 16) : '—');
  const kb = (b) => (b == null ? '—' : b < 1024 ? `${b} bytes` : `${Math.round(b / 1024)} KB`);
  const inside = (file, folder) => (file.startsWith(folder) ? file.slice(folder.length).replace(/^[\\/]/, '') : file);
  const count = (n, one, many = one + 's') => `${n} ${n === 1 ? one : many}`;

  /* ---------- the screens' view of a project (the prototype's shape) ---------- */
  const PROJECTS = { state: 'idle', rows: [], once: false, n: 0, slow: false };  // once: the list has been read at least once
  function view(row) {
    const active = S.library && row.library && S.library.name === row.library.name ? S.library.version : '';
    return {
      id: row.id, name: row.name, client: row.client || '', path: row.folder, file: row.file, logo: row.project && row.project.logo ? row.project.logo : '',
      library: row.library ? { name: row.library.name, builtWith: row.library.version, active: row.library.local_file ? row.library.version : active || '—', note: row.library.note, uses: row.library.uses, local: row.library.local_file } : { name: '—', builtWith: '—', active: '—' },
      opened: day(row.changed), status: row.status.level, statusText: row.status.text, readiness: row.readiness,
      substations: row.substations.map((s) => ({ id: s.id, name: s.name, folder: inside(s.file, row.folder), file: s.file, panels: s.panels == null ? '—' : s.panels, changed: day(s.changed), readiness: s.readiness,
        why: !s.errors && row.status.errors && s.readiness && s.readiness.state === 'blocked' ? `The project has ${count(row.status.errors, 'error')}` : '', from: '', issued: s.issued_rev || '' })),
      documents: (row.documents || []).map((d) => ({ key: d.key, sub: d.substation, label: d.title || d.key, docNo: d.doc_no, rev: d.rev, issue: d.issue_date || '', assumed: false, usedBy: '' })),
      defaults: row.defaults ? defaultsRows(row.defaults) : [], raw: row.defaults || null, brands: row.brands || {}, register: row.register || [], layoutAssumed: row.layout_assumed || {},
      vendorLists: row.vendor_lists || [], makes: row.makes || [],
      problems: row.problems || [], backups: null, real: true
    };
  }
  const defaultsRows = (d) => [
    { label: 'Power margin', value: d.constants.power_margin, unit: '×' },
    { label: 'Ports kept free on each switch', value: Math.round(d.spares.port_fraction * 100), unit: '%' },
    { label: 'Spare SFPs on each L1 switch', value: d.spares.sfp_per_l1, unit: '' },
    { label: 'Rack space kept free', value: d.spares.rack_u_reserved, unit: 'U' },
    { label: 'Spare DC branches per feed', value: d.spares.dc_branches_per_feed, unit: '' },
    { label: 'Spare AC branches', value: d.spares.ac_branches, unit: '' }
  ];
  /* plan G9: a list's Status is the readiness Checks gives (docs/ui/states.md 4 and 5.4), in the words of the rail's
     Build tail: [badge, icon, word]. The count line is the sub-line; a project blocked by its own files says so. */
  const READY = { blocked: ['bad', 'error', 'Blocked'], do_not_issue: ['bad', 'error', 'Do not issue'], could_not_run: ['bad', 'error', 'Checks could not run'],
    not_checked: ['plain', 'help', 'Not checked'], partly_checked: ['plain', 'info', 'Partly checked'], ready: ['ok', 'check', 'Ready'], no_substations: ['plain', '', 'No substations'] };
  const COUNTED = [['errors', 'error', 'errors'], ['failed', 'failed', 'failed'], ['warnings', 'warning', 'warnings'], ['skipped', 'skipped', 'skipped']];
  const countLine = (c) => COUNTED.filter(([k]) => c && c[k]).map(([k, one, many]) => count(c[k], one, many)).join(' · ');
  function readyCell(rd, slow, why = '') {
    if (slow) return '<span class="badge badge--plain"><span class="spinner" aria-hidden="true"></span>Checking…</span>';
    const [kind, ic, word] = READY[(rd && rd.state) || 'not_checked'], line = why || countLine(rd && rd.counts);
    return `${badge(kind, word, ic)}${line ? `<span class="cell-sub">${esc(line)}</span>` : ''}`;
  }
  /* states.md 4: a list read again shows its old answer, and Checking… once the new one takes more than 300 ms */
  const slowly = (box) => { const n = ++box.n; box.slow = false; setTimeout(() => { if (n === box.n && box.state === 'loading') { box.slow = true; App.render(); } }, 300); return n; };
  const projects = () => PROJECTS.rows.map(view);
  function loadProjects() {
    PROJECTS.state = 'loading'; slowly(PROJECTS);
    const deleted = Bridge.call('deleted_projects').then((rows) => { DELETED.rows = rows; }).catch(() => { DELETED.rows = []; });
    UPDATE.info = null;  // read again on every visit, so an import or a dismissal never shows a stale banner
    const update = Bridge.call('library_update').then((u) => { UPDATE.info = u; }).catch(() => { UPDATE.info = null; });
    return Promise.all([Bridge.call('list_projects').then((rows) => { PROJECTS.rows = rows; }).catch(fail), deleted, update])
      .then(() => { PROJECTS.state = 'loaded'; PROJECTS.slow = false; PROJECTS.once = true; App.render(); });
  }
  /* The Project page reads its substations' readiness again on each visit, as Home does: a save elsewhere changed it. */
  const PAGE = { state: 'idle', n: 0, slow: false };
  function rereadProject() {
    const p = S.project; PAGE.state = 'loading';
    const n = slowly(PAGE);
    Bridge.call('open_project', p.file).then((page) => { if (n !== PAGE.n || S.project !== p) return; const sub = S.sub, tab = S.tab.project; S.project = view(page); S.sub = sub; S.tab.project = tab; })
      .catch(() => { if (n === PAGE.n && S.project === p) p.substations.forEach((s) => { s.readiness = { state: 'could_not_run' }; }); })
      .then(() => { if (n !== PAGE.n) return; if (PAGE.state === 'loading') PAGE.state = 'loaded'; PAGE.slow = false; App.render(); });
  }
  window.addEventListener('hashchange', () => { if (App.route().a !== 'project') PAGE.state = 'idle'; });
  App.onDiskChange(() => {
    if (!S.project || !S.project.file) return null;
    const sub = S.sub;
    return Bridge.call('open_project', S.project.file).then((page) => { const tab = S.tab.project; S.project = view(page); S.sub = sub; S.tab.project = tab; }).catch(() => {});
  });
  function openProject(file, tab = 'substations') {
    return Bridge.call('open_project', file).then((page) => {
      S.project = view(page); S.proj = S.project.id; S.sub = null; S.dirty = false; Object.assign(PAGE, { state: 'loaded', slow: false }); PAGE.n += 1;
      S.tab.project = tab; PROJECTS.state = 'idle'; go(`#/project/${tab}`);
    }).catch(fail);
  }

  /* ---------- Home: all projects ---------- */
  /* M129: the library the installed app ships, only while Python finds it newer than the active one. */
  const UPDATE = { info: null };
  const updateBanner = (u) => u ? `<div class="home-banner">${banner('info', `<b>This app comes with ${esc(u.name)} ${esc(u.version)}.</b> Installed: ${esc(u.installed)}.`, `<button class="btn btn--primary btn--sm" data-action="lib-review-package" data-path="${esc(u.file)}">Import…</button><button class="btn btn--ghost btn--sm" data-action="lib-update-dismiss" aria-label="Dismiss until another version of ${esc(u.name)} comes with the app">Dismiss</button>`)}</div>` : '';
  ACTIONS['lib-update-dismiss'] = (el) => {
    const u = UPDATE.info; el.disabled = true;
    Bridge.call('dismiss_library_update', u.name, u.version).then(() => { UPDATE.info = null; App.render(); toast(`Hidden until another version of ${u.name} comes with the app`, 'check'); })
      .catch((e) => { el.disabled = false; fail(e); });
  };
  SCREENS.home = () => {
    if (S.firstRun) {
      return `<div class="page">
        ${pageHead('Welcome to BOM Generator', 'Build the bill of materials, power and heat calculations for substation SCADA systems, one project at a time.')}
        <ol class="steps pr-steps">
          <li>${icon('library')}<div><b>1. Install a device library</b><div class="muted small">The library is the list of devices a project can use. It arrives as a <span class="mono">.bomlib</span> file from whoever maintains it.</div></div></li>
          <li>${icon('folder')}<div><b>2. Create a project, or import one</b><div class="muted small">A colleague can send you a <span class="mono">.bomproj</span> file. Import it to get their project with all its substations.</div></div></li>
          <li>${icon('panels')}<div><b>3. Add a substation</b><div class="muted small">Pick the parts and enter the network. The panels are laid out for you, and you can adjust them.</div></div></li>
          <li>${icon('build')}<div><b>4. Check, preview and build the workbook</b></div></li>
        </ol>
        <div class="row mt-5">
          <button class="btn btn--primary" data-action="goto" data-to="#/library/import">${icon('upload')}Install a library…</button>
          <button class="btn btn--secondary" disabled>${icon('plus')}New project…</button>
          <button class="btn btn--secondary" disabled>${icon('download')}Import project file…</button>
        </div>
        <p class="muted small mt-4">New project and Import are unavailable until a library is installed.</p>
      </div>`;
    }
    if (S.backend === 'yes' && PROJECTS.state === 'idle') loadProjects();
    const rows = projects();
    const loading = !PROJECTS.once;
    return `<div class="page">
      ${pageHead('Projects', 'Every project on this PC. A project holds several substations, each with its own panels and workbook.',
        `${DELETED.rows.length ? `<button class="btn btn--ghost" data-action="restore-deleted">${icon('history')}Restore deleted project…</button>` : ''}<button class="btn btn--secondary" data-action="import-project">${icon('download')}Import project file…</button><button class="btn btn--secondary" data-action="open-project">${icon('folder')}Open folder…</button><button class="btn btn--primary" data-action="new-project">${icon('plus')}New project…</button>`)}
      ${S.launch === 'bomproj' ? `<div class="mb-4">${banner('info', `<b>You opened a project file.</b> <span class="mono">${esc(S.launchFile)}</span> is not added yet. Review what it contains before it is imported.`, `<button class="btn btn--primary btn--sm" data-action="import-launched">Review import…</button>`)}</div>` : ''}
      ${updateBanner(UPDATE.info)}
      ${loading ? '<p class="muted">Reading the projects on this PC…</p>' : rows.length ? `<div class="table-wrap"><table class="table table--comfort">
        <thead><tr><th>Project</th><th>Client</th><th class="num">Substations</th><th>Library</th><th>Last changed</th><th>Status</th></tr></thead>
        <tbody>${rows.map((r) => `<tr class="clickable" data-action="open-proj" data-id="${esc(r.id)}" data-file="${esc(r.file || '')}" tabindex="0">
          <td><b class="pr-name">${esc(r.name)}</b><span class="cell-sub mono">${esc(r.path)}</span></td>
          <td>${esc(r.client || '—')}</td><td class="num">${r.substations.length}</td><td>${esc(r.library.uses || `${r.library.name} ${r.library.builtWith}`)}</td><td>${esc(r.opened)}</td>
          <td>${readyCell(r.readiness, PROJECTS.slow)}</td></tr>`).join('')}</tbody></table>
        <div class="table-foot table-foot--plain"><span>Select a project to open it</span></div></div>`
        : `<div class="empty"><h3>No projects yet</h3><p class="muted">Import a project file from a colleague, or open a folder that holds a <span class="mono">project.yaml</span>.${S.app ? ` New projects go in <span class="mono">${esc(S.app.workspace)}</span>.` : ''}</p></div>`}
    </div>`;
  };
  /* APP-28: the project builds with the version it records; this records the active one. */
  ACTIONS['po-record-lib'] = (el) => {
    const was = S.project.library.builtWith, now = S.project.library.active;
    el.disabled = true;
    const record = (v) => Bridge.call('set_project_field', S.project.file, ['library', 'version'], v).then((page) => { const tab = S.tab.project; S.project = view(page); S.tab.project = tab; App.render(); });
    record(now).then(() => toast(`The project records ${now} now`, 'check', () => record(was).catch(fail))).catch((e) => { el.disabled = false; fail(e); });
  };
  /* APP-26: a deleted project's .bomproj is offered back for 30 days. */
  const DELETED = { rows: [] };
  ACTIONS['restore-deleted'] = () => dialog({ title: 'Restore a deleted project', body: `<p class="muted">Deleted projects are kept for 30 days. Restoring one puts its folder back in the workspace.</p>
    <div class="table-wrap mt-3"><table class="table"><thead><tr><th>Project</th><th>Deleted</th><th><span class="sr-only">Restore</span></th></tr></thead><tbody>${DELETED.rows.map((r, i) => `<tr><td class="mono">${esc(r.name)}</td><td>${esc(day(r.deleted))}</td><td class="pr-end"><button class="btn btn--secondary btn--sm" data-action="restore-deleted-do" data-i="${i}">Restore</button></td></tr>`).join('')}</tbody></table></div><div id="rd-err" class="err small" role="alert"></div>`,
    actions: '<button class="btn btn--secondary" data-action="close">Close</button>' });
  ACTIONS['restore-deleted-do'] = (el) => {
    const r = DELETED.rows[+el.dataset.i]; el.disabled = true;
    Bridge.call('restore_deleted_project', r.file).then((x) => { closeDialog(); PROJECTS.state = 'idle'; toast(`Restored ${r.name}`, 'check'); openProject(x.project_file); })
      .catch((e) => { el.disabled = false; document.getElementById('rd-err').innerHTML = `${icon('error')}<span>${esc(e.message)}</span>`; });
  };
  ACTIONS['open-proj'] = (el) => {
    closeDialog();
    openProject(el.dataset.file);
  };
  ACTIONS['open-project'] = () => {
    Bridge.call('choose_project_folder').then((file) => file && openProject(file)).catch(fail);
  };
  window.addEventListener('hashchange', () => { if (App.route().a !== 'home' && PROJECTS.state === 'loaded') PROJECTS.state = 'idle'; });  // re-read on the next visit
  document.addEventListener('keydown', (e) => { const r = e.target.closest && e.target.closest('tr.clickable[data-action]'); if (r && r === e.target && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); r.click(); } });  // a button in the row keeps its own Enter (N17.11)

  /* ---------- Project page ---------- */
  SCREENS.project = () => {
    const p = curProject();
    if (S.backend === 'yes' && p.real && PAGE.state === 'idle') rereadProject();
    const tabList = [['info', 'Overview', ...tabMark(PO, 'Overview')], ['substations', 'Substations', `<span class="count">${p.substations.length}</span>`], ['documents', 'Documents', ...tabMark(RG, 'Documents')], ['vendors', 'Vendor lists'], ['share', 'Backup and share']];
    const rb = App.route().b; if (tabList.some(([k]) => k === rb)) S.tab.project = rb;
    const t = S.tab.project;
    const actions = {
      substations: `<button class="btn btn--primary" data-action="new-substation">${icon('plus')}New substation…</button>`,
      share: `<button class="btn btn--primary" data-action="export-project">${icon('upload')}Export project…</button>`,
      vendors: `<button class="btn btn--primary" data-action="vl-edit">${icon('plus')}New vendor list…</button>` }[t] || '';
    const body = { info: projectInfo, substations: projectSubs, documents: projectDocs, vendors: projectVendors, share: projectShare }[t](p);
    const problems = p.problems && p.problems.length ? `<div class="mb-4">${banner('bad', `<b>${count(p.problems.length, 'error')} in the project files.</b> ${problemList(p.problems)}`)}</div>` : '';
    return `<div class="page">${pageHead(esc(p.name), `${p.client ? esc(p.client) + ' · ' : ''}<span class="mono one-line" title="${esc(p.path)}">${esc(p.path)}</span>`, actions, `<a href="#/home">Projects</a>${icon('chevr')}<span>${esc((tabList.find(([k]) => k === t) || [, ''])[1])}</span>`)}
      ${problems}${tabs('project', tabList, t, 'Project sections')}
      <div role="tabpanel" aria-labelledby="tab-project-${t}">${body}</div></div>`;
  };
  const MAX_PROBLEMS = 8;
  /* polish-v07 N11.22: each problem in Settings' words (App.sub.problemLine). Unlike Settings (L1.10) the list stays:
     no one substation's Checks holds every project problem. */
  const problemList = (list) => `<ul class="pr-problems">${list.slice(0, MAX_PROBLEMS).map((x) => `<li>${App.sub.problemLine(x)}</li>`).join('')}</ul>${list.length > MAX_PROBLEMS ? `<div class="small">and ${list.length - MAX_PROBLEMS} more; the Checks screen lists them all.</div>` : ''}`;
  /* N17.7: a tab with unsaved or refused values says so, as Settings' tabs do: [the mark, the tab's title]. */
  const tabMark = (form, tab) => {
    const bad = Object.keys(form.errors).length, n = Object.keys(form.draft).length;
    if (bad) return [` <span class="dot dot--bad" aria-hidden="true"></span><span class="sr-only">(${bad} to fix)</span>`, `${count(bad, 'value')} to fix in ${tab}`];
    return n ? [` <span class="dot dot--warn" aria-hidden="true"></span><span class="sr-only">(${n} unsaved)</span>`, `${count(n, 'unsaved change')} in ${tab}`] : ['', ''];
  };

  /* ---------- Overview: the project's own fields, saved together (docs/ui/editing.md, Project › Overview) ---------- */
  /* [key, label, path, kind, unit, help]; pct shows a fraction as a percentage. The model checks every value. */
  const OV = [
    ['client', 'Client', ['project', 'client'], 'text', '', 'Optional. Printed under the project name.'],
    ['power_margin', 'Power margin', ['defaults', 'constants', 'power_margin'], 'pct', '%', 'Added to the power total.'],
    ['port_fraction', 'Ports kept free on each switch', ['defaults', 'spares', 'port_fraction'], 'pct', '%'],
    ['terminals_fraction', 'Spare terminals on each wiring strip', ['defaults', 'spares', 'terminals_fraction'], 'pct', '%', 'Added to each wiring strip, rounded up.'],
    ['sfp_per_l1', 'Spare SFPs on each L1 switch', ['defaults', 'spares', 'sfp_per_l1'], 'int'],
    ['rack_u_reserved', 'Rack space kept free', ['defaults', 'spares', 'rack_u_reserved'], 'int', 'U'],
    ['dc_branches_per_feed', 'Spare DC branches per feed', ['defaults', 'spares', 'dc_branches_per_feed'], 'int'],
    ['ac_branches', 'Spare AC branches', ['defaults', 'spares', 'ac_branches'], 'int'],
    ['waist_height_mm', 'Waist height', ['defaults', 'layout', 'waist_height_mm'], 'int', 'mm', 'Bottom edge of the KVM and console, above the floor.'],
    ['rack_start_mm', 'Rack start', ['defaults', 'layout', 'rack_start_mm'], 'int', 'mm', 'Lowest rack unit above the floor, base frame included.']
  ];
  const BRANDS = [['mcb', 'MCBs, AC branches'], ['mcb_dc', 'MCBs, DC branches'], ['aux_contact', 'Aux contacts'], ['terminal_blocks', 'Terminal blocks'], ['busbars', 'Busbars'], ['housekeeping', 'Housekeeping']];
  const ovField = (key) => OV.find((f) => f[0] === key) || (key.startsWith('brand_') ? [key, '', ['defaults', 'catalogue_choice', key.slice(6)], 'choice'] : null);
  function saved(p, key) {
    const f = ovField(key), r = p.raw;
    if (f[3] === 'choice') { const v = (r && r.catalogue_choice[key.slice(6)]) || ''; return v === 'default' && key !== 'brand_mcb_dc' ? '' : v; }
    if (key === 'client') return p.client || '';
    const v = r ? r[f[2][1]][f[2][2]] : null;
    return f[3] === 'pct' && v != null ? Math.round(v * 1000) / 10 : v;
  }
  const PO = App.draftForm({
    prefix: 'po-', screen: 'project', file: 'project.yaml', label: 'Save project',
    spec: (key) => { const f = ovField(key); return f && curProject() && curProject().real ? [f[2], f[3]] : null; },
    saved: (key) => saved(curProject(), key),
    check: (path, value) => Bridge.call('check_project_field', curProject().file, path, value),
    write: (path, value) => Bridge.call('set_project_field', curProject().file, path, value),
    done: (page) => { const tab = S.tab.project; S.project = view(page); S.tab.project = tab; App.panelEditor.reload(); }
  });
  const shown = (p, key) => PO.shown(key);
  /* A height not in the file is the model's assumed default: Confirm writes it; a marked one loses the mark. */
  ACTIONS['po-confirm'] = (el) => {
    const p = curProject(), key = el.dataset.key, path = ovField(key)[2];
    (p.layoutAssumed[key] === 'marked' ? Bridge.call('confirm_project_field', p.file, path) : Bridge.call('set_project_field', p.file, path, saved(p, key)))
      .then((page) => { const tab = S.tab.project; S.project = view(page); S.tab.project = tab; App.render(); toast(`${ovField(key)[1]} confirmed`, 'check'); }).catch(fail);
  };
  function ovControl(p, f) {
    const [key, label, , kind, unit, help = ''] = f, id = 'po-' + key, err = PO.errors[key], v = shown(p, key);
    let html = input(id, v == null ? '' : String(v), { mono: kind !== 'text', num: kind !== 'text', invalid: !!err, placeholder: kind === 'text' ? 'Not set' : '' });
    if (unit) html = `<div class="input-affix">${html}<span class="affix">${esc(unit)}</span></div>`;
    const assumed = p.layoutAssumed[key] && !(key in PO.draft)  // the register's Assumed badge and Confirm
      ? `<span class="row pr-assumed">${badge('warn', 'Assumed', 'warn')}<button class="btn btn--ghost btn--sm" data-action="po-confirm" data-key="${key}" aria-label="Confirm the ${esc(label.toLowerCase())}">Confirm</button></span>` : '';
    return PO.mark(key, field(esc(label), html + assumed, help, err ? esc(err) : ''));
  }
  function brandControl(p, kind, label) {
    const key = 'brand_' + kind, dc = kind === 'mcb_dc', opts = (p.brands[kind] || []).map((b) => [b.id === 'default' && !dc ? '' : b.id, b.name]);
    if (dc) opts.unshift(['', 'Same as the AC branches']);
    return PO.mark(key, field(esc(label), select('po-' + key, opts.length ? opts : [['', 'Library default']], shown(p, key) || '', { invalid: !!PO.errors[key] }), '', PO.err(key)));
  }
  const projectInfo = (p) => `<div class="form form--2">
    <div class="span-2">${field('Project name', `<div class="row pr-nowrap">${ro(input('p-name', p.name))}<button class="btn btn--secondary" data-action="rename-project">Rename…</button></div>`, 'Printed in bold at the top of every sheet header, for every substation. The folder keeps its name.')}</div>
    ${p.real ? ovControl(p, OV[0]) : field('Client', ro(input('p-client', p.client, { placeholder: 'Not set' })))}
    ${field('Logo', `<div class="row pr-nowrap">${ro(input('p-logo', p.logo, { mono: true, placeholder: 'No logo chosen' }))}${p.real ? `<button class="btn btn--secondary" data-action="po-logo">Choose…</button>${p.logo ? '<button class="btn btn--ghost" data-action="po-logo-remove">Remove</button>' : ''}` : ''}</div>`, p.logo ? 'PNG, copied into the project. Appears in the left of the page header.' : 'PNG, copied into the project. Appears in the left of the page header. <span class="pr-warn">Not set: the header will have no picture.</span>')}
    <div class="span-2 section pr-flush">
      <h3>Device library</h3>
      <p class="lede">The project records which library version it was built with, so a colleague can reproduce the workbook. All its substations use the same version.</p>
      <dl class="kv"><dt>Library</dt><dd>${esc(p.library.name)}</dd><dt>Built with</dt><dd>${esc(p.library.builtWith)} ${p.library.local ? badge('plain', "The project's own library file") : p.library.note ? badge('warn', 'Differs from active', 'warn') : badge('ok', 'Matches active', 'check')}</dd><dt>Active on this PC</dt><dd>${esc(p.library.active)}</dd></dl>
      ${p.library.note ? `<p class="small lib-uses">${esc(p.library.uses || p.library.note)}</p>` : ''}
      <div class="row mt-3">${p.real && p.library.note && !p.library.local && p.library.active !== '—' && p.library.active !== p.library.builtWith ? `<button class="btn btn--primary" data-action="po-record-lib">Record ${esc(p.library.active)} in this project</button>` : ''}<button class="btn btn--secondary" data-action="goto" data-to="#/library">Open library</button></div>
    </div>
    ${p.real && Object.keys(p.brands).length ? `<div class="span-2 section pr-flush">
      <h3>Catalogue brands</h3>
      <p class="lede">Which brand's parts the MCBs, aux contacts and other catalogue items use. A brand changes the ordering codes on the next build, not ratings or sizes. A substation can choose its own.</p>
      <div class="form form--3 mt-3">${BRANDS.map(([k, l]) => brandControl(p, k, l)).join('')}</div></div>` : ''}
    <div class="span-2 section pr-flush">
      <h3>Shared defaults</h3>
      <p class="lede">Every substation starts from these values. A substation can set its own; the ones it changes are marked there.</p>
      <div class="form form--3 mt-3">${p.real && p.raw ? OV.slice(1).map((f) => ovControl(p, f)).join('') : p.defaults.map((x, i) => field(x.label, `<div class="input-affix">${ro(input('df' + i, x.value, { num: true, mono: true }))}${x.unit ? `<span class="affix">${esc(x.unit)}</span>` : ''}</div>`)).join('') || '<p class="muted">No shared defaults are set.</p>'}</div>
    </div>
    <div class="span-2 section pr-flush">
      <h3>Delete project</h3>
      <p class="lede">Removes the project folder with all its substations. A copy is saved first as a <span class="mono">.bomproj</span> file, which Import project file brings back.</p>
      <button class="btn btn--danger" data-action="delete-project">${icon('trash')}Delete project…</button>
    </div></div>${p.real ? PO.bar() : ''}`;
  const relogo = (call) => call.then((page) => { if (!page) return; S.project = view(page); S.tab.project = 'info'; App.render(); toast('Logo updated', 'check'); }).catch(fail);
  ACTIONS['po-logo'] = () => relogo(Bridge.call('set_project_logo', curProject().file));
  ACTIONS['po-logo-remove'] = () => relogo(Bridge.call('set_project_field', curProject().file, ['project', 'logo'], null));

  const projectSubs = (p) => `<p class="muted lede-block">Each substation has its own network, panels, checks and workbook. To start a new one from an existing one, use “Create from this”.</p>
    <div class="table-wrap"><table class="table table--comfort"><thead><tr><th>Substation</th><th class="num">Panels</th><th>Last changed</th><th>Status</th><th class="pr-w-150"><span class="sr-only">Actions</span></th></tr></thead>
      <tbody>${p.substations.map((s) => `<tr class="clickable" tabindex="0" data-action="open-sub" data-id="${esc(s.id)}">
        <td><b class="pr-name">${esc(s.name)}</b>${s.from ? `<span class="cell-sub">Created from ${esc(s.from)}</span>` : ''}</td>
        <td class="num">${esc(s.panels)}</td><td>${esc(s.changed)}</td><td>${readyCell(s.readiness, PAGE.slow, s.why)}</td>
        <td><div class="row-actions"><button class="btn btn--secondary btn--sm" data-action="open-sub" data-id="${esc(s.id)}">Open</button>${rowMenu(s)}</div></td></tr>`).join('')}</tbody></table>
      <div class="table-foot"><span>${count(p.substations.length, 'substation')}</span></div></div>`;
  ACTIONS['open-sub'] = (el, e) => { if (e && ((e.target.closest('button') && e.target.closest('button') !== el) || e.target.closest('[role="menu"]'))) return; S.sub = el.dataset.id; S.dirty = false; go('#/panels'); };
  /* polish-v07 N17.11, components.md "Row menu": Open stays in the row, the rest is behind "⋯" (the shell's App.rowMenu, N17.12). */
  const rowMenu = (s) => App.rowMenu(`sm-more-${s.id}`, `More for ${s.name}`, [
    { text: 'Rename…', action: 'rename-substation', data: { id: s.id } },
    { text: 'Create from this…', icon: 'copy', action: 'new-substation', data: { from: s.id } },
    '-',
    { text: 'Delete…', icon: 'trash', danger: true, action: 'delete-substation', data: { id: s.id } }
  ]);

  /* ---------- Documents: the register, edited in place (docs/ui/editing.md, Project › Documents) ---------- */
  const RG_FIELDS = ['doc_no', 'rev', 'issue_date', 'title', 'prepared', 'checked', 'approved'];
  const rgSplit = (key) => { const m = /^d(\d+)_(\w+)$/.exec(key); return m && RG_FIELDS.includes(m[2]) ? [Number(m[1]), m[2]] : null; };
  const RG = App.draftForm({
    prefix: 'rg-', screen: 'project', file: 'project.yaml', label: 'Save register',
    spec: (key) => { const k = rgSplit(key); return k ? [['documents', k[0], k[1]], 'text'] : null; },
    saved: (key) => { const k = rgSplit(key), row = k && curProject() && curProject().register[k[0]]; return row ? row[k[1]] || '' : ''; },
    check: (path, value) => Bridge.call('check_project_field', curProject().file, path, value),
    write: (path, value) => Bridge.call('set_project_field', curProject().file, path, value),
    done: (page) => { S.project = view(page); S.tab.project = 'documents'; }
  });
  const docName = (d) => d.title || d.doc_no || d.key;  // polish-v07 N11.24: the title, else the number
  const rgCell = (d, f, label, o = {}) => {
    const key = `d${d.index}_${f}`, v = RG.shown(key), [cls, dot] = App.changedCell(key in RG.draft);
    return `<td${cls}>${dot}<label class="sr-only" for="rg-${key}">${label}, ${esc(docName(d))}</label>${input('rg-' + key, v == null ? '' : String(v), { mono: !o.plain, invalid: !!RG.errors[key], placeholder: o.placeholder || '' })}${RG.errors[key] ? `<span class="err small">${icon('error')}<span>${RG.err(key)}</span></span>` : ''}${o.after || ''}</td>`;
  };
  function rgRow(p, d) {
    const used = d.used_by_names, why = used === null ? 'Fix the project\'s problems first: what uses it is not known.' : used.length ? `Used by ${used.join(', ')}. Pick another document there first.` : '';
    const sub = p.substations.find((s) => s.id === d.substation), own = `${sub ? sub.name : d.substation}: `;  // M150: its group names the substation
    const assumed = d.assumed.includes('issue_date') && !(`d${d.index}_issue_date` in RG.draft);
    return `<tr>${rgCell(d, 'title', 'Name', { plain: true, placeholder: 'e.g. BOM sheets' })}${rgCell(d, 'doc_no', 'Document no.')}${rgCell(d, 'rev', 'Revision')}
      ${rgCell(d, 'issue_date', 'Issue date', { after: assumed ? `<span class="row pr-assumed">${badge('warn', 'Assumed date', 'warn')}<button class="btn btn--ghost btn--sm" data-action="rg-confirm" data-i="${d.index}">Confirm</button></span>` : '' })}
      ${['prepared', 'checked', 'approved'].map((f) => rgCell(d, f, f[0].toUpperCase() + f.slice(1), { plain: true })).join('')}
      <td class="small">${used === null ? '<span class="muted">Not known</span>' : used.length ? esc(used.map((u) => (u.startsWith(own) ? u.slice(own.length) : u)).join(', ')) : '<span class="muted">Not used</span>'}</td>
      <td><button class="btn btn--ghost btn--sm btn--icon btn--del" data-action="rg-remove" data-i="${d.index}" aria-label="Remove ${esc(docName(d))}" title="${esc(why || (RG.dirty() ? 'Save or discard the changes first' : 'Remove'))}" ${why || RG.dirty() ? 'disabled' : ''}>${icon('trash')}</button></td></tr>`;
  }
  /* M180, plan Q177 (3): while a substation's revision is issued its band offers Build's Start the next revision…
     (App.nextRevision in screens-verify.js), as Build does; with unsaved register edits it waits, as Add does.
     At 1280 px the register is wider than the page and the band's right end is out of view, so each button follows the
     words it acts on, beside the name (M185): Add the document count, Start the next revision… its note. */
  function rgBand(g) {
    const id = esc(g.s.id), rev = typeof App.nextRevision === 'function' && g.s.issued, wait = RG.dirty() ? 'disabled title="Save or discard the changes first"' : '';
    return `<tr class="band"><td colspan="9"><div class="row"><b>${esc(g.s.name)}</b> <span class="muted">· ${count(g.rows.length, 'document')}</span><button class="btn btn--ghost btn--sm" data-action="rg-add" data-sub="${id}" id="rg-add-${id}" ${wait}>${icon('plus')}Add</button>${rev ? ` <span class="muted" id="rg-issued-${id}">· Rev ${esc(rev)} issued</span><button class="btn btn--ghost btn--sm" data-action="rg-next-rev" data-sub="${id}" id="rg-next-${id}" aria-describedby="rg-issued-${id}" ${wait}>Start the next revision…</button>` : ''}</div></td></tr>`;
  }
  /* After the dialog has written the register is read again and the focus goes to the band's first new revision;
     after its Undo, back to the button. */
  ACTIONS['rg-next-rev'] = (el) => {
    const file = curProject().file, sub = el.dataset.sub;
    App.nextRevision(sub, (reply, undone) => Bridge.call('open_project', file).then((page) => {
      if (!curProject() || curProject().file !== file) return;
      const at = S.sub, tab = S.tab.project; S.project = view(page); S.sub = at; S.tab.project = tab; App.render();
      const first = S.project.register.find((d) => d.substation === sub);
      const b = document.getElementById(undone ? `rg-next-${sub}` : first ? `rg-d${first.index}_rev` : `rg-add-${sub}`);
      if (b && App.route().a === 'project') b.focus();
    }).catch(fail));
  };
  const projectDocs = (p) => {
    const ids = [...new Set([...p.substations.map((s) => s.id), ...p.register.map((d) => d.substation)])];
    const groups = ids.map((id) => ({ s: p.substations.find((x) => x.id === id) || { id, name: id }, rows: p.register.filter((d) => d.substation === id) }));
    const assumed = p.register.filter((d) => d.assumed.includes('issue_date')).length;
    return `<p class="lede muted lede-block">One register for the whole project. Each panel and calculation sheet picks a document from it, so a single transmittal list drives every header.</p>
      ${assumed ? banner('warn', `<b>The issue date${assumed === 1 ? '' : 's'} of ${count(assumed, 'document')} ${assumed === 1 ? 'is' : 'are'} assumed.</b> Confirm the dates before issuing.`) : ''}
      <div class="table-wrap mt-4"><table class="table pr-register"><caption class="sr-only">Document register</caption><thead><tr><th>Document</th><th class="pr-w-220">Document no.</th><th class="pr-w-76">Rev</th><th class="pr-w-170">Issue date</th><th class="pr-w-130">Prepared</th><th class="pr-w-130">Checked</th><th class="pr-w-130">Approved</th><th class="pr-w-170">Used by</th><th class="pr-w-44"><span class="sr-only">Remove</span></th></tr></thead>
      <tbody>${groups.map((g) => `${rgBand(g)}
        ${g.rows.map((d) => rgRow(p, d)).join('')}`).join('')}</tbody></table>
      <div class="table-foot"><span>${count(p.register.length, 'document')} in ${count(groups.filter((g) => g.rows.length).length, 'substation')} · issue dates are written as YYYY-MM-DD</span></div></div>${RG.bar()}`;
  };
  /* ---------- Vendor lists (ADR 0031, plan M53b): a part off a list warns, never stops a build ---------- */
  const VL_KINDS = [['mcb', 'MCBs, AC'], ['mcb_dc', 'MCBs, DC'], ['aux_contact', 'Aux contacts'], ['terminal_blocks', 'Terminal blocks'], ['busbars', 'Busbars'], ['housekeeping', 'Housekeeping']];
  const words = (t) => t.split(/[\s,]+/).filter(Boolean);
  const projectVendors = (p) => `<p class="lede muted lede-block">The makes, brand sets and parts a client allows. A substation picks one on its Design basis tab; Parts marks a part off the list and Checks warns. Nothing stops a build.</p>
    ${p.vendorLists.length ? `<div class="table-wrap"><table class="table"><caption class="sr-only">Vendor lists</caption><thead><tr><th>List</th><th>Makes</th><th class="pr-w-110">Brand sets</th><th class="pr-w-150">Parts allowed / banned</th><th>Used by</th><th class="pr-w-150"><span class="sr-only">Actions</span></th></tr></thead><tbody>
    ${p.vendorLists.map((v, i) => `<tr><td><b>${esc(v.name)}</b></td><td class="wrap">${v.makes.length ? esc(v.makes.join(', ')) : '<span class="muted">Any</span>'}</td>
      <td>${Object.keys(v.brands).length ? count(Object.keys(v.brands).length, 'catalogue') : '<span class="muted">Any</span>'}</td><td class="mono">${v.parts_allowed.length} / ${v.parts_banned.length}</td>
      <td class="wrap">${v.used_by == null ? '<span class="muted">Not known</span>' : v.used_by.length ? esc(v.used_by.join(', ')) : '<span class="muted">No substation</span>'}</td>
      <td class="pr-end"><button class="btn btn--secondary btn--sm" data-action="vl-edit" data-i="${i}">Edit…</button> <button class="btn btn--ghost btn--sm btn--icon btn--del" data-action="vl-remove" data-i="${i}" aria-label="Remove ${esc(v.name)}">${icon('trash')}</button></td></tr>`).join('')}</tbody></table></div>`
    : '<div class="empty"><b>No vendor list yet.</b><span class="muted">Add the client\'s approved vendor list to check the parts against it.</span></div>'}`;
  ACTIONS['vl-edit'] = (el) => {
    const p = curProject(), i = el.dataset.i == null ? null : Number(el.dataset.i), v = i == null ? { key: '', name: '', makes: [], brands: {}, parts_allowed: [], parts_banned: [] } : p.vendorLists[i];
    const kind = ([k, label]) => { const sets = p.brands[k] || [], on = v.brands[k]; return `<fieldset class="vl-kind"><legend>${esc(label)}</legend><label class="small"><input type="checkbox" data-vl-any="${k}" ${on ? '' : 'checked'}> Any brand set</label>
      ${sets.map((b) => `<label class="small"><input type="checkbox" data-vl-kind="${k}" value="${esc(b.id)}" ${on && on.includes(b.id) ? 'checked' : ''}> ${esc(b.name)}</label>`).join('')}</fieldset>`; };
    dialog({ title: i == null ? 'New vendor list' : `Edit ${v.name}`, body: `<div class="form form--2">
      ${field('Name', input('vl-name', v.name, { placeholder: 'For example, Client AVL rev 3' }))}
      ${field('Key', input('vl-key', v.key, { mono: true, placeholder: 'e.g. client-avl' }), 'What a design basis names. Lower case, digits and dashes.')}
      <div class="span-2">${field('Allowed makes', input('vl-makes', v.makes.join(', '), { placeholder: 'Empty: any make' }), `Comma separated. The library has ${esc(p.makes.join(', '))}.`)}</div>
      ${field('Parts allowed whatever their make', input('vl-allowed', v.parts_allowed.join(', '), { mono: true }))}
      ${field('Parts banned', input('vl-banned', v.parts_banned.join(', '), { mono: true }), 'A banned part is off the list even if its make is allowed.')}
      <div class="span-2"><h3 class="pr-vl-head">Brand sets</h3><div class="vl-kinds">${VL_KINDS.map(kind).join('')}</div></div></div>
      <div id="vl-err" class="err small" role="alert"></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="vl-save" data-i="${i == null ? '' : i}">Save</button>` });
  };
  ACTIONS['vl-save'] = (el) => {
    const val = (id) => document.getElementById(id).value.trim(), brands = {};
    VL_KINDS.forEach(([k]) => { if (!document.querySelector(`[data-vl-any="${k}"]`).checked) brands[k] = [...document.querySelectorAll(`[data-vl-kind="${k}"]:checked`)].map((c) => c.value); });
    const entry = { key: val('vl-key'), name: val('vl-name'), makes: words(val('vl-makes')), parts_allowed: words(val('vl-allowed')), parts_banned: words(val('vl-banned')), brands };
    const i = el.dataset.i === '' ? null : Number(el.dataset.i);
    el.disabled = true;
    Bridge.call('save_vendor_list', curProject().file, i, entry).then((page) => { closeDialog(); S.project = view(page); S.tab.project = 'vendors'; App.render(); toast(`Saved ${entry.name}`, 'check'); })
      .catch((e) => { el.disabled = false; document.getElementById('vl-err').innerHTML = `${icon('error')}<span>${esc(e.message)}</span>`; });
  };
  /* G6: a list a substation uses goes only from a dialog naming them; every removal offers Undo, which puts the list and its users back */
  const andList = (xs) => (xs.length > 1 ? `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}` : xs.join(''));
  const revendor = (file, page) => { if (!curProject() || curProject().file !== file) return; S.project = view(page); S.tab.project = 'vendors'; App.render(); };
  const removeList = (i) => {
    const file = curProject().file, v = curProject().vendorLists[i];
    return Bridge.call('remove_vendor_list', curProject().file, i).then((r) => {
      revendor(file, r.page);
      toast(`Removed ${v.name}`, 'trash', () => Bridge.call('restore_vendor_list', file, r.removed).then((page) => revendor(file, page)).catch(fail));
    }).catch(fail);
  };
  ACTIONS['vl-remove'] = (el) => {
    const i = Number(el.dataset.i), v = curProject().vendorLists[i], users = v.used_by || [];
    if (!users.length) return removeList(i);
    dialog({ title: `Remove ${esc(v.name)}?`, body: `<p>${esc(andList(users))} ${users.length === 1 ? 'uses' : 'use'} this list on the Design basis tab. Removing it leaves ${users.length === 1 ? 'that substation' : 'them'} with no vendor list, so Parts and Checks stop comparing parts with it. You can undo it.</p>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--danger" data-action="vl-remove-do" data-i="${i}">${icon('trash')}Remove vendor list</button>` });
  };
  ACTIONS['vl-remove-do'] = (el) => { closeDialog(); removeList(Number(el.dataset.i)); };
  const reregister = (page) => { S.project = view(page); S.tab.project = 'documents'; App.render(); };
  ACTIONS['rg-confirm'] = (el) => Bridge.call('confirm_project_field', curProject().file, ['documents', Number(el.dataset.i), 'issue_date'])
    .then((page) => { reregister(page); toast('Issue date confirmed', 'check'); }).catch(fail);
  ACTIONS['rg-remove'] = (el) => {
    const file = curProject().file, i = Number(el.dataset.i), name = docName(curProject().register[i]);
    Bridge.call('remove_document', file, i).then((r) => {
      reregister(r.page);
      toast(`Removed ${name}`, 'trash', () => Bridge.call('restore_document', file, r.row, i).then(reregister).catch(fail));
    }).catch(fail);
  };
  ACTIONS['rg-add'] = (el) => {
    const p = curProject(), sub = el.dataset.sub;
    dialog({ title: 'Add document', body: `<div class="form">
      ${field('Substation', select('ad-sub', p.substations.map((s) => [s.id, s.name]), sub))}
      ${field('Name', input('ad-name', '', { placeholder: 'For example, Cable schedule' }), 'The key that panels and sheets name is made from it. Its number, revision and date are filled in on the register.')}
      <div id="ad-err"></div></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="rg-add-do">Add document</button>' });
    setTimeout(() => { const n = $('#ad-name'); if (n) n.focus(); }, 0);
  };
  ACTIONS['rg-add-do'] = () => {
    const name = $('#ad-name').value;
    Bridge.call('add_document', curProject().file, $('#ad-sub').value, name).then((page) => { closeDialog(); reregister(page); toast(`Added ${name.trim()}`, 'check'); })
      .catch((e) => err('ad-err', e));
  };

  /* ---------- Create, rename and delete (docs/ui/editing.md "Creating", plan M17d) ---------- */
  const err = (id, e) => { const el = $('#' + id); if (el) el.innerHTML = banner('bad', esc(e.message)); };
  const settle = () => { S.dirty = false; };  // dialog inputs are not unsaved page edits
  const openSub = (id) => { S.sub = id; go('#/parts'); };
  ACTIONS['new-project'] = () => Bridge.call('new_project_form', '').then((f) => {
    dialog({ title: 'New project', body: `<div class="stack">
      ${field('Project name', input('np-name', '', { placeholder: 'e.g. North Gas Plant' }), `<span id="np-folder">The folder is made from the name in <span class="mono">${esc(f.workspace)}</span>.</span>`)}
      ${field('Client', input('np-client', '', { placeholder: 'Optional' }))}
      ${field('Device library', select('np-lib', f.versions.map((v) => [v, `${f.library.name} ${v}${v === f.library.version ? ' (active)' : ''}`]), f.library.version), 'All the substations of a project use this version.')}
      <label class="check"><input type="checkbox" id="np-first" checked> Add a first substation now</label>
      <div id="np-first-box">${field('Substation name', input('np-sub', '', { placeholder: 'e.g. GIS Substation 01' }), 'You can add more later, or copy one.')}</div>
      <div id="np-err"></div></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="new-project-do">Create project</button>' });
  }).catch(fail);
  document.addEventListener('input', (e) => {
    if (e.target.id !== 'np-name') return;
    const name = e.target.value;
    Bridge.call('new_project_form', name).then((f) => { const el = $('#np-folder'); if (el && $('#np-name') && $('#np-name').value === name) el.innerHTML = f.folder ? `Saved in <span class="mono">${esc(f.folder)}</span>.` : `The folder is made from the name in <span class="mono">${esc(f.workspace)}</span>.`; }).catch(() => {});
  });
  document.addEventListener('change', (e) => { if (e.target.id === 'np-first') { const b = $('#np-first-box'); if (b) b.hidden = !e.target.checked; } });
  ACTIONS['new-project-do'] = (el) => {
    const name = $('#np-name').value.trim(), first = $('#np-first').checked ? $('#np-sub').value.trim() : '';
    if (!name) { $('#np-name').setAttribute('aria-invalid', 'true'); $('#np-name').focus(); return; }
    if ($('#np-first').checked && !first) { $('#np-sub').setAttribute('aria-invalid', 'true'); $('#np-sub').focus(); return; }
    el.disabled = true;
    Bridge.call('create_project', name, $('#np-client').value, $('#np-lib').value, first || null).then((made) => {
      closeDialog(); settle(); toast(`${name} created`, 'check');
      return openProject(made.project_file).then(() => { if (made.substation) openSub(made.substation); });
    }).catch((e) => { el.disabled = false; err('np-err', e); });
  };
  /* ---------- New substation: two steps (plan N8, M163; docs/ui/editing.md "New substation: two steps") ----------
     Step 1: the name, where it starts from and, for a blank one, its cabinets; a copy or a template is created from it.
     Step 2, blank only: the design basis, filled in by the engine and marked Assumed until it is confirmed or changed. */
  const NS = { from: '', title: '', name: '', templates: [], form: null, basis: null, cab: {}, typed: {}, values: {}, errors: {}, confirmed: new Set() };
  const NS_CAB = ['cabinet_number', 'cabinet_name', 'tag_prefix'];
  const NS_BASIS = [['dc_voltage_v', 'DC supply voltage, V'], ['ac_voltage_v', 'AC supply voltage, V'], ['time_sync', 'Time synchronisation'], ['purdue_scope', 'Purdue scope'], ['vendor_list', 'Vendor list']];
  const NS_SYNC = [['', 'Not stated'], ['gps_clock', 'GPS clock'], ['ptp_from_clock', 'PTP from the clock'], ['none', 'None']];
  const NS_SCOPES = [['', 'Not stated'], ['L1,L2', 'L1 and L2'], ['L1,L2,EXT', 'L1, L2 and EXT'], ['L2', 'L2 only'], ['L2,EXT', 'L2 and EXT']];
  const stepTag = (n) => ` <span class="step">Step ${n} of 2</span>`;
  /* Both steps are one dialog: a step replaces its title, body and footer, so closing still gives the focus back to the
     trigger; the step's first field takes the caret (components.md "Two-step dialog"). */
  function nsShow(title, body, actions) {
    const d = $('#overlay .dialog');
    if (!d) { dialog({ title, body, actions }); return; }
    $('#dlg-title').innerHTML = title; $('.body', d).innerHTML = body; $('.foot', d).innerHTML = actions;
    const first = $('.body input:not([disabled])', d); if (first) first.focus();
  }
  ACTIONS['new-substation'] = (el) => {
    const p = curProject(), from = el.dataset.from || '';
    Object.assign(NS, { from, title: from ? 'Create a substation from this one' : 'New substation', name: '', typed: {}, errors: {}, confirmed: new Set() });
    Promise.all([Bridge.call('list_templates', p.file).catch(() => []), Bridge.call('new_substation_form', p.file, ''), Bridge.call('new_substation_basis', p.file)]).then(([templates, form, basis]) => {
      Object.assign(NS, { templates, form, basis, cab: Object.fromEntries(NS_CAB.map((k) => [k, form.defaults[k]])), values: nsPrefilled(basis) });
      nsStep1();
    }).catch(fail);
  };
  const nsTitle = () => `${esc(NS.title)}${NS.from ? '' : stepTag(1)}`;
  const nsNote = () => (NS.from.startsWith('template:') ? 'A template brings its design basis, brands, parts and loose items, but no panels or quantities. The substation gets its own documents in the register.'
    : 'A copy keeps the network, equipment, panels and settings, its design basis among them. The substation gets its own documents in the register.');
  function nsStep1() {
    const p = curProject(), blank = !NS.from, c = NS.cab, enc = NS.basis.enclosure_from;
    nsShow(nsTitle(), `<div class="stack">
      ${field('Name', input('ns-name', NS.name, { placeholder: 'e.g. GIS Substation 04' }), 'The folder is made from the name and stays the same if you rename it later.')}
      ${field('Start from', select('ns-from', [['', 'A blank substation'], ...NS.templates.map((t) => [`template:${t.key}`, `Template: ${t.name}`]), ...p.substations.map((s) => [s.id, `A copy of ${s.name}`])], NS.from))}
      <p class="muted small" id="ns-note" ${blank ? 'hidden' : ''}>${nsNote()}</p>
      <div class="stack" id="ns-cab" ${blank ? '' : 'hidden'}>
        ${field('Cabinet number', input('ns-cabinet_number', c.cabinet_number, { mono: true }), '{n} is the panel number, for example {n:04d} for 0001.')}
        <div class="form form--2 ns-form">${field('Cabinet name', input('ns-cabinet_name', c.cabinet_name, { mono: true }))}${field('Tag prefix', input('ns-tag_prefix', c.tag_prefix, { mono: true }))}</div>
        <p class="muted small">${enc ? `The enclosure is filled in from ${esc(enc)}` : 'The enclosure takes the example project\'s values'} and the three calculation documents are numbered TBD. Both are marked Assumed: change them on a panel's Enclosure tab and on the project's Documents.</p></div>
      <div id="ns-err"></div></div>`,
    `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" id="ns-primary" data-action="${blank ? 'ns-next' : 'ns-create-copy'}">${blank ? 'Next' : 'Create substation'}</button>`);
  }
  document.addEventListener('change', (e) => {
    if (e.target.id !== 'ns-from') return;
    NS.from = e.target.value; const blank = !NS.from, go = $('#ns-primary');
    $('#ns-cab').hidden = !blank; $('#ns-note').hidden = blank; $('#ns-note').textContent = nsNote();
    go.textContent = blank ? 'Next' : 'Create substation'; go.dataset.action = blank ? 'ns-next' : 'ns-create-copy';
    $('#dlg-title').innerHTML = nsTitle();
  });
  /* The cabinet number names the substation: it follows the name until the engineer types one of the cabinet fields. */
  document.addEventListener('input', (e) => {
    const id = e.target.id || '';
    if (NS_CAB.some((k) => id === 'ns-' + k)) NS.typed[id.slice(3)] = true;
    if (id !== 'ns-name') return;
    const name = e.target.value.trim(), bad = $('#ns-name-err');
    if (bad) { bad.remove(); e.target.removeAttribute('aria-invalid'); e.target.setAttribute('aria-describedby', 'ns-name-help'); }
    Bridge.call('new_substation_form', curProject().file, name).then((f) => {
      const n = $('#ns-name'); if (!n || n.value.trim() !== name) return;
      NS.form = f; NS_CAB.forEach((k) => { const c = $('#ns-' + k); if (c && !NS.typed[k]) c.value = f.defaults[k]; });
    }).catch(() => {});
  });
  /* An empty name refuses Next and Create: the field is marked and keeps the focus. */
  function nsName() {
    const n = $('#ns-name'); NS.name = n.value.trim();
    if (NS.name) return true;
    n.setAttribute('aria-invalid', 'true'); n.setAttribute('aria-describedby', 'ns-name-help ns-name-err');
    if (!$('#ns-name-err')) $('#ns-name-help').insertAdjacentHTML('afterend', `<span class="err" id="ns-name-err">${icon('error')}<span>Enter a name, for example GIS Substation 04.</span></span>`);
    n.focus(); return false;
  }
  ACTIONS['ns-next'] = (el) => {
    if (!nsName()) return;
    NS_CAB.forEach((k) => { NS.cab[k] = $('#ns-' + k).value; });
    el.disabled = true;
    Bridge.call('new_substation_form', curProject().file, NS.name).then((f) => {  // the seeds of the name as it stands
      NS.form = f; NS_CAB.forEach((k) => { if (!NS.typed[k]) NS.cab[k] = f.defaults[k]; });
      nsStep2();
    }).catch((e) => { el.disabled = false; err('ns-err', e); });
  };
  ACTIONS['ns-create-copy'] = (el) => {
    if (!nsName()) return;
    const p = curProject(), f = NS.from, template = f.startsWith('template:') ? f.slice(9) : null;  // plan M55
    el.disabled = true;
    Bridge.call('create_substation', p.file, NS.name, template ? null : f, null, template).then((made) => {
      closeDialog(); settle(); toast(`${NS.name} created`, 'check');
      return openProject(p.file).then(() => openSub(made.id));
    }).catch((e) => { el.disabled = false; err('ns-err', e); });
  };
  /* Step 2: each value as the engine filled it in; a value with no source is Not stated and carries no mark. */
  const SCOPE_LEVELS = ['L1', 'L2', 'EXT'];
  const nsPrefilled = (basis) => Object.fromEntries(NS_BASIS.map(([k]) => {
    const v = basis.design_basis[k].value;
    return [k, v == null ? '' : Array.isArray(v) ? SCOPE_LEVELS.filter((l) => v.includes(l)).join(',') : String(v)];
  }));
  const nsAssumed = (k) => !!NS.basis.design_basis[k].source && !NS.confirmed.has(k);
  const nsLeft = () => NS_BASIS.filter(([k]) => nsAssumed(k)).length;
  function nsSay() {
    const left = nsLeft(), one = left === 1, from = new Set(NS_BASIS.map(([k]) => NS.basis.design_basis[k].source));
    if (!left) return `<b>${NS_BASIS.every(([k]) => NS.values[k] !== '') ? 'All 5 values are confirmed.' : 'No value is assumed.'}</b>`;
    const source = from.has('previous') ? `Filled in from ${esc(NS.basis.previous)}${from.has('standard') ? ' and the standard values' : ''}.` : 'Filled in with the standard values.';
    return `${source} <b>${left} of 5 values ${one ? 'is' : 'are'} assumed</b> and ${one ? 'stays' : 'stay'} marked until you confirm ${one ? 'it' : 'them'} here or on Settings.`;
  }
  /* The Assumed mark sits on the label's row beside the <label>, never inside it, so the field's name stays its label;
     `said` (the badge's id) describes the field, so a screen reader still hears "Assumed" there. Settings uses it too. */
  App.assumedRow = (html, mark, said) => {
    if (!mark) return html;
    const out = html.replace(/(<label\b[\s\S]*?<\/label>)/, `<div class="label-row">$1${mark}</div>`);
    if (!said) return out;
    return /<(?:input|select)\b[^>]*aria-describedby="/.test(out) ? out.replace(/(<(?:input|select)\b[^>]*?aria-describedby=")/, `$1${said} `)
      : out.replace(/<(input|select)\b/, `<$1 aria-describedby="${said}"`);
  };
  const nsOpts = (opts, v) => (opts.some(([x]) => x === v) ? opts : [...opts, [v, v.split(',').join(', ')]]);
  function nsStep2() {
    const v = NS.values, mark = (k) => `<span class="ns-mark" id="ns-m-${k}">${nsAssumed(k) ? badge('warn', 'Assumed', 'warn') : ''}</span>`;
    const f = (k, ctl) => App.assumedRow(field(NS_BASIS.find(([x]) => x === k)[1], ctl, '', NS.errors[k] ? esc(NS.errors[k]) : ''), mark(k), nsAssumed(k) ? `ns-m-${k}` : '');
    const num = (k) => input('ns-b-' + k, v[k], { num: true, mono: true, invalid: !!NS.errors[k], placeholder: 'Not stated' });
    const sel = (k, opts) => select('ns-b-' + k, nsOpts(opts, v[k]), v[k]);
    const lists = [['', 'None'], ...NS.basis.vendor_lists.map((x) => [x.key, x.name])];
    nsShow(`${esc(NS.name)}: design basis${stepTag(2)}`, `<div class="stack">
      <div class="ns-say"><p class="small" id="ns-say" aria-live="polite">${nsSay()}</p><button class="btn btn--secondary btn--sm" id="ns-all" data-action="ns-confirm-all" ${nsLeft() ? '' : 'disabled'}>Confirm all</button></div>
      <div class="form form--2 ns-form basis-marks">
        ${f('dc_voltage_v', num('dc_voltage_v'))}${f('ac_voltage_v', num('ac_voltage_v'))}
        ${f('time_sync', sel('time_sync', NS_SYNC))}${f('purdue_scope', sel('purdue_scope', NS_SCOPES))}
        <div class="span-2">${f('vendor_list', sel('vendor_list', lists))}</div></div>
      <div id="ns-err"></div></div>`,
    `<button class="btn btn--ghost foot-left" data-action="ns-back">${icon('back')}Back</button><button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="ns-create">Create substation</button>`);
    $('#overlay').dataset.typed = '1';  // from step 2 on, a click beside the dialog never closes it
  }
  const nsRead = () => { if ($('#ns-b-dc_voltage_v')) NS_BASIS.forEach(([k]) => { NS.values[k] = $('#ns-b-' + k).value.trim(); }); };
  /* Changing a value states it, so its mark goes; so do all of them with Confirm all. */
  const nsMarks = () => {
    NS_BASIS.forEach(([k]) => { const m = $('#ns-m-' + k); if (m && !nsAssumed(k)) m.innerHTML = ''; });
    $('#ns-say').innerHTML = nsSay(); $('#ns-all').disabled = !nsLeft();
  };
  const nsTouch = (e) => {
    const m = /^ns-b-(\w+)$/.exec(e.target.id || '');
    if (!m || NS.confirmed.has(m[1])) return;
    NS.confirmed.add(m[1]); NS.values[m[1]] = e.target.value.trim(); nsMarks();
  };
  document.addEventListener('input', nsTouch);
  document.addEventListener('change', nsTouch);
  ACTIONS['ns-confirm-all'] = () => { NS_BASIS.forEach(([k]) => NS.confirmed.add(k)); nsMarks(); $('#ns-b-dc_voltage_v').focus(); };
  ACTIONS['ns-back'] = () => { nsRead(); nsStep1(); };  // both steps keep what was typed
  /* Only the cabinet values that differ from the seeds go to the file; the rest keep their ASSUMED mark. */
  function nsSetup() {
    const seeds = NS.form.seeds, setup = {};
    NS_CAB.forEach((k) => { const x = String(NS.cab[k]).trim(); if (x !== String(seeds[k])) setup[k] = x; });
    setup.design_basis = { ...NS.values };
    setup.confirmed = NS_BASIS.map(([k]) => k).filter((k) => NS.confirmed.has(k));
    return setup;
  }
  ACTIONS['ns-create'] = (el) => {
    nsRead();
    const p = curProject(), left = nsLeft();
    el.disabled = true;
    Bridge.call('check_new_substation_basis', NS.values).then((refused) => {
      NS.errors = refused || {};
      const first = NS_BASIS.find(([k]) => NS.errors[k]);
      if (first) { nsStep2(); $('#ns-b-' + first[0]).focus(); return null; }  // marked at the field; nothing is written
      return Bridge.call('create_substation', p.file, NS.name, null, nsSetup()).then((made) => {
        closeDialog(); settle();
        toast(`${NS.name} created.${left ? ` ${left} design ${left === 1 ? 'value is' : 'values are'} assumed: confirm ${left === 1 ? 'it' : 'them'} under Settings, Design basis.` : ''}`, 'check');
        return openProject(p.file).then(() => openSub(made.id));
      });
    }).catch((e) => { el.disabled = false; err('ns-err', e); });
  };
  function renameDialog(title, value, action, id) {
    dialog({ title, body: `<div class="stack">${field('Name', input('rn-name', value))}<p class="muted small">Only the name changes. The folder and the files keep theirs, so shared copies still match.</p><div id="rn-err"></div></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="${action}" data-id="${esc(id || '')}">Rename</button>` });
  }
  ACTIONS['rename-project'] = () => renameDialog('Rename the project', curProject().name, 'rename-project-do');
  ACTIONS['rename-substation'] = (el) => renameDialog('Rename the substation', (curProject().substations.find((s) => s.id === el.dataset.id) || {}).name || '', 'rename-substation-do', el.dataset.id);
  const renamed = (call, tab) => call.then((r) => { closeDialog(); settle(); toast(`Renamed to ${r.name}`, 'check'); return openProject(curProject().file, tab); }).catch((e) => err('rn-err', e));
  ACTIONS['rename-project-do'] = () => renamed(Bridge.call('rename_project', curProject().file, $('#rn-name').value), 'info');
  ACTIONS['rename-substation-do'] = (el) => renamed(Bridge.call('rename_substation', curProject().file, el.dataset.id, $('#rn-name').value), 'substations');
  ACTIONS['delete-substation'] = (el) => {
    const s = curProject().substations.find((x) => x.id === el.dataset.id) || { id: el.dataset.id, name: el.dataset.id };
    dialog({ title: `Delete ${esc(s.name)}?`, body: `<div class="stack"><p>The substation's folder and its documents in the register are removed. A backup of the whole project is saved first, under Backup and share.</p><div id="ds-err"></div></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--danger" data-action="delete-substation-do" data-id="${esc(s.id)}">${icon('trash')}Delete substation</button>` });
  };
  ACTIONS['delete-substation-do'] = (el) => {
    const p = curProject();
    Bridge.call('delete_substation', p.file, el.dataset.id).then((r) => {
      closeDialog(); if (S.sub === el.dataset.id) S.sub = null;
      toast(`Substation deleted. Backup saved: ${String(r.backup || '').split(/[\\/]/).pop()}`, 'trash');
      return openProject(p.file);
    }).catch((e) => err('ds-err', e));
  };
  ACTIONS['delete-project'] = () => {
    const p = curProject();
    dialog({ title: 'Delete this project?', body: `<div class="stack"><p>The folder <span class="mono">${esc(p.path)}</span> and its ${count(p.substations.length, 'substation')} are removed from this PC. A copy is saved first as a <span class="mono">.bomproj</span> file that Import project file brings back.</p>
      ${field(`Type ${esc(p.name)} to confirm`, input('dp-name', ''))}<div id="dp-err"></div></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--danger" data-action="delete-project-do" disabled>Delete project</button>' });
  };
  document.addEventListener('input', (e) => { if (e.target.id === 'dp-name') { const b = $('[data-action="delete-project-do"]'); if (b) b.disabled = e.target.value.trim() !== curProject().name.trim(); } });
  ACTIONS['delete-project-do'] = () => {
    const p = curProject();
    Bridge.call('delete_project', p.file).then((r) => {
      closeDialog(); settle(); S.project = null; S.proj = null; S.sub = null; PROJECTS.state = 'idle'; go('#/home');
      toast(`Project deleted. Saved as ${r.saved}`, 'trash');
    }).catch((e) => err('dp-err', e));
  };

  /* ---------- Backup and share ---------- */
  function loadBackups(p) {
    p.backups = 'loading';
    Bridge.call('list_backups', p.file).then((list) => { p.backups = list; }).catch((err) => { p.backups = []; fail(err); }).then(() => App.render());
  }
  const backupRows = (p) => (p.real ? (Array.isArray(p.backups) ? p.backups : []) : p.backups.map((b) => ({ path: b.file, saved: b.date, size: null, sizeText: b.size, library_name: b.lib, library_version: '', note: b.note })));
  const projectShare = (p) => {
    if (p.real && p.backups === null) loadBackups(p);
    const rows = backupRows(p);
    return `<div class="stack pr-share">
    <section><h3>Share this project</h3>
      <p class="muted pr-share-lede">Export writes one <span class="mono">.bomproj</span> file with the project and all its substations. Send it by email or Teams. Build outputs and the Backups folder are not included. The file records the library version the project was built with.</p>
      <div class="row"><button class="btn btn--primary" data-action="export-project">${icon('upload')}Export project…</button><button class="btn btn--secondary" data-action="import-project">${icon('download')}Import project file…</button></div></section>
    <section><div class="row pr-share-head"><h3>Backups</h3><button class="btn btn--secondary btn--sm" data-action="backup-now">${icon('backup')}Back up now</button></div>
      <p class="muted lede-block mb-3">A backup is a saved copy of the whole project in its <span class="mono">Backups</span> folder, in the same file format. Restore opens it the way an import does. Keep a copy of that folder somewhere safe as well.</p>
      ${p.backups === 'loading' ? '<p class="muted">Reading the Backups folder…</p>' : rows.length ? `<div class="table-wrap"><table class="table"><thead><tr><th>Backup</th><th>Saved</th><th class="num">Size</th><th>Library</th><th class="pr-w-240"><span class="sr-only">Actions</span></th></tr></thead><tbody>
        ${rows.map((b) => `<tr><td class="mono">${esc(String(b.path).split(/[\\/]/).pop())}${b.note ? `<span class="cell-sub pr-sans">${esc(b.note)}</span>` : ''}${b.problem ? `<span class="cell-sub pr-sans pr-bad">${esc(b.problem)}</span>` : ''}</td><td>${esc(day(b.saved))}</td><td class="num">${esc(b.sizeText || kb(b.size))}</td><td>${esc([b.library_name, b.library_version].filter(Boolean).join(' ') || '—')}</td>
        <td class="nowrap pr-end"><button class="btn btn--secondary btn--sm" data-action="restore-backup" data-path="${esc(b.path)}" ${b.problem ? 'disabled' : ''}>Restore…</button> <button class="btn btn--ghost btn--sm" data-action="show-in-folder" data-path="${esc(b.path)}">Show in folder</button></td></tr>`).join('')}</tbody></table></div>`
        : `<div class="empty"><b>No backups yet.</b><div class="muted small">Use “Back up now” before a risky change, such as a library update.</div></div>`}</section></div>`;
  };
  ACTIONS['backup-now'] = () => {
    const p = curProject();
    Bridge.call('backup_project', p.file).then((saved) => { toast(`Backup saved: ${String(saved.path).split(/[\\/]/).pop()}`); loadBackups(p); }).catch(fail);
  };
  ACTIONS['show-in-folder'] = (el) => Bridge.call('show_in_folder', el.dataset.path).catch(fail);
  ACTIONS['export-project'] = () => {
    const p = curProject();
    dialog({ title: 'Export project', body: `<div class="stack">
      <p>One file with the whole project. Send it to a colleague; they choose Import project file.</p>
      <ul class="checklist"><li>${icon('check')}<span>The project's settings and the document register</span></li><li>${icon('check')}<span>${count(p.substations.length, 'substation')}: network, equipment, panels, settings</span></li><li>${icon('check')}<span>The library version it was built with, <span class="mono">${esc(p.library.name)} ${esc(p.library.builtWith)}</span>, recorded in the file</span></li><li class="no">${icon('x')}<span>Build outputs and the Backups folder are left out</span></li></ul></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="export-save">Choose where to save…</button>' });
  };
  ACTIONS['export-save'] = () => {
    const p = curProject(); closeDialog();
    Bridge.call('export_project', p.file).then((out) => { if (out) toast(`Exported ${String(out.path).split(/[\\/]/).pop()} (${kb(out.size)})`); }).catch(fail);
  };

  /* ---------- Import and restore: one review dialog over the dry-run ---------- */
  const PENDING = { path: '', restore: false, preview: null };
  function review(path, restore) {
    PENDING.path = path; PENDING.restore = restore;
    return Bridge.call(restore ? 'preview_backup_restore' : 'preview_project_import', path).then((preview) => { PENDING.preview = preview; reviewDialog(); }).catch(fail);
  }
  function reviewDialog() {
    const { preview: v, restore } = PENDING, m = v.manifest;
    const facts = `<dl class="kv pr-kv"><dt>File</dt><dd class="mono">${esc(v.file_name)}</dd><dt>Size</dt><dd>${kb(v.package_size)}</dd>${m ? `<dt>Project</dt><dd>${esc(v.name || m.project_id)}</dd><dt>Contains</dt><dd>${count(Object.keys(m.files).length, 'file')}</dd><dt>Built with</dt><dd>${esc([m.library_name, m.library_version].filter(Boolean).join(' ') || '—')}</dd><dt>Saved</dt><dd>${esc(day(m.created))}</dd>` : ''}</dl>`;
    const both = !restore && v.exists && v.suggested_id;  // keep both: import under a free id
    const clash = !v.can_import || !v.exists ? '' : restore ? banner('warn', '<b>Restoring replaces the project as it is now.</b> A backup of the current state is made first.')
      : banner('warn', `<b>This PC already has the project ${esc(v.name || v.project_id)}.</b> ${both ? 'Keep both imports this one as a second copy. Replace backs up your project first.' : 'Importing replaces it and backs up your project first.'}`);
    const primary = !v.can_import ? '' : both
      ? '<button class="btn btn--secondary" data-action="import-confirm" data-mode="replace">Replace my project</button><button class="btn btn--primary" data-action="import-confirm" data-mode="keep">Keep both</button>'
      : `<button class="btn btn--primary" data-action="import-confirm" data-mode="replace">${restore ? 'Restore' : v.exists ? 'Replace my project' : 'Import'}</button>`;
    dialog({ title: restore ? 'Restore a backup' : 'Import a project file', body: `<div class="stack">${clash}${facts}
      <ul class="checklist">${App.checkList(v.checks)}</ul>
      ${v.library_note ? banner('warn', esc(v.library_note)) : ''}</div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button>${primary}` });
  }
  ACTIONS['import-project'] = () => {
    Bridge.call('choose_file', 'bomproj').then((path) => path && review(path, false)).catch(fail);
  };
  ACTIONS['import-launched'] = () => review(S.app.project_file, false);
  ACTIONS['restore-backup'] = (el) => review(el.dataset.path, true);
  ACTIONS['import-confirm'] = (el) => {
    const { path, restore, preview } = PENDING, keep = el.dataset.mode === 'keep'; closeDialog();
    const call = restore ? Bridge.call('restore_backup', path)
      : keep ? Bridge.call('import_project', path, false, preview.suggested_id) : Bridge.call('import_project', path, !!preview.exists);
    call.then((result) => {
      if (S.app && path === S.app.project_file) S.launch = 'normal';
      toast(restore ? 'Backup restored. The previous state was backed up first.' : `Imported ${preview.name || result.manifest.project_id}`);
      if (result.library_note) toast(result.library_note, 'warn');
      return openProject(result.project_file, restore ? 'share' : 'substations');
    }).catch(fail);
  };
})();
