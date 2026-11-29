/* Screen: the panel editor on bomgen.app.api (plan M32a; docs/ui/screens.md "Panel editor").
   panel_page gives one panel. A generated panel's enclosure, document, options and the port plans
   of its devices live in substation.yaml, so the form tabs draft and save there through the shared
   save bar (draftForm); adding or removing a port allocation writes at once. Devices and YAML are
   read-only: Parts and Panel layout place the devices. Hand-written panels are edited in M32b. */
(function () {
  const { esc, S, ACTIONS, badge, banner, tabs, field, input, select, pageHead, toast } = App;
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  const str = (v) => (v == null ? '' : String(v));

  /* ---------- data: one page per (project file, substation id, panel id) ---------- */
  const PE = { key: '', state: 'idle', page: null, error: null, dv: '' };
  function load(id) {
    const key = `${S.project.file}#${S.sub}#${id}`;
    if (PE.key !== key) Object.assign(PE, { key, state: 'idle', page: null, error: null });
    if (PE.state === 'idle') {
      PE.state = 'loading';
      const current = () => PE.key === key;
      Bridge.call('panel_page', S.project.file, S.sub, id)
        .then((p) => { if (current()) { PE.page = p; seedRefused(p); } }).catch((err) => { if (current()) PE.error = err; })
        .then(() => { if (current()) { PE.state = 'loaded'; App.render(); } });
    }
    return PE.state === 'loaded' ? PE : null;
  }
  const reload = () => { PE.state = 'idle'; };
  App.onDiskChange(reload);
  /* A write changes the board, Panel layout and Parts too. */
  const changed = () => { reload(); App.network.reload(); App.devicePreview.reload(); App.sub.reload(); };

  /* ---------- the form: keys e.<enclosure field>, doc, o.<all|panel>.<option>, p.<row>.… ---------- */
  const ENC = { make: 'text', model: 'text', ordering_code: 'text', h_mm: 'int', d_mm: 'int', w_mm: 'int', cable_entry: 'choice', ip_rating: 'text', colour: 'text', 'base_frame.h_mm': 'int', 'base_frame.d_mm': 'int', 'base_frame.w_mm': 'int' };
  const OPT = { dc_spare_branches_per_feed: 'int', ac_spare_branches: 'int', ventilation: 'choice', change_over_diodes: 'choice', main_mcb_override_a: 'int', ac_spare_rating_a: 'int', dc_spare_rating_a: 'int', aux_socket_a: 'int', inter_panel_terminals: 'int', smoke_detector: 'choice' };
  const PORT = { count: 'int', speed: 'choice', media: 'choice', spare: 'int' };
  const TERM = { t: 'terminal_overrides', tb: 'terminal_block_overrides' };  // t.<all|panel>.<strip>, tb.… (ADR 0033)
  /* hk.<all|panel>.<field>[.<load>]: the housekeeping kit (ADR 0032); a panel's own kit replaces the shared one. */
  const HK = { lamps: 'int', fans: 'int', thermostats_forced: 'int', thermostats_natural: 'int', filters: 'int', heater: 'choice', hygrostat: 'choice', socket: 'choice', branch_ratings: 'int' };
  const dig = (o, path) => path.reduce((x, k) => (x == null ? x : x[k]), o);
  function spec(key) {  // [path in substation.yaml, kind]
    const [k, a, ...r] = key.split('.');
    if (k === 'e') { const f = [a, ...r].join('.'); return ENC[f] ? [['generated_panels', 'enclosure', ...f.split('.')], ENC[f]] : null; }
    if (k === 'eo') { const f = r.join('.'); return ENC[f] ? [['generated_panels', 'enclosure_by_panel', Number(a), ...r], ENC[f]] : null; }  // plan M50
    if (k === 'kind') return [a === 'all' ? ['generated_panels', 'kind'] : ['generated_panels', 'kind_by_panel', Number(a)], 'choice'];
    if (k === 'doc') return [['generated_panels', 'document'], 'choice'];
    if (k === 'nt') return [['generated_panels', 'notes_by_panel', Number(a)], 'text'];  // plan M70
    if (k === 'mi') return [a === 'all' ? ['generated_panels', 'options', 'misc_items'] : ['generated_panels', 'options_by_panel', Number(a), 'misc_items'], 'lines'];
    if (k === 'g') return [['generated_panels', a], 'text'];  // a numbering pattern every generated panel shares
    if (k === 'o') return OPT[r[0]] ? [a === 'all' ? ['generated_panels', 'options', r[0]] : ['generated_panels', 'options_by_panel', Number(a), r[0]], OPT[r[0]]] : null;
    if (k === 't' || k === 'tb') return [[...(a === 'all' ? ['generated_panels', 'options'] : ['generated_panels', 'options_by_panel', Number(a)]), TERM[k], r.join('.')], k === 't' ? 'int' : 'choice'];  // ADR 0033
    if (k === 'hk') return [[...(a === 'all' ? ['generated_panels', 'options'] : ['generated_panels', 'options_by_panel', Number(a)]), 'housekeeping', ...r], HK[r[0]]];  // ADR 0032
    if (k === 'p' && r[0] === 'serial_ports') return [['equipment', Number(a), 'port_plan', 'serial_ports'], 'int'];
    if (k === 'p' && PORT[r[2]]) return [['equipment', Number(a), 'port_plan', r[0], Number(r[1]), r[2]], PORT[r[2]]];
    return null;
  }
  function saved(key) {
    const p = PE.page; if (!p || !p.panel) return '';
    const [k, a, ...r] = key.split('.');
    if (k === 'e') return str([a, ...r].reduce((o, x) => (o == null ? o : o[x]), p.shared ? p.shared.enclosure : p.enclosure));
    if (k === 'eo') return p.shared && p.shared.own_enclosure ? str(r.reduce((o, x) => (o == null ? o : o[x]), p.enclosure)) : '';
    if (k === 'kind') return a === 'all' ? str(p.shared && p.shared.kind) : p.shared && p.shared.own_kind ? p.panel.kind : '';
    if (k === 'doc') return p.document;
    if (k === 'nt') return str(p.panel.notes);
    if (k === 'mi') { const o = p.options.find((x) => x.key === 'misc_items'); return (a === 'all' ? o.shared : o.own && Number(a) === p.panel.number ? o.value : []).join('\n'); }
    if (k === 'g') return p.template ? str(p.template[a]) : '';
    if (k === 'o') {
      const o = p.options.find((x) => x.key === r[0]); if (!o) return '';
      return a === 'all' ? str(o.shared) : o.own && Number(a) === p.panel.number ? str(o.value) : '';
    }
    if (k === 'hk') {
      const o = p.options.find((x) => x.key === 'housekeeping');
      return a === 'all' ? str(dig(o.shared, r)) : o.own && Number(a) === p.panel.number ? str(dig(o.value, r)) : '';
    }
    if (k === 't' || k === 'tb') {
      const o = p.options.find((x) => x.key === TERM[k]), code = r.join('.');
      return a === 'all' ? str(o.shared[code]) : o.own && Number(a) === p.panel.number ? str(o.value[code]) : '';
    }
    if (k === 'p') {
      const row = p.ports.find((x) => x.equipment === Number(a)), own = row && row.own;
      if (!own) return '';
      if (r[0] === 'serial_ports') return str(own.serial_ports);
      const al = (own[r[0]] || [])[Number(r[1])];
      return al ? str(al[r[2]]) : '';
    }
    return '';
  }
  /* change_over_diodes is auto, true or false; the select gives text. */
  const typed = (path, value) => (['change_over_diodes', 'alarm_on_branch_mcb', 'heater', 'hygrostat'].includes(path[path.length - 1]) && (value === 'true' || value === 'false') ? value === 'true' : value);
  const PD = App.draftForm({
    prefix: 'pe-', screen: 'panels', file: 'substation.yaml', label: 'Save the panel', spec, saved,
    check: (path, value) => Bridge.call('check_substation_field', S.project.file, S.sub, path, typed(path, value)),
    write: (path, value) => Bridge.call('set_substation_field', S.project.file, S.sub, path, typed(path, value)),
    done: changed
  });

  /* A hand-written panel's own file (M32b): keys c.<identity field>, e.…, doc, o.<option>, d.<row>.<field>. */
  const CAB = { cabinet_name: 'text', cabinet_number: 'text', tag_prefix: 'text', sheet_name: 'text', kind: 'choice', lan: 'choice' };
  const DEV = { qty: 'int', purpose: 'text', hwio_points: 'int', alarm_on_branch_mcb: 'choice', tag: 'text', tag_type: 'text', first_nn: 'int', note: 'text' };
  function hSpec(key) {
    const [k, a, ...r] = key.split('.');
    if (k === 'c') return CAB[a] ? [[a], CAB[a]] : null;
    if (k === 'e') { const f = [a, ...r].join('.'); return ENC[f] ? [['enclosure', ...f.split('.')], ENC[f]] : null; }
    if (k === 'doc') return [['document'], 'choice'];
    if (k === 'nt') return [['notes'], 'text'];  // plan M70
    if (k === 'mi') return [['options', 'misc_items'], 'lines'];
    if (k === 'o') return OPT[a] ? [['options', a], OPT[a]] : null;
    if (k === 'd') return DEV[r[0]] ? [['devices', Number(a), r[0]], DEV[r[0]]] : null;
    if (k === 't' || k === 'tb') return [['options', TERM[k], [a, ...r].join('.')], k === 't' ? 'int' : 'choice'];
    if (k === 'hk') return HK[a] ? [['options', 'housekeeping', a, ...r], HK[a]] : null;
    return null;
  }
  function hSaved(key) {
    const p = PE.page; if (!p || !p.panel) return '';
    const [k, a, ...r] = key.split('.');
    if (k === 'c') return str(p.panel[a === 'sheet_name' ? 'sheet' : a]);
    if (k === 'e') return str([a, ...r].reduce((o, x) => (o == null ? o : o[x]), p.enclosure));
    if (k === 'doc') return p.document;
    if (k === 'nt') return str(p.panel.notes);
    if (k === 'mi') { const o = p.options.find((x) => x.key === 'misc_items'); return o.own ? o.value.join('\n') : ''; }
    if (k === 'o') { const o = p.options.find((x) => x.key === a); return o && o.own ? str(o.value) : ''; }
    if (k === 'd') { const d = p.devices[Number(a)]; return d ? str(d[r[0]]) : ''; }
    if (k === 't' || k === 'tb') { const o = p.options.find((x) => x.key === TERM[k]); return o && o.own ? str(o.value[[a, ...r].join('.')]) : ''; }
    if (k === 'hk') { const o = p.options.find((x) => x.key === 'housekeeping'); return o && o.own ? str(dig(o.value, [a, ...r])) : ''; }
    return '';
  }
  let hPanel = '', hName = '';  // the hand-written panel the draft belongs to, and its name
  const HD = App.draftForm({
    prefix: 'ph-', screen: 'panels', file: 'the panel file', label: 'Save the panel', spec: hSpec, saved: hSaved,
    check: (path, value) => Bridge.call('check_panel_field', S.project.file, S.sub, hPanel, path, typed(path, value)),
    write: (path, value) => Bridge.call('set_panel_field', S.project.file, S.sub, hPanel, path, typed(path, value)),
    done: changed
  });
  /* A rating the panel's file (or, for a generated panel, substation.yaml) holds that its MCB set lacks
     (plan M106): the page opens with the value as written and the message on its field, until a value
     the set has is saved. A generated panel's keys carry their scope: all, or the panel's number. */
  let seeded = [];
  function seedRefused(p) {
    seeded.forEach(([D, k]) => { if (!(k in D.draft)) delete D.errors[k]; });
    seeded = [];
    if (!p.panel) return;
    const gen = p.panel.generated, D = gen ? PD : HD;
    if (!gen && HD.dirty() && hPanel !== p.panel.id) return;
    p.refused.forEach((r) => {
      const all = r.path[1] === 'options', f = gen ? r.path.slice(all ? 2 : 3) : r.path.slice(1), scope = gen ? `${all ? 'all' : r.path[2]}.` : '';
      const k = f[0] === 'housekeeping' ? `hk.${scope}${f.slice(1).join('.')}` : `o.${scope}${f[0]}`;
      D.errors[k] = r.message; seeded.push([D, k]);
    });
  }
  App.sub.resets.push(() => { PD.reset(); HD.reset(); });
  /* The form of the panel on screen: the generated panels' (PD, pe-) or a hand-written one's (HD, ph-). */
  let F = PD, PFX = 'pe-';
  const err = (key) => F.err(key);
  const edit = (key, label, html, help) => F.mark(key, field(label, html, help, err(key)));
  const text = (key, o = {}) => input(PFX + key, str(F.shown(key)), { invalid: !!F.errors[key], ...o });
  const num = (key, unit, o = {}) => `<div class="input-affix">${text(key, { num: true, mono: true, ...o })}${unit ? `<span class="affix">${esc(unit)}</span>` : ''}</div>`;
  const area = (key, o = {}) => `<textarea class="input pe-area" id="${PFX}${key}" rows="${o.rows || 3}"${o.placeholder ? ` placeholder="${esc(o.placeholder)}"` : ''}${F.errors[key] ? ' aria-invalid="true"' : ''}>${esc(str(F.shown(key)))}</textarea>`;
  const choice = (key, opts) => select(PFX + key, opts, str(F.shown(key)), { invalid: !!F.errors[key] });
  /* A rating as a derived value (plan M48): the engine's rating and its rule; a typed rating overrides it.
     `inherited` is the shared override a panel-only key falls back to. The main MCB, and the spares (M58). */
  /* A value the engine derives and nobody overrides here (ADR 0040): the value and its rule, nothing to click. */
  const shownRule = (label, d, unit = '') => (!d ? '' : `<span class="dv"><span class="dv-label">${esc(label)}</span><span class="dv-val">${esc(String(d.value))}${unit}</span><span class="dv-rule">${esc(d.rule)}</span></span>`);
  /* Why an override weakens a check (ADR 0040): shown under a derived value typed below its automatic value, kept with Reason….
     `name` is the field's label, which the reason dialog prints (polish-v07 N11.41). */
  const reasonLine = (p, subject, shown, auto, name) => {
    const below = Number(String(shown).replace(/[^\d.]/g, '')) < Number(String(auto).replace(/[^\d.]/g, ''));
    const reason = (p.override_reasons || {})[subject];
    if (!below && !reason) return '';
    return `<span class="dv-reason ${reason ? '' : 'is-missing'}">${reason ? `Reason: ${esc(reason)}` : 'Below the automatic value: give a reason'} <button class="btn btn--ghost btn--sm" data-action="pe-reason" data-subject="${esc(subject)}" data-name="${esc(name)}" ${F.dirty() ? 'disabled title="Save or discard the changes first"' : ''}>${reason ? 'Edit…' : 'Reason…'}</button></span>`;
  };
  ACTIONS['pe-reason'] = (el) => {
    const p = PE.page, subject = el.dataset.subject, reason = (p.override_reasons || {})[subject] || '';
    /* the Overrides item's own words, as Checks and Build print them; the button's until there is one (N11.41) */
    const item = (p.overrides || {})[subject], line = item && item.label ? `${item.panel_name || p.panel.cabinet_name} · ${item.label}` : `${p.panel.cabinet_name} · ${el.dataset.name}`;
    App.dialog({ title: 'Why this override?', body: `<div class="form"><p>${esc(line)}</p>${App.field('Reason', App.input('pe-or-reason', reason, { placeholder: 'For example, the client feeds this panel at 6 A' }).replace('data-dirty="1"', 'data-dirty="0"'), 'Saved beside the override and printed on the Revision History sheet of the next issue. Empty removes it.')}<div id="pe-or-err"></div></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="pe-reason-do" data-subject="${esc(subject)}">Save reason</button>` });
    setTimeout(() => { const n = document.getElementById('pe-or-reason'); if (n) n.focus(); }, 0);
  };
  ACTIONS['pe-reason-do'] = (el) => {
    const p = PE.page;
    Bridge.call('set_override_reason', S.project.file, S.sub, p.panel.id, el.dataset.subject, document.getElementById('pe-or-reason').value)
      .then(() => { App.closeDialog(); changed(); App.render(); toast('Reason saved'); })
      .catch((e) => { const n = document.getElementById('pe-or-err'); if (n) n.innerHTML = App.banner('bad', esc(e.message)); });
  };
  const DV = { main_mcb_override_a: ['main_mcb_a', 'Main MCB'], ac_spare_rating_a: ['ac_spare_a', 'AC spare rating'], dc_spare_rating_a: ['dc_spare_a', 'DC spare rating'] };
  /* A value a mirror takes from the panel it mirrors (M189) has nothing of this panel's to reset: its reset opens
     that panel's tab, where the value is. A mirror's own top-level rating resets to the mirrored panel's (`base`). */
  const mirroredReset = (p, key, inherited, base = '') => {
    if (!p.panel.mirror_of) return {};
    const m = esc(p.panel.mirror_name);
    if (str(inherited) && !str(F.shown(key))) return { reset: 'pe-mirrored', resetLabel: `Change it on ${m}`, resetTitle: `Change it on ${m}` };
    return str(base) ? { resetLabel: `Use ${m}'s ${esc(str(base))} A`, resetTitle: `Use ${m}'s value` } : {};
  };
  ACTIONS['pe-mirrored'] = (el) => App.go(`#/panels/${PE.page.panel.mirror_of}/${TAB_OF(el.dataset.key)}`);
  function mainMcb(p, key, inherited, name = 'main_mcb_a', base = '') {
    const d = p.derived[name];
    if (PE.dv === key) return App.derived(key, { editing: true, id: PFX + key, label: 'Rating', rule: d.rule, control: num(key, 'A').replace('<input ', `<input data-pdv="${key}" `) });
    const eff = str(F.shown(key)) || str(inherited);
    return App.derived(key, { label: 'Rating', shown: `${eff || d.value} A`, auto: `${d.value} A`, overridden: !!eff, bad: !!F.errors[key], rule: d.rule, edit: 'pe-dv-edit', reset: 'pe-dv-reset', ...mirroredReset(p, key, inherited, base) })
      + (eff ? reasonLine(p, SUBJECT[name][0], eff, d.value, SUBJECT[name][1]) : '');
  }
  /* the Overrides check's subject, then the field's label */
  const SUBJECT = { main_mcb_a: ['main_mcb', 'Main MCB rating'], ac_spare_a: ['ac_spare', 'AC spare rating'], dc_spare_a: ['dc_spare', 'DC spare rating'] };
  ACTIONS['pe-dv-edit'] = (el) => { PE.dv = el.dataset.key; App.render(); const c = document.getElementById(PFX + el.dataset.key); if (c) { c.focus(); c.select(); } };
  ACTIONS['pe-dv-reset'] = (el) => { F.set(el.dataset.key, ''); S.dirty = true; App.render(); };
  /* Enter keeps the typed rating, Esc puts the shown one back; leaving the field keeps it as a change does. */
  document.addEventListener('keydown', (e) => {
    const c = e.target.closest && e.target.closest('[data-pdv]');
    if (!c || (e.key !== 'Enter' && e.key !== 'Escape')) return;
    e.preventDefault(); e.stopPropagation();
    const key = c.dataset.pdv;
    if (e.key === 'Escape') c.value = str(F.shown(key)); else F.apply(key, c.value);
    PE.dv = ''; c.blur(); App.render();
    const b = document.querySelector(`[data-action="pe-dv-edit"][data-key="${key}"]`); if (b) b.focus();
  }, true);
  document.addEventListener('change', (e) => { if (e.target.closest && e.target.closest('[data-pdv]')) PE.dv = ''; }, true);  // before the form's render
  document.addEventListener('focusout', (e) => {
    const c = e.target.closest && e.target.closest('[data-pdv]');
    if (c && PE.dv === c.dataset.pdv) setTimeout(() => { if (PE.dv === c.dataset.pdv) { PE.dv = ''; App.render(); } }, 0);
  });

  /* ---------- the page ---------- */
  const TABS = [['enclosure', 'Enclosure'], ['devices', 'Devices'], ['ports', 'Port plans'], ['options', 'Options'], ['terminals', 'Terminals'], ['document', 'Document'], ['yaml', 'YAML']];
  const KIND = { network: 'Network', control: 'Control', console: 'Console' };
  const TAB_OF = (key) => ({ c: 'enclosure', e: 'enclosure', eo: 'enclosure', kind: 'enclosure', g: 'enclosure', doc: 'document', nt: 'document', o: 'options', hk: 'options', mi: 'options', t: 'terminals', tb: 'terminals', p: 'ports', d: 'devices' })[key.split('.')[0]];
  function tabMark(tab) {
    const bad = Object.keys(F.errors).filter((k) => TAB_OF(k) === tab).length, n = Object.keys(F.draft).filter((k) => TAB_OF(k) === tab).length;
    if (bad) return ` <span class="dot dot--bad" aria-hidden="true"></span><span class="sr-only">(${bad} to fix)</span>`;
    return n ? ` <span class="dot dot--warn" aria-hidden="true"></span><span class="sr-only">(${n} unsaved)</span>` : '';
  }
  App.panelEditor = (id) => {
    /* the id is never a title: until the page names the panel there is none (polish-v07 N11.42) */
    const crumbs = (name = '') => `<a href="#/panels">Panels</a>${name ? `${icon('chevr')}<span>${esc(name)}</span>` : ''}`;
    const l = load(id);
    if (!l) return `<div class="page">${pageHead('', 'Reading the panel…', '', crumbs())}</div>`;
    if (!l.page) return `<div class="page">${pageHead('', '', '', crumbs())}${banner('bad', `<b>This panel cannot be opened.</b> ${esc(l.error ? l.error.message : '')}`, '<a class="btn btn--secondary btn--sm" href="#/panels">Back to the panels</a>')}</div>`;
    const p = l.page;
    if (!p.panel) return `<div class="page">${pageHead('', '', '', crumbs())}${banner('bad', `<b>The panel cannot be read.</b> ${esc(p.reason)}.`, App.fixButtons(p.problems))}</div>`;
    const h = p.panel, gen = h.generated, mirror = !!h.mirror_of;
    if (gen) { F = PD; PFX = 'pe-'; } else { F = HD; PFX = 'ph-'; if (!HD.dirty()) { hPanel = h.id; hName = h.cabinet_name; } }
    const rc = App.route().c; if (TABS.some(([k]) => k === rc)) S.tab.panel = rc;
    const t = TABS.some(([k]) => k === S.tab.panel) ? S.tab.panel : 'enclosure';
    const meta = `<span class="mono pe-meta-no">${esc(h.cabinet_number)}</span> · ${KIND[h.kind] || esc(h.kind)}${gen ? ` · Side ${esc(h.side)}, pair ${h.pair} (panels ${2 * h.pair - 1} and ${2 * h.pair})` : ` · hand-written${h.manual ? ' (manual)' : ''}`}`;
    const mirrored = esc(h.mirror_name || 'that panel');
    const intro = gen
      ? banner('info', '<b>Written by the layout.</b> Its devices come from Parts and where you place them on Panel layout or the board. Numbering, enclosure, port plans, options and the document are yours to set.',
        '<a class="btn btn--secondary btn--sm" href="#/parts">Open Parts</a><a class="btn btn--secondary btn--sm" href="#/device-preview">Open Panel layout</a>')
      : mirror ? banner('info', `<b>Mirror of ${mirrored}.</b> It takes its devices, enclosure and port plans from that panel, so they are shown here as they are. Change them on ${mirrored}. Its options are ${mirrored}'s too, but a value you set on Options or Terminals is kept for this panel only.`, `<a class="btn btn--secondary btn--sm" href="#/panels/${esc(h.mirror_of)}">Open ${mirrored}</a>`)
      : banner('info', '<b><a href="#/panels">Hand-written panels</a>.</b> Everything on this panel is yours to set here.');
    const other = !gen && HD.dirty() && hPanel !== h.id ? `<div class="pe-mb-4">${banner('warn', `<b>Unsaved changes on ${esc(hName)}.</b> Save or discard them before you change this panel.`, `<a class="btn btn--secondary btn--sm" href="#/panels/${esc(hPanel)}">Open ${esc(hName)}</a>`)}</div>` : '';
    /* M160: an engine stop reads as on every other page (docs/ui/states.md 7.1), the sentence in words with
       the engine's own text under it; the panel under it still shows and can still be edited */
    const engine = p.reason ? `<div class="pe-mb-4">${banner('warn', `<b>${esc(p.reason)}</b>${p.detail ? `<div class="small muted">${esc(p.detail)}</div>` : ''}`,
      `<a class="btn btn--secondary btn--sm" href="#/checks">Open checks</a>${p.detail ? '<button class="btn btn--ghost btn--sm" data-action="pe-copy">Copy details</button>' : ''}`)}</div>` : '';
    const body = gen ? { enclosure, devices, ports, options, terminals, document: docTab, yaml }[t](p)
      : t === 'yaml' ? yaml(p) : other || t === 'ports' || (mirror && t !== 'options' && t !== 'terminals') ? readOnly(p, t)
        : { enclosure: handEnclosure, devices: handDevices, options: handOptions, terminals, document: docTab }[t](p);
    const del = gen ? '' : `<button class="btn btn--danger" data-action="pe-delete">${icon('trash')}Delete panel…</button>`;
    return `<div class="page">${pageHead(esc(h.cabinet_name), meta, `<a class="btn btn--secondary" href="#/preview/${esc(h.id)}">${icon('preview')}Show in Workbook preview</a>${del}`, crumbs(h.cabinet_name))}
      <div class="pe-mb-4">${intro}</div>${other}${engine}
      ${tabs('panel', TABS.map(([k, x]) => [k, x, tabMark(k)]), t, 'Panel sections')}
      <div role="tabpanel" aria-labelledby="tab-panel-${t}" class="pe-mt-4">${body}</div>${F.bar()}</div>`;
  };
  ACTIONS['pe-copy'] = () => {  // M160: both lines, as on Checks
    const text = `${PE.page.reason}\n${PE.page.detail}`;
    const fallback = () => { const t = document.createElement('textarea'); t.value = text; document.body.appendChild(t); t.select(); document.execCommand('copy'); t.remove(); };
    (navigator.clipboard ? navigator.clipboard.writeText(text) : Promise.reject()).catch(fallback).then(() => toast('Copied'));
  };

  App.panelEditor.reload = reload;  // Parts and Project › Overview write the spare terminals (M57)

  /* ---------- Enclosure: shared by every generated panel, or this panel's own (plan M50) ---------- */
  const KINDS = [['network', 'Network cabinet'], ['control', 'Control'], ['console', 'Console']];
  function enclosure(p) {
    const own = S.encScope === 'own', n = p.panel.number, sh = p.shared, busy = PD.dirty() ? 'disabled title="Save or discard the changes first"' : '';
    const scope = `<div class="field pe-mb-4"><span class="label" id="pe-escope-l">Apply to</span><div class="segmented" role="radiogroup" aria-labelledby="pe-escope-l">
        <label><input type="radio" name="pe-escope" value="all" data-action="pe-escope" ${own ? '' : 'checked'}><span>All generated panels</span></label><label><input type="radio" name="pe-escope" value="own" data-action="pe-escope" ${own ? 'checked' : ''}><span>This panel only</span></label></div>
      <span class="help">${own ? `The kind and enclosure you set here are kept for ${esc(p.panel.cabinet_name)} only.` : 'The numbering, kind and enclosure apply to every generated panel that has none of its own.'}</span></div>`;
    const kindHelp = own ? (sh.own_kind ? badge('info', `Own value · shared ${KINDS.find(([k]) => k === sh.kind)[1]}`) : '') : sh.own_kind ? `<span class="muted small">This panel has its own kind.</span>` : '';
    const kind = `<div class="form form--3 pe-mb-5">${edit(own ? `kind.${n}` : 'kind.all', 'Kind', choice(own ? `kind.${n}` : 'kind.all', own ? [['', `Shared: ${KINDS.find(([k]) => k === sh.kind)[1]}`], ...KINDS] : KINDS), kindHelp)}</div>`;
    if (!own) return `${scope}${numbering()}${kind}<h3 class="pe-mb-3">Enclosure</h3>${sh.own_enclosure ? `<p class="muted small pe-m-0-3">This panel has its own enclosure, so a change here does not reach it.</p>` : ''}${encFields('e')}`;
    const head = `<div class="pe-enc-head"><h3 class="pe-m-0">Enclosure</h3>`;
    if (!sh.own_enclosure) return `${scope}${kind}${head}</div><p class="muted pe-m-0-3">This panel uses the shared enclosure, H${sh.enclosure.h_mm} × D${sh.enclosure.d_mm} × W${sh.enclosure.w_mm} mm.</p>
      <button class="btn btn--secondary btn--sm" data-action="pe-enc-own" ${busy}>Give this panel its own enclosure</button>`;
    return `${scope}${kind}${head}${badge('info', 'Own value')}<span class="sp"></span><button class="btn btn--ghost btn--sm" data-action="pe-enc-shared" ${busy}>Use the shared enclosure</button></div>${encFields(`eo.${n}`)}`;
  }
  ACTIONS['pe-escope'] = (el) => { S.encScope = el.value; App.render(); };
  /* Taking or dropping an own enclosure writes at once: a copy of the shared one, or none. */
  function writeEnclosure(call, said) {
    call.then((r) => {
      if (r && r.written === false) { toast(`Not changed. ${(r.issues[0] && r.issues[0].message) || 'The enclosure was refused.'}`, 'error'); return; }
      changed(); toast(said); App.render();
    }).catch((e) => toast(`Not changed. ${e.message}`, 'error'));
  }
  ACTIONS['pe-enc-own'] = () => { const p = PE.page; writeEnclosure(Bridge.call('set_enclosure', S.project.file, S.sub, p.shared.enclosure, p.panel.number), `${p.panel.cabinet_name} has its own enclosure`); };
  ACTIONS['pe-enc-shared'] = () => { const p = PE.page; writeEnclosure(Bridge.call('set_substation_field', S.project.file, S.sub, ['generated_panels', 'enclosure_by_panel', p.panel.number], null), `${p.panel.cabinet_name} uses the shared enclosure`); };
  /* ALI-5, ALI-13: the generated panels' numbering, written as patterns where {n} is the panel number. */
  const numbering = () => `<section class="section pe-m-0-5"><h3>Numbering</h3>
    <p class="muted small pe-pattern-note">{n} is the panel number; {n:04d} pads it to four digits. This panel reads ${esc(PE.page.panel.cabinet_number)}.</p>
    <div class="form form--2">${edit('g.cabinet_name', 'Cabinet name', text('g.cabinet_name', { mono: true }), 'Printed in the sheet header.')}${edit('g.cabinet_number', 'Cabinet number', text('g.cabinet_number', { mono: true }))}
    ${edit('g.tag_prefix', 'Tag prefix', text('g.tag_prefix', { mono: true }), 'Starts every tag in the panel.')}${edit('g.sheet_name', 'Sheet name', text('g.sheet_name', { mono: true }), 'The workbook tab.')}</div></section>`;
  const encFields = (e = 'e') => `<div class="form form--3">
    ${edit(`${e}.make`, 'Make', text(`${e}.make`))}${edit(`${e}.model`, 'Model', text(`${e}.model`))}${edit(`${e}.ordering_code`, 'Ordering code', text(`${e}.ordering_code`, { mono: true, placeholder: 'Optional' }))}
    ${edit(`${e}.h_mm`, 'Height', num(`${e}.h_mm`, 'mm'))}${edit(`${e}.d_mm`, 'Depth', num(`${e}.d_mm`, 'mm'))}${edit(`${e}.w_mm`, 'Width', num(`${e}.w_mm`, 'mm'))}
    ${edit(`${e}.base_frame.h_mm`, 'Base frame height', num(`${e}.base_frame.h_mm`, 'mm'))}${edit(`${e}.base_frame.d_mm`, 'Base frame depth', num(`${e}.base_frame.d_mm`, 'mm'))}${edit(`${e}.base_frame.w_mm`, 'Base frame width', num(`${e}.base_frame.w_mm`, 'mm'))}
    ${edit(`${e}.cable_entry`, 'Cable entry', choice(`${e}.cable_entry`, [['top', 'Top'], ['side', 'Side'], ['bottom', 'Bottom']]))}
    ${edit(`${e}.ip_rating`, 'IP rating', text(`${e}.ip_rating`, { mono: true, placeholder: 'e.g. IP54' }), 'Printed on the PANEL row when given.')}${edit(`${e}.colour`, 'Colour', text(`${e}.colour`, { placeholder: 'e.g. RAL 7035' }), 'Printed on the PANEL row when given.')}</div>`;

  /* ---------- Devices: what the layout placed, read-only ---------- */
  /* d.name: the unit as Panel layout and Parts name it (plan M147); d.label its make, model and purpose */
  function devices(p) {
    return `<div class="toolbar"><span class="muted small">Add or remove devices on Parts. Move or pin them on Panel layout or the board.</span><span class="sp"></span><a class="btn btn--secondary btn--sm" href="#/parts">${icon('parts')}Open Parts</a></div>
      <div class="table-wrap"><table class="table"><thead><tr><th>Device</th><th>Part</th><th class="num pe-w-80">Height</th><th class="pe-w-90">Side</th><th class="pe-w-110">Origin</th><th class="pe-w-190"><span class="sr-only">Action</span></th></tr></thead>
      <tbody>${p.devices.map((d, i) => `<tr><td>${esc(d.name)}<span class="cell-sub">${esc(d.label)}</span></td><td>${esc(d.part_label)}<span class="cell-sub"><span class="mono">${esc(d.part_id)}</span></span></td><td class="num">${d.height_u ? d.height_u + ' U' : 'DIN rail'}</td><td>${d.side ? 'Side ' + esc(d.side) : 'Common'}</td>
        <td>${d.origin === 'pinned' ? badge('info', 'Pinned', 'pin') : '<span class="muted small">Layout</span>'}</td>
        <td><button class="btn btn--ghost btn--sm" aria-label="Show on Panel layout, ${esc(d.name)}" data-action="pe-show" data-i="${i}">${icon('elevation')}Show on Panel layout</button></td></tr>`).join('')}</tbody></table>
      <div class="table-foot"><span>${plural(p.devices.length, 'unit')} in this panel</span></div></div>`;
  }
  ACTIONS['pe-show'] = (el) => {
    const p = PE.page, d = p.devices[+el.dataset.i];
    const id = `${p.panel.number}:${d.device}#${d.n}:${(d.side || '').toLowerCase()}`;  // Panel layout's uid
    App.devicePreview.select(id);
    App.fix({ file: '', location: '' }, { label: '', hash: '#/device-preview', focus: `.eu[data-uid="${id}"]` });
  };
  /* ---------- a hand-written panel: identity and enclosure, devices, options ---------- */
  const handEnclosure = (p) => `<section class="section pe-m-0-5"><h3>Cabinet</h3>
    <div class="form form--3 pe-mt-3">
    ${edit('c.cabinet_name', 'Name', text('c.cabinet_name'), 'Printed in the sheet header.')}${edit('c.cabinet_number', 'Cabinet number', text('c.cabinet_number', { mono: true }))}${edit('c.sheet_name', 'Sheet name', text('c.sheet_name', { mono: true }), 'The workbook tab.')}
    ${edit('c.tag_prefix', 'Tag prefix', text('c.tag_prefix', { mono: true }), `Starts every tag in this panel, for example ${esc(p.panel.tag_prefix)}-Q1.`)}${edit('c.kind', 'Kind', choice('c.kind', [['console', 'Console'], ['network', 'Network cabinet'], ['control', 'Control']]))}${edit('c.lan', 'LAN side', choice('c.lan', [['', 'Both (common)'], ['A', 'Side A'], ['B', 'Side B']]))}</div></section>
    <h3 class="pe-mb-3">Enclosure</h3>${encFields()}`;
  const blocked = () => (HD.dirty() ? 'disabled title="Save or discard the changes first"' : '');
  function handDevices(p) {
    const n = p.devices.length;
    const cell = (i, f, label, o) => `<label class="sr-only" for="ph-d.${i}.${f}">${label}</label>${text(`d.${i}.${f}`, o).replace('class="input', 'class="ctl input')}`;
    return `<div class="toolbar"><button class="btn btn--primary btn--sm" data-action="ph-dev-add" ${blocked()}>${icon('plus')}Add device…</button><span class="sp"></span><span class="muted small">The BOM lists them in this order. Tags are generated by the engine.</span></div>
      <div class="table-wrap"><table class="table"><thead><tr><th class="pe-w-76"><span class="sr-only">Order</span></th><th>Device</th><th class="num pe-w-80">Qty</th><th>Purpose (printed in the description)</th><th class="num pe-w-96">HWIO</th><th class="pe-w-170">Alarm on breaker trip</th><th class="pe-w-44"><span class="sr-only">Remove</span></th></tr></thead>
      <tbody>${p.devices.map((d, i) => { const bad = Object.keys(DEV).map((f) => HD.errors[`d.${i}.${f}`]).filter(Boolean), chg = Object.keys(DEV).some((f) => `d.${i}.${f}` in HD.draft);
        return `<tr${chg ? ' class="is-changed"' : ''}><td><button class="btn btn--ghost btn--icon btn--xs" data-action="ph-dev-move" data-i="${i}" data-by="-1" aria-label="Move ${esc(d.label)} up" ${i === 0 || HD.dirty() ? 'disabled' : ''}>${icon('chevu')}</button><button class="btn btn--ghost btn--icon btn--xs" data-action="ph-dev-move" data-i="${i}" data-by="1" aria-label="Move ${esc(d.label)} down" ${i === n - 1 || HD.dirty() ? 'disabled' : ''}>${icon('chevd')}</button></td>
        <td>${esc(d.label)}<span class="cell-sub"><span class="mono">${esc(d.part_id)}</span></span>${bad.length ? `<span class="err small">${icon('error')}<span>${esc(bad[0])}</span></span>` : ''}</td>
        <td>${cell(i, 'qty', `Quantity of ${esc(d.label)}`, { num: true, mono: true })}</td><td>${cell(i, 'purpose', `Purpose of ${esc(d.label)}`, { placeholder: 'Optional' })}</td><td>${cell(i, 'hwio_points', `HWIO points of ${esc(d.label)}`, { num: true, mono: true, placeholder: 'Automatic' })}</td>
        <td>${d.branch_mcb ? `<label class="sr-only" for="ph-d.${i}.alarm_on_branch_mcb">Alarm on the breaker trip of ${esc(d.label)}</label>${choice(`d.${i}.alarm_on_branch_mcb`, [['', `Library: ${d.alarm_default ? 'on' : 'off'}`], ['true', 'On'], ['false', 'Off']]).replace('class="select', 'class="ctl select')}` : '<span class="muted small">No branch MCB</span>'}</td>
        <td><button class="btn btn--ghost btn--icon btn--sm btn--del" data-action="ph-dev-remove" data-i="${i}" aria-label="Remove ${esc(d.label)}" ${n === 1 ? 'disabled title="A panel lists at least one device. Delete the panel instead."' : blocked()}>${icon('trash')}</button></td></tr>
        <tr class="row-sub${chg ? ' is-changed' : ''}"><td></td><td colspan="5"><div class="pe-tag-row">${tagCell(i, 'tag', 'Tag', d.tags.length ? `Automatic: ${d.tags.join(', ')}` : 'Automatic', 220)}${tagCell(i, 'tag_type', 'Type code', 'From the library', 150)}${tagCell(i, 'first_nn', 'First number', 'Automatic', 110, true)}${noteCell(i)}
          ${d.duplicate ? `<span class="err small">${icon('error')}<span>${esc(d.duplicate)}</span></span>` : ''}</div></td><td></td></tr>`; }).join('')}</tbody></table>
      <div class="table-foot"><span>${plural(n, 'row')}</span><span>HWIO comes from the device unless you set it. An alarm on breaker trip adds an auxiliary contact on the device's branch MCBs; on an AC branch it is also one HWIO point.</span></div></div>`;
  }
  /* A row's note (plan M71): shown in Preview and on the optional Notes sheet, never on the BOM. */
  const noteCell = (i) => `<label class="small muted pe-cell-field" for="ph-d.${i}.note">Note${text(`d.${i}.note`, { placeholder: 'Not printed' }).replace('class="input', 'class="pe-w-260 ctl input')}</label>`;
  /* Tag, type code and first number of a hand-written row (plan M59); the placeholders are what the engine generates. */
  const tagCell = (i, f, label, ph, w, numeric) => `<label class="small muted pe-cell-field" for="ph-d.${i}.${f}">${label}${text(`d.${i}.${f}`, { mono: true, num: !!numeric, placeholder: ph }).replace('class="input', `class="pe-w-${w} ctl input`)}</label>`;
  /* Adding, moving or removing a device writes the whole list at once, without what the page adds to a row. */
  const rows = () => PE.page.devices.map(({ label, branch_mcb, alarm_default, tags, duplicate, ...d }) => { if (d.qty === 1) delete d.qty; return d; });  // qty 1 is the default
  function writeDevices(list, said) {
    Bridge.call('set_panel_field', S.project.file, S.sub, PE.page.panel.id, ['devices'], list)
      .then((page) => { PE.page = page; App.network.reload(); App.devicePreview.reload(); toast(said); App.render(); })
      .catch((e) => toast(`Not changed. ${e.message}`, 'error'));
  }
  /* the toasts name a device by make and model, as its row does (polish-v07 N11.43) */
  /* Add device… (plan N19): the one part picker, open with the dialog, on every part of the substation's library */
  ACTIONS['ph-dev-add'] = () => {
    const part = App.partField('ph-add-part', { label: 'Device to add', value: '', load: App.substationParts,
      onPick: () => { const e = document.getElementById('ph-add-err'); if (e) e.innerHTML = ''; } });
    App.dialog({ title: `Add a device to ${esc(PE.page.panel.cabinet_name)}`, body: `<div class="form">${field('Part', part, 'It is added at the end of the list.')}<div id="ph-add-err" class="err small" role="alert"></div></div>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="ph-dev-add-do">Add</button>' });
    App.openPartPicker('ph-add-part');
  };
  ACTIONS['ph-dev-add-do'] = () => {
    const f = document.getElementById('ph-add-part'), part = f.value, x = PE.page.parts.find((y) => y.part_id === part);
    if (!part) { document.getElementById('ph-add-err').innerHTML = `${icon('error')}<span>Pick a part from the library.</span>`; f.focus(); return; }
    App.closeDialog();
    writeDevices([...rows(), { part_id: part }], `Added ${x ? x.label : part}`);
  };
  ACTIONS['ph-dev-remove'] = (el) => { const list = rows(), i = +el.dataset.i; list.splice(i, 1); writeDevices(list, `Removed ${PE.page.devices[i].label}`); };
  ACTIONS['ph-dev-move'] = (el) => {
    const list = rows(), i = +el.dataset.i, j = i + Number(el.dataset.by);
    [list[i], list[j]] = [list[j], list[i]];
    writeDevices(list, `Moved ${PE.page.devices[i].label} ${j < i ? 'up' : 'down'}`);
  };
  /* A mirror's options (M189, plan Q180 (2) (a)): its file may set any of them; one it does not set is the mirrored
     panel's, so a field falls back to that value and says whose it is. */
  const asMirrored = (p, v) => `As ${p.panel.mirror_name}: ${v}`;
  function handOptions(p) {
    const mirror = !!p.panel.mirror_of, m = esc(p.panel.mirror_name || '');
    const lede = mirror ? `<div class="row pe-spread pe-mb-4"><p class="muted pe-m-0">Each option is ${m}'s until you set one for this panel. Empty a value to take ${m}'s again.</p><a class="btn btn--secondary btn--sm" href="#/panels/${esc(p.panel.mirror_of)}/options">Open ${m}'s options</a></div>`
      : '<p class="muted pe-lede">Empty a value to use the default.</p>';
    return `${lede}<div class="form form--2">${OPTIONS.map(([k, label, kind, help]) => {
      const o = p.options.find((x) => x.key === k), key = `o.${k}`, from = mirror && !o.own ? str(o.shared) : '';
      if (DV[k] && p.derived[DV[k][0]]) return edit(key, DV[k][1], mainMcb(p, key, from, DV[k][0], mirror ? o.shared : ''), from ? `${esc(from)} A is ${m}'s. Click the rating to type this panel's own.` : 'Click the rating to type your own.');
      const fallback = mirror ? asMirrored(p, shownValue(o.shared, kind)) : '';
      const [ctl, why] = offer(p, k, Array.isArray(kind) ? choice(key, [['', fallback || `Default: ${shownValue(o.shared, kind)}`], ...kind]) : num(key, kind, { placeholder: fallback || (str(o.shared) ? `Default ${str(o.shared)}` : 'None by default') }), help || '');  // plan M124
      const note = !o.own ? '' : mirror ? `${badge('info', `Own value · ${p.panel.mirror_name}: ${shownValue(o.shared, kind)}`)} <button class="btn btn--ghost btn--sm" data-action="ph-use-default" data-key="${key}">Use ${m}'s value</button>`
        : `${badge('info', `Own value · default ${shownValue(o.shared, kind)}`)} <button class="btn btn--ghost btn--sm" data-action="ph-use-default" data-key="${key}">Use the default</button>`;
      return edit(key, esc(label), ctl, [why, note].filter(Boolean).join(' '));
    }).join('')}</div>${busbars(p, false)}${kitSection(p, '', mirror)}${miscSection(p, 'mi', mirror)}`;
  }
  ACTIONS['ph-use-default'] = (el) => { HD.set(el.dataset.key, ''); S.dirty = true; App.render(); };
  /* Delete panel…: the writer refuses while something still names the panel; Undo writes the copy back. */
  ACTIONS['pe-delete'] = () => {
    const h = PE.page.panel;
    App.dialog({ title: `Delete ${esc(h.cabinet_name)}?`, body: `<p>This deletes ${esc(h.cabinet_name)} and its sheet in the workbook. You can undo it.</p>`,
      actions: '<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--danger" data-action="pe-delete-go">Delete panel</button>' });
  };
  ACTIONS['pe-delete-go'] = () => {
    const h = PE.page.panel;
    Bridge.call('delete_panel', S.project.file, S.sub, h.id).then((r) => {
      if (!r.written) {
        App.dialog({ title: `${esc(h.cabinet_name)} is still in use`, body: `<p>Change these first, then delete the panel:</p><ul class="pe-list">${r.issues.map((i) => `<li>${esc(i.message)}</li>`).join('')}</ul>`,
          actions: '<button class="btn btn--primary" data-action="close">OK</button>' });
        return;
      }
      App.closeDialog(); reload(); App.network.reload(); App.devicePreview.reload(); HD.reset();
      const sub = App.curSub(); if (sub && sub.panels) sub.panels -= 1;
      App.go('#/panels');
      toast(`Deleted ${h.cabinet_name}`, 'trash', () => Bridge.call('restore_panel', S.project.file, S.sub, r.panel)
        .then((x) => { if (!x.written) { toast(`Not restored. ${(x.issues[0] || {}).message || ''}`, 'error'); return; } App.network.reload(); App.devicePreview.reload(); if (App.curSub()) App.curSub().panels += 1; App.go(`#/panels/${x.id}`); })
        .catch((e) => toast(e.message, 'error')));
    }).catch((e) => toast(e.message, 'error'));
  };
  const readOnly = (p, t) => (t === 'devices' ? `<div class="table-wrap"><table class="table"><thead><tr><th>Part</th><th class="num pe-w-70">Qty</th><th>Purpose</th></tr></thead>
    <tbody>${p.devices.map((d) => `<tr><td>${esc(d.label)}<span class="cell-sub"><span class="mono">${esc(d.part_id)}</span></span></td><td class="num">${d.qty}</td><td>${esc(d.purpose || '')}</td></tr>`).join('')}</tbody></table></div>`
    : t === 'document' ? kv([['Register document', docLabel(p)]])
    : t === 'enclosure' ? kv(ENC_SHOWN.map(([k, label, unit]) => { const v = dig(p.enclosure, k.split('.')); return v == null ? null : [label, k === 'cable_entry' ? ENTRY[v] || v : unit ? `${v} ${unit}` : String(v)]; }).filter(Boolean))
    : t === 'terminals' ? stripTable(p, (s) => `${esc(s.block_override || s.block)}`, (s) => `<span class="mono">${s.qty.override ?? s.qty.value}</span><span class="cell-sub">${esc(s.qty.rule)}</span>`)
    : t === 'options' ? kv(shownOptions(p))
    : '<p class="muted">Port plans of a hand-written panel are in its file.</p>');
  /* A mirror's enclosure, options and document, each under the label the editable tabs give it (polish-v07 N11.44). */
  const kv = (rows) => `<dl class="kv">${rows.map(([k, v]) => `<dt>${esc(k)}</dt><dd>${esc(v)}</dd>`).join('')}</dl>`;
  const ENC_SHOWN = [['make', 'Make'], ['model', 'Model'], ['ordering_code', 'Ordering code'], ['h_mm', 'Height', 'mm'], ['d_mm', 'Depth', 'mm'], ['w_mm', 'Width', 'mm'],
    ['base_frame.h_mm', 'Base frame height', 'mm'], ['base_frame.d_mm', 'Base frame depth', 'mm'], ['base_frame.w_mm', 'Base frame width', 'mm'], ['cable_entry', 'Cable entry'], ['ip_rating', 'IP rating'], ['colour', 'Colour']];
  const ENTRY = { top: 'Top', side: 'Side', bottom: 'Bottom' };
  /* a register document by its number, then its title; the key only when both are empty (polish-v07 N11.20) */
  const docName = (x) => [x.doc_no, x.title].filter(Boolean).join(' · ') || x.key;
  const docLabel = (p) => { const x = p.documents.find((y) => y.key === p.document); return x ? docName(x) : p.document; };
  const rated = (d, v) => (v != null ? `${v} A` : d.value != null ? `${d.value} A, automatic` : d.rule ? 'No automatic rating' : 'Not known while the values are stopped');
  function shownOptions(p) {
    const value = (k) => p.options.find((x) => x.key === k).value, hk = value('housekeeping'), yes = (v) => (v === true ? 'Yes' : 'No');
    const opts = OPTIONS.map(([k, label, kind]) => {
      const v = value(k), d = DV[k] && p.derived[DV[k][0]];
      if (d) return [k === 'main_mcb_override_a' ? 'Main MCB rating' : label, rated(d, v)];
      return [label, Array.isArray(kind) ? shownValue(v, kind) : v == null ? 'None' : `${v}${kind ? ` ${kind}` : ''}`];
    });
    const bus = value('grounding_busbars').map((k) => { const b = p.busbars.find((x) => x.key === k); return b ? b.tag || b.description.split('\n')[0] : k; });
    const kit = KIT.map(([f, label]) => [label, hk[f] == null ? `Default ${p.housekeeping.defaults[f]}` : String(hk[f])]);
    const socket = hk.socket || p.housekeeping.socket_default, sk = p.housekeeping.sockets.find((s) => s.part_id === socket);
    const ratings = Object.keys(LOADS).filter((k) => p.housekeeping.ratings[k]).map((k) => [LOADS[k], rated(p.housekeeping.ratings[k], p.housekeeping.ratings[k].override)]);
    return [...opts, ['Grounding busbars', bus.join(', ') || 'None'], ...kit, ['Heater', yes(hk.heater)], ['Hygrostat', yes(hk.hygrostat)],
      ['Socket', sk ? sk.label : socket], ...ratings, ['Miscellaneous rows', value('misc_items').join(', ') || 'None']];
  }

  /* ---------- Port plans: each device's own; the sized switches' are computed ---------- */
  const GROUPS = [['uplinks_l3', 'Uplink to L3'], ['uplinks', 'Uplink'], ['downlinks', 'Downlink']];
  const SPEEDS = ['10M', '100M', '1G', '2.5G', '5G', '10G', '25G'], MEDIA = ['MM', 'SM', 'RJ45'];
  const cellSel = (key, opts, label) => `<label class="sr-only" for="pe-${key}">${label}</label>${select('pe-' + key, opts, str(PD.shown(key)), { cls: 'ctl', invalid: !!PD.errors[key] })}`;
  const cellNum = (key, label) => `<label class="sr-only" for="pe-${key}">${label}</label>${text(key, { num: true, mono: true }).replace('class="input', 'class="ctl input')}`;
  const allocs = (plan) => GROUPS.flatMap(([g, use]) => ((plan && plan[g]) || []).map((a, i) => ({ g, use, i, a })));
  const result = (r) => `<div class="table-foot"><span>Engine result</span><span>${r.lines.length ? r.lines.map((x) => `<span class="pe-result-qty">${esc(x.qty)} × ${esc(x.label || x.part_id || '')}</span> <span class="muted">${esc(x.description)}</span>`).join('<br>') : '<span class="muted">No SFPs or cables for this device</span>'}</span></div>`;
  /* r.l2 is null for a device with no link to the L2 switch (plan M89): nothing to change on Parts */
  const l2Line = (r) => `<p class="small pe-l2-line">${r.l2 && r.l2.ports ? `Linked to the L2 switch: ${r.l2.ports} × ${esc(r.l2.speed)} ${esc(r.l2.media)}.` : 'Not linked to the L2 switch.'}${r.l2 ? ` <a href="#/parts" data-action="pe-parts" data-i="${r.equipment}">Change on Parts</a>` : ''}</p>`;
  /* one section per generated row, headed by its BOM tag (plan M96, Q97) */
  function portSection(r, p) {
    const d = p.devices.find((x) => x.device === r.device) || r, tag = r.tag ? ` <span class="mono pe-head-sub">${esc(r.tag)}</span>` : '';
    /* the row's name, its tag, then its make, model and purpose as the Devices tab gives them (polish-v07 N11.43, plan M147) */
    const head = `<h3>${esc(r.name)}${tag} <span class="muted pe-head-sub">${esc(d.label)}</span></h3>`;
    if (!r.editable) {
      const rows = allocs(r.used);
      return `<section class="section">${head}<p class="muted small pe-port-note">Worked out by the switch sizing from Parts. Read-only.</p>
        <div class="table-wrap pe-port-table"><table class="table"><thead><tr><th>Use</th><th class="num pe-w-90">Ports</th><th class="pe-w-100">Speed</th><th class="pe-w-100">Media</th><th class="num pe-w-90">Spare</th></tr></thead>
        <tbody>${rows.map(({ use, a }) => `<tr><td>${use}</td><td class="num">${a.count}</td><td class="mono">${esc(a.speed)}</td><td class="mono">${esc(a.media)}</td><td class="num">${a.spare}</td></tr>`).join('') || '<tr class="empty-row"><td colspan="5">No ports in use.</td></tr>'}</tbody></table>${result(r)}</div></section>`;
    }
    /* a monitor or a plain KVM: no link and no plan written, so nothing to allocate (plan M89) */
    if (!r.offered) return `<section class="section">${head}<p class="muted small pe-port-note">Not on the network, so it has no port plan.</p></section>`;
    /* a device's rows share its port plan: only its first section in the panel edits it */
    if (p.ports.findIndex((x) => x.device === r.device) < p.ports.indexOf(r)) return `<section class="section">${head}<p class="muted small pe-port-note">Edited above: the device's rows share one port plan.</p>
      <div class="table-wrap pe-port-table">${result(r)}</div></section>`;
    const rows = allocs(r.own), k = (x, f) => `p.${r.equipment}.${x.g}.${x.i}.${f}`;
    return `<section class="section"><div class="row pe-spread">${head}
        <span class="row pe-gap-2"><label class="sr-only" for="pa-g-${r.equipment}">Use of the new allocation</label><select class="select pe-w-auto" id="pa-g-${r.equipment}">${GROUPS.map(([g, u]) => `<option value="${g}" ${g === 'downlinks' ? 'selected' : ''}>${u}</option>`).join('')}</select>
        <button class="btn btn--ghost btn--sm" data-action="pe-alloc-add" data-i="${r.equipment}" ${PD.dirty() ? 'disabled title="Save or discard the changes first"' : ''}>${icon('plus')}Add allocation</button></span></div>
      ${l2Line(r)}
      <div class="table-wrap pe-port-table"><table class="table"><thead><tr><th>Use</th><th class="num pe-w-90">Ports</th><th class="pe-w-110">Speed</th><th class="pe-w-100">Media</th><th class="num pe-w-90">Spare</th><th class="pe-w-44"><span class="sr-only">Remove</span></th></tr></thead>
      <tbody>${rows.map((x) => { const bad = ['count', 'speed', 'media', 'spare'].map((f) => PD.errors[k(x, f)]).filter(Boolean); const chg = ['count', 'speed', 'media', 'spare'].some((f) => k(x, f) in PD.draft);
        return `<tr${chg ? ' class="is-changed"' : ''}><td>${x.use}${bad.length ? `<span class="err small">${icon('error')}<span>${esc(bad[0])}</span></span>` : ''}</td><td>${cellNum(k(x, 'count'), `${x.use} ports`)}</td><td>${cellSel(k(x, 'speed'), SPEEDS, `${x.use} speed`)}</td><td>${cellSel(k(x, 'media'), MEDIA, `${x.use} media`)}</td><td>${cellNum(k(x, 'spare'), `${x.use} spare ports`)}</td>
        <td><button class="btn btn--ghost btn--icon btn--sm btn--del" data-action="pe-alloc-remove" data-i="${r.equipment}" data-g="${x.g}" data-n="${x.i}" aria-label="Remove ${x.use.toLowerCase()} ${x.a.count} × ${esc(x.a.speed)}" ${PD.dirty() ? 'disabled title="Save or discard the changes first"' : ''}>${icon('trash')}</button></td></tr>`; }).join('')
        || '<tr class="empty-row"><td colspan="6">No ports beyond its L2 link. Add an allocation for the ports it uses.</td></tr>'}</tbody></table>${result(r)}</div>
      <div class="form form--3 pe-serial">${edit(`p.${r.equipment}.serial_ports`, 'Serial ports', num(`p.${r.equipment}.serial_ports`, '', { placeholder: 'Default 0' }), 'Each one adds a serial cable to the BOM.')}</div></section>`;
  }
  const ports = (p) => `<div class="pe-ports"><p class="muted pe-measure">A port plan belongs to the device on Parts, so a change here also applies to the other panels with that device, on both sides. The engine works out the SFPs and cables and shows them under each table.</p>
    ${p.ports.map((r) => portSection(r, p)).join('') || '<p class="muted">No devices in this panel.</p>'}</div>`;
  /* Adding or removing an allocation writes the device's whole port plan at once. */
  function writePlan(row, plan) {
    const empty = GROUPS.every(([g]) => !(plan[g] || []).length) && !plan.serial_ports;
    Bridge.call('set_port_plan', S.project.file, S.sub, row.device, empty ? null : plan).then((r) => {
      if (!r.written) { toast(`Not changed. ${(r.issues[0] && r.issues[0].message) || 'The plan was refused.'}`, 'error'); return; }
      changed(); App.render();
    }).catch((e) => toast(e.message, 'error'));
  }
  const rowOf = (i) => PE.page.ports.find((x) => x.equipment === +i);
  const planOf = (row) => JSON.parse(JSON.stringify(row.own || { uplinks_l3: [], uplinks: [], downlinks: [], serial_ports: 0 }));
  ACTIONS['pe-alloc-add'] = (el) => {
    const row = rowOf(el.dataset.i), plan = planOf(row), g = document.getElementById('pa-g-' + el.dataset.i).value;
    const link = row.l2 || {};
    plan[g] = [...(plan[g] || []), { count: 1, speed: link.speed || '1G', media: link.media || 'MM', spare: 0 }];
    writePlan(row, plan);
  };
  ACTIONS['pe-alloc-remove'] = (el) => {
    const row = rowOf(el.dataset.i), plan = planOf(row);
    plan[el.dataset.g] = plan[el.dataset.g].filter((_, i) => i !== +el.dataset.n);
    writePlan(row, plan);
  };
  ACTIONS['pe-parts'] = (el, e) => { e.preventDefault(); App.fix({ file: 'substation.yaml', location: `equipment[${el.dataset.i}]` }); };

  /* ---------- Options: for every generated panel, or this one only ---------- */
  const OPTIONS = [
    ['dc_spare_branches_per_feed', 'DC spare branches per feed', '', 'Spare MCBs on each of feed 1 and feed 2.'],
    ['ac_spare_branches', 'AC spare branches', ''],
    ['dc_spare_rating_a', 'DC spare rating', 'A', 'Empty uses the largest device branch.'],
    ['ac_spare_rating_a', 'AC spare rating', 'A', 'Empty uses the largest housekeeping branch.'],
    ['ventilation', 'Ventilation', [['auto', 'Automatic (from the heat calculation)'], ['forced', 'Fans'], ['natural', 'Filters']]],
    ['change_over_diodes', 'Change-over diodes', [['auto', 'Automatic'], ['true', 'Yes'], ['false', 'No']]],
    ['main_mcb_override_a', 'Main MCB override', 'A', 'Empty uses the sizing rule.'],
    ['aux_socket_a', 'Auxiliary socket', 'A', 'Empty means no socket.'],
    ['inter_panel_terminals', 'Inter-panel terminals', ''],
    ['smoke_detector', 'Smoke detector', [['terminals', 'Terminals only, detector by others'], ['supplied', 'Supplied with the panel'], ['none', 'None']]]];  // ADR 0032
  const shownValue = (o, opts) => { const v = str(o); const hit = Array.isArray(opts) && opts.find(([x]) => x === v); return hit ? hit[1] : v || 'None'; };
  function options(p) {
    const own = S.optScope === 'own', n = p.panel.number, scope = own ? String(n) : 'all';
    const owned = p.options.filter((o) => o.own);
    const rows = OPTIONS.map(([k, label, kind, help]) => {
      const o = p.options.find((x) => x.key === k), key = `o.${scope}.${k}`;
      if (DV[k] && p.derived[DV[k][0]]) return edit(key, DV[k][1], mainMcb(p, key, own ? o.shared : '', DV[k][0]), `Click the rating to type your own${own ? ' for this panel' : ' for every generated panel'}.`);
      const opts = Array.isArray(kind) ? (own ? [['', `Shared: ${shownValue(o.shared, kind)}`], ...kind] : kind) : null;
      const [ctl, why] = offer(p, k, opts ? choice(key, opts) : num(key, kind, own ? { placeholder: str(o.shared) ? `Shared ${str(o.shared)}` : 'None shared' } : {}), help || '');  // plan M124
      const note = own && o.own ? `${badge('info', `Own value · shared ${shownValue(o.shared, kind)}`)} <button class="btn btn--ghost btn--sm" data-action="pe-use-shared" data-key="${key}">Use the shared value</button>`
        : !own && o.own ? `<span class="muted small">This panel has its own value, ${esc(shownValue(o.value, kind))}.</span>` : '';
      return edit(key, esc(label), ctl, [why, note].filter(Boolean).join(' '));
    }).join('');
    return `${scopeField(own, `${own ? `Values you set are kept for ${esc(p.panel.cabinet_name)} only and marked Own value.` : 'Values you set apply to every generated panel that has no value of its own.'}${owned.length ? ` This panel has ${plural(owned.length, 'own value')}.` : ''}`)}
      <div class="form form--2">${rows}</div>${derivedRules(p)}${busbars(p, own)}${kitSection(p, `${own ? p.panel.number : 'all'}.`, own)}${miscSection(p, `mi.${own ? p.panel.number : 'all'}`, own)}`;
  }
  /* ADR 0040: what the engine chose for this panel and why; read here, changed through the inputs above. */
  const derivedRules = (p) => (!p.derived.fan && !p.derived.cable_managers ? '' : `<div class="form form--2 pe-mt-3">${p.derived.fan ? field('Fan', shownRule('Fitted', p.derived.fan), 'From the heat calculation and the library\'s fans; the ventilation option above decides whether fans are fitted.') : ''}${p.derived.cable_managers ? field('Cable managers', shownRule('Quantity', p.derived.cable_managers), 'Switched per device on Parts.') : ''}</div>`);
  const scopeField = (own, help) => `<div class="field pe-mb-4"><span class="label" id="pe-scope-l">Apply to</span><div class="segmented" role="radiogroup" aria-labelledby="pe-scope-l">
        <label><input type="radio" name="pe-scope" value="all" data-action="pe-scope" ${own ? '' : 'checked'}><span>All generated panels</span></label><label><input type="radio" name="pe-scope" value="own" data-action="pe-scope" ${own ? 'checked' : ''}><span>This panel only</span></label></div>
      <span class="help">${help}</span></div>`;
  /* Grounding busbars (M58): one checkbox per busbar in the library's catalogue; a tick writes at once. */
  function busbars(p, own) {
    const o = p.options.find((x) => x.key === 'grounding_busbars'), on = own || !p.panel.generated ? o.value : o.shared;
    const busy = F.dirty() ? 'disabled title="Save or discard the changes first"' : '';
    const note = p.panel.generated && own && o.own ? `${badge('info', 'Own value')} <button class="btn btn--ghost btn--sm" data-action="pe-bus-shared" ${busy}>Use the shared busbars</button>`
      : p.panel.generated && !own && o.own ? '<span class="muted small">This panel has its own busbars.</span>'
        : p.panel.mirror_of && o.own ? `${badge('info', 'Own value')} <button class="btn btn--ghost btn--sm" data-action="pe-bus-shared" ${busy}>Use ${esc(p.panel.mirror_name)}'s busbars</button>`
          : p.panel.mirror_of ? `<span class="muted small">As ${esc(p.panel.mirror_name)}.</span>` : '';
    return `<fieldset class="section pe-busbars"><legend class="pe-p-0"><h3 class="pe-m-0">Grounding busbars</h3></legend>
      <p class="lede">Each one ticked is a group H row.${note ? ' ' + note : ''}</p>${p.derived.grounding ? `<span class="dv-rule">${esc(p.derived.grounding.rule)}</span>` : ''}
      ${p.busbars.map((b) => `<label class="check pe-busbar-row"><input type="checkbox" data-action="pe-busbar" data-key="${esc(b.key)}" ${on.includes(b.key) ? 'checked' : ''} ${busy}><span>${esc(b.description)} <span class="muted small mono">${esc(b.tag)}</span></span></label>`).join('')}</fieldset>`;
  }
  function writeBusbars(list) {
    const p = PE.page, own = S.optScope === 'own';
    const call = !p.panel.generated ? Bridge.call('set_panel_field', S.project.file, S.sub, p.panel.id, ['options', 'grounding_busbars'], list)
      : list === null ? Bridge.call('remove_panel_option', S.project.file, S.sub, 'grounding_busbars', p.panel.number)
        : Bridge.call('set_panel_option', S.project.file, S.sub, 'grounding_busbars', list, own ? p.panel.number : null);
    call.then((r) => {
      if (r && r.written === false) { toast(`Not changed. ${(r.issues[0] && r.issues[0].message) || 'The busbars were refused.'}`, 'error'); return; }
      changed(); App.render();
    }).catch((e) => toast(`Not changed. ${e.message}`, 'error'));
  }
  ACTIONS['pe-busbar'] = (el) => {
    const p = PE.page, ticked = new Set([...document.querySelectorAll('[data-action="pe-busbar"]:checked')].map((x) => x.dataset.key));
    writeBusbars(p.busbars.map((b) => b.key).filter((k) => ticked.has(k)));
  };
  ACTIONS['pe-bus-shared'] = () => writeBusbars(null);
  ACTIONS['pe-scope'] = (el) => { S.optScope = el.value; App.render(); };
  ACTIONS['pe-use-shared'] = (el) => { PD.set(el.dataset.key, ''); S.dirty = true; App.render(); };

  /* ---------- Terminals (ADR 0033): each strip's quantity from its rule, which the panel may override, and its block type ---------- */
  const stripTable = (p, block, qty, changed = () => false) => `<div class="table-wrap"><table class="table"><thead><tr><th>Strip</th><th class="pe-w-220">Block type</th><th>Quantity</th></tr></thead>
    <tbody>${p.terminals.map((s) => `<tr${changed(s) ? ' class="is-changed"' : ''}><td><span class="mono">${esc(s.code)}</span><span class="cell-sub">${esc(s.description)}</span></td><td>${block(s)}</td><td>${qty(s)}</td></tr>`).join('')}</tbody></table>
    <div class="table-foot"><span>${plural(p.terminals.length, 'strip')}</span><span>The spare terminals of Project settings are added to the wiring strips. Strips a device brings stay as its part gives them.</span></div></div>`;
  function stripQty(key, d, inherited, label = 'Quantity', unit = '', subject = '', name = '') {
    if (PE.dv === key) return App.derived(key, { editing: true, id: PFX + key, label, rule: d.rule, control: num(key, unit).replace('<input ', `<input data-pdv="${key}" `) });
    const eff = str(F.shown(key)) || str(inherited), u = unit ? ` ${unit}` : '';
    return App.derived(key, { label, shown: `${eff || d.value}${u}`, auto: `${d.value}${u}`, overridden: !!eff, changed: key in F.draft, bad: !!F.errors[key], rule: d.rule, edit: 'pe-dv-edit', reset: 'pe-dv-reset', ...mirroredReset(PE.page, key, inherited) })
      + (eff && subject ? reasonLine(PE.page, subject, eff, d.value, name) : '');
  }
  function terminals(p) {
    if (!p.terminals.length) return `<p class="muted">${p.reason ? 'The strips cannot show while the automatic values for this substation are stopped. The note above says why.' : 'This panel has no terminal strips.'}</p>${strays(p)}`;
    const gen = p.panel.generated, own = gen && S.optScope === 'own', pre = gen ? `${own ? p.panel.number : 'all'}.` : '';
    const mirror = !!p.panel.mirror_of, m = esc(p.panel.mirror_name || '');  // M189: a mirror's own lists replace the mirrored panel's
    const ov = p.options.find((x) => x.key === 'terminal_overrides'), bo = p.options.find((x) => x.key === 'terminal_block_overrides');
    const inherited = (o, code) => ((own || mirror) && !o.own ? str(o.shared[code]) : '');  // this panel's own list replaces the shared one
    const head = gen ? scopeField(own, own ? `Overrides you set are kept for ${esc(p.panel.cabinet_name)} only; once it has its own, the shared ones no longer reach it.` : `Overrides you set apply to every generated panel that has none of its own.${ov.own || bo.own ? ' This panel has its own.' : ''}`)
      : mirror ? `<p class="muted pe-lede">Click a quantity to type this panel's own. Empty it to take ${m}'s again.${ov.own || bo.own ? ` This panel has its own overrides, so ${m}'s no longer reach it.` : ''}</p>`
        : '<p class="muted pe-lede">Click a quantity to type your own. Empty it to use the rule.</p>';
    return head + stripTable(p, (s) => { const key = `tb.${pre}${s.code}`, inh = inherited(bo, s.code);
      return `<label class="sr-only" for="${PFX}${key}">Block type of ${esc(s.code)}</label>${choice(key, [['', inh ? (mirror ? asMirrored(p, inh) : `Shared: ${inh}`) : `Rule: ${s.block}`], ...p.terminal_blocks]).replace('class="select', 'class="ctl select')}`;
    }, (s) => { const key = `t.${pre}${s.code}`, bad = err(key) || err(`tb.${pre}${s.code}`);
      return stripQty(key, s.qty, inherited(ov, s.code), 'Quantity', '', `terminals.${s.code}`, `Terminal strip ${s.code}`) + (bad ? `<span class="err small">${icon('error')}<span>${esc(bad)}</span></span>` : '');
    }, (s) => `t.${pre}${s.code}` in F.draft || `tb.${pre}${s.code}` in F.draft);
  }

  /* Overrides on strips the panel does not have (M181, Q180 (3) (a)): they stop the values, so they are listed even
     then, where they are written (a generated panel's own list, or the shared one), each with Clear, which drafts
     its removal for the save bar as emptying its field would */
  function strays(p) {
    if (!p.stray_strips.length) return '';
    const gen = p.panel.generated;
    const rows = p.stray_strips.map((s) => {
      const o = p.options.find((x) => x.key === s.field), shared = gen && !o.own, mirrored = !!p.panel.mirror_of && !o.own;
      const key = `${s.field === 'terminal_overrides' ? 't' : 'tb'}.${gen ? `${shared ? 'all' : p.panel.number}.` : ''}${s.code}`, cleared = F.draft[key] === '';
      return `<tr${cleared ? ' class="is-changed"' : ''}><td><span class="mono">${esc(s.code)}</span></td><td>${esc(s.label)}${shared ? '<span class="cell-sub">Shared by every generated panel</span>' : mirrored ? `<span class="cell-sub">From ${esc(p.panel.mirror_name)}</span>` : ''}</td><td class="mono">${esc(String(s.value))}</td>
        <td>${mirrored ? `<button class="btn btn--secondary btn--sm" id="pe-stray-own-${esc(key)}" data-action="pe-stray-own" data-field="${esc(s.field)}" aria-label="Clear the ${esc(s.label)} of strip ${esc(s.code)} for this panel">Clear for this panel</button>`
          : cleared ? '<span class="muted small">Cleared. Save to apply.</span>' : `<button class="btn btn--secondary btn--sm" id="pe-stray-${esc(key)}" data-action="pe-stray-clear" data-key="${esc(key)}" aria-label="Clear the ${esc(s.label)} of strip ${esc(s.code)}">Clear</button>`}</td></tr>`;
    }).join('');
    return `<section class="section pe-mt-5"><h3>Overrides on strips this panel does not have</h3>
      <p class="lede">They stop the automatic values. Clear them and save, or give the panel the strip again.</p>
      <div class="table-wrap"><table class="table"><thead><tr><th>Strip</th><th>Sets</th><th>Value</th><th class="pe-w-190"><span class="sr-only">Action</span></th></tr></thead><tbody>${rows}</tbody></table></div></section>`;
  }
  /* M189: a mirror clears an override it takes from the panel it mirrors by getting its own list, that panel's
     without the strays, written at once; that panel keeps its own */
  ACTIONS['pe-stray-own'] = (el) => {
    const p = PE.page, field = el.dataset.field, o = p.options.find((x) => x.key === field);
    const stray = p.stray_strips.filter((s) => s.field === field).map((s) => s.code);
    const list = Object.fromEntries(Object.entries(o.shared).filter(([code]) => !stray.includes(code)));
    Bridge.call('set_panel_field', S.project.file, S.sub, p.panel.id, ['options', field], list)
      .then(() => { changed(); toast(`Cleared for ${p.panel.cabinet_name}`); App.render(); })
      .catch((e) => toast(`Not changed. ${e.message}`, 'error'));
  };
  ACTIONS['pe-stray-clear'] = (el) => {  // the pressed button leaves the page: the focus goes to the next Clear, else to Save
    const all = [...document.querySelectorAll('[data-action="pe-stray-clear"]')], at = all.findIndex((b) => b.dataset.key === el.dataset.key);
    const next = all[at + 1] || all[at - 1];
    F.set(el.dataset.key, ''); S.dirty = true; App.render();
    const n = (next && document.querySelector(`[data-action="pe-stray-clear"][data-key="${next.dataset.key}"]`)) || document.querySelector('.savebar .btn--primary');
    if (n) n.focus();
  };

  /* ---------- Cabinet housekeeping (ADR 0032): the kit's counts, heater and hygrostat, each load's breaker ---------- */
  const KIT = [['lamps', 'Lamps'], ['fans', 'Fans', 'With fans'], ['thermostats_forced', 'Thermostats with fans'], ['thermostats_natural', 'Thermostats with filters'], ['filters', 'Vent filters', 'With filters']];
  const LOADS = { lamp: 'Lamp breaker', fan: 'Fan and thermostat breaker', thermostat: 'Thermostat breaker', heater: 'Heater breaker' };
  /* A housekeeping part this library lacks (plan M124): the choice that asks for it stays listed but greyed,
     so it cannot be chosen, and the page's reason replaces the help. A file that already asks shows the
     refusal on the field (seedRefused). */
  const ASKS = { heater: 'true', hygrostat: 'true', smoke_detector: 'supplied' };
  function offer(p, f, ctl, help) {
    const reason = p.housekeeping.unavailable[f];
    if (!reason) return [ctl, help];
    return [ctl.replace(`<option value="${ASKS[f]}"`, '$& disabled'), `${esc(reason)}. Add one under Library › Catalogues › Housekeeping.`];
  }
  function kitSection(p, pre, own) {
    const hk = p.housekeeping, o = p.options.find((x) => x.key === 'housekeeping'), inh = (path) => (own && !o.own ? str(dig(o.shared, path)) : '');
    const shownBool = (v) => (v === true || v === 'true' ? 'Yes' : 'No');
    const mirror = !!p.panel.mirror_of, sh = (v, sel) => (mirror ? asMirrored(p, v) : `Shared${sel ? ':' : ''} ${v}`);  // M189
    const counts = KIT.map(([f, label]) => { const key = `hk.${pre}${f}`, i = inh([f]);
      return edit(key, esc(label), num(key, '', { placeholder: i ? sh(i) : `Default ${hk.defaults[f]}` })); }).join('');
    const extras = [['heater', 'Heater'], ['hygrostat', 'Hygrostat']].map(([f, label]) => { const key = `hk.${pre}${f}`;
      const [ctl, help] = offer(p, f, choice(key, [['', own && !o.own ? sh(shownBool(inh([f]) || false), true) : `Default: ${shownBool(false)}`], ['true', 'Yes'], ['false', 'No']]), f === 'heater' ? 'Adds its row, its own breaker and its strips.' : '');
      return edit(key, esc(label), ctl, help); }).join('');
    /* the socket from the library's sockets (the page's list); empty is the catalogue's */
    const sk = `hk.${pre}socket`, sockLabel = (id) => (hk.sockets.find((s) => s.part_id === id) || { label: id }).label;
    const socket = edit(sk, 'Socket', choice(sk, [['', own && !o.own ? sh(sockLabel(inh(['socket']) || hk.socket_default), true) : `Default: ${sockLabel(hk.socket_default)}`], ...hk.sockets.map((s) => [s.part_id, s.label])]), 'Fitted when the panel has an auxiliary socket (Options above).');
    /* a breaker with no automatic rating, or any while the values are stopped (M181): the plain field, so a typed rating can clear the stop */
    const ratings = Object.keys(LOADS).filter((k) => hk.ratings[k]).map((k) => { const key = `hk.${pre}branch_ratings.${k}`, d = hk.ratings[k], i = inh(['branch_ratings', k]);
      if (d.value == null) return edit(key, LOADS[k], num(key, 'A', { placeholder: i ? sh(i) : d.rule ? 'None' : 'Automatic' }), esc(d.rule || 'No automatic rating while the values are stopped. A rating you type here is used.'));
      return edit(key, LOADS[k], stripQty(key, d, i, 'Rating', 'A', `housekeeping.${k}`, `${LOADS[k]} rating`), 'Click the rating to type your own.'); }).join('');
    const note = mirror ? (o.own ? ` ${badge('info', 'Own value')} Once this panel has its own kit, ${esc(p.panel.mirror_name)}'s no longer reaches it.` : '')
      : !p.panel.generated ? '' : own && o.own ? ` ${badge('info', 'Own value')} Once this panel has its own kit, the shared one no longer reaches it.` : !own && o.own ? ' <span class="muted small">This panel has its own kit.</span>' : '';
    return `<section class="section pe-mt-5"><h3>Cabinet housekeeping</h3>
      <p class="lede">Empty counts use the spec's kit. Fans or filters follow the ventilation.${note}</p>
      <div class="form form--3">${counts}${extras}${socket}</div><div class="form form--2 pe-mt-3">${ratings}</div></section>`;
  }

  /* ---------- Miscellaneous rows (plan M70): free text, each printed last in group H as 1 Lot ---------- */
  function miscSection(p, key, own) {
    const o = p.options.find((x) => x.key === 'misc_items'), inh = own && !o.own ? o.shared.join(', ') : '';
    const mirror = !!p.panel.mirror_of;  // M189
    const note = mirror ? (o.own ? ` ${badge('info', 'Own value')} Once this panel has its own rows, ${esc(p.panel.mirror_name)}'s no longer reach it.` : '')
      : !p.panel.generated ? '' : own && o.own ? ` ${badge('info', 'Own value')} Once this panel has its own rows, the shared ones no longer reach it.` : !own && o.own ? ' <span class="muted small">This panel has its own rows.</span>' : '';
    return `<section class="section pe-mt-5"><h3>Miscellaneous rows</h3>
      <p class="lede">Each line is a group H row, printed last with a quantity of 1 Lot.${note}</p>
      <div class="form">${edit(key, 'Rows', area(key, { placeholder: inh ? (mirror ? asMirrored(p, inh) : `Shared ${inh}`) :'e.g. Miscellaneous: cable ties, labels' }), 'One row per line. Empty uses none.')}</div></section>`;
  }

  /* ---------- Document ---------- */
  function docTab(p) {
    const e = p.documents.find((x) => x.key === str(F.shown('doc'))), nt = p.panel.generated ? `nt.${p.panel.number}` : 'nt';
    return `<div class="form form--3">${edit('doc', 'Register document', choice('doc', p.documents.map((x) => [x.key, docName(x)])), `${p.panel.generated ? 'Shared by every generated panel. ' : ''}Chosen from the project's document register.`)}
      ${field('Document number', input('pe-dn', e ? e.doc_no : '', { mono: true, readonly: true }), 'Printed in the page header and footer.')}${field('Revision', input('pe-dr', e ? e.rev : '', { mono: true, readonly: true }))}</div>
      <div class="row pe-mt-3"><a class="btn btn--secondary btn--sm" href="#/project/documents">Edit in the register</a></div>
      <div class="form pe-mt-5">${edit(nt, 'Notes', area(nt, { rows: 4 }), `Your own notes on ${esc(p.panel.cabinet_name)}. Never printed in the workbook.`)}</div>`;
  }

  /* ---------- YAML: read-only ---------- */
  const hl = (line) => esc(line).replace(/^(\s*)(- )?([A-Za-z_][\w]*)(:)/, '$1$2<span class="k">$3</span>$4').replace(/(#.*)$/, '<span class="c">$1</span>');
  function yaml(p) {
    const lines = p.yaml.replace(/\n$/, '').split('\n'), name = p.panel.file.split(/[\\/]/).slice(-2).join('/');
    return `<div class="toolbar"><span class="mono pe-file">${esc(name)}</span>${p.panel.generated ? badge('info', 'Generated') : ''}<span class="sp"></span><span class="muted small">${icon('lock')} ${p.panel.generated ? 'Written by the layout. Read-only.' : 'Read-only in the app for now'}</span></div>
      <div class="code" role="textbox" aria-readonly="true" aria-multiline="true" aria-label="${esc(name)} source" tabindex="0">
        <div class="gut" aria-hidden="true">${lines.map((_, i) => `<div>${i + 1}</div>`).join('')}</div>
        <div class="src">${lines.map((x) => `<div>${hl(x) || ' '}</div>`).join('')}</div></div>`;
  }
})();
