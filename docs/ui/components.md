# Component specs

Every component in the prototype, with its sizes, states, behaviour and
accessibility notes. Colours and sizes are token names from
[`tokens.json`](tokens.json); the prototype's `styles.css` is the reference
implementation. General rules for all components:

- **Focus:** a 2 px ring in `color.focus`, offset 1 px, on every interactive
  element and always visible from the keyboard. On the navy bar the ring is
  `color.onBar`.
- **Targets:** at least 24 × 24 px (`size.targetMin`); default controls are 32 px
  high, compact in-table controls 26 px.
- **Disabled** never hides an action. It is shown disabled and the reason is
  stated next to it ("Unavailable until the 2 errors are fixed").
- **Reduced motion:** all transitions drop to zero.
- **Text:** at least 4.5:1 against its background, in both themes.

## Shell

### Top bar
Navy (`color.bar`), 48 px. Left to right: app mark and name, divider, current
project (name, with the open substation's name under it), spacer, library chip, theme button,
help button. The library chip is a link to the Library screen: a status dot
(green installed, red none) plus `name version`. The theme button cycles light,
dark and system, announces the new theme, and has the current mode in its
accessible name.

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
substation, otherwise opens Panels.

| State | Appearance |
| --- | --- |
| Default | Text colour, no fill. |
| Hover | `surfaceSunken` fill. |
| Current | `actionSoft` fill, semibold heading colour, cobalt icon; `aria-current="page"`. |
| Disabled (no project, or no substation) | 45% opacity, not focusable, tooltip "Open a project first" or "Open a substation first". |

Tail status types: tick (complete), count (neutral), version (neutral), error
count (red with icon), `Not set up` (amber with icon), and on Checks and Build the words of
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
its label ("Type North Gas Plant to confirm"), not in the field.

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
for short fixed lists. Long or searchable lists use the device picker.

### Checkbox, radio
16 px, 1 px `borderControl`, checked = `action` fill with a white tick (radio:
dot). Label is part of the target. Group labels use a `label` element above.

### Switch
34 × 18 px track, 14 px thumb. For settings that apply immediately or are
simple on/off options. Always has a text label to its right; `role` is checkbox.

### Device picker (combobox)
Opens from a part cell (built on the Parts page). A popover with a search input (`role="combobox"`),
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
`aria-sort`; not all prototype tables implement sorting.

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
fill and border and an error state still reads. It never changes the control.

| Place | Behaviour |
| --- | --- |
| Dialog (New substation, step 2) | A status line above the fields ("Filled in from GIS Substation 01. **4 of 5 values are assumed** and stay marked until you confirm them here or on Settings.", `aria-live="polite"`) and a secondary small **Confirm all** at its right. Changing a field removes its mark (the engineer has stated it); Confirm all removes them all and is then disabled. No per-field button |
| Settings › Design basis | A `banner--warn` at the top of the tab ("**4 values are assumed.** They were filled in from GIS Substation 01 when this substation was created. Confirm each one, or change it. Checks warns until none is left.") with **Confirm all**; on each assumed field the badge and a ghost small **Confirm** button (accessible name "Confirm DC supply voltage"). Confirming or changing is a form edit like any other: the mark becomes the Changed marker with "Confirmed", and Save changes writes it |
| Label height | A label row that can carry the mark is at least 26 px high in every field of the form, so two columns of fields stay aligned whether or not a mark shows |
| Screen reader | The badge is text ("Assumed"); the Confirm button names its field |

It is never yellow (the revised-cell yellow is for the workbook) and never a seventh check state
(`states.md` section 2).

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

### Setup card
A bordered box on a new substation's Parts page: "Set up GIS Substation 01" and a list
of steps. Each step has a status icon (done: green tick, current: cobalt info,
waiting: muted), a title, one muted sentence and an action when there is one. A step
is done when its data exists; the card disappears when all are done.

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

### Rack (plan N9, M127: one component for the Panels board and Panel layout)
Ali decided the two rack screens stay two screens and are aligned (2026-11-27). They draw one component, the
**rack**, take one set of selection, pin, drag and key rules, and differ only in what surrounds it: the board
groups racks in pairs and writes the unit's place as a position among the panel's rack devices; Panel layout
lays them side by side with a device table under them and writes a U number. Where the sections "Panel column
(board)", "Device block", "Blank plate, free space, reserve", "Selection bar" and "Rack elevation" differ from
this section, **this section wins**. What each screen did before is in the table in
[`editing.md`](editing.md) "Racks: one component and one key map".

**Anatomy**, top to bottom, in a bordered box (`surface`, 4 px radius, 12 px padding, **232 px wide** on both
screens, 8 px between the two racks of a pair and 20 px between pairs on the board, 24 px between racks on Panel
layout; 1 U is 18 px on both, so 32 U are 576 px):

1. **Header:** the panel name as a **link to the panel editor** (13.5 px, heading colour, underline on hover;
   one click opens the panel on both screens) and the side badge ("Side A", `plain`).
2. **U meter:** 6 px bar, `action` fill, `warning` fill when fewer than 3 U remain. A decoration with the
   accessible name "23 of 32 U used".
3. **Meta lines**, 12 px, so the frames align: "**23** of 32 U used · 9 U free" (an overflowing panel reads
   "35 of 32 U used" in `dangerText`: the count includes what could not be drawn); then the waist key, a short
   dashed rule and "waist 1000 mm"; then, when any panel has a problem, one line on every rack: "1 problem,
   see above" with the `error` icon in `dangerText`, or a muted "No problems".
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
| Unit | A bordered tile as tall as its height (`surface`, control border, 3 px radius). **First line:** the unit's name, role plus number ("L1 switch 2"), 12 px medium. **Second line**, only when the tile is 2 U or taller: the BOM tag in 12 px mono muted. Below 2 U the tag is in the tooltip and the accessible name. At the right: the **pin mark** (a 12 px pin icon in `actionText`, only on a pinned unit), the waist check or warning flag on a KVM or console, and the height ("1 U", 12 px muted). Text never goes below 12 px. No grip icon on either screen (it cost 16 px of the tag): a tile that can be dragged shows the cursor `grab`, and the hint says it can |
| Cable manager | Part of its unit's tile, not a block of its own: a 17 px band under the device row, separated by a 1 px dashed control-border rule, no fill, 12 px muted text, "Cable manager" at the left and "1 U" at the right. The tile selects, drags and moves as one and its height is the sum. The device row reads its own height ("1 U"), never "1 U + CM". A unit whose switch is off on Parts has no band |
| Blank plate | A 1 U gap with a centred 2 px rule, 60% wide, in `border` colour. Not focusable, `aria-hidden`, `title` "Blank plate (not in the BOM)". It is not a BOM row |
| Free space | A dashed control-border box labelled "11 U free", for each run of free U of 2 U or more |
| Reserve | A dotted box labelled "10 U kept free for expansion" at the bottom, never available for devices |

**States of a unit** (selection and focus are different things and never share a mark):

| State | Appearance |
| --- | --- |
| Default | `surface` fill, control border |
| Hover | `actionText` border |
| **Focus** (keyboard) | A 2 px `focus` ring **outside** the tile, offset 1 px. Nothing inside the tile changes. A mouse press gives no ring |
| **Selected** | `actionSoft` fill, `action` border and a **4 px solid `action` bar inside the left edge**; `aria-pressed="true"`. Never an outline, so it cannot be mistaken for the focus ring. A selected, focused tile shows both |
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

**Selection bar.** One bar on both screens, **above the racks**, in `role="status"` `aria-live="polite"`: the
name (bold), the tag (mono, muted), then side, panel, U and height ("Side A · PSA Cabinet - 001 · U 28 to 29 ·
1 U + 1 U cable manager · pinned"), and at the right the actions in this order, each with its key in the
tooltip and in `aria-keyshortcuts`: **Up 1 U** and **Down 1 U** (only when the engine says the step fits),
**Move…** (or **Move pair…** and **Move this unit only…** for a redundant unit), **Pin here** or **Unpin**,
**Open on Parts**, **Delete** (**Delete pair**), **Keys**, and a close button. With nothing selected the bar
is the hint, "Select a unit to see its tag, drag it to a panel or a position, or pin it. Press ? for the
keys." and the **Keys** button at the right, with "N pinned · M deleted" (board) beside it.

**The Keys button** opens a non-modal popover (`role="dialog"`, 420 px, `aria-label` "Keys for the racks") listing
the key map of `editing.md` in two columns, keys as `kbd` caps; Esc or a click outside closes it and focus
returns to the button. The `?` key opens it from anywhere on either screen except in a field.

**Read-only racks.** With hand-written panels both screens draw the same rack with no grip, no drop target and
no Pin, Unpin, Move or Delete, under the existing one-line banner.

### Panel column (board)
The column the Panels board puts a rack in (the rack itself is the section above).
232 px wide, one per generated panel, `color.surface` with a hairline border and
4 px radius; two columns of a pair sit 8 px apart, pairs 20 px apart under a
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
| Selected | `actionSoft` fill, `action` border and a 4 px `action` bar inside the left edge; never an outline (N9: the board's old 2 px outline looked like the focus ring). |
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
Each row shows the result ("After: 27 U and 27 U of 32 U"), or, greyed and not
selectable, the reason it does not fit. The current location is marked "(now)".
The text above says what moves: both units, or one unit and why it stays on its
side.

## Parts and Panel layout (M22; Panel layout was Device preview)

### Part row (plan N10, M125: the focused row)
One device type on the Parts page. A bordered row on `surface`, 4 px radius, 8 px between rows. **At rest a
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
   ("Library part · Part number on the BOM · Qty"): the **part select**, a select of the parts the row offers,
   each named by its make and model (and, for an alternative, "Low-tier alternative to <original>"; M83,
   Q82), in mono, the library id never shown (the Device picker replaces it above 12 parts or when the row
   offers fewer than its category holds, and then carries *Search all parts*); the **part number** box, mono,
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
| "24 V DC supply" | warning | the engine says the part's supply differs from the station's (plan G14); shown only then |
| "Assumed power", "Assumed inrush" | warning | ADR 0037 |
| "Not on the vendor list" | warning | the part is outside the design basis's list (M53) |

After the marks, "N unsaved" in `warning` text, 12 px medium, when the row has a draft. A row with an error
that is not focused has a `danger` border, so the error is found by scrolling, not by opening.

**Not at rest:** the Cable manager switch, the alarm switch, the A and B check, the detail values, *Reset
all*, *Propose for the library…*, the placement selects, the L2 link, the SFP rows, BOM text and the
accessories. No new control is drawn on a row at rest (plan rule 4); the row menu holds Move up, Move down, a
rule, and Remove in danger colour (absent on the L1 and L2 rows), each Move with its key (`Alt+↑`, `Alt+↓`).

**Focused row.** Border `actionText` and a 3 px `action` bar inside its left edge (the same pair as a selected
rack unit, so "this is the one I am working on" reads the same on both screens), the chevron pointing down.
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
Device picker option; never a control.

| State | Appearance |
| --- | --- |
| No part yet | Part select reads "Pick a part" in muted text; Data reads "Pick a part to see its data." On a new substation the select is marked required on save, not before. |
| Part not in the library | Part id in danger colour with the error line "Not in psa-devices 1.1.0. Pick another part."; Data empty; the mark and the `danger` border at rest. |
| Sized switch, no part | Part select reads "The sizing picks the switch"; Data reads "Pick the switch to change its data." No detail values. |
| Changed | Changed marker before the role label (the rule in "Changed marker") and "N unsaved" among the marks. A changed field of the three always-visible ones keeps its own marker. |
| Invalid | The mark at rest; in the details the input with the danger border and the sentence under it. The save bar's "1 field needs fixing" opens the row and focuses the field. |
| 20 or more rows | No special case. The collapsed one-line strip of M23 and the rule "an opened row stays open until the page is left" are gone: every row is a summary and one is open. |

Accessible name of the row group: the role and the part's name, "Time server clock, SEL SEL-2488" ("no part yet"
without one). The summary button's name is the role and the facts ("L2 switch: 1 U, 77 W, 125 V DC, A and
B"), its description is the marks, and it carries `aria-keyshortcuts="Alt+ArrowUp Alt+ArrowDown"`.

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
same 24 px button, then the rule in muted 12 px on its own line ("10 A: next standard size above 7.1 A,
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
In the Accessories group of the time server row: part select (accessories category), quantity, remove. Ends with *Add
accessory* (ghost, small). Accessories go to loose material; the sub-row says so once, in muted text.

### Add a device
A secondary button under the last part row. It opens a menu (`role="menu"`) of categories: Fibre
patch panel, Firewall, External switch, Gateway, RTAC, I/O rack, Other. Picking one adds a part row of
that category with no part yet and focuses its part select; the row is the focused row. The built app picks the part
in a dialog first, so a row is never empty. Adding writes at once and keeps an unsaved draft ([`editing.md`](editing.md)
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
  the ruler at the waist U number (it has no label over the frame, so it never covers the unit on it). A KVM or console whose bottom edge sits on it shows a small
  check; one pinned away from it carries a warning badge "Pinned away from waist height".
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
