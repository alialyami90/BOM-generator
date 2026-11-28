# Substation SCADA BOM – Generator Spec v2.1

Oct 30, 2026 · @ALI

## Overview

The tool must produce one Excel workbook (.xlsx) containing a panel-by-panel Bill of Materials for a GIS substation SCADA / PSA (Protection, SCADA & Automation) system, plus three calculations derived from it: power consumption, heat dissipation and cabinet cooling. Every printed sheet carries a page header and page footer. Every calculation row traces back to a device row in a panel BOM, so the tool only needs a device library, a panel list and a few design constants to rebuild the file.

The example covers 4 cabinets and 1 loose-material list:

- **PSA Cabinet 001** (861-GIS01-PSA-0001) – LAN-A network: Level-2 and Level-1 switches, external switch, PCC gateway, firewall
- **PSA Cabinet 002** (861-GIS01-PSA-0002) – LAN-B mirror of Cabinet 001, plus an auxiliary power socket
- **PSA Cabinet 003** (861-GIS01-PSA-0003) – GPS clock, RTAC data concentrator, Axion hardwired-IO chassis
- **WS Console** (861-GIS01-PSA-0010) – server/operator workstation, monitor, keyboard
- **Loose material** – wall annunciator, HMI software, GPS antenna kit, cables, fibre patch cords

Read this spec in order: sheet map, BOM grouping, columns, naming, derivation rules, the three calculation sheets, formatting, output requirements, the automatic panel layout, then the input schema for the tool.

## Workbook map

The workbook holds hidden master BOMs that drive the calculations, visible issued copies of those BOMs, and three visible calculation sheets.

| Sheet | Visible | Represents | Feeds / fed by |
| --- | --- | --- | --- |
| Panel 1 | Hidden | Master BOM, PSA Cabinet 001 (LAN-A network), with HWIO column H | Feeds Power Consumption rows by cell reference |
| Panel 2 | Hidden | Master BOM, PSA Cabinet 002 (LAN-B network), with HWIO column H | Feeds Power Consumption |
| Panel 3 | Hidden | Master BOM, PSA Cabinet 003 (time sync, RTAC, hardwired IO), with HWIO column H | Feeds Power Consumption |
| Aux | Hidden | Master BOM, WS Console (0010) | Feeds Power Consumption |
| 1 | Visible | Issued BOM for Cabinet 001 (no HWIO column) | Copy of Panel 1 |
| 2 | Visible | Issued BOM for Cabinet 002 | Copy of Panel 2 |
| 3 | Visible | Issued BOM for Cabinet 003 | Copy of Panel 3 |
| 4 | Visible | Issued BOM for WS Console | Copy of Aux |
| Loose Material | Visible | Items not mounted in any cabinet, one table with the panel BOM layout and the hidden HWIO column | Feeds the Power Consumption "External Equipment" block |
| Nameplates | Visible | Every device nameplate's text per panel (ADR 0026) | Fed by the panels' group B tags |
| Power Consumption | Visible | DC and AC load per cabinet, 25% margin totals, plus hidden MCB/COR sizing columns | Reads master BOMs; feeds Heat Dissipation |
| Heat Dissipation | Visible | W and BTU/h per powered device per cabinet | Reads Power Consumption; feeds Heat Calculations |
| Heat Calculations | Visible | Fan airflow check for the 3 PSA cabinets, natural-convection check for the WS console | Reads Heat Dissipation totals |
| Summary BOM | Visible, when included (ADR 0035) | Every part totalled by ordering code across the cabinets and loose material, with where it is used | Reads the BOM sheets' quantity cells |
| Spare Parts | Visible, when the spares policy or `spares_list` gives a line (ADR 0035, plan M64) | One row per spare: installed and spare quantity with the rule that gave it | Reads the Summary BOM quantity cells when that sheet is written |
| Cable Schedule | Visible, when a loose row carries cable data (ADR 0035, plan M65) | One row per loose cable row: from, to, type, length, quantity, make, model, ordering code | Reads the Loose Material quantity cells |
| Notes | Visible, when `output.include` names it and a row has a note (ADR 0035, plan M71) | One row per noted row: sheet, tag, description, note; notes print nowhere else | Fed by `note` on equipment, panel and loose rows |
| IED Schedule | Visible, when `output.include` names it and the network has an IED schedule (ADR 0035, plan M80) | One row per schedule row and port need, each side's ports as a formula, then totals per speed, media and landing | Fed by `network.ied_schedule` |
| Revision History | Visible, when the substation has a recorded issue or names (ADR 0036) | One row per recorded issue, then the current revision, with prepared, checked and approved names, and an OVERRIDES column listing the issue's risky overrides with their reasons (ADR 0040) | Fed by `issues:` and the register |

All printable sheets use A4 and page-break preview. Panel BOMs print portrait; the three calculation sheets print landscape.

## How each panel BOM groups its materials

Every cabinet BOM lists the same eight groups in the same order, top to bottom. Groups E–H are separated by one empty bordered row; groups A–D run together without a gap. Serial numbers continue across the gaps.

| # | Group | What goes in it | Example rows (Cabinet 001) |
| --- | --- | --- | --- |
| A | Enclosure | One PANEL row: cabinet H x D x W, base frame, cable entry | PANEL – Rawabi fixed frame, H2100 x D1000 x W800, top entry |
| B | Main equipment | The functional devices, network devices first, then gateways/firewalls/RTAC/IO. A device with sub-parts is a parent row followed by child rows with a blank designation | FOPP → spool, splice holder, 96 pigtails; L2 switch; L1 switches x6; EXT switch; PCC gateway; firewall |
| C | Network and IO accessories | SFPs grouped per host switch, cable managers, serial cables | L2-ESW SFPs (SM, MM 1G, MM 100M), L1-ESW SFPs, firewall SFPs, 9 cable managers |
| D | Cabinet housekeeping | Lamp, fans or vent filters, thermostats, high-temp interposing relay kit (relay, base, suppression module, bracket), change-over diodes, aux socket | IL, FAN-1,2, TH-1,2,3, IPR + 3 children |
| E | AC distribution | Incoming AC MCB (CINC), one branch MCB per AC load or load pair, spares, AC MCB auxiliary contacts | CINC 6A, C1 lamp, C2 fan-1+TH-1, C3 fan-2+TH-2, C4 TH-3, C5 spare, 3 aux contacts |
| F | DC distribution | DC1 main (Q1) then one Q1.n per device PS1, spares; DC2 main (Q2) then Q2.n per device PS2, spares; change-over MCBs (QCOD) where diodes exist; DC aux contacts | Q1 16A + Q1.1–Q1.13; Q2 16A + Q2.1–Q2.13; 4 aux contacts |
| G | Terminal blocks | One row per terminal strip: AC input, AC distribution, lighting, fan/thermostat, smoke detector, socket, DC1/DC2 input, DC1/DC2 distribution, change-over, annunciator, IO knife-disconnect per IO slot, DI negative, RTAC COM, inter-panel | X-AC, X3-AC, TBL, THF, XSD, X-DC1, X-DC2, X4-DC1, X4-DC2, XIP |
| H | Grounding | AC safety ground busbar and instrument ground busbar (description only, no make/model), then the device nameplate row (ADR 0026) | AC SAFETY POWER-GROUND, INSTRUMENT-GROUND, 11 device nameplates |

**What changes by panel type**

- **Network cabinets (001/002):** group B is FOPP + switches + gateway + firewall; group C is SFP-heavy; 13 DC branch MCBs per feed (10 used, 3 spare).
- **Control cabinet (003):** group B is GPS clock, RTAC, and an Axion IO chassis whose children are chassis, CPU, 2 power couplers and 4 DI modules; group D adds change-over diodes; group F adds QCOD MCBs; group G adds 58 knife-disconnect blocks per Axion DI slot (D–G), DI negative blocks and RTAC COM blocks.
- **WS console (0010):** a smaller Rittal console; group B is workstation, monitor, keyboard/mouse; ventilation filters replace fans; one thermostat; only one ground busbar.
- **Loose material:** its own sheet, "Loose Material" by default, after the cabinet sheets and before Power Consumption, written only when the substation has loose material. It uses the panel BOM layout (grey title block over A:G, header row, SR.NO from 1, hidden HWIO column, A4 portrait, rows 1–2 repeated) and is issued under the document that `loose_material.host_panel` names. It holds items not mounted in any cabinet: wall annunciator and mount kit, HMI and Office software, GPS antenna kit, display/USB/DVI cables, and fibre patch cords as "1 Lot". An item is either a library part (with its kit children, feeding panel and power) or free text: a description, a quantity and an optional tag, printed with MAKE, MODEL and ORDERING CODE left empty, because the tool must not suggest an ordering code exists.
- **Cable suggestions** (plan M65, Q66, Q71): the app suggests one patch cord per link, counted once at its upper end: each L2 switch's downlinks (in the cabinet up to what its own L1 switches and the devices sending downlinks to it there take, the rest between cabinets), its L3 uplinks and the external links on its side; the L1 A-B interlinks once from side A, ring links once per neighbour pair. Lengths: 2 m in a cabinet, 5 m between cabinets, none for L3 uplinks, an external link's own `cable_length_m`; `design_basis.cables` (`in_cabinet_m`, `inter_cabinet_m`, `external_m`) changes them. A library `cable` part with the cord's `media` and `length_m` is named; otherwise the cord is free text ("LC-LC duplex patch cord, MM") and a warning says so. A cord already listed (same from, to, media and speed) is not suggested again. Nothing is written until the engineer accepts; accepted cords are loose rows with cable data.

The network content also splits by LAN: Cabinet 001 holds every LAN-A device, Cabinet 002 the identical LAN-B set. A generator can create 002 by mirroring 001 and swapping A→B, 1→2 in tags.

## Columns of a panel BOM

Each material row has 7 columns (A–G) on issued sheets and 8 (A–H) on hidden masters. Row 1 is a merged title A1:G1; row 2 is the column header; materials start at row 3.

| Col | Header | Content rule | Example |
| --- | --- | --- | --- |
| A | SR.NO | 1 on the first row, then `=<cell above>+1`; skips the blank separator rows so numbering is continuous | 1, 2 … 71 |
| B | ITEM DESIGNATION | Tag of the device or circuit (rules in the next section). Blank on child rows; the parent tag cell is merged down over its children (e.g. B4:B7, B22:B25). Non-tagged commodity rows use a plain label | PSA1-L2-ESW-A01, PSA1-Q1.3, Cable Manager |
| C | DESCRIPTION | Function + key rating, written "\<rating>, \<poles> MCB For \<load>" for breakers and "Terminal Blocks For \<circuit>" for strips. Devices state LAN, Purdue level and port mix | 2A,2P MCB For L1\_ESW\_A11 PS1 |
| D | QUANTITY | Integer, or "1 Lot". May be a formula when built from a count (SFP qty `=24+3`) | 27 |
| E | MAKE | Manufacturer short name | Ruggedcom, SEL, Schneider |
| F | MODEL | Catalogue model or family; for SFPs and simple parts it equals the ordering code | RST-2228, SEL-3555, UT-2.5-MTD |
| G | ORDERING CODE | Full order string including option suffixes; equal to MODEL when no options. Merged F/G cells allowed over child rows with no code | 6GK6222-6AB00-5CC0-Z A05+B05+C05+D05+E05+F05+G05 |
| H | HWIO (masters only, hidden) | Number of hardwired alarm inputs this row sends to the Axion DI cards. H1 = SUM(H3:Hn) gives the panel's HWIO total | Switch = 1 per unit, AC aux contacts = 3, DC aux contacts = 2 |

Title cell text is two lines: line 1 the cabinet document/tag number, line 2 "\<Substation> - \<Cabinet name>", e.g. "861-GIS01-PSA-0001 / GIS Substation - PSA Cabinet - 001". On masters the panel's HWIO total sits in H1 next to the title.

Project name, document title, supplier document number and revision are not cells; they go in the page header (see Output requirements).

## Tag naming conventions

Device tags follow `<PANEL>-<LEVEL>-<TYPE>-<SIDE><NN>` (ADR 0030), and every circuit or terminal strip is tagged `<PANEL>-<CIRCUIT CODE>`. The panel prefix is PSA1, PSA2, PSA3 or WS. Rows with quantity > 1 use a range or list in one tag instead of one row per unit.

**Network devices and Purdue levels**

| Level token | Meaning | LAN-A tags (Cabinet 001) | Numbering rule |
| --- | --- | --- | --- |
| L2 | Purdue Level 2 – station/supervisory backbone switch | PSA1-L2-ESW-A01 | LAN letter + 01 |
| L1 | Purdue Level 1 – bay/IED access switches (24 MM FO ports) | PSA1-L1-ESW-A11 to A16 | LAN letter + 11, 12, …; one row, range tag "A11 to A16" |
| EXT | External-systems switch (16 MM + 4 RJ45) | PSA1-EXT-ESW-A01 | LAN letter + 01 |
| EXT (FW) | Firewall for external systems | PSA1-EXT-FW-A01 | LAN letter + 01 |
| L2-L3 | Uplink to Level 3 / control room, via single-mode FOPP | PSA1-FOPP-CCR-A01 | CCR = central control room |

LAN-B devices in Cabinet 002 swap the prefix and LAN letter: PSA2-L2-ESW-B01, PSA2-L1-ESW-B11 to B16. Gateways follow the same rule: PSA1-L2-GW-A01, PSA2-L2-GW-B01.

**Every device with a level (ADR 0030).** A group B device whose part has a Purdue level gets level, type, side and a running number; the gateway, GPS clock, RTAC and workstation are L2. The side is the row's LAN letter, or A in a panel with no LAN (PSA3-L2-GPS-A01, PSA3-L2-RTAC-A01, WS-L2-SRV/OAS/EAS-A01). NN counts per panel, level, type and side from the level's first number (L1 from 11, the others from 01), so two gateways in one panel are GW-A01 and GW-A02. The operator workstation, engineering workstation and DA server share one part and get OWS, EWS and SRV from their role. A library `tag_pattern` or a panel row's own tag still wins. The check report fails any tag that two device units share. Parts with no type code (Keyboard & Mouse, Cable Manager) carry a label, not a tag.

**Other device type codes:** GPS (clock), RTAC (data concentrator), HWIO (Axion IO), IL (lamp), FAN-1,2, TH-1,2,3, IPR (interposing relay), COD-1/-2 (change-over diodes neg/pos), AUX PS (socket), FILTER, MONITOR, SRV/OAS/EAS (workstation), OWS, EWS and SRV (operator workstation, engineering workstation, DA server).

**Circuit and strip codes**

| Code | Meaning |
| --- | --- |
| CINC | Incoming AC MCB |
| C1, C2 … | AC branch MCBs, in load order: lamp, fan-1+TH-1, fan-2+TH-2, TH-3, socket, spare |
| Q1 / Q2 | DC main MCB, feed 1 / feed 2 |
| Q1.n / Q2.n | DC branch MCB for device PS1 / PS2; same n on both feeds = same device |
| QCOD-n | MCB after the change-over diodes (single-fed loads, e.g. annunciator, monitor) |
| X-AC, X-DC1, X-DC2 | Incoming AC / DC1 / DC2 strips (UT-16) |
| X3-AC, X4-DC1, X4-DC2, X4-COD | AC / DC1 / DC2 / change-over distribution strips (UT-2.5-MTD) |
| TBL, THF, XSD, XPS, X-ANN | Lighting, fan+thermostat, smoke detector, socket, annunciator strips |
| XDIPD…XDIPG, XDIN | Knife-disconnect DI strips per Axion slot D–G, DI negative |
| XRTAC-Cn | RTAC serial COM port n |
| XIP | Inter-panel wiring |

Inside MCB descriptions the load is named without the panel prefix and with underscores: "2A,2P MCB For L1\_ESW\_A11 PS1". SFP rows are tagged by host switch without the panel prefix: "L2-ESW-A01 SFP (SM)".

## Derivation rules: what follows from the devices

Only groups A–C are chosen by the engineer; groups D–H and the HWIO column are almost fully derived from them. These are the rules the example follows, with the observed values so the tool can be tested against this file.

**DC distribution (group F)**

- Every DC-powered device has two supplies, PS1 and PS2. Each gets one 2A 2P branch MCB on feed 1 (Q1.n) and one on feed 2 (Q2.n), with the same n on both feeds.
- n follows group B order, and a multi-quantity row expands to one MCB per unit (6 L1 switches → Q1.2–Q1.7).
- Spare branches are added per feed: 3 in Cabinets 001/002 (10 used), 1 in Cabinet 003 and the WS console. Make spare count a panel input. Each spare is rated as the largest device branch on its feed unless the panel sets its own rating (`dc_spare_rating_a`).
- Branch rating (ADR 0019): each branch MCB is the smallest rating in the chosen DC catalogue that meets every condition that applies: (a) running, at least `current_factor` (1.3) × W ÷ V of one unit; (b) inrush, at least `inrush_a` ÷ the catalogue's magnetic trip multiple, when the device gives an inrush that lasts at least `inrush_min_ms` (10 ms) or of unknown duration and the catalogue has a trip curve or multiple; (c) floor, at least the design constant `min_branch_mcb_a` (2 A). A DC load uses the catalogue's DC multiple when it has one, else the AC multiple or the curve's lower bound. The library's per-device `min_branch_mcb_a` is deprecated: it still parses and the check report warns when it is above the computed rating, but it sets nothing. In the example every device branch computes to 2 A, as the workbook shows.
- Main MCB (Q1/Q2) rating: 16A where the per-feed design current ΣQ ≈ 7.1 A (Cabinets 001/002), 6A where ΣQ ≈ 1.5 A (Cabinet 003, WS). Implement as "next standard size above ΣQ, minimum 6A" with a manual override.
- Float voltage (Q37, ADR 0019 point 7): the DC catalogue's `dc_rating_v` and each DC-fed device's `input_v_max` are checked against `dc_float_v` (140 V). A value below it, or a missing catalogue rating, is a warning in the check report, never a change of rating; choosing a DC-rated brand is the project's decision.
- Single-fed DC loads (annunciator, monitor) are fed through change-over diodes: add COD-1 (neg), COD-2 (pos), QCOD-1 for the load, QCOD-2 spare, and an X4-COD strip.
- DC auxiliary contacts: one per main MCB, plus one per branch whose trip must be alarmed (firewall Q1.10/Q2.10 in 001/002). Qty 4 in 001/002, 2 elsewhere.

**AC distribution (group E)**

- CINC = 6A normally; 16A when the cabinet has a 10A auxiliary socket (Cabinet 002).
- Branches in this order: C1 lamp 1A; C2 fan-1 + TH-1 2A; C3 fan-2 + TH-2 2A; C4 TH-3 1A; socket 10A if present; one 2A spare, unless the panel sets its own spare rating (`ac_spare_rating_a`; unset, the spare is the largest housekeeping branch). The WS console (no fans) has C1 lamp, C2 TH-1, C3 spare, all 1A. These ratings are panel inputs whose defaults are the values stated; a housekeeping part that gives its AC watts is sized from them, never below the stated rating (ADR 0032).
- AC auxiliary contacts: one on CINC and one on each fan circuit (C2, C3) → 3; WS console 1 (CINC only).
- AC-powered devices (ADR 0025): each unit of a group B part with `supply_type: VAC` (not `excluded_from_power`) gets its own branch after the socket and before the spare, in group B order, named by its tag without the panel prefix and sized as the DC branches are (group F, ADR 0019) from the AC catalogue at the part's voltage or the AC system voltage. The spare stays the largest housekeeping branch. CINC is raised to the smallest rating above the largest such branch and to at least the panel's AC design current (Σ current factor × W ÷ V over those units). A part with `alarm_on_branch_mcb` adds its branch to the AC auxiliary contacts; an equipment or panel row may set `alarm_on_branch_mcb` to override the library's value. The example has no such device.

**Breaker part numbers.** Breaker part numbers come from the library's catalogues (ADR 0017, ADR 0023). The default MCB catalogue is Schneider Acti9 iC60N 2-pole, `A9F742` + 2-digit rating (1A = A9F74201, 2A = A9F74202, 6A = A9F74206, 10A = A9F74210, 16A = A9F74216), with aux contact A9A26924; each catalogue gives its codes per rating (`code_pattern` or `codes`), its trip curve and magnetic multiples, and `dc_rating_v`. The library may carry further brand sets (`catalogue_brands`) for MCBs, aux contacts, terminal blocks, busbars and housekeeping parts, and a project or substation picks one per catalogue with `catalogue_choice`; the substation's choice wins over the project's. `catalogue_choice.mcb` sizes the AC branches (group E, including CINC) and, unless `mcb_dc` is set, the DC branches too; `mcb_dc` names a separate DC-rated set for group F and must have `dc_rating_v`. Alternatives of a device are library parts that share its `alt_group` key, optionally ranked `tier: low | mid | high`.

**Terminal block quantities (group G)**

Part numbers come from the chosen catalogue brand (ADR 0017). The quantities below are panel defaults: the engineer may override any strip's quantity or block type per panel, and the spare terminal fraction (`spares.terminals_fraction`) is added to each wiring strip's quantity, rounded up, before any override; strips a device brings stay as its part gives them (ADR 0033).

| Strip | Type / code | Rule seen in the file | 001 | 002 | 003 | WS |
| --- | --- | --- | --- | --- | --- | --- |
| X-AC | UT-16 / 3044199 | Fixed per cabinet | 6 | 6 | 6 | 4 |
| X3-AC | UT-2.5-MTD / 3064085 | 2 × number of AC MCBs incl. CINC | 12 | 14 | 12 | 8 |
| X-DC1, X-DC2 | UT-16 / 3044199 | Fixed per cabinet, each | 6 | 6 | 6 | 4 |
| X4-DC1, X4-DC2 | UT-2.5-MTD / 3064085 | 2 × (branches per feed + 1), each; rounded up to 32 in network cabinets | 32 | 32 | 10 | 6 |
| TBL | UT-2.5-MTD | Lamp, fixed | 4 | 4 | 4 | 4 |
| THF | UT-2.5-MTD | Fans + thermostats | 12 | 12 | 12 | 5 |
| XSD | UT-2.5-MTD | Smoke detector, fixed | 4 | 4 | 4 | 4 |
| XPS | UT-2.5-MTD | Only if socket | – | 4 | – | – |
| X4-COD | UT-2.5-MTD | Only if change-over diodes | – | – | 8 | 6 |
| X-ANN | UT-2.5-MTD | Annunciator feed | – | – | 4 | – |
| XDIPD–XDIPG | UT-2.5-MT / 3046362 | 58 per Axion DI slot, one row per slot | – | – | 4 × 58 | – |
| XDIN | UT-2.5-MT | DI negative common | – | – | 40 | – |
| XRTAC-C1…C6 | UT-2.5-MT | 5 per RTAC serial port, one row per port | – | – | 6 × 5 | – |
| XIP | UT-2.5-MT (UT-2.5-MTD on WS) | Inter-panel wiring | 40 | 40 | – | 12 |

**Network accessories (group C)**

- FOPP: 96-core SM patch panel → child rows spool (1), splice holder (1), LC SM pigtails (qty = cores, 96).
- SFPs are sized per host switch from its port allocation: L2 switch = 2 × 1000BASE-LX SM for the L3 uplink, 1G MM per 1G downlink, 100BASE-FX MM per 100 Mb device (GPS). L1 switches: 27 × 1000BASE-SX MM, entered as `=24+3` (24 uplink ports + 3 spare). Firewall: 2 MM SFPs.
- Cable managers: 9 per network cabinet (roughly one per rack-mounted switch/patch panel). Every panel counts them by the layout's rule: one under each rack-mounted switch, firewall or patch panel unless the row's `cable_manager` says otherwise. The example's firewall row turns it off, which gives the 9 (ADR 0013, amended 2026-11-27).
- RTAC serial cables (SEL-C607): one per used COM port (6), matching the 6 XRTAC strips.

**Device nameplates (last row of group H before any miscellaneous rows, ADR 0026).** When the library names a `nameplate` housekeeping part, each panel BOM ends with one row of it whose quantity is the panel's tagged group B units: one per unit, DIN rail included, kit children, housekeeping parts, MCBs, strips and loose items excluded. The plate text is the unit's tag as its MCB rows print it, without the panel prefix and with underscores (L2_ESW_A01, L2_GW_A01, L2_GPS_A01); a tag override is printed as written. In the example: 11 in Cabinets 001/002, 3 in Cabinet 003 and the WS console. The row has no HWIO and no power line.

**Miscellaneous rows (group H, plan M70).** A panel's `options.misc_items` print after its nameplate row, one row per entry in order: column C the text as written (e.g. "Miscellaneous: cable ties, labels"), quantity 1 Lot, no tag, make, model, code, HWIO or power line. A panel's `notes` are never printed.

**Nameplate text and the PANEL row (plan M75).** The design basis tagging may give a category a `nameplate_pattern`, with the placeholders `{tag}` (the plate text above), `{full_tag}` and `{purpose}`; a category without one prints `{tag}`. An enclosure's `ip_rating` and `colour`, when given, end the PANEL row's description as "IP Rating: IP54" and "Colour: RAL 7035".

**Housekeeping kit (group D).** Every cabinet gets lamp + door switch, interposing relay kit (relay, base, suppression module, bracket) for the high-temperature alarm, and either 2 fans + 3 thermostats (forced ventilation) or vent filters + 1 thermostat (natural convection). The choice follows from Heat Calculations. Part numbers come from the chosen catalogue brand (ADR 0017). These counts are panel inputs whose defaults are the values stated; a panel may also add a heater or hygrostat, and say whether its smoke detector is supplied or only wired to terminals (ADR 0032).

**HWIO points (hidden column H).** Each row contributes its hardwired alarm inputs: 1 per L2/EXT switch, 1 for the GPS clock, 3 for the AC aux contacts, 2 for the DC aux contacts on the mains. Panel totals in the example are 17, 17 and 6. Summed across panels, they give the hardwired DI count that the Axion DI modules in Cabinet 003 must cover.

**Nameplates sheet (ADR 0026).** After Loose Material, laid out and printed like a panel BOM (merged title over A:D, the substation name above "Device Nameplates", header row, rows 1–2 repeated, A4 portrait, the BOM header and footer under the first panel's document): columns SR.NO, PANEL (cabinet number), PLATE TEXT and DEVICE (the unit's group B description), one row per plate in panel and group B order, SR.NO continuing across panels.

## Power Consumption sheet

The sheet lists every powered device once per cabinet, split into a 125 V DC block and a 230 V AC block, and totals each block with a 25% margin. Result in the example: 2,177.5 W DC + 1,090.3 W AC = 3,267.8 W.

**Layout, top to bottom**

1. Per cabinet, in BOM order (Cabinet-1, Cabinet-2, Cabinet-3, Workstation Cabinet): a title row "Power Consumption for \<cabinet>" merged A:L.
2. A "DC LOAD" label (B:C merged), a header row, one row per DC device, then a "TOTAL POWER (W)" row.
3. An "AUX AC LOAD" label, header, one row per AC device, total row.
4. A last block "Power Consumption for External Equipment" for loose items that draw station DC (the annunciator), DC only. Its rows reference the Loose Material sheet (for example `='Loose Material'!C4`).
5. "TOTAL POWER CONSUMPTION SUMMARY": 125V DC LOAD, 230V AUX AC LOAD, TOTAL POWER (W); then NOTES (25% margin; datasheet rated values) and a printer footnote.

**Which BOM rows appear:** only rows that draw power. DC block = group B devices (switches, gateway, firewall, GPS, RTAC, Axion, workstation, monitor); FOPP, SFPs, cables and passive parts are excluded. AC block = lamp, fans, thermostats, interposing relay.

**Columns**

| Col | Header | Source |
| --- | --- | --- |
| B | S.NO | 1…n within the block |
| C | POWER SUPPLY | "125V" or "230V" (typed) |
| D | INPUT TYPE | "VDC" or "VAC" |
| E | COMPONENT DESCRIPTION | Reference to master BOM DESCRIPTION, e.g. `='Panel 1'!C8` |
| F | QTY | Reference to BOM QUANTITY |
| G | MAKE | Reference to BOM MAKE |
| H | MODEL NUMBER | Reference to BOM MODEL |
| I | UNIT POWER CONSUMPTION (W) | Typed, from datasheet (device library value) |
| J | TOTAL POWER (W) | `=F*I` |
| K | TYPE OF LOAD | CONTINUOUS (DC devices, annunciator) or INTERMITTENT (AC housekeeping) |
| M–N (hidden), O–R (outside print area) | MCB / COR sizing | See formulas below; header row 6 only |

Print area is A1:L97, so columns M–R never print; they are the engineer's breaker-sizing helper.

**Formulas**

```latex
J = F \times I \qquad \text{Block total} = 1.25 \times \sum J
```

```latex
N = \frac{I}{V} \quad (V = 125 \text{ for DC}, 230 \text{ for AC}) \qquad O = 1.3\,N \qquad P = \lceil O \rceil \qquad Q = O \times F \qquad R = Q
```

- N “Required Load” = per-unit current (A); O = +30%; P = per-device MCB rating; Q = contribution to the main MCB (A); R = continuous current for change-over (COR) diode selection.
- V comes from the device's supply type: 125 for DC loads, 230 for AC loads.
- Summary: DC = sum of every DC block total including External Equipment; AC = sum of the four AC block totals.
- Heat Dissipation reads columns C, D, E, F, G, H, I of this sheet, so this sheet is the single list of powered devices for the whole workbook.

## Heat Dissipation and Heat Calculations sheets

Heat Dissipation converts every powered device to heat with no margin; Heat Calculations uses the cabinet totals to prove the fans (PSA cabinets) or natural convection (WS console) are enough. In the example the PSA cabinets need 391, 391 and 172 m³/h against 716 m³/h fans, and the console rises 6.96 °C, under the 10 °C limit.

**Heat Dissipation layout.** One block per cabinet (Cabinet-1, -2, -3, Workstation, then "PSA Auxiliary Equipment"), each with a title row merged A:L, a header row, one row per powered device (DC rows first, then AC rows, in one table), and a TOTAL row. Then CALCULATIONS and NOTES text: unit heat = W × 3.41; auxiliary equipment is outside the panels and excluded from the fan check.

| Col | Header | Source |
| --- | --- | --- |
| B | S.NO | 1…n |
| C, D | POWER SUPPLY / INPUT TYPE | From Power Consumption C, D |
| E | COMPONENT DESCRIPTION | From Power Consumption E |
| F, G | MAKE, MODEL NUMBER | From Power Consumption G, H |
| H | QTY | From Power Consumption F |
| I | UNIT W | From Power Consumption I |
| J | UNIT HEAT DISSIPATION (BTU/HR) | `=(L*3.41)/H` |
| K | TOTAL HEAT DISSIPATION (BTU/HR) | `=H*J`; total row = SUM |
| L | TOTAL HEAT DISSIPATION (W) | `=I*H`; total row = SUM |

**Heat Calculations – forced ventilation (PSA cabinets 1–3).** Constants sit in the top-right box: TMax = 35 °C, TInt = 25 °C, air constant k = 4.1 m³K/Wh. Per cabinet:

```latex
P_{W} = \frac{\text{Total BTU/h}}{3.41} \qquad \dot V_{req} = \frac{P_{W} \times k}{T_{max} - T_{int}} \;[\text{m}^3/\text{h}]
```

The result is compared with the selected fan throughput (716 m³/h). A combined check then treats the three line-up cabinets as one internally open volume: Σ required = 954.8 m³/h against 3 × 716 = 2,148 m³/h, and prints a pass sentence.

**Heat Calculations – natural convection (WS console).** Heat transfer coefficient for sheet steel = 5.5 W/m²°C. Cabinet H = 1.6 m, W = 0.8 m, D = 0.636 m.

```latex
A = 1.8\,H\,(W + D) + 1.4\,W\,D \qquad \Delta T = \frac{P_{W}}{A \times 5.5}
```

A = 4.848 m² and ΔT = 6.96 °C; because ΔT < 10 °C the sheet concludes natural convection is enough, which is why the console BOM has vent filters and no fans.

**Rule for the tool:** compute both checks for every cabinet. If natural-convection ΔT ≤ (TMax − TInt), specify filters + 1 thermostat; otherwise specify fans whose throughput ≥ required airflow, plus the fan thermostats and their AC branches. That decision feeds back into groups D, E and G of the BOM. A forced cabinet keeps two fans: the catalogue fan, or else the smallest of the catalogue's `larger_fans` whose pair moves the required airflow; when none is enough, the largest is fitted and the airflow check fails (ADR 0029).

## Relationships between sheets

The workbook is one chain: master BOM → Power Consumption → Heat Dissipation → Heat Calculations, linked by live cell references. The heat check's ventilation choice (fans or filters) is fed back into the BOM, and the issued BOM sheets are copies of the masters for printing.

&#91;embedded content: workbook data flow · 5 sheet groups\]

The panel ↔ power relationship is row-for-row: every powered BOM row has exactly one Power Consumption row that reuses its description, quantity, make and model, and adds only unit watts and supply type. Branch MCB ratings from Power Consumption's sizing columns set the ratings in BOM group F.

## Formatting

The whole workbook uses Calibri, thin black borders on BOM sheets and medium-framed grey-header tables on calculation sheets. Colours come from the Office 2007 theme: grey = Background 1 darkened 35% (≈ #A6A6A6) or 15% (≈ #D9D9D9); dark blue = Text 2 (#1F497D). Sizes below are point sizes; widths are Excel character units; heights are points. Page header and footer content is specified under Output requirements.

**Panel BOM sheets (1–4; masters are the same unless noted)**

| Element | Font | Fill | Alignment | Border | Size |
| --- | --- | --- | --- | --- | --- |
| Title A1:G1 (merged), two lines | 24 bold | #A6A6A6 | Centre / middle, wrap | Thin all sides | Row 90 (masters 66–76) |
| Header row 2 | 20 bold | None | Centre / middle, wrap | Thin | Row 26.25 (53.1 on sheet 4) |
| SR.NO, QUANTITY, MAKE, MODEL, ORDERING CODE | 20 regular | None | Centre / middle; G wraps | Thin | Row 26.25–30 |
| ITEM DESIGNATION | 20 **bold** | None | Left / middle, wrap | Thin | – |
| DESCRIPTION | 20 regular | None | Left / middle, wrap | Thin | – |
| Rows with long order codes (switches) | Same | None | Same | Thin | Row 52.5 |
| Grounding rows (long wrapped text) | Same | White | Left, wrap | Thin | Row 78.75–131.25 |
| Separator row between groups | – | None | – | Thin (row stays boxed) | Same as body |
| Revised cells since last issue | Same | Yellow #FFFF00 | Same | Thin | – |
| Loose-material title (Loose Material sheet, row 1, A:G) | 24 bold | #A6A6A6 | Centre, wrap | Thin | Row 90 |

Column widths on issued sheets: A 12.29, B 53.71, C 108.71, D 23.14, E 22.29, F 43.43, G 60.57. Masters add H (HWIO) ≈ 23–30 wide, hidden, and a 4.57-wide spacer column.

Merges: A1:G1; a parent tag merged down over its child rows (FOPP B4:B7, IPR kit B22:B25, Axion B6:B10, annunciator + mount B49:B50, GPS accessories B53:B57); F/G merged over child rows with no code (F4:F6, G4:G6); G53:G57 holds "Included with SEL-2488".

Page setup: A4 portrait, fit to page (scale ≈ 29%), centred horizontally; margins left/right 1.0 cm, top 3.0 cm, bottom 2.0 cm; rows 1:2 repeat on every page; page-break preview at 60–70% zoom.

**Calculation sheets (Power Consumption, Heat Dissipation)**

| Element | Font | Fill | Border | Row height |
| --- | --- | --- | --- | --- |
| Cabinet title (merged A:L) | 18 bold, single underline, dark blue | None | None | 23.25 |
| Block label "DC LOAD" / "AUX AC LOAD" (merged B:C) | 15 bold, dark blue | #D9D9D9 | Medium box | 20.25 |
| Table header | 12 bold, dark blue, centred, wrap | #D9D9D9 | Medium outer, thin inner | 32.25 (48 on Heat Dissipation) |
| Data rows | 12 bold black; description left + wrap, others centred | None | Thin inner, medium outer frame | 18.75 |
| TOTAL row (label + value) | 12 bold, dark blue | #D9D9D9 | Medium | 18.75 |
| Summary table (Power Consumption) | 12 bold | Total cell #D9D9D9 | Medium all cells | – |
| Notes / calculation text | 11 regular | None | None | Default |

Number formats: General on Power Consumption; 0.00 on Heat Dissipation heat columns and totals.

Column widths – Power Consumption: A 8.29, B 10.86, C 13.86, D 12, E 65.57, F 7.29, G 25, H 33, I 34.29, J 25.57, K 19.29, L 8.71 (M–N hidden). Heat Dissipation: A 6, B 11.71, C 14, D 10, E 61.71, F 17.86, G 34.86, H 9.71, J 30.29, K 28.57, L 22.71, M 3.57.

Page setup: A4 landscape, scale 49–50%, margins 1.8 cm sides / 1.9 cm top and bottom, print areas A1:L97 and A1:M66.

**Heat Calculations.** Plain 11 pt text laid out as worked equations across columns B–H, no fills. Each cabinet's working is boxed with a medium border; the constants (TMax, TInt, k) sit in a medium-bordered box at J3:L5 and the steel coefficient at I53:M53. Landscape A4 at 78%, print area A1:N70.

## Output requirements

The tool shall write a single Excel workbook in which every printed sheet has a page header and a page footer filled from project and panel data. Header and footer are Excel print headers/footers (Page Layout), not worksheet cells.

**Excel workbook**

| ID | Requirement |
| --- | --- |
| OUT-1 | Output is one .xlsx file (Office Open XML, no macros) that opens in Excel 2016 or later without a repair prompt. |
| OUT-2 | File name is configurable; default `<project doc no.>_PSA_BOM_Rev<rev>.xlsx`. |
| OUT-3 | Sheet order: one BOM sheet per cabinet in panel order, then Loose Material when the substation has any, then Nameplates when any panel has a nameplate row (ADR 0026), then Power Consumption, Heat Dissipation, Heat Calculations, then Summary BOM when `output.include` names it (ADR 0035), then Spare Parts when the spares policy or `spares_list` gives a line (ADR 0035), then Cable Schedule when a loose row carries cable data (ADR 0035), then Notes when `output.include` names it and a row has a note (ADR 0035, plan M71), then IED Schedule when `output.include` names it and the network has a schedule (ADR 0035, plan M80), then Revision History when there is a recorded issue or a prepared, checked or approved name (ADR 0036). Sheet names are configurable (`output.sheet_names`, including `loose_material`, `nameplates`, `summary_bom`, `spare_parts`, `cable_schedule`, `notes`, `ied_schedule` and `revision_history`). |
| OUT-4 | Each BOM sheet carries the HWIO column hidden, so no separate master sheets are needed. |
| OUT-5 | Calculated cells are live Excel formulas, not pasted values: SR.NO, Power Consumption references to BOM cells, J = F × I, block totals × 1.25, summary sums, Heat Dissipation references and heat formulas, Heat Calculations airflow and ΔT. The workbook is set to recalculate fully on open. |
| OUT-6 | Formatting follows the Formatting section: fonts, fills, borders, column widths, row heights, merges, number formats. |
| OUT-7 | Print setup per sheet: A4, orientation, scale or fit-to-page, margins, print area, repeating title rows 1:2 on BOM sheets, page-break preview view. |
| OUT-8 | Cells changed since the previous revision can be highlighted yellow (#FFFF00) when a revision comparison is requested. The comparison includes the Loose Material sheet; a previous issue from before v0.2 is compared through the second table of the host panel's sheet, where v0.1 printed it. Without a chosen file, the comparison uses the substation's last recorded issue when its file is unchanged (ADR 0036). A row marked as revised by hand is highlighted the same way, and the mark is recorded with the next issue (ADR 0036 amendment, plan M79). |

**Page header (every printed sheet, every page)**

| Zone | BOM sheets | Calculation sheets | Excel code / source |
| --- | --- | --- | --- |
| Left | Company logo | Company logo | `&G` picture; logo file from project settings |
| Centre, line 1 | Project name, Calibri bold 28 pt | Project name, bold | Project settings |
| Centre, line 2 | "Bill of Materials for \<cabinet number>" | "Power Consumption for \<scope>", "Heat Dissipation for \<scope>", "Heat Calculations for \<scope>" | Panel record / sheet type |
| Centre, line 3 | "Supplier Doc # \<BOM doc no.>" | "Supplier Doc # \<calc doc no.>" | Project settings, one number per document |
| Right | "Rev : \<rev>" | "Rev : \<rev>" | Revision of that document |

**Page footer (every printed sheet, every page)**

| Zone | Content | Excel code / source |
| --- | --- | --- |
| Left | Document number | Project settings |
| Centre | "Page \<n> of \<total>" | `Page &P of &N` |
| Right | "Rev \<rev> – \<issue date>" | Revision and issue date from project settings |

- The same header and footer apply to the first page and all following pages (no different first page, no odd/even split).
- Header and footer must fit within the top margin (3.0 cm BOM, 1.9 cm calculations) and bottom margin (2.0 cm BOM, 1.9 cm calculations) so they never overlap the table.
- Page numbering restarts on each sheet.

## Automatic panel layout

The tool can fill the substation's panels itself from its equipment list (ADR 0013, rules R5–R9 and their amendments). The example keeps its hand-written panels; `bomgen build --no-layout` builds from hand-written panels only.

The L1 switches are sized from `network.ied_count`, or from the IED schedule when there is one: the ports each side needs per speed and media, which the switches' port groups must serve, and the IED count is then derived from it (ADR 0034).

**Panel capacity**

- Every panel is the enclosure's 42U (`enclosure_u`) less `spares.rack_u_reserved` (10U), so 32U are usable. Blank space has no BOM row (Q25).
- A rack-mounted switch, firewall or patch panel carries a 1U cable manager directly under it, and the pair is one block with no blank plate inside (Q32). `cable_manager` on the equipment entry or panel row gives or removes it on a switch, patch panel, firewall, gateway, RedBox or media converter; a gateway, RedBox or media converter has none unless it is set. The BOM counts the cable managers from the generated rows.
- A 1U blank plate (`layout.blank_plate_u`) goes between two rack neighbours when the upper block ends in an active device. A block that ends in its cable manager needs none. A panel fits when Σ block U + p × blank plate U ≤ 32, where p counts the rack blocks, except the lowest, that carry no cable manager. DIN-rail parts take 0U.
- When the next unit does not fit, the layout opens a new panel. A unit taller than a whole panel is a layout error.

**Which panel**

- Units go into panels in equipment order. The A unit of every redundant pair goes into an odd panel and its B unit into the next even panel, in lock-step, so panel 1 and panel 2 hold the two sides of the same pairs.
- A common device (no side) goes into one of those same panels, the one with the most free U; there is no separate common panel (Q26).
- A monitor or keyboard (`monitor`, `peripheral`) sits on the workstation desk: the layout puts it in no generated panel. It belongs in the console panel; when no manual panel lists its part the layout warns (ADR 0013, amended 2026-11-27).
- `layout.removed` leaves a unit out before the fill. `layout.overrides` then move a device or a pair, in order, and a later move of a unit replaces an earlier one. Every move pins the unit, also when it names the panel the fill chose. A move that does not fit is an error on the check report.

**Where in the panel**

- Rack units stack top to bottom by priority: 1 the time server (`gps_clock`); 2 network (`network_switch`, `patch_panel`, `firewall`, `gateway`, `redbox`, `media_converter`); 3 servers and workstations (`workstation`); 4 the rest. An equipment row's `priority` (1 to 4) replaces its category's. Ties keep equipment order. The BOM row order (group B) stays equipment order.
- A common device (not redundant, side `none`) may name a `panel_hint`: its units go into that panel when they fit, without a pin; a unit that does not fit there goes to the panel with the most free U and the layout warns, naming where it went (ADR 0013, amended).
- A KVM or console (`kvm`, `console`) sits with its bottom edge at waist height: U = round((`waist_height_mm` − `rack_start_mm`) / 44.45), counted from 1 at the bottom of the rack space, with the project's `defaults.layout` (ASSUMED 1000 mm and 200 mm, U18). A second one sits directly above it with the normal clearance. The other units fill from the top down to it, and those that do not fit above go below it in stack order. A panel fits only when every unit gets a place. A panel too short for the anchor is a layout error naming the panel, and its units stack from the top.
- A move may give a `position` among the panel's rack devices (1 = top) or a `top_u`, the U the top of the unit's block sits on, but not both. A `top_u` unit is placed first, then the waist anchor, then the rest from the top in stack order. A `position` wins over the priority and the anchor. A `top_u` block that leaves the rack or overlaps another fixed block or the anchor is a layout error naming the panel.

**Output**

Generated panels are written as ordinary panel files with a `generated` header, B panels in full rather than as mirrors. Each rack unit gets its top U and whether it is pinned. The rest of the generation order then runs on them as on hand-written panels.

## Inputs the tool needs

Three input sets rebuild the whole workbook: a device library (one record per part number), a panel definition (which devices go in which cabinet), and project settings (header/footer data and design constants). Everything else in this spec is derived.

**1. Device library – one record per orderable part**

| Field | Why it is needed | Example (L1 switch) |
| --- | --- | --- |
| part\_id | Key used by panels | RST2228-L1-24MM |
| category | Decides BOM group (A–H) and which rules apply | network\_switch |
| make | BOM col E | Ruggedcom |
| model | BOM col F, Power col H | RST-2228 |
| ordering\_code | BOM col G (full option string) | 6GK6222-6AB00-5CC0-Z A05+B05+C05+D05+E05+F05+G05 |
| description\_template | BOM col C, with {lan}, {level} placeholders | LAN-{lan} Industrial Ethernet switch (Level-1) (24 MM FO Ports) |
| tag\_type | Tag building | ESW |
| purdue\_level | Tag + description: L1, L2, EXT, L3 | L1 |
| supply\_type, voltage | Power block (DC/AC) and current calc | VDC, 125 |
| unit\_power\_w | Power and heat sheets | 77 |
| load\_type | Power col K | CONTINUOUS |
| power\_supplies | 2 = dual feed (Q1.n + Q2.n); 1 = via change-over diodes; 0 = passive | 2 |
| inrush\_a, inrush\_ms | Branch MCB sizing: the peak the magnetic release must not trip on, and how long it lasts (ADR 0019) | – (not given; sized from running current and the 2 A floor) |
| input\_v\_max | Checked against the battery float voltage; a warning when below it | 300 (shipped library; the example library leaves it unset, Q38) |
| alt\_group, tier | Interchangeable parts share a key; tier ranks them low, mid or high (ADR 0017) | RST2228-L1-24MM, no tier (the original part) |
| min\_branch\_mcb\_a | Deprecated: still read, reported when above the computed rating, sets nothing | 2 |
| alarm\_on\_branch\_mcb | Adds DC aux contacts for its branches | false (true for firewall) |
| hwio\_points | Hardwired alarm DIs (col H) per unit | 1 |
| ports | Count and type per port group, for SFP sizing. Speeds 10M, 100M, 1G and 10G; 2.5G, 5G and 25G describe a port but are never sized for SFPs (ADR 0027) | 24 × 100FX MM fixed; 4 × 1G SFP slots |
| children | Kit parts added as child rows, with qty rule | – (FOPP: spool 1, splice holder 1, pigtails = cores) |
| terminals | Strip code + count per unit it adds | – (DI module: XDIP‹slot› × 58; RTAC port: XRTAC-Cn × 5) |
| loose\_items | Parts shipped loose, not in the panel | – (GPS clock: antenna, LMR-400 cables, surge kit, mount) |
| excluded\_from\_power | True for SFPs, FOPP, cables, passives | false |

The library also holds the commodity catalogues: MCBs by rating (1/2/6/10/16 A → A9F742xx), aux contact, terminal blocks by type (UT-16, UT-2.5-MTD, UT-2.5-MT → order codes), busbars, and housekeeping kits (lamp, fan with m³/h, filter, thermostat with W, IPR kit, change-over diodes, socket, and optionally the device nameplate, ADR 0026). Each MCB catalogue also gives its trip curve (B, C, D, K or Z), the magnetic trip multiple for AC and, when known, for DC, and `dc_rating_v`, the voltage the whole breaker is rated for with its poles in series. `catalogue_brands` lists further brand sets per catalogue (ABB S200M, Siemens 5SY, Schneider C60H-DC, Wago and Weidmüller terminal blocks, nVent Erico and Phoenix busbars, and so on), each with an id the project or substation can choose; the default set is the one named `catalogues`. The library may name its own default DC set as `catalogues.mcb_dc`.

**2. Substation and its panels – one substation file, one record per cabinet**

- Identity: cabinet number (861-GIS01-PSA-0001), cabinet name, tag prefix (PSA1), LAN letter (A/B or none), sheet name and order.
- Enclosure: make, model/code, H × D × W, base frame size, cable entry (top/side/bottom). A panel the layout generates may set its own enclosure and kind; unset, it takes the ones every generated panel shares.
- Device list in display order: part\_id, quantity, tag override (optional), purpose text (e.g. "for Dhahran PCC connection"), LAN, cable manager on or off for a network device (optional).
- Network port plan for each switch: downlinks by speed and media (feeds SFP counts), uplinks to L3 (SM).
- Options: aux socket (rating), smoke detector, change-over diodes (auto when single-PSU DC loads exist), ventilation mode (auto from heat check, or forced), spare branches per DC feed and on AC, main MCB override, inter-panel terminal count, grounding busbars.
- Catalogue choice: `catalogue_choice` with a brand id or `default` per catalogue (`mcb`, `mcb_dc`, `aux_contact`, `terminal_blocks`, `busbars`, `housekeeping`); unset keys follow the project's choice, and `mcb_dc` must be a DC-rated set (ADR 0023).
- Equipment: per device, a library `part_id` and optionally `ordering_code` (the part number printed in BOM col G instead of the library's), `overrides` of the library's `height_u`, `unit_power_w`, `supply_type`, `voltage_v`, `power_supplies`, `inrush_a` and `load_type` for this design, and `sfp`: one SFP part per port speed and media of the row's fibre ports (ADR 0024; since ADR 0041, accepted 2026-11-27, on any device with a `part_id`, not only the L1 and L2 switches; a choice no port of the row uses is kept and Checks warns). On a switch, patch panel, firewall, gateway, RedBox or media converter, `cable_manager` true or false gives or removes its 1U cable manager in the panel and on the BOM; unset keeps the category's rule (ADR 0013). A `redbox` or `media_converter` row (ADR 0038) is sized as any other device and reaches the L2 switches through its own L2 link; it is not an IED, and PRP and HSR stay refused.
- Network: `network.ied_count`, or `network.ied_schedule`, one row per bay and IED type with its quantity, ports per side (count, speed, media), attachment (dual, side A or side B only) and whether it lands on L1 or L2; a substation gives one or the other (ADR 0034). `network.l1_per_side` and `network.l2_per_side` set the switch counts per side in place of the sizing's; a count below the sizing's stops the sizing and names the ports it is short of (Q72).
- Layout: `layout.blank_plate_u`, `layout.overrides` (device and pair moves with an optional `position` or `top_u`) and `layout.removed`, for the automatic panel layout.
- Loose material: `loose_material.host_panel`, the panel whose document the Loose Material sheet is issued under, and `items[]`, each a library `part_id` with quantity, tag, children and `fed_from`, or a free-text `description` with quantity and tag (ADR 0022).
- BOM document data for its page header/footer: supplier document number, revision, issue date.
- Revision: changed rows/cells to highlight yellow.

**3. Project settings**

- Header and footer data: project name, substation name, company logo image, supplier document numbers for Power Consumption, Heat Dissipation and Heat Calculations, revision and issue date per document.
- Output: file name pattern, sheet names.
- Design constants: DC 125 V, AC 230 V, power margin 25%, current factor 1.3, BTU factor 3.41, TMax 35 °C, TInt 25 °C, air constant 4.1 m³K/Wh, steel coefficient 5.5 W/m²°C, minimum main MCB 6 A, minimum branch MCB 2 A (`min_branch_mcb_a`), shortest inrush that sizes a branch 10 ms (`inrush_min_ms`), battery float voltage 140 V (`dc_float_v`).
- Defaults for every substation: the catalogue choice (`defaults.catalogue_choice`), the spares, and the layout heights `defaults.layout.waist_height_mm` and `rack_start_mm` (Automatic panel layout). The loose material is per substation (above), not a project list.

## Data model and generation order

Build one BOM sheet per cabinet with the HWIO column hidden, and let the calculation sheets reference those cells with live formulas, so the BOM and the calculations always describe the same equipment.

**Entities**

| Entity | Key fields |
| --- | --- |
| Project | name, substation, logo, doc numbers, revisions, issue dates, output file name, design constants, catalogue choice, spares |
| Substation | id, name, equipment, network, spares, catalogue choice, loose material, layout overrides |
| DeviceType (library) | fields listed under Inputs → Device library |
| Catalogue / brand set | kind (mcb, aux contact, terminal blocks, busbars, housekeeping), id, codes per rating, trip curve, magnetic multiples, dc_rating_v |
| Panel | number, name, prefix, LAN, enclosure, options, port plans, sheet name and order, BOM doc no. / rev |
| DeviceInstance | panel, device type, qty, display order, tag override, purpose text |
| BomLine (generated) | panel, group A–H, sr\_no, tag, description, qty (value or formula), make, model, ordering\_code, hwio, parent line, merge span, revised flag |
| PowerLine / HeatLine (generated) | panel, block (DC/AC), source BomLine, unit W, load type, V |
| SheetHeaderFooter (generated) | sheet, header left/centre/right, footer left/centre/right |

**Generation order**

0. Resolve the substation's catalogues: for each kind, the brand `catalogue_choice` names (substation over project, unset means the library's default); the DC set is `mcb_dc`, else the `mcb` choice. Then add a derived part per equipment entry that sets `ordering_code`, `overrides` or `sfp`: the library part with those values, id `<part_id>+<equipment id>`, used by the layout and every later step; the library itself is not changed (ADR 0024).
1. Expand each panel's device instances into units and build tags from prefix, level, type code, LAN and number.
2. Add each device's child kit rows and loose items.
3. Size network accessories from each switch's port plan: SFPs by speed and media (the switch's SFP choice for that speed and media, else the switch's make's extended-temperature SFP (its lowest tier rated down to -40 °C, else its mid tier), else the first matching SFP of its make, else the first in the library), FOPP pigtails = cores, cable managers.
4. Compute device power, then run the heat checks and choose ventilation (fans + 3 thermostats, or filters + 1).
5. Add the housekeeping kit (lamp, ventilation parts, IPR kit, socket, change-over diodes if any single-supply DC loads).
6. Build AC distribution: CINC, branches in fixed order, one branch per AC-powered unit, spare, aux contacts.
7. Build DC distribution: Q1/Q2 mains, one branch per supply unit, spares, QCOD circuits, aux contacts; size each branch from running current, inrush and the 2 A floor (Derivation rules, group F) and the mains from ΣQ, with codes from the DC catalogue.
8. Build terminal strips from the rules table plus each device's own terminal needs.
9. Add grounding busbars, then the device nameplate row (ADR 0026).
10. Sum HWIO per panel and confirm the Axion DI modules cover the total.
11. Number SR.NO, order rows by group A→H with a separator row before groups E, F, G and H, and apply merges for parent/child rows.
12. Generate the Loose Material sheet when the substation has loose material, the Nameplates sheet when any panel has plates, then Power Consumption, Heat Dissipation and Heat Calculations.
13. Build each sheet's page header and footer from project and panel data.
14. Write the .xlsx with live formulas, the formatting and print setup in this spec, and the headers and footers (Output requirements).
15. Produce a check report: SFP counts against port plans, main MCB ratings against ΣQ, fan airflow against required airflow, DI capacity against HWIO total, one line per branch MCB with the numbers behind its rating, and the float-voltage checks on the DC catalogue and the DC-fed devices.
