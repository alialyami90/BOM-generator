/* One pointer drag for the Panels board and Panel layout (plan M24; part picking design §6).
   Pointer events, not HTML5 drag-and-drop, which never reaches the page in the installed app (WebView2).
   A press on a handle becomes a drag after 4 px, so a click without movement still selects. Esc,
   pointercancel and a lost pointer capture cancel; the click that follows a drag is swallowed.
   App.pointerDrag({ handle, enabled(), start(el, e) -> false to refuse, move(e), drop(), cancel() })
   The rack both screens draw follows, in the second part of this file (App.rack). */
(function () {
  const views = [];
  let press = null, drag = null, swallowClick = false;  // press: { o, el, x, y, pointer }; drag: { o, el, pointer }
  App.pointerDrag = (o) => { views.push(o); };
  /* The words a drag shows in its screen's live region (polish L1.6), so a drop is not told by colour
     alone: kind 'ok' or 'bad' adds the check or error icon. Only a change is written, so a screen reader
     hears each place once. */
  App.dragSay = (id, kind, text) => {
    const el = document.getElementById(id), said = `${kind}|${text}`;
    if (!el || el.dataset.said === said) return;
    el.dataset.said = said;
    el.className = `drag-say${kind ? ' is-' + kind : ''}`;
    el.innerHTML = text ? `${kind ? icon(kind === 'ok' ? 'check' : 'error') : ''}<span>${App.esc(text)}</span>` : '';
  };
  function end(cancelled) {
    const d = drag; drag = null; press = null; swallowClick = true;
    try { if (d.el.hasPointerCapture(d.pointer)) d.el.releasePointerCapture(d.pointer); } catch (_) { /* already released */ }
    if (cancelled) d.o.cancel(); else d.o.drop();
  }
  document.addEventListener('pointerdown', (e) => {
    swallowClick = false;
    if (drag || e.button !== 0 || !e.isPrimary || !e.target.closest) return;
    for (const o of views) {
      const el = e.target.closest(o.handle);
      if (el && (!o.enabled || o.enabled())) { press = { o, el, x: e.clientX, y: e.clientY, pointer: e.pointerId }; return; }
    }
  });
  document.addEventListener('pointermove', (e) => {
    if (drag) { if (e.pointerId === drag.pointer) drag.o.move(e); return; }
    if (!press || e.pointerId !== press.pointer || Math.hypot(e.clientX - press.x, e.clientY - press.y) < 4) return;
    const p = press; press = null;
    if (!document.body.contains(p.el) || p.o.start(p.el, e) === false) return;
    drag = { o: p.o, el: p.el, pointer: p.pointer };
    try { p.el.setPointerCapture(p.pointer); } catch (_) { /* the pointer is already gone */ }
    p.o.move(e);
  });
  document.addEventListener('pointerup', (e) => { press = null; if (drag && e.pointerId === drag.pointer) end(false); });
  document.addEventListener('pointercancel', (e) => { press = null; if (drag && e.pointerId === drag.pointer) end(true); });
  document.addEventListener('lostpointercapture', (e) => { if (drag && e.pointerId === drag.pointer) end(true); });
  document.addEventListener('keydown', (e) => { if (drag && e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); end(true); } }, true);
  document.addEventListener('click', (e) => { if (swallowClick) { swallowClick = false; e.stopPropagation(); e.preventDefault(); } }, true);
})();

/* One rack for the Panels board and Panel layout (plan N9, M164; docs/ui/components.md "Rack",
   docs/ui/editing.md "Racks: one component and one key map"). The engine gives each panel's blocks
   (units at their top U, blank plates, free runs) and finds where a unit may go; this draws them,
   holds one selection bar, one undo history for both screens and one key map, and writes pins as a
   panel and a U (pin_layout). A screen registers itself with App.rack.screen({...}). */
(function () {
  const { esc, S, ACTIONS, toast, $ } = App;
  const PX = 18;  // 1 U on both screens
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  const upper = (side) => (side ? String(side).toUpperCase() : '');
  const lower = (side) => (side ? String(side).toLowerCase() : null);
  const sentence = (t) => { const x = String(t).replace(/^./, (m) => m.toUpperCase()); return /[.!?]$/.test(x) ? x : x + '.'; };
  const kbd = (k) => `<kbd class="kbd">${esc(k)}</kbd>`;
  const R = { screens: [], busy: false, hist: { key: '', list: [] }, steps: null, seen: {} };
  const key = () => `${S.project && S.project.file}#${S.sub}`;
  const history = () => { if (R.hist.key !== key()) R.hist = { key: key(), list: [] }; return R.hist.list; };
  const active = () => R.screens.find((s) => s.on());

  /* ---------- names: a unit by its row, "(2 of 3)" where the row has several (M135, M139, M152) ---------- */
  const name = (u) => u.name;
  const part = (u) => (name(u).startsWith(u.part_name) ? '' : u.part_name);  // make and model (polish N11.39)
  const learn = (d) => d.panels.forEach((p) => p.units.forEach((u) => { R.seen[u.device] = { name: u.row || u.label, of: u.of }; }));
  /* A unit a pin or deletion names: "L1 switch (2 of 3, side A)", as the layout's sentences name it; "unit 4" when the row has no such unit. */
  const named = (device, unit, ...more) => {
    if (!R.seen[device]) R.screens.forEach((sc) => { if (sc.data()) learn(sc.data()); });
    const s = R.seen[device], count = !unit ? '' : s && unit <= s.of ? (s.of > 1 ? `${unit} of ${s.of}` : '') : `unit ${unit}`;
    const bits = [count, ...more].filter(Boolean);
    return `${s ? s.name : device}${bits.length ? ` (${bits.join(', ')})` : ''}`;
  };
  const describe = (o) => {
    const at = o.top_u ? `, U ${o.top_u}` : o.position ? `, position ${o.position}` : '';
    return o.pair ? `${named(o.pair, o.unit, 'pair')} to panels ${o.panel[0]} and ${o.panel[1]}${at}`
      : `${named(o.device, o.unit, o.side ? 'side ' + o.side.toUpperCase() : '')} to panel ${o.panel}${at}`;
  };
  const unitName = (r) => named(r.device, r.unit, r.side ? 'side ' + r.side.toUpperCase() : '');
  /* The drag line's words, the same on both screens (components.md "Rack", "Drag feedback in words"); a drop names what the "Pinned …" toast will. */
  const says = {
    nothing: (u, alone) => `Drag over a panel to place ${named(u.device, u.n, u.side ? (alone ? `side ${upper(u.side)}` : 'pair') : '')}. Esc cancels.`,
    checking: (n) => `Checking panel ${n}…`,
    fits: (move) => `Drop to pin ${describe(move)}.`,
    cannot: (why) => `Cannot drop here: ${sentence(why).replace(/^(A|An|The|Side) /, (m) => m.toLowerCase())}`,  // lower case after the colon; a name keeps its capital
  };
  /* The U a move's units land at (rack_place's tops) in words, "32" or "24 and 26" for a pair whose sides differ; null when one is not placed. */
  const landed = (tops) => (tops && tops.length && tops.every((t) => t != null) ? [...new Set(tops)].join(' and ') : null);
  const span = (u) => { const b = u.top_u - u.height_u - u.cable_manager_u + 1; return b === u.top_u ? `U ${u.top_u}` : `U ${b} to ${u.top_u}`; };

  /* ---------- one rack (components.md "Rack"): header, meter, meta lines, ruler and frame, base, footer ---------- */
  /* o: { name, href, side, capacity_u, used_u (what the panel needs, the units that do not fit included), uid(u), selected, partner,
     movable, action, keys (the keys line's id), waist_u, waist_mm, reserved_u, problems (null: no line), filtered } */
  function draw(p, o) {
    const cap = o.capacity_u, need = o.used_u, w = o.waist_u, over = need > cap;
    const free = Math.max(0, cap - need), reserve = o.reserved_u || 0, side = upper(o.side);
    const at = (top, h) => `top:${(cap - top) * PX}px;height:${h * PX}px`;
    const blocks = p.blocks.map((b) => {
      if (b.kind === 'plate') return `<div class="plate" style="${at(b.top_u, b.height_u)}" title="Blank plate (not in the BOM)" aria-hidden="true"></div>`;
      if (b.kind === 'free') return `<div class="freeu" style="${at(b.top_u, b.height_u)}">${b.height_u >= 2 ? `${b.height_u} U free` : ''}</div>`;
      return tile(p.units[b.unit], o, at(b.top_u, b.height_u));
    }).join('');
    const ruler = Array.from({ length: Math.floor(cap / 5) }, (_, i) => (i + 1) * 5).filter((k) => w == null || Math.abs(k - w) > 1)
      .map((k) => `<span style="top:${(cap - k) * PX + PX / 2 - 7}px">${k}</span>`).join('')
      + (w == null ? '' : `<span class="elev-ruler-waist" style="top:${(cap - w) * PX + PX / 2 - 7}px" title="Waist height ${o.waist_mm} mm">${w}</span>`);
    const din = p.units.filter((u) => u.height_u + u.cable_manager_u === 0), lost = p.units.filter((u) => u.height_u + u.cable_manager_u > 0 && u.top_u == null);
    return `<section class="elev${o.filtered ? ' is-filtered' : ''}" data-panel="${p.number}" aria-label="${esc(o.name)}${side ? `, side ${side}` : ''}, ${need} of ${cap} U used">
      <header><a class="elev-name" href="${esc(o.href)}" title="Open ${esc(o.name)}">${esc(o.name)}</a>${side ? `<span class="badge badge--plain">Side ${side}</span>` : ''}</header>
      <div class="umeter ${free < 3 ? 'is-full' : ''}" role="img" aria-label="${need} of ${cap} U used"><i style="width:${Math.min(100, Math.round((need / cap) * 100))}%"></i></div>
      <div class="rack-meta"><div class="ulabel"><span${over ? ' class="elev-need"' : ''}><b>${need}</b> of ${cap} U used</span> · ${free} U free</div>
        ${w == null ? '' : `<div class="ulabel"><span class="elev-key">waist ${o.waist_mm} mm</span></div>`}
        ${o.problems == null ? '' : `<div class="ulabel">${o.problems ? `<span class="elev-problems">${icon('info')}${plural(o.problems, 'problem')}, see above</span>` : '<span class="muted">No problems</span>'}</div>`}</div>
      <div class="elev-body" style="--rack-h:${(cap + reserve) * PX}px">
        <div class="elev-ruler" aria-hidden="true">${ruler}</div>
        <div class="elev-frame">${blocks}${reserve ? `<div class="reserve" style="${at(0, reserve)}"><span>${reserve} U kept free for expansion</span></div>` : ''}${w == null ? '' : `<div class="elev-waist" style="top:${(cap - w + 1) * PX}px" aria-hidden="true"></div>`}</div>
      </div>
      ${p.base_frame_mm ? `<div class="elev-base" aria-hidden="true">Base frame ${p.base_frame_mm} mm</div>` : ''}
      ${lost.length ? `<footer class="small elev-need">Not placed: ${lost.map((u) => esc(name(u))).join(', ')}</footer>` : ''}
      <footer class="muted small">${din.length ? `${plural(din.length, 'DIN-rail part')}: ${din.map((u) => esc(name(u))).join(', ')}` : 'No DIN-rail parts'} · no rack space</footer>
    </section>`;
  }
  /* A unit: the check when selected, its name, the tag from 2 U, the pin and waist marks, its height, and its cable manager band. */
  function tile(u, o, at) {
    const id = o.uid(u), sel = id === o.selected, cm = u.cable_manager_u, safe = id.replace(/[^\w-]/g, '-'), tagId = `rack-tag-${safe}`;
    const atWaist = u.waist && !u.away_from_waist, off = u.away_from_waist;  // the engine's rule (M152)
    const described = [u.tag ? tagId : '', o.movable ? o.keys : ''].filter(Boolean).join(' ');
    const own = `<span class="eu-name">${esc(name(u))}</span>`;
    const label = [name(u), part(u), u.side ? `side ${upper(u.side)}` : 'common', span(u), cm ? `${u.height_u} U and a ${cm} U cable manager` : `${u.height_u} U`,
      u.pinned ? 'pinned' : '', atWaist ? 'at waist height' : '', off ? 'away from waist height' : '', sel ? 'selected' : ''].filter(Boolean).join(', ');
    const cls = ['eu', cm ? 'has-cm' : '', sel ? 'is-sel' : '', o.partner === id ? 'is-partner' : '', u.pinned ? 'is-pinned' : '', off ? 'is-off' : '', o.movable ? 'is-movable' : ''].filter(Boolean).join(' ');
    return `<button class="${cls}" id="rack-unit-${esc(safe)}" data-action="${o.action}" data-uid="${esc(id)}" aria-pressed="${sel}"${described ? ` aria-describedby="${esc(described)}"` : ''} style="${at}" aria-label="${esc(label)}" title="${u.tag ? `${esc(u.tag)} · ` : ''}${esc(u.part_name)}">
      <span class="eu-row">${sel ? `<span class="eu-sel">${icon('check')}</span>` : ''}${u.height_u >= 2 && u.tag ? `<span class="eu-main">${own}<span class="eu-tag" id="${esc(tagId)}">${esc(u.tag)}</span></span>` : `${own}${u.tag ? `<span class="sr-only" id="${esc(tagId)}">${esc(u.tag)}</span>` : ''}`}${u.pinned ? `<span class="eu-flag" title="Pinned: stays here when the network changes">${icon('pin')}</span>` : ''}${atWaist ? `<span class="eu-flag eu-flag--waist" title="Bottom edge at waist height">${icon('waist')}</span>` : ''}${off ? `<span class="eu-flag eu-flag--warn" title="Pinned away from waist height">${icon('warn')}</span>` : ''}<span class="eu-h">${u.height_u} U</span></span>${cm ? `<span class="eu-cm" aria-hidden="true"><span>Cable manager</span><span>${cm} U</span></span>` : ''}</button>`;
  }
  /* The uid of the selected unit's other side, for its dashed outline. */
  const partner = (sc, hit) => (hit && hit.u.side ? (() => {
    for (const p of sc.data().panels) for (const u of p.units) if (u.device === hit.u.device && u.n === hit.u.n && u.side && u.side !== hit.u.side) return sc.uidOf(p.number, u);
    return '';
  })() : '');

  /* ---------- the selection bar above the racks, and the keys line beside it ---------- */
  const HELP = 'Blank plates are the gaps under a device that has no cable manager below it. They are not in the BOM. A switch, firewall or patch panel counts with its 1 U cable manager.';
  /* The "Keys:" line is the racks' block of the Keys and words dialog (KEYS, below), row by row in each row's short `line`, so a key is written once (Q186 (1) (a)). */
  const keysLine = (id) => `<p class="board-keys" id="${id}">Keys: ${KEYS.rows.map((r) => `${r.keys.map(kbd).join(r.join === 'or' ? ' or ' : ' and ')} ${esc(r.line)}.`).join(' ')}</p>`;
  const btn = (act, ic, text, keys, tip, more = '') => `<button class="btn btn--ghost btn--sm" data-action="${act}"${more} aria-keyshortcuts="${keys}" title="${tip}">${icon(ic)}${text}</button>`;
  function bar(sc, end = '') {
    const d = sc.data(), hit = sc.sel() && sc.find(sc.sel()), can = sc.editable();
    if (!hit) return `<div class="board-bar" role="status" aria-live="polite"><div class="row board-hint"><span class="muted small">${can ? `Select a unit to see its tag, drag it to a panel or a position, or pin it.${App.registerKeys ? ' Press ? for the keys.' : ''}` : 'Select a unit to see its tag.'}</span><span class="board-help" tabindex="0" role="img" aria-label="${esc(HELP)}" title="${esc(HELP)}">${icon('help')}</span><span class="sp"></span>${end}</div></div>`;
    const { u, p } = hit, cm = u.cable_manager_u;
    if (can && (!R.steps || R.steps.uid !== sc.sel() || R.steps.data !== d)) probeSteps(sc, hit);
    const st = R.steps && R.steps.uid === sc.sel() && R.steps.data === d ? R.steps : {};
    const what = [u.side ? `Side ${upper(u.side)}` : 'Common', sc.pname(p), u.top_u == null ? '' : span(u), `${u.height_u} U${cm ? ` + ${cm} U cable manager` : ''}`, u.pinned ? 'pinned' : ''].filter(Boolean).join(' · ');
    return `<div class="board-bar" role="status" aria-live="polite"><div class="sel-bar"><span><b>${esc(name(u))}</b>${u.tag ? ` <span class="mono muted">${esc(u.tag)}</span>` : ''}${part(u) ? ` ${esc(part(u))}` : ''} · ${esc(what)}</span><span class="sp"></span>
      ${!can ? '' : `${st.up ? btn('rack-step', 'chevu', 'Up 1 U', 'Alt+ArrowUp', 'Up one place (Alt+↑)', ' data-d="up"') : ''}${st.down ? btn('rack-step', 'chevd', 'Down 1 U', 'Alt+ArrowDown', 'Down one place (Alt+↓)', ' data-d="down"') : ''}
      ${u.side ? `${btn('rack-move', 'move', 'Move pair…', 'Alt+ArrowLeft Alt+ArrowRight', 'Move the pair to another panel (Alt+←, Alt+→)')}${btn('rack-move', 'move', 'Move this unit only…', '', 'Move only this side\'s unit', ' data-alone="1"').replace(' aria-keyshortcuts=""', '')}`
        : btn('rack-move', 'move', 'Move…', 'Alt+ArrowLeft Alt+ArrowRight', 'Move to another panel (Alt+←, Alt+→)')}
      ${u.pinned ? btn('rack-unpin', 'pin', 'Unpin', 'U', 'Unpin (U)') : btn('rack-pin', 'pin', 'Pin here', 'P', 'Pin here (P)')}
      ${btn('rack-open', 'parts', 'Open on Parts', 'O', 'Open its row on Parts (O)')}
      ${btn('rack-delete', 'trash', u.side ? 'Delete pair' : 'Delete', 'Delete', 'Delete from the BOM (Delete)')}`}
      <button class="btn btn--ghost btn--icon btn--sm" data-action="rack-clear" aria-label="Clear selection" aria-keyshortcuts="Escape" title="Clear selection (Esc)">${icon('x')}</button></div></div>`;
  }
  /* Up 1 U and Down 1 U show only where the engine finds a place (rack_steps). */
  function probeSteps(sc, hit) {
    const steps = { uid: sc.sel(), data: sc.data() }; R.steps = steps;
    Bridge.call('rack_steps', S.project.file, S.sub, ref(hit.u))
      .then((r) => { if (R.steps === steps) { Object.assign(steps, r); App.render(); } }).catch(() => {});
  }
  const ref = (u) => ({ device: u.device, n: u.n, side: lower(u.side) });

  /* ---------- writing: pins, moves and deletes; one undo history for both screens ---------- */
  /* An override that places this unit: its pair move, or a move of the unit itself (as the engine's places()). */
  const places = (o, u, alone) => (o.pair === u.device && (o.unit == null || o.unit === u.n) && !alone)
    || (o.device === u.device && (o.unit == null || o.unit === u.n) && (!o.side || !u.side || o.side === lower(u.side)));
  const others = (sc, u, alone) => sc.data().overrides.filter((x) => !places(x, u, alone));
  const pairPanels = (n) => (n % 2 ? [n, n + 1] : [n - 1, n]);
  const sideFits = (u, n) => !u.side || (upper(u.side) === 'A') === (n % 2 === 1);  // A units in odd panels, B in even
  const landsIn = (u, n, alone) => (u.side && !alone ? pairPanels(n)[upper(u.side) === 'A' ? 0 : 1] : n);
  const moveOf = (u, n, place, alone) => (u.side && !alone
    ? { pair: u.device, unit: u.n, panel: pairPanels(n), ...place }
    : { device: u.device, unit: u.n, side: alone ? lower(u.side) : null, panel: n, ...place });
  /* change: { pin: overrides whose last is the move (written at the U the layout gives it), overrides, removed }. */
  function write(sc, change, said, ic = 'pin', undoable = true) {
    if (!sc.editable() || R.busy) return Promise.resolve(false);
    const d = sc.data(), before = { overrides: d.overrides, removed: d.removed }, calls = [];
    if (change.pin) calls.push(() => Bridge.call('pin_layout', S.project.file, S.sub, change.pin));
    if (change.overrides) calls.push(() => Bridge.call('set_layout_overrides', S.project.file, S.sub, change.overrides));
    if (change.removed) calls.push(() => Bridge.call('set_layout_removed', S.project.file, S.sub, change.removed));
    R.busy = true; sc.refusal = ''; App.render();
    let chain = Promise.resolve(null);
    calls.forEach((call) => { chain = chain.then((prev) => (prev && !prev.written ? prev : call())); });
    return chain.then((reply) => {
      if (!reply.written) { sc.refusal = sentence((reply.issues[0] && reply.issues[0].message) || 'The layout cannot take this change'); return false; }
      if (undoable) history().push(before);
      if (said) toast(typeof said === 'function' ? said(reply.page) : said, ic, undoable ? () => undo(sc) : null);
      return Promise.all(R.screens.map((s) => s.written(reply))).then(() => true);  // the screen on show draws the new layout first
    }).catch((err) => { toast(err.message, 'error'); return false; }).then((written) => { R.busy = false; App.render(); return written; });
  }
  function undo(sc) {
    const list = history(); if (!list.length || R.busy || !sc.editable()) return;
    const last = list.pop(), d = sc.data(), change = {};
    if (JSON.stringify(last.overrides) !== JSON.stringify(d.overrides)) change.overrides = last.overrides;
    if (JSON.stringify(last.removed) !== JSON.stringify(d.removed)) change.removed = last.removed;
    if (change.overrides || change.removed) write(sc, change, 'Change undone', 'undo', false);
  }
  const focus = (id) => { const el = id && $(`[data-uid="${CSS.escape(id)}"]`); if (el) el.focus(); };
  /* A pin of u, the move last: the selection and the focus follow the unit; a KVM or console away from waist height says so. */
  function pin(sc, u, move, alone) {
    const n = landsIn(u, Array.isArray(move.panel) ? move.panel[0] : move.panel, alone), id = sc.uidOf(n, u);
    const said = (page) => {
      const o = page.overrides[page.overrides.length - 1] || move, p = page.panels.find((x) => x.number === n);
      const there = p && p.units.find((x) => x.device === u.device && x.n === u.n && lower(x.side) === lower(u.side));
      return `Pinned ${describe(o)}${there && there.away_from_waist ? '. It is away from waist height' : ''}`;
    };
    return write(sc, { pin: [...others(sc, u, alone), move] }, said).then((written) => { if (written) sc.select(id); focus(written ? id : sc.sel()); return written; });
  }
  const say = (sc, text) => { if (sc.say) App.dragSay(sc.say, '', text); };
  /* Each action of the key map and the bar, on a unit (its uid), else the selected one. */
  const act = {
    step(sc, hit, dir) {
      const fresh = R.steps && R.steps.uid === sc.uidOf(hit.p.number, hit.u) && R.steps.data === sc.data() && dir in R.steps;
      const go = (overrides) => (overrides ? pin(sc, hit.u, overrides[overrides.length - 1], false)
        : say(sc, `There is no place ${dir === 'up' ? 'above' : 'below'} it in this panel.`));
      if (fresh) go(R.steps[dir]);
      else Bridge.call('rack_steps', S.project.file, S.sub, ref(hit.u)).then((r) => go(r[dir])).catch((err) => toast(err.message, 'error'));
    },
    side(sc, hit, dir) {
      const { u, p } = hit, n = p.number + dir * (u.side ? 2 : 1), has = (k) => sc.data().panels.some((x) => x.number === k);
      if (!(has(n) && (!u.side || (has(pairPanels(n)[0]) && has(pairPanels(n)[1]))))) { toast(`There is no panel ${dir < 0 ? 'before' : 'after'} ${u.side ? 'this pair' : 'this one'}.`, 'info'); return; }
      pin(sc, u, moveOf(u, n, {}, false), false);
    },
    pin(sc, hit) {
      if (hit.u.pinned) { say(sc, 'Already pinned.'); return; }
      pin(sc, hit.u, moveOf(hit.u, hit.p.number, { top_u: hit.u.top_u }, false), false);
    },
    unpin(sc, hit) {
      if (!hit.u.pinned) { say(sc, 'Not pinned.'); return; }
      write(sc, { overrides: others(sc, hit.u, false) }, `Unpinned ${name(hit.u)}. The layout places it again.`);
    },
    open(sc, hit) { App.go(`#/parts/${encodeURIComponent(hit.u.device)}`); },
    /* N16: announced in the toast's live region with its Undo; the focus goes to the unit that followed it in its panel, else the one above, else the panel. */
    delete(sc, hit) {
      const { u, p } = hit, r = { device: u.device, unit: u.n };
      const rack = p.blocks.filter((b) => b.kind === 'unit').map((b) => p.units[b.unit]), i = rack.indexOf(u);
      const near = [u, ...rack.slice(i + 1), ...rack.slice(0, i).reverse()].map((x) => sc.uidOf(p.number, x));  // u first: a refused delete keeps it
      const what = [u.of > 1 ? `${u.n} of ${u.of}` : '', part(u), u.side ? 'both units' : ''].filter(Boolean).join(', ');
      if (sc.sel() === sc.uidOf(p.number, u)) sc.select('');
      write(sc, { removed: [...sc.data().removed, r], overrides: others(sc, u, false) }, `Deleted ${u.row || u.label}${what ? ` (${what})` : ''} from the BOM. Press Ctrl+Z to undo.`, 'trash').then(() => {
        const id = near.find((x) => sc.find(x)), el = $(id ? `[data-uid="${CSS.escape(id)}"]` : `.elev[data-panel="${p.number}"] .elev-name`);
        if (el) el.focus();
      });
    },
  };
  const selected = (sc) => sc.sel() && sc.find(sc.sel());
  ACTIONS['rack-step'] = (el) => { const sc = active(), h = sc && selected(sc); if (h) act.step(sc, h, el.dataset.d); };
  ['pin', 'unpin', 'open', 'delete'].forEach((k) => { ACTIONS[`rack-${k}`] = () => { const sc = active(), h = sc && selected(sc); if (h && (k === 'open' || sc.editable())) act[k](sc, h); }; });
  ACTIONS['rack-clear'] = () => { const sc = active(); if (sc) sc.select(''); };
  ACTIONS['rack-undo'] = () => { const sc = active(); if (sc) undo(sc); };
  ACTIONS['rack-refusal-close'] = () => { const sc = active(); if (sc) { sc.refusal = ''; App.render(); } };
  const refusal = (sc) => (sc.refusal ? `<div class="pv-mb-3">${App.banner('bad', `<b>Not moved.</b> ${esc(sc.refusal)} Nothing was changed.`, `<button class="btn btn--ghost btn--icon btn--sm" data-action="rack-refusal-close" aria-label="Close">${icon('x')}</button>`)}</div>` : '');

  /* ---------- Move…: every destination, with panels that cannot take the unit greyed out and the reason ---------- */
  let mv = null;  // { sc, u, from, alone, where, fits: {n: bool}, why: {n: text}, after: {n: text}, tops: {"n:where": "14" or "24 and 26"} }
  const WHERE = [['auto', 'Where the layout puts it'], ['top', 'At the top'], ['bottom', 'At the bottom']];
  const panelOf = (m, n) => m.sc.data().panels.find((p) => p.number === n);
  const rackCount = (m, n) => { const p = panelOf(m, n); return p ? p.blocks.filter((b) => b.kind === 'unit').length : 0; };
  const dests = (m) => (m.u.side && !m.alone
    ? [...new Set(m.sc.data().panels.map((p) => pairPanels(p.number)[0]))].filter((n) => panelOf(m, n) && panelOf(m, n + 1))
    : m.sc.data().panels.map((p) => p.number));
  const destName = (m, n) => (m.u.side && !m.alone ? `Panels ${n} and ${n + 1}` : `Panel ${n}`);
  const here = (m, n) => landsIn(m.u, n, m.alone) === m.from;
  function moveBody(m) {
    return `<p>Pin <b>${esc(name(m.u))}</b>${m.u.side && !m.alone ? ' and its partner' : ''} to another panel or position.</p>
      <fieldset class="mv-where"><legend class="small muted">Position</legend>${WHERE.map(([k, t]) => `<label class="check"><input type="radio" name="mv-where" value="${k}" data-action="rack-move-where" ${m.where === k ? 'checked' : ''}> ${t}</label>`).join('')}</fieldset>
      ${m.u.side ? `<label class="check pv-mt-2"><input type="checkbox" data-action="rack-move-alone" ${m.alone ? 'checked' : ''}> Move this unit only (side ${upper(m.u.side)})</label>` : ''}
      <ul class="changes mv-dests pv-mt-3">${dests(m).map((n) => { const p = panelOf(m, landsIn(m.u, n, m.alone)); return `<li data-n="${n}"><span><b>${destName(m, n)}</b><span class="muted small">${esc(p ? m.sc.pname(p) : '')}${here(m, n) ? ' · here now' : ''}</span><span class="mv-why small"></span></span><button class="btn btn--secondary btn--sm" data-action="rack-move-go" data-n="${n}" disabled>Move here</button></li>`; }).join('')}</ul>`;
  }
  const positionOf = (m, n) => ({ auto: null, top: 1, bottom: rackCount(m, landsIn(m.u, n, m.alone)) + (here(m, n) ? 0 : 1) }[m.where]);
  /* Moving to where it is changes nothing unless the position does. */
  const stays = (m, n) => here(m, n) && m.where === 'auto' && m.u.pinned === false;
  function paintMove() {
    if (!mv) return;
    document.querySelectorAll('.mv-dests li[data-n]').forEach((li) => {
      const n = +li.dataset.n, ok = mv.fits[n], b = li.querySelector('button'), why = li.querySelector('.mv-why');
      b.disabled = ok !== true || stays(mv, n);
      li.classList.toggle('is-off', ok === false);
      const top = mv.tops[`${n}:${mv.where}`];
      why.textContent = ok === undefined ? 'Checking…' : ok ? [top ? `At U ${top}` : '', mv.after[n]].filter(Boolean).join(' · ') : mv.why[n];
    });
  }
  const afterText = (m, n, panels) => {
    const used = (m.u.side && !m.alone ? [n, n + 1] : [n]).map((k) => panels.find((p) => p.number === k)).filter(Boolean);
    return used.length ? `After: ${used.map((p) => p.used_u + ' U').join(' and ')} of ${used[0].capacity_u} U` : '';
  };
  /* The U the unit takes in panel n with this Position, as Move here would pin it (rack_place; editing.md "Racks"). */
  function probeTop(m, n) {
    const k = `${n}:${m.where}`, position = positionOf(m, n); if (k in m.tops) return;
    m.tops[k] = undefined;
    Bridge.call('rack_place', S.project.file, S.sub, [...others(m.sc, m.u, m.alone), moveOf(m.u, n, position ? { position } : {}, m.alone)])
      .then((r) => { if (mv === m) { m.tops[k] = landed(r.tops); paintMove(); } }).catch(() => {});
  }
  function probeMove() {
    const m = mv;
    dests(m).forEach((n) => {
      if (!sideFits(m.u, landsIn(m.u, n, m.alone))) { m.fits[n] = false; m.why[n] = `A side ${upper(m.u.side)} unit goes in ${upper(m.u.side) === 'A' ? 'an odd' : 'an even'} panel.`; return; }
      Bridge.call('check_layout', S.project.file, S.sub, [...others(m.sc, m.u, m.alone), moveOf(m.u, n, {}, m.alone)], m.sc.data().removed)
        .then((r) => { if (mv === m) { m.fits[n] = r.fits; m.why[n] = r.issues[0] ? sentence(r.issues[0].message) : ''; m.after[n] = afterText(m, n, r.panels); if (r.fits) probeTop(m, n); paintMove(); } })
        .catch((err) => { if (mv === m) { m.fits[n] = false; m.why[n] = err.message; paintMove(); } });
    });
    paintMove();
  }
  ACTIONS['rack-move'] = (el) => {
    const sc = active(), h = sc && selected(sc); if (!h || R.busy || !sc.editable()) return;
    mv = { sc, u: h.u, from: h.p.number, alone: !!(el && el.dataset && el.dataset.alone && h.u.side), where: 'auto', fits: {}, why: {}, after: {}, tops: {} };
    App.dialog({ title: `Move ${esc(name(h.u))}`, body: moveBody(mv), actions: '<button class="btn btn--secondary" data-action="close">Cancel</button>' });
    probeMove();
  };
  ACTIONS['rack-move-where'] = (el) => { if (mv) { mv.where = el.value; dests(mv).forEach((n) => { if (mv.fits[n]) probeTop(mv, n); }); paintMove(); } };
  ACTIONS['rack-move-alone'] = (el) => {
    if (!mv) return;
    Object.assign(mv, { alone: el.checked, fits: {}, why: {}, after: {}, tops: {} });
    $('.dialog .body').innerHTML = moveBody(mv);
    $('.dialog [data-action="rack-move-alone"]').focus();
    probeMove();
  };
  ACTIONS['rack-move-go'] = (el) => {
    const m = mv; if (!m) return;
    const n = +el.dataset.n, position = positionOf(m, n);
    mv = null; App.closeDialog();
    pin(m.sc, m.u, moveOf(m.u, m.alone ? n : landsIn(m.u, n, m.alone), position ? { position } : {}, m.alone), m.alone);
  };

  /* ---------- the key map (editing.md "The key map"): on the focused unit, else the selected one ---------- */
  document.addEventListener('keydown', (e) => {
    const sc = active(); if (!sc || !e.target.closest) return;
    const unit = e.target.closest('[data-uid]');  // a rack unit, or its row in Panel layout's table
    if (unit && unit.tagName !== 'BUTTON' && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); unit.click(); return; }
    if (!sc.editable() || e.target.closest('input, textarea, select') || $('#overlay .dialog')) return;
    const id = unit ? unit.dataset.uid : sc.sel(), hit = id && sc.find(id), k = e.key.length === 1 ? e.key.toLowerCase() : e.key;
    const plain = !e.altKey && !e.ctrlKey && !e.metaKey;
    if ((e.ctrlKey || e.metaKey) && !e.altKey && k === 'z') { e.preventDefault(); undo(sc); return; }
    if (k === 'Escape' && plain && sc.sel()) { e.preventDefault(); sc.select(''); return; }
    if (!hit) return;
    if (e.altKey && !e.ctrlKey && !e.metaKey && /^Arrow(Up|Down|Left|Right)$/.test(k)) {
      e.preventDefault();  // Alt+Left would otherwise go back a page
      if (sc.sel() !== id) sc.select(id);
      if (k === 'ArrowUp' || k === 'ArrowDown') act.step(sc, hit, k === 'ArrowUp' ? 'up' : 'down');
      else act.side(sc, hit, k === 'ArrowLeft' ? -1 : 1);
      return;
    }
    const verb = plain && { p: 'pin', u: 'unpin', o: 'open', Delete: 'delete' }[k];
    if (verb) { e.preventDefault(); act[verb](sc, hit); }
  });
  /* The app's Keys and words dialog (M169) lists this block when it is there, each row's `does`; the keys line above the racks is built from it, each row's
     short `line` (what the key does, nothing that only explains). The dialog reads keys, join and does, and keeps the block as it is given. */
  const KEYS = { id: 'racks', title: 'Panels and Panel layout: the racks', route: ['panels', 'device-preview'], rows: [
    { keys: ['Tab', 'Shift+Tab'], line: 'visit the units', does: 'Visit the units, panel by panel, left to right.' },
    { keys: ['Enter', 'Space'], join: 'or', line: 'selects a unit or clears the selection', does: 'Select the unit, or clear the selection. The bar above the racks names it.' },
    { keys: ['Alt+↑', 'Alt+↓'], join: 'or', line: 'moves it up or down one place and pins it', does: 'Move it up or down one place in its panel, and pin it.' },
    { keys: ['Alt+←', 'Alt+→'], join: 'or', line: 'moves it to the panel or pair before or after and pins it', does: 'Move it to the panel before or after, and pin it. A pair moves to the pair before or after.' },
    { keys: ['P'], line: 'pins it where it is', does: 'Pin it where it is.' },
    { keys: ['U'], line: 'unpins it', does: 'Unpin it: the layout places it again.' },
    { keys: ['O'], line: 'opens its row on Parts', does: 'Open its row on Parts.' },
    { keys: ['Delete'], line: 'deletes it from the BOM', does: 'Delete it from the BOM (a pair goes together). A message tells you and offers Undo.' },
    { keys: ['Ctrl+Z'], line: 'undoes', does: 'Undo the last pin, unpin, move or delete. One history for both screens.' },
    { keys: ['Esc'], line: 'cancels a drag or clears the selection', does: 'Cancel a drag. Otherwise clear the selection.' }] };
  if (App.registerKeys) App.registerKeys(KEYS);

  App.rack = {
    PX, draw, bar, keysLine, says, landed, refusal, partner, learn, describe, unitName, named, part, moveOf, others, places, pairPanels, sideFits, write, pin, undo, history,
    screen: (sc) => { R.screens.push(sc); return sc; },
    busy: () => R.busy,
    forget: () => { history().length = 0; },
  };
})();
