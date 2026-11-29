# Screens, flows and states

Layouts and behaviour for every screen in the desktop app, in the prototype's
route form (`prototype/index.html#/…`). Components are in
[`components.md`](components.md); the approved scope is in [`brief.md`](brief.md).
**v0.2:** every value is editable; how values are saved, validated, created and deleted is in
[`editing.md`](editing.md), which also lists every field. Where this file and `editing.md` differ on
editing behaviour, `editing.md` is newer. The words for a check, for readiness and for the two renamed
screens (**Panel layout**, was Device preview; **Workbook preview**, was Preview; Ali, 2026-11-27) are in
[`states.md`](states.md); where this file still says "Ready", "Flag" or an old screen name outside a
heading, `states.md` wins.

## Map

```
Home (all projects) ─ Project ─┬─ Overview · Substations · Documents · Backup and share
                               └─ Substation ─ Settings · Parts · Panel layout · Panels (board, list, panel editor) · Loose material
Library (import, versions)         └─ Checks ─ Workbook preview ─ Build   (each per substation)
```

A **project** holds the document register, the project information, shared
defaults and the substations. A **substation** has one system: its network,
panels, checks and workbook. The first substation can be copied to start the next.

| Route | Screen | Purpose |
| --- | --- | --- |
| `#/home` | Home | All projects on this PC; first-run guidance when no library is installed |
| `#/project/<tab>` | Project | `info`, `substations`, `documents`, `share` |
| `#/settings/<tab>` | Substation settings | Substation-only settings (general, documents used, output, constants, YAML) |
| `#/parts` | Parts | IED count and topology, network fine tuning, one row per device type with its library part, part number and overrides, the catalogue brands (M22; `#/network` redirects here) |
| `#/device-preview` | Panel layout (was Device preview) | Each device with its panel, rack position and MCBs, and a front view of each panel, before the workbook is built (M22) |
| `#/panels` | Panels | The Board and List views of the generated panels |
| `#/panels/<id>/<tab>` | Panel editor | One cabinet; generated panels have editable enclosure, port plans, options and document, hand-written ones are fully editable |
| `#/loose` | Loose material | The substation's own list of items not mounted in a cabinet, printed on its own sheet |
| `#/library`, `#/library/import` | Library, Import and versions | Browse the installed devices; review and install a `.bomlib` |
| `#/checks`, `#/preview/<sheet>`, `#/build` | Verify and issue (Checks, Workbook preview, Build) | For the open substation. The routes keep their names |

The rail has three groups. Top: Home and Library, always reachable. **Project**:
one item that opens the project page, with its status. **Substation**: a
switcher (a select that lists the project's substations) over Settings, Parts, Panel layout,
Panels and Loose material, then **Verify and issue** (Checks, Workbook preview, Build). The substation
items are disabled until a substation is open, and a line under the switcher says so ("Choose a substation to
open these pages."; M137). With no project open the Project and Substation groups are not drawn.

## Primary flows

**1. First run.** Home shows four numbered steps. "Install a library…" opens
Library → Import update. After a successful import, New project and Import
project file become available.

**2. New project, first substation, next substations.** Home → New project
(name, client, folder, first substation). The project page opens on Substations.
"Create from this…" on a substation row opens New substation: the name, then where it starts (blank, a
template or a copy). A blank one takes two steps (plan N8, `editing.md` "New substation: two steps"): its cabinets,
then its design basis, prefilled from the previous substation and marked **Assumed** until the engineer confirms
or changes each value. A copy
keeps equipment, network, spares, constants and loose material; it does not copy
manual layout changes, build output or document numbers.

**3. Open, fix, build.** Open a project → open a substation (Panels) → Checks
shows the problem list → "Go to field" opens the screen that owns the field →
fix → the checks run again on save → Workbook preview → Build. Build is disabled while errors exist
and says why. The project's document register is edited once, on the project
page, and every substation's headers read from it.

**4. Pick the parts, check the placement, adjust the panels.** Parts sets the IED count, topology, one
library part per device type with this design's part number and overrides, and the network fine tuning;
the layout engine places the devices in panels. **Show panel layout** (was *Generate preview*) opens Panel layout: each device's
panel, rack position and MCBs, and a front view of each panel. The Panels board shows
the result, and the engineer moves, deletes or resets (see Panels below). Each
change is saved as an override and the layout runs again.

**5. Back up and share.** Project → Backup and share. "Export project…" writes one
`.bomproj` file (a zip of the project folder without `out/` and `Backups/`, with a
manifest and checksums). "Back up now" saves the same kind of file into the
project's `Backups` folder. "Import project file…" and "Restore…" open the same
review dialog: contents, library version, integrity and path checks, and, when
the project already exists, a choice between keeping both and replacing (a
backup is made first). Double-clicking a `.bomproj` file starts the app with the
review dialog open and a banner on Home.

**6. Update the device library.** Library → Import update… → choose the package →
review verification and changes → "Import and activate x.y.z". The previous version
stays installed. Projects built with the previous version show a warning in
Checks until rebuilt.

**7. Edit as YAML.** Records with a YAML tab (substation settings, hand-written
panels, generated panels read-only) offer the file's source. Errors show on the
line. "Apply to form" is available only when the YAML is valid.

## Screens

### Home
- **Layout:** title and three actions (New project primary, Open folder and
  Import project file secondary); a table of projects (name and path, client,
  substations, library used, last opened, status); a library-update banner only while
  the library the app ships is newer than the installed one ("Library update" below). A `.bomproj`
  launch adds a banner above the table.
- **New project:** a dialog with name, client, device library (default: the active one) and an
  optional first substation; the folder is shown, not asked for. Creating opens the new
  substation's Parts page.
- **Behaviour:** a row opens the project page on Substations. Status is the project's readiness in the
  words of [`states.md`](states.md) section 4 (`Ready`, `Blocked`, `Do not issue`, `Partly checked`,
  `Not checked`) as a badge, with its count line under it (`2 errors · 1 warning`). "Library out of
  date" is no longer a status: it is one warning, named in the Library column. No row says `Ready`
  for a substation whose checks have not run.
- **States:** first run (steps list, "Install a library…" primary, the project
  actions disabled with an explanation); no projects yet; opened from a file.
- **Library update (plan M129).** The info banner shows only while the library package the
  installed app ships (`{app}\library\default.bomlib`) is newer than the active version of that
  library: "This app comes with psa-devices 1.26.0. Installed: 1.15.0." *Import…* opens Library ›
  Import update on that package with its usual review and result; *Dismiss* hides it for that
  shipped version (kept in the app's `settings.json`) until another version comes with the app.
  No banner in a development run, with the same or a newer version active (a local
  `1.26.0+local.1` counts as 1.26.0 or newer), with no version of that library active, or after
  the import. A row whose project names another version than the active one says so in the
  Library column ("Uses psa-devices 1.24.0; 1.26.0 is installed"), and so does the Project
  Overview's Device library section; the build is unchanged.

### Project
- **Layout:** breadcrumb (Projects), title, client and folder, tab list, one
  form or table per tab.
- **Overview:** name, client, logo, the device library the project was built with
  against the active one (with "Record 1.4.0 in this project"), and **Shared
  defaults** (power margin, spare ports, rack space kept free, spare DC and AC
  branches). A substation starts from these; the values it changes are marked
  in its own screens.
- **Substations:** a table (name and folder, panels, last changed, status: the substation's readiness and count line, `states.md` section 5.4) with
  Open and a row menu (Rename…, Create from this…, Delete…), and a primary "New substation…". Substations created
  from another say so under their name.
- **Documents:** the **register**, one per project, grouped by substation with a
  band row and an "Add" button for each (**built, M185, #567: the band reads "GIS Substation · 3 documents · Add", and while that substation's revision is already issued "… · Rev 02 issued · Start the next revision…"**; `editing.md` "Start the next revision", `components.md`). Columns: document, document number,
  revision, issue date, used by, state (assumed dates are flagged, with a Confirm button),
  and a remove button that is disabled while the document is used. All cells are editable. *Used by* names panels by their names, reads "Not used" when
  nothing picks the document and **"Not known"** while the project has errors (`editing.md` "Project › Documents (the register)").
- **Backup and share:** Export and Import actions, and a Backups table (file,
  saved, size, library, Restore…, Show in folder) with "Back up now".
- **Delete project:** a danger section at the foot of Overview; the project name must be typed.
- **States:** unsaved; invalid field; library older than active.

### Substation settings
Only what belongs to this substation. The tabs run *General*, *Design basis*, *Documents*, *Output*, *Design constants*, *YAML*, and
**the page opens on General** (M141, polish L1.18: the name and the catalogue brands are what an engineer sets first; Design basis is second). *Design basis* (voltages, time sync, Purdue scope, vendor list, tag side
letters and first numbers, nameplate text per category (M75), notes: defaults only, ADR 0031; the first five
carry an **Assumed** badge and a **Confirm** button while the app filled them in and nobody has confirmed them, with
**Confirm all** in a banner at the top of the tab: plan N8, built in M163, `editing.md` "New substation: two steps"; the tab reads Notes first and the tags last; its **Spare parts** section has a row per kind of library part and, since M175, one per catalogue family:
*Spares for MCBs*, *Spares for auxiliary contacts* and *Spares for terminal blocks*, each ticked into the policy with its percentage (the section's lede: "What the Spare Parts sheet gives each ticked kind of library part: the percentage of the installed quantity, rounded up, and never fewer than the minimum. MCBs, auxiliary contacts and terminal blocks follow the same rule, per rating or type; grounding busbars get spares on the Spares page.";
under the table: "Each MCB rating, and each terminal block type, is its own line."; a percentage under 0 is refused under its field, "Enter a percentage of 0 or more, for example 10.")), *General* (name, which is also the BOM title line, and a
read-only "From the project" block with a link to the project page), *Documents*
(which register entry each calculation sheet prints; cabinet BOMs choose theirs on
each panel), *Output* (main document, file-name pattern with the resulting name,
sheet names, including Loose Material), *Design constants* (the ten spec constants with unit,
default, a "Changed from …" mark and a Reset per row, and "Reset all to defaults"; defaults
come from the project) and *YAML* (`substation.yaml`). *General* also holds **Catalogue brands**: the
substation uses the project's choice unless it sets its own. Loose material has its own page. Project-wide values are not repeated
here.

### Loose material
- **Layout:** title and lede; header actions *Add free text…* and *Add from library…* (primary). The
  table (No., Part or description, Designation, Qty, Fed from, remove) across the page, with a foot that counts
  the items and says what a quantity may be. Below it, two cards side by side: *On the workbook* (sheet name,
  position, "written only while there are items", link to Workbook preview) and *Issued under* (the document the sheet
  header takes).
- **Behaviour:** a form; every cell is editable in place; add and remove are held until saved (Undo toast on
  remove, Discard restores). A free-text item shows a *Free text* badge and "—" for Fed from (ADR 0022). Details, field rules and back-end
  needs are in [`editing.md`](editing.md), "Loose material (v0.2)".
- **States:** empty (explains that no sheet is written, offers both add actions); a library part that is not
  in the active library is shown as "Library part" without make and model; invalid quantity marks the cell ("Enter a whole number, or 1 Lot.").

### Parts (M22, replaces Network)

Part picking design (`docs/superpowers/specs/2026-10-31-part-picking-design.md` §3). One page answers
"what is in this substation, and which part is each thing": the network inputs at the top, then one
row per device type in the order the layout fills panels, then the catalogue brands. It is a form page
with the save bar; everything on it is saved together.

- **Layout:** the two columns of the old Network page. Left, top to bottom:
  1. **Field network:** Field IEDs (required on a new substation) and Topology (Star or Ring), as before.
     Once the substation has rows, a **Quick count / IED schedule** switch sits above them (M60, ADR
     0034). The schedule shows the IED table (bay, IED, qty, ports per side as text such as
     `2x100M MM + 1x1G RJ45`, attached to Both, A only or B only, lands on L1 or L2, notes, remove with
     Undo), **Add a row** and **Import CSV…**, whose dialog lists the rows, the skipped rows with their
     problems and how many rows it replaces. Field IEDs then reads the count from the schedule, and the
     Result card adds the IED ports per speed and media on each side. Quick count is disabled while the
     schedule has rows.
     Under them, **External links** (M61): one row per link leaving the substation (name, links per side,
     speed, media, lands on L2 or EXT, through the firewall, Both sides or A only, cable length), with
     **Add a link** and remove with Undo; the Result card lists them with their count on each side.
  2. **Network fine tuning**, a disclosure under them, closed once the substation is set up. Closed, it
     is one muted summary line ("Star · 1 uplink per L1 · A–B interlink · 20% ports kept free · 4 U kept
     free"); open, it holds switches per ring (Ring only), L1 uplinks per switch, A–B interlink, L3
     uplinks per L2 and the spares (ports kept free, DC branches per feed, AC branches, rack U kept free).
     A changed value is marked and the disclosure's summary names how many differ from the project's
     defaults.
  3. **Devices:** the part rows (`components.md` "Part row"), in this default order: Time server clock,
     L2 switch, L1 switch, Operator workstation, Engineering workstation, DA server, KVM, Console,
     Annunciator, then any rows added with **Add a device**. The order is the order the layout fills
     panels in; **Move up** and **Move down** in each row's menu change it.
     A common row (not A and B) has a **Panel** select, Automatic or a panel number (M74): not a
     pin, so a unit that does not fit there goes where there is room and Panels warns.
     Rows that share a label are all numbered ("Monitor 1", "Monitor 2"), from 1 in this order, and Panel layout and the board use the same names
     (design ruling, M135: `components.md` "Part row", "Names of rows").
     Every row has a **Rack priority** select (M76): Automatic (its category's) or 1 to 4.
     **A row is a summary, and one row at a time is open (plan N10, M125; built in M165).** At rest a row shows its role, a
     one-line summary of the part (height, power, supply, A and B, the overrides counted), at most two attention
     marks (an error, "Duplicate tag", "Not on the vendor list", "24 V DC supply" (M176) …), and the part, part number and quantity
     fields. The **focused row** also shows its details: the library values, A and B, Cable manager, Alarm on
     branch MCB trip, Rack priority and Panel, the L2 link, the SFP rows (on every row with fibre, M88), BOM
     text and accessories. Components and focus rules: `components.md` "Part row", `editing.md` "Parts rows:
     focus and unsaved changes".
  4. **Catalogue brands:** MCB make and series (AC and DC, one select each, as in Settings) and Terminal
     blocks. No part number, no overrides.

  Right: the **Result** card as before (L1 and L2 switches per side, ports used, links), plus
  **Show panel layout** (primary; was *Generate preview*). The L1 ranking table is gone: the L1 switch is picked in its row.
  The L1 and L2 switch counts are derived values (M72): the sizing's count with its rule, a click to
  type more switches per side, a reset back. Under them, the busier side's **port budget** per level
  (all ports, reserved, kept spare, in use, free) with the reserved and spare rules. A count below the
  sizing's leaves the card with the engine's reason and a **Use the automatic L1 count** button.
- **Behaviour:** picking a part fills the row's data from the library. A value clicked in the row's details
  becomes an input; a value that differs from the library is an **override**, marked, with a reset.
  The Result card recalculates after each change, as before. Rows with no part number get a warning on
  Checks ("printed with the library model"). A part whose power or inrush is assumed gets an *Assumed
  power* or *Assumed inrush* warning badge under its strip, its title naming what the figure rests on.
  A row with saved overrides has *Propose for the library…* (M69): a dialog picks the overridden value,
  where it comes from (Measured or Datasheet), a reference (required) and *Keep the part released*; it
  adds a pending library change that Library › Review lists with the project's name.
- **Sized switches:** the L1 and L2 rows show "Sized" for quantity. With no part picked, the sizing picks
  one and the row says so ("The sizing picks the switch"); the strip then reads "Pick the switch to
  change its data." and offers no overrides.
- **Show panel layout** (was *Generate preview*) opens Panel layout. With unsaved changes it is disabled, and its hint says
  "Save your changes first".
- **Add, remove and move a row work with an unsaved draft** (plan N10): they write at once with an Undo, the draft
  is kept and follows its row, and removing a row takes only that row's draft with it. Nothing locks while a value
  is unsaved except *Show panel layout*, which needs the saved parts.
- **States:** new substation (setup card with its "Confirm the design basis" step while a value is assumed, built in M176; IED
  count required; only the rows of the default order, each with no part); set up and clean (one row focused);
  an unsaved draft on rows that are not focused; overrides present; an override that is invalid (the error mark
  at rest, the inline error in the details and the save bar's sentence); a row whose part is not in the active
  library (the mark and a `danger` border at rest, the id in error and "Pick another part" in the details); a part
  for another supply voltage (the mark "24 V DC supply" at rest and, in the open row, the sentence "SEL SEL-3555 takes 24 V DC; the station supply is 125 V DC. Checks warns."; M176, M183); 20 or more rows (the same model; the save bar never
  covers the last row).

### Panels
- **Header actions:** Undo, Reset to automatic, Add hand-written panel….
- **Board tab:** one column per generated panel, grouped in pairs
  (**Pair 1: panels 1 and 2**). Column header: panel name, side badge, a U meter
  and "21 of 32 U used · 11 U free". The rack shows each device as a block whose
  height follows its size in U, a gap for each blank plate (plates are not BOM
  rows), the free space, and the space kept free for expansion. A switch,
  firewall or patch panel is one block with its 1 U cable manager (Q32 default:
  cable managers count against the 32 U), so its height reads "1 U + 1 U cable
  manager" and the meter counts both. DIN-rail parts
  are counted under the column and take no rack space. Common devices (GPS,
  RTAC, I/O) sit in the same panels as the A and B units; there is no common
  column.
- **Select, move, pin, delete:** selecting a device shows its tag and an action bar above the racks (the same
  bar as on Panel layout, `components.md` "Rack"): Up 1 U and Down 1 U, "Move pair…", "Move this unit only…",
  **Pin here** or **Unpin**, **Open on Parts**, "Delete pair" (the design also had a **Keys** button; it is not built, `?` does its work). A device that has no
  partner shows "Move…" and "Delete". The partner of the selection is outlined.
  Dragging does the same as "Move pair…" and also sets the position; Alt+drag moves only the unit. A pair
  moves to panels (2n−1, 2n); a single A unit moves only to odd panels and a
  single B unit only to even ones. Pinned devices carry a pin icon, and
  "N pinned · M deleted" opens the list with Unpin and Restore. Full rules, the drag states and the
  keyboard are in [`editing.md`](editing.md) ("Panels board").
- **Not allowed:** while dragging, a column that cannot take the move shows a
  red border; on drop, a banner says why ("Panel 1 needs 34 U, only 32 U may be
  used. Nothing was changed."). A move never silently re-flows other devices.
  The move dialog lists every destination with the resulting U, and greys out
  the ones that do not fit with the reason.
- **Undo and reset:** every move or deletion is one undo step (toast Undo and
  Ctrl+Z). "Reset to automatic" asks for confirmation, states how many moves and
  deletions are removed, and can be undone.
- **Keyboard:** the one key map of both rack screens (`editing.md` "Racks: one component and one key map"): Enter
  or Space selects, Alt+arrows move, P pins, U unpins, O opens the row on Parts, Delete deletes (announced, with
  Undo), Ctrl+Z undoes, `?` shows the keys (the Keys and words dialog, on the racks' block). "Move…" opens the destination list.
- **List tab:** the panels as a table (sheet, cabinet, name, written by, side,
  rack space, status), including the hand-written ones.
- **Boundary:** the board only writes `layout.overrides` and `removed` and shows
  the result of `layout_preview`; the placement rules live in the engine.
  Overrides refer to equipment ids and pairs, not tags.
- **States:** no panels yet (link to Parts); errors in a panel; manual changes
  present.

### Panel editor
- **Header:** breadcrumb, cabinet name, cabinet number · kind · side, "Show in
  Workbook preview" (was "Preview BOM") and Save.
- **Generated panel:** a banner says the layout writes the devices. Devices (with an Origin
  column that marks pinned devices) is read-only; Enclosure, Port plans, Options and Document are
  editable, with their scope stated (shared by all generated panels, or this panel only).
  The YAML tab is labelled Generated and read-only. The banner links to Parts and the board.
- **Hand-written panel** (`manual_panels`, for example the WS console): the full
  editor, as in the first design. Devices: reorder handle, device, quantity,
  purpose, HWIO override, generated tag, remove; **Add device…** opens a dialog with the part picker (M181, #560; `editing.md` "Panel editor (v0.2)").
- **Mirror panel** (a panel file that says `mirror_of`, like the example's PSA Cabinet - 002; **built, M189, #573; no earlier design**): a banner says it mirrors another panel and links to it. **Options and Terminals are editable** (a value the mirror does not set reads "As PSA Cabinet - 001: 3"; one it sets has the badge "Own value" and
  the button "Use PSA Cabinet - 001's value"); Enclosure, Devices, Port plans and Document stay read-only. The words and rules: `editing.md` "Panel editor (v0.2)".
- **Tabs:** Enclosure (make,
  model, code, H × D × W, base frame, cable entry top, side or bottom, IP rating and colour (M75); on a generated panel also
  Kind, with *All generated panels* / *This panel only*, M50), Port plans (one section per row of the
  panel, each headed by its BOM tag, with a table and an "Engine result" footer; M96, see "Departures"), Options (spares, ventilation, diodes,
  main MCB override and the AC and DC spare ratings as derived values, socket, terminals, smoke
  detector, grounding busbars as checkboxes from the catalogue, Cabinet housekeeping (counts, heater,
  hygrostat, each breaker as a derived value, M56), Miscellaneous rows (one per line, printed last in
  group H as 1 Lot, M70), each override
  with a warning line; on a hand-written panel the Devices table has *Alarm on breaker trip*, and under each row
  its tag, type code and first number with the generated tag as placeholder (M59),
  and each Parts row with a branch MCB has the same switch, M58), Terminals (one row per group G
  strip: its block type, a select over the catalogue's types with the rule's type as default, and
  its quantity as a derived value with the rule and the spare terminals added; on a generated
  panel with *All generated panels* / *This panel only*, M57), Document (the register entry, and the
  panel's Notes, never printed, M70), `panels/<id>.yaml`.

### Library
- **Layout:** title with the library name, version and install date; header actions *Add device…* (primary),
  *Export…* and *Import…* (a menu: update package or CSV). Tabs *Devices*, *Catalogues*, *Review* and *Health*. A
  **pending bar** at the foot while there are unapplied edits (see [`editing.md`](editing.md), "Library
  editing").
- **Devices tab:** a toolbar (search over part id, make, model and function tags, category, data quality,
  "Has alternatives", "Assumed values", "List every part", count); a table of **Device**, **Supply**
  (with the rated power under it) and **Data** (the data-quality badge; only when the library carries a
  device database) beside a 400 px detail pane. A part that is not released carries a state badge beside
  its name: *Draft* (warning), *Reviewed* (info), *Obsolete* (bad). "Assumed values" keeps the parts whose
  power or inrush is assumed (ADR 0037).
  - **One row per device (M84, Q74, Q82).** The table opens on the originals, each alternative folded
    under its original (94 rows for 381 parts when built, psa-devices 1.17.0). The API names each
    alternative's original (`alternative_of`); the page only groups and filters.
  - **Device cell:** the part's make and model as its name (the model alone when it already starts with
    the make); a part with no make or no model (a cable or accessory known by its length) leads with
    its description, then the make or model in muted text (Q84 (a)). The library id is not in the
    table. Under it a muted line says what the part is for: a switch by its level ("EXT switch"), any
    other part by its category, then, for an alternative on a row of its own, its tier ("Low tier").
  - **Alternatives:** an original that has some says "3 alternatives" in a link button with a chevron
    (`aria-expanded`). Opening it lists them under the original, indented 24 px, by make and then
    tier (low, mid, high), each with its tier alone as the muted line. A search or filter that only an
    alternative matches shows its original open on the matching alternatives, with no toggle. The count
    reads "12 of 94 devices" (originals).
  - **List every part:** a flat list of every matching part, each its own row with its role and tier;
    the count reads "40 of 381 parts".
- **Plan N2 (M140; built in M166)** replaced the toolbar and the columns above with a search by every word, a Filters popover, sortable headings, a Ports column and a detail pane that becomes its own view on a narrow
  page: see "Library list: search, filters and sort" below, which is the list as built (the lines above it describe the older toolbar, which the list no longer has).
  page: see "Library list: search, filters and sort" below.
- **Review tab (M68):** the draft and reviewed parts, pending edits applied: part, state badge, missing
  sources, last change (date, who, note) and actions *Mark reviewed* (draft), *Send back…* (reviewed; a
  dialog asks what needs doing, saved as the part's note) and *Release*. Each action is a pending edit.
  A part added in the app (a new device, a copy or an alternative) or from a CSV row for a part the library does not have **arrives here as a draft** (plan N13, M149):
  it cannot reach a project as released until someone marks it reviewed and releases it. `editing.md` "Device editor" says what a copy leaves behind.
  Empty: "Nothing to review: every part is released or obsolete."
- **Health tab (M68):** a card per measure with its count and a disclosure listing the parts, each a link
  to the device editor: parts by state (with *Open Review*), obsolete and still used (where, from the
  projects on this PC; **since M178, #563, read from the *Where used* scan**, so a part only on a hand-written panel, in loose material or as a child is counted), assumed values, no alternative, MCB brands missing a rating of the default set,
  housekeeping roles a brand leaves empty that the default fills.
- **Detail pane:** headed by the part's name; under it what the part is for, for an alternative "Low
  tier alternative to <original's name>", then the library id in mono (the key projects and links use).
  Tabs *Overview* (it keeps the Part ID row, and after Category a **Function tags** row: the part's
  tags as read-only plain badges, the words search matches such as "24-port"; no row when the part
  has none; M81 open end, built on `feat/library-detail-tags`), *Datasheet*, *Alternatives* (the compact comparison list
  with *Use…* and *Compare in full*), and *Edit device* in the pane header. Review, Health and the
  Alternatives tab still lead with the id.
- **Detail pane and list, plan N19 (built, M168, #550).** Findings 15, 17 and 20 of the workflow review. **Built as designed (Ali, 2026-11-29; Q153 (1) (a)); the departures are under "Departures in the built app".** The pane reads its part by a call of its own
  (`library_part_figures`, 19 KB and 13 ms; the trimmed `library_overview` is 6 KB, down from 1,332 KB), so the Library opens about twice as fast (about 590 ms to about 300 ms in Edge) and selecting a part is one short round trip. The Overview tab reads, top to bottom:
  1. **Figures the engine uses** (`components.md`): rated power, supply, input range, inrush, mounting, ports by speed and medium, fibre cores and temperature, each with the
     source badge and reference the record cites, from the model's `sources` (ADR 0037). It replaces the Supply, Power and Rated power rows of the key-value list.
  2. **Where used** (`components.md`): one line ("Used in 3 substations of 2 projects.") and *Show where*, which lists the projects and substations across every project Home lists, each use a
     link that opens that substation at the place. It is a section, not a fourth tab, because four tabs do not fit the 400 px pane.
  3. **Identity**: the key-value list that was there (Part ID, make, model, ordering code, category, function tags, tag, branch MCB).
  The list's **Data** column keeps the data-quality badge and adds the Assumed mark ("Assumed", the figures in its tooltip) beside it when a sized figure is assumed, so a part whose power is assumed no longer
  reads only "Confirmed" (finding 20). **This one line is built** (M166, with the list; its tooltip was a general sentence and has named the figures since M168: "Assumed: ports"). The two systems stay two (the device database's grade of the record, the model's source of a figure); plan L9 joins them. The Datasheet tab and its "Sources" list are the
  device-database record's and are unchanged. The part picker's tags are also the Library filters of plan N2 (`components.md` "Part picker").
- **Catalogues tab:** a segmented switch (MCBs, Aux contacts, Terminal blocks, Busbars, Housekeeping); brand
  tabs with a *Default* badge, *Make default*, *Add brand…*; an editable table with *Add row* and per-row
  remove. Housekeeping is a role table with *Change…*.
- **Behaviour:** selecting a row fills the pane; the arrow keys move the selection when the table has focus.
  Every edit becomes a pending entry. Nothing is written to the installed version.
- **States:** no library installed (banner with an "Import…" action); no match (empty row); no datasheet or
  alternatives recorded (sentence in the pane); pending set empty (no bar). **N19 (built):** a figure the part lacks reads "Not given" on its row (for a powered part: its input range, inrush and mounting; `components.md` "Figures the engine uses"), one set without a source "No source", one that repeats the source above "Same source as rated power"; Where used while it reads ("Reading 5 substations in 3 projects…"), with nothing
  ("No project on this PC uses this part."), brought by another part only, and with a substation that could not be read.

### Part picking everywhere (plan N19; built on Parts, M168, and on every other place by M188)

**Built on Parts (M168, #548); rows 4 to 9 below were moved onto it in M178, M181, M182, M184, M187 and M188 (#563, #560, #558, #569, #570, #572): every row is built and none is left.** The table's "Today" column is what each place was before M168; `components.md` "Part picker › Where it is used" says what each place reads and
whether the picker opens with the dialog, from the code at M191. The picker lives in `picker.js` since M183. Finding 19 of the workflow review: ten places pick a part, each its own way, and the ones outside Parts show ids and no state. The design
is one **part picker** (`components.md` "Part picker"): a part field in every place, one popover behind it. Read from `origin/main` at `7caa16d`; M130 to M132 had
already put make and model on the part names of Parts, the panel editor and Panel layout, so what is left is the list, the search, the marks and the reasons.

| # | Where | Today | With the picker | Owner |
| --- | --- | --- | --- | --- |
| 1 | Parts, the part of every row | a select (12 parts or fewer) or the Device picker with *Search all parts*; no state, no assumed mark | the part field; the row's rule; the group of parts not offered, with reasons | `parts-network` |
| 2 | Parts › *Add a device* | a dialog with a select of the category's list | the dialog's part field, open with the dialog | `parts-network` |
| 3 | Parts › the SFP selects and the accessory select | native selects named by make and model | part fields with their own rule ("SFPs for 1G multi-mode"); the first option "Automatic: Siemens SFP991-1" | `parts-network` |
| 4 | Panel editor › *Add device* on a hand-written panel | a select grouped by category | the part field over every part, with the Category chips | `panel-detailing` |
| 5 | Panels › *Add hand-written panel…* › First device | a select grouped by category, "id · label" | the part field over every part | `panel-layout` |
| 6 | Loose material › *Add from library…* | a radio list of 40 at most, the id first | the part field; Quantity, Designation and Fed from stay | `lead` |
| 7 | Spares › *Add a spare item* | a select of all parts, "id: description", no search | the part field, first option "Free text (no library part)" | `issue-outputs` |
| 8 | Library › *Add device…* › Start from | a select of "A copy of <id>" | the part field, first option "A blank device" | `library-parts` |
| 9 | Library › Device editor › Parts it brings; Catalogues › Housekeeping | a text input with a datalist of ids; a select of raw ids | the part field (Housekeeping: first option "None" for the optional roles) | `library-parts` |
| 10 | Library › Alternatives and *Use this instead* | a list that leads with the id | the same **row** (name, facts, marks, delta chips). *Use…* then picks the substation's rows, as built; it is not a part field | `library-parts` |

**What the builders need from each other.**

- **`library-parts`** owns the tags and the Library, so it supplies what the picker only displays: (1) the **tag groups** of M101 (each tag with its group, so the picker draws chips without
  grouping text itself); (2) the figures of one part for the pane (`library_part_figures`, a call per selected part, kept out of the overview payload that C3 is trimming); (3) the usage of every part
  across the projects Home lists (`library_part_usage`, one scan per visit, reused by Health); (4) the Library filters of N2 built from the same chips. It needs from `parts-network`: the picker
  component, before it swaps its three call sites (rows 8 to 10), and a way to open a Parts row by its id after the substation has switched ("Go to the row" is built; it must work from another screen).
- **`parts-network`** owns the picker and `parts.py`: (1) the part field and the popover as one script that every owner calls (`App.partField(id, config)`; the home of the file is the lead's
  to give, since `index.html` and `ui.js` are shared); (2) `parts.option()` extended with the facts, the marks, the role, the ordering code and the tags, which it takes from the library
  part, not from rules of its own; (3) the parts a row does not offer, each with its reason, from the same function that decides what a row offers (`row_choices`); (4) its own call sites
  (rows 1 to 3) and the row numbering of "Names of rows". It needs from `library-parts`: the tag groups and the state and source of a part, the day they exist; until then the picker works with no chips.
- **The other owners** (`panel-detailing`, `panel-layout`, `issue-outputs`, the lead) each swap one call site in a small change once the picker exists. None needs the other two.
- **Order:** `library-parts` tags and figures and `parts-network` picker can go at once; the pane's Where used needs the usage scan only; the call-site swaps follow the picker.

**What the API returns for the picker** (one list per field; the UI adds no rule): per part `part_id`, `make`, `model`, `role`, `ordering_code`, `facts` (strings), `tags` (each with its group),
`marks` (each `kind` and text and tooltip), `current`; per part not offered also `reason`; per list `rule` (the sentence), the library name and version, and which categories it spans.

### Library list: search, filters and sort (plan N2, M140; built in M166)

**Built as designed (Ali, 2026-11-29)**, in `screens-library.js`, with the reply of a new call, `library_list`; the departures are listed under "Departures in the built app". It answers workflow findings 13 and 15, UI critique 31 and
conflict C3 of the gap-closure list, and it replaced the Devices toolbar and columns described under "Library" above. Prototype: **Prototype states ▸
Library list (N2, proposed)** (its label is the prototype's, which is not changed), which runs on every part of psa-devices 1.28.0 (417 parts, 113 of them originals) with the strings the library really holds.

**What was wrong before M166.** The search matches the part id, make, model and tags as one substring, so "moxa 24-port" finds nothing and an ordering code from a
quotation finds nothing; the filters are category, data quality, "Has alternatives" and "Assumed values", so a client's specification ("24 port, fibre, -40 °C,
125 V DC") means opening parts one by one; no column sorts; and `library_overview` sends 1.1 MB (43 fields of every part plus every device record) for a list that
shows about ten of them.

#### What the list does

1. **Search** is the one behaviour the part picker shares (`components.md` "Part search"): every word must match, in the make, model, ordering code, part id,
   description, role or tags, ignoring case, spaces, dashes and dots. A part found only by its ordering code, part id or description says so on a line under its name
   ("Code 6GK6222-6AB00"). The box is 400 px, with the picker's placeholder.
2. **Filters** sit behind one **Filters** button in the toolbar (`components.md` "Library filters"); what is on shows as removable chips under the toolbar, with *Clear
   filters*. The Category select stays in the toolbar. *List every part* stays. Data quality, *Has alternatives* and *Assumed values* move into the Filters popover.
3. **Sortable columns**: Device, Ports, Supply and Data, from the column heading (`components.md` "Sortable column heading"). The default is the **library's own order**, with no
   column marked; it is kept while the person is on the screen and on other screens, and it is not saved to disk.
4. **The detail pane** is unchanged except below a page width of 944 px, where it is a second view (below).

#### The columns

| Column | Line 1 | Line 2 (muted, 12 px) | Sorts by | Width |
| --- | --- | --- | --- | --- |
| **Device** | make and model as built (the description leads for a part with neither), the state badge | role, tier, mounting and temperature, joined by " · ": "L2 switch · 1 U · −40 to 85 °C"; an alternative row says its tier instead of its role; then the alternatives toggle as built; then, when a search matched hidden text, "Code …", "Part ID …" or the description | make, then model, natural order ("A to Z") | the rest |
| **Ports** | the total, "28 ports" (an SFP, which has no total, shows its one group) | the port groups, "24 × 100M MM, 4 × 1G SFP", at most two lines, the full text in its tooltip | the total, fewest first | 132 px |
| **Supply** | "125 V DC" | "77 W · dual feed" | the voltage, lowest first (DC and AC in one order by number) | 96 px |
| **Data** | the data-quality badge as built | the Assumed mark of plan N19 under it | the grade, weakest first | 104 px |

A part that states nothing for a column leaves its cell empty (the Supply cell shows a dash; the Ports cell says "No ports" to a screen reader) and **sorts last in both
directions**, so the parts that state the figure are always on top. Rows are two or three lines high (51 to 76 px at 1280 px); a table that holds this much per row has no
fixed row height. Alternatives stay under their original, by make then tier, whatever the sort: **a sort orders the originals** (or every part with *List every part*).

#### The filters, by group

Each filter reads the part's **own fields**, never its tags (the table gives the field and the rule). A part added in the app has no built tags, and the filters treat
it exactly as a shipped part; the only thing it lacks is the tag words in the search, and the port count word ("28-port") is read from its ports (`components.md` "Part search").
Counts are the parts of the shipped library in 1.28.0, for the whole list with nothing else on; the tags column shows the M101 tag the same fact carries, and the counts agree.

| Group | Chips | Field and rule | Parts | Tag it matches (M101) |
| --- | --- | --- | --- | --- |
| **Level** | L1, L2, EXT (L3 when a part has it) | `purdue_level` equals the chip. A part with no level is left out | 9 · 45 · 22 | "L1 switch", "L2 switch", "EXT switch" on switches only; the field covers firewalls, RTACs, clocks, workstations and gateways too |
| **Supply** | 24 V DC, 48 V DC, 125 V DC, 230 V AC (each value the library has) | `supply_type` and `voltage_v` together equal the chip. Several chips add (or) | 9 · 1 · 67 · 45 | "24 V DC", "48 V DC", "125 V DC", "230 V AC" |
| **Also: Dual feed** | Dual feed | `power_supplies` is 2 | 49 | "dual feed" |
| **Also: Rated to −40 °C** | Rated to −40 °C | `operating_temp_c.min` is −40 or lower. A part that states no range (349 of 417) is left out | 42 | "-40 °C" |
| **Also: Rack-mount** | Rack-mount | `height_u` is 1 or more | 85 | "rack" |
| **Ports, at least** | a number field, "e.g. 24" | `port_total` is at least the number. Counts every port, SFP slots included, as the "N-port" tag does; none on an SFP | 29 at 24 | "N-port" |
| **Port speed** | 100M, 1G, 2.5G, 5G, 10G, 25G | a port group has this speed. Several chips add (or) | 29 · 64 · 2 · 2 · 23 · 4 | the first word of "1G SFP", "100M MM"… |
| **Port medium** | RJ45, MM, SM, SFP | a port group has this medium; SFP is a cage (`kind` is `sfp_slot`). Several chips add (or) | 36 · 36 · 19 · 39 | the last word of the same tags |
| **Data quality** | Any, Confirmed, Partial, Unverified (a select) | `verified` equals it, as built | | |
| **Has alternatives**, **Assumed values** | checkboxes | `has_alternatives`, `assumed`, as built | | |

- **Across groups the filters narrow (and); inside Level, Supply, Port speed and Port medium they add (or).** The three "Also" chips are separate yes-or-no filters, so
  "125 V DC" and "Dual feed" means a 125 V part with two feeds. (The picker's Supply group put "Dual supply" among the voltages, which reads as "or"; `components.md` says
  where it changes.)
- **Port speed and medium mean one port group that has both.** With 1G and MM on, a part qualifies only if one group is 1G and multi-mode (15 parts, the same as the
  tag "1G MM"); a part with 1G copper and 100M fibre does not. The picker's single "1G MM" chip is the same filter with one choice in each group.
- **Why no DIN-rail chip.** 298 parts state a height of 0, among them every cable and the software, so "DIN rail" would list parts that are not mounted at all; 34 state none.
  The Mounting filter is the one fact the data supports, "takes 1 U or more".
- **Why no voltage-range filter.** `input_v_min` and `input_v_max` are stated on 83 of 417 parts; a filter on "takes 125 V" would list 83 parts and call the other 334 wrong.
  The range is shown in the pane's figures (plan N19) and read by the supply check.
- **What a filter leaves out.** A part that does not state the figure is not listed by that filter. The popover says so once ("A filter lists only the parts that state the
  figure…"), and so does a list that comes up empty.
- **Counts** on a chip are the parts the list would show if that chip were the only one on in its group, with every other filter and the search applied. A chip whose count is 0
  stays where it is, dashed and muted, and does nothing (`aria-disabled`); chips do not appear and disappear, so the popover does not rearrange itself under the pointer. (The
  picker hides a chip that cannot narrow the list: its popover is small, and its chips are few.)

#### Where it sits, and the states

- **Toolbar** (one row at 1280 px): Search (400 px), Category (180 px), **Filters** (with the number of filters on in a cobalt count, `aria-label` "Filters, 3 on"), *List every part*, then the count
  at the right ("12 of 113 devices"; "40 of 417 parts" with *List every part*). At 960 px it wraps to two rows and the count stays at the right of the second.
- **The Filters popover** opens under the toolbar, left-aligned with the page, 640 px wide (the page's width when that is less), at most 520 px high (and 140 px less than the window
  is high), scrolling inside. Top to bottom: a header ("Filters", close); the groups, one row each with its label at the left and its chips; one muted sentence; a foot with the live
  count ("**31** parts match, 12 devices listed"), *Clear all* and the primary button **Show 31 parts**. It applies as you press; nothing waits for a button. A press outside closes it. It opens with
  the focus on the first chip, scrolls itself into view, and Esc returns the focus to the Filters button.
- **Active filters** are chips under the toolbar, one per value ("Supply: 125 V DC", "Rated to −40 °C", "At least 24 ports", "Category: Network switch", "Data: Partial"), each with an x that removes
  it (`aria-label` "Remove the filter Supply: 125 V DC"), then the link *Clear filters*. The row is not drawn when nothing is on. The search text is not a chip: it has its own box, and *Clear filters* leaves it.
- **No match.** One row: "**No part matches "rst" with Speed: 25G, Medium: RJ45.**", a muted sentence ("A filter leaves out the parts that do not state its figure. Check the spelling, or search by
  make, model, ordering code or a figure such as 24-port or 125 V DC."; the first half only when a figure filter is on) and the two recoveries that apply: *Clear the filters*, *Clear the search*.
- **No library, no devices, could not read:** as built.
- **The table's foot** says what the order is: "In the library's order. Select a column heading to sort." or "Sorted by ports, most ports first. *Back to the library's order*".

#### Sort: how it is shown, announced and kept

| | |
| --- | --- |
| Press a heading | First press ascending (the first phrase in the table above: "fewest ports first"), second descending, third back to the library's order. Another heading starts at ascending |
| Shown | the heading's `th` carries `aria-sort` (`ascending`, `descending`, otherwise `none`); its button shows a chevron in the action colour and the heading turns heading-colour; an unsorted heading shows the muted two-arrow icon; the table's foot says it in words |
| Announced | a polite status line says "Sorted by ports, most ports first." or "In the library's order."; the heading's button has a hidden suffix that says ", sorted ascending. Press to reverse" or ", not sorted. Press to sort" |
| Focus | stays on the heading's button |
| Ties | keep the library's order |
| Kept | the sort, the filters, the search, *List every part*, the open alternatives and the selected part live in the page's state for the session: they survive leaving the Library for another screen and coming back, and the selected row is scrolled into view on return. They are not written to disk and not part of any project file |

#### Widths: 1280 × 720 and 960 × 540 (measured in the prototype with `getBoundingClientRect`)

- **1280 px window** (page 1000 px wide): the table is 576 px and the pane 400 px. Device gets 242 px, Ports 132, Supply 96, Data 104. No cell is clipped; the longest port line is cut to two lines with
  its tooltip.
- **Below a page width of 944 px** (a window of about 1230 px or less, and every 960 px window: page 680 px) the list takes the full width and **the pane becomes its own view**: selecting a row (click, Enter, Space)
  replaces the list with the pane under a **Back to the list** button; Esc or the button returns, with the focus on the row and the row in view. The toolbar, the filters and the sort wait where they were. The
  rule is a container query on the list's own width, not on the window's, so the 125% and 150% Windows scalings of plan G7 follow it. Why not a drawer: it hides the list and takes focus management; why not stacking
  the pane under the list: the selected part is then below a scroll.
- **960 × 540**: the page header, the tabs and the toolbar take the first 290 px, so the list starts below the fold and the page scrolls (as every Library page does there). The Filters popover scrolls itself into view and
  its body scrolls inside at 400 px high or less. The table at 680 px gives Device 346 px.

#### Keyboard

| Key | Does |
| --- | --- |
| Tab | search, Category, Filters, *List every part*, the active chips, the column headings, then the table (one tab stop per row, as built), then the pane |
| Enter, Space | on Filters: opens or closes it; on a heading: sorts; on a row: selects it (a second view on a narrow page); on a chip: turns it on or off |
| ↑ ↓, Home, End | on a row: the previous, next, first or last row |
| ← → | in the popover: between the chips of a group (one tab stop per group); Tab goes to the next group |
| Esc | in the popover: closes it and returns to Filters; in the narrow pane: back to the list |

#### The list's field set (conflict C3)

The reply holds exactly these fields and no others; the order of the reply is the library's order. **Built: a new call, `library_list`, carries them** (the design had them trimmed out of `library_overview`, which also
carries the library facts, the catalogues and every device record). The pane reads the rest for the selected part with `library_device`, which exists.

| # | Field | Type | Shown | Searched | Filters | Sorts |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `part_id` | text | "Part ID …" line when found only by it; the row's key | yes | | |
| 2 | `make` | text or null | Device name | yes | | Device |
| 3 | `model` | text or null | Device name | yes | | Device |
| 4 | `ordering_code` | text or null | "Code …" line when found only by it | yes | | |
| 5 | `description` | text, `{placeholders}` removed | Device name for a part with no make or model | yes | | |
| 6 | `category` | enum | role ("Patch panel"); Category select | yes (its words) | Category | |
| 7 | `purdue_level` | L1, L2, EXT, L3 or null | role of a switch ("L2 switch") | yes ("L2") | Level | |
| 8 | `tier` | low, mid, high or null | "Low tier" | no | | alternatives' order |
| 9 | `original` | part id or null | folds an alternative under its original (today `alternative_of`) | no | | |
| 10 | `state` | draft, reviewed, released, obsolete | state badge | no | | |
| 11 | `tags` | list of text | no | yes | | |
| 12 | `supply_type` | VDC, VAC or null | Supply | no | Supply | Supply |
| 13 | `voltage_v` | whole number or null | Supply | no | Supply | Supply |
| 14 | `power_supplies` | 0, 1, 2 | "dual feed" | no | Also: Dual feed | |
| 15 | `unit_power_w` | number or null | Supply, line 2 | no | | |
| 16 | `ports` | list of `count`, `speed`, `media`, `kind` | Ports, line 2 | no | Port speed, Port medium | |
| 17 | `port_total` | whole number or null (none on an SFP) | Ports, line 1 | yes, as "28-port" | Ports, at least | Ports |
| 18 | `height_u` | whole number or null | "1 U" in the Device line 2 | no | Also: Rack-mount | |
| 19 | `operating_temp_c` | `min`, `max` or null | "−40 to 85 °C" in the Device line 2 | no | Also: Rated to −40 °C | |
| 20 | `verified` | confirmed, partial, unverified or null | Data | no | Data quality | Data |
| 21 | `has_alternatives` | true or false | no | no | Has alternatives | |
| 22 | `assumed` | true or false | the Assumed mark | no | Assumed values | |

- **22 fields, against 43 and the device records.** On the prototype's data (every part of 1.28.0) the 417 parts are about 225 KB of compact JSON, a fifth of 1.1 MB. **Measured on the built reply** (psa-devices 1.31.0): 226 KB in 24 ms, and the list draws in 14 ms for the tree and 36 ms for every part, in Edge. **The older overview reply (1.33 MB) is still loaded as well, because the detail pane reads it; it is trimmed when N19 moves the pane onto calls per part (M168).**
- **`port_total` is the API's number**, the one the "N-port" tag carries, so the UI sums nothing. **`description`** loses each `{placeholder}` and the spaces round it; what is left around it ("for", "LAN-") is harmless for search
  and is shown only for a part with no make and no model.
- **Not in the list, read for the selected part:** the figures with their sources, where used, the datasheet, the alternatives, `tag_type`, `min_branch_mcb_a`, `hwio_points`, the children and every `sources` entry.
- **Not stored:** the chips' counts and the rows' text; the page computes them from the fields. It applies no rule of the library's to them: a filter compares a stated figure with a number the person pressed.

#### What `library-parts` and others need

- **`library-parts`:** the trimmed reply above and `library_device` for the pane; the filters, the active row, the sortable headings, the narrow layout and the kept state in `screens-library.js`; the shared search function
  (`components.md` "Part search") written once and called by the picker; tests: the reply's keys are exactly the table's 22; a part with no `tags` is filtered by its fields; every word must match; the sort puts parts that state nothing last
  in both directions; the counts agree with the filtered list; the narrow layout at 944 px.
- **`parts-network`:** calls the same search function from the picker (the search paragraph changes there, `components.md`).
- **Order:** N4 (the cache) first, as the plan says; the trim goes with this change, not before it.
- **State after M166, and after M168:** `library-parts` built its side (the reply, the filters, the sort, the narrow layout, the kept state, the search as `App.partFind`, the registered keys). **`parts-network`'s part picker calls `App.partFind` since M168**, and the overview reply is trimmed (6 KB; the pane reads each part by `library_part_figures`).

### Device editor
- **Route:** `#/library/device/<part id>`, or the same page for a new device. Breadcrumb Library › part id.
- **Plan N12 (M140; built in M167, #546):** seven fields the editor lacked (`input_v_min`, `input_v_max`, `inrush_ms`, `tag_pattern`, `media`, `length_m`, `note`), each placed beside its neighbours: see `editing.md` "Field inventory ›
  Library › Device editor, the seven fields of plan N12".
- **Layout:** title (part id), make and model, header actions *Copy as alternative…* and *Delete…*; an
  "in use" banner (**since M184, #569 it counts every project, with a *Show where* button**; `editing.md` "Device editor"); tabs *Identity*, *Electrical*, *Ports and mounting*, *Parts it brings*, *Datasheet*,
  *Alternatives*. Field list in `editing.md`. It is a form: save bar "Save device", Ctrl+S, leave dialog.
- **Alternatives tab:** the alternative group key and the full comparison list (tier, part, make, power,
  inrush, ports, height, data quality, *Use…*) with delta chips; *Add alternative…*; empty state when none.
- **States:** new device (part id editable, "new device" subtitle), device in use, device not found,
  duplicate part id on creation (toast and the field marked).

### Review library changes
- **Route:** `#/library/review`. Counts (added, changed, removed), the diff list grouped by kind, the new
  version it creates and the one it replaces, a note, and *Apply and activate 1.4.0+local.1*. Empty state
  when nothing is pending. After applying: toast, the top bar and sidebar show the new version, and
  Installed versions lists it as a local version.

### Import a spreadsheet (CSV)
- **Route:** `#/library/csv`; steps choose, review, done as in `editing.md`. The review shows file facts,
  checks, rows with a problem (table, row, column, message), what changes, and a sticky action bar
  "Add N valid rows to pending changes" and "Choose a different file".

### Import update and installed versions
- **Tabs:** *Import package* and *Installed versions*.
- **Import flow:** (1) choose: drop zone and "Choose package…"; (2) review: the
  package facts (file, size, library, version against active, schema, needs app,
  built), release notes, a verification checklist (checksums, schema version,
  app version, signature status), and "What changes" (badges for added,
  changed, removed, catalogues, device-database files, then the diff list); a
  sticky action bar with "Import and activate x.y.z" and "Choose a different
  package"; (3) installing: progress bar; (4) done: success banner, "previous
  version kept", and an info banner about projects built with the old version.
- **Refusals** (each shows a red banner naming the problem and what to do, and
  the primary action is disabled): older than installed (can be forced with an
  explicit "Install anyway (downgrade)" checkbox); checksum mismatch (nothing
  installed, no override); needs a newer app or schema (no override); same
  version (offers "Reinstall anyway").
- **Installed versions:** table (version, released, notes, projects built with
  it, state) with "Make active" on non-active versions, which opens a confirm
  dialog. Making a version active never edits project files.

### Spares (plan M64)
Per substation, under Loose material in the rail.
- **Layout:** the policy from the design basis in the lede with *Edit the policy* (Settings, Design basis)
  and *Add item…*; a table of the Spare Parts sheet's lines: S.No, description, installed, spare (an
  input), make, model, ordering code, basis, then *Reset* on a line set by hand and *Leave out*; an
  added item has *Remove*. Lines left out are listed under the table with *Put back*.
- **The policy sentence and the catalogue lines (M171 and M175, ADR 0047, accepted by Ali 2026-11-29).** The lede names every kind and family the policy ticks, each with its percentage: "Policy from the design basis: sfp 10%, MCBs 10%, terminal blocks 5%, rounded up, at least 1 per part."
  (families are worded "MCBs", "auxiliary contacts" and "terminal blocks"; with none ticked: "The design basis has no spares policy, so only the lines you set or add are listed."). A ticked family adds **one line per MCB rating or terminal block type**, each
  the percentage of its installed quantity, rounded up, never below the policy's minimum; it is set by hand, left out and reset like any line ("set to 12 (rule gives 8)"). A line shows the Summary BOM's description ("2A, 2P MCB For Fan-1 and TH-1"). Grounding busbars are not a family: they stay an extra
  typed on this page. The three rows that set the families are on Settings › Design basis › Spare parts (`editing.md` field inventory).
- **The page reads its list again after a save elsewhere (M175).** It used to read the list once and keep it until a reload, so after the policy was saved on Settings it still showed the old one. Leaving the page drops what it read, so coming back reads it again. *Not seen in Edge by anyone* (the PR's note).
- **Behaviour:** each edit writes one field at once (`spares_list.items`, `excluded`, `extra`), so
  there is no save bar. Typing a spare quantity sets it by hand ("Set by hand", basis "set to n (rule
  gives m)"); *Reset* gives the policy's back. *Add item…* takes a library part or a description and
  a quantity (**the part is the part picker since M182, #558: open with the dialog, "Free text (no library part)" first, then "As ordered on Parts", then "Library parts"**; what the dialog writes and its two refusals are unchanged). A line *left out* is listed under the table **by name** (make and model, else its description), never by its ordering code
  or key, and the library part select names a part by make and model (M143, N11.30 and N11.31). *Remove* and *Leave out* use the
  row-delete button style of the other tables.
- **States:** reading ("Reading the spares list…"); **could not read** (the failure block, title "Could not read the spares list", with
  Retry and Open Checks; `components.md` "Failure block"; M148); **the engine stopped** (a `bad` banner "Nothing to show. The spares list stopped
  inside the app. Nothing was changed." with the engine's own sentence under it and *Open checks* and *Copy details*; the rule and its reason are in
  `states.md` section 7.1); errors in the input files (the page says how many and sends to Checks); no spares yet.

### Checks
Per substation. Problems in the project files (register, defaults) appear here
too, as Errors of every substation, and their "Go to the field" opens the project page. The words,
colours and icons are in [`states.md`](states.md); this section says what is on the page.
- **Layout:** a **readiness line** (one banner; red "N errors block the build", red "N checks failed.
  Do not issue", info "N checks skipped", green "Ready", info "Not checked yet"; with a Go to Build or
  Run the checks action), the filter chips (All, Errors, Failed, Warnings, Skipped, Accepted, Passed),
  and **one table** headed Checks: State (badge and consequence), Item (what is checked, then where, by
  name), What it found (the message and the recovery), Action. The table is ordered Error, Failed,
  Warning, Skipped, Not checked; Passed rows are folded under the Passed chip. No `file:line`, key or
  panel id is shown. While design values are assumed (plan N8) the first Warning row is "Design basis not
  confirmed: 4 values are assumed." with *Go to Design basis* (`states.md` section 6.5).
- **Behaviour:** the checks run when the substation opens, after every successful save and on "Run
  checks again" (a busy button, then a toast "Checks finished"). While errors exist the checks that
  cannot run are one Not checked row with the reason. A run that fails shows the failure block
  ("Checks could not run", `components.md`). **A run the engine stopped** (the call worked, the engine said no) is one Not checked row, Item
  "Engine checks": "The checks stopped inside the app. Nothing was changed.", the engine's own sentence under it as a muted line (it often names
  what to fix) and *Copy details* in the Action cell (`states.md` section 7.1). The Item's first line is medium weight, the second muted.
- **Accepted warnings (ADR 0036):** a Warning has **Accept…**, a dialog
  with a reason and an optional name, saved to `checks.accepted:`. The row then
  shows **Accepted** with its reason and no longer counts as open. Failures
  and errors can't be accepted. *Unused acceptances* lists those no warning matches any
  more, each with **Remove**.

### Workbook preview (was Preview)
- **Layout:** title, a banner when the last load had errors, sheet tabs (one
  Sheet per panel, then **Loose Material (n)** when the substation has loose material, then **Nameplates (n)** when some panel has plates, then Power Consumption, Heat Dissipation, Heat Calculations, then **Summary BOM (n)** when included, ADR 0035, then **Spare Parts (n)** when the policy or the edits give a line, plan M64, then **Revision History** when it has rows, ADR 0036),
  then the sheet.
- **BOM sheet:** group chips A to H with counts, a row filter, a switch for the
  hidden HWIO column (the revised-cells switch was dropped, see *Departures in
  the built app*); the sheet title block (cabinet number,
  substation and cabinet name); the table with a preview-only Grp column, SR.NO,
  designation, description, quantity, make, model, ordering code. Parent tags
  span their child rows and the empty separator rows between groups E to H are
  shown, as in the workbook. A footer gives the row count and the panel HWIO
  total.
- **Loose Material sheet:** the panel BOM layout without group chips: the grey title block, then SR.NO, tag,
  description, quantity, make, model and ordering code; an item's children follow it. A line says which
  document the header comes from, with *Edit the list*.
- **Nameplates sheet (ADR 0026):** S.No, panel (cabinet number), plate text in mono and device, one row per
  plate in each panel's row order, with the plate count under the table.
- **Calculation sheets:** Power: headline metrics and block tables with totals
  including the 25% margin. Heat Dissipation: per-device W and BTU/h. Heat
  Calculations: forced-ventilation table with line-up check, natural-convection
  metrics and the resulting recommendation.
- **Behaviour:** read-only. Filters change the view only.

### Panel layout (M22; was Device preview)

Part picking design §6. "Will this build the way I expect?" answered before the workbook is
written. Reached from Parts (**Show panel layout**) and the rail. Read-only except for dragging on the
front view. The Workbook preview (above) is unchanged.

- **Layout:** title and lede, then the box **"If the panels were laid out automatically"** (the trial
  layout's errors and warnings as "Would be an error" and "Would be a warning" rows, each with **Go to
  the row**, which opens the Parts row; not a red banner, not called the checks; `states.md` section 6.4),
  then a
  **panel strip**: one front view per panel (`components.md` "Rack
  elevation"), side by side and scrolling sideways when they do not fit. Under it, the **device table**,
  one row per unit: device, part, BOM part number, panel, U position, watts, supply, PS1 MCB (tag and
  rating), PS2 MCB (tag and rating), terminal strip. Overridden values carry the override marker.
- **Linked selection:** clicking a unit on a front view selects its table row and scrolls it into view;
  clicking a row selects the unit. A panel's name opens that panel's editor, as on the board; the
  filter chips above the table (All panels, then one per panel) filter it.
- **Dragging** on a front view follows the board's contract (`editing.md` "Drag and drop contract"):
  to another panel or another U; Alt moves one unit of a pair; the target is checked live; a drop
  writes a pin. A KVM or console dropped away from waist height is allowed and marked "Pinned away
  from waist height".
- **Flags** (design §7.3): a unit whose MCB is at the 2 A minimum, or whose watts are 0, shows a
  warning marker in its row with the reason in the tooltip and the accessible name. A one-line legend
  above the table says what the warning marker and the override dot mean. A pinned unit's U cell
  reads "Pinned" in words.
- **Marks and names on a unit (design rulings, M135).** A selected unit carries the `check` icon before its name; a KVM or console at waist height carries the
  `waist` glyph (a short dashed rule), never a check (`components.md` "Rack", "Two marks, two meanings"). A unit is named by its row's label as Parts shows it, and a row with
  several units adds "(1 of 2)" after it (`components.md` "Part row", "Names of rows").
- **Keyboard:** the same key map as the Panels board (`editing.md` "Racks: one component and one key map"); the
  selection bar is above the front views and offers the board's actions (Up 1 U, Down 1 U, Move…, Pin here or
  Unpin, Open on Parts, Delete). Plain arrow keys no longer move a unit.
- **States:** clean; warnings; a panel that overflows (an error banner above the front views with the
  trial layout's sentence and the fix, and the panel's count in red, "35 of 32 U used"; units are
  never drawn outside the rack); a KVM that cannot sit at waist height (the same banner, the KVM drawn
  where it landed); an engine error (no front views or table, one banner naming the row and the
  library version, with **Go to the row**); unsaved changes on Parts (a banner says the preview shows
  the saved parts; the header's **Back to Parts** is the only way back).

### Build
- **Layout:** two columns. Left: file name (from the pattern), save folder,
  **two groups of switches** (`states.md` section 5.5, polish N17.8): *Optional sheets*, "Saved with this substation: every build includes these" (Summary BOM,
  Notes, IED Schedule; each writes `output.include` at once (ADR 0035) and a toast says so), and *This build*, "This build only: not remembered" (highlight changes since the previous issue with a file picker; open when written),
  the two Build buttons, each with a note that says what it does, and the result area. Right: what the
  workbook contains (the Loose Material sheet only when it will be written), library, project revision and warning count.
- **Status lines (`states.md` sections 5.5 and 6.1):** a **readiness line** (red "N errors block the
  build", red "N checks failed. Do not issue", info "N checks skipped", info "Not checked yet") and an
  **issue line** (the register's rev, the last issue and whether the substation was edited since; **built, M182, #558: while design values are assumed it ends "… 2 design values are still assumed." or "1 design value is still assumed.", and the *Build as issued…* dialog repeats it above Description; it informs and blocks nothing**).
  The buttons read **Build a draft** and **Build as issued…** (G11; with decision D2 (a) the draft is
  primary); the last result clears when an input changes.
- **States:** blocked (errors: red banner; both buttons disabled and described by that banner, no second sentence beside them: `states.md` section 5.5);
  ready; building (button busy, four named steps with a progress bar);
  success ("Draft written." or "Rev B issued.": path, size, sheet count, Open workbook primary, Show in
  folder, Export PDF…, Export summary as CSV, and a short check report); a **build with failed checks**
  (red "Written with N failed checks. Do not issue.", the failures listed first, the workbook not
  opened by itself); failed because the file is open in Excel (red banner,
  "Try again", "Save as new name"). An existing file with the same name asks
  for confirmation in a dialog before it is replaced.
- **Recorded issues (ADR 0036):** **Build as issued…** beside Build asks for a
  description, builds, then records the register's rev, unless a check failed.
  It is disabled with the reason when that rev is already recorded ("Rev B is already issued. Start the next
  revision to issue again."; it read "… Change the revision in the register to issue again." before M170). With no
  previous issue chosen, the build compares with the last recorded issue; the
  options say which, or warn when its file is missing or changed.
- **Start the next revision (plan N15, M170; built, no design before it):** while the register's revision is already
  issued, a second action, **Start the next revision…**, sits beside the two Build buttons with its own note. Its
  dialog lists each document of the substation with its revision and date now and the new revision, and asks one new
  issue date; confirming writes them all in one edit and the toast "Next revision started: Rev 03" offers Undo.
  The button, the dialog and its words: `components.md` "Start the next revision"; the rules and the refusals: `editing.md` "Start the next revision". **It is also offered from Project › Documents** (M180, #559), in each substation's band while that substation's revision is issued.
- **PDF export (ADR 0039, plan M78):** **Export PDF…** after a build lists the
  workbook's sheets, all ticked, and the renderer: Built-in (default, no Excel
  needed, pages close to Excel's) or Use Excel (exact pages; disabled with the
  reason off Windows or without Excel). It writes `<workbook>.pdf` next to the
  workbook, warns before replacing one, and opens it.

### Keys and words (the Keys and words button; plans D7 and N16, M140; built in M169)

**Built as designed (Ali, 2026-11-29)**, in `keys.js`. Decision D7 was that the Help button opened "The user guide is not written yet." (`ui.js` `ACTIONS.help`); the recommended answer was a shortcuts and glossary dialog built with N16, which
had to show the board's keys anyway. This is that dialog. M145 had removed the old button (D7 (a) until then); the button is back, since it now has something to show (question M140-7 (b)). Prototype: **Prototype states ▸ Keys and words**, the "?" button in the top bar, and the `?` key.

- **The button** keeps its place and icon on the top bar; its accessible name and tooltip are **Keys and words**, with `aria-keyshortcuts="?"`.
- **`?` opens it** from any screen, and `?` again closes it. It does nothing while the focus is in a text field, a text area, a select or an editable cell (a "?" must be typeable), nor while another dialog is open.
  On the Panels board and Panel layout the key map of plan N9 gave `?` the board's own legend and the **Keys** button the same: built, `?` opens **this** dialog with that screen's block first, so the app has one list of keys
  and not a second one that can drift (question M140-6 (a)); the Keys button is not drawn (`components.md` "Rack"). Seen in Edge: "ab?" typed in the Library search stays in the field, and "Why?" in the New project dialog.
- **The dialog** is the reference variant of the Dialog (`components.md` "Keys and words dialog"): 720 px wide, two tabs, **Keys** and **Words**, one button, **Close**. It opens on Keys with the focus on the active tab. From a screen
  that has keys of its own, that block comes first under "On this screen:"; from any other, "Everywhere" does. Built: at 1280 × 720 it is 720 × 656 px with the focus on the Keys tab and the page behind inert; at 960 × 540 it is 720 × 476 and fits, in both themes.
  The tab row has 4 px of padding so the focus ring is not cut.
- **Keys tab**, in this order: the current screen's block (when it has one), **Everywhere**, **Dialogs**, **Tabs and tables**, then the other screens that have keys: **Library: the Devices list**, **Panels and Panel layout**,
  **Parts: the rows**, **The part picker**. Each block is a table of keys and what they do, in the words of the screens that handle them.
- **Words tab**: the words the product fixes, in four groups, one line or two each (the table below). It is read-only and has no search; 20 entries do not need one.

**The keys, and who registers them.** A row is listed only when its handler exists. Each screen registers its own rows with `App.registerKeys({ id, title, route, note, rows })` in the same change that adds the handler, so the dialog never promises a key
that does nothing. **All the blocks are registered now** (the table was "Built today / Arrives with" before M164 to M169):

| Block | Registered by | Built in |
| --- | --- | --- |
| Everywhere (Tab and the "Skip to content" link, F6 and Shift+F6, Ctrl+O, Ctrl+S on form pages, `?`, Esc), Dialogs (Enter, Esc, Tab), Tabs and tables (← →, Enter and Space) | the shell (`keys.js`) | M169 (#537) |
| Panels and Panel layout, one block: Tab, Enter or Space, Alt+↑ ↓ ← →, P, U, O, Delete, Ctrl+Z, Esc (`editing.md` "The key map") | the racks (`drag.js`) | M164 (#542) |
| Parts: the rows (↑ ↓, Home, End, Enter, Space, Alt+↑ ↓, Esc) and The part picker (↓ on the field, ↑ ↓, PgUp, PgDn, Ctrl+Home, Ctrl+End, Enter, Tab, ← → in the chips, Esc) | Parts (`screens-parts.js`) for the rows; **the picker (`picker.js`) for its own block since M183** | M165 (#541) for the rows; M168 (#548) for the picker, whose block lists these keys. **Off the Parts screen "The part picker" now comes before "Parts: the rows" in the dialog** (#568; seen, not designed) |
| Library: the Devices list (Filters, headings, rows, the popover) | the Library (`screens-library.js`) | M166 (#539) |

Two differences from the design: **Ctrl+Z is not in "Everywhere"**; it is in the racks' block ("One history for both screens"), because it works only there (the design put it in "Everywhere" with the words "on the Panels board and Panel layout"). And Home and End in a tab list are
designed and not built, so no row lists them (they join the "Tabs and tables" block when built).

**The words** (the copy; the six check words and the readiness words are `states.md`'s, unchanged).

| Group | Word | Says |
| --- | --- | --- |
| What a check says | **Error** | An input is wrong and the build cannot run. |
| | **Failed** | The check ran and the result is not acceptable, for example a fan too small. You can still build a draft. Do not issue it. |
| | **Warning** | The check ran and a person needs to read the result. It may be fine. A warning never blocks. |
| | **Passed** | The check ran and the result is acceptable. |
| | **Skipped** | The check did not run because something it needs is not stated, for example the design basis. Stating it runs the check. |
| | **Not checked** | No result exists yet: the checks have not run for these files, or an error upstream stopped them. |
| | **Accepted** | A warning you accepted with a reason. It stays on the record and is no longer counted as a warning. Errors and failed checks cannot be accepted. |
| | **Assumed** | A value the app filled in, or a library figure with no datasheet or contractor behind it, that nobody has confirmed. |
| Whether you can issue | **Blocked** | At least one error. The build cannot run. |
| | **Do not issue** | No error, but a check failed. A draft can be built; an issue cannot be recorded. |
| | **Partly checked** | Everything that ran is fine, but some checks did not run. It is never shown as ready. |
| | **Ready** | The checks ran on the saved files and found no error, no failed check and no skipped check. Warnings may remain and are shown beside it. |
| | **Draft and issue** | A draft is a workbook you build as often as you like. An issue records a revision, who checked it, and the warnings accepted at that time. |
| Panels | **Generated panel** | A panel the layout writes from the equipment on Parts. Change it there, or pin a device on the board. The next layout writes it again. |
| | **Hand-written panel** | A panel you write and edit yourself. The layout leaves it alone, and the board shows it read-only. |
| | **Mirror** | A panel that copies another panel's kind, enclosure, devices and port plans, so the second side of a redundant pair stays the same as the first. Change the original and the mirror follows. |
| | **Pinned** | A device you placed on purpose. It stays where you put it when the network changes. |
| Parts and the library | **Override** | A value you set in place of the one the engine works out. Checks lists every override. One that weakens a check is a warning until you give it a reason. |
| | **Pending changes** | Edits to the library that are not applied yet. Projects keep using the version they record until you apply them. |
| | **Local library version** | A library version made on this PC when you apply pending changes, named like 1.4.0+local.1. It is newer than 1.4.0 and older than 1.4.1. A project records the version it was built with. |

**Check before it ships:** the **Mirror** line follows ADR 0010 item 6 (`mirror_of` copies kind, enclosure, devices and port plans); the layout design (spec section on generated panels) writes generated B panels in full, so the line is about a panel
file that says it mirrors another. If that is not how the engineers use the word, the line changes; the other nineteen do not depend on it.

**What the lead built, and what each owner added** (D7 put the dialog with the lead's files; this was the build list, and all of it is done):

- **The lead** (`ui.js`, `index.html`, `styles.css`, `ui.js` key handler): the dialog, the `?` handler with its guards, one registry, `App.registerKeys({ id, title, route, note, rows })`, where a row is `{ keys, join, does }`
  (`join` "or" for alternatives), the two tabs with the arrow-key switching of every tab list, the Help button's name and `aria-keyshortcuts`, the words, and a dialog variant `dialog--ref`
  (`components.md`). The design said the registry is also what the boards' own "Keys:" line (M136) and the N9 hint and tooltips read, so a key is written once; **built, the racks' "Keys:" sentence is read from the registry since M177 (#562)**, one short form per row, in three lines (`components.md` "Rack").
- **Each screen's owner** registers that screen's block when it adds a handler: `panel-layout` (Panels, Panel layout, then N9), `parts-network` (Parts rows, the picker), `library-parts` (the Library list, N2).
- **Tests:** the dialog lists every registered row; `?` opens and closes it and does not fire in a field or over another dialog; Esc and Close return the focus to the Help button (or, when `?` opened it, to the element that had it);
  a row for a key whose handler is missing fails a node test where the handler can be called; the words tab holds the 20 entries above.
- **Needed from Ali's PC (still to check):** `?` on a non-US layout (it is Shift+/ on a US keyboard, Shift+, on some others; `event.key` is "?" on both, which is what the handler reads); Narrator reading the two tabs and the tables.

### Open questions of M140 (for Ali; the recommendation is first, and stands until he answers)

**Answered by "Build all as designed" (Ali, 2026-11-29), each as recommended and built: M140-1 to M140-10.** M140-1 to M140-7 and M140-10's Library half were built in M166 and M169; M140-8 and M140-9 (the device editor's seven fields, plan N12) in M167 (#546); M140-10's picker half (plan N19) in M168 (#548):
"Dual feed" and "Rack-mount" are single yes-or-no chips in the Library's Filters and in the picker. **No question of M140 is open.**

| # | Question | Options |
| --- | --- | --- |
| M140-1 | Where do the Library filters sit? | **(a) A Filters button with a popover and the active filters as chips under the toolbar.** No layout shift, room for ten groups, fits 540 px high. (b) An inline panel that pushes the list down: the list stays visible while filtering, but at 720 px high it leaves four rows. (c) Every filter a control in the toolbar: it does not fit 960 px. |
| M140-2 | Below a page width of 944 px, what happens to the detail pane? | **(a) It becomes its own view with Back to the list.** Cheapest, no focus trap. (b) A drawer over the list. (c) Stacked under the list, so the selected part is below a scroll. |
| M140-3 | The list's default order and the sort cycle. | **(a) The library's own order, ascending, descending, back to the library's order.** The library's order groups by kind of part. (b) Device name A to Z by default, a two-state sort. |
| M140-4 | Does the search read the description? | **(a) Yes, in the Library and the picker, with the `{placeholders}` removed.** Seven parts (cables, spool, splice holder, patch cords) lack a make or a model and are known only by their description. It amends the N19 picker, which left it out. (b) No: leave the picker as it is and read the description in the Library only (two behaviours). |
| M140-5 | Sorting by power. | **(a) Not offered:** Supply sorts by voltage, and the watts sit under it. (b) A Power column when the list is 700 px or wider, folded under Supply below that: one more heading, two layouts. |
| M140-6 | The board's `?` and **Keys** button (plan N9). | **(a) Both open the Keys and words dialog on the board's block.** One list of keys. (b) A small legend of its own on each board, as N9 wrote it, next to this dialog. |
| M140-7 | The Help button until the dialog is built (D7). | **(a) Not shown** (plan L1.14). (b) Build the dialog now, with the keys that exist, and keep the button. |
| M140-8 | What `note` is in the device editor. | **(a) "Note on the last change":** the model's `note` is stamped on each apply with the set's note, so the field says the truth. (b) A new lasting remark on the part: a new model field, an ADR and the engine's say. |
| M140-9 | When do the seven new editor fields show? | **(a) When they apply to the part (a supply type, the Cable category) or already hold a value.** (b) Always, on every part, disabled when they do not apply, with the reason. (c) Always, as the editor shows every other field today. |
| M140-10 | The picker's chips for dual feed and rack. | **(a) "Dual feed" and "Rack-mount" are single yes-or-no chips in both places, as above** (the tags are "dual feed" and "rack"). (b) Leave the picker's "Dual supply" inside its Supply group, which reads as "or". |

### Open questions of M191 (for Ali; the recommendation is first, and stands until he answers)

Found by reading the pull requests after v0.8.0 (#558 to #573) against the code. Each is a place where the **build** looks wrong or unfinished to the design owner; the design above is not changed to hide any of them. None is a fault in an engine rule, and none blocks a release.

| # | Question | Options |
| --- | --- | --- |
| M191-1 | Where does the group of a substation's own parts sit in the part picker, and what is it called (M183; there was no design)? | **(a) As built: first, "As ordered on Parts", then "Library parts".** A part a spare line or a panel keeps *is* this design's, so it leads; the heading says where the part came from. (b) Library parts first, then the group: the common pick is a library part, but the group is empty on most substations, so it costs nothing there and hides the one pick that matters on the others. (c) One list with no heading and a badge "As ordered" on each such part: no heading to read, but a long list hides the badge in the second line. |
| M191-2 | The fibre-core check's Skipped row has no action (M176; `states.md` section 9, question 8). | **(a) Add "Open in Library", which opens the Library on the named part.** The row says what to state and not where; one value in the engine's item and one button. (b) Leave it: the message names the part by make and model and the Library's search finds it. |
| M191-3 | A mirror panel's *Clear for this panel* writes at once (M189), where *Clear* on a generated or a hand-written panel drafts the removal for the save bar (M181). | **(a) Draft it for the save bar, as *Clear* does**, so *Discard* undoes it and one tab does not hold two kinds of write (`editing.md`: a value is saved with its form). (b) Keep it at once and add Undo to its toast ("Cleared for PSA Cabinet - 002"). (c) Keep it as built. |
| M191-4 | The drag line names a panel by its number ("to panels 1 and 2", "Checking panel 3…") and a unit by its row's name (M177). The design had the cabinet's name and, on Panel layout, the BOM tag. | **(a) Name the panel by its cabinet name, as every message does** (`states.md` section 7: "the panel by its name"): "Drop to pin L1 switch (2 of 3, pair) to PSA Cabinet - 001 and PSA Cabinet - 002, U 30." The line is longer; the "Pinned …" toast, which uses the numbers, changes with it. (b) Keep the numbers: shorter, and the odd-and-even rule for the sides is about numbers. |
| M191-5 | After a control that held the focus goes, the focus is left on the page: after a save on Loose material the save bar goes (#566); after *Confirm* on an assumed date on the register (#567); after a pointer press on *Add panel* that is refused (#572). | **(a) One rule, written in `components.md` "General rules": when the control that has the focus leaves the page or the dialog, the focus goes to a named place** (the field that was just changed; the next control of the same kind; the heading of the part of the page that changed), and the owners apply it. Four owners have now noted the same gap. (b) Fix the three where found, with no rule: the next one is found the same way. |
| M191-6 | At 1280 px the register on Project › Documents is 242 px wider than its box, so *Approved* is cut and *Used by* and *Remove* are out of view (#567 measured it and left it). | **(a) Fold Prepared, Checked and Approved into a disclosure of each row** ("Names for the Revision History sheet"): they are optional and print on one sheet (ADR 0036), and the row keeps document, number, revision, date, used by and remove inside the page. (b) Keep every column and pin *Remove* to the right edge so it is always in view. (c) Leave it: the table scrolls inside its box. |
| M191-7 | The Words tab says a mirror copies another panel's kind, enclosure, devices and port plans, and that changing the original makes the mirror follow (`keys.js`, the word as designed). Since M189 a mirror's options are its own to set. | **(a) Add one sentence: "Its options follow too, until you set one for the mirror."** The word stays at two sentences and stays true. (b) Leave the word: its options follow in the same way as before until set. |
| M191-8 | Off the Parts screen "The part picker" block of the Keys and words dialog comes before "Parts: the rows" (#568: the picker registers from `picker.js`, which loads first). The design's order is the current screen's block, Everywhere, Dialogs, Tabs and tables, then Library, Panels, Parts, The part picker. | **(a) Sort the blocks by a fixed order the registry holds**, so file load order never changes what Ali reads. One line in `keys.js` (the lead's file). (b) Leave it: the two blocks are adjacent. |

## Departures in the built app

The app (M10) follows this design except where listed here. Each departure was
reviewed by the design owner and is the intended behaviour; the prototype in
`prototype/` is not changed to match.

- **Editing (v0.2, M16–M18).** Projects, substations, panels, loose material and the
  library are edited in the app through the save bar in `editing.md`; the v0.1
  read-only note under page titles is gone. Empty read-only fields (such as the
  substation id) still read "Not set".
- **Changed marker, not revision yellow (v0.2.1, #205).** An unsaved edit shows the
  Changed marker (a warning dot before the label or at the start of the cell, with
  a hidden "changed" for screen readers). The revision yellow is used only in
  Workbook preview, for cells revised since the previous issue.
- **Panels board of hand-written panels (v0.2).** When the substation's panels are
  hand-written files the board is read-only: no grips, no pins, no delete, and a
  banner says why ("Hand-written panels. The board shows what the automatic layout
  would write. Build uses your panel files as they are, so the board cannot move, pin
  or delete devices."; the words no longer name a command, M131 and M132). See `editing.md`, "Panels
  board: drag, drop, pin, delete".
- **Move… dialog (v0.2, #129).** Position is a choice of "Where the layout puts
  it", "At the top" or "At the bottom", not a numbered select; the destination
  panels are listed under it with what each move would do.
- **Network › Equipment (v0.2.1, #199, #207).** Each row keeps its part id on one
  line in mono with Change… after it; when the column is narrow Change… wraps
  under the id. A changed part shows the new id with the Changed marker and
  "Was X". The Role column shows whole names. Parts replaced this screen in M23.
- **Parts (M23).** The app differs from the M22 prototype in these ways:
  - A long part name is cut at the edge of the part select (or the Device picker's
    button), and the full name is its tooltip. The picker lists the row's current part
    first and says how many matches it hides ("Showing 8 of 20"). Its search also matches a
    part's function tags, such as "24-port" (M81). (Replaced in M168: every part field on Parts is the Part picker, which lists every offered part,
    the current part first, with no "Showing 8 of 20".)
  - *Add a device* opens a dialog that picks the part. The model takes no equipment
    row without one, so a row cannot be added empty.
  - A category the library has no parts for (KVM, console) shows "The library has no
    KVM parts yet." on its row instead of a select, and is disabled in the *Add a
    device* menu with the same sentence.
  - *Add a device* also offers RedBox and Media converter (M73, ADR 0038); a new row of
    either starts with one L2 port, like a gateway.
  - SFP sub-rows show the media and speed, and the first option reads "Automatic: <make
    model>", naming the part the engine takes (M86): the switch's own make's
    extended-temperature SFP, its lowest tier rated down to -40 °C, else its mid tier (M97, M99,
    ADR 0042). Under each, the links, spare, extra and total of each BOM row with the
    rule (M49); spare and extra are derived values set through the save bar.
  - A part is named by its make and model, never by its library id, in the part field and the *Add a device* dialog (M83, Q82; before M168 also in the part select and the Device picker). An alternative says "Low-tier alternative
    to <original>". Each row offers its own parts only; since M168 the way out is the group "Not offered for this row" with its reasons, not *Search all parts*;
    `components.md` "Part picker" has the rule. The prototype's select lists "part id · make model"
    of the whole category.
  - Time accessories write at once, not through the save bar. *Add accessory* needs
    the loose material's host panel; without one the row points to Loose material.
  - At 20 or more rows a row's strip stays open while one of its values is being edited
    or refused, and an opened row stays open until the page is left. (Replaced in M165: every row is a
    summary and one is open; see "Parts rows (M165)" below.)
  - The annunciator's "Mount in panel" switch is not built (Q51).
- **Panel layout (M24; was Device preview).** The app differs from the M22 prototype in these ways:
  - The Strip column shows a unit's own terminal strips as the engine gives them, not
    the X1/X2 feed strips the prototype shows, and only when some unit has strips.
  - An AC unit's own AC branch MCB (ADR 0025) shows as its PS1, and its PS2 is "—".
  - With hand-written panels the page shows what the layout would place, with a banner
    pointing to Panels, and nothing can be dragged or pinned: pins reach only
    generated panels.
  - Up 1 U and Down 1 U appear once the bridge has checked that the move fits.
  - "Go to the row" lands on Parts with that row's part select focused.
  - There is no "Parts has unsaved changes" banner: Parts asks to save or discard
    before you leave it, so the preview always shows the saved parts.
- **Settings › General (v0.2.1, #207).** The catalogue brands sit in a two-column
  form; the first option of each select names the resolved brand, "Same as the
  project (Schneider Acti9 2P)", and for the DC MCB set "Same as AC branches".
- **Settings › Documents.** The register select names a document by its number, then its title (its key only
  when both are empty: M141, N11.20); the revision and date of the chosen document appear in the row's cells.
- **Settings › Design constants.** The Default column reads a muted "Default" on
  unchanged rows and "Changed from X" on rows that differ from the project.
- **Project › Documents (v0.2, #192).** Register rows are editable in place; an
  assumed issue date gets an "Assumed date" badge with a Confirm action on the
  same line, and Used by lists the panels by their names and the sheets without repeating the
  substation prefix inside its group; it reads "Not known" while the project has errors (M150).
- **Network pin.** "Use this one" and "Unpin" are not offered; the pin is written
  in `substation.yaml`. The ranking table's last column is "Use".
- **Panels board.** The banner for hand-written panels (words above) carries
  a "Show N problem(s)" button; the expanded list starts with
  "Running it would report N problems:". The line under it is one sentence
  ("Select a unit to see its tag, drag it to a panel or a position, or pin it. Press ? for the keys.") with a ? help icon whose tooltip
  explains blank plates and the cable manager. Both columns of a pair have the
  same width.
- **Import project.** When the project already exists the dialog offers
  "Replace my project" and "Keep both"; Keep both imports it under the suggested
  id. The decision banner sits at the top and says that Replace backs up the
  existing project first. Restoring a backup uses the same dialog with a
  "Restore" action.
- **Workbook preview (was Preview).** The calculation tabs use short labels (Power, Heat
  dissipation, Heat calculations). A cabinet's tab is its sheet number, muted, then the
  panel's name cut at 24 characters, with the full name as its title (M143, N17.13); a cabinet
  with no name keeps "Sheet 1". The strip scrolls when the tabs do not fit. The "Show revised cells" switch is removed; the
  row's Mark button shows on hover or focus and a marked row keeps its "Marked" badge (L1.21). An
  ordering code equal to the model reads "Same as model" (muted).
- **Build.** The running state is an indeterminate bar (a pulsing full-width
  fill, no sliding stripe) with "This takes a few seconds." instead of four
  named steps. The file-name hint says only "From the pattern in Settings →
  Output."
- **Library.** "Partial" data quality uses the plain badge with an info icon;
  amber is kept for a problem.
- **Library › Devices (M84).** The prototype lists every part flat, with the part id in mono as the
  first column and make and model in the next. The app lists the originals, each with its
  alternatives folded under it, names a part by its make and model and leaves the id to the detail
  pane (Q82); see "Library" above. *List every part* gives the flat list back.
- **Panel editor › Port plans (M96).** The prototype shows one table per switch. The app shows one
  section per row of the panel, because two rows may hold one part: the heading is the device's name,
  the row's BOM tag in mono, then the part id in muted mono. A sized switch's section is read-only
  ("Worked out by the switch sizing from Parts"); a device with no L2 link and no written plan reads
  "Not on the network, so it has no port plan." (M89). When one device has two rows in a panel (after a
  move override) they share the device's one plan, so the edit table, *Add allocation* and *Serial
  ports* show only in the first section; the second reads "Edited above: the device's rows share one
  port plan." and shows only its own engine result (Q97 (a)).
- **Home.** With no projects the table is replaced by "No projects yet" with the
  workspace folder. The library-update banner follows the same rule with or without projects (M129,
  "Library update" under Home): it shows **only while the library the app ships is newer than the
  installed one**, with *Import…* and *Dismiss*, and an empty Home with nothing newer shows no banner at
  all. (The prototype's banner, "Got a device library update?", is the M9 design and always shows.)
- **Shell (M137, M145; plans N16, L1.14, L1.19).** The prototype's top bar has a help button, the rail's Library
  item still shows the library's version, and `components.md` described a tooltip on a disabled item ("Open a substation first"). The
  built app had no help button until the Keys and words dialog was built (M169, which brought the button back under that name), shows the version only on the library chip, and
  says why the items are grey in a line under the switcher (`components.md` "Navigation rail"). The theme follows
  Windows until one is chosen, and is remembered; the prototype starts light and forgets.
- **Build (G9 to G11, M143).** The prototype's Build shows one "Build workbook" button, one "Options" group of
  switches and the sentence "Unavailable until the 2 errors are fixed." The built app follows
  `states.md` section 5.5: two buttons, two groups of switches, and the readiness banner as the reason.
- **A stopped engine counts as one error (M143).** `states.md` section 4 says Blocked needs an Error; for a stop of the
  engine the app counts one error, so the rail reads **Blocked** and Checks says "1 error blocks the build", while the one
  row below reads **Not checked** (`states.md` section 9, question 7).
- **A key no screen names keeps its key, file and line (M133).** `states.md` section 7 says a screen shows no key and no
  `file:line`. For a mistyped key in a hand-edited file (a key no screen has a label for) the message leads with the key as
  written and the place is the file and its line ("substation.yaml, line 142": "not_a_field: unknown key (check spelling)"),
  because they are the only way to find it. Every key the screens do name is shown by its label.
- **Selection and focus carry no side bar (M159, M164, M165; plan Q171).** The polish list and earlier lines of `components.md` and `editing.md` asked for a coloured bar on a selected rack unit, on the focused Parts row
  and on the device table's selected row. `design-language.md` forbids a coloured side stripe on rows, a test enforces it, and in the dark theme the action colour on the selection fill is 2.43:1. Built, and now the
  rule of `components.md` "General rules": selection is the fill, the action-colour border and the check; the focus ring is the only ring and sits 2 px outside a rack unit. Q171 stays open for Ali.
- **Keys and words dialog (M169, plans D7 and N16).** Built as designed (`components.md` "Keys and words dialog"); the one build detail is 4 px of padding on the dialog's tab row, so the tab's focus ring is not cut by the scrolling body.
  The button is back on the top bar under the name Keys and words, and `?` opens it. Every block is registered (see "Keys and words" above). Ctrl+Z is listed in the racks' block, not in "Everywhere".
- **Library list (M166, plan N2).** Built as designed (`screens.md` "Library list"), with five departures. (1) **The overview reply is not trimmed yet**: the list has its own call, `library_overview` is still loaded because the detail pane reads
  it, and it is trimmed when N19 moves the pane onto calls per part (M168). **Resolved in M168 (#550):** the pane reads each part by `library_part_figures` and the overview reply is 6 KB. (2) **Device sorts by the name as shown** (the model alone when it starts with the make; the description for a part with neither), not by make and then model. (3) **The Data column's "Assumed"
  badge has one general tooltip**, not the list of figures the design put in it (**resolved in M168**: the tooltip names them, "Assumed: ports"). (4) **The shared search lives in `screens-library.js` as `App.partFind`**; the part picker calls it since M168 (`components.md` "Part search"). (5) **The prototype's tooltips on the
  group labels of the Filters popover are not built.** The prototype is not changed.
- **Parts rows (M165, plan N10).** Built as designed (`components.md` "Part row", `editing.md` "Parts rows: focus and unsaved changes"), with these departures. **No coloured bar on the focused row**: the border colour and the chevron mark it (the ruling above). **The Tab order is
  summary, menu, part, part number, quantity**, as the row is drawn (the design had the menu last). ***Add a device* keeps its own menu** (a category list, then the part dialog); it is not a row menu. **A "Duplicate tag" mark was added** to the error marks. **Two departures of M165 are gone:** the row menu's Move items show their key (`Alt+↑`, `Alt+↓`) since M190 (#571), and the "24 V DC supply" mark is drawn at rest since M176 (#561), its reason line in the open row since M183 (#568); **the mark takes its kind from the engine, so a part the check fails reads as an error, not a warning**. What now takes one more press is everything in the details (the cable manager, the alarm, A and B, a data value, placement, the link, SFPs,
  BOM text, accessories): the row is opened first, and a press on a field of a closed row opens it and still lands on the field.
- **Racks (M164, plan N9).** Built as designed (`components.md` "Rack", `editing.md` "Racks: one component and one key map"; `App.rack` in `drag.js`), with these departures. **No side bar on a selected unit** (the ruling above), and the focus ring is 2 px outside at an offset of 2 px (the design said 1 px).
  **No Keys button and no legend of its own**: `?` opens the shared dialog. **The selection bar names the part by make and model** after the tag. **The per-rack problem line uses the `info` icon.** **The drag captions and the Move… dialog kept their earlier words** ("Drop in PSA Cabinet - 003, U 14") **until M177 (#562)**, which put the captions in the design's words on both screens with three differences (the board names a U, not a position; the unit by its row's name and the panel by its number; `components.md` "Rack", "Drag feedback in words") and made the Move… dialog say "At U 24 and 26 · After: …". **The racks'
  "Keys:" line is read from the registry since M177.** **Racks are 24 px apart on both screens and 8 px inside a pair**, measured in Edge at 1280 px with `getBoundingClientRect` in M177 (the design said 20 px between pairs on the board; the 20 px in #542's description was wrong), and the reserve is drawn below U1. **A pin is written as a panel and a U** on both screens (`top_u`); a saved `position` pin keeps working. What moved for a user: on Panel layout the 1 U step is Alt+↑ and Alt+↓ where it was plain ↑ and ↓, a click on a rack's name opens
  the panel editor, the board's second line shows the BOM tag where it showed make and model (still in the tooltip, the bar and the spoken name), and the board's grip icon is gone.
- **Start the next revision (M170, plan N15).** There was no design; it was built from the existing Button and Dialog and is recorded in `components.md` and `editing.md` ("Start the next revision"). The note under the disabled *Build as issued…* changed with it
  ("Rev 02 is already issued. Start the next revision to issue again.").
- **The part picker (M168, plan N19).** Built as designed on Parts (`components.md` "Part picker"), with these departures. **The chips wrap** to more than one row. **The temperature chip reads "Rated to −40 °C".** **A part with no make or no model is named by its description** (as the Library names it).
  **The supply mark compares with the row's saved part**, not with the station's voltage. ***Add a device* starts empty** and the picker opens with the dialog (it started on the first part). **A set-up row that holds a part also offers "No part".** **The other places adopted it later** (the panel editor, #560; Spares, #558; the Library's three places, #563 and #569; Loose material, #570; *Add hand-written panel*, #572): `components.md` "Part picker › Where it is used" lists each, and none is left. **Where a substation's own part is picked the list leads with a group "As ordered on Parts"** (M183, #568; the design had one list). **In *Add hand-written panel* the picker waits for its field** and, the field sitting low, **opens upward over Name and Cabinet number**; the other dialogs open it with the dialog. **The picker lives in `picker.js`** since M183. Not built in the picker: the "No library is installed" state.
- **The Library detail pane and Where used (M168, plan N19).** Built as designed (`components.md` "Figures the engine uses", "Where used"), with these departures. **"Not given" shows for a powered part's input range, inrush and mounting** when it lacks them (the design: when the category needs them).
  ***Where used* also lists the places an SFP choice and a Spares extra use the part.** **A link to a Parts row opens the row and puts the focus on its part field** (M176, #561; it used to leave the focus on the page heading). **Library health's "obsolete and still used" reads the same scan** (M178, #563; a substation whose files do not load is left out). The In use banner and the delete warning of the
  device editor count every project since M184 (#569), **as designed, with one departure: the banner gives the count and *Show where* and no longer lists the open substation's rows** (`editing.md` "Device editor").
- **The device editor's seven fields (M167, plan N12).** Built as designed (`editing.md` "Library › Device editor, the seven fields of plan N12"), with these departures. **The two cable fields show together** when either has a value. **The input range pair is checked on the form.**
  **Two wordings the design did not give:** "Open each brace. Write {nn}, not nn}." and "Write each word in braces, for example {nn}.". A note alone is applied (M174, ADR 0037 amended), and the editor redraws through `App.renderSoon` so Tab and a click on *Save device* are kept (`editing.md` "Redrawing after a change").
- **The new-substation setup (M163, plan N8; ADR 0046 accepted).** Built as designed (`editing.md` "New substation: two steps", `components.md` "Assumed mark", `states.md` 6.5), with these departures. **The Assumed badge and Confirm sit beside the field's label, not inside it**, and the badge describes the field.
  **The calculation documents keep their TBD seeds** (only the enclosure comes from the previous substation). **The Checks warning shows once the substation's checks can run.** **The first substation of a new project still starts with no design basis.** **The two places listed as not built are built:** the setup card's "Confirm the design basis" step (M176, #561; its words are "4 values are assumed. They were filled in from GIS Substation 01. Confirm them or change them.", where the design wrote "… assumed from GIS Substation 01 …"; the step before the last is titled as the design has it and the last is "Look at the panels", where the design said "Show panel layout") and the clause on Build's issue line and in its dialog (M182, #558), as designed.
- **Spares for catalogue lines (M171, M175; ADR 0047 accepted).** Built (the Spares section above, `editing.md` field inventory "Design basis, spares per catalogue family"): the three family rows on Settings › Design basis › Spare parts, the Spares page's policy sentence, and the page reading its list again after a save.
- **The words of a check and of the engine's stops (M162, M172; ADR 0045, accepted 2026-11-29).** Every check's message and every stop of the engine (what Checks shows under "The checks stopped inside the app. Nothing was changed." and what the command line prints) names a part by
  make and model, a cabinet by its name, a field by its label and the place to fix it as a path of screens; none carries an input key, a plan number or an id. The Item cell prints the new `subject_name` where the subject is a key. The built sentences are in ADR 0045's table and in `states.md` section 7.1.
- **The Documents band and the register's labels (M180, M185).** Start the next revision from Project › Documents had no design (D2 and Q177 (3) (a) added it); the band reads "Name · N documents · Add · Rev 02 issued · Start the next revision…" (`components.md` "Start the next revision"). **The prototype has *Add* at the right end of the band**: at 1280 px the register is wider than the page, so it sat out of view; it follows the document count since M185 (#567). **The page no longer scrolls sideways on this tab** (#567: each cell's hidden label was positioned against the page and widened it below about 1160 px, which a 1280 px window at 125 % scaling is; measured at 960 px: 1153 px wide before, 960 px after). **Still so, measured and not changed:** the table scrolls sideways inside its own box (242 px at 1280, so Approved is cut and Used by and Remove are out of view); and after *Confirm* on an assumed date the focus is left on the page (older than this).
- **The fibre-core check (M176, plan N20).** A new check outside the design basis, and the first **Skipped** item outside it (`states.md` 2, 6.3): "Patch panel cores cover the fibre links". Built with **no action button** on its Skipped row (question M191-2).
- **The panel editor (M181, M189).** *Add device…* is a dialog on the picker; a device cannot be added in one click or as a derived part until M183 restored the latter (M183: "As ordered on Parts"); the heater's breaker rating can be typed while the values are stopped; stray strip overrides are listed with *Clear*; **a mirror's Options and Terminals are editable** (`editing.md` "Panel editor (v0.2)"); a mirror's *Clear for this panel* **writes at once** where a generated or a hand-written panel's *Clear* goes through the save bar (question M191-3).
- **Loose material (M186, M187).** *Add from library…* is the picker (the list, its data-quality badge and the part id under each name are gone; the picker's marks and a search by id replace them). A click on *Save changes* after typing in a second field, and Tab out of a changed field, were lost until M186 (#566): the page redrew in a microtask of the field's `change`, which replaced the button under the pointer; it redraws through `App.renderSoon` now.
- **Racks and the row menu (M177, M190).** See "Racks" and "Parts rows" above.
- **Project and Settings still carry style attributes (L1.25).** `components.md` "No style attribute" is the rule;
  `screens-projects.js` and `screens-substation.js` still hold about 60 static `style` attributes between them. The
  other screens are clear except for engine-given sizes.

## Cross-cutting behaviour

- **Unsaved changes:** form pages show a save bar and the status bar says "Unsaved changes";
  leaving the page, switching project or substation, or closing the app opens a dialog with
  Keep editing, Discard changes and Save and leave. Details in [`editing.md`](editing.md).
- **Validation:** the checks run when a substation opens, after every successful save and on "Run checks
  again"; the counts in the rail and the status bar update after each run, without opening Checks
  (`states.md` sections 4 and 5; plan G9, decision D1 (a)).
- **A screen change is heard** (M137, plan N16). The window title names the screen and where the engineer is:
  "Checks · GIS Substation 01 · BOM Generator" (the screen, then the substation, or the project on the Project
  page, then the app; Home and Library carry no place). The screen's heading takes the focus (`tabindex="-1"`,
  no ring from the mouse) so a screen reader announces it; a redraw of the same screen keeps the focus where it
  is, and a failure block that appears on a page just opened takes the focus from the heading
  (`components.md` "Failure block").
- **Theme:** Follows Windows until the engineer chooses Light or Dark; the choice is remembered (`components.md`
  "Top bar").
- **Library version:** opening a project whose recorded library differs from
  the active one adds a warning to Checks, never blocks.
- **Keyboard:** Ctrl+S saves, Ctrl+O opens a project, F6 moves between the
  navigation, content and status bar, Esc closes dialogs and popovers. Every
  action is reachable without a mouse.
- **Scaling:** designed at 100%, 125% and 150% Windows scaling, for a window of
  1280 × 720 and larger. It works below that (plan G7): a 1366 × 768 screen at 125%
  leaves about 1093 × 560, where the page area and the navigation scroll inside the
  window and the bar, the status bar and the save bar stay in view. The window's
  minimum is 960 × 540; below the page's floor of 960 × 480 the window itself
  scrolls, so no control is out of reach.

## What the app needs from the engine

The UI is built on a small Python API (milestone M10). From the design, it needs:

| Need | Used by |
| --- | --- |
| List the projects on this PC, with each one's substations, status and recorded library version | Home, Project |
| Open a project: parsed models, or located errors (`file:line`, field path, message) | Project, Substation, Checks |
| `layout_preview(substation, overrides) -> LayoutResult`: panels with devices, U used, blank plates, DIN-rail counts, and errors for a move that does not fit | Panels board, panel editor |
| `NetworkPlan` for a substation (read-only): L1 and L2 switches per side, ports used and usable, links | Network |
| `rank_l1_switches`: the library's L1 models best first (model, ports, switches per side, spare ports), the tool's pick, and a way to pin another model in `substation.yaml` | Network |
| Stable equipment ids, so overrides name a device or a pair and never a tag | Panels board |
| Project export (`.bomproj`), and `project_store.preview_project_import(package, workspace=None) -> ProjectImportPreview(checks, manifest, files, project_id, target_dir, exists, library_note, can_import)`: each `Check(id, label, status ok/warning/failed/skipped, detail, kind)`; a failed check skips the rest; a name clash is a warning | Project, Home |
| Backups: `list_backups(project_file) -> [BackupInfo(path, saved, size, project_id, library_name, library_version, file_count, problem)]` newest first, write a backup, `restore_backup(backup)` after the same dry-run | Backup and share |
| Whether the app was started from a `.bomproj` file | Home |
| The JSON Schemas for project and panels, plus a label and help override file | Forms |
| Validate and run engine checks: problem list and the four check results | Checks, status bar |
| Generated values per panel: tags, HWIO, engine port-plan results | Panel editor |
| Create a substation from another (copy rules above) and write `substation.yaml` | New substation |
| The installed library: devices with datasheet, alternatives, sources and data-quality level | Library, device picker |
| Library packages: `library_store.preview_library_import(package, force=False) -> LibraryImportPreview(checks, manifest, files, previous, diff, can_import)` (check ids: package, paths, size, manifest, files, checksums, library, validation, version, signature; signature is always skipped, there is no signing), import, list versions, roll back | Import and versions |
| Sheet models or computed rows for each workbook sheet | Workbook preview |
| Build: stage events (load, engine, sheets, write) and the result path, or a typed error such as "file is open" | Build |

If any of these is missing, or shaped differently, the engine owner decides
whether the engine or the design changes. The UI does not work around it by
calculating rules itself.

### Open items found against the other work (to resolve, not resolved here)

Recorded from the review of this PR, checked against the code on `main` and the
open PRs at the time.

| Area | Mismatch | Design assumption to revisit |
| --- | --- | --- |
| Library packages | Resolved on the engine side: previews return a list of checks with a status each (see the engine list above). | The Import screen's verification checklist maps one row to each check; `skipped` renders as a muted row, and the signature row always reads "Not signed (not used)". |
| Library packages | "Projects built with it" has no data source until M1b records the library per project. `InstalledLibrary.problem` had no UI state. | The Versions table shows a project count. A library with a problem shows a red "Problem" badge in the state column, the problem text under it, and "Make active" disabled. |
| Device records | Data-quality level is `confirmed`, not `verified`. A tier's `verified` is a boolean. Alternatives are `make` plus `tiers{low,mid,high}` with `ordering_code`, `url`, `notes`. Datasheet `ratings`, `ordering_code_decoded` and `product_url` exist. `make` may be absent. | The prototype uses `confirmed`/`partial`/`unverified` per tier row and shows no URL, notes or ratings. Decide whether to show them. |
| Device records and library | Nobody owns the loader that joins device-database records to the library `part_id`s inside a `.bomlib`. | M10 dependency. The Library and the picker need it. |
| Project model | `Project.library` is a path with no recorded name or version yet. | The "Built with" line and the Older-than-active badge need a recorded name and version. |
| Panel model | Enclosure `base_frame` is `{h,d,w}`. `DeviceInstance.tag` and `lan` overrides, and `PortPlan.serial_ports`, are not in the Devices table. Constants are named `air_constant_m3k_per_wh` and `steel_coefficient_w_per_m2c`. | The prototype's field names are illustrative. The forms are generated from the JSON Schema, so labels come from the schema. |
| Labels and help | The shape of the label and help override file needs a short section in the input schema ADR. | Forms need labels and help text beyond what the schema carries. |


## Decisions from the critique pass

- Workbook preview: groups are chosen from one named select (for example "B Network
  devices"), not eight lettered chips. Group letters are preview-only.
- Workbook preview: while errors exist the primary action is on the warning banner
  (Open checks) and the header offers a secondary "Build (blocked)".
- Checks: while errors exist the engine checks collapse to one sentence; the
  table appears once they have run. The Where column leads with the panel and
  tab, with `file:line` and the field path underneath.
- Navigation rail: Project and Substation are separate groups, so it is always clear whether an item acts on the project or the substation.
- Navigation rail: Build shows an icon with its readiness word (`Blocked`, `Do not issue`, `Partly
  checked`, `Ready`, `Not checked`; `states.md`) so state is never colour only.
- Devices table: the drag handle is full-contrast. Keyboard reorder is
  Alt+Up/Alt+Down on the focused row. Removing a row marks the project unsaved
  and offers Undo (Ctrl+Z) until the next save. The prototype only hides the row.
- Generated panels (including B panels that mirror their A panel): Enclosure,
  Devices, Port plans and Options are read-only; only hand-written panels
  (`manual_panels`) keep the full editor. This replaces the Mirror dialog of the
  first design. **Superseded in the build:** a generated panel's Enclosure, Options, Port plans and Document are editable since v0.2, and **a mirror panel's Options and Terminals are editable since M189 (#573)**; its Enclosure, Devices, Port plans and Document stay read-only (`editing.md` "Panel editor (v0.2)").
- Workbook preview, Power and Heat show figures the engine supplies. The prototype holds
  them as literal values in `data.js`; no rule is computed in the UI.
- Parts and Panel layout (M22; was Device preview): every U number comes from one source. A switch with a cable
  manager reads "1 U + CM" on the front view, matching the 1 U on Parts; an overflowing panel counts
  what could not be drawn ("35 of 32 U used"); the waist error names the U above the line.
- Parts (M22): the rail shows "Not set up" on a new substation and "1 error" when a row is invalid or
  its part is missing from the library, like Checks. The setup card ticks a step only when its field
  is filled. Panel layout is disabled in the rail until Parts is set up.
- Panel layout (M22): errors sit in a banner above the front views, not under the base frame, so
  they are seen at 800 px tall. Each panel keeps a second meta line while any panel has an error, so
  the frames stay aligned.
- Panel layout (M22): a selected unit gets a bar with Up 1 U, Down 1 U and Unpin, plus Arrow Up and
  Down, so pinning does not need a mouse. Moving to another panel stays drag-only for now: the only
  other panel in the example is on the other side, where every move is refused anyway.
- Panel layout (M22): a drop or a move writes the pin straight away with a toast and Undo, as the
  Panels board does (`editing.md` "Drag and drop contract"). It does not go through the save bar. A
  KVM pinned away from waist height is added to the warnings banner in words.
- Kept as they are after the M22 critique: the green drop colour (the board uses it, and the ghost
  says "U 9" in words); amber Changed and cobalt Override dots side by side (the existing components;
  Changed sits before the label, Override before the value); a second "Firewall" row added from Add a
  device shows the same label (its part and tags tell them apart in the built app, which is M23's
  call); below 1280 px the page does not reflow (1280 is the minimum width, `design-language.md`).
- Still open for Ali: a read-only reviewer mode (hides Save, Add device and
  Remove for non-engineers). Not designed yet; it is a likely M10 follow-up.
