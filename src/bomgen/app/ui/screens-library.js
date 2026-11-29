/* Screens: Library (browse, detail) and import / installed versions, on bomgen.app.api (plan M10b). */
(function () {
  const { esc, S, ACTIONS, SCREENS, badge, banner, tabs, field, input, select, pageHead, dialog, closeDialog, toast, go, verified, $ } = App;
  /* "SEL SEL-2730M" reads as a stutter: when the model starts with the make, the model alone says both. */
  const makeModel = (d) => (d.model && d.make && d.model.toLowerCase().startsWith(d.make.toLowerCase()) ? esc(d.model) : `${esc(d.make)} <span class="muted">${esc(d.model)}</span>`);
  const ACRONYMS = { io: 'IO', gps: 'GPS', rtac: 'RTAC', sfp: 'SFP' };
  const catName = (c) => c.split('_').map((w) => ACRONYMS[w] || w).join(' ').replace(/^./, (m) => m.toUpperCase());
  /* ---------- the Devices table's rows (plan M84) ---------- */
  /* A part is named by its make and model, never by its library id (Q82); without both, its description leads. */
  const partName = (d) => (d.make && d.model ? makeModel(d) : `${esc(d.desc)}${d.make || d.model ? ` <span class="muted">${esc(d.make || d.model)}</span>` : ''}`);
  /* What the part is for, beside its name: a switch by its level ("EXT switch"), any other part by its category. */
  const role = (d) => (d.cat === 'network_switch' && d.level ? `${d.level} switch` : catName(d.cat));
  const TIER = { low: 'Low tier', mid: 'Mid tier', high: 'High tier' };
  /* Under its original an alternative says its tier; on a row of its own it also says what it is for. */
  const rowSub = (r) => (r.depth ? TIER[r.d.tier] : [role(r.d), TIER[r.d.tier]].filter(Boolean).join(' · '));
  /* The detail pane's function tags (plan M81), read-only; a part without tags has no row. */
  const tagRow = (d) => (d.tags.length ? `<dt>Function tags</dt><dd class="row lib-gap-4px">${d.tags.map((t) => badge('plain', t)).join('')}</dd>` : '');
  /* Originals, each with its alternatives (`of`, from the API) folded under it and opened when in
     `toggled`. An original shows when it or one of its alternatives matches; one shown only for its
     alternatives (`hit` false) is open on those, by make and then tier. `flat` lists every matching part as a row.
     `cmp` sorts the originals (every part when `flat`); alternatives keep their order under their original (plan N2). */
  function libraryRows(all, match, { flat = false, toggled = [], cmp = null } = {}) {
    if (flat) { const list = all.filter(match); if (cmp) list.sort(cmp); return list.map((d) => ({ d, depth: 0, kids: 0, open: false, hit: true })); }
    const kids = {}, rank = Object.keys(TIER);
    all.forEach((d) => { if (d.of) (kids[d.of] = kids[d.of] || []).push(d); });
    Object.values(kids).forEach((k) => k.sort((a, b) => a.make.localeCompare(b.make) || rank.indexOf(a.tier) - rank.indexOf(b.tier)));
    const originals = all.filter((d) => !d.of);
    if (cmp) originals.sort(cmp);
    return originals.flatMap((d) => {
      const own = kids[d.id] || [], hit = match(d), shown = hit ? own : own.filter(match);
      if (!hit && !shown.length) return [];
      const open = !hit || toggled.includes(d.id);
      return [{ d, depth: 0, kids: shown.length, open, hit }, ...(open ? shown.map((k) => ({ d: k, depth: 1, kids: 0, open: false, hit: match(k) })) : [])];
    });
  }
  const noFigures = () => ({ level: [], supply: [], feed: false, cold: false, rack: false, speed: [], medium: [], ports: '' });
  /* The list's state (plan N2): kept while the person is on other screens, never written to disk. */
  const F = { q: '', cat: '', ver: '', alt: false, assumed: false, flat: false, open: [], f: noFigures(), sort: { key: '', dir: '' }, panel: false, detail: false, back: false, say: '' };

  /* ---------- Part search: one behaviour for the Library and the part picker (components.md "Part search", plan N2) ----------
     Every word of the query must appear somewhere in the part's make, model, ordering code, part id, description, role,
     category or tags, or in its port count as the tag writes it ("28-port"). Case, spaces, dashes, dots and every other mark
     are ignored on both sides. A part is an object with those keys (`part_id`, `make`, `model`, `ordering_code`,
     `description`, `role`, `category`, `tags`, `port_total`); any may be missing. */
  const norm = (s) => String(s == null ? '' : s).toLowerCase().replace(/[^\p{L}\p{N}]+/gu, '');
  const searchWords = (q) => String(q || '').split(/\s+/).map(norm).filter(Boolean);
  const HAY = new WeakMap();
  const hay = (p) => {
    if (!HAY.has(p)) HAY.set(p, [p.make, p.model, p.ordering_code, p.part_id, p.description, p.role, p.category && catName(p.category), p.port_total ? `${p.port_total}-port` : '', ...(p.tags || [])].map(norm).join('|'));
    return HAY.get(p);
  };
  const found = (ws, p) => ws.every((w) => hay(p).includes(w));
  /* Why a part was found when the row shows none of the text a word matched: its ordering code, its part id or its description. */
  const foundBy = (ws, p, shown) => {
    const seen = shown.map(norm).join('|'), miss = ws.filter((w) => !seen.includes(w)), hit = (v) => !!v && miss.some((w) => norm(v).includes(w));
    if (!miss.length) return null;
    if (hit(p.ordering_code)) return { kind: 'code', text: p.ordering_code };
    if (hit(p.part_id)) return { kind: 'id', text: p.part_id };
    if (hit(p.description)) return { kind: 'description', text: p.description };
    return null;
  };
  App.partFind = (query, part) => found(searchWords(query), part);
  App.partFoundBy = (query, part, shown) => foundBy(searchWords(query), part, shown);

  /* ---------- the filters (screens.md "The filters, by group"): each reads the part's own fields, never its tags,
     so a part added in the app is filtered as a shipped one is. Across groups they narrow; inside a group they add. ---------- */
  const MINUS = '−';
  const supplyOf = (d) => (d.supply_type && d.voltage_v ? `${d.voltage_v} V ${d.supply_type === 'VDC' ? 'DC' : 'AC'}` : null);
  const mediumOf = (g) => (g.kind === 'sfp_slot' ? 'SFP' : g.media);
  const portsAtLeast = (s) => (/^[1-9]\d*$/.test(s) ? Number(s) : 0);
  const figuresPass = (d, f) => {
    if (f.level.length && !f.level.includes(d.level)) return false;
    if (f.supply.length && !f.supply.includes(supplyOf(d))) return false;
    if (f.feed && d.power_supplies !== 2) return false;
    if (f.cold && !(d.operating_temp_c && d.operating_temp_c.min <= -40)) return false;
    if (f.rack && !(d.height_u >= 1)) return false;
    /* a speed and a medium together mean one port group that has both */
    if ((f.speed.length || f.medium.length) && !d.ports.some((g) => (!f.speed.length || f.speed.includes(g.speed)) && (!f.medium.length || f.medium.includes(mediumOf(g))))) return false;
    const n = portsAtLeast(f.ports);
    return !n || d.port_total >= n;
  };
  const recordPass = (d) => (!F.ver || F.ver === d.verified) && (!F.alt || d.alt) && (!F.assumed || d.assumed.length);
  const present = (all, order, has) => order.filter((v) => all.some((d) => has(d, v)));
  const dcFirst = (a, b) => (a.endsWith('DC') === b.endsWith('DC') ? parseFloat(a) - parseFloat(b) : a.endsWith('DC') ? -1 : 1);
  const GROUPS = [
    { id: 'level', label: 'Level', pre: 'Level', values: (all) => present(all, ['L1', 'L2', 'EXT', 'L3'], (d, v) => d.level === v) },
    { id: 'supply', label: 'Supply', pre: 'Supply', values: (all) => [...new Set(all.map(supplyOf).filter(Boolean))].sort(dcFirst) },
    { id: 'feed', flag: 'Dual feed' }, { id: 'cold', flag: `Rated to ${MINUS}40 °C` }, { id: 'rack', flag: 'Rack-mount' },
    { id: 'speed', label: 'Port speed', pre: 'Speed', values: (all) => present(all, ['10M', '100M', '1G', '2.5G', '5G', '10G', '25G'], (d, v) => d.ports.some((g) => g.speed === v)) },
    { id: 'medium', label: 'Port medium', pre: 'Medium', values: (all) => present(all, ['RJ45', 'MM', 'SM', 'SFP'], (d, v) => d.ports.some((g) => mediumOf(g) === v)) }
  ];
  const filterGroup = (id) => GROUPS.find((g) => g.id === id);
  const isOn = (g, v) => (g.flag ? F.f[g.id] : F.f[g.id].includes(v));
  /* the filters with this chip the only one on in its group */
  const withOne = (g, v) => ({ ...F.f, [g.id]: g.flag ? true : [v] });
  const cap = (s) => s[0].toUpperCase() + s.slice(1);
  const activeFilters = () => [
    ...(F.cat ? [{ g: 'cat', v: '', label: `Category: ${catName(F.cat)}` }] : []),
    ...GROUPS.flatMap((g) => (g.flag ? (F.f[g.id] ? [{ g: g.id, v: '', label: g.flag }] : []) : F.f[g.id].map((v) => ({ g: g.id, v, label: `${g.pre}: ${v}` })))),
    ...(portsAtLeast(F.f.ports) ? [{ g: 'ports', v: '', label: `At least ${portsAtLeast(F.f.ports)} ports` }] : []),
    ...(F.ver ? [{ g: 'ver', v: '', label: `Data: ${cap(F.ver)}` }] : []),
    ...(F.alt ? [{ g: 'alt', v: '', label: 'Has alternatives' }] : []),
    ...(F.assumed ? [{ g: 'assumed', v: '', label: 'Assumed values' }] : [])
  ];
  const FIGURE_FILTERS = ['level', 'supply', 'feed', 'cold', 'rack', 'speed', 'medium', 'ports'];
  const clearFilters = () => { F.f = noFigures(); F.cat = ''; F.ver = ''; F.alt = false; F.assumed = false; };

  /* ---------- sorting (components.md "Sortable column heading"): a column sorts by its first line; a part that states
     nothing for it comes last in both directions, and ties keep the library's order ---------- */
  const RANK = { unverified: 0, partial: 1, confirmed: 2 };
  /* the name as the row shows it (partName), as text */
  const nameText = (d) => (d.make && d.model ? (d.model.toLowerCase().startsWith(d.make.toLowerCase()) ? d.model : `${d.make} ${d.model}`) : [d.desc, d.make || d.model].filter(Boolean).join(' '));
  const byNumber = (a, b) => a - b;
  const SORTS = {
    device: { label: 'Device', say: ['A to Z', 'Z to A'], val: nameText, cmp: (a, b) => a.localeCompare(b, 'en', { numeric: true, sensitivity: 'base' }) },
    ports: { label: 'Ports', say: ['fewest ports first', 'most ports first'], val: (d) => d.port_total, cmp: byNumber },
    supply: { label: 'Supply', say: ['lowest voltage first', 'highest voltage first'], val: (d) => (d.voltage_v == null ? null : d.voltage_v + (d.supply_type === 'VAC' ? 0.5 : 0)), cmp: byNumber },
    data: { label: 'Data', say: ['weakest record first', 'strongest record first'], val: (d) => (d.verified ? RANK[d.verified] : null), cmp: byNumber }
  };
  const sorter = () => {
    const s = SORTS[F.sort.key]; if (!s) return null;
    const sign = F.sort.dir === 'desc' ? -1 : 1;
    return (a, b) => { const x = s.val(a), y = s.val(b); if (x == null || y == null) return (x == null) - (y == null); return sign * s.cmp(x, y); };
  };
  const sortSay = () => { const s = SORTS[F.sort.key]; return s ? `Sorted by ${s.label.toLowerCase()}, ${s.say[F.sort.dir === 'desc' ? 1 : 0]}.` : 'In the library’s order.'; };

  /* ---------- data from Python ---------- */
  const LIB = { state: 'idle', overview: null, list: null, versions: null, projects: [], errors: {} };
  function loadLibrary() {
    LIB.state = 'loading'; PART.id = '';  // an applied set or an import changes the pane's part
    // Loaded independently: a damaged active version must not hide the versions that can repair it.
    const load = (call, key) => call.then((data) => { LIB[key] = data; LIB.errors[key] = null; })
      .catch((err) => { LIB[key] = null; LIB.errors[key] = err; });
    const projects = Bridge.call('list_projects').then((list) => { LIB.projects = list; }).catch(() => { LIB.projects = []; });  // only for the Projects column
    return Promise.all([load(Bridge.call('library_overview'), 'overview'), load(Bridge.call('library_list'), 'list'), load(Bridge.call('library_versions'), 'versions'), projects]).then(() => {
      LIB.state = 'loaded';
      App.render();
    });
  }
  const loadError = (key, what) => {
    const err = LIB.errors[key];
    return err ? `<div class="lib-mb-4">${banner('bad', `<b>${what}</b> ${esc(err.message)}`, key === 'overview' && LIB.versions && LIB.versions.versions.length ? '<button class="btn btn--primary btn--sm" data-action="show-versions">Installed versions…</button>' : '')}</div>` : '';
  };
  const reloadLibrary = () => { LIB.state = 'idle'; return Bridge.call('app_info').then(App.setAppInfo).catch(() => {}).then(loadLibrary); };
  App.reloadLibrary = reloadLibrary;  // after a library edit is applied (screens-libedit.js)
  App.libraryDevices = () => listParts();  // the Add device dialog's Start from list
  /* The Library's part fields are the one part picker (plan N19, Q153 (4) (a)), over every part of the library with the
     pending changes. A field says what it said before the picker, `say(value)`: a pick is drawn again with it, then
     reaches the screen as the field's `change`, as from the control it replaces. */
  App.libraryParts = () => Bridge.call('library_part_picker');
  App.libraryPartField = (id, cfg, say = (v) => v) => App.partField(id, { ...cfg, text: say(cfg.value), load: App.libraryParts,
    onPick: (v, b) => {
      b.outerHTML = App.libraryPartField(id, { ...cfg, value: v, missing: false }, say);
      document.getElementById(id).dispatchEvent(new Event('change', { bubbles: true }));
    } });
  const day = (iso) => (iso ? String(iso).slice(0, 10) : '—');
  /* A +local.N version was made here from the version before the "+" (ADR 0018), so it was applied, not released. */
  const localOf = (v) => (/\+local\.\d+$/.test(v || '') ? v.split('+')[0] : null);
  const released = (L) => (localOf(L.version) ? ` ${badge('info', 'Local')}, local edits of ${esc(localOf(L.version))}${L.date !== '—' ? `, applied ${esc(L.date)}` : ''}` : L.date !== '—' ? `, released ${esc(L.date)}` : '');
  const num = (v, unit) => (v == null ? '' : `${v} ${unit}`);
  const datasheet = (r) => {
    const ds = r.datasheet, p = ds.power || {}, dim = ds.dimensions_mm, t = ds.operating_temp_c;
    return {
      summary: ds.summary, supply: p.input || '—', typical: num(p.typical_w, 'W') || '—', max: num(p.max_w, 'W') || '—',
      ports: (ds.ports || []).map(String).join('; ') || '—',
      dims: dim ? `${[dim.h, dim.w, dim.d].map((x) => (x == null ? '?' : x)).join(' × ')} mm (H × W × D)${ds.rack_units ? `, ${ds.rack_units} U` : ''}` : '—',
      weight: num(ds.weight_kg, 'kg') || '—', temp: t ? `${t.min ?? '?'} to ${t.max ?? '?'} °C` : '—',
      certs: (ds.certifications || []).join(', ') || '—', url: ds.datasheet_url || ds.product_url || ''
    };
  };
  const TIERS = [['low', 'Low'], ['mid', 'Mid'], ['high', 'High']];
  const alternatives = (r) => r.alternatives.map((a) => ({
    brand: a.make,
    rows: TIERS.map(([k, label]) => ({ tier: label, model: a.tiers[k].model, sub: a.tiers[k].description, verified: a.tiers[k].verified ? 'confirmed' : 'unverified', same_as: a.tiers[k].same_as ? TIERS.find(([x]) => x === a.tiers[k].same_as)[1] : '' }))
  }));
  /* The pane's part: the list's fields with what the pane reads for it alone (`library_part_figures`, plan N19). */
  const paneOf = (d, p) => {
    const r = p.record;
    return {
      ...d, tagType: p.tag_type, mcb: p.min_branch_mcb_a ? `${p.min_branch_mcb_a} A branch` : '', figures: p.figures, brought: p.brought_by,
      ds: r ? datasheet(r) : null, alt: r && r.alternatives.length ? alternatives(r) : null, src: r ? r.sources : null
    };
  };
  const lib = () => (LIB.overview && LIB.overview.library ? { name: LIB.overview.library.name, version: LIB.overview.library.version, date: day(LIB.overview.library.created), notes: LIB.overview.library.notes } : null);
  /* Built once per reply, not on every redraw (plan N2: the list stays fast on about 430 parts). */
  const once = (make) => { let from, made; return (reply) => (reply === from ? made : (from = reply, made = make(reply))); };
  /* The Devices list's parts (`library_list`, the 22 fields of screens.md "The list's field set") under the names the rows use. */
  const listOf = once((l) => (l ? l.parts.map((p) => {
    const d = { ...p, id: p.part_id, make: p.make || '', model: p.model || '', desc: p.description, cat: p.category, level: p.purdue_level, of: p.original, code: p.ordering_code, alt: p.has_alternatives };
    d.role = role(d);
    return d;
  }) : []));
  const listParts = () => listOf(LIB.list);
  const versions = () => (LIB.versions ? LIB.versions.versions.map((v) => ({ ...v, projects: builtWith(LIB.versions.name, v.version) })) : []);
  const builtWith = (name, version) => LIB.projects.filter((p) => p.library && !p.library.local_file && p.library.name === name && p.library.version === version).length;
  /* Data quality, datasheets and alternatives come from the device database a package may carry. */
  const hasDeviceDb = () => listParts().some((d) => d.verified);

  SCREENS.library = () => {
    const { b } = App.route();
    if (LIB.state === 'idle') { loadLibrary(); return `<div class="page">${pageHead('Device library', 'Reading the installed library…')}</div>`; }
    if (b === 'import') return importScreen();
    return browse();
  };

  function browse() {
    const L = lib();
    const lede = L ? `${esc(L.name)} ${esc(L.version)}${released(L)}. Device edits wait as pending changes; the library changes when you apply them or import an update package. Spreadsheet imports go to pending changes too.` : LIB.errors.overview ? 'Make an installed version active, or import the package again.' : 'No library is active.';
    return `<div class="page">${pageHead('Device library', lede,
      `${L ? `<button class="btn btn--secondary" data-action="lib-export">${icon('download')}Export…</button><button class="btn btn--secondary" data-action="lib-import">${icon('upload')}Import…</button><button class="btn btn--primary" data-action="add-device">${icon('plus')}Add device…</button>` : `<button class="btn btn--secondary" data-action="goto" data-to="#/library/import">${icon('upload')}Import update…</button>`}`)}
      ${loadError('overview', 'The active library could not be read.')}
      ${LIB.overview && LIB.overview.library && LIB.overview.library.problem ? `<div class="lib-mb-4">${banner('warn', `<b>Part of the active library is damaged.</b> ${esc(LIB.overview.library.problem)}`)}</div>` : ''}
      ${LIB.overview && LIB.overview.records_problem ? `<div class="lib-mb-4">${banner('warn', `<b>Datasheets and alternatives could not be read.</b> ${esc(LIB.overview.records_problem)}`)}</div>` : ''}
      ${L ? contents() : LIB.errors.overview ? '' : versions().length
        ? banner('warn', '<b>No library version is active.</b> Make an installed version active, or import a package.', '<button class="btn btn--primary btn--sm" data-action="show-versions">Installed versions…</button>')
        : banner('warn', '<b>No library is installed.</b> Import a <span class="mono">.bomlib</span> file to see devices here.', '<a class="btn btn--primary btn--sm" href="#/library/import">Import…</a>')}</div>`;
  }

  /* Devices, and the commodity catalogues the engine picks MCBs, terminal blocks and busbars from. */
  function contents() {
    if (!(LIB.overview && LIB.overview.catalogues)) return devicesView();
    const t = ['catalogues', 'review', 'health'].includes(S.tab.libview) ? S.tab.libview : 'devices';
    const view = { devices: devicesView, catalogues: cataloguesView, review: reviewView, health: healthView }[t];
    return `${tabs('libview', [['devices', 'Devices', badge('plain', listParts().filter((d) => !d.of).length)], ['catalogues', 'Catalogues'], ['review', 'Review'], ['health', 'Health']], t, 'Library contents')}
      <div role="tabpanel" aria-labelledby="tab-libview-${t}">${view()}</div>`;
  }

  /* ---------- Review and Health (M68): read with the pending changes applied ---------- */
  const HEALTH = { state: 'idle', data: null, failed: '' };
  App.healthStale = () => { HEALTH.state = 'idle'; };
  window.addEventListener('hashchange', App.healthStale);  // the editor may have changed a part
  function health() {
    if (HEALTH.state === 'idle') {
      HEALTH.state = 'loading';
      Bridge.call('library_health').then((d) => { HEALTH.data = d; HEALTH.state = 'loaded'; App.render(); })
        .catch((e) => { HEALTH.state = 'failed'; HEALTH.failed = e.message; App.render(); });
    }
    if (HEALTH.state === 'failed') return { html: `<div class="lib-mt-4">${banner('bad', `<b>The library check could not run.</b> ${esc(HEALTH.failed)}`)}</div>` };
    if (!HEALTH.data) return { html: '<p class="muted lib-mt-4">Checking the library…</p>' };
    return { data: HEALTH.data };
  }
  const SIZED = { unit_power_w: 'Power', inrush_a: 'Inrush', height_u: 'Height', input_v_max: 'Maximum input voltage', ports: 'Ports' };
  const sized = (fields) => fields.map((f) => SIZED[f] || f).join(', ');
  const partCell = (r) => `<a class="mono" href="#/library/device/${encodeURIComponent(r.part_id)}">${esc(r.part_id)}</a><span class="cell-sub">${esc(r.name)}</span>`;
  function reviewView() {
    const h = health(); if (!h.data) return h.html;
    const rows = h.data.review;
    const lastChange = (r) => (r.changed_on || r.note ? `${r.changed_on ? `${esc(day(r.changed_on))}${r.changed_by ? ` · ${esc(r.changed_by)}` : ''}` : ''}${r.note ? `<span class="cell-sub">${esc(r.note)}</span>` : ''}` : '<span class="muted">—</span>');
    const actions = (r) => `<div class="row lib-review-actions">${r.state === 'draft'
      ? `<button class="btn btn--secondary btn--sm" data-action="review-state" data-id="${esc(r.part_id)}" data-to="reviewed">Mark reviewed</button>`
      : `<button class="btn btn--secondary btn--sm" data-action="review-send-back" data-id="${esc(r.part_id)}">Send back…</button>`}<button class="btn btn--secondary btn--sm" data-action="review-state" data-id="${esc(r.part_id)}" data-to="released">Release</button></div>`;
    return `<p class="muted lib-lede">Parts in draft or reviewed, with the pending changes applied. Each action is a pending change; nothing reaches projects until you apply the set.</p>
      <div class="table-wrap"><table class="table"><thead><tr><th>Part</th><th>State</th><th>Missing sources</th><th>Last change</th><th><span class="sr-only">Actions</span></th></tr></thead><tbody>
      ${rows.map((r) => `<tr><td class="nowrap">${partCell(r)}</td><td>${badge(...STATE[r.state])}</td><td>${r.missing.length ? badge('warn', sized(r.missing)) : '<span class="muted">None</span>'}</td><td>${lastChange(r)}</td><td>${actions(r)}</td></tr>`).join('')
        || '<tr class="empty-row"><td colspan="5">Nothing to review: every part is released or obsolete.</td></tr>'}</tbody></table></div>`;
  }
  const setState = (id, edits, text) => Bridge.call('add_library_edits', edits).then((p) => { closeDialog(); App.setPending(p); HEALTH.state = 'idle'; App.render(); toast(text, 'check'); }).catch((e) => { closeDialog(); toast(e.message, 'error'); });
  const stateEdit = (id, value) => ({ op: 'set', path: ['devices', id, 'state'], value });
  ACTIONS['review-state'] = (el) => setState(el.dataset.id, [stateEdit(el.dataset.id, el.dataset.to)], `${el.dataset.id} ${el.dataset.to === 'released' ? 'released' : 'marked reviewed'}, pending`);
  ACTIONS['review-send-back'] = (el) => {
    const id = el.dataset.id;
    dialog({ title: `Send ${esc(id)} back to draft?`, body: `<div class="form">${field('What needs doing', `<textarea class="input lib-textarea" id="review-note" rows="3" data-id="${esc(id)}"></textarea>`, 'Saved on the part, so whoever picks it up sees why.')}<p class="err small" id="review-note-err" hidden></p></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="review-send-back-do">Send back</button>' });
  };
  ACTIONS['review-send-back-do'] = () => {
    const box = $('#review-note'), id = box.dataset.id, note = box.value.trim(), bad = $('#review-note-err');
    if (!note) { bad.textContent = 'Say what needs doing before it can be reviewed again.'; bad.hidden = false; box.setAttribute('aria-invalid', 'true'); box.focus(); return; }
    setState(id, [stateEdit(id, 'draft'), { op: 'set', path: ['devices', id, 'note'], value: note }], `${id} sent back to draft, pending`);
  };
  function healthView() {
    const h = health(); if (!h.data) return h.html;
    const d = h.data, s = d.states;
    const card = (title, count, lede, items, level = 'warn') => `<section class="card health-card lib-pad-4"><div class="row lib-spread-baseline"><h3>${title}</h3>${badge(count ? level : 'ok', String(count))}</div><p class="muted small lib-lede-tight">${lede}</p>
      ${count ? `<details><summary>Show ${count === 1 ? 'it' : `all ${count}`}</summary><ul class="health-list">${items}</ul></details>` : '<p class="small">None.</p>'}</section>`;
    const go = (r, extra) => `<li><a class="mono" href="#/library/device/${encodeURIComponent(r.part_id)}">${esc(r.part_id)}</a> <span class="muted">${esc(r.name)}</span>${extra ? `<span class="cell-sub">${extra}</span>` : ''}</li>`;
    return `<p class="muted lib-lede">Where the library is weak, with the pending changes applied. Open a part to fix it; the fix waits as a pending change like any other edit.</p>
      <div class="health-grid">
        <section class="card health-card lib-pad-4"><h3>Parts by state</h3><dl class="kv lib-mt-2"><dt>Draft</dt><dd>${s.draft}</dd><dt>Reviewed</dt><dd>${s.reviewed}</dd><dt>Released</dt><dd>${s.released}</dd><dt>Obsolete</dt><dd>${s.obsolete}</dd></dl>${s.draft + s.reviewed ? '<button class="btn btn--secondary btn--sm lib-mt-3" data-action="tab" data-group="libview" data-value="review">Open Review</button>' : ''}</section>
        ${card('Obsolete and still used', d.obsolete_in_use.length, 'Obsolete parts that projects on this PC still pick. Point them at the successor.', d.obsolete_in_use.map((r) => go(r, esc(r.where.join('; ')))).join(''), 'bad')}
        ${card('Assumed values', d.assumed.length, 'Parts with a figure that no datasheet, contractor or measurement backs.', d.assumed.map((r) => go(r, esc(sized(r.fields)))).join(''))}
        ${card('No alternative', d.alone.length, 'Parts with nothing to swap to if they cannot be bought.', d.alone.map((r) => go(r)).join(''), 'info')}
        ${card('MCB brands missing a rating', d.mcb_gaps.length, 'Brand sets without a rating the default set has, so the sizing may not find it.', d.mcb_gaps.map((g) => `<li><span class="mono">${esc(g.brand)}</span><span class="cell-sub">${g.missing.map((a) => `${a} A`).join(', ')}</span></li>`).join(''))}
        ${card('Housekeeping roles left empty', d.housekeeping_gaps.length, 'Brand sets that leave out a role the default set fills.', d.housekeeping_gaps.map((g) => `<li><span class="mono">${esc(g.brand)}</span><span class="cell-sub">${g.roles.map((r) => ROLES[r] || r).join(', ')}</span></li>`).join(''))}
      </div>`;
  }

  /* ADR 0037: a released part shows nothing; the others say their state. */
  const STATE = { draft: ['warn', 'Draft'], reviewed: ['info', 'Reviewed'], obsolete: ['bad', 'Obsolete'] };
  const stateBadge = (st) => (STATE[st] ? ` ${badge(...STATE[st])}` : '');
  /* ---------- the Devices list (plan N2): search, filters, sortable headings, the pane as its own view on a narrow page ---------- */
  const deg = (x) => (x < 0 ? `${MINUS}${Math.abs(x)}` : String(x));
  /* mounting and temperature, after what the part is for */
  const facts = (d) => [d.height_u >= 1 ? `${d.height_u} U` : '', d.operating_temp_c ? `${deg(d.operating_temp_c.min)} to ${deg(d.operating_temp_c.max)} °C` : ''].filter(Boolean);
  /* the text a row already shows, so a search word found there needs no "found by" line */
  const shownText = (d) => [d.make, d.model, d.role, TIER[d.tier], ...d.tags, d.make && d.model ? '' : d.desc];
  const WHY = { code: (t) => `Code <span class="mono">${esc(t)}</span>`, id: (t) => `Part ID <span class="mono">${esc(t)}</span>`, description: esc };
  const WHY_TEXT = { code: 'Code ', id: 'Part ID ', description: '' };
  /* The first cell: name, state and what the part is for; an original that is a match opens and shuts its alternatives. */
  const nameCell = (r, ws) => {
    const d = r.d, toggle = r.kids && r.hit ? ` · <button class="link-btn" data-action="lib-open" data-id="${esc(d.id)}" aria-expanded="${r.open}">${icon(r.open ? 'chevd' : 'chevr')}${r.kids} alternative${r.kids === 1 ? '' : 's'}</button>` : '';
    const why = ws.length ? foundBy(ws, d, shownText(d)) : null;
    return `<td class="lib-name${r.depth ? ' lib-indent' : ''}">${partName(d)}${stateBadge(d.state)}<span class="cell-sub">${esc([rowSub(r), ...facts(d)].filter(Boolean).join(' · '))}${toggle}</span>${why ? `<span class="cell-sub lib-why" title="${esc(WHY_TEXT[why.kind] + why.text)}">${WHY[why.kind](why.text)}</span>` : ''}</td>`;
  };
  const groupText = (g) => `${g.count} × ${g.speed} ${mediumOf(g)}`;
  const portsCell = (d) => {
    if (!d.ports.length) return '<td class="lib-ports"><span class="sr-only">No ports</span></td>';
    if (d.port_total == null) return `<td class="lib-ports">${esc(groupText(d.ports[0]))}</td>`;  // an SFP: its one group
    const all = d.ports.map(groupText).join(', ');
    return `<td class="lib-ports">${d.port_total} port${d.port_total === 1 ? '' : 's'}<span class="cell-sub lib-clamp" title="${esc(all)}">${esc(all)}</span></td>`;
  };
  const supplyCell = (d) => {
    const sub = [d.unit_power_w ? `${d.unit_power_w} W` : '', d.power_supplies === 2 ? 'dual feed' : ''].filter(Boolean).join(' · ');
    return `<td class="lib-supply">${supplyOf(d) ? esc(supplyOf(d)) : '<span class="muted">—</span>'}${sub ? `<span class="cell-sub">${esc(sub)}</span>` : ''}</td>`;
  };
  const partDataCell = (d) => `<td class="lib-data">${d.verified ? verified(d.verified) : ''}${d.assumed.length ? `<span class="cell-sub" title="${esc(cap(`assumed: ${d.assumed.join(', ')}`))}">${badge('warn', 'Assumed', 'warn')}</span>` : ''}</td>`;
  const sortHead = (key) => {
    const s = SORTS[key], on = F.sort.key === key, dir = on ? (F.sort.dir === 'desc' ? 'descending' : 'ascending') : 'none';
    const hint = !on ? ', not sorted. Press to sort' : dir === 'ascending' ? ', sorted ascending. Press to reverse' : ', sorted descending. Press to return to the library’s order';
    return `<th scope="col" aria-sort="${dir}"><button type="button" class="lib-sort" id="lib-sort-${key}" data-action="lib-sort" data-key="${key}">${s.label}${icon(on ? (dir === 'ascending' ? 'chevu' : 'chevd') : 'sort')}<span class="sr-only">${hint}</span></button></th>`;
  };
  const chipId = (g, v) => `lib-chip-${g}-${String(v).replace(/[^A-Za-z0-9]+/g, '_')}`;
  /* The Filters popover (components.md "Library filters"). `base` is the parts the search, the category and the
     record filters keep: a chip's count is how many of them its group would keep with that chip the only one on. */
  function filtersPopover(all, base, n, listed, quality) {
    const chip = (g, v, word, first) => {
      const on = isOn(g, v), count = base.filter((d) => figuresPass(d, withOne(g, v))).length, zero = !on && !count;
      return `<button type="button" class="chip${zero ? ' is-zero' : ''}" id="${chipId(g.id, v)}" aria-pressed="${on}"${zero ? ' aria-disabled="true"' : ''} tabindex="${first ? 0 : -1}" data-action="lib-chip" data-g="${g.id}" data-v="${esc(v)}">${esc(word)} <span class="count">${count}</span></button>`;
    };
    const row = (id, label, inner) => `<div class="lib-g" role="group" aria-labelledby="lib-g-${id}"><span class="lib-gl" id="lib-g-${id}">${label}</span><div class="lib-chips">${inner}</div></div>`;
    const chips = (g) => { const vs = g.values(all), at = Math.max(0, vs.findIndex((v) => isOn(g, v))); return vs.length ? row(g.id, g.label, vs.map((v, i) => chip(g, v, v, i === at)).join('')) : ''; };
    const also = ['feed', 'cold', 'rack'].map(filterGroup), alsoAt = Math.max(0, also.findIndex((g) => F.f[g.id]));
    const ok = /^\d*$/.test(F.f.ports);
    const ports = `<div class="lib-g"><label class="lib-gl" for="lib-f-ports">Ports, at least</label><div class="lib-chips"><div class="input-affix"><input class="input input--num input--mono lib-w-120" id="lib-f-ports" inputmode="numeric" autocomplete="off" value="${esc(F.f.ports)}" placeholder="e.g. 24"${ok ? '' : ' aria-invalid="true"'} aria-describedby="lib-f-ports-h"><span class="affix">ports</span></div><span class="muted small" id="lib-f-ports-h">${ok ? 'Counts every port of the part, SFP slots included.' : `<span class="err">${icon('error')}<span>Enter a whole number, for example 24.</span></span>`}</span></div></div>`;
    const record = `<div class="lib-g"><label class="lib-gl" for="lib-ver">${quality ? 'Data quality' : 'Data'}</label><div class="lib-chips">${quality ? `${select('lib-ver', [['', 'Any'], ['confirmed', 'Confirmed'], ['partial', 'Partial'], ['unverified', 'Unverified']], F.ver, { cls: 'ctl' }).replace('data-dirty="1"', 'data-action="lib-ver"').replace('class="select ctl"', 'class="select lib-w-150"')}
      <label class="check"><input type="checkbox" id="lib-alt" data-action="lib-alt" ${F.alt ? 'checked' : ''}> Has alternatives</label>` : ''}<label class="check"><input type="checkbox" id="lib-assumed" data-action="lib-assumed" ${F.assumed ? 'checked' : ''}> Assumed values</label></div></div>`;
    return `<div class="popover lib-pop" id="lib-pop" role="dialog" aria-label="Filters"><div class="lib-pop-head"><b>Filters</b><button type="button" class="btn btn--ghost btn--icon btn--sm" data-action="lib-panel" aria-label="Close the filters">${icon('x')}</button></div>
      <div class="lib-pop-body">${chips(filterGroup('level'))}${chips(filterGroup('supply'))}${row('also', 'Also', also.map((g, i) => chip(g, '', g.flag, i === alsoAt)).join(''))}${ports}${chips(filterGroup('speed'))}${chips(filterGroup('medium'))}${record}
        <p class="muted small lib-pop-note">A filter lists only the parts that state the figure: a part with no level, temperature, ports or supply is left out by that filter. The counts are parts, alternatives included.</p></div>
      <div class="lib-pop-foot"><span role="status" aria-live="polite"><b>${n}</b> ${n === 1 ? 'part matches' : 'parts match'}, ${listed}</span><span class="sp"></span><button type="button" class="btn btn--ghost btn--sm" data-action="lib-clear" ${activeFilters().length ? '' : 'disabled'}>Clear all</button><button type="button" class="btn btn--primary btn--sm" data-action="lib-panel">Show ${n} ${n === 1 ? 'part' : 'parts'}</button></div></div>`;
  }
  const activeRow = (a) => (a.length ? `<div class="lib-active" role="group" aria-label="Filters that are on">${a.map((x) => `<button type="button" class="chip chip--x" data-action="lib-off" data-g="${x.g}" data-v="${esc(x.v)}" aria-label="Remove the filter ${esc(x.label)}">${esc(x.label)}${icon('x')}</button>`).join('')}<button type="button" class="link-btn" data-action="lib-clear">Clear filters</button></div>` : '');
  function noMatch(ws, a, cols) {
    const what = [ws.length ? `“${esc(F.q.trim())}”` : '', a.map((x) => esc(x.label)).join(', ')].filter(Boolean);
    const figure = a.some((x) => FIGURE_FILTERS.includes(x.g));
    return `<tr class="empty-row"><td colspan="${cols}"><b>No part matches ${what.length ? what.join(' with ') : 'this'}.</b><div class="muted small lib-empty-note">${figure ? 'A filter leaves out the parts that do not state its figure. ' : ''}Check the spelling, or search by make, model, ordering code or a figure such as 24-port or 125 V DC.</div>
      <div class="lib-empty-actions">${a.length ? '<button type="button" class="btn btn--secondary btn--sm" data-action="lib-clear">Clear the filters</button>' : ''}${ws.length ? '<button type="button" class="btn btn--secondary btn--sm" data-action="lib-clearq">Clear the search</button>' : ''}</div></td></tr>`;
  }
  /* "31 parts match." for the list's status line */
  const matchSay = () => { const ws = searchWords(F.q), n = listParts().filter((d) => found(ws, d) && (!F.cat || F.cat === d.cat) && recordPass(d) && figuresPass(d, F.f)).length; return `${n} ${n === 1 ? 'part matches' : 'parts match'}.`; };
  function devicesView() {
    if (LIB.errors.list) return `<div class="lib-mt-4">${banner('bad', `<b>The device list could not be read.</b> ${esc(LIB.errors.list.message)}`)}</div>`;
    const all = listParts(), quality = all.some((d) => d.verified), ws = searchWords(F.q), cats = [...new Set(all.map((d) => d.cat))];
    const base = all.filter((d) => found(ws, d) && (!F.cat || F.cat === d.cat) && recordPass(d));
    const hits = new Set(base.filter((d) => figuresPass(d, F.f)));
    const rows = libraryRows(all, (d) => hits.has(d), { flat: F.flat, toggled: F.open, cmp: sorter() });
    const top = rows.filter((r) => !r.depth).length, a = activeFilters(), cols = quality ? 4 : 3;
    const sel = all.find((d) => d.id === S.selectedDevice) || (rows[0] && rows[0].d);
    const count = F.flat ? `${rows.length} of ${all.length} parts` : `${top} of ${all.filter((d) => !d.of).length} devices`;
    const listed = `${top} ${F.flat ? (top === 1 ? 'part' : 'parts') : top === 1 ? 'device' : 'devices'} listed`;
    const say = F.say; F.say = '';  // said once: a later redraw does not repeat it
    return `<div class="lib-list${F.detail ? ' is-detail' : ''}"><div class="toolbar lib-toolbar" role="search">
        <div class="input-wrap lib-search"><label class="sr-only" for="lib-q">Search library</label>${icon('search')}<input class="input" id="lib-q" type="search" autocomplete="off" placeholder="Search make, model, code, or a figure such as 24-port" value="${esc(F.q)}"></div>
        <label class="sr-only" for="lib-cat">Category</label>${select('lib-cat', [['', 'All categories'], ...cats.map((c) => [c, catName(c)])], F.cat, { cls: 'ctl' }).replace('data-dirty="1"', 'data-action="lib-cat"').replace('class="select ctl"', 'class="select lib-w-180"')}
        <button type="button" class="btn btn--secondary" id="lib-filters" data-action="lib-panel" aria-expanded="${F.panel}" aria-controls="lib-pop" aria-haspopup="dialog"${a.length ? ` aria-label="Filters, ${a.length} on"` : ''}>${icon('filter')}Filters${a.length ? ` <span class="lib-fcount" aria-hidden="true">${a.length}</span>` : ''}</button>
        <label class="check"><input type="checkbox" id="lib-flat" data-action="lib-flat" ${F.flat ? 'checked' : ''}> List every part</label>
        <span class="sp"></span><span class="muted small lib-count">${count}</span>${F.panel ? filtersPopover(all, base, hits.size, listed, quality) : ''}</div>
      ${activeRow(a)}
      <div class="lib-split"><div class="lib-listcol"><div class="table-wrap"><table class="table lib-table"><colgroup><col><col class="lib-c-ports"><col class="lib-c-supply">${quality ? '<col class="lib-c-data">' : ''}</colgroup>
        <thead><tr>${sortHead('device')}${sortHead('ports')}${sortHead('supply')}${quality ? sortHead('data') : ''}</tr></thead><tbody>
          ${rows.map((r) => { const d = r.d; return `<tr class="clickable" tabindex="0" id="lib-row-${esc(d.id)}" data-action="lib-select" data-id="${esc(d.id)}" aria-selected="${!!sel && sel.id === d.id}">${nameCell(r, ws)}${portsCell(d)}${supplyCell(d)}${quality ? partDataCell(d) : ''}</tr>`; }).join('') || noMatch(ws, a, cols)}
        </tbody></table><div class="table-foot"><span>${F.sort.key ? `${esc(sortSay())} <button type="button" class="link-btn" data-action="lib-unsort">Back to the library’s order</button>` : 'In the library’s order. Select a column heading to sort.'}</span></div></div></div>
        ${sel ? detail(sel, all) : ''}</div><div class="sr-only" id="lib-live" role="status" aria-live="polite">${esc(say)}</div></div>`;
  }
  /* The library's own alternatives (same alt_group), compact: part, power and inrush against this device. */
  const ALT = { id: '', reply: null };
  window.addEventListener('hashchange', () => { ALT.id = ''; });  // pending edits may have changed them
  function altCompact(id) {
    if (ALT.id !== id) {
      ALT.id = id; ALT.reply = null;
      Bridge.call('library_alternatives', id).then((a) => { if (ALT.id === id) { ALT.reply = a; App.render(); } }).catch(() => { if (ALT.id === id) { ALT.reply = { group: null, rows: [] }; App.render(); } });
    }
    const a = ALT.reply, chip = App.altChip || (() => '');
    if (!a) return '<p class="muted">Reading the alternatives…</p>';
    if (!a.group || a.rows.length < 2) return '<p class="muted">No alternatives in the library for this device.</p>';
    const num = (v, u) => (v == null ? '—' : `${v} ${u}`);
    return `<div class="table-wrap"><table class="table"><thead><tr><th>Part</th><th class="num">Power</th><th class="num">Inrush</th><th><span class="sr-only">Use</span></th></tr></thead><tbody>${a.rows.filter((r) => !r.is_self).map((r) => `<tr><td><span class="mono">${esc(r.part_id)}</span><span class="cell-sub">${esc([r.tier ? r.tier[0].toUpperCase() + r.tier.slice(1) : '', r.make, r.model].filter(Boolean).join(' · '))}</span></td><td class="num nowrap">${num(r.unit_power_w, 'W')}${chip(r.power_delta_w, 'W')}</td><td class="num nowrap">${num(r.inrush_a, 'A')}${chip(r.inrush_delta_a, 'A')}</td><td>${App.useButton ? App.useButton(id, r.part_id) : ''}</td></tr>`).join('')}</tbody></table>
      <div class="table-foot"><span>${a.rows.length - 1} in group <span class="mono">${esc(a.group)}</span></span><a href="#/library/device/${encodeURIComponent(id)}" data-action="compare-full">Compare in full</a></div></div>`;
  }
  ACTIONS['compare-full'] = () => { S.tab.devEdit = 'alternatives'; return true; };
  /* ---------- the detail pane's part (plan N19): read per selected part, from the active version ---------- */
  const PART = { id: '', reply: null, failed: '' };
  function partReply(id) {
    if (PART.id !== id) {
      PART.id = id; PART.reply = null; PART.failed = '';
      Bridge.call('library_part_figures', id).then((p) => { if (PART.id === id) { PART.reply = p; App.render(); } })
        .catch((e) => { if (PART.id === id) { PART.failed = e.message; App.render(); } });
    }
    return PART;
  }
  /* ---------- Figures the engine uses (components.md): the model's sources, formatted; nothing computed ---------- */
  const KIND = { datasheet: 'Datasheet', contractor: 'Contractor', measured: 'Measured' };
  const when = (iso) => (iso ? new Date(`${iso}T00:00:00Z`).toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' }) : '');
  const hostOf = (ref) => { try { return /^https?:\/\//i.test(ref) ? new URL(ref).host : ''; } catch (e) { return ''; } };
  /* a web address shows as its host, the whole address in its tooltip, with a copy button; a sentence as written; then the date */
  const refText = (x, label) => {
    const host = hostOf(x.ref), date = when(x.date);
    return `${host ? `<span title="${esc(x.ref)}">${esc(host)}</span><button type="button" class="btn btn--ghost btn--icon btn--sm" data-action="copy" data-v="${esc(x.ref)}" aria-label="Copy the source of ${esc(label)}">${icon('copy')}</button>` : `<span>${esc(x.ref)}</span>`}${date ? `<span>· ${esc(date)}</span>` : ''}`;
  };
  function figuresBlock(figures) {
    const seen = new Map();  // a source already written: "Same source as rated power"
    const rows = figures.map((f) => {
      const x = f.source, label = f.label.toLowerCase(), note = f.note ? `<span>· ${esc(f.note)}</span>` : '';
      let b = '', line = '';
      if (x) {
        const k = `${x.kind}|${x.ref}|${x.date || ''}`;
        b = x.kind === 'assumed' ? badge('warn', 'Assumed', 'warn') : badge('plain', KIND[x.kind] || x.kind);
        line = `${seen.has(k) ? `<span>Same source as ${esc(seen.get(k))}</span>` : refText(x, label)}${note}`;
        if (!seen.has(k)) seen.set(k, label);
      } else if (f.sized) b = badge('plain', 'No source');
      return `<div class="lib-fig-row${f.missing ? ' is-missing' : ''}" role="listitem"><span class="lib-fig-label">${esc(f.label)}</span><span class="lib-fig-val">${f.value.map((v) => `<span>${esc(v)}</span>`).join('')}</span><span class="lib-fig-badge">${b}</span>${line ? `<span class="lib-fig-src">${line}</span>` : ''}</div>`;
    }).join('');
    return `<h3 class="lib-fig-head">Figures the engine uses</h3><div class="lib-fig" role="list" aria-label="Figures the engine uses, with their sources">${rows}</div>
      <p class="muted small lib-fig-foot">The library records where power, inrush, the highest input voltage, mounting and ports come from. The other figures have no source. These are the active version’s figures; pending edits show in Edit device.</p>`;
  }
  /* ---------- Where used (components.md): one scan of the projects Home lists per visit, for every part ---------- */
  const USE = { state: 'idle', data: null, failed: '', open: {} };
  window.addEventListener('hashchange', () => { if (App.route().a !== 'library') USE.state = 'idle'; });  // a project may have saved meanwhile
  const plural = (n, word) => `${n} ${word}${n === 1 ? '' : 's'}`;
  function usage() {
    if (USE.state === 'idle') {
      USE.state = 'loading';
      USE.ready = Bridge.call('library_part_usage').then((u) => { USE.data = u; USE.state = 'loaded'; App.render(); })
        .catch((e) => { USE.state = 'failed'; USE.failed = e.message; App.render(); });
    }
    return USE;
  }
  function usedSection(d, all) {
    const U = usage(), head = '<h3 class="lib-fig-head">Where used</h3>';
    if (U.state === 'failed') return `${head}<p class="muted">The projects could not be read. ${esc(U.failed)}</p>`;
    if (U.state !== 'loaded') {
      const subs = LIB.projects.reduce((n, p) => n + p.substations.length, 0);
      return `${head}<p class="muted" role="status" aria-busy="true">${LIB.projects.length ? `Reading ${plural(subs, 'substation')} in ${plural(LIB.projects.length, 'project')}…` : 'Reading the projects Home lists…'}</p>`;
    }
    const u = U.data, uses = (s) => s.uses && s.uses[d.id];
    const using = u.projects.filter((p) => p.substations.some(uses)), n = using.reduce((k, p) => k + p.substations.filter(uses).length, 0);
    const brought = d.brought || [], unread = u.projects.some((p) => p.problem || p.substations.some((s) => s.problem));
    const say = n ? `Used in <b>${plural(n, 'substation')}</b> of ${plural(using.length, 'project')}.` : brought.length ? 'No project uses this part directly.' : 'No project on this PC uses this part.';
    const c = u.counted, can = n || brought.length || unread, open = can && USE.open[d.id], id = `lib-used-${d.id}`;
    const foot = `Counts the ${plural(c.projects, 'project')} Home lists, ${plural(c.substations, 'substation')}${c.unreadable ? `; ${c.unreadable} could not be read` : ''}. A project in a folder the app has not listed is not counted. Nothing here changes a project.`;
    const toggle = can ? `<button type="button" class="link-btn" id="lib-used-toggle" data-action="lib-used" data-id="${esc(d.id)}" aria-expanded="${!!open}" aria-controls="${esc(id)}">${open ? 'Hide' : 'Show where'}</button>` : '';
    const unreadLine = (text) => `<span class="muted small lib-used-unread">${icon('warn')}<span>${esc(text)}</span></span>`;
    const use = (p, s, x) => `data-action="lib-use" data-file="${esc(p.file)}" data-sub="${esc(s.id)}" data-go="${esc(x.go)}"`;
    const sub = (p, s) => (s.problem ? `<li class="lib-used-sub"><b>${esc(s.name)}</b>${unreadLine(s.problem)}</li>`
      : uses(s) ? `<li class="lib-used-sub"><div class="lib-used-subhead"><b>${esc(s.name)}</b><button type="button" class="btn btn--ghost btn--sm" ${use(p, s, uses(s)[0])} aria-label="Open ${esc(s.name)}, ${esc(uses(s)[0].text)}">Open</button></div>
          <ul class="lib-used-uses">${uses(s).map((x) => `<li><button type="button" class="link-btn" ${use(p, s, x)}>${esc(x.text)}</button></li>`).join('')}</ul></li>` : '');
    const shown = u.projects.filter((p) => p.problem || p.substations.some((s) => uses(s) || s.problem));
    const projects = shown.map((p) => `<section class="lib-used-proj" aria-label="${esc(p.name)}"><h4>${esc(p.name)}</h4><p class="muted small lib-used-path">${esc(p.folder)}${p.library ? ` · built with ${esc(p.library)}` : ''}</p>
      ${p.problem ? unreadLine(p.problem) : `<ul class="lib-used-subs">${p.substations.map((s) => sub(p, s)).join('')}</ul>`}</section>`).join('');
    const named = (pid) => all.find((x) => x.id === pid);
    const bring = brought.length ? `<section class="lib-used-proj"><h4>Brought by other parts</h4><ul class="lib-used-uses">${brought.map((pid) => `<li><button type="button" class="link-btn" data-action="lib-select" data-id="${esc(pid)}">${named(pid) ? partName(named(pid)) : esc(pid)}</button> <span class="muted">comes with it</span></li>`).join('')}</ul></section>` : '';
    return `${head}<div class="lib-used-sum"><span role="status">${say}</span>${toggle}</div>${open ? `<div id="${esc(id)}">${projects}${bring}</div>` : ''}${!can || open ? `<p class="muted small lib-used-foot">${foot}</p>` : ''}`;
  }
  ACTIONS['lib-used'] = (el) => { USE.open[el.dataset.id] = !USE.open[el.dataset.id]; App.render(); const b = $('#lib-used-toggle'); if (b) b.focus(); };
  /* The device editor's In use banner and delete warning read this scan too (editing.md "Device editor"); its Show where
     opens the part here with Where used open. */
  App.partUsage = usage;
  App.showWhereUsed = (id) => { S.selectedDevice = id; S.tab.libdetail = 'overview'; F.detail = true; USE.open[id] = true; go('#/library'); };
  /* A use opens its project and substation at that place, as Home and the project page do; the Library keeps its part. */
  ACTIONS['lib-use'] = (el) => {
    const t = { file: el.dataset.file, sub: el.dataset.sub, go: el.dataset.go };
    const there = () => { S.sub = t.sub; S.dirty = false; go(t.go); };
    if (S.project && S.project.file === t.file) { there(); return; }
    const opened = () => { window.removeEventListener('hashchange', opened); if (S.project && S.project.file === t.file) there(); };
    window.addEventListener('hashchange', opened);  // Home's open-proj lands on the project's page, then this goes on
    ACTIONS['open-proj']({ dataset: { file: t.file } });
  };
  function detail(part, all) {
    const t = S.tab.libdetail, original = part.of && all.find((x) => x.id === part.of), P = partReply(part.id);
    const tabsList = [['overview', 'Overview'], ['datasheet', 'Datasheet'], ['alternatives', 'Alternatives']];
    const d = P.reply ? paneOf(part, P.reply) : part;
    let body = '';
    if (P.failed) body = banner('bad', `<b>This part could not be read.</b> ${esc(P.failed)}`);
    else if (!P.reply && t !== 'alternatives') body = '<p class="muted">Reading the part…</p>';
    else if (t === 'overview') body = `${figuresBlock(d.figures)}${usedSection(d, all)}<h3 class="lib-fig-head">Identity</h3><dl class="kv"><dt>Part ID</dt><dd class="mono">${esc(d.id)}</dd><dt>Make</dt><dd>${esc(d.make)}</dd><dt>Model</dt><dd>${esc(d.model)}</dd><dt>Ordering code</dt><dd class="mono">${esc(d.code || '—')}</dd><dt>Category</dt><dd>${esc(catName(d.cat))}</dd>${tagRow(d)}<dt>Tag</dt><dd class="mono">${d.tagType ? esc(d.tagType) + (d.level ? ' · ' + esc(d.level) : '') : '—'}</dd><dt>Branch MCB</dt><dd>Sized by the engine${d.mcb ? ` <span class="muted">(the library's ${esc(d.mcb)} is deprecated)</span>` : ''}</dd></dl>`;
    else if (t === 'datasheet') body = d.ds ? `${d.ds.summary ? `<p class="lib-mb-3">${esc(d.ds.summary)}</p>` : ''}<dl class="kv"><dt>Supply range</dt><dd>${esc(d.ds.supply)}</dd><dt>Typical power</dt><dd>${esc(d.ds.typical)}</dd><dt>Maximum power</dt><dd>${esc(d.ds.max)}</dd><dt>Ports</dt><dd>${esc(d.ds.ports)}</dd><dt>Dimensions</dt><dd>${esc(d.ds.dims)}</dd><dt>Weight</dt><dd>${esc(d.ds.weight)}</dd><dt>Operating temperature</dt><dd>${esc(d.ds.temp)}</dd><dt>Certifications</dt><dd>${esc(d.ds.certs)}</dd>${d.ds.url ? `<dt>Datasheet</dt><dd class="row lib-copy-row"><span class="mono small lib-wrap">${esc(d.ds.url)}</span><button class="btn btn--ghost btn--icon btn--sm" data-action="copy" data-v="${esc(d.ds.url)}" aria-label="Copy the datasheet link">${icon('copy')}</button></dd>` : ''}</dl>
      ${(d.src || []).length ? `<div class="section lib-sources-section"><h3>Sources</h3><ul class="lib-sources">${d.src.map((x) => `<li class="lib-wrap">${esc(x)}</li>`).join('')}</ul></div>` : ''}` : `<p class="muted">No datasheet recorded for this device.</p>`;
    else body = `${altCompact(d.id)}${d.alt ? `<details class="section lib-mt-4"><summary>Researched brands <span class="muted small">(device database)</span></summary>
      ${d.alt.map((a) => `<h3 class="lib-mt-4">${esc(a.brand)}</h3><div class="table-wrap lib-mt-6px"><table class="table"><thead><tr><th class="lib-w-56">Tier</th><th>Model</th><th>Data</th><th class="lib-w-40"><span class="sr-only">Copy</span></th></tr></thead><tbody>${a.rows.map((r) => `<tr><td>${esc(r.tier)}</td><td><span class="mono nowrap">${esc(r.model)}</span><span class="cell-sub">${r.same_as ? `Same as ${esc(r.same_as)}` : esc(r.sub || '')}</span></td><td>${verified(r.verified)}</td><td class="lib-w-40"><button class="btn btn--ghost btn--icon btn--sm" data-action="copy" data-v="${esc(r.model)}" aria-label="Copy ${esc(r.model)}">${icon('copy')}</button></td></tr>`).join('')}</tbody></table></div>`).join('')}</details>` : ''}`;
    const what = 'Device detail';
    /* plan M84: named by make and model; the library id, the key links and projects use, comes after what the part is for */
    return `<aside class="detail lib-detail" aria-label="${what}"><button type="button" class="btn btn--ghost btn--sm lib-back" data-action="lib-back">${icon('back')}Back to the list</button><h2 class="lib-h2-18">${partName(d)}</h2><p class="muted lib-mb-3">${esc(role(d))}${original ? ` · ${esc(TIER[d.tier])} alternative to ${partName(original)}` : ''} · <span class="mono nowrap">${esc(d.id)}</span></p><a class="btn btn--secondary btn--sm lib-mb-3" href="#/library/device/${encodeURIComponent(d.id)}">${icon('edit')}Edit device</a>
      ${tabs('libdetail', tabsList, t, what)}<div role="tabpanel" aria-labelledby="tab-libdetail-${t}">${body}</div></aside>`;
  }

  /* ---------- Catalogues (M36; docs/ui/editing.md "Catalogues tab") ----------
     Each catalogue has brand tabs, the default first. A cell edit becomes a pending change as soon
     as it leaves the cell; a change the library refuses stays in the table with the reason. */
  const ROLES = {
    lamp: 'Cabinet lamp', door_switch: 'Door switch', fan: 'Fan', vent_filter: 'Vent filter', thermostat: 'Thermostat', ipr_kit: 'IPR kit',
    change_over_diode_negative: 'Change-over diode, negative', change_over_diode_positive: 'Change-over diode, positive', socket: 'Socket', nameplate: 'Device nameplate',
    heater: 'Heater', hygrostat: 'Hygrostat', smoke_detector: 'Smoke detector',  // ADR 0032
    cable_manager: 'Cable manager', serial_cable: 'Serial cable'  // N14
  };
  const OPTIONAL = ['door_switch', 'nameplate', 'heater', 'hygrostat', 'smoke_detector', 'cable_manager', 'serial_cable'];
  const KINDS = [['mcb', 'MCBs'], ['aux_contact', 'Aux contacts'], ['terminal_blocks', 'Terminal blocks'], ['busbars', 'Busbars'], ['housekeeping', 'Housekeeping']];
  const COLS = {  // [field, heading, mono, wide]
    mcb: [['rating_a', 'Rating (A)', true], ['code', 'Ordering code', true]],
    terminal_blocks: [['key', 'Type', true], ['make', 'Make'], ['ordering_code', 'Ordering code', true]],
    busbars: [['key', 'Key', true], ['tag', 'Tag', true], ['description', 'Description', false, true]]
  };
  const BLANK = { mcb: { rating_a: '', code: '' }, terminal_blocks: { key: '', make: '', ordering_code: '' }, busbars: { key: '', tag: '', description: '' } };
  const CAT = { state: 'idle', data: null, draft: {}, error: {} };
  App.cataloguesStale = () => { CAT.state = 'idle'; CAT.draft = {}; CAT.error = {}; };
  const catKind = () => (KINDS.some(([k]) => k === S.tab.catkind) ? S.tab.catkind : 'mcb');
  const brandsOf = (kind) => CAT.data.kinds[kind];
  const catBrand = (kind) => brandsOf(kind).find((b) => b.id === S.tab[`cb_${kind}`]) || brandsOf(kind)[0];
  const draftKey = (kind, b) => `${kind}/${b.id}`;
  const valueOf = (kind, b) => CAT.draft[draftKey(kind, b)] || b.value;
  /* The grade of a default-brand row's datasheet record, from the overview (backlog v0.2 point 1). */
  function gradeOf(kind, row) {
    const c = LIB.overview && LIB.overview.catalogues; if (!c) return null;
    const id = kind === 'mcb' ? (c.mcb.ratings.find((m) => m.rating_a === row.rating_a) || {}).record
      : kind === 'aux_contact' ? c.aux_contact.record
      : kind === 'terminal_blocks' ? (c.terminal_blocks.find((t) => t.type === row.key) || {}).record
      : kind === 'busbars' ? (c.busbars.find((t) => t.key === row.key) || {}).record : row.part_id;
    return (id && LIB.overview.verified[id]) || null;
  }
  function cataloguesView() {
    if (CAT.state === 'idle') {
      CAT.state = 'loading';
      Bridge.call('library_catalogues').then((d) => { CAT.data = d; CAT.state = 'loaded'; App.render(); })
        .catch((e) => { CAT.state = 'failed'; CAT.failed = e.message; App.render(); });
    }
    if (CAT.state === 'failed') return `<div class="lib-mt-4">${banner('bad', `<b>The catalogues could not be read.</b> ${esc(CAT.failed)}`)}</div>`;
    if (!CAT.data) return '<p class="muted lib-mt-4">Reading the catalogues…</p>';
    const kind = catKind(), b = catBrand(kind), key = draftKey(kind, b), v = valueOf(kind, b);
    const quality = b.default && !b.changed && hasDeviceDb();  // the records describe the installed default
    const switcher = `<div class="segmented" role="group" aria-label="Catalogue">${KINDS.map(([k, t]) => `<button data-action="cat-kind" data-kind="${k}" aria-pressed="${k === kind}">${t}${brandsOf(k).some((x) => x.changed) ? ' <span class="chg" aria-hidden="true"></span>' : ''}</button>`).join('')}</div>`;
    const brandTabs = tabs(`cb_${kind}`, brandsOf(kind).map((x) => [x.id, x.label.length > 34 ? x.label.slice(0, 32) + '…' : x.label, `${x.default ? ` ${badge('info', 'Default')}` : ''}${x.changed ? '<span class="chg" aria-hidden="true"></span><span class="sr-only">, pending</span>' : ''}`, x.label]), b.id, 'Brands');
    const actions = `<div class="row cat-actions">${b.default ? '<span class="muted small">Projects use the default unless they pick another brand.</span>' : `<button class="btn btn--secondary btn--sm" data-action="cat-default" ${CAT.draft[key] ? 'disabled title="Finish or undo the row first"' : ''}>Make ${esc(b.label)} the default</button>`}<span class="sp"></span><button class="btn btn--secondary btn--sm" data-action="cat-add-brand">${icon('plus')}Add brand…</button></div>`;
    const name = b.default ? '' : `<div class="cat-name">${field('Brand name', input('cat-name', v.name || '', { placeholder: b.label }).replace('<input ', '<input data-cat="name" '), 'Shown on the brand tab and in the project\'s brand selects.')}</div>`;
    const err = CAT.error[key] ? `<div class="cat-err" role="alert">${banner('bad', `<b>Not added to the pending changes.</b> ${esc(CAT.error[key])}`, `<button class="btn btn--secondary btn--sm" data-action="cat-revert">Undo my edit</button>`)}</div>` : '';
    return `<div class="cat lib-mt-4">${switcher}${brandTabs}<div role="tabpanel" aria-labelledby="tab-cb_${kind}-${b.id}">${actions}${err}${name}${catTable(kind, b, v, quality)}</div>
      ${kind === 'mcb' ? `<p class="muted small">${esc(b.label)}${b.ac_rated === false ? ', DC only: a substation can pick it for the DC branches' : ''}. The engine sizes each MCB and takes the code for its rating from here. Standard enclosure: ${CAT.data.enclosure_u || (LIB.overview.catalogues || {}).enclosure_u || 42} U.</p>` : ''}</div>`;
  }
  const cell = (kind, i, f, val, o = {}) => {
    const id = `cat-${i}-${f}`, label = `${(COLS[kind] || []).concat([['make', 'Make'], ['model', 'Model'], ['ordering_code', 'Ordering code']]).find(([x]) => x === f)[1]}, row ${i + 1}`;
    return o.wide ? `<textarea class="input cat-cell" id="${id}" rows="${String(val).split('\n').length}" data-cat="${i}.${f}" aria-label="${esc(label)}">${esc(val)}</textarea>`
      : `<input class="input cat-cell${o.mono ? ' input--mono' : ''}${o.num ? ' input--num' : ''}" id="${id}" value="${esc(val)}" data-cat="${i}.${f}" aria-label="${esc(label)}">`;
  };
  const dataCell = (quality, kind, row) => (quality ? `<td class="nowrap">${(() => { const g = gradeOf(kind, row); return g ? verified(g) : '<span class="muted">No record</span>'; })()}</td>` : '');
  function catTable(kind, b, v, quality) {
    const head = (cols, del) => `<thead><tr>${cols.map((h) => `<th>${h}</th>`).join('')}${quality ? '<th>Data</th>' : ''}${del ? '<th><span class="sr-only">Remove</span></th>' : ''}</tr></thead>`;
    if (kind === 'aux_contact') {
      return `<div class="table-wrap"><table class="table cat-table">${head(['Make', 'Model', 'Ordering code'])}<tbody><tr>${['make', 'model', 'ordering_code'].map((f) => `<td>${cell(kind, 0, f, v[f], { mono: f === 'ordering_code' })}</td>`).join('')}${dataCell(quality, kind, v)}</tr></tbody></table></div>`;
    }
    if (kind === 'housekeeping') {
      const parts = CAT.data.parts;
      return `<div class="table-wrap"><table class="table cat-table">${head(['Role', 'Part'])}<tbody>${v.rows.map((r, i) => `<tr><td>${esc(ROLES[r.role] || r.role)}</td><td>${App.libraryPartField(`cat-${i}-part_id`, { label: `Part for ${ROLES[r.role] || r.role}`, value: r.part_id || '', none: OPTIONAL.includes(r.role) ? { text: 'None' } : null, missing: !!r.part_id && !parts.includes(r.part_id), attrs: `data-cat="${i}.part_id"` })}</td>${dataCell(quality, kind, r)}</tr>`).join('')}</tbody></table>
        <div class="table-foot"><span>Each role is a part in the device list.</span></div></div>`;
    }
    const cols = COLS[kind];
    const rows = v.rows.map((r, i) => `<tr>${cols.map(([f, , mono, wide]) => `<td${wide ? ' class="cat-wide"' : f === 'rating_a' ? ' class="cat-num"' : ''}>${cell(kind, i, f, r[f], { mono, wide, num: f === 'rating_a' })}</td>`).join('')}${dataCell(quality, kind, r)}<td class="cat-del"><button class="btn btn--ghost btn--icon btn--sm btn--del" data-action="cat-remove" data-i="${i}" aria-label="Remove ${esc(String(r[cols[0][0]] || 'the new row'))}" ${v.rows.length < 2 ? 'disabled title="A catalogue keeps at least one row"' : ''}>${icon('trash')}</button></td></tr>`).join('');
    const fill = v.rows.some((r) => cols.some(([f]) => r[f] === '')) ? '<span class="muted small">Fill in the new row to add it to the pending changes.</span>' : '';
    return `<div class="table-wrap"><table class="table cat-table">${head(cols.map(([, h]) => h), true)}<tbody>${rows}</tbody></table>
      <div class="table-foot"><button class="btn btn--ghost btn--sm" data-action="cat-add-row">${icon('plus')}${kind === 'mcb' ? 'Add rating' : 'Add row'}</button>${fill}</div></div>`;
  }
  /* Send the brand's rows; the reply is the catalogues and the pending set. */
  function sendCatalogue(kind, b, value) {
    const key = draftKey(kind, b), cols = COLS[kind];
    CAT.draft[key] = value; delete CAT.error[key];
    if (cols && value.rows.some((r) => cols.some(([f]) => r[f] === ''))) return;  // a new row is still blank: kept as typed
    const render = () => { const at = document.activeElement && document.activeElement.id; App.render(); const n = at && document.getElementById(at); n && n.focus(); };
    const sent = kind === 'mcb' ? { ...value, rows: value.rows.map((r) => ({ ...r, rating_a: /^\d+$/.test(String(r.rating_a).trim()) ? Number(r.rating_a) : r.rating_a })) } : value;
    Bridge.call('set_library_catalogue', kind, b.id, sent).then((r) => {
      delete CAT.draft[key]; CAT.data = r.catalogues; App.setPending(r.pending); render();
    }).catch((e) => { CAT.error[key] = e.message.replace(/^The library cannot take this change: /, ''); render(); });
  }
  document.addEventListener('change', (e) => {
    const f = e.target.dataset && e.target.dataset.cat; if (f == null || !CAT.data) return;
    const kind = catKind(), b = catBrand(kind), value = JSON.parse(JSON.stringify(valueOf(kind, b)));
    if (f === 'name') value.name = e.target.value.trim() || null;
    else { const [i, field] = f.split('.'); if (value.rows) value.rows[+i][field] = e.target.value; else value[field] = e.target.value; }
    sendCatalogue(kind, b, value);
  });
  ACTIONS['cat-kind'] = (el) => { S.tab.catkind = el.dataset.kind; App.render(); };
  ACTIONS['cat-add-row'] = () => { const kind = catKind(), b = catBrand(kind), value = JSON.parse(JSON.stringify(valueOf(kind, b))); value.rows.push({ ...BLANK[kind] }); CAT.draft[draftKey(kind, b)] = value; App.render(); const n = document.getElementById(`cat-${value.rows.length - 1}-${COLS[kind][0][0]}`); n && n.focus(); };
  ACTIONS['cat-remove'] = (el) => { const kind = catKind(), b = catBrand(kind), value = JSON.parse(JSON.stringify(valueOf(kind, b))); value.rows.splice(+el.dataset.i, 1); sendCatalogue(kind, b, value); };
  ACTIONS['cat-revert'] = () => { const kind = catKind(), key = draftKey(kind, catBrand(kind)); delete CAT.draft[key]; delete CAT.error[key]; App.render(); };
  const catReply = (r, text) => { closeDialog(); CAT.data = r.catalogues; App.setPending(r.pending); App.render(); toast(text, 'check'); };
  const KIND_NAME = { mcb: 'MCB', aux_contact: 'aux contact', terminal_blocks: 'terminal block', busbars: 'busbar', housekeeping: 'housekeeping' };
  ACTIONS['cat-default'] = () => {
    const kind = catKind(), b = catBrand(kind), now = brandsOf(kind)[0];
    dialog({ title: `Make ${esc(b.label)} the default?`, body: `<p>Projects that use the default ${KIND_NAME[kind]} set get ${esc(b.label)} once the change is applied. ${esc(now.label)} stays in the library as a brand of its own.</p><p class="muted">A project or substation that picked ${esc(b.label)} by name picks Default instead after this.</p>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="cat-default-do">Make default</button>` });
  };
  ACTIONS['cat-default-do'] = () => {
    const kind = catKind(), b = catBrand(kind);
    Bridge.call('make_default_brand', kind, b.id).then((r) => { S.tab[`cb_${kind}`] = 'default'; catReply(r, `${b.label} is the default, pending`); }).catch((e) => { closeDialog(); toast(e.message, 'error'); });
  };
  ACTIONS['cat-add-brand'] = () => {
    const kind = catKind(), b = catBrand(kind);
    dialog({ title: `Add a ${KIND_NAME[kind]} brand`, body: `<div class="form">${field('Brand id', input('cat-new-id', '', { mono: true, placeholder: 'for example abb-s200' }), 'Lowercase letters, digits and dashes. Projects pick the brand by it.')}
      ${field('Name', input('cat-new-name', '', { placeholder: 'for example ABB S200' }), 'Optional. The tab shows it.')}
      ${field('Start from', select('cat-new-from', brandsOf(kind).map((x) => [x.id, `${x.label}${x.default ? ' (default)' : ''}`]), b.id), 'Its rows are copied, so only the codes need typing.')}<p class="err small" id="cat-new-err" hidden></p></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="cat-add-brand-do">Add brand</button>` });
  };
  ACTIONS['cat-add-brand-do'] = () => {
    const kind = catKind(), id = $('#cat-new-id').value.trim(), name = $('#cat-new-name').value.trim(), from = $('#cat-new-from').value, bad = $('#cat-new-err');
    const say = (t) => { bad.textContent = t; bad.hidden = false; $('#cat-new-id').setAttribute('aria-invalid', 'true'); $('#cat-new-id').focus(); };
    if (!/^[a-z0-9][a-z0-9-]*$/.test(id)) { say('Use lowercase letters, digits and dashes, starting with a letter or digit.'); return; }
    Bridge.call('add_catalogue_brand', kind, id, name, from).then((r) => { S.tab[`cb_${kind}`] = id; catReply(r, `Brand ${name || id} added, pending`); }).catch((e) => say(e.message.replace(/^The library cannot take this change: /, '')));
  };

  /* Each redraw keeps the focus on the element with the same id (ui.js holdFocus): rows, chips and headings have ids. */
  const redraw = (say) => { F.say = say == null ? '' : say; App.render(); };
  const focus = (sel) => { const n = $(sel); if (n) n.focus(); };
  ACTIONS['lib-select'] = (el) => {
    S.selectedDevice = el.dataset.id; S.tab.libdetail = 'overview'; F.detail = true; App.render();
    const back = $('.lib-back'); if (back && back.offsetParent) back.focus();  // a narrow page: the pane is its own view
  };
  ACTIONS['lib-back'] = () => {
    F.detail = false; App.render();
    const r = document.getElementById(`lib-row-${S.selectedDevice}`); if (r) { r.focus(); r.scrollIntoView({ block: 'nearest' }); }
  };
  document.addEventListener('keydown', (e) => { const r = e.target.closest && e.target.closest('tr.clickable[data-action^="lib-"]'); if (r && e.target === r && (e.key === 'Enter' || e.key === ' ')) { e.preventDefault(); r.click(); } });  /* a button in the row keeps its own keys */
  ACTIONS['lib-open'] = (el) => {
    const id = el.dataset.id;
    F.open = F.open.includes(id) ? F.open.filter((x) => x !== id) : [...F.open, id];
    App.render(); const n = $(`[data-action="lib-open"][data-id="${CSS.escape(id)}"]`); n && n.focus();
  };
  ACTIONS['lib-flat'] = () => { F.flat = !F.flat; redraw(); };
  document.addEventListener('change', (e) => { if (e.target.id === 'lib-cat') { F.cat = e.target.value; redraw(matchSay()); } if (e.target.id === 'lib-ver') { F.ver = e.target.value; redraw(matchSay()); } });
  ACTIONS['lib-cat'] = () => {}; ACTIONS['lib-ver'] = () => {};
  ACTIONS['lib-alt'] = () => { F.alt = !F.alt; redraw(matchSay()); };
  ACTIONS['lib-assumed'] = () => { F.assumed = !F.assumed; redraw(matchSay()); };
  /* the headings: ascending, descending, then the library's order; another heading starts at ascending */
  ACTIONS['lib-sort'] = (el) => {
    const k = el.dataset.key, s = F.sort;
    F.sort = s.key !== k ? { key: k, dir: 'asc' } : s.dir === 'asc' ? { key: k, dir: 'desc' } : { key: '', dir: '' };
    redraw(sortSay());
  };
  ACTIONS['lib-unsort'] = () => { const k = F.sort.key; F.sort = { key: '', dir: '' }; redraw(sortSay()); focus(`#lib-sort-${k}`); };
  ACTIONS['lib-panel'] = () => {
    F.panel = !F.panel; App.render();
    if (!F.panel) { focus('#lib-filters'); return; }
    focus('#lib-pop .chip[tabindex="0"], #lib-pop input');
    const p = $('#lib-pop'); if (p) p.scrollIntoView({ block: 'nearest' });
  };
  ACTIONS['lib-chip'] = (el) => {
    if (el.getAttribute('aria-disabled') === 'true') return;  // no part would be left: the chip stays and does nothing
    const g = filterGroup(el.dataset.g), v = el.dataset.v;
    if (g.flag) F.f[g.id] = !F.f[g.id];
    else F.f[g.id] = F.f[g.id].includes(v) ? F.f[g.id].filter((x) => x !== v) : [...F.f[g.id], v];
    redraw(matchSay());
  };
  ACTIONS['lib-off'] = (el) => {
    const g = el.dataset.g, v = el.dataset.v;
    if (g === 'cat') F.cat = ''; else if (g === 'ports') F.f.ports = ''; else if (g === 'ver') F.ver = ''; else if (g === 'alt') F.alt = false; else if (g === 'assumed') F.assumed = false;
    else if (filterGroup(g).flag) F.f[g] = false; else F.f[g] = F.f[g].filter((x) => x !== v);
    redraw(`Filter removed. ${matchSay()}`); focus('#lib-filters');
  };
  ACTIONS['lib-clear'] = () => { clearFilters(); redraw(`Filters cleared. ${matchSay()}`); focus('#lib-filters'); };
  ACTIONS['lib-clearq'] = () => { F.q = ''; redraw(matchSay()); focus('#lib-q'); };
  const onList = () => App.route().a === 'library' && !App.route().b && !!$('#main .lib-list');
  document.addEventListener('keydown', (e) => {
    if (!onList() || $('#overlay .dialog')) return;
    if (e.key === 'Escape' && F.panel) { e.preventDefault(); F.panel = false; App.render(); focus('#lib-filters'); return; }
    const back = $('.lib-back');
    if (e.key === 'Escape' && F.detail && back && back.offsetParent) { e.preventDefault(); ACTIONS['lib-back'](); return; }
    const r = e.target.closest && e.target.closest('tr.clickable[data-action="lib-select"]');
    if (r && e.target === r) {
      const list = [...document.querySelectorAll('#main tr.clickable[data-action="lib-select"]')], i = list.indexOf(r);
      const to = { ArrowDown: list[i + 1], ArrowUp: list[i - 1], Home: list[0], End: list[list.length - 1] }[e.key];
      if (to) { e.preventDefault(); to.focus(); }
    }
    /* the chips of a group are one tab stop; the arrows move among them */
    const c = e.target.closest && e.target.closest('#lib-pop .chip');
    if (c && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) {
      const list = [...c.parentElement.querySelectorAll('.chip')], i = list.indexOf(c), n = list[(i + (e.key === 'ArrowRight' ? 1 : list.length - 1)) % list.length];
      e.preventDefault(); list.forEach((x) => { x.tabIndex = -1; }); n.tabIndex = 0; n.focus();
    }
  });
  /* a press outside the popover closes it; read before the press's own action redraws the page under it */
  document.addEventListener('click', (e) => {
    if (!F.panel || !onList() || e.target.closest('#lib-pop, #lib-filters')) return;
    F.panel = false;
    if (!e.target.closest('[data-action]')) App.render();
  }, true);
  /* Coming back to the list, the selected row is scrolled into view: now when the shell has drawn the list already
     (its own hashchange listener runs first), else once the list has been read. */
  const showSelected = () => { const r = document.getElementById(`lib-row-${S.selectedDevice}`); if (r) r.scrollIntoView({ block: 'nearest' }); return !!r; };
  window.addEventListener('hashchange', () => {
    F.panel = false;
    if (App.route().a === 'library' && !App.route().b) F.back = !(onList() && showSelected());
  });
  SCREENS.libraryAfter = () => { if (F.back && onList()) { F.back = false; showSelected(); } };
  /* the keys this list handles, for the Keys and words dialog (M169) */
  if (App.registerKeys) {
    App.registerKeys({ id: 'library-list', title: 'Library: the Devices list', route: 'library', rows: [
      { keys: ['Enter', 'Space'], join: 'or', does: 'On Filters: open or close the filters. On a column heading: sort by it, then reverse, then back to the library’s order.' },
      { keys: ['↑', '↓', 'Home', 'End'], join: 'or', does: 'On a row: move to the previous, next, first or last row.' },
      { keys: ['Enter', 'Space'], join: 'or', does: 'On a row: select it. On a narrow window this opens the detail as its own view; Esc returns to the list.' },
      { keys: ['←', '→'], join: 'or', does: 'In the filters: move between the chips of a group. Tab goes to the next group.' },
      { keys: ['Enter', 'Space'], join: 'or', does: 'In the filters: turn the chip on or off.' },
      { keys: ['Esc'], does: 'Close the filters and return to the Filters button.' }
    ] });
  }
  ACTIONS.copy = (el) => {
    const text = el.dataset.v;
    const fallback = () => { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); };
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).catch(fallback).then(() => toast(`Copied ${text}`));
  };
  ACTIONS.noop = (el, e) => e.preventDefault();
  /* typing redraws the list; the shell keeps the focus and the caret in the box (holdFocus by id) */
  document.addEventListener('input', (e) => {
    if (e.target.id === 'lib-q') { F.q = e.target.value; F.say = matchSay(); App.render(); }
    if (e.target.id === 'lib-f-ports') { F.f.ports = e.target.value.trim(); F.say = matchSay(); App.render(); }
  });

  /* ---------- Import and versions ---------- */
  function importScreen() {
    const t = S.libTab;
    return `<div class="page">${pageHead('Import library update', 'Check what a package changes before it replaces anything. Nothing is installed until you confirm.', '',
      `<a href="#/library">Library</a>${icon('chevr')}<span>Import update</span>`)}
      ${tabs('libtab', [['import', 'Import package'], ['versions', 'Installed versions']], t === 'import' ? 'import' : 'versions', 'Library tasks').replace(/data-group="libtab"/g, 'data-group="libtab2"')}
      ${t === 'import' ? importFlow() : versionsView()}</div>`;
  }
  ACTIONS.tab2 = null;
  const origTab = ACTIONS.tab;
  ACTIONS.tab = (el) => { if (el.dataset.group === 'libtab2') { S.libTab = el.dataset.value; App.render(); const n = document.getElementById(el.id); n && n.focus(); } else { if (el.dataset.group === 'libview') HEALTH.state = 'idle'; origTab(el); } };

  /* Refusals: what the first failed check means for the person importing (docs/ui/screens.md, Refusals). */
  const REFUSALS = {
    downgrade: { title: 'This package is older than the installed library', body: 'To go back to a version you already have, use Installed versions → Make active.', force: 'Install anyway (downgrade)' },
    already_installed: { title: 'This version is already installed', body: 'There is nothing new to import.', force: 'Reinstall and make active' },
    incompatible: { title: 'This package needs a newer version of the app', body: 'Install the newer app, then import this package again. Your current library is unchanged.' },
    invalid_package: { title: 'The package is damaged or is not a library package', body: 'Nothing was installed. Ask the sender for a new copy, or download it again.' },
    validation_failed: { title: 'The library in this package has errors', body: 'Nothing was installed. Send the details below to whoever maintains the library.' },
    store_damaged: { title: 'The installed libraries need attention', body: 'Make a version active under Installed versions, or import a package again.' }
  };
  const IMP = { step: 'choose', path: '', preview: null, force: false, result: null };

  function importFlow() {
    const L = lib();
    if (IMP.step === 'choose') return `<div class="drop" data-action="pick-file" id="drop" tabindex="0" role="button" aria-label="Choose a library package">${icon('pkg', 'i--lg')}<h3 class="lib-drop-title">Choose a .bomlib file</h3><p>The package is checked before anything is installed.</p><button class="btn btn--primary" data-action="pick-file">${icon('folder')}Choose package…</button></div>
      <p class="muted small lib-mt-3">You can also double-click a .bomlib file in Windows to import it. ${L ? `Currently installed: ${esc(L.name)} ${esc(L.version)}.` : LIB.errors.overview ? 'The active library could not be read; see Installed versions.' : 'No library is installed yet.'}</p>`;
    if (IMP.step === 'checking') return `<div class="stack lib-mw-520"><h3>Checking ${esc(IMP.path.split(/[\\/]/).pop())}</h3><div class="progress" role="progressbar" aria-label="Checking"><i class="lib-progress-40"></i></div><p class="muted">Verifying checksums, the library and its version. Nothing is installed.</p></div>`;
    const p = IMP.preview, m = p.manifest;
    if (IMP.step === 'importing') return `<div class="stack lib-mw-520"><h3>Installing ${esc(m.name)} ${esc(m.version)}</h3><div class="progress" role="progressbar" aria-label="Installing"><i class="lib-progress-60"></i></div><p class="muted">Copying files and keeping the previous version for rollback…</p></div>`;
    if (IMP.step === 'done') {
      const r = IMP.result;
      return `${banner('ok', `<b>${esc(r.manifest.name)} ${esc(r.manifest.version)} is now active.</b> ${r.previous ? `Version ${esc(r.previous)} is kept, so you can go back under Installed versions.` : ''}`, '<button class="btn btn--secondary btn--sm" data-action="import-cancel">Import another…</button><button class="btn btn--secondary btn--sm" data-action="goto" data-to="#/library">View library</button>')}
      ${r.previous ? `<div class="lib-mt-3">${banner('info', `Projects built with ${esc(r.previous)} show a warning in Checks until they are built again with ${esc(r.manifest.version)}.`)}</div>` : ''}`;
    }
    const failed = p.checks.find((c) => c.status === 'failed');
    const active = p.previous || (m && S.library && S.library.name === m.name ? S.library.version : '');
    const refusal = failed ? REFUSALS[failed.kind] || { title: 'This package cannot be imported', body: '' } : null;
    const forced = IMP.force && !failed;
    const d = p.diff;
    const n = d ? { a: d.added.length, c: Object.keys(d.changed).length, r: d.removed.length, f: d.files_added.length + d.files_changed.length + d.files_removed.length } : null;
    const kb = (b) => (b == null ? '—' : b < 1024 ? `${b} bytes` : `${Math.round(b / 1024)} KB`);
    return `<div class="stack lib-mw-920">
      ${refusal ? banner('bad', `<b>${esc(refusal.title)}</b><div>${esc(failed.detail)}</div>${refusal.body ? `<div>${esc(refusal.body)}</div>` : ''}${refusal.force ? `<label class="check lib-mt-8px"><input type="checkbox" data-action="force-toggle"> ${esc(refusal.force)}</label>` : ''}`) : ''}
      ${forced ? banner('warn', `<b>Forced.</b> ${esc((p.checks.find((c) => c.status === 'warning') || {}).detail || '')}`, '<button class="btn btn--secondary btn--sm" data-action="force-off">Undo</button>') : ''}
      <div class="lib-halves">
        <section><h3>Package</h3><dl class="kv lib-kv-130"><dt>File</dt><dd class="mono">${esc(p.file_name)}</dd><dt>Size</dt><dd>${kb(p.package_size)}</dd>
          ${m ? `<dt>Library</dt><dd>${esc(m.name)}</dd><dt>Version</dt><dd><b>${esc(m.version)}</b> <span class="muted">(${active ? `active ${esc(active)}` : 'first install'})</span></dd><dt>Library schema</dt><dd>${esc(m.schema_version)}</dd><dt>Needs app</dt><dd>${esc(m.min_app_version)} or later</dd><dt>Built</dt><dd>${esc(String(m.created).replace('T', ' ').slice(0, 16))}</dd>` : ''}</dl>
        ${m && m.release_notes ? `<h3 class="lib-mt-4">Release notes</h3><p class="lib-mt-6px">${esc(m.release_notes)}</p>` : ''}</section>
        <section><h3>Verification</h3><ul class="checklist lib-mt-2">${App.checkList(p.checks)}</ul></section></div>
      ${d ? `<section><h3>What changes</h3>
        ${n.a + n.c + n.r + d.catalogues_changed.length + n.f === 0 ? '<p class="muted lib-mt-6px">No changes.</p>' : `
        <div class="row lib-badges">${badge('ok', `${n.a} added`)}${badge('info', `${n.c} changed`)}${badge('bad', `${n.r} removed`)}${d.catalogues_changed.length ? badge('plain', `${d.catalogues_changed.length} catalogues changed`) : ''}${n.f ? badge('plain', `${n.f} data files`) : ''}</div>
        <div class="diff-list table-wrap lib-px-4">
          ${group('Added parts', d.added.map((x) => [x, '']), 'ok')}${group('Changed parts', Object.entries(d.changed).map(([k, v]) => [k, v.join(', ')]), 'info', true)}${group('Removed parts', d.removed.map((x) => [x, '']), 'bad')}
          ${group('Changed catalogues', d.catalogues_changed.map((c) => [c, '']), 'plain')}
          ${group('Device-database files', [...d.files_added.map((f) => [f, 'added']), ...d.files_changed.map((f) => [f, 'changed']), ...d.files_removed.map((f) => [f, 'removed'])], 'plain')}
        </div>`}</section>` : ''}
      <div class="actionbar">
        <button class="btn btn--primary" data-action="do-import" ${p.can_import && m ? '' : 'disabled'}>${icon('check')}Import and activate ${m ? esc(m.version) : ''}</button>
        <button class="btn btn--secondary" data-action="import-cancel">Choose a different package</button></div></div>`;
  }
  const group = (title, items, kind, fields) => items.length ? `<details ${kind === 'info' || kind === 'bad' ? 'open' : ''}><summary>${icon('chevr', 'chev')}${esc(title)} ${badge(kind, items.length)}</summary><div class="items">${items.map(([a, b]) => `<div><span class="mono">${esc(a)}</span><span class="muted">${fields && b ? 'fields: ' + esc(b) : esc(b)}</span></div>`).join('')}</div></details>` : '';
  const fail = (err) => { toast(err.kind === 'no_backend' ? 'Importing works in the app, not in a browser.' : err.message, 'error'); };
  function review(force) {
    IMP.force = force; IMP.step = 'checking'; App.render();
    return Bridge.call('preview_library_import', IMP.path, force)
      .then((preview) => { IMP.preview = preview; IMP.step = 'review'; })
      .catch((err) => { IMP.step = 'choose'; fail(err); })
      .then(() => {
        App.render();
        const next = $(force ? '[data-action="force-off"]' : '[data-action="force-toggle"]') || $('[data-action="do-import"]:not([disabled])') || $('[data-action="import-cancel"]');
        if (next) next.focus();  // keep the keyboard where the person is working
      });
  }
  ACTIONS['pick-file'] = () => {
    Bridge.call('choose_file', 'bomlib').then((path) => { if (path) { IMP.path = path; review(false); } }).catch(fail);
  };
  ACTIONS['show-versions'] = () => { S.libTab = 'versions'; go('#/library/import'); };
  /* M129: Home's library-update banner reviews the package the app ships, as Choose package… would. */
  ACTIONS['lib-review-package'] = (el) => { IMP.path = el.dataset.path; S.libTab = 'import'; go('#/library/import'); review(false); };
  ACTIONS['import-cancel'] = () => { IMP.step = 'choose'; IMP.preview = null; App.render(); };
  ACTIONS['force-toggle'] = () => review(true);
  ACTIONS['force-off'] = () => review(false);
  ACTIONS['do-import'] = () => {
    IMP.step = 'importing'; App.render();
    Bridge.call('import_library', IMP.path, IMP.force)
      .then((result) => { IMP.result = result; IMP.step = 'done'; toast(`Library ${result.manifest.version} is active`); return reloadLibrary(); })
      .catch((err) => { IMP.step = 'review'; fail(err); App.render(); });
  };
  window.addEventListener('hashchange', () => { if (IMP.step === 'done') ACTIONS['import-cancel'](); });  // the next visit starts fresh
  /* A file dropped on the window must not replace the app page. */
  const isFile = (e) => e.dataTransfer && [...e.dataTransfer.types].includes('Files');
  ['dragover', 'drop'].forEach((t) => window.addEventListener(t, (e) => { if (!isFile(e)) return; e.preventDefault(); if (t === 'drop') toast('Use "Choose package…" to pick the file.', 'info'); }));

  function versionsView() {
    const L = lib(), list = versions();
    if (LIB.errors.versions) return loadError('versions', 'The installed versions could not be read.');
    if (!L && !list.length) return `<p class="muted">No library is installed yet.</p>`;
    return `<div class="table-wrap lib-mw-980"><table class="table table--comfort"><thead><tr><th>Version</th><th>Released</th><th>Notes</th><th class="num">Projects</th><th>State</th><th class="lib-w-130"><span class="sr-only">Actions</span></th></tr></thead><tbody>
      ${list.map((v) => `<tr><td class="mono">${esc(v.version)}${localOf(v.version) ? ` ${badge('info', 'Local')}` : ''}</td><td class="nowrap">${localOf(v.version) ? `Applied ${esc(day(v.released))}` : esc(day(v.released))}</td><td class="wrap">${esc(v.notes || '')}</td><td class="num">${v.projects}</td><td>${v.active ? badge('ok', 'Active', 'check') : ''} ${v.problem ? `${badge('bad', 'Problem', 'error')}<span class="cell-sub">${esc(v.problem)}</span>` : v.active ? '' : badge('plain', 'Installed')}</td><td>${v.active ? '' : `<button class="btn btn--secondary btn--sm" data-action="rollback" data-v="${esc(v.version)}" ${v.problem ? 'disabled' : ''}>Make active</button>`}</td></tr>`).join('')}</tbody></table></div>
      <p class="muted small lib-note">Making an older version active does not change any project file. Projects keep the version they record, and the check report tells you when it differs from the active one.</p>`;
  }
  ACTIONS.rollback = (el) => { const L = lib(); dialog({ title: `Make ${esc(el.dataset.v)} active?`, body: `<p>The library switches to ${esc(el.dataset.v)} for every project on this PC. ${L ? `Version ${esc(L.version)} stays installed.` : ''}</p>`, actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="activate-version" data-v="${esc(el.dataset.v)}">Make ${esc(el.dataset.v)} active</button>` }); };
  ACTIONS['activate-version'] = (el) => {
    closeDialog();
    const name = LIB.versions && LIB.versions.name;
    Bridge.call('activate_library_version', name, el.dataset.v)
      .then((v) => { toast(`Library ${v} is now active`); return reloadLibrary(); })
      .catch(fail);
  };
})();
