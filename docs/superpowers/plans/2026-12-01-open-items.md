# Open items after v0.9.0: one list

2026-12-01, by the lead. Base: `main` at `670d3a6` (v0.9.0, psa-devices 1.31.0).

This is the one list to follow from here. The
[gap-closure list](2026-11-28-gap-closure.md) is closed: its must-do and "Next" items are all
merged, and what it left open is carried into sections 6 to 8 below. This list folds together:

| Short name | Source | Items |
| --- | --- | --- |
| **UI2** + item | [UI critique 2](https://claude.ai/artifact/9263g7mKmMCXJxUpHzowwu) of 2026-12-01, made with the impeccable skill on v0.9.0. It is a Claude Doc, not a file in this repo, so section 10 lists its 20 items by title | 3 first (P1), 9 at P2, 8 minor (P3) |
| **Q199**, **Q200** | `docs/plan.md` section 6 | the small builds left open at v0.9.0 |
| **L** + number | The gap-closure list, section 6 | L2 to L10 and L12 |
| **V** + number | The lead's re-check of 2026-12-01 (section 2) | 5 findings |

**What Ali chose on 2026-12-01**, in the critique's session: the issuing moment first, then
every other item of the critique in the next round. "Build a draft" stays the main button
(D2 (a)).

**How to use it.** Sections 5 and 6 are the work, in the order to do it. The PR that closes an
item ticks its box and adds its number. Milestone numbers start at M192 and are handed out when
an item is dispatched; the next free ADR is 0048 and the next question Q205. The rules of the
gap-closure list (its section 4, "Rules for every item") still hold.

## 1. Summary

The critique scores v0.9.0 at **29/40 (Good)**, up from 24/40 on 27 Nov, and says the trust
problems are fixed. What is weak now is the moment of issuing a revision, and how much text
sits above the rack drawing.

| Group | Items | Decision |
| --- | --- | --- |
| Step 1: the issuing moment | 4 (R1 to R4) | none |
| Step 2: counts and density | 2 (R5, R6) | D16 (a), D19 (a) |
| Step 3: medium | 8 (R7 to R14) | D17 (a), D18 (a) |
| Step 4: minor | 8 (R15 to R22) | none |
| Carried over from v0.9.0 | 11 (R23 to R33) | D20 (a) for R23 |
| Library | 3 | Q119 (2), Q138 (1), Q159 |
| Later | 10 (L2 to L10, L12) | each needs Ali, an ADR or research |
| Ali's PC | 10 checks (section 8) | Ali |

## 2. The re-check of 2026-12-01

The lead checked `docs/handoff/NEXT.md`'s account of v0.9.0 on Ali's PC. It holds.

- **Release and PRs:** v0.9.0 has `bomgen-setup-0.9.0.exe` and `default.bomlib`. No PR is open.
  All 80 PRs the gap-closure list cites are merged.
- **Gate on `670d3a6`:** ruff, the format check and mypy clean; 5555 passed, 7 skipped (all
  seven for the platform). These are the figures `CHECKPOINT.md` gives.
- **The audit's failing inputs, run again on the shipped library:** the four off-catalogue MCB
  ratings are refused in one line with no traceback (G1); the vendor-list and lifecycle checks
  read 51 of 51 part ids, where the old source gave 21 (G12); a missing design basis gives one
  Skipped item (G13); the Moxa 9.6 to 60 V firewall and the 24 V Advantech monitor each get a
  supply warning (G14); `psa3` and `ws` get a `dc_main` warning and no rating moves (G15); a
  SEL-2743 now takes SEL's own SFP (G16); a heater and a hygrostat build (G19).
- **The must-do screen fixes** (G2 to G11, G17, G18) are in the code and their tests pass. The
  lead did not see them on a screen; critique 2 confirmed six of the ten old Major items on
  screen and one by code.

What the re-check found:

| # | Finding | Goes to |
| --- | --- | --- |
| V1 | Three rules are still 11.5 px: `.dv-lib`, `.dv-rule` and `.dv-reason` (`styles.css:619`, `:620`, `:625`). Polish row L1.1 named all three; its test covers only the board's classes | R16 |
| V2 | A "supplied" smoke detector still cannot be built with the shipped library. It is refused with "This library has no smoke detector part", so nothing crashes, but G19's proof listed it | section 7 |
| V3 | There is no single list of the checks to do on a PC; each merged PR carries its own | section 8 |
| V4 | Stale lines in `NEXT.md`, `STATE.md`, `plan.md` (Q110 to Q113) and the gap-closure list | corrected in this list's PR |
| V5 | 109 agent worktrees and 262 remote branches besides `main` (20 worktrees at the audit) | L10, D22 |

The main checkout on Ali's PC was 134 commits behind `origin/main` (the lead of 28 and 29 Nov
worked through worktrees). It is now at `670d3a6`. The critique's line references match
`670d3a6`, so it reviewed v0.9.0.

## 3. Conflicts and overlaps

No item of critique 2 touches the engine. Five of its items meet an earlier decision or a
written design rule, and three meet work that was already open.

### Against an earlier decision or design rule

| # | Critique 2 says | What stands today | Resolution in this list |
| --- | --- | --- | --- |
| C14 | UI2 3: Checks' chip reads "Skipped 1" while the banner and the status bar read "3 skipped"; count one thing in one unit | That is Q174 (a), built on purpose: `docs/ui/states.md` says the app counts the checks a skipped item stands for and the chip counts rows. ADR 0044 decision 4 fixes the command line's count line, which counts items | D16. The command line's count line and the `.checks.json` report do not change under any answer |
| C15 | UI2 4: fold the key chips above the racks into the `?` control | The first critique's UI 21 said the board's keyboard path was hidden, and M136 answered it with the "Keys:" sentence (`docs/ui/components.md`). Critique 2's own heuristic 6 says shortcuts are shown only in the Keys dialog | D19. The Keys dialog exists since M169, so one visible pointer to it keeps UI 21's point |
| C16 | UI2 9: hide the `{n:04d}` syntax in New substation | `docs/ui/editing.md` gives that help text for *Cabinet number*; the dialog's two steps are ADR 0046 | `ui-design` changes `editing.md` first. Step 1 stays one step, and the values written do not change |
| C17 | UI2 11 and UI2 3: the second "Checks" heading becomes "Results"; the "All" chip becomes "To review" | `states.md` section 5.1 names the chips (`All 9`) | `ui-design` changes `states.md` first, with D16 |
| C18 | UI2 12: the dark theme's link hover must reach 4.5:1 | `--color-action-hover` is also the primary button's hover background under white text (4.7:1, the fix of UI 23) | R13 gives links their own hover colour; the token stays |

### Against work already open

| # | Overlap | Resolution in this list |
| --- | --- | --- |
| C19 | UI2 1 and UI2 5 are two more cases of Q200 (5): the focus is left on the page after an action | One written rule first (R1), then all five cases: R2, R4 and R14 |
| C20 | UI2 10 is Q200 (6): the Documents register does not fit 1280 px. The two name different fixes | One item, R11, on D18's answer |
| C21 | UI2 14 calls `.dv-rule` the last text under 12 px. The detector saw only what Parts drew; V1 has three rules | R16 covers the three and widens the test |

Nothing in critique 2 asks to undo a fix of the gap-closure list. It respects D2 (a): its
reviewer suggested making "Build as issued…" the main button when the checks are clear, and the
critique left that out.

## 4. Decisions (answered by Ali on 2026-12-01)

**Ali answered all seven on 2026-12-01 by the question dialog: the recommended option, (a),
each time.** The answers are in `docs/plan.md` section 6 under the question the last column
names.

| # | Decision | Chosen: (a) | Not chosen | Unlocks | Recorded as |
| --- | --- | --- | --- | --- | --- |
| D16 | Checks counts (Q174 again, C14) | (a) Every count on a screen counts checks: the chip reads "Skipped 3" like the banner | (b) The chip names both, "Skipped 3 (1 row)". (c) As built | R5 | Q174 |
| D17 | The route into a project with one substation | (a) A Home row gets an *Open* button that continues in the substation last opened; the Project page stays the way to Documents, Vendor lists and Backup | (b) A project with one substation opens straight in it. (c) Leave it at three clicks | R9 | Q201 |
| D18 | The Documents register at 1280 px (C20) | (a) Prepared, Checked and Approved fold into a per-row disclosure, as M191 designed (Q200 (6) (a)) | (b) The Used by column wraps, as critique 2 suggests. (c) *Remove* is pinned to the right edge | R11 | Q200 (6) |
| D19 | The text above the racks (C15) | (a) The "Keys:" sentence becomes one pointer, "Press ? for the keys"; the trial-layout box shows its count and opens on request; a line is never listed twice | (b) Keep the keys sentence and only collapse the box. (c) Leave it | R6 | Q202 |
| D20 | The mirror panel's warning (Q199 (1)) | (a) It says where the value is set ("… set on PSA Cabinet - 001, which PSA Cabinet - 002 mirrors"). One message of the example's pinned check report changes with it | (b) A mirror can write "use the automatic value" for itself, which needs a new endpoint. (c) Leave it | R23 | Q199 (1) |
| D21 | `app/library_list.py` is in no agent file | (a) One line in `library-parts`' file, as for `library_detail.py` | (b) It stays the lead's | done with this answer | Q203 |
| D22 | The 109 agent worktrees and the remote branches of merged PRs (L10) | (a) The lead lists them, then removes the worktrees and deletes the remote branches whose PR is merged | (b) The worktrees only. (c) Leave them | L10 | Q204 |

Still on their recommended answer from before: D1 to D6 of the gap-closure list, and 81 of
the questions from Q110 on (10 are answered). Each is built or assumed on (a). The ones with
an effect that is still open are Q119 (2), Q138 (1) and Q159 (section 7), Q165, Q199 and Q200.

## 5. To do: critique 2

"Lead" after a proof means the lead read it in the code at `670d3a6`. "Critique" means it is
taken as the critique measured it on screen (headless Edge, a copy of Ali's workspace).

### Step 1. The issuing moment (P1)

- [ ] **R1. One written rule for where the focus goes after an action.** (Q200 (5), C19)
  - **Fix:** `docs/ui/components.md` says where the focus lands after a save, a build, a
    confirm and a refused action. Five cases are open: R2, R4 and the three of R14.
  - **Owner:** `ui-design`, docs only.
  - **Done when:** the rule is in `components.md` and names the five cases.
- [ ] **R2. The build result is shown, and the focus goes to it.** (UI2 1)
  - **Proof:** lead: the result is drawn under the buttons (`screens-verify.js:235-236`), and
    `build()` ends in a redraw with no scroll and no focus move (`:310-326`). The "skipped"
    banner still reads "Build a draft to read the full report" after the draft is built
    (`:247`). Critique: the result is clipped at 1440 × 900; at 1280 × 720 both Build buttons
    are already below the fold; the focus is on `<body>`.
  - **Fix:** the result above the buttons, scrolled into view, the focus on its heading, the
    banner refreshed.
  - **Owner:** `issue-outputs`; the focus helper in `ui.js`: lead.
  - **Done when:** after *Build a draft* at 1280 × 720 the result is in view and holds the
    focus, and the banner no longer asks for the draft that was just built.
- [ ] **R3. The issue dialog says what is being issued.** (UI2 2)
  - **Proof:** lead: "Build Rev 02 as issued" shows the revision, the changes and a
    Description field, not the readiness (`screens-verify.js:349-357`).
  - **Fix:** one line above Description in the rail's words ("Partly checked · 6 warnings ·
    3 skipped") with a link to Checks; its text at 13 px or more.
  - **Owner:** `issue-outputs`.
  - **Done when:** the dialog shows the rail's words and counts for a Ready and for a Partly
    checked substation. "Build a draft" stays the main button (D2 (a)).
- [ ] **R4. Ctrl+S with a refused field says so.** (UI2 5)
  - **Proof:** lead: the key handler blurs the field and calls save (`ui.js:711-715`); save
    returns at once when a field is refused (`:687`). Nothing is saved, nothing is shown, and
    the focus is on `<body>`.
  - **Fix:** do what the "1 field needs fixing" link does (`:680-683`): focus the first
    refused field, and announce it.
  - **Owner:** lead.
  - **Done when:** Ctrl+S with a refused field puts the focus on it and a status message says
    why nothing was saved; with no refused field it saves as today.

### Step 2. Counts and density (P2)

- [ ] **R5. One thing is counted in one unit.** (UI2 3, C14, C17) **D16 (a): every count on a screen counts checks.**
  - **Proof:** lead: the chips count rows and the banner counts checks
    (`screens-verify.js:61`, `:70`, `:127`); "All" leaves out the passed rows. Critique:
    the Library says "129 devices" in the list and "433 parts" in the filter.
  - **Owner:** `ui-design` (`states.md`), then `issue-outputs` and `library-parts`.
  - **Done when:** a substation with no design basis shows the same skipped number in every
    place on the screens; the chip for the open rows says what it holds; the Library's two
    numbers each name what they count. The command line's count line does not change.
- [ ] **R6. The rack comes first on Panels and Panel layout.** (UI2 4, C15) **D19 (a): one pointer to the keys, and the box folds.**
  - **Proof:** critique: on Panels an intro, a hint and three lines of key chips put the
    first rack at about y 400; Panel layout adds seven "Would be …" lines, two of them the
    same, and the rack starts at about y 690 (1440 × 900).
  - **Owner:** `ui-design` (`components.md`), then `panel-layout`.
  - **Done when:** at 1440 × 900 the top of the first rack is in the upper half of the window
    on both screens, the keys are one key press away and the page says which, and no line of
    the trial box appears twice. The box keeps G17's title.

### Step 3. Medium (P2)

- [ ] **R7. The tab focus ring is whole.** (UI2 6) Lead: `.tabs` has `overflow-x: auto`
      (`styles.css:259`) and the ring sits 2 px outside the button (`:264`), so it is cut to
      two bars. Use an inset ring. **Owner:** lead.
- [ ] **R8. "Unsaved changes" stays inside the status bar.** (UI2 7) Critique: it wraps to
      36 px in a 28 px bar (`styles.css:94-103`). The items stay on one line and only the
      path shrinks. **Owner:** lead.
- [ ] **R9. A shorter route to the work.** (UI2 8) **D17 (a): an *Open* button on the Home row.** Critique: a project with
      one substation takes three clicks. Lead: a Home row is a `<tr tabindex="0">` with no
      role and no name (`screens-projects.js:117`). **Owner:** `ui-design`, then
      `setup-design-basis`; the rail: lead. **Done when** a project's last substation opens
      in one action by mouse and by keyboard, and a screen reader names it.
- [ ] **R10. New substation hides the template syntax.** (UI2 9, C16) Lead: the help text
      reads "{n} is the panel number, for example {n:04d} for 0001."
      (`screens-projects.js:473`). Cabinet number, cabinet name and tag prefix move under
      "Naming (optional)" with a live preview ("SUBSTATION-PSA-0001 · PSA Cabinet - 001 ·
      PSA1"). **Owner:** `ui-design` (`editing.md`), then `setup-design-basis`. **Done when**
      step 1 shows no `{n…}` until Naming is opened and writes the same values as today.
- [ ] **R11. The Documents register fits 1280 px.** (UI2 10, Q200 (6), C20) **D18 (a): three columns fold into a per-row disclosure.**
      M191: the register is 242 px wider than its box, so Approved, Used by and Remove are
      cut off. Critique: the placeholder reads "e.g. BOM shee", and the warning has no way
      to confirm all dates at once. **Owner:** `setup-design-basis`. **Done when** every
      column and *Remove* can be reached at 1280 px, and one action confirms all the assumed
      dates of a register.
- [ ] **R12. One button style in the Checks action column.** (UI2 11, C17) Lead: *Go to the
      field* is an outlined button; *Accept…* and *Give a reason…* are ghost links beside it
      (`screens-verify.js:116-119`); the table's heading repeats the page's, "Checks"
      (`:69`). **Owner:** `ui-design` for the heading's word, then `issue-outputs`.
- [ ] **R13. The dark theme's link hover reaches 4.5:1.** (UI2 12, C18) Lead: `a:hover`
      takes `--color-action-hover` (`styles.css:23`), which is `#4866F6` on `#14263A` in the
      dark theme, 3.3:1 (`tokens.css:139`, `:177`). **Owner:** `ui-design` (the tokens in
      `docs/ui` and the app stay byte-identical), lead. **Done when** a test computes 4.5:1
      or more for a hovered link in both themes and the primary button's hover still passes.
- [ ] **R14. The three earlier focus cases.** (Q200 (5)) After a save on Loose material,
      after Confirm on the register, and after a refused *Add panel* press, the focus goes
      where R1 says. **Owner:** lead, `setup-design-basis`, `panel-layout`.

### Step 4. Minor (P3)

- [ ] **R15. Heading levels.** (UI2 13) Lead: Parts has no `<h2>`; its sections are `<h3>`
      (`screens-parts.js:416`, `:498`, `:535`, `:544`), and so are Build's
      (`screens-verify.js:208`, `:238`, `:299`). **Owner:** `parts-network`, `issue-outputs`.
- [ ] **R16. The last three rules under 12 px.** (UI2 14, V1, C21) `.dv-lib`, `.dv-rule` and
      `.dv-reason` go to 12 px, and the test
      `test_l1_1_text_on_the_board_and_the_front_view_is_12_px_or_more` covers them.
      **Owner:** lead.
- [ ] **R17. A space in the vendor-list empty state.** (UI2 15) Lead: "No vendor list
      yet.Add the client's…" (`screens-projects.js:342`). **Owner:** `setup-design-basis`.
- [ ] **R18. The page heading's focus ring fits the text.** (UI2 16) Lead: a screen change
      focuses the `<h1>` (`ui.js:246-248`) and the ring spans the page. **Owner:** lead.
- [ ] **R19. Duplicate buttons go.** (UI2 17) "Export project…" twice on Backup and share
      (`screens-projects.js:161`, `:651`); "Add from library…" twice on an empty Loose
      material; "Open Parts" twice in the panel editor (`screens-panel-editor.js:244`,
      `:309`); "Show on Panel layout" spelled out on every device row (`:313`). The row's
      action stays; only its repeated label goes. **Owner:** each screen's owner.
- [ ] **R20. Shorter page intros.** (UI2 18) Most pages open with two or three lines that
      restate the title; one sentence is enough. **Owner:** `ui-design` first.
- [ ] **R21. Rack and rail details.** (UI2 19) The dashed waist line crosses block labels;
      at 1280 × 720 the rail scrolls and its footer is cut. **Owner:** `panel-layout`; the
      rail: lead.
- [ ] **R22. Smaller consistency items.** (UI2 20) Empty states in three widths; two badges
      on a Library row; *Delete substation* does not say how many panels go; "Rev 00. Not
      issued yet." stands alone on Build; the *Save in* path is cut mid-string. **Owner:**
      `ui-design` first.

## 6. Carried over from v0.9.0

Small builds that `plan.md` already describes. Each is on its recommended answer.

| # | Work | From | Owner | Needs |
| --- | --- | --- | --- | --- |
| R23 | A mirror panel's "main MCB is set to 16 A … Remove the override" warning says where the value is set | Q199 (1) | lead (`checks.py`) | D20 (a); one message of the example's pinned check report changes |
| R24 | A mirror's Document tab and identity fields can be edited | Q199 (2) | `panel-detailing` | |
| R25 | The ↺ on a generated panel's "This panel only" view of a shared override opens the shared scope | Q199 (3) | `panel-detailing` | |
| R26 | Q199's open ends: `di_capacity` can point at a mirror's *Add device*, which a mirror lacks; a reason saved on a mirror replaces the mirrored panel's reasons | Q199 | lead, `panel-detailing` | |
| R27 | An "Open in Library" button on the fibre-core Skipped row | Q200 (2) | `issue-outputs` | |
| R28 | A mirror's "Clear for this panel" goes through the save bar | Q200 (3) | `panel-detailing` | |
| R29 | The drag line and the "Pinned …" toast name a panel by its cabinet name | Q200 (4) | `panel-layout` | |
| R30 | The Words tab's "Mirror" line says its options follow too | Q200 (7) | lead (`keys.js`) | |
| R31 | The Keys dialog lists its groups in a fixed order | Q200 (8) | lead (`keys.js`) | |
| R32 | The picker's "No library is installed" state, designed and not built | `docs/ui/README.md` | lead (`picker.js`) | |
| R33 | Home and End in tab lists, designed and not built | `docs/ui/README.md` | lead | |

Q200 (5) is R1 and R14, and Q200 (6) is R11.

## 7. Library and Later

### Library

| Work | From | Owner | Needs |
| --- | --- | --- | --- |
| A smoke detector part and its catalogue role. None could be sourced (the Rittal one is fed from a CMC III unit), so `smoke_detector` is unset and a "supplied" detector is refused (V2) | Q119 (2) | `device-research`, then `library-parts` | Ali choosing Q119 (2) (b): a standalone 24 V DC detector is researched |
| The door switch role, left unset because the example's lamp includes its switch | Q138 (1) | `library-parts` | Ali |
| 8 of the 22 new-class records are not parts yet | Q159 | `device-research`, `library-parts` | the maker's figures; Ali for Q159's choices |

### Later

Unchanged from the gap-closure list, section 6, but for L10.

| # | Work | Needs |
| --- | --- | --- |
| L2 | Remove or keep the unused endpoints and test-only helpers. `set_generated_document` and `panel_options` are still defined with no caller in the UI | a line from Ali |
| L3 | Time sync, serial ports and protocols on library parts, with checks | D13, an ADR, research |
| L4 | A project-wide Summary BOM and CSV | D14 |
| L5 | Site temperature in the design basis with a check; a power allocation check | D15 |
| L6 | A `fits` field in place of the make comparison between an SFP and its host | an ADR |
| L7 | One meaning for a tier, or explicit figures in its place | Ali |
| L8 | A place in the model for the DC/DC converter or inverter a 24 V or 230 V part needs | an ADR |
| L9 | One way to say how sure a figure is | |
| L10 | **Mostly done on 2026-12-01 (D22 (a)).** Removed: 55 of the 109 worktrees; deleted: 252 of the 262 remote branches and 218 local branches. Each was the unchanged head of a merged PR, or had no commit of its own. Left: 50 worktrees locked by a Claude session that is still open on the PC, with their 50 local branches; 4 worktrees whose branch has no PR (`feat/m96-ports-tab`, `feat/m96-parts-needs`, `feat/m96-cable-cords`, `data/research-open-ends`); the local branches `wip/m176-fibre-cores` (no PR) and `feat/m93-retire-duplicates` (PR closed, not merged); 10 remote branches (5 with no PR, 3 that moved after their merge, 2 whose PR was closed unmerged) | the 50 locked worktrees go once that session is closed; Ali says what to do with the branches that have no merged PR |
| L12 | The earlier open questions: Q11, Q23, Q51, Q55 | Ali |

## 8. Ali's PC: one checklist

No test and no headless run covers these. The PC the CLI runs on has no installed app, and
its library store holds psa-devices 1.15.0 (seen on 2026-12-01; `CHECKPOINT.md` said the same
on 2026-11-11), so they are done wherever Ali installs the app. Each merged PR's body lists
finer checks for its own change.

- [ ] Install `bomgen-setup-0.9.0.exe` from the
      [release](https://github.com/alialyami90/BOM-generator/releases/tag/v0.9.0). No release
      has been seen in its own window (WebView2).
- [ ] Library › import the release's `default.bomlib` (psa-devices 1.31.0). An upgrade keeps
      the installed library, so none of the library work shows until this is done.
- [ ] Open a project and walk the rail once: every screen loads.
- [ ] G5: on Settings type in a field and press Tab. The focus should land on the next field.
- [ ] G7: at 125 %, 150 % and 175 % Windows scaling every control can be reached.
- [ ] Build › *Export PDF…* › *Use Excel*, once.
- [ ] Q11: in Excel's Print Preview, does the header of Power Consumption and Heat
      Dissipation overlap the table?
- [ ] Drag and drop with a mouse on the Panels board and on Panel layout.
- [ ] Loose material: click Save straight after typing (the fault of v0.8.0, fixed in M186).
- [ ] Narrator, or another screen reader, on Checks and Build. No review has used one.

## 9. Noted in critique 2, not in its to-do

These are in its persona notes only. They are listed so they are not lost; none is planned.

- Workbook preview has 76 tab stops.
- Warnings are accepted one at a time.
- After an issue the only sign of success in the app is a toast; the workbook opens in Excel
  with no summary of what was issued. R2 covers the result's place, not this.
- One build took over 22 s in the critique's harness. That may be the harness's bridge, so
  the critique does not call it a finding.

## 10. Where every source item went

| UI2 | Title | Here | | Source | Here |
| --- | --- | --- | --- | --- | --- |
| 1 | Show the build result, and keep focus | R2 | | Q199 (1) | R23, D20 |
| 2 | Restate what is being issued in the issue dialog | R3 | | Q199 (2) | R24 |
| 3 | Count one thing in one unit | R5, D16 | | Q199 (3) | R25 |
| 4 | Put the rack first on Panels and Panel layout | R6, D19 | | Q199 open ends | R26 |
| 5 | Ctrl+S with an invalid field must say so | R4 | | Q200 (1) | answered (Q195) |
| 6 | The tab focus ring is clipped | R7 | | Q200 (2) | R27 |
| 7 | "Unsaved changes" spills out of the status bar | R8 | | Q200 (3) | R28 |
| 8 | A shorter route to the work | R9, D17 | | Q200 (4) | R29 |
| 9 | Hide template syntax in New substation | R10 | | Q200 (5) | R1, R14 |
| 10 | The Documents register fits 1280 px | R11, D18 | | Q200 (6) | R11, D18 |
| 11 | One button style in the Checks action column | R12 | | Q200 (7) | R30 |
| 12 | Dark-theme link hover at 4.5:1 | R13 | | Q200 (8) | R31 |
| 13 | Heading levels | R15 | | Designed, not built | R32, R33 |
| 14 | `.dv-rule` at 12 px | R16 | | V1 | R16 |
| 15 | A space in the vendor-list empty state | R17 | | V2 | section 7 |
| 16 | The page-heading focus ring fits the text | R18 | | V3 | section 8 |
| 17 | Remove duplicate buttons | R19 | | V4 | this list's PR |
| 18 | Shorter page intros | R20 | | V5 | L10, D22 |
| 19 | Rack and rail details | R21 | | `library_list.py` | D21 |
| 20 | Smaller consistency items | R22 | | L2 to L10, L12 | section 7 |

## 11. Not checked

- **The lead saw no screen.** The proofs marked "lead" are read from the code. Critique 2
  drove the real UI in headless Edge on a copy of Ali's workspace. Neither covered the
  WebView2 window, Windows scaling, a screen reader or drag and drop (section 8).
- **Critique 2's items 4, 7, 10 and 17 to 20** are taken as written, with the code lines the
  lead could find. The others the lead confirmed in the code.
- **Of the first critique's 46 items**, critique 2 confirmed 1 to 4, 7 and 10 on screen and 6
  by code, found 8, 23 and 35 partly closed (R2 and R4, R13, R16), and did not check the
  rest one by one.
- **The first full test run of the re-check hung** with no output and was stopped; the second
  passed. Another session was driving Edge and Excel on the PC at the time. The cause is not
  known.
- **No fix in this list was tried.** "Done when" says what to test, not what was tested.
- **Owners** follow `CLAUDE.md` "Agents" and the agent files; an agent may report that a file
  belongs to another area.
