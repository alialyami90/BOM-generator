# UI design (M9)

Design for the Windows desktop app (ADR 0007, library updates per ADR 0008).
Status: the design is accepted and built. The first prototype was accepted (#8), reworked
for projects and substations (Home lists projects; a project holds substations and the document
register; `.bomproj` export, import and backups) with the Network screen and the Panels board
from the substations and auto-layout design
(`docs/superpowers/specs/2026-10-28-substations-and-auto-layout-design.md`), and extended for
v0.2 editing (`editing.md`). The app (M10, M16–M18, v0.2.1) implements it; where the built app
differs, `screens.md` "Departures in the built app" says so, and the prototype is not changed
to match. M22 adds the **Parts** page (replacing Network) and **Panel layout** (was Device preview) from the part picking
design (`docs/superpowers/specs/2026-10-31-part-picking-design.md`) to the specs and the prototype;
the app builds them in M23 and M24.
M154 (2026-11-29) brought the written pages in line with what was built after M140 (G9 to G11, M133 to M150): the buttons of a blocked
build and Build's two groups of switches, the engine stop and a label that carries its subject (`states.md` 5.5, 7.1, 7.2), one name for a row, the shell (theme, rail,
window title, no help button), a part added in the app starting as a draft, and the new departures.
M173 (2026-11-29) did the same after "Build all as designed" (Ali): the Keys and words dialog (M169), the Library list (M166), the Parts rows (M165), the one rack (M164) and Start the next revision (M170, which had no design) are
built and recorded in `components.md`, `editing.md`, `states.md` and `screens.md` "Departures in the built app"; the check messages and the engine's stops follow ADR 0045 (M162, M172); one ruling is written down: no coloured side bar on a
selected rack unit, a focused Parts row or a selected table row (`components.md` "General rules"; plan Q171 stays open for Ali). The prototype is not changed.
M179 (2026-11-29) did the same for v0.8.0: the **device editor's seven fields** (N12, M167), the **part picker** on Parts (N19, M168), the **Library detail pane and Where used** (N19, M168), the **new-substation setup** (N8, M163; ADR 0046 accepted),
**spares for catalogue lines** (M171, M175; ADR 0047 accepted) and the changes of M174 (a note alone is applied; a screen redraws through `App.renderSoon`) are built, their sections no longer say "proposed", and each departure is recorded in `components.md`, `editing.md` and `screens.md` "Departures in the built app".

M191 (2026-11-29) did the same for what was built after v0.8.0 (#558 to #573, M176 to M190): the **part picker on every screen that picks a part** and its new group "As ordered on Parts" (M178, M181, M182, M183, M184, M187, M188), the **fibre-core check** and the first Skipped item outside the design basis (M176), the setup card's
**Confirm the design basis** step and Build's clause about assumed values (M176, M182), the racks' **"Keys:" line** from the registry, the drag line's words and the **measured rack gap** (M177), **Start the next revision from Project › Documents** and the register band (M180, M185), the panel editor's *Add device…*, **a mirror panel's editable Options and Terminals**, the breaker ratings while values are stopped and stray strip overrides (M181, M189), the device editor's **cross-project In use** (M184), Loose material's redraw (M186) and the row menu's keys (M190). They are recorded in `components.md`, `editing.md`, `screens.md` "Departures in the built app" and `states.md`; the questions that came out of it are `screens.md` "Open questions of M191" (M191-1 to M191-8). The prototype is not changed.

**Status of the design: no section is a proposal, and almost nothing designed waits to be built.** The screens that were proposals are accepted (Ali, "Build all as designed", 2026-11-29) and built. **What is designed and not built is two small things, no longer a list of screens:**
(1) the **"No library is installed" state of the part picker** (`components.md` "Part picker › States": the top bar's chip and the Library say it; the picker, Parts and the other places do not), and (2) **Home and End in a tab list** (`screens.md` "Keys and words": no key row lists them until they exist).
Two pieces of the design were built differently on purpose and are not "to do": the Keys button (the `?` key and the dialog do its work) and the prototype's tooltips on the Library filters' group labels (`screens.md` "Departures in the built app").
**Still open for Ali:** plan Q171 (the side bar ruling), the read-only reviewer mode (`screens.md` "Decisions from the critique pass"), questions 1 to 5 of `states.md` section 9 (plan Q114 to Q118, with their recommendations assumed) and the questions of `screens.md` "Open questions of M191". A label in the prototype that ends "· proposed" is the prototype's own mark and is not changed.

## Read in this order

| File | What it holds |
|---|---|
| `brief.md` | Approved brief: audience, direction, scope, open decisions |
| `design-language.md` | Principles, the readiness rail, the panels board, colour, type, layout, motion, voice |
| `tokens.json` | Design tokens (W3C format): colour light/dark, type, space, size, radius, motion |
| `components.md` | Every component with sizes, states and accessibility notes |
| `editing.md` | v0.2 editing model: save bar, validation, create and delete rules, every editable field, library editing, loose material, back-end needs |
| `states.md` | The six words for a check, readiness and what each screen shows for them, the words other items use, the screen renames (Panel layout, Workbook preview) |
| `screens.md` | Screen map, flows, per-screen layout and states, what the app needs from the engine |
| `polish-v07.md` | The fix list for plan items N11, N17 and L1: internal names off the screens, the Checks table in `states.md`'s words, layout and wording, the polish list. Each row has the screen, file and line, what is shown, what it should be, the owner and a size. Earlier pass: `polish-v02.md` |
| `prototype/` | Clickable prototype (vanilla HTML/CSS/JS) |
| `fonts/` | Hanken Grotesk and JetBrains Mono (variable, SIL OFL 1.1, licences included) |
| `../decisions/0011-ui-design-language.md` | The ADR |

## Open the prototype

Double-click `prototype/index.html` in Edge or Chrome on a PC. No server or install.
It loads its CSS, scripts and fonts from beside it, so it shows a blank page when
opened alone from a phone or a file manager. For that, build one self-contained file:
`node docs/ui/tools/build-standalone.mjs` writes `out/ui-prototype.html` (git-ignored).
The "Prototype states" button in the status bar jumps between states (first run,
started from a `.bomproj` file, errors, clean, import outcomes, build outcomes). It is not
part of the app. All data is illustrative. Try: Home → open the project → Substations →
open GIS Substation 01 → Panels (select a device, drag it, "Move pair…", Undo, Reset to
automatic); switch to Control Building 03 in the rail for a substation with no network.
Plans N8, N9 and N10 (the gap-closure list) are in it as designed (all three are built; the departures are in `screens.md`): **Prototype states ▸ Parts page** has "Set up, one row
focused" and "Unsaved draft on two rows" (try Move up, Remove and Add a device with the draft, Alt+↑ and Alt+↓ on a
row's summary); **Project ▸ Substations ▸ New substation…** is the two-step dialog, and **Prototype states ▸ Design
basis** shows the Assumed marks on Settings › Design basis and the Checks row; **Panels** and **Panel layout** share
the rack, the selection bar, the Keys button and the key map (select a unit with Space, then P, U, O, Delete, Alt+arrows, `?`); the built app has no Keys button, `?` opens the Keys and words dialog.
Plan N19 (built on Parts and in the Library's detail pane; the departures are in `screens.md`) is in it too: **Prototype states ▸ Part picker and where used** opens the Library detail
pane with the figures the engine uses and their sources, and its Where used section (a part used in several projects, one brought by
another part, one used nowhere); the one part picker on a Parts row (try the keys: ↓ on the field, type, ↑ ↓, Enter, Esc, Tab to the
chips, ← →), the parts a row does not offer with their reasons, a search by ordering code, a search that finds nothing, and the picker
inside *Add a hand-written panel*. Panel layout shows the two marks of the M132 ruling: select the KVM (a check before the name, a dashed
rule for waist height).
M140 is in it too, in three more entries of the Prototype states panel (**Library list (N2)** and **Keys and words (D7, N16)** are built, M166 and M169; **Device editor fields (N12)** is built too, M167). **Library list (N2)**: the Devices list on every part of psa-devices 1.28.0 (`data-libn2.js`, generated from
`data/library/psa-devices.yaml` and the device database; the real strings and counts), with the search by every word (try "moxa 24-port", or an ordering code), the Filters popover (the state "Filters open" is the
specification "24 or more ports, multi-mode, 125 V DC, −40 °C", which two parts meet), the sortable headings (click Ports twice), the active filters, the empty state, and, in "A 960 px window", the detail pane as its own view
(the prototype keeps its 1280 px floor, so that state narrows the list to the 680 px a 960 px window leaves). **Keys and words (D7, N16)**: the dialog behind the "?" button and
the `?` key, opened on the Library's block, on the board's, and on Words. **Device editor fields (N12)**: Electrical, Identity and Ports and mounting of real parts that hold the seven fields, and the four validation messages; a label that ends
"· proposed" is the prototype's mark (the screen is built, M167; the prototype is not changed). Specs: `screens.md` "Library list", "Keys and words" and the questions M140-1 to 10; `components.md` "Library filters", "Sortable column heading", "Part search" and "Keys and words dialog"; `editing.md` "the
seven fields of plan N12".
`prototype/engine-stub.js` stands in for the layout engine so the board can be tried; it is
not UI code: it applies the sizes in the layout design (32 U usable, one blank plate between neighbours, A in odd panels, B in even) just well enough to demonstrate, and the layout engine is authoritative.

## Regenerate tokens

`prototype/tokens.css` is generated from `tokens.json`:

```
node docs/ui/tools/build-tokens.mjs          # write
node docs/ui/tools/build-tokens.mjs --check  # fail if out of date
```

## Specified but not in the prototype

Ctrl+S, Ctrl+O and F6 (Ctrl+Z works on the Panels board only), the unsaved-changes dialog, overwrite confirmation, the empty
recent-projects state, Home/End in tab lists, the "Open a project first" nav
tooltip, sortable table headers (except the Library list of plan N2, built in M166), Undo after removing a device row, keyboard
reorder.

In the prototype: deep links (`#/panels/<id>/<tab>`, `#/project/<tab>`) and the
part picker keys (↑ ↓ Enter Esc).

Part picker (N19) states not in the prototype: reading, nothing in the category, no library installed and could not read; the
picker on the SFP, accessory, panel editor, Loose material, Spares and Library call sites, and its group "As ordered on Parts" (one component, so one prototype use stands for them). They are in `components.md` and `screens.md`; the picker is built on every place that picks a part (M168 to M188).
Also not in the prototype, because it was built after the design was approved: Start the next revision (Build and Project › Documents), the fibre-core check, a mirror panel's editable Options and Terminals, stray strip overrides, the row menu's keys and the registry-built "Keys:" line; the prototype's register band has *Add* at the right end, where the built band has it beside the document count.

## Depends on other work

- The engine contract for the board: `layout_preview(substation, overrides) -> LayoutResult`,
  a read-only `NetworkPlan`, stable equipment ids, a project import dry-run, a backups
  listing and an "opened from a .bomproj file" state (see `screens.md`, "What the app needs
  from the engine").

- Alternatives are library parts since M13 (ADR 0017); "Use this instead" on the Alternatives
  tab puts one on an equipment row (#194).
- `verified` levels are confirmed/partial/unverified; `same_as` means a tier reuses a lower tier's part number and is shown as one spanning row.
- Located errors (`file:line: path: message`) come from ADR 0010; the Checks screen
  assumes the engine returns them as data.

## Critique pass

Method: the impeccable detector (`impeccable detect --json docs/ui/prototype`)
returns no findings. A separate design review (given only the
screenshots and the brief, not this conversation) scored Nielsen's heuristics 29/40
and raised the points below. One round of fixes was applied; a second review was
not run.

Fixed: Build/Preview primary action when blocked, icon on Blocked/Ready in the rail,
Preview control overload (group select), Checks page (collapsed engine checks,
panel-first Where column), device-table drag handle and removal feedback, wrapped
dates in Versions, cabinet names in the heat table, "Saved" wording.

Fixed after review: Preview, Power and Heat render literal engine figures only; library table fits 1280 px; mirrored panels follow the input model (read-only tabs, full Mirror dialog, sample error moved to the original); deep links and picker keys; form labels now linked to their fields; hard-coded colours moved to tokens.

Not done, and why: read-only reviewer mode (needs Ali's call, see `screens.md`);
inputs only on the focused device row (kept always-editable for speed, to review
on the prototype); jump from a BOM row to its source device (needs engine
provenance data); contrast values of 12 px muted text were not measured, so M10
should run an automated contrast check.
