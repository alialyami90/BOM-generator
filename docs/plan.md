# Plan: Substation SCADA BOM generator

Status: implemented. M0–M34 are released (v0.3.3, 2026-11-01). M35–M47 are the remaining roadmap.
Ali's v0.2 and v0.3 points and their milestones are in [`backlog.md`](backlog.md). Changes go
through the review flow in `CLAUDE.md`.
Spec: [`docs/spec/generator-spec-v2.md`](spec/generator-spec-v2.md). Sections are
cited by name; this plan does not restate them.

## 1. Scope and approach

`bomgen` reads three YAML input sets (device library, panel definitions, project
settings) and writes the single .xlsx workbook the spec describes, plus a check
report. The pipeline follows "Data model and generation order" and is split into
three layers (ADR 0005):

```
YAML ──load/validate──▶ input models ──engine (steps 1–11, 15)──▶ BomLines, PowerLines,
                                                                   HeatLines, HeatChecks
      ──sheets (steps 12–13)──▶ sheet models (cells, formulas, styles, merges, print, header/footer)
      ──writer (step 14)──▶ .xlsx
```

Python computes every value (so rules and golden numbers are tested without
Excel), and the sheet layer emits the same values as live formulas (OUT-5).

The generator is delivered as a CLI first (M1–M7), then as an installable
Windows desktop app with shareable device-library update packages (M8–M11).

Stack: as briefed (ADR 0002), with one agreed deviation: write the file with
**XlsxWriter** because openpyxl cannot put the logo picture in the page header
(ADR 0003). openpyxl stays for reading files back in tests.

### Glossary

Terms from ADR 0012 and ADR 0013; the rules themselves are in those ADRs and the
design they cite.

| Term | Meaning |
| --- | --- |
| Project | A folder with `project.yaml` (project info, library name and version, document register, defaults) and its substations. Exported, imported and backed up as one `.bomproj` file. |
| Substation | One site of a project, in `substations/<id>/` with `substation.yaml`, its `panels/` and its `out/`. Its constants and spares override the project defaults key by key. |
| System | Everything one substation produces: its panels, BOM, calculation sheets and workbook. Each substation has exactly one. |
| Side | A or B: which unit of a redundant pair a device is. A device with `side: none` belongs to neither side. |
| Stream | The panels one side fills: stream A in the odd panels (1, 3, …), stream B in the even panels (2, 4, …), so panel 2n holds the partners of panel 2n − 1 (ADR 0013, rule R6). |
| Common device | A device with no side (`side: none`), such as the GPS clock, RTAC or Axion I/O. It shares the A/B panels; there is no separate common panel (Q26). |
| Override | An engineer's change to the automatic layout: `layout.overrides` moves a device or pair after the fill, `layout.removed` drops one before it. Overrides survive re-running the layout. |

## 2. Module breakdown

### 2.1 Package layout

```
src/bomgen/
  models/
    _base.py        shared base class and field types
    library.py      DeviceType, ports, kit and terminal rules, loose items; the commodity
                    catalogues (MCB, aux contact, terminal blocks, busbars, housekeeping) and
                    the brand sets (ADR 0017, ADR 0023)
    panel.py        Panel, Enclosure, DeviceInstance, PortPlan, options, DocumentInfo, mirrors
    project.py      Project, document register, defaults (ADR 0012)
    substation.py   Substation: settings, equipment, network, spares, layout (ADR 0013)
    output.py       base for the engine's outputs (ADR 0005, ADR 0014)
    bom.py          Group (A–H), BomLine, Qty, merge spans
    calc.py         PowerLine, HeatLine, the MCB sizing record, vent checks
    report.py       step 15 check report, OUT-8 revision comparison
    sheet.py        SheetModel, Cell, StyleToken, PrintSetup, SheetHeaderFooter
  io/
    yaml_source.py  YAML with the line of every key
    loader.py       project → library → substations → panels; file references
    mirror.py       mirror panel files
    references.py   cross-file checks (duplicate and dangling ids)
    errors.py       located input errors (file, path, line)
    schema.py       JSON Schemas for the input files
    round_trip.py   edit a YAML file keeping comments, order and style (ADR 0021)
    edit.py, fields.py, panel_edit.py, loose_edit.py, lifecycle.py
                    writers behind the app's editors: substation, fields, hand-written
                    panels, loose material, create/delete (M17, M18; ADR 0021, 0022)
  engine/
    units.py        step 1  expand instances into tagged rows
    tags.py         step 1  tags ("Tag naming conventions")
    enclosure.py    step 1  group A row
    kits.py         step 2  kit children, loose-material table
    items.py        a line with its children; flattening into table order
    network.py      step 3  group C: SFPs, cable managers, serial cables
    power.py        step 4a Power Consumption rows and totals
    thermal.py      step 4b heat checks, ventilation choice
    housekeeping.py step 5  group D kit
    ac_dist.py      step 6  group E
    dc_dist.py      step 7  group F: branches sized from running and inrush current
                            (ADR 0019), mains from ΣQ, spares, QCOD, aux contacts
    mcb.py          breaker and aux-contact rows from a catalogue (AC and DC sets, ADR 0023)
    terminals.py    step 8  group G
    grounding.py    step 9  group H
    assemble.py     step 11 order A→H, separators, SR.NO, parent/child merges
    pipeline.py     runs steps 1–11 per panel, sums HWIO (step 10), returns BuildResult
    sizing.py       L1/L2 switch counts and port plans (ADR 0013, R1–R4)
    layout.py       automatic panel layout and overrides (ADR 0013, R5–R9)
    errors.py       engine errors
  sheets/
    styles.py       style tokens from "Formatting"
    grid.py         one sheet's cells and cross-sheet references
    bom_sheet.py    step 12 panel BOM sheets and the Loose Material sheet (ADR 0020)
    power_sheet.py  step 12 Power Consumption
    heat_diss_sheet.py  step 12 Heat Dissipation
    heat_calc_sheet.py  step 12 Heat Calculations
    header_footer.py    step 13 page header / footer per sheet
    workbook.py     every sheet of one substation's workbook
  writer/
    xlsx.py         step 14 WorkbookModel → .xlsx (only module importing XlsxWriter)
  build.py          one substation's build, shared by `bomgen build` and the app
  checks.py         step 15 check report (DI capacity, airflow, ΣQ, …)
  revision.py       OUT-8 revised-cell highlighting
  bundle/           zip container, path safety and review lines shared by .bomlib and .bomproj
  library_store/    M8, M16: .bomlib pack/import/verify, installed store, diff, rollback;
                    CSV export/import, local versions, device records, alternatives (ADR 0018)
  project_store/    M8b: .bomproj export, import, backup, workspace (ADR 0012)
  app/              M10 Windows desktop app: pywebview window + Python API for the UI
    api.py          the endpoints the UI calls (ADR 0015)
    projects.py, substations.py, network.py, preview.py, output.py, loose.py,
    catalogues.py, library_edit.py, library_csv.py, editing.py
                    one module per screen area, each a thin view over the engine and writers
    launcher.py     M11 frozen-app entry points (app_main, cli_main, --self-test)
    window.py       the pywebview window
    ui/             M9 HTML/CSS/JS from the impeccable design
  cli.py            typer app: build, validate, schema, layout; `library` and `project` groups
packaging/          M11 PyInstaller spec, Inno Setup script, icons
```

### 2.2 Mapping to "Data model and generation order"

| Spec step | What | Module(s) | Produces |
| --- | --- | --- | --- |
| Entities: Project, DeviceType, Panel, DeviceInstance | input entities | `models/*`, `io/loader.py` | validated models |
| 1 | expand units, build tags | `engine/units.py`, `engine/tags.py` | group A–B `BomLine`s |
| 2 | child kit rows, loose items | `engine/kits.py` | child `BomLine`s (parent link), loose list |
| 3 | network accessories | `engine/network.py` | group C `BomLine`s |
| 4 | device power, heat checks, ventilation | `engine/power.py`, `engine/thermal.py` | `PowerLine`s, `HeatLine`s, checks, ventilation mode |
| 7 (sizing) | branch MCB rating from running and inrush current (ADR 0019) | `engine/dc_dist.py`, `engine/mcb.py` | `BranchSizing` per branch |
| 5 | housekeeping kit | `engine/housekeeping.py` | group D |
| 6 | AC distribution | `engine/ac_dist.py` | group E |
| 7 | DC distribution, mains from ΣQ | `engine/dc_dist.py` | group F |
| 8 | terminal strips | `engine/terminals.py` | group G |
| 9 | grounding busbars | `engine/grounding.py` | group H |
| 10 | HWIO sums, DI coverage | `engine/pipeline.py`, `checks.py` | per-row `hwio`, panel totals, the DI-capacity check |
| 11 | ordering, SR.NO, separators, merges | `engine/assemble.py` | ordered `BomLine`s with `sr_no`, `merge span` |
| 12 | calc sheets, loose-material table | `sheets/*.py` | `SheetModel`s |
| 13 | page header/footer | `sheets/header_footer.py` | `SheetHeaderFooter` per sheet |
| 14 | write .xlsx | `writer/xlsx.py` | the workbook |
| 15 | check report | `checks.py` | report (text/JSON), CLI exit code |
| Entity: BomLine | | `models/bom.py` | |
| Entity: PowerLine / HeatLine | | `models/calc.py` | |
| Entity: SheetHeaderFooter | | `models/sheet.py` | |

Step 4 needs groups D–E (fans and thermostats draw AC power) before it can
decide whether those fans exist. `thermal.py` resolves this explicitly; see open
question Q4.

## 3. Input file schemas

A project is a folder (ADR 0012): `project.yaml` lists substations, each
substation file lists its panel files, and every path is relative to the file
that holds it. `bomgen validate FILE` loads a project or a substation (found
through the nearest `project.yaml` above it that lists it) and runs every
check without writing a workbook. All models use `extra="forbid"` so typos fail
validation. JSON Schemas are exported from the models into `schemas/` (for
editor completion and the UI). Layout of the example: `examples/project.yaml`,
`examples/library.yaml`, `examples/substations/gis01/{substation.yaml,panels/}`.

### 3.1 `project.yaml` (spec: Inputs → 3. Project settings; ADR 0012)

```yaml
project:
  id: jfgp2-pkg3
  name: "<project name>"               # header centre line 1
  client: null
  logo: assets/logo.png                # header left (&G)
library:                               # the installed library (ADR 0008)
  name: psa-devices
  version: 1.0.0
  file: library.yaml                   # optional: load this file instead of the store
documents:                             # the register (Q24); every key names its substation
  - { key: gis01-bom,   substation: gis01, doc_no: "...-001", rev: "02", issue_date: 2026-10-28 }
  - { key: gis01-power, substation: gis01, doc_no: "...-002", rev: "00", issue_date: 2026-10-28 }
  # optional per entry: prepared, checked, approved (ADR 0036; the Revision History sheet prints them)
defaults:                              # inherited key by key by every substation
  constants:                           # defaults = spec values
    dc_voltage_v: 125
    ac_voltage_v: 230
    power_margin: 0.25
    current_factor: 1.3
    btu_per_w: 3.41
    t_max_c: 35
    t_int_c: 25
    air_constant_m3k_per_wh: 4.1
    steel_coefficient_w_per_m2c: 5.5
    min_main_mcb_a: 6
    min_branch_mcb_a: 2                # ADR 0017, used by M15
    inrush_min_ms: 10                  # ADR 0017, used by M15
    dc_float_v: 140                    # battery float; checked against devices' input_v_max
  catalogue_choice: { mcb: default }   # brand set per catalogue (ADR 0017); unset = default
  spares:                              # ADR 0013; every spare is an input
    port_fraction: 0.20
    sfp_per_l1: 3                      # today's "=24+3"
    dc_branches_per_feed: 3            # for generated panels; panel options keep their own
    ac_branches: 1
    rack_u_reserved: 10                # 42U enclosure → 32U usable
    terminals_fraction: 0              # M57, ADR 0033; added to each wiring strip, rounded up
substations:
  - substations/gis01/substation.yaml
vendor_lists:                          # optional (ADR 0031, M53); outside a list only warns
  - key: client-avl                    # what a design basis's vendor_list names
    name: "Client AVL rev 3"
    brands: { mcb: [schneider-acti9] } # allowed brand sets per catalogue; unlisted: any
    makes: [Siemens, SEL]              # allowed manufacturers; empty: any
    parts_allowed: [FGR-60F]           # allowed whatever their make
    parts_banned: []                   # never allowed
```

### 3.2 `substation.yaml` (ADR 0012/0013)

```yaml
substation: { id: gis01, name: "GIS Substation" }   # BOM title line 2
document: gis01-bom                    # the workbook's document: OUT-2 file name
calculations:                          # calc sheets: register key + scope line
  power_consumption: { document: gis01-power, scope: "861-GIS01-PSA-001/002" }
  heat_dissipation:  { document: gis01-heat,  scope: "..." }
  heat_calculations: { document: gis01-heat,  scope: "..." }
panels:                                # sheet order (OUT-3); the layout (M1c) rewrites these
  - panels/psa1.yaml
  - panels/psa2.yaml
  - panels/psa3.yaml
manual_panels: [panels/ws.yaml]        # never touched by the layout; after `panels`
output:
  file_name: "{doc_no}_PSA_BOM_Rev{rev}.xlsx"   # OUT-2
  sheet_names: { loose_material: "Loose Material", power_consumption: "Power Consumption",
                 heat_dissipation: "Heat Dissipation", heat_calculations: "Heat Calculations",
                 summary_bom: "Summary BOM", cable_schedule: "Cable Schedule",
                 revision_history: "Revision History" }
  include: [summary_bom]                # optional sheets to write (ADR 0035); default none
  power_footnotes: ["*Printer Power Consumption: 622 watts (Printing), …"]  # rows after NOTES; optional
issues:                                # recorded issues, in order (ADR 0036); `bomgen build --issue`
  - { rev: "01", date: 2026-10-20, file: out/..._Rev01.xlsx, sha256: "…64 hex…",
      description: "For review", prepared: "…", checked: "…", approved: "…", accepted_warnings: [],
      inputs_sha256: "…64 hex…" }      # the inputs it was built from (M116); absent on older records
checks:                                # warnings accepted with a reason (ADR 0036)
  accepted: [{ check: dc_float, subject: "Acti9 2P", reason: "…", by: "…", date: 2026-11-03 }]
constants: { t_max_c: 40 }             # optional overrides of the project defaults
spares: { port_fraction: 0.25 }        # optional overrides of the project defaults
catalogue_choice: { mcb: abb-s200m, mcb_dc: schneider-c60h-dc }   # optional; key by key; mcb_dc unset = as mcb (ADR 0023)
loose_material:                        # extras not tied to a device
  title: "PSA Panels Loose Material and Auxiliary Equipment"   # the table's title row
  host_panel: ws                       # its document heads the Loose Material sheet (ADR 0020)
  items:
    - { part_id: NAP-K55, children: [LPA37-696], fed_from: psa3 }   # Q13
    - { part_id: FO-PATCH-CORDS, qty: "1 Lot" }
    - { description: "Cable tray, 300 mm", qty: "1 Lot", tag: Tray }   # free text (ADR 0022)
    - { description: "LC-LC duplex patch cord", qty: 4,   # cable data: listed on the Cable Schedule (M65)
        cable: { from_tag: L2-ESW-A01, to_tag: L1-ESW-A11, length_m: 2, media: MM, speed: 1G } }
equipment:                             # what the layout places (design 3.2)
  - { id: l2, part_id: RST2228-L2, role: l2_switch, redundant: true }       # exactly one
  - { id: l1, part_id: RST2228-L1-24MM, role: l1_switch, redundant: true }  # exactly one; no qty
  # l1_switch part_id is optional: left out, the tool picks an L1 network_switch
  # from the library; given, the engineer pinned it (must be L1 network_switch)
  - { id: ext-fw, part_id: FGR-60F, role: firewall, redundant: true, l2_ports: 1 }
  - { id: gps, part_id: SEL-2488, role: other, l2_ports: 1, l2_speed: 100M } # side: none
    # a common row may add panel_hint: 2, its units' panel when they fit, not a pin (M74)
    # any row may add priority: 1-4, its rack stack order instead of its category's (M76)
    # role: redbox or media_converter draws a mixed network, sized as other (ADR 0038, M73)
  # id: unique; overrides and the UI name ids, never tags
  # role: l1_switch | l2_switch | ext_switch | firewall | fopp | other
  # redundant (one unit per side) or side: none | a | b; qty (not on l1_switch);
  # l2_ports, l2_speed (default 1G), l2_media (default MM)
  # purpose, hwio_points, tag, tag_type, first_nn: copied onto each row the layout writes (as on a
  #   panel row; first_nn numbers the entry's first unit, later units count on) (M59)
  # port_plan: per unit, scaled by the row's qty; not on l1_switch or l2_switch (sized)
  # sfp (l1_switch, l2_switch): [{ speed, media, part_id?, spare?, extra? }]: the SFP part, and the
  #   spare (default spares.sfp_per_l1 on L1, else 0) and extra SFPs on each BOM row (M49)
network:
  ied_count: 40                        # never a BOM row (R4)
  ied_schedule:                        # instead of ied_count (ADR 0034, M60): rows of
    - { bay: E01, name: SEL-411L, qty: 4,  # ports per side; default one 100M MM
        ports: [{ count: 1, speed: 100M, media: MM }],
        attachment: dual,                #   dual | single_a | single_b
        lands_on: l1, notes: "" }        #   l1 | l2 (an L2 row adds to the L2 demand)
  external_links:                      # links leaving the substation (M61, Q64)
    - { name: CCR, count: 2, speed: 1G, media: SM,  # count per side; defaults 1, 1G, SM
        lands_on: l2,                    #   l2 | ext: a port and SFP on that switch per side
        through_firewall: false, redundant: true,  # redundant: A and B; else side A only
        cable_length_m: 120 }            #   optional, for the cable schedule (M65)
  topology: star                       # star | ring
  ring_max_switches: 6
  l1_uplinks_per_switch: 1
  l1_interlink: true
  l3_uplinks_per_l2: 2
  l1_per_side: 4                       # optional (M72, Q72): switches per side in place of the
  l2_per_side: 2                       #   sizing's; fewer than it needs stops the sizing
layout:                                # panel capacity = enclosure_u − rack_u_reserved
  blank_plate_u: 1                     # space only, no BOM row (Q25)
  max_panels: 4                        # optional cap (M62): no panel past it; a unit that does not
                                       #   fit is a panel-limit error naming it and the U short
  overrides:                           # written by the UI's Panels board; equipment ids
    - { device: l1, unit: 3, side: a, panel: 3 }   # unit 1-based; side for redundant
    - { pair: l1, unit: 2, panel: [3, 4] }         # both sides; no unit = every pair
    - { device: gps, panel: 1, position: 1 }       # position 1 = top rack device
  removed:                             # None = every unit / both sides
    - { device: gw, side: a }          # GW-1 only
generated_panels:                      # needed when equipment is given; {n} = panel number
  id: "psa{n}"
  cabinet_number: "861-GIS01-PSA-{n:04d}"
  cabinet_name: "PSA Cabinet - {n:03d}"
  tag_prefix: "PSA{n}"
  sheet_name: "{n}"
  kind: network
  enclosure: { make: Rawabi, model: "Fixed Frame", h_mm: 2100, d_mm: 1000, w_mm: 800,
               cable_entry: top }
  document: gis01-bom
  options: { dc_spare_branches_per_feed: 3 }   # every generated panel
  options_by_panel: { 2: { aux_socket_a: 10 } }
  enclosure_by_panel: { 3: { make: Rawabi, model: "Fixed Frame", h_mm: 2100, d_mm: 1000,
                             w_mm: 600, cable_entry: bottom } }   # optional, whole enclosure (M50)
  kind_by_panel: { 3: control }        # optional; unset panels take `kind` (M50)
design_basis:                          # optional (ADR 0031, M52); only sets defaults
  dc_voltage_v: 110                    # over the project's constants, under this file's own
  ac_voltage_v: 230
  redundancy: duplicated_lan           # PRP and HSR refused until a rule exists
  purdue_scope: [L1, L2, EXT]          # checked by M54, changes no quantity
  time_sync: gps_clock                 # gps_clock | ptp_from_clock | none
  tagging: { side_letters: [A, B], first_numbers: { L2: 1, L1: 11, L3: 1 } }
  spares_policy: { percent: { sfp: 10 }, minimum_per_part: 1, categories: [sfp] }  # M64
  vendor_list: client-avl              # a project vendor list's key (M53)
  notes: "Client SCADA spec rev 2"
spares_list:                           # edits to the Spare Parts sheet (M64, ADR 0035)
  items: { A9F74202: 5 }               # spare qty per ordering code (model when none); wins over the policy
  excluded: [FR-TRAN-SX]               # left off the list
  extra: [{ part_id: SK3243-FAN, qty: 2 }, { description: "Fuse kit", qty: 1 }]
```

**Templates** (plan M55) are `templates/<key>.yaml` in the project folder (Q63), schema
`schemas/template.schema.json`:

```yaml
name: "GIS two-LAN standard"
description: "RuggedCom L1/L2, SEL EXT"     # optional
design_basis: { dc_voltage_v: 125 }         # as in substation.yaml, each key optional
catalogue_choice: { mcb: schneider-acti9 }
spares: { sfp_per_l1: 3 }
panels: { cabinet_name: "PSA Cabinet - {n:03d}", tag_prefix: "PSA{n}", kind: network,
          enclosure: { ... }, options: { inter_panel_terminals: 40 } }
equipment: [ { id: l2, part_id: RST2228-L2, role: l2_switch, redundant: true } ]  # no qty
loose_items: [ { part_id: ZENON-V12, tag: "SRV/OAS -HMI Software" } ]          # no fed_from
```

**Loading rules.** Substation `constants`, `spares` and `catalogue_choice` replace only the keys
they write; the merged constants are checked again (`t_max_c > t_int_c`). The design basis's
voltages sit between the project's constants and the substation's own (ADR 0031). Every
document key a substation, its calculation sheets, `generated_panels` and its
panels name must be one of that substation's register entries. Equipment parts
must exist and carry `height_u`, and the two switch roles must be
`network_switch` parts. `rack_u_reserved` must be below `enclosure_u`. A
library given by name and version comes from the installed store; a missing
version is a located error. Validating one substation loads the whole project
that lists it, so a sibling substation's errors are reported too.

### 3.3 `library.yaml` (spec: Inputs → 1. Device library)

```yaml
devices:
  - part_id: RST2228-L1-24MM
    category: network_switch           # enum; decides group A–H and rules
    make: Ruggedcom
    model: RST-2228
    ordering_code: "6GK6222-6AB00-5CC0-Z A05+B05+C05+D05+E05+F05+G05"
    description_template: "LAN-{lan} Industrial Ethernet switch (Level-1) (24 MM FO Ports)"
    tag_type: ESW
    purdue_level: L1                   # L1 | L2 | EXT | L3 | null
    tag_pattern: null                  # optional, see Q12 (FOPP, gateway)
    supply_type: VDC                   # VDC | VAC | null
    voltage_v: 125
    unit_power_w: 77
    load_type: CONTINUOUS              # CONTINUOUS | INTERMITTENT
    power_supplies: 2                  # 2 dual feed | 1 via change-over diodes | 0 passive
    min_branch_mcb_a: 2
    alarm_on_branch_mcb: false
    hwio_points: 1
    di_inputs: 0                       # hardwired DIs one unit provides (check report)
    height_u: 1                        # rack units (ADR 0013); 0 = DIN rail; null = not given
    ports:                             # usable_for: ied | uplink | any (default any)
      - { count: 24, speed: 100M, media: MM, kind: fixed, usable_for: ied }
      - { count: 4, speed: 1G, kind: sfp_slot, usable_for: uplink }
    cores: null                        # fibre cores, for children with qty "cores"
    children: []                       # [{ part_id, qty: <per parent unit> | "cores" }]
    terminals: []                      # [{ strip: "XDIP{slot}", block: UT-2.5-MT, count: 58,
                                       #    per: unit | serial_port, first_slot: D,
                                       #    description: "... {slot} ..." }]  # column C
    loose_items: []                    # [{ part_id, qty }]
    excluded_from_power: false
    alt_group: L1-SWITCH-24P           # optional; same key = interchangeable parts (ADR 0017)
    tier: mid                          # optional: low | mid | high
    inrush_a: 20                       # optional peak inrush current (M15)
    inrush_ms: 5                       # optional inrush duration (M15)
    input_v_min: 88                    # optional rated input range, V (check report)
    input_v_max: 150
    state: released                    # draft | reviewed | released | obsolete (ADR 0037)
    successor: null                    # an obsolete part's replacement part_id
    sources:                           # per sized field: unit_power_w, inrush_a, height_u,
      unit_power_w: { kind: datasheet, ref: "RST2228 datasheet p. 12", date: 2026-10-31 }
                                       # input_v_max, ports; kind datasheet | contractor |
                                       # assumed | measured; date optional
    changed_by: null                   # written by the local save (ADR 0037)
    changed_on: null
    note: null

catalogues:                            # the brand set named default
  enclosure_u: 42                      # rack units of the enclosure (ADR 0013)
  mcb:          { family: "Acti9 2P", make: Schneider, ratings_a: [1, 2, 6, 10, 16],
                  code_pattern: "A9F742{rating:02d}",   # or codes: {1: ..., 2: ...}
                  trip_curve: C, magnetic_trip_multiple: 5,      # optional (ADR 0017)
                  magnetic_trip_multiple_dc: 7, dc_rating_v: 125 }
  aux_contact:  { make: Schneider, model: A9A26924, ordering_code: A9A26924 }
  terminal_blocks:
    UT-16:      { make: Phoenix Contact, ordering_code: "3044199" }
    UT-2.5-MTD: { make: Phoenix Contact, ordering_code: "3064085" }
    UT-2.5-MT:  { make: Phoenix Contact, ordering_code: "3046362" }
  busbars:
    ac_safety_ground:  { tag: "AC SAFETY POWER-GROUND", description: "..." }  # tag = column B
    instrument_ground: { tag: "INSTRUMENT-GROUND", description: "..." }
  housekeeping:                        # part_ids of device records (ADR 0010)
    lamp:        { part_id: ... }
    door_switch: { part_id: ... }        # optional; omit when the lamp part includes it
    fan:         { part_id: ..., airflow_m3h: 358 }   # per fan (Q8)
    vent_filter: { part_id: ... }
    thermostat:  { part_id: ... }
    ipr_kit:     { part_id: ... }        # its device record lists relay, base, suppression, bracket
    change_over_diodes: { negative: ..., positive: ... }   # COD-1, COD-2
    socket:      { part_id: ..., rating_a: 10 }
    cable_manager: { part_id: ... }      # optional (N14): group C's cable manager rows;
    serial_cable:  { part_id: ... }      # unset: the first part of the category, and a warning

catalogue_brands:                      # optional further brand sets (ADR 0017)
  mcb:             [{ id: abb-s200m, name: ABB S200M, family: ..., make: ABB, ... }]
  aux_contact:     [{ id: abb, make: ABB, model: ..., ordering_code: ... }]
  terminal_blocks: [{ id: weidmuller, name: ..., types: { UT-16: {...}, ... } }]  # all keys
  busbars:         [{ id: copper, entries: { ac_safety_ground: {...}, ... } }]      # all keys
  housekeeping:    [{ id: rittal, lamp: {...}, fan: {...}, ... }]                   # all roles
```

### 3.4 `panels/<id>.yaml` (spec: Inputs → 2. Panel definition)

```yaml
id: psa1
generated: false                       # true when the layout (M1c) wrote this file
cabinet_number: 861-GIS01-PSA-0001
cabinet_name: "PSA Cabinet - 001"
tag_prefix: PSA1
lan: A                                 # A | B | null
sheet_name: "1"
kind: network                          # network | control | console (selects terminal defaults)
enclosure:
  make: Rawabi
  model: "..."
  ordering_code: "..."
  h_mm: 2100
  d_mm: 1000
  w_mm: 800
  base_frame: { h_mm: 100, d_mm: 950, w_mm: 750 }   # optional plinth
  cable_entry: top                     # top | side | bottom
devices:                               # group B display order
  - { part_id: FOPP-96SM, qty: 1, purpose: "L2-L3 uplink to CCR" }
  - { part_id: RST2228-L2, qty: 1 }
  - { part_id: RST2228-L1-24MM, qty: 6 }   # first_nn: 15 continues a range (A15 to A16)
  - { part_id: RST2228-EXT, qty: 1 }
  - { part_id: GW-DHPCC, qty: 1, purpose: "for Dhahran PCC connection" }
  - { part_id: FW-EXT, qty: 1 }        # alarm_on_branch_mcb: false overrides the library (M58)
port_plans:                            # per device, by part_id or tag; allocations are lists
  RST2228-L2:
    uplinks_l3: [{ count: 2, speed: 1G, media: SM }]
    downlinks:
      - { count: 6, speed: 1G, media: MM }
      - { count: 1, speed: 100M, media: MM }   # GPS clock
  RST2228-L1-24MM:
    uplinks: [{ count: 24, speed: 1G, media: MM, spare: 3 }]   # → "=24+3"
  # SEL-3555: { serial_ports: 6 }      # RTAC COM ports used (psa3)
options:
  aux_socket_a: null                   # e.g. 10 in psa2
  smoke_detector: terminals            # none | terminals | supplied (ADR 0032; true = terminals)
  housekeeping:                        # M56, ADR 0032; unset counts are the spec's kit
    fans: null                         # forced; also thermostats_forced, thermostats_natural,
    lamps: null                        #   filters
    heater: false                      # adds the library's heater part, its C branch, its strips
    hygrostat: false
    branch_ratings: {}                 # lamp | fan | thermostat | heater -> A
    socket: null                       # a library socket part; null = the catalogue's
  change_over_diodes: auto             # auto | true | false
  ventilation: auto                    # auto | forced | natural
  dc_spare_branches_per_feed: 3        # default 1
  ac_spare_branches: 1
  main_mcb_override_a: null
  ac_spare_rating_a: null              # M58; null = the largest housekeeping branch
  dc_spare_rating_a: null              # M58; null = the largest device branch
  inter_panel_terminals: 40
  terminal_overrides: {}               # e.g. { X4-DC1: 32 } where the spec gives no rule
  terminal_block_overrides: {}         # M57, ADR 0033; e.g. { X3-AC: UT-16 }
  grounding_busbars: [ac_safety_ground, instrument_ground]
document: gis01-bom                    # register key: this panel's BOM header/footer
revision:
  highlight: []                        # [{ tag: PSA1-Q1.3, columns: [D] }] → yellow (OUT-8)
```

Mirroring (spec: "What changes by panel type", last paragraph; rules in ADR 0010):

```yaml
id: psa2
mirror_of: psa1                        # copy devices, port plans, options
cabinet_number: 861-GIS01-PSA-0002
cabinet_name: "PSA Cabinet - 002"
tag_prefix: PSA2
lan: B                                 # swaps A→B and 1→2 in tags
sheet_name: "2"
options: { aux_socket_a: 10 }          # merged over the mirrored options
document: gis01-bom
```

## 4. Milestones

Each milestone is one PR, starts with failing tests, and ends with lint, mypy and
tests green. Golden values come from the spec and are listed in section 5.

### M0 — Repo, spec, plan, CI (this PR)
Scaffold, spec in `docs/spec/`, ADRs, this plan, CI with docs-only gating.
**Done when:** Ali approves the plan; CI's `ci-status` is green.

### M1 — Input models, loaders, examples, `bomgen validate`
- pydantic models for library, panels, project (section 3); YAML loader with
  relative paths, mirroring, readable errors; JSON Schema export.
- `examples/` reproducing the spec's example project, transcribed from the
  example workbook (Q1).
- Typer app with `validate`, `schema` (writes the committed JSON Schemas in
  `schemas/`) and `--version`.
- Tests: schema accept/reject cases, mirroring swaps LAN and prefix, every
  example file loads, unknown `part_id` is reported with file and path, the
  committed schemas are current, and `tests/golden/test_example_inputs.py`
  checks the example inputs against the workbook and spec values.

### M1b — Projects, substations and the sizing inputs (ADR 0012/0013)
- `project.yaml` (project info, library name/version, document register,
  defaults, substations) and `substation.yaml` (today's project settings plus
  `equipment`, `network`, `spares`, `layout`); loader resolves project →
  substations with key-by-key defaults; library `height_u`, port roles,
  `enclosure_u`; JSON Schemas; `bomgen validate` on a project or a substation.
- `examples/` becomes one project with one substation; the hand-written panels
  and every golden value stay as they are.
- Section 3 of this plan is rewritten with the new schemas (done).
- Also for M1c: `generated_panels` (identity of generated panels), equipment
  `qty`/`l2_speed`/`l2_media`, panel `generated` and device-row `first_nn`.

### M1c — Network sizing and automatic panel layout (ADR 0013)
- `engine/sizing.py` (rules R1–R4 of the design) and `engine/layout.py`
  (R5–R9): L1/L2 counts from the IED count and spares, port plans, 32U fill
  with blank space, A/B streams, common devices spread, overrides and removals.
- `bomgen layout`; `bomgen build` runs it first unless `--no-layout`; generated
  `panels/*.yaml` with a `generated` header; check-report lines for port
  demand, panel fill, stale overrides and the IED count.
- The layout takes over a substation's `panels` list only once one of its files
  is `generated: true` (written by `bomgen layout`); until then `build` uses the
  hand-written panels as they are, which keeps the spec example and its goldens.
- The layout reports loose material whose `host_panel` or `fed_from` names a
  panel the layout no longer writes, and warns (`replaced-panel`) for each
  hand-written file still listed in `panels` that it replaces.
- `bomgen layout` (default folder) rewrites the `panels:` list to the files it
  wrote, keeping the file's comments, deletes generated files it no longer
  writes, and names hand-written files that left the list.
- Removed units are taken out before sizing the L2 switches: L1 links and
  equipment `l2_ports` (per entry, as R2 counts them) come from the kept units of
  each side, so their SFPs go too. A side whose kept L1 switches cannot carry
  the IEDs, or whose kept L2 switches cannot carry the demand, is a
  `port-capacity` error.
- A move to the next one or two panel numbers opens a new pair; a farther one is
  `unknown-panel`. A `pair` move on an entry without A/B units is a stale override.
- `bomgen build` prints layout warnings to stderr and stops with the whole
  report on errors; these lines join the M7 check report.
- After a layout, the annunciator's change-over diodes are fed from panel 001
  (side A), Ali's answer. `examples/` keeps psa3 for the hand-written goldens;
  the layout golden feeds the annunciator from psa1 through its input fixture.
- Golden R10: the example substation's generated panels in
  `tests/golden/layout/`, confirmed by Ali on 2026-10-28 (3 L1 switches per
  side from the rules, not the spec example's 6).
- Starts when M1b is on main.

### M2 — BOM groups A–D
- Steps 1, 2, 3, 5: enclosure row, group B units and tags (range tags, LAN/level
  tokens, gateway numbering, FOPP tag), kit children and loose items, SFPs per
  host switch from port plans (`=24+3` formula quantities), cable managers,
  RTAC serial cables, housekeeping kit with ventilation taken from the panel
  option (auto arrives in M4).
- Tests: one per rule in "Tag naming conventions" and "Network accessories
  (group C)"; golden group A–D rows for all four cabinets.
- Delivered in M2: `models/bom.py` (`BuildResult`, `PanelBom`, `LooseTable`,
  `BomLine`, `QtySum`) and `engine/` modules `tags`, `units`, `items`, `enclosure`,
  `kits`, `network`, `housekeeping`, `pipeline` (`build(loaded) -> BuildResult`).
  Output model and the SFP, cable-manager and housekeeping rules: ADR 0014. Golden
  rows in `tests/golden/expected_groups_a_d.py`.

### M3 — BOM groups E–H, HWIO, assembly
- Steps 6–11: AC distribution, DC distribution (branch numbering in group B
  order, spares, QCOD, aux contacts, mains from ΣQ), terminal strips, grounding,
  HWIO per row and per panel, ordering with separators, SR.NO, parent/child merges.
- Tests: one per rule in "Derivation rules" (DC, AC, breaker part numbers,
  terminal block table, HWIO); golden: Q1.1–Q1.13, CINC/Q1/Q2 ratings, every
  terminal quantity in the table, HWIO totals 17/17/6, SR.NO 1…71 on cabinet 001.
- Delivered in M3: `engine/` modules `mcb`, `ac_dist`, `dc_dist`, `terminals`
  (fixed strips by panel kind, plan Q6, and the devices' own strips), `grounding`,
  `assemble` (revision marks); `pipeline.build` now runs steps 1–3 and 5–11 in two
  passes, groups A–F of every panel first, because XDIN defaults to the
  substation's HWIO total. Tags honour `first_nn` (ADR 0013). Rules the spec states
  only by example: plan Q34 and ADR 0014. Golden rows in
  `tests/golden/expected_groups_e_h.py`.

### M4 — Power and heat engine
- Step 4 in full: PowerLines (DC/AC/external blocks), sizing columns N–R,
  block totals with margin, HeatLines, forced-vent airflow, natural-convection
  ΔT, combined line-up check, automatic ventilation choice feeding groups D/E/G.
- Tests: formulas from "Power Consumption sheet" and "Heat Dissipation and Heat
  Calculations sheets"; golden 2,177.5 W DC, 1,090.3 W AC, 3,267.8 W total;
  391/391/172 m³/h vs 716; Σ 954.8 vs 2,148 m³/h; WS A = 4.848 m², ΔT = 6.96 °C.
- Delivered in M4: `models/calc.py` (`PowerConsumption`, `HeatResult` and their
  parts, each power line pointing at its BOM row by `LineRef`; `OutputModel` moved
  to `models/output.py`), `engine/power.py`, `engine/thermal.py`. `BuildResult`
  gains `power` and `heat`. Ventilation `auto` follows the Q4 default: the natural
  rise of every powered part except fans, filters and thermostats decides, before
  groups D, E and G are built. The forced check compares each cabinet with the fan
  pair (2 × `fan.airflow_m3h`, Q8); the line-up check covers the fan-ventilated
  cabinets. Cable managers keep the M2 rule until M1c's layout gives a count for
  generated panels (Q32). The choice does not test the fans' throughput against
  the required airflow; each cabinet's `forced.passes` carries that result for the
  check report (step 15, M7).

### M5 — Sheet models with live formulas
- Steps 12–13: BOM sheet (incl. loose-material table), Power Consumption,
  Heat Dissipation, Heat Calculations as `SheetModel`s with formulas built from
  resolved addresses; page header/footer per sheet.
- Tests: every OUT-5 formula present at the right cell and pointing at the right
  source row; evaluating the formulas (Q15) gives the M4 numbers; header/footer
  strings per "Output requirements".
- Delivered in M5: `bomgen.sheets` (`build_workbook(loaded, result, logo=)`
  returns the `WorkbookModel`; one module per sheet, shared `styles` and `grid`).
  Layout decisions are in `docs/superpowers/plans/2026-10-28-m5-sheet-models.md`.
  Calculation-sheet header size comes from the top margin and print scale (Q11,
  at most 20 pt). The header logo is passed in resolved; the loader resolves
  `project.logo` against the project folder and reports a missing file. `tests/golden/test_workbook.py` evaluates every
  formula with pycel (Q15).

### M6 — Excel writer
- Step 14: XlsxWriter translation of sheet models: fonts, fills, borders,
  widths, heights, merges, number formats, hidden column H, print setup
  (A4, orientation, fit/scale, margins, print area, repeat rows 1:2,
  page-break preview), header logo, full recalculation on load.
- Tests reopen the file with openpyxl and assert formulas, styles, merges, print
  settings, header/footer strings; check the zip holds the header image; check
  no `.xlsx` lands in the repo.
- Delivered in M6: `bomgen.models.sheet` (`WorkbookModel` → `SheetModel` with
  `Cell` value or `Formula`, `CellStyle`, `Merge`, column/row formats,
  `PrintSetup`, `HeaderFooter` zones of runs plus an optional picture) and
  `bomgen.writer.write_workbook(model, path)`. Styles are concrete `CellStyle`
  values; the named styles of "Formatting" (the plan's style tokens) are M5's
  `sheets/styles.py`. Model units follow the spec: widths as Excel shows them,
  heights in points, margins in cm, 1-based rows and columns. Problems XlsxWriter
  would only warn about (header over 255 characters, truncated text, missing or
  unreadable logo) raise `WriterError` and leave no file. Plan:
  `docs/superpowers/plans/2026-10-28-m6-excel-writer.md`.

### M7 — Check report, revision highlighting, CLI polish, docs
- Step 15 check report (SFPs vs port plans, mains vs ΣQ, airflow vs required,
  DI capacity vs HWIO) as text and JSON; non-zero exit on failures.
- OUT-8 yellow highlighting from panel `revision.highlight` and/or a comparison
  with the previous issue (Q10).
- `bomgen build` final options (`--out`, `--compare`), README usage, example
  walkthrough. *`--sheet-name` dropped (2026-10-28):* sheet names come from the
  inputs (each panel's `sheet_name`, the substation's `output.sheet_names`).

*Engine half delivered (ADR 0016):* `bomgen.checks.check_report(loaded,
result)` with `library_check`, `render_text`, `render_json` and `report.failed` for
the exit code; `bomgen.revision.read_previous_issue(path)` and
`compare_with_previous(result, previous)` mark changed cells and list the changes
(`render_revisions`). `BuildResult.mains` carries each panel's ΣQ, rating and rule
rating. ΣQ is now the cabinet's own DC loads, without loose loads it feeds through a
QCOD. They are wired into `bomgen build` and `--compare` (#62); M7 is done.

### M8 — Library update packages
Ali wants the device library updated on every installed copy by sharing an
update package (ADR 0008).
- `.bomlib` package format: a zip holding `manifest.json` (library name,
  version, schema version, minimum app version, release notes, SHA-256 of
  each file) plus `library.yaml` and any assets.
- Installed library store per Windows user under
  `%LOCALAPPDATA%\bomgen\libraries\<name>\<version>\`, with an
  `active` pointer and the previous versions kept for rollback.
- CLI: `bomgen library pack`, `bomgen library import <file.bomlib>`,
  `bomgen library list`, `bomgen library rollback`. Import validates the
  manifest, checksums and schema, shows added / changed / removed parts, and
  refuses downgrades unless forced.
- Projects record the library name and version they were built with; the
  check report warns when a project is rebuilt against a different version.
- `pack --add <dir>` carries extra directories such as `data/device-db/`;
  `import --dry-run` shows the diff without installing (the M10 import screen
  previews the same way).
- Tests: pack/import round-trip, corrupted or tampered package rejected,
  schema-version mismatch rejected, diff summary, rollback.
- Delivered in M8: `bomgen.library_store`, registered as `bomgen library ...`.
  `import` (and `import --dry-run`) validate the package's library with
  `bomgen.io.loader.load_library`, so a schema-invalid library is never
  installed. Recording the library name and version in projects needs the
  project model and the check report, so M7 wires `library_mismatch()` into the
  check report. Refusals carry a `RefusalKind` for the M10 import screen.

### M8b — `.bomproj` export, import and backup (ADR 0012)
- `bomgen project export <project.yaml> [-o file]`, `import <file.bomproj>
  [--workspace dir] [--force]` and `backup <project.yaml>`; public functions
  `export_project`, `import_project`, `backup_project` and `default_workspace` in
  `bomgen.project_store`.
- A `.bomproj` is a zip of the project folder without any `out/` folder, the
  top-level `Backups/` folder, `.git/` and `*.bomproj` files, plus
  `manifest.json` (format version, project id, library name and version, app
  version, SHA-256 per file). The project id and library are read from
  `project.yaml` (`project.id`, `library.name`, `library.version`) as plain
  YAML, so M8b does not wait for the M1b models. Symlinks are never followed.
- The zip container, path and case checks, size cap and checksums are shared
  with `.bomlib` in `bomgen.bundle`; `.bomlib` behaviour did not change.
- Workspace: `BOMGEN_WORKSPACE`, else `Documents\BOM Generator`; a project
  lives in `<workspace>\<id>\`.
- Import verifies every checksum and path before writing. An existing project
  id is refused (`RefusalKind.PROJECT_EXISTS`) unless `--force`; a forced import
  saves the old project to its `Backups/`, keeps its `Backups/` and `out/`
  folders, replaces everything else, and restores the old project if the swap
  fails. Backups are `Backups/<id>-<YYYYMMDD-HHMMSS>.bomproj` and never
  overwrite one another.
- Import compares the manifest's library with the active one and returns a
  `library_note` saying how the library differs and a `library_hint` with the
  command: `bomgen library import <name>-<ver>.bomlib`, or `bomgen library
  rollback --to` when that version is installed but not active (resolves Q21).
  The CLI prints `note: ...` and `hint: ...`.
- Import also keeps `.git/` and `__pycache__/` folders (never packed), and
  refuses a package that holds `out/`, `.git/` or a top-level `Backups/`.
  A leftover `.replaced-<id>` folder in the workspace (Windows file locks) holds
  the previous project and is safe to delete once the new one looks right.
- Sharing the container made `pack --add` and `.bomproj` skip symlinks, where
  the first `.bomlib` code followed them; library names now also refuse
  Windows device names such as `con`.
- A `.bomlib` given to `project import` (and the reverse) gets a one-line
  explanation.
- The id and library are still read as plain YAML on purpose, not through the
  M1b `Project` model: a backup or export must work on a project the model would
  reject (a half-edited file). A test checks that the plain read agrees with the
  model on the example project.
- Device-database records in a `.bomlib` (follow-up for the Library screens,
  amendment to ADR 0008): `pack --add data/device-db` carries the records in a
  `device-db/` folder, validated at pack time; import extracts it; and
  `bomgen.library_store.load_device_records(store, name, version)` returns
  `dict[part_id, DeviceRecord]` (`{}` when absent).
- Dry-runs and backups for the UI (follow-up to M8b):
  Follow-up for the "What the app needs from the engine" rows. Nothing here changes
  how a package is built or installed.
  - Each dry-run returns a list of `Check(id, label, status, detail, kind)` in
    `bomgen.bundle.checks`; `status` is `ok`, `warning`, `failed` or `skipped`, and
    `kind` is the `RefusalKind` of a failed check. A failed check skips every check
    after it (`signature` always reads `skipped`), and the preview never raises for a bad package and writes nothing.
    `can_import` is true when no check failed.
  - `bomgen.library_store.preview_library_import(package, *, force=False, store=None)`
    returns `LibraryImportPreview(checks, manifest, files, previous, diff, can_import)`.
    Checks in order: `package`, `paths`, `size`, `manifest` (`INCOMPATIBLE` for
    a newer format, schema or app version, else `INVALID_PACKAGE`), `files`,
    `checksums`, `library`, `validation` (the build's loader), `version` (`DOWNGRADE` or
    `ALREADY_INSTALLED` fail, and become warnings with `force`), `signature`
    (always `skipped`: packages carry checksums only, plan Q18).
  - `bomgen.project_store.preview_project_import(package, *, workspace=None,
    store=None)` returns `ProjectImportPreview(checks, manifest, files, project_id,
    target_dir, exists, library_note, library_hint, suggested_id, can_import)`. Checks: the six above, then
    `identity` (manifest and `project.yaml` agree), `contents` (no build output),
    `name` (a warning when the project exists: import replaces it after a backup)
    and `library` (a warning carrying the `library_note`; the command is in
    `library_hint`).
  - Keep both: `import_project(..., rename_to=<id>)` imports under a new id
    (see the ADR 0012 amendment); the preview's `suggested_id` is a free id when
    the project exists.
  - Messages describe the state and never give a command. A command-line
    remedy is in `LibraryPackageError.hint` (and `library_hint`), which the CLI
    prints as `hint: ...` and the app can ignore or word its own way.
  - `bomgen.project_store.list_backups(project_file)` lists `Backups/` newest first
    as `BackupInfo(path, saved, size, project_id, library_name, library_version,
    file_count, problem)`, reading manifests only. A damaged file is listed with
    `problem` set. `restore_backup(backup)` is the forced import into the backup's
    own project, with the safety backup of the current state. Review it first with
    `preview_backup_restore(backup)`: a `ProjectImportPreview` whose first two checks,
    `location` (the file is in `<project>/Backups/`) and `folder` (its manifest names
    that project), are `restore_backup`'s two refusals, followed by the normal import
    checks; a failure skips every check after it.
  - Still open: "projects built with it" has no data source until M1b records the
    library on the project, and `InstalledLibrary.problem` needs wording from the UI design.

### M9 — UI design with impeccable
Use the `impeccable` skill to design the screens and elements: open or create a
project, edit panels and project settings, browse the installed device library
and import an update package, validate with readable errors, preview BOM groups
and the check report, build and save the .xlsx. Deliverables in `docs/ui/`:
- design tokens (colour, type, spacing, radius, elevation) in `tokens.json`
  (W3C design-tokens style);
- component specs (states, sizes, behaviour, accessibility notes) and screen
  layouts with the user flows;
- a clickable HTML/CSS prototype. With the desktop stack in ADR 0007 this
  prototype is the starting point of the real UI, not a throwaway.
Finish with an impeccable critique pass and Ali's review.

Status: accepted as a prototype (#8); design rework for projects/substations and the
panels board follows (`docs/ui/README.md`). ADR 0011 stays; critique pass results are in the README.

### M10 — Windows desktop app
Build the approved design as a Windows desktop app (ADR 0007): the M9 HTML/CSS
UI rendered in a native window with `pywebview` (Microsoft Edge WebView2),
calling `bomgen` in-process through a small Python API. No browser, no local
server port, works offline. The business rules stay in the engine. Ends with an
impeccable polish/audit pass against the M9 design.

Delivered in small PRs, one screen group each (ADR 0015 for the bridge):

- **M10a shell:** the M9 prototype in `src/bomgen/app/ui/`, `bomgen.app.window.run_window`
  (the launcher's one call), `bomgen.app.api.Api` with `app_info`
  (version, the `.bomproj` the app was opened with, workspace, installed libraries),
  `ui/bridge.js`. pywebview is the `app` extra. `run_window` refuses to open when
  the UI files or (on Windows) the WebView2 Runtime are missing. Screens still show
  the prototype's example project and data; their tables are marked "not connected
  yet". The launcher wiring adds `bomgen/app/ui` to `packaging/bomgen.spec`
  (`collect_data_files("bomgen.app")`), which `collect_submodules` does not cover.
- **M10b:** Home, Project, Library and Backup and share on `bomgen.library_store` and
  `bomgen.project_store`, in two PRs. Library first: `library_overview` (the active
  library's devices joined to the device-database records it ships, through
  `load_device_records`; a damaged database is reported and the devices still show),
  `library_versions`, `preview_library_import`, `import_library`,
  `activate_library_version` and `choose_file` (the native open dialog). Refusals are
  read from the first failed check's `RefusalKind`; downgrade and reinstall offer the
  force checkbox, which runs the review again with `force`. `index.html` carries a
  Content-Security-Policy (`default-src 'none'`, scripts, styles and fonts from the UI
  folder only); `script-src` needs `'unsafe-eval'` because pywebview's injected
  `api.js` builds the API stubs with `new Function`.
  Projects second (`bomgen.app.projects`): `list_projects` (the workspace's
  `*/project.yaml` plus folders opened from elsewhere, remembered in
  `recent-projects.json` in the app home, `BOMGEN_APP_HOME` or `%LOCALAPPDATA%\bomgen\app`), `open_project`,
  `choose_project_folder`, `export_project` (native save dialog), `backup_project`,
  `list_backups`, `preview_project_import`/`import_project`,
  `preview_backup_restore`/`restore_backup` and `show_in_folder`. A project's status is
  the loader's error count, else "Library out of date" when the recorded library differs
  from the active one. The Project page was read-only at first: New project, New substation,
  Create from this and editing the overview, documents and defaults needed project
  writers, which M17 added. An import that clashes offers Replace (backed up first), Keep both (imported
  under the preview's `suggested_id` through `import_project(rename_to=)`, #53) or
  Cancel. The restore review runs `preview_backup_restore` (#59), so a backup outside its
  project's Backups folder shows as a failed check. The installed-versions table counts the
  projects built with each version. Until M10c the substation screens of a real project
  kept the example data under a "not connected yet" banner.
- **M10c:** Substation settings, Network and Panels after M1b and M1c. First the
  read side on the M1b models (`bomgen.app.substations`, `open_substation`): Settings
  (general, the calculation sheets' register documents, output file name and its
  result, the ten constants and the spares with the project default and a "Changed
  from" mark for the keys the substation writes, loose material, the YAML with its
  located problems) and Network's inputs (field network, equipment checked against the
  library, spares). Read-only until substation writers exist. Then the L1 ranking, the
  Result card and the Panels board (`bomgen.app.network`, `substation_layout`) on M1c's
  `layout_preview` of the substation as written: the `NetworkPlan` per side, the L1
  candidates in the engine's order (the pinned or picked one marked; usable ports
  rather than spare ports, which the engine does not give), and per generated panel
  its units with height, cable manager, U used and free, blank plates, DIN-rail count
  and a mark on units an override placed away from the automatic fill, plus the layout
  issues. For hand-written panels the board shows what the layout would write. Moves,
  deletions, pins and the panel editor wait for the substation writers.
- **M10d:** Checks, Preview and Build after M4, M5 and M7. First Checks and Build
  (`bomgen.app.output`): `run_checks` gives the substation's located problems (errors,
  plus the library-version note as a warning) and, when the files load, the M7 check
  report; `build_target` the file name from the pattern, the default folder
  (`<substation>/out`), the sheet names, library and revision; `build_workbook` runs the
  steps of `bomgen build` (engine, sheets, the optional comparison with a previous issue,
  the workbook and its `.checks.json`) and refuses `has_errors`, `file_exists` (the page
  asks before replacing), `file_open` (another program holds the file), `bad_name`,
  `bad_folder` (no folder, or not an absolute one), `bad_previous`, `engine` and `write`.
  `open_file` opens a workbook the app wrote. The build is one call, so the page shows
  one busy state rather than four named stages. Then Preview (`bomgen.app.preview`):
  `preview_substation` gives each panel sheet's rows (SR numbers, tag spans, separator
  rows, `24+3` quantities, HWIO, loose material under its host panel) and the Power
  Consumption, Heat Dissipation and Heat Calculations values from the engine's build
  result, or the reason there is nothing to show. The "Show revised cells" toggle is
  left out: cells are marked only by Build's comparison with a previous issue.
  Checks, Build and Preview re-lay out generated panels with M1c's `with_layout`, as
  `bomgen build` does: layout errors are located problems that block Build and Preview,
  warnings show in Checks.
- **M10e:** the impeccable polish pass. First round from the ranked findings
  (`m10e-polish-findings.md` in the project files): a compact Panels board header, equal
  twin columns, one "not available yet" line under every page's subtitle, an opacity pulse
  for the busy Build bar (the detector's marquee), a neutral "Partial" badge, and smaller
  fixes on the project, Library, Preview, Build, Network and Home screens. Done (#81);
  the departures the built app made from the design are recorded in `docs/ui/` (#82).

Status: done (M10a–M10e, #28 to #82). The app was read-only on projects and substations
until M17 added the writers and M32 the panel editor. It now creates projects and substations,
edits their settings, documents and defaults, and the Panels board moves, deletes and pins.

### M11 — Windows installer and releases
- Freeze the app with PyInstaller (one folder) and wrap it in an Inno Setup
  installer: per-user install (no admin rights), Start-menu shortcut,
  uninstaller, `.bomlib` file association so double-clicking an update
  package imports it, and a bundled default library.
- GitHub Actions job on `windows-latest` builds the installer when a version
  bump reaches main (or a version tag is pushed), tags the tested commit and
  attaches `bomgen-setup-<version>.exe` and the default `.bomlib` to a GitHub
  Release, so sharing is one download link.
- Code-sign the installer if a certificate is available (Q19), otherwise
  document the SmartScreen "More info → Run anyway" step.
- Tests: smoke test that the frozen app starts and builds the example
  workbook on the Windows runner.

*Built early (ADR 0009):* the installer pipeline landed before M1, M8 and M10.
`bomgen.app.launcher` runs the real CLI (`bomgen.cli`), imports a double-clicked
`.bomlib` through `bomgen.library_store`, and opens `bomgen.app.window` (M10)
for a plain start or a `.bomproj` file; the spec bundles the UI folder and
pywebview. The release workflow installs, checks and uninstalls the installer
on the runner, opens a `.bomlib` with the installed app, and starts the frozen
window, and runs `bomgen validate` and `bomgen build` on `examples/project.yaml`
from the frozen and the installed CLI, asserting the printed workbook exists. The
default library is bundled: the workflow packs `out/default.bomlib`, the installer
ships it, and the first start imports it into an empty library store (smoke-tested,
including that a reinstall leaves the store unchanged).
Releases start from main (ADR 0009, amended): merging a PR that bumps the version
and adds its `CHANGELOG.md` section builds, tags and publishes in one run, so no
one pushes a tag; the steps are in `packaging/README.md`.
The app icon comes with the M9 design (`packaging/icons/bomgen.ico`).

### M12–M18 — Next version (v0.2)

Ali's feedback on v0.1.0, point by point, is in [`backlog.md`](backlog.md). Each
milestone below is one PR (or one PR per area where two areas share it), and its
section's details are written when the work starts.

- **M12 — Cable managers as the gap .** Backlog point 8. The one-blank-plate gap is only
  between two active devices. A cable manager is a passive plate and sits directly against
  the next device, so a block that ends in a cable manager needs no blank plate after it.
  This amends ADR 0013's R5. The layout goldens change as Ali directed.
- **M13 — Library model for alternatives and catalogue brands (ADR 0017).** Backlog points
  1–3. Alternatives become library parts linked by an alternative-group key. Catalogue
  entries (MCBs, auxiliary contact, terminal blocks, busbars, housekeeping parts) get the
  same treatment, so a project can pick another brand. Devices gain the electrical fields
  that M15's MCB sizing needs, such as inrush current, and MCB catalogues gain their trip
  curve.
  *Details:*
  - Devices gain `alt_group`, `tier`, `inrush_a` and `inrush_ms`.
  - The MCB catalogue gains `trip_curve`, the AC and DC magnetic multiples, `dc_rating_v`,
    and `codes` as an alternative to `code_pattern`.
  - `catalogue_brands` holds further brand sets, and `catalogue_choice` on the project
    defaults or a substation picks one. The loader resolves each substation's
    catalogues, so the engine is unchanged.
  - New constants are `min_branch_mcb_a` and `inrush_min_ms`.
  - The example builds byte-identical apart from the workbook's timestamps.
  - Sections 3.1–3.3 show the keys.
- **M14 — Library data.** Backlog points 2–3. Every alternative in `data/device-db/`
  becomes a full library part with its datasheet electrical data, and the catalogues get
  their alternative brands. The default library becomes psa-devices 1.1.0.
- **M15 — Branch MCB sizing from device data (ADR 0019).** Backlog point 3. Ali's rule (Q35): the
  smallest catalogue MCB ≥ 1.3 × running current, ≥ inrush ÷ magnetic trip multiple, and ≥ 2 A.
  `dc_dist.branch_sizing` sizes every Q1.n, Q2.n and QCOD-n by it; an inrush counts when it
  lasts at least `inrush_min_ms` or its duration is unknown, and DC loads divide by the
  set's DC multiple where given. The device field `min_branch_mcb_a` is deprecated in
  favour of the design constant. `BuildResult.branch_mcbs` carries each sizing and the
  check report prints one `branch_mcb` line per MCB.
- **M16 — Library editing and CSV exchange (store and CSV, ADR 0018; app;
  design).** Backlog points 1 and 10. Add and edit devices and catalogue entries, saved as
  a new local library version. Export and import the library as CSV, with alternatives
  linked by their group key. The Library screen gets catalogue tabs and an alternatives
  list for comparing devices. Store side (`library_store`, after M13 is on main): the
  `export_csv`, `preview_csv_import` and `import_csv` functions with the dry-run checks of
  ADR 0018; an edit service (add, edit or delete a device or catalogue entry, validated
  against the model) that saves a new local version and keeps the old one for rollback; and
  the `.bomlib` export of an edited library as the backup. Import and edit share one
  save-a-new-local-version function. The tests include the round trip
  (library, CSV, library is equal).
  The store functions: `save_local_version`, `save_edits` (edit operations by path),
  `check_field`, `export_csv` / `preview_csv_import` / `import_csv`, and
  `LibraryStore.export_package` (the backup), with `bomgen library export`, `export-csv` and
  `import-csv` on the command line.
- **M17 — Project and substation editing (writers, app, design).** Backlog points
  4, 7 and 9. Writers round-trip projects, substations and panels. The app creates projects
  and substations from scratch, every settings field is editable, and the Panels board gets
  drag and drop, pins and the panel editor. YAML and `.bomproj` files are then for import,
  export and backup only.
  *Details (writers, ADR 0021):*
  - The writers round-trip with ruamel.yaml, keeping the files' comments and style.
  - Each writer checks the edited project before writing, writes nothing when the edit
    causes a problem, and returns the problems and the new layout preview.
  - M17a covers the generated-panel editor and the board: enclosure, document, options
    for every panel or one panel, port plans, and `layout.overrides` and `removed`.
  - M17b covers hand-written panel files.
  - M17c covers field writers for project and substation settings, list rows, the
    register's used-by list, per-field validation, confirming `ASSUMED` values and file
    fingerprints.
  - M17d covers create, rename and delete of projects and substations.
- **M18 — Loose material (model, engine, sheet, editor).** Backlog point 6.
  Each substation has its own editable loose-material list, on its own "Loose Material"
  sheet (Q36, ADR 0020) and in Preview.
  - Sheet side (ADR 0020): the table moves off the WS console sheet onto its own
    "Loose Material" sheet (`output.sheet_names.loose_material`), placed after the cabinet
    BOMs and before Power Consumption. It uses the panel BOM layout, print setup and
    header, and its header and footer come from `host_panel`'s document. External Equipment
    references follow it. Revision comparison reads the new sheet and falls back to the
    host sheet's second table for older issues.
  - Model side (ADR 0022): a loose item is a library part or free text (`description`
    in place of `part_id`, with no `children` or `fed_from`). A free-text row prints its
    description with make, model and ordering code left empty. `io/loose_edit.py` adds,
    replaces, removes and moves items, sets `host_panel`, and validates an item by field.

### M19–M24 — Part picking, panel priority and preview

Ali's request "Replace network section with part picking" (2026-10-31). The design is
[`superpowers/specs/2026-10-31-part-picking-design.md`](superpowers/specs/2026-10-31-part-picking-design.md);
its section 8 is the milestone table. Each milestone is one PR, and Ali's answers are Q42–Q50.

- **M19 — Panels board drag and drop fix.** *Done (#238).* Pointer-event drag in place of HTML5 drag and drop,
  a Windows reproduction, and a "Lay out panels" button for hand-written panels. Independent of
  the rest, so it ships first. Plan:
  [`superpowers/plans/2026-10-31-m19-panels-drag.md`](superpowers/plans/2026-10-31-m19-panels-drag.md).
- **M20 — Part overrides and derived parts (ADR 0024).** *Done (#239).* `Equipment.ordering_code`, `overrides`
  and `sfp`, the new roles and categories, `defaults.layout`, derived parts in the loader,
  schemas and the spec update. The golden test is unchanged. Plan:
  [`superpowers/plans/2026-10-31-m20-part-overrides.md`](superpowers/plans/2026-10-31-m20-part-overrides.md).
- **M21 — Panel priority and waist-height placement.** *Done (#241).* `engine/layout.py` stacks each panel by
  priority and places KVM and console screens at waist height; amends ADR 0013; the layout
  preview gives a top U per unit.
- **M22 — Parts page and device preview design.** *Done (#240).* Component specs and prototype in `docs/ui/` for
  both screens (the new step is called **Device preview**, so the rail does not have two "Preview"
  items), made with the impeccable skill (CLAUDE.md "UI work"). Plan:
  [`superpowers/plans/2026-10-31-m22-parts-and-device-preview-design.md`](superpowers/plans/2026-10-31-m22-parts-and-device-preview-design.md).
- **M23 — Parts page in the app.** *Done (#244).* Replaces the Network page; writers for the
  new fields and the cable manager switch. Plan:
  [`superpowers/plans/2026-10-31-m23-parts-page.md`](superpowers/plans/2026-10-31-m23-parts-page.md).
  Follow-ups from A1's review, *done*: rows collapse to one line at 20 or more (components.md "Part
  row"), and the Device picker replaces the part select when a category has more than 12 parts.
- **M24 — Device preview page.** *Done (engine #245, app #247).* Engine API for per-unit MCBs and
  positions, the device table, and the panel elevation with dragging. Plan:
  [`superpowers/plans/2026-10-31-m24-device-preview-engine.md`](superpowers/plans/2026-10-31-m24-device-preview-engine.md).
- **M25 — AC branch MCB per VAC device.** *Done (engine #248, app #252).* One group E branch per VAC unit after the socket, sized
  like the DC branches; CINC carries them (ADR 0025, Q52). Plan:
  [`superpowers/plans/2026-10-31-m25-ac-device-branches.md`](superpowers/plans/2026-10-31-m25-ac-device-branches.md).
- **M26 — Device nameplates.** *Done (engine #253, app #256).* One nameplate row per panel (its tagged group B units, last in group
  H) and a Nameplates sheet with every plate's text (ADR 0026, Q53). Plan:
  [`superpowers/plans/2026-10-31-m26-device-nameplates.md`](superpowers/plans/2026-10-31-m26-device-nameplates.md).
- **M27 — A new project works from creation to Build.** *Done (#272).* The device preview on a
  blank substation, panels laid out when its first parts are saved, Checks and Build saying what
  is missing and counting the same warnings, a device's own loose items without a loose material
  block, and the XIP strip on new panels (audit 2026-10-31: APP-1, ALI-3, APP-8, APP-12, ENG-2,
  APP-11, ENG-9).
- **M28 — Library data in the shipped library.** *Done (#270, #271, #275; return list #277).*
  v2 of the contractor's library; psa-devices 1.8.0 (FortiGate 600F/601F, Hager NCN DC rating)
  and 1.9.0 (Q29 through build overrides, NAP-K55 at 0U, Purdue levels for the contractor
  switches, gateway tags without the example's `DHPCC`) (audit 2026-10-31: APP-2, APP-10, ALI-1,
  ALI-2, ALI-10, ALI-11, DOC-4).
- **M29 — Unsaved changes and copy.** *Done (#274).* Leaving Parts, Settings or the project
  Overview with unsaved changes asks first, plus the audit's copy and polish points (audit
  2026-10-31: APP-6, APP-13 to APP-15, APP-18, APP-19).
- **M32 — The panel editor.** *Done (design #279, generated panels #281, hand-written panels
  #282).* Each panel opens an editor for its devices, enclosure, options, ports and document; the
  Panels header has Undo and Reset to automatic; a located problem opens where it is (audit
  2026-10-31: APP-3, APP-4, APP-7, DOC-1, DOC-2).
- **M33 — Sheet consistency.** AC loose loads are reported, the steel-coefficient box and the nameplate row are laid out per
  the spec, and the audit's untested rules get tests (audit 2026-10-31: ENG-7, ENG-8, ENG-12 to
  ENG-15). ENG-4 and ENG-5 were built under ADR 0028, which Ali rejected on 2026-11-01: Power
  Consumption keeps the spec's formulas (P = ⌈O⌉, V = 125/230). Plan:
  [`superpowers/plans/2026-10-31-m33-sheet-consistency.md`](superpowers/plans/2026-10-31-m33-sheet-consistency.md).
- **M34 — Larger fans for hot cabinets.** A forced cabinet keeps two fans and steps up to the
  smallest of the catalogue's `larger_fans` whose pair moves its required airflow (ADR 0029,
  accepted by Ali 2026-11-01; audit 2026-10-31, ENG-6). Plan:
  [`superpowers/plans/2026-10-31-m34-larger-fans.md`](superpowers/plans/2026-10-31-m34-larger-fans.md).
- **M31 — Port plan inputs for a fresh project.** Parts row inputs for the L2 link and the RTAC
  COM ports (app, #283), seeded by library category when a row is added or its part changes,
  and an `l2_link` check (audit 2026-10-31, ENG-3). Design:
  [`superpowers/specs/2026-10-31-m31-port-plan-inputs-design.md`](superpowers/specs/2026-10-31-m31-port-plan-inputs-design.md).
- **M30 — Device tags.** Every group B device with a level is tagged
  `<PANEL>-<LEVEL>-<TYPE>-<SIDE><NN>` (plate L2_GPS_A01). Gateway, GPS, RTAC and workstation
  parts are L2 (psa-devices 1.10.0). The workstation roles give OWS, EWS and SRV. A
  `duplicate_tag` check fails a shared tag (ADR 0030, accepted by Ali 2026-11-01; audit 2026-10-31, ENG-1, APP-9,
  ALI-16; Q56 to Q60).
- **M35 — Auto-layout rules in the spec.** *Done (#298).* The generator spec gains the auto-layout rules (32U
  and overflow to a new panel, the A/B split, priority order, waist height and rack start) from
  ADR 0013 and M21 (audit 2026-10-31, ALI-14; backlog point 9). Docs only.
- **M36 — Library catalogue brands in the app.** *Done (#301).* The Library Catalogues tab lists every brand set
  and edits it, as the UI design shows (audit 2026-10-31, APP-20).
- **M37 — Settings YAML and defaults.** YAML edits on Settings can be applied, and the constants
  table shows each default (audit 2026-10-31, APP-21, APP-22).
  *Done (#303).* Apply refuses a text that changes keys with no Settings field (network, equipment and
  the like) and names them; those are edited on their own pages. "Default" on unchanged rows
  follows screens.md "Settings" and the audit, replacing polish-v02 item 13.
- **M38 — Add a device and the rail.** *Done (#304).* Add a device offers a monitor and a peripheral, and the rail
  shows "Not set up"; the generated-panel template can be edited in the app if it still can't be
  (audit 2026-10-31, APP-23, APP-24, ALI-5, ALI-13).
- **M39 — Desktop conveniences.** *Done (#306).* File changed on disk, restore a deleted project, F6 and Ctrl+O,
  library version prompts and Go to field, as the UI design shows (audit 2026-10-31, APP-25 to
  APP-29).
- **M40 — The unset DC MCB choice is derived.** *Done (#299).* The resolved library stores `mcb_dc` only when it
  is written, keeping ADR 0023 point 2; no output changes (handoff NEXT section 6).
- **M41 — Alternatives' power and inputs.** *Done (#300, #302, #305; psa-devices 1.13.0).* The M14 generator moves into
  `data/device-db/tools/`; findings 30 and 31 get sourced power figures and `di_inputs`; the newly
  powered tiers join the shipped library (handoff NEXT section 7).
- **M42 — Cited inrush for the shipped library.** *Done (#307).* No datasheet publishes an inrush figure for the
  parts that have none, so the device-db records say `inrush_basis: not_given` with the sources
  searched and branches stay sized from running current and the 2 A floor; finding 32 in
  `docs/device-db-findings.md` records it (audit 2026-10-31, ALI-9).
- **M43 — Alternatives describe themselves.** *Done (#308).* Each alternative whose inherited description
  contradicts its own ports, power, supply, input count or name gets its own
  `description_template` from its device-db tier, as an override in `data/library/additions.yaml`;
  a figure the tier does not give is left out. A test checks every alternative's description
  against its data. psa-devices 1.14.0; originals unchanged.
- **M44 — Tags for the contractor's networked parts.** *Done (#310).* The Cisco, SEL and RUGGEDCOM switches get
  `tag_type: ESW`, the eight FortiGates `EXT` and `FW` as FGR-60F, and the 21 Hubbell FEUR shelves
  the FOPP's type and pattern (ADR 0030, Q58), so they print with a tag and a nameplate. A test
  holds every networked part to a level and a type (pre-release check 2026-11-01, bugs 1 and 2).
  NAP-K55 also ships its LPA37-696 wall-mount kit as a loose item, for M45. psa-devices 1.15.0.
- **M45 — Pre-release check fixes (engine).** *Done (#311).* An annunciator equipment row is not racked: the
  build lists it in loose material with its part's `loose_items` as its kit, fed from panel 001
  (design §10, Q51; Ali, plan M1c). A new `untagged_device` check warns for a switch, firewall,
  gateway, patch panel, clock, RTAC, I/O chassis or workstation that prints with no tag, which
  `duplicate_tag` cannot see. The automatic L1 pick takes only L1 parts; the untagged
  IE-4010-16S12P lacked a `tag_type`, which M44 adds.
- **M46 — A link with no SFP.** *Done (#312).* An equipment row's L2 link whose speed and media no library SFP
  serves is a located problem on Checks and Build (`equipment[i].l2_speed`, with its line), and
  Where to fix lands on the link field on Parts, instead of "The engine stopped". The Parts row and
  an L2 switch's SFP row with no candidate say so.
- **M47 — Numbering edits and seeded rows.** *Done (#309).* Editing a `generated_panels` value
  drops its `# ASSUMED` mark, as a confirmed project.yaml field does, and rows written by Start
  parts and Add a device lead with `id`, `part_id` and `role` (pre-release check 2026-11-01,
  findings 6 and 7).

### M48–M69 — Engineer-controlled workflow

Ali's request "read the implementation plan for AI agents, assign the agents team jobs and start work"
(2026-11-03). The review is
[`superpowers/specs/2026-11-03-engineering-workflow-review.md`](superpowers/specs/2026-11-03-engineering-workflow-review.md)
and each milestone's full entry (goal, model, engine, IO, API, UI, tests, acceptance) is in
[`superpowers/plans/2026-11-03-agent-implementation-plan.md`](superpowers/plans/2026-11-03-agent-implementation-plan.md),
whose fixed rules apply to every milestone below. ADR numbers 0031 to 0037 and questions Q62 to Q67
are reserved as that plan assigns them, so parallel workstreams never pick the same number.

**Workstreams.** Phase order is the plan's (A to F). The milestones run as six workstreams, each in
its own thread, so that two workstreams rarely touch the same files. Within a workstream the order
is the one listed; a milestone that waits on another workstream says so.

| Workstream | Milestones, in order | Owns | Waits on |
| --- | --- | --- | --- |
| Lead | M48, then review, merge, releases, `docs/handoff/` | `models/output.py`, the `derived()` component in `ui.js`, ADRs 0032 to 0034 | Nothing |
| W1 Library | M67, M68, M69 | `models/library.py`, `library_store/`, `data/library/`, Library screens, ADR 0037 | Nothing |
| W2 Issue outputs | M63, M66, M64, M65 | `engine/summary.py`, `spares.py`, `cables.py`, `revision.py`, `sheets/`, `writer/`, Build and Preview, ADRs 0035 and 0036 | M48 for code; M52 before M64; M61 before M65 |
| W3 Panel detailing | M50, M57, M58, M56 | `models/panel.py`, `engine/ac_dist.py`, `dc_dist.py`, `terminals.py`, `housekeeping.py`, `enclosure.py`, `thermal.py`, panel editor | M48; Ali's acceptance of ADRs 0032 and 0033 before M56 and M57 |
| W4 Parts and network | M49, M59, M62, M60, M61 | `engine/network.py`, `sizing.py`, `io/parts_edit.py`, `io/ied_csv.py`, Parts screen | M48; M52 and Ali's acceptance of ADR 0034 before M60 |
| W5 Setup and design basis | M51, M52, M55, M53, M54 | `io/lifecycle.py`, `models/substation.py` design basis, `models/project.py` vendor lists, `engine/tags.py`, Projects and Substation screens, ADR 0031 | M50 before M51; M67's state field before M53 |

Files every workstream touches (`checks.py`, `engine/layout.py`, `io/fields.py`, `CHANGELOG.md`,
this section, `schemas/`, `docs/ui/editing.md`) take additive changes only: rebase on `main` before
merge and keep the other workstream's lines. Releases follow the plan's phases (v0.4.0 after A and
B, v0.5.0 after C and D, v0.6.0 after E and F) and are cut by the lead.

Since 2026-11-10 the workstream threads are replaced by the agents in `.claude/agents/`, with the
main session as the lead (`CLAUDE.md` "Agents"). Each agent file lists the files it owns; the table
above records how M48–M81 were delivered. From M82 on, an agent does not edit this file or
`CHANGELOG.md`: it reports, and the lead writes both.

- **M48 — Derived-value component and the override contract.** *Lead.* Done (#321). The main MCB is the
  first derived value; the SFP, housekeeping and terminal rule texts land with M49, M56 and M57, which put
  those values on screen.
- **M49 — SFP quantities per switch.** *W4.* Done (#323). `sfp` choices take `spare` and `extra` per BOM
  row and `part_id` became optional; extras warn on the slot check, never fail.
- **M50 — Enclosure and kind per generated panel, bottom entry.** *W3; spec sentence.* Done.
- **M51 — New-substation setup instead of ASSUMED seeds.** *W5; Q62.* Done (#333). A blank substation's
  dialog has a *Cabinets and documents* step prefilled from the previous substation (Q62's recommended
  answer); `document_number_placeholder` warns on a TBD number. Checks reads the model, so it flags
  TBD only, not an ASSUMED comment; the register already shows assumed dates.
- **M52 — Design basis model and tab.** *W5; ADR 0031.* Done (#338, #341). M52a (model, loader, tags):
  `substation.design_basis`; its voltages feed the constants under the substation's own, and
  `engine/tags.py` reads side letters and first numbers from its `tagging`. A hand-written panel's
  tags and port-plan keys are written in the file, so they don't follow new side letters. M52b:
  Settings › *Design basis* tab; the substation page carries `design_basis` (written values,
  tagging in force, which voltages it feeds) instead of a separate `design_basis_page`. The spares
  policy and vendor list get their fields with M64 and M53.
- **M53 — Vendor list and part lifecycle states.** *W5; ADRs 0031 and 0037.* Done, in two PRs. **M53a** (#350):
  `Project.vendor_lists` (`VendorList`), a design basis's `vendor_list` must name one,
  Checks `vendor_list` and `part_state` warn, Parts lists the list's parts first in the picker and
  chips a row off the list, Design basis tab selects the list. The state field, CSV columns and
  Library state badges came with M67. **M53b** (#366): Project › *Vendor lists* tab and dialog
  (`save_vendor_list`, `remove_vendor_list`, refused while a substation names the list).
- **M54 — Design-basis checks.** *W5.* Done (#358). `design_basis_checks`, one Checks group
  *Design basis*: a DC part rated outside the DC voltage fails; an AC part at another voltage, a
  level out of the Purdue scope, a GPS clock with `time_sync: none`, and EXT parts with no firewall
  picked warn. Each item has *Go to the field* on Settings › Design basis.
- **M55 — Substation templates.** *W5; Q63.* Done (#344). `templates/<key>.yaml` in the project folder
  (`SubstationTemplate`): design basis, brands, spares, the generated panels' look, equipment parts
  and roles (no `qty`, `tag`, `first_nn`) and loose items (no `fed_from`). New substation › Start
  from offers them; Settings › General has *Save as template…*. A loose list's `host_panel` is not
  checked while the substation has no panels, so a new one can carry its loose items.
- **M56 — Housekeeping editor.** *W3; ADR 0032.* Done, in two PRs. **M56a** (#340): the engine.
  `PanelOptions.housekeeping` (counts, heater, hygrostat, `branch_ratings`), `smoke_detector` none,
  terminals or supplied, the library's heater, hygrostat and smoke detector roles; branches sized
  from the part's AC watts, never below the spec's rating, each with its rule
  (`BuildResult.housekeeping`); THF adds 3 per fan and 2 per thermostat beyond the spec's kit, and a
  heater or hygrostat brings its part's own strips. **M56b** (#345): the panel editor's
  *Cabinet housekeeping* section under Options (counts, heater, hygrostat, each load's breaker as a
  derived value) and the heater, hygrostat and smoke detector roles in Library › Catalogues. The
  socket stays a rating; a pick list from the library's sockets is left for later. *Pick list
  built (2026-11-21):* `options.housekeeping.socket` chooses a library socket (default the
  catalogue's); the row, the Aux PS breaker (from the part's AC watts, never below
  `aux_socket_a`) and its strips follow it (Q104, Q105).
- **M57 — Terminals tab.** *W3; ADR 0033.* Done (#336). `spares.terminals_fraction` and
  `PanelOptions.terminal_block_overrides`; `BuildResult.strips` carries each strip's rule; the panel
  editor's Terminals tab replaces the read-only terminal overrides of Options.
- **M58 — Grounding, spare breaker ratings, alarm on branch trip.** *W3; spec sentence.* Done (#332).
- **M59 — BOM text per row on Parts.** *W4.* Done (#326). Equipment gains `tag`, `tag_type` and `first_nn`;
  Parts has a *BOM text* section per row. The hand-written panel editor's tag fields came from W3 in a
  follow-up PR: tag, type code and first number under each Devices row, with the duplicate-tag check.
- **M60 — IED schedule.** *W4; ADR 0034.* M60a (model and sizing) done (#343); M60b (Parts screen, CSV import) done (#348).
- **M61 — External links.** *W4; Q64.* Done (#353).
- **M62 — Panel count control.** *W4; Q68.* Done (#325). ADR 0013 amendment: `layout.max_panels`
  caps the fill (R5, R6): a pair opens only while both its panels are within the cap, a common device
  only into a panel within it, and a unit that fits nowhere is a `panel-limit` layout error naming the
  unit and the U it is short. Moves past the cap are unknown panels. No "Exactly n" (Q68).
- **M63 — Summary BOM.** *W2; ADR 0035.* Done (#324). `engine/summary.py` groups every panel's and the loose material's lines by (make, model, ordering code), free text by (make, description), a text quantity on its own; `sheets/summary_sheet.py` writes it after Heat Calculations when `output.include` has `summary_bom`, quantities as `SUM` formulas over the BOM sheets' quantity cells. Build has the switch and *Export summary as CSV*; Preview a *Summary BOM* tab.
- **M64 — Spares list.** *W2; ADR 0035, Q65.* Done, split. **M64a** (engine, sheet) done (#356): `engine/spares.py` takes each Summary BOM line whose part's category the design basis `spares_policy` names, spare = `max(minimum_per_part, ceil(percent × installed))` with the rule text, then `spares_list` overrides, exclusions and extras; the Spare Parts sheet after the Summary BOM, INSTALLED QTY a formula on the Summary BOM when written, a policy line's SPARE QTY `=MAX(min,ROUNDUP(C×pct/100,0))`. No `round` field: always up, per Q65's recommended answer. Only library parts have a category, so MCB and terminal lines get spares by override only; the plan's "MCB lines at their minimums" needs a category for catalogue lines and is left out. On the example with 10% on SFPs and minimum 1: 1 each of the LX, 100BASE-FX and FR-TRAN SFPs (4 installed each) and 9 of the 1000BASE-SX (84 installed), not the plan's "3 per type". **M64b** (app) done (#357): the Spares page under Loose material (override a quantity, leave a line out, add an item, each written at once as a `spares_list` field) and a Spare Parts Preview tab.
- **M65 — Cable schedule.** *W2; ADR 0035, Q66, Q71.* Done, split. **M65a** (model, sheet) done (#355): `loose_material.items[].cable` (`from_tag`, `to_tag`, `length_m`, `media`, `speed`) and the Cable Schedule sheet after the Summary BOM, written when any loose row has cable data, quantities as formulas on the Loose Material cells; no `output.include` switch, like the history sheet. **M65b** done (#361): `engine/cables.py` suggestions from the port plans (Q71) with design-basis lengths (`design_basis.cables`, Q66), library cable parts by `media` and `length_m`, and the `suggest_cables` and `accept_cables` endpoints. **M65c** done (#362): Suggest cables… on Loose material (a review dialog, every row ticked, added in one write; off while the page has unsaved changes), From, To and Length columns once a row is a cable, and a Cable Schedule Preview tab. The example suggests 40 MM cords and 4 SM (per side 6 L2-L1 and 2 L2-firewall in the cabinet, 9 L2 downlinks to other cabinets, 2 SM L3 uplinks; 6 L1 A-B interlinks once), not the "12 MM per side" the acceptance first guessed.
- **M66 — Revision history and recorded issues.** *W2; ADR 0036, Q67.* Done, split. **M66a** (engine, CLI) done (#349): `issues:` records, `checks.accepted:`, register names, the Revision History sheet, the automatic compare with the last recorded issue when its hash matches (else a warning and the picker), `bomgen build --issue`. **M66b** (app) done (#351): Build as issued, Accept with reason on Checks, names in Project › Documents (the register), Preview tab. The history sheet is written whenever it has rows; it has no `output.include` switch.
- **M67 — Record sources and lifecycle.** *W1; ADR 0037 (accepted).* In two PRs so that W5's M53
  gets the state field early. **M67a** (merged, #331): `state`, `successor`, `sources` and the change
  fields on `DeviceType`, the successor reference check, `devices.csv` columns, the schema. **M67b**
  (merged, #335): a sized change needs its source, the save writes who, when and the note, a
  library that uses these fields needs this app, every shipped part sourced (psa-devices 1.16.0,
  Q69), the assumed power and inrush check. **M67c** (merged, #337): the device editor's state,
  successor and Sources column, the Library state badge and *Assumed values* filter, the Parts chip.
- **M68 — Review queue and health.** *W1.* Merged (#339). `library_store/health.py` measures parts by
  state, assumed figures, parts without an alternative, obsolete parts the projects on this PC pick,
  MCB brand sets missing a rating of the default set, and housekeeping roles the default fills that a
  brand leaves empty. Library gains *Review* (draft and reviewed parts with their missing sources:
  *Mark reviewed*, *Release*, *Send back…* with a note kept on the part) and *Health* (a card per
  measure). Every action is a pending edit; anyone using the app may release, as the app has no
  owner role.
- **M69 — Propose from project.** *W1.* Merged (#342). Parts: a row with saved overrides has *Propose
  for the library…*; the dialog picks the value, the source (measured or datasheet) and a reference,
  and whether a released part stays released. `propose_library_edit` adds the value, its source, a
  note naming the project and substation, and state draft (unless kept released) to the installed
  library's pending set; Library › Review lists it. A project on its own library file cannot propose.

### M70–M81 — Review points the M48–M69 plan left out (phase G)

Ali's answer (2026-11-04): plan the workflow review's points that M48–M69 did not cover, after v0.4.0.
The review is
[`superpowers/specs/2026-11-03-engineering-workflow-review.md`](superpowers/specs/2026-11-03-engineering-workflow-review.md);
each entry names its section. The agent plan's fixed rules apply (one PR each, decision first, TDD,
golden unchanged with every new input unset, the M48 contract for derived values). Workstreams keep
the files they own in "M48–M69". ADR 0038 on and Q72 on are given out by the lead, one at a time.

**Coverage of the review.** Every "Missing" item of the review's step-by-step section, its library
section, its F1–F16 table and its automation contract, with the milestone that covers it. Items the
review left out on purpose (pricing, multi-user editing) and PRP/HSR (refused with a message, as the
design basis says) are not milestones.

| Review section | Point | Milestone |
| --- | --- | --- |
| 1 Design basis | Tab shown first, voltages, redundancy, Purdue scope, time sync, tagging, spares policy, "From the design basis" sources | M52 |
| 1 Design basis | Vendor list | M53 |
| 1 Design basis | Enclosure, cable entry and document numbering for a new substation | M51 |
| 2 IED schedule | Rows with ports, attachment and landing; quick count; CSV import | M60 |
| 2 IED schedule | The schedule as a reference sheet | M80 |
| 3 Network sizing | External links as rows | M61 |
| 3 Network sizing | Port budget per switch; switch-count override | M72 |
| 3 Network sizing | RedBox or media converter role | M73 |
| 4 Parts | SFP quantities with the rule | M49 |
| 4 Parts | BOM text per row (purpose, tag, type, first number, HWIO) | M59 |
| 4 Parts | Alarm on branch trip per row | M58 |
| 4 Parts | Part filter by the vendor list | M53 |
| 4 Parts | Rack priority per row | M76 |
| 4 Parts | "Why this quantity" on sized rows | M48 (the rule text), M72 (switch counts) |
| 5 Layout preview | Fixed or maximum panel count | M62 |
| 5 Layout preview | Common devices steered to a panel without pinning | M74 |
| 5 Layout preview | Per-panel note on the BOM header | M70 (notes are never printed; Ali chose on 2026-11-04 to keep notes off the workbook, so no header note) |
| 6 Panel detailing | Enclosure and kind per panel, bottom entry | M50 |
| 6 Panel detailing | IP rating and colour on the PANEL row; nameplate and label text rules | M75 |
| 6 Panel detailing | Housekeeping section (counts, breakers, heater, hygrostat, smoke detector, socket pick list) | M56 |
| 6 Panel detailing | Terminals tab (rule, override, spare percent, block types) | M57 |
| 6 Panel detailing | Grounding busbars as checkboxes; spare breaker ratings; DC aux alarm per device | M58 |
| 6 Panel detailing | Per-panel free-text "miscellaneous, 1 lot" row | M70 |
| 7 Loose material and cables | Suggested cables from the port plans; cable schedule sheet | M65 |
| 7 Loose material and cables | Per-item notes | M71 |
| 8 Spares list | Policy, computed list, edits, Spare Parts sheet | M64 |
| 9 Checks | Design-basis checks (vendor list, brand set, TBD document number, panel count) | M54 (vendor list and brand set in M53, TBD in M51, panel count in M62) |
| 9 Checks | Data-quality check on an unverified or assumed record | M67 |
| 9 Checks | Accepted warnings with a reason, printed in the history | M66 |
| 10 Preview | The new sheets | M63, M64, M65, M66 |
| 10 Preview | "Mark as revised" on a row | M79 |
| 10 Preview | A note column in preview only | M71 |
| 11 Issue | Summary BOM sheet and CSV | M63 |
| 11 Issue | Spare Parts and Cable Schedule sheets | M64, M65 |
| 11 Issue | Revision History sheet; prepared, checked, approved names | M66 |
| 11 Issue | Choice of sheets per issue | M63 |
| 11 Issue | PDF export | M78 |
| 12 Handover | Recorded issue (rev, date, hash, compare result), automatic compare, history fills itself | M66 |
| 12 Handover | Change log to read before issuing | M79 |
| 12 Handover | Procurement extract (summary BOM as CSV) | M63 |
| Library | Source for every number; lifecycle state with successor; ownership and change notes | M67 |
| Library | Classification for search (function tags) | M81 |
| Library | Intake through CSV into draft; review queue; health tab | M68 |
| Library | Field feedback ("Propose for the library") | M69 |
| Library | Release of an official version from reviewed records | Existing release flow (STATE.md "How a release happens"); the state field makes "reviewed parts only" checkable (M67) |
| F14 Templates | New substation from a template | M55 |
| Automation contract | Computed, explained, overridable, marked and resettable (points 1 to 4) | M48 and every milestone with a derived value |
| Automation contract | Checks lists every override in one place (point 4); sourced defaults (point 5); reason for a risky override (point 6) | M77 Done (ADR 0040; point 5 is in M52 for the design basis) |
| Automation contract | Rule texts where the app "stops at step 1": SFP counts, housekeeping, terminals, spare ratings | M49, M56, M57, M58 |
| Automation contract | Rule texts for grounding, switch counts, cable managers' count, the fan choice | M77 Done (switch counts' text came with M72) |

- **M70 — Panel notes and a miscellaneous row.** *W3.* Done. Review F16 and step 6. `Panel.notes` (free
  text, never printed) and `PanelOptions.misc_items`: free-text rows printed in group H as "1 Lot"
  (e.g. "Miscellaneous: cable ties, labels"). Panel editor: a Notes field on the Document tab and the
  rows on Options. *Spec sentence* for the group H row. Acceptance: a misc row prints last in group H
  on its panel only; notes appear nowhere in the workbook.
- **M71 — Row notes and a notes column in Preview.** *W2.* Done (#373). Review F16, steps 7 and 10. `note` on
  equipment rows, hand-written panel rows and loose items; Preview shows a Notes column (preview
  only); Build offers an optional Notes sheet (ADR 0035 amendment, one paragraph). Acceptance: a note
  typed on Parts shows in Preview and on the Notes sheet when chosen, nowhere else.
- **M72 — Port budget per switch and switch-count override.** *W4; Q.* Review step 3. Parts' Result
  card lists per switch used, reserved, spare and free ports with their rule (M48); `network.l1_per_side`
  and `l2_per_side` override the sizing (a lower count than the demand fails sizing naming the
  shortfall). Q72: may an override go below the computed count with a warning, or only above it?
  Done (#375); Q72 answered "only above".
- **M73 — RedBox and media converter roles.** *W4; ADR.* Review step 3. Equipment roles `redbox` and
  `media_converter` (library categories, tag types, DC feeds, L2 link) so a mixed network can be drawn;
  PRP and HSR stay refused. Acceptance: a media converter row builds with its MCBs, power and tag. Done (#384).
  ADR 0038 (accepted). Parts' Add a device offers both; a new row starts with 1 L2 port (RedBox
  100M, media converter 1G).
- **M74 — Steer common devices to a panel.** *W4.* Review step 5. `Equipment.panel_hint: PositiveInt`
  puts every unit of a common row in that panel without pinning; the fill reports when it doesn't fit.
  ADR 0013 amendment paragraph. Done (#377). The Parts row gets a Panel select (Automatic or a
  panel number) on common rows.
- **M75 — PANEL row details and label rules.** *W3; spec sentence.* Done. Review step 6. `Enclosure.ip_rating`
  and `colour` printed in the PANEL row's description; nameplate text patterns per category in the
  design basis tagging (`nameplate_pattern`), defaulting to today's tag text.
- **M76 — Rack priority per row.** *W4.* Review step 4. `Equipment.priority: 1–4` overrides the
  category's stack priority (spec "Where in the panel"); Parts row menu "Rack priority". Golden
  unchanged when unset. Done (#380). The priority is a select on the row's Panel line, beside the
  panel hint, rather than in the row menu (the menu is closed while the page has unsaved edits).
- **M77 — Overrides in Checks, reasons for risky ones, the remaining rule texts.** *Lead; ADR 0040.* **Done**
  (2026-11-04). Review
  "The automation contract" points 4 to 6. Checks gets an *Overrides* group listing every override with
  its automatic value and reason; an override that weakens a check (a smaller breaker, fewer spares or
  terminals than the policy, a fan below the required airflow) needs a one-line reason, stored with it
  and printed on the Revision History sheet. Rule texts for grounding busbars, switch counts, cable
  manager count and the fan choice.
- **M78 — PDF export of the issued sheets.** *W2; ADR 0039, Q73.* Done (#388). Review step 11. After a build, *Export
  PDF* writes the chosen sheets with their print settings. Q: Excel on the engineer's PC (exact page
  setup, Windows only) or a built-in renderer (no Excel needed, approximate).
- **M79 — Mark as revised and a change log before issuing.** *W2.* Done (#383). Review steps 10 and 12. Preview:
  *Mark as revised* on a row the compare can't see (stored per issue, highlighted yellow as the spec's
  revision rule); Build as issued shows the change list (compare result plus marked rows) before writing.
- **M80 — IED schedule reference sheet.** *W2.* Done (#382). Review step 2. An optional sheet listing the schedule
  rows and the ports per speed, media and side, written when a schedule exists and the sheet is chosen
  (ADR 0035 amendment).
- **M81 — Function tags for library search.** *W1.* Done (#376). Review "What each part record needs".
  `DeviceType.tags: list[str]` (CSV column, device editor, library search and the part picker filter);
  the shipped library gets tags from its category and port counts in `build.py`. Each shipped part
  gets its category ("Network switch"), a switch's Purdue level ("L2 switch") and its largest port
  group ("24-port"); psa-devices 1.17.0.

### M82–M94 — Ali's feedback on v0.5.0

Ali's six points of 2026-11-11 ([`backlog.md`](backlog.md) "v0.6"). Each was traced to its cause
before it was planned: point 1 by the lead, points 2, 5 and 6 by `parts-network`, points 3 and 4
by `library-parts`, all by reading main at `246eecb`. The lead then ran the Parts page on a copy
of `examples/` with the shipped library (psa-devices 1.17.0) and confirmed: every switch row is
offered the same 26 switches (10 L2, 9 L1, 7 EXT level; 8 originals); an L1 switch left to the
sizing has no SFP rows; 23 of the 27 SFP parts have no `ports`; every row except the sized
switches and the patch panel carries L2 link inputs; the FGR-60F is 0 U and its row shows a cable
manager; the library has no `kvm` and no `console` part. Not confirmed by running: point 1 on
screen, the double count under M83 and the placement under M94.

One PR each, test first, golden values unchanged. Each entry names the agent that owns it
(`CLAUDE.md` "Agents"). A question's recommended answer is the default until Ali answers.

| Point | Milestones |
| --- | --- |
| 1 Substations dropdown | M82 |
| 2 SFP quantity | M85, M86, M87, M88 |
| 3 Alternatives in the lists | M83, M84 |
| 4 Duplicates | M84, M93 |
| 5 SFPs on monitors and KVMs | M89 |
| 6 Other inconsistencies | M83, M90, M91, M92, M94 |

- **M82 — The substation switch opens.** *Lead; Q75.* **Done (#397).** Point 1. The page-wide click handler
  skips a select, and every select that carries an action runs it on `change`; three tests run
  the handlers in node. Still to do by hand: Ali opens the list in the installed app. Cause, by
  reading: the switch in the
  rail carries `data-action="sub-switch"`, so the page-wide click handler in `app/ui/ui.js` runs
  the switch action on the click that opens the list, before anything is chosen. With the current
  substation that redraws the window, which closes the list; on Home, Project or Library it goes to
  Panels; with unsaved changes it opens the leave dialog. The wiring dates from M10a (#28) and no
  test covers it. Ali's description fits (2026-11-11): the list stays open only while the mouse
  button is held, and the click event comes on release. Preview's group-by select
  (`screens-preview.js`) is wired the same way. Fix: a
  select runs its action on `change` only. First see it in the installed app, then a test that the
  click handler skips selects. Acceptance: the list opens and stays open on every page; choosing a
  substation switches once. Size S.
- **M83 — The picker offers the parts that fit the row.** *`parts-network`; Q74.* **Done (#399).**
  `parts.row_choices` is the rule; each row, default row and *Add a device* category carries its
  own `choices`, and `options` stays the whole category for *Search all parts*, where a switch
  also says its level. With the shipped library the L1 row offers 9 switches, the L2 row 10 and
  the EXT row 7. The double count below is real (confirmed on a copy of `examples/`: an L1 part
  on the L2 row adds 38 SFPs over both panels) and is not fixed here: the generated port plans
  are keyed by part id in `engine/layout.py`. Points 3 and 6.
  Cause: `app/parts.py` builds the choices per category, not per row, with no role, level, group or
  state filter, and the picker (`screens-parts.js` `openPicker`) labels nothing as an alternative.
  On the L1 row 17 of the 26 offered switches are refused by the loader, which wants an L1 part
  (`io/references.py`); on the L2 and EXT rows nothing stops a switch of another level, and its tag
  then takes the wrong level. *Add a device › Switch* always makes an EXT row yet lists every
  switch. Fix, in the API because it is a rule: each row gets its own list, the role's level for
  L1, L2 and EXT, the alternatives of the row's current part only, the current part always,
  obsolete parts left out; each alternative carries its tier and the part it replaces, shown as
  "Low-tier alternative to RST2228-L2"; *Search all parts* stays as the way out. Check first
  whether SFPs are counted twice when two rows share one part (suspected in the generated port
  plans, not run); if so it gets its own regression test here. Acceptance: with the shipped
  library the L1 row offers 9 switches, the L2 row 10 and the EXT row 7, none an alternative of
  another part. The picker and the row name a part by its make and model only; the library id
  is not the name and no configuration text is added (Q82). Size S to M.
- **M84 — The Library list shows each device once.** *`library-parts`; Q74, Q75.* **Done (#400).** The row
  logic is `libraryRows` in `screens-library.js`, tested in node on the shipped library;
  `library_store.alternatives.alternative_of` gives each alternative its original. A part with no
  make or no model (7 cables and accessories) is named by its description. Review, Health and the
  detail pane's Alternatives tab still lead with the id. Points 3 and 4.
  Cause: the Devices table lists all 381 parts flat and drops `tier` and `alt_group`, which the
  page already receives; one part reads as two names, its id in one column (`SEL-2730M-EXT`) and
  its model in the next (`SEL-2730M`). Ali (2026-11-11): the "EXT" after the switch comes from
  a tag, it is not part of the part number. Five originals carry their role in their id
  (`RST2228-L2`, `RST2228-L1-24MM`, `SEL-2730M-EXT`, `SEL-3555-GW`, `SEL-3555-RTAC`), and the
  id of 63 of the 94 originals is not their model. Fix: originals by default with "N
  alternatives" that expand; the first column is the make and model, with the role as a label
  ("EXT switch"), and the id moves to the detail pane (Q82); a filter for all parts. Acceptance: the
  table opens on 94 rows (381 parts less 287 alternatives). Size S.
- **M85 — SFP alternatives carry their speed and media.** *`library-parts`.* **Done (#398).** `build.py` gives
  21 of the 23 the port of the part they replace, with the source `assumed`; the two high tiers
  of the 100M MM group are single-mode by the device database and stay without one (M93). The
  example's picks are unchanged; a Cisco or Moxa switch now takes its own make's low-tier SFP
  (Q83). psa-devices 1.18.0. Point 2. Cause: the 23
  Cisco and Moxa SFP alternatives have no `ports`, and both the page (`parts.py` `_serves`) and the
  engine (`engine/network.py` `_serves`) match an SFP to a link by its port, so they are never
  offered and never picked; the 1G SM and 100M MM lists hold one part each. Fix in the data
  (`data/library/`, then `build.py`): each takes the speed and media of the part it replaces; a
  shipped-library test that every `sfp` part declares them. psa-devices 1.18.0, with
  `examples/project.yaml` and `release.yml`. Size S.
- **M86 — SFP rows on every switch row.** *`parts-network`; Q76.* **Done (#403)**, on Q76's answer (a).
  `engine/network.automatic_sfp` is the one automatic pick, used by the BOM and the page; a row
  carries `pin` (the switch the sizing picked) and `sfp_reason`, an SFP row `auto`. Pinning
  writes the part through the existing endpoint. The pick rule itself is unchanged (Q83).
  Point 2. Causes: an L1 row left on
  "The sizing picks the switch", which is how every new substation starts, has no SFP rows at
  all, and the L1 switches carry most of the SFPs; when the project does not load or the layout
  fails the rows vanish without a word; the Spare editor opens empty; "Automatic: same make first"
  never names the part. Fix: the sized L1 shows the SFP rows of the switch the sizing picked, with
  *Pin this switch to change its SFPs*; the rows say why they are missing; the Spare editor opens
  on the automatic value; the automatic choice names its part. Since M85 a Cisco or Moxa switch
  picks its own make's low-tier SFP, a commercial-temperature part for some: the pick rule is
  settled here (Q83). Size S.
- **M87 — A typed SFP quantity.** *`parts-network`; Q77.* **Done (#408)**, on Q77's answer (a). A typed
  total is stored as the spare it implies (`io/parts_edit.set_sfp_total`, endpoints
  `set_sfp_total` and `check_sfp_total`); Spare folds under the total, Extra stays. Two faults
  found and fixed on the way: the page counted SFPs from the layout preview, not from the
  panels the build uses, so on hand-written panels it showed 9 where the BOM prints 27, and
  no SFP edit made on Parts has ever reached a hand-written BOM (the derived part is never
  placed there): those rows are now read-only and say so. And one stored spare gives a
  different total per cabinet when a switch group is split (at 300 IEDs, 100 and 80): the
  page lists each cabinet's row (Q85). A test compares every row on the page with its BOM
  line on hand-written, generated and split panels. Point 2. Cause: M49 lets the engineer set
  `spare` and `extra` on top of a computed number; the quantity itself (`screens-parts.js`
  `sfpCounts`) is display only, and on an L2 switch, where the automatic spare is 0, it can only
  go up. Fix: the quantity is the derived value the engineer edits; a typed total is stored as
  the spare it implies, and a total below the links is refused naming the links. Size S.
- **M88 — SFP part and quantity on a firewall, an EXT switch and any row with fibre ports.**
  *`parts-network`; ADR 0041.* Point 2. Cause: the model allows `sfp` on the L1 and L2 switches
  only (`models/substation.py`, ADR 0024), so a firewall's or EXT switch's SFP part is always the
  automatic one and its count is edited only on Panels › Ports. The engine already reads the
  choice from any derived part. ADR 0041 amends that rule: `sfp` on any row whose generated port
  plan has fibre. Size M. Starts after Ali accepts the ADR. *ADR 0041 drafted 2026-11-21*
  (Proposed), with two questions: an unused choice, and the quantity on such a row.
  *ADR 0041 accepted (Ali, 2026-11-27):* (i) (a) a choice nothing uses is kept and Checks
  warns; (ii) (a) the quantity is typed as on a switch (M87). **Built (#452):** the
  model's one rule dropped; SFP rows on any row with fibre; the check `sfp_choice`; the
  page-against-BOM test on generated and hand-written panels (a Parts choice does not
  reach a hand-written BOM, Q87). The spec and ADR 0024 carry the dated note. Q121.
- **M89 — The L2 link only on networked rows.** *`parts-network`, with `panel-detailing` for the
  Ports tab; Q75, Q78, Q79.* **Done (#402, #404).** On Parts: `io/parts_edit.has_l2_link` is the rule: a written
  link always; never a sized switch or the patch panel; else the part's category (the seeded
  ones, the I/O chassis, an EXT switch) or a part that lists a network port. A workstation is
  seeded RJ45. The example's Parts page is unchanged. **Done on Panels › Ports** too: a port
  row carries `offered`, and a device with no link and no written plan shows one line instead
  of *Add allocation* (`app/panel_page.py`); the patch panel is one of them. Still open: Checks
  warns only for the seeded categories at 0 ports. Point 5. Cause: `app/parts.py` gives every row but the sized switches
  and the patch panel the "Link to the L2 switch" inputs, whatever its category, and the model's
  defaults are 0 ports at 1G MM, so a monitor row reads "0 × 1G MM"; typed ports on it do add SFPs
  to the L2 switch. The M31 design meant the inputs for networked parts only. Panels › Ports
  likewise lists every placed device with *Add allocation* (`app/panel_page.py`). Fix: one set of
  categories that have an L2 link, used by the page, Checks and the Ports tab; a row with ports
  already written keeps its inputs. Ali (2026-11-11): his KVM is not an IP KVM and a monitor has
  no network link, so neither is in the set; a KVM part that lists a network port (an IP KVM)
  gets the inputs from its ports. Workstation rows are seeded 1G MM because the seeding never
  sets the media (Q79). Size S.
- **M90 — A Parts row shows only what does something.** *`parts-network`.* **Done (#409).** Each finding
  was confirmed by a build before it was fixed, in the API: the cable manager toggle follows
  the row's height after its own override (`zero_u` marks a written choice on a 0 U part);
  `offers_ab` says whether a row has the A and B box; an annunciator row's `placement`,
  `bom_text` and `alarm` are `None`; the alarm toggle is decided on the part with the row's
  overrides. Left: the Height value still shows on an annunciator row (Q86). Point 6. Four
  findings:
  the cable manager toggle shows on a 0 U network part (the FGR-60F row says On, the layout adds
  none); an annunciator row offers A and B, Panel, Rack priority, BOM text and the L2 link, none of
  which reach its loose item; the A and B box shows on L1 and L2 rows, where unticking is always
  an error; *Alarm on branch trip* is decided from the library part, not from the row's supply
  overrides. Fix each in the API with its test. Size S.
- **M91 — Add a device offers every role.** *`parts-network`.* **Done.** `parts.add_categories` is the
  role entries (`ADD_ROLES`: the default rows without the sized switches), then the category
  entries, each with its role, the set-up card's id and whether it offers A and B. The time
  server is offered only while no clock row exists, because the page's accessory sub-row
  assumes one (Q90). A workstation added by category still has role `other` and takes the
  library's type code. Point 6. Cause: *Add a device* has no
  Annunciator and no Time server, so a removed default row cannot come back; a workstation added
  through it gets role `other` and loses its OWS, EWS or SRV type code. KVM and Console rows stay
  empty by Ali's earlier choice (backlog v0.3, point 7). Size S.
- **M92 — One definition of a network device.** *Lead.* Point 6. Cause: five category sets say
  what a network device is (`parts.py`, `io/references.py`, `io/parts_edit.py`,
  `engine/network.py`, `engine/layout.py`) and they are not the same;
  the two cable-manager sets differ on the firewall, so a firewall in a hand-written panel gets no
  cable manager where a generated one does. Check the golden values first: if one set would move
  them, the question goes to Ali before any code. Size S. *Partly built (2026-11-21):* the
  Parts page and the stack order now read `io/references.py` `NETWORK_DEVICES`, the loader's
  set (all three held the same six categories). The two cable-manager sets were checked: adding
  the firewall to `engine/network.py`'s, which hand-written panels use, moves three golden tests
  (psa1 and psa2 would get 10 cable managers, not the workbook's 9), so it waits for Q101.
  *Q101 answered (a) on 2026-11-27:* one rule, the layout's, everywhere; the example's
  firewall rows set `cable_manager: false`, so the golden values hold. *Built:*
  `engine/network.py` reads the layout's `CABLE_MANAGED`; ADR 0013 and the spec's group C
  rule carry the dated note.
- **M93 — Duplicate parts retired, data defects fixed.** *`device-research`, then `library-parts`;
  Q80.* Point 4. Found in psa-devices 1.17.0: 7 groups of true duplicates (six `FR-TRAN-SX.*` and
  `SFP-1G-SX-MM.*` pairs, and `FGR-60F.MOXA-MID` with `-HIGH`); 12 groups where one orderable item
  is copied per role (the same Moxa or Cisco switch as an L2, L1 and EXT alternative, the same
  computer as gateway and RTAC), which today's engine needs and M83 and M84 stop showing twice.
  Defects for research: two alternatives described as a pair with a single module's code, the
  25 ft and 50 ft antenna cables sharing a code, cable alternatives with no code, "Ruggedcom" and
  "Siemens" for one family, the `Rtac` tag. `device-research` confirms each from datasheets;
  `library-parts` then marks a true duplicate obsolete with its successor (ADR 0037). Size S plus
  the research.
  *Built in part (2026-11-21):* research #424 (finding 33); the code and tag fixes, psa-devices
  1.20.0. Retiring the six `FR-TRAN-SX.*` duplicates is a draft PR (psa-devices 1.21.0): it
  contradicts ADR 0037 item 1 ("a shipped library is all released") and Q80 is open, so it
  waits for Ali. Q98 (FGR-60F Moxa high) and Q99 (the RUGGEDCOM make) are open.
  *Answered 2026-11-27:* Q80 (a) with the ADR 0037 amendment, so the draft merges as
  psa-devices 1.23.0; Q98 (a) and Q99 (a), with ADR 0043, built as psa-devices 1.24.0: the
  five originals carry the make Siemens (the golden MAKE cells and two spec example cells
  follow), and the FGR-60F Moxa high tier orders the MXsecurity licence.
- **M96 — One port plan per row.** *`panel-layout`, then `parts-network`.* Found under M83 and
  confirmed on a copy of `examples/`: the generated port plans are keyed by part id
  (`engine/layout.py` `_port_plans`), and `engine/network.py` `port_plan()` reads them by tag,
  else by part id, so two rows that share a part each read the merged plan. An L1 part on the L2
  row adds 38 SFPs over both panels; an L2 part on the EXT row adds 20. M83's lists no longer
  lead there, but *Search all parts*, an older project or two `other` rows with one part can.
  Fix: the plans are keyed per row (its tag), and `network.py` and the page's `_sfp_needs` read
  them per row; a regression test named after R3. Golden values unchanged. Size M. *Built*
  (2026-11-21): `panel-layout` keys a row that shares its part by its BOM tag (`_row_keys`);
  the loader skips the key check on generated files (Q95); `parts-network` pairs Parts rows with
  their own layout rows; `panel-detailing` gives the Ports tab one entry per row (Q97);
  `issue-outputs` reads each row's plan in the cable suggestions (an L2 plan is an L2 part's or
  one with L3 uplinks, Q100). Rows of one part with no tag or the same tag stay merged (Q96).
- **M97 — A Cisco or Moxa switch picks its make's extended-temperature SFP.** *`parts-network`;
  Q83 (a).* Since psa-devices 1.18.0 (M85) the automatic SFP of a Cisco or Moxa switch is the
  first matching SFP of its make (`engine/network.py`), which is the low tier, and some low tiers
  are commercial-temperature parts (Moxa 0 to 60 °C). Fix: among the switch's own make, pick the
  extended-temperature tier (the mid tier in today's data); a make with no such part falls back
  as today. The row's *Automatic* names the new part. A test named after the rule. Golden values
  unchanged (the example project's switches are Ruggedcom). Size S. *Built:* keyed on `tier ==
  "mid"`, the only mark of temperature the library holds; checked against `data/device-db` for
  every Cisco and Moxa group. Moxa 100M MM has no mid part and falls back to SFP-1FEMLC-T
  (-40 to 85 °C). The spec's generation step 3, ADR 0014 item 1 and `docs/ui/` still state the
  old rule; amended in this PR (ADR 0014 item 1, spec step 3). Q93, Q94.
- **M98 — Operating temperature on library parts.** *`library-parts`, then `parts-network`; Q94
  (b); ADR 0042.* `DeviceType` gets `operating_temp_c` (min and max), filled for the SFPs from
  `data/device-db` (`operating_temp_c` on each researched part) and shown in the device editor;
  psa-devices minor bump. Then `automatic_sfp` keys "extended temperature" on it instead of the
  mid tier; the exact rule, and a part with no figure, are settled in ADR 0042 (Proposed until
  Ali accepts it). Golden values unchanged. Size M. *Built:* research #418 (every SFP tier has a
  sourced range; Cisco's low tiers and SFP-GE-S are -5 to 85 °C, not commercial or -40 °C); the
  field, build, CSV and device editor in `library-parts`, psa-devices 1.19.0. Ali answered ADR
  0042's questions: (i) (a) `min` ≤ -40 °C, (ii) (a) no figure does not count.
- **M99 — The automatic SFP pick reads the temperature.** *`parts-network`; ADR 0042 item 7.*
  `automatic_sfp`: among the host make's SFPs that serve the link, the lowest tier whose
  `operating_temp_c.min` ≤ -40 °C, then the M97 rule (mid tier, then the make's first, then
  library order). Cisco 1G SX moves to GLC-SX-MM-RGD. Spec step 3 and ADR 0014 item 1 follow.
  Golden values unchanged. Size S. *Built* by the lead (a small change) after Ali accepted ADR
  0042 on 2026-11-21.
- **M100 — An external link that lands on EXT is suggested from the external switch.**
  *`issue-outputs`.* Found under M96: `engine/cables.py` `_external` suggests every external link
  from the L2 switch, ignoring `lands_on` (L2 or EXT) and `through_firewall`. Fix: a link with
  `lands_on: ext` leaves from the EXT switch's row. Size S. *Built (2026-11-21):* a link
  landing on EXT leaves from the first EXT switch row of its side; a link landing on L2 leaves
  once per side, from the L2 switch of the side's first panel (it was listed again from a second
  L2 panel). `through_firewall` unchanged (Q103).
- **M94 — Desk parts stay out of the cabinets.** *`panel-layout`; Q81.* Point 6. Reported by
  reading, to confirm first: a monitor or keyboard (0 U, "on the workstation desk") is placed as a
  0 U unit in a generated PSA cabinet and its row offers a rack priority and a panel. Size S.
  *Built (#427):* confirmed by running it (a monitor and a
  keyboard row landed in psa2 as 0 U units). The layout racks no `monitor` or `peripheral` part
  (`engine/layout.py` `DESK`) and warns (`desk-part`) when no manual panel lists it; Parts offers
  such a row no panel or rack priority. It changes R5: Ali accepted the ADR 0013 amendment
  and answered Q102 (a) on 2026-11-27.

**Order.** M82 first (a bug on every page). Then M83 and M89, which answer points 3 and 5 directly,
with M85 and M84 beside them in `library-parts`. Then M86 and M87, then M90 and M91. M88 waits for
ADR 0041, M93 for the research and Q80, M92 and M94 for their checks. M83, M86, M87, M89, M90 and
M91 all change `app/parts.py` and `screens-parts.js`, so they run one after another, not side by
side.

### M95 — The tests pass on Windows

Found on 2026-11-11, the first run of the gate on Windows (Ali's PC, Python 3.13, a checkout with
`core.autocrlf=true`): ruff and mypy pass; pytest has **16 failed**, 3540 passed, 5 skipped. CI
runs pytest on Linux only, and "Build Windows installer" smoke-tests the frozen app without
running the tests, so the suite had never run on the one system the app ships for.

- **M95 — Triage the 16 failures, then run pytest on Windows in CI.** *Lead.* **Done (#405, #406, #407).** Tests: twelve
  of the sixteen were faults of the tests and pass or skip with a reason on Windows; a plugin,
  `tests/per_user_folders.py`, points every test's per-user folders at a temp folder. **App
  faults done** (`setup-design-basis`): replacing a project folder that Windows will not rename
  is refused in words (`importer.py`), the safety backup of that attempt is taken back, and
  the page reports the logo path as the file holds it. The two restore tests assert the
  refusal on Windows and the restore elsewhere. **CI done:** the job `test-windows` runs the
  suite on `windows-latest` and joins `ci-status` (ADR 0006). On the owner's PC the suite went
  from 16 failed to 3604 passed, 16 skipped.
  Traced on 2026-11-11 (first pass). Faults of the app: restoring or importing over a project stops with a raw
  `PermissionError` when Windows will not rename the folder, which happens when the command runs
  from inside it and, likely, when a file in it is open (the workbook in Excel): it should refuse
  in words (`project_store/importer.py`); the page reports the logo as `assets\company-logo.png`
  while the file holds the POSIX path (display only). Faults of the tests: no test isolates the
  per-user stores, so `test_a_taken_folder_gets_a_number` reads the libraries installed on the
  PC (nothing was written to them: no file there changed); the `a\b.yaml` member, the revision
  fixture and the raw header are artefacts of `zipfile`, openpyxl and XlsxWriter writing on
  Windows, with no effect on what the app reads or Excel shows. The first reading by message was:
  - *Could be faults in the app on Windows (trace these first):* the logo path is written to
    `project.yaml` with a backslash, `assets\company-logo.png` (`test_app_project_fields.py`, 2);
    restoring a backup named by a path inside the project folder stops with `PermissionError`
    when `project_store/importer.py` renames the folder (`test_project_backups.py`, 2); a package
    member named `a\b.yaml` is not refused as an unsafe path (`test_library_package.py`);
    `test_a_taken_folder_gets_a_number` (`test_lifecycle.py`);
    `test_previous_issue_tables_start_at_the_bom_header` (`test_revision.py`);
    `test_raw_header_string_bolds_only_the_first_line` (`test_xlsx_header_footer.py`).
  - *Line endings:* a test writes text and compares bytes, or counts CSV rows, and Windows gives
    `
` (`test_library_package.py`, `test_library_cli.py`, `test_project_export.py`,
    `test_project_import.py` 2, `test_project_rename.py`). Check that no `.bomlib` or `.bomproj`
    checksum depends on the line endings of the PC that packed it.
  - *POSIX only:* the file mode kept by an atomic write (`test_round_trip.py`) and two file names
    that differ only by case (`test_library_package.py`).

  Each real fault gets its own fix with a test; a test that assumes POSIX is rewritten or skipped
  with its reason. Then a `windows-latest` pytest job joins `ci.yml` and `ci-status`'s `needs`
  (ADR 0006). Size M.

### Gap closure (2026-11-28)

[`2026-11-28-gap-closure`](superpowers/plans/2026-11-28-gap-closure.md) orders all the open work
from the audit, the workflow review, the library expansion below and the UI critique of
2026-11-27: 20 must-do items (G1 to G20), then "Next" and "Later". *Started 2026-11-28:* Ali
asked for all of it to be closed ("I want everything to be closed"), from step 0 on. An item
gets its milestone number (M106 on) when it is dispatched. Its decisions (D1 to D15) stay on the
recommended answer, and each becomes a section 6 question when Ali answers it.

Milestone numbers for the must-do items (handed out 2026-11-28; G19 is M102 and M103):

- **M106** (G1) an MCB rating the set lacks is refused. *`panel-detailing`.* **Done
  (#449):** refused where it is read (`io/references.py` `rating_issues`), in
  hand-written, mirror and generated panels; `engine/mcb.py` raises `EngineError` as the
  backstop; the panel editor opens with the message on the field. Q126.
- **M107** (G2) a failed load is never a dead end. *`issue-outputs`, with `ui-design`'s
  failure block.* **Done (#477):** `App.failure` in `ui.js` on seven pages. No endpoint
  sends a located problem yet, so *Go to the field* waits for M133. Q140.
- **M108** (G3) error toasts stay until dismissed. *Lead.* **Done (#451).**
- **M109** (G4) dialogs focus the first field and Enter confirms. *Lead.* **Done
  (#456).**
- **M110** (G5) focus survives a redraw. *Lead.* **Done (#467):** the symptom was
  confirmed in Edge first (focus on the body after Tab; the first click after typing
  swallowed); the redraw keeps the focus, and a drafted field's change redraws after
  the gesture. Screens with their own change handlers (the library editor, Loose
  material, Spares) still redraw the old way.
- **M111** (G6) removing a vendor list asks first or can be undone. *`setup-design-basis`.*
  **Done (#448):** `io/lifecycle.py` `remove_vendor_list` and `restore_vendor_list`. Q120.
- **M112** (G7) the window works below 1280 × 720. *Lead.* **Done (#471):** measured in
  Edge at 1093 × 560, 960 × 540 and 900 × 470; the page's floor is 960 × 480 and the
  window's minimum 960 × 540.
- **M113** (G8) one set of words for a check and for readiness. *`ui-design`.* **Done
  (#447):** [`docs/ui/states.md`](ui/states.md) has the six states, readiness, what each
  screen shows, the wording G10, G11, G13 and G17 use, the names "Panel layout" and
  "Workbook preview" with the list of places to rename, and `components.md` has the failure
  block for G2. Ali still has to read the page (G8's "done when"); Q114 to Q118.
- **M114** (G9) readiness is never blank or out of date. *Lead, `issue-outputs`,
  `setup-design-basis`; D1.* **The shell, Checks and Build are done (#487)** on D1 (a):
  `bomgen.app.output.readiness` is the one meaning, and the shell runs the checks on
  open, after every save and after a change on disk (seen in Edge). The Home and
  Project lists are done too (#492): a row shows the engine's readiness and a project the
  worst of its substations. Q147, Q149.
- **M115** (G10) a build with a failed check is not shown as a success. *`issue-outputs`.*
  **Done (#453):** `build_workbook`'s reply carries `checks.failed_count`. Q122.
- **M116** (G11) a draft and an issue cannot be confused. *`issue-outputs`; D2.* **Done
  (#463):** `revision.edited_since` compares the issue record's new `inputs_sha256`
  with the inputs now. Q130.
- **M117** (G12) the vendor-list and lifecycle checks read the built BOM.
  *`setup-design-basis`, in the lead's `checks.py`.* **Done (#460):** `bom_parts(tables)`,
  all 51 part ids of the example; the golden check counts did not move. Q124.
- **M118** (G13) a skipped check is said out loud. *Lead, `issue-outputs`.* **Done (#475):**
  ADR 0044 and its two golden values accepted by Ali on 2026-11-29; three checks, as M119
  had taken the supply voltage out of the list; the app counts the checks an item stands
  for (Q174).
- **M119** (G14) a part for another supply voltage is flagged. *Lead, `parts-network`,
  `library-parts`; D3.* **Done (#468)** on D3 (a): the check `supply` and the picker's
  voltage and chip. The Library's *Use this instead* comparison still has to show it. Q136.
- **M120** (G15) a DC main at or below its largest branch is flagged. *`panel-detailing`;
  D4 (Q110).* **Done (#465):** `dc_main` gains the warning and `ac_main` is new; no
  rating moved. Q131.
- **M121** (G16) an automatic SFP of another make is flagged. *Lead, `parts-network`.*
  **Done (#478):** the check `sfp_make`. Q137.
- **M122** (G17) Checks and the layout screen stop contradicting each other.
  *`panel-layout`, `ui-design`.* **Done (#457):** the box "If the panels were laid out
  automatically"; the screens are named Panel layout and Workbook preview (routes, files
  and functions keep their names). Q125.
- **M123** (G18) the spares policy and the cord lengths can be typed in the app.
  *`setup-design-basis`.* **Done (#454):** no new input; the fields were in the model.
  Q123.
- **M124** (G20) the panel editor offers no housekeeping part the library lacks.
  *`panel-detailing`.* **Done (#458):** `engine/housekeeping.missing_roles` is the one
  source of the roles and the sentence. Q128.

Milestone numbers handed out since, for the "Next" items: **M125** (N10), **M126** (N8)
and **M127** (N9) are designed in `docs/ui` with a prototype (#470); they are a proposal
and no app code starts until Ali has seen them (Q135). **M128** (N7) the I/O capacity
message, done (#476, Q139). N3 (libyaml, #472) and N5 (one library version file, #473) are
done and carry no number. **M129** (N6) the library banner on Home, done (#484, Q144).
**M130**, **M131** and **M132** are the rows of
[`docs/ui/polish-v07.md`](ui/polish-v07.md) (#479: 104 findings for N11, N17 and L1) owned
by `parts-network`, `panel-detailing` and `panel-layout`, done (#485, #486, #488; Q146,
Q148). **M133** is the fix list's enabling rows (N11.9, N11.10, N11.13, N11.16): a label
and a panel name on every problem and check, the error envelope's located problems and
the Checks table in G8's words, done (#498, Q154). **M134** (N14) the
cable manager and the serial cable as catalogue roles, done (#495): Ali answered Q151 (a)
on 2026-11-29 and accepted the line in ADR 0017; a library that names no role warns, and
psa-devices 1.31.0 names both. **M135** the design of N19 (the Library detail pane, where
used, one part picker), a proposal that waits for Ali (#494, Q153), and four design
rulings. **M136** (N16) the board shows its keys and announces a delete, done (#493,
Q152). **M137** (N16) the shell: the theme follows Windows and is remembered, greyed rail
items say why, a screen change sets the title and the focus, two contrasts, done (#496).
**M138** (N4) the device records are cached, done (#499, Q155). **M139** the rulings of
M135 on the rack screens (the waist mark; one numbering of rows that share a label;
"(2 of 3)"), done (#500, Q156). **M140** the designs of the Library list's search, filters
and sorting (N2), the keys and words dialog (D7) and the device editor's missing fields
(N12), proposals that wait for Ali (#502, Q157). **M141** the polish rows of
`setup-design-basis`, with the label and place on its two problem lists, done (#505, Q160).
**M142** the panel editor's follow-ups (the Reason dialog, a branch MCB's label, the
hand-written banner), done (#503, Q158). **M143** the polish rows of `issue-outputs` and
the cheaper readiness call for the lists (Q149 (1)), done (#507, Q161). **M144** the lead's
Loose material rows, done (#501). **M105**, done (#504, psa-devices 1.29.0, Q159).
**M145** the lead's shell rows (the fix button's name, the import checklist, no Help stub,
the shared spacing classes and a test that keeps each screen's style attributes from
going up), done (#508). **M146** one module for a row's name below the app
(`engine/names.py`), done (#509, Q162). **M148** Spares' failure block, done (#512).
**M149** (N13) new parts start as drafts, with the library's polish rows, done (#511,
Q163). **M150** the lists load a project once and the register names panels, done (#513,
Q164). **M147** a generated panel's devices by the page's one name, done (#516, Q166).
**M151** one wording for an engine stop on every page, done (#518, Q167). **M152** a pin
named by its row, the waist mark on the board, a breaker named on Panel layout, done
(#519, Q168). **M153** a KVM part, a third console and the Cisco supply code, done (#521,
psa-devices 1.30.0, Q169). **M154** the design pages follow the build, done (#517, Q165).
**M155** no inline styles on Home, Project and Settings (L1.25), done (#520). **M156** a
model error in the engineer's words (N11.12), done (#515). **M157** one row menu
(N17.12), done (#526, Q170). **M158** the loader's reference messages (N11.11), done
(#528, Q173). **M159** selection against focus on the rack screens (L1.8), done but for
the side bar, which waits for Ali (#527, Q171). **M160** the panel editor's engine-stop
banner and its button's name, done (#524, Q172). **M161** the toasts' lane and the icons
(L1.13, L1.15 to L1.17), done (#523). L11's PDF fix, done (#525). **With these the polish
list (`docs/ui/polish-v07.md`) is done but for the engine's own check messages, which the
golden check report pins.** **M162** is those messages: the engine's check messages in the
engineer's words and a `subject_name` for the screens, done (#534): Ali accepted ADR 0045 on
2026-11-29 (Q175). No golden value moves in it: the keys stay and the names are added beside
them.

**Ali's answers of 2026-11-29, second round, and the milestones they start.** "Build all as
designed" for the seven designed screens, so the recommended answers of Q135, Q153 and Q157
stand; decision D2 (a), "Build a draft" stays the main button, with *Start the next revision*
added; decision D12 (a), a spares rule per catalogue family, with an ADR for his acceptance.

- **M163** (N8) the new-substation setup asks for the design basis; filled-in values are marked
  Assumed. *`setup-design-basis`; the design is M126; ADR 0046 if the stored mark needs one.*
  **Done (#544):** Ali accepted ADR 0046 on 2026-11-29 (Q181).
- **M164** (N9) one rack component and one key map for the Panels board and Panel layout.
  *`panel-layout`; the design is M127; no side bar on a selected unit (Q171).* **Done (#542,
  Q179).**
- **M165** (N10) Parts: the details strip only for the focused row; structural actions with an
  unsaved draft. *`parts-network`; the design is M125.* **Done (#541, Q178).**
- **M166** (N2) the Library list's search, filters and sortable columns. *`library-parts`; the
  design is M140.* **Done (#539, Q176).**
- **M167** (N12) seven more fields in the device editor. *`library-parts`, after M166.* **Done
  (#546, Q183).**
- **M168** (N19) the Library detail pane's figures and sources, where used, and one part picker
  on every screen. *`library-parts`, then `parts-network`; the design is M135.* **Done:** the picker
  (#548, Q184) and the pane with where used (#550, Q185). The other screens that pick a part
  adopt the picker next, one call each.
- **M169** the keys and words dialog (the rest of N16). *Lead; the design is M140.* **Done
  (#537);** each screen registers its own keys.
- **M170** (N15) *Start the next revision*. *`issue-outputs`; no design, one button and one
  dialog from the existing components, recorded by `ui-design` afterwards.* **Done (#540,
  Q177).**
- **M171** (N20) spares for breakers and terminals by a rule per catalogue family (ADR 0047,
  Proposed, for Ali), and the fibre-core check against the patch panel. *Lead,
  `issue-outputs`.* **The spares rule is done (#545):** Ali accepted ADR 0047 on 2026-11-29
  (Q182); its rows on Settings are M175. The fibre-core check is not started.
- **M172** the engine's stops in the engineer's words, under ADR 0045's rule (Q161 (3) (a)).
  *Lead; about twenty sentences.* **Done for the lead's modules (#538) and
  `panel-detailing`'s (#543, Q180);** three sentences in `engine/network.py` and one in
  `engine/layout.py` are left.
- **M173** `docs/ui` follows what was built in this round. *`ui-design`.* **Done (#549, Q186);**
  a second pass records M163, M167 and M168.
- **M174** a Library change set whose only edit is a note is applied, with an amendment to ADR
  0037 that Ali accepted on 2026-11-29 (Q183 (1) (a)); the device editor keeps the focus on
  Tab. *`library-parts`.* **Done (#552);** the editor also keeps a click on Save, through the
  shell's delayed redraw.
- **M175** the spare families on Settings › Design basis. *`setup-design-basis`.* **Done
  (#553);** the Spares page reads its list again after a save.
- **Release v0.8.0** when M174 and M175 are in and the whole gate passes (Ali, 2026-11-29).
  **Done (#554, #555):** released on 2026-11-29.

After v0.8.0, the follow-ups its builds named (one agent each, none needing a decision):

- **M176** the fibre links against the patch panels' cores (N20's other half; the workflow
  review's finding 11), the network step's three stops (ADR 0045), the Parts setup card's
  "Confirm the design basis" step, the focus on a Parts row reached by its id, the "24 V DC
  supply" mark at rest. *`parts-network`.* **Done (#561, Q187);** the check's name on Checks is
  the lead's line.
- **M177** the racks' "Keys:" line from the key registry, the layout's stop, the drag captions
  in the design's words, the U in the Move… dialog. *`panel-layout`.* **Done (#562, Q191);**
  the line was sent back once (four lines) and is three.
- **M178** the Library's own part fields on the picker, Health on the *Where used* scan, the CSV
  preview and the save agreeing. *`library-parts`.* **Done (#563, Q188, Q189).**
- **M179** the second pass of `docs/ui` over v0.8.0. *`ui-design`.* **Done (#557, Q194).**
- **M180** *Start the next revision* from Project › Documents. *`setup-design-basis`, with the
  Build-screen change by the lead.* **Done (#559, Q192).**
- **M181** the panel editor's *Add device…* on the picker, a typed heater rating clearing its
  stop, stray strip overrides listed with *Clear*. *`panel-detailing`.* **Done (#560, Q188,
  Q190);** `HousekeepingBranch.rule_rating_a` may be 0 (no rule gives a rating).
- **M182** Build's clause about assumed design values, Spares on the picker, a test that every
  check the engine can write has a name on Checks. *`issue-outputs`.* **Done (#558, Q193).**
- **M183** the picker offers a substation's own as-ordered (derived) parts to the panel editor
  and Spares again (Q188 (1)), moves to a file of its own (Q184) and shows the supply reason in
  the open row. *`parts-network`, the two screens' one-word changes by the lead.* **Done (#568,
  Q195).**
- **M184** the device editor's "In use" banner and delete warning on the *Where used* scan
  (Q194 (2) (a)); Successor on the picker. *`library-parts`.* **Done (#569, Q196).**
- **M185** the register band's *Add* in view at 1280 px (Q192 (3) (a)). *`setup-design-basis`;
  the lead's stylesheet fix: the register's hidden cell labels no longer widen the page.* **Done
  (#567, Q197).**
- **M186** Loose material redraws through the shell's delayed redraw: a click on Save straight
  after typing was lost and Tab left the focus on the page. *Lead.* **Done (#566).**
- **M187** Loose material › *Add from library…* on the picker. *Lead.* **Done (#570).**
- **M188** Panels › *Add hand-written panel…* picks its first device with the picker.
  *`panel-layout`.* **Done (#572, Q198).** N19 is then on every screen.
- **M189** a mirror panel's own options can be edited on its Options and Terminals tabs (Q180
  (2) (a)); a mirror may set any option, and the loader lays its values over the mirrored
  panel's. *`panel-detailing`.* **Done (#573, Q199).**
- **M190** the row menu shows a key per item; the Parts row menu names Alt+↑ and Alt+↓
  (Q178 (2) (a)). *Lead.* **Done (#571).**
- A fix outside a milestone: `round_trip.set_comment` keeps the blank line after a block
  (#564, M170's report).
- **M191** the third pass of `docs/ui` over M176 to M190. *`ui-design`.* **Done (#575,
  Q200);** what is designed and not built is down to the picker's "No library is
  installed" state and Home and End in tab lists.
- **Release v0.9.0** (Ali, 2026-11-29: "release v0.9.0 now"): M176 to M191; the changelog
  section is on main; the bump follows.

### M101–M105 — Library expansion (audit of 2026-11-27)

Ali asked on 2026-11-27 for a deep audit and a task for the library builder. The audit is
[`2026-11-27-repo-audit`](superpowers/specs/2026-11-27-repo-audit.md), with the workflow review
[`2026-11-27-workflow-review-after-v0.6`](superpowers/specs/2026-11-27-workflow-review-after-v0.6.md)
beside it; the tasks, with what each one does and how it is checked, are in
[`2026-11-27-library-expansion`](superpowers/plans/2026-11-27-library-expansion.md). **Started
2026-11-28 with the gap closure (Ali: "I want everything to be closed").** Golden values unchanged; new parts go in
`data/library/additions.yaml`. Q110–Q113 are on their recommended answers until Ali answers.

- **M101 — Function tags from what a part already states.** *`library-parts`.* Ports by speed and
  medium, the total port count, the supply voltage, dual supply, the -40 °C class and rack
  mounting, written by `data/library/build.py`. No research, no model change.
  **Done (#490, psa-devices 1.28.0):** the tags `N-port`, `<speed> SFP`,
  `<speed> <medium>`, the supply as the picker spells it, `dual feed`, `-40 °C` and
  `rack`. Q150.
- **M102 — Records for the parts that complete features.** *`device-research`; Q111, Q112.*
  **Done (#450):** 23 records (finding 35); no smoke detector, no SEL SFP temperature, no
  Siemens 10G multimode SFP and no Hubbell cord could be sourced (Q119). Patch
  cords with a medium and a length, the heater, hygrostat, smoke detector and door switch, SEL
  SFPs, 10G and 100M single-mode SFPs, MCB ratings above 16 A, the Hubbell shelves' fibre counts
  and two alternatives' ports.
- **M103 — Those records as library parts.** *`library-parts`; after M102.* **Done (#480,
  psa-devices 1.26.0):** the audit's failing builds pass as tests; the smoke detector and
  the door switch roles stay unset (Q138). With guards in
  `tests/unit/test_shipped_library.py` and five builds that failed in the audit and must pass.
- **M104 — Records for new device classes.** *`device-research`; Q113.* *First run built
  (#461): 15 records (finding 36); a second run looks for a gateway family, RedBoxes and
  media converters, and DC/DC converters (Q127).* KVM and console, serial
  servers, a second gateway family, clocks and time distribution, servers, monitors and
  printers, more RedBoxes and media converters, copper patching, station routers; converters as
  records only.
- **M105 — Those records as library parts.** *`library-parts`; after M104.* **Done (#504,
  psa-devices 1.29.0):** 14 of the 22 records are parts; 8 are left out, each with its
  reason in a test (Q159). The research on their open ends is finding 38 (#510).

The audit's other findings (its section 5, rows 1 to 6 and 10 to 12) have no number yet: an MCB
rating the set lacks crashing the build and the panel editor, the supply check without a design
basis, checks that read the built BOM, the SFP of another make, the DC main against its
branches, libyaml and the device-db cache. Each gets its milestone when Ali picks it.

## 5. Testing strategy

- **Unit (TDD):** one test per rule, named after it, in `tests/unit/`.
- **Golden (`tests/golden/`, marker `golden`):** build from `examples/` and assert
  the values the spec states. Initial list:

  | Area | Expected (spec section) |
  | --- | --- |
  | Tags | PSA1-L2-ESW-A01; PSA1-L1-ESW-A11 to A16; PSA1-EXT-ESW-A; PSA1-EXT-FW-A; PSA1-FOPP-CCR-A01; PSA1-DHPCC-GW-1; PSA2-L2-ESW-B01; PSA2-L1-ESW-B11 to B16; PSA2-DHPCC-GW-2 (Tag naming conventions) |
  | DC branches | 13 per feed in 001/002 (10 used + 3 spare), Q1.2–Q1.7 = six L1 switches, firewall on Q1.10/Q2.10; 4 per feed in 003, 2 in WS (Derivation rules → DC) |
  | MCB ratings | branches 2 A; Q1/Q2 16 A in 001/002, 6 A in 003/WS; CINC 6/16/6/6 A; AC branches per the AC rule; codes A9F742xx, aux A9A26924 |
  | Aux contacts | DC 4/4/2/2; AC 3/3/3/1 |
  | Terminal blocks | every cell of the "Terminal block quantities (group G)" table |
  | HWIO | 17, 17, 6 |
  | Power | DC 2,177.5 W, AC 1,090.3 W, total 3,267.8 W |
  | Heat | 391, 391, 172 m³/h vs 716; Σ 954.8 vs 2,148 m³/h; WS A 4.848 m², ΔT 6.96 °C |

- **Writer:** reopen the generated file with openpyxl; assert formulas, styles,
  merges, hidden column H, print settings, header/footer strings.
- **Formula evaluation:** evaluate the written formulas in tests so the live
  workbook gives the same totals as the engine (Q15).

## 6. Open questions

Each has a proposed default that the plan assumes until Ali answers.

**Q1 — Example data is not in the spec (blocks M1 and the golden tests).**
*Resolved 2026-10-28:* Ali uploaded the example workbook; `examples/` is transcribed
from it (ADR 0010). The workbook itself stays out of git.
Still to add: `examples/assets/logo.png` (binary, not yet committed). `logo:` is
commented out in `examples/project.yaml` until it lands; the header writer
milestone needs it.

The spec gives rules and totals but not the per-device data behind them: most
unit wattages, full group B/C/D row lists, ordering codes, descriptions, port
plans, the WS console and loose-material rows, the enclosure codes, document
numbers, and the logo. Without them `examples/` can't reproduce 2,177.5 W /
1,090.3 W except by back-solving.
*Ask:* please upload the example workbook (.xlsx) the spec was written from, or
a device list with wattages. I'll transcribe it into `examples/` and keep the
workbook out of git (or under an explicit, git-allowed `tests/reference/` if you
want a cell-by-cell comparison).

**Q2 — Hidden masters + issued copies, or one sheet per cabinet?**
"Workbook map" lists hidden masters and issued copies; OUT-3/OUT-4 say one BOM
sheet per cabinet with HWIO hidden. *Default:* OUT-4, one sheet per cabinet
(ADR 0004), title row 90 pt, sheets named `1`–`4`.

**Q3 — Main MCB sizing rule doesn't reproduce 16 A.**
"Next standard size above ΣQ, minimum 6 A" with the catalogue sizes 1/2/6/10/16 A
gives 10 A for ΣQ ≈ 7.1 A, but the example uses 16 A. *Default:* implement the
rule with a configurable factor (e.g. size above 2 × ΣQ, or a minimum-16 A rule
for network cabinets) only after you confirm which one; until then the example
uses `main_mcb_override_a: 16` on 001/002 and the check report flags it.

**Q4 — Cabinet 003 ventilation contradicts the rule, and the rule is circular.**
Cabinet 003 needs 172 m³/h ⇒ about 420 W. With the 001 enclosure size
(2100 × 1000 × 800, not stated for 003) natural convection gives
A ≈ 7.92 m², ΔT ≈ 9.6 °C ≤ 10 °C, so the rule picks filters, yet the example
has fans, three thermostats and a 12-way THF strip. Also, the fans and
thermostats are themselves AC loads in the heat total. *Default:* decide
ventilation from the heat of everything except the ventilation parts, apply the
rule, and set `ventilation: forced` on 003 in the example. Alternatively the
rule may need a margin (e.g. ΔT ≤ 0.9 × (TMax − TInt)).

**Q5 — HWIO contributions don't add up to 17.**
*Workbook:* the rows are L2 switch 1, the six-L1-switch row 10, EXT switch 1, AC aux
contacts 3, DC aux contacts 2 (= 17); cabinet 003 is GPS 1 + 3 + 2 (= 6). The example
sets the L1 row's 10 as a per-row override until the rule behind it is known.

The listed contributions (1 per L2/EXT switch, 3 AC aux, 2 DC aux) give 7 for
cabinet 001, while the library example gives an L1 switch `hwio_points: 1`.
*Default:* per-row values come from the library (`hwio_points` per unit) and
from the commodity catalogue for aux contacts; I'll fit them to 17/17/6 once
Q1's data arrives. Note XDIN = 40 = 17 + 17 + 6, so XDIN looks like "total
project HWIO"; confirm, and confirm the WS console contributes 0.

**Q6 — Terminal quantities without a stated rule.**
X4-DC1/DC2 "rounded up to 32 in network cabinets" (from 28; rounding step
unknown), THF 12 vs 5, X-AC and X-DC 6 vs 4, XIP 40/40/12, XDIN 40.
*Default:* implement the rules that are stated; for the rest, take defaults by
panel `kind` (network/control/console) from the example values, overridable by
`terminal_overrides`. Please give the real rules if they exist.

**Q7 — Branch MCB rating.** Column P is ⌈O⌉ but the catalogue only has
1/2/6/10/16 A. *Default:* rating = smallest catalogue size ≥ max(min_branch_mcb_a, ⌈O⌉).

**Q8 — Fan throughput: per fan or per cabinet?** 716 m³/h is compared with each
cabinet's requirement and 3 × 716 is used for the line-up, but each cabinet has
2 fans. *Default:* 716 m³/h is the cabinet's total (the fan pair); the library
`fan.airflow_m3h` is per fan and the check uses the pair's figure. Please confirm.

**Q9 — Fixed print areas.** A1:L97, A1:M66, A1:N70 fit the example only.
*Default:* compute print areas from the last used row and column.

**Q10 — Revision comparison input (OUT-8).** *Default:* both a manual list in
the panel file (`revision.highlight`) and `bomgen build --compare previous.xlsx`
that highlights cells whose value changed.

**Q11 — Calculation sheet header details.** The `<scope>` in "Power Consumption
for <scope>" and the calc-sheet header font size are not defined. *Default:*
scope is a per-document field in `project.yaml` (e.g. "GIS Substation PSA
System"); project name bold at 20 pt on calculation sheets. *M5:* 20 pt is the
cap; a calculation sheet uses the largest size whose three header lines, scaled
with the sheet's print scale, fit between the header and top margins (17 pt on
Power Consumption and Heat Dissipation, 11 pt on Heat Calculations).

**Q12 — Tags that don't fit `<PANEL>-<LEVEL>-<TYPE>-<LAN><NN>`.** FOPP
(`PSA1-FOPP-CCR-A01`) and gateways (`PSA1-DHPCC-GW-1`, numbered by LAN index).
*Default:* optional `tag_pattern` per library device with fields `{prefix}`,
`{level}`, `{type}`, `{lan}`, `{lan_index}`, `{nn}`; panel `tag` override wins.

**Q13 — Single-fed external DC loads.** The annunciator is loose material but its
QCOD-1, X-ANN strip and change-over diodes sit in cabinet 003. *Default:*
`loose_material.items[].fed_from: psa3` decides which panel gets the QCOD
circuit, and the load appears in "Power Consumption for External Equipment" and
"PSA Auxiliary Equipment" (excluded from the fan check).

**Q14 — Merge examples mix sheets.** "Formatting → Merges" lists cell ranges from
different sheets (B4:B7 FOPP on 001, B6:B10 Axion on 003, B49:B50 annunciator on
sheet 4). *Default:* merges are computed from parent/child spans; the listed
ranges become golden assertions per sheet once Q1's data fixes row positions.

**Q15 — How to evaluate formulas in tests.** *Default:* `pycel` (pure Python,
dev dependency) to evaluate the workbook in pytest; optionally a LibreOffice
headless recalc job later to prove "opens without repair" (OUT-1).

**Q16 — UI platform.** *Resolved 2026-10-28:* Ali wants an installable,
shareable Windows app whose UI is designed with the impeccable skill, with
device-library updates shipped as packages (M8–M11). *Proposed stack:* ADR 0007
(pywebview + PyInstaller + Inno Setup) and ADR 0008 (`.bomlib` packages).

**Q17 — Writer library (ADR 0003).** *Resolved 2026-10-28:* Ali chose
XlsxWriter for writing and openpyxl for reading back in tests.

**Q18 — Who publishes library updates, and must they be signed?** *Default:*
you (or a named owner) build `.bomlib` packages with `bomgen library pack`;
packages carry checksums but no signature. If packages will travel by email or
shared drives, I suggest signing them with an Ed25519 key you hold, so the app
rejects tampered or unofficial libraries.

**Q19 — Installer code signing.** Unsigned installers trigger a Windows
SmartScreen warning. *Default:* ship unsigned with instructions; add signing if
you have (or buy) a code-signing certificate or use Azure Trusted Signing.

**Q20 — Install scope and Windows versions.** *Default:* per-user install, no
admin rights, Windows 10 (21H2+) and 11, 64-bit; WebView2 runtime is part of
both and the installer bootstraps it if it's missing.

**Q21 — Should projects travel with the library?** *Default:* a project file
records the library name and version; when sharing a project with someone on
an older library, the app tells them which `.bomlib` to import. Alternatively
a project can be exported as a bundle that includes its library snapshot.

**Q22 — Mistakes in the example workbook.** *Resolved 2026-10-28:* Ali: "fix it". The
generator writes the corrected values and the golden tests expect them: cabinet-1
Power Consumption AC rows reference cabinet 1's own BOM (the workbook points at
`Panel 3`); the External Equipment DC row divides by 125 V (not 230 V); `PSA2-XPS`
uses UT-2.5-MTD code 3064085 (not 3064086); `Panel 3`'s title reads 003; the
XRTAC-C1…C6 strips sit with the other group G strips before grounding; the WS QCOD
branch MCBs are 2 A, A9F74202 (the workbook text says 2A but uses the 1 A code).

**Q23 — Issued sheets differ from their masters.** Issued sheets `1`/`2` list the EXT
switch as a Ruggedcom RST-2228 and the L2 1G/100M MM SFPs as 18/6; the masters list a
SEL-2730M and 15/2. *Default:* the masters, because Power Consumption reads them and
they reproduce the spec's totals. Waiting for Ali.

**Q24 — Document register per project or per substation.** *Resolved 2026-10-28:*
per project, listing the documents per substation (ADR 0012).

**Q25 — Blank plates in the BOM.** *Resolved 2026-10-28:* Ali: not in the BOM; the
blank space only counts toward the panel's usable 32U (ADR 0013).

**Q26 — Where common devices go.** *Resolved 2026-10-28:* Ali: in the same panels as
the A/B pairs, not in their own panel (ADR 0013, rule R6).

**Q27 — Ring topology rule.** *Resolved 2026-10-28 by default:* two ports per ring,
`ring_max_switches` 6, both user-editable (ADR 0013).

**Q28 — L1 uplinks in a star.** *Resolved 2026-10-28:* Ali: one uplink from each L1
switch to its own L2 side, and the A and B switches of a pair interconnected
(ADR 0013, rule R1).

**Q29 — Thermostat load and fan airflow in the library defaults.** The device
research (`docs/device-db-findings.md`, items 1 and 2) found that the SK 3110.000
thermostat's "30 W" is a contact switching rating, not a load, and that 716 m³/h is the
SK 3243.100 fan's free-blowing 60 Hz figure. *Resolved 2026-10-28:* Ali: the example
and golden values stay as the issued workbook. Future library default: SK 3110
thermostat 0 W; SK 3243.100 fan 460 m³/h with the SK 3243.200 outlet filter (60 Hz),
so the per-fan airflow changes from 358. Applied when the library defaults are next
revised, not to the example. *Applied 2026-10-31* in the shipped library, psa-devices 1.9.0
(overrides in `data/library/additions.yaml`).

**Q30 — Where a device's loose items go in the loose-material table.** *Resolved 2026-10-28:* Ali chose
"Keep all the defaults": the default below stands. The workbook
lists the GPS clock's accessories (`Aux` rows 53–57) between the software and the
cables; nothing in the inputs says where they belong. *Default:* the project's
`loose_material.items` in order, then each device's `loose_items` as one block in
panel order (ADR 0014). If the workbook order matters, `loose_material.items` would
need a marker naming the device whose loose items go at that position (a schema change).

**Q31 — Group A–D rules the spec states only by example** (review of the M2 PR;
defaults in ADR 0014). *Resolved 2026-10-28:* Ali chose "Keep all the defaults"; items 1–4
stand as written:
1. The loose-material title line 2, "PSA Panels Loose Material and Auxiliary
   Equipment", is a constant; the spec only says the table has a title block.
   *Done in M1b/M3:* `loose_material.title`, with that text as the default.
2. Which SFP part serves a port: matching speed and media, then the host's make,
   then library order. *Alternative:* name the SFP part on each port allocation.
   Cable managers and serial cables likewise take the first library record of
   their category.
3. Cable managers = one per switch and patch panel unit ("roughly one per
   rack-mounted switch/patch panel"). *Confirm:* firewalls, gateways and RTACs get
   none.
4. Natural ventilation takes 2 vent filters (the workbook's WS console); the spec
   says "vent filters" without a count.

**Q32 — Cable managers against the usable 32U.** Cable managers are 1U each,
nine per network cabinet today (spec: "roughly one per rack-mounted switch/patch
panel"). *Resolved 2026-10-28:* Ali: they count against the 32U. Each rack switch,
firewall or patch panel unit carries a 1U cable manager directly under it as one
block with no blank plate inside (ADR 0013); generated panels take the
cable-manager count from the layout.

**Q33 — FOPP-96SM rack height.** The datasheet was not found; the device database
assumed 2U from Hubbell's 48-fibre 1U unit (`data/device-db/`, PR #18).
*Resolved 2026-10-28:* Ali: 1U. The device database and the example library are updated
(done in #33: FOPP-96SM `height_u: 1`).

**Q34 — Group E–H rules the spec states only by example** (M3; ADR 0014).
*Resolved 2026-10-28:* Ali accepted all four defaults below, including no XDIN row
when the HWIO total is 0 and no override is set:
1. Strips follow the order of the example's group G rows ('Panel 1', 'Panel 3'): the
   fixed strips, then the device strips (library `terminals`) after X-ANN and before
   XIP: the per-unit strips (Axion DI slots XDIPD–XDIPG) in group B order, then
   XDIN, then the per-serial-port strips (XRTAC-C1…C6). A rule without `{n}` or
   `{slot}` gives one strip of count × units.
2. XDIN appears with the DI slot strips. *Default:* its quantity is the
   substation's HWIO total (17 + 17 + 6 = 40, the spec's "hardwired DI count");
   `terminal_overrides` wins. Its text is fixed: "Knife Disconnect Terminal Blocks
   For DI Negative". With an HWIO total of 0 and no override, no XDIN row is written.
3. The console's aux contacts carry HWIO 0 (`Aux`!H21 and H31 are blank); other
   kinds count 1 per AC aux contact and 2 for the DC mains.
4. Descriptions are written one way in every cabinet: MCBs "2A, 2P MCB For …"
   (the spec's example reads "2A,2P", the workbook mixes both), spares "SPARE",
   one text per terminal strip, the console's CINC "Main Auxiliary AC Supply"
   (`Aux` reads "Non-UPS AC Supply"), and a branch load named by its tag without the
   prefix ("SRV/OAS/EAS PS1"; `Aux` reads "OAS PS1").

**Q35 — Branch MCB sizing rule** (M15; backlog point 3). *Resolved 2026-10-28:* Ali chose
"Computed, 2 A floor". A branch MCB is the smallest catalogue rating that meets all three:
at least 1.3 × the running current, at least the inrush current divided by the MCB set's
magnetic trip multiple (C curve: 5) when the device has an inrush figure, and at least 2 A.
This replaces the per-device `min_branch_mcb_a` as the floor (ADR 0019).
Ali also chose "Ignore spikes under 10 ms": the inrush counts only when it lasts at least
`inrush_min_ms` (10 ms) or no duration is given, and a DC load uses the set's DC trip multiple when
it has one. A device with no inrush figure is sized by the running current and the floor.
Spec v2.1 carries this rule (Derivation rules → DC distribution, Branch rating; #234).

**Q36 — Where loose material goes** (M18; backlog point 6). *Resolved 2026-10-28:* Ali chose
"Its own sheet". Loose material moves off the WS console sheet onto a "Loose Material" sheet,
placed after the cabinet BOM sheets and before Power Consumption. This overrode the spec's
OUT-3 and its loose-material table on sheet 4 (ADR 0020); spec v2.1 says so itself (#234).

**Q37 — Default MCB set for the 125 V DC feeds** (M14, M15). *Resolved 2026-10-28:* Ali chose
"Keep iC60N as default". The Schneider iC60N 2P (A9F742xx) is rated to exactly 125 V DC, while the
battery floats at about 135–140 V. It stays the default; the DC-rated ranges (Schneider C60H-DC,
ABB S200M UC, Siemens 5SY5) become selectable brand sets (M14). The check report warns when a
DC MCB's `dc_rating_v` or a DC-fed device's `input_v_max` is below `dc_float_v` (140 V).
Spec v2.1 carries the float-voltage check (Derivation rules → DC distribution, Float voltage; #234).

**Q38 — Datasheet data in the shipped library** (M14; backlog point 3). *Resolved 2026-10-28:*
Ali chose "Real data in shipped library only". The researched datasheet inrush (SEL originals) and
DC input ranges go into the library the installer ships (psa-devices 1.1.0), so real projects size
their branch MCBs from them under Q35. `examples/library.yaml` stays the spec's example project
without them, so the golden values do not change. Both libraries are generated from
`data/device-db`; `release.yml` points at the shipped one.

**Q39 — Separate AC and DC MCB brands** (M13, M15; backlog point 3). *Resolved 2026-10-28:*
Ali chose "Separate AC and DC choices". A project or substation can choose the DC MCB brand set
apart from the AC one, so a DC-only range (for example C60H-DC under Q37) can feed the DC branches
while the AC branches keep an AC-rated set. The proposed shape, for ADR 0023: a
`catalogue_choice` key `mcb_dc` that falls back to `mcb` when unset, so existing projects and the
golden values do not change; `mcb` still refuses a brand that is not AC-rated (#145). The model, loader and
schema take the key; the engine sizes DC branches, mains and CINC from the DC set.
Spec v2.1 describes `mcb_dc` (Derivation rules → Breaker part numbers; Inputs, 2; #234).

**Q40 — Power footnote in the print area** (M5–M6; #157). *Resolved 2026-10-28:* Ali chose
"Print it". The printer footnote rows under the NOTES on the Power Consumption sheet are inside
the print area, which now ends after the last footnote row instead of at the reference
workbook's A1:L97. This corrects the reference, where the footnote is on the sheet but does not
print.

**Q41 — FGR-60F below the DC float voltage** (M14, M15; #171). *Resolved 2026-10-28:* Ali
chose "Keep it, accept the warning". The FortiGate FGR-60F's datasheet DC input stops at 125 V,
below the 140 V float, so `dc_float` warns for it on every build that uses it, as for the iC60N
under Q37. It stays the default firewall in the shipped library; no DC-rated alternative is
researched.

**Q42 — What sets a device's data** (M20, M23). *Resolved 2026-10-31:* Ali chose "The dropdown
pick". Height, power, supply and the other values come from the library part picked in the
Parts page row and are shown next to it; any of them can be overridden for this design (ADR 0024).

**Q43 — The part number box** (M20, M23). *Resolved 2026-10-31:* Ali chose "Free text printed on
the BOM". The text goes in the ORDERING CODE column in place of the library's `ordering_code` or
`model`, because the library has the model but not the project's part number.

**Q44 — Network fine tuning** (M23). *Resolved 2026-10-31:* Ali chose "A subsection under the IED
count and topology". Ring size, uplinks, interlink, L3 uplinks and the spares move to the Parts
page; the L1 ranking table goes, and the L1 switch is picked in its row.

**Q45 — KVM and console height** (M21). *Resolved 2026-10-31:* Ali chose "A project setting,
height in mm from the floor". Default 1000 mm, marked ASSUMED.

**Q46 — Where the lowest rack U sits** (M21). *Resolved 2026-10-31:* Ali chose "A project setting
in mm above the floor, base frame included". Default 200 mm, marked ASSUMED.

**Q47 — Does priority choose the panel** (M21). *Resolved 2026-10-31:* Ali chose "No". Devices go
to panels as today, in equipment order (ADR 0013); priority only orders the stack inside each
panel.

**Q48 — Preview content** (M24). *Resolved 2026-10-31:* Ali chose "A per-device table and a front
view of each panel". The table shows panel, position, watts, supply and the MCBs; the front view
is an elevation per panel.

**Q49 — SFP selection** (M20, M23). *Resolved 2026-10-31:* Ali chose "One SFP model per media and
speed the switch needs". The sizing still computes the counts; a missing choice keeps today's
automatic pick.

**Q50 — Drag and drop in the panel views** (M19, M24). *Resolved 2026-10-31:* Ali chose "Both".
The Panels board's dragging does not work in the installed app and is fixed (M19), and the
Preview's panel elevation gets dragging too (M24).

**Q51 — Annunciator mounted in a panel** (M23 onwards). *Open.* Design §10 assumes the annunciator
goes to loose material by default, with a "Mount in panel" switch on its Parts row for a panel
annunciator. No M22 spec or engine rule covers the switch yet, so M23 leaves it out. To ask Ali:
is a panel-mounted annunciator needed, and if so, which panel takes it?
M45 makes the default real: an annunciator row goes to loose material, fed from panel 001.

**Q52 — AC branch MCBs for VAC devices** (M25). *Resolved 2026-10-31:* Ali chose "one AC branch
MCB per VAC unit, after the socket". A1 approved the rest (ADR 0025, accepted by Ali 2026-10-31): branches in group B
order before the spares, sized by `branch_sizing` on the AC set; the spare stays the largest
housekeeping branch; CINC is raised above the largest VAC branch and to the panel's AC design
current (Ali confirmed the raise, 2026-10-31); an alarmed part adds an AC aux contact; the load text is the
unit's short tag.

**Q53 — Device nameplates** (M26). *Resolved 2026-10-31:* Ali chose one "Device nameplate" row per
panel whose quantity is the panel's tagged devices, and a sheet listing every plate's text. A1
approved the rest (ADR 0026, accepted by Ali 2026-10-31): group B units with a tag only; the last row of group H;
the part from a new optional housekeeping role (NAMEPLATE-0828805, researched by A4); the sheet
after Loose Material.

**Q54 — Power of the -2 generation SEL computers** (contractor delivery 2026-10-31). *Answered
by Ali 2026-11-01: typical, applied in psa-devices 1.12.0.* The delivery gave SEL-3555-2 and
SEL-3355-2 480 W each (2 x 240 W, the SEL-9331 HV supply's peak input burden, PDS3555-02 p. 11 and
PDS3355-04 p. 8) and SEL-3560E and SEL-3560S 240 W each (one supply's peak burden, PDS3560-01
p. 11), all basis computed or assumed. SEL also publishes minimum, typical (25-50 % load) and
maximum consumption (PDS3555-02 p. 13, PDS3355-04 p. 11, PDS3560-01 p. 14). The library uses
typical with the SEL-9331 supplies fitted: 45 W for the SEL-3555-2 and SEL-3355-2 (35 W base plus
10 W for the second supply) and 35 W for the SEL-3560E and SEL-3560S (25 W base plus 10 W for the
SEL-9331). For comparison, the library's SEL-3555-GW is 73 W, SEL-3555-RTAC 62 W and SEL-3355 91 W.

**Q55 — Categories for the contractor's other part types** (contractor delivery 2026-10-31).
*Open.* Five of the delivery's categories have no library category: security_sensor (15 parts),
fibre_channel_switch (4), storage (3), data_diode (2) and server (1). A category decides a part's
BOM group (spec: How each panel BOM groups its materials; Inputs the tool needs, `category`).
Recommendation: no change until a project needs one; the 25 parts stay in
`data/device-db/contractor-2026-10-31/`. Ask Ali when a project does.

**Q56 — Level of the HWIO chassis** (ADR 0030). *Answered 2026-11-01: keep it as it is.* The Axion I/O chassis (SEL-2240) has no
L2 link. Is it L1 (bay I/O) or L2? Until Ali decides, it keeps PSA3-HWIO.

**Q57 — Tag of the workstation monitor** (ADR 0030). *Answered 2026-11-01: keep it as it is.* NAP-F23 is a workstation peripheral
with no network link. Does it get a level, side and number? Until Ali decides, it keeps
WS-MONITOR.

**Q58 — Level of the FOPP** (ADR 0030). *Answered 2026-11-01: keep it as it is.* PSA1-FOPP-CCR-A01 has a side and a number, and
CCR stands where the level goes. Keep it, or make it L2 or L3? Until Ali decides, it is unchanged.

**Q59 — Type code of the example's combined workstation** (ADR 0030). *Answered 2026-11-01: it keeps SRV/OAS/EAS.* The example's one
SEL-3355 serves as DA server, operator and engineering workstation, so it keeps SRV/OAS/EAS
(WS-L2-SRV/OAS/EAS-A01). The `da_server` role gives SRV. Are both codes right?

**Q60 — Housekeeping and accessory tags** (ADR 0030). *Answered 2026-11-01: they keep their short labels.* IL, FAN, TH, IPR, COD, FILTER,
Keyboard & Mouse and Cable Manager have no level and keep today's tags. Confirm they stay outside
the device tag rule.

**Q61 — Sheet 4's header row height** (M33; audit 2026-10-31, ENG-11). *Answered 2026-11-01: follow the spec, 53.1 on sheet 4.* The spec
(Formatting, panel BOM) gives header row 2 a height of 26.25, or 53.1 on sheet 4; the writer uses
26.25 on every sheet. M33 left it out as a spec-versus-code question. To ask Ali: follow the
spec, or change the spec to 26.25?
"Sheet 4" is read as the console panel (`kind: console`): the example's sheet 4 is the WS
console, and the kind names the same cabinet in any project (A1, 2026-11-01).

**Q62 — A new substation's seeds** (M51). *Answered 2026-11-03: prefill, previous substation first.* A blank substation gets the example's cabinet
number pattern, cabinet name, tag prefix, enclosure (Rawabi fixed frame 2100 × 1000 × 800, top entry)
and "TBD" document numbers, the uncertain ones marked ASSUMED. M51 adds a setup step to the New
substation dialog. Prefill it with these values, or the previous substation's when there is one
(recommended), or start it blank so every value is typed? M51 prefills.

**Q63 — Where substation templates live** (M55). In the project folder as
`templates/*.yaml`, so they travel with the `.bomproj` (recommended), or in the app's home folder,
shared by every project on the PC? *Answered 2026-11-03: the project folder.*

**Q66 — Lengths of suggested cables** (M65; ADR 0035). *Answered 2026-11-04: defaults per link
class.* In-cabinet 2 m, inter-cabinet 5 m, an external link at its own `cable_length_m`, all
design-basis defaults (`design_basis.cables`) and editable on each accepted row.

**Q67 — Where prepared, checked and approved names print** (M66; ADR 0036). *Answered 2026-11-03: the history sheet only, footer as it is.* The register
gains the three names per document. They print on the Revision History sheet (ADR 0035) for each
recorded issue. To ask Ali: the history sheet only, with the footer as it is (recommended); also in
every sheet's page header; or on a cover sheet.

**Q68 — "Exactly n panels"** (M62). *Answered 2026-11-03: offer At most n only.* The plan offers Automatic, Exactly n and At most n. The fill
already opens the fewest panels, so Exactly n only differs from At most n when the devices fit in
fewer: spread them evenly, keep the spare panels empty, or offer At most n only (recommended: the
Panels board already opens a new pair when a device is dragged onto it). M62 ships At most n
(`layout.max_panels`); there is no `panel_count`.

**Q69 — Power figures no datasheet states** (M67, ADR 0037 item 6). *Answered (Ali, 2026-11-04): `assumed`, the ref naming the workbook*, as shipped in psa-devices 1.16.0. Seven original
parts carry the spec's example workbook power, which their datasheet does not state (SEL-3355
91 W against 189 W at most; SEL-2488, SEL-3555-RTAC, SEL-3555-GW, SEL-2240, NAP-F23, IPR-2903685).
Source them as `assumed` naming the workbook (recommended: Parts and Checks then flag them until
someone confirms the watts), as `datasheet` citing the workbook, or with a fifth source kind for
the client's documents (amends ADR 0037)? Parts and Checks flag them until a datasheet or a
measurement confirms the watts.

**Q70 — The quick IED count on mixed-media L1 switches** (M60, ADR 0034 item 4). *Answered (Ali, 2026-11-04): keep today's rule*, as shipped in M60a. A
schedule matches each IED port to a switch port of its speed and media (fixed ports their own,
SFP slots any media of their speed). Should `ied_count` keep today's rule, every IED port counts
whatever its speed and media (recommended: no project's switch count moves), or act strictly as
n dual 100M MM IEDs, so copper and 1G IED ports stop counting? The two differ only on L1 switches
with IED ports of more than one speed or media.

**Q71 — Where a suggested cord is counted** (M65; ADR 0035). *Answered 2026-11-04: once, at the
link's upper end.* A link has two port plan ends (an L1 uplink and an L2 downlink). Count each
link once at its upper end, the L2 switch's downlinks, L3 uplinks and external links, with the L1
A-B interlinks once from side A and ring links once per neighbour pair. The example gives 40 MM and 4 SM
cords.

**Q65 — How the spares list sets spare quantities** (M64, ADR 0035). *Answered 2026-11-04: percent,
minimum one.* Spare = installed × the policy's percent for each chosen category, rounded up, at least
the minimum, every line editable with items added or left out; the same with no minimum; or no rule,
every spare typed. `spares_policy.minimum_per_part` defaults to 1; a policy can still set 0.

**Q64 — External links beside the device rows' L2 ports** (M61). *Answered (Ali, 2026-11-04): own list*, as shipped in M61 (#353). Keep `l2_ports` on
equipment rows for the devices in the cabinets and add the links that leave the substation as
their own list, `network.external_links` (recommended: existing files and the example keep
working), or fold both into one list of links?

**Q72 — A switch-count override below the sizing** (M72). *Answered (Ali, 2026-11-04): only above*, as shipped in M72 (#375). May
`network.l1_per_side` or `l2_per_side` go below the count the sizing computes, building with a
Checks warning that lists the ports left without a switch, or only above it, a lower count
stopping the sizing and naming the shortfall (recommended: a BOM with too few switches is wrong on
site)?

**Q73 — How Export PDF renders the issued sheets** (M78). *Answered (Ali, 2026-11-04): both,
built-in by default* (ADR 0039). Drive Excel on the engineer's PC (exact page setup, Windows with
Excel only), draw the PDF with a built-in renderer (no Excel, works in tests, pages close to
Excel's; recommended), or both with the built-in renderer as the default?

**Q74 — What the part picker and the Library list show** (M83, M84; Ali's v0.5.0 point 3). *Open.*
Every row is offered its whole category today: 26 switches on each switch row. (a) The parts of
the row's role and level, plus the alternatives of the part the row has now, with *Search all
parts* as the way out, and the Library list showing originals with their alternatives folded
under them (recommended: an L1 row then offers 9 switches, none of them another switch's
alternative). (b) Originals only, with a row's alternatives reached through *See alternatives*.
(c) Everything, grouped under its original and collapsed.

**Q75 — Where three of the v0.5.0 points were seen** (M82, M84, M89). *Answered (Ali,
2026-11-11).* Point 5: "It shows SFP as if the KVM is connected to the switch, when in reality
it's not an IP KVM. Same for monitor", which is the link line of M89. Point 1: "I have to click and hold so that it keeps showing",
which fits the cause under M82. Point 4: he does not recall the screen, but "there's a switch
followed by EXT; that's taken from a tag name but not a part number", so the complaint is the
library id `SEL-2730M-EXT` shown as the part's name (M84, Q82). The causes were found
by reading, and three need Ali's screen to be sure. Point 1: what happens when the substation
list in the left rail is clicked (the list shuts at once, the page jumps to Panels, a dialog
opens, or something else)? Point 4: where "SEL-2731-EXT and SEL-2731" stood (the Library table,
one row with id SEL-2730M-EXT beside model SEL-2730M; two rows with one model; the picker on
Parts)? Point 5: where a monitor or a KVM showed SFPs (the "Link to the L2 switch" line on its
Parts row; Panels › Ports; the BOM in Preview), and which library holds the KVM part, since the
shipped one has none?

**Q76 — SFPs of an L1 switch the sizing picks** (M86). *Open.* (a) The row shows the SFP rows of
the picked switch, and *Pin this switch* makes them editable (recommended: no model change; a
pinned L1 no longer changes when the IED count does). (b) SFP choices are allowed on an L1 row
with no part and follow whichever switch the sizing picks (a model change, larger).

**Q77 — A typed SFP quantity** (M87). *Open.* (a) The engineer types the total; it is stored as the
spare it implies and never goes below the links (recommended: an SFP per link is the least that
works on site). (b) Keep Spare and Extra, as plain inputs. (c) Allow a total below the links,
as a risky override with a reason (ADR 0040).

**Q78 — Which rows have a link to the L2 switch** (M89). *Partly answered (Ali, 2026-11-11): none
for a KVM that is not an IP KVM, none for a monitor.* Still open for the EXT switch and the I/O
chassis: (a) gateway, firewall, GPS clock, RTAC, workstation, RedBox, media converter, EXT
switch and I/O chassis, plus any part that lists a network port; none for a monitor, keyboard,
KVM, annunciator, console or patch panel (recommended). (b) Only the first seven, the
categories a new row is seeded for.

**Q79 — The media a new workstation row is linked with** (M89). *Open.* A new operator workstation,
engineering workstation or DA server row is seeded 1 x 1G MM, so each adds a fibre SFP to the L2
switch; the M31 design left this for Ali to confirm. (a) RJ45, no SFP (recommended: the library's
workstations list no fibre port). (b) Keep MM.

**Q80 — Parts that are the same orderable item** (M93). *Answered (Ali, 2026-11-27): (a),
with ADR 0037 item 1 amended so a retired duplicate with a successor may ship (#430).* (a) Keep the parts that are one
item copied per role, show each once (M83, M84), and retire the 7 true duplicates with a
successor once research confirms them (recommended). (b) Merge the role copies into one part
and move the role's values to the equipment row (a large change with its own ADR; it touches
ADRs 0017, 0024 and 0030). (c) Leave the data as it is and only change the lists.

**Q81 — Where a monitor and a keyboard go** (M94). *Answered (Ali, 2026-11-27): (a), built
as M94 (#427), with Q102.* If the layout does
place them as 0 U units in a PSA cabinet: (a) they stay with the workstation console, out of the
generated cabinets (recommended). (b) They become loose material. (c) Keep today's placement.

**Q82 — The name a part is shown by** (M83, M84; Ali's v0.5.0 point 4). *Answered (Ali,
2026-11-11): the model only.* "Don't mention two configurations, just mention the model. The
engineer will input the part number for the specific configuration." So (a) without the
ordering code: the ids stay as they are, out of sight, and where two parts share a model their
role or level tells them apart. The lists lead with
the library id, an internal key that carries the role for five parts (`SEL-2730M-EXT` is the
SEL-2730M, `RST2228-L2` and `RST2228-L1-24MM` are two configurations of the RST-2228). The BOM
never prints the id. (a) Show the make and model as the name, the ordering code where two parts
share a model, and the role as a label; keep the ids as they are, out of sight (recommended: no
change to the data, the example, the golden values or projects already saved). (b) Also rename
the five ids to drop the role, which changes `examples/`, the tests that name them and every
saved project that uses them, and still needs a way to tell the two RST-2228 parts apart.

**Q83 — The SFP a Cisco or Moxa switch picks by itself** (M86; found under M85). *Answered (Ali,
2026-11-19): (a), built as M97.* The rule
is "the first matching SFP of the switch's make", and since psa-devices 1.18.0 those makes have
SFPs, so such a switch takes its make's low tier where it took the Ruggedcom part before. Some
low tiers are commercial-temperature parts (the Moxa ones 0 to 60 °C). (a) Among the switch's
own make, pick the extended-temperature tier, the mid tier in today's data (chosen: a
substation cabinet is not an office). (b) Keep the rule; the engineer changes the SFP on Parts.
(c) Never follow the make: always the group's original.

**Q84 — The name of a part with no make or no model** (M84). *Open.* Seven cables and accessories
have only a length for a model ("10m"). (a) Their description leads, then the make or model:
"USB cable for Annunciator 10m" (built in the Library list; recommended). (b) Only what the make
and model give, even when two rows read the same. (c) Give each a make and model in the data.

**Q85 — The SFP quantity when one switch group sits in two cabinets** (M87). *Answered (Ali,
2026-11-11): as built.* One stored spare applies to every cabinet's BOM row of the entry, so the
rows differ when their links differ (at 300 IEDs, 26 and 6 links). (a) The engineer types the
total of the row with the most links and the page lists each cabinet's row with its own sum
(chosen). (b) A typed quantity per cabinet row, which needs `spare` per panel row in the model
and an ADR.

**Q86 — The values a row's details strip offers** (M90). *Open.* The strip is the same on every
row, so an annunciator row offers Height, which does nothing there. (a) The API sends the strip's
fields per row and a row offers only values that act (recommended). (b) Leave the strip alike on
every row.

**Q87 — Hand-written panels and the choices made on Parts** (M87). *Open.* An entry's part number,
overrides and SFP choice live on its derived part (ADR 0024), which only generated panels place;
a hand-written panel file names the library part, so no such choice made on Parts has ever
reached its BOM. Since M87 the SFP rows say so and are read-only there. (a) Keep it: the panel
file is the source for a hand-written panel, and *Generate* makes the rows editable
(recommended). (b) Have the loader place the entry's derived part on a hand-written row that
names its base part, which changes what existing hand-written projects print and amends
ADR 0024.

**Q88 — An annunciator row's text** (M90). *Open.* Its loose row prints the part's own text; the
row's tag, purpose and note are not used, so M90 took those fields off the row. (a) Keep it
(recommended: the example matches the workbook this way). (b) Let the tag and the note reach the
loose row and offer those two fields. (c) Also append the purpose to the description, as on a
panel row.

**Q89 — Port allocations on the patch panel** (M89). *Open.* Since M89 Panels › Ports offers
*Add allocation* only to a device with a link to the L2 switch or a written plan, so the fibre
patch panel no longer gets it. (a) Leave it: it has no link and no SFPs to plan (recommended).
(b) Offer it again, as an exception for the patch panel.

**Q90 — How many time server rows a substation has** (M91). *Open.* The page's accessory sub-row
assumes one time server, so *Add a device* offers the role only while no clock row exists; the
model itself takes any number. (a) One; a redundant clock is the A and B box (recommended,
built). (b) Offer it always and make the accessory sub-row work per row.

**Q91 — Where a row added back by role goes** (M91). *Open.* *Add a device* appends at the end,
and the equipment order is the layout's fill order, so a time server added back stacks after the
other rows until *Move up* is used. (a) At the end, as now (recommended: one simple rule).
(b) At its default-row position.

**Q92 — The plain Workstation entry in Add a device** (M91). *Open.* It adds a computer with role
`other`, tagged with the library part's own type code (SRV/OAS/EAS on psa-devices). (a) Keep it,
for a fourth computer (recommended). (b) Rename it "Other workstation". (c) Remove it, so every
computer has a role.

**Q93 — The Cisco 1G multimode SFP a switch picks** (M97). *Answered (Ali, 2026-11-19): (a);
superseded the same day by ADR 0042 (i) (a), once the research showed SFP-GE-S is -5 to 85 °C:
the pick takes GLC-SX-MM-RGD.* The mid tier there, SFP-GE-S,
is "extended temperature" in the device database with no figures (Cisco's usual extended range
is -5 to 85 °C); the -40 to 85 °C GLC-SX-MM-RGD is the high tier. (a) Keep it; a substation
cabinet stays above -5 °C and the engineer can pick GLC-SX-MM-RGD on Parts (chosen).
(b) Prefer the high tier for Cisco multimode. (c) Swap the two tiers in the data.

**Q94 — Operating temperature in the library** (M97). *Answered (Ali, 2026-11-19): (b), as M98.* The automatic SFP pick reads the
mid tier as "extended temperature", so a library whose mid tier is not that part changes the
pick silently. (a) Not now; the tier holds for today's data (recommended). (b) Add
`operating_temp_c` to `DeviceType` (ADR, `library-parts` and the data) and key the pick on it
(chosen).

**Q95 — Port-plan keys in a generated panel file** (M96). *Answered (Ali, 2026-11-27): (a), as built.* The layout keys a
row that shares its part with another row of the panel by the row's BOM tag, which the file does
not write, so the loader's key check refused the file. (a) Skip the key check for
`generated: true` files, which the layout rewrites on every build (recommended, built). (b) Also
accept the panel's expanded row tags (the check then needs the substation's tagging). (c) Store
the plan on each row, a `port_plan` field on `DeviceInstance` (a model and schema change; the
golden plans would move).

**Q96 — Rows of one part with no tag or the same tag** (M96). *Answered (Ali, 2026-11-27): (a), as built.* Two rows of one
part in a panel that have no tag of their own, or the same written tag, cannot be told apart, so
they still share the merged plan. (a) Keep them merged, a rare case (recommended, built). (b)
Report it as a layout issue.

**Q97 — One device with two rows in a panel on the Ports tab** (M96). *Answered (Ali, 2026-11-27): (a), as built.* After a
move override one device can have two rows in a panel, each with its own plan. (a) Each section's
heading shows the row's BOM tag; the edit table shows only in the device's first section, the
second reads "Edited above" with its own engine lines (recommended, built). (b) Two sections
with the same heading and the edit table twice. (c) Merge the rows into one section showing the
combined plan.

**Q98 — The FGR-60F Moxa high tier** (M93). *Answered (Ali, 2026-11-27): (a), built
(psa-devices 1.24.0).* `FGR-60F.MOXA-MID` and
`-HIGH` are the same hardware (EDR-G9010-VPN-2MGSFP-HV-T); HIGH adds only the MXsecurity licence,
which its ordering code leaves out (finding 33). (a) Keep it and add the licence,
`+ LIC-MXsecurity-NEW-XN-SR`, to its code (recommended by the research; the IPS licence SKU is
not confirmed). (b) Retire it with successor `FGR-60F.MOXA-MID`, as Q80 (a) reads.

**Q99 — The make name of the RUGGEDCOM family** (M93). *Answered (Ali, 2026-11-27): (a), ADR
0043, built (psa-devices 1.24.0).* Five originals
say `Ruggedcom` (RST2228-L2, RST2228-L1-24MM and the three SFPs), thirty other parts `Siemens`;
the data sheets name Siemens as maker (finding 33). (a) `Siemens` everywhere, RUGGEDCOM kept in
the model (recommended by the research; the example library, the golden values in
`tests/golden/expected_groups_a_d.py` and a UI test change together, so it needs an ADR).
(b) `Ruggedcom` for the whole family. (c) Leave it.

**Q100 — The equipment role on a generated panel row** (M96). *Answered (Ali, 2026-11-27): (a), as built.* The panel row
has no role, so the cable suggestions take an L2 plan to be an L2 part's or any plan with L3
uplinks; only `l3_uplinks_per_l2: 0` with an L1 part on the L2 row misreads it. (a) Not now
(recommended, built). (b) The layout writes a role on each `DeviceInstance` (a model change).

**Q101 — A firewall's cable manager in a hand-written panel** (M92). *Answered (Ali, 2026-11-27): (a), built.* A
generated panel gives a firewall a 1U cable manager (`engine/layout.py` `CABLE_MANAGED`, spec
"Automatic panel layout"); a hand-written panel does not (`engine/network.py` `CABLE_MANAGED`,
spec "Cable managers: 9 per network cabinet"). The example's psa1 and psa2 are hand-written and
hold a firewall. (a) One rule, the layout's, everywhere; the example's firewall rows set
`cable_manager: false` so the workbook's 9 stand (recommended: one rule, golden values kept,
spec "Automatic panel layout" already allows `cable_manager` on a firewall row; a user's
hand-written panel with a firewall gains a cable manager). (b) Keep the two rules and say so in
the spec. (c) The layout's rule drops the firewall too (generated panels lose one cable manager
per firewall).

**Q102 — Where a desk row reaches the BOM** (M94). *Answered (Ali, 2026-11-27): (a), as
built (#427).* With the
monitor and keyboard kept out of the generated cabinets: (a) the engineer lists them in the
console panel, as the example's `ws` does, and the layout warns while none lists them
(recommended: smallest, manual panels stay untouched by the layout, R7). (b) The build adds desk
rows to the console panel by itself (a pipeline change, and a rule for a substation with no
console panel). (c) Parts stops offering Monitor and Keyboard and mouse in Add a device (reverses
M38, APP-23).
**Q103 — An external link through the firewall in the cable suggestions** (M100). *Answered (Ali, 2026-11-27): (a), as built.* (a) No change: the suggestion stays switch to outside, the firewall's own cords come
from its port plan (recommended). (b) Two cords: switch to firewall in the cabinet, firewall to
outside at the link's length. (c) The cord starts from the firewall.

**Q104 — A rule and an override for the socket's breaker** (socket pick list). *Answered (Ali, 2026-11-27): (a), as built.* The Aux PS breaker is `aux_socket_a` unless a chosen socket part with AC watts needs
more. (a) Not now: no shipped socket gives watts (recommended). (b) A `socket` entry in the
breaker ratings with its rule, registered in `engine/overrides.py`.

**Q105 — Does choosing a socket fit one?** (socket pick list). *Answered (Ali, 2026-11-27): (a), as built.* (a) No:
`aux_socket_a` still decides whether a panel has a socket, so a choice shared by all generated
panels adds none (recommended). (b) Yes: a chosen socket implies one, its rating from a
catalogue entry naming the part.

**Q106 — The source an alternative's power cites** (finding 30). *Answered (Ali, 2026-11-27): (a), built
(#462, psa-devices 1.25.0).* An
alternative's power cites its tier's `url`, usually a shop or product page, not the document its
`power_note` names. (a) Later, a small PR: cite the `sources` entry the note names, or a
`power_source` key on the tier (recommended). (b) Leave it.

**Q107 — An alternative's inrush with `inrush_basis: datasheet` but `verified: false`** (finding
30). *Answered (Ali, 2026-11-27): (a), built (#462).* It is shown as assumed. (a) Cite inrush by `inrush_basis`, as
power is by `power_basis` (recommended). (b) Keep `verified` as the gate.

**Q108 — The Purdue level of the RedBox and media converter parts** (finding 34). *Answered (Ali, 2026-11-27): (a), as built.* It sets the tag (`PSA1-L2-MC-A01`). (a) L2: they link to the L2 switches, like the
gateway (recommended, built). (b) No level (`PSA1-RBX`). (c) L1 for the media converter.

**Q109 — The default L2 speed of a media converter row** (finding 34). *Answered (Ali, 2026-11-27): (a), built
(#459).*
ADR 0038 starts the row at 1G MM; the shipped RMC41 is 100M. (a) Take it from the part's fibre
port (`io/parts_edit.py`; recommended). (b) Keep 1G, set by hand.

**Q110 — The DC main and its largest branch** (audit 2026-11-27, 2.2). *Open; (a) built (G15,
M120, #465).*
With the shipped library `psa3` and `ws` build with a 6 A main over a 6 A branch, and `dc_main`
passes. (a) Warn in `dc_main` when a main is not above its largest branch; ratings unchanged
(recommended). (b) Raise the main above the largest branch, as CINC is (ADR 0019 amendment; those
two mains go to 10 A). (c) Leave it.

**Q111 — MCB ratings to add to the shipped sets** (audit 2.7, M102). *Open; (a) built (G19,
M103, #480).*
Every set stops at 16 A, so a 13 A or 16 A socket cannot be built. (a) Only above 16 A: 20, 25
and 32 A, and 40 and 63 A where the family has them; nothing sized today changes (recommended).
(b) The full series, 3, 4 and 13 A too; the 6 A branches set by inrush drop to 3 A. (c) None.

**Q112 — Alternatives for a new device-db record** (audit 4.3, M102, M104). *Open; (a)
followed by M102 to M105.* The database asks for two other brands with three tiers each on
every record. (a) A new record may have none, one or two brands, and a tier only where a distinct part exists; the rule
stays for the example's parts (recommended). (b) Keep the rule for every record. (c) No
alternatives on new records.

**Q113 — Makes for the new device classes** (M104). *Open; (a) followed (M104, M105, #504).*
(a) The makes the library already has, another only where none of them builds the device; Ali strikes or adds makes
in the M104 table first (recommended). (b) Ali gives the approved vendor list first. (c) The
researcher's choice.

**Q114 — Who runs the checks for the Home and Project lists** (M113, M114). *Open; (a)
assumed.* (a) The app runs them in the background for the substations a list shows, one at a
time, so a row says Ready only when it is; about 3 s for 20 projects of 5 substations
(recommended). (b) A row reads "Not checked" until its substation has been opened.

**Q115 — One table or two on Checks** (M113). *Open; (a) assumed.* (a) One table "Checks" with
one Item column and one State column (recommended; G8 asks for the one column). (b) Keep
"Problems" and "Engine checks" as two tables, with the new words.

**Q116 — Does a skipped check stop "Build as issued…"** (M113, M118). *Open; (a) assumed.*
(a) No: the issue dialog warns "N checks were skipped" (recommended; the engine decides what
stops an issue). (b) Yes, as a failed check does.

**Q117 — The rail's longest readiness text** (M113, M114). *Open; to decide on the built app.*
"Checks could not run" beside "Build" in the 216 px rail at 125 % scaling. (a) Keep it when
it fits, else "Could not run" (recommended).

**Q118 — *Copy details* on the failure block** (M113, M107). *Open; (a) assumed.* It puts the
technical text (keys, file names) on the clipboard for whoever supports the app, without
showing it on screen. (a) Keep the button (recommended). (b) Leave it out.

**Q119 — What M102 could not source** (M102, M103). *Open; (a) assumed for each.* (1) The six SEL
SFPs have no published operating temperature: (a) ship them without one and add it when SEL gives
it (recommended); (b) hold them out of the library. (2) No smoke detector could be sourced (the
Rittal one is fed from a CMC III unit): (a) leave `smoke_detector` unset in the shipped catalogue
(recommended); (b) research a standalone 24 V DC detector. (3) The C60H-DC set has no 32 A part:
(a) it gets 20, 25, 40 and 63 A, with a note that its nearest part is 30 A (recommended); (b) add
30 A as a rating.

**Q120 — Removing a vendor list a substation uses** (M111). *Open; (a) built for each.* (1) (a) It
can be removed after the dialog, which clears the substations' choice, with Undo (recommended);
(b) keep refusing it. (2) Undo of a hand-written list entry: (a) the content comes back, comments
and flow style do not (recommended); (b) restore the files' exact bytes when nothing changed since.

**Q121 — An SFP quantity off a sized switch** (M88). *Open; (a) built for each.* (1) An EXT switch
whose fibre is all external links has no allocation to carry a spare: (a) store it as the row's
`sfp[].spare` (recommended); (b) a `spare` on each external link; (c) keep that quantity
read-only. (2) A typed total on a BOM row of several units: (a) refuse one that does not share out
evenly and name the two nearest totals (recommended); (b) store it per BOM row; (c) round up. (3)
The unused-choice warning looks at (a) rows whose part the panels place (recommended); (b)
hand-written panels too.

**Q122 — The red banner of a build with failed checks** (M115). *Open; (a) built for each.* (1)
"It was not opened because checks failed." is shown (a) always (recommended); (b) only when the
open-when-written switch was on. (2) Its buttons are (a) both secondary, *Show in folder* first
(recommended); (b) *Show in folder* as the main button.

**Q123 — The spares fields on Design basis** (M123). *Open; (a) built for each.* (1) The words
for a refused value live (a) in the model, one message everywhere (recommended); (b) in the app.
(2) The table lists (a) all 30 kinds of part (recommended); (b) the usual dozen with a "Show every
kind"; (c) only the ticked kinds with a picker. (3) A percentage is (a) disabled until its kind is
ticked (recommended); (b) typing one ticks the kind.

**Q124 — What else reads the whole built BOM** (M117). *Open; (a) assumed for each.* (1) Should
the design-basis checks (voltage, scope, time sync) also read every part of the BOM, as the
vendor-list and lifecycle checks now do? (a) Yes, as its own item with a test; the 230 V AC
housekeeping parts would then be compared with the stated AC voltage (recommended). (b) No. (2) A
row with no tag (the nameplate): (a) the message names the part and no row (recommended); (b) it
names the panel.

**Q125 — The layout screen's box** (M122). *Open; (a) built for each.* (1) A panel header's "N
problems" counts (a) the trial layout's errors that name the panel (recommended); (b) errors and
warnings; (c) every row of the box. (2) With no problems (a) no box is drawn (recommended); (b)
the box says "No problems".

**Q126 — An MCB rating the set lacks** (M106). *Open; (a) built for each.* (1) A rating the panel
would not use today (a heater's with no heater) is (a) refused all the same (recommended); (b)
refused only where it is used. (2) On a generated panel a refused value of its own shows on the
field only under "This panel only": (a) leave it, the tab's red dot shows either way
(recommended); (b) switch the scope by itself.

**Q127 — M104's records** (M104). *Open; (a) assumed for each.* (1) Austin Hughes is not a
library make: (a) keep its two records, since Advantech sells only AC drawers (recommended); (b)
drop them. (2) The 8U Advantech rack monitor is (a) a `console` (recommended); (b) a desk monitor.
(3) The classes not sourced (a second gateway family, more RedBoxes and media converters, DC/DC
converters and inverters): (a) a second research run, started 2026-11-28 (recommended); (b) drop
them.

**Q128 — A housekeeping part the library lacks** (M124). *Open; (a) built for each.* (1) The help
under a greyed choice (a) keeps "Add one under Library › Catalogues › Housekeeping." after the
reason (recommended); (b) shows only the reason. (2) The message reads "PSA Cabinet - 003, Heater:
This library has no heater part": (a) keep the capital after the colon, so it matches the editor
word for word (recommended); (b) lower case, as the rating messages have.

**Q129 — A media converter's default link** (Q109). *Open; (a) built for each.* (1) A RedBox (a)
keeps 1 x 100M, since its fibre port need not be its LAN port (recommended); (b) follows the same
rule. (2) A part change that reseeds a link still on its default (a) says nothing, as since M31
(recommended); (b) says so in the toast. (3) A first fibre port at 2.5G, 5G or 25G is (a) passed
over for the next one SFPs size (recommended); (b) a reason to keep 1 x 1G.

**Q130 — "Edited since the last issue"** (M116). *Open; (a) built for each.* (1) An issue recorded
before this version has no fingerprint: (a) its line says only when it was issued (recommended);
(b) a fifth sentence, "Whether it was edited since is not known"; (c) treat it as edited. (2) An
app upgrade that changes the BOM (a) is not an edit: only input changes count (recommended); (b)
counts, by adding the app version to the fingerprint.

**Q131 — A main MCB against its branches** (M120). *Open; (a) built for each.* (1) The message
names the field (a) "Main MCB on the Options tab", the editor's own label (recommended); (b) "Main
MCB rating", with the editor's label renamed. (2) QCOD branches (a) count as branches under the DC
main, as they are fed through the change-over diodes (recommended); (b) do not. (3) A spare
override at or above the main is (a) left to the override check (recommended); (b) named here too.

**Q132 — An alternative's sources** (Q106, Q107). *Open; (a) built or assumed.* (1) An inrush whose
note names no source cites (a) the document its power cites (recommended, built); (b) the tier's
`url`; (c) a new `inrush_source` key. (2) `SK3243-FAN.PFANNENBERG-LOW` ("Distributor: 65 W"): (a)
`device-research` finds which page gave it (recommended, started 2026-11-28); (b) keep its `url`.

**Q133 — M104's second run** (M104). *Open; (a) assumed for each.* (1) Hitachi Energy RTU5xx: (a)
skip it, the library has a sourced SICAM record now (recommended); (b) Ali fetches its data sheet
by hand for a third run; (c) accept a Scribd copy's 44 W as assumed. (2) The RSPE35 alternative's
18 W and 0 to 60 °C against the maker's 36 W and -40 °C: (a) re-source it from the maker's sheet
(recommended, started 2026-11-28); (b) leave it. (3) The DC/DC reference for L8 is (a) the Phoenix
Contact QUINT4 48-110 V DC unit, a true DC/DC converter (recommended); (b) look for a smaller
125 V DC inverter too.

**Q134 — Who edits a file that crosses areas** (lead). *Open; (a) in use.* Several must-do items
needed one line in another area's file (a check's label in `screens-verify.js`, a call in
`io/loader.py`). (a) The lead allows the line in the dispatch and the agent lists it in its report
(recommended; `CLAUDE.md` "Dispatched agents" says to stop and report, which the lead then
answers). (b) The owner's agent adds it in its own pass.

**Q135 — The designs of N8, N9 and N10** (M125 to M127, #470). *Answered by Ali, 2026-11-29:
build all as designed, so (a) for each; in work as M163 to M165.* Ali looks
at the prototype first. Each has a recommended answer in `docs/ui`: (1) N8, the enclosure and the
three documents of today's dialog: (a) out of the dialog, prefilled and marked Assumed
(recommended); (b) a third step; (c) keep them on step 1. (2) N8, assumed values and readiness:
(a) a warning that never changes readiness (recommended); (b) Partly checked; (c) refuse an issue.
(3) N10, Tab (a) does not open a row (recommended); (b) does. (4) N10, the part number and
quantity at rest (a) stay editable (recommended); (b) are text. (5) N9, Delete on Panel layout:
(a) offered with the board's rules (recommended); (b) on the board only. (6) N9, a pin writes (a)
a panel and a U on both screens (recommended); (b) each screen's own. (7) N9, the board's unit
text: (a) the role name, plus the BOM tag from 2 U up (recommended); (b) the part id.

**Q136 — The supply-voltage check** (M119). *Open; (a) built for each.* (1) The message starts
with the row's tag, though Checks shows the tag in its own column: (a) keep it, so the message
stands alone in the CLI and in toasts (recommended); (b) drop it. (2) When every part matches, the
check (a) writes no pass line, so the counts hold (recommended); (b) writes one summary pass. (3)
The picker's chip compares an alternative with (a) the row's part (recommended); (b) the station
supply. (4) A design basis that states the DC voltage (a) keeps the failure of ADR 0031
(recommended); (b) becomes a warning too.

**Q137 — An SFP of another make** (M121). *Open; (a) built.* A choice that only sets a spare or
extra quantity (a) still counts as automatic, so the row is flagged (recommended); (b) stops the
warning.

**Q138 — M103's parts** (M103). *Open; (a) built or assumed for each; (2) is closed: the
five codes are confirmed on the makers' documents (#491).* (1) The door switch role:
(a) left unset, as the example's lamp includes its switch and every panel would order two
(recommended); (b) set it; (c) set it only in a brand set whose lamp has none. (2) Five MCB codes
not seen on a maker's page (ABB 32 A, Hager MCN225, MCN232, NCN232A, NCN240A): (a) keep them and
have `device-research` confirm them (recommended); (b) drop those ratings until confirmed. (3) The
single-mode cords match only an external link with a length: (a) the engineer states it on the
Design basis tab (recommended); (b) a default external length.

**Q139 — The I/O capacity message** (M128). *Open; (a) built for each.* (1) With several I/O
racks the message names (a) the first in BOM order (recommended); (b) every rack; (c) the rack of
the panel with the most HWIO points. (2) For a panel the layout wrote the remedy is (a) "add an
I/O rack" only (recommended); (b) that and a part with more inputs; (c) the part only.

**Q140 — The failure block** (M107). *Open; (a) built or assumed for each.* (1) *Go to the
field* in the real app needs the error envelope to carry located problems: (a) the lead adds it
with M133 (recommended); (b) leave it. (2) Error kinds other than a file that cannot be read (a)
keep the fixed "something went wrong" sentence, as their texts carry ids (recommended); (b) show
the API's message. (3) The sentence for an unreadable file is (a) the builder's (recommended); (b)
reworded by `ui-design` now. (4) Build asks for its inputs twice on arrival: (a) fixed with G9
(recommended); (b) left.

**Q141 — The research open ends** (psa-devices 1.27.0). *Open; (a) built (#483).* (1) The Pfannenberg
fan's airflow, 505 m3/h unimpeded against the maker's 380 m3/h with its outlet filter: (a) 380,
the README's definition (recommended); (b) leave it. (2) The SCALANCE XR324's 60 to 250 V DC range
is confirmed only for a sibling code: (a) keep it until the 2025 sheet can be read (recommended);
(b) treat the part as AC-only. (3) The SEL SFPs' temperature was looked for again and not found:
(a) leave it out (recommended, Q119).

**Q142 — The polish list** (M130 to M133, #479). *Open; (a) assumed for each.* (1) File names on
the save bar and save toasts ("saved to substation.yaml"): (a) keep them, they say where the
change went (recommended); (b) "this substation". (2) Passed rows on Checks (a) fold behind a
chip, as `states.md` 5.1 says (recommended); (b) keep the folded header rows. (3) The Settings
tabs: (a) General, Design basis, Documents, Output, Design constants, YAML, opening on the first
(recommended); (b) open on Design basis; (c) leave it. (4) The logo and two icons drawn in the
list: (a) use them once `ui-design` has checked them at 16 px (recommended); (b) leave them. (5)
The 12 px floor on a 1 U rack block: (a) one line "Cable manager" in the band (recommended); (b) an
18 px band.

**Q143 — A skipped check** (M118, #475, ADR 0044). *Answered by Ali, 2026-11-29: accepted, with
the two golden values. "Supply voltage" had left the list by then (M119), so (2) fell away.* The ADR
and the two golden values it moves (the count line gains "1 skipped"; 73 items become 74) need
Ali's acceptance. Built on: (1) one item that names the missing fields by their labels
(recommended); (2) supply voltage skipped only when neither DC nor AC is stated (recommended); (3)
"N skipped" on the CLI line only when N is above 0 (recommended).

**Q144 — The library banner on Home** (M129, #484). *Open; (a) built for each.* (1) The library
the app ships is not installed at all (only another library is): (a) no banner, as importing
would add a second library beside the one in use (recommended); (b) "Installed: none" with
Import. (2) A dismissal covers (a) that exact shipped version (recommended); (b) that version and
any older one. (3) A newer shipped package while a local version is active (`1.25.0+local.2`): (a)
the banner with the local version as installed; the import keeps the local version installed
(recommended); (b) also a line that the local edits are not in the shipped package.

**Q145 — The fan alternative's leftovers** (psa-devices 1.27.0, #483). *Open; (a) in work or
assumed.* (1) The Pfannenberg tier's free airflow is 831 m3/h from a distributor's title against
the maker's 480 and 505 m3/h: (a) `device-research` sets the maker's 60 Hz figure (recommended, done in
#491); (b) keep 831 with a note. (2) A fan alternative's description is typed by hand in
`additions.yaml` from its record: (a) keep it, and add a test when a second fan record changes
(recommended); (b) `build.py` writes the throughput and watts from the record.

**Q146 — Names on Parts, the panel editor and Panel layout** (M130 to M132). *Open; (a) built for
each.* (1) Rows that share a label: (a) every one is numbered, "Monitor 1" and "Monitor 2"
(recommended, built on Parts); (b) the first stays unnumbered. (2) Panel layout numbers them as
Parts does: (a) yes, by the same rule (recommended; `ui-design` rules on it in M135); (b) no. (3)
The accessible name of a row when two rows share a make and model: (a) the label alone
(recommended); (b) the label and the first BOM tag. (4) The first option of a select ("Default:
Fans", "Shared: Network cabinet"): (a) keeps its colon, as it is a choice and not a placeholder
(recommended); (b) loses it. (5) Make and model on a rack block: (a) from 2 U (recommended); (b)
only above 2 U. (6) Two check marks on Panel layout, selected and "at waist height": (a) the
waist mark changes once `ui-design` has looked (recommended, M135); (b) both stay.

**Q147 — Readiness** (M114, #487). *Open; (a) built for each.* (1) The engine stops after the
files load: (a) Blocked with 1 error, as Build refuses to run (recommended); (b) "Checks could
not run"; (c) a located error row. (2) The Checks rail item when a run fails reads (a) "Could not
run", and "Checks could not run" on the Build item, the status bar and the failure blocks, as
`states.md` 5.2 says (recommended); (b) the long text everywhere. (3) The worst state of several
substations in a list is worked out (a) by `setup-design-basis` in its own module (recommended, in
work); (b) by a helper beside `readiness`. (4) Activating or importing a library writes no project
file, so the checks do not run again: (a) leave it, only the "Library out of date" count can be
old until the next save (recommended); (b) run the checks after a library change too.

**Q148 — Polish rows that need another owner's file** (M131, M132). *Open; (a) planned.* (1)
N11.2, make and model on a DC branch MCB: (a) a display field on `BranchMcb` that `checks.py`
prints, so no BOM description moves (recommended, after M133); (b) change the BOM description,
which moves 50 rows and golden group F and needs an ADR. (2) N17.9, an always-visible edit icon
on the switch counts: (a) an `icon` option on `App.derived` that Parts passes (recommended); (b)
leave the counts as they are. (3) L1.12, the panel editor's own hand-written banner: (a)
"Hand-written panels" as a link to the board, where it is explained once (recommended); (b) leave
it.

**Q149 — Readiness in the lists** (M114, #492). *Open; (a) built or planned for each.* (1) The
list call now runs each substation's checks: about 30 ms for the example workspace, about 165 to
205 ms with 5 projects and about 680 ms with 20. (a) A `checks_page` variant that takes the
project the list has already loaded, which removes about two thirds of the added time
(recommended, built in #507 and #513: the list takes about half the time); (b) the lists send "Not checked" first and fill in
afterwards; (c) as built. (2) A project row's count line is (a) the sum over its substations,
with the project's own errors and its library note counted once (recommended); (b) the worst
substation's counts; (c) a plain sum. (3) A project whose `project.yaml` does not validate lists
no substation: (a) it reads Blocked with its error count (recommended); (b) its substation
folders are listed too.

**Q150 — The function tags** (M101, #490). *Open; (a) built for each.* (1) The port-count tag
counts (a) every port, so the RST2228-L2 reads 24-port and the RST2228-L1-24MM 28-port
(recommended); (b) every port but the uplink groups; (c) both the total and the largest group.
(2) The tag for two supplies reads (a) "dual feed", the spec's and the app's word (recommended);
(b) "dual supply", as the plan line said. (3) A tag written by hand in the library's source is
overwritten by the build: (a) leave it, none exists (recommended); (b) the build adds its tags
after the hand-written ones.

**Q151 — The cable manager and serial cable roles** (M134, #495, a line in ADR 0017).
*Answered by Ali, 2026-11-29: (1) (a), and the ADR's line accepted; (2) and (3) stay on (a).*
(1) A library that names no role: (a) takes its first part of the
category, as before, and Checks warns with the role and the part taken; it lands once the shipped
library and the example name the two roles, so the example's count line stays at 4 warnings
(recommended; the warning is saved as a patch); (b) takes its first part with no warning (the
draft as it stands); (c) stops the build with a located error, which stops every older or pinned
library. (2) The roles live (a) in the housekeeping catalogue, like the heater (recommended,
built); (b) as new top-level catalogues. (3) A role's part (a) may be of any category, as the
other roles' may (recommended); (b) must be of the role's category.

**Q152 — The board's keys and its delete** (M136, #493). *Open; (a) built for each.* (1) The
delete reads (a) "Deleted L1 switch 2 (Siemens RST-2228, both units) from the BOM. Press Ctrl+Z
to undo." (recommended); (b) it also names the panels. (2) The line of keys is (a) always shown on
a generated board or layout (recommended); (b) shown only while a unit has the focus or is
selected. (3) Delete acts on the selected unit, not the focused one: (a) keep it until the
designed key map is built (recommended, Q135); (b) change it now.

**Q153 — The Library detail design** (M135, #494). *Answered by Ali, 2026-11-29: build as
designed, so (a) for each; M168.* (1) Where used is (a) a section of the Overview, as four tabs do not fit the pane
(recommended); (b) a fourth tab in a wider pane. (2) The part picker shows (a) problems and
caveats only, nothing for a confirmed record (recommended); (b) the data-quality badge on every
row. (3) "Show N parts not offered for this row", each with its reason, (a) replaces *Search all
parts* (recommended); (b) is added to it. (4) A short list (a) uses the picker too, so there is
one behaviour (recommended); (b) keeps a plain select for 12 parts or fewer. (5) A unit of a
multi-unit row reads (a) "(1 of 2)", so it cannot be taken for a numbered row (recommended, in
work as M139); (b) its unit number, with the row number in another form. (6) A source for the
temperature class and the lowest input voltage needs a model change and an ADR (the "Later" list,
L9); the design shows none until then.

**Q154 — Labels on problems and checks** (M133, #498). *Open; (a) built for each.* (1) An
unexpected failure reads (a) "Something went wrong inside the app. Try again, and if it happens
again tell the person who supports this app what you were doing.", which also fits a toast and
does not promise that nothing was changed (recommended); (b) the polish list's sentence word for
word; (c) a "while …" phrase per call. (2) An override on a Parts row is named (a) by make and
model, "Unit power, SEL SEL-2440" (recommended); (b) by the row's role as well, which needs the
role labels moved below the app (see Q156 (1)). (3) When errors stop the engine, Checks shows (a)
one "Not checked" row with the engine's sentence (recommended); (b) how many checks did not run.

**Q155 — The cached device records** (M138, #499). *Open; (a) built or planned.* (1) The cache is
keyed on (a) each file's name and bytes, so a stale answer is impossible, at about 2 ms a call
(recommended); (b) the files' stamps, 1.5 ms less, with a same-size rewrite within one clock tick
not seen. (2) A device call still spends 35 to 55 ms validating the library again and applying
pending edits: (a) its own item after N2, measured the same way (recommended); (b) leave it.

**Q156 — Names on the rack screens** (M139, #500). *Open; (a) built or planned.* (1) The layout's
sentences still name a row by make and model ("Siemens RST-2228 (2 of 3, side A)"), as the engine
cannot reach the labels in the app: (a) the label tables and the numbering move to a small module
below the app, so Checks, the command line and both screens read alike (recommended, planned for
`parts-network`); (b) the app passes names to the screens only; (c) leave make and model. (2)
"(n of N)" counts (a) per side, the side being in the badge (recommended); (b) across both sides.
(3) The board draws no waist mark, as its data carries no waist height: (a) a later milestone adds
it (recommended); (b) the board stays without one.

**Q157 — The designs of M140** (#502). *Answered by Ali, 2026-11-29: build as designed, so the
recommendation of each; M166, M167 and M169.*
The ten questions are in `docs/ui/screens.md` as M140-1 to 10, each with a recommendation: where
the Library list's filters sit (a popover with chips); the detail pane below 944 px (its own view
with Back); the default order (the library's own); the description in the search (yes, in the
list and the picker); a sort by power (not offered); the board's `?` (opens the shared dialog);
the Help button until the dialog exists (hidden); what the editor's `note` is (the note on the
last change); when the new editor fields show (when they apply or hold a value); "Dual feed" and
"Rack-mount" as chips in the picker too.

**Q158 — The panel editor's follow-ups** (M142, #503). *Open; built as stated.* (1) A branch MCB's
label on Checks: (a) the unit's tag only, as the polish row wrote it; (b) the breaker's own tag
too, "Branch MCB PSA1-Q1.1 for power supply 1 of Siemens RST-2228 (PSA1-L2-ESW-A01)" (built, on
the lead's review: a row with a label does not show its subject, so the breaker's tag would have
gone from Checks); (c) the shorter "Siemens RST-2228, supply 1", which repeats six times a panel.
(2) The branch check's message ("2 A for L2_ESW_A01 PS1: running 0.80 A, floor 2 A; set by
floor") is pinned by the golden check report: (a) decide it with the engine's other check
messages (recommended, the polish list's N11.1 to N11.8); (b) reword it now.

**Q159 — The new device classes** (M105, #504; finding 38, #510). *Open; (a) built or planned for
each.* (1) The cable suggestions name the Panduit cord for an RJ45 link of 2 m or 5 m, as they do
for fibre: (a) keep it (recommended, built); (b) drop the two cords. (2) The copper patch panel:
(a) ship it as a patch panel with a tag type of its own, and keep the fibre panel's tag for fibre
(recommended); (b) with the fibre panel's tag; (c) a new category. (3) The Austin Hughes console
drawer and KVM, whose 125 V DC option the maker does not document: (a) ship the AC standard
models, which are fully sourced, and ask the maker for the DC code (recommended); (b) wait for
the maker; (c) leave them out. (4) The SICAM A8000 CP-8031 as a gateway of its own (it draws 4.2
W itself; its supply's input power was not found): (a) once that figure is found (recommended);
(b) now, at the 15 W its existing alternative assumes; (c) keep it only as the SEL-3555's
alternative. (5) The Cisco IR8340 as a station router: (a) ship it as a switch at EXT with type
RTR, now that its inrush is settled at 30 A (recommended); (b) at L3, which no row offers; (c)
keep it only as the FGR-60F's alternative. (6) A serial server's type code: (a) GW, its
category's (recommended, built); (b) a code of its own. (7) Ordering codes built from Siemens'
and SEL's ordering structures but not seen on a page: (a) the parts ship with a model name and no
code (recommended, as now); (b) ship the built codes, flagged unverified; (c) check them against
the makers' configurators first. (8) The FGR-60F's Cisco alternative carries the supply code
PWR-RGD-AC-DC-H, which Cisco's data sheet does not list for it: (a) correct it in the example and
the library, with a rebuild (recommended; no golden value reads it); (b) keep it.

**Q160 — Settings, Home and Project** (M141, #505). *Open; (a) built for each.* (1) A substation
row's sub-line: (a) none, as Panels and Last changed are columns already (recommended); (b) "3
panels · changed 12 Nov" under the name in place of the two columns; (c) also record which
substation a copy came from. (2) The Project page's problems: (a) a list in words, as no single
substation's Checks holds them all (recommended); (b) one line, as on Settings. (3) The row
menu's order: (a) Rename…, Create from this…, Delete…, as `components.md` has it (recommended);
(b) Create from this… first. (4) A main document the register lacks: (a) *The main document is
"gis01-old", which is not in the register. Pick another.* (recommended); (b) without its name.

**Q161 — An engine stop** (M143 #507, M148 #512). *Open; built as stated.* (1) On Checks and
Spares a stop reads (a) "The checks stopped inside the app. Nothing was changed." with the
engine's own sentence under it and *Copy details* (built, on the lead's review: the sentence
often names what to fix, such as a busbar the library lacks); (b) the sentence in words only,
with the engine's text behind *Copy details*. (2) Workbook preview, *Suggest cables*, the board
and Build's refusal still say "The engine stopped: <text>": (a) the same two lines, in a
follow-up (recommended); (b) leave them. (3) The engine's stops are worded for a developer: (a)
give them sentences in the engineer's words when the check messages are reworded (recommended,
with N11.1 to N11.8); (b) leave them.

**Q162 — A row's name in the engine** (M146, #509). *Open; (a) built or planned.* (1) A pin or a
deletion on Checks is still labelled by make and model, so two rows with one part read alike: (a)
label it by its row, "Pin on the Panels board, RTAC 2 (SEL SEL-3555)", in a follow-up
(recommended); (b) leave it. (2) A layout sentence names the row (a) by its label alone, the part
being on the unit's second line (recommended); (b) with the part in brackets. (3) The waist
warning for a unit with no tag yet: (a) the label alone (recommended); (b) with its count.

**Q163 — New parts as drafts** (M149, #511). *Open; (a) built for each.* (1) A copy leaves its
source's note and last change behind: (a) yes, a new part's Review row should not show another
part's history (recommended); (b) keep the note. (2) A new CSV row whose state cell says
`released` (a row copied in a spreadsheet): (a) keeps that state, as the person wrote it
(recommended); (b) is a draft whatever the cell says; (c) keeps it, and the import review says
"added as released".

**Q164 — The register's "Used by"** (M150, #513). *Open; (a) built for each.* (1) A panel reads
(a) by its name alone, "PSA Cabinet - 001" (recommended); (b) "panel PSA Cabinet - 001". (2) The
Remove tooltip (a) names the substation, as it is read on its own (recommended); (b) drops it, as
the cell does. (3) While the project has errors the cell reads (a) "Not known" (recommended);
(b) "Not used", as before.

**Q165 — The design pages and the built app** (M154, #517). *Open; waits for Ali.* (1) A stopped
engine counts as one error on the rail and the banner, while its row on Checks reads "Not
checked": (a) show it as an Error row, so the count, the banner and the row agree (recommended);
(b) keep the row and change the banner for this case. (2) A mistyped key keeps its key, its file
and its line, though `states.md` section 7 says a screen shows no key: (a) make it the one
exception there, as nothing else finds a key in a hand-edited file (recommended; it is what the
lead's review of M133 built); (b) say it without the key.

**Q166 — The panel editor's names** (M147, #516). *Open; (a) built or planned.* (1) A port
section that covers some of a row's units is headed (a) by the row's name, its tag saying which
units (recommended); (b) by the unit's count when it is one unit; (c) by a range. (2) The
Devices tab's *Show on Panel layout* button names its unit for a screen reader: (a) yes, in a
follow-up (recommended); (b) the row is context enough.

**Q167 — An engine stop on the other pages** (M151, #518). *Open; (a) built or planned.* (1) On
the Result card "Nothing was changed" stands above a switch count the engineer did save: (a) keep
the two lines, the engine's sentence being right under it (recommended); (b) show only the
engine's sentence there. (2) Build's engine text travels in the refusal's message after a line
break: (a) keep it (recommended); (b) a `details` field on the refusal. (3) The panel editor's
banner "The engine stopped on this substation.": (a) the same two lines, in a follow-up
(recommended); (b) leave it. (4) Eight copy buttons each carry the same few lines: (a) one
`App.copyText` in the shell, then a follow-up (recommended); (b) leave them.

**Q168 — The rack screens' leftovers** (M152, #519). *Open; (a) built for each.* (1) A pin of one
unit reads (a) "L1 switch (2 of 3, side A) (Siemens RST-2228)", the layout's name and then the
part (recommended); (b) with one bracket; (c) without the part. (2) The waist glyph on a KVM
whose bottom edge is not exactly at waist height (a second stacked one, a panel too short): (a)
as today on both screens (recommended); (b) only on the waist U. (3) A tile pinned away from
waist height on the board: (a) the flag only (recommended); (b) an amber border as well.

**Q169 — The Austin Hughes drawers** (M153, #521). *Open; (a) built for each.* Q159 (3) and (8)
are built as (a). (1) The KVM drawer has its own screen and keyboard: (a) the Console row stays,
and the designer removes it where it is not needed (recommended); (b) say so in the part's
description. (2) Its KVM cables are sold separately: (a) left out until a cable record exists
(recommended); (b) research one and add it as an accessory. (3) The description says "keyboard
and touchpad", the data sheet's first option: (a) keep it (recommended); (b) "touchpad or
trackball".

**Q170 — The row menu** (M157, #526). *Open; (a) built or planned.* (1) Esc after Tab has moved
the focus out of an open menu: (a) does nothing; Esc acts from the menu or its button, and a
click closes it (recommended); (b) closes the menu wherever the focus is, as Parts did; (c) the
menu closes when Tab leaves it. (2) *Add a device* on Parts, still a menu of its own: (a) moves
onto the same helper in a follow-up (recommended); (b) stays. (3) A scroll of the page closes
the menu: (a) keep it (recommended); (b) drop it, as the menu scrolls with its row.

**Q171 — The mark of a selected unit** (M159, #527). *Answered by Ali, 2026-11-29: (1) (a),
no bar, as built; (2) stays on (a).* The polish list asked
for a 3 px bar on the left edge of a selected unit and of the device table's selected row.
`design-language.md` says "no coloured side stripes on alerts or rows" and a test enforces it;
`components.md` asks for a bar in two places; and in the dark theme the action colour on the
selection fill is 2.43:1, under the 3:1 a mark needs. (1) (a) No bar: selection is the fill, the
action-colour border and the check, and `components.md` follows (recommended, built); (b) a bar
on rack tiles only, in the action-text colour (5.62:1 in the dark theme), with the rule narrowed
to alerts and rows; (c) the bar everywhere, and the rule dropped. (2) The focus ring sits (a) 2
px outside a unit, as the polish list has it (recommended, built); (b) 1 px, as `components.md`
has it.

**Q172 — The panel editor's banner** (M160, #524). *Open; (a) built or planned.* (1) Its first
sentence reads (a) "The automatic values for this substation stopped inside the app. Nothing was
changed." (recommended); (b) "The panel's figures …"; (c) "The build of this substation …". (2)
The Terminals tab's empty text still says "once the engine runs on this substation": (a) reword
it in a follow-up (recommended); (b) leave it.

**Q173 — The loader's messages** (M158, #528). *Open; (a) built or planned.* (1) The two messages
about a rating and a housekeeping part: (a) lose the panel and field they repeated, the screen
printing both in front (built); the lead added the labels "Heater", "Hygrostat" and "Smoke
detector" so the field is still named. (2) What is left in the old style: "mirror_of … is itself
a mirror" in the loader and the CSV import's own duplicate text: (a) a follow-up (recommended);
(b) leave them. (3) A document of another substation names that substation by its id: (a) leave
it (recommended); (b) by its name, with a change in the loader. (4) The failure block shows a
problem's message without its place and label: (a) add them, one line in the shell, in a
follow-up (recommended); (b) leave it.

**Q174 — How many checks a skipped item counts for** (M118, #475). *Answered by Ali,
2026-12-01, after UI critique 2 flagged the chip: every count on a screen counts checks, so
Checks' chip reads "Skipped 3" like the banner; the command line's count line stays (ADR 0044
decision 4). To build as open-items R5; until then (a) below is what is built.* The engine
writes one Skipped item for the design basis, "Design basis not stated: 3 checks skipped". (a)
The app's counts (the rail, the status bar, Checks' banner, Home and Project) count the checks,
"3 skipped", so they agree with the row; Checks' chip counts rows ("Skipped 1"); the command
line's last line counts items ("1 skipped"), as ADR 0044's golden line has it (recommended,
built). (b) Every count is of items: the app reads "1 skipped" beside a row that says three. (c)
The command line counts checks too, which moves the golden line to "3 skipped".

**Q175 — The check messages in words** (M162, #534, ADR 0045). *Answered by Ali, 2026-11-29:
(1) (a), accepted and merged; (2) and (3) stay as drafted; (4) (a) is planned as M172.* (1) The ADR and its table of messages: (a) accept as drafted (recommended); (b) change
sentences first. (2) The main MCB set by hand reads (a) "Remove the override, or accept it with a
reason", as the row's button is *Accept…* (recommended, drafted); (b) "Remove the override or give
a reason", as the polish list wrote it. (3) A branch MCB's message is (a) the full sentence, "2 A:
it runs at 0.80 A and the smallest branch MCB is 2 A. Set by the smallest branch MCB."
(recommended, drafted, the polish list's words); (b) the short form, "2 A: running 0.80 A, floor
2 A. Set by the floor." (4) The engine's stops, about twenty sentences in the engine's modules
(Q161 (3)): (a) reworded under the same rule in a milestone of their own, by the agent that owns
each module (recommended); (b) left as they are.

**Q176 — The Library list** (M166, #539). *Open; (a) built or planned.* (1) The older overview
reply, still loaded beside the list's own: (a) trimmed when N19 moves the detail pane onto calls
per part (recommended); (b) now. (2) The shared part search lives (a) in the Library's screen
file, called when used (recommended, built); (b) in a file of its own. (3) A part with no make
and no model sorts (a) by the name the row shows (recommended, built); (b) strictly by make, then
model.

**Q177 — Start the next revision** (M170, #540). *Open; (a) built or planned.* (1) (a) One date
for every document, as the workbook is issued as one file (recommended, built); (b) a "leave
unchanged" tick per document. (2) A date that was marked Assumed: (a) loses the mark, as the
engineer stated it in the dialog (recommended, built); (b) keeps it until confirmed. (3) The same
action on Project › Documents: (a) yes, a follow-up for `setup-design-basis` (recommended); (b)
on Build only.

**Q178 — The Parts rows** (M165, #541). *Open; (a) built or planned.* (1) The Tab order in a row
is (a) summary, menu, part, part number, quantity, as it is seen (recommended, built); (b) the
design's, with the menu last. (2) The row menu's Move items: (a) show Alt+↑ and Alt+↓, a small
change to `App.rowMenu` (recommended); (b) show no key. (3) The "24 V DC supply" mark on a row at
rest: (a) the Parts page's data gains a row-level sentence for it (recommended); (b) left to
Checks and the picker's chip.

**Q179 — One rack** (M164, #542). *Open; (a) built.* (1) The 10 U reserve is drawn (a) below U1,
as the design and the old board draw it (recommended); (b) above the top usable U, where it is.
(2) Alt+↑ or Alt+↓ beside a unit pinned by U: (a) not offered, and the status line says there is
no place (recommended); (b) searches past it. (3) A rack's problem line uses (a) the info icon
and no colour on both screens (recommended); (b) the design's error icon on the board. Open ends,
none built: the drag captions in the design's words, the Move… dialog's resulting U, 24 px
between racks on Panel layout.

**Q180 — The engine's stops** (M172, #538, #543). *Open; (a) planned.* (1) The heater's breaker
rating, hidden while the values are stopped: (a) shown even then, so the stop can offer it as a
fix again (recommended); (b) the sentence keeps the one fix it has. (2) A mirror panel's own
options, which its Options tab shows read-only: (a) made editable there (recommended); (b) the
engine names the mirrored panel; (c) left. (3) An override on a strip the panel no longer has:
(a) the Terminals tab lists it with *Clear* even while stopped (recommended); (b) the save
refuses the change that removes the strip; (c) left. (4) The four stops left, in
`engine/network.py` and `engine/layout.py`: (a) reworded by the lead as a small change
(recommended).

**Q181 — The new-substation setup** (M163, #544, ADR 0046). *Answered by Ali, 2026-11-29: (1)
(a), accepted and merged; (2) and (3) stay on (a).* (1) ADR 0046: an assumed value is marked (a) by a comment in the substation file, as the
cabinet number, the enclosure and document dates already are (recommended, built); (b) in a model
field. (2) The assumed-values warning on a substation with no parts yet: (a) shown once its
checks can run, as the Skipped item is (recommended, built); (b) listed beside "No parts yet".
(3) The first substation made by the New project dialog: (a) keeps no design basis (recommended,
built); (b) is given the standard voltages, marked Assumed.

**Q182 — Spares for catalogue lines** (M171, #545, ADR 0047). *Answered by Ali, 2026-11-29:
accepted as drafted, so (a) for each, and merged.* (1) The minimum: (a) the policy's one minimum for every family (recommended, built); (b)
per family. (2) The rule is (a) per family (recommended, built); (b) per brand set; (c) per
rating. (3) AC and DC MCBs are (a) one family, as they share codes (recommended, built); (b) two.
(4) Rounding is (a) always up (recommended, built). (5) Grounding busbars: (a) stay an extra on
the Spares page, as their rows have no code (recommended); (b) lines keyed by description. (6) A
family line's description: (a) the Summary BOM's (recommended, built); (b) without its "For
<load>" part, on both sheets, later.

**Q183 — The device editor** (M167, #546). *(1) answered by Ali, 2026-11-29: (a), built as
M174; (2) (a) is built with it.* (1) A set whose only change is a note is
refused on apply, as ADR 0037 does not count a note as a change: (a) apply it, with an amendment
to ADR 0037 item 5 for Ali (recommended); (b) keep the refusal and say so under the field; (c)
leave it. (2) After Tab out of a changed field the focus lands on the page, for every field of
the editor and on main before this: (a) fixed in the editor's redraw, a follow-up (recommended).

**Q184 — The part picker** (M168, #548). *Open; (a) built.* (1) *Add a device* with nothing
picked: (a) the field starts empty, the picker opens with the dialog and *Add* asks for a part
(recommended); (b) it starts on the first part, as the old select did. (2) The chip row: (a)
wraps to a second line when five chips and "N more" do not fit (recommended); (b) one row with
fewer chips. (3) The temperature chip reads (a) "Rated to −40 °C", as the Library's filter does
(recommended); (b) "-40 °C", as the design's table has it. Open end: the picker lives in the
Parts screen's file; a file of its own, loaded before the screens, when the other screens adopt
it.

**Q185 — The Library detail pane** (M168, #550). *Open; (a) built or planned.* (1) "Not given"
shows (a) for a powered part's input range, inrush and mounting (recommended, built); (b) by a
list of categories per figure. (2) Library health's "obsolete and still used": (a) moved onto the
*Where used* scan, which also sees hand-written panels, loose material and children, a follow-up
(recommended); (b) left on its own scan. (3) *Where used* lists (a) SFP choices and Spares extras
too (recommended, built); (b) Parts rows, hand-written panels and loose material only. Open
ends: a link from the Library to a Parts row scrolls there but leaves the focus on the page
heading; a Library visit loads each project twice (the usage scan and the project list).

**Q186 — What the design pass found in the build** (M173, #549). *(1) built (#562), (2)
recorded; (3) answered by Ali, 2026-11-29: (a), the module is in `library-parts`' file.* (1) The
rack screens' "Keys:" sentence is a second copy of the key map beside the registry: (a) built
from the registry's block (recommended); (b) removed, as the dialog covers it; (c) kept, with a
test that compares the two. (2) The racks are 24 px apart on both screens, where #542's
description said 20 px on Panel layout: (a) 24 px stays and the design text follows
(recommended, recorded); (b) the board goes to the design's 20 px. (3) `app/library_detail.py`
is a new module of the Library area that no agent file lists yet: (a) Ali adds it to
`library-parts`' file (recommended; only Ali changes an agent file); (b) it stays the lead's.

Built since these questions were written, each on its recommended answer: Q177 (3) (#559), Q178
(3) (#561), Q179 (#562), Q180 (1) and (3) (#560), Q185 (2) (#563) and its open end about the
focus (#561), Q186 (1) (#562).

**Q187 — The fibre-core check's rule** (M176, #561). *Open; (a) built.* (1) A link takes (a) 2
cores, a duplex link (recommended); (b) 1. (2) The links that land on the patch panel are (a)
only those that leave the line-up, the L2 switches' L3 uplinks and the external links
(recommended); (b) the links between cabinets too, which adds about 60 cores to the example.
(3) Single-mode against multi-mode: (a) one total against all cores, the split shown in the
message (recommended; a patch panel part has no media field); (b) per media, which needs a
`media` field on patch panel parts. (4) (a) The substation's total (recommended); (b) each
side's links against that side's patch panels. (5) (a) No item when the links fit, so the
example's pinned check report does not move (recommended); (b) a pass item, which moves the
golden report by one item. (6) Fibre links and no patch panel at all: (a) no item
(recommended); (b) a warning. (7) A patch panel whose part states no cores: (a) Skipped, naming
the part (recommended; the first Skipped item outside the design basis, under ADR 0044's first
rule); (b) a warning.

**Q188 — What the picker's new screens lost or changed** (M178 #563, M181 #560, M182 #558).
*Open; (a) built or in work.* (1) The panel editor's *Add device…* and Spares › *Add a spare
item* no longer offer a Parts row's as-ordered part (a derived part, ADR 0024), which their old
lists did: (a) the picker offers them again to these two, in a group of their own, M183 (the
lead's recommendation: a hand-written panel's row then carries the row's part number and SFPs);
(b) they stay out, as the two agents recommended ("a derived part is this design's, never a
choice"). (2) *Add device…* in the panel editor needs a part picked before *Add*, where the old
select always held one: (a) as built (recommended); (b) the picker opens on the first part. (3)
The Library's Start from lists the library with the pending changes, where it listed the active
version: (a) as built, so a pending-new device can be copied (recommended); (b) the active
version's list.

**Q189 — Library health and a substation that does not load** (M178, #563). *Open; (a) built.*
"Obsolete and still used" now reads the *Where used* scan, which leaves out a substation whose
files do not load: (a) left out (recommended); (b) its raw equipment rows are read as well, as
the older scan did.

**Q190 — A heater breaker rating typed where no rule gives one** (M181, #560). *Open; (a)
built.* (a) It is used and not listed under Checks › Overrides, as there is no automatic value
it replaces (recommended); (b) listed as "6 A instead of the automatic none". Q180 (2), a
mirror panel's own options, stays open.

**Q191 — The rack follow-ups** (M177, #562). *Open; (a) built.* (1) The board's drag line
names (a) a U, as Panel layout and the toast do (recommended); (b) a position, as the design's
example for the board has it. (2) The "Keys:" line: (a) a short form per registered row, three
lines (built on the lead's review); (b) the dialog's full sentences, four lines; (c) no line,
as "?" opens the dialog. (3) A pair dragged over its B column on the board is refused: (a) left
as it was before M177 (recommended); (b) the B column counts as the pair's place, as Move… has
it.

**Q192 — Start the next revision on Project › Documents** (M180, #559). *Open; (a) built or
planned.* (1) A band whose revision is not issued yet shows (a) nothing new (recommended); (b)
a note such as "Rev 03, not issued yet". (2) After a start the focus goes to (a) the Rev field
of the band's first document (recommended); (b) the band's *Add*. (3) At 1280 px the register
is wider than the page, so each band's *Add* is out of view: (a) *Add* moves beside the band's
name, a follow-up (recommended); (b) left.

**Q193 — Build's clause about assumed values with no revision** (M182, #558). *Open; (a)
built.* With no register revision the issue line is empty: (a) the clause shows alone
(recommended); (b) no clause.

**Q194 — What the second design pass found in the build** (M179, #557). *Open; (a) kept or
planned.* (1) "Not given" shows on the inrush of 18 switches and 14 firewalls and on the input
range of fans, lamps, relays and annunciators: (a) kept, an empty row says what to fill in
(recommended); (b) only where the engine reads that figure for the category; (c) nothing for a
fan, lamp, relay or annunciator. (2) The device editor's "In use" banner and delete warning
count the open substation only, where the design reads the *Where used* scan: (a) built as
designed, a follow-up for `library-parts` (recommended); (b) the sentence leaves the design.
Q114 to Q118 (`states.md` section 9) stay open: "build all as designed" did not cover them.

Built since, each on its recommended answer: Q178 (2) (#571), Q184 (#568), Q188 (1) (a) (#568,
and the same loader on Loose material, #570, and *Add hand-written panel*, #572), Q192 (3)
(#567), Q194 (2) (#569).

**Q195 — The parts as ordered in the picker** (M183, #568). *Answered by Ali, 2026-11-29:
(a), first, as built.* Where the group
sits and what it is called: (a) first, under "As ordered on Parts", with "Library parts" after
it (recommended: with 300 library parts a group at the end is only found by a search); (b)
last, after the library parts; (c) first, under "This substation's parts", not naming the
Parts screen. An as-ordered part is named by its row ("Gateway: SEL-3555") and its facts start
with what the row changed ("Part number 3555-GW-X1 · 1 override").

**Q196 — The device editor's "In use" banner** (M184, #569). *Open; (a) built.* (a) The count
across every project and a *Show where* button, as the design has it (recommended); the open
substation's rows, which the banner listed before, are in *Show where* and in the delete
warning; (b) the banner also names the open substation's places.

**Q197 — Where *Add* sits on a register band** (M185, #567). *Open; (a) built.* (a) Right after
the document count, before the issued note (recommended: always in view, first by keyboard,
and it does not move when the note goes); (b) after *Start the next revision…*; (c) at the
band's right end, as the older prototype has it, out of view at 1280 px.

**Q198 — The picker in *Add a hand-written panel*** (M188, #572). *Open; (a) built.* (a) It
opens when its field is reached, as the dialog's first field is the panel's name (recommended);
(b) it opens with the dialog, as in the panel editor's *Add device…*, where the part is the
only field.

**Q199 — What a mirror panel's editable options leave open** (M189, #573). *(1) answered by
Ali, 2026-12-01: (a), with the one message of the example's pinned check report that changes
(open-items R23). (2) and (3) open; (a) planned.* (1) The "main MCB is set to 16 A … Remove
the override" warning and the Overrides item on a mirror whose value is the mirrored panel's: (a) they say where to change it ("… set
on PSA Cabinet - 001, which PSA Cabinet - 002 mirrors"), a line in `checks.py` (recommended);
(b) a mirror can write "use the automatic value" for itself, which needs a new endpoint; (c)
left. (2) The mirror's Document tab and identity fields, its own and still read-only: (a) made
editable in a follow-up (recommended); (b) left. (3) The ↺ that does nothing on a generated
panel's "This panel only" view of a shared override: (a) it opens the shared scope, as on a
mirror (recommended); (b) left. Open ends: `di_capacity` can point at a mirror's Devices ›
Add device, which a mirror does not have; a reason saved on a mirror replaces the reasons it
took from the mirrored panel.

**Q200 — What the third design pass found in the build** (M191, #575; `docs/ui/screens.md`
"Open questions of M191"). *(6) answered by Ali, 2026-12-01: (a) (open-items R11). The rest
open; (a) planned unless said.* (1) Where the as-ordered group
sits in the picker: Q195. (2) The fibre-core Skipped row has no button, as it names no
field: (a) an "Open in Library" button (recommended); (b) left. (3) A mirror's "Clear for
this panel" writes at once, where the other *Clear* goes through the save bar: (a) drafted
for the save bar (recommended); (b) at once, with Undo; (c) as built. (4) The drag line and
the "Pinned …" toast name a panel by number ("to panels 1 and 2"), not by cabinet
name: (a) the cabinet name, as `states.md` section 7 says (recommended); (b) the numbers.
(5) The focus is left on the page after a save on Loose material, after Confirm on the
register and after a refused *Add panel* press: (a) one written rule in `components.md`
that the focus goes to a named place, then the three fixes (recommended); (b) the three
fixes only. (6) The Documents register is 242 px wider than its box at 1280 px, so
Approved, Used by and Remove are cut off: (a) Prepared, Checked and Approved fold into a
per-row disclosure (recommended); (b) *Remove* is pinned to the right edge; (c) left. (7)
The Words tab's "Mirror" line says nothing about options: (a) it gains "Its options follow
too, until you set one for the mirror." (recommended); (b) left. (8) Off the Parts screen
the Keys dialog lists "The part picker" before "Parts: the rows": (a) the registry sorts by
a fixed order, a line in `keys.js` (recommended); (b) left.

**Q201 — The route from Home into a project** (UI critique 2, item 8; open-items D17, R9).
*Answered by Ali, 2026-12-01: (a).* A project with one substation takes three clicks from
Home to the work. (a) A Home row gets an *Open* button that continues in the substation last
opened; the Project page stays the way to Documents, Vendor lists and Backup (recommended);
(b) a project with one substation opens straight in it; (c) left.

**Q202 — The text above the racks** (UI critique 2, item 4; open-items D19, R6). *Answered by
Ali, 2026-12-01: (a).* On Panels and Panel layout an intro, a hint, the "Keys:" sentence of
M136 and the trial-layout lines push the first rack down the page. (a) The keys become one
pointer, "Press ? for the keys", as the Keys dialog (M169) lists them; the trial-layout box
shows its count and opens on request; no line is listed twice (recommended); (b) the keys
sentence stays and only the box folds; (c) left.

**Q203 — `app/library_list.py` and the agent files** (open-items D21). *Answered by Ali,
2026-12-01: (a), done.* (a) It goes into `library-parts`' file, as `library_detail.py` did
(Q186 (3)) (recommended); (b) it stays the lead's.

**Q204 — The agent worktrees and the branches of merged PRs** (gap-closure L10, open-items
D22). *Answered by Ali, 2026-12-01: (a); done the same day but for what was left, which the
open-items L10 row names.* (a) The lead lists them, then removes the worktrees
and deletes the remote branches whose PR is merged; anything open, unmerged or with
uncommitted changes is left and reported (recommended); (b) the worktrees only; (c) left.
