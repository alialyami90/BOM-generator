/* The one part picker (plan N19, proposed): a part field that holds a part, and the popover it opens.
   components.md "Part picker". Parts, the Add dialogs and the panel editor all use it; this prototype wires Parts and
   Add a hand-written panel. The lists, tags, marks and reasons come from DB.pick (the API's job in the app). */
(function () {
  const { esc, S, ACTIONS, $ } = App;
  const P = DB.pick;
  const CFG = {};          // part fields by id, as the screen that drew them described them
  let pk = null;           // the open picker: { btn, cfg, pop, q, on, others, more, active, opts, lists }

  /* "rst 2228" finds "RST-2228": matching ignores case, spaces, dashes and dots */
  const norm = (s) => String(s == null ? '' : s).toLowerCase().replace(/[^a-z0-9]+/g, '');
  const nameOf = (o) => `${o.make} ${o.model}`;
  const libOf = (id) => Object.values(DB.partLib).flat().find((p) => p.id === id);
  const nameFor = (id) => (P.byId[id] ? nameOf(P.byId[id]) : libOf(id) ? `${libOf(id).make} ${libOf(id).model}` : id);

  /* a part the Parts page lists but the picker data does not describe: facts only */
  const fromLib = (p) => ({ id: p.id, make: p.make, model: p.model, role: '', code: '', tags: [], marks: p.differs ? [{ k: 'warn', t: `${p.differs} supply`, title: `The station is 125 V DC; this part runs on ${p.differs}` }] : [],
    facts: [p.h ? `${p.h} U` : 'DIN rail', ...(p.supply ? [`${p.v} V ${p.supply === 'DC' ? 'DC' : 'AC'}`, `${p.w} W`] : [])], lib: p });
  function lists(cfg) {
    const c = cfg.cat && P.byCat[cfg.cat];
    let offered, others = [], rule = cfg.rule || 'Any library part';
    if (c) { offered = c.offered.map((id) => P.byId[id]); others = c.others.map(([id, reason]) => ({ ...P.byId[id], reason })); rule = c.rule; }
    else if (cfg.cat) offered = (DB.partLib[cfg.cat] || []).map((p) => P.byId[p.id] || fromLib(p));
    else offered = P.parts;
    const cur = offered.find((o) => o.id === cfg.value);
    return { rule, offered: cur ? [cur, ...offered.filter((o) => o !== cur)] : offered, others };
  }

  /* ---------- the part field ---------- */
  App.partField = (id, cfg) => {
    CFG[id] = cfg;
    const text = cfg.value ? nameFor(cfg.value) : cfg.none || cfg.placeholder || 'Pick a part';
    return `<button type="button" class="input select partfield${cfg.missing ? ' is-missing' : ''}${cfg.value ? '' : ' is-empty'}" id="${id}" data-action="pf-open" aria-haspopup="listbox" aria-expanded="false" aria-label="${esc(cfg.label)}: ${esc(text)}" ${cfg.missing ? 'aria-invalid="true"' : ''}${cfg.describedby ? ` aria-describedby="${cfg.describedby}"` : ''}><span>${esc(cfg.missing ? cfg.value : text)}</span></button>`;
  };
  ACTIONS['pf-open'] = (el) => { const again = pk && pk.btn === el; closePicker(false); if (!again) openPicker(el); };
  document.addEventListener('keydown', (e) => {
    const b = e.target.closest && e.target.closest('.partfield');
    if (b && e.key === 'ArrowDown' && !pk) { e.preventDefault(); openPicker(b); }
  });

  /* ---------- what is shown: search, chips, the lists ---------- */
  const words = (q) => q.split(/\s+/).map(norm).filter(Boolean);
  const visibleText = (o) => norm([o.make, o.model, o.role, ...(o.facts || []), ...o.tags].join(' '));
  const textMatch = (o, ws) => { const h = norm([o.make, o.model, o.code, o.id, o.role, ...o.tags].join(' ')); return ws.every((w) => h.includes(w)); };
  const chipMatch = (o) => P.groups.every(([g, tags]) => { const on = tags.filter((t) => pk.on.has(t)); return !on.length || on.some((t) => o.tags.includes(t)); });
  const state = () => {
    const ws = words(pk.q), L = pk.lists;
    const bySearch = (l) => l.filter((o) => textMatch(o, ws));
    const o1 = bySearch(L.offered), o2 = bySearch(L.others);
    const base = pk.others ? [...o1, ...o2] : o1;
    return { ws, o1: o1.filter(chipMatch), o2: o2.filter(chipMatch), base, hiddenOthers: o2.filter(chipMatch).length };
  };
  const dupes = () => { const n = {}; [...pk.lists.offered, ...(pk.others ? pk.lists.others : [])].forEach((o) => { const k = norm(nameOf(o)); n[k] = (n[k] || 0) + 1; }); return n; };
  const mark = (m) => `<span class="badge badge--${m.k}" title="${esc(m.title)}">${m.k === 'warn' ? icon('warn') : m.k === 'bad' ? icon('error') : ''}${esc(m.t)}</span>`;
  const marks = (o) => { const l = o.marks || []; return l.slice(0, 2).map(mark).join('') + (l.length > 2 ? `<span class="muted small" title="${esc(l.slice(2).map((m) => m.t).join(', '))}">+${l.length - 2}</span>` : ''); };

  function optHtml(o, i, ws, dup, why) {
    const cur = o.id === pk.cfg.value;
    /* the id and the ordering code show only when the search matched them and nothing else the row shows */
    const hw = ws.find((w) => !visibleText(o).includes(w) && (norm(o.id).includes(w) || norm(o.code).includes(w)));
    const hid = hw ? `<span class="mono">${norm(o.code).includes(hw) ? `Code ${esc(o.code)}` : `Part ID ${esc(o.id)}`}</span>` : '';
    const facts = [...(pk.cfg.showRole && o.role ? [esc(o.role)] : []), ...(o.facts || []).map(esc), hid].filter(Boolean).join(' · ');
    return `<div class="pk2-opt${i === pk.active ? ' is-active' : ''}" role="option" id="pk-o${i}" data-i="${i}" aria-selected="${cur}"><span class="pk2-name"><span class="pk2-nm">${esc(nameOf(o))}</span>${dup[norm(nameOf(o))] > 1 ? ` <span class="mono muted small">${esc(o.id)}</span>` : ''}${cur ? ' <span class="muted small">current</span>' : ''}</span><span class="pk2-marks">${marks(o)}</span>${why ? `<span class="pk2-why">${icon('info')}<span>${esc(o.reason)}</span></span>` : ''}<span class="pk2-facts">${facts}</span></div>`;
  }
  function paint() {
    const st = state(), dup = dupes(), cfg = pk.cfg, opts = [];
    const none = cfg.none && !pk.q && !pk.on.size ? [{ kind: 'none' }] : [];
    const rows = [...none, ...st.o1.map((o) => ({ kind: 'part', o })), ...(pk.others ? st.o2.map((o) => ({ kind: 'other', o })) : [])];
    const showMore = pk.lists.others.length > 0 && (st.o2.length > 0 || pk.others);
    if (showMore) rows.push({ kind: 'more' });
    pk.opts = rows; pk.active = Math.max(0, Math.min(pk.active, rows.length - 1));
    let html = '', i = 0, othersHead = false;
    rows.forEach((r) => {
      if (r.kind === 'none') html += `<div class="pk2-opt${i === pk.active ? ' is-active' : ''}" role="option" id="pk-o${i}" data-i="${i}" aria-selected="${!cfg.value}"><span class="pk2-name"><span class="pk2-nm">${esc(cfg.none)}</span></span><span class="pk2-facts">${esc(cfg.noneHelp || '')}</span></div>`;
      else if (r.kind === 'part') html += optHtml(r.o, i, st.ws, dup, false);
      else if (r.kind === 'other') { if (!othersHead) { othersHead = true; html += `<div class="pk2-group" role="presentation">Not offered for this row <span class="muted">${st.o2.length}</span></div>`; } html += optHtml(r.o, i, st.ws, dup, true); }
      else html += `<div class="pk2-opt pk2-more${i === pk.active ? ' is-active' : ''}" role="option" id="pk-o${i}" data-i="${i}" aria-selected="false"><span class="pk2-name"><span class="pk2-nm">${pk.others ? 'Hide the parts not offered' : `Show ${st.o2.length || pk.lists.others.length} part${(st.o2.length || pk.lists.others.length) === 1 ? '' : 's'} not offered for this row`}</span></span><span class="pk2-facts">${pk.others ? 'Back to what this row offers.' : 'Another level, an alternative of another part, or obsolete. Each says why.'}</span></div>`;
      i += 1;
    });
    if (!st.o1.length && !(pk.others && st.o2.length)) {
      const q = esc(pk.q.trim());
      const hid = st.o2.length && !pk.others;
      html = `<div class="pk2-empty" role="status"><b>${pk.q.trim() ? `No part matches “${q}”.` : 'No part matches these filters.'}</b>
        <span class="muted">${hid ? `${st.o2.length} part${st.o2.length === 1 ? '' : 's'} that this row does not offer ${st.o2.length === 1 ? 'matches' : 'match'}.` : pk.on.size ? 'Clear a filter, or check the spelling.' : 'Check the spelling, or search by make, model, ordering code or a figure such as 24-port or 125 V DC. If the library lacks the part, add it in the Library first.'}</span>
        <span class="row">${hid ? '<button type="button" class="btn btn--secondary btn--sm" data-pk="more">Show them</button>' : ''}${pk.on.size ? '<button type="button" class="btn btn--secondary btn--sm" data-pk="clear">Clear the filters</button>' : ''}</span></div>${showMore && !hid ? html : ''}`;
    }
    pk.pop.querySelector('.pk2-list').innerHTML = html;
    /* chips: a tag shows when some, not all, of the listed parts have it */
    const total = st.base.length, chips = [];
    P.groups.forEach(([g, tags]) => tags.forEach((t) => { const n = st.base.filter((o) => o.tags.includes(t)).length; if ((n > 0 && n < total) || pk.on.has(t)) chips.push([g, t, n]); }));
    const MAXC = 5, shown = pk.more ? chips : chips.slice(0, MAXC);
    pk.pop.querySelector('.pk2-chips').innerHTML = chips.length ? `<div role="toolbar" aria-label="Filter by what the part has" class="pk2-chiprow">${shown.map(([g, t, n], k) => `<button type="button" class="chip" data-tag="${esc(t)}" aria-pressed="${pk.on.has(t)}" tabindex="${k ? -1 : 0}" title="${esc(g)}">${esc(t)}<span class="count">${n}</span></button>`).join('')}${chips.length > MAXC ? `<button type="button" class="chip chip--more" data-pk="morechips" tabindex="-1" aria-expanded="${pk.more}">${pk.more ? 'Fewer filters' : `${chips.length - MAXC} more filters`}</button>` : ''}</div>` : '';
    const count = st.o1.length + (pk.others ? st.o2.length : 0);
    pk.pop.querySelector('.pk2-rule').innerHTML = `${esc(pk.lists.rule)} <span class="muted">· ${st.o1.length} part${st.o1.length === 1 ? '' : 's'}${pk.q.trim() || pk.on.size ? ` of ${pk.lists.offered.length}` : ''}</span>`;
    pk.pop.querySelector('.pk2-live').textContent = `${count} part${count === 1 ? '' : 's'}`;
    const input = pk.pop.querySelector('input');
    input.setAttribute('aria-activedescendant', rows.length ? `pk-o${pk.active}` : '');
    const a = pk.pop.querySelector('.is-active'); if (a) a.scrollIntoView({ block: 'nearest' });
  }

  /* ---------- open, move, pick, close ---------- */
  function openPicker(btn, o = {}) {
    const cfg = CFG[btn.id]; if (!cfg) return;
    closePicker(false);
    const pop = document.createElement('div');
    pop.className = 'pk2'; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', `Pick a part: ${cfg.label}`);
    pop.innerHTML = `<div class="pk2-head"><div class="input-wrap">${icon('search')}<input class="input" type="search" role="combobox" aria-expanded="true" aria-controls="pk-list" aria-autocomplete="list" placeholder="Search make, model, code, or a figure such as 24-port" autocomplete="off" aria-label="Search the parts"></div></div>
      <div class="pk2-chips"></div><div class="pk2-rule"></div><div class="pk2-list" id="pk-list" role="listbox" aria-label="${esc(cfg.label)}"></div>
      <div class="pk2-foot"><span>${esc(DB.library.name)} ${esc(DB.library.version)}</span><span>↑ ↓ move · Enter picks · Esc closes</span></div><div class="sr-only pk2-live" role="status"></div>`;
    document.body.appendChild(pop);
    pk = { btn, cfg, pop, q: o.q || '', on: new Set(), others: !!o.others, more: false, active: 0, opts: [], lists: lists(cfg) };
    btn.setAttribute('aria-expanded', 'true');
    const r = btn.getBoundingClientRect(), w = 480, below = innerHeight - r.bottom - 12, above = r.top - 12, up = below < 340 && above > below;
    pop.style.left = `${Math.max(8, Math.min(r.left, innerWidth - w - 8))}px`;
    pop.style.maxHeight = `${Math.min(560, up ? above : below)}px`;
    if (up) pop.style.bottom = `${innerHeight - r.top + 4}px`; else pop.style.top = `${r.bottom + 4}px`;
    const input = pop.querySelector('input'); input.value = pk.q;
    paint(); input.focus();
    input.addEventListener('input', () => { pk.q = input.value; pk.active = 0; paint(); });
    pop.addEventListener('keydown', onKey);
    pop.addEventListener('click', onClick);
    pop.addEventListener('mousemove', (e) => { const x = e.target.closest('.pk2-opt'); if (x && +x.dataset.i !== pk.active) { pk.active = +x.dataset.i; pop.querySelectorAll('.pk2-opt').forEach((n) => n.classList.toggle('is-active', n === x)); pop.querySelector('input').setAttribute('aria-activedescendant', x.id); } });
  }
  function closePicker(focus) {
    if (!pk) return;
    const { btn, pop } = pk; pop.remove(); pk = null; btn.setAttribute('aria-expanded', 'false'); if (focus) btn.focus();
  }
  function choose(i) {
    const r = pk.opts[i]; if (!r) return;
    if (r.kind === 'more') { pk.others = !pk.others; paint(); return; }
    const id = r.kind === 'none' ? '' : r.o.id, { cfg, btn } = pk;
    closePicker(true);
    if (cfg.update !== false) { btn.classList.toggle('is-empty', !id); btn.firstElementChild.textContent = id ? nameFor(id) : cfg.none || cfg.placeholder || 'Pick a part'; btn.setAttribute('aria-label', `${cfg.label}: ${btn.firstElementChild.textContent}`); }
    cfg.onPick && cfg.onPick(id);
  }
  function onKey(e) {
    const inInput = e.target.tagName === 'INPUT';
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closePicker(true); return; }
    if (e.key === 'Tab') {
      const tab = [...pk.pop.querySelectorAll('input, button:not([tabindex="-1"])')], at = tab.indexOf(document.activeElement);
      if ((e.shiftKey && at <= 0) || (!e.shiftKey && at === tab.length - 1)) { e.preventDefault(); closePicker(true); }
      return;
    }
    if (e.target.closest('.pk2-chiprow') && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
      const c = [...pk.pop.querySelectorAll('.pk2-chiprow .chip')], i = c.indexOf(e.target), j = Math.max(0, Math.min(c.length - 1, i + (e.key === 'ArrowRight' ? 1 : -1)));
      c.forEach((x, k) => { x.tabIndex = k === j ? 0 : -1; }); c[j].focus(); e.preventDefault(); return;
    }
    if (!inInput) return;
    const last = pk.opts.length - 1, step = { ArrowDown: 1, ArrowUp: -1, PageDown: 8, PageUp: -8 }[e.key];
    if (step) { e.preventDefault(); pk.active = Math.max(0, Math.min(last, pk.active + step)); paint(); }
    else if (e.key === 'Enter') { e.preventDefault(); choose(pk.active); }
    else if ((e.key === 'Home' || e.key === 'End') && e.ctrlKey) { e.preventDefault(); pk.active = e.key === 'Home' ? 0 : last; paint(); }
  }
  function onClick(e) {
    const o = e.target.closest('.pk2-opt'), c = e.target.closest('[data-tag]'), x = e.target.closest('[data-pk]');
    if (o) choose(+o.dataset.i);
    else if (c) { const t = c.dataset.tag; pk.on.has(t) ? pk.on.delete(t) : pk.on.add(t); pk.active = 0; paint(); const n = pk.pop.querySelector(`[data-tag="${CSS.escape(t)}"]`); n && n.focus(); }
    else if (x) {
      if (x.dataset.pk === 'more') pk.others = true; if (x.dataset.pk === 'clear') pk.on.clear(); if (x.dataset.pk === 'morechips') pk.more = !pk.more;
      paint(); const n = x.dataset.pk === 'morechips' && pk.pop.querySelector('.chip--more'); if (n) n.focus(); else pk.pop.querySelector('input').focus();
    }
  }
  document.addEventListener('mousedown', (e) => { if (pk && !pk.pop.contains(e.target) && !pk.btn.contains(e.target)) closePicker(false); });
  window.addEventListener('hashchange', () => closePicker(false));

  /* ---------- prototype states (not part of the app) ---------- */
  App.protoPicker = (v) => {
    const wait = (fn) => setTimeout(fn, 90);
    if (v === 'figures') { S.selectedDevice = 'RST2228-L2'; S.tab.libdetail = 'overview'; S.usage = {}; App.go('#/library'); }
    else if (v === 'used') { S.selectedDevice = 'RST2228-L1-24MM'; S.tab.libdetail = 'overview'; S.usage = {}; S.usedOpen = { [S.selectedDevice]: true }; App.go('#/library'); }
    else if (v === 'used-brought') { S.selectedDevice = 'SEL-9524-ANT'; S.tab.libdetail = 'overview'; S.usage = {}; S.usedOpen = { [S.selectedDevice]: true }; App.go('#/library'); }
    else if (v === 'used-none') { S.selectedDevice = 'FAN-716'; S.tab.libdetail = 'overview'; S.usage = {}; S.usedOpen = { [S.selectedDevice]: true }; App.go('#/library'); }
    else if (v === 'row' || v === 'nomatch' || v === 'others' || v === 'code') {
      S.partsState = 'clean'; S.pp = null; App.go('#/parts');
      wait(() => { const b = $('#pp-part-l2'); if (!b) return; b.scrollIntoView({ block: 'center' }); openPicker(b, v === 'nomatch' ? { q: 'xyz' } : v === 'others' ? { others: true } : v === 'code' ? { q: '6GK6222-6AB00' } : {}); if (v === 'others') { const g = $('.pk2-group'); if (g) g.parentElement.scrollTop = g.offsetTop - 6; } });
    } else if (v === 'dialog') {
      App.go('#/panels');
      wait(() => { ACTIONS['add-panel'](); setTimeout(() => { const b = $('#ap-part'); b && openPicker(b); }, 60); });
    }
  };
})();
