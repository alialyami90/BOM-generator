/* The Library's Devices list of plan N2 (M140, proposed, not approved): search by every word, a Filters popover with the
   active filters under the toolbar, sortable column headings, and a detail pane that becomes a second view on a narrow
   window. Data: DB.n2 (data-libn2.js), the field set of screens.md "Library list: the field set" and nothing else.
   Reached from Prototype states > Library list (N2, proposed). screens-library.js hands over to App.libN2.view() while S.libN2 is on. */
(function () {
  const { esc, S, ACTIONS, badge, select, verified, go, toast, $ } = App;
  const P = DB.n2.parts;
  const MINUS = '−';
  const ACR = { io: 'IO', gps: 'GPS', rtac: 'RTAC', sfp: 'SFP', kvm: 'KVM' };
  const catName = (c) => c.split('_').map((w) => ACR[w] || w).join(' ').replace(/^./, (m) => m.toUpperCase());
  const TIER = { low: 'Low tier', mid: 'Mid tier', high: 'High tier' };
  const STATE = { draft: ['warn', 'Draft'], reviewed: ['info', 'Reviewed'], obsolete: ['bad', 'Obsolete'] };
  const makeModel = (d) => (d.model && d.make && d.model.toLowerCase().startsWith(d.make.toLowerCase()) ? esc(d.model) : `${esc(d.make)} <span class="muted">${esc(d.model)}</span>`);
  const nameOf = (d) => (d.make && d.model ? makeModel(d) : `${esc(d.description)}${d.make || d.model ? ` <span class="muted">${esc(d.make || d.model)}</span>` : ''}`);
  const role = (d) => (d.category === 'network_switch' && d.purdue_level ? `${d.purdue_level} switch` : catName(d.category));

  /* ---------- the view's state: kept while the person is on other screens, not saved to disk ---------- */
  const fresh = () => ({ level: new Set(), supply: new Set(), feed: false, cold: false, rack: false, speed: new Set(), medium: new Set(), ports: '' });
  const N2 = { q: '', cat: '', ver: '', alt: false, assumed: false, flat: false, open: [], sort: { key: '', dir: '' }, panel: false, sel: '', detail: false, f: fresh(), say: '' };

  /* ---------- search: the one function the part picker shares (components.md "Part search") ----------
     Every word must match somewhere in make, model, ordering code, part id, description, role and tags. Case, spaces,
     dashes and dots are ignored. The parts are the API's; this decides nothing about them. */
  const norm = (s) => String(s == null ? '' : s).toLowerCase().replace(/[^a-z0-9]+/g, '');
  const words = (q) => String(q || '').split(/\s+/).map(norm).filter(Boolean);
  const hay = (d) => (d._h || (d._h = [d.make, d.model, d.ordering_code, d.part_id, d.description, role(d), catName(d.category), d.port_total ? d.port_total + '-port' : '', ...d.tags].map(norm).join('|')));
  const found = (d, ws) => ws.every((w) => hay(d).includes(w));
  /* why a part was found when the row shows none of it: the ordering code, the part id or the description */
  const why = (d, ws) => {
    const shown = [d.make, d.model, role(d), d.tier, ...(d.tags || [])].map(norm).join('|');
    const miss = ws.filter((w) => !shown.includes(w));
    if (!miss.length) return '';
    if (miss.some((w) => norm(d.ordering_code).includes(w))) return `Code <span class="mono">${esc(d.ordering_code)}</span>`;
    if (miss.some((w) => norm(d.part_id).includes(w))) return `Part ID <span class="mono">${esc(d.part_id)}</span>`;
    if (d.make && d.model && miss.some((w) => norm(d.description).includes(w))) return esc(d.description);
    return '';
  };

  /* ---------- the filters: they read the part's own fields, never its tags, so a part added in the app is filtered like a shipped one ---------- */
  const supplyKey = (d) => (d.supply_type && d.voltage_v ? `${d.voltage_v} V ${d.supply_type === 'VDC' ? 'DC' : 'AC'}` : null);
  const mediumOf = (g) => (g.kind === 'sfp_slot' ? 'SFP' : g.media);
  const pass = (d, f) => {
    if (f.level.size && !f.level.has(d.purdue_level)) return false;
    if (f.supply.size && !f.supply.has(supplyKey(d))) return false;
    if (f.feed && d.power_supplies !== 2) return false;
    if (f.cold && !(d.operating_temp_c && d.operating_temp_c.min <= -40)) return false;
    if (f.rack && !(d.height_u >= 1)) return false;
    if ((f.speed.size || f.medium.size) && !d.ports.some((g) => (!f.speed.size || f.speed.has(g.speed)) && (!f.medium.size || f.medium.has(mediumOf(g))))) return false;
    if (/^[1-9]\d*$/.test(f.ports) &&!(d.port_total >= Number(f.ports))) return false;
    return true;
  };
  const record = (d) => (!N2.ver || N2.ver === d.verified) && (!N2.alt || d.has_alternatives) && (!N2.assumed || d.assumed);
  const textOk = (d) => !words(N2.q).length || found(d, words(N2.q));
  const match = (d) => textOk(d) && (!N2.cat || N2.cat === d.category) && record(d) && pass(d, N2.f);

  /* chip groups, in the order the popover draws them; values are what the library has, in a fixed order */
  const present = (fn) => [...new Set(P.flatMap(fn).filter(Boolean))];
  const ORDER_SPEED = ['100M', '1G', '2.5G', '5G', '10G', '25G'];
  const GROUPS = [
    { id: 'level', label: 'Level', help: 'The network level the part sits at.', values: () => ['L1', 'L2', 'EXT', 'L3'].filter((v) => P.some((d) => d.purdue_level === v)), word: (v) => v, kind: 'set' },
    { id: 'supply', label: 'Supply', help: 'The stated supply, voltage and type.', values: () => present((d) => [supplyKey(d)]).sort((a, b) => (a.endsWith('DC') === b.endsWith('DC') ? parseFloat(a) - parseFloat(b) : a.endsWith('DC') ? -1 : 1)), word: (v) => v, kind: 'set' },
    { id: 'feed', label: 'Feed', help: 'Two supplies.', values: () => ['dual'], word: () => 'Dual feed', kind: 'flag', key: 'feed', chip: 'Dual feed' },
    { id: 'cold', label: 'Rated to', help: 'Rated down to this temperature or lower.', values: () => ['cold'], word: () => `Rated to ${MINUS}40 °C`, kind: 'flag', key: 'cold', chip: `Rated to ${MINUS}40 °C` },
    { id: 'rack', label: 'Mounting', help: 'Takes 1 U or more of a rack.', values: () => ['rack'], word: () => 'Rack-mount', kind: 'flag', key: 'rack', chip: 'Rack-mount' },
    { id: 'speed', label: 'Port speed', help: 'A port group of this speed.', values: () => ORDER_SPEED.filter((v) => P.some((d) => d.ports.some((g) => g.speed === v))), word: (v) => v, kind: 'set', pre: 'Speed' },
    { id: 'medium', label: 'Port medium', help: 'RJ45 copper, MM multi-mode fibre, SM single-mode fibre, or an SFP slot. A speed and a medium together mean one port group that has both.', values: () => ['RJ45', 'MM', 'SM', 'SFP'].filter((v) => P.some((d) => d.ports.some((g) => mediumOf(g) === v))), word: (v) => v, kind: 'set', pre: 'Medium' }
  ];
  const withOne = (g, v) => { const f = { ...N2.f, level: new Set(N2.f.level), supply: new Set(N2.f.supply), speed: new Set(N2.f.speed), medium: new Set(N2.f.medium) }; if (g.kind === 'flag') f[g.key] = true; else f[g.id] = new Set([v]); return f; };
  /* the number of parts the list would show if this chip were the only one pressed in its group */
  const countOf = (g, v) => { const f = withOne(g, v); return P.filter((d) => textOk(d) && (!N2.cat || N2.cat === d.category) && record(d) && pass(d, f)).length; };
  const isOn = (g, v) => (g.kind === 'flag' ? N2.f[g.key] : N2.f[g.id].has(v));
  const active = () => {
    const out = [];
    if (N2.cat) out.push({ g: 'cat', v: '', label: `Category: ${catName(N2.cat)}` });
    GROUPS.forEach((g) => (g.kind === 'flag' ? (N2.f[g.key] ? out.push({ g: g.id, v: '', label: g.chip }) : 0) : [...N2.f[g.id]].forEach((v) => out.push({ g: g.id, v, label: `${g.pre || g.label}: ${v}` }))));
    if (/^[1-9]\d*$/.test(N2.f.ports)) out.push({ g: 'ports', v: '', label: `At least ${N2.f.ports} ports` });
    if (N2.ver) out.push({ g: 'ver', v: '', label: `Data: ${N2.ver[0].toUpperCase()}${N2.ver.slice(1)}` });
    if (N2.alt) out.push({ g: 'alt', v: '', label: 'Has alternatives' });
    if (N2.assumed) out.push({ g: 'assumed', v: '', label: 'Assumed values' });
    return out;
  };
  const clearAll = () => { N2.f = fresh(); N2.cat = ''; N2.ver = ''; N2.alt = false; N2.assumed = false; };

  /* ---------- sorting: a column sorts its first line; parts that state nothing for it come last either way ---------- */
  const RANK = { unverified: 0, partial: 1, confirmed: 2 };
  const SORTS = {
    device: { label: 'Device', say: ['A to Z', 'Z to A'], val: (d) => `${d.make || ''} ${d.model || d.description}`, cmp: (a, b) => a.localeCompare(b, 'en', { numeric: true, sensitivity: 'base' }) },
    ports: { label: 'Ports', say: ['fewest ports first', 'most ports first'], val: (d) => d.port_total, cmp: (a, b) => a - b },
    supply: { label: 'Supply', say: ['lowest voltage first', 'highest voltage first'], val: (d) => (d.voltage_v == null ? null : d.voltage_v + (d.supply_type === 'VAC' ? 0.5 : 0)), cmp: (a, b) => a - b },
    data: { label: 'Data', say: ['weakest record first', 'strongest record first'], val: (d) => (d.verified ? RANK[d.verified] : null), cmp: (a, b) => a - b }
  };
  const sorter = () => { const s = SORTS[N2.sort.key]; if (!s) return null; const sign = N2.sort.dir === 'desc' ? -1 : 1; return (a, b) => { const x = s.val(a), y = s.val(b); if (x == null && y == null) return 0; if (x == null) return 1; if (y == null) return -1; return sign * s.cmp(x, y); }; };
  const sortSay = () => { const s = SORTS[N2.sort.key]; return s ? `Sorted by ${s.label.toLowerCase()}, ${s.say[N2.sort.dir === 'desc' ? 1 : 0]}.` : 'In the library’s order.'; };

  /* ---------- rows: originals, each with its alternatives folded under it (M84) ---------- */
  function rows() {
    const cmp = sorter();
    if (N2.flat) { const l = P.filter(match); if (cmp) l.sort(cmp); return l.map((d) => ({ d, depth: 0, kids: 0, open: false, hit: true })); }
    const kids = {}, rank = Object.keys(TIER);
    P.forEach((d) => { if (d.original) (kids[d.original] = kids[d.original] || []).push(d); });
    Object.values(kids).forEach((k) => k.sort((a, b) => (a.make || '').localeCompare(b.make || '') || rank.indexOf(a.tier) - rank.indexOf(b.tier)));
    const shownOriginals = P.filter((d) => !d.original).map((d) => { const own = kids[d.part_id] || [], hit = match(d), shown = hit ? own : own.filter(match); return { d, own, hit, shown }; }).filter((x) => x.hit || x.shown.length);
    if (cmp) shownOriginals.sort((a, b) => cmp(a.d, b.d));
    return shownOriginals.flatMap(({ d, hit, shown }) => {
      const open = !hit || N2.open.includes(d.part_id);
      return [{ d, depth: 0, kids: shown.length, open, hit }, ...(open ? shown.map((k) => ({ d: k, depth: 1, kids: 0, open: false, hit: match(k) })) : [])];
    });
  }

  /* ---------- cells ---------- */
  const groupText = (g) => `${g.count} × ${g.speed} ${mediumOf(g)}`;
  const facts = (d) => [d.height_u >= 1 ? `${d.height_u} U` : '', d.operating_temp_c ? `${d.operating_temp_c.min < 0 ? MINUS : ''}${Math.abs(d.operating_temp_c.min)} to ${d.operating_temp_c.max} °C` : ''].filter(Boolean);
  const nameCell = (r, ws) => {
    const d = r.d, st = STATE[d.state] ? ` ${badge(...STATE[d.state])}` : '';
    const toggle = r.kids && r.hit ? ` <button class="link-btn" data-action="n2-open" data-id="${esc(d.part_id)}" aria-expanded="${r.open}">${icon(r.open ? 'chevd' : 'chevr')}${r.kids} alternative${r.kids === 1 ? '' : 's'}</button>` : '';
    const sub = [r.depth ? TIER[d.tier] : [role(d), TIER[d.tier]].filter(Boolean).join(' · '), ...facts(d)].filter(Boolean).join(' · ');
    const w = ws.length ? why(d, ws) : '';
    return `<td class="n2-name"${r.depth ? ' style="padding-left:var(--space-6)"' : ''}>${nameOf(d)}${st}<span class="cell-sub">${esc(sub)}${toggle}</span>${w ? `<span class="cell-sub n2-why" title="${esc(w.replace(/<[^>]+>/g, ''))}">${w}</span>` : ''}</td>`;
  };
  const portsCell = (d) => {
    const g = d.ports.map(groupText).join(', ');
    if (!d.ports.length) return '<td class="n2-ports"><span class="sr-only">No ports</span></td>';
    return `<td class="n2-ports">${d.port_total != null ? `${d.port_total} port${d.port_total === 1 ? '' : 's'}` : esc(groupText(d.ports[0]))}${d.port_total != null ? `<span class="cell-sub n2-clamp" title="${esc(g)}">${esc(g)}</span>` : ''}</td>`;
  };
  const supplyCell = (d) => `<td class="n2-supply">${supplyKey(d) ? esc(supplyKey(d)) : '<span class="muted">—</span>'}${d.unit_power_w || d.power_supplies === 2 ? `<span class="cell-sub">${[d.unit_power_w ? `${d.unit_power_w} W` : '', d.power_supplies === 2 ? 'dual feed' : ''].filter(Boolean).join(' · ')}</span>` : ''}</td>`;
  const dataCell = (d) => `<td class="n2-data">${d.verified ? verified(d.verified) : ''}${d.assumed ? `<span class="cell-sub">${badge('warn', 'Assumed', 'warn').replace('<span ', '<span title="A sized figure has no datasheet or contractor source" ')}</span>` : ''}</td>`;
  const th = (key) => {
    const s = SORTS[key], on = N2.sort.key === key, dir = on ? (N2.sort.dir === 'desc' ? 'descending' : 'ascending') : 'none';
    return `<th scope="col" aria-sort="${dir}"><button type="button" class="n2-sort" data-action="n2-sort" data-key="${key}">${s.label}${icon(on ? (dir === 'ascending' ? 'chevu' : 'chevd') : 'sort')}<span class="sr-only">${on ? `, sorted ${dir}. Press to ${dir === 'ascending' ? 'reverse' : 'return to the library’s order'}` : ', not sorted. Press to sort'}</span></button></th>`;
  };

  /* ---------- the toolbar, the popover and the active filters ---------- */
  const chip = (g, v, i0) => {
    const on = isOn(g, v), n = countOf(g, v), zero = !on && n === 0;
    return `<button type="button" class="chip${zero ? ' is-zero' : ''}" aria-pressed="${on}"${zero ? ' aria-disabled="true"' : ''} tabindex="${i0 ? 0 : -1}" data-action="n2-chip" data-g="${g.id}" data-v="${esc(v)}">${esc(g.word(v))} <span class="count">${n}</span></button>`;
  };
  /* three yes-or-no filters in one row; each narrows the list on its own */
  const alsoRow = () => `<div class="n2-g" role="group" aria-labelledby="n2g-also"><span class="n2-gl" id="n2g-also" title="Each is on or off. They narrow the list together.">Also</span><div class="n2-chips">${GROUPS.slice(2, 5).map((g, i) => chip(g, g.values()[0], i === 0)).join('')}</div></div>`;
  const popover = () => {
    const cats = [...new Set(P.map((d) => d.category))];
    const groupRow = (g) => { const vs = g.values(), first = Math.max(0, vs.findIndex((v) => isOn(g, v))); return `<div class="n2-g" role="group" aria-labelledby="n2g-${g.id}"><span class="n2-gl" id="n2g-${g.id}" title="${esc(g.help)}">${g.label}</span><div class="n2-chips">${vs.map((v, i) => chip(g, v, i === first)).join('')}</div></div>`; };
    const n = P.filter(match).length, devs = rows().filter((r) => !r.depth).length;
    return `<div class="popover n2-pop" id="n2-pop" role="dialog" aria-label="Filters"><div class="n2-pop-head"><b>Filters</b><button class="btn btn--ghost btn--icon btn--sm" data-action="n2-panel" aria-label="Close the filters">${icon('x')}</button></div>
      <div class="n2-pop-body">${groupRow(GROUPS[0])}${groupRow(GROUPS[1])}${alsoRow()}
        <div class="n2-g"><label class="n2-gl" for="n2-ports">Ports, at least</label><div class="n2-chips"><div class="input-affix" style="width:120px"><input class="input input--num input--mono" id="n2-ports" inputmode="numeric" value="${esc(N2.f.ports)}" placeholder="e.g. 24" ${/^\d*$/.test(N2.f.ports) ? '' : 'aria-invalid="true"'} aria-describedby="n2-ports-h"><span class="affix">ports</span></div><span class="muted small" id="n2-ports-h">${/^\d*$/.test(N2.f.ports) ? 'Counts every port of the part, SFP slots included.' : `<span class="err">${icon('error')}<span>Enter a whole number, for example 24.</span></span>`}</span></div></div>
        ${groupRow(GROUPS[5])}${groupRow(GROUPS[6])}
        <div class="n2-g"><label class="n2-gl" for="n2-ver">Data quality</label><div class="n2-chips">${select('n2-ver', [['', 'Any'], ['confirmed', 'Confirmed'], ['partial', 'Partial'], ['unverified', 'Unverified']], N2.ver, { cls: 'ctl' }).replace('data-dirty="1"', 'data-action="n2-ver"').replace('class="select ctl"', 'class="select" style="width:150px"')}
          <label class="check"><input type="checkbox" data-action="n2-alt" ${N2.alt ? 'checked' : ''}> Has alternatives</label><label class="check"><input type="checkbox" data-action="n2-assumed" ${N2.assumed ? 'checked' : ''}> Assumed values</label></div></div>
        <p class="muted small n2-note">A filter lists only the parts that state the figure: a part with no level, temperature, ports or supply is left out by that filter. The counts are parts, alternatives included.</p></div>
      <div class="n2-pop-foot"><span role="status" aria-live="polite"><b>${n}</b> parts match, ${devs} ${devs === 1 ? 'device' : 'devices'} listed</span><span class="sp"></span><button class="btn btn--ghost btn--sm" data-action="n2-clear" ${active().length ? '' : 'disabled'}>Clear all</button><button class="btn btn--primary btn--sm" data-action="n2-panel">Show ${n} ${n === 1 ? 'part' : 'parts'}</button></div></div>`;
  };
  const activeRow = () => {
    const a = active(); if (!a.length) return '';
    return `<div class="n2-active" role="group" aria-label="Filters that are on">${a.map((x) => `<button type="button" class="chip chip--x" data-action="n2-off" data-g="${x.g}" data-v="${esc(x.v)}" aria-label="Remove the filter ${esc(x.label)}">${esc(x.label)}${icon('x')}</button>`).join('')}<button class="link-btn" data-action="n2-clear">Clear filters</button></div>`;
  };

  /* ---------- the detail pane: the Overview of plan N19 is unchanged; here only what the list carries ---------- */
  function detail(d) {
    const ex = DB.n2.extra[d.part_id] || {};
    const kv = [['Part ID', `<span class="mono">${esc(d.part_id)}</span>`], ['Make', esc(d.make || '—')], ['Model', esc(d.model || '—')], ['Ordering code', `<span class="mono">${esc(d.ordering_code || '—')}</span>`], ['Category', esc(catName(d.category))],
      ['Function tags', d.tags.length ? `<span class="row" style="gap:4px">${d.tags.map((t) => badge('plain', t)).join('')}</span>` : '—'], ['Supply', esc(supplyKey(d) || '—')], ['Power', d.unit_power_w ? `${d.unit_power_w} W` : '—'],
      ['Ports', esc(d.ports.map(groupText).join(', ') || '—')], ['Height', d.height_u >= 1 ? `${d.height_u} U` : '—'], ['Temperature', esc(facts(d).filter((x) => /°C/.test(x)).join('') || '—')]];
    return `<aside class="detail n2-detail" aria-label="Device detail"><button class="btn btn--ghost btn--sm n2-back" data-action="n2-back">${icon('back')}Back to the list</button>
      <h2 style="font-size:18px">${nameOf(d)}</h2><p class="muted" style="margin-bottom:var(--space-3)">${esc(role(d))}${d.tier ? ` · ${esc(TIER[d.tier])}` : ''} · <span class="mono nowrap">${esc(d.part_id)}</span></p>
      <a class="btn btn--secondary btn--sm" style="margin-bottom:var(--space-3)" href="#/library/device/${encodeURIComponent(d.part_id)}">${icon('edit')}Edit device</a>
      <dl class="kv">${kv.map(([k, v]) => `<dt>${k}</dt><dd>${v}</dd>`).join('')}</dl>
      <p class="muted small" style="margin-top:var(--space-3)">Everything else in the pane (the figures with their sources, where used, the datasheet and the alternatives) is read for this part when it is selected, so the list carries none of it.${ex.tag_type ? '' : ''}</p></aside>`;
  }

  /* ---------- the view ---------- */
  function view() {
    const ws = words(N2.q), rs = rows(), top = rs.filter((r) => !r.depth), total = N2.flat ? P.length : P.filter((d) => !d.original).length;
    const sel = P.find((d) => d.part_id === N2.sel) || (rs[0] && rs[0].d);
    const count = N2.flat ? `${rs.length} of ${total} parts` : `${top.length} of ${total} devices`;
    const a = active();
    const head = `<tr>${th('device')}${th('ports')}${th('supply')}${th('data')}</tr>`;
    const body = rs.map((r) => `<tr class="clickable" tabindex="0" data-action="n2-select" data-id="${esc(r.d.part_id)}" aria-selected="${!!sel && sel.part_id === r.d.part_id}">${nameCell(r, ws)}${portsCell(r.d)}${supplyCell(r.d)}${dataCell(r.d)}</tr>`).join('') || empty(ws, a);
    return `<div class="n2-wrap${N2.detail ? ' is-detail' : ''}"${N2.demo ? ` style="max-width:${N2.demo}px"` : ''}><div class="toolbar n2-toolbar" role="search">
        <div class="input-wrap" style="width:400px;flex:0 1 400px"><label class="sr-only" for="lib-q">Search library</label>${icon('search')}<input class="input" id="lib-q" type="search" placeholder="Search make, model, code, or a figure such as 24-port" value="${esc(N2.q)}" autocomplete="off"></div>
        <label class="sr-only" for="n2-cat">Category</label>${select('n2-cat', [['', 'All categories'], ...[...new Set(P.map((d) => d.category))].map((c) => [c, catName(c)])], N2.cat, { cls: 'ctl' }).replace('data-dirty="1"', 'data-action="n2-cat"').replace('class="select ctl"', 'class="select" style="width:180px"')}
        <button type="button" class="btn btn--secondary" id="n2-filters" data-action="n2-panel" aria-expanded="${N2.panel}" aria-controls="n2-pop" aria-haspopup="dialog"${a.length ? ` aria-label="Filters, ${a.length} on"` : ''}>${icon('filter')}Filters${a.length ? ` <span class="n2-n">${a.length}</span>` : ''}</button>
        <label class="check"><input type="checkbox" data-action="n2-flat" ${N2.flat ? 'checked' : ''}> List every part</label>
        <span class="sp"></span><span class="muted small n2-count">${count}</span>${N2.panel ? popover() : ''}</div>
      ${activeRow()}
      <div class="n2-split"><div class="n2-listcol"><div class="table-wrap"><table class="table n2-table"><colgroup><col><col class="c-ports"><col class="c-supply"><col class="c-data"></colgroup><thead>${head}</thead><tbody>${body}</tbody></table>
        <div class="table-foot"><span>${N2.sort.key ? `${esc(sortSay())} <button class="link-btn" data-action="n2-unsort">Back to the library’s order</button>` : 'In the library’s order. Select a column heading to sort.'}</span></div></div></div>
        ${sel ? detail(sel) : ''}</div><div class="sr-only" id="n2-live" role="status" aria-live="polite">${esc(N2.say)}</div></div>`;
  }
  function empty(ws, a) {
    const parts = [ws.length ? `“${esc(N2.q.trim())}”` : '', a.map((x) => esc(x.label)).join(', ')].filter(Boolean);
    return `<tr class="empty-row"><td colspan="4"><b>No part matches ${parts.length ? parts.join(' with ') : 'this'}.</b><div class="muted small" style="margin-top:4px">${a.some((x) => ['level', 'cold', 'rack', 'speed', 'medium', 'ports', 'supply'].includes(x.g)) ? 'A filter leaves out the parts that do not state its figure. ' : ''}Check the spelling, or search by make, model, ordering code or a figure such as 24-port or 125 V DC.</div>
      <div class="row" style="justify-content:center;gap:var(--space-2);margin-top:var(--space-3)">${a.length ? '<button class="btn btn--secondary btn--sm" data-action="n2-clear">Clear the filters</button>' : ''}${ws.length ? '<button class="btn btn--secondary btn--sm" data-action="n2-clearq">Clear the search</button>' : ''}</div></td></tr>`;
  }
  App.libN2 = { view, N2 };

  /* ---------- actions; each re-renders the page and puts the focus back where it was ---------- */
  const redo = (focus, say) => { N2.say = say || ''; App.render(); const n = focus && ($(focus) || document.querySelector(focus)); if (n) n.focus(); };
  const sayCount = () => `${P.filter(match).length} parts match.`;
  ACTIONS['n2-select'] = (el) => { N2.sel = el.dataset.id; N2.detail = true; App.render(); const r = document.querySelector(`tr[data-id="${CSS.escape(el.dataset.id)}"]`); if (r && !N2.detail) r.focus(); const b = document.querySelector('.n2-back'); if (b && b.offsetParent) b.focus(); else if (r) r.focus(); };
  ACTIONS['n2-back'] = () => { N2.detail = false; App.render(); const r = document.querySelector(`tr[data-id="${CSS.escape(N2.sel)}"]`); if (r) { r.focus(); r.scrollIntoView({ block: 'nearest' }); } };
  ACTIONS['n2-open'] = (el, e) => { e.stopPropagation(); const id = el.dataset.id; N2.open = N2.open.includes(id) ? N2.open.filter((x) => x !== id) : [...N2.open, id]; redo(`[data-action="n2-open"][data-id="${CSS.escape(id)}"]`); };
  ACTIONS['n2-sort'] = (el) => {
    const k = el.dataset.key, cur = N2.sort;
    N2.sort = cur.key !== k ? { key: k, dir: 'asc' } : cur.dir === 'asc' ? { key: k, dir: 'desc' } : { key: '', dir: '' };
    redo(`[data-action="n2-sort"][data-key="${k}"]`, sortSay());
  };
  ACTIONS['n2-unsort'] = () => { N2.sort = { key: '', dir: '' }; redo('', sortSay()); };
  ACTIONS['n2-panel'] = () => { N2.panel = !N2.panel; App.render(); const t = N2.panel ? document.querySelector('#n2-pop .chip[tabindex="0"], #n2-pop input, #n2-pop select') : $('#n2-filters'); if (t) t.focus(); const p = $('#n2-pop'); if (p) p.scrollIntoView({ block: 'nearest' }); };
  ACTIONS['n2-chip'] = (el) => {
    const g = GROUPS.find((x) => x.id === el.dataset.g), v = el.dataset.v; if (el.getAttribute('aria-disabled') === 'true') return;
    if (g.kind === 'flag') N2.f[g.key] = !N2.f[g.key]; else (N2.f[g.id].has(v) ? N2.f[g.id].delete(v) : N2.f[g.id].add(v));
    redo(`#n2-pop .chip[data-g="${g.id}"][data-v="${CSS.escape(v)}"]`, sayCount());
  };
  ACTIONS['n2-off'] = (el) => {
    const g = el.dataset.g, v = el.dataset.v;
    if (g === 'cat') N2.cat = ''; else if (g === 'ports') N2.f.ports = ''; else if (g === 'ver') N2.ver = ''; else if (g === 'alt') N2.alt = false; else if (g === 'assumed') N2.assumed = false;
    else { const gg = GROUPS.find((x) => x.id === g); if (gg.kind === 'flag') N2.f[gg.key] = false; else N2.f[g].delete(v); }
    redo('#n2-filters', `Removed. ${sayCount()}`);
  };
  ACTIONS['n2-clear'] = () => { clearAll(); redo('#n2-filters', `Filters cleared. ${sayCount()}`); };
  ACTIONS['n2-clearq'] = () => { N2.q = ''; redo('#lib-q', sayCount()); };
  ACTIONS['n2-cat'] = () => {}; ACTIONS['n2-ver'] = () => {};
  ACTIONS['n2-alt'] = () => { N2.alt = !N2.alt; redo('#n2-pop input[data-action="n2-alt"]', sayCount()); };
  ACTIONS['n2-assumed'] = () => { N2.assumed = !N2.assumed; redo('#n2-pop input[data-action="n2-assumed"]', sayCount()); };
  ACTIONS['n2-flat'] = () => { N2.flat = !N2.flat; redo('input[data-action="n2-flat"]'); };
  document.addEventListener('change', (e) => { if (e.target.id === 'n2-cat') { N2.cat = e.target.value; redo('#n2-cat', sayCount()); } if (e.target.id === 'n2-ver') { N2.ver = e.target.value; redo('#n2-ver', sayCount()); } });
  document.addEventListener('input', (e) => {
    const t = e.target;
    if (t.id === 'lib-q' && S.libN2) { N2.q = t.value; N2.say = sayCount(); const pos = t.selectionStart; App.render(); const n = $('#lib-q'); if (n) { n.focus(); n.setSelectionRange(pos, pos); } }
    if (t.id === 'n2-ports') { N2.f.ports = t.value.trim(); N2.say = sayCount(); const pos = t.selectionStart; App.render(); const n = $('#n2-ports'); if (n) { n.focus(); n.setSelectionRange(pos, pos); } }
  });
  document.addEventListener('keydown', (e) => {
    if (!S.libN2) return;
    if (e.key === 'Escape' && N2.panel && !$('#overlay .dialog')) { e.preventDefault(); e.stopPropagation(); N2.panel = false; App.render(); const b = $('#n2-filters'); if (b) b.focus(); return; }
    const r = e.target.closest && e.target.closest('tr.clickable[data-action="n2-select"]');
    if (r && e.target === r) {
      if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); r.click(); }
      const rows2 = [...document.querySelectorAll('tr.clickable[data-action="n2-select"]')], i = rows2.indexOf(r);
      const to = e.key === 'ArrowDown' ? rows2[i + 1] : e.key === 'ArrowUp' ? rows2[i - 1] : e.key === 'Home' ? rows2[0] : e.key === 'End' ? rows2[rows2.length - 1] : null;
      if (to) { e.preventDefault(); to.focus(); }
    }
    const c = e.target.closest && e.target.closest('#n2-pop .chip');
    if (c && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) {
      const list = [...c.parentElement.querySelectorAll('.chip')], i = list.indexOf(c), n = list[(i + (e.key === 'ArrowRight' ? 1 : list.length - 1)) % list.length];
      e.preventDefault(); list.forEach((x) => (x.tabIndex = -1)); n.tabIndex = 0; n.focus();
    }
    if (e.key === 'Escape' && N2.detail && !N2.panel && document.querySelector('.n2-back') && document.querySelector('.n2-back').offsetParent) { e.preventDefault(); ACTIONS['n2-back'](); }
  }, true);
  /* a press outside the popover closes it; the press is read before any action re-renders the page under it */
  document.addEventListener('click', (e) => {
    if (!S.libN2 || !N2.panel || e.target.closest('#n2-pop, #n2-filters')) return;
    N2.panel = false;
    if (!e.target.closest('[data-action]')) App.render();
  }, true);

  /* the prototype state that reaches it (ui.js: Prototype states > Library list) */
  App.protoN2 = (v) => {
    S.libN2 = true; S.tab.libmain = 'devices'; S.tab.libview = 'devices'; S.libTab = 'devices';
    N2.demo = 0; N2.panel = false; N2.detail = false; N2.q = ''; N2.sort = { key: '', dir: '' }; clearAll(); N2.f = fresh(); N2.flat = false; N2.open = [];
    if (v === 'search') N2.q = 'moxa 24-port';
    else if (v === 'code') N2.q = '6GK6222-6AB00';
    else if (v === 'spec') { N2.f.ports = '24'; N2.f.medium.add('MM'); N2.f.supply.add('125 V DC'); N2.f.cold = true; N2.panel = true; }
    else if (v === 'sorted') { N2.sort = { key: 'ports', dir: 'desc' }; N2.f.level.add('L2'); }
    else if (v === 'nomatch') { N2.f.speed.add('25G'); N2.f.medium.add('RJ45'); N2.q = 'rst'; }
    else if (v === 'narrow') { N2.sel = 'RST2228-L2'; N2.detail = false; N2.demo = 680; }  // a 960 px window leaves a page 680 px wide (screens.md, Scaling); the prototype itself keeps its 1280 px floor
    go('#/library'); setTimeout(() => App.render(), 0);
  };
})();
