# Component specs

Every component in the prototype, with its sizes, states, behaviour and
accessibility notes. Colours and sizes are token names from
[`tokens.json`](tokens.json); the prototype's `styles.css` is the reference
implementation. General rules for all components:

- **Focus:** a 2 px ring in `color.focus`, offset 1 px, on every interactive
  element and always visible from the keyboard. On the navy bar the ring is
  `color.onBar`.
- **Selection and focus carry no side bar (ruling, 2026-11-29; plan Q171).** `design-language.md` forbids a coloured
  side stripe on alerts and rows, and a test enforces it, so a selected rack unit, a focused Parts row and a selected
  table row have none. **Selection** is the `actionSoft` fill, the `action`-colour border and, on a rack unit, the
  `check` before the name (never colour alone). The open Parts row has the `actionText` border and the chevron. **The
  focus ring is the only ring**: 2 px `focus`; on a rack unit it sits **2 px outside** the tile, so a selected,
  focused unit shows both. A bar was asked for by the polish list and by earlier lines of this file and of
  `editing.md`; they are corrected, and in the dark theme the action colour on the selection fill is 2.43:1, under the 3:1 a
  mark needs. Q171 itself stays open for Ali (a bar on rack tiles only, or the bar everywhere with the rule dropped).
- **Targets:** at least 24 × 24 px (`size.targetMin`); default controls are 32 px
  high, compact in-table controls 26 px.
- **Disabled** never hides an action. It is shown disabled and the reason is
  on the page: stated next to it, or, when a banner above already says it, in that
  banner, which the control names with `aria-describedby` ("2 errors block the build."
  above Build's two buttons: no second sentence beside them, `states.md` section 5.5).
- **Reduced motion:** all transitions drop to zero.
- **Text:** at least 4.5:1 against its background, in both themes.
- **No style attribute** (polish L1.22 to L1.28). A screen draws with the shared classes in
  `styles.css`, or with classes of its own that carry its prefix (`lib-`, `vf-`, `pv-`, `pe-`,
  `spr-`), never with a `style="…"` attribute. The shared ones are the margins `.mt-2` to `.mt-6`
  and `.mb-3` and `.mb-4` (4 px grid steps from `space.2` to `space.6`), `.lede-block` (a lede
  under a title: at most 68 characters wide, `space.4` below) and `.table-wrap--tall` (a table
  that scrolls inside the page, at most the window's height less 320 px). A size that only the
  engine knows (a rack's height in U, a meter's percentage) is the one allowed `style`, and it
  carries only that value. A test counts `style="` per screen file and the count may only go
  down. The prototype keeps its inline styles: it shows the design, not the build.

## Shell

### Top bar
Navy (`color.bar`), 48 px. Left to right: app mark and name, divider, current
project (name, with the open substation's name under it), spacer, library chip, theme button, Keys and words button.
The library chip is a link to the Library screen: a status dot
(green installed, red none) plus `name version`; it is the one place the library's version is
shown in the shell (the rail's Library item has none). The theme button cycles light,
dark and **Follows Windows**, announces the new theme, and has the current mode in its
accessible name ("Theme: Follows Windows. Change theme"). **The theme follows Windows until the
engineer chooses one, and the choice is remembered** across starts (M137, plan N16: kept in the
app's own settings file, never in a project; a change of the Windows setting is followed at once
while "Follows Windows" is the mode; with no engine behind the page it lasts the session).
**The help button is back as the Keys and words button** (M169, plans D7 and N16; M145 had removed
the old one, whose dialog said "The user guide is not written yet."). It sits on the right of the theme
button, with the name "Keys and words" and `aria-keyshortcuts="?"`, and opens the dialog below. Nothing
in the product claims a user guide.

| State | Behaviour |
| --- | --- |
| No project open | Project block hidden. |
| Project open, no substation | Second line reads "No substation open". |
| No library installed | Chip reads "No library installed", dot red. |

### Navigation rail
216 px, `color.surface`. Home and Library, then group labels **Project**,
**Substation** and **Verify and issue**. Each item: icon, label (one line,
ellipsis when long), optional tail status at the right edge. Under the Substation
label sits the **substation switcher**, a full-width select listing the project's
substations; choosing one keeps the current screen when it exists for every
substation, otherwise opens Panels. **While no substation is open** a line of muted 12 px
text sits under the switcher, "Choose a substation to open these pages." (M137, plan N16): it
says in words why the items below are grey, where a tooltip on a disabled item could not
(a disabled item takes no hover or focus), and it is the description of each of them. **A long
label is cut with an ellipsis and its full text is its tooltip** (the project's name, which can
run to 70 characters; M145, L1.19). **Panel layout** shows the tail "Needs parts" and is disabled while the substation has no
parts, because it has nothing to lay out (it says so in words, not by greying alone).
**The Library item has no tail** (M145, L1.19): the version is on the bar's library chip, and
the same fact in two places was one too many.

| State | Appearance |
| --- | --- |
| Default | Text colour, no fill. |
| Hover | `surfaceSunken` fill. |
| Current | `actionSoft` fill, semibold heading colour, cobalt icon; `aria-current="page"`. |
| Disabled (no substation open) | 45% opacity, `aria-disabled`, not focusable, `aria-describedby` the line under the switcher (below). With no project open the Project and Substation groups are not drawn at all (M137), so there is nothing to disable and no "Open a project first" tooltip. |

Tail status types: tick (complete, with its meaning as a hidden "No errors"), count (neutral), error
count (red with icon, in words: "2 errors", "1 warning"), `Not set up` (amber with icon), and on Checks and Build the words of
[`states.md`](states.md) (`2 errors`, `3 failed`, `4 warnings`, `5 skipped`, `Passed`, `Blocked`, `Do not
issue`, `Partly checked`, `Ready`, `Not checked`, `Checking…`, `Could not run`). The status is text, so it does not
rely on colour. Items are named **Panel layout** (was Device preview) and **Workbook preview** (was
Preview).

### Status bar
28 px, `surfaceSunken`. Left: save state ("Saved 10:02" or "Unsaved changes" in
amber) and the project path in mono. Right: one button, shown while a substation is open, with the
count line of the open substation's checks (`2 errors · 3 failed · 4 warnings`, or `Ready`, `Not checked`,
`Checking…`, `Checks could not run`) that opens Checks; its words and states are in
[`states.md`](states.md) section 5.3. In the prototype a "Prototype states" control also sits here; it is
not part of the app.

## Actions

### Button
Heights 32 px (default) and 26 px (`sm`), 2 px radius, label 13.5 px medium.
Icon + label, or icon-only (square, needs `aria-label` and tooltip).

| Variant | Use | Appearance |
| --- | --- | --- |
| Primary | The one main action on a screen | `action` fill, white label |
| Secondary | Other actions | Surface fill, `actionText` outline and label |
| Ghost | Low-emphasis, in-table actions | No fill, `actionText` label |
| Danger | Destructive actions that need care | Surface fill, red outline and label |

| State | Behaviour |
| --- | --- |
| Hover | Primary darkens to `actionHover`; others get `actionFaint` fill. |
| Focus | Focus ring. |
| Disabled | `surfaceSunken` fill, muted text, `not-allowed` cursor, `disabled`. |
| Busy | A 14 px spinner replaces the icon, label changes to the progressive form ("Building…"), `aria-busy="true"`, click ignored. |

One primary button per screen area. A destructive action is never primary.

**Row delete.** One style for the delete or remove of a table row or list row: an icon-only ghost button
(`btn--ghost btn--icon btn--sm btn--del`) with the trash icon, `textMuted`, `danger` on hover, an
`aria-label` ("Remove PSA1-GPS-01") and a tooltip. A row whose delete needs a word keeps the word, in the
same muted style. A row with several actions puts Delete… last in its Row menu, in danger colour. Never an
`actionText` trash icon.

### Link and link-button
`actionText`, underlined, 2 px offset. Used for in-sentence navigation. A
button that looks like a link (`link-btn`) is for actions inside a sentence.

### Chip (filter toggle)
26 px, outlined; pressed state has `actionSoft` fill, cobalt border and medium
weight; `aria-pressed`. Shows an optional muted count. Used for the BOM group
and problem-level filters.

**Two variants (plan N2, M166; built).** A chip with a **count of 0** is dashed with muted text and `aria-disabled="true"`: it stays in its place and does nothing. A **removable chip** (`chip--x`) is a pressed
chip with an `x` icon after its words, one per filter that is on; it is a button, and its accessible name says what it does: "Remove the filter Supply: 125 V DC".

### Library filters (plan N2, M166; built)

The Filters button and its popover, on the Library's Devices list; the chips and the groups are in `screens.md` "Library list". Built as designed (Ali, 2026-11-29); the departures are under "Departures in the built app" in `screens.md`.

| Part | Spec |
| --- | --- |
| **Filters button** | Secondary button with the `filter` icon and "Filters"; when any filter is on, a cobalt count (18 px high, 12 px medium text, `action` fill, `onAction` text) after the word, and `aria-label` "Filters, 3 on". `aria-expanded`, `aria-controls`, `aria-haspopup="dialog"` |
| **Popover** | The popover of the part picker (`popover` radius and shadow, rises 8 px over 240 ms), non-modal, anchored under the toolbar, 640 px wide or the page's width, at most 520 px and the window's height less 140 px; `role="dialog"` labelled "Filters". Header (title, close icon button), body (scrolls), foot (`surfaceSunken`: live count, *Clear all* ghost, primary "Show N parts") |
| **Group row** | A 112 px label (13 px medium) and the chips, wrapping; `role="group"` labelled by the label. The chips of a group are **one tab stop**, ← → move among them (roving `tabindex`), Enter or Space toggles |
| **Number field** | "Ports, at least": a 120 px numeric field with the unit "ports" in an affix, placeholder "e.g. 24", applies as it is typed. A value that is not a whole number sets `aria-invalid` and the line "Enter a whole number, for example 24." in place of the muted sentence beside it; nothing is filtered while it is invalid |
| **Live count** | The foot's sentence is `role="status"` (polite); every change also puts "31 parts match." in the list's hidden status line |
| **Active filters row** | See `screens.md`; removable chips and the link *Clear filters*, `role="group"` labelled "Filters that are on" |
| **Closing** | Esc, the close button, **Show N parts**, or a press outside; the focus returns to the Filters button. With reduced motion the popover does not rise |

What it does not do: it has no Apply button (a change applies when it is made), keeps no history, and does not write to disk.

### Segmented control
Joined options, 30 px, one selected (`action` fill). Built on radio inputs, so
the arrow keys move the choice and a screen reader hears a radio group with a
label. Used for Star or Ring on the Parts page.

## Inputs

### Field
Label above (13 px medium), control, then help text (12 px muted) and, when
invalid, an error line with an icon below it. The error replaces nothing: help
and error can both show. Labels are real `<label>` elements. Required-ness is
stated in words ("Optional" in the placeholder), not with asterisks.

### Text input
32 px, 1 px `borderControl` (3:1), 2 px radius, 13.5 px text.

**Placeholder.** An instruction or an example, never data. An example starts "e.g." ("e.g. 1x100M MM");
a value that stands in for an empty field starts with a word ("Default 125", "Automatic: PSA1-L2-GPS-A01",
"Library 15 W"); a bare number, tag or name is never a placeholder. Italic, in `textMuted`, contrast kept at
4.5:1, so it cannot be read as an entered value. A confirmation that asks for a name prints the name in
its label ("Type North Gas Plant to confirm"), not in the field. Before a number the word stands alone
("Default 125", "Shared 6 A"); "Automatic" keeps its colon in a placeholder as it does in a select
("Automatic: PSA1-L2-GPS-A01"), because it names what the engine chose. The first option of a select has its own rule,
under "Select".

| State | Appearance |
| --- | --- |
| Default | Surface fill. |
| Hover | Border darkens to muted text colour. |
| Focus | 2 px focus ring, border `focus`. |
| Read-only | `surfaceSunken` fill, muted text. Selectable. |
| Invalid | `dangerSoft` fill, red border, `aria-invalid="true"`, error text linked by `aria-describedby`. |
| Disabled | `surfaceSunken`, not focusable. |

Variants: mono (codes, paths), numeric (tabular figures; right-aligned in tables
and next to a unit, left-aligned elsewhere), with a unit suffix (an attached
`affix` box on the right: "mm", "A").

### Select
Native `<select>` styled like the text input with a chevron; same states. Used
for short fixed lists. A list of library parts, long or short, is never a select: it uses the part picker (N19, built on Parts in M168 and on every other screen that picks a part by M188; "Part picker › Where it is used" below lists them; no select of parts is left).

**The first option of a select (design ruling for N17, M135, 2026-11-28).** A select whose first option stands for "no choice here,
use the fallback" says where the fallback comes from, then the value, **with a colon**: "Default: Fans", "Shared: Network
cabinet", "Rule: UT-2.5", "Library: on", "Automatic: Siemens SFP991-1". The word is one of **Default** (the
default of this form), **Shared** (what the other panels use), **Rule** (what an engine rule gives), **Library**
(what the library part says) and **Automatic** (what the engine picks). A fallback from the project keeps its sentence form,
"Same as the project (ABB S200)". The colon stays when the value is a number ("Default: 6 A").

| Where | Form | Example |
| --- | --- | --- |
| First option of a select | word, colon, value, always | "Shared: Network cabinet", "Default: 6 A" |
| Placeholder of a text input, a word or a name after it | word, colon, value | "Automatic: PSA1-L2-GPS-A01" |
| Placeholder of a text input, a number after it | word, value, no colon | "Default 125", "Library 15 W", "Shared 6 A" |

Why they differ: a placeholder is italic and muted, which already says "stand-in", so a number needs no mark between the word
and itself. An option of a select is upright text in a list of real choices, so the colon is what marks it as a stand-in, and a
screen reader reads it as a pause ("Default, Fans"). One form for every select, so nobody has to judge whether the value is a
word or a number. Applies to the panel editor's selects (Options, Terminals, Housekeeping, Alarm on breaker trip) and every
select that offers a fallback.

### Checkbox, radio
16 px, 1 px `borderControl`, checked = `action` fill with a white tick (radio:
dot). Label is part of the target. Group labels use a `label` element above.

### Switch
34 × 18 px track, 14 px thumb. For settings that apply immediately or are
simple on/off options. Always has a text label to its right; `role` is checkbox.

### Device picker (combobox; replaced by the Part picker, M168)
*Replaced on Parts by the **Part picker** below (M168, #548); no screen draws this one any more and its style rules are gone. The section stays as the record of what
the Part picker changed (its last paragraph, "What changes from the built Device picker", says what).* Opened from a part cell on the Parts page. A popover with a search input (`role="combobox"`),
a listbox of up to 8 matches, and a hint line ("Showing 8 of 20. Type to narrow the list. From
psa-devices 1.20.0. ↑ ↓ to move, Enter to pick, Esc to close."). Keyboard: type to filter, ↑ ↓ to
move, Enter to pick, Esc to close and return focus. Source is always the active library version,
shown in the listbox's label and the hint. No match: "No device matches. Check the spelling, or
install a library that has it."

- **The name is the make and model (M83, Q82).** A part is named by its make and model ("SEL
  SEL-2488"). The library id is the value written to the file, never the name; search still finds
  it. A part with no make and no model shows its id. No configuration text is added: the engineer
  types the part number of the configuration in the row's Part number box.
- **Each option:** the name (the row's current part carries a muted "current"), a muted sub-line,
  and at the right the data-quality badge and, when the project's vendor list does not allow the
  part, a warning "Not on the list" badge. The sub-line joins what tells parts apart: a switch's
  level ("L2 switch", only in the all-parts list), "Low-tier alternative to <name of the original>"
  for an alternative (Low, Mid or High), the supply type and the rated power. **The supply voltage (plan G14,
N10):** the sub-line also gives the part's supply voltage ("125 V DC", "24 V DC"), and a part whose supply
the engine says differs from the station's carries a `warn` badge "24 V DC supply" at the right, beside
"Not on the list". The badge shows only when it differs (rule 4 of the plan: no chip on a part that fits),
the voltage text shows always; the picker compares nothing, it shows `supply_note` as the API returns it.
- **The row's own list.** The API decides what a row offers (`parts.row_choices`, Q74 (a)); the UI
  shows it and decides nothing. The row's category; for a switch only its role's level (L1, L2 or
  EXT); alternatives only of the row's current part; no obsolete part; the current part always.
  Parts on the vendor list come first; the current part is shown first. With the library of M83 the
  L1 row offered 9 switches, the L2 row 10 and the EXT row 7, none an alternative of another part.
  Search matches the id, make, model, the alternative line and the part's function tags
  ("24-port").
- **Search all parts.** The last option, offered only when the row's list is shorter than its
  category: "Search all parts", with "All 26, not only the 10 for this row." under it. Choosing it
  (click, or Enter on it) swaps the list to the whole category, keeps the popover open and the focus
  in the search, and turns the option into "Show the parts for this row". Switches then say their
  level in the sub-line, because two switches may share a make and model. A part picked from the
  whole list stays in the row's list.
- **Sized L1 row.** The first option is "The sizing picks the switch" ("The engine picks the L1
  switch from the IED count.").
- **Select or picker.** A row whose category has 12 parts or fewer, all of which the row offers,
  uses a plain select with the same option text; every other row uses the picker. The *Add a device*
  dialog is a select of the category's own list, without Search all parts.

### Part picker (plan N19; built on Parts in M168, on every other screen by M188)

**Built as designed (Ali, "Build all as designed", 2026-11-29; #548, M168)** for every part field on the Parts page: a row's part, the set-up card's rows, an SFP choice, an accessory and the *Add a device*
dialog. The API answers what a row offers and why it leaves a part out (`parts.py` `offer_refusal`, `picker_option`, the `part_picker` endpoint); the picker shows it. It replaces the Device picker above. **Every other screen that picks a part has
adopted it since** (the panel editor in #560, Spares in #558, the Library's three places in #563 and #569, Loose material in #570, *Add a hand-written panel* in #572): see "Where it is used" below. **Since M183 (#568) it lives in `picker.js`**,
loaded right after `keys.js` and before every screen, so no screen depends on the Parts screen's file loading first (the names on `App` are the same: `App.partField`, `App.openPartPicker`, `App.allParts`, `App.partFind`). Where the build departs from the text that follows, the sentence says so, and `screens.md` "Departures in the built app" lists them. Prototype: **Prototype states ▸ Part picker and where used**
(unchanged), and every part field on Parts and in *Add a hand-written panel*.

**The departures, each from the built answer.**

| Where | Designed | Built |
| --- | --- | --- |
| Chips | One row of five chips, then a dashed "3 more filters" chip | The row wraps (five chips and the "N more filters" chip do not fit 480 px on one line); the "N more filters" chip turns into "Fewer filters" |
| The temperature chip | "-40 °C" | **"Rated to −40 °C"** (the API's label for the tag "-40 °C", with the true minus sign) |
| A part with no make or model | Its id | Named by its **description** with the make or model after it, as the Library names it (`shortName`; Q84) |
| The supply mark | Shown when the engine says the part's supply differs from the station's (`supply_note`) | The API compares the listed part's supply with **the supply of the row's saved part** (`supply_marks`; Q136 (3) (a)): a row with no saved part, or a part with no supply, gets no mark. A pick not yet saved does not change what the marks compare with |
| *Add a device* | The dialog's part field, first required field, the picker open with the dialog | As designed, **and the field starts empty** (it used to start on the first part of the list, so *Add* worked at once). *Add* on an empty field says "Pick a part from the library." and the focus goes back to the field |
| *Add a hand-written panel* › First device (M188, #572) | The picker open with the dialog | **The picker waits for its field.** The dialog's first field is the panel's name and the focus starts there; Tab goes Name, Cabinet number, Kind, First device, where ↓, Enter or Space opens the picker. Because the field sits low in the dialog the popover **opens upward, over Name and Cabinet number**. The panel editor's *Add device…* (#560), Spares (#558) and Loose material (#570) open the picker with the dialog, as designed |
| A group "As ordered on Parts" (M183, #568; **no earlier design**) | One list of every part the place offers | Where a **substation's own part** is picked (Spares, the panel editor's *Add device…*, Loose material, *Add a hand-written panel*), the list leads with a group **"As ordered on Parts"**: the Parts rows' own *as-ordered* parts (a row that sets a part number, overrides or an SFP choice has a derived part of its own, ADR 0024), then the group **"Library parts"**. See "As ordered on Parts" below; its place and name are question M191-1 in `screens.md` |
| First option of a set-up card row | "The sizing picks the switch" on the sized L1 row | As designed; **a row that holds a part also gets "No part"** ("Leave this device out. Its row is not saved.") so the select's old empty choice is not lost |

One component in two pieces: the **part field**, which holds a part, and the **popover** it opens. An add flow does not get
a different picker: its dialog has a part field like any other field.

**The part field.** A button drawn as a select (32 px, `borderControl`, chevron) that shows the part's name, make and model, in
the text font (it was mono while it showed ids), cut by an ellipsis with the full name as its tooltip. Empty, it reads "Pick a part" in muted
text; a row that may leave it to the engine reads that sentence ("The sizing picks the switch"); a part the library no longer
has reads in `dangerText` with a `danger` border and the error line under it. `aria-haspopup="listbox"`, `aria-expanded`, accessible name
"Part for L2 switch: Siemens RST-2228". It opens on click, Enter, Space and ↓. Inside a dialog it has a label and help like any field;
when it is the dialog's first required field the popover opens with the dialog and the focus is in its search.

**The popover.** 480 px wide, under the field, above it when the room below is under 340 px, at most 560 px high, `popover`
radius and shadow, rising 8 px over 240 ms. Top to bottom:

| Region | What it holds |
| --- | --- |
| Search | A search input, `role="combobox"`, 32 px, placeholder "Search make, model, code, or a figure such as 24-port" |
| Filter chips | Five chips, then a dashed "3 more filters" chip (**built: the row wraps** rather than staying on one line, and the dashed chip turns into "Fewer filters"). Absent when no tag would narrow the list |
| Rule line | `surfaceSunken`, 12 px: what the row offers and how many ("L2 switches, and the alternatives of the row's part · 5 parts"; "of 5" when a search or chip narrows it) |
| List | `role="listbox"`, scrolls inside the popover, at least 120 px high. Every offered part is in it: no "Showing 8 of 20" cut-off. **Where a substation's part is picked** and the substation has parts as ordered, it has two groups, each under a small heading with its count, **"As ordered on Parts"** and then **"Library parts"** (M183); with none, and in a Parts row's own picker and the Library's, there is no heading |
| Foot | `surfaceSunken`, 12 px: the library and its version at the left, "↑ ↓ move · Enter picks · Esc closes" at the right |

**The row** (44 px, two lines; a part with a reason has three). Line 1: the **name** in medium weight, make then model
(the model alone when it starts with the make, as the Library does), then "current" in muted text on the part the field holds; at the right the
**marks**. Line 2, muted 12 px, the **facts**, joined by " · ": the role ("L2 switch", only when the list spans roles), the supply
("125 V DC"), the power ("77 W"), the height ("1 U", "DIN rail") and the first port group ("24 × 1G SFP"). The API supplies the strings; the
picker formats nothing it was not given and compares nothing. Two parts that share a make and model both show their part id in muted mono
after the name, and only then (Q82, M130 to M132). The part id and the ordering code also show on line 2 when the search matched
them and nothing else the row shows ("Part ID RST2228-L2", "Code 6GK6222-6AB00"), so a search by code says why it found the part.

| Mark | Kind | When |
| --- | --- | --- |
| Not on the list | `warn` | the project's vendor list does not allow the make (the part is still offered, listed after those that are on it) |
| 24 V DC supply | `warn` | the part's supply differs from the supply of the row's saved part (**built**: the API compares them, `supply_marks`; the design said the station's, `supply_note`); the words are the API's, "<voltage> supply", shown only then |
| Assumed power, Assumed inrush, Assumed ports, Assumed mounting, or Assumed figures | `warn` | a sized figure rests on an `assumed` source (ADR 0037); one figure names itself, several say "Assumed figures" and the tooltip lists them. The Library list says "Assumed" alone (`Assumed mark`) |
| Draft, Reviewed | `warn`, `info` | the part's state; a released part shows nothing |
| Obsolete | `bad` | the part's state; its reason line names the successor |
| Partial record, Unverified record | `plain` | the device database's grade for the part; **a confirmed record shows nothing** (three badges that all say "fine" are noise, plan rule 4) |

At most two marks are drawn, worst first, then "+2" in muted text with the rest in its tooltip. A mark is a word with its icon, never colour alone.
"Record" in the last row keeps the two systems apart: the device database's grade of the *record* (`verified`) is not the model's `sources` of a *figure*.
Plan L9 later makes them one; N19 only stops the one hiding the other.

**Search.** Every word typed must match somewhere in the part's make, model, ordering code, part id, **description**, role or tags (so "moxa 24-port"
works). Matching ignores case, spaces, dashes and dots, so "rst2228" finds "RST-2228" and "-40" finds "-40 °C". The list keeps the order the API gave: the current part first,
then the parts on the vendor list, then the rest by make and model. **Plan M140 (built, M166 and M168) amended this paragraph:** the description, with each `{placeholder}` removed, is searched (it was left out
because it is a template, "LAN-{lan} Industrial Ethernet switch"), and the search is the one function the Library shares ("Part search" below).

**Tags and chips.** The tags are the library's (M101): category and level, ports by speed and medium, the port count, supply, dual
supply, temperature class, rack mounting. The API sends each tag with its group, because grouping tags by their text is a
classification and the UI decides nothing.

| Group | Tags (M101) | A chip? |
| --- | --- | --- |
| Category | "Network switch", "Workstation", "SFP"… | only when the list spans categories (Add a hand-written panel, Spares, Loose material) |
| Level | "L1 switch", "L2 switch" | only when the list spans levels |
| Ports | "1G SFP", "10G SFP", "100M MM", "1G RJ45", "1G MM" | yes |
| Port count | "24-port" | no: it has too many values; typing "24-port" finds it |
| Supply | "125 V DC", "24 V DC", "230 V AC" (**built:** "Dual feed" is its own yes-or-no chip, as in the Library, M140-10) | yes |
| Temperature | the tag "-40 °C", **drawn as "Rated to −40 °C"** (built) | yes |
| Mounting | "Rack", **drawn as "Rack-mount"** (built, M140-10) | yes |

A chip is a toggle (`aria-pressed`) with the number of listed parts that carry its tag. It is drawn when some, not all, of the listed parts carry it,
or while it is pressed, so a chip that cannot narrow the list never appears. Inside a group the chips add (1G SFP or 100M MM); across groups they narrow
(1G SFP and 125 V DC). The row of chips is a `toolbar`: one tab stop, ← → move, Enter or Space toggles. The Library's own filters (plan N2) use the
same groups and words, so a figure is called the same thing in both places.

**What the row offers, and why a part is not offered.** The API decides what a row offers (`parts.row_choices`, Q74 (a)); the picker shows it
and says it. Four places say so:

1. **The rule line** names what is offered, in words ("L2 switches, and the alternatives of the row's part"). A part of another category is never listed, and the
   line says which category the row takes.
2. **The last option** is "Show 5 parts not offered for this row" with "Another level, an alternative of another part, or obsolete. Each says why." under it;
   Enter or a click opens a group, "Not offered for this row", under the offered parts. It replaces *Search all parts*, which offered the same parts without
   saying why they had been left out. The option turns into "Hide the parts not offered".
3. **Each part not offered carries its reason** on the line under its name, with the `info` icon and in text colour, in the API's words:
   "An L1 switch. This row takes L2 switches." · "An alternative of Moxa PT-G7728, not of this row's part." · "A low-tier alternative to Siemens RST-2228 (24 MM), not to this row's part." ·
   "Obsolete. Siemens RST-2228 replaces it." (or "Obsolete. The library names no successor."). A part not offered can still be picked, as today;
   a part picked from this group stays in the row's list.
4. **A search that finds nothing offered** says so and counts what it found outside: "No part matches "rs20". 1 part that this row does not offer matches." with *Show them*.

A list that offers every part (Spares, Loose material, a new library device's "Start from") has no rule beyond "Any library part" (**where a substation's part is picked the rule line reads "The parts as ordered on Parts, and any library part"**, M183), no last option and no group of parts not offered.

**As ordered on Parts (M183, #568; built, no earlier design).** A Parts row that sets a part number, overrides or an SFP choice has its own *as-ordered* part, a derived part (ADR 0024); a spare line or a panel's device that takes it carries the row's part number and figures. The first build of the picker left these out
(right for a Parts row's own part, wrong for a place that keeps a part of *this design*), so Spares and the panel editor lost them until M183. The picker has a second loader, `App.substationParts` (the `substation_part_picker` endpoint: the same list plus these parts), for the places that place or keep a part of this design;
`App.allParts` (every library part) is for the others, and the Library's fields use `App.libraryParts` (the library with the pending changes applied, M178). A row of the group is named by its **Parts row's label, a colon and the part's name** ("Gateway: SEL-3555"), and its facts lead with
what the row changed ("Part number 3555-GW-X1 · 1 override · 24 V DC · 73 W · 3 U"). It is the list's first group, in the order of Parts. It is drawn only when the substation has such a part (the example has none: its two lists are the same), and a search filters both groups. The field then reads "Gateway: SEL SEL-3555".

**States.**

| State | What the popover shows |
| --- | --- |
| Reading | "Reading the parts…" in the list, `aria-busy`; the search is usable |
| Nothing in the category | **Built as a line on the row, not in the popover** (the field is not drawn, so nothing opens): "The library has no KVM parts yet." (the design added "Add one in the Library."). A category with no part is disabled in *Add a device* with the same words |
| No library installed | "No library is installed. Import one in Library › Import update." **Not built in the picker** (the top bar's library chip and the Library say it; whether Parts and the picker should too is not checked here) |
| No match | "No part matches "xyz"." and one recovery: *Show them* (parts not offered match), *Clear the filters* (chips are on), or "Check the spelling, or search by make, model, ordering code or a figure such as 24-port or 125 V DC. If the library lacks the part, add it in the Library first." |
| Could not read | The failure block in small form: "The parts could not be read." and *Try again* |

**Keyboard** (WAI-ARIA combobox; focus stays in the search, `aria-activedescendant` names the option).

| Key | Does |
| --- | --- |
| ↓ on the field | Opens the picker |
| Type | Narrows the list; the first match is active; a polite line announces "12 parts" |
| ↑ ↓, PgUp, PgDn | Move the active option by one or by eight; Ctrl+Home and Ctrl+End jump to the ends |
| Enter | Picks the active option, closes, returns the focus to the field. On "Show … not offered" it opens or shuts the group and keeps the picker open |
| Tab | From the search to the chips (one stop), then to the end of the popover; leaving it closes the picker without picking and returns the focus to the field |
| ← → in the chips | Move between chips; Enter or Space toggles |
| Esc | Closes without picking and returns the focus to the field; it does not close a dialog the picker is in |

**Accessibility.** The popover is a `dialog` labelled "Pick a part: Part for L2 switch". Each option is read as its name, facts, marks and reason, so no meaning
sits in colour or in a tooltip only. The count is a `status`. With reduced motion the popover does not rise. Text is 12 px at least; the active option is
`actionSoft`, never an outline that could be read as the focus ring.

**What changes from the built Device picker.** The 8-match cap goes (the list scrolls); a row with 12 parts or fewer no longer gets a plain select; *Search all
parts* becomes the group with reasons; the data-quality badge shows only when it is not confirmed, and the model's assumed figures and a part's state
show for the first time; the sub-line's supply voltage stays; search and chips are new; the picker opens inside dialogs.

**Where it is used** (read from the code at M191, main at `f163bfa`; the rows are those of `screens.md` "Part picking everywhere"). **Every row is built; none is left.**

| # | Where | Built | Loader, and what the list leads with | Opens |
| --- | --- | --- | --- | --- |
| 1 | Parts, the part of every row, and the set-up card's rows | M168 (#548) | the row's own list (`part_picker`), no heading | on a press, ↓, Enter or Space |
| 2 | Parts › *Add a device* | M168 | the category's list, the field starts empty | with the dialog |
| 3 | Parts › the SFP choices and the accessory | M168 | their own lists, "Automatic: …" first | on a press, ↓, Enter or Space |
| 4 | Panel editor › *Add device…* on a hand-written panel | M181 (#560) | `App.substationParts`: "As ordered on Parts", then "Library parts" | with the dialog "Add a device to <cabinet>" |
| 5 | Panels › *Add hand-written panel…* › First device | M188 (#572) | `App.substationParts` | **waits** for the field (the focus starts in Name) |
| 6 | Loose material › *Add from library…* | M187 (#570) | `App.substationParts` | with the dialog |
| 7 | Spares › *Add item…* › Library part | M182 (#558) | `App.substationParts`, "Free text (no library part)" first | with the dialog |
| 8 | Library › *Add device…* › Start from | M178 (#563) | `App.libraryParts` (the library with the pending changes), "A blank device" first | on a press, ↓, Enter or Space |
| 9 | Library › Device editor › Parts it brings (each child part and loose item) and **Successor** (M184, #569, "None" first); Catalogues › Housekeeping (each role, "None" first for the optional roles) | M178, M184 | `App.libraryParts` | on a press, ↓, Enter or Space |
| 10 | Library › Alternatives and *Use this instead* | stays as designed | the same row in a list, not a part field | |

One call to `App.partField(id, cfg)` draws a field and `App.openPartPicker(id)` opens it; the comment on `partField` in `picker.js` lists the settings (`load` or `list`, `none`, `placeholder`, `onPick`). A part id typed by hand is found by the search. **Two differences a user can see:** the Library's *Start from* used to list the active version's parts and now lists the library with its pending changes, so a device added in the pending set can be copied and one pending deletion is not offered (M178); and a successor id that is not in the library can no longer be typed (it was always refused; M184). Loose material's old list showed one data-quality badge and the part id under each name; the picker shows its own marks ("Assumed power", "Unverified record") and finds a part by its id (M187).

**Not built in the picker: the "No library is installed" state.** It is the only state of "States" above that is not built, and it stays a recorded gap: the top bar's chip and the Library say it.

### Part search (plans N2 and N19, M140: one behaviour)

**Built on both sides (the Library's M166, plan N2; the picker's M168, plan N19).** Workflow finding 13: a part cannot be found by what it does. The Library's search box and the part picker's search box are **one function, written once** (`App.partFind(query, part)`), so a word that finds a part in one finds it in the other. The function lives in `screens-library.js`, where the Library list calls it; the picker on Parts calls the same one (`find` in `screens-parts.js`). The picker's own search paragraph above says what it matched on; this section is the rule.

| Rule | Behaviour |
| --- | --- |
| **Words** | The query is split on spaces. **Every word must match**: "moxa 24-port" is a Moxa part with 24 ports |
| **Matching** | A word matches when it appears **anywhere** in a field, not only at the start. Case, spaces, dashes, dots and every other mark are ignored on both sides, so "rst2228" finds "RST-2228" and "6gk6222 6ab00" finds "6GK6222-6AB00". A word of digits only matches any number in any field ("40" finds "2740" and "-40 °C"): the filters are the exact route |
| **Fields** | make, model, ordering code, part id, **description**, the role (the category's name, and the level, "L2 switch"), the tags, and the port count written as the tag writes it ("28-port") |
| **Description** | Searched, with each `{placeholder}` taken out (the API supplies it that way). The N19 picker left it out because the template has placeholders; seven parts lack a make or a model (a spool and a splice holder with no model, four cables with no make, the patch cords with neither) and are known only by it. **This amends the picker's Search paragraph** |
| **Why it was found** | When the row shows none of the text a word matched, the row says so in muted text on a line of its own: "Code 6GK6222-6AB00", "Part ID RST2228-L2", or the description. Tags and the role are on the row already |
| **Placeholder** | "Search make, model, code, or a figure such as 24-port" in both; the Library's box is 400 px wide so it reads whole |
| **Nothing found** | The sentence of the list's own empty state; the picker's and the Library's both end "Check the spelling, or search by make, model, ordering code or a figure such as 24-port or 125 V DC." |
| **A part with no tags** | A part added in the app has none until its owner types some. It is found by everything else, and by "28-port" because that word is read from its ports. Its filters work (they read fields, `screens.md` "Library list") |

**What differs, on purpose.** The picker keeps the API's order (the row's part first, then the vendor list) and shows the reasons a part is not offered; the Library keeps the library's order or the sort and folds alternatives
under their original, opening one that only an alternative matched. The picker's chips are tags in groups; the Library's filters read the same facts from fields, so the two agree wherever a part has tags, and the Library is right for a part
that has none. **Two words changed in the picker's chip table** (question M140-10, built): "Dual supply" becomes the single chip "Dual feed", and "Rack" becomes "Rack-mount", each its own yes-or-no chip across groups, because the tags read
"dual feed" and "rack" and a "Dual supply" chip inside the Supply group would mean "125 V DC or dual".

**Tests (`library-parts`, `parts-network`):** both screens call the one function; "moxa 24-port" finds the one Moxa part with 24 ports in 1.28.0 (SEL-2730M-EXT.MOXA-HIGH, the PT-G7728) and no other Moxa part; "6GK6222-6AB00" finds by code and the row says "Code"; "rst 2228" finds "RST-2228"; a part with
no `tags` is found by "28-port"; a description-only part ("fiber management spool") is found.

### File picker field
A mono text field showing the path, plus a "Browse…" secondary button that
opens the native Windows picker. Paths are never typed blind: invalid paths show
an error on blur.

### Drop zone
Dashed 1 px border, centred icon, title, helper text and a primary "Choose
package…" button (the click path is always available; drag and drop is a
shortcut). Drag-over: `actionFaint` fill and cobalt border. Keyboard: focusable,
Enter or Space opens the picker.

## Navigation

### Tabs
Horizontal text tabs with a 1 px rule under the list. Selected: semibold heading
colour with a 2 px cobalt underline. `role="tablist"`, roving tabindex, ← →
move and select, Home/End jump (Home/End are not in the prototype). A tab can carry a small error badge when its
panel has a problem. A tab whose form holds unsaved changes carries the **Changed marker** (a 6 px `warning`
dot after the label, "(2 unsaved)" for screen readers, and a `title` "2 unsaved changes in Overview"); a
refused value turns the dot red ("(1 to fix)"). Every page with several tabs and one save bar does this
(Project, Settings, the panel editor). Tab panels are labelled by their tab. Used for sections of
a record (Panel: Enclosure, Devices, Port plans, Options, Document, YAML) and
for workbook sheets in Preview.

### Breadcrumbs
`Panels › PSA Cabinet - 001`, 13 px, muted; the parent is a link. Only on
screens that are one level inside another.

## Data display

### Table
The core component. Sticky header row (`surfaceSunken`, 12 px uppercase labels,
tracking 0.04 em), 28 px body rows (36 px in comfortable density), 1 px row
rules, 13 px text, tabular numerals, 10 px cell padding.

| Feature | Behaviour |
| --- | --- |
| Row hover | `actionFaint` fill. |
| Clickable row | Whole row opens its record; `tabindex="0"`, Enter or Space activates, cursor pointer. |
| Selected row | `actionSoft` fill, `aria-selected`. |
| Inline controls | Compact 26 px inputs and selects in cells. |
| Two-line cell | Primary text, then a 12 px muted sub-line (mono for ids). |
| Group separator | An empty bordered row (spec: groups E–H) or a `surfaceBand` row. |
| Merged cell | `rowspan` for a parent tag over its child rows; the issued sheet merges them too. |
| Revised cell | `#FFFF00` fill with dark text, in the Workbook preview, on cells the engine marks as revised (there is no switch for it). |
| Empty | One row with a sentence that says what to do ("Clear the filter to see all 71 rows."). |
| Footer | 12 px strip with row counts or notes. |

Columns: numbers right-aligned, text left, status last. Headers are real `th`
with `scope`. Tables never wrap ids; descriptions wrap only where marked.
Horizontal overflow scrolls inside the table, the page never scrolls sideways.
Sortable columns (library, projects) show a sort button in the header with
`aria-sort`; not all prototype tables implement sorting. The Library list's headings are specified in full below
("Sortable column heading", plan N2, built).

### Sortable column heading (plan N2, M166; built)

Built as designed (Ali, 2026-11-29); the Device column sorts by the name as the row shows it (`screens.md` "Departures in the built app"). UI critique 31: no table can be sorted. The Library's Devices list is the first; the same heading serves Home's projects and any later table.

| Aspect | Spec |
| --- | --- |
| **Markup** | `<th scope="col">` with `aria-sort` set to `ascending`, `descending` or `none`, holding one `<button>` with the heading's words, an icon and a hidden suffix |
| **Icon** | Unsorted: the `sort` icon (two arrows) at 55% opacity. Ascending: `chevu`; descending: `chevd`; both 12 px, in `actionText`, and the heading's words in the heading colour |
| **Cycle** | Ascending, descending, then none (the table's own order). A different heading starts at ascending |
| **Suffix** | Hidden text after the words: ", not sorted. Press to sort" · ", sorted ascending. Press to reverse" · ", sorted descending. Press to return to the library's order" |
| **Target** | At least 24 px high (`size.target.min`); the focus ring is 2 px `focus`, 2 px outside |
| **Empty values** | Rows with nothing in the column come last in both directions |
| **Announced** | A polite status line, "Sorted by ports, most ports first.", and the table's foot says the same in words with a link back to the table's own order, so the sort is never shown by an icon alone |
| **Keys** | Enter and Space on the button; no key sorts from a cell |

### Badge
20 px, 12 px medium text, 2 px radius, soft fill, optional 12 px icon. Kinds:
ok, warn, bad, info, plain. Always text, never a bare coloured dot.

**State badge.** The badge that shows the state of a check uses only the six words of
[`states.md`](states.md) (Error, Failed, Warning, Passed, Skipped, Not checked): `bad` with the `error`
icon for Error and Failed, `warn` with `warn`, `ok` with `check`, `plain` with `info` for Skipped and
`plain` with `help` for Not checked. "Accepted" (`info`, `check`) replaces Warning on an accepted
warning.

Data-quality badges map the device-database `verified` level:
Confirmed (ok), Partial (warn), Unverified (plain).

In the Alternatives table, `same_as` means a tier reuses the part number of a
named lower tier. Show it as one row spanning those tiers (for example
"Low, Mid"), not as duplicate rows. The prototype data has no such case yet.

### Key-value list
Two columns, 180 px label (muted) and value (wraps anywhere for long codes).
Used for device and package details.

### Metric row
A single bordered strip of three figures, 24 px light weight over a small label.
Used on the Power and Heat Calculations tabs for the headline results. Figures
are tabular and carry units.

### Code view (YAML)
Mono 12.5 px with a line-number gutter, scrolls inside a bordered box. Syntax
colours use tokens (key = `actionText`, string = success, number = warning,
comment = muted). An error line gets `dangerSoft` background, a wavy underline,
a red line number, and an error message under the editor ("Line 17: …").
"Apply to form" is disabled while any error remains; "Revert" restores the
saved file.

### Diff list
For the library import preview. A disclosure per group (Added, Changed, Removed,
Catalogues, Device-database files) with a count badge. Changed parts list the
field names that differ. Added and changed groups open by default only when
small. Mirrors the dry-run output of the library package work.

## Feedback

### Banner
A tinted box with a full 1 px border, an icon, a title in semibold and a
sentence, and an optional action on the right. Kinds: info, ok, warn, bad. Bad
uses `role="alert"`, the rest `role="status"`. One banner per message; never
inside a card.

### Failure block (plan G2)
The block a page shows when it asked the app for its data and the call failed. It replaces the
"Reading…", "Generating…" or "Running the engine…" line that today stays for good, and the error text
that today sits in the page's lede. A failed load is never a dead end: the engineer can try again,
see what the problem is, and go to the input that caused it.

It is not an empty state (those are never for errors), not a toast (an error toast is for an action
that failed, not a page with nothing to show) and not the **banner** (a banner sits above content;
this block *is* the content). The page head (title and lede) stays above it, so the screen is still
named and the rail still shows where the engineer is.

**Anatomy**, top to bottom, in one bordered box (`dangerSoft` fill, 1 px `danger` border, 2 px radius,
16 px padding, 12 px between parts, 640 px wide at most, left-aligned under the page head):

1. **Icon and title** on one line: the `error` icon in `dangerText` and a semibold 15 px title naming
   what could not be done, in the engineer's words: "Could not read the substation".
2. **Message**, 14 px, at most 70 characters wide: what is wrong and what to do, by the pattern in
   [`states.md`](states.md) section 7 ("Panel PSA Cabinet - 001: the main MCB is set to 7 A, but the
   MCB set has only 6, 10 and 16 A. Choose one of them."). Names, not keys: no file name, no YAML key, no
   panel id. When the app has only an internal error the message is the fixed sentence "Something went
   wrong inside the app while reading the substation. Nothing was changed. Try again."
3. **Actions**, a row of up to four, in this order:
   - **Go to the field** (only when an input caused the failure), a button that names the field in
     its accessible name ("Go to the field: Main MCB rating, PSA Cabinet - 001"); it uses the same
     place-finding as the Checks table's *Go to the field*.
   - **Retry**, which calls the page's endpoint again.
   - **Open Checks**, a link to `#/checks`. Left out on Checks itself, and on a page whose failure is
     "Checks could not run".
   - **Copy details**, a ghost button that copies the technical text (exception, key, file, line) to the
     clipboard for the person who supports the app, and says "Copied" in a toast. The technical text
     is never shown on the screen. Shown only when the app has technical text.

**Primary button.** One primary per block (the rule for the screen area): **Go to the field** when
present, because Retry cannot fix an input; otherwise **Retry**. The other actions are secondary or
a link.

**Titles.** One per page; the message follows from the failure.

| Page | Title |
| --- | --- |
| Substation (Settings) | Could not read the substation |
| Checks | Checks could not run |
| Workbook preview | Could not build the workbook preview |
| Panels | Could not lay out the panels |
| Loose material | Could not read the loose material |
| Panel layout | Could not draw the panel layout |
| Build (also; `waiting()` is shared with Checks) | Could not read the substation for the build |
| Spares (M148) | Could not read the spares list |

**States**

| State | Appearance and behaviour |
| --- | --- |
| Loading | Not this component: the page's own line with `aria-busy="true"` ("Reading the substation…"). It lasts only while the call runs |
| Failed | The block. `role="alert"`, so the title and message are announced once. Focus moves to the block (a `tabindex="-1"` container) when the page was just opened, and stays where it is when the block replaced a page the engineer was already using |
| Retrying | The Retry button is busy (spinner, "Trying again…", `aria-busy`, clicks ignored). The block, the message and the other actions stay; the page does not flash. A polite live region announces "Trying again." |
| Failed again | The message is replaced by the new one. Focus returns to Retry. The live region announces "Still could not read the substation." The block never counts attempts |
| Recovered | The block is replaced by the page and focus goes to the page's heading. No toast: the page itself is the confirmation |
| Left and came back | Leaving the page forgets the failure: coming back loads again. The block is never remembered across visits |
| Offline engine | Not this component. "BOM Generator could not reach its engine" keeps its own page |
| An expected "no" | Not this component. An answer such as "No panel layout: 2 errors block it" is a banner with its own text; the block is for a call that failed |
| An engine stop | Not this component either: the call succeeded and its answer is "the engine stopped". Checks shows one Not checked row and Spares a `bad` banner "Nothing to show.", each with "The checks stopped inside the app. Nothing was changed." (or "The spares list …"), the engine's own sentence under it as a muted line, and *Copy details* (`states.md` section 7.1: the engine's sentence stays on the screen because it often names what to fix). The failure block's rule "the technical text is never shown" is for an exception, not for a sentence the engine wrote to be read |

**Focus order** inside the block: the title is not focusable; Tab goes Go to the field, Retry, Open Checks,
Copy details, then on to the page behind the block (the rail and bar come before it as usual). The
focus ring is the standard 2 px `focus` ring, offset 1 px. Every action is at least 24 × 24 px (the
buttons are 32 px).

**Replaces, page by page**

| Page | Today (built app) | With the block |
| --- | --- | --- |
| Substation (`screens-substation.js`, `waiting()`) | The page head's lede shows the error text and a toast; the page never loads | Block under the head |
| Checks (`screens-verify.js`, `waiting()`) | Same, lede and toast | Block, no Open Checks link, title "Checks could not run" |
| Workbook preview (`screens-preview.js`) | Lede "Running the engine…" is replaced by the error text, no way to retry | Block |
| Panels (`screens-panels.js`) | Lede "Laying out the panels…" is replaced by the error text | Block |
| Loose material (`screens-loose.js`) | Lede "Reading the list…" is replaced by the error text | Block |
| Panel layout (`screens-device-preview.js`) | "Generating the preview…" stays for good; the failed call marks the page loaded with nothing to show | Block |
| Build (`screens-verify.js`, shared `waiting()`) | Same as Checks | Block |
| Spares (`screens-spares.js`, M148, #512) | "Reading the spares list…" stayed for good when the call failed | Block under the page head, title "Could not read the spares list", doing "reading the spares list", with Open Checks. A stop of the engine is not this block: see the state table above |

**For the owners.** `ui.js` holds one `App.failure({ title, message, field, retry, checks })` that
returns the block; each page asks it when its cache holds an error, and its Retry sets the cache back to
idle and renders. The message passes through the pattern in `states.md` section 7 before it is shown.
The component adds no colour and no icon to the design; it uses `banner--bad`'s tokens.

### Toast
Bottom right, navy, 3.6 s, for confirmations of a completed action ("Saved
project.yaml", "Deleted GIS Substation 02. Backup saved."). Announced
politely in a live region. A toast for an undoable action carries an **Undo** link
button and stays 8 s ("Pinned Gateway (pair) to panels 3 and 4"). The time left is kept
while the pointer is over a toast or the focus is on its Undo. The toasts come first in the
tab order, so after a removal redraws the page the next Tab is Undo. **A toast never hides what the page
holds:** while one is showing, the content gets bottom padding equal to the stack's height, so the end of the
page scrolls clear of it; the stack docks above the status bar, at most 560 px wide, at most three toasts
(the oldest that is not an error goes first).

An **error** toast (a refused save, a call that failed) does not go by itself: it stays until
its **Dismiss** button (the `x` icon) closes it, and it is announced as an alert (plan G3).
Anything the user must act on in place still belongs in a banner or on the field.

### Dialog
Modal, 520 px wide, 4 px radius, scrim over the window. Used only when the task
needs protected focus: creating a project or substation, importing or exporting
a project file, adding a hand-written panel, choosing a move destination,
confirming a reset, a rollback or an overwrite. Anatomy: title, body, footer with
a secondary "Cancel" and a primary action named for what it does. On open the
focus moves to the dialog's first text field, so a name can be typed at once; a
dialog with no field (a delete, a confirmation) opens on its first button, which
is Cancel. Enter in a text field presses the primary action; a delete has no
primary action, so Enter never deletes. Focus is trapped inside, the page behind
is inert, Esc cancels, and focus returns to the trigger. A click beside the
dialog closes it only while nothing has been typed in it (plan G4). A dialog
never holds a form longer than five fields; use a screen for more, or split
the dialog into steps.

**Reference dialog (plans D7 and N16, M169; built).** A dialog that is read, not filled in: the Keys and words window. It is **720 px wide** (the window less 32 px when that is less), at most the window's height less
64 px, the body scrolls and the title and footer stay. It holds no form, so the five-field rule does not apply; it keeps every other rule (focus trapped, the page inert, Esc closes, the focus returns). It opens on its
first tab. The footer has one primary button, **Close**, and at the left a muted sentence. The tablist is the Tabs component with its arrow keys; the panel is `tabindex="0"` so a keyboard user can scroll it. Specified in
"Keys and words dialog" below.

**Two-step dialog (plan N8, M126).** A dialog whose task has two parts that each fit five fields. Anatomy: the
title as usual, then a muted 12 px "Step 1 of 2" after it in the same heading (so the accessible name reads
"New substation Step 1 of 2"); the body of the step; the footer.

| Part | Rule |
| --- | --- |
| Footer, step 1 | Cancel (secondary), **Next** (primary). When the choice made on step 1 leaves nothing for step 2, the primary reads for what it does ("Create substation") and the "Step 1 of 2" text goes: the step count is only shown while it is true |
| Footer, step 2 | **Back** (ghost, with the back icon, at the left edge), Cancel (secondary), the action named for what it does (primary) |
| Focus | Step 1 opens in its first field. Next and Back move focus to the first field of the step they show |
| Enter | Presses the primary action of the step: Next on step 1, the final action on step 2. A step that is not valid (an empty name) refuses it: the field is marked, focus stays in it, nothing advances |
| Back | Keeps what was typed on both steps; nothing is read again from the engine |
| Esc | Cancels the whole dialog, as for any dialog. An outside click closes a dialog only while nothing in it has changed (G4); from step 2 on it never closes |
| Size | 520 px wide on both steps; the second step may be shorter, the dialog is not resized in width |

### Start the next revision (plan N15, M170; built)

**There was no design before the build** (decision D2 of 2026-11-29: *Build a draft* stays the main button, and this is a convenience added to it); this section records what was built, from the existing
Button and Dialog. Behaviour and refusals are in [`editing.md`](editing.md) "Start the next revision".

| Part | Spec |
| --- | --- |
| **Button** | **Start the next revision…** on Build, a secondary button in the row of the two Build buttons, after *Build as issued…*. **Drawn only while the register's revision is already issued** (the state in which *Build as issued…* is disabled); it is not disabled for any other reason except while a build runs. `aria-describedby` its note |
| **Its note** | Muted 12 px, beside the button like the other two: "Sets a new revision and issue date on each document of this substation." |
| **A second entry: Project › Documents (M180, #559; built, no design before it)** | Each substation's band in the register, while that substation's current revision is already issued (Build's own test), reads **GIS Substation · 3 documents · [+ Add] · Rev 02 issued · [Start the next revision…]** (since M185, #567, each button follows the words it acts on; the band before M185 had *Add* at the right end). The button is a ghost small button with `aria-describedby` the "Rev 02 issued" note, and it opens **the same dialog for that substation** (`App.nextRevision(sub, after)`; Build passes its own substation): the same words, refusals and Undo. A band whose revision is not issued reads **Name · N documents · [+ Add]**. While the register has unsaved edits both buttons are disabled with the title "Save or discard the changes first". **After a start** the table shows the new revisions and the date, the Assumed marks on those dates go (the engineer stated the date) and the focus is on the Rev field of the band's first document; **after Undo** the old values and marks are back and the focus is on the band's button. The reply of the project page gains `issued_rev` on each substation row |
| **The note under *Build as issued…*** | While the revision is already issued: "Rev 02 is already issued. Start the next revision to issue again." (it read "… Change the revision in the register to issue again."; `states.md` section 5.5) |
| **Dialog** | The Dialog component, 520 px, title **Start the next revision**, no step count. Opens with the focus in the first "New rev" field |
| **Lede** | "Gives each document of this substation a new revision and issue date, so Build as issued… can record the next issue. The issues already recorded stay as they are." |
| **Table** | One row per document of the substation (the BOM and each calculation sheet), caption "Documents of this substation" (hidden), columns **Document**, **Rev now**, **Date now**, **New rev**. Document: its title, with its number in muted mono under it when they differ, else the number in mono. Rev now and Date now are mono and read-only; **New rev** is a mono text field named "New revision, <document>" (hidden label), filled with the revision that follows, empty with the placeholder "Type it" where the app cannot tell |
| **The ask line** | Only when a field is empty, `small`: "Type the new revision where it is empty: the app cannot tell what comes after Rev Z." (one "Rev …" per document that needs it, joined) |
| **Date field** | A Field, label **New issue date**, mono, filled with today's date, help "Written as YYYY-MM-DD. Today unless you change it; every document above gets this date." |
| **Refusals** | A `bad` banner above the footer in a live region (`aria-live="polite"`): the sentence of the refusal, with the dialog still open and the button free again (`editing.md`) |
| **Footer** | **Cancel** (secondary), **Start the next revision** (primary, busy while it writes). Cancel and Esc write nothing |
| **After** | The dialog closes; the focus goes to *Build as issued…*, which the write has just enabled; the toast **"Next revision started: Rev 03"** with **Undo**. Undo gives "Back to Rev 02" and puts the focus on *Start the next revision…* |

The wording is the built one; the screen decides nothing: the revision that follows, the refusals and the date check come from the backend (`revision.next_rev`, `app/output.py`).

### Keys and words dialog (plans D7 and N16, M169; built)

**Built as designed (Ali, 2026-11-29)** in `keys.js` (loaded after `ui.js`; `dialog()` takes a variant class, `dialog--ref`). The window behind the Keys and words button and the `?` key; the screens' side is in `screens.md` "Keys and words". Prototype: Prototype states ▸ Keys and words.

| Part | Spec |
| --- | --- |
| **Title** | "Keys and words", 18 px, `aria-labelledby`. No "Help" and no "User guide": the product has none |
| **Tabs** | **Keys**, **Words** (the Tabs component; ← → switch; the panel is the one `tabpanel`, labelled by its tab) |
| **Lead line** | 12 px muted, above the first block: "The keys of this screen come first. Then the keys that work everywhere, and the other screens'." (or, on a screen with none, "The keys that work everywhere come first. A screen with keys of its own lists them below.") |
| **A block** | An `h3` (14 px semibold; "On this screen: " before the current screen's title), an optional muted note (12 px), then a two-column table: keys (200 px, no wrap) and what they do (13 px). Rows have a hairline rule; no zebra |
| **A key** | `kbd` (11.5 px mono, 1 px `borderControl`, 2 px bottom border, 3 px radius): "Alt+↑", "Ctrl+Z", "Esc". Two keys that do the same are joined by a muted "or"; keys pressed together are written with "+" in one `kbd`. Arrows are the characters ← → ↑ ↓. Nothing here is an image |
| **A word** | A two-column definition list on the Words tab: the word (170 px; for a check word, the **state badge** of `states.md`, so the icon and colour match the screens) and one or two sentences. Group headings are `h3` |
| **Footer** | Left, muted 12 px: "Press `?` to open or close this window." Right, **Close** (primary) |
| **Focus** | Opens on the active tab. Closing returns the focus to the Help button, or to the element that had it when `?` opened the dialog |
| **Tab row** | **Built: the tab row has 4 px of padding** (`space.1`, with `overflow: visible`) so the tab's focus ring is not cut by the scrolling body; seen cut in the first build, now whole on all four sides |
| **Scroll** | The body scrolls; at 960 × 540 the dialog is about 476 px high and the body 300 px. The scroll position is not kept between openings; the block of the current screen is first, so it is on screen |
| **Source of the rows** | The registry `App.registerKeys`, one entry per screen, written by the screen that handles the key. The dialog formats; it owns no key. The words are one list in one file. Who registers what is in `screens.md` "Keys and words" |

Measured in the prototype at 1280 × 720: the dialog is 720 × 656 px, its body 542 px and scrolls (the Keys tab is 1,637 px of content with the library's block first, the Words tab 1,237 px). Nothing is clipped.

### Save bar
Fixed to the foot of the content area while a form page has unsaved changes; it has a
1 px top rule and a soft upward shadow, and spans the content width. Left: a
warning dot and "3 unsaved changes · saved to substation.yaml". Right: Discard
(secondary) and Save changes (primary, with `Ctrl+S` as a keycap). While a field is
invalid the text turns red with the error icon ("1 field needs fixing before you
can save."), Save is disabled and the text moves focus to the first invalid field.
The whole sentence is one control; "needs fixing" and "before you can save" are never
split apart. `role="region"`, labelled "Unsaved changes". Rules in [`editing.md`](editing.md).

### Changed marker (v0.2)
Marks a value that differs from the saved file until it is saved or discarded. It is a
6 px dot in `warning`, placed before the field label, or at the start of a table cell
for an edited cell, with "changed" for screen readers (`<span class="sr-only">`).
A new table row gets the dot in its first cell only. A list edited as a whole (port
groups, child parts) keeps the *Changed* badge on its heading. The control itself
keeps its normal fill and border, so an error state still reads.
- **Never the yellow.** `highlight.yellow` means "the workbook will highlight this cell
  as revised" (Preview and the sheets only, design-language "Colour"). An unsaved edit
  painted yellow would read as a revision.

### Assumed mark (plan N8, M126)
Marks a value the app filled in and the engineer has not confirmed. A `warn` badge (20 px, 12 px medium
text, 12 px `warn` icon) reading **Assumed**; it is the same badge as "Assumed date", "Assumed power" and
"Assumed inrush". It sits at the right end of the field's label row, so the control keeps its normal
fill and border and an error state still reads. It never changes the control. **Built (#544, M163; ADR 0046 accepted by Ali, 2026-11-29), with one departure: the badge and the *Confirm* button sit
beside the field's `<label>`, not inside it** (inside, a screen reader read them as part of the field's name; `App.assumedRow` in `screens-projects.js` draws it for the dialog and for Settings), still at the right end of the label row, and the badge **describes the field**
(`aria-describedby`: "DC supply voltage, V", described by "Assumed"). **The two places #544 left are built since:** the "Confirm the design basis" step of the Parts setup card (M176, #561; "Setup card" below) and the clause on Build's issue line and in the *Build as issued…* dialog (M182, #558; `states.md` 5.5).

| Place | Behaviour |
| --- | --- |
| Dialog (New substation, step 2) | A status line above the fields ("Filled in from GIS Substation 01. **4 of 5 values are assumed** and stay marked until you confirm them here or on Settings.", `aria-live="polite"`) and a secondary small **Confirm all** at its right. Changing a field removes its mark (the engineer has stated it); Confirm all removes them all and is then disabled. No per-field button |
| Settings › Design basis | A `banner--warn` at the top of the tab ("**4 values are assumed.** They were filled in from GIS Substation 01 when this substation was created. Confirm each one, or change it. Checks warns until none is left.") with **Confirm all**; on each assumed field the badge and a ghost small **Confirm** button (accessible name "Confirm DC supply voltage"). Confirming or changing is a form edit like any other: the mark becomes the Changed marker with "Confirmed", and Save changes writes it |
| Label height | A label row that can carry the mark is at least 26 px high in every field of the form, so two columns of fields stay aligned whether or not a mark shows |
| Screen reader | The badge is text ("Assumed"); the Confirm button names its field |

It is never yellow (the revised-cell yellow is for the workbook) and never a seventh check state
(`states.md` section 2).

**On a library part (plan N19, built: the Library list's Data column in M166, the picker and the detail pane in M168).** The same badge names the sized figure that rests on an `assumed` source (ADR 0037):
"Assumed power", "Assumed inrush", "Assumed ports", "Assumed mounting", and "Assumed figures" when several (the tooltip lists them). **The picker's names are "Assumed power", "Assumed inrush", "Assumed ports", "Assumed mounting" and "Assumed input voltage"
(`_ASSUMED` in `parts.py`; the highest input voltage can carry a source too).** It shows
in the part picker, and as "Assumed" on the figure's own row in the detail pane. In the Library list's Data column, beside the data-quality badge, it is the short word
"Assumed" with the figures in its tooltip: the column is narrow, and at 1280 px the longer words squeezed the Supply column onto two lines (measured in the prototype).

### Pending bar
Like the save bar (same height, rule and shadow) with a warning dot, "3 pending changes · not applied yet.
Projects keep using 1.4.0 until you apply them.", *Discard all* (secondary) and *Review and apply…*
(primary link). Shown at the foot of the Library page while the pending set is not empty; it is a different
object from the save bar because it outlives a page and is never a leave-page warning.
`role="region"`, labelled "Pending library changes".

### Comparison list (alternatives)
A table of one device and its alternatives. The device's own row is first, tinted with the faint action
colour and labelled "This device". Numbers right-aligned in mono; each number that differs carries a **delta
chip** after it (`+5`, `−16`): a small mono chip with a sign, warning-tinted for higher and success-tinted for
lower, always with the sign so colour is never the only cue, and a `title` naming the comparison. The row
action is *Use…* with an `aria-label` that names both parts. The compact form (library pane) drops make,
ports, height and data quality, puts tier and make under the part id, and moves the chip under the number.

### Brand tabs
A tab list with one tab per brand and a *Default* badge on the default brand; beside it, a muted detail line
for the brand, *Make X the default brand* (secondary, hidden on the default) and *Add brand…* (ghost).

### Row menu
A "⋯" icon button at the end of a table row (`aria-haspopup="menu"`,
`aria-expanded`) opens a 200 px menu: Rename…, Create from this…, a rule, then
Delete… in danger colour. `role="menu"` with `menuitem` buttons; ↑ ↓ move, Enter
activates, Esc closes and returns focus to the button. The row's main action (Open)
stays visible beside it; the menu holds the rest.

**An item that has a key shows it (plan Q178 (2), M190, #571; built, no earlier design).** `App.rowMenu` takes an optional `key` per item and draws it at the item's right end in a `kbd` (the keys-dialog style, 11.5 px mono, `menu-key`, pushed right with `margin-left: auto`); the item also carries
`aria-keyshortcuts`. The Parts row menu names its two: **Move up `Alt+↑`** and **Move down `Alt+↓`**. An item with no key is drawn as before, so the Project page's menus do not change. This is rule (4) of "Where the keys are shown" in `editing.md` ("a menu shows the key where it offers the action"), which the Parts rows owed since M165.

### Setup card
A bordered box on a new substation's Parts page: "Set up GIS Substation 01" and a list
of steps. Each step has a status icon (done: green tick, current: cobalt info,
waiting: muted), a title, one muted sentence and an action when there is one. A step
is done when its data exists; the card disappears when all are done.

**The steps as built** (M176, #561, with the confirm step of plan N8): **Enter the number of field IEDs** ("It sizes the L1 switches. It is never listed in the BOM."), **Pick a part for each device** ("3 of 9 picked. L1 can be left to the sizing; the L2 switch is needed."), **Confirm the design basis**, **Look at the panels**
("Check the layout, then run Checks and build."; the design called this step "Show panel layout"). The confirm step is drawn only for a substation whose design basis was filled in by the app (ADR 0046): while values are assumed it reads "4 values are assumed. They were filled in from GIS Substation 01. Confirm them or change them." ("1 value is assumed. It was …")
with a secondary small link **Open Design basis** (Settings › Design basis); when the last is confirmed it turns done, "Every value was confirmed. Checks compares the parts with them."; a substation that never had a design basis filled in has no such step. **A departure from the design's words** ("4 values are assumed from GIS Substation 01"): the built sentence is the two sentences above.

### Progress
Determinate bar (6 px) with `role="progressbar"` and a step list beneath: done
(green tick), running (spinner, medium weight), waiting (muted). The step names
are the engine's stages, so the list reads as the real work.

### Empty state
A dashed box with a short heading, one or two sentences and one or two actions.
Used for first run and for lists with nothing to show, never for errors.

## Domain patterns

### Problem list row
Level badge, location (`file:line` and the field path in mono), message with the
recovery in muted text, and a "Go to field" action that opens the right screen,
tab and field. Errors sort before warnings.

### Engine result beside input
Under an input table (port plans), a footer strip reads "Engine result" with
the engine's output in mono (`=24+3 × 1000BASE-SX MM`). The UI does not compute
it; it updates after each validation run.

### Generated value
Values the engine produces (tags, derived HWIO) show in muted mono, read-only,
in the column headed "Generated …", so engineers can tell typed from derived.

### Override marker
Any input that overrides an engine rule (main MCB, HWIO points, terminal
quantities) shows a warning-coloured help line saying what it overrides and how
to return to the rule, and appears as a warning in Checks.

### Figures the engine uses (plan N19; built, M168)

**Built as designed (Ali, 2026-11-29; #550, in `screens-library.js` `figuresBlock`, the figures from `library_detail.py` `part_figures`, one call per selected part, `library_part_figures`).** The first section of the Library detail pane's Overview: every figure the engine sizes with, and
beside each where it came from, so the engineer judging a part does not open *Edit device* to see them. Prototype: **Prototype
states ▸ Part picker and where used ▸ Library: figures and sources**. **One departure:** "Not given" is written for **every powered part** (one not left out of the power total) on its
input range, inrush and mounting when it lacks them, where the design said "when the API says the part's category needs it". On psa-devices 1.31.0 that is mostly the inrush of a switch or firewall; a fan, a lamp or a relay with no input range also reads "Not given" there. The words of the built rows are in the
table: "Input range" reads "88 to 300 V", "88 V or more" or "up to 300 V"; "Inrush" reads "3 A for 10 ms"; "Rated power" reads "77 W, continuous" (the load type in lower case).

A list (`role="list"`, labelled "Figures the engine uses, with their sources"), one hairline-separated row per figure, in this order, each
only when the part gives the figure or the API says the part's category needs it:

| Figure | Value | The model's field | Source |
| --- | --- | --- | --- |
| Rated power | "77 W, continuous"; "Left out of the power total" for a passive part | `unit_power_w`, `load_type`, `excluded_from_power` | `sources.unit_power_w` |
| Supply | "125 V DC, 2 supplies" | `supply_type`, `voltage_v`, `power_supplies` | none recorded |
| Input range | "88 to 300 V" | `input_v_min`, `input_v_max` | `sources.input_v_max`, which covers the highest value only; the row says "for the highest value" |
| Inrush | "3 A for 10 ms" | `inrush_a`, `inrush_ms` | `sources.inrush_a` |
| Mounting | "Rack, 1 U", "DIN rail" | `height_u` (0 is DIN rail) | `sources.height_u` |
| Ports | one line per group by speed and medium, "20 × 1G SFP slot", "4 × 1G SFP slot, uplink", "24 × 100M MM" | `ports` | `sources.ports` |
| Fibre cores | "96" | `cores` | none recorded |
| Temperature | "−40 to 85 °C" | `operating_temp_c` | none recorded |

A row is a 96 px muted label, the value (13.5 px, tabular figures; a figure with several lines stacks them) and, at the right, the **source badge**; under the value, in muted
12 px, the **reference**. A figure the part should have and does not reads "Not given" in muted text, with no badge.

**The source.** `kind` is the word of the badge: *Datasheet*, *Contractor* and *Measured* are `plain` badges; **Assumed** is the `warn` badge with its icon (the Assumed mark) and its
reference says why ("the spec's example workbook"). The reference is what `ref` holds: a web address shows as its host with the whole address as its tooltip and a
*Copy the source of rated power* icon button (24 px target); a sentence shows as written; a `date`, when there is one, follows after a dot ("31 Oct 2026"). A source that repeats the one above is not written
twice: "Same source as rated power". A sized figure with no source at all reads "No source" (`plain`), which the model allows for the parts that predate ADR 0037.

**What the data does not have.** The model records a source for five figures only: power, inrush, the highest input voltage, height and ports. Supply, the lowest input voltage,
fibre cores and temperature have none, so their rows show no badge; a note under the list says so once ("The library records where power, inrush, the highest input voltage, mounting and ports come from. The other
figures have no source."). The device-database record's own sources (the Datasheet tab) are a different list and stay there. Whether temperature and the lowest voltage should get a source is a model change, not a design one
(plan L9).

**Numbers come from the library.** The pane formats; it computes nothing. It shows the active version's figures, and says so; edits waiting in the pending set show in *Edit device*.

### Where used (plan N19; built, M168)

**Built as designed (Ali, 2026-11-29; #550, `screens-library.js` `usedSection`, one call per visit, `library_part_usage`, in `library_detail.py`).** **Departures:** *Where used* also lists the places an **SFP choice** and a **Spares extra** use the part ("Parts: L1 switch, SFP" and "Spares: 1 item" are among the link words, beside "Parts: L1 switch",
"WS Console, hand-written: 1 device" and "Loose material: 1 item"); a link to a Parts row used to scroll to the row and leave the focus on the page heading (**fixed in M176, #561: the row opens and its part field takes the focus**; seen from *Show where* › "Parts: Gateway"); and Library health's "obsolete and still used" read an older scan (**moved onto this one in M178, #563**). The
scan runs off the page thread, takes about 44 ms on 3 projects and about 1.1 s on 40 the first time, and never fails the pane: a project or substation whose files do not load is listed with the reason and counted in "N could not be read". A section of the Library detail pane's Overview, after the figures: which projects and substations use the part. It is a section, not a fourth tab: the pane is 400 px,
four tabs measured 338 px in the 330 px inside it (`getBoundingClientRect`, prototype at 1440 px), with the count still to add. Prototype: **Prototype states ▸ Part picker and where used ▸ Library: where used**.

- **Closed:** a heading, one line, and *Show where*: "Used in **3 substations** of 2 projects." / "No project uses this part directly." (the part is brought by another) / "No project on this PC uses this part."
  While the scan runs the line reads "Reading 5 substations in 3 projects…" (`aria-busy`). The scan covers the projects Home lists; the app reads it once for every part, not once per selected row, and **again on each visit to the Library** (built: leaving the Library drops it, so a project saved meanwhile is counted).
- **Open** (`aria-expanded`, the list `aria-controls`): one group per project, headed by its name with its folder under it in muted 12 px, and "built with psa-devices 1.3.2" when its library is not the active one. Under it, each substation that uses the part: its name, an
  *Open* ghost button at the right, and one link per place it is used, in words: "Parts: L1 switch", "WS Console, hand-written: 1 device", "Loose material: 1 item". A substation the app could not read is named with its reason ("Its files have 2 errors, so its rows were not read. Open Checks there.") and no link.
  After the projects, **Brought by other parts**: the parts whose child or loose parts include this one, by make and model with "comes with it", each selecting that part in the table.
- **A click** opens that project and substation at that place: *Open* and a link close the Library and go to the screen the use is on (Parts with the row's part field focused, the panel editor's Devices tab, Loose material). If another project is open the app switches to it, after the usual
  "Save your changes?" dialog when it has unsaved changes. The Library remembers its part and opens on it again from the rail. The Library never edits another project: replacing a part in a project goes through that project's Parts page, as *Use this instead* does.
- **The foot** says what was counted: "Counts the 3 projects Home lists, 5 substations; 1 could not be read. A project in a folder the app has not listed is not counted. Nothing here changes a project."
- Health's "Obsolete and still used" reads the same scan (**built in M178, #563**), so it no longer misses a part that is only on a hand-written panel, in loose material or as a child; the older scan read the Parts rows only and was removed. **One difference:** a substation whose files do not load is left out, as the scan leaves it out (the older count used the raw rows). Health stays a hint that never fails the page; a visit to Health loads each project once more.
- **The device editor reads it too (M184, #569).** The editor's "In use" banner and its delete warning count **every project Home lists**, not the open substation only (`editing.md` "Device editor"). The banner gives the count and a **Show where** button that opens the part in the Library with this section expanded; it no longer lists the open substation's rows. The scan runs once per visit to the Library, never on a keystroke or a redraw (459 ms the first time with two projects in Edge, about 100 ms after).

### Rack (plan N9, M127; built in M164: one component for the Panels board and Panel layout)
**Built as designed (Ali, 2026-11-29; `App.rack` in `drag.js`).** The departures are listed under "Departures in the built app" in
`screens.md` and are marked in the text below. Ali decided the two rack screens stay two screens and are aligned (2026-11-27). They draw one component, the
**rack**, take one set of selection, pin, drag and key rules, and differ only in what surrounds it: the board
groups racks in pairs and writes the unit's place as a position among the panel's rack devices; Panel layout
lays them side by side with a device table under them and writes a U number. Where the sections "Panel column
(board)", "Device block", "Blank plate, free space, reserve", "Selection bar" and "Rack elevation" differ from
this section, **this section wins**. What each screen did before is in the table in
[`editing.md`](editing.md) "Racks: one component and one key map".

**Anatomy**, top to bottom, in a bordered box (`surface`, 4 px radius, 12 px padding, **232 px wide** on both
screens, 8 px between the two racks of a pair and 20 px between pairs on the board, 24 px between racks on Panel
layout (**built, and measured in Edge at 1280 px with `getBoundingClientRect` in M177 (#562): the racks are 24 px apart on both screens, `space.5`, between pairs on the board as well, and 8 px inside a pair** (`.board` and `.elev-strip` 24 px, `.pair-cols` 8 px); the design's 20 px between pairs on the board is the one departure, and the 20 px in #542's description was a mistake); 1 U is 18 px on both, so 32 U are 576 px):

1. **Header:** the panel name as a **link to the panel editor** (13.5 px, heading colour, underline on hover;
   one click opens the panel on both screens) and the side badge ("Side A", `plain`).
2. **U meter:** 6 px bar, `action` fill, `warning` fill when fewer than 3 U remain. A decoration with the
   accessible name "23 of 32 U used".
3. **Meta lines**, 12 px, so the frames align: "**23** of 32 U used · 9 U free" (an overflowing panel reads
   "35 of 32 U used" in `dangerText`: the count includes what could not be drawn); then the waist key, a short
   dashed rule and "waist 1000 mm"; then, when any panel has a problem, one line on every rack: "1 problem,
   see above" with the `error` icon in `dangerText`, or a muted "No problems" (**built: the `info` icon**, not `error`).
4. **Ruler and frame:** at the left a 22 px ruler with U numbers from the bottom of the usable rack, every 5 U,
   12 px mono `textMuted`, the waist U in `actionText` semibold; then the frame, a sunken well (`surfaceSunken`,
   control border, 2 px inner padding) holding the **blocks**. A 1 px dashed `action` line crosses the frame at
   the waist height, starting in the ruler.
5. **Base frame** band, 24 px, `surfaceBand`, labelled with its height in mm.
6. **Footer:** the DIN-rail parts ("2 DIN-rail parts: PSA2-ANN-01, … · no rack space"), 12 px muted.

**Blocks.** The engine supplies the rack as an ordered list of blocks, each with a kind, its top U and its height
in U; the screens draw them and never infer a gap (see "needs" in `editing.md`).

| Block | Look |
| --- | --- |
| Unit | A bordered tile as tall as its height (`surface`, control border, 3 px radius). **First line:** the `check` icon when the unit is selected (see "Two marks, two meanings"), then the unit's name: its row's label as Parts shows it ("L1 switch", "Monitor 2"), and "(1 of 2)" after it when the row has several units (see "Names of rows" in "Part row"), 12 px medium. **Second line**, only when the tile is 2 U or taller: the BOM tag in 12 px mono muted. Below 2 U the tag is in the tooltip and the accessible name. At the right: the **pin mark** (a 12 px pin icon in `actionText`, only on a pinned unit), the **waist mark** or the warning flag on a KVM or console, and the height ("1 U", 12 px muted). Text never goes below 12 px. No grip icon on either screen (it cost 16 px of the tag): a tile that can be dragged shows the cursor `grab`, and the hint says it can |
| Cable manager | Part of its unit's tile, not a block of its own: a 17 px band under the device row, separated by a 1 px dashed control-border rule, no fill, 12 px muted text, "Cable manager" at the left and "1 U" at the right. The tile selects, drags and moves as one and its height is the sum. The device row reads its own height ("1 U"), never "1 U + CM". A unit whose switch is off on Parts has no band |
| Blank plate | A 1 U gap with a centred 2 px rule, 60% wide, in `border` colour. Not focusable, `aria-hidden`, `title` "Blank plate (not in the BOM)". It is not a BOM row |
| Free space | A dashed control-border box labelled "11 U free", for each run of free U of 2 U or more |
| Reserve | A dotted box labelled "10 U kept free for expansion" at the bottom, never available for devices. **Built: drawn below U1**, outside the 32 U the units may use, so the frame is taller than the rack (with a 10 U reserve, 42 U or 756 px) and the ruler's numbers do not change |

**Two marks, two meanings (design ruling for M132, M135, 2026-11-28).** Panel layout drew a `check` for a selected unit (polish L1.8) and a `check` for a
KVM or console at waist height, so a selected KVM at waist height carried two. **The `check` means selected, and only that**, on both screens.
Waist height has a mark of its own, the **`waist` glyph**: a short dashed rule (24 px grid, `M2.5 12h4.5M9.75 12h4.5M17 12h4.5`), drawn in `actionText`
at 12 px. It is the same sign as the waist key in the rack's meta line and the dashed line across the frame, so it needs no legend beyond the tooltip
"Bottom edge at waist height". It is never green and never a check: a unit at waist height has passed nothing, it is where it should be. The accessible
name says ", at waist height" and, when selected, ", selected". A KVM or console away from waist height keeps the `warn` flag. A selected KVM at waist height
reads "✓ KVM ┄ 1 U". Prototype: **Panel layout**, select the KVM. Built by `panel-layout`; the lead adds the `waist` icon to `icons.js`.

**States of a unit** (selection and focus are different things and never share a mark):

| State | Appearance |
| --- | --- |
| Default | `surface` fill, control border |
| Hover | `actionText` border |
| **Focus** (keyboard) | A 2 px `focus` ring **outside** the tile, **offset 2 px** (built; the first design said 1 px: a selected, focused unit then shows the ring and the selection apart). A focused tile is lifted above its neighbours, because units touch and the ring would lie under them. Nothing inside the tile changes. A mouse press gives no ring |
| **Selected** | `actionSoft` fill, `action` border and the **`check` icon before the name** (12 px, `actionText`; the mark of polish L1.8 and L1.9, so selection is not told by colour alone); `aria-pressed="true"`, "selected" at the end of the accessible name. **No side bar** (ruling in "General rules", Q171). Never an outline, so it cannot be mistaken for the focus ring. A selected, focused tile shows both |
| Partner of the selection | Dashed `actionText` border and `actionFaint` fill; named in the selection bar ("with L1 switch 1, side B") |
| Pinned | The pin mark and an `actionText` border; "pinned" in the accessible name. A selected pinned tile keeps both |
| Dragging | 45% opacity at the source; cursor `grabbing` |
| Drop target that fits | Panel border `success`, `successSoft` tint, plus the position marker (the board's 3 px insertion line with a dot; Panel layout's dashed ghost as tall as the unit labelled "U 9") and the sentence in the drag line (below) |
| Drop target that does not fit | Panel border `danger`, `dangerSoft` tint, cursor `not-allowed`, no position marker, and the reason in the drag line |

**Drag feedback in words.** One status line, `role="status"`, 34 px high, in the selection bar's place above the
racks while a drag lasts, with the `check`, `error` or `info` icon (colour is never the only cue):

| While | The line says |
| --- | --- |
| Over nothing | "Drag over a panel to place L1 switch 1. Esc cancels." |
| Over a panel that fits (board) | "Drop to pin L1 switch 1 (pair) to panels 3 and 4, position 2." |
| Over a panel that fits (Panel layout) | "Drop to pin PSA1-L1-ESW-A11 to PSA Cabinet - 003, U 14." |
| Over a panel that cannot take it | "Cannot drop here: Panel 1 needs 34 U, only 32 U may be used." The engine's reason, in its words |
| Waiting for the engine's check | "Checking panel 3…" (the panel keeps its previous colour until the answer comes) |
| After a drop | The line goes. A drop that fits: the toast "Pinned …" with Undo. A drop that does not: the banner "**Not moved.** <reason> Nothing was changed." with a close button, as today |

**Built (M164 kept the earlier words; M177, #562 brought them to the design, the same on both screens)** (`App.dragSay`, `says` in `drag.js`). The built words, from the PR's table:

| While | Built |
| --- | --- |
| Over nothing | "Drag over a panel to place L1 switch (2 of 3, pair). Esc cancels." |
| Over a panel that fits | "Drop to pin L1 switch (2 of 3, pair) to panels 1 and 2, U 30." |
| Over a panel that cannot take it | "Cannot drop here: a side A unit goes in an odd panel." (the engine's reason, its first word in lower case after the colon, a name keeps its capital) |
| Waiting | "Checking panel 3…" |
| After an Esc | "Move cancelled" (both screens) |

**Three differences from the table above, each the same on both screens.** (1) **The board names a U, not a position** ("U 30", where the design said "position 2"), because Panel layout and the toast after the drop already say U (the PR's question: kept, one form; it needed a read-only endpoint, `rack_place`, and the engine's `landing_tops`, which `pin_at` shares). (2) **The unit is named by its row's label with "(2 of 3, pair)" or "(2 of 3, side A)", not by its BOM tag**, and **the panel by its number** ("panel 3", "panels 1 and 2"), where the design said the tag and the cabinet's name on Panel layout; this is the form of the "Pinned …" toast, which names what the line named. (3) The line has the `check`, `error` or `info` icon as asked. A pair dragged over its B column on the board is refused where Move… treats it as the pair's place (left as it was; recorded in #562). The **Move…** dialog shows where the unit will land: "At U 24 and 26 · After: 23 U and 19 U of 32 U" ("After: …" alone before M177), following the Position choice and *Move this unit only*.

**Selection bar.** One bar on both screens, **above the racks**, in `role="status"` `aria-live="polite"`: the
name (bold), the tag (mono, muted), the part by make and model (**built; the first design stopped at the tag**), then side, panel, U and height ("Side A · PSA Cabinet - 001 · U 28 to 29 ·
1 U + 1 U cable manager · pinned"), and at the right the actions in this order, each with its key in the
tooltip and in `aria-keyshortcuts`: **Up 1 U** and **Down 1 U** (only when the engine says the step fits),
**Move…** (or **Move pair…** and **Move this unit only…** for a redundant unit), **Pin here** or **Unpin**,
**Open on Parts**, **Delete** (**Delete pair**), and a close button. With nothing selected the bar
is the hint, "Select a unit to see its tag, drag it to a panel or a position, or pin it. Press ? for the
keys.", a `help` icon whose tooltip explains blank plates and the cable manager, and, on the board, "N pinned · M deleted" at the right.

**Keys: built without the Keys button and without a legend of its own.** The first design had a **Keys** button in the bar that opened
a popover of the key map, and `?` opened the same popover. Built, the button and the popover are gone: `?` opens the app's **Keys and
words dialog** on the block "Panels and Panel layout: the racks" ("Keys and words dialog" below), which the racks register with
`App.registerKeys`, so the app has one list of keys (question M140-6 (a)). The dialog is the legend. What stays above the racks is the
one muted sentence that starts "Keys:" (M136), the units' `aria-describedby`. **Since M177 (#562) it is built from the registry** (`keysLine` in `drag.js` reads the rows of the racks' block, each with a full text for the dialog and a short `line` for the sentence), so a key is written once. It is three lines (68 px, measured in Edge at 1280 px, on both screens;
the first build put the dialog's full sentences on it, four lines and 91 px, and was sent back): "Keys: Tab and Shift+Tab visit the units. Enter or Space selects a unit or clears the selection. Alt+↑ or Alt+↓ moves it up or down one place and pins it. Alt+← or Alt+→ moves it to the panel or pair before or after and pins it. P pins it where it is. U unpins it. O opens its row on Parts. Delete deletes it from the BOM. Ctrl+Z undoes. Esc cancels a drag or clears the selection." **Tab is new on the line**; every key of before is still there.

**Read-only racks.** With hand-written panels both screens draw the same rack with no grip, no drop target and
no Pin, Unpin, Move or Delete, under the existing one-line banner.

### Panel column (board)
The column the Panels board puts a rack in (the rack itself is the section above).
232 px wide, one per generated panel, `color.surface` with a hairline border and
4 px radius; two columns of a pair sit 8 px apart, pairs 20 px apart (**built: 24 px**, see "Rack") under a
"Pair n · panels 2n−1 and 2n" label. Header: panel name (links to the panel
editor) and a side badge. Under it, the **U meter**: a 6 px bar, `action` fill,
`warning` fill when fewer than 3 U remain, with the text "21 of 32 U used · 11 U
free" (the text carries the meaning; the bar is decoration with an accessible
name). Then the **rack**: a sunken well in which 1 U is 18 px. Footer: "38 DIN-rail
parts · no rack space".

| State | Appearance |
| --- | --- |
| Drop allowed | Green border and `successSoft` fill on both columns of the target pair (or the single column for a unit). |
| Drop refused | Red border and `dangerSoft` fill; the drop still lands and the error banner gives the reason. |

### Device block
A bordered tile as tall as the device (1 U = 18 px), grip icon, name, tag in mono
when 2 U or taller (shorter tiles keep the tag in the tooltip and the accessible
name), height in U at the right. A button with `aria-pressed`: Enter or Space
selects. Draggable.

| State | Appearance |
| --- | --- |
| Default | `surface` fill, control border. |
| Selected | `actionSoft` fill, `action` border and the `check` before the name; no side bar ("General rules"); never an outline (N9: the board's old 2 px outline looked like the focus ring). |
| Partner of the selection | Dashed cobalt border, `actionFaint` fill. |
| Pinned | `actionText` border and the pin mark before the height; "pinned" in the accessible name. |
| Dragging | 45% opacity; cursor `grabbing` (`grab` when idle). |
| Drop target that fits | Panel border `success` and `successSoft` tint, plus a 3 px cobalt **insertion line** with a dot at the position the pointer is in. |
| Drop target that does not fit | Panel border `danger` and `dangerSoft` tint, cursor `not-allowed`, no insertion line. |

A device with a cable manager (switch, firewall, patch panel) is one block: the
device row on top and a 17 px "Cable manager 1 U" strip under a dashed rule, inside
the same border. It selects, drags and moves as one, and its height is the sum.

### Blank plate, free space, reserve
As in "Rack" above, on both screens: a blank plate is a 1 U gap with a thin rule, free space a dashed box
labelled "11 U free", the **reserve** a dotted box labelled "10 U kept free for expansion" at the bottom,
never available for devices. None is a BOM row.

### Selection bar
The bar of "Rack" above (N9: the same bar, actions and keys on the board and on Panel layout). On the board
the line with nothing selected also carries the "N pinned · M deleted" disclosure, which lists each override
with Unpin (or Restore for a deletion).

### Move dialog
A list of radio rows, one per destination ("Panels 3 and 4", or a single panel).
Each row shows the result ("After: 27 U and 27 U of 32 U"; **built since M177, #562: "At U 24 and 26 · After: 23 U and 19 U of 32 U"**, where the unit lands first, following the Position choice and *Move this unit only*), or, greyed and not
selectable, the reason it does not fit. The current location is marked "(now)".
The text above says what moves: both units, or one unit and why it stays on its
side.

## Parts and Panel layout (M22; Panel layout was Device preview)

### Part row (plan N10, M125; built in M165: the focused row)
**Built as designed (Ali, 2026-11-29), with the departures listed under "Departures in the built app" in `screens.md` and marked below.** The page's own word for the
focused row is the **open** row (`is-open`, `aria-expanded`). One device type on the Parts page. A bordered row on `surface`, 4 px radius, 8 px between rows. **At rest a
row is two lines; only the focused row shows its details.** A row used to hold 12 to 20 controls (UI critique
18); at rest it holds five (summary button, part, part number, quantity, menu), and the details hold the rest.
How a row becomes focused, and what writes at once, are in [`editing.md`](editing.md) "Parts rows: focus and
unsaved changes".

**At rest** (82 px high in the prototype, measured at 1280 px):

1. **Summary line**, 28 px. One **disclosure button** (`aria-expanded`, `aria-controls` the details, 24 px
   minimum target, 2 px focus ring): the chevron, the **role label** in medium weight in a 184 px column
   (Time server clock, L2 switch…), then the **facts** in 12 px muted text on one line, cut with an ellipsis
   before the marks, never wrapped. At its right, outside the button, the **attention marks** (below) and
   the row menu button.
2. **Fields line**, a three-column grid shared by every row so the columns line up under one muted header
   ("Library part · Part number on the BOM · Qty"): the **part field** (the Part picker, M168: a button drawn as a select that names the part by its make and model, in the text font, the library id never shown; the popover offers the parts the row offers,
   an alternative with its "Low-tier alternative to <original>" line, and the parts not offered with their reasons; the first design had a plain select up to 12 parts); the **part number** box, mono,
   placeholder "Prints <library part id>" (free text printed in the BOM's ORDERING CODE column; disabled until
   a part is picked); **Qty** (number, or "Sized" in muted text on L1 and L2 rows).

**Facts**, joined by " · ": the height ("1 U", "DIN rail"), the power, the voltage and supply ("125 V DC"),
"A and B" when the row is redundant, "With cable manager" or "No cable manager" only when the switch differs
from the part's default (ADR 0013), and "N overrides" with the cobalt dot (value overrides and SFP choices
together, a count and never a list). A row with no part reads "No part yet"; a sized switch with no part reads
"Sized from the IED count". The words come from the saved row and the draft; the UI formats them and decides
nothing about a rule. The drafted value shows, so a closed row never shows a figure the save would change.

**Attention marks**, state badges (`states.md` section 2), at most two, errors first, then warnings, then
"+N more" in muted 12 px; the row opens to show the rest:

| Mark | Kind | When |
| --- | --- | --- |
| "Not in psa-devices 1.18.0" | error | the saved part is not in the library |
| "Power: enter a number" | error | an unsaved value is invalid (the sentence and fix are in the details, by the field) |
| "No 1G MM SFP in the library" | error | a link has no SFP to take (M46) |
| "24 V DC supply" | warning | the engine says the part's supply differs from the station's (plan G14); shown only then. **Built (M176, #561)**: each row's page data gains `supply_note`; the mark is drawn at rest, with the check's own sentence as its tooltip, while the saved part is the part shown. **The kind comes from the engine**: a part that the check fails reads as an error mark, not a warning |
| "Duplicate tag" | error | **added in the build:** the row's tag is used twice (the page's `duplicate` flag; the BOM text group already carries the sentence) |
| "Assumed power", "Assumed inrush" | warning | ADR 0037 |
| "Not on the vendor list" | warning | the part is outside the design basis's list (M53) |

After the marks, "N unsaved" in `warning` text, 12 px medium, when the row has a draft. A row with an error
that is not focused has a `danger` border, so the error is found by scrolling, not by opening.

**Not at rest:** the Cable manager switch, the alarm switch, the A and B check, the detail values, *Reset
all*, *Propose for the library…*, the placement selects, the L2 link, the SFP rows, BOM text and the
accessories. No new control is drawn on a row at rest (plan rule 4); the row menu holds Move up, Move down, a
rule, and Remove in danger colour (absent on the L1 and L2 rows), each Move with its key (`Alt+↑`, `Alt+↓`; **built since M190, #571: each Move item shows its key at its right end**, as the "Row menu" component says; the keys are also on the summary
button's `aria-keyshortcuts` and in the Keys and words dialog). **Built: *Add a device* keeps its own menu** (a category list, then the part dialog) and is not a row menu.

**Focused row.** Border `actionText` and the chevron pointing down. **No side bar** (the first design had a 3 px `action` bar inside the left edge, as on a selected rack
unit; ruling in "General rules", Q171).
Under the fields line, indented 24 px under a hairline, the **details**: groups in this order, each with a
112 px muted 12 px semibold label at the left and its controls at the right. A group is drawn only when it
applies. The details are one `role="group"` named "Details of L2 switch".

| Group | Holds | For |
| --- | --- | --- |
| Data | the detail values, the Assumed chips, *Reset all*, *Propose for the library…*, and the reasons that explain a value ("This part runs on 24 V DC; the station is 125 V DC. Checks warns.") | every row with a part |
| Options | **A and B**, the **Cable manager** switch, **Alarm on branch MCB trip** | the rows that have them |
| Placement | **Rack priority**, and **Panel** on a common row ("Not a pin: …") | a row with a part, not a sized switch |
| Link to the L2 switch | ports × speed × media, and COM ports used on an RTAC | rows with an L2 link |
| SFPs | one line per media and speed, "1G · Multi-mode · 6 needed", with the select ("Automatic: <make model>" first), then the SFP total, spare and extra as derived values, and *Pin this switch…* | **every row whose port plan has fibre (M88)**: a switch, a firewall, an EXT switch, any other row; none on a monitor or a KVM |
| BOM text | the disclosure of purpose, tag, type code, first number and HWIO points, and the duplicate-tag sentence | rows that print BOM text |
| Accessories | time accessories, *Add accessory* | the time server row |

**Where things live.** SFP rows: the SFPs group. The L2 link: the Link group. The cable manager: the switch in
Options, and a word in the facts only when it differs from the default. Overrides: the detail values in Data
(marker, "Library 15 W", reset), counted in the facts. Reasons: beside the value they explain, in the same
muted line (the derived-value rule, "Below the automatic value: give a reason" with *Give a reason…*, "The
sizing picked X. Pinning writes it to this row"); at rest only the consequence shows, as a mark. The
supply-voltage chip (G14): the mark "24 V DC supply" at rest, the reason line in Data, and the badge in the
Part picker option (**all three built**: the mark at rest in M176, #561, and the reason line in M183, #568: "SEL SEL-3555 takes 24 V DC; the station supply is 125 V DC. Checks warns." or "… Checks fails it.", from the same `supply_note`; the "Checks fails it." form was not seen in the app, a string test covers it); never a control.

| State | Appearance |
| --- | --- |
| No part yet | Part field reads "Pick a part" in muted text; Data reads "Pick a part to see its data." On a new substation the select is marked required on save, not before. |
| Part not in the library | Part id in danger colour with the error line "Not in psa-devices 1.1.0. Pick another part."; Data empty; the mark and the `danger` border at rest. |
| Sized switch, no part | Part field reads "The sizing picks the switch"; Data reads "Pick the switch to change its data." No detail values. |
| Changed | Changed marker before the role label (the rule in "Changed marker") and "N unsaved" among the marks. A changed field of the three always-visible ones keeps its own marker. |
| Invalid | The mark at rest; in the details the input with the danger border and the sentence under it. The save bar's "1 field needs fixing" opens the row and focuses the field. |
| 20 or more rows | No special case. The collapsed one-line strip of M23 and the rule "an opened row stays open until the page is left" are gone: every row is a summary and one is open. |

Accessible name of the row group: the role and the part's name, "Time server clock, SEL SEL-2488" ("no part yet"
without one). The summary button's name is the role and the facts ("L2 switch: 1 U, 77 W, 125 V DC, A and
B"), its description is the marks, and it carries `aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown"`.

**Names of rows (design ruling for N11.32 and M130 to M132, M135, 2026-11-28).** Parts numbers every row that shares a label, and Panel layout named units
without numbers, so the same two monitors were "Monitor 1" and "Monitor 2" on one screen and "Monitor" twice on the other. One rule for both:

- **Number all of them, or none.** Rows that share a label are numbered from 1 in Parts' order: "Monitor 1", "Monitor 2". A row whose label is alone has no number.
  The first row is never left bare: "Monitor" beside "Monitor 2" reads as two kinds of thing, and the first would be renamed anyway the day a second is added. The number follows
  the order on Parts, so Move up and Move down renumber, and the label never carries the part.
- **One name on every screen.** Panel layout, the Panels board, the selection bar, Checks and every message use the row's label as Parts shows it. A **unit** of a row that has
  several (an A and a B unit, or a quantity above 1) adds "(1 of 2)" after it: "L1 switch (1 of 2)", "Monitor 2 (1 of 2)"; a row with one unit adds nothing. This replaces
  "L1 switch 2" (the unit's number), which would be read as the row's number. The side stays in its badge. The BOM tag stays the identity on the second line, and the name when the row has no label.
- **The accessible name of a row is its label and its part's name**, "Monitor 2, Dell P2422H". Two rows that share a make and model have different labels, because rows
  with the same label are numbered, so the label alone is enough and a name never needs the first tag. The tag is not in the name because it is generated: a new row has none until the layout runs, and
  it changes when the layout does, so a name made of it would change under a screen reader. When a row has tags they are its **description**
  (`aria-describedby`: "PSA1-WS-MON-02", then "and 1 more" when there are several).
- Two **parts** that share a make and model are a different matter, settled in the part picker (the part id follows the name, and only then).

Built by `parts-network` (a `numbered_labels` function in `app/parts.py` that the page and `app/device_preview.py` and `app/network.py` both call, so there is one numbering) and `panel-layout` (units named from it, "(1 of 2)").

**As built (M139 #500, M146 #509).**
- **One place for the name.** The role and category labels, the row's label and `numbered_labels` live in `engine/names.py`, below the app, so the engine's own
  sentences and the command line name a row as every screen does: the layout's ("L1 switch (2 of 3, side A) cannot go in …"), the waist warning ("KVM (PSA1-L2-GPS-A01) is
  pinned …"), a Parts override's label on Checks ("Unit power, I/O rack (SEL SEL-2240)") and an equipment problem's place ("Parts, Fibre patch panel (Hubbell FEUR96LCSM)").
  `app/parts.py` and `app/device_preview.py` call it; nothing builds a row's name a second way.
- **"(2 of 3)" is counted per side.** A row with units on both sides numbers each side's units on their own ("L1 switch (1 of 2)" on A, "(1 of 2)" on B); a row with one unit on a side
  adds nothing, and the side stays in its badge. In the layout's sentences the side follows the count, "(2 of 3, side A)", which replaced "(unit 2, side A)".
- **A delete does not renumber.** The count includes the units a person deleted, so the other units keep their names; a unit the row no longer has reads "(unit 3)" in a sentence about it.

### Detail value
One library value in the Data group of a row's details: a 24 px button with the label in muted text and the value in mono
("Height **1 U**", "Power **15 W**", "Supply **VDC**", "Voltage **125 V**", "Supplies **2**", "Inrush
**20 A**", "Load **Continuous**"). Clicking it turns it into an input of the same width (a select for
supply and load type) with Enter to keep and Esc to cancel.

| State | Appearance |
| --- | --- |
| Library value | Muted label, text-colour value, a dotted 1 px `borderControl` underline at rest so it reads as editable (control border and sunken fill on hover, focus ring on focus). The Result card's two switch counts also show the `edit` icon after the value; a Parts row gets no icon (no new always-visible control on a row). |
| Overridden | Value in `actionText` with a 6 px cobalt dot before it, the library value beside it in muted 12 px ("Library 15 W"), and a 20 px reset icon button ("Reset power to the library's 15 W"). The accessible name says "overridden". |
| Invalid | Input with the danger border and the error under the strip ("Enter watts as a number, for example 25."). |
| Equal to the library | Not an override: entering the library value shows it as a library value, and saving writes nothing for it. |

### Derived value
A detail value whose automatic value comes from an engine rule rather than the library (plan M48): the
same 24 px button, with the same **dotted 1 px `borderControl` underline at rest** as a detail value so a value that can be pressed
reads as one (built in M145, polish N17.10; on hover the underline turns solid and the sunken fill shows),
then the rule in muted 12 px on its own line ("10 A: next standard size above 7.1 A,
minimum 6 A"), returned by the engine with the value, never worked out in the UI. Overridden, it shows
the dot, "Automatic 10 A" and a reset icon button ("Use the automatic 10 A"); resetting removes the
override on save. `App.derived()` in `ui.js` renders both this and the detail value (`autoLabel:
"Library"`, no rule). Used for the panel editor's main MCB; later milestones put SFP quantities,
housekeeping, terminals and spare ratings on it.

A value the engine derives but the file can't override (the fan, the grounding busbars' count, the
cable managers' count) shows as a read-only line: the value, then the rule in the same muted style.

An override that weakens a check (ADR 0040: a breaker below the rule's rating, fewer terminals than the
rule, filters where the heat check wants fans) gets a reason line under the rule: "Reason: Feeder is
fused upstream" with *Edit the reason…*, or in warning colour "Below the automatic value: give a reason"
with *Give a reason…*. The button opens a one-line dialog; an empty reason removes it. The same button
sits on the Overrides group of the Checks page.

### SFP sub-row
In the SFPs group of the focused row, on every row whose port plan has fibre (M88, ADR 0041: a switch, a firewall, an EXT switch, any other row), one per media and speed the sizing needs: "1G · Multi-mode · 6 needed" in muted
text (the count is the engine's), then a select of the library's SFPs for that media and speed, each named
by its make and model. The first option is "Automatic: <make model>", the part the engine takes with no
choice, returned by the API and never worked out in the UI (M86). For a switch the engine takes the
switch's own make's extended-temperature SFP: the make's lowest tier rated down to -40 °C, else its mid
tier, else the rest of the make, else the first in the library (spec, generation step 3; M97, M99, ADR
0042 item 7). So a Cisco 1G multimode link names GLC-SX-MM-RGD, not the low tier it named before M99,
and a Moxa 100M multimode link, which has no mid tier, falls back to its -40 °C part.
One line per media and speed in the group (a 112 px label column, then the select); no part number box, no overrides. The SFP total, spare and extra are derived values on a line under it. At rest the row shows only a mark when a link has no SFP to take, and counts a chosen SFP among its overrides.

### Accessory sub-row
In the Accessories group of the time server row: part field (accessories category; the Part picker since M168), quantity, remove. Ends with *Add
accessory* (ghost, small). Accessories go to loose material; the sub-row says so once, in muted text.

### Add a device
A secondary button under the last part row. It opens a menu (`role="menu"`) of categories: Fibre
patch panel, Firewall, External switch, Gateway, RTAC, I/O rack, Other. Picking one adds a part row of
that category with no part yet and focuses its part field; the row is the focused row. The built app picks the part
in a dialog first, so a row is never empty (**the dialog's part field starts empty and the picker opens with the dialog**, M168). Adding writes at once and keeps an unsaved draft ([`editing.md`](editing.md)
"Parts rows: focus and unsaved changes").

### Disclosure (Network fine tuning)
A full-width button row: chevron, the title in medium weight, and the summary in muted text to its
right; `aria-expanded`. Open, the fields follow in the three-column form grid. It opens on its own when one
of its fields is invalid or named by a Go to link.

### Rack elevation
The rack on Panel layout (was Device preview), 232 px wide as on the board (N9). 1 U is 18 px, as on the board, so the
32 U that may be used are 576 px tall. Front views sit side by side with their frames aligned, so the
waist-height lines meet across panels.

- **Header:** panel name (a link to the panel editor, as on the board; the chips above the table filter it) and side badge. Under
  it: the meter, "23 of 32 U used · 9 U free", then the waist key. The count includes
  what could not be drawn, so an overflowing panel reads "35 of 32 U used" in `dangerText`. When any
  panel has a problem, every panel gets one more line ("1 problem, see above" or a muted "No problems"),
  so the frames stay aligned.
- **Ruler** at the left: U numbers from the bottom, every 5 U, in 12 px mono, `textMuted`; the waist U
  number in `actionText`, semibold.
- **Frame:** a sunken well like the board's rack, with the base frame drawn as a 24 px muted band
  under it, labelled with its height in mm. Under that, the DIN-rail parts by tag ("1 DIN-rail part:
  PSA2-ANN-01 · no rack space").
- **Units:** blocks as tall as their U, placed at their top U, showing the name, the tag from 2 U up, and the
  height. A unit with a cable manager reads "1 U" and draws the manager as the 17 px band of "Rack" under it,
  "Cable manager · 1 U", so the part's height matches Parts. A unit whose Cable manager
  switch is off on Parts has no band. Selected, pinned, dragging
  and drop states are the board's (Device block, Panel column).
- **Blank plates, free space and the reserve:** drawn from the engine's block list as in "Rack"; none has a BOM row.
- **Waist-height line:** a 1 px dashed `action` line across the frame at the waist height, starting in
  the ruler at the waist U number (it has no label over the frame, so it never covers the unit on it). A KVM or console whose bottom edge sits on it shows the
  `waist` mark ("Two marks, two meanings" in "Rack"), never a check; one pinned away from it carries a warning badge "Pinned away from waist height".
- **Overflow and waist errors:** units that do not fit are not drawn. The sentence goes in a danger
  banner above the front views, in the check report's words plus the fix ("Move a device to panel 3,
  or raise the rack space on Settings."). A KVM that cannot sit at waist height is drawn where it
  landed, with a warning flag.
- **Selection bar:** the bar of "Rack", above the front views. Selecting a unit by a click, by Enter or Space on
  it, or by Enter or Space on its table row shows it. Alt+↑ and Alt+↓ do what Up 1 U and Down 1 U do; a move
  pins, with the drop's toast and Undo. Unpin hands the unit back to the layout.
- **Drag over:** the panel takes the board's drop colours, a dashed ghost as tall as the unit shows where its
  top lands ("U 9"), and the drag line of "Rack" says what a drop would do.

Accessible name: "PSA Cabinet - 001, side A, 23 of 32 U used". Each unit is a button whose name gives
name, tag, part, U and height ("Time server clock, PSA1-GPS-01, SEL-2488, U 32, 1 U"; with a cable manager
"1 U and a 1 U cable manager"; "pinned" when it is).
