/* Screen: Parts (M22, part picking design §3; N10 / M125 focused-row model). The network inputs, one row per device type
   with its library part, the BOM part number and this design's overrides, and the catalogue brands. A form page.
   At rest a row is a one-line summary and the three fields. Only the focused row shows its details. Add, remove and
   move a row work with an unsaved draft: they write at once, with Undo, and the draft stays. */
(function () {
  const { esc, S, ACTIONS, SCREENS, banner, field, input, select, pageHead, illus, toast, go, badge, $, $$ } = App;
  const st = () => S.partsState || 'clean';  // clean | new | invalid | missing | many | draft
  const isNew = () => App.isBlank() || st() === 'new';
  const lib = (cat, id) => (DB.partLib[cat] || []).find((p) => p.id === id) || null;
  const STATION = '125 V DC';  // the engine says which parts differ (p.differs); the UI never compares voltages

  /* Rows live in S.pp so edits survive re-renders; the prototype state picks the starting set.
     S.pp.focus is the key of the one focused row (N10). */
  function rows() {
    if (S.pp && S.pp.state === st() && S.pp.sub === S.sub) return S.pp.rows;
    let r = DB.partRows();
    if (isNew()) r = r.filter((x) => !x.added).map((x) => ({ ...x, part: '', pn: '', ov: {}, acc: x.acc ? [] : undefined, sfp: x.sfp ? x.sfp.map((f) => ({ ...f, part: '' })) : undefined }));
    if (st() === 'missing') r[1] = { ...r[1], part: 'RST2228-L2-OLD' };
    if (st() === 'invalid') r[3] = { ...r[3], ov: { w: 'approx 180' } };
    if (st() === 'many') for (let i = 0; i < 12; i++) r.push({ key: 'io' + i, label: 'I/O rack', cat: 'io_rack', part: 'AXION-IO-RACK', pn: 'AXION-' + (i + 1), qty: 1, ab: true, ov: i % 4 ? {} : { w: 55 }, added: true });
    ft().ied = isNew() ? '' : (ft().ied || '40');
    S.pp = { state: st(), sub: S.sub, rows: r, open: { tuning: isNew() }, editing: '', menu: -1, focus: ['clean', 'draft'].includes(st()) ? 'l1' : '', bt: new Set() };
    if (st() === 'invalid') { S.dirty = true; S.changed.add('ov-ows-w'); S.invalid.add('ov-ows-w'); }
    if (st() === 'draft') {  // an unsaved draft on two rows that are not focused: add, remove and move still work
      const o = r.find((x) => x.key === 'ows'); o.ov = { w: 200 };
      r.find((x) => x.key === 'ews').pn = 'SEL-3355-EWS-2026';
      S.dirty = true; S.changed.add('ov-ows-w'); S.changed.add('pp-pn-ews');
    }
    return r;
  }

  /* ---------- details: the library values, each overridable for this design ---------- */
  const KEYS = [['h', 'Height', (v) => (+v ? `${v} U` : 'DIN rail')], ['w', 'Power', (v) => `${v} W`], ['supply', 'Supply', (v) => (v ? `${v}` : '—')], ['v', 'Voltage', (v) => (v ? `${v} V` : '—')],
    ['ps', 'Supplies', (v) => `${v}`], ['inrush', 'Inrush', (v) => `${v} A`], ['load', 'Load', (v) => ({ continuous: 'Continuous', intermittent: 'Intermittent' }[v] || '—')]];
  const LOADS = [['continuous', 'Continuous'], ['intermittent', 'Intermittent']];
  const badNumber = (v) => typeof v === 'string' && !/^\d+(\.\d+)?$/.test(v.trim());
  /* the draft of one row: the ids it owns in S.changed (the built app keys its draft by the row's id, not its position) */
  const rowChanges = (key) => [...S.changed].filter((id) => id === 'pp-row-' + key || id.startsWith('ov-' + key + '-') || id.endsWith('-' + key));
  const nOverrides = (r) => Object.keys(r.ov).length + (r.sfp || []).filter((f) => f.part).length;
  function dataStrip(r, i) {
    const sized = (r.qty === 'sized') && !r.part;
    if (sized) return `<div class="prow-strip"><span class="muted small">Pick the switch to change its data.</span></div>`;
    const p = lib(r.cat, r.part);
    if (!r.part) return `<div class="prow-strip"><span class="muted small">Pick a part to see its data.</span></div>`;
    if (!p) return '<div class="prow-strip"></div>';
    if (!p.supply && !p.h) return `<div class="prow-strip"><span class="muted small">Passive part: no rack space, no power.</span></div>`;
    const keys = p.supply ? KEYS : KEYS.filter(([k]) => k === 'h');  // an unpowered part has only a height
    const n = Object.keys(r.ov).length;
    const vals = keys.map(([k, label, fmt]) => {
      const has = Object.prototype.hasOwnProperty.call(r.ov, k), val = has ? r.ov[k] : p[k], id = `ov-${r.key}-${k}`;
      if (S.pp.editing === `${i}:${k}`) {
        const ctl = k === 'load' ? `<select class="select dv-input" id="${id}" data-dv="${i}:${k}">${LOADS.map(([v, t]) => `<option value="${v}" ${v === val ? 'selected' : ''}>${t}</option>`).join('')}</select>`
          : k === 'supply' ? `<select class="select dv-input" id="${id}" data-dv="${i}:${k}">${['DC', 'AC'].map((v) => `<option ${v === val ? 'selected' : ''}>${v}</option>`).join('')}</select>`
          : `<input class="input input--mono input--num dv-input" id="${id}" data-dv="${i}:${k}" value="${esc(val)}" aria-label="${label} of ${esc(r.label)}">`;
        return `<span class="dv is-editing"><span class="dv-label">${label}</span>${ctl}</span>`;
      }
      const bad = has && badNumber(val);
      return `<span class="dv${has ? ' is-ov' : ''}${bad ? ' is-bad' : ''}"><button class="dv-btn" data-action="pp-edit" data-i="${i}" data-k="${k}" aria-label="${label} ${esc(bad ? val : fmt(val))}${has ? `, overridden; library ${esc(fmt(p[k]))}` : ''}. Change">
          <span class="dv-label">${label}</span><span class="dv-val">${has ? '<i class="ov-dot" aria-hidden="true"></i>' : ''}${esc(bad ? val : fmt(val))}</span></button>${has ? `<span class="dv-lib">Library ${esc(fmt(p[k]))}</span><button class="btn btn--ghost btn--icon btn--xs" data-action="pp-reset" data-i="${i}" data-k="${k}" aria-label="Reset ${label.toLowerCase()} to the library's ${esc(fmt(p[k]))}" title="Reset to the library value">${icon('undo')}</button>` : ''}</span>`;
    }).join('');
    const err = keys.filter(([k]) => badNumber(r.ov[k])).map(([, label]) => `<span class="err small" id="ov-${r.key}-err">${icon('error')}<span>${label}: enter a number, for example ${label === 'Power' ? '180 W' : '2'}.</span></span>`).join('');
    const why = p.differs ? `<span class="warn-line small">${icon('warn')}<span>This part runs on ${esc(p.differs)}; the station is ${STATION}. Checks warns.</span></span>` : '';
    return `<div class="prow-strip">${vals}${n ? `<button class="btn btn--ghost btn--sm" data-action="pp-reset-all" data-i="${i}">Reset all</button>` : ''}</div>${err || why ? `<div class="prow-err">${err}${why}</div>` : ''}`;
  }
  const group = (label, body) => `<div class="pd-group" role="group" aria-label="${esc(label)}"><div class="pd-label" aria-hidden="true">${esc(label)}</div><div class="pd-body">${body}</div></div>`;
  function optionsGroup(r) {
    if (!lib(r.cat, r.part)) return '';
    const ab = `<label class="check prow-ab"><input type="checkbox" ${r.ab ? 'checked' : ''} data-dirty="1" id="pp-ab-${r.key}"> A and B</label>`;
    const cm = r.cm ? `<label class="switch" title="${r.cm.def ? 'On by default for this part' : 'Off by default for this part'}"><input type="checkbox" ${r.cm.on ? 'checked' : ''} data-dirty="1" id="pp-cm-${r.key}">Cable manager</label>` : '';
    return group('Options', `<div class="row" style="gap:var(--space-5)">${ab}${cm}</div>`);
  }
  function placeGroup(r) {
    if (!r.part || r.qty === 'sized') return '';
    const common = !r.ab;
    return group('Placement', `<div class="row" style="gap:var(--space-4)"><label class="pd-inline">Rack priority <select class="select ctl" id="pp-prio-${r.key}" data-dirty="1" aria-label="Rack priority of ${esc(r.label)}"><option>Automatic: with the servers and workstations</option><option>1 Top, with the time server</option><option>2 With the network devices</option><option>3 With the servers and workstations</option><option>4 With the rest</option></select></label>
      ${common ? `<label class="pd-inline">Panel <select class="select ctl" id="pp-panel-${r.key}" data-dirty="1" aria-label="Panel for ${esc(r.label)}"><option>Automatic: most free space</option><option>Panel 1</option><option>Panel 2</option></select></label><span class="muted small">Not a pin: if it does not fit there, it goes where there is room.</span>` : ''}</div>`);
  }
  function linkGroup(r) {
    if (!r.link || !r.part) return '';
    return group('Link to the L2 switch', `<div class="row" style="gap:var(--space-2)">${input(`pp-lp-${r.key}`, r.link.ports, { num: true, mono: true }).replace('class="input', 'class="ctl input').replace('<input ', `<input aria-label="Ports linked to the L2 switch, ${esc(r.label)}" `)}<span class="muted" aria-hidden="true">×</span>${select(`pp-ls-${r.key}`, ['10M', '100M', '1G', '10G'], r.link.speed, { cls: 'ctl' }).replace('<select ', `<select aria-label="Link speed, ${esc(r.label)}" `)}${select(`pp-lm-${r.key}`, ['MM', 'SM', 'RJ45'], r.link.media, { cls: 'ctl' }).replace('<select ', `<select aria-label="Link media, ${esc(r.label)}" `)}</div>`);
  }
  function sfpGroup(r) {  // M88: on any row with fibre, not only the switches
    if (!r.sfp || !r.part) return '';
    return group('SFPs', r.sfp.map((f, j) => {
      const mm = f.media === 'Multi-mode', list = DB.partLib.sfp.filter((x) => x.model.includes(mm ? 'multi' : 'single'));
      return `<div class="pd-sfp"><span class="prow-sub-what">${esc(f.speed)} · ${esc(f.media)} <span class="muted">· ${f.need} needed</span></span>
        <select class="select ctl" id="pp-sfp-${r.key}-${j}" data-dirty="1" aria-label="SFP for ${esc(f.speed)} ${esc(f.media)}, ${esc(r.label)}"><option value="">Automatic: ${esc(list[0].make)} ${esc(list[0].model)}</option>${list.map((x) => `<option ${x.id === f.part ? 'selected' : ''} value="${esc(x.id)}">${esc(x.make)} ${esc(x.model)}</option>`).join('')}</select></div>`;
    }).join(''));
  }
  function bomTextGroup(r) {
    if (!r.part) return '';
    const open = S.pp.bt.has(r.key);
    return group('BOM text', `<div class="row" style="gap:var(--space-3)"><button class="link-btn small" data-action="pp-bomtext" data-key="${r.key}" aria-expanded="${open}">${icon(open ? 'chevd' : 'chevr')}BOM text</button><span class="muted small">As generated</span></div>
      ${open ? `<div class="form form--3 prow-bomtext">${[['Purpose', 'None'], ['Tag', 'Generated'], ['Type code', 'From the library'], ['First number', 'Automatic'], ['HWIO points', 'From the library']].map(([l, ph], k) => field(l, input(`pp-bt-${r.key}-${k}`, '', { placeholder: ph }))).join('')}</div>` : ''}`);
  }
  function accGroup(r) {
    if (!r.acc) return '';
    return group('Accessories', `${r.acc.map((a, j) => `<div class="prow-sub"><span class="prow-sub-what">Accessory</span><select class="select" id="pp-acc-${j}" data-dirty="1" aria-label="Time accessory ${j + 1}">${DB.partLib.time_accessory.map((x) => `<option ${x.id === a.part ? 'selected' : ''}>${esc(x.make)} ${esc(x.model)}</option>`).join('')}</select>
        <div class="prow-qty">${input('pp-accq-' + j, a.qty, { num: true, mono: true }).replace('<input ', '<input aria-label="Quantity" ')}</div><button class="btn btn--ghost btn--icon btn--sm" data-action="pp-acc-remove" data-j="${j}" aria-label="Remove accessory ${j + 1}">${icon('trash')}</button></div>`).join('')}
      <div class="prow-sub prow-sub--foot"><button class="btn btn--ghost btn--sm" data-action="pp-acc-add">${icon('plus')}Add accessory</button><span class="muted small">Accessories go to loose material.</span></div>`);
  }
  const details = (r, i) => `<div class="prow-details" id="prow-d-${r.key}" role="group" aria-label="Details of ${esc(r.label)}">${group('Data', dataStrip(r, i))}${optionsGroup(r)}${placeGroup(r)}${linkGroup(r)}${sfpGroup(r)}${bomTextGroup(r)}${accGroup(r)}</div>`;

  /* ---------- one part row: a summary and the three fields; the focused row also shows its details ---------- */
  const partName = (p) => `${p.make} ${p.model}`;
  /* plan N19 (proposed): the part is picked in the one part picker, by make and model, never by id */
  function partSelect(r, i) {
    const sized = r.qty === 'sized';
    const missing = r.part && !lib(r.cat, r.part);
    const field = App.partField(`pp-part-${r.key}`, { label: `Part for ${r.label}`, cat: r.cat, rule: `${r.label} parts`, value: r.part, none: sized ? 'The sizing picks the switch' : '', noneHelp: sized ? 'The engine picks the switch from the IED count.' : '', placeholder: 'Pick a part', missing, describedby: missing ? `pp-part-${r.key}-err` : '', update: false, onPick: (id) => App.partsPick(i, id) });
    return `<div class="prow-partwrap">${field}
      ${missing ? `<span class="err small" id="pp-part-${r.key}-err">${icon('error')}<span>Not in ${esc(DB.library.name)} ${esc(DB.library.version)}. Pick another part.</span></span>` : ''}</div>`;
  }
  /* the one-line summary, from the saved values and the draft. An override is counted here, never listed. */
  function facts(r) {
    if (r.qty === 'sized' && !r.part) return 'Sized from the IED count';
    if (!r.part) return 'No part yet';
    const p = lib(r.cat, r.part); if (!p) return '';
    const ov = (k) => (Object.prototype.hasOwnProperty.call(r.ov, k) ? r.ov[k] : p[k]), out = [];
    out.push(+ov('h') ? `${ov('h')} U` : 'DIN rail');
    if (p.supply) out.push(`${ov('w')} W`, `${ov('v')} V ${ov('supply')}`);
    if (r.ab) out.push('A and B');
    if (r.cm && r.cm.on !== r.cm.def) out.push(r.cm.on ? 'With cable manager' : 'No cable manager');
    const n = nOverrides(r);
    return out.map(esc).join(' · ') + (n ? ` · <i class="ov-dot" aria-hidden="true"></i>${n} override${n === 1 ? '' : 's'}` : '');
  }
  /* what needs a person is on the row at rest: errors first, then warnings, two at most */
  function marks(r) {
    const p = lib(r.cat, r.part), out = [];
    if (r.part && !p) out.push(['bad', `Not in ${DB.library.name} ${DB.library.version}`, 'error']);
    KEYS.filter(([k]) => badNumber(r.ov[k])).forEach(([, label]) => out.push(['bad', `${label}: enter a number`, 'error']));
    if (p && p.differs) out.push(['warn', `${p.differs} supply`, 'warn']);
    const shown = out.slice(0, 2), more = out.length - shown.length;
    return shown.map(([k, t, ic]) => badge(k, t, ic)).join('') + (more ? `<span class="muted small">+${more} more</span>` : '');
  }
  function partRow(r, i) {
    const n = rowChanges(r.key).length, open = S.pp.focus === r.key, fixed = r.key === 'l1' || r.key === 'l2';
    const p = lib(r.cat, r.part), pnId = `pp-pn-${r.key}`;
    const bad = (r.part && !p) || KEYS.some(([k]) => badNumber(r.ov[k]));
    return `<div class="prow${open ? ' is-open' : ''}${bad ? ' is-bad' : ''}" id="prow-${r.key}" data-key="${r.key}" role="group" aria-label="${esc(r.label)}${r.part ? ', ' + esc(p ? partName(p) : r.part) : ', no part yet'}">
      <div class="prow-top">
        <button class="prow-sum" data-action="pp-toggle" data-key="${r.key}" aria-expanded="${open}" aria-controls="prow-d-${r.key}" aria-describedby="prow-m-${r.key}" aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown">${icon(open ? 'chevd' : 'chevr')}<span class="prow-role">${n ? '<span class="chg-dot" aria-hidden="true"></span><span class="sr-only">changed, </span>' : ''}${esc(r.label)}</span><span class="prow-facts">${facts(r)}</span></button>
        <span class="prow-marks" id="prow-m-${r.key}">${marks(r)}${n ? `<span class="prow-unsaved small">${n} unsaved</span>` : ''}</span>
        <div class="prow-menu-wrap"><button class="btn btn--ghost btn--icon btn--sm" data-action="pp-menu" data-i="${i}" aria-haspopup="menu" aria-expanded="${S.pp.menu === i}" aria-label="More for ${esc(r.label)}">${icon('dots')}</button>
          ${S.pp.menu === i ? `<div class="menu" role="menu" style="right:0;top:34px"><button role="menuitem" data-action="pp-move" data-i="${i}" data-d="-1" ${i === 0 ? 'disabled' : ''}>Move up<kbd class="kbd">Alt+↑</kbd></button><button role="menuitem" data-action="pp-move" data-i="${i}" data-d="1" ${i === rows().length - 1 ? 'disabled' : ''}>Move down<kbd class="kbd">Alt+↓</kbd></button>${fixed ? '' : `<hr><button role="menuitem" class="danger" data-action="pp-remove" data-i="${i}">${icon('trash')}Remove</button>`}</div>` : ''}</div>
      </div>
      <div class="prow-fields">
        ${partSelect(r, i)}
        <div class="prow-pn"><label class="sr-only" for="${pnId}">Part number for ${esc(r.label)}</label><input class="input input--mono" id="${pnId}" value="${esc(r.pn)}" placeholder="${p ? `Prints ${esc(p.id)}` : 'Part number'}" data-dirty="1" ${!r.part ? 'disabled' : ''}></div>
        <div class="prow-qty">${r.qty === 'sized' ? '<span class="muted small" title="The sizing sets the quantity">Sized</span>' : `<label class="sr-only" for="pp-qty-${r.key}">Quantity of ${esc(r.label)}</label>${input('pp-qty-' + r.key, r.qty, { num: true, mono: true })}`}</div>
      </div>
      ${open ? details(r, i) : ''}
    </div>`;
  }

  /* ---------- page ---------- */
  const ft = () => (S.ft = S.ft || { ...DB.fineTuning, topology: 'star', ied: '40' });
  function tuning() {
    const f = ft(), open = S.pp.open.tuning, ring = f.topology === 'ring';
    const summary = `${ring ? `Ring of ${f.ringMax}` : 'Star'} · ${f.l1Uplinks} uplink per L1 · ${f.interlink === 'Yes' ? 'A–B interlink' : 'no interlink'} · ${f.portPercent}% ports kept free · ${f.rackU} U kept free`;
    return `<div class="disclosure"><button class="disclosure-head" data-action="pp-tuning" aria-expanded="${open}" aria-controls="ft-body">${icon(open ? 'chevd' : 'chevr')}<b>Network fine tuning</b><span class="muted small">${open ? 'Ring size, uplinks and spares' : esc(summary)}</span></button>
      ${open ? `<div id="ft-body" class="form form--3 disclosure-body">
        ${ring ? field('Switches per ring', input('ft-ring', f.ringMax, { num: true, mono: true }), 'Most L1 switches in one ring.') : ''}
        ${field('L1 uplinks per switch', input('ft-up', f.l1Uplinks, { num: true, mono: true }))}
        ${field('A–B interlink', select('ft-il', ['Yes', 'No'], f.interlink))}
        ${field('L3 uplinks per L2', input('ft-l3', f.l3Uplinks, { num: true, mono: true }))}
        ${field('Ports kept free on each switch', `<div class="input-affix">${input('ft-port', f.portPercent, { num: true, mono: true })}<span class="affix">%</span></div>`)}
        ${field('Spare DC branches per feed', input('ft-dc', f.dcBranches, { num: true, mono: true }))}
        ${field('Spare AC branches', input('ft-ac', f.acBranches, { num: true, mono: true }))}
        ${field('Rack space kept free', `<div class="input-affix">${input('ft-u', f.rackU, { num: true, mono: true })}<span class="affix">U</span></div>`)}
      </div>` : ''}</div>`;
  }
  function setupCard() {
    const r = rows(), picked = r.filter((x) => x.part).length, hasIed = +ft().ied > 0, assumed = S.designBasis === 'assumed' ? 5 : 0;
    const step = (done, now, title, text, act = '') => `<li class="${done ? 'done' : now ? 'now' : ''}">${icon(done ? 'check' : 'info')}<div><b>${title}</b><div class="muted small">${text}</div></div>${act}</li>`;
    return `<div class="setup" style="margin-bottom:var(--space-5)"><h3>Set up ${esc(App.curSub().name)}</h3><p class="muted small" style="margin-top:var(--space-1)">Pick a part for each device. The panels are laid out from the picks.</p>
      <ol>${step(hasIed, !hasIed, 'Enter the number of field IEDs', 'It sizes the L1 switches. It is never listed in the BOM.')}
      ${step(picked === r.length, hasIed, 'Pick a part for each device', `${picked} of ${r.length} picked. L1 and L2 can be left to the sizing.`)}
      ${step(!assumed, false, 'Confirm the design basis', assumed ? `${assumed} values are assumed from ${esc(App.designBasisFrom())}. Confirm them or change them.` : 'Every design value is confirmed.', assumed ? '<button class="btn btn--ghost btn--sm" data-action="goto" data-to="#/settings/basis">Open Design basis</button>' : '')}
      ${step(false, false, 'Show the panel layout', 'Check each device’s panel, position and MCBs, then run Checks.')}</ol></div>`;
  }
  function result() {
    if (isNew()) return `<div class="card"><h3>Result</h3><p class="muted small" style="margin-top:var(--space-2)">Appears when the IED count and the parts are set.</p></div>`;
    const p = DB.networkPlan, A = p.sides.A;
    return `<div class="card"><h3>Result</h3><p class="muted small" style="margin:var(--space-1) 0 var(--space-3)">Worked out by the engine from the picks. Read-only.</p>
      <table class="table table--plain"><thead><tr><th></th><th class="num">Each side</th></tr></thead><tbody>
        <tr><td>L1 switches</td><td class="num"><b>${A.l1}</b></td></tr><tr><td>L2 switches</td><td class="num"><b>${A.l2}</b></td></tr>
        <tr><td>L2 ports in use</td><td class="num">${A.l2Demand} of ${A.l2Usable}</td></tr><tr><td>L1 to L2 links</td><td class="num">${A.links}</td></tr></tbody></table>
      <p class="small" style="margin-top:var(--space-3)">${esc(ft().ied)} field IEDs need ${A.l1} L1 switches on each side.</p></div>`;
  }
  const previewBtn = () => {
    const blocked = S.dirty || isNew();
    return `<button class="btn btn--primary" data-action="pp-preview" ${blocked ? 'disabled aria-describedby="pv-why"' : ''}>${icon('elevation')}Show panel layout</button>${blocked ? `<span id="pv-why" class="muted small">${isNew() ? 'Pick the parts first.' : 'Save your changes first.'}</span>` : ''}`;
  };
  SCREENS.parts = () => {
    const r = rows(), f = ft(), b = DB.partBrands;
    const iedBad = isNew() && !(+f.ied > 0);
    return `<div class="page">${pageHead('Parts', 'Pick a library part for each device. The panels, MCBs, power and heat follow from these picks.', `<div class="pv-act">${previewBtn()}</div>`)}
      ${isNew() ? setupCard() : ''}
      <div class="net-grid">
        <div class="stack" style="gap:var(--space-6)">
          <section aria-labelledby="h-fn"><h3 id="h-fn">Field network</h3>
            <div class="form form--2" style="margin-top:var(--space-3)">
              ${field('Field IEDs', `<div class="input-affix">${input('n-ied', f.ied, { num: true, mono: true, invalid: iedBad, placeholder: 'Required' })}<span class="affix">IEDs</span></div>`, 'Never listed in the BOM. Only used to size the L1 switches.', iedBad ? 'Enter the number of field IEDs, for example 40.' : '')}
              <div class="field"><span class="label" id="topo-l">Topology</span><div class="segmented" role="radiogroup" aria-labelledby="topo-l"><label><input type="radio" name="pp-topo" value="star" data-action="pp-topo" ${f.topology === 'star' ? 'checked' : ''}><span>Star</span></label><label><input type="radio" name="pp-topo" value="ring" data-action="pp-topo" ${f.topology === 'ring' ? 'checked' : ''}><span>Ring</span></label></div>
                <span class="help">${f.topology === 'star' ? 'Each L1 switch has one uplink to its L2 switch plus an A–B interlink.' : 'L1 switches are joined in rings. Two ports close each ring.'}</span></div>
            </div>
            ${tuning()}</section>
          <section aria-labelledby="h-dev"><h3 id="h-dev">Devices</h3>
            <p class="muted small" style="margin:var(--space-1) 0 var(--space-3)">The layout fills the panels in this order. Open a row to see and change its data, options and links. The part number is printed on the BOM; leave it empty to print the library model.</p>
            <div class="prow-head" aria-hidden="true"><span>Library part</span><span>Part number on the BOM</span><span class="num">Qty</span></div>
            <div class="prows">${r.map(partRow).join('')}</div>
            <div class="popwrap prow-add"><button class="btn btn--secondary btn--sm" data-action="pp-add" aria-haspopup="menu" aria-expanded="${!!S.pp.addOpen}">${icon('plus')}Add a device</button>
              ${S.pp.addOpen ? `<div class="menu" role="menu" style="left:0;top:34px">${DB.partCategories.map(([c, t]) => `<button role="menuitem" data-action="pp-add-cat" data-c="${c}" data-t="${esc(t)}">${esc(t)}</button>`).join('')}</div>` : ''}</div>
          </section>
          <section aria-labelledby="h-br"><h3 id="h-br">Catalogue brands</h3>
            <p class="muted small" style="margin:var(--space-1) 0 var(--space-3)">The engine sizes each MCB and terminal strip and takes the ordering codes from these brands.</p>
            <div class="form form--3">
              ${field('MCB make and series, AC', select('br-ac', ['Schneider Acti9 iC60N', 'ABB S200', 'Siemens 5SY5'], b.mcbAc))}
              ${field('MCB make and series, DC', select('br-dc', ['Schneider Acti9 C60H-DC', 'ABB S200M-UC', 'Siemens 5SY5'], b.mcbDc))}
              ${field('Terminal blocks', select('br-tb', ['Phoenix Contact UT', 'Weidmüller W', 'WAGO TOPJOB S'], b.tb))}
            </div></section>
          <p class="muted small">${illus()}</p>
        </div>
        <aside class="net-result" aria-live="polite">${result()}</aside>
      </div></div>`;
  };

  /* ---------- the focused row ---------- */
  const mark = (id) => { S.dirty = true; S.changed.add(id); };
  const keep = (fn) => { const y = $('#main').scrollTop; fn(); App.render(); $('#main').scrollTop = y; };
  const unsaved = () => S.changed.size;
  const kept = () => (unsaved() ? ` Your ${unsaved()} unsaved ${unsaved() === 1 ? 'change is' : 'changes are'} kept.` : '');
  /* Redraw only the rows that change, so the focus stays where it is; the row under the pointer does not move. */
  function swap(keys, anchorKey) {
    const main = $('#main'), anchor = anchorKey && document.getElementById('prow-' + anchorKey), top = anchor ? anchor.getBoundingClientRect().top : 0;
    const active = document.activeElement, id = active && active.id, caret = active && 'selectionStart' in active ? [active.selectionStart, active.selectionEnd] : null;
    keys.filter(Boolean).forEach((k) => { const i = rows().findIndex((x) => x.key === k), el = document.getElementById('prow-' + k); if (i >= 0 && el) el.outerHTML = partRow(rows()[i], i); });
    const back = id && document.getElementById(id); if (back && back !== document.activeElement) { back.focus({ preventScroll: true }); if (caret && 'setSelectionRange' in back) try { back.setSelectionRange(...caret); } catch (_) { /* not a text field */ } }
    const now = anchorKey && document.getElementById('prow-' + anchorKey); if (now) main.scrollTop += now.getBoundingClientRect().top - top;
  }
  function focusRow(key, anchorKey) {
    const was = S.pp.focus; if (was === key) return;
    S.pp.focus = key; S.pp.menu = -1; swap([was, key], anchorKey || key);
  }
  ACTIONS['pp-toggle'] = (el) => { const k = el.dataset.key; const was = S.pp.focus; S.pp.focus = was === k ? '' : k; swap([was, k], k); const b = $(`#prow-${k} .prow-sum`); if (b) b.focus(); };
  /* A press in a row makes it the focused row. The keyboard never opens or closes a row except Enter and Space on its summary. */
  let byPointer = false;
  document.addEventListener('pointerdown', () => { byPointer = true; }, true);
  document.addEventListener('keydown', () => { byPointer = false; }, true);
  document.addEventListener('focusin', (e) => {
    const row = e.target.closest && e.target.closest('.prow[data-key]');
    if (!row || !byPointer || e.target.closest('.prow-sum, .prow-menu-wrap')) return;
    focusRow(row.dataset.key, row.dataset.key);
  });
  document.addEventListener('click', (e) => {  // the empty part of a row also focuses it
    const row = e.target.closest && e.target.closest('.prow[data-key]');
    if (row && !e.target.closest('button, input, select, a, label, .menu') && S.pp && S.pp.focus !== row.dataset.key) focusRow(row.dataset.key, row.dataset.key);
  });

  /* ---------- structural actions: written at once, with Undo; an unsaved draft stays ---------- */
  ACTIONS['pp-tuning'] = () => keep(() => { S.pp.open.tuning = !S.pp.open.tuning; });
  ACTIONS['pp-topo'] = (el) => keep(() => { ft().topology = el.value; mark('pp-topo'); });
  ACTIONS['pp-bomtext'] = (el) => { const k = el.dataset.key; if (S.pp.bt.has(k)) S.pp.bt.delete(k); else S.pp.bt.add(k); swap([k], k); const b = $(`#prow-${k} [data-action="pp-bomtext"]`); if (b) b.focus(); };
  ACTIONS['pp-edit'] = (el) => { keep(() => { S.pp.editing = `${el.dataset.i}:${el.dataset.k}`; }); const c = $(`[data-dv="${el.dataset.i}:${el.dataset.k}"]`); if (c) { c.focus(); if (c.select) c.select(); } };
  ACTIONS['pp-reset'] = (el) => keep(() => { const r = rows()[+el.dataset.i]; delete r.ov[el.dataset.k]; const id = `ov-${r.key}-${el.dataset.k}`; S.invalid.delete(id); mark(id); });
  ACTIONS['pp-reset-all'] = (el) => keep(() => { const r = rows()[+el.dataset.i]; Object.keys(r.ov).forEach((k) => { S.invalid.delete(`ov-${r.key}-${k}`); mark(`ov-${r.key}-${k}`); }); r.ov = {}; });
  ACTIONS['pp-menu'] = (el) => keep(() => { S.pp.menu = S.pp.menu === +el.dataset.i ? -1 : +el.dataset.i; S.pp.addOpen = false; });
  function moveRow(i, d) {
    const r = rows(), j = i + d; if (j < 0 || j >= r.length) return;
    const key = r[i].key, label = r[i].label; [r[i], r[j]] = [r[j], r[i]]; S.pp.menu = -1; DB.sub.savedAt = 'just now';
    keep(() => {}); const b = $(`#prow-${key} .prow-sum`); if (b) b.focus();
    toast(`Moved ${label} ${d < 0 ? 'up' : 'down'}.${kept()}`, 'check', () => { const k = rows().findIndex((x) => x.key === key); const t = k - d; if (t >= 0 && t < rows().length) { [rows()[k], rows()[t]] = [rows()[t], rows()[k]]; keep(() => {}); } });
  }
  ACTIONS['pp-move'] = (el) => moveRow(+el.dataset.i, +el.dataset.d);
  ACTIONS['pp-remove'] = (el) => {
    const r = rows(), i = +el.dataset.i, gone = r[i], mine = rowChanges(gone.key), wasFocus = S.pp.focus === gone.key;
    mine.forEach((id) => { S.changed.delete(id); S.invalid.delete(id); });
    if (!S.changed.size && !S.invalid.size) S.dirty = false;
    S.pp.menu = -1; if (wasFocus) S.pp.focus = ''; DB.sub.savedAt = 'just now';
    keep(() => { r.splice(i, 1); });
    const n = mine.length;
    toast(`Removed ${gone.label}${n ? ` and its ${n} unsaved ${n === 1 ? 'change' : 'changes'}` : ''}.${n ? '' : kept()}`, 'trash', () => keep(() => { r.splice(i, 0, gone); mine.forEach((id) => { S.changed.add(id); }); if (S.changed.size) S.dirty = true; }));
  };
  ACTIONS['pp-add'] = () => keep(() => { S.pp.addOpen = !S.pp.addOpen; S.pp.menu = -1; });
  ACTIONS['pp-add-cat'] = (el) => {
    const key = 'new' + Date.now();
    keep(() => { rows().push({ key, label: el.dataset.t, cat: el.dataset.c, part: '', pn: '', qty: 1, ab: false, ov: {}, added: true }); S.pp.addOpen = false; S.pp.focus = key; DB.sub.savedAt = 'just now'; });
    toast(`Added ${el.dataset.t}. Pick its part.${kept()}`);
    const s = $(`#pp-part-${key}`); if (s) { s.scrollIntoView({ block: 'center' }); s.focus(); }
  };
  ACTIONS['pp-acc-add'] = () => keep(() => { rows()[0].acc.push({ part: 'PTF-SURGE', qty: 1 }); mark('pp-acc-gps'); });
  ACTIONS['pp-acc-remove'] = (el) => keep(() => { rows()[0].acc.splice(+el.dataset.j, 1); mark('pp-acc-gps'); });
  ACTIONS['pp-preview'] = () => go('#/device-preview');

  /* A detail value being edited: Enter or leaving keeps it, Esc cancels. Equal to the library is not an override. */
  function commit(c, cancel) {
    const [i, k] = c.dataset.dv.split(':'), r = rows()[+i], p = lib(r.cat, r.part), id = `ov-${r.key}-${k}`;
    S.pp.editing = '';
    if (!cancel) {
      const raw = c.value.trim(), num = ['h', 'w', 'v', 'ps', 'inrush'].includes(k), v = num && /^\d+(\.\d+)?$/.test(raw) ? +raw : raw;
      if (String(v) === String(p[k])) delete r.ov[k]; else r.ov[k] = v;
      num && badNumber(r.ov[k]) ? S.invalid.add(id) : S.invalid.delete(id);
      mark(id);
    }
    keep(() => {});
    const b = $(`[data-action="pp-edit"][data-i="${i}"][data-k="${k}"]`); if (b) b.focus();
  }
  document.addEventListener('keydown', (e) => {
    const c = e.target.closest && e.target.closest('[data-dv]');
    if (c && (e.key === 'Enter' || e.key === 'Escape')) { e.preventDefault(); e.stopPropagation(); commit(c, e.key === 'Escape'); }
    if (e.key === 'Escape' && S.pp && (S.pp.menu >= 0 || S.pp.addOpen)) { S.pp.menu = -1; S.pp.addOpen = false; App.render(); }
    /* the keys of a row's summary: arrows go to the neighbouring row, Alt and an arrow moves the row */
    const sum = e.target.closest && e.target.closest('.prow-sum');
    if (sum && ['ArrowUp', 'ArrowDown', 'Home', 'End'].includes(e.key)) {
      e.preventDefault(); const k = sum.dataset.key, all = rows(), i = all.findIndex((x) => x.key === k);
      if (e.altKey && (e.key === 'ArrowUp' || e.key === 'ArrowDown')) { moveRow(i, e.key === 'ArrowUp' ? -1 : 1); return; }
      const j = e.key === 'Home' ? 0 : e.key === 'End' ? all.length - 1 : Math.max(0, Math.min(all.length - 1, i + (e.key === 'ArrowUp' ? -1 : 1)));
      const t = $(`#prow-${all[j].key} .prow-sum`); if (t) t.focus();
    }
  }, true);
  document.addEventListener('focusout', (e) => { const c = e.target.closest && e.target.closest('[data-dv]'); if (c && S.pp && S.pp.editing === c.dataset.dv) setTimeout(() => { if (S.pp.editing === c.dataset.dv) commit(c, false); }, 0); });
  App.partsPick = (i, id) => {
    const r = rows()[i], p = DB.pick.byId[id];
    if (id && p && p.lib && !lib(r.cat, id)) (DB.partLib[r.cat] = DB.partLib[r.cat] || []).push(p.lib);
    r.part = id; r.ov = {}; mark('pp-row-' + r.key); keep(() => {});
    const f = $(`#pp-part-${r.key}`); if (f) f.focus();
  };
  document.addEventListener('change', (e) => {
    const s = e.target.closest && e.target.closest('select[data-pp]'); if (!s) return;
    const r = rows()[+s.dataset.pp]; r.part = s.value; r.ov = {}; mark('pp-row-' + r.key); keep(() => {});
  });
  document.addEventListener('input', (e) => { if (e.target.id === 'n-ied' && App.route().a === 'parts') ft().ied = e.target.value; });
})();
