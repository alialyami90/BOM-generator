# v0.7 polish: the fix list for N11, N17 and L1

## Status, 2026-11-29

The rows below were handed to their owners and are merged on `main`, except those under "Left". The rows themselves are unchanged and
still read as the audit of `4cb0fee`.

- **Merged, by owner.** The agents' rows: `parts-network` (M130, #485), `panel-detailing` (M131, #486; M142, #503), `panel-layout`
  (M132, #488; M139, #500), `issue-outputs` (M133, #498; M143, #507; M148, #512), `setup-design-basis` (M141, #505), `library-parts`
  (M149, #511). The lead's rows: the problems' labels and places (M133's API), the shell (M137, #496), Loose material (M144, #501), M145 (#508: the fix button's
  name, the import checklist's words, no Help stub, shared spacing classes, the dotted line of a derived value), one name for a row
  (M146, #509) and the readiness call for the lists (M150, #513).
- **Left.** L1.13 (the toast lane), L1.8 (selection against focus on the racks), L1.15 to L1.17 (the mark and two icons), N17.12 (one row
  menu helper), N11.11 and N11.12 (the loader's messages in `io/references.py` and `io/errors.py`), and the engine's own check
  messages, which wait for Ali because the golden check report pins their words.
- **Found open on `main` by counting, not on the lead's list:** L1.25 (Project and Settings). `screens-projects.js` and
  `screens-substation.js` still hold about 60 static `style` attributes between them; the test that counts them covers the other screens.
- **Words now written in the design** from rows that merged: the blocked build's buttons (L1.11, `states.md` 5.5), Build's two groups of
  switches (N17.8), an engine stop (N11.14, `states.md` 7.1), a label that carries its subject (M142, `states.md` 7.2), one name for a row
  (`components.md` "Names of rows"), the shell (L1.14, L1.19, `components.md` "Top bar" and "Navigation rail").

The impeccable audit of the built screens against `docs/ui`, for three items of
[`docs/superpowers/plans/2026-11-28-gap-closure.md`](../superpowers/plans/2026-11-28-gap-closure.md):
**N11** (internal names off the screens, the Checks table in G8's words), **N17** (layout and wording)
and **L1** (the polish list). It follows the pattern of [`polish-v02.md`](polish-v02.md). The owner of each
screen builds from it; nothing here changes app code.

- **What was checked:** `origin/main` at `4cb0fee`, read in the code (`src/bomgen/app/ui/*.js`,
  `styles.css`, `icons.js`) and in the messages the Python modules write (`checks.py`, `engine/layout.py`,
  `engine/overrides.py`, `io/references.py`, `io/errors.py`, `app/output.py`, `app/api.py`). The words a
  screen shows were also read from the real engine: the example project and the shipped library run through
  `Api.run_checks`, `parts_page`, `preview_substation`, `substation_layout`, `build_target` and `spares`.
  A quote is the exact text of the source or of the engine's output on the example; where a sentence is built from a value, a sample value stands in, and `<name>` marks a template slot.
- **Not on this page:** what main already has (G17 the screen names and the Panel layout box, G3 and G4
  toasts and dialogs, G10 the red build banner, G6 vendor lists, G18 spares fields, G20 housekeeping reasons)
  and what is open as its own item (G2 failure block, G5 focus across a redraw, G7 small window, G9 readiness
  and the rail's and status bar's words, G11 the draft and issue lines, G13 the skipped check). Where one of
  those fixes half of a finding the row says so.
- **Owner:** the agent that owns the file (`CLAUDE.md` "Agents", `.claude/agents/`). `styles.css`, `ui.js`,
  `icons.js`, `app/api.py`, `checks.py`, `models/report.py`, `engine/overrides.py`, `io/` and the
  loose-material screen belong to the lead. An agent adds to a shared file and does not rewrite another
  area's lines, so a change to an existing line there is the lead's. **Size:** S is one site or one
  sentence; M is several sites, or a field the API must add; L is a sweep of a module or a new component.
- **Lines** are those of `4cb0fee`; they move when the open PRs merge, so search for the quoted text.

## Counts

| | N11 | N17 | L1 | Total |
| --- | --- | --- | --- | --- |
| Findings | 62 | 13 | 29 | 104 |
| of which S / M / L | 41 / 16 / 5 | 11 / 2 / 0 | 17 / 8 / 4 | 69 / 26 / 9 |

N11 is 16 sentences written in Python (section A), 31 screen rows (B) and 15 rows of the Checks table and the other words of G8 (C).

By owner (the first owner of a row; a row that names a second owner "with X" is counted once, under the first):

| Owner | N11 | N17 | L1 | Total |
| --- | --- | --- | --- | --- |
| lead | 17 | 4 | 10 | 31 |
| issue-outputs | 18 | 2 | 4 | 24 |
| setup-design-basis | 10 | 4 | 5 | 19 |
| panel-detailing | 5 | 1 | 2 | 8 |
| panel-layout | 6 | 1 | 5 | 12 |
| parts-network | 4 | 1 | 2 | 7 |
| library-parts | 2 | 0 | 1 | 3 |
| **Total** | 62 | 13 | 29 | 104 |

## The ten to fix first

1. **N11 · The Checks table in G8's words (rows C1 to C15).** G13, G14, G15 and G16 each write a new check;
   the plan says nothing is reworded twice, so the table's words come first.
2. **N11 · A field label, a place and a panel name on every problem and check (N11.9, N11.10, N11.13).** One
   API change that rows C1 and N11.22 and every "Where" cell wait for. Without it a screen can only print keys.
3. **N11 · The layout engine's sentences (N11.15).** "loose_material.items[0].fed_from names panel 'psa3',
   which the layout does not write; name one of psa1, psa2, ws" shows on the Panels board, on Panel layout
   and on Checks for the example project itself.
4. **N11 · The `dc_main` and branch MCB sentences (N11.1, N11.2).** On the example project today: two
   warnings that print `main_mcb_override_a … (plan Q3)` and 50 branch lines that print `L2_ESW_A01 PS1`.
5. **N11 · An unexpected failure prints `KeyError: 'psa9'` (N11.16).** 36 toast sites show `err.message`.
   G2's failure block covers six pages (half); the sentence in `api.py` and the toasts are this row.
6. **N17 · A Project tab with unsaved changes (N17.7).** A draft on Overview survives a tab change with no
   save bar and no mark: the one finding here that can lose work quietly.
7. **N17 · How Build's switches save (N17.8).** Three switches write `substation.yaml` at once, with no sign,
   beside two that do not save at all.
8. **L1 · Toasts over content (L1.13).** G3 made an error toast stay until it is dismissed, so one now covers
   the Result card or a row's buttons until it is closed.
9. **L1 · Text under 12 px (L1.1).** 14 declarations in `styles.css`, 10 px at the lowest; one rule, one pass.
10. **L1 · The board: drag feedback in words and selection against focus (L1.6 to L1.9).** One CSS and `paint()`
    change on the main screen: usable without colour, and a ring that means one thing.

## N11. The internal names, and the Checks table in G8's words

The rule is `states.md` section 1 rule 4 and section 7: a screen shows the panel by its name, a device by
make and model with its BOM tag, a field by its label; never a YAML key, a panel id, a list path, a file name
or `file:line`. The CLI keeps them.

**How the sites were found.** Every template expression in the UI scripts that prints `.id`, `.key`, `.path`,
`.file`, `.subject`, `.location`, `part_id` or `panel_id` (141 expressions) was read, and so was every
message string in the Python modules. Only the places where the raw name is the *only* name are findings;
the rest are in "Kept on purpose" at the end of this section.

### A. Sentences the Python modules write (the fix is in the module, not in the screen)

| # | Screen | Module and line | On screen today | Should say | Owner | Size |
| --- | --- | --- | --- | --- | --- | --- |
| N11.1 | Checks | `checks.py:285` | "Q1/Q2 16 A for ΣQ 7.05 A; main_mcb_override_a, the rule gives 10 A (plan Q3)" | "The main MCB is set to 16 A, but the rule gives 10 A for ΣQ 7.05 A. Remove the override or give a reason." No key, no plan number | lead | S |
| N11.2 | Checks | `checks.py:326-333`; `engine/dc_dist.py:180` gives `load` | "2 A for L2_ESW_A01 PS1: running 0.80 A, floor 2 A; set by floor"; with an older library "…; the library's min_branch_mcb_a 4 A is no longer used (plan Q35)" | "2 A for power supply 1 of SEL SEL-2488 (PSA1-L2-ESW-A01): it runs at 0.80 A and the smallest branch MCB is 2 A." and "The library's minimum branch MCB (4 A) is no longer used." `BranchMcb` has `unit_tag`; it needs make and model | lead (with panel-detailing for `dc_dist.py`) | M |
| N11.3 | Checks | `checks.py:210-211` | "2 device units share this tag (psa1, psa2): each needs its own" | "2 device units share this tag (PSA Cabinet - 001, PSA Cabinet - 002): give each its own." | lead | S |
| N11.4 | Checks | `checks.py:251-253` | subject "SEL-2488" (a part id); "SEL-2488 prints with no device tag, so it gets no nameplate and its MCB is named by its model: give the library part a tag_type and purdue_level" | subject "SEL SEL-2488"; "…its MCB is named by its model. Set its Tag type and Purdue level in the Library." (the editor's labels) | lead | S |
| N11.5 | Checks | `checks.py:373-375`, `:402-405` | "Schneider Acti9 2P: the catalogue gives no dc_rating_v, so the DC MCBs cannot be checked against the 140 V float"; a device row's subject is its part id | "…the catalogue gives no DC voltage rating…"; the subject is make and model | lead | S |
| N11.6 | Checks | `checks.py:506`, `:534-537`, `:554`, `:612-614` | the subject "hwio" (the Parts row's id) for part number, part source, L2 link and SFP choice; "no L2 link (l2_ports is 0), so the L2 switch gets no SFP for it"; "FGR-60F.MOXA-LOW: Assumed power and Assumed inrush are assumed (…)" | the subject is the row's label with its part as make and model ("I/O chassis, SEL SEL-2440"); "The link to the L2 switch has no ports, so the L2 switch gets no SFP for it. Set the ports on Parts."; the part by make and model | lead | M |
| N11.7 | Checks | `checks.py:757-781` | "FGR-60F.MOXA-LOW is rated 9.6-60 V DC, outside the 125 V design basis"; "SEL-2488 is a GPS clock, but the design basis has no time sync"; "FGR-60F.MOXA-LOW at L2, outside the Purdue scope L1" | the part by make and model ("Moxa FGR-60F") in each | lead | S |
| N11.8 | Checks | `checks.py:647` | subject "gis01-bom": "document number is still TBD; type it in the register before issuing" | subject the document's title, else its number, else its key; "…type it on Project, Documents before issuing." | lead | S |
| N11.9 | Checks | `engine/overrides.py:125-322`; `models/report.py:18` | the Item cell prints `subject`: "main_mcb", "terminals.XDIN", "terminals.XDIN.block", "ventilation", "parts.hwio.unit_power_w", "parts.hwio.sfp.1G MM.spare", "layout.gps", "network.l1_per_side", "housekeeping.branch_ratings.<load>" | `subject` is the key an acceptance and a reason are stored under, so it stays. Add `CheckItem.label` ("Main MCB rating", "Terminal strip XDIN", "Ventilation", "Unit power, I/O chassis"…); the screens print `label`, and `CHECKS[check]` when it is empty | lead | M |
| N11.10 | Checks, Panel editor | `models/report.py:18`; `app/output.py:109` (`checks_page`) | `panel_id` in its own column: "psa1", "ws" | add `panel_name` ("PSA Cabinet - 001") to every item and problem; screens print the name and use the id only to navigate | lead | M |
| N11.11 | every page that lists a problem | `io/references.py`, about 35 messages from `:56` to `:538` (the two at `:205-270`, `rating_issues` and `role_issues`, are the model) | "fed_from 'psa9' is not a panel id in this substation" (`:381`); "host_panel 'psa9' is not a panel id in this substation" (`:369`); "duplicate part_id 'SEL-2488' (first at devices[0])" (`:84`); "unknown busbar 'X' (not in catalogues.busbars)" (`:60`); "no mcb brand 'abb' in psa-devices (it has: …)" (`:137`); "no device in this panel has part_id or tag 'X'" (`:292`); "no vendor list 'x' in the project (it has: …)" (`:398`); "duplicate equipment id 'hwio' (first at equipment[3])" (`:488`); "'x' is not redundant, so it has no pair" (`:502`) | the §7 pattern of the two new ones: "Loose material, item 1 (Cable manager): Fed from is "psa9", and no panel has that name. Pick a panel from the list." Panel by name, field by label, the value as typed, one imperative. `Issue.location` stays for the CLI | lead | L |
| N11.12 | every page that lists a problem | `io/errors.py:61-70` | "unknown key (check spelling)", "required key is missing", and the model's own text unchanged, for example "Input should be a valid integer, unable to parse string as an integer" or "String should match pattern '^[A-Za-z0-9][A-Za-z0-9._+-]*$'" | map by `item["type"]`: "Enter a whole number, for example 2."; "Use letters, digits, dots and dashes."; "This setting is not known. Check the spelling."; "A value is needed here." (polish-v02 item 2 did it for the library's lists only) | lead | M |
| N11.13 | Checks, Settings, Project, Parts, Panels | `app/api.py` with `io/fields.py` (shared files) | every problem arrives as `{file, location, line, message}` and each screen builds its own "where" from it (rows C1, N11.22) | add `label` (the field's label from `editing.md`'s inventory, "Fed from") and `where` ("Loose material, item 1 (Cable manager)") to each problem; `whereToFix` keeps navigating by `location`. States.md §7: the screen never looks a name up from a key | lead | L |
| N11.14 | Checks | `app/output.py:81`, `:102-103`, `:116`, `:123` | "No parts yet: pick this substation's parts on Parts." (Where: `substation.yaml`, `equipment`); "no SFP in the library for 1G SM, so the L2 switch cannot take hwio's link: pick another speed or media, or add a 1G SM SFP."; "3 errors in the input files must be fixed before the engine checks run."; "The engine stopped: " plus the exception | name the row: "…cannot take the link of I/O chassis (SEL SEL-2440)…"; "3 errors must be fixed before the checks can run."; "The checks stopped inside the app. Nothing was changed." with the failure block's Copy details for the exception | issue-outputs | M |
| N11.15 | Panels, Panel layout, Checks | `engine/layout.py:371-385`, `:447`, `:461-464`, `:605-632`, `:765-778`, `:859-878`, `:1203-1209`, `:1252-1256` | "loose_material.items[0].fed_from names panel 'psa3', which the layout does not write; name one of psa1, psa2, ws"; "layout.removed names gps#1, which the substation no longer has"; "a layout override names gps#1, which the substation has no unit for"; "SEL-2488 needs 3 U; a panel has 32 U"; "… is hand-written but listed in panels, which the layout writes; move it to manual_panels to keep it, or remove it from panels" | "Loose material, item 1 (Cable manager): Fed from is "PSA Cabinet - 003", which the layout does not write. Pick one of PSA Cabinet - 001, PSA Cabinet - 002, WS Console."; "A pin or deletion on the Panels board names SEL SEL-2488, which this substation no longer has."; "SEL SEL-2488 needs 3 U; a panel has 32 U."; "PSA Cabinet - 001 is hand-written and also listed to be laid out. Keep it hand-written, or let the layout write it." No unit keys (`gps#1`), no `layout.`, `manual_panels` or `panels` | panel-layout | L |
| N11.16 | every page | `app/api.py:241` | `error("internal", f"{type(exc).__name__}: {exc}")`, shown by 36 `toast(err.message, 'error')` sites and the `fail()` helpers, for example "KeyError: 'psa9'" | "Something went wrong inside the app while reading the panel. Nothing was changed. Try again, and if it happens again copy the details and send them to the person who supports this app." (states.md §7); the raw text goes to the log. **G2 does half:** its block ends the six pages' dead end and carries Copy details; the sentence and the toast sites are this row | lead | S |

### B. Screens: a key, an id or a file name is the only name

| # | Screen | File and line | On screen today | Should say | Owner | Size |
| --- | --- | --- | --- | --- | --- | --- |
| N11.17 | Library | `screens-libedit.js:87`; `screens-library.js:232` | "…Branch MCBs are sized from the rated power and the inrush current (ADR 0019)."; "(the library's 16 A is deprecated, ADR 0019)" | drop the ADR number; the sentence stands without it | library-parts | S |
| N11.18 | Project › Overview | `screens-projects.js:146` | help "Added to each wiring strip, rounded up (ADR 0033)." | "Added to each wiring strip, rounded up." | setup-design-basis | S |
| N11.19 | Settings › Design constants | `screens-substation.js:245-246` | under each label a mono key: "Minimum main MCB" over `min_main_mcb_a`, "Battery float voltage" over `dc_float_v` (13 rows); the label falls back to the key | drop the mono line (the Unit column says the rest); an unknown constant reads "Unknown constant" | setup-design-basis | S |
| N11.20 | Settings › Documents, Output | `screens-substation.js:229` | the register selects list the keys: "gis01-bom", "gis01-power", "gis01-heat" | "VD-EL0009-861GISPSA-001 · BOM sheets" (number, then title; the key only when both are empty); the value written stays the key | setup-design-basis | S |
| N11.21 | Settings › Output | `screens-substation.js:240` | "No file name. The main document gis01-bom is not in the register." | "No file name. The main document "BOM sheets" is not in the register. Pick another." | setup-design-basis | S |
| N11.22 | Settings, Project | `screens-substation.js:24`, `:25`; `screens-projects.js:138` | "Reading substation.yaml…"; each problem line prints "gis01/substation.yaml:12" and "design_basis.time_sync" in mono before the message | "Reading the substation…"; the line is the field's label, the message, "Go to the field" (N11.13). One helper for both pages; `App.sub.problems` is the shared one | setup-design-basis | M |
| N11.23 | Project › Substations | `screens-projects.js:223` | under each name, mono "gis01/substation.yaml" | "3 panels · changed 12 Nov", or "Created from GIS Substation 01" for a copy; the folder is no name | setup-design-basis | S |
| N11.24 | Project › Documents | `screens-projects.js:242`, `:247`, `:251`, `:321` | the Name cell's placeholder is the register key "gis01-bom"; the labels read "Name, gis01-bom"; "Remove gis01-bom"; the toast "Removed gis01-bom" | placeholder "e.g. BOM sheets" (N17.1); labels and toast use the title, else the number | setup-design-basis | S |
| N11.25 | Project › Vendor lists | `screens-projects.js:269` | the name then its mono key: "Client AVL rev 3 client-avl" | the name alone; the key stays in the dialog where it is typed | setup-design-basis | S |
| N11.26 | Home, Project | `screens-projects.js:521-524`, `:544` | "Project jfgp2-pkg3"; "This PC already has the project jfgp2-pkg3. Keep both imports this one as jfgp2-pkg3-2."; the toast "Imported jfgp2-pkg3" | the project's name ("JAFURAH JFGP2 PKG.3…") everywhere; "Keep both" says "…as a second copy"; the preview needs `name` (`app/projects.py`) | setup-design-basis | M |
| N11.27 | Project › Backup and share | `screens-projects.js:505` | the export list: "project.yaml and the document register" | "The project's settings and the document register" | setup-design-basis | S |
| N11.28 | Checks | `screens-verify.js:103`, `:117` | the accept dialog "Main MCB covers the feed current · psa1: …"; the reason dialog "psa1 · main_mcb: 16 A instead of the automatic 10 A" | "PSA Cabinet - 001 · Main MCB rating: 16 A instead of the automatic 10 A" (`panel_name`, `label`) | issue-outputs | S |
| N11.29 | Checks | `screens-verify.js:20` | the check's name "Overrides (ADR 0040)" | "Overrides" | issue-outputs | S |
| N11.30 | Spares | `screens-spares.js:56` | the "Left out" list prints each excluded key in mono | the part as make and model, or its description; `spares` (`app/spares.py`) gives the line's description | issue-outputs | M |
| N11.31 | Spares | `screens-spares.js:77` | the Add item select: "FGR-60F.MOXA-LOW: Industrial firewall, 4 ports" | "Moxa FGR-60F: Industrial firewall, 4 ports" | issue-outputs | S |
| N11.32 | Parts | `screens-parts.js:292` | each row's title with its row id in mono: "Time server clock gps", "I/O chassis hwio" | the label alone; two rows with one label get a number ("Switch 2") | parts-network | S |
| N11.33 | Parts | `screens-parts.js:81` | the toast "Changed to FGR-60F.MOXA-LOW. Its overrides and SFP choices were cleared, so the BOM prints the library's code." | "Changed to Moxa FGR-60F. …" with `nameOf(option)` | parts-network | S |
| N11.34 | Parts | `screens-parts.js:252-258`, `:681`, `:686` | "Comes with SEL-2488: SEL-C662 × 1."; "Accessory SEL-C662"; the add select lists ids; the toasts "Added SEL-C662 to loose material" and "Removed SEL-C662"; aria-label "Remove SEL-C662" | make and model in each (`accessories` in `app/parts.py` gives them); the id stays the value | parts-network | M |
| N11.35 | Parts | `screens-parts.js:566-567`, `:580`, `:674` | the dialog "Propose FGR-60F.MOXA-LOW's value for the library" and "Every project on the library uses FGR-60F.MOXA-LOW…"; the toast "Proposed for FGR-60F.MOXA-LOW, pending in the library"; after Add a device "Added fgr-60f-moxa-low" (the row id made from the part id) | make and model in each; "Added Moxa FGR-60F" | parts-network | S |
| N11.36 | Panels | `screens-panels.js:50` | the Result card: "L1 model: RST2228-L1-24MM. L2 model: RST2228-L2." | "L1 switch: Siemens RUGGEDCOM RST2228 (24 MM ports). L2 switch: …" (look the options up as `nameOf` does) | panel-layout | S |
| N11.37 | Panels | `screens-panels.js:70`, `:74` | each layout issue prints `<mono>loose_material.items[0].fed_from</mono>` before its message; the banner "The board shows what bomgen layout would write; Build uses your panel files." | no subject (the message of N11.15 names its item); "…shows what the automatic layout would write…" | panel-layout | S |
| N11.38 | Panels | `screens-panels.js:116` | the Add hand-written panel select: "SEL-2488 · SEL SEL-2488"; help "Its id and tag prefix are made from it; you can change the prefix later." | "SEL SEL-2488"; "Its tag prefix is made from it; you can change it later." | panel-layout | S |
| N11.39 | Panels, Panel layout | `screens-panels.js:147`, `:169`; `screens-device-preview.js:86`, `:120` | the selection bar and each block show the part id beside the label; Panel layout's Part column prints the id alone ("RST2228-L2") with no make or model | make and model on the second line of a block taller than 2 U; Part column "Siemens RUGGEDCOM RST2228" with the id as the muted sub-line (the units need `make` and `model` from `app/network.py` and `app/device_preview.py`) | panel-layout | M |
| N11.40 | Panel layout | `screens-device-preview.js:152` | "This shows what bomgen layout would place; Build uses your panel files." | "…what the automatic layout would place…" | panel-layout | S |
| N11.41 | Panel editor | `screens-panel-editor.js:169` | the reason dialog "PSA Cabinet - 001 · main_mcb" | the label of N11.9 ("PSA Cabinet - 001 · Main MCB rating") | panel-detailing | S |
| N11.42 | Panel editor | `screens-panel-editor.js:218-221`, `:230`, `:232` | while it loads the title is the id: "psa1"; "Mirror of psa1. … Change them on psa1." and "Open psa1"; "Unsaved changes on psa1" | "Reading the panel…" with no title yet; the panel's name in all three (the page gives `mirror_name`; the open draft keeps its name) | panel-detailing | S |
| N11.43 | Panel editor | `screens-panel-editor.js:289`, `:315-318`, `:335`, `:339`, `:374`, `:387`, `:393` | devices tables and port sections lead with the part id ("SEL-2488" over "SEL SEL-2488"); aria-labels "Move SEL-2488 up", "Quantity of SEL-2488"; toasts "Removed SEL-2488", "Moved SEL-2488 up" | the label (make and model) leads, the id is the sub-line; labels and toasts say the label | panel-detailing | M |
| N11.44 | Panel editor (mirror panels) | `screens-panel-editor.js:375-378` | a read-only tab prints a definition list of keys and JSON: "h_mm 2200", "base_frame {"h_mm":100,…}", "main_mcb_override_a 16", "housekeeping {"fans":2,…}"; the document tab prints the register key | the labels the editable tabs use ("Height 2200 mm", "Main MCB rating 16 A"), each field rendered read-only, not `JSON.stringify` | panel-detailing | M |
| N11.45 | Panel editor | `screens-panel-editor.js:354`, `:361`, `:570` | "This deletes panels/ws.yaml and its sheet in the workbook."; the in-use list prints `i.location` in mono; the Register document select lists keys ("gis01-bom") | "This deletes WS Console and its sheet in the workbook. You can undo it."; the N11.15 sentences without a location; number and title as in N11.20 | panel-detailing | S |
| N11.46 | Loose material | `screens-loose.js:85`, `:100`, `:143`, `:196`, `:222`, `:244` | each library row leads with the part id in mono ("SEL-C662") over make and model; the picker rows, the toasts "Removed SEL-C662" and "Added SEL-C662. Save to write it." and Suggest cables' Cord cell do the same | make and model first, the id muted under it | lead | M |
| N11.47 | Loose material | `screens-loose.js:87` | a row fed from a panel the layout lacks lists the raw value ("psa9") as an option | "psa9 (no such panel)" as the option, flagged on the row; the sentence of N11.15 explains | lead | S |

### C. The Checks table in G8's words (`states.md` sections 3 and 5.1)

Not here: the rail's and Build's tails and the status bar's counts (G9), the Skipped group (G13), "Build a draft"
and "Draft written" (G11). G10's red banner is on main.

| # | Where | Today | G8's word | Owner | Size |
| --- | --- | --- | --- | --- | --- |
| C1 | problem table, `screens-verify.js:75-80` | head "Level"; cells "Error" and "Warning"; "Where" is `file:line` and a mono key ("gis01/substation.yaml:12", "design_basis.time_sync"); "What is wrong" | State (112 px) with the badge and, for an Error, the sub-line "Blocks the build"; Item with the label in medium weight and under it, muted 12 px, where by name; "What it found"; Action. One Item column, no file column | issue-outputs | L |
| C2 | engine table, `:23`, `:89-93` | head "Result"; badges "Pass", "Flag", "Fail"; the Panel cell "psa1" | State; "Passed", "Warning", "Failed" with the sub-line "Do not issue"; an accepted warning keeps "Accepted"; the panel's name goes in the Item column | issue-outputs | S |
| C3 | the two headings, `:73`, `:81` | "Problems" and "Engine checks": two tables, two column sets | one table headed "Checks": the loader's problems and the engine's items together, in the order Error, Failed, Warning, Skipped, Not checked, then by panel, then by item. Passed rows are not listed; a footer says "12 checks passed" and the chip "Passed 12" lists them | issue-outputs | L |
| C4 | filter chips, `:74` | "All 3", "Errors 1", "Warnings 2" on the problems only | "All 9", "Errors 2", "Failed 3", "Warnings 4", "Accepted 2", "Passed 12" over the merged table; a zero count leaves its chip out ("Skipped" arrives with G13) | issue-outputs | M |
| C5 | banner with errors, `:67` | "2 errors must be fixed before you can build. Warnings do not block a build." | "**2 errors block the build.** Fix them below; the checks run again when you save." The second sentence is true only after G9; until then "Fix them below, then run the checks again." | issue-outputs | S |
| C6 | banner with a failed check, `:68` | "An engine check failed. The workbook can still be built; read the failed checks below first." (with Go to Build) | "**3 checks failed. Do not issue.** You can still build a draft." (the count of failed items; Go to Build) | issue-outputs | S |
| C7 | banner with no errors, `:69` | "No errors. You can build the workbook." and " 1 warning and 4 engine flags worth reading first." | "**No errors and no failed checks.**" and, when any, " 5 warnings to read first." The word "Ready" and the primary Go to Build come with G9 and G13: until then this banner must not say "Ready" | issue-outputs | S |
| C8 | the word "engine flag", `:69` | `plural(flagged, 'engine flag')` | "warning": one noun for the loader's and the engine's | issue-outputs | S |
| C9 | engine did not run, `:82` | the reason, then "Then run the checks again." (from `output.py:116`: "2 errors in the input files must be fixed before the engine checks run.") | one row in the state Not checked: "9 checks are not checked until the 2 errors are fixed"; the sentence comes from the engine (N11.14) | issue-outputs | M |
| C10 | action buttons, `:79`, `:93`, `:131` | "Show the line", "Open the panel", "Open the project", "Go to the row", "Go to the field", "Accept…", "Give a reason…" | the labels stay; every accessible name adds where: "Go to the field: Main MCB rating, PSA Cabinet - 001" | issue-outputs | S |
| C11 | Build's check report, `:196` | "12 checks: 9 pass, 3 to read." | "12 checks: 9 passed, 3 to read." | issue-outputs | S |
| C12 | unused acceptances, `:96-99` | head "Check / Panel / Subject / Reason"; the Panel cell "psa1" and the Subject key | the Item column (label and panel name) in place of Panel and Subject | issue-outputs | S |
| C13 | the failure lines of Build's result, `:183` | "Main MCB covers the feed current · main_mcb · psa1: …" | "PSA Cabinet - 001 · Main MCB rating: …" (as N11.28) | issue-outputs | S |
| C14 | import checklists (library and project), `ui.js:83`, `:86` | "Not signed (not used)"; "2 later checks were not run" | "Signature: Skipped. Packages are not signed."; "2 later checks: Not checked" (G8 section 3; the plan gives this row to no item, so it rides with N11) | lead | S |
| C15 | Library health, `screens-library.js:134` | "The library could not be checked." | "The library check could not run." (G8 section 3) | library-parts | S |

### Kept on purpose (named here so nobody removes them)

- File and folder names where the person must find or recognise a file: the workbook's path on Build and in
  its Replace dialog, the Backups table, "Show in folder", Export and Import file names, the PDF dialog, the
  disk-change banner and toast ("substation.yaml changed on disk"), the YAML tab and its file name.
- The Library screens: a part's Part ID is the library's own name for it and the Library edits it
  (`editing.md` "Identity"). Ordering codes are mono by design.
- Settings › General "Substation id" (read-only, with its help line "Names the substation in the register and
  in tags. Not printed."), the project folder under a project's name on Home (two projects can share a
  name), and the `.bomlib`, `.bomproj` and `.checks.json` extensions where a file type is the subject.
- The save bar and the save toasts name the file ("3 unsaved changes · saved to substation.yaml"): that is
  the design in `components.md` "Save bar" and "Toast"; `states.md` rule 4 targets messages. See open
  question 1.

## N17. Layout and wording

| # | Screen | File and line | On screen today | Should be | Owner | Size |
| --- | --- | --- | --- | --- | --- | --- |
| N17.1 | every form: the rule | `styles.css:119` (`.input::placeholder`) | the placeholder is muted at full opacity and upright: the same shape as a value, so a stand-in value reads as an entered one (the rows below) | a placeholder is an instruction or an example, never data (`components.md` "Text input", done in this PR). An example starts "e.g."; a stand-in starts with a word ("Default 125", "Automatic: PSA1-L2-GPS-A01", "Library 15 W"); `font-style: italic` in `.input::placeholder`, contrast kept at 4.5:1 | lead | S |
| N17.2 | Settings | `screens-substation.js:149`, `:173-174`, `:181-182`, `:186`, `:189`, `:192`, `:246` | bare data as placeholders: Design constants "125" in each row; Design basis "1", "A,B", "{tag}", "0", the standard cord lengths and the minimum spares; "Not stated" | "Default 125", "Default 1", "Default A,B", "Default {tag}", "Default 0"; "Not stated" stays (a word, not data) | setup-design-basis | S |
| N17.3 | Project, Home | `screens-projects.js:194`, `:247`, `:280`, `:464` | "No logo chosen", the register key "gis01-bom", "client-avl", and the delete-project field showing the project's own name | "e.g. BOM sheets", "e.g. client-avl"; no placeholder on the delete field: its label reads "Type North Gas Plant to confirm" | setup-design-basis | S |
| N17.4 | Parts | `screens-parts.js:269`, `:442`, `:459`, `:498` | the generated tag "PSA1-L2-GPS-A01" in a Tag field, "1x100M MM", "—", and "Required" in the Field IEDs field | "Automatic: PSA1-L2-GPS-A01", "e.g. 1x100M MM", "Length in m"; "Required" moves to the help line | parts-network | S |
| N17.5 | Loose material | `screens-loose.js:95`, `:98` | "m", "Designation on the sheet", "Not printed" | "Length in m", "e.g. HMI-01"; "Not printed" stays (a word, not data) | lead | S |
| N17.6 | Panel editor | `screens-panel-editor.js:316`, `:326`, `:345`, `:415`, `:462`, `:543`, `:564` | "Auto", "0", "Default: 6 A", "Shared: 6 A", and the generated text of a hand-written row | "Automatic", "Default 0", "Default 6 A", "Shared 6 A", "Automatic: <the text>" | panel-detailing | S |
| N17.7 | Project | `screens-projects.js:124`, `:134`; `PO` at `:163`, `RG` at `:232` | the tab strip "Overview, Substations 3, Documents, Vendor lists, Backup and share" never marks a tab. A draft on Overview survives a tab change with no save bar (it renders inside its tab) and no mark | the Changed marker on the tab as Settings and the panel editor do (`screens-substation.js:251-255`): a warning dot and "(2 unsaved)" for screen readers; a red dot and "(1 to fix)" when a value is refused; the tab's `title` reads "2 unsaved changes in Overview". Overview reads `PO.draft` and `PO.errors`, Documents reads `RG` | setup-design-basis | S |
| N17.8 | Build | `screens-verify.js:163-169`, `:262-272` | one "Options" group of five switches; three ("Add a Summary BOM sheet…", "Add a Notes sheet…", "Add an IED Schedule sheet…") write `substation.yaml` at once with no sign; two ("Highlight cells changed since the previous issue", "Open the workbook when it is written") save nothing and reset when the substation changes | two groups, each with a one-line muted note: "Saved with this substation: every build includes these" (the three; a toast "Summary BOM sheet added to every build" or "…left out of every build") and "This build only: not remembered" (the two) | issue-outputs | S |
| N17.9 | Parts › Result card | `screens-panels.js:35-55` (`resultCard`), `:43`; `screens-parts.js:516-520` | "L1 switches 2" and "L2 switches 1" are plain text: `.dv-btn` has a transparent border until hover and the only hint is "Click a switch count to set your own." | the card's two counts get the `edit` icon after the value, always visible; the sentence reads "Select a count to set your own." | panel-layout | S |
| N17.10 | every derived value | `ui.js:61-67` (`derived`); `styles.css:505-507` | the same `.dv-btn` on every Parts row (power, voltage, SFP totals) is invisible at rest | a dotted 1 px `borderControl` underline at rest; hover keeps the border and sunken fill (`components.md` "Derived value", done). No icon on a Parts row (plan rule 4) | lead | S |
| N17.11 | Project › Substations | `screens-projects.js:221-225` | each row has four buttons in a 430 px column: "Open", "Create from this…", "Rename…", "Delete…" | `components.md` "Row menu": "Open" stays; a "⋯" button (`aria-haspopup="menu"`, label "More for GIS Substation 01") opens Create from this…, Rename…, a rule, Delete… in danger colour; ↑ ↓, Enter, Esc, focus back to the button. The column shrinks to about 150 px (G7 gains from it) | setup-design-basis | M |
| N17.12 | Row menu helper | `ui.js` (new); `screens-parts.js` (`pp-menu`) | Parts has its own "⋯" menu code (`UI.menu`, `.menu`) | one `App.rowMenu` for N17.11 and Parts, so the focus and key rules are written once | lead | M |
| N17.13 | Workbook preview | `screens-preview.js:49` | the cabinet sheets' tabs read "Sheet 1", "Sheet 2", "Sheet 3", "Sheet 4"; the cabinet's name is only a tooltip | the panel's name as the label: "1 · PSA Cabinet - 001", "4 · WS Console" (the sheet number muted); ellipsis at 24 characters with the full name as `title`; the strip already scrolls and keeps the selected tab in view | issue-outputs | S |

## L1. The polish list

| # | Screen | File and line | On screen today | Should be | Owner | Size |
| --- | --- | --- | --- | --- | --- | --- |
| L1.1 | Panels board, Panel layout, Parts | `styles.css:407-408`, `:415-416`, `:434` (board); `:513`, `:514`, `:519` (derived values); `:568`, `:571`, `:572`, `:582`, `:589`, `:604` (front view) | 14 declarations under 12 px: nine at 11.5 px (`.dev-main .mono`, `.dev-u`, `.freeu`, `.reserve`, `.dev-cm`, `.dv-lib`, `.dv-rule`, `.dv-reason`, `.eu`), four at 11 px (`.elev-ruler`, `.elev-base`, `.elev-ghost`, `.pin-tag`), one at 10 px (`.eu-cm`, "Cable manager" on a rack unit) | all 12 px (`var(--type-small-size)`). A 1 U block is 18 px and a cable-manager band 16 to 17 px, so 12 px at line-height 1 fits one line; check it on a block in the installed app (open question 5). Docs: `design-language.md` states the floor, `components.md` no longer asks for 11.5 or 11 px (done) | lead | S |
| L1.2 | Parts | `screens-parts.js:443`, `:462` | the IED and external-link rows' delete is an action-blue icon button | `btn btn--ghost btn--icon btn--sm btn--del` (muted, danger on hover) with `aria-label="Remove <name>"`, as Loose material and Project › Documents have (style A below) | parts-network | S |
| L1.3 | Panel editor | `screens-panel-editor.js:318`, `:413` | the device and port-allocation deletes are action-blue icons | the same class | panel-detailing | S |
| L1.4 | Project › Vendor lists | `screens-projects.js:272` | an action-blue trash icon without `btn--icon` (so wider than the others) | the same class | setup-design-basis | S |
| L1.5 | Spares, Checks | `screens-spares.js:44`; `screens-verify.js:99` | an action-blue text button with the trash icon: "Remove" | the same class with the word kept (style C becomes A with a label) | issue-outputs | S |
| L1.6 | Panels board, Panel layout | `screens-panels.js:296-312` (`paint`), `:341`; `styles.css:417-422` | while a device is dragged the target is told by colour alone: a green or red column border (`.bcol.drop-ok`, `.drop-bad`), an insertion line, a `not-allowed` cursor. The reason (`drag.why`) is known at once but shown only after the drop, in "Not moved." | a caption in a live region above the board: "Drop in PSA Cabinet - 003, position 4" / "PSA Cabinet - 004 cannot take it: panel full (35 of 32 U)" / "Checking…", with the `check` or `error` icon; a refused column also gets a hatched border so it differs without colour; Esc announces "Move cancelled" | panel-layout | M |
| L1.7 | Panel layout | `screens-device-preview.js:199-208` (`paint`), `:214`; `styles.css` `.elev.drop-*` | the same: the ghost prints "U 12" when the drop fits and nothing says why when it does not | the same caption; a refused ghost reads "Cannot go here: <reason>" | panel-layout | M |
| L1.8 | Panels board, Panel layout | `styles.css:411` (`.dev.is-sel`), `:575` (`.eu.is-sel`), `:599` (`.dp-table tr.is-sel`) | selection is a 2 px solid action-colour outline at −1 px, the same ring as the focus ring (`:focus-visible`, 2 px solid, `styles.css:31`): a focused unselected unit looks selected | selection: `actionSoft` fill, a 3 px `action` bar on the left edge, the `check` icon before the name, `aria-pressed`; no outline. Focus keeps the ring, offset 2 px outside, so a selected and focused block shows both | lead | M |
| L1.9 | Panels board, Panel layout | `screens-panels.js:167-169`; `screens-device-preview.js:85-87` | the markup of a unit has no selected mark | the `check` icon in the unit for L1.8 (and `aria-label` already says "pressed") | panel-layout | S |
| L1.10 | every page with a problem list | `screens-substation.js:25`, `:55`; `screens-parts.js:492`; `screens-projects.js:132` | the substation's problem list (up to 8 lines) is a banner on Settings and again on Parts, with the project's own on Project | Checks lists everything; another page shows one line, "2 errors in this substation's files. Fix the first. Open Checks." (the `fixButtons` pair already exists) | setup-design-basis | S |
| L1.11 | Build | `screens-verify.js:157`, `:171` | "2 errors block the build." in a banner and "Unavailable until the 2 errors are fixed." beside the disabled buttons | keep the banner; drop the sentence beside the buttons and give each disabled button `aria-describedby` to the banner | issue-outputs | S |
| L1.12 | Panels, Panel layout, Panel editor | `screens-panels.js:74`, `:154`; `screens-device-preview.js:152`; `screens-panel-editor.js:231` | "hand-written panels" is explained four times: the board's banner and its grey line, Panel layout's banner and the panel editor's banner | explain it once on the board; the three others say "Hand-written panels" with a link to it | panel-layout | S |
| L1.13 | every page | `styles.css:250-252` (`.toasts`) | toasts sit at `right:16px; bottom:76px` (136 px with a save bar), over the Result card, a table's right-hand buttons or the save bar's neighbours. Since G3 an error toast stays until dismissed, so it can cover them for good | reserve a lane: while a toast exists `#main` gets `padding-bottom` equal to the stack's height (set from `offsetHeight`), so the end of the page scrolls clear; the lane docks above the status bar, at most 560 px wide; at most three toasts, the oldest non-error one goes first. Measure with `getBoundingClientRect` at 1280 × 720 | lead | M |
| L1.14 | top bar | `ui.js:139`, `:322` | the "?" button opens a dialog that says "The user guide is not written yet." | **D7 (a), the plan's recommendation:** remove the button and `ACTIONS.help` until N16 ships the shortcuts and glossary dialog (Ctrl+S, Ctrl+O, F6, Ctrl+Z on the board, Delete, Alt+arrows, the six state words). With D7 (b) the dialog ships now with that content | lead | S |
| L1.15 | top bar | `ui.js:133`; `styles.css:40-42` | the logo is a 26 px square outline with three horizontal bars: the glyph of a menu button, on something that does nothing | a mark that is not a menu: the square with a 2 × 3 grid of small squares (parts on a board). No vendor mark (`design-language.md`). The lead draws it, ui-design approves it (not seen at 26 px) | lead | S |
| L1.16 | rail | `ui.js:168`; `icons.js:50` | Spares uses `shield`, a shield with a tick: it reads "verified" or "secure" | a `spares` icon: a solid unit and a dashed unit under it, "a unit not installed": `<rect x="4.5" y="4" width="15" height="7.5" rx="1"/><rect x="4.5" y="14" width="15" height="6" rx="1" stroke-dasharray="2.5 2"/>` (`elevation` already uses a dash). Not seen at 16 px | lead | S |
| L1.17 | rail | `ui.js:163`; `icons.js:10`, `:45` | Project and Settings show the same icon: `project` and `file` are the same path | Settings gets a sliders icon: `<path d="M4 7h3M11 7h9M4 12h9M17 12h3M4 17h2M10 17h10"/><circle cx="9" cy="7" r="2"/><circle cx="15" cy="12" r="2"/><circle cx="8" cy="17" r="2"/>`; `file` is then unused. Not seen at 16 px | lead | S |
| L1.18 | Settings | `screens-substation.js:47`, `:52`; `ui.js:15` | the tabs read "Design basis, General, Documents, Output, Design constants, YAML" and the page opens on General, the second; Design basis is a 40-field tab with Notes last, after a 30-row spares table | the order General, Design basis, Documents, Output, Design constants, YAML, opening on the first; inside Design basis the lede, Notes, voltage, time sync, scope, vendor list, Spare parts, Cord lengths, then Device tags and Nameplate text (changed least). **If the critique meant something else this is the one row that changes: open question 3** | setup-design-basis | S |
| L1.19 | rail, Project, status bar | `ui.js:161`, `:137`, `:159`, `:180`; `styles.css:429`; `screens-projects.js:133` | the rail's project item shows the 69-character name "JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS" cut by an ellipsis with no tooltip; the folder path is under the Project title and again in the status bar; the crumb "Projects › Overview" repeats the selected tab; the library chip "psa-devices 1.24.0" in the bar and the version in the rail's Library item say the same | `title` on every ellipsised rail label; the path only in the status bar (the header's second line is the client); the crumb is "Projects" alone; the rail's Library item loses the version | lead | S |
| L1.20 | Parts, Project › Overview | `screens-parts.js:12`; `screens-projects.js:28-35`, `:142-153` | one setting, two labels: "Ports kept free on each switch" / "Spare ports on each switch"; "Spare SFPs on each L1" / "Spare SFPs per L1 switch"; "Spare DC branches per feed" / "Spare DC branches"; "Spare terminals on each wiring strip" / "Spare terminals" | one label each, the Parts wording: "Ports kept free on each switch", "Spare SFPs on each L1 switch", "Spare DC branches per feed", "Spare AC branches", "Rack space kept free", "Spare terminals on each wiring strip" | setup-design-basis | S |
| L1.21 | Workbook preview | `screens-preview.js:87`, `:92` | every tagged row of a BOM sheet repeats a "Mark" button under the head "Revised" | the button shows on the row's hover or focus (`tr:hover`, `tr:focus-within`) and is hidden at rest, so it is reached by Tab; a marked row keeps a "Marked" badge; the head keeps "Revised" with its tooltip | issue-outputs | S |
| L1.22 | every screen: the lead's classes | `styles.css` (new) | 451 `style="…"` attributes in 14 scripts (the plan counted about 340): 33 × `margin-top:var(--space-3)`, 19 × `margin-top:var(--space-2)`, 17 × `margin-bottom:var(--space-4)`, 16 × `margin-bottom:var(--space-3)`, 15 × `margin-top:var(--space-4)`, 12 × `margin:0`, 8 × `max-width:68ch;margin-bottom:var(--space-4)`, about 40 column widths (`width:110px`, `130px`, `90px`, `190px`…), 5 × `max-height:calc(100vh - 320px)` | add the classes once (`.mt-2` to `.mt-6`, `.mb-3`, `.mb-4`, `.lede-block`, a width token for a `th`, `.table-wrap--tall`), and a test that counts `style="` per file and may only go down | lead | M |
| L1.23 | every screen: `ui.js`, `screens-loose.js` | 6 + 29 attributes | see L1.22 | replace them (35); the lead's own files | lead | M |
| L1.24 | Library | `screens-library.js` 61, `screens-libedit.js` 29, `screens-libcsv.js` 24 | see L1.22 | replace them (114) in the PR of the next change to each file | library-parts | L |
| L1.25 | Project, Settings | `screens-projects.js` 55, `screens-substation.js` 27 | see L1.22 | replace them (82) | setup-design-basis | L |
| L1.26 | Checks, Build, Workbook preview, Spares | `screens-verify.js` 39, `screens-preview.js` 34, `screens-spares.js` 4 | see L1.22 | replace them (77) | issue-outputs | L |
| L1.27 | Panel editor | `screens-panel-editor.js` 78 | see L1.22 | replace them (78) | panel-detailing | L |
| L1.28 | Panels, Panel layout | `screens-panels.js` 32, `screens-device-preview.js` 12 | see L1.22 | replace them (44) | panel-layout | M |
| L1.29 | Parts | `screens-parts.js` 21 | see L1.22 | replace them (21) | parts-network | M |

Row-delete styles today (L1.2 to L1.5): **A** muted icon, danger on hover (`btn--del`): Loose material, Project ›
Documents, Parts accessories, Library catalogues, the device editor's lists. **B** action-blue icon: Parts IED and
external links, Panel editor devices and port allocations, Vendor lists. **C** action-blue text button with the
trash icon: "Remove" on Spares and Unused acceptances, "Delete…" on Substations (which N17.11 moves into the menu).
The one style is **A**; `components.md` "Button" says so (done).

## Doc changes made with this page

- `design-language.md` "Type": the 12 px floor.
- `components.md`: "Text input" (the placeholder rule), "Tabs" (the Changed marker on a tab), "Button" (the one
  row-delete style), "Derived value" and "Detail value" (12 px, not 11.5 px; the resting underline), "Rack
  elevation" (the ruler at 12 px), "Toast" (the lane).
- `README.md`: this page in the reading list.
- Not changed: the prototype (it shows the design as approved), `screens.md` (add a line to "Departures in
  the built app" when L1.1 is built), `states.md`.

## Open questions for Ali

1. **File names on the save bar and the save toasts.** The save bar says "saved to substation.yaml" and the
   toast "Saved 3 changes to substation.yaml" (`components.md`, `editing.md`). `states.md` rule 4 says a screen
   shows no file name. (a) Keep them: they say where the change went, in one place, and the design says so.
   (b) Say "saved to this substation" and "saved to the project". **Recommended: (a)**; the rule targets
   messages about a field, not the destination of a save.
2. **Passed rows on Checks.** `states.md` 5.1 hides them behind a chip; today the engine table folds every
   all-pass check into one header row. (a) Build `states.md` as written (C3). (b) Keep the folded header rows
   and add State. **Recommended: (a)**; the plan asks for one table and one Item column.
3. **What "Settings order" means (L1.18).** The critique's text is not in the repo; the row reads the tab
   strip, whose first tab is not the one that opens. (a) The order of L1.18. (b) Keep the order and open on
   Design basis. (c) Leave. **Recommended: (a).**
4. **The logo and the two icons (L1.15 to L1.17).** (a) The marks on this page, drawn and judged at 16 px in the
   prototype first. (b) Leave the shield and the document glyph. **Recommended: (a)**; ui-design checks them
   before the lead builds.
5. **The 12 px floor on a rack block (L1.1).** The cable-manager band is 16 to 17 px. (a) One line, "Cable
   manager", in the band at 12 px. (b) Make the band 18 px, a full U. **Recommended: (a)**; nothing about the
   1 U geometry moves.

## Not checked

- **No running app.** No WebView2, no Windows scaling, no screen reader, and no `getBoundingClientRect`: the
  rows say "measure" where a size matters. To read on Ali's PC: the rail's truncations at 125 % and 150 %
  (L1.19); the toast lane at 1280 × 720 and 1093 px (L1.13); a 12 px "Cable manager" band on a 1 U block
  (L1.1); the substation row menu's keyboard path in the window (N17.11); the three drawn marks (L1.15 to L1.17).
- **The UI critique itself** is not in the repo; the items are read from the plan's section 7 titles, and L1.18
  is a reading of one of them.
- **Messages from a project with problems.** The example project is clean, so the loader sentences of N11.11
  and N11.12 were read in the source, not shown on a screen. The `dc_main`, branch MCB and layout sentences were
  run on the example.
- **Library screens and the import checklists** were read for ids and keys only; their words are G8's.
- **Dark theme** was not looked at; nothing here depends on it.
