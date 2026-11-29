# Editing model (v0.2)

Design for the v0.2 editors (M16 library, M17 projects and panels, M18 loose material). Ali tested
v0.1.0 and found settings, panels and the library read as static examples. For v0.2, **every value the
app shows is real and editable, or says why it is not**. A control that cannot act is not drawn as
if it could: it is absent, or disabled with a reason beside it (backlog points 4, 7 and 9).
Business rules stay in the engine. The UI collects values, shows what the engine says about them and
writes through the engine's writers; it never sizes, places or validates by itself.

Files stay the source of truth, but nobody has to open one. YAML and `.bomproj` are for import, export and
backup. The YAML tabs stay as an advanced view (see "YAML tabs").

## Three kinds of write

| Kind | Where | How it behaves |
| --- | --- | --- |
| **Form** | Project, Substation settings, Parts, hand-written panel | Edits are held until the person saves. A **save bar** appears at the foot of the page while there are unsaved changes. |
| **Direct action** | Create or delete a project, substation, panel or document; board moves, pins and deletes; remove a row | Writes at once, says what it did in a toast, and offers **Undo** or has a backup behind it. Never silent. |
| **Pending set** | Library device and catalogue edits | Edits collect in a *pending changes* list. "Review and apply…" shows the diff (the same review as importing a library update) and writes one new local library version. See "Library editing (v0.2)". |

Rule of thumb: a *value* is saved with the form; a *record* appears or disappears at once.

## Overrides

A value the engine derives and the engineer may change follows one contract (plan M48): the engine
computes it and returns it with a `rule` text (`bomgen.models.output.Derived`: `value`, `rule`,
`override`, `source`); the file stores an override only when one is set; the screen shows it with the
"Derived value" component (components.md) and its marker; *Use automatic* removes the override. The UI
never re-implements a rule. Today: the main MCB (`panel_page` `derived.main_mcb_a`) and the part
overrides on Parts.

Every override a build applies is listed once, in the *Overrides* group of the Checks page
(`engine/overrides.py`, ADR 0040): the subject, "16 A instead of the automatic 10 A", the reason when one
is stored, and *Go to the field*. An override that weakens a check is a warning until it carries a
one-line reason, given on the Checks row or on the derived value itself and stored beside the override
(`options.override_reasons` by subject, `spares_list.reasons` by ordering code). Recording an issue
copies the risky overrides and their reasons into the issue, and the Revision History sheet prints them
in its OVERRIDES column.

## Save bar

A strip fixed to the foot of the content area, shown only while the page has unsaved changes.

- Left: a dot and **"3 unsaved changes · saved to substation.yaml"**. It names the file that will be written.
- Right: **Discard** (secondary) and **Save changes** (primary, shows `Ctrl+S`).
- While any field is invalid the left text becomes a red **"1 field needs fixing before you can save."**
  with the error icon, Save is disabled, and clicking the text moves focus to the first invalid field.
- The status bar says "Unsaved changes" in warning colour while the bar shows.
- Discard restores the saved values and toasts "Changes discarded". Save writes, clears the bar and toasts
  "Saved 3 changes".
- The header has no Save button on form pages: one place to save, always in the same place.
- Not shown on the Substations and Backup tabs of a project, or on the Panels board, whose actions write at once.

**Leaving with unsaved changes** (a navigation link, a different project or substation, closing the app)
opens a dialog: *Keep editing* · *Discard changes* · *Save and leave*. Save and leave is disabled while
a field is invalid, and says why. Moving between tabs of the same page keeps the changes.

## Validation

- Each field is checked as it is edited, by the engine's model for that file, so the message is the
  engine's, in words: a pattern or type error from the model ("String should match pattern …") is
  never shown as is; the app names what to enter ("Pick a part from the library.").
- Choice values show labels, not the model's enum values: "Continuous", not `CONTINUOUS`;
  "Serial port", not `serial_port`. Show the **problem and the fix**: "Enter the number of field IEDs, for example 40."
- A field is marked (red border, error icon, message under it) once it has been left or once it is
  invalid *and* was valid before; an empty required field in a new record is marked on first save attempt,
  not while the person is still typing in the first field.
- Number fields accept digits and one decimal point; anything else is invalid until fixed.
- Problems that need the whole file (a missing document, a part not in the library) come back on
  save, appear as errors on the field they name, and also appear in **Checks** as today.
- A save that the engine refuses shows a red banner at the top of the page naming the file and the
  reason; nothing is written and the edits stay in the form.

### Redrawing after a change (M174)

A screen that draws again after a field changed does it through the shell's **`App.renderSoon`** (`ui.js`), never by calling `App.render()` from the `input`, `change` or `keydown` handler that made the change. `renderSoon` waits until the
key or the press that made the change is over (a timeout of 0, and, while the pointer is down, until it comes up, at most 400 ms), so the page is not drawn in the middle of it. A redraw in the middle did two things the engineer saw: **Tab out of a changed field left
the focus on the page**, not on the next field, and **a click on *Save device* straight after typing did nothing**, because the button was replaced between the press and the release. Both were found in the Library's device editor and fixed there (#552, M174).
The shared form helper (`App.draftForm`: Parts, the panel editor, Project and Settings) already redrew this way; the device editor now does too. **Loose material did redraw at once** on a change, and had both faults (v0.8.0 and earlier: after editing one field, typing in a second and clicking *Save changes* did nothing until a second click, and Tab out of a changed field fell to the page); it redraws through `App.renderSoon` since M186 (#566; `test_m186_loose_material_redraws_through_the_shells_delayed_redraw`). **Settings** still redraws in a microtask, but only for the spare ticks, whose change comes from their own click, so no press on another control is lost there (#566 checked it and left it).
A new editor is built on `renderSoon`, and its test presses Tab out of a changed field and clicks Save straight after typing.

## When the file changes behind the app

Colleagues and Windows sync can change a file the app has open. When the window regains focus the app
compares the modified time of the open project and substation files.

- No unsaved changes: reload quietly and toast "substation.yaml changed on disk. Reloaded."
- Unsaved changes: a warning banner at the top of the page: **"substation.yaml changed on disk since you
  opened it."** with *Reload (lose my changes)* and *Keep mine (overwrite the file)*. Neither is the default
  action; the page stays editable meanwhile.

## Creating

| Record | Entry point | What the person enters | What the app fills in |
| --- | --- | --- | --- |
| Project | Home › **New project…** (dialog) | Name, client (optional), device library (default: the active one), whether to add a first substation and its name | The folder, named from the project (shown, with "Change where projects are kept"), shared defaults from the spec, an empty document register, the library version stamp |
| Substation | Project › Substations › **New substation…** (dialog), or **Create from this…** | Step 1: name, start from (blank, a project template (plan M55), or a copy) and, for a blank one, the cabinet number, cabinet name and tag prefix patterns. Step 2, blank only: the design basis (DC and AC voltage, time synchronisation, Purdue scope, vendor list), prefilled and marked Assumed (plan N8, built, below) | Folder from the name; the enclosure and the three calculation documents from the previous substation or the example's values, marked assumed (plan M51), and three calculation documents in the register; Checks warns while a document number is TBD or a design value is assumed |
| Template | Substation › Settings › General › **Save as template…** (dialog) | Name, description (optional) | `templates/<key>.yaml` in the project folder: design basis, brands, spares, panel look, parts and roles, loose items; no panels, documents or quantities |
| Document | Project › Documents › **Add** (dialog) | Substation, name, number, revision, issue date | The register key |
| Part row | Parts › **Add a device** (category menu) | The category; then the part, part number, quantity, A and B and overrides in the row | Role from the category; data from the library part |
| Hand-written panel | Panels › **Add hand-written panel…** | Name, cabinet number, kind and **the first device**, picked with the part picker (M188, #572: it waits for the field, so the focus starts in Name; with no part picked *Add panel* says "Pick a part from the library." and puts the focus on the field; the old select could not be empty) | Tag prefix; the picked part as the panel's one device. When the substation's files have errors the dialog still opens and *Add panel* shows the refusal in it ("the substation's files have errors; fix them on Checks first"); the old button showed a message and no dialog |

A new substation opens on **Parts** with a **setup card** that lists what is left, in order: the number of
field IEDs, a part for each device row, confirm the design basis (plan N8, when a value is assumed), then "Show panel layout" (was "Generate preview"). Each step is done when its data exists.
Creating never needs a path, a file name or YAML. The folder name of a substation is fixed once it
exists; its **name** can change at any time (Rename), so file paths in a `.bomproj` do not move.

### New substation: two steps (plan N8, M126; built in M163, #544)

**Built as designed (Ali, 2026-11-29; Q135 (1) (a) and (2) (a); ADR 0046 accepted the same day: an assumed value is a comment in the substation file, `dc_voltage_v: 125  # ASSUMED`, and `design_basis:  # filled in from <name>`; deleting the comment by hand confirms the value).**
The departures, each from the built answer:

- **The Assumed badge and Confirm sit beside the field's `<label>`, not inside it**, and the badge describes the field (`components.md` "Assumed mark").
- **The three calculation documents keep their seeds**: numbered **TBD**, revision 00, dated today, with the number and the issue date marked Assumed (Project › Documents has its Assumed date and Confirm). The enclosure is the previous substation's, else the example's. The design said
  the documents were "filled in from the previous substation".
- **The Checks warning shows once the substation's checks can run**, that is once it has parts and panels. A brand-new substation with neither shows no Checks row yet.
- **The first substation of a new project** (made by the New project dialog) **still starts with no design basis**: it asks nothing and carries no mark, as before.
- **The "Confirm the design basis" step of the Parts setup card and the clause about assumed values on Build's issue line were not built with #544**; both are built since (M176, #561 and M182, #558; below, and `states.md` 5.5 and 6.5). The toast and the Settings banner say where to confirm.

Decision D8 (a), conflicts C1 and UI critique 34. A new substation keeps the seeds the engine needs, but asks
for the **design basis** before it is made and says which of its values nobody has confirmed. The dialog is
two steps for **a blank substation**. A copy or a template is created from step 1 (it brings its own design
basis, so nothing is asked twice). Component rules: [`components.md`](components.md) "Dialog" (two-step) and
"Assumed mark"; the words Checks uses: [`states.md`](states.md) section 6.5.

**Step 1 of 2, "New substation"** (five fields at most; the cabinet fields only for a blank one):

| Field | Control | Notes |
| --- | --- | --- |
| Name | Text, required, **the first field** | "The folder is made from the name and stays the same if you rename it later." Empty on Next: marked, "Enter a name, for example GIS Substation 04.", focus stays |
| Start from | Select: A blank substation, Template: …, A copy of … | Choosing a copy or a template hides the cabinet fields, shows what it takes ("A copy keeps the equipment, network, spares, design basis, design constants and loose material…") and turns Next into **Create substation** (and removes "Step 1 of 2") |
| Cabinet number | Text, mono | "{n} is the panel number, for example {n:04d} for 0001." |
| Cabinet name | Text, mono | |
| Tag prefix | Text, mono | |

The enclosure (make, model, three sizes, base frame, cable entry) and the three calculation documents (number,
revision and issue date each) are **not asked in the dialog**: with them step 1 held 19 fields, which is over
the limit the dialog component sets (it already did before this design). They are filled in (the enclosure from the previous
substation; **the documents keep their TBD seeds**, see the departures above), marked Assumed, and edited where they live: the panel's Enclosure tab (shared by all generated
panels) and Project › Documents, whose "Assumed date" mark and *Confirm* already exist. A line under the
cabinet fields says so. This is open question N8-1. **Built words:** "The enclosure is filled in from GIS Substation 01 [or: takes the example project's values] and the three calculation documents are numbered TBD. Both are marked Assumed: change them on a panel's Enclosure tab and on the project's Documents."

**Step 2 of 2, "<Name>: design basis"**: five fields, the first with the caret when the step opens.

| Field | Control | Prefilled from |
| --- | --- | --- |
| DC supply voltage, V | Number, mono | the previous substation, else the engine's standard (125) |
| AC supply voltage, V | Number, mono | the previous substation, else the standard (230) |
| Time synchronisation | Select, "Not stated" first | the previous substation, else the engine's standard if it has one |
| Purdue scope | Select, "Not stated" first | as above |
| Vendor list | Select of the project's lists, "None" first | the previous substation |

- **The previous substation** is the one made last in this project, named by the API with the values. The
  step's status line says where the values came from: "Filled in from GIS Substation 01." or "Filled in with
  the standard values." A value the previous substation had not confirmed is Assumed here too.
- **Assumed on every prefilled value**, on the right of the label row (**as built in #544, M163, ADR 0046 accepted: beside the label, not inside it, and the badge describes the field**; `components.md` "Assumed mark"). A value with no standard is
  "Not stated", carries no mark and its check will read Skipped (`states.md` 6.3).
- **Confirm all** (secondary, small) beside the status line; editing a field removes that field's mark; the
  status line counts what is left ("4 of 5 values are assumed", "All 5 values are confirmed") and is
  `aria-live="polite"`. Nothing is required: Create is always available.
- **Footer:** Back (ghost, left), Cancel, **Create substation** (primary). Enter in either number field presses
  Create. Back keeps both steps' values. Esc cancels the dialog.
- **After Create:** the new substation opens on **Parts** with its setup card, whose steps now are: the number
  of field IEDs, a part for each device, **Confirm the design basis** ("4 values are assumed from GIS Substation
  01. Confirm them or change them." with *Open Design basis*; done when none is left), show the panel layout
  (**built, M176, #561: four steps**, in this order, the last titled "Look at the panels". The confirm step's built words are "4 values are assumed. They were filled in from GIS Substation 01. Confirm them or change them." with the link *Open Design basis* to Settings › Design basis; when the last value is confirmed the step
  turns done, "Every value was confirmed. Checks compares the parts with them."; a substation that never had its design basis filled in has no such step. Seen in Edge: the card's four steps on a new substation and Enter on *Open Design basis* landing on the tab with its banner).
  A toast says "GIS Substation 04 created. 4 design values are assumed: confirm them under Settings, Design
  basis." (**built as written**).

**Settings › Design basis, afterwards.** The five fields carry the same Assumed badge, each with a ghost
**Confirm** button, and a warning banner at the top of the tab with **Confirm all** (`components.md` "Assumed
mark"; built: after *Confirm* the badge reads a muted "Confirmed" with the Changed marker, until Save changes writes it). Confirming or changing a value is an ordinary form edit (Changed marker, save bar); Save changes
writes it and the mark, the banner, the setup-card step and the Checks row go together. The other fields of the
tab (tags, nameplate text, notes) are not prefilled and never marked.

**What the dialog needs from the API** (the screens show, they decide nothing): the form call returns, besides
the cabinet defaults, `design_basis` with each of the five fields' value, its source ("previous", "standard" or
none) and the previous substation's name; the create call takes the values and which of them the engineer
confirmed; the substation page returns which design-basis fields are assumed (the existing `# ASSUMED` mark
convention is the model for storing it, the engine owner decides) and a writer that confirms a list of them;
`run_checks` returns the Checks row of `states.md` 6.5.

**Open questions (N8).**

**Both answered, as recommended, and built** (Q135 (1) (a), (2) (a)).

1. **N8-1: where the enclosure and the three documents are asked.** (a) Out of the dialog, filled in from the
   previous substation and marked Assumed, edited on their own pages (as above). (b) A third step, "Enclosure
   and documents", with today's 16 fields, keeping the dialog's five-field limit by waiving it for that one
   step. (c) Keep them on step 1 and the design basis on step 2, waiving the limit on step 1. **Recommended: (a).**
   Those values are already Assumed today and Checks already warns on a TBD document number; the dialog gains a
   question that matters more (the design basis) without growing, and an engineer who has the numbers can enter
   them in Project › Documents once for the whole project.
2. **N8-2: assumed values and readiness.** `states.md` open question 6; recommended (a), a Warning.

## Deleting and undoing

| Action | Confirmation | Safety net |
| --- | --- | --- |
| Remove a row (equipment, loose item, document row, panel device) | None | Toast with **Undo** for 8 s; also undone by Discard before save |
| Delete a document | None; disabled with the reason ("Used by Sheet 1. Pick another document there first.") when something uses it | Toast with Undo |
| Delete a substation | Dialog that states what goes (network, N panels, settings, its documents) and needs a tick box | A backup of the whole project is saved first and named in the toast |
| Delete a project | Dialog; the project name must be typed | A `.bomproj` is saved first in the app's Deleted folder; Home keeps "Restore deleted project" for 30 days |
| Board move, pin, delete | None | Undo (button, toast, Ctrl+Z) and "Reset to automatic" |
| Remove a vendor list | Dialog naming the substations that use it, when any do; Cancel is the default | Toast with Undo: the list and its substations' choice come back |

## Start the next revision (plan N15, M170)

**There was no design before the build** (Ali's decision D2 of 2026-11-29: *Build a draft* stays the main button, and this is added as a convenience). This section records what was built; the button, the dialog and their words
are in [`components.md`](components.md) "Start the next revision".

**The problem.** *Build as issued…* records a revision in the register and then refuses it ("Rev 02 is already issued"). The next issue meant editing the register by hand, one document at a time,
because the BOM and each calculation sheet has its own revision and date.

**What it does.** While the register's revision is already issued, Build shows a second action, **Start the next revision…**. Its dialog lists each document of the substation with its revision and date now and
the new revision, and one new issue date. Confirming writes them all in **one checked edit** (`io/fields.set_fields`): there is no save bar, as with Build's own switches. *Build as issued…* can then record the next issue.

| Rule | Behaviour |
| --- | --- |
| The next revision | Follows the form of the current one (`revision.next_rev`): 02 to 03, 09 to 10 (the width is kept), A to B, P1 to P2. Where the app cannot tell (Z, AB, 1.0, "Rev 3") the field is empty and the dialog asks. The screen works out nothing |
| The date | Today's unless changed; every document gets it. The engineer states it, so an assumed issue date loses its **Assumed** mark |
| Refused, with nothing written | A revision already issued ("Rev 03 of <document> is already issued. Give it a revision not issued yet."; only the substation's main document is checked); a blank revision ("Type the new revision of <document>."); a date that is not YYYY-MM-DD ("Type the issue date as YYYY-MM-DD, for example 2026-11-29."); a register that changed while the dialog was open ("The register changed since this dialog opened. Close it and open it again."); input files with errors ("2 errors in the input files block a new revision."). The sentence shows in the dialog, which stays open |
| Undo | The toast "Next revision started: Rev 03" carries **Undo**, which puts the register back **byte for byte** ("Back to Rev 02"). Refused, with nothing written, when the register has changed since ("The register changed since. Set the revisions on Project › Documents.") |
| Issues already recorded | Stay as they are |
| The workbook's file name | Follows the new revision (`…Rev03.xlsx`) unless the engineer typed another name. Before M170 the next workbook kept the old name after a revision changed (a fault found and fixed with it) |

**Keyboard.** The dialog opens with the focus in the first New rev field; Tab goes through the New rev fields, the date, Cancel and the primary button; Enter in a field presses the primary button; Esc and Cancel write nothing. After a
start, the focus is on *Build as issued…*; after an Undo, on *Start the next revision…*.

**A second place to start it: Project › Documents (plan Q177 (3) (a), M180, #559; built, no design before it).** The register is where an engineer sees the revisions, so each substation's band offers the same action while its revision is issued ("GIS Substation · 3 documents · Add · Rev 02 issued · Start the next revision…"; `components.md` "Start the next revision").
It opens **Build's own dialog** for that substation, with the same words, refusals and Undo (the dialog takes its substation as an argument, `App.nextRevision(sub, after)`, since M180; before it read the open substation and Build's cache, which was empty when Build had not been opened). While the register has unsaved edits the button is disabled with "Save or discard the changes first", as *Add* is.
**After a start**, the page reads the register again: the new revisions and the date show, the Assumed marks on those dates go, and the focus is on the Rev field of the band's first document. **After Undo** the old values and marks are back and the focus is on the band's button. The write is the same single checked edit; the table is not a form while the dialog runs.

## Parts rows: focus and unsaved changes (plan N10, M125; built in M165)

**Built as designed (Ali, 2026-11-29), with the answers of N10-1 (a) and N10-2 (a) below.** Departures: the Tab order is as the page is drawn, no side bar marks the open row, *Add a device* keeps its own menu and a "Duplicate tag" mark was added (`screens.md` "Departures in the built app"). **Two earlier departures are gone:** the row menu's Move items now show their key (M190, #571) and the "24 V DC supply" mark is drawn at rest, with its reason in the row's Data group (M176, #561; M183, #568). The tables that say "Today" below describe the page before M165. The page calls the
focused row the **open** row. UI critique 17 and 18, conflict C2. Parts is a form page (save bar), yet a row also holds structural actions
that write at once (add, remove, move, pin a switch, add an accessory). Today those lock while any value is
unsaved, and a row holds 12 to 20 controls. The design: **a row is a summary, one row at a time is open, and
the structural actions never wait for a save.** What a row shows is in [`components.md`](components.md) "Part
row"; this section says how focus moves and what an unsaved draft does.

**Which row is open.** One row, the **focused row**, shows its details. It is a state of the page, not part of
the draft: a save, a discard, a reload of the Result card or a check running does not open, close or move it.

| Input | Result |
| --- | --- |
| Click or press the summary button | Toggles that row. Opening a row closes the one that was open |
| Press anywhere else in a row: a field, the empty part of the row | That row becomes the focused row (it never closes by a press inside it) |
| Press elsewhere on the page | The focused row stays open |
| Enter or Space on the summary button | Toggles that row, focus stays on the button |
| ↑ or ↓ on a summary button | Focus moves to the previous or next row's summary button; nothing opens. Home and End go to the first and last row |
| Alt+↑ or Alt+↓ on a summary button | Moves the row up or down one place (below) |
| Tab and Shift+Tab | The page's order: summary, part, part number, quantity, menu, then the details when the row is open, then the next row. **Tab never opens or closes a row**, so tabbing down a column of parts does not shift the page. **Built: the order is summary, menu, part, part number, quantity** (the menu comes right after the summary line it belongs to, as the row is drawn), then the details |
| *Go to the row* (from Panel layout or Checks), the save bar's "needs fixing" jump, *Add a device* | Script moves focus to a field in that row, and the row opens |
| Esc in the details | Focus returns to the row's summary button; the row stays open. Esc in a value being edited cancels the edit, as before |

**The page does not move under the pointer.** When opening a row closes another one above it, the page scrolls
by the height the closed row lost, in the same frame, so the field that was pressed stays where it was and the
click completes. The prototype does this and measures it: with the L1 switch row (303 px open, 82 px closed) open
above, pressing the Operator workstation's quantity left its top edge at 472.19 px before and after. Builders
test it with `getBoundingClientRect` (within 1 px) for a row above, and below, the focused one.

**An unsaved draft on a row that is not focused.** The row shows a Changed dot before its role label, "N unsaved"
among its marks, and the drafted values in its facts (`components.md`); a changed part, part number or quantity
keeps its own marker; an invalid value is an error mark and a `danger` border. The save bar counts every
change on the page, so nothing hides in a closed row.

**Structural actions work with a draft.** The draft is **keyed by the row's id**, not by its position, so a
row keeps its draft when it moves and loses only its own when it goes. (Today the draft keys hold the row index,
and every write re-reads the page, which is why the actions lock.) At save, the UI turns each id into the row's
current index.

| Action | Today | Aligned |
| --- | --- | --- |
| Move up, Move down (menu, or Alt+↑ and Alt+↓ on the summary) | The menu button is disabled: "Save or discard the changes first" | Writes the new order at once; the draft is kept and follows its row. Toast "Moved L2 switch up. Your 3 unsaved changes are kept." with Undo (moves it back; the draft is untouched). Focus stays on the moved row's summary |
| Add a device | Disabled | Opens its dialog, writes the row at once, draft kept. The new row is the focused row with its part focused. Toast "Added Firewall. Pick its part. Your 3 unsaved changes are kept." |
| Remove (menu) | Disabled | Writes at once. **Nothing is asked.** The row's own draft goes with it: "Removed Gateway and its 2 unsaved changes." with Undo, which brings back the row **and** its draft. Drafts on other rows stay; the save bar's count drops by the removed row's changes and the bar goes when none is left. Focus moves to the next row's summary (the previous one for the last row) |
| Pin this switch… (SFPs group) | Disabled | Writes at once; the row's draft values are kept |
| Add accessory, remove accessory, accessory quantity | Add is disabled | Write at once; the draft is kept |
| IED schedule: add a row, remove a row; External links: add a link, remove a link | Disabled | Same rule as device rows: written at once, the draft kept and keyed by a row key that survives the write; remove takes its row's draft with it, Undo brings both back |
| Import CSV… (IED schedule) | Disabled | The one action that **asks**: it replaces the schedule's rows, so when any has an unsaved change the dialog adds "N unsaved changes in them are discarded." above its Import button. Without such a change it asks nothing more than today |
| Show panel layout | Disabled: "Save your changes first." | **Stays disabled.** It is not structural: the layout is built from the saved file |
| Quick count against IED schedule | Disabled while unsaved | Switching the view needs no save and works; Quick count stays disabled while the schedule has rows |

- **What is kept:** every unsaved value of every row that is still there. **What is asked:** nothing, except
  Import CSV… above and the leave-page dialog of the save bar (Keep editing, Discard changes, Save and leave),
  which is unchanged.
- **Discard** restores the saved values and nothing else. It does not undo a move, an add or a remove, which
  were written when they happened and have their own Undo. When a structural action has happened since the last
  save its toast says so: "Changes discarded. Rows you moved, added or removed stay as they are."
- **The only lock** is a write in flight. While a save or a structural write runs (a few hundred milliseconds)
  the structural controls show their busy state and ignore a click, as every busy button does; they are not
  disabled for the time a person takes to type.
- **A file changed on disk** keeps the banner of "When the file changes behind the app", with the draft in it.
- **Row ids:** the engine's equipment ids (the role or a name made unique when a row is added) are stable
  across a move and across the page being read again, which is what the keys need. If a row ever has no id
  the UI cannot hold a draft for it, and the screens report that as a bug.

**Open questions (N10), answered by "Build all as designed" (Ali, 2026-11-29): (a) and (a), as recommended and built.**

1. **N10-1: does Tab open a row?** (a) No: Tab, Shift+Tab and the arrows only move the focus; Enter or Space
   opens (as above). (b) Yes: the row that holds the focus is open, so tabbing down the part column opens and
   closes a row at each stop and the page shifts as it goes. **Recommended: (a)**, because a keyboard user
   tabbing 12 rows would otherwise move the page 12 times and lose the place; the cost is one extra key to open a
   row, and a mouse user (who presses a field) loses nothing.
2. **N10-2: the part number and the quantity at rest.** (a) Both stay editable on the second line, as today
   (a row at rest is 82 px, 12 rows are 984 px). (b) Read as text in the facts and edited in the details: a row
   at rest is one line of about 44 px, 12 rows fit one screen, but every edit of a part number or a quantity
   costs a press to open the row. **Recommended: (a)**: they are the two fields an engineer edits down the whole
   page, and the plan asks for no new control, not for fewer of the three that exist.

## Panels board: drag, drop, pin, delete

The board is a **direct-action** surface: every change writes `layout.overrides` or `layout.removed` at
once, shows the new layout, and offers Undo. The status bar reads "Substation saved just now"; there is
no save bar on the board. The engine places everything; the board only records what the person
decided and shows what the engine returns (`layout_preview`).

### Pins

A **pin** holds a unit (or a pair) at a panel and a U (since M164; it was a position among the panel's rack devices), so it stays there when the
network or equipment changes. It is the user-facing word for a layout override.

- Dragging or moving a device **pins** it. The block shows a pin icon and the selection bar offers **Unpin**.
- **Pin here** pins a device where it already is, without moving it. A pin that equals the automatic place is
  kept (engine need below).
- **Unpin** hands the device back to the layout; it is placed again automatically.
- A pin holds. The layout still fills first and the overrides are applied after it (R7, #100), so a pinned unit is where it was pinned and the layout does not move it.
- A pair is pinned and unpinned together; "Move this unit only…" pins one unit.
- The header link reads "2 pinned · 1 deleted" (or "Nothing pinned or deleted") and opens the list:
  each row says what is pinned ("L1 switch 2 (pair) to panels 3 and 4, position 2") with **Unpin**, and each
  deleted device with **Restore**.
- **Reset to automatic** releases every pin and deletion, after a confirmation that counts them. It can be undone.

### Hand-written panels

When a substation keeps hand-written panel files (`manual_panels`), the board is **read-only**:
no grips, no drop targets, no Pin, Unpin or Delete, and no Move… dialog. Build reads the panel
files, not the layout, so a pin would change the board and not the BOM; offering one would
promise an effect it cannot have. The board still shows what `bomgen layout` would write, so
the person can compare, under one banner line: "Hand-written panels. The board shows what
`bomgen layout` would write; Build uses your panel files." with a "Show N problem(s)" button
that lists what running the layout would report.

When the substation has equipment, the banner also has **Lay out panels from the equipment**. It opens a
confirmation: "This replaces N hand-written panel files with panels laid out from the equipment. Copies
are kept in panels/hand-written-…/." It names any listed hand-written panel the layout does not write
(it leaves the BOM; its file stays). **Lay out panels** writes the generated files as `bomgen layout
--force` does, after copying each file it replaces to `panels/hand-written-<YYYYMMDD-HHMMSS>/`; the board
then reloads, can be dragged, and a toast names the copy folder. **Cancel** changes nothing.

### Drag and drop contract

The board never draws an affordance that does not act. The grip, the grab cursor and the drop targets exist
only when the board can write; otherwise the page shows one line: "Moving a device here is not available
yet. To move one, add it to layout.overrides in substation.yaml." and the blocks are plain.

| State | What the person sees |
| --- | --- |
| Idle | Block with a grip; cursor `grab` on hover |
| Dragging | The source block is dimmed (45%); cursor `grabbing`; the destination is evaluated live |
| Over a panel that can take it | The panel (both panels of a pair, when moving a pair) gets a green border and tint, and a blue **insertion line** with a dot shows the position between two blocks |
| Over a panel that cannot | Red border and tint, cursor `not-allowed`; no insertion line |
| Drop that fits | The layout runs again, the block shows the pin, a toast says "Pinned L2 switch (pair) to panels 3 and 4, position 2" with Undo (**built since M164: "Pinned Time server clock to panel 1, U 29"**, a panel and a U) |
| Drop that does not fit | Nothing changes; a red banner says why: "Panel 1 needs 34 U, only 32 U may be used. Nothing was changed." |
| Drop where it already is | Nothing happens, no toast |
| Esc while dragging | Cancels |

- Dragging a redundant unit moves the **pair**; hold **Alt** to move that unit only. Side rules hold: an A unit only
  goes to an odd panel, a B unit only to an even one.
- The position is the gap the pointer is in. Dropping into the same panel only changes the position.
- Moves never re-flow other devices silently. If a move does not fit, it is refused.
- **Panel layout (M22; was Device preview)** uses the same contract on its front views, with pointer events as on the board
  (M19). A drop at a U writes a pin with that position. A KVM or console may be dropped away from waist
  height: the pin wins, and the unit is marked "Pinned away from waist height". Its keyboard path is the key map
  of "Racks: one component and one key map" (Alt+↑ ↓ ← →, P, U, O, Delete); a move pins with the same toast and
  Undo, and Unpin hands the unit back to the layout.

### Keyboard

One key map for the board and Panel layout: see "Racks: one component and one key map" below (Alt+↑ ↓ ← → move,
P pins, U unpins, O opens the row on Parts, Delete deletes, Ctrl+Z undoes, ? shows the keys). **Move…** in the
selection bar opens the destination list with the panel and a position (where the layout puts it, at the top, at
the bottom), and greys out panels that do not fit with the reason.

### Delete

Delete removes a device from the BOM (`layout.removed`). It is not a pin. The toast says so ("Deleted Gateway
(both units) from the BOM") with Undo, and the list offers Restore.

## Racks: one component and one key map (plan N9, M127; built in M164)

**Built as designed (Ali, 2026-11-29)** with the answers N9-1 (a), N9-2 (a) and N9-3 (a) below, and with the departures named in the text and listed under "Departures in the built app" in `screens.md`. UI critique 14, 21, 38, 41 and 46's neighbours; decided by Ali on 2026-11-27: the Panels board and Panel layout
**stay two screens and are aligned**. They draw one rack component ([`components.md`](components.md) "Rack"),
follow one selection, pin, delete and undo contract and one key map. The contract of "Panels board: drag, drop,
pin, delete" above holds for both; this section is what changes in it.

### The key map (both screens)

Keys act on the unit that has the keyboard focus (a rack block, or its row in the Panel layout table). Plain
arrows are left to the page, so nothing a person scrolls with moves a unit by accident.

| Key | Does | Notes |
| --- | --- | --- |
| Tab, Shift+Tab | Visit the units | Panel by panel, left to right, each panel from the top |
| Enter or Space | Select the unit, or clear the selection | The bar above the racks names it |
| Alt+↑, Alt+↓ | Move it up or down one place in its panel and pin it | A place is the next spot the engine allows: past the neighbouring unit, or one U into free space. Not offered, and the bar's button hidden, when the engine finds none |
| Alt+←, Alt+→ | Move it to the next panel before or after, and pin it (a redundant pair to the neighbouring pair) | The layout puts it in that panel; a panel that cannot take it gives the usual "Not moved." banner |
| P | Pin it where it is | Already pinned: the status line says "Already pinned." |
| U | Unpin it: the layout places it again | Not pinned: "Not pinned." |
| O | Open the unit's row on Parts | The row opens and its part is focused (plan N10) |
| Delete | Delete it from the BOM (a pair goes together) | One undo step. Nothing is asked, because the Undo is complete; it is **announced**: the toast "Deleted L1 switch 2 (both units) from the BOM. Press Ctrl+Z to undo." and the same text in the live region |
| Ctrl+Z | Undo the last pin, unpin, move or delete | One history for both screens while the substation is open, so a pin made on Panel layout is undone from the board and the other way round |
| Esc | Cancel a drag; otherwise clear the selection | |
| ? | Show the keys | |

Alt+drag moves one unit of a pair, as before. The keys do nothing on a read-only rack (hand-written panels).

**Where the keys are shown.** (1) **`?`** opens the app's **Keys and words dialog** on this screen's block ("Panels and Panel layout: the racks") from anywhere on the page, so the app keeps
one list of keys (`screens.md` "Keys and words"; question M140-6 (a)). **Built without the Keys button and without a legend of its own**: the design had a Keys button at the right of the selection bar and
of the hint, and a popover legend. (2) Each bar button carries its key in its tooltip and in `aria-keyshortcuts`. (3) The hint says "Press ? for the keys." (4) A menu shows the key where it offers the action
(**built since M190, #571: the Parts row menu's two Move items show `Alt+↑` and `Alt+↓` at their right end**). Nothing is shown only in a tooltip. The muted "Keys:" sentence above the racks (M136) stays, as the units' description; **since M177 (#562) it is built from the registry's block** (`keysLine`), so a key is written once (`components.md` "Rack" gives its words and its three lines).

**Delete on Panel layout.** The unit and its table row are the same thing the board shows, and a unit that
should not be in the BOM is as likely to be noticed here as there, so Panel layout offers Delete with the same
rules (`layout.removed`, one undo step, Restore from the board's "N pinned · M deleted" list). Open question N9-1.

### What each screen did, and what it does now

| Aspect | Panels board today | Panel layout today | Aligned (both) |
| --- | --- | --- | --- |
| Rack width | 232 px | 268 px | 232 px; the layout's frames still scroll sideways when they do not fit |
| Header | Name link to the panel editor, side badge | Name button that filters the table, side badge | Name is a link to the panel editor; the table is filtered by its chips |
| Meter and counts | Meter, "21 of 32 U used · 11 U free" | No meter, "23 of 32 U used · waist 1000 mm" | Meter, "23 of 32 U used · 9 U free", then the waist key, then the problem line when any panel has one |
| Ruler and waist line | None | U ruler every 5 U, dashed waist line | Both |
| Base frame, DIN-rail footer | Footer "N DIN-rail parts · no rack space" | Base frame band and a footer listing the tags | Base frame band and the footer with tags |
| Unit text | Role name, part id in mono from 2 U | BOM tag in mono, height | Role name and number; the BOM tag in mono from 2 U (the API gives the board the tag, as Panel layout has it) |
| Height of a unit with a cable manager | "1 U" and a band "Cable manager 1 U" | "1 U + CM" and a centred "Cable manager" band, filled | "1 U" and the band "Cable manager · 1 U", dashed rule, no fill, 17 px |
| Text size in blocks | 11.5 px | 10 to 11.5 px | 12 px or more |
| Grip icon on a unit | A grip at the left | None | None on either: the `grab` cursor and the hint say a unit can be dragged, and the tag keeps its room |
| Blank plates | Drawn as 1 U gaps with a rule | Not drawn (empty well) | Drawn, from the engine's block list |
| Free space, reserve | Dashed and dotted boxes | Not drawn | Both |
| Selected unit | Fill, border and a 2 px outline in the action colour: it looks like the focus ring | Fill and a 1 px ring | Fill, border and the `check` before the name; **no side bar** (`components.md` "General rules", Q171); the focus ring is outside, 2 px `focus`, offset 2 px |
| Partner of a selected pair unit | Dashed outline | None | Dashed outline on both |
| Pin mark | Pin icon at the right of the block | Pin icon after the tag; "Pinned" in the table | The pin icon before the height; "pinned" in the accessible name; the table keeps "Pinned" |
| Select and clear | Click, Enter, Space toggle | Click, Enter, Space toggle | Unchanged |
| Selection bar | Above the racks | Below the front views | Above the racks, one bar |
| Bar actions | Move pair…, Move this unit only…, Pin here, Unpin, Delete pair | Up 1 U, Down 1 U, Unpin | Up 1 U, Down 1 U, Move… (pair: Move pair…, Move this unit only…), Pin here or Unpin, Open on Parts, Delete, close (**built: no Keys button**) |
| Move… dialog | Yes | No | Yes, on both; the destination list shows each panel and the resulting U, greyed with the reason when it does not fit |
| Pin here | A button | None | A button and P |
| Open the device's row | None | "Go to the row" only in the issue box | A button and O, on both |
| Delete | Button and Delete key, silent | None | Button and Delete key, announced, one undo step |
| Keys that move a unit | Alt+↑ ↓ ← → | Plain ↑ and ↓ on a selected unit (1 U) | Alt+↑ ↓ ← →; plain arrows are the page's |
| Undo | Header button, Ctrl+Z, toast | Toast only | Header button on both, Ctrl+Z on both, toast; one shared history |
| Drag feedback | Green or red border, insertion line | Green or red border, ghost "U 9" | Both keep their position marker and add the drag line in words |
| Refused drop | Banner "Not moved. … Nothing was changed." | The same | Unchanged |
| What a pin writes | A position among the panel's rack devices | A top U | A panel and a U for both; positions already saved keep working and show at the U they give (needs, below) |
| Where the keys are shown | `aria-keyshortcuts` on Move…, a help icon about blank plates | A hint "Or drag it on the front view" | `?` (the shared Keys and words dialog; **no Keys button**), tooltips, the hint |
| Hint with nothing selected | A long sentence | A different sentence | One sentence: "Select a unit to see its tag, drag it to a panel or a position, or pin it. Press ? for the keys." |
| Read-only (hand-written panels) | No grips, no pins, one banner | The same, a different banner | The same rack, no grip or drop target, one banner each (their sentences stay) |

**Built, where it differs from the table** (M164): the aligned column is what both screens do, except that the Keys button and its legend are not drawn (the shared dialog), the selected unit has no side bar (Q171),
the focus ring is 2 px outside at an offset of 2 px, the selection bar names the part by make and model after the tag, the per-rack problem line uses the `info` icon, the drag captions are the design's with three differences and the Move… dialog says where the unit lands (M177, #562; `components.md` "Rack", "Drag feedback in words"), racks are 24 px apart on both screens and 8 px inside a pair (measured with `getBoundingClientRect` in Edge at 1280 px, M177; the design said 20 px between pairs on the board), and the reserve is drawn below U1. On Panel layout the 1 U step moved from plain ↑ and ↓ to Alt+↑ and Alt+↓, and a click on a rack's name opens the panel editor;
the board's grip icon is gone and its second line shows the BOM tag from 2 U up where it showed make and model (still in the tooltip, the bar and the spoken name).

### What the builders need from the engine and the API

The screens draw and send; they do not compute a place, a gap or a fit.

- **One rack model per panel**, the same call shape for both screens: an ordered list of blocks `{kind: unit |
  plate | free | reserve, top_u, height_u}` and, per unit, `device`, `n`, `side`, the **BOM tag**, the part id, its
  own height and its cable manager height, `pinned`, and the waist state. Today `substation_layout` gives a
  board-shaped panel (`block_u`, `plate_below_u`, `free_u`, no tag) and `device_preview` a U-shaped one (`top_u`,
  no plates); the plates and the free runs come from the engine in both.
- **A pin is a panel and a top U.** The board's drop and its Alt+↑ ↓ currently write `position`; both screens write
  the U (`top_u`), and a saved `position` pin is shown at the U it gives. If the engine cannot, this table keeps
  one row: "What a pin writes". **Built (M164):** every new pin, drop, Alt+arrow and *Move…* writes `{ pair: l1, unit: 3, panel: [1, 2], top_u: 32 }` where it wrote
  `{ …, position: 1 }`; a `position` pin already saved keeps working. The layout's rules did not change: the same arrangement gives the same panel file. The engine supplies the rack
  (`rack_blocks`), the next place (`next_place`, one U into free space, else past the neighbouring unit) and the pin (`pin_at`); the screens decide none of it.
- **`next_place(overrides, unit, direction)`** returns the nearest placement the engine accepts in that direction
  (a swap with the neighbouring unit, or one U into free space) or none; it drives Alt+↑ ↓ and the Up and Down
  buttons on both screens (Panel layout probes `check_layout` for 1 U today, which fails on a packed rack).
- **`check_layout`** (exists) keeps answering drag, Move… and the keys; its reason is the sentence the drag line and
  the banner show.
- **One undo history** kept by the app for the open substation: each pin, unpin, move, delete and reset on either
  screen is one entry (the write's "before"), so Ctrl+Z works across both.
- **Delete on Panel layout** needs the writer the board already uses (`set_layout_removed`) from that screen.
- **Icons:** `keys` (a keyboard) is new in the icon set; the prototype draws it.

**Open questions (N9), answered by "Build all as designed" (Ali, 2026-11-29): (a), (a) and (a), as recommended and built.**

1. **N9-1: Delete on Panel layout.** (a) Offer it, with the board's rules (as above). (b) Keep Delete on the board
   only; on Panel layout the key says "Delete is on the Panels board." and the bar has no Delete button.
   **Recommended: (a)**: Ali asked for one key map, and a unit that should not be in the BOM is as visible here
   as there. (b) is the smaller build; the table above then keeps one row: "Delete".
2. **N9-2: what a pin writes.** (a) A panel and a U on both screens (as above; needs the engine to read
   `position` pins as U). (b) Each screen keeps its own: a position on the board, a U on Panel layout; the keys
   and the words are aligned all the same. **Recommended: (a)**; it is the only way Alt+↑ ↓ means the same on
   both, and if the engine cannot, (b) costs the board nothing it has today.
3. **N9-3: the board's unit text.** (a) Role name, and the BOM tag from 2 U up, which asks the API to give the
   board the tag (as above). (b) The board keeps the part id on its second line. **Recommended: (a)**; the tag is
   what the table, the Checks rows and the workbook call the unit.

## Panel editor (v0.2)

- **Generated panels.** Devices stay read-only (they follow Network and the board; each row links to the board).
  **Enclosure** is editable and shared by all generated panels, with a note that says so. **Options** are
  editable with an **Apply to** switch: *All generated panels* or *This panel only*; a value set for one panel
  is marked **Own value** with a link to go back to the shared one. **Port plans** are editable; they belong
  to the equipment, so a change applies to the other panels with that device and to both sides, and the tab says so.
  Each section is one row of the panel and is headed by the row's BOM tag; a device's second row in a panel
  reads "Edited above" (M96, `screens.md` "Departures").
  **Document** is editable. The YAML tab is read-only.
- **Hand-written panels.** Everything is editable, as before, plus **Delete panel…** (confirmation, Undo).
  Created from Panels › **Add hand-written panel…**.
- **A mirror panel's Options and Terminals tabs are editable (plan Q180 (2) (a), M189, #573).** A mirror (a panel file that says `mirror_of`, like the example's PSA Cabinet - 002) took its options from the mirrored panel and showed them as a read-only list, so a stop or a check that said "Set Auxiliary socket to 10 A … under Panels › PSA Cabinet - 002 › Options" sent
  the engineer to a tab with nothing to set. **The facts, from the code:** a mirror has options of its own. Its file may set any option, and the loader lays the mirror's values over the mirrored panel's one option at a time; only the **kind, the enclosure, the devices and the port plans** come from the mirrored panel alone. The writers already took a mirror's file; the screen never offered the fields. Built, no earlier design:
  - **Options and Terminals are the editor's usual form**, with the save bar, *Discard* and the model's refusals ("Saved 1 change to the panel file"; the file keeps its comments). **A value the mirror does not set shows the mirrored panel's and says whose it is:** "As PSA Cabinet - 001: 3" in the placeholder or the first option of a select ("As PSA Cabinet - 001: 6 A"). **A value it sets** carries an **Own value** badge with the mirrored panel's value ("Own value · PSA Cabinet - 001: 3") and a ghost button **"Use PSA Cabinet - 001's value"**, which removes the key again. A lede on Options says "Each option is PSA Cabinet - 001's until you set one for this panel. Empty a value to take PSA Cabinet - 001's again." with a link *Open PSA Cabinet - 001's options*.
  - **An override that is the mirrored panel's** (the 16 A main MCB in the example) says so ("16 A is PSA Cabinet - 001's. Click the rating to type this panel's own."), and its reset arrow, which did nothing before, reads **"Change it on PSA Cabinet - 001"** and opens that panel's tab.
  - **Where the mirror's own value replaces a whole group of the mirrored panel's** (the housekeeping kit; the terminal overrides, the block types and the miscellaneous rows), the tab says so: "Once this panel has its own kit, PSA Cabinet - 001's no longer reaches it." and "This panel has its own overrides, so PSA Cabinet - 001's no longer reach it." The grounding busbars have the same badge and "Use PSA Cabinet - 001's busbars".
  - **The banner** no longer says the options are only the mirrored panel's: "Mirror of PSA Cabinet - 001. It takes its devices, enclosure and port plans from that panel, so they are shown here as they are. Change them on PSA Cabinet - 001. Its options are PSA Cabinet - 001's too, but a value you set on Options or Terminals is kept for this panel only."
  - **Enclosure, Devices, Port plans and Document stay read-only** on a mirror (Document and the identity fields are the mirror's own and could be edited: a follow-up recorded in #573). Nothing a user could do before is lost.
  - Seen in Edge (the agent, then the lead): the fields and their "As …" texts, a value typed and saved, the badge, the button and a second save putting the file back as it was, *Discard*, the refusal for −14, the link and the arrow opening the mirrored panel, a stop naming this panel's Options tab cleared by typing 10, the XIP quantity on Terminals set and put back. **Not seen:** a stray strip override inherited from the mirrored panel (a node test covers it) and the dark theme.
- **While the automatic values are stopped (plan Q180 (1) and (3), M181, #560).** When the engine stops on a substation (`states.md` 7.1) the panel editor still opens, and two things can now be done from it.
  - **A heater whose part gives no rated power:** the Options tab shows the breaker ratings even while stopped, with no automatic value beside them: "No automatic rating while the values are stopped. A rating you type here is used." A rating typed under *Heater breaker rating* clears the stop (the engine takes it and says "No automatic rating: the heater part, <part>, gives no rated power on an AC supply"); emptied, the stop is back.
    The stop names both fixes: "Set its Rated power in the Library, or type the Heater breaker rating under Panels › <cabinet> › Options." This needed `HousekeepingBranch.rule_rating_a`, where 0 now means no rule gives a rating (as the DC main already had it). A rating typed this way is **not listed under Checks › Overrides**, because there is no automatic value it replaces (recorded as a question in #560); the heater's watts stay out of the AC total, as those of any part with no rated power do.
  - **An override on a strip the panel no longer has can be cleared.** Such an override stops the values, and the Terminals tab was empty while they were stopped, so the stop could not be acted on. The tab now lists them under **"Overrides on strips this panel does not have"**, a row each with the strip, what is set and a **Clear** button, through the save bar (so *Discard* undoes it). A cleared row reads "Cleared. Save to apply." On a mirror whose stray is the mirrored panel's, the button reads **"Clear for this panel"** and gives the mirror its own list without the strays, **written at once** (toast "Cleared for PSA Cabinet - 002"), not through the save bar: see question M191-3 in `screens.md`. The stop reads "… Clear it under Panels › <cabinet> › Terminals, which lists it, or give the panel that strip again." and names every stray at once.

## Engine needs for the board

- An override may carry a **position** (index among the panel's rack devices): `DeviceMove.position`,
  `PairMove.position`, optional.
- An override that equals the automatic place must be **kept**, not dropped, so that "Pin here" holds.
- Overrides are applied after the automatic fill (R7, #100). A pin holds the unit where it was pinned; a pin that cannot fit is a reported error, never a silent reflow.
- `layout_preview` keeps returning, per device, whether it is pinned and its position in the panel.
- The writers write `layout.overrides` and `layout.removed` for each action and return the new
  `layout_preview`.

## Back-end needs for the generated-panel editor

What the panel editor writes, by model field. Most fields exist in the model; what is missing is the writer, and
for two of them a way to go back.

| Editor control | Model field | What is needed |
| --- | --- | --- |
| Enclosure and kind, *All generated panels* | `generated_panels.enclosure`, `generated_panels.kind` | Writer; per-field validation of the `Enclosure` fields. |
| Enclosure and kind, *This panel only* (M50) | `generated_panels.enclosure_by_panel[n]`, `generated_panels.kind_by_panel[n]` | *Give this panel its own enclosure* writes a copy of the shared one (`set_enclosure` with `panel`), then fields edit it; *Use the shared enclosure* removes it. Kind's empty choice removes `kind_by_panel[n]`. `panel_page` returns `shared` (enclosure, kind, `own_enclosure`, `own_kind`). |
| Options, *All generated panels* | `generated_panels.options` | Writer; validation by `PanelOptions` for each key. |
| Spare ratings, grounding busbars (M58) | `options.ac_spare_rating_a`, `dc_spare_rating_a`, `grounding_busbars` | The spare ratings are derived values (`panel_page.derived.ac_spare_a`, `dc_spare_a`, with their rule). The busbars are one checkbox per entry of `panel_page.busbars` (the library's catalogue), written at once with `set_panel_option` or `set_panel_field`; *Use the shared busbars* removes a panel's own list. |
| Cabinet housekeeping (M56b, ADR 0032) | `options.housekeeping.lamps`, `fans`, `thermostats_forced`, `thermostats_natural`, `filters`, `heater`, `hygrostat`, `branch_ratings.<load>`; `options.smoke_detector` | `panel_page.housekeeping` gives the spec's `defaults`, which library `roles` exist, and each load's rating as a derived value with its rule. Draft keys `hk.<all\|n>.<field>` (hand-written: `hk.<field>`); a panel's own kit replaces the shared one. |
| Socket pick list (M56, ADR 0032) | `options.housekeeping.socket` | A select under *Cabinet housekeeping* of `panel_page.housekeeping.sockets` (the library's `category: socket` parts); empty is `socket_default`, the catalogue's socket. Used only when `aux_socket_a` is set; the branch is the AC set's rating at least `aux_socket_a`, or more from the part's AC watts. A part that is not a library socket is refused by the loader at the field. Draft key `hk.<all\|n>.socket` (hand-written: `hk.socket`). |
| Terminals tab (M57, ADR 0033) | `options.terminal_overrides[strip]`, `options.terminal_block_overrides[strip]` (generated: `generated_panels.options` or `options_by_panel[n]`); `spares.terminals_fraction` on Project › Overview and Parts › Network fine tuning | `panel_page.terminals` gives each strip its `block`, `block_override` and `qty` as a derived value with its rule; `terminal_blocks` lists the catalogue's types. Draft keys `t.<all\|n>.<strip>` and `tb.<all\|n>.<strip>` (hand-written: `t.<strip>`); empty removes the override. A panel's own map replaces the shared one. |
| Tag, type code, first number on a hand-written row (M59) | `devices[].tag`, `tag_type`, `first_nn` | Draft fields under each Devices row; `panel_page` gives each row its unit `tags` (the placeholder) and the `duplicate` sentence of the duplicate-tag check. |
| Alarm on branch MCB trip (M58) | `equipment[].alarm_on_branch_mcb`, hand-written `devices[].alarm_on_branch_mcb` | Unset follows the library. Parts writes it only when it differs from the library (`parts_page` row `alarm: {on, default}`). A hand-written row offers Library / On / Off where the part has a branch MCB (`devices[].branch_mcb`, `alarm_default`). |
| Options, *This panel only* | `generated_panels.options_by_panel[n]` | Writer that sets one key for panel `n`, and one that **removes** the key again (the "Own value, use the shared one" link). The reader must report, per option, whether panel `n` has its own value, and the shared value it overrides. |
| Port plans | `equipment[].port_plan` (`uplinks_l3`, `uplinks`, `downlinks`, `serial_ports`) | Writer per equipment row. The plan is per unit and scaled by the row's `qty`, so a change reaches every panel that holds that device and both sides of a redundant pair; the tab says so. |
| Document | `generated_panels.document` | Writer; the document must be in the register. |
| Hand-written panel (all tabs) | `panels/<id>.yaml` | Write, create and delete the file, and keep `manual_panels` in the substation file in step. |

Each writer returns the new `layout_preview` and the problems it caused, as the board's writers do.

## Field inventory

What each form shows, so every field in the models is reachable. *Check* is who validates; *Default*
shows what a new record starts with. Labels are the user-facing words; model names are in the schema.

### New project dialog

| Field | Control | Notes |
| --- | --- | --- |
| Project name | Text, required | Becomes the folder name (shown) |
| Client | Text | Optional |
| Device library | Select of installed versions | Default is the active one |
| Add a first substation now | Checkbox, on | Shows its name field |

### New substation dialog (plan N8, M126)

Step 1 of 2 (five fields; the three cabinet fields only when it starts blank):

| Field | Control | Notes |
| --- | --- | --- |
| Name | Text, required, first | Becomes the folder name; "Enter a name, for example GIS Substation 04." |
| Start from | Select | A blank substation, a template, or a copy of one of the project's substations; a copy or a template skips step 2 |
| Cabinet number | Text, mono | `{n}` is the panel number |
| Cabinet name | Text, mono | |
| Tag prefix | Text, mono | |

Step 2 of 2, blank substations only (five fields, each prefilled and marked Assumed until confirmed or changed):

| Field | Control | Notes |
| --- | --- | --- |
| DC supply voltage, V | Number, mono | Previous substation, else the engine's standard; first field, the caret |
| AC supply voltage, V | Number, mono | As above |
| Time synchronisation | Select, "Not stated" first | A value with no standard stays Not stated, unmarked |
| Purdue scope | Select, "Not stated" first | As above |
| Vendor list | Select of the project's lists, "None" first | Previous substation |

### Project › Overview

| Field | Control | Notes |
| --- | --- | --- |
| Project name | Text, required | Bold line at the top of every sheet header |
| Client | Text | Empty reads "Not set" when the field is read-only |
| Logo | File chooser (PNG) with a preview and **Remove** | The file is copied into the project; a missing logo shows the warning |
| Device library | Read-only facts, **Record 1.4.0 in this project** | Library version stamp; never edited by hand |
| Catalogue brands | One select each for MCBs, aux contacts and terminal blocks, listing the library's brands with the default marked | Starts as the library default; changes the ordering codes on the next build, not ratings or sizes. A substation can override it (Substation › Settings). See "Library editing" |
| Shared defaults | Number fields with units: power margin, spare ports, rack space kept free, spare DC branches per feed, spare AC branches | A substation starts from these |
| Delete project | Danger button | See "Deleting" |

### Project › Documents (the register)

| Field | Control | Notes |
| --- | --- | --- |
| Document no. | Text, mono | One per row |
| Rev | Text, mono | e.g. 02 |
| Issue date | Text, mono, ISO date | An assumed date shows **Assumed date** with a **Confirm** button |
| Prepared, Checked, Approved | Text | Optional names; printed on the Revision History sheet only (ADR 0036, Q67) |
| Name | Shown in the row; edited in the dialog | |
| Used by | Read-only | Sheet or panel that picks the document |
| Used by, as built (M150) | Read-only | The panels and sheets that pick the document, **named by their names** ("PSA Cabinet - 001", not `panel psa1`), the substation by its name; the substation's own name is left off inside its own band, where it would repeat the band's heading, and stays in the Remove button's reason ("Used by GIS Substation: PSA Cabinet - 001. Pick another document there first."). The workbook, the sheets and a generated panel keep the words the engine gives them. **"Not used"** (muted) when nothing picks it, **"Not known"** (muted) while the project has errors, because the users cannot be read from files that do not load (M150 #513; the Remove button is then disabled with "Fix the project's problems first: what uses it is not known.") |
| Add / remove | **Add** per substation band; trash per row | Remove is disabled while *Used by* is set. **The band reads** (M185, #567) **Name · N documents · [+ Add]**, and while that substation's revision is issued ** · Rev 02 issued · [Start the next revision…]** (M180, #559): each button follows the words it acts on, *Add* is first by keyboard and stays where it is when the note and its button go. **The older prototype has *Add* at the right end of the band**: at 1280 px the register is wider than the page, so *Add* sat out of view until the table was scrolled (recorded in `screens.md` "Departures in the built app") |

### Project › Vendor lists (ADR 0031, plan M53b)

A table of the project's lists (name and key, makes, brand sets, parts allowed and banned, the
substations whose design basis names it). **New vendor list…** and **Edit…** open one dialog:

| Field | Control | Notes |
| --- | --- | --- |
| Name, key | Text; key mono | The key is what a design basis's *Vendor list* names; taken once |
| Allowed makes | Text, comma separated | Empty allows any make; the help lists the library's makes |
| Parts allowed, parts banned | Text, mono, comma separated | Allowed wins over the makes; banned wins over everything |
| Brand sets | Per catalogue: *Any brand set*, or checkboxes of the library's sets | |
| Remove | Trash per row | A list a substation names asks first, naming the substations, and clears it from their design basis; every removal offers Undo, which puts the list and its substations back (G6, M111) |

### Substation › Settings

| Tab | Fields |
| --- | --- |
| Design basis | DC and AC supply voltage ("Design constants use it unless this substation sets its own"), LAN redundancy (read-only: duplicated LAN, A and B), time synchronisation and Purdue scope (selects, "Not stated" first), vendor list (a select of the project's lists, "None" first; plan M53a), **Device tags**: side letters and the first number of L2, L1 and L3, and notes; an emptied field is removed (ADR 0031, plan M52b) |
| Design basis, spares and cords (plan M123) | **Spare parts** (the Spares page's *Edit the policy* opens the tab here, `#/settings/basis/spares`): *Minimum spares per part* (whole number; empty uses the model's 1), then a table with one row per kind of library part: a checkbox *Spares for SFPs*, *Spares for switches* and so on, and the percentage of the installed quantity (number with a **%** affix, off while its kind is unticked; empty is 0, so a ticked kind gets the minimum). The ticks are one list, `design_basis.spares_policy.categories`; each percentage is `spares_policy.percent.<kind>`. **Cord lengths** for *Suggest cables*: *Patch cord length inside a cabinet* (empty uses 2 m), *Patch cord length between cabinets* (5 m) and *Cord length to the L3 network and external links* (empty: those cords get no length and stay free text), under `design_basis.cables`. An empty field shows the model's default, which the page gives (`design_basis.defaults`), so the screen repeats no number. A percentage below 0 or a length of 0 m or less is marked at the field in words ("Enter a percentage of 0 or more, for example 10.", "Enter a length in metres above 0, for example 2.") before anything is written |
| Design basis, spares per catalogue family (plan M175, ADR 0047) | Three rows after the kinds of library part in the **Spare parts** table: *Spares for MCBs* (`mcb`, the AC and the DC sets), *Spares for auxiliary contacts* (`aux_contact`) and *Spares for terminal blocks* (`terminal_blocks`), each with its percentage (*Percent of the installed MCBs* and so on; **%** affix, off while unticked; empty is 0, so a ticked family gets the minimum). The ticks are one list, `design_basis.spares_policy.families`; each percentage is `spares_policy.family_percent.<family>`. Under the table: "Each MCB rating, and each terminal block type, is its own line." The table foot counts kinds and families together. Same save bar, **Changed** marker and refusal in words as the kinds' rows; Checks labels the list *Spare parts* and a percentage *Spare percentage*, and *Go to the field* lands on the family's percentage |
| Design basis, Assumed (plan N8, M126) | An **Assumed** badge and a **Confirm** button on each of DC and AC supply voltage, time synchronisation, Purdue scope and vendor list while the value is unconfirmed; a warning banner with **Confirm all** at the top of the tab. Confirming or changing is a form edit saved with Save changes; the mark, the banner, the setup-card step and the Checks row go when none is left |
| General | Substation name (editable; it is also the second line of each BOM title, so there is no separate title-line field), substation id (read-only: "Names the substation in the register and in tags"), **Catalogue brands** (one select each for MCBs, aux contacts and terminal blocks; the first option is "Same as the project (ABB S200)"), the read-only **From the project** block with a link to the overview |
| Documents | One select per calculation sheet (Power, Heat dissipation, Heat calculations) from the register, with its number, revision and date shown |
| Output | Main document (select), file name pattern with the resulting name shown, the sheet names (Loose Material, Power, Heat dissipation, Heat calculations, Summary BOM). Whether the Summary BOM is written (`output.include`, ADR 0035) is a switch on the Build page, saved at once |
| Design constants | The ten constants as number fields with unit and default; changed ones are marked **Changed from 125** with **Reset**; **Reset all to defaults** in the table foot. A voltage the design basis sets reads **From the design basis**, and Reset goes back to it |
| Loose material | Moved to its own page, **Loose material** in the sidebar (see "Loose material (v0.2)") |
| YAML | Advanced view of the file |

### Substation › Parts (M22)

Part picking design §3 and §4 (ADR 0024 when M20 lands). All fields write `substation.yaml`.

| Field | Control | Writes | Validation sentence |
| --- | --- | --- | --- |
| Field IEDs | Number, required | `network.ied_count` | "Enter the number of field IEDs, for example 40." |
| Sized from (M60) | Quick count or IED schedule (segmented); Quick count is disabled while the schedule has rows | — | — |
| IED schedule (M60) | A table, one row per bay and IED type: bay, IED, qty, ports per side (text, `2x100M MM + 1x1G RJ45`), attached to (Both, A only, B only), lands on (L1, L2), notes; **Add a row** (the first replaces the count), remove with Undo, **Import CSV…** (`bay,name,qty,ports,attachment,lands_on[,notes]`, a dry-run review, replaces the rows) | `network.ied_schedule[i].*` | "'fast' is not a port: write count x speed media, e.g. 2x100M MM" · the CSV: "Enter a whole number, 1 or more." and the like, per row and column |
| External links (M61) | A table: name, links per side, speed, media, lands on (L2 or EXT), through the firewall, sides (Both or A only), cable length (m, optional); **Add a link**, remove with Undo | `network.external_links[i].*` | "Enter a whole number, for example 2." for links; Checks fails a firewall link without a firewall row and an EXT link without an external switch row |
| Topology | Star or Ring (segmented) | `network.topology` | — |
| Network fine tuning | Number fields in a disclosure: switches per ring (Ring), L1 uplinks per switch, A–B interlink, L3 uplinks per L2, ports kept free (%), DC branches per feed, AC branches, rack U kept free, most panels (M62; empty: as many as needed) | `network.*`, `spares.*`, `layout.max_panels` | As today's Network fields; changed ones are marked |
| Part | Part picker (the part field) offering the row's own parts, and the others with their reasons | `equipment[i].part_id` | "Pick a part from the library." (empty on save) · "Not in psa-devices 1.1.0. Pick another part." |
| Part number | Text, mono, optional | `equipment[i].ordering_code` | None; empty means the library model is printed, and Checks warns |
| Qty | Number ≥ 1; "Sized" on L1 and L2 | `equipment[i].qty` | "Enter a whole number, 1 or more." |
| A and B | Checkbox | `equipment[i].redundant` | — |
| Cable manager | Switch, network rows only; starts at the part category's default | `equipment[i].cable_manager`, written only when it differs from the default | — |
| Detail values | Height (U), power (W), supply (AC or DC), voltage (V), supplies (0, 1, 2), inrush (A), load type | `equipment[i].overrides.<field>` | The library check's sentence for that field, for example "A part on AC has no second supply: set supplies to 0 or 1." |
| BOM text (M59) | A disclosure per row: purpose, tag, type code, first number, HWIO points; the placeholders are the generated tags and the library's values; a tag another unit has shows the duplicate-tag sentence on the row | `equipment[i].purpose`, `.tag`, `.tag_type`, `.first_nn`, `.hwio_points` | "Enter a whole number, for example 2." for the numbers |
| SFP per media and speed | Select, first option automatic | `equipment[i].sfp[]` | "Pick an SFP for 1G multi-mode, or leave it automatic." |
| SFP spare and extra (M49) | Derived values under each SFP select: Links (read-only), Spare (automatic: the project's spares on L1 rows, else 0), Extra, the total of each BOM row and its rule | `equipment[i].sfp[].spare`, `.extra`; empty spare and extra 0 remove the key | "Enter a whole number, for example 2." |
| SFP part and total on any row with fibre (M88, ADR 0041) | The same SFP select and derived values on every row whose port plan has fibre (a firewall, an EXT switch, any other row); none on a row without, such as a monitor or a KVM | `equipment[i].sfp[].part_id`, `.extra`; the total's spare goes in the row's own `equipment[i].port_plan` (per unit, on the first allocation of that speed and media), or in `equipment[i].sfp[].spare` when the row has no such allocation (an EXT switch's external links) | "Enter at least 2: PSA1-EXT-FW-A01 has 2 1G MM links, and each link needs an SFP." · "Enter 6 or 8: … has 2 units, and each takes the same spare SFPs." · Checks warns "SFP choice for 1G SM is not used" |
| Time accessories | The library part's own accessories, read-only; added ones: quantity, remove; *Add accessory* | `loose_material.items` rows, linked to the time server row by part (M23 decision 2); no `time_accessory` role is written | "Enter a whole number, 1 or more." |
| Row order | Move up / Move down in the row menu | the order of `equipment` | — |
| Where a field is shown (plan N10, M125) | At rest a row shows the part, the part number, the quantity and the row menu, plus a one-line summary; every other row field of this table (the detail values, A and B, Cable manager, Alarm on branch MCB trip, Rack priority and Panel, the L2 link, the SFP rows, BOM text, accessories) is in the focused row's details, in the groups of `components.md` "Part row". Their paths, controls and validation do not change | — | — |
| MCB make and series | Two selects (AC, DC) | `catalogue_choice.mcb`, `catalogue_choice.mcb_dc` | As in Settings |
| Terminal blocks | Select | `catalogue_choice.terminal_blocks` | As in Settings |

**Overrides.** A detail value is an override only when it differs from the library part's value; typing
the library value back removes the override on save, and *Reset* or *Reset all* do the same at once. An
override on a sized switch row with no part is not offered (the M20 loader refuses it with "pick the
switch to override its data"). Overrides never change the library.

**Show panel layout** (was *Generate preview*) needs saved parts: with unsaved changes it is disabled with the reason.

### Panel (hand-written; generated panels keep their read-only tabs)

| Tab | Fields |
| --- | --- |
| Enclosure | Make, model, ordering code, height, depth, width, base frame height, cable entry, rack height |
| Devices | Reorder, part (picker), quantity, purpose, HWIO override, remove, **Add device…** (M181, #560: a button that opens the dialog "Add a device to <cabinet>" with the part picker open, over the substation's parts as ordered and every library part; *Add* with nothing picked says "Pick a part from the library."; it writes the part at the end of the list, "Added SEL SEL-2488"). **A hand-written panel's *Add device* added a device in one click before; a part now has to be picked first** |
| Port plans | Per switch: use, ports, speed, media, spare; **Add allocation**; the engine's result under it |
| Options | Spare branches, ventilation, change-over diodes, main MCB override, socket, inter-panel terminals, smoke detector, grounding busbars, terminal overrides |
| Document | Register document (select), revised cells list with **Add** |

A **generated panel** shows the same tabs read-only under a banner that says what writes them and links to the
page that does (Parts, Panels board). Those fields are not disabled inputs that look editable: they are
shown as plain values. (As built, a generated panel's Enclosure, Options, Port plans and Document are editable, as the first bullets of "Panel editor (v0.2)" say; a **mirror's Options and Terminals are editable too** since M189.)

### Part picker and Where used (plan N19; built, M168)

Nothing here is a field the app saves: the picker chooses a value another field then holds, and Where used only reads.
Listed so the inventory says so. **Built:** the part field on every screen that picks a part (the Parts page in M168; the rest by M188, #558 to #572), listed in `components.md` "Part picker › Where it is used". Where used is built in the Library's detail pane (M168) and read by the device editor's banner (M184).

| Control | Where | Writes | Validation sentence |
| --- | --- | --- | --- |
| Part field | every place a part is picked (`screens.md` "Part picking everywhere"); the value is held by that place's own field (`equipment[i].part_id`, a panel device, a loose item, a spare, a library child part) | nothing itself | "Pick a part from the library." when a required one is empty on save; "Not in psa-devices 1.1.0. Pick another part." when the library lacks it |
| Search, filter chips, *Show parts not offered* | the picker's popover | nothing; they are forgotten when the popover closes | none |
| Where used (*Show where*, *Open*, a use) | Library › detail pane › Overview | nothing; *Open* and a use switch the open project and substation, after the "Save your changes?" dialog if needed | none |

### Library › Device editor, the seven fields of plan N12 (M140; built in M167, #546)

**Built as designed (Ali, 2026-11-29; M140-8 (a), M140-9 (a); `screens-libedit.js` `TABS`, the words in `library_edit.py` `in_words`).** The departures, each from the built answer:

- **The two cable fields show together.** Cable media and Cable length show for a part of the Cable category or one holding **either** value (the design said each shows when it applies or holds its own value).
- **The input range pair is checked on the form**, on the values as typed: "The lowest input voltage must not be above the highest." sits under the end just left, as the temperature pair's does (the model only checks the pair as saved).
- **Two wordings the design did not give.** A brace that was never opened: "Open each brace. Write {nn}, not nn}."; and a fallback when the pattern is malformed in another way: "Write each word in braces, for example {nn}." Several unknown words read "{a} and {b} are not among them." where one reads "{unit} is not one of them."

What shows for which part, as built: a DC or an AC part shows the range and the inrush duration; a cable shows media and length; an SFP shows the tag pattern and the note only; a figure that came in by CSV is shown whatever the category. The source rule is as designed:
changing the highest input voltage without its source stops the save with "Highest input voltage changed: give where the new value comes from under Sources." The description's help no longer names `{side}` (it names `{lan}`, `{level}` and `{purpose}`).
The note's second line, "Last changed 2026-11-29 by PCD.", is read-only under the field. **The design text follows.** Workflow finding 16 and audit 4.5: the device editor cannot set `input_v_min`, `input_v_max`, `inrush_ms`, `tag_pattern`, `media`, `length_m` or `note`, although the engine reads them: the supply check
(`checks.py` `supply_checks`, G14, and `design_basis_checks`), the battery float check, the branch MCB sizing (`dc_dist.branch_sizing`), the generated tags (`engine/tags.py`) and the cable suggestions (`engine/cables.py`). A cord or a
supply range added in the app therefore cannot be used until a spreadsheet round trip. Prototype: **Prototype states ▸ Device editor fields (N12, proposed)**; a label there ends "· proposed", which is the prototype's mark (it is not changed) and not the app's.

Every label is the engineer's word, the unit is an affix on the control, the help says what the engine does with the value and what an empty field means, and a placeholder is an example that starts "e.g." (plan N17's rule,
`components.md` "Text input"). The validation sentences are the app's, not the model's: "Input should be greater than 0" is never shown. Each saves as one pending edit per changed field, like the others in "Library editing".

| Field (model) | Tab and place | Label | Unit, control | Placeholder | Help | Validation message | Shown for |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `input_v_min` | **Electrical**, in the row after Supply type, Voltage and Power supplies, left of Rated power | Lowest input voltage | V; number, decimals allowed | e.g. 88 | The lowest supply voltage it works from, as the datasheet gives it. Give one end alone if the datasheet states only that. | not a number or 0 or less: "Enter a number above 0, for example 88." | a part with a supply type, or one that holds a value |
| `input_v_max` | **Electrical**, beside it | Highest input voltage | V; number, decimals allowed | e.g. 300 | The highest supply voltage it works to. Checked against the station voltage and, for a DC part, the battery float voltage. Its source is asked under Sources. | the same sentence with "300"; **the pair:** "The lowest input voltage must not be above the highest." under the end just left, as the temperature pair does | as above |
| `inrush_ms` | **Electrical**, right of Inrush current | Inrush duration | ms; number, decimals allowed | e.g. 3.6 | How long the inrush lasts. One shorter than the design constant "Shortest inrush that sizes an MCB" does not size the branch MCB. Empty: the inrush counts. | "Enter a number above 0, for example 3.6." | as above |
| `tag_pattern` | **Identity**, full width under Tag type and Purdue level | Tag pattern | none; mono text | e.g. {prefix}-MONITOR | Replaces the generated tag. Words in braces are filled in by the engine: {prefix} the panel's tag prefix, {nn} the unit number (01, 02…), {level}, {type}, {lan} and {lan_index}. Leave empty to build the tag from the tag type. | an unknown word: "Use only {prefix}, {level}, {type}, {lan}, {lan_index} and {nn}. {unit} is not one of them." A brace not closed: "Close each brace. Write {nn}, not {nn." | every part |
| `media` | **Ports and mounting**, in the row under Height and Fibre cores | Cable media | a select: Not set, "MM (multi-mode fibre)", "SM (single-mode fibre)", "RJ45 (copper)" | (the select's first option, "Not set") | The type of cord. It is suggested for a link only when its media and length both match the link's. | none for the choice; with a length and no media (or the reverse), a muted line, not an error: "A cord is suggested only when both are given." | the Cable category, or a part that holds a value |
| `length_m` | **Ports and mounting**, beside it | Cable length | m; number, decimals allowed | e.g. 2 | In metres. It must equal one of the standard cord lengths in Settings › Design basis to be suggested. | not a number or 0 or less: "Enter a length in metres above 0, for example 2." | as above |
| `note` | **Identity**, last, full width under State and Successor | Note on the last change | none; a two-row text area, prose (not mono) | e.g. Waiting for the datasheet of the 125 V version | Shown in Review beside the date and who. The next set you apply that changes this part replaces it with that set's note, unless you edit this field in that set. | none | every part |

**Where each sits, and why.**

- **The input range** goes with the supply: Electrical has Supply type, Voltage and Power supplies in its first row, and the range belongs under them, before the power figures. The rows become: Supply type, Voltage, Power supplies · Lowest input
  voltage, Highest input voltage, Rated power · Inrush current, Inrush duration, Load type · the rest as built. Three columns stay three.
- **`input_v_max` is a sourced figure (ADR 0037).** It is already a row of the Sources table (power, inrush, highest input voltage, height, ports). Once the field can be typed, the editor marks its source row when the value changes and
  the apply is refused without a source, exactly as for power and inrush ("Changing a sized figure marks its source row until the source changes too"). `input_v_min`, `inrush_ms`, `tag_pattern`, `media`, `length_m` and `note` are not sourced.
- **Which parts show a field.** A field shows when it applies to the part's category or supply, **or when the part already holds a value**, so a figure that came in by CSV is never hidden. The range and the duration apply to a part with a supply
  type (a cable, a patch panel or software has none); the cable fields to the Cable category (`engine/cables.py` reads only that category); the tag pattern and the note to every part. Question M140-9 has the other two ways.
- **Review and the pending set.** `labelOf` and `withUnit` gain the seven labels and units, so a pending line reads "Highest input voltage: 300 to 280 V" and "Cable length: empty to 2 m". The CSV export and import carry the fields already.
- **`note`.** The model stamps `changed_by`, `changed_on` and `note` on each part an applied set touches (`library_store/local.py` `_stamped`); a note the set gave that part itself is kept over the set's. So the field is the note on the last
  change, and the editor says so in its label and help (question M140-8). The line "Last changed 2026-11-03 by ali." (from `changed_on` and `changed_by`) sits under it, read-only, when they are set. **A note alone is a change (M174, Q183 (1) (a), ADR 0037 amended):** a pending set whose only edit is a note is applied and makes the next local version, stamps who and when on the part, and the part keeps the note the set gave it; a note emptied in the editor stays empty. A set that changes nothing, and the same set applied twice, are still refused ("nothing differs from 1.31.0+local.1"). Recorded, not changed: the CSV preview lists an edit of only who or when, which the save then refuses.
- **The Identity tab's help line for the description named `{side}` and `{level}`**; the model allows `{lan}`, `{level}` and `{purpose}` (`DESCRIPTION_PLACEHOLDERS`) and
  rejects the rest. The help reads "Placeholders in braces are filled in by the engine: {lan}, {level} and {purpose}." (fixed in the prototype and, with M167, in the app).

**What `library-parts` built** (`screens-libedit.js` `TABS`): the seven rows above, in the places above, with `shownWhen` (category or supply, or a value present); a decimal-number kind that refuses 0 with the sentences above, mapped from the model's
`greater_than` error so the model's wording is never shown; a `tag_pattern` check that names the unknown word (the model's message lists the allowed ones; the app says it in its own words and names the word the engineer typed); a prose text area kind for `note`; the
labels and units in `labelOf`/`withUnit`; `choices.media` from `library_device`; the `input_v_max` source row. **Tests:** each field round-trips through a pending edit and Review; a part with a value shows the field whatever its category; the sentences appear for 0,
for `300`-over-`88`, for `{unit}` and for an open brace; setting `input_v_max` without a source is refused on apply with the part and the field named; with `media` and `length_m` set a cord is suggested (`engine/cables.py`); with `inrush_ms` 3.6 the branch MCB ignores
the inrush.

## Library editing (v0.2)

The library is edited by the person who owns it, so every value in it is editable and every edit is reversible
before it is applied. Library edits use the **pending set**: they do not touch the installed version. Projects
keep using the version they record until the person applies the set and a project records the result.

### The pending set

- **What goes in:** every saved device edit, every catalogue cell, brand or housekeeping change, every row
  accepted from a CSV file, and every device deletion. Each entry is one line: area, what, from, to.
- **Pending bar:** while the set is not empty, a bar at the foot of the Library page says "3 pending changes ·
  not applied yet. Projects keep using 1.4.0 until you apply them." with *Discard all* and *Review and
  apply…*. It looks like the save bar but is a different thing: it stays across pages and sessions of the
  Library and is never a leave-page warning.
- **Review and apply** (`#/library/review`): the same diff list as importing an update (added, changed,
  removed), the version it will create (`1.4.0+local.1`), a note, and *Apply and activate*. Applying writes a
  new **local version**, makes it active and keeps the previous version installed, so going back is *Make
  active* on Installed versions. A local version is marked "local" and builds from `+local.N` of the version it
  started from.
- **Discard all** asks first and offers Undo after.
- **Why not edit in place:** a project records its library version so a colleague can reproduce its workbook.
  An in-place edit would silently change old projects.

### Catalogues tab

The Library has two tabs, *Devices* and *Catalogues*. Catalogues has a segmented switch for the five
catalogues: **MCBs, Aux contacts, Terminal blocks, Busbars, Housekeeping**.

- **Brand per catalogue:** MCBs, aux contacts and terminal blocks each have one tab per brand (Schneider
  Acti9, ABB S200, Siemens 5SL6 for MCBs). One brand carries the *Default* badge. *Make X the default brand*
  changes it. *Add brand…* creates one, optionally as a copy of the current brand's rows so only the codes
  need typing. The project chooses its brands on Project › Overview ("Catalogue brands"); a new project starts
  with the library default. A substation may choose its own on Substation › Settings › General, where the
  first option is "Same as the project (ABB S200)"; the substation's choice wins.
- **Rows are cells:** each row is editable in place (rating and ordering code for MCBs; model and code for aux
  contacts; type and code for terminal blocks; description and tag for busbars). *Add rating* / *Add row* and a
  per-row remove. Edits are pending entries, never writes. A removed row is listed under *Removed* on review.
- **Housekeeping** is a table of roles (lamp, door switch, fan, vent filter, thermostat, IPR kit, change-over
  diodes, socket), each pointing to a library part, with *Change…* to pick another part.
- **Validation** is the engine's per field (an MCB rating is a whole number, a code is unique inside a
  brand). The inline message and the *Review* page show it; a pending entry with a problem cannot be applied.

### Device editor

A device opens in its own page, `#/library/device/<part id>`, from *Edit device* on the detail pane, and
*Add device…* opens the same page for a new one. It is a **form**: save bar ("Save device", Ctrl+S), validation
as you type, leave dialog. Saving adds one pending entry per changed field; it does not apply anything.

Tabs and fields, mapped to the model's `DeviceType`:

| Tab | Fields |
| --- | --- |
| Identity | Part ID (fixed once saved: projects refer to it), Category, Make, Model, Function tags (one per line), Ordering code, Description in the BOM (with `{placeholders}`), Tag type, Purdue level |
| Electrical | Supply type, Voltage, Power supplies, Rated power (W), Inrush current (A), Load type, Minimum branch MCB (A; read-only, deprecated by ADR 0019), HWIO points, Digital inputs, Alarm on the branch MCB, Leave out of the power total |
| Ports and mounting | Height (U), Fibre cores, port groups (count, speed, media, kind, used for) with add and remove |
| Parts it brings | Child parts (part, qty), Terminals (strip, block, count, per), Loose items (part, qty, tag) |
| Datasheet | Supply range, Operating temperature, Typical and Maximum power, Ports, Dimensions, Weight, Certifications, Datasheet link, Data quality, Sources. A datasheet height is labelled **Height in the datasheet** with the help "The layout uses Ports and mounting › Height.", so the two heights never read as one field |
| Alternatives | Alternative group key and the comparison list below, *Add alternative…* |

**Plan N12 (M140, built in M167)** added seven fields to these tabs: Lowest and Highest input voltage and Inrush duration on Electrical, Tag pattern and Note on the last change on Identity, Cable media and Cable length on Ports and mounting.
Their labels, units, help, placeholders, validation and the parts that show them are in "Field inventory › Library › Device editor, the seven fields of plan N12".

Lifecycle and sources (ADR 0037): `state`, `successor`, a `source` per sized field (`unit_power_w`,
`inrush_a`, `height_u`, `input_v_max`, `ports`) and `changed_by`, `changed_on`, `note` are library fields
(M67a). Applying a pending set, or importing a CSV, that changes a sized field without that field's source is
refused with a line naming the part and the field; *assumed* is a source. Each applied set writes `changed_by`,
`changed_on` and the set's note on the parts it touched (M67b); a note the set gives a part itself, as
Library › Review's *Send back…* does, is kept over the set's note (M68). The editor shows them (M67c): State and
Successor on Identity (the successor field only for an obsolete part; **since M184, #569, it is the part picker with "None" first**, so a successor that is not in the library can no longer be typed, and "A part cannot be its own successor." is still refused; it was checked against the library as you type),
and a Sources table on Electrical (power, inrush, maximum input voltage) and Ports and mounting (height, ports)
with a kind, a reference and a date per figure. Changing a sized figure marks its source row until the source
changes too, so the refusal never comes as a surprise on apply.

Operating temperature (ADR 0042, M98): Electrical also has **Lowest operating temperature** and **Highest
operating temperature** (°C), the two ends of the library field `operating_temp_c`. Both ends or neither:
one end alone reads "Give both ends of the range, or leave both empty."; the model's "the lowest operating
temperature must be below the highest" shows under the end just left. They are saved as one edit, and Review
shows them as "Operating temperature: -40 to 85 °C". The Datasheet tab's operating temperature is the device
record's, kept apart as with the two heights.

- **In use** (plan N19; **built in M184, #569; it counted the open substation only until then**): the banner and the delete warning read the same scan as the Library's *Where used* (`screens.md` "Library"), so they count every
  project Home lists, not only the open substation. A part that three other projects used read as unused there and could be deleted or made obsolete without a word.
  **The banner** reads "This device is in use. Used in **2 substations** of 2 projects. [In the library it comes with X.] [1 substation could not be read, so it is not counted.] Projects keep the library version they record until you apply a version…", with a **Show where** button that opens the part in the Library with *Where used* expanded.
  **It no longer lists the open substation's rows** ("GIS Substation uses it in 2 rows: the equipment row rtac (Parts) and a row on panel psa3 (Panels)"); it gives the count and the button, and *Show where* and the delete warning name the places (a departure; recorded as a question in #569).
  **The delete warning** reads "It is still used. Used in 2 substations of 2 projects.", then a line per substation ("**Training copy** · GIS Substation: Parts: RTAC; PSA Cabinet - 003, hand-written: 1 device"); "No project on this PC uses this part." for a part used nowhere (and no banner); "Reading where it is used…" while the scan runs.
  A substation that cannot be read is said, not dropped. The scan runs once per visit to the Library, never on a keystroke or a redraw. *Use this instead* still reads the open substation's rows. The scan reads project files and
  never writes one: replacing a part in another project is done on that project's Parts page.
- **Part ID is a record, not a value:** it cannot change once saved. To rename, copy and retire.
- **Add device** (dialog): start from a blank device or a copy of an existing one (**the part picker since M178, #563, with "A blank device" first**; a copy keeps electrical
  data, ports and parts), then Part ID (unique, checked), Category, Make, Model. *Create and edit* opens the
  editor on the new device, which exists only in the pending set until saved and applied.
  **A new part starts as a draft** (plan N13, decision D11 (a), M149 #511): a blank device, a copy and an
  alternative (*Add alternative…* on the comparison list) are all written with State **Draft**, so a part
  nobody has checked cannot reach a project as if it were released, and it waits in **Library › Review**
  until someone marks it Reviewed and then Released. **A copy leaves behind** what is true of the source and not
  of the copy: its alternative group and tier (a copy is a new part, not a member of the source's group), its
  **successor** (an obsolete part's successor is not the copy's) and its **last change** (who, when and the
  note: the copy has not been changed by anyone yet). It keeps the source's electrical data, ports, parts and
  sources. The shipped library is not touched by this: only parts added in the app or from a CSV start as drafts.

### Alternatives: one comparison list per device

Alternatives are library parts, linked by one group key (`alt_group`), not a separate structure. The list shows
the device itself first and then each alternative:

| Column | Notes |
| --- | --- |
| Tier | Low, Mid, High |
| Part | Part ID and model |
| Make | |
| Power (W), Inrush (A) | each with a **delta chip** against this device, warning-tinted when higher and success-tinted when lower; the chip is plain text with a sign, never colour alone |
| Ports, Height | the first port group and the height, with a delta for height |
| Data | the data-quality badge |
| *Use…* | "use this instead" |

The library page's detail pane shows a compact version (part, power, inrush, *Use…*); *Compare in full* opens
the device editor on this tab.

**Use this instead** opens a dialog listing the equipment rows of the open substation that use the device
(each checked), says that only the part changes and the layout, MCB sizes and BOM are worked out again, and
that pins stay put. Confirming goes to Network with the change held as an unsaved edit on those rows, so the
person reviews it and saves it like any other Network edit. With no substation open, or no row using the
device, the dialog says so and the action is disabled. The Change-part picker on Network lists the current
part's alternatives first under "Alternatives to X".

### Export and import

- **Export…** (dialog): *Spreadsheet (CSV)* or *Backup package (.bomlib)*. CSV: choose tables (devices,
  alternatives, catalogues) and a folder; one file per table, written as UTF-8 with a byte-order mark so Excel
  shows accents and symbols. A note says to keep `part_id` and `alt_group` as they are: they link rows.
  `devices.csv` has `state`, `successor` and a `source_<field>` column per sized field, written
  `kind|ref|date` (`datasheet|RST2228 p. 12|2026-10-31`); a blank cell is no source (ADR 0037).
  **A blank `state` cell keeps the part's state; on a row for a part the library does not have it means
  draft** (plan N13, M149): so a spreadsheet that drops the column, or an engineer who clears a cell,
  never releases or demotes a part by accident, and a new row never arrives released. A stated state
  (`released`, `reviewed`, `obsolete`, `draft`) is taken as written.
  Backup writes a complete package of the active version that can be kept or handed on as an update.
- **Import…** is a menu: *Update package (.bomlib)…* (the existing flow) and *Spreadsheet (CSV)…*.
- **CSV import** (`#/library/csv`) has a review step before anything is added: (1) choose or drop a file;
  (2) review: file facts (name, size, rows per table), **Checks** (required columns, unique part IDs, every
  alt group has two members), **Rows with a problem** (table, row, column, plain message with an example of a
  good value), and **What changes** (added, changed, removed with from → to); (3) *Add N valid rows to pending
  changes* adds them to the pending set (rows with problems are skipped and listed, and the sentence says how
  to include them); (4) done: banner with *Review and apply…*. A CSV import never writes the library directly.

### Engine needs for the library

- **Models:** per-field validation for every device and catalogue field (path and value in, message or nothing out).
- **Library store (ADR 0018):** write a local library version from a diff and the version it starts from, keeping the previous one.
- **Library store (ADR 0018):** CSV export (UTF-8 with BOM) and a CSV **dry run** that returns checks, row problems with table, row,
  column and message, and the added, changed and removed lists, without writing.
- **Models:** alternatives as parts with a group key, returning the comparison fields (tier, make, power, inrush, ports,
  height, data quality) for a device.
- **Models:** catalogue brand choice per project and per substation (M13, #97): the substation's choice wins, otherwise the project's, otherwise the library default.
- **Models:** list the equipment rows of a substation that use a part, for *Use this instead* and the delete warning.

## Loose material (v0.2)

Loose material is the substation's own list of items that are not mounted in any cabinet. Since ADR 0020 (Ali's
answer to Q36) it is printed on its **own sheet**, so it has its own page, its own tab in Preview and its own
sheet name; it is no longer a Settings tab and no longer sits under the WS console.

- **Page:** *Loose material* in the sidebar under Panels, with the item count. It is a **form** (save bar,
  Ctrl+S, leave dialog); adding and removing rows are edits held until saved. Discard brings the rows back. It redraws through `App.renderSoon` since M186 (#566; "Redrawing after a change").
- **Header actions:** *Add from library…* (primary) and *Add free text…*.
- **Table:** No., Part or description, Designation, Qty, Fed from, remove.
  - *Part or description:* a library part shows its part id with make and model and, when the part brings
    something with it, "comes with LPA37-696". A free-text item shows an editable description and a *Free text*
    badge; it never has "comes with" (ADR 0022).
  - *Designation:* the text printed in the Tag column. Library items start with make and model.
  - *Qty:* a whole number of at least 1, or `1 Lot`. Message: "Enter a whole number, or 1 Lot."
  - *Fed from:* Not fed, or a generated cabinet. An item that needs power names the cabinet that feeds it, and the
    engine adds the load there. A free-text item shows "—" with a screen-reader line "Not fed: a free-text item
    has no library part"; it is not a control, because the engine refuses `fed_from` without a part (ADR 0022).
- **Add from library (dialog):** the part picker (open with the dialog; M187, #570), Quantity, Designation and Fed from. The picker lists the parts as ordered on Parts first and every library part (`components.md` "Part picker"); it replaced a search box over a radio list of the first 40 matches, each with its part id and a data-quality badge.
  With no part picked, *Add item* says "Pick a part from the library." (it read "Choose a part from the list.") and puts the focus on the field. Parts the library brings with the item are added by the library, not typed.
- **Add free text (dialog):** Description (required), Quantity (required) and Designation; no Fed from. An info
  banner says a free-text item has no ordering code, make or model on the sheet and cannot be fed from a cabinet,
  and that an item that needs power, or needs those columns, must be added to the library first (ADR 0022).
- **Both dialogs** check the item with the engine before it joins the list, and show the engine's message by
  field label (Part, Fed from, Comes with), never by key.
- **Empty state:** "No loose material. With no items the workbook has no Loose Material sheet." with both add
  actions.
- **Below the table:** an *On the workbook* card (sheet name, position "after the cabinet sheets, before Power
  Consumption", "written only while there are items", a link to Preview) and an *Issued under* card: **Document
  of** (select of the panels), which is `loose_material.host_panel`. It names the document whose number, revision
  and date print in the sheet header; it no longer names the sheet the table is printed on.
- **Elsewhere:** Preview gets a *Loose Material (n)* tab between the cabinet sheets and Power Consumption, shown
  only when there are items, with an *Edit the list* link. Settings › Output gets a fourth sheet name, *Loose
  material* (`output.sheet_names.loose_material`). Build lists the sheet under "This workbook contains" only when
  it will be written.
- **Back-end needs:**
  - Done by ADR 0022: an item has `part_id` *or* `description`; the page's Designation is `tag`; a free-text
    item has no `fed_from` or `children`.
  - Read and write `loose_material.items` (`part_id` or `description`, `qty` as a whole number or `1 Lot`, `tag`,
    and for library items `fed_from`) and `loose_material.host_panel`, with per-field validation; `fed_from`
    must name a generated panel.
  - The engine returns, per library item, what comes with it (children) so the page can show "comes with".
  - Preview needs the Loose Material sheet model (`SheetModel`) from the engine, like the other sheets.

## YAML tabs

Kept as an advanced view of the file, last in each tab list, labelled "Advanced". They show exactly what the
form will write, update as the form changes, and may be edited and applied back to the form as before.
Neither the form nor the YAML tab is required for any task. A generated panel's YAML is read-only.

## What the app needs from the engine

The writers are the engine's; the UI calls them and shows what they return.

- Create a project (name, client, library version) and a substation (blank or from another), returning the
  new record and its first problems.
- Update, rename and delete a project or substation (delete saves a backup first and returns its file).
- Read and update every field in the inventory above, with **per-field validation**: a function that takes a
  field path and a value and returns the engine's message or nothing, so the form can mark it as the person
  types.
- Document register: add, update, remove, with the *used by* list so the UI can disable remove.
- Equipment rows and hand-written panel devices: add, update (part, role, redundancy, quantity, L2 ports,
  purpose, HWIO, port plan), remove, reorder.
- Report whether a file changed on disk since it was read (modified time or hash), for the focus check.
