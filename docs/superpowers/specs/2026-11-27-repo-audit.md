# Repo audit, 2026-11-27

Ali asked for a deep audit of the code, the documents and the library: bugs, optimisations that
are not used, redundancies, improvements with proof, and a review of the library with a task for
the library builder. Audited: `main` at `92a0115` (v0.6.0 plus the unreleased M96 to M100,
psa-devices 1.22.0), on Ali's PC (Windows 11, Python 3.13).

Companion documents:

- [Workflow review after v0.6](2026-11-27-workflow-review-after-v0.6.md), by `bom-workflow-reviewer`:
  the workflow from a SCADA engineer's seat and how the library is presented in the app.
- [Library expansion plan](../plans/2026-11-27-library-expansion.md): the tasks for
  `device-research` and `library-parts` that come out of section 4.

## 1. Verdict

The engine and the app are in good shape for the example project: the gate is green, the pages
answer in 20 to 70 ms, and almost nothing in the package is unused. The weak points are at the
edges of the example:

1. **Inputs the example never uses can crash or mislead.** One typed number locks the panel
   editor, Checks, Preview and Spares (2.1). A 24 V device on the 125 V bus passes with a warning
   or with nothing (2.3). A SEL switch gets RUGGEDCOM SFPs without a word (2.4).
2. **The shipped library cannot fulfil features the app offers.** Heater, hygrostat and supplied
   smoke detector stop the build (2.6); a 13 A socket cannot be built (2.7); all 44 suggested patch
   cords are free text (4.2); there is no KVM or console part for the layout rule that places them.
3. **The library is organised around the example's parts.** 292 of its 388 parts are alternatives
   of 96 originals, 21 physical parts sit under 44 part ids, the tiers mean different things per
   category, and the function tags repeat the category (4.3).

Nothing here moves a golden value. Section 5 ranks the work and says what needs Ali's decision.

## 2. Bugs and rule gaps

Each was reproduced on a temp copy of `examples/` with `data/library/psa-devices.yaml` as its
`library.yaml` (the way `tests/unit/engine/test_engine_shipped_library.py` builds), unless it says
"by reading".

### 2.1 An MCB rating the catalogue lacks passes validation, then breaks the build and the app (high)

- **Do:** in `panels/psa3.yaml` set `options.main_mcb_override_a: 7` (every shipped MCB set has
  1, 2, 6, 10 and 16 A only). The same holds for `dc_spare_rating_a`, `ac_spare_rating_a` and
  `housekeeping.branch_ratings.<load>`.
- **See:** `bomgen validate` prints `OK`. `bomgen build` ends in a Python traceback,
  `ValueError: no Acti9 2P MCB of 7 A in the catalogue`.
- **In the app:** `check_panel_field` returns no message, `set_panel_field` writes the 7 and
  answers `internal: ValueError: …`. From then on `panel_page`, `run_checks`,
  `preview_substation` and `spares` all answer the same internal error, so the panel editor, where
  the field is, cannot be opened to take the value back. Removing the value through the API
  restores everything.
- **Cause:** `McbCatalogue.code_for` raises `ValueError` (`models/library.py:419`); `mcb_line`
  calls it with the override as typed (`engine/mcb.py:31`). The CLI catches `EngineError` and
  `WriterError` only (`cli.py:209`), `panel_page` catches `EngineError` only
  (`app/panel_page.py:212`), and the endpoint wrapper turns the rest into `internal`
  (`app/api.py:239`). Nothing checks an override against `ratings_a` when the file loads.
- **Fix:** refuse the value where it is read: a located `InputError` in the cross-file checks
  (`io/references.py`) naming the set's ratings, so `validate`, `check_panel_field` and the writers
  all refuse it; and raise `EngineError` in `mcb_line` as the backstop. Tests named after the rule,
  one per field. Lead (loader) and `panel-detailing` (engine). No decision.

### 2.2 The DC main can have the same rating as a branch under it (high, needs a decision)

- **See:** with the shipped library, `psa3` and `ws` build with Q1/Q2 at 6 A and a 6 A branch
  below them (the SEL-3555 RTAC and the SEL-3355, set by their 20 A inrush: 20 ÷ 9.05 = 2.2 A, and
  the next rating in the set is 6 A). `dc_main` reports PASS. A fault on that branch can take the
  whole feed with it.
- **Cause:** the DC main is `rating_at_least(ΣQ, min 6 A)` and never looks at its branches
  (`engine/dc_dist.py:167`). The AC side already does: CINC is raised above the largest device
  branch (`engine/ac_dist.py:96`). `dc_main_checks` compares the main with ΣQ only
  (`checks.py:268`).
- **Fix options (Q110):** (a) a `dc_main` warning when a main is not above its largest branch,
  rating unchanged (recommended first step: no value moves); (b) raise the main above the largest
  branch as the AC side does, which moves `psa3` and `ws` from 6 A to 10 A with the shipped library
  and needs an ADR 0019 amendment. The example library's branches are all 2 A, so the golden values
  hold either way. `panel-detailing`.
- **Related, by reading:** `housekeeping.branch_ratings` can put a 16 A fan branch under a 6 A
  CINC (`engine/ac_dist.py:92,161`); built and confirmed, it shows only as an override.

### 2.3 A device for another supply voltage is sized and printed as if it fitted (high)

- **Do:** on a new substation pick `FGR-60F.MOXA-LOW` (Moxa EDR-G9010, 9.6 to 60 V DC) as the
  firewall and `NAP-F23.ADVANTECH-MID` (24 V DC, no input range in the library) as a monitor.
- **See:** no failure. The firewall gets `dc_float WARN: input up to 60 V DC for the 140 V float`;
  the monitor gets nothing. Each gets a 2 A branch on the 125 V bus, sized from 24 V
  (`running 0.91 A`), while the Power Consumption line says 125 V. After typing
  `design_basis.dc_voltage_v: 125` the firewall fails `design_basis`; the monitor still passes.
- **Cause:** the voltage check runs only when the design basis states a voltage, and only for
  parts with an input range (`checks.py:688`); a new substation has no design basis
  (`io/lifecycle.py`). `unit_current` divides by the part's own `voltage_v`
  (`engine/dc_dist.py:75-80`), the power line takes the station's (`engine/power.py:29`).
- **Reach:** 10 shipped parts are 24 or 48 V DC only (the Cisco ISA3000 and Moxa EDR-G9010
  firewall alternatives, the Meinberg microSyncHR, five monitors, the SIMATIC IPC427E), and ten
  alternatives of a 125 V DC original are 230 V AC (a Meinberg clock, seven monitor and
  annunciator displays, two SIMATIC computers). The device database has a `supply_ok: false` flag
  for a tier that needs a converter, but the library part does not carry it.
- **Fix:** check every picked part against the effective station voltage
  (`constants.dc_voltage_v`), by its input range or else its `voltage_v`, with no design basis
  needed (workflow review, question 2 (a)). Lead (`checks.py`). The converter itself is a library
  and model question (4.4).

### 2.4 The automatic SFP silently comes from another make (medium)

- **Do:** make `SEL-2743` the L1 switch of a new substation with 40 IEDs.
- **See:** the BOM row `L1-ESW-A11 to A18 SFP (MM)` is `Ruggedcom 6GK6000-8FG51-0AA0`, qty
  `=16+3`. No check mentions it.
- **Cause:** `automatic_sfp` falls back from the host's make to the first match in library order
  (`engine/network.py:130`). The library has SFPs of four makes (RUGGEDCOM, Fortinet, Cisco,
  Moxa); the 3 SEL hosts with 1G slots have none.
- **Fix:** a check warning when the SFP's make is not the host's ("no SEL SFP in the library; a
  RUGGEDCOM part was taken"), and SEL SFPs in the library (4.2). Lead (`checks.py`),
  `parts-network`.

### 2.5 The vendor-list and lifecycle checks see 21 of the 51 parts on the BOM (medium)

- **See:** on the example, `picked_parts` returns 21 part ids; the built BOM holds 51. The 30
  never checked are the rows the engine adds: SFPs, the cable manager, the serial cable, kit
  children, loose accessories and the whole housekeeping kit.
- **Cause:** `picked_parts` reads panel devices and loose items, not the build
  (`checks.py:724`). So an obsolete or draft SFP, or one off the approved vendor list, never warns.
- **Fix:** collect the part ids from the built lines. Lead. No decision.

### 2.6 Three panel options the shipped library cannot fulfil (medium)

- **See:** `housekeeping.heater: true`, `housekeeping.hygrostat: true` and
  `smoke_detector: supplied` each stop the build: `psa3: the panel asks for a heater but the
  library's housekeeping catalogue has no heater part`.
- **Cause:** `kit_role` (`engine/housekeeping.py:55`) is right to refuse; the shipped
  `catalogues.housekeeping` names no `heater`, `hygrostat`, `smoke_detector` or `door_switch`, and
  the library has no such parts. The panel editor lists all three as choices
  (`app/ui/screens-panel-editor.js:32,36`); what it shows after one is chosen was not looked at.
- **Fix:** the parts and roles (4.2), and the editor says "the library has no heater" on the
  choice instead of offering it. `library-parts`, `panel-detailing`.

### 2.7 A 13 A or 16 A socket cannot be built (medium)

- **See:** `aux_socket_a: 13` with `housekeeping.socket: SOCKET-730076.MK-ELECTRIC-HONEYWELL-LOW`
  stops with `no catalogue MCB above 16 A (largest 16 A)`. All six socket alternatives in the
  library are 13 A BS 1363 sockets, so none can be used; only the 10 A Legrand original builds.
- **Cause:** the socket branch is the rating at or above the socket's, CINC the rating above that
  (`engine/ac_dist.py:92`), and every shipped MCB set stops at 16 A.
- **Fix:** ratings above 16 A in the MCB sets (Q111). `device-research`, `library-parts`.

### 2.8 The cable manager and serial cable rows take the first library part of their category (low, by reading)

`_commodity` picks `next(d for d in library.devices if d.category is category)`
(`engine/network.py:170`). No input chooses the part, so the row follows the library's file order:
a CSV import or a local edit that reorders devices changes the BOM without a diff anyone asked
for, and an RTAC of another make still gets the SEL-C607 cable. A catalogue role
(`catalogues.cable_manager`, `serial_cable`) or a choice on the row would settle it.
`parts-network`, with a line in ADR 0017.

## 3. Performance, unused optimisations and redundancies

### 3.1 The engine is fast; nothing to do there

Measured through `bomgen.app.api.Api` with the shipped library: first project load 0.42 s, then
`parts_page` 0.07 s, `substation_layout`, `device_preview`, `panel_page`, `run_checks`,
`preview_substation`, `loose_material` and `spares` 0.02 to 0.03 s each. `build` takes 0.01 s. A
new substation with 400 IEDs (22 L1 switches a side, four panels) is created, sized and laid out
in 0.57 s. `Library.get` is a linear scan, and at 388 parts it does not show.

### 3.2 libyaml is installed and not used (8 times faster parsing)

PyYAML 6.0.3 here reports `yaml.__with_libyaml__ == True`. Parsing the shipped library and the
six device-db files takes **0.71 s with `SafeLoader` and 0.084 s with `CSafeLoader`**, with equal
results. Every read uses the pure-Python loader: `_InputLoader(yaml.SafeLoader)`
(`io/yaml_source.py:38`) and `yaml.safe_load` in `library_store/device_db.py:229`, `records.py:88`,
`diff.py:22`, `health.py:87`. The C loader keeps node marks, so the line numbers `yaml_source`
needs survive; fall back to `SafeLoader` where libyaml is missing, and check the frozen app
carries `yaml._yaml`. Lead.

### 3.3 The Library screen parses the device database on every call

`library_overview`, `library_device` and `library_alternatives` take 0.43 to 0.45 s each, against
0.04 to 0.06 s for `library_health` and `library_catalogues`. The profile puts nearly all of it in
`load_device_records` → `yaml.safe_load` of the six `device-db/*.yaml` files, read again on every
call (`app/api.py:412`, `app/library_edit.py:166`). `library.yaml` goes through the 64-entry
parse cache (`io/yaml_source.py:121`); the device records do not. An installed version never
changes, so a cache keyed by store, name and version is safe. The first call after installing
took 10.4 s once and 0.8 s on the next run; I could not repeat the 10 s, so treat it as a cold
disk, not a finding. `library-parts`.

`library_overview` also sends 1.1 MB of JSON per open: all 43 fields of all 388 parts, of which
the list shows about ten.

### 3.4 Unused code is small

A scan of every name defined in `src/bomgen` against its uses in the package and the UI found:

- three endpoints no screen calls: `open_substation` (`app/api.py:1183`),
  `set_generated_document` (`:1950`), `panel_options` (`:1957`);
- three helpers only tests call: `CheckReport.with_items` (`models/report.py:46`),
  `file_fingerprint` (`io/fields.py:402`), `write_panel` (`io/panel_edit.py:73`).

Remove them or note why they stay. The rest of the 24 hits were CLI commands and entry points.

### 3.5 Redundancies

- **The psa-devices version is typed in four places**: `examples/project.yaml:15`,
  `.github/workflows/release.yml:194`, `README.md:254-273` and a test comment. Every library
  milestone renumbers them by hand (NEXT.md §3 item 3 is such a renumbering). The package notes
  are one growing line in the workflow (`release.yml:195`, 22 versions so far). A
  `data/library/VERSION` and `data/library/NOTES.md` read by `build.py`, the tests and the pack
  step would make it one edit.
- **21 physical parts sit under 44 part ids** (same make and ordering code), e.g. the Moxa
  PT-7528-20MSC is `RST2228-L2.MOXA-LOW`, `RST2228-L1-24MM.MOXA-MID` and `SEL-2730M-EXT.MOXA-MID`.
  Draft #430 (M93) retires some; the cause is the "alternative of" structure (4.3).
- **21 agent worktrees** are left under `.claude/worktrees/` (`git worktree list`), 20 of them from
  earlier sessions. By their branch names three belong to the open drafts #427, #430 and #434.
  Squash merges leave every branch looking unmerged, so check each against its PR before
  `git worktree remove`. Not removed: they are Ali's to clear.

## 4. The library

### 4.1 What ships (psa-devices 1.22.0)

| | |
| --- | --- |
| Parts | 388: 96 originals and 292 alternatives (two makes, low, mid and high tier) |
| Categories used | 27 of the model's 30; `kvm`, `console` and `door_switch` have no part |
| Makes | 50; five cable parts have none |
| Powered parts | 120: 67 at 125 V DC, 43 at 230 V AC, 9 at 24 V DC, 1 at 48 V DC |
| Sized figures | `unit_power_w`: 76 datasheet, 21 contractor, 23 assumed; 21 of 120 give inrush |
| Operating temperature | 51 parts; 313 of the 354 with a mounting have none |
| Lifecycle | all 388 `released`; no `successor` in use |
| Catalogue sets | 6 MCB (all 1, 2, 6, 10, 16 A), 4 aux contact, 3 terminal block, 3 busbar, 3 housekeeping |

### 4.2 Selection: what an engineer reaches for and does not find

Proved against an engine feature:

| Gap | Effect today |
| --- | --- |
| No cable part has `media` and `length_m` | `suggest_cables` on the example: "No library cable for MM 2 m: 16 cords are free text", MM 5 m: 24, SM: 4 |
| No heater, hygrostat, smoke detector or door switch | three panel options stop the build (2.6) |
| No SEL SFP; SFPs cover 100M MM, 1G MM and 1G SM only | a SEL switch gets RUGGEDCOM SFPs (2.4); a port plan that uses the 10G cages of the 13 hosts that have them, or a 100M SM link, stops the build with "no SFP in the library" |
| No MCB above 16 A | 13 A and 16 A sockets (2.7); a main above 16 A |
| No `kvm` or `console` part | the waist-height rule of the layout has nothing to place |
| 2 SFPs, a RedBox and a media converter alternative have no `ports` | offered as alternatives, never sized (`SFP-100M-FX-MM.CISCO-HIGH`, `.MOXA-HIGH`, `RBX-…HIRSCHMANN-LOW`, `MC-…COMNET-LOW`) |
| 21 of 28 patch panels have no `cores`; all 8 GPS clocks have no ports | pigtail counts and link checks cannot use them |

Device classes a PSA or SAS cabinet commonly carries that the library has none of: serial device
servers and port servers, a second gateway or RTU family as a first-class part, time distribution
(IRIG-B and PTP beyond the clock itself), rack servers, rack-mount monitors, printers (the
example's own power footnote is about one), copper patch panels and RJ45 cords, station routers,
and the DC/DC converters or inverters the 24 V and 230 V parts of 2.3 need.

### 4.3 Organisation

1. **Everything is an alternative of an example part.** The device database requires "exactly two
   brands, low, mid and high" per record (`tests/unit/test_device_db.py:132`), so a new device
   costs seven researched parts, 83 of 378 tiers are `verified: false`, and one Moxa switch is
   listed three times as the alternative of three originals. A part should be a first-class record
   and "can replace" a relation between parts of the same function, not the shape of the file.
2. **A tier means different things.** The README says low is the cheapest equivalent, mid the
   like-for-like, high the premium. In the data, the high tier of the 1000BASE-LX SFP is a 70 km
   ZX part (which needs attenuators on a short link), the socket tiers are switch styles, and the
   firewall's low tier is a 24 V device. *Use this instead* offers them as equals.
3. **Function tags repeat the category.** `build.py:214-223` writes the category, a switch's
   level and its largest port group as "N-port": 42 distinct tags over 388 parts, none naming a
   speed, a medium, a supply, a temperature class or a protocol. The RST2228-L2 has 24 ports and
   reads "20-port"; 25 SFPs read "1-port".
4. **Two systems say how sure a figure is**: the device database's `verified` and the model's
   `sources` (ADR 0037). The list shows the first, Checks use the second.
5. **Compatibility is implied by the make string.** The SFP pick compares `make` text; five
   RUGGEDCOM originals say "Ruggedcom" and the contractor's RST2228 says "Siemens" (Q99), which
   works only because RUGGEDCOM SFPs are first in the file. Makes also carry notes that print in
   column E: "GETT (formerly InduKey)", "MK Electric (Honeywell)", "Corel WordPerfect Office".
6. **A converter need is lost on the way.** `supply_ok: false` in a device-db tier does not reach
   the library part (2.3).

### 4.4 Recommendations for the library

In order of value for the effort:

1. **Close the gaps that break features** (4.2, first table): the library expansion plan, M102
   and M103.
2. **Tags from what a part already states** (ports by speed and medium, supply voltage, dual
   supply, temperature class), so search and the picker find "1G SFP 125 V DC -40" today: M101.
3. **Let a device-db record stand alone** (Q112), so new device classes cost one part each, then
   add the classes of 4.2: M104 and M105.
4. **Checks that guard the data**: every SFP, switch, firewall, RedBox and media converter has
   ports; no two released parts share a make and ordering code; every powered part states an input
   range or a voltage. In `tests/unit/test_shipped_library.py`, with M103.
5. **A compatibility field** instead of the make comparison: `fits: [<part family>]` on an SFP,
   and the same idea for a module and its chassis. Needs an ADR; propose after M103.
6. **One meaning for a tier**, or drop it for explicit figures (reach, temperature class, ports).
   Needs Ali; propose with 5.
7. **One version and one notes file** for psa-devices (3.5).

### 4.5 Presentation in the app

The workflow review's findings 13 to 20 cover it. I checked these in the code: search matches id,
make, model and tags only, not the ordering code or description
(`app/ui/screens-library.js:183`); the device editor has no field for `input_v_min`,
`input_v_max`, `inrush_ms`, `tag_pattern`, `media`, `length_m` or `note`
(`app/ui/screens-libedit.js:78-103`), so the figures the voltage check and the cable suggestions
read can only be typed in a CSV; a part added in the app starts `released`
(`app/library_edit.py:356-382`), so the Review queue never sees it.

## 5. Proposed work

Milestone numbers are given only to the library tasks Ali asked for (plan.md "M101–M105"). The
rest get theirs when Ali picks them.

| # | Work | Owner | Needs Ali |
| --- | --- | --- | --- |
| 1 | 2.1 refuse an MCB rating the set lacks | lead, `panel-detailing` | no |
| 2 | 2.3 supply check without a design basis | lead | workflow review Q2, (a) recommended |
| 3 | 2.5 checks read the built BOM | lead | no |
| 4 | 2.4 warning for an SFP of another make | lead | no |
| 5 | 2.2 DC main against its branches | `panel-detailing` | Q110 |
| 6 | 3.2 and 3.3 libyaml and the device-db cache | lead, `library-parts` | no |
| 7 | M101 function tags from the part's own fields | `library-parts` | no |
| 8 | M102, M103 parts that complete features | `device-research`, `library-parts` | Q111, Q112 |
| 9 | M104, M105 new device classes | `device-research`, `library-parts` | Q113 |
| 10 | 2.6 the editor names a missing housekeeping role; 2.8 commodity roles | `panel-detailing`, `parts-network` | no |
| 11 | 3.4, 3.5 unused endpoints, one library version file | lead | no |
| 12 | The workflow review's milestones (design basis at setup, spares policy inputs, library search and filters, device editor fields) | as its table says | its questions 1 to 8 |

## 6. Questions for Ali

Recommendation first; it is the default until answered.

- **Q110 — The DC main and its largest branch (2.2).** (a) Warn in `dc_main` when the main is not
  above its largest branch; ratings unchanged. (b) Raise the main above the largest branch, as
  CINC is; ADR 0019 amendment, `psa3` and `ws` go to 10 A with the shipped library. (c) Leave it.
- **Q111 — MCB ratings to add (2.7).** (a) Only above 16 A (20, 25, 32 A, and 40 and 63 A where
  the family has them): nothing sized today changes. (b) The full series, 3, 4 and 13 A too: the
  6 A branches set by inrush would drop to 3 A, so the shipped-library expectations move.
  (c) None.
- **Q112 — Alternatives for a new device-db record (4.3).** (a) A new record may have none, one
  or two other brands, and a tier only where a distinct part exists; the two-brand rule stays for
  the example's parts. (b) Keep "two brands, three tiers" for every record. (c) No alternatives at
  all for new records.
- **Q113 — Makes for the new device classes (M104).** (a) The makes the library already has,
  another make only where none of them builds the device; Ali strikes or adds makes before the
  research starts. (b) Ali gives the approved vendor list first. (c) The researcher's choice.

## 7. Not checked

- Nothing was seen on screen: every app result is from calling `Api` in Python.
- The gate: `pytest -x` on `92a0115` exited 0 with seven skips; I ran it with `-qq`, so the passed
  count was not printed. `ruff` and `mypy` were not run (no code changed).
- The sheet writers, the PDF export, the revision compare, `.bomproj` and `.bomlib` packaging
  and the installer were not audited beyond the gate.
- The layout and sizing rules were exercised on six new substations, not read line by line.
- Of the workflow review's 20 findings I confirmed 1, 2, 3, 5, 11, 13, 14, 16 and 18 in the code
  or the data; the others are the reviewer's.
- Dead-code scan by a script of my own (installing `vulture` was not allowed); it sees names, not
  call graphs.
