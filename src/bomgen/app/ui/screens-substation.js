/* Screen: substation Settings on bomgen.app.api (plan M10c), edited here (M17c). The page it
   loads is the Parts page's (parts_page, plan M23), which screens-parts.js shares through App.sub. */
(function () {
  const { esc, S, ACTIONS, SCREENS, badge, banner, tabs, field, input, select, pageHead, toast, $ } = App;
  const ro = (html) => html.replace('data-dirty="1"', 'readonly').replace('class="input', 'class="ctl input');
  const fixed = (v, unit) => `<div class="input-affix">${ro(input('x', v, { num: true, mono: true }))}${unit ? `<span class="affix">${esc(unit)}</span>` : ''}</div>`;
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;

  /* ---------- data: one substation page per (project file, substation id) ---------- */
  const SUB = { key: '', state: 'idle', page: null, error: null };
  const real = () => S.backend === 'yes' && S.project && S.project.real && S.sub;
  function page() {
    const key = `${S.project.file}#${S.sub}`;
    if (SUB.key !== key) { Object.assign(SUB, { key, state: 'idle', page: null, error: null }); ST.reset(); App.sub.resets.forEach((f) => f()); }
    if (SUB.state === 'idle') {
      SUB.state = 'loading';
      const current = () => SUB.key === key;  // the user may have moved on while it loaded
      Bridge.call('parts_page', S.project.file, S.sub)
        .then((p) => { if (current()) { SUB.page = p; SUB.error = null; } }).catch((err) => { if (current()) { SUB.error = err; if (SUB.page) toast(err.message, 'error'); } })  // with no page, the failure block says it (plan G2)
        .then(() => { if (current()) { SUB.state = 'loaded'; App.render(); } });
    }
    return SUB.state === 'loaded' ? SUB.page : null;
  }
  const waiting = (title) => `<div class="page">${SUB.error ? pageHead(title) + App.failure({ title: 'Could not read the substation', doing: 'reading the substation', error: SUB.error, cache: SUB }) : pageHead(title, 'Reading the substation…')}</div>`;
  /* polish-v07 N11.22: a problem as Checks names it, where and the field's label, then the message; a key no screen
     names (label null) keeps its file and line as the place and its key before the message (App.problemText). */
  const problemLine = (x) => { const name = [x.where, x.label].filter(Boolean).join(' · '); return `${name ? `${esc(name)}: ` : ''}${esc(App.problemText(x))}`; };
  /* L1.10: Checks lists them all; this page names the first, with its fix and Open checks. Each is an error. */
  const problems = (p) => (p.problems.length ? `<div class="mb-4">${banner('bad', `<b>${plural(p.problems.length, 'error')} in this substation's files.</b> ${problemLine(p.problems[0])}`, App.fixButtons(p.problems.map((x) => ({ level: 'error', ...x }))))}</div>` : '');
  const changed = (row, fmt = (v) => v) => (row.changed ? badge('info', `Changed from ${fmt(row.default)}`) : '<span class="muted small">Default</span>');

  /* ---------- Settings ---------- */
  const SHEETS = { power_consumption: 'Power Consumption', heat_dissipation: 'Heat Dissipation', heat_calculations: 'Heat Calculations' };
  const CONSTANTS = {
    dc_voltage_v: ['DC supply voltage', 'V'], ac_voltage_v: ['AC supply voltage', 'V'], power_margin: ['Power margin', '×'], current_factor: ['Current factor', '×'],
    btu_per_w: ['Heat conversion', 'BTU/h per W'], t_max_c: ['Maximum ambient', '°C'], t_int_c: ['Internal limit', '°C'],
    air_constant_m3k_per_wh: ['Air constant', 'm³·K/Wh'], steel_coefficient_w_per_m2c: ['Sheet-steel heat transfer', 'W/m²·°C'], min_main_mcb_a: ['Minimum main MCB', 'A'],
    min_branch_mcb_a: ['Smallest branch MCB', 'A'], inrush_min_ms: ['Shortest inrush that sizes an MCB', 'ms'], dc_float_v: ['Battery float voltage', 'V']
  };
  const tabsSettings = [['general', 'General'], ['basis', 'Design basis'], ['documents', 'Documents'], ['output', 'Output'], ['constants', 'Design constants'], ['yaml', 'YAML']];
  SCREENS.settings = () => {
    if (!real()) return `<div class="page">${pageHead('Settings')}<div class="empty"><b>Open a substation first.</b></div></div>`;
    const p = page(); if (!p) return waiting('Settings');
    const rb = App.route().b; if (tabsSettings.some(([k]) => k === rb)) S.tab.settings = rb;
    const t = p.calculations || S.tab.settings === 'yaml' ? S.tab.settings : 'yaml';
    const body = { basis, general, documents, output, constants, yaml }[t](p);
    return `<div class="page">${pageHead('Settings', `Settings of ${esc(p.name)} only. Project-wide values are on the project page.`)}
      ${problems(p)}${tabs('settings', tabsSettings.map(([k, l]) => [k, l, tabMark(k)]), t, 'Substation settings')}
      <div role="tabpanel" aria-labelledby="tab-settings-${t}">${body}</div>${ST.bar()}</div>`;
  };
  /* Settings fields are drafted and saved together; an emptied field is removed so the default applies. */
  const KINDS = [['mcb', 'MCBs, AC branches'], ['mcb_dc', 'MCBs, DC branches'], ['aux_contact', 'Aux contacts'], ['terminal_blocks', 'Terminal blocks'], ['busbars', 'Busbars'], ['housekeeping', 'Housekeeping']];
  const PCT = new Set(['power_margin']);
  function stSpec(key) {
    const [, kind, rest] = /^(\w+?)_(.*)$/.exec(key) || [, key, ''];
    if (key === 'name') return [['substation', 'name'], 'text'];
    if (key === 'document') return [['document'], 'choice'];
    if (key === 'file_name') return [['output', 'file_name'], 'text'];
    if (kind === 'brand') return [['catalogue_choice', rest], 'choice'];
    if (kind === 'calc') return [['calculations', rest, 'document'], 'choice'];
    if (kind === 'sheet') return [['output', 'sheet_names', rest], 'text'];
    if (kind === 'c') return [['constants', rest], PCT.has(rest) ? 'pct' : rest.endsWith('_a') ? 'int' : 'num'];
    if (kind === 'db') return DB[rest] || null;
    return null;
  }
  function stSaved(key) {
    const p = SUB.page, [, kind, rest] = /^(\w+?)_(.*)$/.exec(key) || [, key, ''];
    if (!p || !p.calculations) return '';
    if (key === 'name') return p.name;
    if (key === 'document') return p.output.document;
    if (key === 'file_name') return p.output.file_name;
    if (kind === 'brand') return p.catalogue_choice[rest] || '';
    if (kind === 'calc') return (p.calculations.find((c) => c.key === rest) || {}).document || '';
    if (kind === 'sheet') return p.output.sheet_names[rest];
    if (kind === 'c') { const c = p.constants.find((x) => x.key === rest); return c ? (PCT.has(rest) ? Math.round(c.value * 1000) / 10 : c.value) : ''; }
    if (kind === 'db') return dbSaved(p, rest);
    return '';
  }
  const ST = App.draftForm({
    prefix: 'st-', screen: 'settings', file: 'substation.yaml', label: 'Save settings', spec: stSpec, saved: stSaved,
    check: (path, value) => Bridge.call('check_substation_field', S.project.file, S.sub, path, value),
    /* plan N8: Confirm writes only the confirmation; a changed value that was assumed is confirmed with it (ADR 0046) */
    write: (path, value) => (path[0] === 'confirm' ? Bridge.call('confirm_design_basis', S.project.file, S.sub, [path[2]])
      : Bridge.call('set_substation_field', S.project.file, S.sub, path, value)
        .then((page) => (wasAssumed(path) ? Bridge.call('confirm_design_basis', S.project.file, S.sub, [path[1]]) : page))),
    done: (page, keys) => {
      SUB.page = page; App.network.reload();
      const row = keys.includes('name') && S.project.substations.find((x) => x.id === S.sub);
      if (row) row.name = page.name;
    }
  });
  const edit = (key, label, html, help) => ST.mark(key, field(label, html, help, ST.err(key)));
  const text = (key, o = {}) => input('st-' + key, ST.shown(key) == null ? '' : String(ST.shown(key)), { invalid: !!ST.errors[key], ...o });
  const choice = (key, opts) => select('st-' + key, opts, ST.shown(key) || '', { invalid: !!ST.errors[key] });
  const brandName = (p, kind, id) => ((p.brands[kind] || []).find((b) => b.id === id) || { name: id }).name;
  function brandSelect(p, kind, label) {
    const own = p.project_choice[kind], lib = (p.brands[kind] || [])[0] || {};
    const from = own ? brandName(p, kind, own) : lib.product || 'Library default';
    const same = !own && kind === 'mcb_dc' ? 'Same as AC branches' : `Same as the project (${from})`;
    const opts = [['', same], ...(p.brands[kind] || []).map((b) => [b.id, b.name])];
    return edit('brand_' + kind, esc(label), choice('brand_' + kind, opts));
  }
  /* ---------- Design basis (ADR 0031, plan M52b): defaults only; a value set elsewhere wins ---------- */
  const LEVELS = ['L2', 'L1', 'L3'];
  /* plan M75: the nameplate text per category; {tag} is today's text */
  const PLATES = [['network_switch', 'Switches'], ['firewall', 'Firewalls'], ['gateway', 'Gateways'], ['redbox', 'RedBoxes'], ['media_converter', 'Media converters'], ['patch_panel', 'Patch panels'], ['gps_clock', 'GPS clocks'], ['rtac', 'RTACs'], ['io_chassis', 'I/O chassis'], ['workstation', 'Workstations'], ['monitor', 'Monitors'], ['kvm', 'KVMs'], ['console', 'Consoles']];
  /* plan M123: the spares policy's kinds of part (every library category) and the cord lengths of Suggest cables */
  const SPARE_KINDS = [['network_switch', 'switches'], ['firewall', 'firewalls'], ['gateway', 'gateways'], ['redbox', 'RedBoxes'], ['media_converter', 'media converters'], ['sfp', 'SFPs'], ['patch_panel', 'patch panels'], ['gps_clock', 'GPS clocks'], ['rtac', 'RTACs'], ['io_chassis', 'I/O chassis'], ['workstation', 'workstations'], ['monitor', 'monitors'], ['kvm', 'KVMs'], ['console', 'consoles'], ['peripheral', 'keyboards and mice'], ['cable', 'cables and cords'], ['serial_cable', 'serial cables'], ['cable_manager', 'cable managers'], ['annunciator', 'annunciators'], ['relay', 'relays'], ['fan', 'fans'], ['vent_filter', 'vent filters'], ['thermostat', 'thermostats'], ['lamp', 'cabinet lamps'], ['door_switch', 'door switches'], ['socket', 'sockets'], ['change_over_diode', 'change-over diodes'], ['component', 'other components'], ['accessory', 'accessories'], ['software', 'software']];
  /* plan M175 (ADR 0047): the catalogue families the policy can name, after the kinds of library part */
  const SPARE_FAMILIES = [['mcb', 'MCBs'], ['aux_contact', 'auxiliary contacts'], ['terminal_blocks', 'terminal blocks']];
  /* plan N8 (M163): the values a new substation may start with assumed, named as the Confirm button names them */
  const ASSUMABLE = [['dc_voltage_v', 'DC supply voltage'], ['ac_voltage_v', 'AC supply voltage'], ['time_sync', 'Time synchronisation'], ['purdue_scope', 'Purdue scope'], ['vendor_list', 'Vendor list']];
  const CORDS = [['in_cabinet_m', 'Patch cord length inside a cabinet', 'Between two devices in the same cabinet.'], ['inter_cabinet_m', 'Patch cord length between cabinets', 'Between devices in two cabinets of the line-up.'], ['external_m', 'Cord length to the L3 network and external links', 'Used when an external link on Parts gives no cable length. Empty: those cords get no length and stay free text.']];
  const DB = {
    dc_voltage_v: [['design_basis', 'dc_voltage_v'], 'num'], ac_voltage_v: [['design_basis', 'ac_voltage_v'], 'num'],
    spares_minimum: [['design_basis', 'spares_policy', 'minimum_per_part'], 'int'],
    spares_categories: [['design_basis', 'spares_policy', 'categories'], 'list'],
    ...Object.fromEntries(SPARE_KINDS.map(([c]) => [`spares_percent_${c}`, [['design_basis', 'spares_policy', 'percent', c], 'num']])),
    spares_families: [['design_basis', 'spares_policy', 'families'], 'list'],
    ...Object.fromEntries(SPARE_FAMILIES.map(([f]) => [`spares_family_percent_${f}`, [['design_basis', 'spares_policy', 'family_percent', f], 'num']])),
    ...Object.fromEntries(CORDS.map(([k]) => [`cables_${k}`, [['design_basis', 'cables', k], 'num']])),
    purdue_scope: [['design_basis', 'purdue_scope'], 'list'], time_sync: [['design_basis', 'time_sync'], 'choice'],
    side_letters: [['design_basis', 'tagging', 'side_letters'], 'list'], notes: [['design_basis', 'notes'], 'text'],
    vendor_list: [['design_basis', 'vendor_list'], 'choice'],
    ...Object.fromEntries(LEVELS.map((l) => [`first_${l}`, [['design_basis', 'tagging', 'first_numbers', l], 'int']])),
    ...Object.fromEntries(PLATES.map(([c]) => [`nameplate_pattern_${c}`, [['design_basis', 'tagging', 'nameplate_pattern', c], 'text']])),
    ...Object.fromEntries(ASSUMABLE.map(([k]) => [`confirm_${k}`, [['confirm', 'design_basis', k], 'text']]))  // plan N8: a confirmation is a change
  };
  const SCOPE_ORDER = ['L1', 'L2', 'EXT'];
  function dbSaved(p, rest) {
    const w = p.design_basis.written, t = w.tagging || {};
    if (rest === 'purdue_scope') return w.purdue_scope ? SCOPE_ORDER.filter((l) => w.purdue_scope.includes(l)).join(',') : '';
    if (rest === 'side_letters') return t.side_letters ? t.side_letters.join(',') : '';
    if (rest.startsWith('first_')) return (t.first_numbers || {})[rest.slice(6)] ?? '';
    if (rest.startsWith('nameplate_pattern_')) return (t.nameplate_pattern || {})[rest.slice(18)] ?? '';
    const sp = w.spares_policy || {};
    if (rest === 'spares_minimum') return sp.minimum_per_part ?? '';
    if (rest === 'spares_categories') return spareKinds(sp.categories || []).join(',');
    if (rest.startsWith('spares_percent_')) return (sp.percent || {})[rest.slice(15)] ?? '';
    if (rest === 'spares_families') return inOrder(SPARE_FAMILIES, sp.families || []).join(',');
    if (rest.startsWith('spares_family_percent_')) return (sp.family_percent || {})[rest.slice(22)] ?? '';
    if (rest.startsWith('cables_')) return (w.cables || {})[rest.slice(7)] ?? '';
    return w[rest] ?? '';
  }
  /* The ticked kinds in the table's order, so a tick undone leaves no change behind. */
  const inOrder = (list, on) => list.map(([c]) => c).filter((c) => on.includes(c));
  const spareKinds = (on) => inOrder(SPARE_KINDS, on);
  const ticked = (v) => String(v ?? '').split(',').filter(Boolean);
  /* One row per kind: the tick puts it in the policy's list, the percentage is its own field (off while unticked).
     plan M175: the catalogue families follow, each ticked into spares_policy.families with its family_percent. */
  function sparesRows(p, list, listKey, pctKey, attr, describedBy = '') {
    const saved = ticked(dbSaved(p, listKey)), on = ticked(ST.shown(`db_${listKey}`));
    return [on.length, list.map(([c, l]) => {
      const key = `db_${pctKey}_${c}`, has = on.includes(c), tick = App.changedCell(has !== saved.includes(c)), pct = App.changedCell(key in ST.draft);
      return `<tr><td${tick[0]}>${tick[1]}<label class="check"><input type="checkbox" ${attr}="${c}" ${has ? 'checked' : ''}${describedBy ? ` aria-describedby="${describedBy}"` : ''} data-dirty="1">Spares for ${esc(l)}</label></td>
        <td${pct[0]}>${pct[1]}<label class="sr-only" for="st-${key}">Percent of the installed ${esc(l)}</label><div class="input-affix db-pct">${text(key, { num: true, mono: true, placeholder: 'Default 0' }).replace('<input', has ? '<input' : '<input disabled')}<span class="affix">%</span></div>${ST.errors[key] ? `<span class="err small">${icon('error')}<span>${ST.err(key)}</span></span>` : ''}</td></tr>`;
    }).join('')];
  }
  function sparesTable(p) {
    const [kinds, rows] = sparesRows(p, SPARE_KINDS, 'spares_categories', 'spares_percent', 'data-spares-kind');
    const [families, familyRows] = sparesRows(p, SPARE_FAMILIES, 'spares_families', 'spares_family_percent', 'data-spares-family', 'db-families-help');
    return `<div class="table-wrap db-spares"><table class="table"><thead><tr><th>Kind of part</th><th>Percent of the installed quantity</th></tr></thead><tbody>${rows}${familyRows}</tbody></table>
      <div class="table-foot"><span>${plural(kinds + families, 'kind')} with spares · a ticked kind with no percentage gets the minimum</span></div></div>
      <p class="muted small mt-2" id="db-families-help">Each MCB rating, and each terminal block type, is its own line.</p>`;
  }
  /* The ticks are one field each, spares_policy.categories and spares_policy.families: a change drafts the whole list. */
  document.addEventListener('change', (e) => {
    const d = e.target.dataset;
    if (!d || !(d.sparesKind || d.sparesFamily) || App.route().a !== 'settings') return;
    const [attr, list, key] = d.sparesKind ? ['spares-kind', SPARE_KINDS, 'db_spares_categories'] : ['spares-family', SPARE_FAMILIES, 'db_spares_families'];
    const on = [...document.querySelectorAll(`[data-${attr}]`)].filter((x) => x.checked).map((x) => x.getAttribute(`data-${attr}`));
    ST.apply(key, inOrder(list, on).join(','));
    queueMicrotask(App.render);
  });
  /* The Spares page's Edit the policy opens #/settings/basis/spares: land on the section once. */
  SCREENS.settingsAfter = () => {
    const h = App.route().c === 'spares' && document.getElementById('db-spares');
    if (!h) return;
    history.replaceState(null, '', '#/settings/basis');
    h.scrollIntoView({ block: 'start' }); h.focus({ preventScroll: true });
  };
  const SCOPES = [['', 'Not stated'], ['L1,L2', 'L1 and L2'], ['L1,L2,EXT', 'L1, L2 and EXT'], ['L2', 'L2 only'], ['L2,EXT', 'L2 and EXT']];
  const SYNC = [['', 'Not stated'], ['gps_clock', 'GPS clock'], ['ptp_from_clock', 'PTP from the clock'], ['none', 'None']];
  /* plan N8 (M163), components.md "Assumed mark": a value the app filled in carries the badge and Confirm until it is
     confirmed or changed; both are drafts like any edit, and the mark then reads Confirmed with the Changed marker. */
  const assumed = (p) => p.design_basis.assumed || [];
  const wasAssumed = (path) => path.length === 2 && path[0] === 'design_basis' && !!SUB.page && assumed(SUB.page).includes(path[1]);
  const stillAssumed = (p) => assumed(p).filter((k) => !(`db_confirm_${k}` in ST.draft) && !(`db_${k}` in ST.draft));
  function dbMark(p, k) {
    if (!assumed(p).includes(k)) return '';
    if (!stillAssumed(p).includes(k)) return '<span class="ns-mark"><span class="muted small">Confirmed</span></span>';
    const name = ASSUMABLE.find(([x]) => x === k)[1];
    return `<span class="ns-mark"><span id="st-db_${k}-assumed">${badge('warn', 'Assumed', 'warn')}</span><button class="btn btn--ghost btn--sm" data-action="st-db-confirm" data-k="${k}" aria-label="Confirm ${name}">Confirm</button></span>`;
  }
  const basisEdit = (p, k, label, html, help) => {
    const out = edit(`db_${k}`, label, html, help), mark = dbMark(p, k);
    if (!mark) return out;  // App.assumedRow is screens-projects.js's, loaded before this script
    const confirmedOnly = `db_confirm_${k}` in ST.draft && !(`db_${k}` in ST.draft);
    return App.assumedRow(confirmedOnly ? App.changedField(out) : out, mark, stillAssumed(p).includes(k) ? `st-db_${k}-assumed` : '');
  };
  function assumedBanner(p) {
    const n = stillAssumed(p).length, one = n === 1;
    if (!n) return '';
    const how = p.design_basis.filled_in || 'filled in';
    return `<div class="mb-4">${banner('warn', `<b>${n} ${one ? 'value is' : 'values are'} assumed.</b> ${one ? 'It was' : 'They were'} ${esc(how)} when this substation was created. Confirm ${one ? 'it' : 'each one'}, or change it. Checks warns until none is left.`, '<button class="btn btn--secondary btn--sm" data-action="st-db-confirm-all">Confirm all</button>')}</div>`;
  }
  const confirmed = (keys) => { keys.forEach((k) => ST.set(`db_confirm_${k}`, 'yes')); App.render(); const c = keys.length && document.getElementById(`st-db_${keys[0]}`); if (c) c.focus(); };
  ACTIONS['st-db-confirm'] = (el) => confirmed([el.dataset.k]);
  ACTIONS['st-db-confirm-all'] = () => confirmed(stillAssumed(SUB.page));
  const feedLine = (p, key) => { const f = p.design_basis.feeds[key]; return f === 'substation' ? 'This substation sets its own value under Design constants, which wins.' : 'Design constants use it unless this substation sets its own.'; };
  const basis = (p) => { const tg = p.design_basis.tagging; return `${assumedBanner(p)}<p class="lede muted lede-block">What the client asked for. It only sets defaults: a value this substation sets itself wins, and Checks compares the substation with it. Empty a field to leave it unstated.</p>
    <div class="form form--2${assumed(p).length ? ' basis-marks' : ''}">
    <div class="span-2">${edit('db_notes', 'Notes', text('db_notes', { placeholder: 'For example, the client specification and its revision' }))}</div>
    ${basisEdit(p, 'dc_voltage_v', 'DC supply voltage, V', text('db_dc_voltage_v', { num: true, mono: true, placeholder: 'Not stated' }), feedLine(p, 'dc_voltage_v'))}
    ${basisEdit(p, 'ac_voltage_v', 'AC supply voltage, V', text('db_ac_voltage_v', { num: true, mono: true, placeholder: 'Not stated' }), feedLine(p, 'ac_voltage_v'))}
    ${field('LAN redundancy', ro(input('db-redundancy', 'Duplicated LAN, A and B')), 'PRP and HSR are not supported yet.')}
    ${basisEdit(p, 'time_sync', 'Time synchronisation', choice('db_time_sync', SYNC))}
    ${basisEdit(p, 'purdue_scope', 'Purdue scope', choice('db_purdue_scope', SCOPES), 'The levels the client asked for. It changes no quantity.')}
    ${basisEdit(p, 'vendor_list', 'Vendor list', choice('db_vendor_list', [['', 'None'], ...p.design_basis.vendor_lists.map((v) => [v.key, v.name])]), p.design_basis.vendor_lists.length ? 'Parts outside it still build; Parts marks them and Checks warns.' : 'The project has no vendor list yet.')}
    <div class="span-2 section db-section"><h3 id="db-spares" tabindex="-1">Spare parts</h3><p class="lede">What the Spare Parts sheet gives each ticked kind of library part: the percentage of the installed quantity, rounded up, and never fewer than the minimum. MCBs, auxiliary contacts and terminal blocks follow the same rule, per rating or type; grounding busbars get spares on the Spares page.</p>
      <div class="form form--2">${edit('db_spares_minimum', 'Minimum spares per part', text('db_spares_minimum', { num: true, mono: true, placeholder: `Default ${p.design_basis.defaults.spares_policy.minimum_per_part}` }), 'Each part of a ticked kind gets at least this many.')}</div>
      ${sparesTable(p)}</div>
    <div class="span-2 section db-section"><h3>Cord lengths</h3><p class="lede">The lengths Suggest cables on Loose material gives a cord. Empty uses the standard length.</p>
      <div class="form form--3">${CORDS.map(([k, l, help]) => { const d = p.design_basis.defaults.cables[k]; return edit(`db_cables_${k}`, esc(l), `<div class="input-affix">${text(`db_cables_${k}`, { num: true, mono: true, placeholder: d == null ? 'Not stated' : `Default ${d}` })}<span class="affix">m</span></div>`, help); }).join('')}</div></div>
    <div class="span-2 section st-flush"><h3>Device tags</h3><p class="lede">Side letters and the first number of each level. Empty uses the standard values.</p>
      <div class="form form--2 mt-3">
      ${edit('db_side_letters', 'Side letters', text('db_side_letters', { mono: true, placeholder: `Default ${tg.side_letters.join(',')}` }), 'LAN A, then LAN B, for example A,B.')}
      ${LEVELS.map((l) => edit(`db_first_${l}`, `First number, ${l}`, text(`db_first_${l}`, { num: true, mono: true, placeholder: `Default ${tg.first_numbers[l]}` }))).join('')}
      </div></div>
    <div class="span-2 section st-flush"><h3>Nameplate text</h3><p class="lede">What each plate says, per kind of device. Use {tag} (the tag without the panel prefix, as today), {full_tag} and {purpose}. Empty uses {tag}.</p>
      <div class="form form--3 mt-3">
      ${PLATES.map(([c, l]) => edit(`db_nameplate_pattern_${c}`, esc(l), text(`db_nameplate_pattern_${c}`, { mono: true, placeholder: 'Default {tag}' }))).join('')}
      </div></div>
    </div>`; };
  const general = (p) => `<div class="form form--2">
    ${edit('name', 'Substation name', text('name'), 'Shown in the app and in each sheet header.')}
    ${field('Substation id', ro(input('s-id', p.id, { mono: true })), 'Names the substation in the register and in tags. Not printed.')}
    ${Object.keys(p.brands).length ? `<div class="span-2 section st-flush">
      <h3>Catalogue brands</h3>
      <p class="lede">The project's brands apply unless this substation chooses its own.</p>
      <div class="form form--2 mt-3">${KINDS.map(([k, l]) => brandSelect(p, k, l)).join('')}</div></div>` : ''}
    <div class="span-2 section st-flush">
      <h3>From the project</h3>
      <p class="lede">These come from the project and are the same for every substation in it.</p>
      <dl class="kv"><dt>Project</dt><dd>${esc(p.project.name)}</dd><dt>Client</dt><dd>${esc(p.project.client || '—')}</dd><dt>Device library</dt><dd>${esc(p.project.library.name)}, built with ${esc(p.project.library.version)}</dd></dl>
      <div class="row mt-3"><button class="btn btn--secondary" data-action="goto" data-to="#/project/info">Open project overview</button></div>
    </div>
    <div class="span-2 section st-flush">
      <h3>Template</h3>
      <p class="lede">Save this substation's design basis, brands, spares, parts and loose items as a template. New substations in this project can start from it.</p>
      <div class="row mt-3"><button class="btn btn--secondary" data-action="save-template">Save as template…</button></div>
    </div></div>`;
  /* ---------- Save as template (plan M55): stored in the project folder (Q63) ---------- */
  ACTIONS['save-template'] = () => {
    App.dialog({ title: 'Save as template', body: `<div class="stack">
      ${field('Template name', input('tp-name', '', { placeholder: 'e.g. GIS two-LAN standard' }), 'Saved in the project folder, so it travels with the project.')}
      ${field('Description', input('tp-desc', '', { placeholder: 'Optional' }))}
      <p class="muted small">Panels, documents and quantities stay with this substation.</p><div id="tp-err"></div></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="save-template-do">Save template</button>' });
  };
  ACTIONS['save-template-do'] = (el) => {
    const name = $('#tp-name').value.trim();
    if (!name) { $('#tp-name').setAttribute('aria-invalid', 'true'); $('#tp-name').focus(); return; }
    el.disabled = true;
    Bridge.call('save_template', S.project.file, S.sub, name, $('#tp-desc').value.trim() || null)
      .then(() => { App.closeDialog(); toast(`Saved the template ${name}`, 'check'); })
      .catch((e) => { el.disabled = false; $('#tp-err').innerHTML = banner('bad', esc(e.message)); });
  };
  /* polish-v07 N11.20: a register document by its number, then its title; its key only when both are empty. */
  const docName = (d) => [d.doc_no, d.title].filter(Boolean).join(' · ') || d.key;
  const docOpts = (p) => p.documents.map((d) => [d.key, docName(d)]);
  const entryOf = (p, key) => p.documents.find((d) => d.key === key);
  const docCells = (e) => (e ? `<td class="mono">${esc(e.doc_no)}</td><td class="mono">${esc(e.rev)}</td><td class="mono">${esc(e.issue_date)}</td>` : `<td colspan="3"><span class="err small">${icon('error')}<span>Not in the register</span></span></td>`);
  const documents = (p) => `<p class="lede muted lede-block">Each calculation sheet prints the document number, revision and issue date of the register entry it names. Cabinet BOMs choose theirs on each panel. The register itself is on the project page.</p>
    <div class="table-wrap st-docs"><table class="table"><thead><tr><th>Sheet</th><th class="st-w-300">Register document</th><th>Document no.</th><th class="st-w-70">Rev</th><th class="st-w-120">Issue date</th></tr></thead>
    <tbody>${p.calculations.map((c) => { const key = 'calc_' + c.key; return `<tr><td>${esc(SHEETS[c.key])}<span class="cell-sub">${esc(c.scope)}</span></td><td${App.changedCell(key in ST.draft)[0]}>${App.changedCell(key in ST.draft)[1]}<label class="sr-only" for="st-${key}">Register document, ${esc(SHEETS[c.key])}</label>${choice(key, docOpts(p))}${ST.errors[key] ? `<span class="err small">${icon('error')}<span>${ST.err(key)}</span></span>` : ''}</td>${docCells(entryOf(p, ST.shown(key)))}</tr>`; }).join('')}</tbody></table></div>
    <div class="row mt-3"><button class="btn btn--secondary btn--sm" data-action="goto" data-to="#/project/documents">Open the register</button></div>`;
  const SHEET_LABELS = { loose_material: 'Loose material', power_consumption: 'Power', heat_dissipation: 'Heat dissipation', heat_calculations: 'Heat calculations', summary_bom: 'Summary BOM', spare_parts: 'Spare parts', cable_schedule: 'Cable schedule', revision_history: 'Revision history' };
  const output = (p) => { const o = p.output; return `<div class="form">
    ${edit('document', 'Main document', choice('document', docOpts(p)), 'The document whose number and revision go into the workbook file name.')}
    ${edit('file_name', 'File name', text('file_name', { mono: true }), 'Fields: <span class="mono">{doc_no}</span> and <span class="mono">{rev}</span>. Empty it to use the default.')}
    ${o.result ? `<div class="banner banner--info">${icon('info')}<div class="grow"><b>Result:</b> <span class="mono">${esc(o.result)}</span>${ST.dirty() ? ' <span class="muted small">(as saved)</span>' : ''}</div></div>` : banner('bad', `<b>No file name.</b> The main document is "${esc(o.document)}", which is not in the register. Pick another.`)}
    <div class="section st-flush"><h3>Sheet names</h3><p class="lede">Cabinet sheets are named by each panel's sheet name. Empty a name to use the default.</p>
    <div class="stack">${Object.keys(SHEET_LABELS).map((k) => edit('sheet_' + k, SHEET_LABELS[k], text('sheet_' + k))).join('')}</div></div></div>`; };
  const constants = (p) => { const changedRows = p.constants.filter((c) => c.changed); return `<p class="muted lede-block">Defaults come from the project's shared defaults. A value this substation writes itself is marked; Reset removes it so the default applies again.</p>
    <div class="table-wrap st-constants"><table class="table"><thead><tr><th>Constant</th><th class="num st-w-130">Value</th><th>Unit</th><th class="st-w-230">Default</th></tr></thead>
    <tbody>${p.constants.map((c) => { const [label, unit] = CONSTANTS[c.key] || ['Unknown constant', ''], key = 'c_' + c.key, pc = PCT.has(c.key), d = pc ? Math.round(c.default * 1000) / 10 : c.default; const reset = key in ST.draft && ST.draft[key] === '';
      return `<tr><td>${esc(label)}${ST.errors[key] ? `<span class="err small">${icon('error')}<span>${ST.err(key)}</span></span>` : ''}</td><td${App.changedCell(key in ST.draft)[0]}>${App.changedCell(key in ST.draft)[1]}<label class="sr-only" for="st-${key}">${esc(label)}</label>${text(key, { num: true, mono: true, placeholder: `Default ${d}` })}</td><td class="muted">${esc(pc ? '%' : unit)}</td>
        <td>${reset ? '<span class="muted small">Reset on save</span>' : c.changed ? `${badge('info', `Changed from ${d}`)} <button class="btn btn--ghost btn--sm" data-action="st-reset" data-key="${key}">Reset</button>` : `<span class="muted small">${p.design_basis.feeds[c.key] === 'design_basis' ? 'From the design basis' : 'Default'}</span>`}</td></tr>`; }).join('')}</tbody></table>
    <div class="table-foot"><span>${plural(changedRows.length, 'constant')} changed for this substation</span><span>${changedRows.length ? '<button class="btn btn--ghost btn--sm" data-action="st-reset-all">Reset all to defaults</button>' : ''}</span></div></div>`; };
  /* A tab with unsaved or refused values says so, since the save bar counts every tab. */
  const TAB_OF = (key) => (key.startsWith('db_') ? 'basis' : key === 'name' || key.startsWith('brand_') ? 'general' : key.startsWith('calc_') ? 'documents' : key.startsWith('c_') ? 'constants' : 'output');
  function tabMark(tab) {
    const bad = Object.keys(ST.errors).filter((k) => TAB_OF(k) === tab).length, changed = Object.keys(ST.draft).filter((k) => TAB_OF(k) === tab).length;
    if (bad) return ` <span class="dot dot--bad" aria-hidden="true"></span><span class="sr-only">(${bad} to fix)</span>`;
    return changed ? ` <span class="dot dot--warn" aria-hidden="true"></span><span class="sr-only">(${changed} unsaved)</span>` : '';
  }
  ACTIONS['st-reset'] = (el) => { ST.set(el.dataset.key, ''); S.dirty = true; App.render(); };
  ACTIONS['st-reset-all'] = () => { SUB.page.constants.filter((c) => c.changed).forEach((c) => ST.set('c_' + c.key, '')); S.dirty = true; App.render(); };
  /* ---------- YAML: substation.yaml edited as text, checked by the engine, applied to the form (M37) ---------- */
  const YT = { text: null, check: null, seq: 0, timer: 0 };  // null text: the saved file, unedited
  /* Every Settings field, by its form key and its path in substation.yaml. */
  function formKeys(p) {
    return ['name', 'document', 'file_name', ...KINDS.map(([k]) => 'brand_' + k), ...p.calculations.map((c) => 'calc_' + c.key),
      ...Object.keys(SHEET_LABELS).map((k) => 'sheet_' + k), ...p.constants.map((c) => 'c_' + c.key), ...Object.keys(DB).map((k) => 'db_' + k)];
  }
  function yamlErrors(p) {  // line -> message, from the edited text's check or else the saved file's problems
    const errs = {}, list = YT.text == null ? p.problems.filter((x) => x.file === p.file) : (YT.check ? YT.check.problems : []);
    list.filter((x) => x.line).forEach((x) => { errs[x.line] = (errs[x.line] ? errs[x.line] + ' ' : '') + x.message; });
    return [errs, YT.text == null ? [] : (YT.check ? YT.check.problems.filter((x) => !x.line) : [])];
  }
  function yamlParts(p) {
    const text = YT.text == null ? p.yaml : YT.text, lines = text.replace(/\n$/, '').split('\n'), [errs, loose] = yamlErrors(p);
    const n = Object.keys(errs).length + loose.length, edited = YT.text != null && YT.text !== p.yaml;
    const ready = edited && YT.check && YT.check.text === YT.text && !n;
    return {
      badge: !edited || YT.check && YT.check.text === YT.text ? (n ? badge('bad', plural(n, 'error'), 'error') : badge('ok', 'No errors', 'check')) : '<span class="muted small"><span class="spinner"></span> Checking…</span>',
      gut: lines.map((_, i) => `<div class="${errs[i + 1] ? 'e' : ''}">${i + 1}</div>`).join(''),
      msgs: [...Object.entries(errs).map(([line, m]) => [`Line ${line}: ${m}`]), ...loose.map((x) => [`${x.location ? x.location + ': ' : ''}${x.message}`])]
        .map(([m]) => `<div class="err small st-yaml-err">${icon('error')}<span>${esc(m)}</span></div>`).join(''),
      rows: lines.length + 1, edited, ready
    };
  }
  function yaml(p) {
    const name = p.file.split(/[\\/]/).slice(-3).join('/'), y = yamlParts(p);
    return `<div class="toolbar"><span class="mono st-yaml-name">${esc(name)}</span><span id="yt-badge">${y.badge}</span><span class="sp"></span>
        <button class="btn btn--secondary btn--sm" data-action="yt-revert" id="yt-revert" ${y.edited ? '' : 'disabled'}>Revert</button>
        <button class="btn btn--primary btn--sm" data-action="yt-apply" id="yt-apply" ${y.ready ? '' : 'disabled'}>${icon('check')}Apply to form</button></div>
      <p class="muted small st-yaml-note">Apply to form drafts the Settings fields from this text; Save writes them. Other keys are edited on their own pages.</p>
      <div class="code code--edit"><div class="gut" id="yt-gut" aria-hidden="true">${y.gut}</div>
        <label class="sr-only" for="yt-src">${esc(name)} source</label><textarea id="yt-src" class="src" spellcheck="false" wrap="off" rows="${y.rows}">${esc(YT.text == null ? p.yaml : YT.text)}</textarea></div>
      <div id="yt-msgs">${y.msgs}</div>`;
  }
  function yamlPatch() {  // update around the editor without a render, which would drop the caret
    const p = SUB.page; if (!p || !document.getElementById('yt-src')) return;
    const y = yamlParts(p);
    document.getElementById('yt-badge').innerHTML = y.badge;
    document.getElementById('yt-gut').innerHTML = y.gut;
    document.getElementById('yt-msgs').innerHTML = y.msgs;
    document.getElementById('yt-src').rows = y.rows;
    document.getElementById('yt-apply').disabled = !y.ready;
    document.getElementById('yt-revert').disabled = !y.edited;
  }
  function yamlCheck() {
    const p = SUB.page, text = YT.text, seq = ++YT.seq;
    const paths = formKeys(p).map((k) => stSpec(k)[0]);
    Bridge.call('check_substation_yaml', S.project.file, S.sub, text, paths)
      .then((r) => { if (seq === YT.seq) { YT.check = { ...r, text }; yamlPatch(); } })
      .catch((err) => { if (seq === YT.seq) toast(err.message, 'error'); });
  }
  document.addEventListener('input', (e) => {
    if (e.target.id !== 'yt-src') return;
    YT.text = e.target.value; yamlPatch();
    clearTimeout(YT.timer); YT.timer = setTimeout(yamlCheck, 350);
  });
  ACTIONS['yt-revert'] = () => { Object.assign(YT, { text: null, check: null }); YT.seq++; App.render(); };
  ACTIONS['yt-apply'] = () => {
    const p = SUB.page, c = YT.check;
    if (!c || c.text !== YT.text || !c.values) return;
    if (c.other_changes.length) {
      toast(`Not applied: ${c.other_changes.join(', ')} ${c.other_changes.length === 1 ? 'has' : 'have'} no field on Settings. Revert ${c.other_changes.length === 1 ? 'that change' : 'those changes'} or edit ${c.other_changes.length === 1 ? 'it' : 'them'} on ${c.other_changes.length === 1 ? 'its' : 'their'} own page.`, 'error');
      return;
    }
    let n = 0;
    formKeys(p).forEach((key) => {
      const v = c.values[stSpec(key)[0].join('.')], before = key in ST.draft;
      const row = key.startsWith('c_') && p.constants.find((x) => 'c_' + x.key === key);
      let typed = v == null ? '' : PCT.has(key.slice(2)) && row ? String(Math.round(v * 1000) / 10) : String(v);
      if (row && v == null && !row.changed) typed = String(stSaved(key));  // not written, and not written before
      ST.apply(key, typed);
      if (key in ST.draft || before) n += 1;
    });
    S.dirty = ST.dirty();
    Object.assign(YT, { text: null, check: null }); YT.seq++;
    toast(n ? `Applied to the form: ${plural(Object.keys(ST.draft).length, 'unsaved change')}` : 'The form already matches the YAML', 'check');
    App.render();
  };

  /* The Parts screen (screens-parts.js) shares this substation page; it loads parts_page, a superset. */
  /* peek: the open substation's page if it is already loaded, without loading it (the rail asks on every render). */
  App.onDiskChange(() => { SUB.state = 'idle'; });
  App.sub = { real, page, waiting, problems, problemLine, resets: [], reload: () => { SUB.state = 'idle'; }, set: (p) => { SUB.page = p; }, peek: () => (real() && SUB.key === `${S.project.file}#${S.sub}` ? SUB.page : null) };
  App.sub.resets.push(() => Object.assign(YT, { text: null, check: null }));
})();
