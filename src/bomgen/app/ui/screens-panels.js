/* Screens: the network Result card on Parts, and the Panels board and list, on bomgen.app.api (plan M10c).
   Every figure comes from substation_layout, which flattens M1c's layout_preview; this file only draws it.
   Moves, pins and deletes write layout.overrides and layout.removed at once through the bridge's
   writers, which refuse what the layout cannot take (docs/ui/editing.md, Panels board). The racks, their
   selection bar, keys and writes are the rack shared with Panel layout (rack.js, plan N9). */
(function () {
  const { esc, S, ACTIONS, SCREENS, badge, banner, tabs, pageHead, toast, dialog, closeDialog, $ } = App;
  const $$ = (q) => [...document.querySelectorAll(q)];
  const real = () => S.backend === 'yes' && S.project && S.project.real && S.sub;
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  /* Only generated panels follow pins and deletes; Build uses hand-written panel files as they are. */
  const editable = () => !!(LAY.data && LAY.data.generated);

  /* ---------- data: one layout per (project file, substation id) ---------- */
  const LAY = { key: '', state: 'idle', data: null, error: null };
  function layout() {
    const key = `${S.project.file}#${S.sub}`;
    if (LAY.key !== key) { Object.assign(LAY, { key, state: 'idle', data: null, error: null }); selected = ''; showIssues = false; SC.refusal = ''; showChanges = false; }
    if (LAY.state === 'idle') {
      LAY.state = 'loading';
      const current = () => LAY.key === key;
      Bridge.call('substation_layout', S.project.file, S.sub)
        .then((d) => { if (current()) { LAY.data = d; LAY.error = null; counted(d); } }).catch((err) => { if (current()) { LAY.error = err; if (LAY.data) toast(err.message, 'error'); } })  // with no layout, the failure block says it (plan G2)
        .then(() => { if (current()) { LAY.state = 'loaded'; App.render(); } });
    }
    return LAY.state === 'loaded' ? LAY : null;
  }
  /* The rail falls back on the substation's panel count while a layout reloads, so keep it current. */
  const counted = (d) => { const sub = App.curSub(); if (sub && !d.reason) sub.panels = d.list.length; };

  /* ---------- Result card (called from screens-parts.js) ---------- */
  /* `count(key, label, derived)`: the Parts form's control for a switch count per side (M72); `held(keys)`: the
     saved counts' reset buttons while the sizing refuses them. */
  function resultCard(o = {}) {
    const l = layout();
    if (!l || !l.data) return `<div class="card"><h3>Result</h3><p class="row pv-mt-3"><span class="spinner"></span>Calculating…</p></div>`;
    const d = l.data, p = d.plan;
    if (!p) return `<div class="card"><h3>Result</h3><p class="muted small pv-mt-2">${esc(d.reason || 'Appears when the IED count and the equipment are set.')}</p>${d.detail ? `<p class="muted small pv-mt-2">${esc(d.detail)}</p>` : ''}${o.held ? o.held() : ''}</div>`;  // M151: an engine stop's own text under the sentence
    const ring = p.topology === 'ring';
    const count = (key, label, dv, n) => (o.count ? o.count(key, label, dv) : `<span class="dv"><span class="dv-label">${label}</span><span class="dv-val">${n}</span></span>`);
    const [b1, b2] = p.budget, brow = (label, f) => `<tr><td>${label}</td><td class="num">${b1[f]}</td><td class="num">${b2[f]}</td></tr>`;
    return `<div class="card"><h3>Result</h3><p class="muted small pv-lede">Worked out by the engine. Select a count to set your own.</p>
      <div class="result-counts" role="group" aria-label="Switches on each side">${count('n.l1_per_side', 'L1 switches', p.l1_count, p.l1_per_side)}${count('n.l2_per_side', 'L2 switches', p.l2_count, p.l2_per_side)}</div>
      <table class="table table--plain pv-mt-3" aria-label="Port budget, busier side"><thead><tr><th>Ports, busier side</th><th class="num">L1</th><th class="num">L2</th></tr></thead><tbody>
        ${brow('All ports', 'ports')}${brow('Reserved', 'reserved')}${brow('Kept spare', 'spare')}${brow('In use', 'used')}${brow('<b>Free</b>', 'free')}</tbody></table>
      <p class="muted small pv-mt-2">Reserved: L1 ${esc(b1.reserved_rule)}; L2 ${esc(b2.reserved_rule)}. Spare: ${esc(b1.spare_rule)}. ${ring ? plural(p.rings_per_side, 'ring') : plural(p.l1_links_per_side, 'L1 to L2 link')} on each side.</p>
      ${p.ied_ports ? `<table class="table table--plain pv-mt-3" aria-label="IED ports from the schedule"><thead><tr><th>IED ports</th><th class="num">A</th><th class="num">B</th></tr></thead><tbody>${p.ied_ports.map((x) => `<tr><td><span class="mono">${esc(x.speed)} ${esc(x.media)}</span>${x.lands_on === 'l2' ? ' <span class="muted small">on L2</span>' : ''}</td><td class="num">${x.a}</td><td class="num">${x.b}</td></tr>`).join('')}</tbody></table>` : ''}
      ${p.external_links && p.external_links.length ? `<table class="table table--plain pv-mt-3" aria-label="External links"><thead><tr><th>External links</th><th class="num">A</th><th class="num">B</th></tr></thead><tbody>${p.external_links.map((x) => `<tr><td>${esc(x.name)} <span class="muted small mono">${esc(x.speed)} ${esc(x.media)} on ${x.lands_on.toUpperCase()}</span></td><td class="num">${x.a}</td><td class="num">${x.b}</td></tr>`).join('')}</tbody></table>` : ''}
      <p class="small pv-mt-3">L1 switch: ${esc(p.l1_name)}${p.l1_pinned ? ' (pinned)' : ''}. L2 switch: ${esc(p.l2_name)}.</p>
      <p class="small pv-mt-2">${p.ied_count} field IEDs${p.ied_ports ? ' in the schedule' : ''} need ${p.l1_per_side} ${p.l1_per_side === 1 ? 'L1 switch' : 'L1 switches'} on each side, ${p.l1_usable_ports} usable ports each.</p>
      <p class="muted small pv-mt-2">${ring ? 'Rings: two ports close each ring.' : 'Star: each L1 switch has one uplink to its L2 switch plus an A–B interlink.'}</p>
      <a class="btn btn--secondary btn--sm pv-mt-3" href="#/panels">${icon('panels')}See the panels</a></div>`;
  }
  App.network = { resultCard, reload: () => { LAY.state = 'idle'; } };
  App.onDiskChange(() => { LAY.state = 'idle'; });
  /* The id of generated panel n in the last layout read, for the panel editor and whereToFix. */
  App.generatedPanelId = (n) => { const p = LAY.data && LAY.data.panels.find((x) => x.number === n); return p ? p.id : null; };
  App.panelsShowChanges = () => { showChanges = true; S.tab.panels = 'board'; };  // after a Parts input is saved
  /* The rail's Panels count: the panel files of the last layout read for the open substation, or null. */
  App.panelCount = () => (real() && LAY.state === 'loaded' && LAY.data && LAY.key === `${S.project.file}#${S.sub}` && !LAY.data.reason ? LAY.data.list.length : null);

  /* ---------- Panels ---------- */
  let selected = '';  // `${panel}:${key}:${side}` of the selected unit
  const uid = (p, u) => `${p.number}:${u.key}:${u.side || ''}`;
  const unitOf = (id) => { for (const p of LAY.data.panels) for (const u of p.units) if (uid(p, u) === id) return { p, u }; return null; };
  let showIssues = false, busy = false, showChanges = false;  // busy: laying out the panels
  const isBusy = () => busy || App.rack.busy();
  /* The board on show: the rack's keys and actions act here (N16: on no other screen). */
  const onBoard = () => App.route().a === 'panels' && !App.route().b && real() && LAY.data && !LAY.data.reason && (S.tab.panels || 'board') === 'board';
  const SC = App.rack.screen({
    route: 'panels', say: 'pv-drag-say', refusal: '',
    on: onBoard, editable, data: () => LAY.data, find: unitOf, sel: () => selected,
    select: (id) => { selected = id; App.render(); },
    uidOf: (n, u) => `${n}:${u.key}:${u.side || ''}`,
    pname: (p) => p.cabinet_name,
    written: (reply) => { LAY.data = reply.page; counted(reply.page); },
  });
  const issueList = (xs) => `<ul class="pv-issues">${xs.slice(0, 8).map((i) => `<li>${esc(i.message)}</li>`).join('')}</ul>`;
  const issuesBanner = (d) => {
    if (!d.generated) {  // one banner: what the board is, and what the layout would report
      const n = d.issues.length;
      return `<div class="pv-mb-3">${banner('info', `<b>Hand-written panels.</b> The board shows what the automatic layout would write. Build uses your panel files as they are, so the board cannot move, pin or delete devices.${n && showIssues ? `<div class="pv-issues-head">Running it would report ${plural(n, 'problem')}:</div>${issueList(d.issues)}` : ''}`,
        (n ? `<button class="btn btn--secondary btn--sm" data-action="pv-issues" aria-expanded="${showIssues}">${showIssues ? 'Hide' : `Show ${plural(n, 'problem')}`}</button>` : '')
        + (d.panels.length ? '<button class="btn btn--secondary btn--sm" data-action="pv-generate">Lay out panels from the equipment</button>' : ''))}</div>`;
    }
    const errors = d.issues.filter((i) => i.level === 'error'), warnings = d.issues.filter((i) => i.level === 'warning');
    return (errors.length ? `<div class="pv-mb-3">${banner('bad', `<b>${plural(errors.length, 'layout error')}.</b> Build is blocked until they are fixed.${issueList(errors)}`, '<a class="btn btn--secondary btn--sm" href="#/checks">Open checks</a>')}</div>` : '')
      + (warnings.length ? `<div class="pv-mb-3">${banner('warn', `<b>${plural(warnings.length, 'layout warning')}.</b>${issueList(warnings)}`)}</div>` : '');
  };
  ACTIONS['pv-issues'] = () => { showIssues = !showIssues; App.render(); };
  ACTIONS['pv-layout-copy'] = () => {  // M151
    const text = `${LAY.data.reason}\n${LAY.data.detail}`;
    const fallback = () => { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); };
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).catch(fallback).then(() => toast('Copied'));
  };

  SCREENS.panels = () => {
    if (!real()) return `<div class="page">${pageHead('Panels')}<div class="empty"><b>Open a substation first.</b></div></div>`;
    const { b } = App.route();
    if (b) return App.panelEditor(b);
    const l = layout();
    if (!l || !l.data) return `<div class="page">${LAY.error ? pageHead('Panels') + App.failure({ title: 'Could not lay out the panels', doing: 'laying out the panels', error: LAY.error, cache: LAY }) : pageHead('Panels', 'Laying out the panels…')}</div>`;
    const d = l.data;
    /* M151: an engine stop reads as on Checks, the sentence in words with the engine's own text under it */
    if (d.reason) return `<div class="page">${pageHead('Panels', 'Laid out from the equipment and network.')}${banner('bad', `<b>No layout.</b> ${esc(d.reason)}${d.detail ? `<div class="small muted">${esc(d.detail)}</div>` : '.'}`,
      `${App.fixButtons(d.problems)}${d.detail ? '<button class="btn btn--ghost btn--sm" data-action="pv-layout-copy">Copy details</button>' : ''}`)}</div>`;
    const t = ['board', 'list'].includes(S.tab.panels) ? S.tab.panels : 'board';
    return `<div class="page page--wide">${pageHead('Panels', d.generated ? 'Placed by the engine from the equipment and network. Drag a device to another panel or position, or pin it where it is. A pair moves together; hold Alt to move one unit.' : 'Laid out by the engine from the equipment and network.', headActions(d))}
      ${tabs('panels', [['board', 'Board'], ['list', 'List']], t, 'Panels view')}
      <div role="tabpanel" aria-labelledby="tab-panels-${t}" class="pv-mt-4">${t === 'board' ? board(d) : list(d)}</div></div>`;
  };

  /* Undo covers the pins, moves and deletes of the board and Panel layout (one history); Reset to automatic
     releases every pin and deleted unit. */
  function headActions(d) {
    const none = !(d.overrides.length + d.removed.length), add = `<button class="btn btn--secondary" data-action="pv-add-panel">${icon('plus')}Add hand-written panel…</button>`;
    if (!d.generated) return add;
    const hist = App.rack.history();
    return `${add}<button class="btn btn--secondary" data-action="pv-undo" aria-keyshortcuts="Control+Z" ${hist.length && !isBusy() ? '' : 'disabled'} title="${hist.length ? 'Undo the last change on the board or Panel layout (Ctrl+Z)' : 'Nothing to undo yet'}">${icon('undo')}Undo</button>
      <button class="btn btn--secondary" data-action="pv-reset" ${none || isBusy() ? `disabled title="Nothing is pinned or deleted"` : ''}>Reset to automatic</button>`;
  }

  /* Add hand-written panel…: a cabinet the layout doesn't make, such as a WS console. It is listed
     after the generated panels and opens on Devices. A panel lists at least one device, so the
     dialog asks for the first. */
  ACTIONS['pv-add-panel'] = () => {
    Bridge.call('panel_parts', S.project.file, S.sub).then((parts) => {
      const cats = [...new Set(parts.map((x) => x.category))], twice = parts.filter((x, i) => parts.some((y, j) => j !== i && y.label === x.label));
      dialog({ title: 'Add a hand-written panel', body: `<div class="stack">
        ${App.field('Name', App.input('ap-name', '', { placeholder: 'For example WS Console' }), 'Its tag prefix is made from it; you can change it later.')}
        ${App.field('Cabinet number', App.input('ap-number', '', { mono: true }))}
        ${App.field('Kind', App.select('ap-kind', [['console', 'Console'], ['network', 'Network cabinet']], 'console'))}
        ${App.field('First device', `<select class="select" id="ap-part">${cats.map((c) => `<optgroup label="${esc(c)}">${parts.filter((x) => x.category === c).map((x) => `<option value="${esc(x.part_id)}">${esc(x.label)}${twice.includes(x) ? ` (${esc(x.part_id)})` : ''}</option>`).join('')}</optgroup>`).join('')}</select>`, 'Add the others on the panel\'s Devices tab.')}
        <div id="ap-err" class="err small" role="alert"></div></div>`,
        actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="pv-add-panel-go">Add panel</button>' });
      $('#ap-name').focus();
    }).catch((e) => toast(e.message, 'error'));
  };
  ACTIONS['pv-add-panel-go'] = (el) => {
    const v = (id) => $('#' + id).value.trim(), say = (m) => { $('#ap-err').innerHTML = `${icon('error')}<span>${esc(m)}</span>`; };
    if (!v('ap-name')) { say('Enter a name.'); $('#ap-name').focus(); return; }
    if (!v('ap-number')) { say('Enter the cabinet number.'); $('#ap-number').focus(); return; }
    el.disabled = true;
    const name = v('ap-name');
    Bridge.call('add_panel', S.project.file, S.sub, { name, cabinet_number: v('ap-number'), kind: v('ap-kind'), part_id: v('ap-part') }).then((r) => {
      if (!r.written) { el.disabled = false; say(r.issues.map((i) => i.message).join(' ')); return; }
      closeDialog(); LAY.state = 'idle'; App.devicePreview.reload(); if (App.curSub()) App.curSub().panels += 1;
      S.tab.panel = 'devices'; App.go(`#/panels/${r.id}/devices`);
      toast(`Added ${name}`);
    }).catch((e) => { el.disabled = false; say(e.message); });
  };

  function board(d) {
    if (!d.panels.length) return `<div class="empty pv-empty"><b>No panels yet.</b><div class="muted small pv-lede">Panels are placed once the network has an IED count and equipment.</div><a class="btn btn--primary" href="#/parts">${icon('parts')}Open Parts</a></div>`;
    App.rack.learn(d);
    const sel = selected ? unitOf(selected) : null, partner = App.rack.partner(SC, sel);
    const changes = d.overrides.length + d.removed.length;
    const pairs = [...new Set(d.panels.map((p) => p.pair))];
    const errs = (n) => d.issues.filter((i) => i.level === 'error' && (n == null || i.panel === n)).length;
    const shown = d.generated && errs() ? (n) => errs(n) : () => null;  // each rack's problem line, under the errors banner
    const rack = (p) => App.rack.draw(p, { name: p.cabinet_name, href: `#/panels/${p.id}`, side: p.side, capacity_u: p.capacity_u, used_u: p.used_u, uid: (u) => uid(p, u),
      selected, partner, movable: d.generated, action: 'pv-select-dev', keys: 'pv-keys', waist_u: d.waist_u, waist_mm: d.waist_height_mm, reserved_u: d.reserved_u, problems: shown(p.number) });
    const counts = changes ? `<button class="btn btn--ghost btn--sm" data-action="pv-changes" aria-expanded="${showChanges}">${[d.overrides.length ? `${d.overrides.length} pinned` : '', d.removed.length ? `${d.removed.length} deleted` : ''].filter(Boolean).join(' · ')}${icon('chevd')}</button>` : '<span class="muted small">Nothing pinned or deleted</span>';
    return `<div class="board-wrap${isBusy() ? ' is-busy' : ''}" aria-busy="${isBusy()}">
      ${App.rack.refusal(SC)}
      ${issuesBanner(d)}
      ${App.rack.bar(SC, counts)}
      ${d.generated ? App.rack.keysLine('pv-keys') : ''}
      ${changes && showChanges ? changesList(d) : ''}
      ${d.generated ? '<div class="drag-say" id="pv-drag-say" role="status" aria-live="polite"></div>' : ''}
      <div class="board" role="group" aria-label="Panels">${pairs.map((k) => { const cols = d.panels.filter((p) => p.pair === k); return `<div class="pair"><div class="pair-head">Pair ${k} <span class="muted">· panels ${cols.map((p) => p.number).join(' and ')}</span></div><div class="pair-cols">${cols.map(rack).join('')}</div></div>`; }).join('')}</div>
      <p class="muted small pv-mt-3">${plural(d.panels.length, 'panel')} from the layout${d.list.some((p) => p.manual) ? `, ${d.list.filter((p) => p.manual).length} hand-written (${d.list.filter((p) => p.manual).map((p) => esc(p.cabinet_name)).join(', ')})` : ''}.</p></div>`;
  }

  function list(d) {
    const used = Object.fromEntries(d.panels.map((p) => [p.id, p]));
    return `<div class="table-wrap"><table class="table table--comfort"><thead><tr><th>Sheet</th><th>Cabinet</th><th>Name</th><th>Written by</th><th>Side</th><th class="num">Rack space</th></tr></thead>
      <tbody>${d.list.map((p) => { const lp = p.generated ? used[p.id] : null; return `<tr><td class="mono">${esc(p.sheet)}</td><td class="mono">${esc(p.cabinet_number)}</td><td><a href="#/panels/${esc(p.id)}" class="pv-name">${esc(p.cabinet_name)}</a></td>
        <td>${p.generated ? 'Layout' : p.manual ? 'Hand-written (manual)' : 'Hand-written'}</td><td>${p.side ? 'Side ' + esc(p.side) : '—'}</td><td class="num">${lp ? `${lp.used_u} of ${lp.capacity_u} U` : '—'}</td></tr>`; }).join('')}</tbody></table>
      <div class="table-foot"><span>One sheet per cabinet, in the order shown</span></div></div>`;
  }

  /* ---------- the board's own writes: the list of pins and deletions, reset, and laying out the panels ---------- */
  const write = (change, said, ic) => App.rack.write(SC, change, said, ic);
  ACTIONS['pv-undo'] = () => App.rack.undo(SC);
  ACTIONS['pv-changes'] = () => { showChanges = !showChanges; App.render(); };
  ACTIONS['pv-unpin-at'] = (el) => { const d = LAY.data, o = d.overrides[+el.dataset.i]; write({ overrides: d.overrides.filter((_, i) => i !== +el.dataset.i) }, `Unpinned ${App.rack.describe(o)}`); };
  ACTIONS['pv-restore-at'] = (el) => { const d = LAY.data, r = d.removed[+el.dataset.i]; write({ removed: d.removed.filter((_, i) => i !== +el.dataset.i) }, `Restored ${App.rack.unitName(r)}`); };
  ACTIONS['pv-reset'] = () => {
    const d = LAY.data;
    dialog({ title: 'Reset to automatic?', body: `<p>This releases ${[d.overrides.length ? plural(d.overrides.length, 'pin') : '', d.removed.length ? plural(d.removed.length, 'deleted device') : ''].filter(Boolean).join(' and ')}. The layout then places every device again. You can undo it.</p>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="pv-reset-go">Reset to automatic</button>' });
  };
  /* Hand-written panels to generated ones: the bridge copies the files it replaces first. */
  ACTIONS['pv-generate'] = () => {
    const d = LAY.data, ids = d.panels.map((p) => p.id);
    const replaced = d.list.filter((p) => !p.generated && !p.manual && ids.includes(p.id));
    const dropped = d.list.filter((p) => !p.generated && !p.manual && !ids.includes(p.id));
    dialog({ title: 'Lay out panels from the equipment?', body: `<p>${replaced.length ? `This replaces ${plural(replaced.length, 'hand-written panel file')} with panels` : 'This writes the panels'} laid out from the equipment. ${replaced.length ? 'Copies are kept in <span class="mono">panels/hand-written-…/</span>.' : ''}</p>
      ${dropped.length ? `<p>${dropped.map((p) => esc(p.cabinet_name)).join(', ')} ${dropped.length === 1 ? 'is' : 'are'} no longer listed, so ${dropped.length === 1 ? 'it leaves' : 'they leave'} the BOM; the ${dropped.length === 1 ? 'file stays' : 'files stay'}.</p>` : ''}
      <p>The board can then move, pin and delete devices.</p>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="pv-generate-go">Lay out panels</button>' });
  };
  ACTIONS['pv-generate-go'] = () => {
    closeDialog();
    busy = true; App.render();
    Bridge.call('generate_panels', S.project.file, S.sub).then((r) => {
      LAY.data = r.page; counted(r.page); App.rack.forget(); showIssues = false; App.devicePreview.reload();
      toast(`Laid out ${plural(r.written.length, 'panel')}.${r.backup ? ` Hand-written files copied to panels/${r.backup.split(/[\\/]/).pop()}.` : ''}`);
    }).catch((err) => toast(err.message, 'error')).then(() => { busy = false; App.render(); });
  };
  ACTIONS['pv-reset-go'] = () => { closeDialog(); showChanges = false; write({ overrides: [], removed: [] }, 'Reset to automatic'); };
  function changesList(d) {
    const act = (a, i, t) => (d.generated ? `<button class="btn btn--ghost btn--sm" data-action="${a}" data-i="${i}">${t}</button>` : '');
    const rows = [...d.overrides.map((o, i) => `<li><span>${icon('pin')}Pinned ${esc(App.rack.describe(o))}</span>${act('pv-unpin-at', i, 'Unpin')}</li>`),
      ...d.removed.map((r, i) => `<li><span>${icon('trash')}Deleted ${esc(App.rack.unitName(r))}</span>${act('pv-restore-at', i, 'Restore')}</li>`)];
    return `<div class="pv-mb-3"><ul class="changes">${rows.join('')}</ul></div>`;
  }

  /* ---------- drag and drop: the bridge says which panels can take the move; the insertion line marks the place ---------- */
  let drag = null;  // { id, u, from, alone, fits: {panel: true|false|undefined}, why, tops: {"panel:position": U|null}, at: {panel, index}, el }
  const panelOf = (n) => LAY.data.panels.find((p) => p.number === n);
  const cabinet = (n) => { const p = panelOf(n); return p ? p.cabinet_name : `Panel ${n}`; };
  const sentence = (t) => { const x = String(t).replace(/^./, (m) => m.toUpperCase()); return /[.!?]$/.test(x) ? x : x + '.'; };
  function probe(n) {
    const u = drag.u;
    if (!App.rack.sideFits(u, n)) { drag.fits[n] = false; drag.why[n] = `A side ${u.side} unit goes in ${u.side === 'A' ? 'an odd' : 'an even'} panel.`; return; }
    const d = drag, move = App.rack.moveOf(u, n, {}, d.alone);
    Bridge.call('check_layout', S.project.file, S.sub, [...App.rack.others(SC, u, d.alone), move], LAY.data.removed)
      .then((r) => { if (drag === d) { d.fits[n] = r.fits; d.why[n] = r.issues[0] ? r.issues[0].message : ''; paint(); } }).catch(() => {});
  }
  function clearMarks() { document.body.classList.remove('is-drop-bad'); $$('.board .elev.drop-ok, .board .elev.drop-bad').forEach((x) => x.classList.remove('drop-ok', 'drop-bad')); $$('.eu.ins-before, .eu.ins-after').forEach((x) => x.classList.remove('ins-before', 'ins-after')); }
  const tiles = (n) => [...document.querySelectorAll(`.board .elev[data-panel="${n}"] .eu`)];
  /* The drop's place among the panel's rack devices, top down: the unit leaves its own place first. */
  function dropAt(d) {
    const own = tiles(d.at.panel).findIndex((x) => x.dataset.uid === d.id);
    return d.at.index + (own >= 0 && own < d.at.index ? 0 : 1);
  }
  /* Where the drop would land (rack_place) in words, "14" or "24 and 26", asked once per panel and position: undefined until the engine answers, null where it places no unit. The caption alone reads it; the drop writes the position. */
  function placeAt(d, n, spot) {
    const k = `${n}:${spot}`;
    if (!(k in d.tops)) {
      d.tops[k] = undefined;
      Bridge.call('rack_place', S.project.file, S.sub, [...App.rack.others(SC, d.u, d.alone), App.rack.moveOf(d.u, n, { position: spot }, d.alone)])
        .then((r) => { if (drag === d) { d.tops[k] = App.rack.landed(r.tops); paint(); } }).catch(() => { if (drag === d) { d.tops[k] = null; paint(); } });
    }
    return d.tops[k];
  }
  const says = App.rack.says;
  function paint() {
    clearMarks();
    if (!drag || !drag.at) { App.dragSay('pv-drag-say', '', drag ? says.nothing(drag.u, drag.alone) : ''); return; }
    const n = drag.at.panel, cols = drag.u.side && !drag.alone ? App.rack.pairPanels(n) : [n];
    const ok = drag.fits[n];
    document.body.classList.toggle('is-drop-bad', ok === false);  // the captured block sets the cursor, so say it on the body
    cols.forEach((k) => { const c = document.querySelector(`.board .elev[data-panel="${k}"]`); if (c && ok !== undefined) c.classList.add(ok ? 'drop-ok' : 'drop-bad'); });
    if (ok) { const devs = tiles(n), i = drag.at.index; if (devs[i]) devs[i].classList.add('ins-before'); else if (devs.length) devs[devs.length - 1].classList.add('ins-after'); }
    /* polish L1.6: the same in words, so the drop is not told by colour alone */
    const spot = dropAt(drag), top = ok ? placeAt(drag, n, spot) : undefined;
    if (ok === undefined || (ok && top === undefined)) App.dragSay('pv-drag-say', '', says.checking(n));
    else if (ok) App.dragSay('pv-drag-say', 'ok', says.fits(App.rack.moveOf(drag.u, n, top == null ? { position: spot } : { top_u: top }, drag.alone)));
    else App.dragSay('pv-drag-say', 'bad', says.cannot(drag.why[n] || `${cabinet(n)} cannot take it`));
  }
  /* The shared pointer drag (drag.js): a press becomes a drag after 4 px; Alt moves one unit of a pair. */
  function startDrag(el, e) {
    const sel = unitOf(el.dataset.uid); if (!sel) return false;
    drag = { id: el.dataset.uid, u: sel.u, from: sel.p.number, alone: e.altKey && !!sel.u.side, fits: {}, why: {}, tops: {}, at: null, el };
    el.classList.add('is-dragging'); document.body.classList.add('is-dragging-dev');
    LAY.data.panels.forEach((x) => probe(x.number));
    return true;
  }
  function moveDrag(e) {
    const under = document.elementFromPoint(e.clientX, e.clientY);
    const col = under && under.closest('.board .elev[data-panel]'); if (!col) { drag.at = null; paint(); return; }
    const n = +col.dataset.panel;
    const index = tiles(n).filter((x) => { const r = x.getBoundingClientRect(); return r.top + r.height / 2 < e.clientY; }).length;  // the gap under the pointer
    drag.at = { panel: n, index };
    paint();
  }
  /* Ends a drag; only a drop that was not cancelled writes. A refused drop still lands, so the banner can say why. */
  function endDrag(cancelled) {
    const d = drag; drag = null;
    clearMarks();
    App.dragSay('pv-drag-say', '', cancelled ? 'Move cancelled' : '');
    $$('.eu.is-dragging').forEach((x) => x.classList.remove('is-dragging')); document.body.classList.remove('is-dragging-dev');
    if (cancelled || !d.at) return;
    const n = d.at.panel, u = d.u, position = dropAt(d);
    if (n === d.from && position === tiles(n).findIndex((x) => x.dataset.uid === d.id) + 1) return;  // dropped where it is
    if (d.fits[n] === false) { SC.refusal = d.why[n] ? sentence(d.why[n]) : `${cabinet(n)} cannot take ${u.name}.`; App.render(); return; }
    App.rack.pin(SC, u, App.rack.moveOf(u, n, { position }, d.alone), d.alone);  // written at the U it gives (Q135 (6))
  }
  App.pointerDrag({ handle: '.board .eu.is-movable[data-uid]', enabled: () => onBoard() && editable() && !isBusy(), start: startDrag, move: moveDrag, drop: () => endDrag(false), cancel: () => endDrag(true) });

  ACTIONS['pv-select-dev'] = (el) => { selected = selected === el.dataset.uid ? '' : el.dataset.uid; App.render(); const n = $(`[data-uid="${CSS.escape(el.dataset.uid)}"]`); if (n) n.focus(); };
})();
