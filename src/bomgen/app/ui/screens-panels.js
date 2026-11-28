/* Screens: the network Result card on Parts, and the Panels board and list, on bomgen.app.api (plan M10c).
   Every figure comes from substation_layout, which flattens M1c's layout_preview; this file only draws it.
   Moves, pins and deletes write layout.overrides and layout.removed at once through the bridge's
   writers, which refuse what the layout cannot take (docs/ui/editing.md, Panels board). */
(function () {
  const { esc, S, ACTIONS, SCREENS, badge, banner, tabs, pageHead, toast, dialog, closeDialog, $ } = App;
  const $$ = (q) => [...document.querySelectorAll(q)];
  const real = () => S.backend === 'yes' && S.project && S.project.real && S.sub;
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  const U = 18; // px per rack unit on the board, as in the design prototype
  /* Only generated panels follow pins and deletes; Build uses hand-written panel files as they are. */
  const editable = () => !!(LAY.data && LAY.data.generated);

  /* ---------- data: one layout per (project file, substation id) ---------- */
  const LAY = { key: '', state: 'idle', data: null, error: null };
  function layout() {
    const key = `${S.project.file}#${S.sub}`;
    if (LAY.key !== key) { Object.assign(LAY, { key, state: 'idle', data: null, error: null }); selected = ''; showIssues = false; history.length = 0; refusal = ''; showChanges = false; }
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
  const name = (u) => u.name;  // its row's name as Parts gives it, "(2 of 3)" on a row with several (design ruling 4, M135)
  const part = (u) => (name(u).startsWith(u.part_name) ? '' : u.part_name);  // make and model (polish N11.39)
  const uid = (p, u) => `${p.number}:${u.key}:${u.side || ''}`;
  let showIssues = false;
  /* N16: the keys the board handles below (keydown), beside the selection bar and in each unit's description. */
  const kbd = (k) => `<kbd class="kbd">${k}</kbd>`;
  const KEYS = `<p class="board-keys" id="pv-keys">Keys: ${kbd('Enter')} or ${kbd('Space')} selects a device or clears the selection. ${kbd('Alt+↑')} or ${kbd('Alt+↓')} moves it up or down in its panel, ${kbd('Alt+←')} or ${kbd('Alt+→')} to the panel or pair before or after; a move pins it. ${kbd('Delete')} deletes the selected device from the BOM. ${kbd('Ctrl+Z')} undoes. ${kbd('Esc')} cancels a drag.</p>`;
  const HELP = 'Blank plates are the gaps under a device that has no cable manager below it. They are not in the BOM. A switch, firewall or patch panel counts with its 1 U cable manager.';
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

  /* Undo covers the board's writes; Reset to automatic releases every pin and deleted unit. */
  function headActions(d) {
    const none = !(d.overrides.length + d.removed.length), add = `<button class="btn btn--secondary" data-action="pv-add-panel">${icon('plus')}Add hand-written panel…</button>`;
    if (!d.generated) return add;
    return `${add}<button class="btn btn--secondary" data-action="pv-undo" ${history.length && !busy ? '' : 'disabled'} title="${history.length ? 'Undo the last change on the board' : 'Nothing to undo yet'}">${icon('undo')}Undo</button>
      <button class="btn btn--secondary" data-action="pv-reset" ${none || busy ? `disabled title="Nothing is pinned or deleted"` : ''}>Reset to automatic</button>`;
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
    let sel = null;
    learn(d);
    d.panels.forEach((p) => p.units.forEach((u) => { if (uid(p, u) === selected) sel = { p, u }; }));
    const changes = d.overrides.length + d.removed.length;
    const pairs = [...new Set(d.panels.map((p) => p.pair))];
    return `<div class="board-wrap${busy ? ' is-busy' : ''}" aria-busy="${busy}">
      ${refusal ? `<div class="pv-mb-3">${banner('bad', `<b>Not moved.</b> ${esc(refusal)} Nothing was changed.`, '<button class="btn btn--ghost btn--icon btn--sm" data-action="pv-refusal-close" aria-label="Close">' + icon('x') + '</button>')}</div>` : ''}
      ${issuesBanner(d)}
      <div class="board-bar" role="status" aria-live="polite">
        ${sel ? `<div class="sel-bar"><span><b>${esc(name(sel.u))}</b>${sel.u.label === name(sel.u) ? '' : ' ' + esc(sel.u.label)} · ${sel.u.side ? 'Side ' + sel.u.side : 'Common'} · ${sel.u.height_u} U${sel.u.cable_manager_u ? ` + ${sel.u.cable_manager_u} U cable manager` : ''} · ${esc(sel.p.cabinet_name)}${sel.u.pinned ? ' · pinned' : ''}</span><span class="sp"></span>
          ${!d.generated ? '' : sel.u.pinned ? `<button class="btn btn--ghost btn--sm" data-action="pv-unpin">${icon('pin')}Unpin</button>` : `<button class="btn btn--ghost btn--sm" data-action="pv-pin">${icon('pin')}Pin here</button>`}
          ${d.generated ? `<button class="btn btn--ghost btn--sm" data-action="pv-move" aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown Alt+ArrowLeft Alt+ArrowRight">${icon('move')}Move…</button>
          <button class="btn btn--ghost btn--sm" data-action="pv-delete">${icon('trash')}Delete${sel.u.side ? ' pair' : ''}</button>` : ''}
          <button class="btn btn--ghost btn--icon btn--sm" data-action="pv-clear-sel" aria-label="Clear selection">${icon('x')}</button></div>`
          : `<div class="row board-hint"><span class="muted small">Select a device to see its part and size.</span><span class="board-help" tabindex="0" role="img" aria-label="${esc(HELP)}" title="${esc(HELP)}">${icon('help')}</span><span class="sp"></span>${changes ? `<button class="btn btn--ghost btn--sm" data-action="pv-changes" aria-expanded="${showChanges}">${[d.overrides.length ? `${d.overrides.length} pinned` : '', d.removed.length ? `${d.removed.length} deleted` : ''].filter(Boolean).join(' · ')}${icon('chevd')}</button>` : '<span class="muted small">Nothing pinned or deleted</span>'}</div>`}
      </div>
      ${d.generated ? KEYS : ''}
      ${changes && showChanges ? changesList(d) : ''}
      ${d.generated ? '<div class="drag-say" id="pv-drag-say" role="status" aria-live="polite"></div>' : ''}
      <div class="board" role="group" aria-label="Panels">${pairs.map((k) => { const cols = d.panels.filter((p) => p.pair === k); return `<div class="pair"><div class="pair-head">Pair ${k} <span class="muted">· panels ${cols.map((p) => p.number).join(' and ')}</span></div><div class="pair-cols">${cols.map((p) => column(p, d.reserved_u, sel, d.generated)).join('')}</div></div>`; }).join('')}</div>
      <p class="muted small pv-mt-3">${plural(d.panels.length, 'panel')} from the layout${d.list.some((p) => p.manual) ? `, ${d.list.filter((p) => p.manual).length} hand-written (${d.list.filter((p) => p.manual).map((p) => esc(p.cabinet_name)).join(', ')})` : ''}.</p></div>`;
  }

  function column(p, reserved, sel, movable) {
    const pct = Math.round((p.used_u / p.capacity_u) * 100);
    const rack = p.units.filter((u) => u.block_u > 0);
    const partner = sel && sel.u.side ? `${sel.u.key}:${sel.u.side === 'A' ? 'B' : 'A'}` : '';
    const cards = [];
    rack.forEach((u) => {
      const id = uid(p, u), isSel = id === selected, isPartner = partner && `${u.key}:${u.side}` === partner;
      const atWaist = u.waist && !u.away_from_waist, off = u.away_from_waist;  // the engine's rule, as on Panel layout (M152)
      cards.push(`<div class="dev ${u.cable_manager_u ? 'has-cm' : ''} ${isSel ? 'is-sel' : ''} ${isPartner ? 'is-partner' : ''} ${u.pinned ? 'is-pinned' : ''} ${movable ? 'is-movable' : ''}" tabindex="0" role="button" aria-pressed="${isSel}"${movable ? ' aria-describedby="pv-keys"' : ''} data-action="pv-select-dev" data-uid="${esc(id)}" style="height:${u.block_u * U}px"
        aria-label="${esc(name(u))}${part(u) ? ', ' + esc(part(u)) : ''}${u.side ? ', side ' + u.side : ', common'}, ${u.block_u} U${u.cable_manager_u ? ' including a 1 U cable manager' : ''}${u.pinned ? ', pinned by an override' : ''}${atWaist ? ', at waist height' : ''}${off ? ', away from waist height' : ''}${isSel ? ', selected' : ''}" title="${esc(u.label)}">
        <span class="dev-row" style="height:${u.height_u * U - 2}px">${movable ? `<span class="dev-grip">${icon('grip')}</span>` : ''}${isSel ? `<span class="dev-sel">${icon('check')}</span>` : ''}<span class="dev-main"><b>${esc(name(u))}</b>${u.height_u >= 2 && part(u) ? `<span class="dev-part">${esc(part(u))}</span>` : ''}</span>${u.pinned ? `<span class="dev-flag" title="Pinned by an override: stays here when the network changes">${icon('pin')}</span>` : ''}${atWaist ? `<span class="dev-flag" title="Bottom edge at waist height">${icon('waist')}</span>` : ''}${off ? `<span class="dev-flag dev-flag--warn" title="Pinned away from waist height">${icon('warn')}</span>` : ''}<span class="dev-u">${u.height_u} U</span></span>${u.cable_manager_u ? `<span class="dev-cm">Cable manager<span class="dev-u">${u.cable_manager_u} U</span></span>` : ''}</div>`);
      if (u.plate_below_u) cards.push(`<div class="plate" style="height:${u.plate_below_u * U}px" title="Blank plate (not in the BOM)"></div>`);
    });
    const din = p.units.filter((u) => u.block_u === 0);
    return `<section class="bcol" data-panel="${p.number}" aria-label="${esc(p.cabinet_name)}, side ${esc(p.side || '')}, ${p.used_u} of ${p.capacity_u} U used">
      <header><a class="bcol-name" href="#/panels/${esc(p.id)}" title="Open ${esc(p.cabinet_name)}"><b>${esc(p.cabinet_name)}</b></a>${p.side ? `<span class="badge badge--plain">Side ${esc(p.side)}</span>` : ''}</header>
      <div class="umeter ${p.free_u < 3 ? 'is-full' : ''}" role="img" aria-label="${p.used_u} of ${p.capacity_u} U used"><i style="width:${Math.min(100, pct)}%"></i></div>
      <div class="ulabel"><b>${p.used_u}</b> of ${p.capacity_u} U used · ${p.free_u} U free</div>
      <div class="rack">${cards.join('')}${p.free_u > 0 ? `<div class="freeu" style="height:${p.free_u * U}px">${p.free_u} U free</div>` : ''}${reserved ? `<div class="reserve" style="height:${reserved * U}px"><span>${reserved} U kept free for expansion</span></div>` : ''}</div>
      <footer title="${esc(din.map(name).join(', '))}">${plural(p.din_rail, 'DIN-rail part')} · no rack space</footer></section>`;
  }

  function list(d) {
    const used = Object.fromEntries(d.panels.map((p) => [p.id, p]));
    return `<div class="table-wrap"><table class="table table--comfort"><thead><tr><th>Sheet</th><th>Cabinet</th><th>Name</th><th>Written by</th><th>Side</th><th class="num">Rack space</th></tr></thead>
      <tbody>${d.list.map((p) => { const lp = p.generated ? used[p.id] : null; return `<tr><td class="mono">${esc(p.sheet)}</td><td class="mono">${esc(p.cabinet_number)}</td><td><a href="#/panels/${esc(p.id)}" class="pv-name">${esc(p.cabinet_name)}</a></td>
        <td>${p.generated ? 'Layout' : p.manual ? 'Hand-written (manual)' : 'Hand-written'}</td><td>${p.side ? 'Side ' + esc(p.side) : '—'}</td><td class="num">${lp ? `${lp.used_u} of ${lp.capacity_u} U` : '—'}</td></tr>`; }).join('')}</tbody></table>
      <div class="table-foot"><span>One sheet per cabinet, in the order shown</span></div></div>`;
  }

  /* ---------- writing: pins, moves and deletes (docs/ui/editing.md, Panels board) ---------- */
  let busy = false, refusal = '', showChanges = false;
  const history = [];  // {overrides, removed} before each write, for Undo
  const unitOf = (id) => { for (const p of LAY.data.panels) for (const u of p.units) if (uid(p, u) === id) return { p, u }; return null; };
  const seen = {};  // device id -> {name, of}, kept so a deleted device still has its name
  const learn = (d) => d.panels.forEach((p) => p.units.forEach((u) => { seen[u.device] = { name: u.row, of: u.of }; }));
  /* A unit a pin or deletion names: "L1 switch (2 of 3, side A)", as the layout's sentences name it; "unit 4" when the row has no such unit. */
  const named = (device, unit, ...more) => {
    const s = seen[device], count = !unit ? '' : s && unit <= s.of ? (s.of > 1 ? `${unit} of ${s.of}` : '') : `unit ${unit}`;
    const bits = [count, ...more].filter(Boolean);
    return `${s ? s.name : device}${bits.length ? ` (${bits.join(', ')})` : ''}`;
  };
  const lower = (side) => (side ? side.toLowerCase() : null);
  /* An override that places this unit: its pair move, or a move of the unit itself. */
  const places = (o, u, alone) => (o.pair === u.device && (o.unit == null || o.unit === u.n) && !alone)
    || (o.device === u.device && (o.unit == null || o.unit === u.n) && (!o.side || !u.side || o.side === lower(u.side)));
  const pairPanels = (n) => (n % 2 ? [n, n + 1] : [n - 1, n]);
  const sideFits = (u, n) => !u.side || (u.side === 'A') === (n % 2 === 1);  // A units in odd panels, B in even
  const moveOf = (u, n, position, alone) => (u.side && !alone
    ? { pair: u.device, unit: u.n, panel: pairPanels(n), position }
    : { device: u.device, unit: u.n, side: alone ? lower(u.side) : null, panel: n, position });
  const describe = (o) => {
    const at = o.position ? `, position ${o.position}` : '';
    return o.pair ? `${named(o.pair, o.unit, 'pair')} to panels ${o.panel[0]} and ${o.panel[1]}${at}`
      : `${named(o.device, o.unit, o.side ? 'side ' + o.side.toUpperCase() : '')} to panel ${o.panel}${at}`;
  };
  const sentence = (t) => { const x = String(t).replace(/^./, (m) => m.toUpperCase()); return /[.!?]$/.test(x) ? x : x + '.'; };
  const unitName = (r) => named(r.device, r.unit, r.side ? 'side ' + r.side.toUpperCase() : '');

  /* Write overrides and/or removed; the bridge refuses what the layout cannot take. */
  function write(change, said, undoable = true, ic = 'pin') {
    if (!editable()) return Promise.resolve(false);
    const d = LAY.data, before = { overrides: d.overrides, removed: d.removed };
    const calls = [];
    if (change.overrides) calls.push(() => Bridge.call('set_layout_overrides', S.project.file, S.sub, change.overrides));
    if (change.removed) calls.push(() => Bridge.call('set_layout_removed', S.project.file, S.sub, change.removed));
    busy = true; refusal = ''; App.render();
    let chain = Promise.resolve(null);
    calls.forEach((call) => { chain = chain.then((prev) => (prev && !prev.written ? prev : call())); });
    return chain.then((reply) => {
      if (reply.written) {
        LAY.data = reply.page; App.devicePreview.reload();  // the preview shows the new pins on its next visit
        if (undoable) history.push(before);
        if (said) toast(said, ic, undoable ? () => ACTIONS['pv-undo']() : null);
      } else {
        refusal = sentence((reply.issues[0] && reply.issues[0].message) || 'The layout cannot take this change');
      }
      return reply.written;
    }).catch((err) => { toast(err.message, 'error'); return false; }).then((written) => { busy = false; App.render(); return written; });
  }
  ACTIONS['pv-undo'] = () => {
    const last = history.pop(); if (!last || busy) return;
    const d = LAY.data, change = {};
    if (JSON.stringify(last.overrides) !== JSON.stringify(d.overrides)) change.overrides = last.overrides;
    if (JSON.stringify(last.removed) !== JSON.stringify(d.removed)) change.removed = last.removed;
    write(change, 'Change undone', false, 'undo');
  };
  ACTIONS['pv-refusal-close'] = () => { refusal = ''; App.render(); };
  ACTIONS['pv-changes'] = () => { showChanges = !showChanges; App.render(); };
  ACTIONS['pv-pin'] = () => {
    const sel = unitOf(selected); if (!sel) return;
    const o = moveOf(sel.u, sel.p.number, sel.u.position, false);  // the position too, so the pin holds where it is
    write({ overrides: [...LAY.data.overrides.filter((x) => !places(x, sel.u, false)), o] }, `Pinned ${describe(o)}`);
  };
  ACTIONS['pv-unpin'] = () => {
    const sel = unitOf(selected); if (!sel) return;
    write({ overrides: LAY.data.overrides.filter((x) => !places(x, sel.u, false)) }, `Unpinned ${name(sel.u)}. The layout places it again.`);
  };
  ACTIONS['pv-unpin-at'] = (el) => { const d = LAY.data, o = d.overrides[+el.dataset.i]; write({ overrides: d.overrides.filter((_, i) => i !== +el.dataset.i) }, `Unpinned ${describe(o)}`); };
  ACTIONS['pv-restore-at'] = (el) => { const d = LAY.data, r = d.removed[+el.dataset.i]; write({ removed: d.removed.filter((_, i) => i !== +el.dataset.i) }, `Restored ${unitName(r)}`); };
  /* N16: a delete is announced in the toast's live region with its Undo (editing.md, the key map's Delete row),
     and the focus goes to the unit that followed it in its panel, else the one above, else the panel. */
  ACTIONS['pv-delete'] = () => {
    const sel = unitOf(selected); if (!sel) return;
    const u = sel.u, r = { device: u.device, unit: u.n };
    const rack = sel.p.units.filter((x) => x.block_u > 0), i = rack.indexOf(u);
    const near = [u, ...rack.slice(i + 1), ...rack.slice(0, i).reverse()].map((x) => uid(sel.p, x));  // u first: a refused delete keeps it
    const what = [u.of > 1 ? `${u.n} of ${u.of}` : '', part(u), u.side ? 'both units' : ''].filter(Boolean).join(', ');
    selected = '';
    write({ removed: [...LAY.data.removed, r], overrides: LAY.data.overrides.filter((x) => !places(x, u, false)) }, `Deleted ${u.row}${what ? ` (${what})` : ''} from the BOM. Press Ctrl+Z to undo.`, true, 'trash').then(() => {
      const id = near.find((x) => unitOf(x)), el = $(id ? `[data-uid="${CSS.escape(id)}"]` : `.bcol[data-panel="${sel.p.number}"] .bcol-name`);
      if (el) el.focus();
    });
  };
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
      LAY.data = r.page; counted(r.page); history.length = 0; showIssues = false; App.devicePreview.reload();
      toast(`Laid out ${plural(r.written.length, 'panel')}.${r.backup ? ` Hand-written files copied to panels/${r.backup.split(/[\\/]/).pop()}.` : ''}`);
    }).catch((err) => toast(err.message, 'error')).then(() => { busy = false; App.render(); });
  };
  ACTIONS['pv-reset-go'] = () => { closeDialog(); showChanges = false; write({ overrides: [], removed: [] }, 'Reset to automatic'); };
  function changesList(d) {
    const act = (a, i, t) => (d.generated ? `<button class="btn btn--ghost btn--sm" data-action="${a}" data-i="${i}">${t}</button>` : '');
    const rows = [...d.overrides.map((o, i) => `<li><span>${icon('pin')}Pinned ${esc(describe(o))}</span>${act('pv-unpin-at', i, 'Unpin')}</li>`),
      ...d.removed.map((r, i) => `<li><span>${icon('trash')}Deleted ${esc(unitName(r))}</span>${act('pv-restore-at', i, 'Restore')}</li>`)];
    return `<div class="pv-mb-3"><ul class="changes">${rows.join('')}</ul></div>`;
  }

  /* ---------- drag and drop: the bridge says which panels can take the move ---------- */
  let drag = null;  // { id, u, from, alone, fits: {panel: true|false|undefined}, why, at: {panel, index}, el }
  const onBoard = () => App.route().a === 'panels' && !App.route().b && real() && LAY.data && !LAY.data.reason && editable() && (S.tab.panels || 'board') === 'board';  // N16: the board's keys act on no other screen
  const others = (u, alone) => LAY.data.overrides.filter((x) => !places(x, u, alone));
  function probe(n) {
    const u = drag.u;
    if (!sideFits(u, n)) { drag.fits[n] = false; drag.why[n] = `${cabinet(n)} cannot take it: a side ${u.side} unit goes in ${u.side === 'A' ? 'an odd' : 'an even'} panel.`; return; }
    const d = drag, move = moveOf(u, n, null, d.alone);
    Bridge.call('check_layout', S.project.file, S.sub, [...others(u, d.alone), move], LAY.data.removed)
      .then((r) => { if (drag === d) { d.fits[n] = r.fits; d.why[n] = r.issues[0] ? r.issues[0].message : ''; paint(); } }).catch(() => {});
  }
  function clearMarks() { document.body.classList.remove('is-drop-bad'); $$('.bcol.drop-ok, .bcol.drop-bad').forEach((x) => x.classList.remove('drop-ok', 'drop-bad')); $$('.dev.ins-before, .dev.ins-after').forEach((x) => x.classList.remove('ins-before', 'ins-after')); }
  const cabinet = (n) => { const p = panelOf(n); return p ? p.cabinet_name : `Panel ${n}`; };
  /* The drop's place among the panel's rack devices: the unit leaves its own place first. */
  function dropAt(d) {
    const devs = [...document.querySelectorAll(`.bcol[data-panel="${d.at.panel}"] .dev`)];
    const own = devs.findIndex((x) => x.dataset.uid === d.id);
    return d.at.index + (own >= 0 && own < d.at.index ? 0 : 1);
  }
  function paint() {
    clearMarks();
    if (!drag || !drag.at) { App.dragSay('pv-drag-say', '', ''); return; }
    const n = drag.at.panel, cols = drag.u.side && !drag.alone ? pairPanels(n) : [n];
    const ok = drag.fits[n];
    document.body.classList.toggle('is-drop-bad', ok === false);  // the captured block sets the cursor, so say it on the body
    cols.forEach((k) => { const c = document.querySelector(`.bcol[data-panel="${k}"]`); if (c && ok !== undefined) c.classList.add(ok ? 'drop-ok' : 'drop-bad'); });
    if (ok) { const devs = [...document.querySelectorAll(`.bcol[data-panel="${n}"] .dev`)]; const i = drag.at.index; if (devs[i]) devs[i].classList.add('ins-before'); else if (devs.length) devs[devs.length - 1].classList.add('ins-after'); }
    /* polish L1.6: the same in words, so the drop is not told by colour alone */
    const where = cols.map(cabinet).join(' and '), spot = dropAt(drag);
    if (ok === undefined) App.dragSay('pv-drag-say', '', 'Checking…');
    else if (ok) App.dragSay('pv-drag-say', 'ok', `Drop in ${where}, position ${spot}`);
    else App.dragSay('pv-drag-say', 'bad', drag.why[n] ? sentence(drag.why[n]) : `${cabinet(n)} cannot take it.`);
  }
  /* The shared pointer drag (drag.js): a press becomes a drag after 4 px; Alt moves one unit of a pair. */
  function startDrag(el, e) {
    const sel = unitOf(el.dataset.uid); if (!sel) return false;
    drag = { id: el.dataset.uid, u: sel.u, from: sel.p.number, alone: e.altKey && !!sel.u.side, fits: {}, why: {}, at: null, el };
    el.classList.add('is-dragging'); document.body.classList.add('is-dragging-dev');
    LAY.data.panels.forEach((x) => probe(x.number));
    return true;
  }
  function moveDrag(e) {
    const under = document.elementFromPoint(e.clientX, e.clientY);
    const col = under && under.closest('.bcol[data-panel]'); if (!col) { drag.at = null; paint(); return; }
    const n = +col.dataset.panel, devs = [...col.querySelectorAll('.dev')];
    const index = devs.filter((x) => { const r = x.getBoundingClientRect(); return r.top + r.height / 2 < e.clientY; }).length;  // the gap under the pointer
    drag.at = { panel: n, index };
    paint();
  }
  /* Ends a drag; only a drop that was not cancelled writes. A refused drop still lands, so the banner can say why. */
  function endDrag(cancelled) {
    const d = drag; drag = null;
    clearMarks();
    App.dragSay('pv-drag-say', '', cancelled ? 'Move cancelled' : '');
    $$('.dev.is-dragging').forEach((x) => x.classList.remove('is-dragging')); document.body.classList.remove('is-dragging-dev');
    if (cancelled || !d.at) return;
    const n = d.at.panel, u = d.u, position = dropAt(d);
    if (n === d.from && position === u.position) return;  // dropped where it is
    if (d.fits[n] === false) { refusal = d.why[n] ? sentence(d.why[n]) : `${cabinet(n)} cannot take ${name(u)}.`; App.render(); return; }
    const move = moveOf(u, n, position, d.alone);
    write({ overrides: [...others(u, d.alone), move] }, `Pinned ${describe(move)}`);
  }
  App.pointerDrag({ handle: '.dev.is-movable[data-uid]', enabled: () => onBoard() && !busy, start: startDrag, move: moveDrag, drop: () => endDrag(false), cancel: () => endDrag(true) });

  /* ---------- keyboard moves and Move… (docs/ui/editing.md, Keyboard) ---------- */
  const panelOf = (n) => LAY.data.panels.find((p) => p.number === n);
  const rackCount = (n) => { const p = panelOf(n); return p ? p.units.filter((x) => x.block_u > 0).length : 0; };
  const landsIn = (u, n, alone) => (u.side && !alone ? pairPanels(n)[u.side === 'A' ? 0 : 1] : n);  // the panel this unit ends up in
  function focusSelected() { const n = selected && $(`[data-uid="${CSS.escape(selected)}"]`); if (n) n.focus(); }
  /* Pin u at panel n (the pair's panels for a pair) and position; the selection follows the unit. */
  function moveTo(u, from, n, position, alone) {
    if (n === from && position === u.position) return;
    const move = moveOf(u, n, position, alone), id = `${landsIn(u, n, alone)}:${u.key}:${u.side || ''}`;
    write({ overrides: [...others(u, alone), move] }, `Pinned ${describe(move)}`).then((written) => {
      if (written) { selected = id; App.render(); }
      focusSelected();
    });
  }
  function keyMove(key) {
    const sel = unitOf(selected); if (!sel || busy) return;
    const { p, u } = sel;
    if (key === 'ArrowUp' || key === 'ArrowDown') {
      const position = u.position + (key === 'ArrowUp' ? -1 : 1);
      if (position >= 1 && position <= rackCount(p.number)) moveTo(u, p.number, p.number, position, false);
      return;
    }
    const step = (key === 'ArrowLeft' ? -1 : 1) * (u.side ? 2 : 1), n = p.number + step;  // a pair moves to the neighbouring pair
    if (panelOf(n) && (!u.side || panelOf(pairPanels(n)[0]) && panelOf(pairPanels(n)[1]))) moveTo(u, p.number, n, null, false);
    else toast(`There is no panel ${key === 'ArrowLeft' ? 'before' : 'after'} ${u.side ? 'this pair' : 'this one'}.`, 'info');
  }

  /* The Move… dialog: every destination, with panels that cannot take the unit greyed out and the reason. */
  let mv = null;  // { u, from, alone, where, fits: {n: bool}, why: {n: text}, after: {n: text} }
  const WHERE = [['auto', 'Where the layout puts it'], ['top', 'At the top'], ['bottom', 'At the bottom']];
  const dests = (m) => (m.u.side && !m.alone
    ? [...new Set(LAY.data.panels.map((p) => pairPanels(p.number)[0]))].filter((n) => panelOf(n) && panelOf(n + 1))
    : LAY.data.panels.map((p) => p.number));
  const destName = (m, n) => (m.u.side && !m.alone ? `Panels ${n} and ${n + 1}` : `Panel ${n}`);
  const here = (m, n) => landsIn(m.u, n, m.alone) === m.from;
  function moveBody(m) {
    const side = m.u.side;
    return `<p>Pin <b>${esc(name(m.u))}</b>${side && !m.alone ? ' and its partner' : ''} to another panel or position.</p>
      <fieldset class="mv-where"><legend class="small muted">Position</legend>${WHERE.map(([k, t]) => `<label class="check"><input type="radio" name="mv-where" value="${k}" data-action="pv-move-where" ${m.where === k ? 'checked' : ''}> ${t}</label>`).join('')}</fieldset>
      ${side ? `<label class="check pv-mt-2"><input type="checkbox" data-action="pv-move-alone" ${m.alone ? 'checked' : ''}> Move this unit only (side ${esc(side)})</label>` : ''}
      <ul class="changes mv-dests pv-mt-3">${dests(m).map((n) => { const p = panelOf(landsIn(m.u, n, m.alone)); return `<li data-n="${n}"><span><b>${destName(m, n)}</b><span class="muted small">${esc(p ? p.cabinet_name : '')}${here(m, n) ? ' · here now' : ''}</span><span class="mv-why small"></span></span><button class="btn btn--secondary btn--sm" data-action="pv-move-go" data-n="${n}" disabled>Move here</button></li>`; }).join('')}</ul>`;
  }
  function paintMove() {
    if (!mv) return;
    $$('.mv-dests li[data-n]').forEach((li) => {
      const n = +li.dataset.n, ok = mv.fits[n], btn = li.querySelector('button'), why = li.querySelector('.mv-why');
      btn.disabled = ok !== true || stays(mv, n);
      li.classList.toggle('is-off', ok === false);
      why.textContent = ok === undefined ? 'Checking…' : ok ? mv.after[n] : mv.why[n];
    });
  }
  const positionOf = (m, n) => ({ auto: null, top: 1, bottom: rackCount(landsIn(m.u, n, m.alone)) + (here(m, n) ? 0 : 1) }[m.where]);
  /* Moving to where it is changes nothing unless the position does. */
  const stays = (m, n) => here(m, n) && (m.where === 'auto' ? !m.u.pinned : positionOf(m, n) === m.u.position);
  const afterText = (m, n, panels) => {
    const used = (m.u.side && !m.alone ? [n, n + 1] : [n]).map((k) => panels.find((p) => p.number === k)).filter(Boolean);
    return used.length ? `After: ${used.map((p) => p.used_u + ' U').join(' and ')} of ${used[0].capacity_u} U` : '';
  };
  function probeMove() {
    const m = mv;
    dests(m).forEach((n) => {
      if (!sideFits(m.u, n)) { m.fits[n] = false; m.why[n] = `A side ${m.u.side} unit goes in ${m.u.side === 'A' ? 'an odd' : 'an even'} panel.`; return; }
      Bridge.call('check_layout', S.project.file, S.sub, [...others(m.u, m.alone), moveOf(m.u, n, null, m.alone)], LAY.data.removed)
        .then((r) => { if (mv === m) { m.fits[n] = r.fits; m.why[n] = r.issues[0] ? sentence(r.issues[0].message) : ''; m.after[n] = afterText(m, n, r.panels); paintMove(); } })
        .catch((err) => { if (mv === m) { m.fits[n] = false; m.why[n] = err.message; paintMove(); } });
    });
    paintMove();
  }
  ACTIONS['pv-move'] = () => {
    const sel = unitOf(selected); if (!sel || busy) return;
    mv = { u: sel.u, from: sel.p.number, alone: false, where: 'auto', fits: {}, why: {}, after: {} };
    dialog({ title: `Move ${esc(name(sel.u))}`, body: moveBody(mv), actions: '<button class="btn btn--secondary" data-action="close">Cancel</button>' });
    probeMove();
  };
  ACTIONS['pv-move-where'] = (el) => { if (mv) { mv.where = el.value; paintMove(); } };
  ACTIONS['pv-move-alone'] = (el) => {
    if (!mv) return;
    Object.assign(mv, { alone: el.checked, fits: {}, why: {}, after: {} });
    $('.dialog .body').innerHTML = moveBody(mv);
    $('.dialog [data-action="pv-move-alone"]').focus();
    probeMove();
  };
  ACTIONS['pv-move-go'] = (el) => {
    const m = mv; if (!m) return;
    const n = +el.dataset.n, position = positionOf(m, n);
    mv = null; closeDialog();
    moveTo(m.u, m.from, m.alone ? n : landsIn(m.u, n, m.alone), position, m.alone);
  };

  ACTIONS['pv-select-dev'] = (el) => { selected = selected === el.dataset.uid ? '' : el.dataset.uid; App.render(); const n = $(`[data-uid="${CSS.escape(el.dataset.uid)}"]`); if (n) n.focus(); };
  ACTIONS['pv-clear-sel'] = () => { selected = ''; App.render(); };
  document.addEventListener('keydown', (e) => {
    const dev = e.target.closest && e.target.closest('[data-action="pv-select-dev"]');
    if (dev && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); dev.click(); }
    if (!onBoard() || e.target.closest('input, textarea, select') || $('#overlay .dialog')) return;
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.preventDefault(); ACTIONS['pv-undo'](); }
    if (e.key === 'Delete' && selected) { e.preventDefault(); ACTIONS['pv-delete'](); }
    if (e.altKey && !e.ctrlKey && !e.metaKey && ['ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight'].includes(e.key) && (dev || selected)) {
      e.preventDefault();  // Alt+Left would otherwise go back a page
      if (dev) selected = dev.dataset.uid;
      keyMove(e.key);
    }
  });
})();
