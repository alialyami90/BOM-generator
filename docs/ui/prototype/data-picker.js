/* Illustrative data for the part picker (plan N19, proposed). Shapes follow what the picker needs from the API:
   a name (make and model), the facts that tell parts apart, the tags of M101, the marks and, for a part the row does not offer,
   the reason. Values are for judging the design; the engine and library supply the real ones. */
(function () {
  /* mk(id, make, model, cat, role, code, facts, tags, marks, lib): lib is the Parts page's own shape (h, w, supply, v, ps, inrush, load) */
  const M = (k, t, title) => ({ k, t, title: title || t });
  const mk = (id, make, model, cat, role, code, facts, tags, marks = [], lib = null) => ({ id, make, model, cat, role, code, facts, tags, marks, lib });
  const SW = ['Network switch'];
  const parts = [
    /* L2 switches the row offers */
    mk('RST2228-L2', 'Siemens', 'RST-2228', 'l2_switch', 'L2 switch', '6GK6222-6AB00-5CC0-Z A00+B06+C06', ['125 V DC', '77 W', '1 U', '24 × 1G SFP'],
      [...SW, 'L2 switch', '24-port', '1G SFP', '125 V DC', 'Dual supply', '-40 °C', 'Rack'], [M('warn', 'Assumed ports', 'Assumed: ports. Source: the spec’s example workbook')], { id: 'RST2228-L2', make: 'Siemens', model: 'Ruggedcom RST2228', h: 1, w: 77, supply: 'DC', v: 125, ps: 2, inrush: 3, load: 'continuous' }),
    mk('SEL-2730M-L2', 'SEL', 'SEL-2730M', 'l2_switch', 'L2 switch', '2730M-16-MM', ['125 V DC', '50 W', '1 U', '16 × 100M MM, 4 × 1G RJ45'],
      [...SW, 'L2 switch', '20-port', '100M MM', '1G RJ45', '125 V DC', 'Dual supply', '-40 °C', 'Rack'], [M('plain', 'Partial record', 'The device database has a partial record for this part')], { id: 'SEL-2730M-L2', make: 'SEL', model: 'SEL-2730M', h: 1, w: 50, supply: 'DC', v: 125, ps: 2, inrush: 8, load: 'continuous' }),
    mk('HIR-RSPE35-L2', 'Hirschmann', 'RSPE35', 'l2_switch', 'L2 switch', 'RSPE35-24044O7T99-SK9Z', ['125 V DC', '38 W', '1 U', '24 × 1G SFP'],
      [...SW, 'L2 switch', '24-port', '1G SFP', '125 V DC', 'Dual supply', '-40 °C', 'Rack'], [], { id: 'HIR-RSPE35-L2', make: 'Hirschmann', model: 'RSPE35', h: 1, w: 38, supply: 'DC', v: 125, ps: 2, inrush: 6, load: 'continuous' }),
    mk('MOX-PT-G7728', 'Moxa', 'PT-G7728', 'l2_switch', 'L2 switch', 'PT-G7728-20GSFP-HV', ['24 V DC', '31 W', '2 U', '28 × 1G'],
      [...SW, 'L2 switch', '28-port', '1G SFP', '1G RJ45', '24 V DC', '-40 °C', 'Rack'], [M('warn', '24 V DC supply', 'The station is 125 V DC; this part runs on 24 V DC'), M('warn', 'Assumed power', 'Assumed: power. Source: no datasheet found; contractor figure')], { id: 'MOX-PT-G7728', make: 'Moxa', model: 'PT-G7728', h: 2, w: 31, supply: 'DC', v: 24, ps: 2, inrush: 5, load: 'continuous' }),
    mk('CSC-IE5000', 'Cisco', 'IE-5000-16S12P', 'l2_switch', 'L2 switch', 'IE-5000-16S12P-E', ['125 V DC', '60 W', '1 U', '28 × 1G'],
      [...SW, 'L2 switch', '28-port', '1G SFP', '1G RJ45', '125 V DC', 'Rack'], [M('warn', 'Not on the list', 'The project’s vendor list does not allow Cisco')], { id: 'CSC-IE5000', make: 'Cisco', model: 'IE-5000-16S12P', h: 1, w: 60, supply: 'DC', v: 125, ps: 2, inrush: 9, load: 'continuous' }),
    /* what the L2 row does not offer */
    mk('RST2228-L1-24MM', 'Siemens', 'RST-2228', 'l1_switch', 'L1 switch', '6GK6222-6AB00-5CC0-Z A05+B05+C05', ['125 V DC', '77 W', '1 U', '24 × 100M MM'],
      [...SW, 'L1 switch', '28-port', '100M MM', '1G SFP', '125 V DC', 'Dual supply', '-40 °C', 'Rack'], [], { id: 'RST2228-L1-24MM', make: 'Siemens', model: 'Ruggedcom RST2228, 24 MM', h: 1, w: 77, supply: 'DC', v: 125, ps: 2, inrush: 3, load: 'continuous' }),
    mk('SEL-2730M-24', 'SEL', 'SEL-2730M', 'l1_switch', 'L1 switch', '2730M-24-RJ', ['125 V DC', '50 W', '1 U', '24 × 100M RJ45'],
      [...SW, 'L1 switch', '24-port', '100M RJ45', '125 V DC', 'Dual supply', '-40 °C', 'Rack'], [], { id: 'SEL-2730M-24', make: 'SEL', model: 'SEL-2730M, 24 ports', h: 1, w: 50, supply: 'DC', v: 125, ps: 2, inrush: 8, load: 'continuous' }),
    mk('RST2224-OBS', 'Siemens', 'RST-2224', 'l2_switch', 'L2 switch', '6GK6222-4AB00', ['125 V DC', '60 W', '1 U', '24 × 1G SFP'],
      [...SW, 'L2 switch', '24-port', '1G SFP', '125 V DC', '-40 °C', 'Rack'], [M('bad', 'Obsolete', 'Obsolete. Siemens RST-2228 replaces it')], { id: 'RST2224-OBS', make: 'Siemens', model: 'RST-2224', h: 1, w: 60, supply: 'DC', v: 125, ps: 2, inrush: 5, load: 'continuous' }),
    mk('HIR-RS20-LOW', 'Hirschmann', 'RS20', 'l2_switch', 'L2 switch', 'RS20-2400M2M2', ['125 V DC', '24 W', '1 U', '24 × 100M MM'],
      [...SW, 'L2 switch', '24-port', '100M MM', '125 V DC', 'Rack'], [], { id: 'HIR-RS20-LOW', make: 'Hirschmann', model: 'RS20', h: 1, w: 24, supply: 'DC', v: 125, ps: 1, inrush: 4, load: 'continuous' }),
    mk('MOX-EDS-G516', 'Moxa', 'EDS-G516E', 'l2_switch', 'L2 switch', 'EDS-G516E-4GSFP', ['24 V DC', '15 W', '1 U', '16 × 1G'],
      [...SW, 'L2 switch', '16-port', '1G RJ45', '1G SFP', '24 V DC', '-40 °C', 'Rack'], [M('warn', '24 V DC supply', 'The station is 125 V DC; this part runs on 24 V DC')], { id: 'MOX-EDS-G516', make: 'Moxa', model: 'EDS-G516E', h: 1, w: 15, supply: 'DC', v: 24, ps: 1, inrush: 3, load: 'continuous' }),
    /* other categories, for the lists that offer every part */
    mk('SEL-2488', 'SEL', 'SEL-2488', 'gps_clock', 'GPS clock', '2488-R1A1', ['125 V DC', '15 W', '1 U'], ['GPS clock', '1-port', '125 V DC', 'Dual supply', '-40 °C', 'Rack'], [], { id: 'SEL-2488', make: 'SEL', model: 'SEL-2488 satellite clock', h: 1, w: 15, supply: 'DC', v: 125, ps: 2, inrush: 20, load: 'continuous' }),
    mk('SEL-3355', 'SEL', 'SEL-3355', 'workstation', 'Workstation', '3355-HD', ['125 V DC', '150 W', '2 U'], ['Workstation', '4-port', '125 V DC', 'Dual supply', 'Rack'], [M('warn', 'Assumed power', 'Assumed: power. Source: contractor figure')], { id: 'SEL-3355', make: 'SEL', model: 'SEL-3355 computer', h: 2, w: 150, supply: 'DC', v: 125, ps: 2, inrush: 17, load: 'continuous' }),
    mk('WS-HP-Z', 'HP', 'Z2 Workstation', 'workstation', 'Workstation', '5RQ37AV', ['230 V AC', '160 W', '2 U'], ['Workstation', '230 V AC', 'Rack'], [M('plain', 'Unverified record', 'The device database has an unverified record for this part')], { id: 'WS-HP-Z', make: 'HP', model: 'Z2 Workstation', h: 2, w: 160, supply: 'AC', v: 230, ps: 1, inrush: 30, load: 'continuous' }),
    mk('DELL-R250', 'Dell', 'PowerEdge R250', 'workstation', 'Workstation', 'R250-4X3.5', ['230 V AC', '250 W', '1 U'], ['Workstation', '230 V AC', 'Rack'], [], { id: 'DELL-R250', make: 'Dell', model: 'PowerEdge R250', h: 1, w: 250, supply: 'AC', v: 230, ps: 1, inrush: 30, load: 'continuous' }),
    mk('MON-24', 'Dell', 'P2422H', 'monitor', 'Monitor', 'P2422H', ['230 V AC', '20 W'], ['Monitor', '230 V AC'], [M('plain', 'Unverified record', 'The device database has an unverified record for this part')], { id: 'MON-24', make: 'Dell', model: 'P2422H', h: 0, w: 20, supply: 'AC', v: 230, ps: 1, inrush: 3, load: 'continuous' }),
    mk('ATEN-CL5708', 'ATEN', 'CL5708', 'kvm', 'KVM', 'CL5708M-ATA-AG', ['230 V AC', '25 W', '1 U'], ['KVM', '230 V AC', 'Rack'], [], { id: 'ATEN-CL5708', make: 'ATEN', model: 'CL5708 LCD KVM, 8 ports', h: 1, w: 25, supply: 'AC', v: 230, ps: 1, inrush: 3, load: 'continuous' }),
    mk('FGR-60F', 'Fortinet', 'FortiGate Rugged 60F', 'firewall', 'Firewall', 'FGR-60F-BDL-950-12', ['125 V DC', '24 W', '1 U', '4 × 1G'], ['Firewall', '4-port', '1G RJ45', '125 V DC', 'Dual supply', '-40 °C', 'Rack'], [], { id: 'FGR-60F', make: 'Fortinet', model: 'FortiGate Rugged 60F', h: 1, w: 24, supply: 'DC', v: 125, ps: 2, inrush: 10, load: 'continuous' }),
    mk('SFP-1G-MM', 'Siemens', 'SFP991-1', 'sfp', 'SFP', '6GK5991-1AF00-8AA0', ['1G multi-mode', 'LC'], ['SFP', '1-port', '1G MM', '-40 °C'], [], { id: 'SFP-1G-MM', make: 'Siemens', model: 'SFP991-1, 1G multi-mode', h: 0, w: 0, supply: null, v: null, ps: 0, inrush: 0, load: null }),
    mk('FOPP-96SM', 'Corning', 'FOPP 96-core SM', 'fibre_patch_panel', 'Patch panel', 'FOPP-96SM', ['96 cores', '4 U'], ['Patch panel', 'Rack'], [], { id: 'FOPP-96SM', make: 'Corning', model: 'FOPP 96-core SM', h: 4, w: 0, supply: null, v: null, ps: 0, inrush: 0, load: null }),
    mk('SEL-3555-GW', 'SEL', 'SEL-3555', 'gateway', 'Gateway', '3555-GW', ['125 V DC', '150 W', '3 U'], ['Gateway', '4-port', '125 V DC', 'Dual supply', 'Rack'], [], { id: 'SEL-3555-GW', make: 'SEL', model: 'SEL-3555 gateway', h: 3, w: 150, supply: 'DC', v: 125, ps: 2, inrush: 20, load: 'continuous' })
  ];
  const byId = Object.fromEntries(parts.map((p) => [p.id, p]));

  /* What each row offers: the parts, then the ones it does not, each with the reason the API gives (Parts, `row_choices`).
     A row whose category is not listed here offers its Parts page library list and has nothing to show as not offered. */
  const byCat = {
    l2_switch: {
      rule: 'L2 switches, and the alternatives of the row’s part',
      offered: ['RST2228-L2', 'SEL-2730M-L2', 'HIR-RSPE35-L2', 'MOX-PT-G7728', 'CSC-IE5000'],
      others: [['RST2228-L1-24MM', 'An L1 switch. This row takes L2 switches.'], ['SEL-2730M-24', 'An L1 switch. This row takes L2 switches.'],
        ['RST2224-OBS', 'Obsolete. Siemens RST-2228 replaces it.'], ['HIR-RS20-LOW', 'A low-tier alternative to Siemens RST-2228 (24 MM), not to this row’s part.'],
        ['MOX-EDS-G516', 'An alternative of Moxa PT-G7728, not of this row’s part.']]
    }
  };
  /* the tags the chips filter on (M101), by group; "N-port" is found by typing */
  const groups = [['Category', ['Network switch', 'Workstation', 'Monitor', 'KVM', 'Firewall', 'Gateway', 'GPS clock', 'SFP', 'Patch panel']], ['Level', ['L1 switch', 'L2 switch']],
    ['Ports', ['1G SFP', '100M MM', '1G RJ45', '100M RJ45', '1G MM']], ['Supply', ['125 V DC', '24 V DC', '230 V AC', 'Dual supply']], ['Temperature', ['-40 °C']], ['Mounting', ['Rack']]];
  DB.pick = { parts, byId, byCat, groups, library: 'psa-devices 1.26.0' };
})();
