# CHECKPOINT

A dated log of where the project stood, newest first. Add a new entry at the top whenever work stops;
keep it short and point at [STATE.md](STATE.md) and [NEXT.md](NEXT.md) for detail.

## 2026-12-01, second entry: Ali's answers D16 to D22; worktrees and merged branches cleared (Lead)

- **Base:** main at `637623c` (#580, the open-items list). No code changed.
- **Ali answered seven questions by the question dialog, the recommended option each time:**
  every count on a screen counts checks (Q174 changed); a Home row gets an *Open* button
  (Q201); the register's Prepared, Checked and Approved fold (Q200 (6)); one pointer to the
  keys above the racks and a folded trial box (Q202); a mirror's warning says where its
  value is set (Q199 (1)); `app/library_list.py` goes into `library-parts`' agent file
  (Q203, done in this PR on his word); clear the worktrees and merged branches (Q204).
- **Cleared:** 55 of 109 agent worktrees, 252 of 262 remote branches, 218 local branches.
  Each was checked against its PR first: the branch tip is the merged PR's head commit, or
  the branch has no commit of its own. Nothing was forced.
- **Left:** 50 worktrees locked by a Claude session still open on the PC (pid 15288,
  started 2026-11-27); 4 worktrees and 6 local branches with no merged PR; 10 remote
  branches (open-items L10 names them).
- **Open PRs:** none after this one. **Running:** no agent. Nothing of the list is dispatched;
  no item waits for a decision.
- **Next numbers:** ADR 0048; Q205; M192.

## 2026-12-01: v0.9.0 checked again; UI critique 2 folded into one open-items list (Lead)

- **Base:** main at `670d3a6`, v0.9.0. No code changed.
- **Re-check on Ali's PC:** the whole gate, 5555 passed, 7 skipped; ruff, the format check and
  mypy clean. All 80 PRs the gap-closure list cites are merged. The audit's failing inputs
  were run again on the shipped library and are refused or flagged (G1, G12 to G16, G19).
- **UI critique 2** ([Claude Doc](https://claude.ai/artifact/9263g7mKmMCXJxUpHzowwu), made in
  another session with the impeccable skill): 29/40, up from 24/40; 20 to-do items. Ali chose
  the issuing moment first, then the rest.
- **The one list now:**
  [`2026-12-01-open-items`](../superpowers/plans/2026-12-01-open-items.md): R1 to R33, the
  library's open ends, L2 to L10 and L12, one checklist for Ali's PC, decisions D16 to D22.
  The gap-closure list is marked closed.
- **Found:** three rules still at 11.5 px (R16); a "supplied" smoke detector still cannot be
  built (Q119 (2)); the main checkout on Ali's PC was 134 commits behind `origin/main`.
- **Corrected:** the next free numbers in NEXT.md and STATE.md; Q110 to Q113 in `plan.md`,
  which said "nothing changed" though each was built on (a); NEXT.md's audit paragraph.
- **Open PRs:** none after this one. **Running:** no agent. Nothing of the list is dispatched.
- **Next numbers:** ADR 0048; Q201; M192.

## 2026-11-29, thirteenth entry: v0.9.0 released (Lead)

- **Base:** main at `b3039cd`, tag `v0.9.0`.
- **Merged since the last entry:** #577 (the changelog section, Ali's answers, the agent file
  line), #578 (the bump).
- **The bump's branch before it merged:** the whole gate, 5555 passed, 7 skipped; ruff, the format check and mypy clean.
- **Release:** the run of `release.yml` on `b3039cd` passed; https://github.com/alialyami90/BOM-generator/releases/tag/v0.9.0 has `bomgen-setup-0.9.0.exe`
  and `default.bomlib`; the tag is on the merge commit.
- **Open PRs:** none. **Running:** no agent.
- **Next numbers:** ADR 0048; Q201; M192.
- **Next:** NEXT.md "Start here": what is left needs Ali.

## 2026-11-29, twelfth entry: Ali's fourth round of answers; v0.9.0 is next (Lead)

- **Ali answered four questions by the question dialog, the recommended option each time:**
  release v0.9.0 now; Q171 (1) (a), a selected unit has no side bar; Q186 (3) (a),
  `app/library_detail.py` goes into `library-parts`' agent file (done in this PR, on his
  word); Q195 (a), the group "As ordered on Parts" stays first in the picker.
- **Merged since the last entry:** #575 (M191, `docs/ui` third pass), #576 (docs batch 17).
- **Noticed, not changed:** `app/library_list.py` (M166) is in no agent file either; only
  the module Ali was asked about was added.
- **Next:** the bump to 0.9.0, the release's check, the notes after it.

## 2026-11-29, eleventh entry: the second wave after v0.8.0 is merged (Lead)

- **Base:** main at `f163bfa`; v0.8.0 is `fbd76b8`.
- **Merged since the last entry:** #564 (the lead's fix of `round_trip.set_comment`), #565 (docs
  batch 15), #566 (M186, Loose material's lost click and Tab), #567 (M185, the register's *Add*
  and the page's width), #568 (M183, the parts as ordered in the picker; `picker.js`), #569
  (M184, "In use" across projects; Successor), #570 (M187, Loose material on the picker), #571
  (M190, the row menu's keys), #572 (M188, *Add hand-written panel* on the picker), #573
  (M189, a mirror panel's options).
- **Main now:** the whole gate, 5555 passed, 7 skipped; ruff, the format check and mypy clean.
- **Found by the lead in Edge and fixed:** on v0.8.0's Loose material a click on Save straight
  after typing did nothing and Tab dropped the focus (M186; seen failing on main, then
  passing). **Found by an agent and fixed by the lead on review:** the Documents page scrolled
  sideways at 960 px (1153 px wide before, 960 px after).
- **Seen in Edge by the lead, on each merged branch:** the register's *Add* at 1280 and 960 px;
  the as-ordered part first in the panel editor's and Spares' pickers and absent from a Parts
  row's; the Library's Start from through `picker.js`; the "In use" banner, delete warning and
  *Show where* for a part only another project uses; Successor and its refusal; Loose
  material's *Add from library…* from the dialog to the saved file; the row menu's keys; *Add a
  hand-written panel* by keyboard with an as-ordered first device in the panel file; the
  mirror panel's Options and Terminals tabs (the agent's walk, run again).
- **Changed on review:** M183 (the two screens' loader, tests first), M184 (a test's script
  list after the picker's move; a docstring), M185 (the stylesheet fix and its test).
- **Open PRs:** none. **Running:** `ui-design` on M191 (merged since as #575; its questions
  are Q200).
- **Next numbers:** ADR 0048; Q201; M192.
- **Next:** NEXT.md "Start here".

## 2026-11-29, tenth entry: the follow-ups of v0.8.0 are merged (Lead)

- **Base:** main at `a8b04bc`; v0.8.0 is `fbd76b8`.
- **Merged since the last entry:** #557 (M179, `docs/ui` second pass), #558 (M182, Build's
  assumed clause, Spares on the picker, the check-name test), #559 (M180, *Start the next
  revision* on Project › Documents), #560 (M181, the panel editor), #561 (M176, the fibre-core
  check and four Parts follow-ups), #562 (M177, the racks), #563 (M178, the Library).
- **Main now:** the whole gate, 5520 passed, 7 skipped; ruff, the format check and mypy clean.
- **Seen in Edge by the lead, on each merged branch:** Build's and the register band's *Start
  the next revision…* (start, Undo, Esc); the racks' Keys line (three lines, 68 px) and a
  drag on the board with its captions and the Move… dialog; *Add device…* by keyboard and the
  heater stop cleared by a typed rating; the setup card's step, the supply mark, the landing
  from *Where used* and the fibre-core row on Checks; the Library's Start from and a
  Housekeeping role by keyboard. **Seen by the agents only:** M182's Build clause and Spares
  picker, the stray strip overrides, a drag on Panel layout, Health's obsolete line, the CSV
  preview.
- **Changed on review:** M180 (`App.nextRevision(sub, after)` in `screens-verify.js`, from the
  agent's exact lines); M176 (the check's name in `CHECKS`); M177 (sent back: the Keys line was
  four lines; a short form per registered row); M181 (the lead accepted one word in
  `models/calc.py`).
- **Found on review:** the picker does not offer derived parts, which the panel editor's and
  Spares' old lists did (Q188 (1)); M183 is dispatched for it.
- **Open PRs:** #564 (the lead's fix of `round_trip.set_comment`). **Running:** `parts-network`
  on M183, `library-parts` on M184, `setup-design-basis` on M185.
- **Next numbers:** ADR 0048; Q195; M186.
- **Next:** NEXT.md "Start here".

## 2026-11-29, ninth entry: v0.8.0 released (Lead)

- **Base:** main at `fbd76b8`, tag `v0.8.0`.
- **Merged since the last entry:** #551 (docs batch 14), #553 (M175, the spare families on
  Settings; the Spares page reads its list again after a save), #552 (M174, a note alone is a
  change, ADR 0037 amended; the device editor keeps Tab and a click on Save), #554 (the
  changelog section), #555 (the bump).
- **Main before the bump (`a04205e`):** the whole gate: 5459 passed, 7 skipped; ruff, the format
  check and mypy clean; the walk over every screen in Edge with no error.
- **Release:** the run of `release.yml` on `fbd76b8` passed its three jobs; https://github.com/alialyami90/BOM-generator/releases/tag/v0.8.0 has
  `bomgen-setup-0.8.0.exe` and `default.bomlib`; the tag is on the merge commit.
- **Seen in Edge by the lead, on the final code:** Tab through changed fields of the device
  editor and a click on *Save device* right after typing. **Not seen in Edge by anyone:** the
  Spares page updating after a save on Settings (a test that failed before the fix holds it).
- **Changed on review:** M174 (the editor onto the shell's `renderSoon`, so a click on Save is
  not lost) and M175 (the Spares re-read).
- **Open PRs:** none. **Running:** no agent.
- **Next numbers:** ADR 0048; Q187; M176.
- **Next:** NEXT.md "Start here": the follow-ups, and Ali's checks on his PC.

## 2026-11-29, eighth entry: the seven designs are in; v0.8.0 is next (Lead)

- **Base:** main after #545.
- **Ali answered four more questions:** accept ADR 0046 and merge #544; accept ADR 0047 as
  drafted and merge #545; apply a change set whose only edit is a note (ADR 0037 amended);
  release v0.8.0 after this round.
- **Merged since the last entry:** #547 (docs batch 13), #548 (M168, the part picker), #549
  (M173, `docs/ui`), #544 (M163, ADR 0046 Accepted), #550 (M168, the Library detail pane and
  where used), #545 (M171, ADR 0047 Accepted).
- **Main after #546 (`d6e687d`):** the whole gate: 5351 passed, 7 skipped; ruff, the format
  check and mypy clean; the walk over every screen in Edge with no error. The five merges since
  each passed CI's whole suite on Linux and Windows; the whole gate on main is run again before
  the release.
- **Seen in Edge by the lead, on the merged branches:** the part picker by keyboard; the Library
  detail pane and its *Where used* toggle; the two-step New substation dialog with Settings.
  The spares lines were seen by their agent only.
- **Running:** `library-parts` on M174, `setup-design-basis` on M175.
- **Next numbers:** ADR 0048; Q187; M176.
- **Next:** NEXT.md "Start here": merge M174 and M175, then the release.

## 2026-11-29, seventh entry: the build round is in but for two drafts (Lead)

- **Base:** main after #546.
- **Merged since the last entry:** #536 (docs batch 12), #537 (M169, the Keys and words dialog),
  #538 and #543 (M172, the engine's stops), #539 (M166, the Library list), #540 (M170, *Start
  the next revision*), #541 (M165, the Parts rows), #542 (M164, one rack), #546 (M167, the
  device editor's fields).
- **Drafts for Ali:** #544 (M163, ADR 0046 Proposed) and #545 (M171, ADR 0047 Proposed).
- **Each merged PR:** the agent's whole gate, then on the merged branch ruff, the format check,
  mypy and its area's tests through `integrate.sh`, then CI's whole suite on Linux and Windows
  and the installer build. The whole suite has not been run on main itself after the last
  merge; do that and the walk over every screen in Edge before the next release.
- **Seen in Edge by the lead, on the merged branches:** the Keys and words dialog (both themes,
  960 x 540), the Library list with its filters, the Parts rows, both rack screens with their
  keys, the two-step New substation dialog with Settings. *Start the next revision*, the spares
  lines, the device editor's fields and the stops were seen by their agents only.
- **Sent back on review:** M163 (the Assumed badge and Confirm were inside the field's label)
  and M172 (two stops named no cabinet; one offered a fix in a field the editor hides).
- **Running:** `parts-network` on M168 (the picker), `ui-design` on M173.
- **Next numbers:** ADR 0048; Q184; M174.
- **Next:** NEXT.md "Start here".

## 2026-11-29, sixth entry: the build of the designs is dispatched (Lead)

- **Base:** main at `f61f23f` (#534).
- **Ali answered four more questions:** accept ADR 0045 and merge #534; build all seven designs
  as designed; D2 (a) with *Start the next revision*; D12 (a) with an ADR.
- **Merged since the last entry:** #535 (docs batch 11), #534 (M162, ADR 0045 accepted; CI green
  on Linux and Windows, the installer built).
- **Running:** five agents, one milestone each: M163 `setup-design-basis` on
  `feat/m163-new-substation-design-basis`, M164 `panel-layout` on `feat/m164-one-rack-component`,
  M165 `parts-network` on `feat/m165-parts-focused-row`, M166 `library-parts` on
  `feat/m166-library-list-search-filters`, M170 `issue-outputs` on
  `feat/m170-start-the-next-revision`. None is pushed; each reports to the lead.
- **Open PRs:** none but this docs batch.
- **Next numbers:** ADR 0046 (M163, if it needs one), ADR 0047 (M171); Q176; M173.
- **Next:** NEXT.md "Start here".

## 2026-11-29, fifth entry: the draft of the check messages is up (Lead)

- **Base:** main after #533.
- **Merged since the last entry:** #532 (the after-release notes) and #533, which fixes it: #532
  wrote the library's version into the README, `test_packaging` forbids that, and a docs-only PR
  skips the tests. v0.7.0 was built from the commit before, where the whole suite passed.
- **Open:** draft #534 (M162, ADR 0045 Proposed), waiting for Ali (Q175).
- **Main after #533:** `tests/unit/test_packaging.py` 25 passed. The whole suite ran on #534's
  branch, which holds main: 5205 passed and that one README failure, before #533 was merged in;
  after it, lint and types clean and the golden, engine, app and packaging tests 1949 passed.
- **Seen in Edge:** #534's Checks rows on the example, default view and Passed.
- **Running:** no agent. **Next numbers:** ADR 0046, Q176, M163.
- **Next:** NEXT.md "Start here": everything left waits for Ali.

## 2026-11-29, fourth entry: v0.7.0 released (Lead)

- **Base:** main at `f8af61b`, tag `v0.7.0`.
- **Ali answered four questions** (the question dialog): accept ADR 0044 and merge G13; N14 with
  the warning (Q151 (a)); draft the reworded check messages for his review; release after G13
  and N14.
- **Merged since the last entry:** #529 (docs batch 9), #475 (G13: brought onto main, three
  checks not four, the app counts the checks an item stands for), #495 (N14: the warning, the
  roles named in the example and the shipped library, psa-devices 1.31.0), #530 (the changelog
  section), #531 (the bump).
- **Main before the bump (740783d):** the whole gate: 5197 passed, 7 skipped; ruff, the format
  check and mypy clean; the walk over all twelve screens in Edge with no error.
- **Release:** the run of `release.yml` on `f8af61b` passed its three jobs; https://github.com/alialyami90/BOM-generator/releases/tag/v0.7.0 has
  `bomgen-setup-0.7.0.exe` (38.3 MB) and `default.bomlib`; the tag is on the merge commit.
- **Seen in Edge:** G13 on the example (Partly checked, the Skipped row, its button landing on
  Settings › Design basis); N14's two warnings on a project whose library names no role.
- **Open PRs:** none. **Running:** no agent.
- **Next:** NEXT.md "Start here": M162, the draft of the reworded check messages.

## 2026-11-29, third entry: the polish list is done; the next step is Ali's (Lead)

- **Base:** main after #528.
- **Merged since the last entry:** #522 (docs batch 8), #523 (M161: the toasts' lane, two icons,
  the logo), #524 (M160: the panel editor's banner and button name), #525 (L11: the PDF fix),
  #526 (M157: one row menu), #527 (M159: selection against focus), #528 (M158: the loader's
  reference messages).
- **Open:** drafts #475 (G13) and #495 (N14), both waiting for Ali; the ninth docs batch with
  this entry.
- **Main after #528:** the whole gate: 5170 passed, 7 skipped; ruff, the format check and mypy clean; the walk
  over all twelve screens in Edge with no JavaScript error and no page stuck or failed.
- **Seen in Edge:** M161 (the logo, the icons, four toasts leaving three and the page's end
  scrolling clear); M157 with real keys and clicks on both screens.
- **Changed on review:** M158 was sent back for two messages that said their panel and field
  twice and for the loader's own old texts, and the lead added the labels of the three
  housekeeping parts; #526 failed on Linux only, where a test's output over 64 KB was cut.
- **Running when written:** no agent.
- **Next:** NEXT.md "Start here": Ali's decisions.

## 2026-11-29, second entry: the last round that does not need Ali (Lead)

- **Base:** main after #521.
- **Merged since the last entry:** #514 (docs batch 7), #515 (M156, a model error in words), #516
  (M147, the panel editor's names), #517 (M154, the design pages follow the build), #518 (M151,
  one wording for an engine stop), #519 (M152, the rack screens' leftovers), #520 (M155, no
  inline styles on Home, Project and Settings), #521 (M153, psa-devices 1.30.0: a KVM part, a
  third console, the Cisco supply code).
- **Open:** drafts #475 (G13) and #495 (N14), both waiting for Ali; the eighth docs batch with
  this entry.
- **Main after #521:** the whole gate, 5101 passed (ruff, the format check and mypy clean), and
  the walk over all twelve screens in Edge with no JavaScript error and no page stuck or failed.
- **Went wrong and was fixed:** #509 failed the type check after a clean merge of main (an import
  M143 had added); #515 was pushed with a line the linter refuses and fixed before CI ended; an
  installer job hung on two PRs and `gh pr update-branch` started fresh runs; an agent's cleanup
  stopped the lead's harness servers (they are restarted on demand).
- **Running when written:** no agent.
- **Next:** NEXT.md "Start here".

## 2026-11-29: the polish list but for the lead's last rows; N13 and N18 merged (Lead)

- **Base:** main after #513.
- **Merged since the last entry:** #504 (M105, psa-devices 1.29.0: 14 new parts), #505 (M141),
  #506 (docs batch 6), #507 (M143), #508 (M145, the lead's shell rows), #509 (M146,
  `engine/names.py`), #510 (finding 38), #511 (M149, N13), #512 (M148), #513 (M150).
- **Open:** drafts #475 (G13) and #495 (N14), both waiting for Ali; the seventh docs batch with
  this entry.
- **Main after #507:** the whole gate, 4985 passed. **Seen in Edge:** a walk over all twelve
  screens on main with M145, no JavaScript error, no stuck "Reading…", no failure block; the
  shell rows of M145.
- **Changed on review:** M143 kept the engine's own sentence on the page (the agent had moved it
  behind *Copy details*); #509 needed an import fixed after main's M143 used a name M146 moved
  (the type check caught it in CI).
- **Running when written:** no agent.
- **Next:** NEXT.md "Start here".

## 2026-11-28, last entry of the day: M133 and N4 merged; the names on the rack screens (Lead)

- **Base:** main after #503.
- **Merged since the late-night entry:** #497 (docs batch 5), #498 (M133: a label, a place and a
  panel name on every problem and check; Checks as one table), #499 (M138, N4: the device records
  parsed once), #500 (M139: "(2 of 3)", the waist mark), #501 (M144: the lead's Loose material
  rows), #502 (M140: the designs of N2, N12 and the keys and words dialog), #503 (M142: the
  Reason dialog, a branch MCB's label, the hand-written banner).
- **Open:** drafts #475 (G13) and #495 (N14), both waiting for Ali; the sixth docs batch with
  this entry.
- **Seen in Edge:** M133's Checks table before and after its fix; the Loose material page (names
  first, the column widths of the old inline styles, no `style` attribute left).
- **Changed on review:** M133 was sent back for the lost key, file and line of a mistyped key;
  M142's branch label got the breaker's tag back. Both came from the same trap: a row that prints
  a label does not print its subject.
- **Running when written:** M141, M143 and M105 (NEXT.md "In work").
- **Next:** NEXT.md "Start here".

## 2026-11-28, late night: G9 complete; N1, N16 and the designs of N19 merged (Lead)

- **Base:** main after #496.
- **Merged since the night entry:** #489 (docs batch 4), #490 (M101, psa-devices 1.28.0), #491
  (the five MCB codes confirmed), #492 (G9's lists), #493 (M136, the board's keys and delete),
  #494 (M135, the design of N19 and four rulings), #496 (M137, the shell's part of N16, by the
  lead).
- **Open:** draft #475 (G13) and draft #495 (N14), both waiting for Ali; M133's branch, in its
  last test run; the fifth docs batch with this entry.
- **Seen in Edge:** M137 (the theme following Windows and kept across a reload, the hover
  contrast, the line under the switcher, the title and the heading's focus across the data
  arriving, a failed load still taking the focus); M133's Checks table, where a mistyped key had
  lost its key, file and line, and after the fix reads "substation.yaml, line 142" and
  "not_a_field: unknown key (check spelling)".
- **Running when written:** M138, M139 and M140 (NEXT.md "In work").
- **Next:** NEXT.md "Start here".

## 2026-11-28, night: G9 merged, 19 of 20 must-do items; the next six tasks dispatched (Lead)

- **Base:** main after #488.
- **Merged since the evening entry:** #481 (docs batch 3), #482 (main was red on one test: the G16
  test read the shipped library, to which M103 had just added SEL SFPs), #483 (psa-devices
  1.27.0), #484 (N6, M129), #485 (M130), #486 (M131), #487 (G9, M114: the shell, Checks and
  Build), #488 (M132).
- **Seen in Edge for G9**, with a scratch copy of the example: "Ready · 4 warnings" on open; a
  save made on Parts ran `file_stamps` and `run_checks` and did not redraw the page; the window
  away, `substation.yaml` broken on disk, the window back: "1 error" and "Blocked", the toast
  "substation.yaml changed on disk. Reloaded.", the located problem on Checks and Build's buttons
  disabled; mended the same way: back to Ready. The disk check needs a `blur` before the `focus`.
- **Open:** draft #475 (G13, waits for Ali); the fourth docs batch with this entry.
- **Running when written:** see NEXT.md "In work".
- **Next:** NEXT.md "Start here".

## 2026-11-28, evening: the gap closure's must-do list, 18 of 20 merged (Lead)

- **Base:** main after #480. Ali said "Start work on NEXT.md points" and "I want everything to be
  closed"; the lead ran the nine agents in worktrees all day and integrated their branches.
- **Merged (#445 to #480):** step 0 but for the release (answers recorded, drafts #427, #434,
  #430, M88, Q98 and Q99 with ADR 0043, Q101, Q106, Q107, Q109); must-do G1 to G8, G10 to G12,
  G14 to G20 (M106 to M113, M115 to M117, M119 to M124; G19 is M102 and M103); N3, N5, N7; the
  M104 records in two runs; the designs of N8, N9 and N10 (#470); the polish fix list (#479).
  psa-devices went 1.22.0 to 1.26.0 and its version now lives in `data/library/VERSION`.
- **Open:** draft #475 (G13, ADR 0044 Proposed, the golden check count: waits for Ali); #481
  (docs batch 3 with this entry).
- **Running when written:** G9 (`issue-outputs`), psa-devices 1.27.0 (`library-parts`), N6
  (`setup-design-basis`), the polish rows M130 to M132 (`parts-network`, `panel-detailing`,
  `panel-layout`).
- **Seen on screen:** G5, G7 and G2 in Edge through a scratch harness (LESSONS section 1).
  Nothing was seen in the installed WebView2 window; every merged PR lists its check for Ali.
- **Went wrong and was fixed:** main was red for one test after #455 and #460 merged minutes
  apart (#466); two pushes went out with a failing test or lint line because the result was
  piped into `tail` (LESSONS section 1).
- **Next:** NEXT.md "Start here".

## 2026-11-28: the gap-closure list, audit and UI critique folded into one (Lead)

- **Base:** main at `685f891`. Ali asked to read the UI critique made with the impeccable skill,
  check it against the audit's actions, and put every must-do action of both in one document.
  No code changed.
- **Written:** `docs/superpowers/plans/2026-11-28-gap-closure.md`: 13 conflicts and their
  resolutions, 15 decisions for Ali, 20 must-do items (G1 to G20), 20 next, 12 later, and a
  table that places all 46 UI items and every audit and review finding.
- **The UI critique is a Claude Doc**, not a repo file
  (<https://claude.ai/artifact/1L2BJcDufh9zQxz3eKbJ5i>); the gap-closure list carries its 46
  titles. Ali's rule for it: nothing changes until he delegates.
- **Found on the way:** Ali answered the seven waiting items of 2026-11-21 in another session on
  2026-11-27, all on the recommended option, and nothing recorded them. They are listed in
  NEXT.md and in the list's step 0. Three of them changed the library expansion plan (make
  `Siemens`, retired duplicates, a rack-mount monitor under `console`), which is amended.
- **Measured for the list:** `run_checks` takes 0.018 s on the example and 0.031 s with 400
  IEDs, so the checks can run again after every save.

## 2026-11-27: deep audit, workflow review and the library expansion plan (Lead)

- **Base:** main at `92a0115`. Ali asked for a deep audit of the code, the documents and the
  library, with proof, and a task for the library builder. No code changed.
- **Written:** `docs/superpowers/specs/2026-11-27-repo-audit.md` (the lead),
  `…/2026-11-27-workflow-review-after-v0.6.md` (`bom-workflow-reviewer`),
  `docs/superpowers/plans/2026-11-27-library-expansion.md` (M101–M105 for `device-research` and
  `library-parts`), `plan.md` "M101–M105" and Q110–Q113.
- **Found, each reproduced on a copy of `examples/` with the shipped library:** an MCB rating
  the set lacks passes `validate`, crashes `build` and locks the panel editor, Checks, Preview
  and Spares; a 6 A DC main over a 6 A branch passes `dc_main`; a 24 V part on the 125 V bus
  warns at most; a SEL switch gets RUGGEDCOM SFPs; the vendor-list and state checks see 21 of 51
  BOM parts; heater, hygrostat and supplied smoke detector stop the build; a 13 A socket cannot
  be built; libyaml is installed and unused (0.71 s against 0.084 s); the Library calls parse the
  device database every time (0.45 s each).
- **Gate:** `pytest -x` exited 0 on Ali's PC (run with `-qq`, so no count); ruff and mypy not
  run.
- **Not done:** no fix, no dispatch, nothing seen on screen.
- **Next:** Ali picks from the audit's section 5 and answers Q110–Q113 and the review's eight
  questions; M101 and M102 can start on the defaults.

## 2026-11-21, night: everything without a decision merged; four items wait for Ali (Lead)

- **Base:** main after the RedBox research PR and this docs PR. Ali asked to keep going until
  all pending work was done while he slept.
- **Merged:** M96 one port plan per row (#425, five agents' halves and the loader), M92 in part
  (#426), M93 research and fixes (#424, #428), M100 external links (#431), Library detail tags
  (#432), design docs (#433), finding 30 (#435, #437), finding 31 (#436), the socket pick list
  (#438), the RedBox and media converter (#439, #440, #441). psa-devices 1.22.0.
- **Waiting for Ali:** ADR 0041 (M88); drafts #427 (M94, R5), #430 (M93 retirement, ADR 0037,
  Q80; renumber to psa-devices 1.23.0), #434 (PDF logo, ADR 0039); Q98, Q99, Q101; the
  recommended answers built for Q95–Q97, Q100, Q103–Q105. NEXT §3 has the list.
- **Not done:** nothing seen on screen; no release (recommend v0.7.0 after the drafts).
- **Next:** Ali's cards (NEXT §3). Nothing else is waiting.

## 2026-11-21: ADR 0042 accepted, M99 built (Lead)

- **Base:** main after #420. **PR #421 (M99)**: Ali accepted ADR 0042; `automatic_sfp` takes the
  host make's lowest tier with `operating_temp_c.min` ≤ -40 °C, else the M97 rule. Cisco 1G SX
  moves from SFP-GE-S to GLC-SX-MM-RGD; golden values unchanged. Spec step 3 and ADR 0014 item 1
  amended. Local gate on the PC: 3698 passed, 7 skipped.
- **Not done:** nothing of M97 to M99 seen on screen; the three Siemens SFP ranges are still
  assumed from the family; Ali's PC checks (Use Excel, ALI-8, importing `default.bomlib`).
- **Next:** M96 (`panel-layout`, then `parts-network`'s half), M92 to M94, M88 after ADR 0041;
  a release of M97 to M99 when Ali wants one.

## 2026-11-19, paused: M97 and M98 on main; M99 waits for ADR 0042 (Lead)

- **Base:** main after #419. No open PR. `[Unreleased]` holds M97 and M98; psa-devices 1.19.0.
- **Done:** M97 (#417): with no SFP choice, a Cisco or Moxa switch takes its make's mid tier;
  ADR 0014 item 1 and spec step 3 amended. M98: `device-research` sourced a range for every SFP
  tier (#418); `library-parts` added `operating_temp_c` to parts, device-db tiers, the build,
  CSV and the device editor, with ADR 0042 (#419).
- **Found:** Cisco's "extended temperature" is -5 to 85 °C. SFP-GE-S, the Cisco 1G SX mid tier,
  is not a -40 °C part, and Cisco's low tiers are -5 to 85 °C, not commercial.
- **Ali's answers:** Q93 (a), then superseded by ADR 0042 (i) (a) `min` ≤ -40 °C; (ii) (a) a
  part with no figure does not count; Q94 (b); spec and ADR amended by dated note.
- **Not done:** ADR 0042 not yet marked Accepted; M99 not started; nothing of M97 or M98 seen
  on screen; the three Siemens SFP ranges are assumed from the family.
- **Next:** ask Ali to accept ADR 0042, then M99 (`parts-network`).

## 2026-11-19: v0.6.0 released (Lead)

- **Base:** main `ecef241` (#415). https://github.com/alialyami90/BOM-generator/releases/tag/v0.6.0
  with `bomgen-setup-0.6.0.exe` and `default.bomlib` (psa-devices 1.18.0). Changelog #414,
  handoff #412. Local gate on the PC before the bump: 3659 passed, 7 skipped.
- **Not done:** none of M82–M91 seen in the app window yet; that is Ali's check of v0.6.0, after
  importing its `default.bomlib` (an upgrade keeps the installed library).
- **Next:** M97 (`parts-network`, dispatched), then M96, M92 to M94, M88 after ADR 0041.

## 2026-11-19: M91 merged; Ali says release v0.6.0 now and answers Q83 (a) (Lead)

- **Base:** main `4bbd7ad` (#411). M91's CI had closed green; merged.
- **Ali's answers:** release now, with today's rule for Q83; Q83 itself (a), the
  extended-temperature SFP of the switch's own make, planned as M97 for after the release.
- **Next:** this docs PR, the changelog PR, the bump PR; then M97.

## 2026-11-11, end of day: M82 to M90 and M95 on main, M91 in PR #411; the release waits for Ali (Lead)

- **Base:** main `5306449` (#409) plus this docs PR. **Open: PR #411 (M91).** Its tests passed on
  Linux and on Windows (every step of both jobs ended in success), but GitHub had not closed the
  run when work stopped: the two jobs still read "in progress" and `ci-status` was queued, 35
  minutes after they finished. Not a fault of the change. Merge it first tomorrow; re-run the
  job if it is still stuck. No worktree is left on the PC.
- **Done today:** Ali's six points on v0.5.0 were traced, planned (M82 to M96) and, for most,
  fixed: M82 (#397), M83 (#399), M84 (#400), M85 (#398), M86 (#403), M87 (#408), M89 (#402,
  #404), M90 (#409), M91 (#411, open); and M95 (#405, #406, #407), which made the suite green
  on Windows and put it in CI. Ali answered Q75, Q82 and Q85, and Q78 in part.
- **Waiting on Ali:** the go-ahead for v0.6.0 (NEXT §3 "Next work": ask first, do not publish
  without it); Q83 (the SFP a Cisco or Moxa switch picks); the other open questions, each with
  a recommended answer that the code already follows.
- **Not done:** none of the fixes has been seen in the app window; that needs the release.
  M88 (ADR 0041 not written), M92, M93, M94 and M96 are planned and not started. `docs/ui/` still
  describes the old Parts rows, picker, Library table, Ports tab and Add a device (NEXT §8).
- **Next:** ask Ali about the release; if yes, the changelog PR and the bump PR; then M96.

## 2026-11-11: M86, M87, M89 and M95 on main; M90 in review (Lead)

- **Base:** main `3fff89d` (#408). Not released: `[Unreleased]` holds every entry since v0.5.0.
- **Done:** M89 the L2 link line only on networked rows, on Parts (#402, `parts-network`) and on
  Panels › Ports (#404, `panel-detailing`); M86 SFP rows on every switch row (#403); M87 a typed
  SFP quantity, counted from the panels the build uses (#408, three passes); M95 the suite green
  on Windows: twelve test faults (#405, the lead), two faults of the app (#406,
  `setup-design-basis`), the CI job `test-windows` (#407). M90 is PR #409. Ali answered Q85.
- **Found:** no SFP edit made on Parts ever reached a hand-written BOM (Q87); one stored spare
  gives different totals when a switch group is split over cabinets (Q85, shown per cabinet);
  replacing a project folder failed with Windows' own error whenever a file in it was open.
  Q86 to Q89 are new.
- **Not done:** none of the fixes has been seen in the app window. Q83 is unanswered. `docs/ui/`
  still describes the old Parts rows, picker, Library table and Ports tab (NEXT §8).
- **Next:** merge M90, then M91, then the release (changelog PR, then the bump PR).

## 2026-11-11: M82, M83, M84 and M85 on main (Lead)

- **Base:** main `609f924` (#400). Not released: `[Unreleased]` holds the four entries.
- **Done:** M82 the substation switch (#397, the lead); M85 SFP alternatives carry their speed
  and media, psa-devices 1.18.0 (#398, `library-parts`); M83 the part picker offers the parts
  that fit the row (#399, `parts-network`, with a level label added in review); M84 the Library
  list shows each device once (#400, `library-parts`). Each PR had green CI and a green "Build
  Windows installer"; the local gate on the PC showed only the 16 known Windows failures.
  Ali answered Q82: a part is named by its model only.
- **Found:** SFPs are counted twice when two rows share a part (M96); a Cisco or Moxa switch now
  picks its own make's low-tier SFP (Q83); two 100M "multimode" alternatives are single-mode
  (M93); M95's first pass leaves two app faults and a test-isolation gap. The library store on
  this PC holds psa-devices 1.15.0 and no installed app, so Ali tested v0.5.0 elsewhere.
- **Not done:** none of the four fixes has been seen in the app window. `docs/ui/` still
  describes the old picker and Library table (NEXT §8).
- **Next:** M89 (`parts-network`, in progress), then M86, M87, M90, M91, then a release.

## 2026-11-11: Ali's six points on v0.5.0 planned as M82–M94; first gate on Windows (Lead)

- **Base:** main `246eecb` (#394). Docs-only PR. No code change.
- **Done:** Ali's six points (the substation dropdown, the SFP quantity, alternatives in the
  lists, duplicates, SFPs on monitors and KVMs, other inconsistencies) were traced before they
  were planned: point 1 by the lead, the others by `parts-network` and `library-parts` as
  read-only investigations, the first dispatch of the new agents. The lead ran their main
  claims on a copy of `examples/` with the shipped library; all held. `backlog.md` "v0.6" has
  the points, `plan.md` "M82–M94" the thirteen milestones with their causes and owners, and
  plan §6 the questions Q74–Q81.
- **Found on the way:** the PC now has `.venv` and `gh`, so the gate ran on Windows for the first
  time: ruff and mypy pass, pytest has 16 failed, 3540 passed, 5 skipped. Planned as M95.
- **Not done:** no fix is written. Point 1's cause is from reading, not seen on screen (Q75).
  The double count under M83 and the placement under M94 are suspected, not run.
- **Ali's answers the same day:** the substation list stays open only while the button is held
  (fits M82's cause); the "duplicate" of point 4 is the role in a part's id, `SEL-2730M-EXT`,
  shown as its name; the SFPs on a monitor and a KVM are the L2 link line, and his KVM is not an
  IP KVM (M89, Q78). M83 and M84 now name a part by make and model (Q82).
- **Next:** M82, then M83 and M89; M95's possible app faults. Ali's answers to Q74 and Q76–Q82.

## 2026-11-10: agents and the CLI handoff in the repo, where work runs

- **Base:** main `d980714` (#393). Docs-only PR. No code change since v0.5.0.
- **Done:** `.claude/agents/`, `HANDOFF.md` and [CLI-HANDOFF.md](CLI-HANDOFF.md) are committed,
  so a cloud session sees them; until now they were only on Ali's PC. NEXT.md §1 "Where work
  runs" records the split: cloud sessions and GitHub Actions for the work, Ali's Windows PC for
  what needs Excel or a person at the screen. NEXT.md §3 no longer lists Q54 as open.
- **Agents revised (Ali, 2026-11-10):** the main session is the lead developer and
  orchestrator and the `lead` agent is gone (`CLAUDE.md` "Agents", with the rules for a
  dispatched agent). The agent files now list owned files, not finished milestones.
  `panel-notes` became `panel-detailing`; new are `panel-layout` (layout engine, Panels board,
  Device preview), `device-research` (sourced `data/device-db/` records) and `ui-design`
  (`docs/ui/`, audits). Agents commit only; the lead pushes, merges and writes these files and
  the changelog. Each agent file sets its model and effort (NEXT.md §1).
- **Not done:** the gate was not run on the PC (no `bomgen` install there yet).
  `README.md` Status still says v0.4.0 and the status line of `docs/plan.md` stops at v0.3.3.
- **Next:** unchanged: Ali's field tests of v0.5.0 (PDF export with Excel, drag and drop), then
  the open ends in STATE.md §1.

## 2026-11-04: v0.5.0 released (Lead)

- **Base:** main `6bc9721` (#392). Docs-only PR.
- **Done:** the changelog section (#391) and the version bump (#392) published v0.5.0 with
  `bomgen-setup-0.5.0.exe` (36 MB) and `default.bomlib` from psa-devices 1.17.0. It ships
  M70–M81 (the entry below).
- **Next:** Ali's field tests of v0.5.0 (PDF export with Excel, drag and drop), then the open ends
  in STATE.md §1.

## 2026-11-04: Phase G done, M70–M81 merged (Lead)

- **Base:** main `9b25f6b` (#389). Docs-only PR.
- **Done:** all twelve review-point milestones are on main (#373–#389): W1 M81; W2 M71, M78,
  M79, M80; W3 M70, M75; W4 M72, M73, M74, M76; the lead's M77. ADRs 0038–0040 Accepted, Q72
  and Q73 answered, Ali keeps panel notes off the workbook. STATE.md §1 lists the set and the
  open ends; `CHANGELOG.md` `[Unreleased]` has one entry each; `tests/unit/README.md` lists the
  six modules the workstreams left out.
- **Next:** release v0.5.0 (NEXT.md), then Ali's field tests (PDF export with Excel, drag and
  drop) and his review list.

## 2026-11-04: W2 phase G, M78 PDF export merged (W2)

- **Done:** M78 (#388, ADR 0039 Accepted, Q73 answered "both, built-in by default"). `bomgen.pdf`
  renders the written workbook. `render_pdf` (ReportLab, new runtime dependency) follows each sheet's
  paper, orientation, fit or scale, margins, print area, title rows, merges, fills, borders and
  scaled header/footer. `excel_pdf` drives Excel through PowerShell COM on Windows. Build has
  *Export PDF…* (sheets, renderer, `<workbook>.pdf`). `pypdf` joins the dev extras. Golden
  unchanged. Screenshots and two rendered pages in `/mnt/project-files/a11-screens/m78/`.
  W2's M71, M78, M79 and M80 are all done.
- **Left for later:** the Excel path is untested on a real PC (CI is Linux), so try it once on
  Windows with Excel. The built-in renderer leaves out the header logo picture, and uses
  Helvetica for Calibri, so wrapping can differ slightly from Excel's.

## 2026-11-04: W2 phase G, M71, M80 and M79 merged; M78 waits on Q73 (W2)

- **Done:** M71 row notes (#373): `note` on equipment, hand-written panel and loose rows, never
  printed on a BOM sheet; Preview's Notes column and an optional Notes sheet (`output.include`
  `notes`). M80 IED Schedule sheet (#382): optional, one row per schedule row and port need, side
  ports as formulas and SUMIFS totals per speed, media and landing (`ied_schedule`). M79 Mark as
  revised (#383, ADR 0036 amendment): `revision_marks` (panel, tag, columns, reason) highlight a row
  like OUT-8, *Build as issued…* shows the change list (`issue_changes`) before writing, and the
  issue keeps them as `issues[].marked` and clears them. Golden unchanged. Screenshots in
  `/mnt/project-files/a11-screens/m71/` and `m79/`. `tests/unit/README.md` now lists W2's M63–M80
  modules.
- **Waiting:** M78 PDF export needs Ali's Q73 card (built-in renderer recommended, Excel on the PC,
  or both); ADR 0039 and Q73 stay with W2. A second W2 checkpoint follows M78.
- **Left for later:** six unit test modules from other workstreams are still missing from
  `tests/unit/README.md` (`test_app_derived_values`, `test_overrides`, `test_redbox_and_converter`,
  `test_rules_text`, `test_health`, `test_ied_csv`).

## 2026-11-04: W1 phase G, M81 function tags merged (W1)

- **Done:** M81 function tags (#376): `DeviceType.tags` (trimmed, no blank tag; a saved library
  leaves out empty tags and needs this app version when tags are used), one `devices.csv` cell
  split by `|`, a *Function tags* field (one per line) on the device editor's Identity tab, and
  Library search and the part picker match tags. `data/library/build.py` tags every shipped part
  with its category, a switch's Purdue level and its largest port group ("Network switch",
  "L2 switch", "24-port"): psa-devices 1.17.0. No ADR or Q. Golden unchanged. Screenshots in
  `/mnt/project-files/a11-screens/m81-tags/`.
- **Left for later:** the Library detail pane does not show a part's tags; the port tag counts
  the largest port group, not uplinks or slots.

## 2026-11-04: W4 phase G, M72, M74, M76 and M73 merged (W4)

- **Done:** M72 port budget and switch-count override (#375): the Parts Result card lists each
  level's ports on the busier side with their rule, and `network.l1_per_side`/`l2_per_side` add
  switches above the sizing (Q72 answered "only above"; a lower count fails sizing). M74
  `panel_hint` steers a common row to a panel without pinning, with a `panel-hint` warning (#377,
  ADR 0013 amended). M76 `priority` 1–4 per row replaces the category's stack order, a select on
  the row's Panel line (#380). M73 `redbox` and `media_converter` categories and roles (#384, ADR
  0038 Accepted): sized as other, tagged, priority 2, cable manager allowed but off, 1 L2 port by
  default; PRP and HSR stay refused. Golden unchanged. Screenshots in
  `/mnt/project-files/a11-screens/m72-switch-counts/`, `m74-panel-hint/`, `m76-rack-priority/`.
- **Left for later:** psa-devices has no RedBox or media converter part yet (library intake,
  ADR 0037); their nameplate pattern is not in the Design basis list (M75 `PLATES`).

## 2026-11-04: M77 overrides in Checks merged (Lead)

- **Done:** `engine/overrides.py` lists every override (panel options, terminals, part values and
  SFP counts, layout moves, the spares list, switch counts) as the Checks *Overrides* group; a risky
  one (below its automatic value) warns until it has a reason, stored in `options.override_reasons`
  or `spares_list.reasons` and set from the Checks row or the derived value's reason line
  (`set_override_reason`). Recorded issues keep the risky overrides, printed in the Revision
  History OVERRIDES column. Rule texts for the fan, grounding busbars and cable managers. ADR 0040
  Accepted; Ali keeps panel notes off the workbook (plan coverage table). The example's five
  overrides add five passes to the golden check counts.
- **Next:** W1 M81; W2 M71, M78 (ADR 0039, Q73), M79, M80; W4 M73 (ADR 0038), M76. Then a
  v0.4.1 changelog and the handoff.

## 2026-11-04: W3 phase G, M70 and M75 merged (W3)

- **Base:** main `ecce117` (#378). Docs-only PR.
- **Done:** M70 panel notes and miscellaneous rows (#374): `Panel.notes` (never printed;
  `generated_panels.notes_by_panel` on a generated panel, a mirror's own), `options.misc_items`
  printed last in group H as "1 Lot", Notes on the Document tab and the rows on Options. M75 PANEL
  row details and nameplate text (#378): `Enclosure.ip_rating` and `colour` end the PANEL row's
  description; the design basis tagging's `nameplate_pattern` per category with `{tag}`,
  `{full_tag}` and `{purpose}`. Spec sentences only, no ADR or Q. Screenshots in
  `/mnt/project-files/a11-screens/m70/` and `m75/`.
- **Left for later:** the socket pick list (M56 plan, gap 11).

## 2026-11-04: v0.4.0 released, M48–M69 done (Lead)

- **Base:** main `65837a3` (#370). Docs-only PR.
- **Done:** the changelog section (#369) and the version bump (#370) published v0.4.0 with
  `bomgen-setup-0.4.0.exe` and `default.bomlib` from psa-devices 1.16.0. All five workstreams'
  milestones are merged (the entries below). `plan.md` marks M48–M69 Done and plans M70–M81 with a
  coverage table of the workflow review (#364).
- **Next:** hand out M70–M81 one PR each (owners in `plan.md`); ADR 0038 and Q72 are the next free
  numbers, given out by the lead one at a time.

## 2026-11-04: W5 Setup and design basis, M51–M55 merged (W5)

- **Base:** main `7540497` (#366). Docs-only PR.
- **Done:** ADR 0031 design basis accepted (#330). M51 New substation › *Cabinets and documents*
  step instead of ASSUMED seeds (#333, Q62: prefill, previous substation first). M52 design basis
  in two PRs: M52a model, loader voltages and tagging (#338: side letters, first numbers), M52b
  Settings › *Design basis* tab (#341). M55 substation templates in `templates/` of the project
  folder (#344, Q63). M53 vendor lists in two PRs: M53a model, `vendor_list` and `part_state`
  checks, Parts chips and picker order, the Design basis select (#350); M53b Project › *Vendor
  lists* tab (#366). M54 `design_basis_checks` with *Go to the field* (#358). Screenshots in
  `/mnt/project-files/a11-screens/` (`m51`… `m55`, `m53`, `m54`).
- **Left for later:** a hand-written panel's tags and port-plan keys do not follow new side
  letters. The example library has no input ranges, so the design basis DC check bites only with
  the shipped library (`psa-devices`). Catalogue brand sets off a vendor list warn once per
  catalogue, not per line.

## 2026-11-04: W2 Issue outputs, M63, M66, M64 and M65 merged (W2)

- **Base:** main `23a5a6c` (#362). Docs-only PR.
- **Done:** M63 Summary BOM (#324, ADR 0035). M66 recorded issues and Revision History in two PRs,
  M66a engine and CLI (#349), M66b app (#351, ADR 0036, Q67). M64 spares list in two PRs, M64a
  engine and sheet (#356), M64b Spares page and Preview tab (#357). M65 cable schedule in three
  PRs: M65a cable data on loose rows and the sheet (#355), M65b suggestions from the port plans
  (#361, Q66 lengths per link class, Q71 once at the link's upper end: the example gives 40 MM
  and 4 SM cords), M65c Suggest cables dialog, cable columns and Preview tab (#362). Screenshots
  in `/mnt/project-files/a11-screens/` (`m64b`, `m65c` and earlier W2 folders).
- **Answered (2026-11-04):** Q65, percent with a minimum of one: `minimum_per_part` defaults to 1.
- **Left for later:** the library has no LC patch cords with `media` and `length_m`, so every
  suggested cord is free text with a warning until such parts are added. Catalogue lines (MCBs,
  terminal blocks) have no category, so they get spares by override only.

## 2026-11-04: W4 Parts and network, M60 and M61 merged (W4)

- **Base:** main `b63ccda` (#353). Docs-only PR.
- **Done:** M60 IED schedule in two PRs (ADR 0034): M60a model and sizing (#343, per-side pools,
  fixed ports by speed and media, SFP slots by speed, L1 count the max of the sides, overflow onto
  slots as L1 downlinks), M60b Parts screen IED table and CSV import (#348, `io/ied_csv.py`).
  M61 external links (#353, Q64): `network.external_links`, EXT links on the L2 and external
  switch port plans, the `external_link` check, the Parts links table. Screenshots in
  `/mnt/project-files/a11-screens/m60-ied-schedule/`, `m61-external-links/`.
- **Waiting:** Ali's cards on Q70 (quick IED count on mixed-media L1 switches) and Q64 (external
  links as their own list). Both ship the recommended option. W2's M65 can start (it waited on M61).

## 2026-11-03: W3 Panel detailing, M50, M58, M57, M56 merged (W3)

- **Base:** main `26b9f4a` (#345). Docs-only PR.
- **Done:** M50 per-panel enclosure and kind (#322), M58 grounding, spare breaker ratings and alarm
  on branch trip (#332), the M59 follow-up with tag fields on hand-written panel rows (#334), M57
  Terminals tab (#336, ADR 0033), M56 housekeeping as inputs in two PRs, M56a engine (#340) and
  M56b panel editor and Library roles (#345, ADR 0032). Spec sentences for M50, M58, M57 and M56
  are in. Screenshots in `/mnt/project-files/a11-screens/m50/`, `m58/`, `m59-hand-written/`,
  `m57/`, `m56/`.
- **Answered (2026-11-04):** THF when the kit changes. Ali chose the built option: the spec's 12 or
  5, plus 3 per fan and 2 per thermostat beyond the spec's kit (`engine/terminals.py` `_thf`); a
  heater or hygrostat brings its library part's own strips. No code change.
- **Left for later:** the socket as a pick list from the library's sockets (M56 plan, gap 11).

## 2026-11-03: W1 Library, M67, M68, M69 merged (W1)

- **Base:** main `9b77f6f` (#342). Docs-only PR.
- **Done:** ADR 0037 accepted (Ali, card). M67 record lifecycle and sources in three PRs: M67a model,
  CSV and schema (#331), M67b the source rule on saves, who/when/note stamps, every shipped part
  sourced in psa-devices 1.16.0 and the `part_source` check (#335), M67c the device editor, Library
  and Parts screens (#337). M68 Library › Review and Health (#339). M69 Propose for the library from
  Parts (#342). Screenshots in `/mnt/project-files/a11-screens/m67c-lifecycle/`,
  `m68-review-health/`, `m69-propose/`.
- **Answered 2026-11-04:** Q69, `assumed` naming the workbook, as shipped. Was: Ali's card on Q69 (seven original parts carry the example workbook's power, which
  their datasheet does not state; they ship as `assumed` until he answers).

## 2026-11-03: W4 Parts and network, M49, M62, M59 merged (W4)

- **Base:** main `0370d1d` (#326). Docs-only PR.
- **Done:** M49 SFP spare and extra per switch (#323), M62 panel cap `layout.max_panels` (#325),
  M59 BOM text per row on Parts (#326). Screenshots in `/mnt/project-files/a11-screens/m49-sfp/`,
  `m62-panels/`, `m59-bom-text/`.
- **Waiting:** M60 and M61 wait on M52 and on Ali accepting ADR 0034. W3 to add tag, type code and first
  number to hand-written panel rows in the panel editor (the rest of M59).

## 2026-11-01: v0.3.4 released (A1, lead)

- **Base:** main `b930913` (#314). Docs-only PR.
- **Done:** v0.3.4 is published with `bomgen-setup-0.3.4.exe` and psa-devices 1.15.0: the v0.3
  roadmap M35–M47 (#297–#313), including the fixes from a fresh-project pre-release check
  (recheck clean).
- **Waiting:** Ali's answers on the "v0.3.4 review list" Claude Doc and his Windows drag-and-drop
  test (ALI-8).

## 2026-11-01: v0.3.3 released (A1, lead)

- **Base:** main `5ad88c5` (#294). Docs-only PR.
- **Done:** v0.3.3 is published with `bomgen-setup-0.3.3.exe` and psa-devices 1.11.0: M30 device
  tags (#287, ADR 0030 Accepted), larger fans (#292, ADR 0029 Accepted), console header 53.1 pt
  (#293). Docs: #288–#291. The audit's fix plan is complete.
- **Waiting:** Ali's feedback on v0.3.3; Q51, Q54 and Q55 open; ALI-14 (auto-layout rules into the
  spec) for a later spec PR.

## 2026-11-01: v0.3.2 released (A1, lead)

- **Base:** main `e887fac` (#280). Docs-only PR.
- **Done:** v0.3.2 is published with `bomgen-setup-0.3.2.exe`: the audit fixes M27, M28, M29, M31,
  M32, M33 and M34 (#270–#275, #277, #278, #281–#285). ADR 0028 was rejected and reverted (#285)
  before the release.
- **Waiting:** M30 tags (A3, ADR 0030); A4's docs catch-up; Ali's cards on ADR 0029, devices on
  generated panels, Q51, Q54 and Q55.

## 2026-10-31: v0.3.1 released (A1, lead)

- **Base:** main `f0fa53c` (#268). Docs-only PR.
- **Done:** v0.3.1 is published (release run 41241782759) with `bomgen-setup-0.3.1.exe` and
  `default.bomlib` (psa-devices 1.7.0). Since the last checkpoint: #264 handoff, #265 psa-devices
  1.7.0 (Hubbell fibre shelves), #266 ADR 0027 Accepted, #267 fix for "StopIteration:" on Settings
  and Parts of a blank substation (Ali's report), #268 version bump.
- **Waiting:** Q51, Q54 and Q55 open; Ali's testing feedback on v0.3.1.

## 2026-10-31: v0.3.0 released (A3, engine)

- **Base:** main `46fcbe2` (#263). Docs-only PR.
- **Done:** v0.3.0 is published (release run 41234995752) with `bomgen-setup-0.3.0.exe` and
  `default.bomlib` (psa-devices 1.6.0). Since the last checkpoint: #256 Nameplates tab, #257 and #259
  psa-devices 1.5.0 and 1.6.0, #258 2.5G/5G/25G port speeds (ADR 0027), #260 contractor return list,
  #261 changelog, #263 version bump. README Status and STATE.md §1 are updated.
- **Waiting:** ADR 0027 on a card to Ali; Q51, Q54 and Q55 open; Ali's testing feedback on v0.3.0.

## 2026-10-31: M19–M26 merged, handoff updated (A3, engine)

- **Base:** main `dfcf810` (#254). Docs-only PR.
- **Done:** part picking M19–M26 is merged: #238–#241, #243–#245, #247, #248, #250, #252 and #253. The
  shipped library is psa-devices 1.4.0. STATE.md §1, §9–§11 and NEXT.md §2–§4, §13 and §15 are
  updated.
- **Checked:** gate on `628ff1c`: ruff and format pass (319 files), mypy passes (240 files), pytest has
  2852 passed.
- **Waiting:** Q51 and Q54 are open. Next engine work is the model changes
  (step 4) in A4's plan.

## 2026-10-31: Device preview shows the AC branch MCB (A2, app)

- **Base:** main after #250. PR for review by A1.
- **Done:** an AC unit's PS1 cell shows its own AC branch MCB from M25 (#248), no more AC-only "—".
- **Checked:** gate passes; E2E with the gateway overridden to 230 VAC shows PSA1-C5 and PSA2-C6, no
  console errors. Screen in `/mnt/project-files/a11-screens/m25-ac-mcb/`.

## 2026-10-31: M23 follow-ups, rows collapse and Device picker (A2, app)

- **Base:** main after #247 (M24 app). PR for review by A1.
- **Done:** Parts rows collapse to a summary line at 20 or more; a category with more than 12 parts
  (the shipped library's network switches) opens the Device picker in the part select's place; Parts
  options carry supply, power and data quality.
- **Checked:** gate passes; E2E on the example covers the picker (search, no match, Esc, ↓ Enter pick
  into the save bar, Discard, L1 "The sizing picks the switch", outside click) and collapse with 20
  rows, with no console errors. Screens in `/mnt/project-files/a11-screens/m23-followups/`.
- **Next:** after A3's M25 (#248), the real AC MCB in the Device preview table.

## 2026-10-31: M24 Device preview page (A2, app)

- **Base:** main after #245 (M24 engine). PR for review by A1.
- **Done:** `app/device_preview.py` and the `device_preview` endpoint; `drag.js` shared by the board
  and the preview; `screens-device-preview.js`; Generate preview and Go to the row on Parts.
- **Checked:** gate passes; the M19 board drag E2E unchanged; the Device preview E2E on the example
  with generated panels covers Down, Unpin, Arrow Up, an A unit refused on a B panel, Esc, drag to
  pin with Undo, Go to the row and an overflow, with no console errors. Screens are in
  `/mnt/project-files/a11-screens/m24-device-preview/`.

## 2026-10-31: M23 Parts page (A2, app)

- **Branch** `claude/project-thread-ufgt03`, on main after #243 (`cable_manager`). PR for review by A1.
- **Done:** Parts replaces Network (`screens-parts.js`, `app/parts.py`, `io/parts_edit.py`); writers for
  overrides, SFP choices, part change (clears what described the old part), cable manager, row move and
  a new substation's first rows; time accessories as loose material items; `start_equipment` and the L1
  ranking payload removed; a ruamel emitter fix in `round_trip.py`.
- **Checked:** gate passes; Playwright E2E on the example (override, library value back, Reset all,
  SFP, part change, cable manager, move, remove and Undo, Use this instead, `#/network`), no console
  errors. Screens in `/mnt/project-files/a11-screens/m23-parts/`.
- **Next:** M24 Device preview (plan in A3's engine PR).

## 2026-10-30: repo audit done, fix PRs merged, spec at v2.1

- **Base:** origin/main `d7841e4` (#234). Gate at `f2234f7` (#227): ruff and format pass (291 files),
  mypy pass (224 files), pytest 2669 passed; `python data/library/build.py` no diff; every UI script
  parses; Playwright walk of every screen with and without the bridge, no console errors.
- **Open PRs, unmerged branches, uncommitted work: none.**
- **Done today:**
  - Audit of code and documents ([Claude Doc](https://claude.ai/artifact/DXyJnufrHguPCCVWgeLGPh)): 14 findings, a six-PR plan, a four-role
    team recommendation with models and effort (NEXT.md §1).
  - #227 app: the prototype's `data.js`, `engine-stub.js` and example screens no longer ship; no
    bridge means "could not reach its engine", never illustrative data.
  - #228 app: `min_branch_mcb_a` read-only in the device editor with the ADR 0019 note; Library card
    says "Sized by the engine".
  - #229 plan: status after v0.2.1, §2 tree from the code, Q1–Q41 in order; backlog v0.3 intake table.
  - #230 UI docs: v0.2 departures, hand-written-panels rule, `docs/ui/README.md` status.
  - #231 docs: two-PR release steps in `packaging/README.md`, README library version 1.1.0, ruff count,
    vulture note in LESSONS.md.
  - Ali's decisions (cards): remove the prototype fallback from the app; catch the spec up now; start
    the fix PRs now. Later in words: add his four behavioural commandments to `CLAUDE.md` (#233);
    re-review the spec draft and land it if it holds (#234, hand-edited `generator-spec-v2.md` to
    v2.1; the master Claude Doc still reads v2).
- **Waiting on Ali:** what comes after v0.2.1; Q11; Q23; the ASSUMED seeds.
- **Next:** NEXT.md §3 and the open items by area. Smallest ready tasks: screen-check #208; finding 30
  power figures; the `mcb_dc` fallback.

## 2026-10-29: v0.2.1 released, everything merged

- **Base:** origin/main `032bbea` (#212), v0.2.1 released (#211, tag on `1678343`). Gate on that tree:
  ruff and format pass (345 files), mypy pass (224 files), pytest 2672 passed, goldens 95 passed.
- **Open PRs, unmerged branches, uncommitted work: none.**
- **Done today:**
  - v0.2 app work merged (#166–#201): every field editable (#185, #188, #190, #192), "Use this
    instead" (#194), the shared draft form (#197), follow-ups #198–#201.
  - 15 ADRs accepted (#184); Q30, Q31, Q40, Q41 resolved (#183); backlog marked done (#202).
  - **v0.2.0** released from main with no hand-pushed tag (#193 changelog, #195 bump, tag `f65a5fe`).
  - UI polish audit (#204, `polish-v02.md`, the Changed marker) and all 16 fixes (#205–#208), each
    screen-checked except #208.
  - **v0.2.1** released (#209 changelog, #211 bump, published 03:17 UTC).
  - README status for v0.2.1 and 9 missing unit-test rows (#212).
  - Engine: DC breakers from `catalogues.dc_mcb` with CINC and AC on `mcb` (#154); shipped-library
    sizing tests (#171, SEL branches 6 A, others 2 A, goldens unchanged).
  - Models: `part_users` (#163), `delete_project` safety (#182), writers' block style and no scalar
    anchors (#187), `generated_panels` seeded for a blank substation (#189).
  - Library store: device-record edits (#164), ADR 0018 amendment (#170), `mcb_dc` in the CSV (#179).
  - Installer: self-test checks every UI file (#186).
  - Workbook: printer footnote on Power Consumption (#157, Q40).
- **Waiting on Ali:** what comes after v0.2.1; Q11 header fit in Excel; Q23; the ASSUMED seeds.
- **Next:** NEXT.md section 3 (questions for Ali), then the open items by area. Smallest ready tasks:
  screen-check #208 and record the v0.2 departures in `screens.md`; finding 30 power figures; the
  `mcb_dc` fallback.

## 2026-10-28: v0.2 back end merged, v0.1.1 released

- **Base:** origin/main moved from `9313db1` (pytest 2414 passed, goldens 94) to `ad7d137` (pytest 2525
  passed, goldens 94) during the day.
- **Done:**
  - Models: M13 (#97, #104); M17 writers (#106, #112, #115, #119); M18 loose items (#122, #124, ADR
    0022); `ac_rated` guard (#145); parse-once YAML cache (#149; suite 2:10 → 1:04); `mcb_dc` (#151,
    Q39, ADR 0023); `output.power_footnotes` (#152).
  - Device database: M14 research (#121) and library entries (#130: 279 alternatives with `alt_group`
    and `tier`, plus brand sets); Q38 shipped library and `build.py` (#161).
  - Library store: M16 store side (#92, #95, #105, #113, #114, #116, #118, #120) and two store fixes
    (#127).
  - Installer: v0.1.0 published, default library installed on first start and v0.1.1 (#86, from
    `135d7ee`); release from main (#153).
  - Engine: M15 branch MCB sizing (#103, ADR 0019); DC float checks (#109); no loose table without rows
    (#123).
  - Sizing and layout: blank plates (#90, M12); pin positions (#100, M17 engine).
  - Workbook: Loose Material sheet (#96, ADR 0020).
  - UI design: v0.2 parts 1–4 (#91, #94, #99, #102); Loose material follows ADR 0022 (#142).
  - App: board drag (#126), Move… dialog (#129), Loose material page (#146), Library device editor
    (#155).
- **Notable:** the first v0.1.1 re-tag never reached GitHub because the old tag still existed; tags are
  now created by the release workflow. v0.1.1 was held for its changelog (run 40765665083 cancelled
  before publish).
- **Open at end of day:** #157 waited on Ali's print-area card (answered as Q40); #171 and #166 merged
  the next morning.

## Before 2026-10-28: v0.1 (M0–M11)

Engine groups A–H (#22, #36), power and heat (#44, #46), check report and revision comparison (#58,
#67), sizing and layout (#19), sheet models and Excel writer (#21, #48, #69), `.bomlib` packages and
the per-user store (#9, #31, #41, #50, #53, #59), the device database (#6, #18, #30, #40, #42), the UI
design and prototype (M9, #82 departures), the desktop app (M10, #117 and earlier) and the Windows
installer with release workflow (#2, #15, #38, #47, #55, #57, #70, #84). v0.1.0 was released from a
tag (run 40736513114).
