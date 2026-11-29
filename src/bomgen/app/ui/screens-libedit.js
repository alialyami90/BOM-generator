/* Screens: library editing (plan M16, docs/ui/editing.md "Library editing (v0.2)", ADR 0018).
   Saved device edits collect in a pending set kept by the app; Review and apply writes them as a new local
   library version. The Device editor is a form over one device; the model checks every value it sends. */
(function () {
  const { esc, S, ACTIONS, SCREENS, badge, verified, banner, tabs, field, input, select, pageHead, dialog, closeDialog, toast, go, $, $$ } = App;
  const real = () => S.backend === 'yes';
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  const onLibrary = () => App.route().a === 'library';
  /* A field's change redraws once the focus has moved: Tab is still moving it while change fires,
     and a redraw then would give it back to the field being left (plan Q183 (2)). */
  const redrawSoon = () => App.renderSoon();  // after the key or the press that made the change is over: a redraw in between loses a Tab's focus and a click's button

  /* ---------- the pending set ---------- */
  const PEND = { state: 'idle', page: null };
  function loadPending() {
    PEND.state = 'loading';
    return Bridge.call('library_pending').then((p) => { PEND.page = p; }).catch(() => { PEND.page = null; })
      .then(() => { PEND.state = 'loaded'; App.render(); });
  }
  App.setPending = (p) => { PEND.page = p; PEND.state = 'loaded'; };  // after a CSV import (screens-libcsv.js)
  const pending = () => { if (real() && PEND.state === 'idle') loadPending(); return PEND.page; };
  function pendingBar() {
    const p = pending();
    if (!p || (!p.count && !p.problem)) return '';
    const msg = p.problem ? `${icon('error')}<b>The pending changes cannot be read.</b> ${esc(p.problem)}.`
      : `<span class="dot dot--warn" aria-hidden="true"></span><b>${plural(p.count, 'pending change')}</b> · not applied yet. Projects keep using ${esc(p.base)} until you apply them.`;
    return `<div class="savebar savebar--pending${p.problem ? ' savebar--bad' : ''}" role="region" aria-label="Pending library changes"><span class="savebar-msg">${msg}</span><span class="sp"></span>
      <button class="btn btn--secondary" data-action="pending-discard">Discard all</button>${p.problem ? '' : '<a class="btn btn--primary" href="#/library/review">Review and apply…</a>'}</div>`;
  }
  ACTIONS['pending-discard'] = () => dialog({ title: 'Discard all pending changes?', body: `<p>${plural(PEND.page.count, 'pending change')} will be removed. The library stays at ${esc(PEND.page.base || PEND.page.active || '')}.</p>`,
    actions: '<button class="btn btn--secondary" data-action="close">Keep them</button><button class="btn btn--danger" data-action="pending-discard-do">Discard all</button>' });
  ACTIONS['pending-discard-do'] = () => {
    closeDialog();
    Bridge.call('discard_library_edits').then((r) => {
      PEND.page = r.page; ED.key = ''; App.cataloguesStale(); App.render();
      toast('Pending changes discarded', 'trash', r.discarded.length || r.discarded_records.length ? () => Bridge.call('add_library_edits', r.discarded, r.discarded_records).then((p) => { PEND.page = p; ED.key = ''; App.cataloguesStale(); App.render(); }).catch((e) => toast(e.message, 'error')) : null);
    }).catch((e) => toast(e.message, 'error'));
  };

  /* ---------- routes: the editor and the review live under #/library ---------- */
  const base = SCREENS.library;
  SCREENS.library = () => {
    const { b, c } = App.route();
    const page = b === 'device' && real() ? editor(decodeURIComponent(c || '')) : b === 'review' && real() ? review() : base();
    return b === 'device' || b === 'review' ? page : page.replace(/<\/div>\s*$/, `${pendingBar()}</div>`);
  };

  /* ---------- Review and apply ---------- */
  function review() {
    const p = pending();
    const crumbs = `<a href="#/library">Library</a>${icon('chevr')}<span>Review changes</span>`;
    if (!p) return `<div class="page">${pageHead('Review library changes', 'Reading the pending changes…', '', crumbs)}</div>`;
    const head = pageHead('Review library changes', `These edits become a new local version of ${esc(p.name)}. Nothing changes in any project until you apply them and a project records the new version.`, '', crumbs);
    if (!p.count) return `<div class="page">${head}<div class="empty lib-mw-640"><b>Nothing to review</b><div class="muted small lib-empty-sub">Device edits you save appear here before they are applied.</div><a class="btn btn--secondary" href="#/library">Back to the library</a></div></div>`;
    const of = (k) => p.entries.filter((e) => e.kind === k);
    const line = (e) => `<div><span class="mono">${esc(e.label)}</span><span class="muted">${e.kind === 'changed' && !e.from && !e.to ? esc(e.area) : e.kind === 'changed' ? `${e.field ? `${esc(labelOf(e.field))}: ` : ''}${esc(withUnit(e.field, e.from))} → ${esc(withUnit(e.field, e.to))}` : esc(e.to || e.from)}</span></div>`;
    const group = (title, items, tone) => (items.length ? `<details open><summary>${icon('chevr', 'chev')}${esc(title)} ${badge(tone, items.length)}</summary><div class="items">${items.map(line).join('')}</div></details>` : '');
    const moved = p.active && p.active !== p.base ? `<div class="lib-mb-4">${banner('warn', `<b>Started from ${esc(p.base)}; ${esc(p.active)} is now active.</b> Applying builds on ${esc(p.base)}, the version these edits started from.`)}</div>` : '';
    return `<div class="page">${head}${moved}<div class="stack lib-mw-920">
      <section><h3>What changes</h3><div class="row lib-badges">${badge('ok', `${of('added').length} added`)}${badge('info', `${of('changed').length} changed`)}${badge('bad', `${of('removed').length} removed`)}</div>
        <div class="diff-list table-wrap lib-px-4">${group('Added', of('added'), 'ok')}${group('Changed', of('changed'), 'info')}${group('Removed', of('removed'), 'bad')}</div></section>
      <section><h3>New version</h3><dl class="kv lib-kv-150"><dt>Now active</dt><dd class="mono">${esc(p.name)} ${esc(p.active || '—')}</dd><dt>Will become</dt><dd class="mono">${esc(p.name)} ${esc(p.next_version)}</dd><dt>Kept</dt><dd>${esc(p.base)} stays installed under Installed versions, so you can go back.</dd></dl>
        <div class="form lib-form-520">${field('Note', input('rv-note', 'Local edits'), 'Shown next to the version.')}</div></section>
      <div class="actionbar"><button class="btn btn--primary" data-action="apply-pending">${icon('check')}Apply and activate ${esc(p.next_version)}</button><a class="btn btn--secondary" href="#/library">Back to the library</a></div></div></div>`;
  }
  ACTIONS['apply-pending'] = (el) => {
    el.disabled = true;
    Bridge.call('apply_library_edits', ($('#rv-note') && $('#rv-note').value.trim()) || 'Local edits').then((r) => {
      PEND.state = 'idle'; ED.key = ''; App.cataloguesStale(); App.reloadLibrary(); go('#/library'); toast(`${PEND.page.name} ${r.version} is active`, 'check');
    }).catch((e) => { el.disabled = false; toast(e.message, 'error'); });
  };

  /* ---------- Device editor ---------- */
  const ED = { key: '', state: 'idle', reply: null, error: null, draft: {}, errors: {}, refusal: '', saving: false, left: '' };
  const CAT = { io: 'IO', gps: 'GPS', rtac: 'RTAC', sfp: 'SFP' };
  const catName = (c) => c.split('_').map((w) => CAT[w] || w).join(' ').replace(/^./, (m) => m.toUpperCase());
  /* A choice's label (editing.md "Validation"): codes such as VDC, L1, RJ45 or 10M stay; words read as words. */
  const LABEL = { serial_port: 'Serial port', din_rail: 'DIN rail', plug_in: 'Plug-in', ied: 'IEDs', uplink: 'Uplinks' };
  const choiceName = (key, c) => (key === 'category' ? catName(c) : LABEL[c] || (/^[A-Z0-9]{1,4}$/.test(c) || /\d/.test(c) ? c : catName(c.toLowerCase())));
  /* [key, label, kind, help, span, unit, { ph: placeholder, bad: what a figure that is not above 0 reads, when: the parts it shows for }];
     span 2 is full width in Identity and 'row' starts a row. Kinds: text, mono, area, prose, int, num, pos (above 0), choice, feeds, bool. The model checks every value. */
  const TABS = {
    identity: ['Identity', [['part_id', 'Part ID', 'fixed', 'Fixed: projects refer to it. To rename, add a copy and retire this one.'], ['category', 'Category', 'choice'], ['make', 'Make', 'text'], ['model', 'Model', 'text'],
      ['tags', 'Function tags', 'tags', 'One per line: what the part is for, for example L1 switch or 24-port. Library search and the part picker find it by them.', 2],
      ['ordering_code', 'Ordering code', 'mono', 'Printed in the BOM. Leave empty if the manufacturer gives none.', 2],
      ['description_template', 'Description in the BOM', 'area', 'Placeholders in braces are filled in by the engine: <span class="mono">{lan}</span>, <span class="mono">{level}</span> and <span class="mono">{purpose}</span>.', 2],
      ['tag_type', 'Tag type', 'mono', 'First part of the generated tag, e.g. ESW.'], ['purdue_level', 'Purdue level', 'choice'],
      ['tag_pattern', 'Tag pattern', 'mono', 'Replaces the generated tag. Words in braces are filled in by the engine: <span class="mono">{prefix}</span> the panel\'s tag prefix, <span class="mono">{nn}</span> the unit number (01, 02…), <span class="mono">{level}</span>, <span class="mono">{type}</span>, <span class="mono">{lan}</span> and <span class="mono">{lan_index}</span>. Leave empty to build the tag from the tag type.', 2, '', { ph: 'e.g. {prefix}-MONITOR' }],
      ['state', 'State', 'choice', 'Released parts are ready for projects; draft and reviewed parts are still being checked.'], ['successor', 'Successor', 'part', 'The part that replaces this one. Only for an obsolete part.'],
      ['note', 'Note on the last change', 'prose', 'Shown in Review beside the date and who. The next set you apply that changes this part replaces it with that set\'s note, unless you edit this field in that set.', 2, '', { ph: 'e.g. Waiting for the datasheet of the 125 V version' }]]],
    electrical: ['Electrical', [['supply_type', 'Supply type', 'choice'], ['voltage_v', 'Voltage', 'int', '', 0, 'V'], ['power_supplies', 'Power supplies', 'feeds'],
      ['input_v_min', 'Lowest input voltage', 'pos', 'The lowest supply voltage it works from, as the datasheet gives it. Give one end alone if the datasheet states only that.', 0, 'V', { ph: 'e.g. 88', bad: 'Enter a number above 0, for example 88.', when: 'supply' }],
      ['input_v_max', 'Highest input voltage', 'pos', 'The highest supply voltage it works to. Checked against the station voltage and, for a DC part, the battery float voltage. Its source is asked under Sources.', 0, 'V', { ph: 'e.g. 300', bad: 'Enter a number above 0, for example 300.', when: 'supply' }],
      ['unit_power_w', 'Rated power', 'num', 'What the power sheet uses.', 0, 'W'], ['inrush_a', 'Inrush current', 'num', 'The branch MCB is sized to clear it.', 0, 'A'],
      ['inrush_ms', 'Inrush duration', 'pos', 'How long the inrush lasts. One shorter than the design constant “Shortest inrush that sizes an MCB” does not size the branch MCB. Empty: the inrush counts.', 0, 'ms', { ph: 'e.g. 3.6', bad: 'Enter a number above 0, for example 3.6.', when: 'supply' }],
      ['load_type', 'Load type', 'choice'],
      ['min_branch_mcb_a', 'Minimum branch MCB (deprecated)', 'fixed', 'Kept from older libraries; it no longer sets a rating. Branch MCBs are sized from the rated power and the inrush current.', 0, 'A'], ['hwio_points', 'HWIO points', 'int', 'Hardwired points one unit gives.'], ['di_inputs', 'Digital inputs', 'int'],
      ['operating_temp_c__min', 'Lowest operating temperature', 'snum', 'The rated range. Give both ends, or leave both empty.', 0, '°C'], ['operating_temp_c__max', 'Highest operating temperature', 'snum', '', 0, '°C'],
      ['alarm_on_branch_mcb', 'Alarm on the branch MCB', 'bool'], ['excluded_from_power', 'Leave out of the power total', 'bool']]],
    ports: ['Ports and mounting', [['height_u', 'Height', 'int', '0 for a DIN-rail part; empty if not known yet.', 0, 'U'], ['cores', 'Fibre cores', 'int', 'For patch panels.'],
      ['media', 'Cable media', 'choice', 'The type of cord. It is suggested for a link only when its media and length both match the link\'s.', 'row', '', { when: 'cable' }],
      ['length_m', 'Cable length', 'pos', 'In metres. It must equal one of the standard cord lengths in Settings › Design basis to be suggested.', 0, 'm', { ph: 'e.g. 2', bad: 'Enter a length in metres above 0, for example 2.', when: 'cable' }]]],
    parts: ['Parts it brings', []],
    /* The device-database record (rec__ keys: the record path with __ for each dot). */
    datasheet: ['Datasheet', [['rec__verified', 'Research status', 'choice', 'Confirmed once every figure is checked against the datasheet.'], ['rec__datasheet__mounting_kind', 'Mounting', 'choice'],
      ['rec__datasheet__summary', 'Summary', 'area', '', 2],
      ['rec__datasheet__height_u', 'Height in the datasheet', 'int', 'The layout uses Ports and mounting › Height. Above 0 exactly when the mounting is rack.', 0, 'U'], ['rec__datasheet__weight_kg', 'Weight', 'num', '', 0, 'kg'],
      ['rec__datasheet__power__input', 'Power input', 'area', 'As the datasheet gives it, e.g. 125 VDC.', 2], ['rec__datasheet__power__typical_w', 'Typical power', 'num', '', 0, 'W'], ['rec__datasheet__power__max_w', 'Maximum power', 'num', '', 0, 'W'],
      ['rec__datasheet__operating_temp_c__min', 'Lowest operating temperature', 'snum', '', 0, '°C'], ['rec__datasheet__operating_temp_c__max', 'Highest operating temperature', 'snum', '', 0, '°C'],
      ['rec__datasheet__dimensions_mm__h', 'Case height', 'num', '', 0, 'mm'], ['rec__datasheet__dimensions_mm__w', 'Case width', 'num', '', 0, 'mm'], ['rec__datasheet__dimensions_mm__d', 'Case depth', 'num', '', 0, 'mm'],
      ['rec__datasheet__certifications', 'Certifications', 'csv', 'Separated by commas.', 2],
      ['rec__datasheet__datasheet_url', 'Datasheet link', 'mono', '', 2], ['rec__datasheet__product_url', 'Product page', 'mono', '', 2],
      ['rec__sources', 'Sources', 'lines', 'One per line: where each figure was found.', 2]]],
    alternatives: ['Alternatives', [['alt_group', 'Alternative group', 'mono', 'Devices with the same group key are alternatives of each other. The key links them in CSV files too.'], ['tier', 'Tier', 'choice', 'Low, mid or high, among the alternatives.']]]
  };
  /* ADR 0037: each sized figure says where it comes from; [field, label, unit, tab]. */
  const SOURCED = [['unit_power_w', 'Rated power', 'W', 'electrical'], ['inrush_a', 'Inrush current', 'A', 'electrical'], ['input_v_max', 'Highest input voltage', 'V', 'electrical'],
    ['height_u', 'Height', 'U', 'ports'], ['ports', 'Port groups', '', 'ports']];
  const isRec = (key) => key.startsWith('rec__');
  const recPath = (key) => key.slice(5).split('__');
  const recKey = (path) => 'rec__' + path.replace(/\./g, '__');
  /* A range field (operating_temp_c, ADR 0042) is edited as its two ends, `<field>__min` and `<field>__max`, and saved as one value. */
  const RANGES = { operating_temp_c: 'Operating temperature' };
  const isEnd = (key) => !isRec(key) && key.includes('__');
  const endOf = (key) => key.split('__');
  /* List fields are edited as a whole list: [title, tab, columns [key, label, kind], a new row]. Kinds: int, choice, part, qty, mono, text. */
  const LISTS = {
    ports: ['Port groups', 'ports', [['count', 'Count', 'int'], ['speed', 'Speed', 'choice'], ['media', 'Media', 'choice'], ['kind', 'Kind', 'choice'], ['usable_for', 'Used for', 'choice']], { count: 1, speed: '100M', media: 'RJ45', kind: 'fixed', usable_for: 'any' }],
    children: ['Child parts', 'parts', [['part_id', 'Part', 'part'], ['qty', 'Qty', 'qty']], { part_id: '', qty: 1 }],
    terminals: ['Terminals', 'parts', [['strip', 'Strip', 'mono'], ['block', 'Block', 'mono'], ['count', 'Count', 'int'], ['per', 'Per', 'choice']], { strip: 'X1', block: '', count: 1, per: 'unit' }],
    loose_items: ['Loose items', 'parts', [['part_id', 'Part', 'part'], ['qty', 'Qty', 'qty'], ['tag', 'Tag', 'text']], { part_id: '', qty: 1 }]
  };
  const FIELDS = Object.values(TABS).flatMap(([, f]) => f);
  const kindOf = (key) => (FIELDS.find((f) => f[0] === key) || [])[2];
  /* Review entries name a device field, or a record path such as datasheet.weight_kg. */
  const fieldOf = (key) => FIELDS.find((f) => f[0] === key) || FIELDS.find((f) => f[0] === recKey(key)) || FIELDS.find((f) => f[0] === key + '__min');
  const sourcedLabel = (f) => (SOURCED.find((x) => x[0] === f) || [f, f])[1];
  const labelOf = (key) => (key.startsWith('sources.') ? `Source of ${sourcedLabel(key.slice(8)).toLowerCase()}` : LISTS[key] ? LISTS[key][0] : RANGES[key] || (fieldOf(key) || [key, key])[1]);
  const withUnit = (key, v) => { const u = (fieldOf(key) || [])[5]; return v ? (u ? `${v} ${u}` : v) : 'empty'; };
  /* Plan N12 (question M140-9): a field shows when it applies to the part, by its supply type or the Cable category, or
     when the part holds a value, so a figure that came in by CSV is never hidden. The two cable fields show together. */
  const holds = (key) => current(key) != null || key in ED.draft;
  const APPLIES = { supply: () => value('supply_type') != null, cable: () => value('category') === 'cable' || holds('media') || holds('length_m') };
  const shown = (f) => { const when = (f[6] || {}).when; return !when || APPLIES[when]() || holds(f[0]); };
  const MEDIA = { MM: 'MM (multi-mode fibre)', SM: 'SM (single-mode fibre)', RJ45: 'RJ45 (copper)' };
  const oneCordEnd = () => (value('media') == null) !== (value('length_m') == null);
  /* The input range: the model checks each end against the other as saved, so the pair is checked here on the form's
     values, under the end just left, as the temperature pair is. */
  const PAIR = 'The lowest input voltage must not be above the highest.';
  function rangeRule() {
    const ends = ['input_v_min', 'input_v_max'], lo = value(ends[0]), hi = value(ends[1]), at = ends.includes(ED.left) ? ED.left : ends[0];
    ends.forEach((k) => { if (ED.errors[k] === PAIR) delete ED.errors[k]; });
    if (typeof lo === 'number' && typeof hi === 'number' && lo > hi && !ED.errors[at]) ED.errors[at] = PAIR;
  }

  function loadDevice(id) {
    Object.assign(ED, { key: id, state: 'loading', reply: null, error: null, draft: {}, errors: {}, refusal: '', alts: null });
    Bridge.call('library_alternatives', id).then((a) => { if (ED.key === id) { ED.alts = a; App.render(); } }).catch(() => {});
    App.partUsage();  // the In use banner's scan, once per visit to the Library
    Bridge.call('library_device', id).then((r) => { if (ED.key === id) ED.reply = r; }).catch((e) => { if (ED.key === id) ED.error = e; })
      .then(() => { if (ED.key === id) { ED.state = 'loaded'; App.render(); } });
  }
  /* The value as it now stands (pending edits applied): a device field or a record path. */
  const current = (key) => (isRec(key) ? recPath(key).reduce((o, k) => (o == null ? null : o[k]), ED.reply.record)
    : isEnd(key) ? ((ED.reply.device[endOf(key)[0]] || {})[endOf(key)[1]] ?? null) : ED.reply.device[key]);
  const value = (key) => (key in ED.draft ? ED.draft[key] : current(key));
  const range = (top) => { const lo = value(top + '__min'), hi = value(top + '__max'); return lo == null && hi == null ? null : { min: lo, max: hi }; };
  const same = (a, b) => (a == null && b == null) || JSON.stringify(a) === JSON.stringify(b);
  const changes = () => Object.keys(ED.draft).length;
  const invalid = () => Object.keys(ED.errors).length;
  const dirty = () => !!ED.reply && changes() > 0;
  /* What a typed value means; a number field takes digits and one decimal point, anything else waits to be fixed. */
  function parse(kind, raw, bad) {
    const t = String(raw).trim();
    if (kind === 'bool') return [raw === true, null];
    if (kind === 'feeds') return [Number(t), null];
    if (kind === 'tags') return [t.split('\n').map((x) => x.trim()).filter(Boolean), null];  // none is an empty list (plan M81)
    if (!t) return [null, null];
    if (kind === 'int') return /^\d+$/.test(t) ? [Number(t), null] : [t, 'Enter a whole number, for example 2.'];
    if (kind === 'num') return /^\d+(\.\d+)?$/.test(t) ? [Number(t), null] : [t, 'Enter a number, for example 25 or 12.5.'];
    if (kind === 'pos') return /^\d+(\.\d+)?$/.test(t) ? [Number(t), null] : [t, bad];  // 0 goes to the model, which refuses it in the field's words
    if (kind === 'snum') return /^-?\d+(\.\d+)?$/.test(t) ? [Number(t), null] : [t, 'Enter a number, for example -40 or 70.'];
    if (kind === 'csv') return [t.split(',').map((x) => x.trim()).filter(Boolean), null];
    if (kind === 'lines') return [t.split('\n').map((x) => x.trim()).filter(Boolean), null];
    return [t, null];
  }
  function control(f) {
    const [key, label, kind, help = '', , unit, opt = {}] = f, id = 'de-' + key, err = ED.errors[key];
    const raw = value(key), v = Array.isArray(raw) ? raw.join(kind === 'csv' ? ', ' : '\n') : raw;
    const changed = key in ED.draft, o = { invalid: !!err };
    const choices = (ED.reply.choices || {})[isRec(key) ? recPath(key).pop() : key] || [];
    let html;
    if (kind === 'fixed') html = input(id, v, { mono: true, readonly: true });
    else if (kind === 'bool') return ((h) => (changed ? App.changedField(h) : h))(`<div class="field"><label class="switch"><input type="checkbox" id="${id}" ${v ? 'checked' : ''}>${esc(label)}</label>${err ? `<span class="err" id="${id}-err">${icon('error')}<span>${esc(err)}</span></span>` : ''}</div>`);
    else if (kind === 'choice') html = select(id, [['', 'Not set'], ...choices.map((c) => [c, choiceName(key, c)]).map(([c, n]) => [c, (key === 'media' && MEDIA[c]) || n])], v == null ? '' : String(v), o);
    else if (kind === 'part') html = App.libraryPartField(id, { label, value: v == null ? '' : String(v), none: { text: 'None' }, missing: !!v && !(ED.reply.part_ids || []).includes(v), cls: 'input--mono',
      attrs: `aria-describedby="${[help ? `${id}-help` : '', err ? `${id}-err` : ''].filter(Boolean).join(' ')}"${err ? ' aria-invalid="true"' : ''}` });  // the button takes no describedby from field()
    else if (kind === 'feeds') html = select(id, [['0', 'None'], ['1', 'Single feed'], ['2', 'Dual feed (2 supplies)']], String(v || 0), o);
    else if (kind === 'prose') html = `<textarea class="input lib-textarea" id="${id}" rows="2" placeholder="${esc(opt.ph)}" ${err ? 'aria-invalid="true"' : ''}>${esc(v == null ? '' : v)}</textarea>`;
    else if (kind === 'area' || kind === 'lines' || kind === 'tags') html = `<textarea class="input input--mono lib-textarea" id="${id}" rows="3" ${err ? 'aria-invalid="true"' : ''}>${esc(v == null ? '' : v)}</textarea>`;
    else html = input(id, v == null ? '' : String(v), { ...o, mono: kind !== 'text' && kind !== 'csv', num: kind === 'int' || kind === 'num' || kind === 'snum' || kind === 'pos', placeholder: opt.ph });
    if (unit) html = `<div class="input-affix">${html}<span class="affix">${unit}</span></div>`;
    const out = field(esc(label), html, help, err ? esc(err) : '');
    return changed ? App.changedField(out) : out;
  }
  /* "Last changed 2026-11-03 by ali." under the note, from the part's changed_on and changed_by (ADR 0037). */
  const lastChanged = (d) => (d.changed_on || d.changed_by ? `<p class="muted small lib-note-tight">Last changed${d.changed_on ? ` ${esc(d.changed_on)}` : ''}${d.changed_by ? ` by ${esc(d.changed_by)}` : ''}.</p>` : '');
  function editor(id) {
    if (ED.key !== id) loadDevice(id);
    const crumbs = `<a href="#/library">Library</a>${icon('chevr')}<span class="mono">${esc(id)}</span>`;
    if (ED.state !== 'loaded') return `<div class="page">${pageHead(esc(id), 'Reading the device…', '', crumbs)}</div>`;
    if (!ED.reply) return `<div class="page">${pageHead('Device not found', esc(ED.error ? ED.error.message : ''), '<a class="btn btn--secondary" href="#/library">Back to the library</a>', crumbs)}</div>`;
    const d = ED.reply.device, t = TABS[S.tab.devEdit] ? S.tab.devEdit : 'identity';
    const noRecord = t === 'datasheet' && !ED.reply.record;
    sourceRule(); successorRule(); rangeRule();
    const fields = noRecord ? [] : TABS[t][1].filter(shown);
    const after = (f) => (f[0] === 'note' ? lastChanged(d) : f[0] === 'length_m' && oneCordEnd() ? '<p class="muted small span-3 lib-cord-note">A cord is suggested only when both are given.</p>' : '');
    const spans = (f) => (f[4] === 2 ? `<div class="span-2">${control(f)}${after(f)}</div>` : f[4] === 'row' ? `<div class="lib-row-start">${control(f)}</div>` : control(f) + after(f));
    const lists = Object.entries(LISTS).filter(([, l]) => l[1] === t).map(([key]) => listTable(key)).join('') + (t === 'alternatives' ? altTable(d) : '') + sourcesTable(t);
    const ledeText = { parts: 'Parts that come with each unit of this device. They appear as extra rows in the BOM.',
      datasheet: noRecord ? 'This part has no record in the library\'s device database, so there are no datasheet figures to edit.' : 'What the datasheet confirms. These figures are for reference; the BOM uses the Electrical and Ports values.' }[t];
    const lede = ledeText ? `<p class="muted small lib-note-mb">${ledeText}</p>` : '';
    const pend = ED.reply.pending_fields.length && ED.reply.saved ? `<div class="lib-mb-4">${banner('info', `<b>This device has pending changes</b> (${ED.reply.pending_fields.map(esc).join(', ')}). The fields show them; the library keeps the saved values until you apply.`)}</div>` : '';
    const inUse = usesText(d.part_id);
    const used = inUse ? `<div class="lib-mb-4">${banner('info', `<b>This device is in use.</b> ${inUse} Projects keep the library version they record, so an edit reaches a project only when it records the version you apply.`, `<button type="button" class="btn btn--secondary btn--sm" data-action="de-where" data-id="${esc(d.part_id)}">Show where</button>`)}</div>` : '';
    const notice = ED.refusal ? `<div class="lib-mb-4">${banner('bad', `<b>Not saved.</b> ${esc(ED.refusal)}`)}</div>` : '';
    const isNew = !ED.reply.saved;
    return `<div class="page">${pageHead(esc(d.part_id), esc([d.make, d.model, isNew ? 'new device, not applied yet' : ''].filter(Boolean).join(' · ')), `<button class="btn btn--danger" data-action="delete-device" data-id="${esc(d.part_id)}" data-new="${isNew ? 1 : ''}">${icon('trash')}Delete…</button>`, crumbs)}${notice}${used}${pend}
      ${tabs('devEdit', Object.entries(TABS).map(([k, [label]]) => [k, label]), t, 'Device sections')}
      <div role="tabpanel" aria-labelledby="tab-devEdit-${t}">${lede}${fields.length ? `<div class="form ${t === 'identity' ? 'form--2' : 'form--3'}">${fields.map(spans).join('')}</div>` : ''}${lists}</div>${saveBar()}</div>`;
  }
  /* ---------- Alternatives: the device first, then each part with the same alt_group (ADR 0017) ---------- */
  /* A delta chip: plain text with a sign, warning-tinted when higher, success-tinted when lower. */
  const chip = (v, unit) => (v == null || v === 0 ? '' : ` ${badge(v > 0 ? 'warn' : 'ok', `${v > 0 ? '+' : '−'}${Math.abs(Math.round(v * 10) / 10)} ${unit}`)}`);
  App.altChip = chip;
  const portText = (g) => (g ? `${g.count} x ${g.speed} ${g.media || ''} ${g.kind}`.replace(/\s+/g, ' ') : '—');
  function altTable(d) {
    const a = ED.alts;
    if (!a) return '<p class="muted">Reading the alternatives…</p>';
    const head = `<div class="row lib-spread-head"><h3>Comparison</h3>${a.group ? `<button class="btn btn--secondary btn--sm" data-action="add-alternative" data-id="${esc(d.part_id)}" data-group="${esc(a.group)}">${icon('plus')}Add alternative…</button>` : ''}</div>`;
    if (!a.group) return `${head}<p class="muted">Not in a group. Give it an alternative group, save, and add parts to the same group to compare them here.</p>`;
    const tier = (t) => (t ? t[0].toUpperCase() + t.slice(1) : '—');
    const num = (v, u) => (v == null ? '—' : `${v} ${u}`);
    return `${head}<div class="table-wrap"><table class="table"><thead><tr><th class="lib-w-64">Tier</th><th>Part</th><th>Make</th><th class="num">Power</th><th class="num">Inrush</th><th>Ports</th><th class="num">Height</th><th>Data</th><th><span class="sr-only">Use</span></th></tr></thead><tbody>
      ${a.rows.map((r) => `<tr${r.is_self ? ' class="is-self"' : ''}><td>${r.is_self ? '<b>This</b>' : esc(tier(r.tier))}</td><td>${r.is_self ? `<span class="mono">${esc(r.part_id)}</span>` : `<a class="mono" href="#/library/device/${encodeURIComponent(r.part_id)}">${esc(r.part_id)}</a>`}<span class="cell-sub">${esc(r.model || '')}</span></td><td>${esc(r.make || '')}</td>
        <td class="num nowrap">${num(r.unit_power_w, 'W')}${r.is_self ? '' : chip(r.power_delta_w, 'W')}</td><td class="num nowrap">${num(r.inrush_a, 'A')}${r.is_self ? '' : chip(r.inrush_delta_a, 'A')}</td>
        <td class="nowrap">${esc(portText(r.first_port_group))}</td><td class="num nowrap">${num(r.height_u, 'U')}${r.is_self ? '' : chip(r.height_delta_u, 'U')}</td><td>${r.data_quality ? verified(r.data_quality) : '<span class="muted">—</span>'}</td><td>${r.is_self ? '' : App.useButton(d.part_id, r.part_id)}</td></tr>`).join('')}
      </tbody></table><div class="table-foot"><span>${a.rows.length - 1} alternatives · group <span class="mono">${esc(a.group)}</span></span><span>Differences are against this device.</span></div></div>`;
  }
  /* Use this instead (docs/ui/editing.md, Alternatives): pick the open substation's equipment rows that use this
     device; Parts then holds the other part on them as an unsaved edit, so it is reviewed and saved there. */
  App.useButton = (from, to) => `<button class="btn btn--ghost btn--sm" data-action="use-instead" data-from="${esc(from)}" data-to="${esc(to)}" aria-label="Use ${esc(to)} instead of ${esc(from)}">Use…</button>`;
  ACTIONS['use-instead'] = (el) => {
    const from = el.dataset.from, to = el.dataset.to, title = `Use ${esc(to)} instead`;
    const cancel = '<button class="btn btn--secondary" data-action="close">Cancel</button>';
    if (!(S.backend === 'yes' && S.project && S.project.real && S.sub)) {
      dialog({ title, body: '<p>Open a substation first. The change is made on the equipment rows of the substation you have open.</p>', actions: cancel + '<button class="btn btn--primary" disabled>Use on these rows</button>' });
      return;
    }
    Bridge.call('library_part_users', from, S.project.file, S.sub).then((u) => {
      const rows = (u.uses || []).filter((x) => x.where === 'equipment');
      const body = u.uses === null ? `<p>${esc(u.substation)} cannot be read, so its rows are not known. Its problems are on Checks.</p>`
        : !rows.length ? `<p>No equipment row of ${esc(u.substation)} uses <span class="mono">${esc(from)}</span>.</p>`
        : `<p>Equipment rows of ${esc(u.substation)} that use <span class="mono">${esc(from)}</span>:</p>
          <div class="stack lib-my-3">${rows.map((x) => `<label class="check"><input type="checkbox" data-use-row="${x.index}" checked><span class="mono">${esc(x.name)}</span></label>`).join('')}</div>
          <p class="small muted">Only the part changes. The layout, MCB sizes and BOM are worked out again, and pins stay put. The change waits on Parts for you to review and save.</p>`;
      dialog({ title, body, actions: cancel + `<button class="btn btn--primary" data-action="use-instead-do" data-to="${esc(to)}" ${rows.length ? '' : 'disabled'}>Use on these rows</button>` });
    }).catch((err) => toast(err.message, 'error'));
  };
  ACTIONS['use-instead-do'] = (el) => {
    const picked = $$('[data-use-row]').filter((x) => x.checked).map((x) => Number(x.dataset.useRow));
    if (!picked.length) { toast('Tick at least one row.', 'error'); return; }
    closeDialog(); App.holdParts(picked, el.dataset.to);
    toast(`${picked.length === 1 ? 'One row changes' : `${picked.length} rows change`} to ${el.dataset.to}. Review and save it on Parts.`, 'info');
  };
  ACTIONS['add-alternative'] = (el) => { addDevice(el.dataset.id); $('#ad-from').dispatchEvent(new Event('change', { bubbles: true })); $('#ad-group').value = el.dataset.group; $('#ad-title-note').textContent = `It joins the group ${el.dataset.group}.`; };

  /* ---------- In use (editing.md "Device editor", plan N19): the Library's Where used scan of the projects Home lists ----------
     App.partUsage() starts the scan once per visit to the Library and keeps it, so a redraw or a key never reads the projects again. */
  function usedIn(id) {
    const u = App.partUsage().data, m = (s) => `<span class="mono">${esc(s)}</span>`;
    const and = (xs) => (xs.length > 1 ? `${xs.slice(0, -1).join(', ')} and ${xs[xs.length - 1]}` : xs.join(''));
    const subs = u.projects.flatMap((p) => p.substations.filter((s) => s.uses && s.uses[id]).map((s) => ({ p, s, places: s.uses[id] })));
    const badP = u.projects.filter((p) => p.problem).length, badS = u.projects.reduce((n, p) => n + p.substations.filter((s) => s.problem).length, 0);
    const bad = [badP ? plural(badP, 'project') : '', badS ? plural(badS, 'substation') : ''].filter(Boolean), lib = ED.reply.brought_by || [];
    return {
      subs,
      count: subs.length ? `Used in <b>${plural(subs.length, 'substation')}</b> of ${plural(new Set(subs.map((x) => x.p.file)).size, 'project')}.` : 'No project uses this part directly.',
      library: lib.length ? `In the library it comes with ${and(lib.map(m))}.` : '',
      unread: bad.length ? `${and(bad)} could not be read, so ${badP + badS === 1 ? 'it is' : 'they are'} not counted.` : '',
    };
  }
  /* The banner's words; none while the scan reads, when it failed, and for a part nothing uses or brings. */
  function usesText(id) {
    if (App.partUsage().state !== 'loaded') return '';
    const u = usedIn(id);
    return u.subs.length || u.library ? [u.count, u.library, u.unread].filter(Boolean).join(' ') : '';
  }
  /* The delete warning names each substation that uses the part, with its places in the words of Where used. */
  function deleteUses(id) {
    const U = App.partUsage(), after = 'A project that uses it reports an error once it records the new version, until another part is picked.';
    if (U.state === 'failed') return `<p class="muted small">Where it is used is not known: the projects could not be read. ${esc(U.failed)} ${after}</p>`;
    if (U.state !== 'loaded') return '<p class="muted small" role="status" aria-busy="true">Reading where it is used…</p>';
    const u = usedIn(id);
    if (!u.subs.length && !u.library) return `<p class="muted small">No project on this PC uses this part.${u.unread ? ` ${u.unread}` : ''} ${after}</p>`;
    const list = u.subs.length ? `<ul class="lib-used-uses">${u.subs.map((x) => `<li><b>${esc(x.p.name)}</b> · ${esc(x.s.name)}: ${x.places.map((y) => esc(y.text)).join('; ')}</li>`).join('')}</ul>` : '';
    return banner('bad', `<b>It is still used.</b> ${u.count}${list}<p>${[u.library, u.unread].filter(Boolean).map((t) => `${t} `).join('')}After you apply this change, a project that records the new version reports an error until another part is picked.</p>`);
  }
  ACTIONS['de-where'] = (el) => App.showWhereUsed(el.dataset.id);
  /* ---------- Sources (ADR 0037): one row per sized figure the device sets ---------- */
  const isSet = (v) => v != null && !(Array.isArray(v) && !v.length);
  const sourceOf = (sources, f) => (sources || {})[f] || null;
  function sourcesTable(t) {
    const rows = SOURCED.filter(([f, , , tab]) => tab === t && (isSet(value(f)) || sourceOf(value('sources'), f)));
    if (!rows.length) return '';
    const sources = value('sources') || {}, kinds = (ED.reply.choices || {}).source_kind || [];
    const err = ED.errors.sources || ED.errors.source_rule, changed = 'sources' in ED.draft;
    const shown = (f, unit) => { const v = value(f); return Array.isArray(v) ? plural(v.length, 'group') : isSet(v) ? `${v} ${unit}`.trim() : '—'; };
    const body = rows.map(([f, label, unit]) => {
      const src = sourceOf(sources, f) || {}, need = (ED.missing || []).includes(f);
      const kind = select(`src-${f}-kind`, [['', 'Not given'], ...kinds.map((k) => [k, choiceName('source_kind', k)])], src.kind || '', { cls: 'ctl', invalid: need }).replace('<select', `<select aria-label="Source of ${esc(label.toLowerCase())}"`);
      const ref = input(`src-${f}-ref`, src.ref || '', { placeholder: src.kind === 'assumed' ? 'Why: e.g. no datasheet figure' : 'Document, page or link' }).replace('class="input', 'class="ctl input').replace('<input', `<input aria-label="Reference for ${esc(label.toLowerCase())}"`);
      const date = input(`src-${f}-date`, src.date || '', { mono: true, placeholder: 'YYYY-MM-DD' }).replace('class="input', 'class="ctl input').replace('<input', `<input aria-label="Date of the source for ${esc(label.toLowerCase())}"`);
      return `<tr><td>${esc(label)}<span class="cell-sub">${esc(shown(f, unit))}</span></td><td>${kind}</td><td>${ref}</td><td class="lib-w-130">${date}</td></tr>`;
    }).join('');
    return `<section class="section${changed ? ' changed' : ''} lib-pt-3"><h3>Sources${changed ? ` ${badge('warn', 'Changed')}` : ''}</h3>
      <p class="muted small lib-note-tight">Where each figure comes from. A changed figure needs its source; <i>Assumed</i> is a source, with the reason.</p>
      <div class="table-wrap lib-wrap-920"><table class="table"><thead><tr><th class="lib-w-190">Figure</th><th class="lib-w-150">Source</th><th>Reference</th><th class="lib-w-130">Date</th></tr></thead><tbody>${body}</tbody></table></div>
      ${err ? `<span class="err" id="de-sources-err">${icon('error')}<span>${esc(err)}</span></span>` : ''}</section>`;
  }
  /* A sized figure changed in the form while its source stayed as saved: Save waits for the source (ADR 0037 item 4). */
  function sourceRule() {
    const saved = current('sources'), now = value('sources');
    ED.missing = SOURCED.map(([f]) => f).filter((f) => f in ED.draft && isSet(ED.draft[f]) && same(sourceOf(now, f), sourceOf(saved, f)));
    if (ED.missing.length) ED.errors.source_rule = `${ED.missing.map(sourcedLabel).join(', ')} changed: give where the new value comes from under Sources.`;
    else delete ED.errors.source_rule;
  }
  /* State and successor are checked together here, since the model checks one field against the saved other. */
  function successorRule() {
    const v = value('successor');
    const msg = !v ? '' : value('state') !== 'obsolete' ? 'Only an obsolete part names a successor. Set State to Obsolete, or clear this.'
      : v === ED.key ? 'A part cannot be its own successor.' : !(ED.reply.part_ids || []).includes(v) ? `There is no part ${v} in the library.` : '';
    if (msg) ED.errors.successor = msg; else delete ED.errors.successor;
  }
  function setSource(f, col, raw) {
    const sources = JSON.parse(JSON.stringify(value('sources') || {})), src = sources[f] || {}, t = String(raw).trim();
    if (col === 'kind' && !t) delete sources[f];
    else { if (t) src[col] = t; else delete src[col]; if (col !== 'kind' && !src.kind) src.kind = 'datasheet'; sources[f] = { kind: src.kind, ref: src.ref || '', ...(src.date ? { date: src.date } : {}) }; }
    if (same(sources, current('sources') || {})) { delete ED.draft.sources; delete ED.errors.sources; redrawSoon(); return; }
    ED.draft.sources = sources; delete ED.errors.sources; redrawSoon();
    const id = ED.key;
    Bridge.call('check_library_field', id, 'sources', sources).then((msg) => {
      if (ED.key !== id || ED.draft.sources !== sources) return;
      if (msg) ED.errors.sources = msg; else delete ED.errors.sources;
      App.render();
    }).catch(() => {});
  }
  function listTable(key) {
    const [title, , cols] = LISTS[key], rows = value(key) || [], err = ED.errors[key], changed = key in ED.draft;
    const choices = ED.reply.choices || {};
    const cell = (i, [col, label, kind]) => {
      const id = `dl-${key}-${i}-${col}`, v = rows[i][col];
      const ctl = kind === 'choice' ? select(id, [...(col === 'media' ? [['', '—']] : []), ...(choices[col] || []).map((c) => [c, choiceName(col, c)])], v == null ? '' : String(v), { cls: 'ctl' })
        : kind === 'part' ? App.libraryPartField(id, { label: `${label}, row ${i + 1}`, value: v || '', missing: !!v && !(ED.reply.part_ids || []).includes(v), cls: 'ctl' })
        : input(id, v == null ? '' : String(v), { mono: kind !== 'text', num: kind === 'int' || kind === 'qty' }).replace('class="input', 'class="ctl input').replace('<input', `<input aria-label="${esc(label)}, row ${i + 1}"`);
      return `<td>${ctl}</td>`;
    };
    const body = rows.length ? rows.map((r, i) => `<tr>${cols.map((c) => cell(i, c)).join('')}<td><button class="btn btn--ghost btn--icon btn--sm btn--del" data-action="dl-remove" data-key="${key}" data-i="${i}" aria-label="Remove ${esc(title.toLowerCase())} row ${i + 1}">${icon('trash')}</button></td></tr>`).join('')
      : `<tr class="empty-row"><td colspan="${cols.length + 1}" class="muted">None. Add one if each unit brings it.</td></tr>`;
    return `<section class="section${changed ? ' changed' : ''} lib-pt-3"><div class="row lib-spread-760"><h3>${esc(title)}${changed ? ` ${badge('warn', 'Changed')}` : ''}</h3><button class="btn btn--ghost btn--sm" data-action="dl-add" data-key="${key}">${icon('plus')}Add</button></div>
      <div class="table-wrap lib-wrap-760"><table class="table"><thead><tr>${cols.map(([, label, kind]) => `<th${kind === 'choice' ? ' class="lib-minw-130"' : ''}>${esc(label)}</th>`).join('')}<th class="lib-w-40"><span class="sr-only">Actions</span></th></tr></thead><tbody>${body}</tbody></table></div>
      ${err ? `<span class="err" id="dl-${key}-err">${icon('error')}<span>${esc(err)}</span></span>` : ''}</section>`;
  }
  /* A list edit replaces the whole list; the model checks it, and setting it back to the saved list drops the change.
     A new row keeps '' in the cells still to fill; it is left out of the check until it is filled or Save is pressed (editing.md "Validation"). */
  const unfinished = (r) => Object.values(r).some((v) => v === '');
  function setList(key, rows) {
    const saved = ED.reply.device[key] || [];
    if (JSON.stringify(rows) === JSON.stringify(saved)) { delete ED.draft[key]; delete ED.errors[key]; redrawSoon(); return; }
    ED.draft[key] = rows; delete ED.errors[key]; redrawSoon();
    const id = ED.key;
    Bridge.call('check_library_field', id, key, rows.filter((r) => !unfinished(r))).then((msg) => {
      if (ED.key !== id || ED.draft[key] !== rows) return;
      if (msg) ED.errors[key] = msg; else delete ED.errors[key];
      App.render();
    }).catch(() => {});
  }
  const listCopy = (key) => (value(key) || []).map((r) => ({ ...r }));
  ACTIONS['dl-add'] = (el) => { const key = el.dataset.key, rows = listCopy(key); rows.push({ ...LISTS[key][3] }); setList(key, rows); };
  ACTIONS['dl-remove'] = (el) => { const key = el.dataset.key, rows = listCopy(key); rows.splice(+el.dataset.i, 1); setList(key, rows); };
  const cellValue = (kind, raw) => { const t = String(raw).trim(); if (kind === 'int' || kind === 'qty') return /^\d+$/.test(t) ? Number(t) : t || null; return t || null; };

  function saveBar() {
    if (!dirty() && !ED.saving) return '';
    const bad = invalid();
    return `<div class="savebar${bad ? ' savebar--bad' : ''}" role="region" aria-label="Unsaved changes">
      <span class="savebar-msg">${ED.saving ? '<span class="spinner"></span><b>Saving…</b>' : bad ? App.fixLine('de-first-bad', bad) : `<span class="dot dot--warn" aria-hidden="true"></span><b>${plural(changes(), 'unsaved change')}</b> · added to pending changes`}</span>
      <span class="sp"></span><button class="btn btn--secondary" data-action="de-discard" ${ED.saving ? 'disabled' : ''}>Discard</button>
      <button class="btn btn--primary" data-action="de-save" ${ED.saving || bad ? 'disabled' : ''}>${icon('save')}Save device <kbd class="kbd">Ctrl+S</kbd></button></div>`;
  }
  ACTIONS['de-first-bad'] = () => {
    const k = Object.keys(ED.errors)[0];
    if (k === 'source_rule' || k === 'sources') {
      const f = (ED.missing && ED.missing[0]) || SOURCED[0][0], tab = SOURCED.find((x) => x[0] === f)[3];
      if (S.tab.devEdit !== tab) { S.tab.devEdit = tab; App.render(); }
      const el = document.getElementById(`src-${f}-kind`); if (el) el.focus(); return;
    }
    const el = k && document.getElementById('de-' + k); if (el) el.focus(); else if (k) { S.tab.devEdit = Object.keys(TABS).find((t) => TABS[t][1].some((f) => f[0] === k)); App.render(); }
  };

  /* A field is checked by the model as it is left; the draft holds only what differs from the saved device. */
  document.addEventListener('change', (e) => {
    const sc = /^src-(\w+)-(kind|ref|date)$/.exec(e.target.id || '');
    if (sc && ED.reply) { setSource(sc[1], sc[2], e.target.value); return; }
    const c = /^dl-(\w+?)-(\d+)-(\w+)$/.exec(e.target.id || '');
    if (c && ED.reply && LISTS[c[1]]) {
      const [, key, i, col] = c, rows = listCopy(key), kind = LISTS[key][2].find((x) => x[0] === col)[2];
      const v = cellValue(kind, e.target.value);
      rows[+i][col] = v;
      setList(key, rows); return;
    }
    const m = /^de-(\w+)$/.exec(e.target.id || '');
    if (!m || !ED.reply || App.route().b !== 'device') return;
    const key = m[1], kind = kindOf(key);
    if (!kind || kind === 'fixed') return;
    const [v, local] = parse(kind, kind === 'bool' ? e.target.checked : e.target.value, (fieldOf(key)[6] || {}).bad);
    ED.left = key;
    if (isEnd(key)) { setEnd(key, v, local); return; }
    const was = current(key);
    if (same(v, was) || (Array.isArray(v) && !v.length && was == null)) { delete ED.draft[key]; delete ED.errors[key]; redrawSoon(); return; }
    ED.draft[key] = v;
    if (local) { ED.errors[key] = local; redrawSoon(); return; }
    if (key === 'state' || key === 'successor') { redrawSoon(); return; }  // successorRule checks the pair
    delete ED.errors[key];
    redrawSoon();
    const id = ED.key;
    (isRec(key) ? Bridge.call('check_library_record', id, recPath(key).join('.'), v) : Bridge.call('check_library_field', id, key, v)).then((msg) => {
      if (ED.key !== id || ED.draft[key] !== v) return;
      if (msg) ED.errors[key] = msg; else delete ED.errors[key];
      App.render();
    }).catch(() => {});
  });
  /* One end of a range: the model checks both ends as one value; its message shows under the end just left.
     An end still holding a typed mistake keeps its own message and waits. */
  function setEnd(key, v, local) {
    const top = endOf(key)[0], other = top + (endOf(key)[1] === 'min' ? '__max' : '__min');
    if (same(v, current(key))) delete ED.draft[key]; else ED.draft[key] = v;
    delete ED.errors[key];
    redrawSoon();
    if (local) { ED.errors[key] = local; return; }
    if (typeof value(other) === 'string') return;
    delete ED.errors[other];
    const r = range(top);
    if (r && (r.min == null || r.max == null)) { ED.errors[r.min == null ? top + '__min' : top + '__max'] = 'Give both ends of the range, or leave both empty.'; return; }
    if (!(key in ED.draft) && !(other in ED.draft)) return;
    const id = ED.key;
    Bridge.call('check_library_field', id, top, r).then((msg) => {
      if (ED.key !== id || !same(range(top), r)) return;
      if (msg) ED.errors[key] = msg; else delete ED.errors[key];
      App.render();
    }).catch(() => {});
  }
  ACTIONS['de-discard'] = () => { ED.draft = {}; ED.errors = {}; ED.refusal = ''; App.render(); toast('Changes discarded', 'undo'); };
  function checkUnfinished() {  // on Save: the rows still being filled in are checked too, and marked if the model refuses them
    const id = ED.key, keys = Object.keys(ED.draft).filter((k) => LISTS[k] && ED.draft[k].some(unfinished));
    return Promise.all(keys.map((k) => Bridge.call('check_library_field', id, k, ED.draft[k]).then((msg) => {
      if (msg) ED.errors[k] = msg;
    }))).then(() => !invalid());
  }
  function save() {  // resolves true once the edits are in the pending set
    if (ED.saving || !dirty() || invalid()) return Promise.resolve(false);
    return checkUnfinished().then((ok) => (ok ? write() : (App.render(), false)));
  }
  function write() {
    const id = ED.key;
    const draft = Object.entries(ED.draft), rec = draft.filter(([k]) => isRec(k));
    const ranges = [...new Set(draft.filter(([k]) => isEnd(k)).map(([k]) => endOf(k)[0]))].map((t) => [t, range(t)]);
    const edits = [...draft.filter(([k]) => !isRec(k) && !isEnd(k)), ...ranges].map(([k, v]) => (v == null ? { op: 'remove', path: ['devices', id, k] } : { op: 'set', path: ['devices', id, k], value: v }));
    const fields = Object.fromEntries(rec.map(([k, v]) => [recPath(k).join('.'), Array.isArray(v) && !v.length ? null : v]));
    ED.saving = true; ED.refusal = ''; App.render();
    /* Device fields first, then the record's; a refused record keeps its fields in the form. */
    return (edits.length ? Bridge.call('add_library_edits', edits) : Promise.resolve(null)).then((p) => {
      if (p) { PEND.page = p; PEND.state = 'loaded'; draft.filter(([k]) => !isRec(k)).forEach(([k]) => delete ED.draft[k]); }
      return rec.length ? Bridge.call('set_library_record_fields', id, fields) : p;
    }).then((p) => {
      PEND.page = p; PEND.state = 'loaded'; ED.key = ''; toast(`${id} saved to pending changes`, 'check'); return true;
    }).catch((e) => { ED.refusal = /[.!?]$/.test(e.message) ? e.message : e.message + '.'; return false; })
      .then((ok) => { ED.saving = false; App.render(); return ok; });
  }
  ACTIONS['de-save'] = () => { save().then((ok) => { if (ok) go('#/library'); }); };
  document.addEventListener('keydown', (e) => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's' && onLibrary() && App.route().b === 'device') {
      e.preventDefault();
      if (document.activeElement) document.activeElement.blur();  /* commits the field being typed in */
      ACTIONS['de-save']();
    }
  });

  /* ---------- Add device and Delete: records, so they go to the pending set at once ---------- */
  /* Start from names a copy as the select did: "A copy of <part id> (<make> <model>)" */
  const copyOf = (v) => { const d = v && App.libraryDevices().find((x) => x.id === v); return v ? `A copy of ${v}${d && d.model ? ` (${[d.make, d.model].filter(Boolean).join(' ')})` : ''}` : ''; };
  function addDevice(from) {
    const devs = App.libraryDevices(), cats = (PEND.page && PEND.page.choices.category) || [...new Set(devs.map((d) => d.cat))];
    dialog({ title: 'Add a device', body: `<div class="stack">
      ${field('Start from', App.libraryPartField('ad-from', { label: 'Start from', value: from, none: { text: 'A blank device' } }, copyOf), 'A copy keeps the electrical data, ports and parts, so you only change what differs.')}
      <div class="form form--2">${field('Part ID', input('ad-id', '', { mono: true, placeholder: 'e.g. SEL-2730M-EXT-B' }), 'Unique in the library. Fixed once created: projects refer to it.')}${field('Category', select('ad-cat', cats.map((c) => [c, catName(c)]), cats[0]))}
      ${field('Make', input('ad-make', ''))}${field('Model', input('ad-model', ''))}</div><input type="hidden" id="ad-group" value=""><p class="muted small" id="ad-title-note"></p><div id="ad-err"></div></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="add-device-do">Create and edit</button>' });
  }
  ACTIONS['add-device'] = () => addDevice('');
  document.addEventListener('change', (e) => {  /* a copy starts with the source's category */
    if (e.target.id !== 'ad-from' || !e.target.value) return;
    const d = App.libraryDevices().find((x) => x.id === e.target.value);
    if (d && $('#ad-cat')) $('#ad-cat').value = d.cat;
  });
  ACTIONS['add-device-do'] = () => {
    const id = $('#ad-id').value.trim();
    if (!id) { $('#ad-id').setAttribute('aria-invalid', 'true'); $('#ad-id').focus(); return; }
    Bridge.call('add_library_device', id, $('#ad-cat').value, $('#ad-make').value.trim(), $('#ad-model').value.trim(), $('#ad-from').value || null, $('#ad-group').value || null).then((p) => {
      PEND.page = p; PEND.state = 'loaded'; closeDialog(); S.tab.devEdit = 'identity'; ED.key = '';
      toast(`${id} added to pending changes as a draft. It joins the library when you apply them.`, 'plus'); go('#/library/device/' + encodeURIComponent(id));
    }).catch((e) => { $('#ad-err').innerHTML = banner('bad', esc(e.message)); });
  };
  ACTIONS['delete-device'] = (el) => {
    const id = el.dataset.id, isNew = !!el.dataset.new;
    const body = isNew ? `<p>${esc(id)} was added in the pending changes. It is not in the library yet, so it goes at once, with its edits.</p>`
      : `<p>The device is removed from the library when you apply the pending changes. You can still discard it before then.</p><div id="dd-used">${deleteUses(id)}</div>`;
    dialog({ title: `Delete ${esc(id)}?`, body: `<div class="stack">${body}<div id="dd-err"></div></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--danger" data-action="delete-device-do" data-id="${esc(id)}" data-new="${isNew ? 1 : ''}">${icon('trash')}Delete device</button>` });
    const U = App.partUsage();  // still reading: the warning follows when the scan is done
    if (!isNew && U.state === 'loading') U.ready.then(() => { const box = $('#dd-used'); if (box) box.innerHTML = deleteUses(id); });
  };
  ACTIONS['delete-device-do'] = (el) => {
    const id = el.dataset.id;
    Bridge.call('add_library_edits', [{ op: 'remove', path: ['devices', id] }]).then((p) => {
      PEND.page = p; PEND.state = 'loaded'; closeDialog(); ED.draft = {}; ED.errors = {}; ED.key = ''; go('#/library');
      toast(el.dataset.new ? `${id} dropped from the pending changes` : `${id} will be removed when you apply the changes`, 'trash');
    }).catch((e) => { $('#dd-err').innerHTML = banner('bad', esc(e.message)); });
  };

  /* Leaving the editor with unsaved changes asks first. */
  let here = location.hash;
  window.addEventListener('hashchange', () => {
    const was = here; here = location.hash;
    if (!was.startsWith('#/library/device/') || location.hash === was || !dirty() || ED.saving) return;
    const to = location.hash;
    history.replaceState(null, '', was); here = was; App.render();
    const bad = invalid(), why = bad ? `${plural(bad, 'field')} ${bad === 1 ? 'needs' : 'need'} fixing before you can save.` : '';
    dialog({ title: 'Save the device first?', body: `<p>You have ${plural(changes(), 'unsaved change')} on this device.</p>${bad ? `<p class="small lib-why" id="de-leave-why">${icon('error')}${esc(why)}</p>` : ''}`,
      actions: `<button class="btn btn--secondary" data-action="close">Keep editing</button><button class="btn btn--secondary" data-action="de-leave-discard" data-to="${esc(to)}">Discard changes</button><button class="btn btn--primary" data-action="de-leave-save" data-to="${esc(to)}" ${bad ? `disabled aria-describedby="de-leave-why" title="${esc(why)}"` : ''}>${icon('save')}Save and leave</button>` });
  });
  ACTIONS['de-leave-discard'] = (el) => { closeDialog(); ED.draft = {}; ED.errors = {}; go(el.dataset.to); };
  ACTIONS['de-leave-save'] = (el) => { const to = el.dataset.to; closeDialog(); save().then((ok) => { if (ok) go(to); }); };
})();
