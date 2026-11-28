/* Illustrative data for the v0.2 library editors: catalogues with brands, alternatives as library parts, pending changes.
   Shapes follow the plan for M13 (alternatives as parts linked by a group key; catalogue brands). Values are for judging layout. */
(function () {
  const hash = (s) => [...s].reduce((a, c) => (a * 31 + c.charCodeAt(0)) >>> 0, 7);

  /* Alternatives are library parts. One group key links a device and its alternatives. */
  DB.altGroup = (d) => (d.alt ? 'ALT-' + d.id.replace(/[^A-Z0-9]/gi, '').slice(0, 8).toUpperCase() : '');
  DB.altList = (d) => {
    if (!d.alt) return [];
    const base = { id: d.id, tier: '—', make: d.make, model: d.model, w: d.w, inrush: d.inrush || Math.round(d.w * 0.35), ports: d.ds ? d.ds.ports.split(',')[0] : '', h: 1, verified: d.verified, self: true };
    const rows = [];
    d.alt.forEach((b) => b.rows.forEach((r) => {
      const h = hash(r.model);
      rows.push({ id: r.model, tier: r.tier, make: b.brand, model: r.model.replace(/^[A-Z]{3}-/, ''), w: Math.max(4, Math.round(d.w * (0.72 + (h % 7) * 0.07))), inrush: Math.round(d.w * (0.25 + (h % 5) * 0.06)), ports: base.ports, h: 1 + (h % 11 === 0 ? 1 : 0), verified: r.verified, self: false });
    }));
    const order = { Low: 0, Mid: 1, High: 2 };
    rows.sort((a, b) => order[a.tier] - order[b.tier] || a.make.localeCompare(b.make));
    return [base, ...rows];
  };

  DB.catalogues = {
    mcb: { title: 'Miniature circuit breakers', blurb: 'The engine sizes each MCB from the equipment it feeds and takes the ordering code for that rating from the brand chosen here.', kind: 'rating',
      cols: [['rating', 'Rating', 'A'], ['code', 'Ordering code']], active: 'schneider',
      brands: [
        { id: 'schneider', name: 'Schneider Acti9', detail: '2-pole, C curve', rows: [['1', 'A9F74201'], ['2', 'A9F74202'], ['6', 'A9F74206'], ['10', 'A9F74210'], ['16', 'A9F74216']] },
        { id: 'abb', name: 'ABB S200', detail: '2-pole, C curve', rows: [['1', '2CDS252001R0014'], ['2', '2CDS252001R0024'], ['6', '2CDS252001R0064'], ['10', '2CDS252001R0104'], ['16', '2CDS252001R0164']] },
        { id: 'siemens', name: 'Siemens 5SL6', detail: '2-pole, C curve', rows: [['1', '5SL62017RC'], ['2', '5SL62027RC'], ['6', '5SL62067RC'], ['10', '5SL62107RC'], ['16', '5SL62167RC']] }] },
    aux: { title: 'Auxiliary alarm contact', blurb: 'Fitted beside an MCB whose alarm is wired to the panel.', kind: 'aux',
      cols: [['model', 'Model'], ['code', 'Ordering code']], active: 'schneider',
      brands: [
        { id: 'schneider', name: 'Schneider', detail: 'for Acti9', rows: [['A9A26924', 'A9A26924']] },
        { id: 'abb', name: 'ABB', detail: 'for S200', rows: [['S2C-H6R', '2CDS200912R0001']] },
        { id: 'siemens', name: 'Siemens', detail: 'for 5SL', rows: [['5ST3010', '5ST3010']] }] },
    tb: { title: 'Terminal blocks', blurb: 'The block types the terminal strips use.', kind: 'block',
      cols: [['type', 'Type'], ['code', 'Ordering code']], active: 'phoenix',
      brands: [
        { id: 'phoenix', name: 'Phoenix Contact', detail: 'UT series', rows: [['UT-16', '3044199'], ['UT-2.5-MTD', '3064085'], ['UT-2.5-MT', '3046362']] },
        { id: 'weidmuller', name: 'Weidmüller', detail: 'W series', rows: [['WDU 16', '1020300000'], ['WDK 2.5', '1020500000'], ['WDU 2.5', '1020000000']] }] },
    bus: { title: 'Busbars', blurb: 'The grounding busbars a panel can carry.', kind: 'busbar',
      cols: [['description', 'Description'], ['tag', 'Tag']], active: 'rittal',
      brands: [{ id: 'rittal', name: 'Rittal', detail: 'SZ series', rows: [['AC safety ground busbar', 'AC-GND'], ['Instrument ground busbar', 'INST-GND']] }] },
    hk: { title: 'Housekeeping parts', blurb: 'The lamp, fan, filter, thermostat and the other small parts every cabinet carries. Each role points to a library part.', kind: 'role',
      cols: [['role', 'Role'], ['part', 'Part']], active: '', brands: [],
      roles: [['Lamp', 'SZ2500-LAMP'], ['Door switch', 'SZ4127-DOOR'], ['Fan', 'SK3243-FAN'], ['Vent filter', 'SK3238-FILTER'], ['Thermostat', 'SK3110-TH'], ['IPR kit', 'IPR-2903685'], ['Change-over diodes', 'DIODE-PAIR'], ['Socket', 'SK-SOCKET-10A']] }
  };

  /* A diff to review before it is applied. Each is { area, label, kind: added|changed|removed, from, to }. */
  DB.pending = [];
  DB.csvScenario = {
    file: 'psa-devices-2026-10-28.csv', size: '41 KB', tables: [['devices', 52, 'new part_id column present'], ['alternatives', 18, 'linked by alt_group']],
    checks: [['ok', 'All required columns are present'], ['ok', 'Every part_id is unique in the file'], ['ok', 'Every alt_group has at least two members'], ['bad', '2 rows have a problem and will be skipped (see below)']],
    errors: [['devices', 14, 'part_id', 'SEL-2730M-EXT is listed twice (rows 14 and 40). Keep one row.'], ['devices', 22, 'unit_power_w', '"approx 25" is not a number. Enter a number of watts, for example 25.']],
    added: [['SEL-2730M-EXT-B', 'New device']], changed: [['RST2228-L1-24MM', 'unit_power_w 77 → 79'], ['SEL-3555-GW', 'inrush_a empty → 18'], ['FGR-60F', 'ordering_code FGR-60F → FGR-60F-BDL'], ['SEL-2488', 'height_u empty → 1'], ['SK3243-FAN', 'unit_power_w 87 → 85']],
    removed: []
  };

  /* ---------- plan N19 (proposed): the figures the engine uses, with the source the record cites, and where a part is used ----------
     Shapes follow what the API would return for one selected part (library_part_figures, library_part_usage). The sources are the
     model's `sources` (ADR 0037): kind datasheet, contractor, measured or assumed, a reference and an optional date, for power, inrush,
     the highest input voltage, height and ports only. Temperature, supply and the lowest input voltage have no source in the model. */
  DB.devices.push({ id: 'SEL-9524-ANT', make: 'SEL', model: '9524 GPS antenna kit', cat: 'accessory', supply: '—', w: 0, verified: 'confirmed', alt: null });
  const SRC = (kind, ref, date) => ({ kind, ref, date: date || null });
  const F = (key, label, value, src, extra) => ({ key, label, value, src: src || null, ...(extra || {}) });
  const RST = 'https://assets.new.siemens.com/siemens/assets/api/uuid:7c5d5b6f-4c7a-4917-b9d4-4781694f0bb6/di-pa-ci-rst2228-brochure-en.pdf';
  const SEL = 'https://selinc.com/products/2730M/specs';
  const rst = (ports) => [F('power', 'Rated power', ['77 W, continuous'], SRC('datasheet', RST)), F('supply', 'Supply', ['125 V DC, 2 supplies']),
    F('range', 'Input range', ['88 to 300 V'], SRC('datasheet', RST), { note: 'For the highest value' }), F('inrush', 'Inrush', ['Not given'], null, { missing: true }),
    F('mount', 'Mounting', ['Rack, 1 U'], SRC('datasheet', RST)), F('ports', 'Ports', ports, SRC('assumed', 'the spec’s example workbook')), F('temp', 'Temperature', ['−40 to 85 °C'])];
  DB.figures = {
    'RST2228-L2': rst(['20 × 1G SFP slot', '4 × 1G SFP slot, uplink']),
    'RST2228-L1-24MM': [F('power', 'Rated power', ['77 W, continuous'], SRC('datasheet', RST)), F('supply', 'Supply', ['125 V DC, 2 supplies']),
      F('range', 'Input range', ['88 to 300 V'], SRC('datasheet', RST), { note: 'For the highest value' }),
      F('inrush', 'Inrush', ['3 A for 10 ms'], SRC('contractor', 'Cabinet vendor return, sheet DS-2210', '2026-10-31')),
      F('mount', 'Mounting', ['Rack, 1 U'], SRC('datasheet', RST)), F('ports', 'Ports', ['24 × 100M MM', '4 × 1G SFP slot'], SRC('assumed', 'the spec’s example workbook')), F('temp', 'Temperature', ['−40 to 85 °C'])],
    'SEL-2730M-EXT': [F('power', 'Rated power', ['23 W, continuous'], SRC('assumed', 'wattage from the project workbook, not yet cross-checked')), F('supply', 'Supply', ['125 V DC, 2 supplies']),
      F('range', 'Input range', ['88 to 300 V'], SRC('datasheet', SEL), { note: 'For the highest value' }), F('inrush', 'Inrush', ['8 A for 10 ms'], SRC('datasheet', SEL)),
      F('mount', 'Mounting', ['Rack, 1 U'], SRC('datasheet', SEL)), F('ports', 'Ports', ['16 × 100M MM', '4 × 1G RJ45'], SRC('datasheet', SEL)), F('temp', 'Temperature', ['−40 to 75 °C'])],
    'SEL-3555-GW': [F('power', 'Rated power', ['150 W, continuous'], SRC('datasheet', 'https://selinc.com/products/3555/specs')), F('supply', 'Supply', ['125 V DC, 2 supplies']),
      F('range', 'Input range', ['100 to 300 V'], SRC('datasheet', 'https://selinc.com/products/3555/specs'), { note: 'For the highest value' }), F('inrush', 'Inrush', ['20 A for 10 ms'], SRC('datasheet', 'https://selinc.com/products/3555/specs')),
      F('mount', 'Mounting', ['Rack, 3 U'], SRC('datasheet', 'https://selinc.com/products/3555/specs')), F('ports', 'Ports', ['4 × 1G RJ45'], SRC('datasheet', 'https://selinc.com/products/3555/specs')), F('temp', 'Temperature', ['−40 to 75 °C'])],
    'FGR-60F': [F('power', 'Rated power', ['24 W, continuous'], SRC('datasheet', 'https://www.fortinet.com/content/dam/fortinet/assets/data-sheets/FortiGate_Rugged_60F.pdf')), F('supply', 'Supply', ['125 V DC, 2 supplies']),
      F('range', 'Input range', ['Not given'], null, { missing: true }), F('inrush', 'Inrush', ['10 A'], SRC('assumed', 'no figure published; the contractor’s value for a similar unit')),
      F('mount', 'Mounting', ['Rack, 1 U'], SRC('datasheet', 'https://www.fortinet.com/content/dam/fortinet/assets/data-sheets/FortiGate_Rugged_60F.pdf')), F('ports', 'Ports', ['4 × 1G RJ45'], SRC('datasheet', 'https://www.fortinet.com/content/dam/fortinet/assets/data-sheets/FortiGate_Rugged_60F.pdf')), F('temp', 'Temperature', ['−40 to 75 °C'])],
    'FOPP-96SM': [F('power', 'Rated power', ['Left out of the power total'], null, { plain: true }), F('mount', 'Mounting', ['Rack, 4 U'], SRC('assumed', 'the spec’s example workbook; the device database could not verify it')), F('cores', 'Fibre cores', ['96'])],
    'FAN-716': [F('power', 'Rated power', ['60 W, continuous'], SRC('datasheet', 'https://www.rittal.com/com-en/SK3243')), F('supply', 'Supply', ['230 V AC']), F('inrush', 'Inrush', ['Not given'], null, { missing: true }),
      F('mount', 'Mounting', ['DIN rail'], SRC('datasheet', 'https://www.rittal.com/com-en/SK3243')), F('temp', 'Temperature', ['−20 to 70 °C'])]
  };
  /* a part with no entry: the figures the list already shows, with no source recorded */
  DB.figuresOf = (d) => DB.figures[d.id] || [F('power', 'Rated power', [d.w ? `${d.w} W` : 'Left out of the power total'], null, { nosrc: !!d.w }), F('supply', 'Supply', [d.supply === '—' ? 'No supply' : d.supply]), F('mount', 'Mounting', ['Not given'], null, { missing: true })];
  DB.assumedOf = (d) => (DB.figures[d.id] || []).filter((f) => f.src && f.src.kind === 'assumed').map((f) => f.label.toLowerCase());

  /* where a part is used, across the projects the app lists (Home): what library_part_usage returns for one part */
  const use = (text, go) => ({ text, go });
  const usage = (projects, brought = [], unread = 0) => ({ scanned: { projects: 3, substations: 5, unreadable: unread }, projects, brought });
  const ep = (subs) => ({ id: 'ep132', name: 'Eastern Province 132 kV Programme (example)', path: 'D:\\Projects\\eastern-province', lib: '1.4.0', subs });
  const sb = (subs) => ({ id: 'sub-b', name: 'Substation B PSA upgrade', path: 'D:\\Projects\\substation-b', lib: '1.3.2', subs });
  const tr = { id: 'training', name: 'Training example', path: 'C:\\Users\\Ali\\Documents\\bomgen-example', lib: '1.4.0', subs: [{ id: 't01', name: 'Training substation', unread: 'Its files have 2 errors, so its rows were not read. Open Checks there.' }] };
  DB.usage = {
    'RST2228-L1-24MM': usage([ep([{ id: 'gis01', name: 'GIS Substation 01', uses: [use('Parts: L1 switch', '#/parts'), use('WS Console, hand-written: 1 device', '#/panels/ws/devices')] }, { id: 'gis02', name: 'GIS Substation 02', uses: [use('Parts: L1 switch', '#/parts')] }]),
      sb([{ id: 'b01', name: 'Substation B', uses: [use('Parts: L1 switch', '#/parts')] }]), tr], [], 1),
    'RST2228-L2': usage([ep([{ id: 'gis01', name: 'GIS Substation 01', uses: [use('Parts: L2 switch', '#/parts')] }, { id: 'gis02', name: 'GIS Substation 02', uses: [use('Parts: L2 switch', '#/parts')] }]), sb([{ id: 'b01', name: 'Substation B', uses: [use('Parts: L2 switch', '#/parts')] }]), tr], [], 1),
    'SEL-2488': usage([ep([{ id: 'gis01', name: 'GIS Substation 01', uses: [use('Parts: Time server clock', '#/parts')] }]), tr], [], 1),
    'SEL-9524-ANT': usage([ep([{ id: 'gis01', name: 'GIS Substation 01', uses: [use('Loose material: 1 item', '#/loose')] }]), tr], [{ id: 'SEL-2488', name: 'SEL SEL-2488', how: 'comes with it' }], 1)
  };
  DB.usageNone = usage([], [], 1);
})();
