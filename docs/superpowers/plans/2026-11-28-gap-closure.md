# Gap closure: one to-do list from the audit and the UI critique

2026-11-28, by the lead. Base: `main` at `685f891` (v0.6.0 plus the unreleased M96 to M100,
psa-devices 1.22.0).

**Closed on 2026-12-01.** The must-do and "Next" items are merged and released in v0.9.0.
What this list left open (L2 to L10, L12 and the actions only Ali can take) is carried into
the [open-items list](2026-12-01-open-items.md), which is the one to follow now.

This is the one list to follow. It folds four documents together:

| Short name | Document | Items |
| --- | --- | --- |
| **A** + section | [Repo audit](../specs/2026-11-27-repo-audit.md), by the lead | 8 bugs, 4 performance and redundancy findings, 7 library recommendations |
| **W** + finding | [Workflow review](../specs/2026-11-27-workflow-review-after-v0.6.md), by `bom-workflow-reviewer` | 20 findings, 8 questions |
| **M101–M105** | [Library expansion plan](2026-11-27-library-expansion.md) | 5 milestones |
| **UI** + item | UI critique of 2026-11-27, made with the impeccable skill. It is a [Claude Doc](https://claude.ai/artifact/1L2BJcDufh9zQxz3eKbJ5i), not a file in this repo, so section 7 lists its 46 items by title | 10 Major, 24 Medium, 12 Minor |

**Started on 2026-11-28.** Ali had said of the UI work "do not change anything until I say so"
and "I will delegate work later". On 2026-11-28 he said "Start work on NEXT.md points" and "I
want everything to be closed": the lead works through this list in order, from step 0, with
the decisions of section 3 on their recommended answers until he answers otherwise.

**How to use it.** Section 4 is the must-do list, in the order to do it. The PR that closes an
item ticks its box and adds its number. An item gets its milestone number (M106 on) when Ali
picks it. Sections 5 and 6 hold everything else, so no finding is lost; section 7 shows where
each source item went.

## 1. Summary

| | Must do | Next | Later |
| --- | --- | --- | --- |
| Items in this list | 20 (G1 to G20) | 20 (N1 to N20) | 12 (L1 to L12) |
| Wait for a decision in section 3 | 5 | 6 | 4 |

An item is **must do** when, with the shipped app and library, it does one of these:

1. stops the build or locks a screen;
2. lets a wrong BOM pass, or says "Ready" or "Clear" when that is not known;
3. loses the engineer's work, or blocks the keyboard or a common laptop screen;
4. offers a choice the app or the shipped library cannot fulfil.

By that rule the must-do list is the UI critique's ten Major items, the audit's bugs 2.1 to 2.7,
the workflow review's findings 1 to 3, and one item the others need first (G8). Five Medium UI
items ride along because they sit in the same code: UI 12, 15, 16, 29 and 33.
Improvements that make the app better but break nothing today are in "Next" and "Later".

## 2. Conflicts between the UI critique and the audit's actions

No UI item asks for the opposite of an audit fix to a BOM rule: none of the 46 touches the
engine. The conflicts are in the screens both documents change, and in what order.

### They pull in different directions

| # | UI critique says | The audit or review says | Resolution in this list |
| --- | --- | --- | --- |
| C1 | UI 34: a new substation should not start with the example's values; leave them blank where the engine allows. The dialog is already tight (520 px, three-column grids). | W2 and its question 1 (a): the setup step should ask for *more* (DC and AC voltage, time sync, scope, vendor list), prefilled from the previous substation. `NEXT.md` section 3 item 2 recommends keeping the seeds. The engine needs them: `test_a_blank_substation_seeds_generated_panels_so_equipment_can_be_added`. | One decision, D8. Recommended: keep the seeds and prefill the design basis, mark every prefilled value "Assumed" until confirmed, and make the dialog two steps. Until D8 is answered, G13 makes Checks say what was skipped. |
| C2 | UI 18: a Parts row holds 12 to 20 controls; show the details only for the focused row. UI 17: structural actions lock while a value is unsaved. | Four actions add to a Parts row: M88 (an SFP choice on any row with fibre, decided), A2.8 ("a choice on the row" for the cable manager and serial cable), W3 (a supply chip), W19 (a richer picker). | Rule 4 in section 4: no new always-visible control on a Parts row. A2.8 is closed with a catalogue role, not a row control (N14). The supply goes in the picker option and the comparison, with a chip only when it differs (G14). N10 (the focused-row strip) is done before or with M88. |
| C3 | UI 31: sortable columns in Library › Devices. | A3.3: trim the 1.1 MB overview to the ten fields the list shows. W13 and W15 want filters and columns that need *more* fields in the list. | Cache first (N4, no conflict). Then fix the list's field set once, for the columns, filters and sort (N2), and only then trim the payload to it. |
| C4 | UI 39: the library-update banner is always on Home; make it dismissible. | Library work reaches the engineer only through an import (`NEXT.md` section 3). The critique itself found the PC at psa-devices 1.15.0 while v0.6.0 ships 1.18.0 (UI 13). The banner is fixed text and compares no versions (`screens-projects.js:90`). | N6: show the banner only when the shipped package is newer than the installed one, with both versions and an Import button; it can be dismissed per version. A plain "dismiss" would hide the only prompt. |

### They change the same place, so the order matters

| # | Overlap | Resolution in this list |
| --- | --- | --- |
| C5 | UI 11: no internal names on screen (`main_mcb_override_a`, `psa1`, `Loose_material.items[0].fed_from`). A2.1's fix adds a located error that names the key, and A2.2 to A2.5 add check messages. | Rule 1: the file and key stay in the CLI output; a screen shows the field's label, the panel's name and the device as the BOM prints it, with "Go to the field". |
| C6 | UI 12: Checks uses five words for overlapping states. UI 33 adds "Not checked". A2.2 to A2.5 add checks, and W2 adds "skipped". | G8 settles the words first, in `docs/ui`. Every new check uses them, so nothing is reworded twice. |
| C7 | UI 5: a failed load gets a Retry button. In A2.1 four pages fail on a typed value, and Retry cannot fix an input. | G1 first, so the value is refused before it is written. G2's failure block also links to the field that caused the failure. |
| C8 | UI 1: re-run the checks in the background after every save. UI 8: every change redraws the whole page and can lose focus or typed text. | G5 before G9, and the result updates only the rail and the status bar. The cost is not a reason to hold back: `run_checks` answers in 0.02 to 0.03 s (D1). |
| C9 | UI 4 and its decision: "Build as issued…" may become the main button. W8: after an issue that button is disabled until the register is edited by hand (`build.py:81-86`). | D2. If Ali makes the issued build the main button, N15 ("Start the next revision") becomes must-do with G11. |
| C10 | UI 2: Checks and Device preview show different numbers for what is called the same check. A2.2 adds a `dc_main` warning that both would show. | G17 (the relabel) before G15. |

### Against decisions Ali gave on 2026-11-27

Ali answered seven waiting items in another session that day (section 4, step 0). They are not
in `docs/plan.md` or the ADRs yet, and three of them change the library plan. The plan is amended
in this PR.

| # | Decision | Audit action it touches | Resolution |
| --- | --- | --- | --- |
| C11 | M94 (draft #427): desk parts stay out of the generated cabinets. The rule goes by category: `DESK = {MONITOR, PERIPHERAL}`. All 14 shipped monitor and peripheral parts have height 0. | M104 class 6 researches a *rack-mount* monitor under `monitor`; M94 would then keep it out of every generated panel. | A rack-mount monitor or console drawer is recorded under `console`; `monitor` and `peripheral` stay desk parts. |
| C12 | Q99 (a): the make is "Siemens" everywhere, not "Ruggedcom". | M102 and M104 name "Siemens RUGGEDCOM" as a make; A2.4's example message says "a RUGGEDCOM part"; the automatic SFP compares the make text. | New records use the make `Siemens`, with RUGGEDCOM in the model. G16 lands after Q99 is built. |
| C13 | M93 (draft #430): six duplicate SFPs are retired, with an ADR 0037 amendment that allows retired duplicates with a successor in a shipped library. | The library plan's rule "a shipped library is all `released`". | The rule now reads "released, or retired with a successor (ADR 0037 as amended)". |

## 3. Decisions for Ali

Recommendation first; it is the default until answered. When Ali answers, the lead records it
as a `docs/plan.md` section 6 question under the next free Q number.

### For the must-do list

| # | Decision | Recommended | Other options | Unlocks | From |
| --- | --- | --- | --- | --- | --- |
| D1 | After a save, are the checks run again at once? | (a) Yes, after every save. `run_checks` takes 0.018 s on the example, 0.020 s with 40 IEDs and 0.031 s with 400 IEDs in four panels (best of five, shipped library, this PC). | (b) Only stamp the result "Checked 3 min ago, edited since". | G9 | UI decision 1 |
| D2 | Which build is the main button? | (a) "Build a draft" stays the main button and is labelled as a draft. A draft is built many times per issue, and an issue records a revision. This is the lead's recommendation; the critique gives none. | (b) "Build as issued…" is the main button, with N15 so it is not disabled after each issue. | G11 | UI decision 3 |
| D3 | A supply check with no stated design basis | (a) Always check a picked part's voltage and input range against the station voltage (125 V DC by default), as a warning, and show the voltage in the picker and the comparison. | (b) Keep the check tied to a stated design basis and only show the voltage. (c) A mismatch is a failure. | G14 | W question 2 |
| D4 | The DC main and its largest branch (**Q110**) | (a) Warn when the main is not above its largest branch; ratings unchanged. | (b) Raise the main above the largest branch (ADR 0019 amendment; `psa3` and `ws` go to 10 A with the shipped library). (c) Leave it. | G15 | A2.2 |
| D5 | MCB ratings to add (**Q111**) | (a) Only above 16 A. | (b) The full series, which moves the shipped-library expectations. (c) None. | G19 | A2.7 |
| D6 | Alternatives for a new device record (**Q112**) | (a) A new record may have none, one or two other brands. | (b) Keep two brands and three tiers. (c) None for new records. | G19, N18 | A4.3 |

### For the "Next" and "Later" lists

| # | Decision | Recommended | Unlocks | From |
| --- | --- | --- | --- | --- |
| D7 | The Help button, which opens "not written yet" | (a) Hide it now; ship a shortcuts and glossary dialog with N16, which needs the shortcuts shown anyway. (b) Ship the dialog now. | L1 | UI decision 4 |
| D8 | What a new substation starts with (C1) | (a) The setup step asks for the design basis, prefilled; every prefilled value is marked "Assumed"; the dialog becomes two steps. (b) Only Checks says "no design basis stated" (G13). (c) Blank wherever the engine allows. | N8 | W question 1, UI 34, `NEXT.md` section 3 item 2 |
| D9 | Makes for the new device classes (**Q113**) | (a) The makes the library already has. | N18 | A4.2 |
| D10 | I/O capacity | (a) Keep the check, name the shortfall in modules and the remedy. (b) Size the modules from the HWIO total. | N7 | W question 3 |
| D11 | New parts and the review queue | (a) A part added in the app or from a CSV starts as `draft`. | N13 | W question 8 |
| D12 | Spares for breakers and terminals | (a) A spares rule per catalogue family in the policy. | N20 | W question 6 |
| D13 | Time sync, serial ports and protocols on library parts | (a) Model them, with checks, once a project needs one. | L3 | W question 4 |
| D14 | Several substations | (a) A project-wide Summary BOM and CSV. | L4 | W question 5 |
| D15 | Site temperature and power allocation | (a) Site temperature in the design basis with a check; no power allocation. | L5 | W question 7 |

Already decided, not asked again: the two rack screens stay two screens and are aligned, and
Device preview is renamed "Panel layout" (Ali, 2026-11-27, UI items 2, 14 and 15).

## 4. Must do

### Rules for every item

1. **Engineer's words on screen.** A message a screen shows names the panel by its name, the
   device by make and model or BOM tag, and the field by its label. File names and keys stay in
   the CLI output (UI 11).
2. **One set of state words**, the one G8 writes down (UI 12, UI 33).
3. **New screen names:** "Panel layout" for Device preview and "Workbook preview" for Preview,
   from G17 on (UI 15).
4. **No new always-visible control on a Parts row** (UI 18).
5. **A UI change cleans the lines it touches:** inline `style="…"` moves into a class, and text is
   12 px or larger (UI 35, UI 37).
6. A new or changed screen goes through `ui-design` first (`CLAUDE.md` "UI work"). Business rules
   stay in the engine.
7. Golden values do not move. New library parts go in `data/library/additions.yaml`.

### Step 0. Decided on 2026-11-27, still open

Not from the audit or the critique, but everything below is sequenced after it. Ali chose the
recommended option on all seven items in another session.

- [x] Record the answers in `docs/plan.md` and the ADRs (#445; the amendments to ADRs 0013,
      0037 and 0039 land with their drafts, and ADR 0043 is the new one): ADR 0041 accepted with (i)(a) and
      (ii)(a); M94's R5 amendment and Q102 (a); Q80 (a) and the ADR 0037 amendment; the ADR 0039
      Decision 2 amendment (logo shrinks to fit, never enlarges); Q98 (a); Q99 (a), which needs a
      new ADR and changes a make name in the golden values; Q101 (a); Q95 to Q97, Q100, Q103 to
      Q105 and Q108 confirmed; Q106, Q107 and Q109 to be built.
- [x] Merge drafts #427, #434 and #430, the last as psa-devices 1.23.0.
- [x] Build M88 (`parts-network`), Q98 and Q99 (`device-research`, `library-parts`), Q101, Q106,
      Q107 and Q109. *Q101 (#446), M88 (#452), Q98 and Q99 as psa-devices 1.24.0 (#455), Q109
      (#459), Q106 and Q107 as psa-devices 1.25.0 (#462).*
- [x] Release v0.7.0 after all of it (Ali's answer). G1 is small and needs no decision, so it
      can ride in v0.7.0 if Ali wants. *v0.7.0, v0.8.0 and v0.9.0 were released on
      2026-11-29.*

### Step 1. Nothing stops the app or loses work

No decision needed for any of these.

- [x] **G1. Refuse an MCB rating the set lacks.** (A2.1) *M106, #449.*
  - **Proof:** `main_mcb_override_a: 7` passes `bomgen validate`; `bomgen build` ends in a
    traceback; in the app the value is written, then the panel editor, Checks, Preview and Spares
    all answer `internal`. Same for `dc_spare_rating_a`, `ac_spare_rating_a` and
    `housekeeping.branch_ratings`.
  - **Fix:** refuse the value where it is read (`io/references.py`), naming the set's ratings;
    `EngineError` in `engine/mcb.py:31` as the backstop.
  - **Owner:** lead (loader, CLI), `panel-detailing` (engine, `app/panel_page.py`).
  - **Done when:** for each of the four fields `validate` refuses the value, `check_panel_field`
    returns the message before anything is written, and `build` prints one line with no
    traceback. A file that already holds such a value still opens the panel editor, with the
    message on the field. One test per field, named after the rule.
- [x] **G2. A failed load is never a dead end.** (UI 5, with A2.1) *M107, #477.*
  - **Proof:** Substation, Checks, Preview, Panels, Loose material and Device preview mark a
    failed load as loaded and show a muted line or "Generating…" for good.
  - **Fix:** one shared failure block: the message, Retry, a link to Checks, and a link to the
    field when an input caused the failure (C7).
  - **Owner:** `ui-design` (component), lead (`ui.js`), each page's owner uses it.
  - **Done when:** each of the six pages shows the block when its endpoint fails, Retry calls the
    endpoint again, and leaving and coming back retries.
- [x] **G3. Error toasts stay until dismissed.** (UI 6) *M108, #451.*
  - **Proof:** `ui.js:102`: a toast is removed after 3,600 ms, an Undo toast after 8,000 ms.
  - **Owner:** lead.
  - **Done when:** an error toast stays until it is closed, the timer of the others pauses on
    hover and focus, and the Undo button is reached first by keyboard.
- [x] **G4. Dialogs focus the first field, and Enter confirms.** (UI 7, with UI 29)
      *M109, #456.*
  - **Proof:** `ui.js:95-96` focuses the first button it finds, which is Cancel. An outside click
    closes the dialog and discards what was typed (`ui.js:208,216`).
  - **Owner:** lead.
  - **Done when:** New project, New substation and Rename open with the caret in the name field
    and Enter presses the main button; delete dialogs keep Cancel as the default; an outside
    click closes only a dialog with nothing typed; the page behind is `inert`.
- [x] **G5. Focus survives a redraw.** (UI 8) *M110, #467.*
  - **Proof:** by reading only: every `change` redraws the page (`ui.js:419-426`). The critique
    says to confirm it in the real app first.
  - **Owner:** lead. Ali or the installed app confirms the symptom first.
  - **Done when:** after typing in a draft field on Settings, the panel editor and Parts, Tab
    lands on the next field, and a field check that answers late changes no other field.
- [x] **G6. Removing a vendor list asks first or can be undone.** (UI 9) *M111, #448.*
  - **Proof:** `screens-projects.js:297-300` calls `remove_vendor_list` on one click.
  - **Owner:** `setup-design-basis`.
  - **Done when:** removing a list a substation uses asks first and names the substations, and
    every removal offers Undo.
- [x] **G7. The window works below 1280 × 720.** (UI 10) *M112, #471.*
  - **Proof:** `styles.css:10-14`: `min-width`, `min-height: 720px` and `overflow: hidden` on
    `body`; at 1100 px the right edge is cut off and cannot be reached. 1920 × 1080 at 150 % is
    1280 × 720; 1366 × 768 at 125 % is about 1093 px.
  - **Owner:** lead. Checked on Ali's PC.
  - **Done when:** every control can be reached at 1093 px wide, and the app is checked at 125 %,
    150 % and 175 % scaling.

### Step 2. The engineer can trust what the app says

- [x] **G8. One set of words for a check and for readiness.** (UI 12, UI 33, W2; enables G9 to
      G16) *M113, #447: [`docs/ui/states.md`](../../ui/states.md). Ali still has to read it.*
  - **Fix:** `docs/ui` states the states and what each screen shows for them: Error (an input
    stops the build), Failed, Warning, Passed, Skipped, Not checked. One column for the item on
    Checks.
  - **Owner:** `ui-design`, docs only.
  - **Done when:** the page is in `docs/ui` and Ali has read it.
- [x] **G9. Readiness is never blank or out of date.** (UI 1, UI 16, UI 33) **Needs D1.**
      *M114, on D1 (a): #487 (the shell, Checks and Build) and #492 (the Home and
      Project lists).*
  - **Proof:** only the Checks page sets `S.verify` (`screens-verify.js:48`); nothing clears it
    on a save elsewhere. "Ready" means "no load errors" in the Home and Project lists and "the
    last checks run had no errors" on the rail.
  - **Fix:** after every successful save the checks run again and the rail, the status bar and
    the Build line update; "Not checked" before the first run and "Checks could not run" when the
    run fails; one meaning of "Ready" everywhere; the status bar shows the counts as a button to
    Checks.
  - **Owner:** lead (shell), `issue-outputs` (Checks and Build pages), `setup-design-basis`
    (Home and Project lists). After G5 and G8.
  - **Done when:** a save on Parts, Settings, Project, Panels or Loose material changes the rail
    and the status bar without opening Checks, and no screen says "Ready" or "Clear" for a
    substation whose checks have not run since its last edit.
- [x] **G10. A build with a failed check is not shown as a success.** (UI 3) *M115, #453.*
  - **Proof:** `screens-verify.js:179`: the result is an amber "Workbook written." banner with
    the failures folded below, and Excel opens.
  - **Owner:** `issue-outputs`.
  - **Done when:** the banner is red and reads "Written with N failed checks. Do not issue",
    the failures come first, and the workbook is not opened by itself.
- [x] **G11. A draft and an issue cannot be confused.** (UI 4) **Needs D2.** *M116, #463,
      on D2 (a).*
  - **Proof:** "Build workbook" is the main button and "Build as issued…" is explained by a
    tooltip; the last "Workbook written" banner stays after an edit
    (`screens-verify.js:145,170`).
  - **Owner:** `issue-outputs`.
  - **Done when:** the buttons read "Build a draft" and "Build as issued…", the last result
    clears when an input changes, and a status line gives the rev, the last issue and whether
    the substation was edited since. With D2 (b), N15 is part of this item.
- [x] **G12. The vendor-list and lifecycle checks read the built BOM.** (A2.5)
      *M117, #460.*
  - **Proof:** on the example `picked_parts` returns 21 part ids and the BOM holds 51; SFPs,
    housekeeping, kit children and loose accessories are never checked (`checks.py:724`).
  - **Owner:** lead.
  - **Done when:** the checks cover all 51 part ids, an obsolete SFP warns, and a housekeeping
    part off the vendor list warns. Tests named after the rule.
- [x] **G13. A skipped check is said out loud.** (W2, UI 33)
      *M118, #475, ADR 0044 accepted by Ali on 2026-11-29.*
  - **Proof:** a blank substation has no `design_basis`, the scope, time-sync and vendor-list
    checks then write no item at all (`checks.py:79-87`), and a missing check looks like a
    passed one.
  - **Owner:** lead (`checks.py`), `issue-outputs` (Checks page).
  - **Done when:** with no design basis Checks lists "Design basis not stated: N checks skipped"
    as Skipped, and readiness is not "Clear".
- [x] **G14. A part for another supply voltage is flagged.** (A2.3, W3) **Needs D3.**
      *M119, #468, on D3 (a).*
  - **Proof:** `FGR-60F.MOXA-LOW` (9.6 to 60 V DC) on the 125 V bus gets one float warning;
    `NAP-F23.ADVANTECH-MID` (24 V DC) gets nothing. Ten shipped parts are 24 or 48 V DC only, and
    ten alternatives of a 125 V DC part are 230 V AC. The picker shows "DC" and the watts, no
    voltage.
  - **Owner:** lead (`checks.py:677-700`), then `parts-network` (picker option) and
    `library-parts` (comparison).
  - **Done when:** both parts above get a supply warning that names the part's voltage and the
    station's, on a substation with no design basis; the example's own parts pass and the golden
    values hold; the picker option and *Use this instead* show the voltage, and a chip marks an
    alternative on another supply (rule 4).
- [x] **G15. A DC main at or below its largest branch is flagged.** (A2.2) **Needs D4 (Q110).**
      *M120, #465, on D4 (a).*
  - **Proof:** with the shipped library `psa3` and `ws` have a 6 A main over a 6 A branch and
    `dc_main` passes. `housekeeping.branch_ratings` can also put a 16 A branch under a 6 A CINC.
  - **Owner:** `panel-detailing`, lead (`checks.py:268`). After G17.
  - **Done when:** both panels get a `dc_main` warning naming the branch; no rating and no golden
    value moves; an AC branch override at or above CINC warns the same way.
- [x] **G16. An automatic SFP of another make is flagged.** (A2.4) *M121, #478.*
  - **Proof:** `SEL-2743` as the L1 switch gets `6GK6000-8FG51-0AA0` SFPs with no message
    (`engine/network.py:130`).
  - **Owner:** lead (`checks.py`), `parts-network`. After Q99 is built (C12).
  - **Done when:** that substation gets a warning naming the switch's make and the SFP's, and a
    switch with an SFP of its own make gets none.
- [x] **G17. Checks and the layout screen stop contradicting each other.** (UI 2, UI 15)
      *M122, #457.*
  - **Proof:** with hand-written panels Checks says "No errors" while Device preview shows a red
    error and "4 warnings from the checks" with other numbers (ΣQ 5.49 A against 7.05 A). Both
    are right, about different layouts.
  - **Owner:** `ui-design` (names in `docs/ui`), `panel-layout` (the screen), lead (rail).
  - **Done when:** the box is titled "If the panels were laid out automatically", is not called
    "the checks" and is not styled as a blocking error; the rail and the buttons read "Panel
    layout" and "Workbook preview"; `README.md` and `docs/ui` use the new names.
- [x] **G18. The spares policy and the cord lengths can be typed in the app.** (W1)
      *M123, #454.*
  - **Proof:** the Spares page's *Edit the policy* link opens Settings › Design basis, which has
    no such field (`screens-spares.js:50-51`, `screens-substation.js:131-150`). The only way is
    the YAML tab.
  - **Owner:** `setup-design-basis`.
  - **Done when:** the Design basis tab holds the percent per category, the minimum, the
    categories and the three cord lengths; the link lands on them; writer tests round-trip them.

### Step 3. The shipped library backs what the app offers

This step uses other agents than steps 1 and 2, so it can run beside them from the start.

- [x] **G19. The parts that complete features: M102, then M103.** *#450, then #480 as
      psa-devices 1.26.0.* (A2.6, A2.7, A4.2) **On the
      defaults of D5 and D6 (Q111, Q112).**
  - **Proof:** heater, hygrostat and supplied smoke detector each stop the build; a 13 A socket
    cannot be built (every MCB set stops at 16 A); all 44 suggested patch cords are free text; a
    SEL switch has no SEL SFP; four network parts have no ports.
  - **Owner:** `device-research` (M102), then `library-parts` (M103). The tasks, with their
    dispatch prompt, are in the [library expansion plan](2026-11-27-library-expansion.md), as
    amended for C11 to C13.
  - **Done when:** the plan's five acceptance builds pass as tests, and its guards are in
    `tests/unit/test_shipped_library.py`.
- [x] **G20. The panel editor does not offer a housekeeping part the library lacks.** (A2.6)
      *M124, #458.*
  - **Proof:** the editor lists heater, hygrostat and smoke detector as choices
    (`screens-panel-editor.js:32,36`); choosing one stops the build. Still needed after M103,
    for a local library and for the 1.15.0 library installed today.
  - **Owner:** `panel-detailing`.
  - **Done when:** with a library that has no heater role the choice is shown as unavailable
    with "This library has no heater part", `check_panel_field` refuses it, and with M103's
    library it works.

### Actions only Ali can take

*The open boxes are carried into the open-items list, sections 4 and 8.*

- [ ] Answer D1 to D6 (section 3), or leave them on the recommendation.
- [x] Say which items to start, and in what batches. *All of them, in this list's order
      (2026-11-28).*
- [ ] Confirm G5's symptom in the installed app: type in a field on Settings, press Tab, and say
      where the focus goes.
- [ ] Check G7 at 125 %, 150 % and 175 % Windows scaling once it is built.
- [ ] Import the next release's `default.bomlib`. An upgrade keeps the installed library, which
      the critique found at 1.15.0; none of the library work shows in the app until the import.
- [ ] The checks already waiting in `NEXT.md` section 3: *Export PDF… › Use Excel*, Q11 in
      Excel's Print Preview, and the drag-and-drop hand test.

### Order and who can work at the same time

One instance of each agent runs at a time; different agents may run together.

| Lane | Order | Agents |
| --- | --- | --- |
| Shell | G1, G3, G4, G5, G7, then G2, then G9 | lead, `ui-design` for G2 |
| Trust | G8, then G17, G10, G11, G13, then G12, G14, G15, G16 | `ui-design`, `issue-outputs`, `panel-layout`, lead, `panel-detailing`, `parts-network` |
| Setup | G6, G18 | `setup-design-basis` |
| Library | M102, M103, G20; N1 (M101) can start at once beside M102 | `device-research`, `library-parts`, `panel-detailing` |

## 5. Next

Not must-do by the rule in section 1. Each makes the app faster or easier, and several are
cheap. In rough order of value.

| # | Work | From | Owner | Needs |
| --- | --- | --- | --- | --- |
| N1 | **Done (#490, psa-devices 1.28.0).** M101: function tags from what a part already states (speed, medium, supply, temperature class, rack) | A4.4 item 2, W14 | `library-parts` | nothing; can start now |
| N2 | **Done (#539, M166).** Library list: search the ordering code and description; filters for level, supply, voltage, temperature, mounting, speed and medium; sortable columns | W13, W15, UI 31 | `library-parts` | after N1; fixes the list's field set (C3) |
| N3 | **Done (#472).** Use the C YAML loader: 0.71 s becomes 0.084 s for the library files, same result | A3.2 | lead | check the frozen app carries `yaml._yaml` |
| N4 | **Done (#499, M138).** Cache the device records: Library calls go from 0.45 s to about 0.05 s; trim the 1.1 MB overview after N2 | A3.3 | `library-parts` | |
| N5 | **Done (#473).** One version file and one notes file for psa-devices, in place of four hand edits per version | A3.5, A4.4 item 7 | lead | pays most before M103 and the step 0 library PRs merge |
| N6 | **Done (#484, M129).** Say which library a project uses and when the installed one is older; the Home banner compares versions and offers the import | UI 13, UI 39 (C4) | lead, `library-parts`, `setup-design-basis` | |
| N7 | **Done (#476, M128).** I/O capacity: the failed check names the shortfall in modules and where to add them. Today it reads "N DIs for M HWIO points; too few DIs" (`checks.py:473-479`) | W4 | lead | D10 |
| N8 | **Done (#544, M163; ADR 0046 accepted by Ali on 2026-11-29).** New substation: the setup asks for the design basis; prefilled values are marked "Assumed"; a two-step dialog | W2, UI 34 (C1) | `ui-design`, `setup-design-basis` | D8 |
| N9 | **Done (#542, M164).** One rack component and one key map for Panels board and Panel layout | UI 14 (decided) | `ui-design`, `panel-layout` | after G17 |
| N10 | **Done (#541, M165).** Parts: the details strip opens only for the focused row; structural actions work with an unsaved draft | UI 17, UI 18 (C2) | `ui-design`, `parts-network` | before or with M88 |
| N11 | **Done:** the rows of `parts-network`, `panel-detailing` and `panel-layout` are done (#485, #486, #488), with M133 (#498), the lead's Loose material rows (#501) and the panel editor's follow-ups (#503), M141 (#505), M143 (#507), the lead's shell rows (#508) and the library's (#511); and the last rows (#515, #523, #526 to #528): every row is done, the engine's own check messages with M162 (#534, ADR 0045 accepted by Ali on 2026-11-29). Sweep the internal names off the screens and bring the Checks table to G8's words | UI 11, UI 12 | each screen's owner | after G8 |
| N12 | **Done (#546, M167).** Device editor: `input_v_min`, `input_v_max`, `inrush_ms`, `tag_pattern`, `media`, `length_m`, `note` | W16, A4.5 | `library-parts` | G14 and the cable suggestions read these |
| N13 | **Done (#511, M149).** A part added in the app or from a CSV starts as `draft` | W18, A4.5 | `library-parts` | D11 |
| N14 | **Done (#495, M134; Q151 (a), Ali 2026-11-29).** The cable manager and serial cable come from a catalogue role, not from the library's file order | A2.8 (C2) | `parts-network` | a line in ADR 0017 |
| N15 | **Done (#540, M170); D2 (a).** *Start the next revision*: sets the rev and date of every document of the substation | W8 (C9) | `issue-outputs`, `setup-design-basis` | must-do if D2 is (b) |
| N16 | **Done but for the keys dialog:** the board (#493, M136) and the shell (#496, M137); the dialog (#537, M169). **Done.** Keyboard and accessibility: the board's shortcuts shown and deletes announced; the unsaved marker at 3:1; dark hover contrast; theme follows Windows and is remembered; greyed rail items say why; window title and focus on a screen change | UI 21 to 25, UI 28 | lead, `panel-layout` | D7 for the shortcuts dialog |
| N17 | **Done** (#485, #486, #488, #501, #505, #507, #508, #526). Layout and wording: placeholders look unlike values; switch counts look clickable; a row menu on substations; the unsaved tab mark on Project; a note on how Build switches save; preview tabs named after panels | UI 19, 20, 26, 27, 30, 32 | each screen's owner | |
| N18 | **Done (#504, M105):** 14 of the 22 records are parts, 8 wait (Q159). M104, then M105: new device classes (KVM and console, serial servers, clocks, servers, RedBoxes, routers) | A4.2, A4.4 item 3 | `device-research`, `library-parts` | D9 (Q113); after M103 |
| N19 | **Done (#548 and #550, M168);** every screen that picks a part uses the picker: Spares (#558), the panel editor (#560), the Library (#563, #569), Loose material (#570) and *Add hand-written panel* (#572); it offers the parts as ordered where a substation's part is picked (#568). Library detail pane shows the sized fields and the model's sources; *where used* across projects; one part picker for every screen | W15, W17, W19, W20 | `ui-design`, `library-parts`, `parts-network` | |
| N20 | **Done (#545, M171, ADR 0047 accepted by Ali on 2026-11-29; its Settings rows #553, M175; the fibre-core check #561, M176).** The spares policy reaches breakers and terminals; a fibre-core check against the patch panel | W7, W11 | `issue-outputs`, lead | D12 for the first |

## 6. Later

| # | Work | From | Needs |
| --- | --- | --- | --- |
| L1 | **Done, but for three rules still at 11.5 px (open-items R16):** rows done in #485, #486, #488, #500, #501, #505, #507, #508, #511, #519 and #520, #523 and #527: every row is done; the side bar of L1.8 waits for Ali (Q171). UI polish: text under 12 px, three delete-button styles, inline styles, drag feedback in words, repeated banners, the Help stub, selection against focus on the board, the logo and Spares icons, Settings order, truncated and doubled labels, the Preview "Mark" link, toasts over content | UI 35 to 46, less UI 39 | D7 for Help |
| L2 | Remove or keep the three unused endpoints and three test-only helpers | A3.4 | after steps 1 and 2: a fix may want `panel_options` |
| L3 | Time sync, serial ports and protocols on library parts, with checks on the clock, RTAC and gateway; protocol tags | W5, W6, W14 | D13, an ADR, research |
| L4 | A project-wide Summary BOM and CSV | W9 | D14 |
| L5 | Site temperature in the design basis with a check of `operating_temp_c`; a power allocation check | W10, W12 | D15 |
| L6 | A `fits` field in place of the make comparison between an SFP and its host | A4.4 item 5, A4.3 item 5 | an ADR, after M103 |
| L7 | One meaning for a tier, or explicit figures in its place | A4.4 item 6, A4.3 item 2 | Ali |
| L8 | A place in the model for the DC/DC converter or inverter a 24 V or 230 V part needs; the branch and the power line then agree for such a part | A2.3, A4.3 item 6, M104 class 10 | an ADR |
| L9 | One way to say how sure a figure is: the device database's `verified` and the model's `sources` | A4.3 item 4, W20 | |
| L10 | The 20 agent worktrees under `.claude/worktrees/` | A3.5 | Ali clears them, or says to |
| L11 | **Done (#525):** the PDF fix; "Low tier" is the label and "Low-tier …" the same words before a noun, so both stay. "Low-tier" against "Low tier"; `pdf.py` on a sheet with no print area | `NEXT.md` section 3 | |
| L12 | The earlier open questions: Q11, Q23, Q51, Q55 and the rest of `NEXT.md` section 3 | `NEXT.md` | Ali |

## 7. Where every source item went

### UI critique (46 items)

| UI | Title | Here |
| --- | --- | --- |
| 1 | Readiness is blank, then stale | G9 |
| 2 | Checks and Device preview disagree | G17 |
| 3 | A build with a failed check looks like a success | G10 |
| 4 | The issued path is the secondary one, and old results survive edits | G11 |
| 5 | A failed load is a dead end | G2 |
| 6 | Error toasts disappear in 3.6 s | G3 |
| 7 | Dialogs focus Cancel, and Enter does nothing useful | G4 |
| 8 | Focus is lost when the page re-renders | G5 |
| 9 | Removing a vendor list is instant and cannot be undone | G6 |
| 10 | The 1280 × 720 minimum does not fit common laptop settings | G7 |
| 11 | Internal names show in the UI | rule 1, N11 |
| 12 | Checks uses five words for overlapping things | G8, N11 |
| 13 | Two library versions appear with no explanation | N6 |
| 14 | Two rack views behave differently | N9 |
| 15 | "Preview" means three things | G17 |
| 16 | The status bar has no counts | G9 |
| 17 | Parts locks structural actions while a value is unsaved | N10 |
| 18 | Parts rows are too dense | rule 4, N10 |
| 19 | Placeholders look like entered values | N17 |
| 20 | Switch counts on Parts do not look clickable | N17 |
| 21 | The board's keyboard path is hidden, and Delete does not confirm | N16 |
| 22 | The unsaved marker is too faint | N16 |
| 23 | Dark theme: the primary button fails contrast on hover | N16 |
| 24 | The theme ignores Windows and is not remembered | N16 |
| 25 | Greyed rail items give no reason | N16 |
| 26 | Substation rows have four inline actions | N17 |
| 27 | The Project page hides which tab is unsaved | N17 |
| 28 | Changing screen is silent | N16 |
| 29 | Dialogs lose typed input on an outside click | G4 |
| 30 | Build switches save in two different ways | N17 |
| 31 | No table can be sorted | N2 |
| 32 | Preview tabs are numbered, not named | N17 |
| 33 | "Ready" means three things | G8, G9 |
| 34 | A new substation starts with the example project's values | N8 |
| 35 | Text below the 12 px floor | rule 5, L1 |
| 36 | Row delete buttons use three styles | L1 |
| 37 | About 340 inline `style="…"` attributes | rule 5, L1 |
| 38 | Drag feedback is colour only | L1 |
| 39 | Banners repeat themselves | N6 (Home banner), L1 |
| 40 | Help is a stub | L1, D7 |
| 41 | The board's selection looks like its focus ring | L1 |
| 42 | Icons that mislead | L1 |
| 43 | Settings order | L1 |
| 44 | Truncated and doubled labels | L1 |
| 45 | The Preview's "Revised" column repeats a link | L1 |
| 46 | Toasts cover content | L1 |

### Audit, workflow review and library plan

| Source | Here | | Source | Here |
| --- | --- | --- | --- | --- |
| A2.1 MCB rating the set lacks | G1 | | W1 spares policy and cord lengths | G18 |
| A2.2 DC main and its branch | G15 | | W2 no design basis on a new substation | G13, N8 |
| A2.3 another supply voltage | G14, L8 | | W3 supply not flagged | G14 |
| A2.4 SFP of another make | G16 | | W4 I/O checked, not sized | N7 |
| A2.5 checks see 21 of 51 parts | G12 | | W5, W6 time sync, serial ports | L3 |
| A2.6 heater, hygrostat, smoke detector | G19, G20 | | W7 spares for catalogue lines | N20 |
| A2.7 13 A socket | G19 | | W8 next revision | N15 |
| A2.8 commodity rows by file order | N14 | | W9 several substations | L4 |
| A3.2 libyaml | N3 | | W10, W12 site temperature, allocation | L5 |
| A3.3 device-db parsed per call | N4 | | W11 fibre cores | N20 |
| A3.4 unused code | L2 | | W13 find a part by what it does | N2 |
| A3.5 version in four places; worktrees | N5, L10 | | W14 function tags | N1, L3 |
| A4.4 items 1 and 4 (gaps, guards) | G19 | | W15, W17, W19, W20 library presentation | N19 |
| A4.4 item 2 (tags) | N1 | | W16 editor fields | N12 |
| A4.4 item 3 (stand-alone records) | D6, N18 | | W18 parts start as released | N13 |
| A4.4 items 5, 6, 7 | L6, L7, N5 | | M101 | N1 |
| A4.5 presentation | N2, N12, N13 | | M102, M103 | G19 |
| | | | M104, M105 | N18 |

## 8. Not checked

- **The UI critique is taken as written.** The lead confirmed in the code the proof of UI 1, 3,
  6, 7, 9 and 10 and the Home banner of UI 39. The other items rest on the critique's own
  evidence: a source read by `ui-design` and screenshots of the real UI in headless Edge. The
  critique did not cover the real WebView2 window, Windows scaling or a screen reader, and it
  marks UI 8 and UI 10 as "check on your PC".
- **Of the workflow review's findings** the lead confirmed 1, 2, 3, 5, 11, 13, 14, 16 and 18,
  and now the message text of finding 4. The others are the reviewer's.
- **Ali's answers of 2026-11-27** (step 0) were read from that session's record on this PC, not
  from the repo. If any is wrong, C11 to C13 and step 0 change with it.
- **The timing for D1** is `run_checks` called through `Api` in Python, warm, best of five. It
  does not include the save itself or the redraw.
- **No fix in this list was tried.** "Done when" says what to test, not what was tested.
- **Owners** follow `CLAUDE.md` "Agents" and the agent files; an agent may report that a file
  belongs to another area.
