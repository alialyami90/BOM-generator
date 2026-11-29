/* The one part picker (plan N19, M168; docs/ui/components.md "Part picker", "Part search"): the part field, its
   popover, its keys and its loaders. Its own file (plan Q184), loaded after keys.js and before every screen, so the
   screens that pick a part (Parts, the Library, Spares, the panel editor) do not depend on one another's order. */
(function () {
  const { esc, S, ACTIONS } = App;
  /* M83, Q82: a part is named by its make and model, never by its library id (as on Parts) */
  const TIER = { low: 'Low', mid: 'Mid', high: 'High' };
  const nameOf = (o) => [o.make, o.model].filter(Boolean).join(' ') || o.part_id;
  const altLine = (o) => (o.tier && o.replaces ? `${TIER[o.tier]}-tier alternative to ${nameOf(o.replaces)}` : '');
  const partText = (o) => [nameOf(o), altLine(o)].filter(Boolean).join(' · ');

  /* ---------- the part picker (plan N19, M168; components.md "Part picker", "Part search") ----------
     One component for every place that picks a part: the part field, a button drawn as a select that holds the part,
     and the popover it opens. The API says what a list offers, why it leaves a part out, and each part's facts, marks
     and tags in groups; the picker shows them and decides nothing. The search is the Library's (`App.partFind`), so a
     word that finds a part there finds it here. Other screens call `App.partField(id, cfg)` (see its comment). */
  const PICK = {};  // each part field's config, by the field's id, as the screen last drew it
  let pk = null;    // the open picker: { id, cfg, pop, list, q, on, others, more, active, rows, state }
  const SEVERITY = { bad: 0, warn: 1, info: 2, plain: 3 };
  const CHIP_GROUPS = ['Category', 'Level', 'Ports', 'Supply', 'Dual feed', 'Temperature', 'Rack-mount'];
  const MAX_CHIPS = 5, PAGE = 8;
  /* "SEL SEL-2488" reads as a stutter: when the model starts with the make, the model alone says both; a part without
     a make or a model is known by its description first (both as the Library names them) */
  const shortName = (o) => (o.make && o.model ? (o.model.toLowerCase().startsWith(o.make.toLowerCase()) ? o.model : nameOf(o))
    : o.description ? [o.description, o.make || o.model].filter(Boolean).join(' ') : nameOf(o));
  /* plan M183: a part as ordered on a Parts row leads with the row's name, "Gateway: SEL-3555" */
  const pickName = (o) => (o.row ? `${o.row}: ${shortName(o)}` : shortName(o));
  const fieldText = (cfg) => (cfg.value ? (cfg.text || cfg.value) : (cfg.none ? cfg.none.text : cfg.placeholder || 'Pick a part'));
  /* App.partField(id, cfg): the part field's html. cfg:
       label        the field's name, "Part for L2 switch"; the popover is "Pick a part: <label>"
       value        the part id it holds, or '' ; text: the name it shows for that value (make and model)
       list()       { rule, library, offered: [part], others: [part with reason], marks: { part_id: [mark] } },
                    or load(): a Promise of { rule, library, parts, ordered } (the `part_picker` endpoint; `ordered`, the
                    parts as ordered on Parts, from `substation_part_picker`, plan M183)
       none         { text, help }: a first option that holds no part ("The sizing picks the switch", "Automatic: …")
       placeholder  the text of an empty field without `none`; missing: the value is not in the library
       attrs, cls   more attributes and classes for the button; onOpen(field), onPick(id, field): see openPicker and choose */
  App.partField = (id, cfg) => {
    PICK[id] = cfg;
    const text = fieldText(cfg);
    return `<button type="button" class="select partfield${cfg.missing ? ' is-missing' : ''}${cfg.value ? '' : ' is-empty'}${cfg.cls ? ` ${cfg.cls}` : ''}" id="${esc(id)}" value="${esc(cfg.value || '')}" data-action="pf-open" aria-haspopup="listbox" aria-expanded="false" aria-label="${esc(cfg.label)}: ${esc(text)}" title="${esc(text)}"${cfg.attrs ? ` ${cfg.attrs}` : ''}><span>${esc(text)}</span></button>`;
  };
  App.openPartPicker = (id) => { const b = document.getElementById(id); if (b && PICK[id]) openPicker(b); };
  /* every library part of the open substation's library, for a field that offers any part: `load: App.allParts` */
  App.allParts = () => Bridge.call('part_picker', S.project.file, S.sub);
  /* plan M183: every library part and, in a group of their own, the Parts rows' parts as ordered (their derived parts,
     ADR 0024), for a field that places or keeps a part of this design: `load: App.substationParts` */
  App.substationParts = () => Bridge.call('substation_part_picker', S.project.file, S.sub);
  ACTIONS['pf-open'] = (el) => { const again = pk && pk.id === el.id; closePicker(false); if (!again) openPicker(el); };
  document.addEventListener('keydown', (e) => {  // ↓ on the field opens it; Enter and Space press the button
    const b = e.target.closest && e.target.closest('.partfield');
    if (b && e.key === 'ArrowDown' && !e.altKey && !pk) { e.preventDefault(); openPicker(b); }
  });

  /* ---------- what is shown: the search, the chips, the lists ---------- */
  const find = (q, o) => !q.trim() || App.partFind(q, o);
  const chipsOf = (o) => o.chips || [];
  const has = (o, label) => chipsOf(o).some((c) => c.label === label);
  const chipPass = (o) => CHIP_GROUPS.every((g) => { const on = [...pk.on].filter((c) => c.group === g); return !on.length || on.some((c) => has(o, c.label)); });
  function shownLists() {
    const L = pk.list, o0 = L.ordered.filter((o) => find(pk.q, o)), o1 = L.offered.filter((o) => find(pk.q, o)), o2 = L.others.filter((o) => find(pk.q, o));
    const base = pk.others ? [...o0, ...o1, ...o2] : [...o0, ...o1];
    return { o0: o0.filter(chipPass), o1: o1.filter(chipPass), o2: o2.filter(chipPass), base };
  }
  const marksOf = (o) => [...((pk.list.marks || {})[o.part_id] || []), ...(o.marks || [])].sort((a, b) => SEVERITY[a.kind] - SEVERITY[b.kind]);
  const MARK_ICON = { bad: 'error', warn: 'warn', info: 'info', plain: 'info' };
  const markHtml = (m) => `<span class="badge badge--${m.kind}" title="${esc(m.title || m.text)}">${icon(MARK_ICON[m.kind])}${esc(m.text)}</span>`;
  function marksHtml(ms) {  // at most two, worst first; the rest in the tooltip of "+N"
    return ms.slice(0, 2).map(markHtml).join('') + (ms.length > 2 ? `<span class="muted small" title="${esc(ms.slice(2).map((m) => m.text).join(', '))}">+${ms.length - 2}</span>` : '');
  }
  function optHtml(r, i, spans, dup) {
    const o = r.o, cur = o.part_id === pk.cfg.value, ms = marksOf(o), name = pickName(o);
    const facts = [...(spans && o.role ? [o.role] : []), ...(o.facts || [])];
    const why = pk.q.trim() && App.partFoundBy ? App.partFoundBy(pk.q, o, [name, ...facts, ...(o.tags || [])]) : null;
    const said = why ? { code: `Code ${why.text}`, id: `Part ID ${why.text}`, description: why.text }[why.kind] : '';
    /* read as its name, facts, marks and reason, so nothing sits in colour or a tooltip only */
    const label = [name, cur ? 'current' : '', facts.join(', '), ms.map((m) => m.text).join(', '), r.kind === 'other' ? o.reason : '', said].filter(Boolean).join('. ');
    return `<div class="pkr-opt${i === pk.active ? ' is-active' : ''}${r.kind === 'other' ? ' is-other' : ''}" role="option" id="pkr-o${i}" data-i="${i}" aria-selected="${i === pk.active}" aria-label="${esc(label)}">
      <span class="pkr-name"><span class="pkr-nm">${esc(name)}</span>${dup[name] > 1 ? ` <span class="mono muted small">${esc(o.part_id)}</span>` : ''}${cur ? ' <span class="muted small">current</span>' : ''}</span>
      <span class="pkr-marks">${marksHtml(ms)}</span>
      ${r.kind === 'other' ? `<span class="pkr-why">${icon('info')}<span>${esc(o.reason)}</span></span>` : ''}
      <span class="pkr-facts">${esc(facts.join(' · '))}</span>${said ? `<span class="pkr-found${why.kind === 'description' ? '' : ' mono'}">${esc(said)}</span>` : ''}</div>`;
  }
  const plural2 = (n) => `${n} part${n === 1 ? '' : 's'}`;
  function paint() {
    const pop = pk.pop, listEl = pop.querySelector('.pkr-list'), input = pop.querySelector('input');
    if (pk.state !== 'ready') {
      listEl.setAttribute('aria-busy', String(pk.state === 'reading'));
      listEl.innerHTML = pk.state === 'reading' ? '<div class="pkr-empty muted" role="status">Reading the parts…</div>'
        : '<div class="pkr-empty" role="alert"><b>The parts could not be read.</b><span class="row"><button type="button" class="btn btn--secondary btn--sm" data-pk="retry">Try again</button></span></div>';
      pop.querySelector('.pkr-rule').textContent = ''; pop.querySelector('.pkr-chips').innerHTML = '';
      return;
    }
    listEl.removeAttribute('aria-busy'); pop.querySelector('.pkr-lib').textContent = pk.list.library || '';
    const st = shownLists(), cfg = pk.cfg, L = pk.list;
    const none = cfg.none && !pk.q.trim() && !pk.on.size ? [{ kind: 'none' }] : [];
    const rows = [...none, ...st.o0.map((o) => ({ kind: 'part', o, ordered: true })), ...st.o1.map((o) => ({ kind: 'part', o })), ...(pk.others ? st.o2.map((o) => ({ kind: 'other', o })) : [])];
    const showMore = L.others.length > 0 && (pk.others || st.o2.length > 0);
    if (showMore) rows.push({ kind: 'more' });
    pk.rows = rows; pk.active = Math.max(0, Math.min(pk.active, rows.length - 1));
    const listed = [...L.ordered, ...L.offered, ...(pk.others ? L.others : [])], dup = {};
    listed.forEach((o) => { dup[pickName(o)] = (dup[pickName(o)] || 0) + 1; });
    const spans = new Set(listed.map((o) => o.role)).size > 1;  // the role only when the list spans roles
    let html = '', head = false, ordHead = false, libHead = false;
    const groupHead = (text, n) => `<div class="pkr-group" role="presentation">${text} <span class="muted">${n}</span></div>`;
    rows.forEach((r, i) => {
      const act = i === pk.active ? ' is-active' : '';
      if (r.kind === 'none') html += `<div class="pkr-opt${act}" role="option" id="pkr-o${i}" data-i="${i}" aria-selected="${i === pk.active}"><span class="pkr-name"><span class="pkr-nm">${esc(cfg.none.text)}</span>${!cfg.value ? ' <span class="muted small">current</span>' : ''}</span><span class="pkr-facts">${esc(cfg.none.help || '')}</span></div>`;
      else if (r.kind === 'part') {
        /* plan M183: the parts as ordered on Parts first, then the library's, each group under its heading */
        if (r.ordered && !ordHead) { ordHead = true; html += groupHead('As ordered on Parts', st.o0.length); }
        if (!r.ordered && st.o0.length && !libHead) { libHead = true; html += groupHead('Library parts', st.o1.length); }
        html += optHtml(r, i, spans, dup);
      }
      else if (r.kind === 'other') {
        if (!head) { head = true; html += `<div class="pkr-group" role="presentation">Not offered for this row <span class="muted">${st.o2.length}</span></div>`; }
        html += optHtml(r, i, spans, dup);
      } else {
        const n = st.o2.length || L.others.length;
        html += `<div class="pkr-opt pkr-more${act}" role="option" id="pkr-o${i}" data-i="${i}" aria-selected="${i === pk.active}" aria-expanded="${pk.others}"><span class="pkr-name"><span class="pkr-nm">${pk.others ? 'Hide the parts not offered' : `Show ${plural2(n)} not offered for this row`}</span></span><span class="pkr-facts">${pk.others ? 'Back to what this row offers.' : 'Another level, an alternative of another part, or obsolete. Each says why.'}</span></div>`;
      }
    });
    if (!st.o0.length && !st.o1.length && !(pk.others && st.o2.length) && !none.length) {
      const q = pk.q.trim(), hid = st.o2.length && !pk.others;
      const what = q ? `No part matches “${esc(q)}”.` : 'No part matches these filters.';
      const more = hid ? `${plural2(st.o2.length)} that this row does not offer ${st.o2.length === 1 ? 'matches' : 'match'}.`
        : pk.on.size ? 'Clear a filter, or check the spelling.'
          : 'Check the spelling, or search by make, model, ordering code or a figure such as 24-port or 125 V DC. If the library lacks the part, add it in the Library first.';
      html = `<div class="pkr-empty" role="status"><b>${what}</b><span class="muted">${more}</span><span class="row">${hid ? '<button type="button" class="btn btn--secondary btn--sm" data-pk="more">Show them</button>' : ''}${pk.on.size ? '<button type="button" class="btn btn--secondary btn--sm" data-pk="clear">Clear the filters</button>' : ''}</span></div>${showMore && !hid ? html : ''}`;
    }
    listEl.innerHTML = html;
    /* a chip shows when some, not all, of the listed parts carry its tag, or while it is pressed */
    const total = st.base.length, chips = [];
    CHIP_GROUPS.forEach((g) => {
      const labels = [...new Set(st.base.flatMap((o) => chipsOf(o).filter((c) => c.group === g).map((c) => c.label))), ...[...pk.on].filter((c) => c.group === g).map((c) => c.label)];
      [...new Set(labels)].forEach((label) => {
        const n = st.base.filter((o) => has(o, label)).length, on = [...pk.on].some((c) => c.label === label);
        if ((n > 0 && n < total) || on) chips.push({ group: g, label, n, on });
      });
    });
    const drawn = pk.more ? chips : chips.slice(0, MAX_CHIPS);
    const focusAt = Math.max(0, drawn.findIndex((c) => c.label === pk.chipFocus));
    pop.querySelector('.pkr-chips').innerHTML = chips.length ? `<div class="pkr-chiprow" role="toolbar" aria-label="Filter by what the part has">${drawn.map((c, k) => `<button type="button" class="chip" data-chip="${esc(c.label)}" data-group="${esc(c.group)}" aria-pressed="${c.on}" tabindex="${k === focusAt ? 0 : -1}" title="${esc(c.group)}">${esc(c.label)}<span class="count">${c.n}</span></button>`).join('')}${chips.length > MAX_CHIPS ? `<button type="button" class="chip chip--more" data-pk="morechips" tabindex="-1" aria-expanded="${pk.more}">${pk.more ? 'Fewer filters' : `${chips.length - MAX_CHIPS} more filters`}</button>` : ''}</div>` : '';
    const narrowed = pk.q.trim() || pk.on.size;
    const all = L.ordered.length + L.offered.length;
    pop.querySelector('.pkr-rule').innerHTML = `${esc(L.rule)} <span class="muted">· ${narrowed ? `${st.o0.length + st.o1.length} of ${plural2(all)}` : plural2(all)}</span>`;
    const count = st.o0.length + st.o1.length + (pk.others ? st.o2.length : 0);
    pop.querySelector('.pkr-live').textContent = plural2(count);
    input.setAttribute('aria-activedescendant', rows.length && listEl.querySelector('.is-active') ? `pkr-o${pk.active}` : '');
    const a = listEl.querySelector('.is-active'); if (a && a.scrollIntoView) a.scrollIntoView({ block: 'nearest' });
  }

  /* ---------- open, place, move, pick, close ---------- */
  function place() {
    if (!pk) return;
    const b = document.getElementById(pk.id); if (!b) return;
    const r = b.getBoundingClientRect(), w = 480, pop = pk.pop, below = innerHeight - r.bottom - 12, above = r.top - 12, up = below < 340 && above > below;
    pop.style.left = `${Math.max(8, Math.min(r.left, innerWidth - w - 8))}px`;
    pop.style.maxHeight = `${Math.min(560, up ? above : below)}px`;
    pop.style.top = up ? '' : `${r.bottom + 4}px`; pop.style.bottom = up ? `${innerHeight - r.top + 4}px` : '';
  }
  function load() {
    const cfg = pk.cfg;
    if (cfg.list) { pk.list = { ordered: [], ...cfg.list() }; pk.state = 'ready'; return; }
    pk.state = 'reading';
    const at = pk;
    const currentFirst = (l) => l.filter((o) => o.part_id === cfg.value).concat(l.filter((o) => o.part_id !== cfg.value));
    cfg.load().then((d) => {
      if (pk !== at) return;
      pk.list = { rule: d.rule, library: `${d.library.name} ${d.library.version}`, ordered: currentFirst(d.ordered || []), offered: currentFirst(d.parts), others: [], marks: {} }; pk.state = 'ready'; paint();
    }).catch(() => { if (pk === at) { pk.state = 'failed'; paint(); } });
  }
  function openPicker(btn) {
    const cfg = PICK[btn.id]; if (!cfg) return;
    closePicker(false);
    if (cfg.onOpen) cfg.onOpen(btn);
    const pop = document.createElement('div');
    pop.className = 'pkr'; pop.setAttribute('role', 'dialog'); pop.setAttribute('aria-label', `Pick a part: ${cfg.label}`);
    pop.innerHTML = `<div class="pkr-head"><div class="input-wrap">${icon('search')}<input class="input" type="search" role="combobox" aria-expanded="true" aria-controls="pkr-list" aria-autocomplete="list" aria-label="Search the parts" placeholder="Search make, model, code, or a figure such as 24-port" autocomplete="off"></div></div>
      <div class="pkr-chips"></div><div class="pkr-rule"></div><div class="pkr-list" id="pkr-list" role="listbox" aria-label="${esc(cfg.label)}"></div>
      <div class="pkr-foot"><span class="pkr-lib"></span><span>↑ ↓ move · Enter picks · Esc closes</span></div><div class="sr-only pkr-live" role="status" aria-live="polite"></div>`;
    document.body.appendChild(pop);
    pk = { id: btn.id, cfg, pop, list: null, q: '', on: new Set(), others: false, more: false, active: 0, rows: [], state: 'reading', chipFocus: '' };
    btn.setAttribute('aria-expanded', 'true');
    load();
    place(); paint();
    const input = pop.querySelector('input'); input.focus();
    input.addEventListener('input', () => { pk.q = input.value; pk.active = 0; paint(); });
    pop.addEventListener('keydown', onKey);
    pop.addEventListener('mousedown', (e) => { if (e.target.closest('.pkr-opt')) e.preventDefault(); });  // the focus stays in the search
    pop.addEventListener('click', onClick);
    pop.addEventListener('mousemove', (e) => {
      const x = e.target.closest('.pkr-opt'); if (!x || +x.dataset.i === pk.active) return;
      pk.active = +x.dataset.i;
      pop.querySelectorAll('.pkr-opt').forEach((n) => { n.classList.toggle('is-active', n === x); n.setAttribute('aria-selected', String(n === x)); });
      input.setAttribute('aria-activedescendant', x.id);
    });
  }
  function closePicker(focus) {
    if (!pk) return;
    const { id, pop } = pk; pk = null; pop.remove();
    const b = document.getElementById(id);
    if (b) { b.setAttribute('aria-expanded', 'false'); if (focus) b.focus(); }
  }
  function choose(i) {
    const r = pk.rows[i]; if (!r) return;
    if (r.kind === 'more') { pk.others = !pk.others; paint(); return; }
    const v = r.kind === 'none' ? '' : r.o.part_id, { id, cfg } = pk, text = !v ? '' : r.o.row ? `${r.o.row}: ${partText(r.o)}` : partText(r.o);
    closePicker(true);
    const b = document.getElementById(id); if (!b) return;
    /* the field holds the pick at once; a screen that draws again draws it from its own state */
    cfg.value = v; cfg.text = text; b.value = v;
    const shown = fieldText(cfg);
    b.firstElementChild.textContent = shown; b.title = shown; b.setAttribute('aria-label', `${cfg.label}: ${shown}`); b.classList.toggle('is-empty', !v); b.classList.remove('is-missing');
    if (cfg.onPick) cfg.onPick(v, b); else b.dispatchEvent(new Event('change', { bubbles: true }));  // as the select it replaces
    queueMicrotask(() => { const n = document.getElementById(id); if (n && document.activeElement !== n) n.focus(); });  // after a redraw
  }
  function onKey(e) {
    const inInput = e.target.tagName === 'INPUT';
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closePicker(true); return; }  // the dialog it sits in stays open
    if (e.key === 'Tab') {  // the search, the chips (one stop), the buttons of a message; past either end it closes
      const stops = [...pk.pop.querySelectorAll('input, button:not([tabindex="-1"])')], at = stops.indexOf(document.activeElement);
      if ((e.shiftKey && at <= 0) || (!e.shiftKey && at === stops.length - 1)) { e.preventDefault(); e.stopPropagation(); closePicker(true); }
      return;
    }
    const chip = e.target.closest('.pkr-chiprow .chip');
    if (chip && (e.key === 'ArrowLeft' || e.key === 'ArrowRight')) {
      const all = [...pk.pop.querySelectorAll('.pkr-chiprow .chip')], i = all.indexOf(chip), j = Math.max(0, Math.min(all.length - 1, i + (e.key === 'ArrowRight' ? 1 : -1)));
      all.forEach((x, k) => { x.tabIndex = k === j ? 0 : -1; }); all[j].focus(); pk.chipFocus = all[j].dataset.chip || ''; e.preventDefault(); return;
    }
    if (!inInput || pk.state !== 'ready') return;
    const last = pk.rows.length - 1, step = { ArrowDown: 1, ArrowUp: -1, PageDown: PAGE, PageUp: -PAGE }[e.key];
    if (step) { e.preventDefault(); pk.active = Math.max(0, Math.min(last, pk.active + step)); paint(); }
    else if (e.key === 'Enter') { e.preventDefault(); e.stopPropagation(); choose(pk.active); }
    else if ((e.key === 'Home' || e.key === 'End') && e.ctrlKey) { e.preventDefault(); pk.active = e.key === 'Home' ? 0 : last; paint(); }
  }
  function onClick(e) {
    const o = e.target.closest('.pkr-opt'), c = e.target.closest('[data-chip]'), x = e.target.closest('[data-pk]');
    if (o) { choose(+o.dataset.i); return; }
    if (c) {
      const label = c.dataset.chip, held = [...pk.on].find((h) => h.label === label);
      if (held) pk.on.delete(held); else pk.on.add({ group: c.dataset.group, label });
      pk.active = 0; pk.chipFocus = label; paint();
      const n = pk.pop.querySelector(`[data-chip="${CSS.escape(label)}"]`); if (n) n.focus();
      return;
    }
    if (!x) return;
    if (x.dataset.pk === 'retry') { load(); paint(); return; }
    if (x.dataset.pk === 'more') pk.others = true;
    if (x.dataset.pk === 'clear') pk.on.clear();
    if (x.dataset.pk === 'morechips') pk.more = !pk.more;
    paint();
    const n = x.dataset.pk === 'morechips' && pk.pop.querySelector('.chip--more');
    if (n) n.focus(); else pk.pop.querySelector('input').focus();
  }
  document.addEventListener('mousedown', (e) => { if (pk && !pk.pop.contains(e.target) && !(e.target.closest && e.target.closest(`[id="${CSS.escape(pk.id)}"]`))) closePicker(false); });
  document.addEventListener('scroll', (e) => { if (pk && !pk.pop.contains(e.target)) place(); }, true);
  window.addEventListener('resize', () => place());
  window.addEventListener('hashchange', () => closePicker(false));
  /* plan M168: the keys of the one part picker, each handled in its block above (openPicker, onKey) */
  if (App.registerKeys) App.registerKeys({ id: 'picker', title: 'The part picker', rows: [
    { keys: ['↓', 'Enter', 'Space'], join: 'or', does: 'On a part field: open the picker, with the focus in its search.' },
    { keys: ['↑', '↓'], join: 'or', does: 'Move the active part by one.' },
    { keys: ['PgUp', 'PgDn'], join: 'or', does: 'Move the active part by eight.' },
    { keys: ['Ctrl+Home', 'Ctrl+End'], join: 'or', does: 'Go to the first or the last part.' },
    { keys: ['Enter'], does: 'Pick the active part and go back to the part field. On “Show … not offered for this row”: show or hide those parts.' },
    { keys: ['Tab'], does: 'From the search to the filters, then out of the picker, which closes without picking.' },
    { keys: ['←', '→'], join: 'or', does: 'In the filters: move to the previous or next filter. Enter or Space turns it on or off.' },
    { keys: ['Esc'], does: 'Close without picking and go back to the part field. A dialog the picker is in stays open.' }] });
})();
