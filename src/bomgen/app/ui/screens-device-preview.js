/* Screen: Panel layout (plan M24; docs/ui/screens.md "Panel layout", components.md "Parts and Panel layout").
   Each generated unit with its panel, rack position and MCBs, and a front view of each panel, before the
   workbook is built. The engine places and sizes everything (device_preview); this only draws it. The front
   views, the selection bar, the keys and the writes are the rack shared with the Panels board (rack.js, plan N9):
   dragging or stepping a unit pins it at a panel and a U, and the bridge refuses what the layout cannot take. */
(function () {
  const { esc, S, ACTIONS, SCREENS, banner, pageHead, toast, go, $, $$ } = App;
  const PX = 18;  // px per rack unit on the front view
  const DP = { key: '', state: 'idle', data: null, error: null, sel: '', filter: 0, busy: false };
  const real = () => S.backend === 'yes' && S.project && S.project.real && S.sub;
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  /* The layout is read again after a write; the front views keep the last one on show until it comes. */
  function read() {
    const key = DP.key;
    DP.state = 'loading';
    return Bridge.call('device_preview', S.project.file, S.sub)
      .then((d) => { if (DP.key === key) { DP.data = d; DP.error = null; } })
      .catch((err) => { if (DP.key === key) { DP.error = err; if (DP.data) toast(err.message, 'error'); } })  // with no layout, the failure block says it (plan G2)
      .then(() => { if (DP.key === key) { DP.state = 'loaded'; App.render(); } });
  }
  function load() {
    const key = `${S.project.file}#${S.sub}`;
    if (DP.key !== key) Object.assign(DP, { key, state: 'idle', data: null, error: null, sel: '', filter: 0 });
    if (DP.state === 'idle') read();
    return DP.state === 'loaded' || DP.data ? DP.data : null;
  }
  const reload = () => { DP.state = 'idle'; };
  App.onDiskChange(reload);

  /* ---------- units ---------- */
  const uid = (p, u) => `${p.number}:${u.device}#${u.n}:${u.side || ''}`;
  const all = () => DP.data.panels.flatMap((p) => p.units.map((u) => ({ u, p })));
  const hit = (id) => all().find(({ p, u }) => uid(p, u) === id);
  const block = (u) => u.height_u + u.cable_manager_u;
  const inRack = (u) => u.placed && !u.din_rail && u.top_u != null;
  const name = (u) => u.name;  // its row's name as Parts gives it, "(2 of 3)" on a row with several (design ruling 4, M135)
  const span = (u) => `${block(u) > 1 ? `${u.top_u - block(u) + 1}–` : ''}${u.top_u}`;
  const sentence = (t) => { const x = String(t).replace(/^./, (m) => m.toUpperCase()); return /[.!?]$/.test(x) ? x : x + '.'; };
  const canPin = () => !!(DP.data && DP.data.generated) && !DP.busy && !App.rack.busy();
  const onLayout = () => App.route().a === 'device-preview' && real() && DP.data && !DP.data.reason && !DP.data.blank;
  const keep = (fn) => { const m = $('#main'), y = m ? m.scrollTop : 0; fn(); App.render(); if (m) m.scrollTop = y; };
  const SC = App.rack.screen({
    route: 'device-preview', say: 'dp-drag-say', refusal: '',
    on: onLayout, editable: () => !!(DP.data && DP.data.generated), data: () => DP.data, find: (id) => hit(id) || null, sel: () => DP.sel,
    select: (id) => keep(() => { DP.sel = id; }),
    uidOf: (n, u) => `${n}:${u.device}#${u.n}:${u.side || ''}`,
    pname: (p) => p.name,
    written: () => (onLayout() ? read() : reload()),  // the board's reply is not this page: read it again
  });

  /* ---------- one front view: the shared rack ---------- */
  const issuesOf = (sev, n) => DP.data.issues.filter((i) => i.severity === sev && (n == null || i.panel === n));
  function elevation(p, partner) {
    const d = DP.data, anyErr = issuesOf('error').length;
    return App.rack.draw(p, { name: p.name, href: `#/panels/${p.panel_id}`, side: p.side, capacity_u: d.capacity_u, used_u: p.used_u + p.overflow_u, uid: (u) => uid(p, u),
      selected: DP.sel, partner, movable: d.generated, action: 'dp-sel', keys: 'dp-keys', waist_u: d.waist_u, waist_mm: d.waist_height_mm, reserved_u: d.reserved_u,
      problems: anyErr ? issuesOf('error', p.number).length : null, filtered: DP.filter === p.number });
  }

  /* ---------- the device table ---------- */
  const flag = (title) => ` <span class="flag" title="${esc(title)}" aria-label="${esc(title)}">${icon('warn')}</span>`;
  const ov = (u, fields, text) => (fields.some((f) => u.overridden.includes(f)) ? `<span class="ov-cell" title="Overridden for this design"><i class="ov-dot" aria-hidden="true"></i>${text}<span class="sr-only"> (overridden)</span></span>` : text);
  const mcb = (m) => (m ? `<span class="mono">${esc(m.tag)}</span> ${m.rating_a} A${m.at_minimum ? flag('At the branch minimum. Check the running and inrush current.') : ''}`
    : '<span class="muted">—</span>');
  function table() {
    const list = all().filter(({ p }) => !DP.filter || p.number === DP.filter), strips = all().some(({ u }) => u.strips.length);
    return `<p class="muted small dp-legend"><span class="flag">${icon('warn')}</span> an MCB at the branch minimum, a 0 W part or a missing part number · <i class="ov-dot" aria-hidden="true"></i> a value overridden on Parts</p>
      <div class="table-wrap"><table class="table dp-table"><caption class="sr-only">Devices with their panel, position and MCBs</caption>
      <thead><tr><th>Device</th><th>Part</th><th>Part number on the BOM</th><th>Panel</th><th class="num">U</th><th class="num">Watts</th><th>Supply</th><th>PS1 MCB</th><th>PS2 MCB</th>${strips ? '<th>Strip</th>' : ''}</tr></thead>
      <tbody>${list.map(({ u, p }) => { const id = uid(p, u); return `<tr data-uid="${esc(id)}" id="dp-row-${esc(id.replace(/[^\w-]/g, '-'))}" ${DP.sel === id ? 'aria-selected="true" class="is-sel"' : ''} data-action="dp-sel" tabindex="0">
        <td class="nowrap">${esc(name(u))}<span class="cell-sub mono">${esc(u.tag || '—')}</span></td>
        <td class="nowrap">${esc(u.part_name)}<span class="cell-sub mono">${esc(u.library_part_id)}</span></td>
        <td class="dp-pn">${u.has_part_number ? `<span class="mono">${esc(u.bom_code || '')}</span>` : `<span class="muted">${esc(u.bom_code || u.library_part_id)}</span>${flag('No part number: the BOM prints the library model')}`}</td>
        <td class="nowrap">${p.number}${p.side ? ' · ' + p.side.toUpperCase() : ''}</td>
        <td class="num nowrap">${u.pinned ? '<span class="pin-tag">Pinned</span> ' : ''}${u.din_rail ? '<span class="muted small">DIN rail</span>' : !u.placed ? '<span class="elev-need small">Not placed</span>' : ov(u, ['height_u'], span(u))}</td>
        <td class="num">${u.watts == null ? '<span class="muted">—</span>' : ov(u, ['unit_power_w'], String(u.watts))}${u.watts === 0 ? flag("0 W: check the part's power") : ''}</td>
        <td class="nowrap">${u.supply ? ov(u, ['supply_type', 'voltage_v'], esc(u.supply)) : '<span class="muted">—</span>'}</td>
        <td class="nowrap">${mcb(u.ps1)}</td><td class="nowrap">${mcb(u.ps2)}</td>${strips ? `<td class="mono">${esc(u.strips.join(', '))}</td>` : ''}</tr>`; }).join('')}</tbody></table>
      <div class="table-foot"><span>${plural(list.length, 'unit')}${DP.filter ? ` in panel ${DP.filter}` : ''} · positions, MCBs and strips come from the engine</span></div></div>`;
  }

  SCREENS['device-preview'] = () => {
    const generated = DP.data && DP.data.generated, hist = App.rack.history();
    const undo = generated ? `<button class="btn btn--secondary" data-action="rack-undo" aria-keyshortcuts="Control+Z" ${hist.length && canPin() ? '' : 'disabled'} title="${hist.length ? 'Undo the last change on Panel layout or the board (Ctrl+Z)' : 'Nothing to undo yet'}">${icon('undo')}Undo</button>` : '';
    const head = pageHead('Panel layout', 'Where each device goes and what feeds it, before the workbook is built. Drag a device on a front view to pin it.', `${undo}<a class="btn btn--secondary" href="#/parts">Back to Parts</a>`);
    if (!real()) return `<div class="page page--wide">${head}<div class="empty"><b>Open a substation first.</b></div></div>`;
    const d = load(); if (!d) return `<div class="page page--wide">${head}${DP.error ? App.failure({ title: 'Could not draw the panel layout', doing: 'drawing the panel layout', error: DP.error, cache: DP }) : '<p class="muted" aria-busy="true">Laying out the panels…</p>'}</div>`;
    if (d.blank) return `<div class="page page--wide">${head}<div class="empty pv-empty"><b>No parts yet</b><div class="muted small dp-empty-lede">Pick this substation's parts first; the preview then draws its panels.</div><a class="btn btn--primary" href="#/parts">Go to Parts</a></div></div>`;
    if (d.reason) return `<div class="page page--wide">${head}${banner('bad', `<b>No panel layout.</b> ${esc(d.reason)}. Checks lists them.`, App.fixButtons(d.problems))}</div>`;
    App.rack.learn(d);
    const errs = issuesOf('error'), warns = issuesOf('warning');
    const goto = (i) => (i.device ? `<button class="link-btn small" data-action="dp-goto" data-device="${esc(i.device)}">Go to the row</button>` : '');
    /* The trial layout's issues (docs/ui/states.md 6.4): not the checks, so no alert and no colour, and nothing outside this page counts them. */
    const row = (i, what) => `<li>${icon('info')}<span>Would be ${what}: ${esc(sentence(i.message))}</span>${goto(i)}</li>`;
    const trial = errs.length || warns.length ? `<section class="dp-trial" aria-labelledby="dp-trial-title"><h2 id="dp-trial-title">If the panels were laid out automatically</h2>
      <p class="dp-trial-lede">A trial layout built from Parts, not your panels. ${d.generated ? 'The panels are generated from Parts, so Checks lists what the layout would write.' : 'The Checks screen covers the panels as they are saved.'}</p>
      <ul class="dp-trial-rows">${errs.map((i) => row(i, 'an error')).join('')}${warns.map((i) => row(i, 'a warning')).join('')}</ul></section>` : '';
    const sel = DP.sel ? hit(DP.sel) : null, partner = App.rack.partner(SC, sel);
    return `<div class="page page--wide">${head}
      ${d.generated ? '' : !d.panel_files ? `<div class="pv-mb-3">${banner('info', '<b>No panels laid out yet.</b> This shows where the layout would place each device. Lay out the panels to pin devices here and to build the workbook.', `<button class="btn btn--primary btn--sm" data-action="dp-generate" ${DP.busy ? 'disabled' : ''}>${icon('panels')}Lay out panels</button>`)}</div>` : `<div class="pv-mb-3">${banner('info', '<b><a href="#/panels">Hand-written panels</a>.</b> This shows what the automatic layout would place. To pin devices here, lay out the panels on Panels.', '<a class="btn btn--secondary btn--sm" href="#/panels">Open Panels</a>')}</div>`}
      ${App.rack.refusal(SC)}
      ${trial}
      ${App.rack.bar(SC)}
      ${d.generated ? App.rack.keysLine('dp-keys') : ''}
      ${d.generated ? '<div class="drag-say" id="dp-drag-say" role="status" aria-live="polite"></div>' : ''}
      <div class="elev-strip" role="group" aria-label="Front view of each panel">${d.panels.map((p) => elevation(p, partner)).join('')}</div>
      <div class="row dp-filter" role="group" aria-label="Show the devices of"><button class="chip" data-action="dp-filter" data-n="0" aria-pressed="${!DP.filter}">All panels</button>${d.panels.map((p) => `<button class="chip" data-action="dp-filter" data-n="${p.number}" aria-pressed="${DP.filter === p.number}">Panel ${p.number}<span class="count">${p.units.length}</span></button>`).join('')}</div>
      ${table()}</div>`;
  };

  /* ---------- selection, filter, Go to ---------- */
  ACTIONS['dp-sel'] = (el) => {
    const id = el.dataset.uid;
    keep(() => { DP.sel = DP.sel === id ? '' : id; });
    const row = $(`tr[data-uid="${CSS.escape(id)}"]`); if (row && el.tagName === 'BUTTON') row.scrollIntoView({ block: 'nearest' });
    const again = $(`${el.tagName === 'BUTTON' ? '.eu' : 'tr'}[data-uid="${CSS.escape(id)}"]`); if (again) again.focus();
  };
  ACTIONS['dp-filter'] = (el) => keep(() => { const n = +el.dataset.n; DP.filter = DP.filter === n ? 0 : n; });
  ACTIONS['dp-goto'] = (el) => go(`#/parts/${encodeURIComponent(el.dataset.device)}`);

  /* ---------- dragging on the front views (drag.js); Alt moves one unit of a pair; the ghost marks the U ---------- */
  let drag = null;  // { id, u, from, alone, grab, at: {n, top}, fits: {"n:top": true|false}, why }
  const spot = (at) => `${at.n}:${at.top}`;
  function target(e) {
    const el = document.elementFromPoint(e.clientX, e.clientY), col = el && el.closest('.elev-strip .elev[data-panel]'); if (!col) return null;
    const fr = col.querySelector('.elev-frame').getBoundingClientRect(), n = DP.data.capacity_u;
    const fromTop = Math.max(0, Math.min(n - block(drag.u), Math.round((e.clientY - drag.grab - fr.top) / PX)));
    return { n: +col.dataset.panel, top: n - fromTop };
  }
  function probe(at) {
    const k = spot(at), d = drag; if (k in d.fits) return;
    if (!App.rack.sideFits(d.u, at.n)) { d.fits[k] = false; d.why[k] = `A side ${d.u.side.toUpperCase()} unit goes in ${d.u.side === 'a' ? 'an odd' : 'an even'} panel.`; return; }
    d.fits[k] = undefined;
    Bridge.call('check_layout', S.project.file, S.sub, [...App.rack.others(SC, d.u, d.alone), App.rack.moveOf(d.u, at.n, { top_u: at.top }, d.alone)], DP.data.removed)
      .then((r) => { if (drag === d) { d.fits[k] = r.fits; d.why[k] = r.issues[0] ? sentence(r.issues[0].message) : ''; paint(); } }).catch(() => {});
  }
  const says = App.rack.says;
  function paint() {
    $$('.elev-strip .elev.drop-ok, .elev-strip .elev.drop-bad').forEach((x) => x.classList.remove('drop-ok', 'drop-bad'));
    $$('.elev-ghost').forEach((x) => x.remove());
    document.body.classList.remove('is-drop-bad');
    if (!drag || !drag.at) { App.dragSay('dp-drag-say', '', drag ? says.nothing(drag.u, drag.alone) : ''); return; }
    const k = spot(drag.at), ok = drag.fits[k], col = $(`.elev-strip .elev[data-panel="${drag.at.n}"]`); if (!col) return;
    if (ok !== undefined) col.classList.add(ok ? 'drop-ok' : 'drop-bad');
    document.body.classList.toggle('is-drop-bad', ok === false);
    /* polish L1.7: the drop in words; a refused ghost says why */
    const p = DP.data.panels.find((x) => x.number === drag.at.n), why = drag.why[k] || `${p ? p.name : 'Panel ' + drag.at.n} cannot take it here.`;
    col.querySelector('.elev-frame').insertAdjacentHTML('beforeend', `<div class="elev-ghost${ok === false ? ' is-bad' : ''}" style="top:${(DP.data.capacity_u - drag.at.top) * PX}px;height:${block(drag.u) * PX}px" aria-hidden="true">${ok === false ? `Cannot go here: ${esc(why)}` : `U ${drag.at.top}`}</div>`);
    if (ok === undefined) App.dragSay('dp-drag-say', '', says.checking(drag.at.n));
    else if (ok) App.dragSay('dp-drag-say', 'ok', says.fits(App.rack.moveOf(drag.u, drag.at.n, { top_u: drag.at.top }, drag.alone)));
    else App.dragSay('dp-drag-say', 'bad', says.cannot(why));
  }
  function endDrag(cancelled) {
    const d = drag; drag = null; paint();
    App.dragSay('dp-drag-say', '', cancelled ? 'Move cancelled' : '');
    $$('.eu.is-dragging').forEach((x) => x.classList.remove('is-dragging')); document.body.classList.remove('is-dragging-dev');
    if (cancelled || !d.at || (d.at.n === d.from && d.at.top === d.u.top_u)) return;
    const k = spot(d.at);
    if (d.fits[k] === false) { keep(() => { SC.refusal = d.why[k] || `Panel ${d.at.n} cannot take ${name(d.u)} at U ${d.at.top}.`; }); return; }
    App.rack.pin(SC, d.u, App.rack.moveOf(d.u, d.at.n, { top_u: d.at.top }, d.alone), d.alone);
  }
  App.pointerDrag({
    handle: '.elev-strip .eu[data-uid]',
    enabled: () => App.route().a === 'device-preview' && canPin(),
    start: (el, e) => {
      const h = hit(el.dataset.uid); if (!h || !inRack(h.u)) return false;
      drag = { id: el.dataset.uid, u: h.u, from: h.p.number, alone: e.altKey && !!h.u.side, grab: Math.max(0, e.clientY - el.getBoundingClientRect().top), at: null, fits: {}, why: {} };
      el.classList.add('is-dragging'); document.body.classList.add('is-dragging-dev');
      return true;
    },
    move: (e) => { drag.at = target(e); if (drag.at) probe(drag.at); paint(); },
    drop: () => endDrag(false),
    cancel: () => endDrag(true)
  });
  /* No panel files yet: nothing is replaced, so the layout writes them without asking. */
  ACTIONS['dp-generate'] = () => {
    DP.busy = true; App.render();
    Bridge.call('generate_panels', S.project.file, S.sub).then((r) => {
      const row = App.curSub(); if (row) row.panels = r.page.list.length;  // the rail's Panels count
      App.network.reload(); App.rack.forget(); reload(); toast(`Laid out ${plural(r.written.length, 'panel')}.`);
    }).catch((err) => toast(err.message, 'error')).then(() => { DP.busy = false; App.render(); });
  };
  /* Parts saves change the units: the next visit generates the preview again. */
  /* select: the unit to show when the page opens, as uid() names it (the panel editor's Show on Panel layout). */
  const select = (id) => { const key = `${S.project.file}#${S.sub}`; if (DP.key !== key) Object.assign(DP, { key, state: 'idle', data: null, error: null, filter: 0 }); DP.sel = id; };
  App.devicePreview = { reload, select };
})();
