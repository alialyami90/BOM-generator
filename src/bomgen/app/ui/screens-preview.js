/* Screen: Preview on bomgen.app.api (plan M10d). Every figure comes from preview_substation, which flattens the
   engine's build result; this file only lays the rows out. */
(function () {
  const { esc, S, ACTIONS, SCREENS, badge, banner, tabs, pageHead, toast, go, $, dialog, closeDialog, field, input } = App;
  const LOOSE = 'loose-material';  // not a panel id: those name panel files
  const PLATES = 'nameplates';
  const SUMMARY = 'summary';
  const HISTORY = 'history';
  const SPARES = 'spares';
  const CABLES = 'cables';
  const NOTES = 'notes';
  const IEDS = 'ied-schedule';
  const real = () => S.backend === 'yes' && S.project && S.project.real && S.sub;
  const GROUPS = { A: 'Enclosure', B: 'Main equipment', C: 'Network and IO accessories', D: 'Cabinet housekeeping', E: 'AC distribution', F: 'DC distribution', G: 'Terminal blocks', H: 'Grounding' };  // the spec's group names, labels only
  const fmt = (n, d = 1) => Number(n).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
  const seg = (code) => esc(code || '').replace(/([+\-])/g, '$1<wbr>');  // long codes break between segments
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;

  const P = { key: '', state: 'idle', data: null, error: null };
  App.onDiskChange(() => { P.state = 'idle'; });
  App.preview = { reload: () => { P.state = 'idle'; } };  // after a write that changes the sheet set
  function page() {
    const key = `${S.project.file}#${S.sub}`;
    if (P.key !== key) Object.assign(P, { key, state: 'idle', data: null, error: null });
    if (P.state === 'idle') {
      P.state = 'loading';
      const current = () => P.key === key;
      Bridge.call('preview_substation', S.project.file, S.sub)
        .then((d) => { if (current()) { P.data = d; P.error = null; } }).catch((err) => { if (current()) { P.error = err; if (P.data) toast(err.message, 'error'); } })  // with no preview, the failure block says it (plan G2)
        .then(() => { if (current()) { P.state = 'loaded'; App.render(); } });
    }
    return P.state === 'loaded' ? P : null;
  }

  let grp = 'all'; let q = ''; let showHwio = false; let viewKey = '';
  SCREENS.preview = () => {
    if (!real()) return `<div class="page">${pageHead('Workbook preview')}<div class="empty"><b>Open a substation first.</b></div></div>`;
    const p = page();
    if (!p || !p.data) return `<div class="page">${pageHead('Workbook preview', P.error ? '' : 'Running the engine…')}${P.error ? App.failure({ title: 'Could not build the workbook preview', doing: 'building the workbook preview', error: P.error, cache: P }) : ''}</div>`;
    const d = p.data;
    if (viewKey !== p.key) { grp = 'all'; q = ''; viewKey = p.key; }  // each substation opens unfiltered
    const errors = d.problems.filter((x) => x.level === 'error').length;
    if (d.reason) {  // M151: an engine stop reads as on Checks, the sentence in words with the engine's own text under it
      return `<div class="page">${pageHead('Workbook preview', 'What the workbook will contain.')}
        ${banner('bad', `<b>No workbook preview.</b> ${esc(d.reason)}${d.detail ? `<div class="small muted">${esc(d.detail)}</div>` : `${errors ? ' must be fixed first' : ''}.`}`,
          `<a class="btn btn--secondary btn--sm" href="#/checks">Open checks</a>${d.detail ? '<button class="btn btn--ghost btn--sm" data-action="wp-copy">Copy details</button>' : ''}`)}</div>`;
    }
    // polish-v07 N17.13: a cabinet sheet's tab is its sheet number, muted, and the panel's name, cut at
    // 24 characters with the full name as its title; the strip scrolls
    // the workbook's order: panel sheets, loose material, nameplates, then the calculations (ADR 0020, 0026)
    const cabinetTab = (x) => (x.cabinet ? [x.panel_id, '', `<span class="wp-tab-no">${esc(x.sheet)} ·</span><span class="wp-tab-name">${esc(x.cabinet)}</span>`, x.cabinet] : [x.panel_id, `Sheet ${x.sheet}`, '', '']);
    const sheets = [...d.panels.map(cabinetTab),
      ...(d.loose ? [[LOOSE, `${d.loose.sheet} (${d.loose.rows.length})`, '', 'Shipped loose, not in a panel']] : []),
      ...(d.nameplates ? [[PLATES, `${d.nameplates.sheet} (${d.nameplates.panels.reduce((n, x) => n + x.plates.length, 0)})`, '', 'One plate per tagged unit']] : []),
      ['power', 'Power', '', d.calc_sheets.power], ['heatdiss', 'Heat dissipation', '', d.calc_sheets.heat_dissipation],
      ['heatcalc', 'Heat calculations', '', d.calc_sheets.heat_calculations],
      ...(d.summary ? [[SUMMARY, `${d.summary.sheet} (${d.summary.rows.length})`, '', 'Every part totalled by ordering code']] : []),
      ...(d.spares ? [[SPARES, `${d.spares.sheet} (${d.spares.rows.length})`, '', 'Spares from the policy and your edits']] : []),
      ...(d.cables ? [[CABLES, `${d.cables.sheet} (${d.cables.rows.length})`, '', 'The loose rows that are cables']] : []),
      ...(d.notes ? [[NOTES, `${d.notes.sheet} (${d.notes.rows.length})`, '', 'Every row with a note']] : []),
      ...(d.ied_schedule ? [[IEDS, `${d.ied_schedule.sheet} (${d.ied_schedule.rows.length})`, '', 'The schedule behind the L1 switch count']] : []),
      ...(d.history ? [[HISTORY, d.history.sheet, '', 'Each issue with its names']] : [])];
    const { b } = App.route();
    let t = b || S.tab.preview;
    if (!sheets.some(([k]) => k === t)) t = sheets[0][0];
    S.tab.preview = t;
    const panel = t === LOOSE ? d.loose : d.panels.find((x) => x.panel_id === t);
    const body = panel ? bomView(panel, t === LOOSE, d.revision_marks) : t === PLATES ? nameplatesView(d.nameplates) : t === SUMMARY ? summaryView(d.summary) : t === SPARES ? sparesView(d.spares) : t === CABLES ? cablesView(d.cables) : t === NOTES ? notesView(d.notes) : t === IEDS ? iedView(d.ied_schedule) : t === HISTORY ? historyView(d.history) : t === 'power' ? powerView(d) : t === 'heatdiss' ? heatDissView(d) : heatCalcView(d);
    return `<div class="page">${pageHead('Workbook preview', 'What the workbook will contain. Values are calculated by the engine; only Mark as revised is set here.',
      `<a class="btn btn--primary" href="#/build">${icon('build')}Continue to Build</a>`)}
      ${tabs('preview', sheets, t, 'Workbook sheets')}
      <div role="tabpanel" aria-labelledby="tab-preview-${esc(t)}">${body}</div></div>`;
  };

  /* ---------- BOM sheet ---------- */
  const matches = (r) => (grp === 'all' || r.group === grp) && (!q || [r.tag, r.description, r.make, r.model, r.ordering_code].join(' ').toLowerCase().includes(q.toLowerCase()));
  function bomRows(rows, filtering, notes, marked) {
    const cols = (showHwio ? 10 : 9) + (notes ? 1 : 0);
    let out = '', skip = 0;
    rows.forEach((r) => {
      if (filtering && !matches(r)) return;
      if (!filtering && r.separator_before) out += `<tr class="gap" aria-hidden="true"><td colspan="${cols}"></td></tr>`;
      let tag;
      if (!filtering && skip > 0) { skip -= 1; tag = ''; }
      else if (!filtering && r.tag_rows > 1) { skip = r.tag_rows - 1; tag = `<td class="merged mono" rowspan="${r.tag_rows}">${esc(r.tag || '')}</td>`; }
      else tag = `<td class="mono">${esc(r.tag || '')}</td>`;
      const rev = (c) => (r.revised.includes(c) ? 'changed' : '');
      // plan M79: a row the compare can't see is marked for the next issue, once per tag
      const on = r.tag && marked(r.tag);
      // polish-v07 L1.21: the button shows on the row's hover or focus; a marked row keeps its badge
      const mark = r.tag && tag ? `<td class="wp-mark-cell">${on ? badge('info', 'Marked') : ''}<button class="btn btn--ghost btn--sm wp-mark" data-action="pv-mark" data-tag="${esc(r.tag)}" aria-pressed="${on ? 'true' : 'false'}" title="${on ? esc(on.reason || 'Marked as revised') + '. Click to clear the mark.' : 'Highlight this row as revised in the next issue'}">Mark</button></td>` : '<td></td>';
      out += `<tr><td class="muted wp-w-34">${r.group}</td><td class="num wp-w-56">${r.sr}</td>${tag}<td class="wrap pv-desc ${rev('D')}">${esc(r.description).replace(/\n/g, '<br>')}</td><td class="num wp-w-70 ${rev('E')}">${esc(r.qty)}</td><td class="${rev('F')}">${esc(r.make || '')}</td><td class="mono pv-code ${rev('G')}">${seg(r.model)}</td><td class="mono pv-code ${rev('H')}">${r.ordering_code && r.ordering_code === r.model ? '<span class="muted small pv-same" title="The workbook repeats the model here">Same as model</span>' : seg(r.ordering_code)}</td>${showHwio ? `<td class="num">${r.hwio || ''}</td>` : ''}${notes ? `<td class="wrap small pv-note">${esc(r.note || '')}</td>` : ''}${mark}</tr>`;
    });
    return out;
  }
  const head = (notes) => `<thead><tr><th title="Group (preview only)">Grp</th><th class="num">SR.NO</th><th>Item designation</th><th>Description</th><th class="num">Quantity</th><th>Make</th><th>Model</th><th>Ordering code</th>${showHwio ? '<th class="num">HWIO</th>' : ''}${notes ? '<th title="Preview only: never printed on the BOM">Notes</th>' : ''}<th title="Mark a row as revised for the next issue (preview only)">Revised</th></tr></thead>`;
  let markPanel = null;  // the sheet whose rows the Mark buttons name
  function bomView(p, loose, marks) {
    markPanel = loose ? null : p.panel_id;
    const marked = (tag) => marks.find((m) => (m.panel_id || null) === markPanel && m.tag === tag);
    const counts = {}; p.rows.forEach((r) => { counts[r.group] = (counts[r.group] || 0) + 1; });
    const filtering = grp !== 'all' || !!q;
    const notes = p.rows.some((r) => r.note);  // plan M71: a Notes column, preview only
    const out = bomRows(p.rows, filtering, notes, marked);
    return `<div class="toolbar">
      <label class="sr-only" for="bom-grp">Show group</label>
      <select class="select wp-grp" id="bom-grp" data-action="pv-grp"><option value="all">All groups</option>${Object.keys(GROUPS).filter((g) => counts[g]).map((g) => `<option value="${g}" ${grp === g ? 'selected' : ''}>${g}  ${esc(GROUPS[g])} (${counts[g]})</option>`).join('')}</select>
      <div class="input-wrap wp-filter"><label class="sr-only" for="pv-q">Filter rows</label>${icon('search')}<input class="input" id="pv-q" type="search" placeholder="Filter rows" value="${esc(q)}"></div>
      <span class="sp"></span>
      ${loose ? `<a class="btn btn--secondary btn--sm wp-mr-3" href="#/loose">${icon('edit')}Edit the list</a>` : ''}
      <label class="switch"><input type="checkbox" data-action="pv-hwio" ${showHwio ? 'checked' : ''}>HWIO column</label></div>
      <div class="sheet-title">${esc(p.title[0])}<small>${esc(p.title[1])}</small></div>
      <div class="table-wrap wp-bom"><table class="table">${head(notes)}<tbody>${out || `<tr class="empty-row"><td colspan="9">No rows match. Clear the filter to see all ${p.rows.length} rows.</td></tr>`}</tbody></table></div>
      <div class="row wp-foot"><span class="muted small">${plural(p.rows.length, 'row')} · Groups (A to H) and the HWIO column are for review. The issued sheet shows neither, and the HWIO column is hidden in the workbook.</span><span class="muted small">${loose ? 'HWIO total' : 'Panel HWIO total'}: <b>${p.hwio_total}</b></span></div>`;
  }
  ACTIONS['pv-grp'] = (el) => { grp = el.value; App.render(); };
  ACTIONS['wp-copy'] = () => {
    const text = `${P.data.reason}\n${P.data.detail}`;
    const fallback = () => { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); };
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).catch(fallback).then(() => toast('Copied'));
  };
  /* plan M79: marks are stored on the substation until Build as issued records them */
  const same = (m, tag) => (m.panel_id || null) === markPanel && m.tag === tag;
  function saveMarks(marks, done) {
    Bridge.call('set_substation_field', S.project.file, S.sub, ['revision_marks'], marks.length ? marks : null)
      .then(() => { P.state = 'idle'; toast(done); App.render(); }).catch((err) => toast(err.message, 'error'));
  }
  ACTIONS['pv-mark'] = (el) => {
    const tag = el.dataset.tag, marks = P.data.revision_marks;
    if (marks.some((m) => same(m, tag))) { saveMarks(marks.filter((m) => !same(m, tag)), `Cleared the mark on ${tag}`); return; }
    dialog({ title: `Mark ${esc(tag)} as revised`, body: `<div class="form"><p>The whole row is highlighted yellow in the next issue, and Build as issued lists it with the compare's changes. The mark is recorded with that issue, then cleared.</p>
      ${field('Reason', input('pv-mark-why', '', { placeholder: 'For example, New firmware' }).replace('data-dirty="1"', 'data-dirty="0"'), 'Optional. Shown in the change list and kept with the issue.')}</div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="pv-mark-do" data-tag="${esc(tag)}">Mark as revised</button>` });
    setTimeout(() => { const n = $('#pv-mark-why'); if (n) n.focus(); }, 0);
  };
  ACTIONS['pv-mark-do'] = (el) => {
    const tag = el.dataset.tag, reason = $('#pv-mark-why').value.trim();
    closeDialog();
    saveMarks([...P.data.revision_marks, { ...(markPanel ? { panel_id: markPanel } : {}), tag, ...(reason ? { reason } : {}) }], `Marked ${tag} as revised`);
  };
  ACTIONS['pv-hwio'] = (el) => { showHwio = el.checked; App.render(); };
  document.addEventListener('input', (e) => { if (e.target.id === 'pv-q') { q = e.target.value; const pos = e.target.selectionStart; App.render(); const n = $('#pv-q'); if (n) { n.focus(); n.setSelectionRange(pos, pos); } } });

  /* ---------- Nameplates sheet (ADR 0026): one plate per tagged unit, in each panel's row order ---------- */
  function nameplatesView(n) {
    let i = 0;
    const rows = n.panels.map((x) => x.plates.map((pl) => `<tr><td class="num">${++i}</td><td class="nowrap">${esc(x.cabinet || x.panel_id)}</td><td class="mono">${esc(pl.text)}</td><td>${esc(pl.device)}</td></tr>`).join('')).join('');
    return `<div class="table-wrap wp-tall wp-narrow"><table class="table"><thead><tr><th class="num">S.No</th><th>Panel</th><th>Plate text</th><th>Device</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="muted small wp-mt-2">${plural(i, 'plate')}. Each panel's BOM orders them in its last group H row.</p>`;
  }

  /* ---------- Summary BOM (ADR 0035): parts totalled by ordering code across every sheet ---------- */
  function summaryView(m) {
    const rows = m.rows.map((r, i) => `<tr><td class="num">${i + 1}</td><td class="wrap">${esc(r.description.split('\n')[0])}</td><td class="num">${esc(String(r.qty))}</td><td>${esc(r.make || '')}</td><td class="mono">${esc(r.model || '')}</td><td class="mono">${esc(r.ordering_code || '')}</td><td class="wrap small">${esc(r.where_used)}</td></tr>`).join('');
    return `<div class="table-wrap wp-tall"><table class="table"><thead><tr><th class="num">S.No</th><th>Description</th><th class="num">Qty</th><th>Make</th><th>Model</th><th>Ordering code</th><th>Where used</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="muted small wp-mt-2">${plural(m.rows.length, 'line')}. In the workbook each quantity is a formula over the BOM sheets' cells.</p>`;
  }

  /* ---------- Spare Parts (plan M64): spares from the design basis policy and the substation's edits ---------- */
  function sparesView(m) {
    const rows = m.rows.map((r, i) => `<tr><td class="num">${i + 1}</td><td class="wrap">${esc(r.description.split('\n')[0])}</td><td class="num">${r.installed == null ? '' : r.installed}</td><td class="num">${r.spare}</td><td>${esc(r.make || '')}</td><td class="mono">${esc(r.model || '')}</td><td class="mono">${esc(r.ordering_code || '')}</td><td class="small">${esc(r.basis)}</td></tr>`).join('');
    return `<div class="table-wrap wp-tall"><table class="table"><thead><tr><th class="num">S.No</th><th>Description</th><th class="num">Installed</th><th class="num">Spare</th><th>Make</th><th>Model</th><th>Ordering code</th><th>Basis</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="muted small wp-mt-2">${plural(m.rows.length, 'line')}. <a href="#/spares">Edit them on Spares.</a></p>`;
  }

  /* ---------- Cable Schedule (plan M65): the loose rows that carry cable data ---------- */
  function cablesView(m) {
    const rows = m.rows.map((r, i) => `<tr><td class="num">${i + 1}</td><td class="mono">${esc(r.from_tag)}</td><td class="mono">${esc(r.to_tag)}</td><td class="wrap">${esc(r.type)}</td><td class="num">${r.length_m == null ? '' : r.length_m}</td><td class="num">${esc(String(r.qty))}</td><td>${esc(r.make || '')}</td><td class="mono">${esc(r.model || '')}</td><td class="mono">${seg(r.ordering_code)}</td></tr>`).join('');
    return `<div class="table-wrap wp-tall"><table class="table"><thead><tr><th class="num">S.No</th><th>From</th><th>To</th><th>Type</th><th class="num">Length (m)</th><th class="num">Qty</th><th>Make</th><th>Model</th><th>Ordering code</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="muted small wp-mt-2">${plural(m.rows.length, 'cable row')}. In the workbook each quantity is a formula on the Loose Material sheet. <a href="#/loose">Edit them on Loose material.</a></p>`;
  }

  /* ---------- Notes (plan M71): every row with a note, when Build adds the sheet ---------- */
  function notesView(m) {
    const rows = m.rows.map((r, i) => `<tr><td class="num">${i + 1}</td><td>${esc(r.sheet)}</td><td class="mono">${esc(r.tag || '')}</td><td class="wrap">${esc(r.description)}</td><td class="wrap">${esc(r.note)}</td></tr>`).join('');
    return `<div class="table-wrap wp-tall"><table class="table"><thead><tr><th class="num">S.No</th><th>Sheet</th><th>Tag</th><th>Description</th><th>Note</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="muted small wp-mt-2">${plural(m.rows.length, 'note')}. Notes print only on this sheet.</p>`;
  }

  /* ---------- IED Schedule (plan M80): the schedule rows and their ports per side ---------- */
  function iedView(m) {
    const rows = m.rows.map((r, i) => `<tr><td class="num">${i + 1}</td><td>${esc(r.bay)}</td><td>${esc(r.ied)}</td><td class="num">${r.qty}</td><td class="num">${r.ports}</td><td>${esc(r.speed)} ${esc(r.media)}</td><td>${esc(r.attachment)}</td><td>${esc(r.lands_on)}</td><td class="num">${r.side_a}</td><td class="num">${r.side_b}</td></tr>`).join('');
    return `<div class="table-wrap wp-tall"><table class="table"><thead><tr><th class="num">S.No</th><th>Bay</th><th>IED</th><th class="num">Qty</th><th class="num">Ports per IED</th><th>Port</th><th>Attachment</th><th>Lands on</th><th class="num">Side A ports</th><th class="num">Side B ports</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="muted small wp-mt-2">${plural(m.rows.length, 'line')}. The sheet adds the totals per speed, media and landing as formulas. <a href="#/parts">Edit the schedule on Parts.</a></p>`;
  }

  /* ---------- Revision History (ADR 0036): recorded issues, then the current revision ---------- */
  function historyView(h) {
    const rows = h.rows.map((r) => `<tr><td class="mono">${esc(r.rev)}</td><td class="mono">${esc(r.date)}</td><td class="wrap">${r.description ? esc(r.description) : '<span class="muted">Not issued yet</span>'}</td><td>${esc(r.prepared || '')}</td><td>${esc(r.checked || '')}</td><td>${esc(r.approved || '')}</td></tr>`).join('');
    return `<div class="table-wrap wp-wide"><table class="table"><thead><tr><th>Rev</th><th>Date</th><th>Description</th><th>Prepared</th><th>Checked</th><th>Approved</th></tr></thead><tbody>${rows}</tbody></table></div>
      <p class="muted small wp-mt-2">Issues are recorded by Build as issued. The names come from the document register under Project, Documents.</p>`;
  }

  /* ---------- Calculation sheets ---------- */
  const name = (x) => esc(x.cabinet || x.panel_id || 'PSA Auxiliary Equipment');
  function block(title, b) {
    if (!b) return '';
    return `<h3 class="wp-h3">${title}</h3><div class="table-wrap"><table class="table"><thead><tr><th class="num">S.No</th><th>Supply</th><th>Component</th><th class="num">Qty</th><th>Make</th><th>Model</th><th class="num">Unit W</th><th class="num">Total W</th><th>Load</th><th class="num">MCB A</th></tr></thead><tbody>
      ${b.lines.map((r, i) => `<tr><td class="num">${i + 1}</td><td>${esc(r.supply)} ${esc(r.supply_type)}</td><td class="wrap">${esc(r.description.split('\n')[0])}</td><td class="num">${r.qty}</td><td>${esc(r.make || '')}</td><td class="mono">${esc(r.model || '')}</td><td class="num">${fmt(r.unit_w)}</td><td class="num">${fmt(r.total_w)}</td><td>${r.load_type === 'CONTINUOUS' ? 'Continuous' : 'Intermittent'}</td><td class="num">${r.device_mcb_a}</td></tr>`).join('')}
      <tr class="band"><td colspan="7">TOTAL POWER (W), with ${Math.round(b.margin * 100)}% margin</td><td class="num">${fmt(b.total_w)}</td><td colspan="2"></td></tr></tbody></table></div>`;
  }
  const powerView = (d) => {
    const p = d.power;
    if (!p) return '<p class="muted">The engine gives no power figures for this substation.</p>';
    return `<div class="metric-row wp-mb-3"><div><span class="muted small">DC load</span><b>${fmt(p.dc_total_w)} W</b></div><div><span class="muted small">AC load</span><b>${fmt(p.ac_total_w)} W</b></div><div><span class="muted small">Total power</span><b>${fmt(p.total_w)} W</b></div></div>
      ${p.cabinets.map((c) => `<h2 class="wp-mt-6">${name(c)}</h2>${block('DC loads', c.dc)}${block('AC loads', c.ac)}`).join('')}
      ${p.external ? `<h2 class="wp-mt-6">External equipment</h2>${block('DC loads', p.external)}` : ''}`;
  };
  const heatDissView = (d) => {
    if (!d.heat_dissipation) return '<p class="muted">The engine gives no heat figures for this substation.</p>';
    return `<p class="muted small wp-mb-2">Heat is the device power with no margin.</p>
      ${d.heat_dissipation.map((h) => `<h3 class="wp-h3">${name(h)}</h3><div class="table-wrap"><table class="table"><thead><tr><th class="num">S.No</th><th>Component</th><th class="num">Qty</th><th class="num">Unit W</th><th class="num">Unit BTU/h</th><th class="num">Total BTU/h</th><th class="num">Total W</th></tr></thead><tbody>
        ${h.lines.map((r, i) => `<tr><td class="num">${i + 1}</td><td class="wrap">${esc(r.description.split('\n')[0])}</td><td class="num">${r.qty}</td><td class="num">${fmt(r.unit_w)}</td><td class="num">${fmt(r.unit_btu_h)}</td><td class="num">${fmt(r.total_btu_h)}</td><td class="num">${fmt(r.total_w)}</td></tr>`).join('')}
        <tr class="band"><td colspan="5">TOTAL</td><td class="num">${fmt(h.total_btu_h)}</td><td class="num">${fmt(h.total_w)}</td></tr></tbody></table></div>`).join('')}`;
  };
  const enough = (ok) => (ok ? badge('ok', 'Enough', 'check') : badge('bad', 'Not enough', 'error'));
  const heatCalcView = (d) => {
    const h = d.heat_calculations;
    if (!h) return '<p class="muted">The engine gives no heat figures for this substation.</p>';
    const forced = h.cabinets.filter((c) => c.ventilation !== 'natural'), natural = h.cabinets.filter((c) => c.ventilation === 'natural');
    return `${forced.length ? `<h3 class="wp-mb-2">Forced ventilation</h3>
      <div class="table-wrap wp-narrow"><table class="table table--comfort"><thead><tr><th>Cabinet</th><th class="num">Heat (W)</th><th class="num">Required airflow (m³/h)</th><th class="num">Fan airflow (m³/h)</th><th>Result</th></tr></thead><tbody>
        ${forced.map((c) => `<tr><td>${name(c)}</td><td class="num">${fmt(c.forced.heat_w)}</td><td class="num">${fmt(c.forced.required_m3h)}</td><td class="num">${fmt(c.forced.fan_m3h, 0)}</td><td>${enough(c.forced.passes)}</td></tr>`).join('')}
        ${h.line_up ? `<tr class="band"><td>Line-up, treated as one volume</td><td></td><td class="num">${fmt(h.line_up.required_m3h)}</td><td class="num">${fmt(h.line_up.fan_m3h, 0)}</td><td>${enough(h.line_up.passes)}</td></tr>` : ''}</tbody></table></div>` : ''}
      ${natural.map((c) => `<h3 class="wp-h3-natural">Natural convection: ${name(c)}</h3>
        <div class="metric-row wp-narrow"><div><span class="muted small">Surface area</span><b>${fmt(c.natural.area_m2, 3)} m²</b></div><div><span class="muted small">Temperature rise</span><b>${fmt(c.natural.delta_t_c, 2)} °C</b></div><div><span class="muted small">Limit (TMax − TInt)</span><b>${fmt(c.natural.limit_c, 0)} °C</b></div></div>
        <div class="wp-mt-3 wp-narrow">${c.natural.passes ? banner('ok', 'The rise is under the limit, so natural convection is enough.') : banner('bad', 'The rise is over the limit; natural convection is not enough for this cabinet.')}</div>`).join('')}`;
  };
})();
