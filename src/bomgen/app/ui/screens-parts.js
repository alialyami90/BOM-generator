/* Screen: Parts (plan M23; docs/ui/screens.md "Parts", components.md "Parts and Device preview").
   Replaces Network. One row per equipment entry with its library part, the part number printed on
   the BOM and this design's overrides; the network inputs and the catalogue brands. Every value comes
   from parts_page; the writers decide what an override is (equal to the library is none). */
(function () {
  const { esc, S, ACTIONS, SCREENS, banner, field, input, select, pageHead, toast } = App;
  const plural = (n, one) => `${n} ${one}${n === 1 ? '' : 's'}`;
  const sub = () => App.sub;

  /* ---------- the draft form: every field is saved together with the save bar ---------- */
  const NET = { ied_count: 'int', topology: 'choice', ring_max_switches: 'int', l1_uplinks_per_switch: 'int', l1_interlink: 'bool', l3_uplinks_per_l2: 'int', l1_per_side: 'int', l2_per_side: 'int' };
  const SPARES = { port_fraction: ['Ports kept free on each switch', '%', 'pct'], sfp_per_l1: ['Spare SFPs on each L1', '', 'int'], dc_branches_per_feed: ['Spare DC branches per feed', '', 'int'], ac_branches: ['Spare AC branches', '', 'int'], rack_u_reserved: ['Rack space kept free', 'U', 'int'], terminals_fraction: ['Spare terminals on each wiring strip', '%', 'pct'] };
  const VALUES = [['height_u', 'Height', 'int'], ['unit_power_w', 'Power', 'num'], ['supply_type', 'Supply', 'choice'], ['voltage_v', 'Voltage', 'int'], ['power_supplies', 'Supplies', 'int'], ['inrush_a', 'Inrush', 'num'], ['load_type', 'Load', 'choice']];
  const EQ = { part_id: 'choice', ordering_code: 'text', qty: 'int', redundant: 'bool', cable_manager: 'bool', alarm_on_branch_mcb: 'bool', purpose: 'text', tag: 'text', tag_type: 'text', first_nn: 'int', hwio_points: 'int', panel_hint: 'int', priority: 'int', note: 'text' };
  /* M59: the row's BOM text, [field, label, placeholder when unset] */
  const BOM_TEXT = [['purpose', 'Purpose', () => 'None'], ['tag', 'Tag', (r) => (r.tags.length ? `Automatic: ${r.tags.join(', ')}` : 'Automatic')], ['tag_type', 'Type code', () => 'From the library'], ['first_nn', 'First number', () => 'Automatic'], ['hwio_points', 'HWIO points', () => 'From the library'], ['note', 'Note (not printed)', () => 'None']];  // note: plan M71
  /* M60: one IED schedule row (ADR 0034); ports is text such as "2x100M MM + 1x1G RJ45" */
  const IED = { bay: 'text', name: 'text', qty: 'int', ports: 'text', attachment: 'choice', lands_on: 'choice', notes: 'text' };
  const ATTACH = [['dual', 'Both'], ['single_a', 'A only'], ['single_b', 'B only']], LANDS = [['l1', 'L1'], ['l2', 'L2']];
  /* M61: one external link (control centre, PCC, third party) */
  const XL = { name: 'text', count: 'int', speed: 'choice', media: 'choice', lands_on: 'choice', through_firewall: 'bool', redundant: 'bool', cable_length_m: 'num' };
  const LINK = { l2_ports: 'int', l2_speed: 'choice', l2_media: 'choice' };  // the row's link to the L2 switch
  const BRANDS = [['mcb', 'MCB make and series, AC'], ['mcb_dc', 'MCB make and series, DC'], ['terminal_blocks', 'Terminal blocks']];
  const pct = (v) => Math.round(v * 1000) / 10;
  function spec(key) {  // [path, kind]; keys are n.<field>, s.<spare>, b.<brand>, e.<row>.<field>, l.<row>.<link field>, c.<row> (COM ports), o.<row>.<value>, f.<row>.<speed>.<media>[.total|.extra]
    const [kind, a, b, c, d] = key.split('.');
    if (kind === 'n') return [['network', a], NET[a]];
    if (kind === 's') return [['spares', a], SPARES[a][2]];
    if (kind === 'y') return [['layout', a], 'int'];  // M62: y.max_panels
    if (kind === 'i') return [['network', 'ied_schedule', Number(a), b], IED[b]];  // M60: i.<row>.<field>
    if (kind === 'x') return [['network', 'external_links', Number(a), b], XL[b]];  // M61: x.<row>.<field>
    if (kind === 'b') return [['catalogue_choice', a], 'choice'];
    if (kind === 'e') return [['equipment', Number(a), b], EQ[b]];
    if (kind === 'l') return [['equipment', Number(a), b], LINK[b]];
    if (kind === 'c') return [['equipment', Number(a), 'port_plan', 'serial_ports'], 'int'];
    if (kind === 'o') return [['equipment', Number(a), 'overrides', b], VALUES.find((v) => v[0] === b)[2]];
    if (kind === 'f' && d) return [['equipment', Number(a), 'sfp', b, c, d], 'int'];  // M49: extra; M87: total
    if (kind === 'f') return [['equipment', Number(a), 'sfp', b, c], 'choice'];
    return null;
  }
  const rowAt = (i) => sub().page().parts.rows[i];
  function saved(key) {
    const p = sub().page(); if (!p || !p.parts) return '';
    const [kind, a, b, c, d] = key.split('.');
    if (kind === 'n') { const v = p.network[a]; return a === 'ied_count' && !v ? '' : typeof v === 'boolean' ? String(v) : v; }
    if (kind === 's') { const r = p.spares.find((x) => x.key === a); return r ? (SPARES[a][2] === 'pct' ? pct(r.value) : r.value) : ''; }
    if (kind === 'b') return p.catalogue_choice[a] || '';
    if (kind === 'y') return p[a] == null ? '' : p[a];
    if (kind === 'x') { const r = p.parts.links[Number(a)]; if (!r) return ''; const v = r[b]; return v == null ? '' : typeof v === 'boolean' ? String(v) : v; }
    if (kind === 'i') { const r = p.parts.ieds[Number(a)]; if (!r) return ''; const v = b === 'ports' ? r.ports_text : r[b]; return v == null ? '' : v; }
    const r = rowAt(Number(a)); if (!r) return '';
    if (kind === 'e' && b === 'cable_manager') return r.cable_manager ? String(r.cable_manager.on) : '';
    if (kind === 'e' && b === 'alarm_on_branch_mcb') return r.alarm ? String(r.alarm.on) : '';  // M58
    if (kind === 'e' && (b === 'panel_hint' || b === 'priority')) return r.placement[b] == null ? '' : String(r.placement[b]);  // M74, M76
    if (kind === 'e' && r.bom_text && b in r.bom_text) { const v = r.bom_text[b]; return v == null ? '' : v; }
    if (kind === 'e') { const v = r[b]; return v == null ? '' : typeof v === 'boolean' ? String(v) : v; }
    if (kind === 'l') return r.link ? r.link[b] : '';
    if (kind === 'c') return r.serial_ports == null ? '' : r.serial_ports;
    if (kind === 'o') { const v = b in r.overrides ? r.overrides[b] : r.library ? r.library[b] : null; return v == null ? '' : v; }
    if (kind === 'f') {
      const f = r.sfp.find((x) => x.speed === b && x.media === c); if (!f) return '';
      if (d === 'total') return f.quantity.override == null ? '' : f.quantity.override;  /* M87: empty: the automatic spare */
      return d === 'extra' ? f.extra : f.choice || '';
    }
    return '';
  }
  let cleared = '';  // what a part change cleared, said once the save is done
  /* M87: the extra a typed SFP total keeps: the drafted one, which the same save writes in either order; null is the file's */
  const draftExtra = (path) => { const k = `f.${path[1]}.${path[3]}.${path[4]}.extra`; return k in PF.draft ? Number(PF.draft[k] || 0) : null; };
  function write(path, value) {
    const f = S.project.file, sid = S.sub;
    if (path[0] === 'equipment' && path[2] === 'sfp' && path[5] === 'total') return Bridge.call('set_sfp_total', f, sid, path[1], path[3], path[4], value, draftExtra(path));
    if (path[1] === 'ied_schedule') return Bridge.call('set_ied_field', f, sid, path[2], path[3], value);
    if (path[1] === 'external_links') return Bridge.call('set_external_link_field', f, sid, path[2], path[3], value);
    if (path[0] === 'equipment' && path[2] === 'overrides') return Bridge.call('set_part_override', f, sid, path[1], path[3], value);
    if (path[0] === 'equipment' && path[2] === 'cable_manager') return Bridge.call('set_cable_manager', f, sid, path[1], value === true);  // written only when it differs from the default
    if (path[0] === 'equipment' && path[2] === 'sfp' && path[5]) return Bridge.call('set_sfp_count', f, sid, path[1], path[3], path[4], path[5], value);
    if (path[0] === 'equipment' && path[2] === 'sfp') return Bridge.call('set_sfp_choice', f, sid, path[1], path[3], path[4], value || null);
    if (path[0] === 'equipment' && path[2] === 'part_id' && value) {
      return Bridge.call('set_equipment_part', f, sid, path[1], value).then((r) => {
        if (r.cleared.length) cleared = `Changed to ${rowPart(sub().page(), { ...rowAt(path[1]), part_id: value })}. Its ${r.cleared.map((k) => ({ overrides: 'overrides', sfp: 'SFP choices', ordering_code: 'part number' })[k]).join(', ').replace(/, ([^,]*)$/, ' and $1')} ${r.cleared.length === 1 ? 'was' : 'were'} cleared, so the BOM prints the library's code.`;
        return r.page;
      });
    }
    if (path[0] === 'equipment' && path[2] === 'alarm_on_branch_mcb') {  // M58: the library's value is no choice
      const r = rowAt(path[1]);
      return Bridge.call('set_substation_field', f, sid, path, r && r.alarm && value === r.alarm.default ? null : value);
    }
    return Bridge.call('set_substation_field', f, sid, path, value);
  }
  const PF = App.draftForm({
    prefix: 'p-', screen: 'parts', file: 'substation.yaml', label: 'Save parts', spec, saved,
    check: (path, value) => (path[2] === 'sfp' && path[5] === 'total' ? Bridge.call('check_sfp_total', S.project.file, S.sub, path[1], path[3], path[4], value, draftExtra(path))
      : path[1] === 'ied_schedule' || path[1] === 'external_links' || path[2] === 'sfp' || path[2] === 'cable_manager' || path[2] === 'alarm_on_branch_mcb' ? Promise.resolve(null) : Bridge.call('check_substation_field', S.project.file, S.sub, path, value)),
    write,
    done: (page) => {
      if (page && page.parts) sub().set(page); else sub().reload();
      App.network.reload(); App.devicePreview.reload(); App.panelEditor.reload();
      if (cleared) { toast(cleared, 'info'); cleared = ''; }
      reshaped = false;
    }
  });
  /* fresh: a new substation's rows before the first save; focus: the id of the focused row (plan N10), a state of the
     page that a save, a discard or a reload leaves as it is */
  const UI = { tuning: null, editing: '', addOpen: false, fresh: null, focus: null, bomText: new Set(), iedMode: null, acc: '' };  // acc: the accessory picked to add (plan N19)
  let busy = false, reshaped = false;  // a structural write in flight; rows moved, added or removed since the last save
  sub().resets.push(() => { PF.reset(); reshaped = false; Object.assign(UI, { tuning: null, editing: '', addOpen: false, fresh: null, focus: null, bomText: new Set(), iedMode: null, acc: '' }); });
  const shown = (key) => { const v = PF.shown(key); return v == null ? '' : String(v); };
  const mark = (key, html) => PF.mark(key, html);
  const err = (key) => (PF.errors[key] ? `<span class="err small" id="p-${key}-err">${icon('error')}<span>${PF.err(key)}</span></span>` : '');
  /* A change that reloads the page from an immediate write (move, remove, accessories). */
  const reloaded = (page) => { if (page && page.parts) sub().set(page); else sub().reload(); App.network.reload(); App.devicePreview.reload(); App.render(); };
  const fail = (e) => toast(e.message, 'error');

  /* ---------- the details strip: the library values, each overridable for this design ---------- */
  const FMT = {
    height_u: (v) => (+v ? `${v} U` : 'DIN rail'), unit_power_w: (v) => `${v} W`, supply_type: (v) => ({ VDC: 'DC', VAC: 'AC' })[v] || v || '—',
    voltage_v: (v) => (v === '' ? '—' : `${v} V`), power_supplies: (v) => `${v}`, inrush_a: (v) => (v === '' ? '—' : `${v} A`),
    load_type: (v) => ({ CONTINUOUS: 'Continuous', INTERMITTENT: 'Intermittent' })[v] || '—'
  };
  /* ADR 0037: a figure the library assumes; the title says what it rests on. */
  const ASSUMED = { unit_power_w: 'Assumed power', inrush_a: 'Assumed inrush' };
  const assumedChips = (r) => (r.assumed || []).map((a) => `<span title="${esc(`The library assumes this: ${a.ref}. Override it here or confirm it in the library.`)}">${App.badge('warn', ASSUMED[a.field], 'warn')}</span>`).join('');
  /* Plan M53: a part outside the design basis's vendor list builds, with this chip. */
  const offList = () => { const n = sub().page().parts.vendor_list; return `<span title="${esc(`${n} does not list this part. It still builds; Checks warns.`)}">${App.badge('warn', 'Not on the vendor list', 'warn')}</span>`; };
  const libValue = (r, f) => (r.library[f] == null ? '' : String(r.library[f]));
  function strip(r) {
    if (!r.part_id) return `<div class="prow-strip"><span class="muted small">${r.sized ? 'Pick the switch to change its data.' : 'Pick a part to see its data.'}</span></div>`;
    if (!r.library) return '<div class="prow-strip"></div>';
    if (!r.library.supply_type && !r.library.height_u) return '<div class="prow-strip"><span class="muted small">Passive part: no rack space, no power.</span></div>';
    const fields = r.library.supply_type ? VALUES : VALUES.filter(([f]) => f === 'height_u');  // an unpowered part has only a height
    let overridden = 0;
    const vals = fields.map(([f, label, kind]) => {
      const key = `o.${r.index}.${f}`, id = `p-${key}`, v = shown(key), lib = libValue(r, f), ov = v !== lib, changed = key in PF.draft;
      if (ov) overridden += 1;
      if (UI.editing === key) {
        const ctl = f === 'supply_type' ? select(id, [['VDC', 'DC'], ['VAC', 'AC']], v, { cls: 'dv-input' })
          : f === 'load_type' ? select(id, [['CONTINUOUS', 'Continuous'], ['INTERMITTENT', 'Intermittent']], v, { cls: 'dv-input' })
          : input(id, v, { mono: true, num: true }).replace('class="input', 'class="dv-input input');
        return App.derived(key, { editing: true, id, label, control: ctl.replace('<input ', `<input data-dv="${key}" `).replace('<select ', `<select data-dv="${key}" `) });
      }
      return App.derived(key, { label, shown: FMT[f](v), auto: FMT[f](lib), autoLabel: 'Library', overridden: ov, changed, bad: !!PF.errors[key], edit: 'pp-edit', reset: 'pp-reset',
        resetLabel: `Reset ${label.toLowerCase()} to the library's ${esc(FMT[f](lib))}`, resetTitle: 'Reset to the library value', ...(PF.errors[key] ? { shown: v } : {}) });
    }).join('');
    const errs = fields.map(([f]) => err(`o.${r.index}.${f}`)).join('');
    return `<div class="prow-strip">${vals}${assumedChips(r)}${r.on_list === false ? offList() : ''}${overridden ? `<button class="btn btn--ghost btn--sm" data-action="pp-reset-all" data-i="${r.index}">Reset all</button>` : ''}${proposeButton(r)}</div>${errs ? `<div class="prow-err">${errs}</div>` : ''}`;
  }

  /* ---------- one device row ---------- */
  /* M83, Q82: a part is named by its make and model, never by its library id; an alternative also says
     which part it replaces. The id is only the value written to the file. */
  const TIER = { low: 'Low', mid: 'Mid', high: 'High' };
  const nameOf = (o) => [o.make, o.model].filter(Boolean).join(' ') || o.part_id;
  const altLine = (o) => (o.tier && o.replaces ? `${TIER[o.tier]}-tier alternative to ${nameOf(o.replaces)}` : '');
  const partText = (o) => [nameOf(o), altLine(o)].filter(Boolean).join(' · ');
  const rowPart = (p, r) => { const o = (p.parts.options[r.category] || []).find((x) => x.part_id === r.part_id); return o ? nameOf(o) : r.part_id; };
  /* Every part field on Parts is the one part picker (plan N19, Q153 (4) (a)): the row's own choices (the API's rule),
     then the parts it does not offer, each with the API's reason. */
  const emptyLine = (p, category, label) => `<div class="prow-empty muted small">The library has no ${esc(label)} parts yet.</div>`;
  const SIZING = { text: 'The sizing picks the switch', help: 'The engine picks the L1 switch from the IED count.' };
  const missingLine = (p, id) => `<span class="err small" id="${id}-missing">${icon('error')}<span>Not in ${esc(p.project.library.name)} ${esc(p.project.library.version)}. Pick another part.</span></span>`;
  /* a field opened in a closed row opens that row, by pointer or by key (plan N10) */
  const openRow = (i) => () => { const r = rowAt(i); if (r && UI.focus !== r.id) setFocus(r.id, document.getElementById(`prow-${i}`)); };
  function partSelect(p, r) {
    const key = `e.${r.index}.part_id`, id = `p-${key}`, v = shown(key), opts = p.parts.options[r.category] || [];
    if (!opts.length && !r.part_id) return emptyLine(p, r.category, r.label);
    const missing = !!(r.part_id && !r.known && v === r.part_id), picked = opts.find((o) => o.part_id === v);
    const field = App.partField(id, { label: `Part for ${r.label}`, value: v, text: picked ? partText(picked) : v, none: r.sized && r.role === 'l1_switch' ? SIZING : null, missing,
      list: () => rowList(opts, r.choices, r.picker, shown(key), libName()), onOpen: openRow(r.index),
      attrs: `data-dirty="1"${missing ? ` aria-invalid="true" aria-describedby="${id}-missing"` : ''}` });
    return `<div class="prow-partwrap">${mark(key, field)}${missing ? missingLine(p, id) : ''}${err(key)}</div>`;
  }
  /* M46: a link the library has no SFP for stops the build; say so on the row first. */
  const noSfp = (speed, media) => `<span class="err small">${icon('warn')}<span>No ${esc(speed)} ${esc(media)} SFP in the library: pick another speed or media, or add the SFP to the library.</span></span>`;
  /* M86: an SFP part is named by its make and model like every other part (Q82); the automatic choice
     names the part the engine takes without one. */
  const sfpOpt = (id) => (sub().page().parts.options.sfp || []).find((o) => o.part_id === id) || { part_id: id };
  const autoText = (f) => (f.auto ? `Automatic: ${nameOf(sfpOpt(f.auto))}` : 'Automatic');
  /* M86, Q76 (a): an L1 row left to the sizing shows the SFPs of the switch the sizing picked, read-only;
     pinning that switch to the row makes them the editable rows below, with the same numbers. */
  /* M87: when one entry's BOM rows differ by cabinet, each cabinet's row with what it prints, read-only */
  const cabinetRows = (r, f) => (f.agree ? '' : f.rows.map((x) => `<div class="prow-strip prow-sfp" role="group" aria-label="${esc(`${f.speed} ${f.media} SFPs in ${x.cabinet}, ${r.label}`)}">
      <span class="dv"><span class="dv-label">${esc(x.cabinet)}</span><span class="dv-val">${x.quantity}</span></span><span class="dv-rule">${esc(x.rule)} = ${x.quantity}</span></div>`).join(''));
  function sizedSfpRows(r) {
    if (!r.sfp.length) return '';
    const help = `pp-pinhelp-${r.index}`;
    const rows = r.sfp.map((f) => `<div class="prow-sub"><span class="prow-sub-what">${esc(f.speed)} · ${esc(f.media)} SFP</span><span class="small">${esc(autoText(f))}</span></div>
      ${f.agree ? `<div class="prow-strip prow-sfp" role="group" aria-label="${esc(`${f.speed} ${f.media} SFPs, ${r.label}`)}">
        <span class="dv" title="${esc(f.links_from)}"><span class="dv-label">Links</span><span class="dv-val">${f.used}</span></span>
        <span class="dv"><span class="dv-label">Spare</span><span class="dv-val">${f.spare.override == null ? f.spare.value : f.spare.override}</span></span>
        <span class="dv" title="${esc(f.rule)}"><span class="dv-label">Each BOM row</span><span class="dv-val">${f.total}</span></span>
        <span class="dv-rule">${esc(f.rule)}. Automatic spare ${esc(f.spare.rule)}.</span>
      </div>` : cabinetRows(r, f)}${f.candidates.length ? '' : `<div class="prow-err">${noSfp(f.speed, f.media)}</div>`}`).join('');
    /* M87: on hand-written panels the BOM takes the files' port plans: the same read-only rows, no pin */
    if (r.sfp_hand) return `${rows}<div class="prow-sub prow-sub--foot"><span class="muted small">${esc(r.sfp_hand)}</span></div>`;
    return `${rows}<div class="prow-sub prow-sub--foot"><button class="btn btn--secondary btn--sm" data-action="pp-pin" data-i="${r.index}" aria-describedby="${help}">Pin this switch to change its SFPs</button>
      <span class="muted small" id="${help}">The sizing picked ${esc(nameOf(r.pin))}. Pinning writes it to this row: the row then keeps this switch when the IED count changes.</span></div>`;
  }
  function sfpRows(r) {
    if (r.sfp_reason) return `<div class="prow-err"><span class="err small">${icon('warn')}<span>${esc(r.sfp_reason)}</span></span></div>`;
    if (r.sfp_hand) return sizedSfpRows(r);  /* M87: read-only, from the hand-written panel files */
    if (r.pin) return sizedSfpRows(r);
    return r.sfp.map((f) => {
      const key = `f.${r.index}.${f.speed}.${f.media}`, v = shown(key);
      /* plan N19: the SFP's part field, its rule "SFPs for 1G multi-mode", first "Automatic: <the engine's pick>" */
      const field = App.partField(`p-${key}`, { label: `SFP for ${f.speed} ${f.media}, ${r.label}`, value: v, text: v ? partText(sfpOpt(v)) : '', none: { text: autoText(f), help: 'The engine takes this SFP when none is picked.' },
        list: () => rowList(f.candidates.map(sfpOpt), f.candidates.map(sfpOpt), f.picker, shown(key), libName()), attrs: 'data-dirty="1"' });
      return `<div class="prow-sub"><span class="prow-sub-what">${esc(f.speed)} · ${esc(f.media)} SFP</span>
        ${mark(key, field)}</div>${sfpCounts(r, f, key)}${f.candidates.length ? '' : `<div class="prow-err">${noSfp(f.speed, f.media)}</div>`}`;
    }).join('');
  }
  /* M49: the SFPs on each BOM row of the switch: links (the sizing's), the total and the extra (derived values).
     M87, Q77 (a): the total is typed; it is stored as the spare it implies, so the spare has no editor of its own. */
  function sfpCounts(r, f, base) {
    const what = `${f.speed} ${f.media} SFPs, ${r.label}`, tk = `${base}.total`, xk = `${base}.extra`;
    const dv = (key, label, auto, o = {}) => {
      const v = shown(key), id = `p-${key}`;
      /* M86: the editor opens on the automatic value, as the switch-count editor does */
      if (UI.editing === key) return App.derived(key, { editing: true, id, label, control: input(id, v === '' ? String(auto) : v, { mono: true, num: true, invalid: !!PF.errors[key] }).replace('class="input', 'class="dv-input input').replace('<input ', `<input data-dv="${key}" aria-label="${label}, ${esc(what)}" `) });
      return App.derived(key, { label, shown: v === '' ? String(auto) : v, auto: String(auto), overridden: v !== '' && (o.always || v !== String(auto)), changed: key in PF.draft, bad: !!PF.errors[key], edit: 'pp-edit', reset: 'pp-reset', ...o.more });
    };
    /* a typed total is marked even when it equals the automatic one: it no longer follows the project's spare */
    const waiting = xk in PF.draft && !(tk in PF.draft), errs = [tk, xk].map(err).join('');
    /* M87: when the cabinets' rows differ, the total is typed for the row it is computed on, named by its cabinet */
    const label = f.agree ? 'Each BOM row' : `Row in ${esc(f.on)}`;
    const total = dv(tk, label, f.quantity.value, { always: true, more: waiting ? { shown: '…' } : {} });
    const leaves = `the spare is what your total leaves after the ${f.used} links${f.extra || xk in PF.draft ? ' and the extra' : ''}.`;
    const why = waiting ? 'Save to update the total.'
      : tk in PF.draft ? (PF.draft[tk] === '' ? 'Save to go back to the automatic total.' : `${f.agree ? 'Each BOM row' : `The row in ${esc(f.on)}`} carries the total you type; ${leaves}`)
        : !f.agree ? `The rows differ by cabinet: you set the total of the row in ${esc(f.on)}, which has the most links, and the spare it implies is added to every cabinet's row.`
          : f.quantity.override != null ? `${esc(f.rule)}: ${leaves}`
            : `${esc(f.quantity.rule)}.`;
    return `<div class="prow-strip prow-sfp" role="group" aria-label="${esc(what)}">
      <span class="dv" title="${esc(f.links_from)}"><span class="dv-label">Links</span><span class="dv-val">${f.used}</span></span>
      ${total}${dv(xk, 'Extra', 0)}
      <span class="dv-rule">${why} Extra SFPs add to the BOM, not to the port budget.</span>
    </div>${errs ? `<div class="prow-err">${errs}</div>` : ''}${cabinetRows(r, f)}`;
  }
  function linkRow(r) {  // M31: how the device reaches the L2 switch, and an RTAC's COM ports
    if (!r.link || !r.part_id) return '';
    const k = (f) => `l.${r.index}.${f}`, com = `c.${r.index}`, id = (key) => `p-${key}`;
    const ports = input(id(k('l2_ports')), shown(k('l2_ports')), { num: true, mono: true, invalid: !!PF.errors[k('l2_ports')] }).replace('<input ', `<input aria-label="Ports linked to the L2 switch, ${esc(r.label)}" `);
    const speed = select(id(k('l2_speed')), ['10M', '100M', '1G', '10G'], String(shown(k('l2_speed')))).replace('<select ', `<select aria-label="Link speed, ${esc(r.label)}" `);
    const media = select(id(k('l2_media')), ['MM', 'SM', 'RJ45'], String(shown(k('l2_media')))).replace('<select ', `<select aria-label="Link media, ${esc(r.label)}" `);
    const serial = r.serial_ports == null ? '' : `<span class="prow-link-com"><label class="prow-sub-what" for="${id(com)}">COM ports used</label>${mark(com, input(id(com), shown(com), { num: true, mono: true, invalid: !!PF.errors[com] }))}</span>`;
    const errs = [...Object.keys(LINK).map(k), com].map(err).join('') + (r.link.no_sfp ? noSfp(r.link.l2_speed, r.link.l2_media) : '');
    return `<div class="prow-sub prow-link">${mark(k('l2_ports'), ports)}<span class="muted" aria-hidden="true">×</span>${mark(k('l2_speed'), speed)}${mark(k('l2_media'), media)}${serial}</div>${errs ? `<div class="prow-err">${errs}</div>` : ''}`;
  }
  /* polish-v07 N11.34: an accessory by the make and model the API names it with; the id is only the value */
  const accName = (a, id) => (a.names[id] ? nameOf(a.names[id]) : id);
  /* plan N19: the accessory to add is a part field; it holds the first accessory until another is picked */
  const accPart = (a) => (a.parts.includes(UI.acc) ? UI.acc : a.parts[0]);
  const accOpt = (a, id) => a.names[id] || { part_id: id };
  const accField = (a) => App.partField('pp-acc-part', { label: 'Accessory to add', value: accPart(a), text: partText(accOpt(a, accPart(a))),
    list: () => rowList(a.parts.map((x) => accOpt(a, x)), a.parts.map((x) => accOpt(a, x)), a.picker, accPart(a), libName()), onPick: (id) => { UI.acc = id; } });
  function accessories(p, r) {
    const a = r.accessories; if (!a) return '';
    const own = a.library.length ? `<div class="prow-sub prow-sub--foot"><span class="muted small">Comes with ${esc(rowPart(p, r))}: ${a.library.map((x) => `${esc(accName(a, x.part_id))} × ${x.qty}`).join(', ')}. They go to loose material.</span></div>` : '';
    const added = a.added.map((x) => `<div class="prow-sub"><span class="prow-sub-what">Accessory ${esc(accName(a, x.part_id))}</span><span></span>
        <div class="prow-qty"><input class="input input--num input--mono" id="pp-accq-${x.index}" data-acc="${x.index}" value="${esc(x.item.qty)}" aria-label="Quantity of ${esc(accName(a, x.part_id))}"></div>
        <button class="btn btn--ghost btn--icon btn--sm btn--del" data-action="pp-acc-remove" data-index="${x.index}" aria-label="Remove ${esc(accName(a, x.part_id))}">${icon('trash')}</button></div>`).join('');
    const foot = !a.parts.length ? '' : a.host_panel == null
      ? `<div class="prow-sub prow-sub--foot"><span class="muted small">To add accessories, set the loose material's host panel first.</span><a class="btn btn--ghost btn--sm" href="#/loose">Open Loose material</a></div>`
      : `<div class="prow-sub prow-sub--foot">${accField(a)}<button class="btn btn--ghost btn--sm" data-action="pp-acc-add">${icon('plus')}Add accessory</button><span class="muted small">Accessories go to loose material.</span></div>`;
    return own + added + foot;
  }
  /* M59: purpose, tag, type code, first number and HWIO points the layout copies onto the row; the
     placeholders are what the engine generates. The duplicate-tag check shows on the row. */
  function bomText(r) {
    if (!r.part_id || !r.bom_text) return '';  /* M90: none of it reaches an annunciator's loose item */
    const k = (f) => `e.${r.index}.${f}`, open = UI.bomText.has(r.id) || BOM_TEXT.some(([f]) => PF.errors[k(f)]);
    const set = BOM_TEXT.filter(([f]) => shown(k(f)) !== '');
    const summary = set.length ? set.map(([f, label]) => `${label} ${shown(k(f))}`).join(' · ') : r.tags[0] || 'As generated';
    const dup = r.duplicate ? `<div class="prow-err"><span class="err small">${icon('error')}<span>${esc(r.duplicate)}</span></span></div>` : '';
    const body = open ? `<div class="form form--3 prow-bomtext" id="pp-bt-${r.index}">${BOM_TEXT.map(([f, label, ph]) => mark(k(f), field(label, input(`p-${k(f)}`, shown(k(f)), { mono: f !== 'purpose' && f !== 'note', num: EQ[f] === 'int', placeholder: ph(r), invalid: !!PF.errors[k(f)] }), '', PF.err(k(f))))).join('')}</div>` : '';
    return `<div class="prow-sub prow-sub--foot"><button class="link-btn small" data-action="pp-bomtext" data-i="${r.index}" aria-expanded="${open}" aria-controls="pp-bt-${r.index}">${icon(open ? 'chevd' : 'chevr')}BOM text</button><span class="muted small prow-bt-sum">${esc(summary)}</span></div>${body}${dup}`;
  }
  /* M74: steer a common row's units to a panel without pinning them; the layout says when they do not fit.
     M76: the row's rack priority, the category's when Automatic (spec "Where in the panel"). */
  const PRIORITIES = [['1', '1 Top, with the time server'], ['2', '2 With the network devices'], ['3', '3 With the servers and workstations'], ['4', '4 With the rest']];
  function placeRow(p, r) {
    if (!r.part_id || !r.placement) return '';  /* M90: an annunciator is loose material, never racked */
    const pk = `e.${r.index}.priority`, auto = PRIORITIES[r.placement.default_priority - 1][1].replace(/^\d /, '');
    const prio = `<span class="prow-sub-what">Rack priority</span>${mark(pk, select(`p-${pk}`, [['', `Automatic: ${auto.toLowerCase()}`], ...PRIORITIES], shown(pk)).replace('<select ', `<select aria-label="Rack priority of ${esc(r.label)}" `))}`;
    const line = `<div class="prow-sub prow-link prow-place">${prio}</div>${err(pk)}`;
    if (r.sized || !r.placement.steerable) return line;
    const key = `e.${r.index}.panel_hint`, v = shown(key), n = Math.max(App.panelCount() || p.panels || 0, +v || 0);
    const opts = [['', 'Automatic: most free space'], ...Array.from({ length: n }, (_, i) => [String(i + 1), `Panel ${i + 1}`])];
    return `<div class="prow-sub prow-link prow-place"><span class="prow-sub-what">Panel</span>${mark(key, select(`p-${key}`, opts, v).replace('<select ', `<select aria-label="Panel for ${esc(r.label)}" aria-describedby="pp-pin-${r.index}" `))}<span class="muted small" id="pp-pin-${r.index}">Not a pin: if it does not fit there, it goes where there is room.</span></div>${err(key)}${line}`;
  }
  /* ---------- a row at rest and its details (plan N10; components.md "Part row") ----------
     At rest a row is its summary (role, facts, marks, row menu) and its three fields; only the focused row also
     shows its details. Words come from the saved row and the draft; the UI decides nothing about a rule. */
  const isOpen = (r) => UI.focus === r.id;
  /* The keys of row i's draft (or of its refused values): equipment fields, overrides, SFPs, COM ports, the L2 link */
  const rowKeys = (i, bag = PF.draft) => Object.keys(bag).filter((k) => k.split('.')[1] === String(i) && 'eofcl'.includes(k[0]));
  const KEY_LABEL = { part_id: 'Part', ordering_code: 'Part number', qty: 'Quantity', panel_hint: 'Panel', priority: 'Rack priority' };
  function keyLabel(key) {
    const [kind, , b, c] = key.split('.');
    if (kind === 'o') return VALUES.find((v) => v[0] === b)[1];
    if (kind === 'l') return 'Link to the L2 switch';
    if (kind === 'c') return 'COM ports used';
    if (kind === 'f') return `${b} ${c} SFPs`;
    return KEY_LABEL[b] || (BOM_TEXT.find((x) => x[0] === b) || [, 'A value'])[1];
  }
  /* The summary's facts: height, power, supply, A and B, a cable manager that differs from the part's default */
  function facts(p, r) {
    const i = r.index, at = (f) => shown(`o.${i}.${f}`), part = shown(`e.${i}.part_id`);
    if (!part) return [r.sized ? 'Sized from the IED count' : 'No part yet'];
    if (part !== r.part_id) {  // a drafted part: its figures come with the save
      const o = (p.parts.options[r.category] || []).find((x) => x.part_id === part);
      return [o ? nameOf(o) : part, ...(o && o.supply ? [o.supply] : [])];
    }
    if (!r.library) return [];
    const out = [FMT.height_u(at('height_u'))], cm = shown(`e.${i}.cable_manager`);
    if (r.library.supply_type) out.push(FMT.unit_power_w(at('unit_power_w')), at('voltage_v') ? `${at('voltage_v')} V ${FMT.supply_type(at('supply_type'))}` : FMT.supply_type(at('supply_type')));
    if (r.ab ? shown(`e.${i}.redundant`) === 'true' : r.redundant) out.push('A and B');
    if (r.cable_manager && cm !== String(r.cable_manager.default)) out.push(cm === 'true' ? 'With cable manager' : 'No cable manager');
    return out;
  }
  /* value overrides and SFP choices together: a count, never a list */
  const nOverrides = (r) => {
    const i = r.index, own = r.library && shown(`e.${i}.part_id`) === r.part_id;
    return (own ? VALUES.filter(([f]) => shown(`o.${i}.${f}`) !== libValue(r, f)).length : 0) + r.sfp.filter((f) => shown(`f.${i}.${f.speed}.${f.media}`) !== '').length;
  };
  /* What needs a person is on the row at rest: errors first, then warnings ([kind, text, icon]) */
  function marks(p, r) {
    const i = r.index, out = [];
    if (r.part_id && !r.known && shown(`e.${i}.part_id`) === r.part_id) out.push(['bad', `Not in ${p.project.library.name} ${p.project.library.version}`, 'error']);
    rowKeys(i, PF.errors).forEach((k) => out.push(['bad', `${keyLabel(k)}: ${/^Enter a (whole )?number/.test(PF.errors[k]) ? 'enter a number' : 'needs fixing'}`, 'error']));
    const noSfps = [...(r.link && r.link.no_sfp ? [[r.link.l2_speed, r.link.l2_media]] : []), ...r.sfp.filter((f) => !f.candidates.length).map((f) => [f.speed, f.media])];
    noSfps.forEach(([s, m]) => out.push(['bad', `No ${s} ${m} SFP in the library`, 'error']));
    if (r.duplicate) out.push(['bad', 'Duplicate tag', 'error']);
    /* Q178 (3) (a): the saved part off the station's supply, as the engine's check says; the sentence is the title */
    const sn = r.supply_note;
    if (sn && shown(`e.${i}.part_id`) === r.part_id) out.push([sn.kind, sn.text, sn.kind === 'bad' ? 'error' : 'warn', sn.title]);
    (r.assumed || []).forEach((a) => out.push(['warn', ASSUMED[a.field], 'warn']));
    if (r.on_list === false) out.push(['warn', 'Not on the vendor list', 'warn']);
    return out;
  }
  function partRow(p, r, last) {
    const changed = rowKeys(r.index).length;
    const opts = p.parts.options[r.category] || [], empty = !opts.length && !r.part_id;
    const fixed = r.sized, open = isOpen(r), ms = marks(p, r), fx = facts(p, r), ov = nOverrides(r);
    const pn = `e.${r.index}.ordering_code`, qty = `e.${r.index}.qty`;
    const factLine = fx.map(esc).join(' · ') + (ov ? `${fx.length ? ' · ' : ''}<i class="ov-dot" aria-hidden="true"></i>${plural(ov, 'override')}` : '');
    const name = `${r.label}: ${[...fx, ...(ov ? [plural(ov, 'override')] : [])].join(', ')}`;
    const markLine = ms.slice(0, 2).map(([k, t, ic, title]) => (title ? `<span title="${esc(title)}">${App.badge(k, t, ic)}</span>` : App.badge(k, t, ic))).join('') + (ms.length > 2 ? `<span class="muted small">+${ms.length - 2} more</span>` : '')
      + (changed ? `<span class="prow-unsaved small">${changed} unsaved</span>` : '');
    return `<div class="prow${open ? ' is-open' : ''}${ms.some((m) => m[0] === 'bad') ? ' is-bad' : ''}" id="prow-${r.index}" data-row="${r.index}" role="group" aria-label="${esc(r.label)}${r.part_id ? ', ' + esc(rowPart(p, r)) : ', no part yet'}">
      <div class="prow-top">
        <button type="button" class="prow-sum" id="pp-sum-${r.index}" data-action="pp-toggle" data-i="${r.index}" aria-expanded="${open}" aria-controls="prow-d-${r.index}" aria-describedby="prow-m-${r.index}" aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown" aria-label="${esc(name)}">${icon(open ? 'chevd' : 'chevr')}<span class="prow-role">${changed ? '<span class="chg-dot" aria-hidden="true"></span><span class="sr-only">changed, </span>' : ''}${esc(r.label)}</span><span class="prow-facts">${factLine}</span></button>
        <span class="prow-marks" id="prow-m-${r.index}">${markLine}</span>
        ${App.rowMenu(`pp-more-${r.index}`, `More for ${r.label}`, [
          { text: 'Move up', action: 'pp-move', data: { i: r.index, d: -1 }, disabled: r.index === 0 },
          { text: 'Move down', action: 'pp-move', data: { i: r.index, d: 1 }, disabled: last },
          ...(fixed ? [] : ['-', { text: 'Remove', icon: 'trash', danger: true, action: 'pp-remove', data: { i: r.index } }])
        ])}
      </div>
      <div class="prow-fields">
        ${partSelect(p, r)}
        ${empty ? '' : `<div class="prow-pn">${mark(pn, `<input class="input input--mono" id="p-${pn}" value="${esc(shown(pn))}" placeholder="${r.part_id ? 'Prints the library code' : 'Part number'}" aria-label="Part number on the BOM for ${esc(r.label)}" data-dirty="1" ${!r.part_id ? 'disabled' : ''}>`)}${err(pn)}</div>
        <div class="prow-qty">${r.sized ? '<span class="muted small" title="The sizing sets the quantity">Sized</span>' : `${input('p-' + qty, shown(qty), { num: true, mono: true, invalid: !!PF.errors[qty] }).replace('<input ', `<input aria-label="Quantity of ${esc(r.label)}" `)}`}</div>`}
      </div>
      ${open ? details(p, r, empty) : ''}
    </div>`;
  }
  /* The focused row's details: groups in the order of components.md, each only when it applies */
  const group = (label, body) => (body ? `<div class="pd-group" role="group" aria-label="${esc(label)}"><div class="pd-label" aria-hidden="true">${esc(label)}</div><div class="pd-body">${body}</div></div>` : '');
  function options(r, empty) {
    const ab = `e.${r.index}.redundant`, cm = `e.${r.index}.cable_manager`, al = `e.${r.index}.alarm_on_branch_mcb`;
    const body = `${empty || !r.ab ? '' : `<label class="check prow-ab"><input type="checkbox" id="p-${ab}" ${shown(ab) === 'true' ? 'checked' : ''} data-dirty="1"> A and B</label>`}${r.cable_manager ? `<label class="switch prow-cm" title="${r.cable_manager.zero_u ? 'This part is 0 U, so the BOM has no cable manager for it.' : r.cable_manager.default ? 'On by default for this part' : 'Off by default for this part'}"><input type="checkbox" id="p-${cm}" ${shown(cm) === 'true' ? 'checked' : ''} data-dirty="1">Cable manager</label>${r.cable_manager.zero_u ? '<span class="muted small">0 U: none in the BOM</span>' : ''}` : ''}${r.alarm ? `<label class="switch prow-cm" title="The library says ${r.alarm.default ? 'on' : 'off'}. An alarm adds an auxiliary contact on the device's branch MCBs; on an AC branch it is also one HWIO point."><input type="checkbox" id="p-${al}" ${shown(al) === 'true' ? 'checked' : ''} data-dirty="1">Alarm on branch MCB trip</label>` : ''}`;
    return body ? `<div class="pd-options">${body}</div>` : '';
  }
  const details = (p, r, empty) => `<div class="prow-details" id="prow-d-${r.index}" role="group" aria-label="Details of ${esc(r.label)}">${group('Data', empty ? '' : strip(r))}${group('Options', options(r, empty))}${group('Placement', placeRow(p, r))}${group('Link to the L2 switch', linkRow(r))}${group('SFPs', sfpRows(r))}${group('BOM text', bomText(r))}${group('Accessories', accessories(p, r))}</div>`;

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
  /* A Parts list for a field: the row's choices first, the current part first of them, and a part picked from those
     not offered stays in the row's list (as with Search all parts before). `all` names every part of the category. */
  function rowList(all, choices, picker, value, library) {
    const byId = Object.fromEntries(all.map((o) => [o.part_id, o]));
    const picked = value && byId[value] && !choices.some((o) => o.part_id === value) ? [byId[value]] : [];
    const own = [...picked, ...choices], cur = own.filter((o) => o.part_id === value);
    const others = ((picker && picker.others) || []).filter((x) => x.part_id !== value && byId[x.part_id]).map((x) => ({ ...byId[x.part_id], reason: x.reason }));
    return { rule: (picker && picker.rule) || '', library, offered: [...cur, ...own.filter((o) => o.part_id !== value)], others, marks: (picker && picker.marks) || {} };
  }
  const libName = () => { const l = sub().page().project.library; return `${l.name} ${l.version}`; };

  /* ---------- a new substation: the default rows, saved together with the sized L1 switch ---------- */
  function freshRows(p) {
    if (!UI.fresh) UI.fresh = p.parts.default_rows.map((d) => ({ ...d, part_id: '', redundant: ['l1_switch', 'l2_switch'].includes(d.role) }));
    return UI.fresh;
  }
  const LEAVE_OUT = { text: 'No part', help: 'Leave this device out. Its row is not saved.' };  // as the select's empty choice was
  function freshRow(p, d, j) {
    const opts = p.parts.options[d.category] || [];
    const l1 = d.role === 'l1_switch';
    const picked = opts.find((o) => o.part_id === d.part_id);
    /* plan N19: the one picker here too; the pick goes to the set-up rows through the change handler below */
    const ctl = !opts.length ? emptyLine(p, d.category, d.label)
      : `<div class="prow-partwrap">${App.partField(`pn-part-${j}`, { label: `Part for ${d.label}`, value: d.part_id, text: picked ? partText(picked) : d.part_id, none: l1 ? SIZING : d.part_id ? LEAVE_OUT : null,
        list: () => rowList(opts, d.choices, d.picker, UI.fresh[j].part_id, libName()), attrs: `data-fresh="${j}"` })}</div>`;
    return `<div class="prow" role="group" aria-label="${esc(d.label)}"><div class="prow-top"><span class="prow-role">${esc(d.label)}</span><span class="sp"></span>
        ${opts.length && d.ab ? `<label class="check prow-ab"><input type="checkbox" data-fresh-ab="${j}" ${d.redundant ? 'checked' : ''}> A and B</label>` : ''}</div>
      <div class="prow-fields">${ctl}</div></div>`;
  }
  function setupCard(p, rows) {
    const hasIed = !!((+shown('n.ied_count') && !PF.errors['n.ied_count']) || p.parts.ieds.length), picked = rows.filter((d) => d.part_id).length;
    const step = (done, now, title, text, action = '') => `<li class="${done ? 'done' : now ? 'now' : ''}">${icon(done ? 'check' : 'info')}<div><b>${title}</b><div class="muted small">${text}</div></div>${action}</li>`;
    return `<div class="setup pp-setup"><h3>Set up ${esc(p.name)}</h3><p class="muted small pp-setup-lede">Pick a part for each device. The panels are laid out from the picks.</p>
      <ol>${step(hasIed, !hasIed, 'Enter the number of field IEDs', 'It sizes the L1 switches. It is never listed in the BOM.')}
      ${step(false, hasIed, 'Pick a part for each device', `${picked} of ${rows.length} picked. L1 can be left to the sizing; the L2 switch is needed.`)}
      ${basisStep(p, step)}
      ${step(false, false, 'Look at the panels', 'Check the layout, then run Checks and build.')}</ol></div>`;
  }
  /* editing.md "New substation: two steps", states.md 6.5 (plan N8): the design values the app filled in, until each
     is confirmed or changed on Settings › Design basis; none for a substation that never had one filled in. */
  function basisStep(p, step) {
    const n = p.design_basis.assumed.length, one = n === 1, how = p.design_basis.filled_in;
    if (!n) return how ? step(true, false, 'Confirm the design basis', 'Every value was confirmed. Checks compares the parts with them.') : '';
    const it = one ? 'it' : 'them';
    const text = `${n} ${one ? 'value is' : 'values are'} assumed.${how ? ` ${one ? 'It was' : 'They were'} ${esc(how)}.` : ''} Confirm ${it} or change ${it}.`;
    return step(false, false, 'Confirm the design basis', text, '<a class="btn btn--secondary btn--sm" href="#/settings/basis">Open Design basis</a>');
  }

  /* ---------- the network inputs ---------- */
  const numField = (key, label, unit, help) => {
    const id = `p-${key}`, html = input(id, shown(key), { num: true, mono: true, invalid: !!PF.errors[key] });
    return mark(key, field(esc(label), unit ? `<div class="input-affix">${html}<span class="affix">${esc(unit)}</span></div>` : html, help, PF.err(key)));
  };
  function tuning(p) {
    const ring = shown('n.topology') === 'ring', open = UI.tuning == null ? !p.equipment.length : UI.tuning;
    const sp = (k) => p.spares.find((x) => x.key === k);
    const summary = `${ring ? `Rings of up to ${shown('n.ring_max_switches')}` : 'Star'} · ${plural(+shown('n.l1_uplinks_per_switch'), 'uplink')} per L1 · ${shown('n.l1_interlink') === 'true' ? 'A–B interlink' : 'no interlink'} · ${shown('s.port_fraction')}% ports kept free · ${shown('s.rack_u_reserved')} U kept free${shown('y.max_panels') ? ` · at most ${plural(+shown('y.max_panels'), 'panel')}` : ''}`;
    const changedSpare = (k) => { const r = sp(k); if (!r || !r.changed) return 'Project default.'; const d = SPARES[k][2] === 'pct' ? pct(r.default) : r.default; return `Changed from ${d}${SPARES[k][1] && SPARES[k][1] !== '%' ? ' ' + SPARES[k][1] : SPARES[k][1]}.`; };
    return `<div class="disclosure"><button class="disclosure-head" data-action="pp-tuning" aria-expanded="${open}" aria-controls="ft-body">${icon(open ? 'chevd' : 'chevr')}<b>Network fine tuning</b><span class="muted small">${open ? 'Ring size, uplinks and spares' : esc(summary)}</span></button>
      ${open ? `<div id="ft-body" class="form form--3 disclosure-body">
        ${ring ? numField('n.ring_max_switches', 'Switches per ring', '', 'Most L1 switches in one ring.') : ''}
        ${numField('n.l1_uplinks_per_switch', 'L1 uplinks per switch', '')}
        ${mark('n.l1_interlink', field('A–B interlink', select('p-n.l1_interlink', [['true', 'Yes'], ['false', 'No']], shown('n.l1_interlink'))))}
        ${numField('n.l3_uplinks_per_l2', 'L3 uplinks per L2', '')}
        ${Object.entries(SPARES).map(([k, [label, unit]]) => numField(`s.${k}`, label, unit, changedSpare(k))).join('')}
        ${numField('y.max_panels', 'Most panels', '', 'Empty: as many as the devices need. A device that does not fit is listed on Panels.')}
      </div>` : ''}</div>`;
  }
  /* ---------- the IED schedule (M60, ADR 0034) ---------- */
  function iedMode(p, schedule) {
    const rows = p.parts.ieds.length;
    const why = rows ? `Remove the ${plural(rows, 'row')} of the schedule to size from a count again.` : '';
    return `<div class="row pp-spaced"><div class="segmented" role="radiogroup" aria-label="How the L1 switches are sized">
        <button role="radio" data-action="pp-ied-mode" data-m="count" aria-checked="${!schedule}" aria-pressed="${!schedule}" ${rows ? `disabled title="${esc(why)}"` : ''}>Quick count</button>
        <button role="radio" data-action="pp-ied-mode" data-m="schedule" aria-checked="${schedule}" aria-pressed="${schedule}">IED schedule</button></div>
      <span class="muted small">${schedule ? 'Each IED row sizes the L1 switches by port speed and media.' : 'One number: every IED port of an L1 switch counts.'}</span></div>`;
  }
  function iedTable(p) {
    const rows = p.parts.ieds;
    const cell = (i, f, opts) => { const key = `i.${i}.${f}`, id = `p-${key}`, v = shown(key);
      const ctl = f === 'attachment' ? select(id, ATTACH, v) : f === 'lands_on' ? select(id, LANDS, v)
        : input(id, v, { mono: f === 'qty' || f === 'ports', num: f === 'qty', invalid: !!PF.errors[key], ...(opts || {}) });
      return `<td>${mark(key, ctl.replace(/<(input|select) /, `<$1 aria-label="${esc(IED_LABEL[f])}, row ${i + 1}" `))}${err(key)}</td>`; };
    const body = rows.map((r, i) => `<tr>${cell(i, 'bay')}${cell(i, 'name')}${cell(i, 'qty')}${cell(i, 'ports', { placeholder: 'e.g. 1x100M MM' })}${cell(i, 'attachment')}${cell(i, 'lands_on')}${cell(i, 'notes')}
        <td><button class="btn btn--ghost btn--icon btn--sm btn--del" data-action="pp-ied-rm" data-i="${i}" aria-label="Remove ${esc(r.bay)} ${esc(r.name)}">${icon('trash')}</button></td></tr>`).join('');
    return `<div class="pp-block"><h4 id="h-ied">IED schedule</h4>
      <p class="muted small pp-lede">Ports are per side: write count x speed media, for example <span class="mono">2x100M MM + 1x1G RJ45</span>. A row landing on L2 adds to the L2 ports. Never listed in the BOM.</p>
      ${rows.length ? `<div class="table-wrap"><table class="table ied-table" aria-labelledby="h-ied"><thead><tr><th>Bay</th><th>IED</th><th class="num">Qty</th><th>Ports per side</th><th>Attached to</th><th>Lands on</th><th>Notes</th><th><span class="sr-only">Remove</span></th></tr></thead><tbody>${body}</tbody></table></div>`
        : '<div class="empty small"><b>No IED rows yet.</b> Add the IEDs by bay, or import the protection design\'s CSV.</div>'}
      <div class="row pp-spaced"><button class="btn btn--secondary btn--sm" data-action="pp-ied-add">${icon('plus')}Add a row</button>
        <button class="btn btn--secondary btn--sm" data-action="pp-ied-csv">Import CSV…</button></div></div>`;
  }
  /* ---------- external links (M61) ---------- */
  const XL_LABEL = { name: 'Name', count: 'Links', speed: 'Speed', media: 'Media', lands_on: 'Lands on', through_firewall: 'Through the firewall', redundant: 'Sides', cable_length_m: 'Cable length' };
  function linksTable(p) {
    const rows = p.parts.links;
    const cell = (i, f) => { const key = `x.${i}.${f}`, id = `p-${key}`, v = shown(key);
      const ctl = f === 'speed' ? select(id, ['10M', '100M', '1G', '10G'], v) : f === 'media' ? select(id, ['SM', 'MM', 'RJ45'], v)
        : f === 'lands_on' ? select(id, [['l2', 'L2'], ['ext', 'EXT']], v) : f === 'through_firewall' ? select(id, [['false', 'No'], ['true', 'Yes']], v)
        : f === 'redundant' ? select(id, [['true', 'Both'], ['false', 'A only']], v)
        : input(id, v, { mono: f !== 'name', num: f === 'count' || f === 'cable_length_m', invalid: !!PF.errors[key], placeholder: f === 'cable_length_m' ? 'Length in m' : '' });
      return `<td>${mark(key, ctl.replace(/<(input|select) /, `<$1 aria-label="${esc(XL_LABEL[f])}, link ${i + 1}" `))}${err(key)}</td>`; };
    const body = rows.map((r, i) => `<tr>${Object.keys(XL).map((f) => cell(i, f)).join('')}
        <td><button class="btn btn--ghost btn--icon btn--sm btn--del" data-action="pp-xl-rm" data-i="${i}" aria-label="Remove ${esc(r.name)}">${icon('trash')}</button></td></tr>`).join('');
    return `<div class="pp-block"><h4 id="h-xl">External links</h4>
      <p class="muted small pp-lede">Links that leave the substation, to the control centre, a PCC or a third party. Each takes a port and an SFP of its speed and media on the L2 or external switch, on each side it is on.</p>
      ${rows.length ? `<div class="table-wrap"><table class="table ied-table xl-table" aria-labelledby="h-xl"><thead><tr><th>Name</th><th class="num">Links</th><th>Speed</th><th>Media</th><th>Lands on</th><th>Firewall</th><th>Sides</th><th class="num">Cable m</th><th><span class="sr-only">Remove</span></th></tr></thead><tbody>${body}</tbody></table></div>`
        : '<p class="muted small">No external links. Devices in the cabinets keep their own link to the L2 switch on their row.</p>'}
      <div class="row pp-spaced"><button class="btn btn--secondary btn--sm" data-action="pp-xl-add">${icon('plus')}Add a link</button></div></div>`;
  }
  const IED_LABEL = { bay: 'Bay', name: 'IED', qty: 'Quantity', ports: 'Ports per side', attachment: 'Attached to', lands_on: 'Lands on', notes: 'Notes' };
  function brands(p) {
    if (!Object.keys(p.brands).length) return '';
    const name = (kind, id) => ((p.brands[kind] || []).find((b) => b.id === id) || { name: id }).name;
    return `<section aria-labelledby="h-br"><h3 id="h-br">Catalogue brands</h3>
      <p class="muted small pp-lede">The engine sizes each MCB and terminal strip and takes the ordering codes from these brands. The other catalogues are on Settings.</p>
      <div class="form form--3">${BRANDS.map(([kind, label]) => {
        const own = p.project_choice[kind], lib = (p.brands[kind] || [])[0] || {};
        const same = !own && kind === 'mcb_dc' ? 'Same as AC branches' : `Same as the project (${own ? name(kind, own) : lib.product || 'Library default'})`;
        return mark(`b.${kind}`, field(esc(label), select(`p-b.${kind}`, [['', same], ...(p.brands[kind] || []).map((b) => [b.id, b.name])], shown(`b.${kind}`)), '', PF.err(`b.${kind}`)));
      }).join('')}</div></section>`;
  }

  /* ---------- the page ---------- */
  /* "Go to the row" (#/parts/<row id>), a fix from Checks and the failure block's Go land on a control of a row:
     that row is the focused one, so the control is drawn (plan N10). */
  let landed = null;  // the fix whose row was opened: once, so the row can still be closed while the fix waits
  function landing(p) {
    const to = App.fixTarget ? App.fixTarget() : null, m = to !== landed && to && /^\[id="p-[eofcl]\.(\d+)[."]/.exec(to);
    landed = to;
    let r = m ? p.parts.rows[+m[1]] : null;
    if (goRow && !goRow.until) {  // the row of #/parts/<row id>, once the page has it; an id it lacks is dropped
      r = p.parts.rows.find((x) => x.id === goRow.id);
      if (r) goRow.until = Date.now() + 3000; else goRow = null;
    }
    if (r) UI.focus = r.id;
  }
  SCREENS.parts = () => {
    wantRow();
    if (!sub().real()) return `<div class="page">${pageHead('Parts')}<div class="empty"><b>Open a substation first.</b></div></div>`;
    const p = sub().page(); if (!p) return sub().waiting('Parts');
    if (!p.parts) { if (p.network) sub().reload(); return `<div class="page">${pageHead('Parts', 'Pick a library part for each device.')}${sub().problems(p)}</div>`; }
    const fresh = !p.equipment.length, rows = fresh ? freshRows(p) : p.parts.rows, topo = shown('n.topology');
    if (!fresh) landing(p);
    const schedule = !fresh && (UI.iedMode || (p.parts.ieds.length ? 'schedule' : 'count')) === 'schedule';
    const unset = !schedule && !shown('n.ied_count');
    const gen = fresh ? '' : PF.dirty() ? `<button class="btn btn--secondary" disabled title="Save your changes first." aria-describedby="pp-gen-why">${icon('elevation')}Show panel layout</button><span id="pp-gen-why" class="sr-only">Save your changes first.</span>` : `<a class="btn btn--secondary" href="#/device-preview">${icon('elevation')}Show panel layout</a>`;
    return `<div class="page">${pageHead('Parts', 'Pick a library part for each device. The panels, MCBs, power and heat follow from these picks.', gen)}
      ${sub().problems(p)}${fresh ? setupCard(p, rows) : ''}
      <div class="net-grid">
        <div class="stack pp-sections">
          <section aria-labelledby="h-fn"><h3 id="h-fn">Field network</h3>
            ${fresh ? '' : iedMode(p, schedule)}
            <div class="form form--2 pp-spaced">
              ${schedule ? field('Field IEDs', `<p class="small pp-ied-total">${plural(p.parts.ieds.reduce((n, r) => n + r.qty, 0), 'IED')} in the schedule below.</p>`, 'Counted from the schedule. Never listed in the BOM.') : mark('n.ied_count', field('Field IEDs', `<div class="input-affix">${input('p-n.ied_count', shown('n.ied_count'), { num: true, mono: true, invalid: !!PF.errors['n.ied_count'] || unset })}<span class="affix">IEDs</span></div>`, 'Required. Never listed in the BOM. Only used to size the L1 switches. Every IED port of an L1 switch counts.', PF.errors['n.ied_count'] ? PF.err('n.ied_count') : unset ? 'Enter the number of field IEDs, for example 40.' : ''))}
              ${mark('n.topology', field('Topology', select('p-n.topology', [['star', 'Star'], ['ring', 'Ring']], topo), topo === 'ring' ? 'L1 switches are joined in rings. Two ports close each ring.' : 'Each L1 switch has one uplink to its L2 switch plus an A–B interlink.'))}
            </div>
            ${schedule ? iedTable(p) : ''}
            ${fresh ? '' : linksTable(p)}
            ${tuning(p)}</section>
          <section aria-labelledby="h-dev"><h3 id="h-dev">Devices</h3>
            <p class="muted small pp-lede">The layout fills the panels in this order. The part number is printed on the BOM; leave it empty to print the library's code. Open a row to see and change its data, options and links for this design only.</p>
            <div class="prow-head" aria-hidden="true"><span>Library part</span><span>${fresh ? '' : 'Part number on the BOM'}</span><span class="num">${fresh ? '' : 'Qty'}</span></div>
            <div class="prows">${fresh ? rows.map((d, j) => freshRow(p, d, j)).join('') : rows.map((r, i) => partRow(p, r, i === rows.length - 1)).join('')}</div>
            ${fresh ? `<div class="row pp-spaced"><button class="btn btn--primary" data-action="pp-start" ${rows.some((d) => d.role === 'l2_switch' && d.part_id) ? '' : 'disabled aria-describedby="pp-start-why"'}>${icon('save')}Save the parts</button>${rows.some((d) => d.role === 'l2_switch' && d.part_id) ? '' : '<span id="pp-start-why" class="muted small">Pick the L2 switch first: the network is sized from it.</span>'}</div>` : addDevice(p)}
          </section>
          ${brands(p)}
        </div>
        <aside class="net-result" aria-live="polite">${App.network.resultCard({ count: switchCount, held: heldCounts })}</aside>
      </div>${PF.bar()}</div>`;
  };
  /* M72: a switch count per side as a derived value; empty is the sizing's count. */
  function switchCount(key, label, d) {
    const v = shown(key), id = `p-${key}`, auto = String(d.value);
    if (UI.editing === key) return App.derived(key, { editing: true, id, label, rule: d.rule, control: input(id, v === '' ? auto : v, { mono: true, num: true, invalid: !!PF.errors[key] }).replace('class="input', 'class="dv-input input').replace('<input ', `<input data-dv="${key}" aria-label="${label} on each side" `) });
    return App.derived(key, { label, shown: v === '' ? auto : v, auto, overridden: v !== '', changed: key in PF.draft, bad: !!PF.errors[key], rule: d.rule, edit: 'pp-edit', reset: 'pp-reset' });
  }
  /* The saved counts the sizing refuses, each with its way back to the automatic count. */
  function heldCounts() {
    const set = [['n.l1_per_side', 'L1'], ['n.l2_per_side', 'L2']].filter(([k]) => shown(k) !== '');
    return set.length ? `<div class="row pp-held">${set.map(([k, l]) => `<button class="btn btn--secondary btn--sm" data-action="pp-reset" data-key="${k}">${icon('undo')}Use the automatic ${l} count</button>`).join('')}</div>` : '';
  }
  function addDevice(p) {
    return `<div class="popwrap prow-add"><button class="btn btn--secondary btn--sm" data-action="pp-add" aria-haspopup="menu" aria-expanded="${UI.addOpen}">${icon('plus')}Add a device</button>
      ${UI.addOpen ? `<div class="menu prow-add-menu" role="menu">${p.parts.add_categories.map((c, i) => { const n = c.choices.length; return `<button role="menuitem" data-action="pp-add-cat" data-i="${i}" ${n ? '' : `disabled title="The library has no ${esc(c.label)} parts yet."`}>${esc(c.label)}${n ? '' : `<span class="muted small">The library has no ${esc(c.label)} parts yet.</span>`}</button>`; }).join('')}</div>` : ''}</div>`;
  }

  /* "Go to the row" from Panel layout and the Library's Where used: #/parts/<row id> opens the row (landing), scrolls
     to it and focuses its part. The id leaves the hash on the first draw and waits in goRow, as the page may load
     after it (M176): a screen just opened has the focus on its heading by then, which the field takes. The page
     re-renders as its parts load (the Result card), so the focus is put back on the row for a few seconds. */
  let goRow = null;  // { id, until, scrolled }: until is set when the page has the row
  function wantRow() {
    const want = decodeURIComponent(App.route().b || '');
    if (want) { goRow = { id: want, until: null, scrolled: false }; history.replaceState(null, '', '#/parts'); }
  }
  SCREENS.partsAfter = () => {
    const p = goRow && goRow.until && Date.now() < goRow.until && sub().page(); if (!p || !p.parts) return;
    const r = p.parts.rows.find((x) => x.id === goRow.id), el = r && document.getElementById(`p-e.${r.index}.part_id`);
    if (!el) return;
    if (!goRow.scrolled) {  // after the shell's own scroll to the top on a screen change
      goRow.scrolled = true;
      setTimeout(() => { const row = document.getElementById(`prow-${r.index}`); if (row) row.scrollIntoView({ block: 'center' }); }, 0);
    }
    const at = document.activeElement;
    if (!at || at === document.body || at === document.querySelector('#main h1')) el.focus({ preventScroll: true });
  };

  /* ---------- actions ---------- */
  const keep = (fn) => { const m = document.getElementById('main'), y = m ? m.scrollTop : 0; fn(); App.render(); if (m) m.scrollTop = y; };
  ACTIONS['pp-bomtext'] = (el) => keep(() => { const id = rowAt(+el.dataset.i).id; if (UI.bomText.has(id)) UI.bomText.delete(id); else UI.bomText.add(id); });
  ACTIONS['pp-tuning'] = () => keep(() => { const p = sub().page(); UI.tuning = !(UI.tuning == null ? !p.equipment.length : UI.tuning); });
  ACTIONS['pp-edit'] = (el) => { keep(() => { UI.editing = el.dataset.key; }); const c = document.getElementById('p-' + el.dataset.key); if (c) { c.focus(); if (c.select) c.select(); } };
  const resetTo = (key) => {
    const [kind, i, f] = key.split('.');
    PF.set(key, kind === 'f' ? (key.endsWith('.extra') ? '0' : '') : kind === 'n' ? '' : libValue(rowAt(Number(i)), f)); S.dirty = PF.dirty();  /* f: an SFP total (M87) or extra (M49); n: a switch count (M72) */
  };
  ACTIONS['pp-reset'] = (el) => keep(() => resetTo(el.dataset.key));
  /* M69: a saved override that corrects the library goes there as a pending edit, with where it comes from. */
  const savedOverrides = (r) => Object.keys(r.overrides || {});
  const $ = App.$, plain = (html) => html.replace(' data-dirty="1"', '');  // the dialog's controls are not the page's
  function proposeButton(r) {
    if (!savedOverrides(r).length) return '';
    const dirty = Object.keys(PF.draft).some((k) => k.startsWith(`o.${r.index}.`));
    return `<button class="btn btn--ghost btn--sm" data-action="pp-propose" data-i="${r.index}" ${dirty ? 'disabled title="Save the overrides first"' : ''}>Propose for the library…</button>`;
  }
  ACTIONS['pp-propose'] = (el) => {
    const r = rowAt(+el.dataset.i), name = rowPart(sub().page(), r), fields = savedOverrides(r).map((f) => [f, `${VALUES.find((v) => v[0] === f)[1]}: ${FMT[f](String(r.overrides[f]))}`]);
    App.dialog({ title: `Propose ${esc(name)}'s value for the library`, body: `<div class="form">
        ${field('Value', plain(select('pp-prop-field', fields, fields[0][0])), `Every project on the library uses ${esc(name)}; once the library change is applied, they all get this value.`)}
        ${field('Where it comes from', plain(select('pp-prop-kind', [['measured', 'Measured'], ['datasheet', 'Datasheet']], 'measured')), '')}
        ${field('Reference', plain(input('pp-prop-ref', '', { placeholder: 'for example bench test 2026-11-03, or datasheet p. 4' })), 'Kept with the value, so a reviewer can check it.')}
        <label class="check"><input type="checkbox" id="pp-prop-keep"> Keep the part released</label><p class="muted small">Otherwise it goes back to draft and waits in Library › Review.</p>
        <p class="err small" id="pp-prop-err" hidden></p></div>`,
    actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="pp-propose-do" data-i="${r.index}">Add to pending changes</button>` });
  };
  ACTIONS['pp-propose-do'] = (el) => {
    const ref = $('#pp-prop-ref').value.trim(), bad = $('#pp-prop-err');
    const say = (text) => { bad.textContent = text; bad.hidden = false; };
    if (!ref) { say('Give a reference: the test, the datasheet page, or the document.'); $('#pp-prop-ref').setAttribute('aria-invalid', 'true'); $('#pp-prop-ref').focus(); return; }
    const r = rowAt(+el.dataset.i);
    Bridge.call('propose_library_edit', S.project.file, S.sub, r.index, $('#pp-prop-field').value, $('#pp-prop-kind').value, ref, $('#pp-prop-keep').checked)
      .then((pending) => { App.closeDialog(); if (App.setPending) App.setPending(pending); if (App.healthStale) App.healthStale(); toast(`Proposed for ${rowPart(sub().page(), r)}, pending in the library`, 'check'); })
      .catch((e) => say(e.message.replace(/^The library cannot take this change: /, '')));
  };
  ACTIONS['pp-reset-all'] = (el) => keep(() => VALUES.forEach(([f]) => { const key = `o.${el.dataset.i}.${f}`, r = rowAt(Number(el.dataset.i)); if (r.library && shown(key) !== libValue(r, f)) resetTo(key); }));
  /* The row menus are the shell's (App.rowMenu); opening one closes Add a device, so one menu is open at a time. */
  const rowMenuAction = ACTIONS['row-menu'];
  ACTIONS['row-menu'] = (el) => { UI.addOpen = false; rowMenuAction(el); };
  /* ---------- structural actions write at once and keep the draft (editing.md "Parts rows: focus and unsaved changes") ----------
     The draft's keys hold a row's index, as the controls' ids and Checks' "Go to the row" do. A write that adds, removes
     or moves rows moves each row's keys to its new index by the row's id, so a draft follows its row and goes with it. */
  const ROW_KEY = /^([eofcl])\.(\d+)(.*)$/s;
  function rekey(before, after) {
    [PF.draft, PF.errors].forEach((bag) => {
      const held = Object.entries(bag).filter(([k]) => ROW_KEY.test(k));
      held.forEach(([k]) => { delete bag[k]; });
      held.forEach(([k, v]) => { const [, kind, i, rest] = ROW_KEY.exec(k), j = after.indexOf(before[+i]); if (j >= 0) bag[`${kind}.${j}${rest}`] = v; });
    });
  }
  /* Row i's draft and refused values, to give back with the row on Undo */
  const take = (i) => [PF.draft, PF.errors].map((bag) => rowKeys(i, bag).map((k) => [k.split('.'), bag[k]]));
  const give = (held, i) => held.forEach((list, n) => list.forEach(([[kind, , ...rest], v]) => { [PF.draft, PF.errors][n][[kind, i, ...rest].join('.')] = v; }));
  const kept = () => { const n = Object.keys(PF.draft).length; return n ? ` Your ${plural(n, 'unsaved change')} ${n === 1 ? 'is' : 'are'} kept.` : ''; };
  const removed = (name, n) => `Removed ${name}${n ? ` and its ${plural(n, 'unsaved change')}` : ''}.${n ? '' : kept()}`;
  const focusSum = (i) => { const b = document.getElementById(`pp-sum-${i}`); if (b) b.focus(); };
  /* One structural write at a time; a click while one runs is ignored, as on any busy button. The page it answers
     (or the Parts page read after it) keeps each row's draft on that row. */
  function reshape(write, then, failed = fail) {
    if (busy) return;
    busy = true;
    const file = S.project.file, sid = S.sub, before = sub().page().parts.rows.map((r) => r.id);
    write().then((page) => (page && page.parts ? page : Bridge.call('parts_page', file, sid))).then((page) => {
      if (S.project.file !== file || S.sub !== sid) return;
      rekey(before, page.parts.rows.map((r) => r.id)); sub().set(page); reshaped = true; S.dirty = PF.dirty();
      App.network.reload(); App.devicePreview.reload(); keep(() => {}); then(page);
    }).catch(failed).then(() => { busy = false; });
  }
  function move(i, d) {
    const to = i + d, file = S.project.file, sid = S.sub;
    if (to < 0 || to >= sub().page().parts.rows.length) return;
    reshape(() => Bridge.call('move_equipment', file, sid, i, to), (page) => {
      focusSum(to);
      toast(`Moved ${page.parts.rows[to].label} ${to < i ? 'up' : 'down'}.${kept()}`, 'check', () => reshape(() => Bridge.call('move_equipment', file, sid, to, i), () => focusSum(i)));
    });
  }
  ACTIONS['pp-move'] = (el) => move(+el.dataset.i, +el.dataset.d);
  /* M86: pin the switch the sizing picked, through the part writer, so its SFP rows can be edited. */
  ACTIONS['pp-pin'] = (el) => {
    const r = rowAt(+el.dataset.i), name = nameOf(r.pin);
    el.disabled = true;
    Bridge.call('set_equipment_part', S.project.file, S.sub, r.index, r.pin.part_id)
      .then((d) => { reloaded(d.page); toast(`Pinned ${name} to the ${r.label} row. Its SFPs can be changed now.`, 'check'); })
      .catch((e) => { el.disabled = false; fail(e); });
  };
  /* Remove asks nothing: the row's own draft goes with it, and Undo brings back the row and its draft. */
  ACTIONS['pp-remove'] = (el) => {
    const i = +el.dataset.i, file = S.project.file, sid = S.sub, gone = rowAt(i), label = gone.label, held = take(i), n = held[0].length;
    let row = null;
    reshape(() => Bridge.call('remove_equipment', file, sid, i).then((d) => { row = d.row; return d.page; }), (page) => {
      focusSum(Math.min(i, page.parts.rows.length - 1));
      toast(removed(label, n), 'trash', () => reshape(() => Bridge.call('add_equipment', file, sid, row, i), (back) => {
        give(held, back.parts.rows.findIndex((x) => x.id === gone.id)); S.dirty = PF.dirty(); keep(() => {}); focusSum(i);
      }));
    });
  };
  ACTIONS['pp-ied-mode'] = (el) => keep(() => { UI.iedMode = el.dataset.m; });
  ACTIONS['pp-ied-add'] = () => {
    const rows = sub().page().parts.ieds, last = rows[rows.length - 1];
    Bridge.call('add_ied_row', S.project.file, S.sub, { bay: last ? last.bay : 'E01', name: 'IED' }, null).then((page) => {
      UI.iedMode = 'schedule'; reloaded(page);
      const el = document.getElementById(`p-i.${rows.length}.name`); if (el) { el.focus(); el.select(); }
    }).catch(fail);
  };
  /* The IED schedule and the external links have no row ids: a removed row takes its keys, the rows after it move
     up one, and Undo puts them back. kind: 'i' or 'x'; by: -1 for row `at` gone, +1 for a row put back at `at`. */
  function shift(kind, at, by) {
    const re = new RegExp(`^${kind}\\.(\\d+)(\\..*)$`, 's'), held = [{}, {}];
    [PF.draft, PF.errors].forEach((bag, n) => {
      const moved = {};
      Object.keys(bag).filter((k) => re.test(k)).forEach((k) => {
        const [, i, rest] = re.exec(k), j = +i, v = bag[k]; delete bag[k];
        if (by < 0 && j === at) held[n][rest] = v; else moved[`${kind}.${j >= at ? j + by : j}${rest}`] = v;
      });
      Object.assign(bag, moved);
    });
    return held;
  }
  const putBack = (kind, at, held) => { shift(kind, at, 1); held.forEach((h, n) => Object.entries(h).forEach(([rest, v]) => { [PF.draft, PF.errors][n][`${kind}.${at}${rest}`] = v; })); S.dirty = PF.dirty(); };
  function removeListRow(kind, i, name, remove, add) {
    if (busy) return;
    busy = true;
    remove().then((d) => {
      const held = shift(kind, i, -1); S.dirty = PF.dirty(); reshaped = true; reloaded(d.page);
      toast(removed(name, Object.keys(held[0]).length), 'trash', () => add(d.row).then((page) => { putBack(kind, i, held); reloaded(page); }).catch(fail));
    }).catch(fail).then(() => { busy = false; });
  }
  ACTIONS['pp-ied-rm'] = (el) => {
    const i = +el.dataset.i, file = S.project.file, sid = S.sub, r = sub().page().parts.ieds[i];
    removeListRow('i', i, `${r.bay} ${r.name}`, () => Bridge.call('remove_ied_row', file, sid, i), (row) => Bridge.call('add_ied_row', file, sid, row, i));
  };
  ACTIONS['pp-xl-add'] = () => {
    const n = sub().page().parts.links.length;
    Bridge.call('add_external_link', S.project.file, S.sub, { name: n ? `Link ${n + 1}` : 'Control centre' }, null).then((page) => {
      reloaded(page); const el = document.getElementById(`p-x.${n}.name`); if (el) { el.focus(); el.select(); }
    }).catch(fail);
  };
  ACTIONS['pp-xl-rm'] = (el) => {
    const i = +el.dataset.i, file = S.project.file, sid = S.sub, r = sub().page().parts.links[i];
    removeListRow('x', i, r.name, () => Bridge.call('remove_external_link', file, sid, i), (row) => Bridge.call('add_external_link', file, sid, row, i));
  };
  /* Import CSV… is the one structural action that asks: it replaces the schedule's rows, and their drafts with them. */
  const iedDrafts = () => Object.keys(PF.draft).filter((k) => k.startsWith('i.')).length;
  ACTIONS['pp-ied-csv'] = () => Bridge.call('choose_file', 'csv').then((path) => {
    if (!path) return;
    return Bridge.call('import_ied_csv', S.project.file, S.sub, path, true).then((d) => {
      const probs = d.problems.length ? `<p class="small pp-spaced">${plural(d.problems.length, 'row')} with a problem ${d.problems.length === 1 ? 'is' : 'are'} skipped:</p><ul class="small pp-csv-problems">${d.problems.slice(0, 8).map((x) => `<li>Row ${x.row}${x.column ? `, <span class="mono">${esc(x.column)}</span>` : ''}: ${esc(x.message)}</li>`).join('')}</ul>` : '';
      const refused = d.refused.length ? banner('bad', `<b>The schedule cannot be saved.</b> ${esc(d.refused.join('; '))}`) : '';
      const list = d.rows.length ? `<div class="table-wrap pp-csv-rows"><table class="table table--plain"><thead><tr><th>Bay</th><th>IED</th><th class="num">Qty</th><th>Ports per side</th><th>Attached to</th><th>Lands on</th></tr></thead><tbody>${d.rows.map((r) => `<tr><td>${esc(r.bay)}</td><td>${esc(r.name)}</td><td class="num">${r.qty}</td><td class="mono">${esc(r.ports_text)}</td><td>${esc((ATTACH.find((a) => a[0] === r.attachment) || [, r.attachment])[1])}</td><td>${r.lands_on.toUpperCase()}</td></tr>`).join('')}</tbody></table></div>` : '';
      const lost = iedDrafts(), lose = lost ? `<p class="small pp-spaced">${plural(lost, 'unsaved change')} in them ${lost === 1 ? 'is' : 'are'} discarded.</p>` : '';
      App.dialog({ title: `Import ${esc(d.file)}`, body: `${refused}<p>${plural(d.rows.length, 'IED row')} to import.${d.replaces ? ` ${d.replaces === 1 ? 'It replaces the row' : `They replace the ${d.replaces} rows`} of the schedule.` : ' They replace the IED count.'}</p>${list}${probs}${lose}`,
        actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="pp-ied-import" data-path="${esc(path)}" ${d.can_import ? '' : 'disabled'}>Import ${plural(d.rows.length, 'row')}</button>` });
    });
  }).catch(fail);
  ACTIONS['pp-ied-import'] = (el) => {
    el.disabled = true;
    Bridge.call('import_ied_csv', S.project.file, S.sub, el.dataset.path, false).then((page) => {
      [PF.draft, PF.errors].forEach((bag) => Object.keys(bag).filter((k) => k.startsWith('i.')).forEach((k) => { delete bag[k]; }));
      S.dirty = PF.dirty(); reshaped = true;
      App.closeDialog(); UI.iedMode = 'schedule'; reloaded(page); toast(`Imported ${plural(page.parts.ieds.length, 'IED row')}`, 'check');
    }).catch((e) => { el.disabled = false; fail(e); });
  };
  ACTIONS['pp-add'] = () => keep(() => { UI.addOpen = !UI.addOpen; });
  /* Add a device: the model takes no row without a part, so the part is picked first. The API gives each
     entry the role of the row it makes and the parts that row offers (a Switch makes an EXT switch); an entry
     by role (M91) also gives the set-up card's row id, and A and B only where the row offers it. */
  const aName = (label) => {  // "an RTAC", "a KVM", "an I/O rack", "a fibre patch panel"
    const s = label.split(' ').map((w) => (/^[A-Z/]{2,}$/.test(w) ? w : w.toLowerCase())).join(' ');
    return `${/^[aeiou]/.test(s) || /^[AEFHILMNORSX][A-Z/]/.test(s) ? 'an' : 'a'} ${s}`;
  };
  const freeId = (base, taken) => { let id = base, n = 2; while (taken.includes(id)) id = `${base}-${n++}`; return id; };
  ACTIONS['pp-add-cat'] = (el) => {
    const p = sub().page(), c = p.parts.add_categories[+el.dataset.i], opts = c.choices;
    UI.addOpen = false;
    /* plan N19: the dialog's part field, open with the dialog: it is its first required field */
    const part = App.partField('pa-part', { label: 'Part', value: '', list: () => rowList(p.parts.options[c.category] || opts, opts, c.picker, '', libName()),
      onPick: () => { const e = document.getElementById('pa-err'); if (e) e.innerHTML = ''; } });
    App.dialog({ title: `Add ${esc(aName(c.label))}`, body: `<div class="form">
      ${field('Part', part, 'From the active library.')}
      ${c.ab ? '<label class="check"><input type="checkbox" id="pa-red">A and B units (redundant)</label>' : ''}
      <div id="pa-err" class="err small" role="alert"></div></div>`,
      actions: `<button class="btn btn--secondary" data-action="close">Cancel</button><button class="btn btn--primary" data-action="pp-add-do" data-i="${+el.dataset.i}">Add</button>` });
    App.openPartPicker('pa-part');
  };
  ACTIONS['pp-add-do'] = (el) => {
    const p = sub().page(), c = p.parts.add_categories[+el.dataset.i], v = (id) => document.getElementById(id), part = v('pa-part').value;
    if (!part) { v('pa-err').innerHTML = `${icon('error')}<span>Pick a part from the library.</span>`; v('pa-part').focus(); return; }  // editing.md "Part picker"
    const base = c.id || part.toLowerCase().replace(/[^a-z0-9_-]+/g, '-').replace(/^[^a-z0-9]+|-+$/g, '') || 'device';
    const row = { id: freeId(base, p.equipment.map((e) => e.id)), part_id: part, role: c.role };
    if (c.ab && v('pa-red').checked) row.redundant = true;
    /* the new row is the focused row, with its part focused; the draft stays (plan N10) */
    reshape(() => Bridge.call('add_equipment', S.project.file, S.sub, row, null, true), (page) => {
      App.closeDialog(); UI.focus = row.id; keep(() => {});
      const at = page.parts.rows.findIndex((x) => x.id === row.id), f = document.getElementById(`p-e.${at}.part_id`);
      if (f) { f.scrollIntoView({ block: 'center' }); f.focus(); }
      toast(`Added ${nameOf(c.choices.find((o) => o.part_id === part) || { part_id: part })}.${kept()}`, 'check');
    }, (e) => { v('pa-err').innerHTML = `${icon('error')}<span>${esc(e.message)}</span>`; });
  };
  /* Accessories are loose material items, written at once (decision 2 of the M23 plan). */
  const looseReply = (r) => { if (!r.written) throw new Error(r.issues.map((x) => x.message).join('; ') || 'Not written.'); sub().reload(); App.render(); return r; };
  ACTIONS['pp-acc-add'] = () => {
    const part = document.getElementById('pp-acc-part').value, gps = sub().page().parts.rows.find((r) => r.accessories);
    Bridge.call('add_loose_item', S.project.file, S.sub, { part_id: part, qty: 1 }, null, null).then(looseReply).then(() => toast(`Added ${accName(gps.accessories, part)} to loose material`, 'check')).catch(fail);
  };
  ACTIONS['pp-acc-remove'] = (el) => {
    const index = +el.dataset.index, gps = sub().page().parts.rows.find((r) => r.accessories), item = gps.accessories.added.find((x) => x.index === index).item;
    Bridge.call('remove_loose_item', S.project.file, S.sub, index).then(looseReply)
      .then(() => toast(`Removed ${accName(gps.accessories, item.part_id)}`, 'trash', () => Bridge.call('add_loose_item', S.project.file, S.sub, item, index, null).then(looseReply).catch(fail))).catch(fail);
  };
  document.addEventListener('change', (e) => {
    const t = e.target;
    if (t.dataset && t.dataset.acc != null) {  // an accessory's quantity, written at once
      const index = +t.dataset.acc, gps = sub().page().parts.rows.find((r) => r.accessories), item = gps.accessories.added.find((x) => x.index === index).item;
      const qty = Number(t.value);
      if (!Number.isInteger(qty) || qty < 1) { toast('Enter a whole number, 1 or more.', 'error'); return; }
      Bridge.call('set_loose_item', S.project.file, S.sub, index, { ...item, qty }).then(looseReply).catch(fail);
      return;
    }
    if (t.dataset && t.dataset.fresh != null) { UI.fresh[+t.dataset.fresh].part_id = t.value; App.render(); return; }
    if (t.dataset && t.dataset.freshAb != null) { UI.fresh[+t.dataset.freshAb].redundant = t.checked; return; }
    /* A new part drops this row's unsaved overrides, SFP choices and part number: they described the old part. */
    const m = /^p-e\.(\d+)\.part_id$/.exec(t.id || '');
    if (m) Object.keys(PF.draft).filter((k) => k.split('.')[1] === m[1] && (k[0] === 'o' || k[0] === 'f' || k.endsWith('.ordering_code'))).forEach((k) => { delete PF.draft[k]; delete PF.errors[k]; });
  });
  ACTIONS['pp-start'] = () => {
    const rows = UI.fresh.filter((d) => d.part_id || d.role === 'l1_switch').map((d) => ({ role: d.role, part_id: d.part_id || null, redundant: d.redundant || undefined }));
    Bridge.call('start_parts', S.project.file, S.sub, rows).then((page) => {
      UI.fresh = null; reloaded(page); toast(`Saved ${plural(rows.length, 'device row')}`, 'check');
      return PF.save();  // the IED count and the other network inputs typed on the set-up card
    }).catch(fail);
  };
  /* A detail value being edited: the draft form keeps it on change; Enter keeps it, Esc puts the shown value back. */
  document.addEventListener('keydown', (e) => {
    const c = e.target.closest && e.target.closest('[data-dv]');
    if (c && (e.key === 'Enter' || e.key === 'Escape')) {
      e.preventDefault(); e.stopPropagation();
      const key = c.dataset.dv;
      if (e.key === 'Escape') c.value = shown(key);
      UI.editing = ''; c.blur(); App.render();
      const b = document.querySelector(`[data-action="pp-edit"][data-key="${key}"]`); if (b) b.focus();
    }
    if (e.key === 'Escape' && UI.addOpen) { UI.addOpen = false; App.render(); }
  }, true);
  document.addEventListener('change', (e) => { if (e.target.closest && e.target.closest('[data-dv]')) UI.editing = ''; }, true);  // before the form's render
  document.addEventListener('focusout', (e) => {
    const c = e.target.closest && e.target.closest('[data-dv]');
    if (c && UI.editing === c.dataset.dv) setTimeout(() => { if (UI.editing === c.dataset.dv) { UI.editing = ''; App.render(); } }, 0);
  });
  /* ---------- the focused row (editing.md "Parts rows: focus and unsaved changes") ----------
     One row shows its details. The summary button toggles it; a press anywhere else in a row focuses that row; the
     keyboard moves between rows and never opens one except by Enter or Space on the summary (Q135 (3) (a)). */
  function graft(el, html, t) {  // the row's new summary and details; its fields line stays the element pressed
    t.innerHTML = html.trim();
    const n = t.content.firstElementChild, old = el.querySelector(':scope > .prow-details'), now = n.querySelector(':scope > .prow-details');
    el.className = n.className;
    el.querySelector(':scope > .prow-top').replaceWith(n.querySelector(':scope > .prow-top'));
    if (old) old.remove();
    if (now) el.appendChild(now);
  }
  /* Opening a row closes the open one. The row under the pointer keeps its place: the page scrolls by what a row above
     it lost, in the same frame, and its fields are not redrawn, so the press completes (a select opens, the picker's
     button gets its click). Without a document to graft into, the page is drawn again. */
  function setFocus(id, anchor) {
    const was = UI.focus; if (was === id) return;
    UI.focus = id;
    const p = sub().page(), rows = p.parts.rows, m = document.getElementById('main'), t = document.createElement('template');
    const top = (x) => (x && x.getBoundingClientRect ? x.getBoundingClientRect().top : null), before = top(anchor);
    const both = rows.filter((r) => r.id === was || r.id === id), els = both.map((r) => document.getElementById(`prow-${r.index}`));
    const a = document.activeElement;  // a value being typed in what is redrawn: its change is read before it goes
    if (a && a.blur && els.some((el) => el && el.contains && el.contains(a)) && !a.closest('.prow-fields')) a.blur();
    if (t.content && els.every((el) => el && el.querySelector)) both.forEach((r, k) => graft(els[k], partRow(p, r, r.index === rows.length - 1), t));
    else keep(() => {});
    const after = top(anchor && document.getElementById(anchor.id));
    if (m && before != null && after != null) m.scrollTop += after - before;
  }
  ACTIONS['pp-toggle'] = (el) => {
    const r = rowAt(+el.dataset.i); if (!r) return;
    setFocus(UI.focus === r.id ? null : r.id, document.getElementById(`prow-${r.index}`));
    focusSum(r.index);
  };
  document.addEventListener('pointerdown', (e) => {
    const t = e.target, row = t && t.closest && t.closest('.prow[data-row]');
    if (!row || App.route().a !== 'parts' || t.closest('.prow-sum, .prow-menu-wrap')) return;
    const r = rowAt(+row.dataset.row); if (r && r.id !== UI.focus) setFocus(r.id, row);
  });
  document.addEventListener('keydown', (e) => {
    if (e.defaultPrevented || App.route().a !== 'parts') return;
    const t = e.target, sum = t && t.closest && t.closest('.prow-sum');
    if (sum && ['ArrowUp', 'ArrowDown', 'Home', 'End'].includes(e.key)) {  // ↑ ↓ Home End: another row's summary; Alt+↑ ↓: move the row
      e.preventDefault();
      const i = +sum.dataset.i, last = sub().page().parts.rows.length - 1, up = e.key === 'ArrowUp';
      if (e.altKey) { if (up || e.key === 'ArrowDown') move(i, up ? -1 : 1); return; }
      focusSum(e.key === 'Home' ? 0 : e.key === 'End' ? last : Math.max(0, Math.min(last, i + (up ? -1 : 1))));
      return;
    }
    const d = e.key === 'Escape' && t && t.closest && t.closest('.prow-details');  // Esc in the details: back to the summary
    if (d) { e.preventDefault(); focusSum(d.id.replace('prow-d-', '')); }
  });
  /* The save bar's "needs fixing" opens the row of the first refused value; a detail value takes the focus on its button. */
  const firstBad = ACTIONS['p-first-bad'];
  ACTIONS['p-first-bad'] = () => {
    const k = Object.keys(PF.errors)[0], m = k && ROW_KEY.exec(k), r = m && rowAt(+m[2]);
    if (r && UI.focus !== r.id) { UI.focus = r.id; keep(() => {}); }
    const b = k && !document.getElementById(`p-${k}`) && document.querySelector(`[data-action="pp-edit"][data-key="${k}"]`);
    if (b) { b.scrollIntoView({ block: 'center' }); b.focus(); } else firstBad();
  };
  /* Discard puts the saved values back and nothing else: a move, an add or a remove was written when it happened. */
  const discard = ACTIONS['p-discard'];
  ACTIONS['p-discard'] = () => {
    if (!reshaped) { discard(); return; }
    reshaped = false; PF.reset(); S.dirty = false; App.render(); toast('Changes discarded. Rows you moved, added or removed stay as they are.', 'undo');
  };
  /* The keys this screen handles, for Keys and words (plan M169); the dialog lists only what a screen registers. */
  if (App.registerKeys) App.registerKeys({ id: 'parts-rows', title: 'Parts: the rows', route: 'parts', rows: [
    { keys: ['↑', '↓', 'Home', 'End'], join: 'or', does: 'On a row’s summary: move to the previous, next, first or last row. Nothing opens.' },
    { keys: ['Enter', 'Space'], join: 'or', does: 'On a row’s summary: open or close the row.' },
    { keys: ['Alt+↑', 'Alt+↓'], join: 'or', does: 'On a row’s summary: move the row up or down one place. Your unsaved changes are kept.' },
    { keys: ['Esc'], does: 'In a row’s details: go back to the row’s summary. In a value you are editing: cancel the edit.' },
    { keys: ['Enter'], does: 'In a value you are editing: keep it.' }] });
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
  /* Use this instead (docs/ui/editing.md, Alternatives): the chosen rows get the other part as an unsaved edit. */
  App.holdParts = (indices, part) => {
    sub().page();  // the open substation's draft; a different substation's would be dropped on load
    indices.forEach((i) => { PF.draft[`e.${i}.part_id`] = part; delete PF.errors[`e.${i}.part_id`]; });
    S.dirty = true; App.go('#/parts');
  };
})();
