# The words for a check and for readiness

Plan item G8 (milestone M113) of `docs/superpowers/plans/2026-11-28-gap-closure.md`; it answers UI
critique items 11, 12 and 33 and conflicts C5, C6 and C7. One set of words, written once, so that
Checks, the rail, the status bar, Home, Project, Build and every check added later say the same
thing. The built app follows it from G9 on; Ali's "Build all as designed" (2026-11-29) covered the screens that were proposals. Questions 1 to 5 of section 9 are still open in `docs/plan.md` (Q114 to Q118, each with its recommendation assumed).

**Status, 2026-11-29 (M154).** The app follows this page from G9 (M114), M133, M143 and M148 on. Section 5.5 and
sections 7.1 and 7.2 were written after the build, to say what it does and why (the buttons of a blocked build,
the engine's stop and a label that carries its subject); section 9 question 7 is new.

**Status, 2026-11-29 (M173).** Ali said "Build all as designed" and the screens that were proposals are built. For this page that is: the refusal sentence under *Build as issued…* and the new action
*Start the next revision…* (section 5.5, and `components.md`, `editing.md`); the design-basis skip counted as **3 checks**, not 4, after ADR 0044 and G14 (sections 5.1, 5.5, 6.1, 6.3); and the check messages and the engine's stops in the
engineer's words after ADR 0045 (section 7 and 7.1). Section 6.5 (N8) was built as a draft (#544).

**Status, 2026-11-29 (M179).** ADR 0046 is accepted and #544 is merged: section 6.5 is built (the Warning row, "Go to Design basis", no *Accept…*). No section of this page is a proposal any more; what is open is section 9's questions 1 to 5.

**Status, 2026-11-29 (M191).** The two things M179 listed as not built are built: the "Confirm the design basis" step of the Parts setup card (M176, #561) and the clause on Build's issue line and in the *Build as issued…* dialog (M182, #558; section 5.5 and 6.5). A new check is the first **Skipped item outside the design basis** (the fibre-core check, M176; sections 2, 6.3): one check, so it counts as 1 skipped, and it carries no action button (question 8 of section 9). The check names and the stops follow ADR 0045 as before.

Where this page and an older sentence in `screens.md`, `components.md` or the code differ, this page
wins. Colours are the existing tokens in [`tokens.json`](tokens.json); nothing here adds one.

## 1. The rules

1. **A state is one of six words**, used exactly as written, with an icon and a colour. A screen never
   makes up a seventh (no "Flag", "Clear", "Pass", "Engine flag", "Not run").
2. **A count uses the same word as the state**: `2 errors`, `3 failed`, `4 warnings`, `5 skipped`,
   `12 passed`. Failed does not take an s.
3. **Readiness is derived, never typed.** It comes from the counts of the last run of the checks on
   the saved files (section 4). "Ready" means one thing everywhere.
4. **A message names things as the engineer knows them** (G8 rule 1 of the plan, UI 11): the panel by
   its name ("PSA Cabinet - 001"), a device by make and model with its BOM tag ("SEL SEL-2488
   (PSA1-GPS-01)"), a field by the label on its screen ("Main MCB rating"). A screen shows no YAML key
   (`main_mcb_override_a`), no panel id (`psa1`), no list path (`Loose_material.items[0].fed_from`) and
   no file name or `file:line`. They stay in the command-line output and in the log. Section 7.
5. **No state is told by colour alone.** Every state has an icon and its word; the colours are the
   existing `success`, `warning`, `danger` and muted roles.
6. **The UI shows what the engine returned.** It does not decide a state; it maps the engine's status
   to a word (section 2). The one state the UI owns is *Not checked*, because it means "the engine
   has not answered".

## 2. The states of a check

A check is one line the engine (or the loader) reports about an input or a result. Each has exactly
one state.

| Word | Meaning | Consequence | Colour tokens | Icon | Badge | Comes from |
| --- | --- | --- | --- | --- | --- | --- |
| **Error** | An input is wrong and the build cannot run. | Blocks the build. | `danger` icon, `dangerText` word, `dangerSoft` fill | `error` | `badge--bad` | The loader's located problems with level `error` |
| **Failed** | The check ran and the result is not acceptable (a fan too small, an MCB that does not cover the feed). | A draft can still be built. **Do not issue.** | same as Error | `error` | `badge--bad` | An engine check with status `fail` |
| **Warning** | The check ran and the result needs a person to read it, but may be fine. | Never blocks. | `warning`, `warningSoft` | `warn` | `badge--warn` | A loader problem with level `warning`; an engine check with status `warn` |
| **Passed** | The check ran and the result is acceptable. | None. | `success`, `successSoft` | `check` | `badge--ok` | An engine check with status `pass` |
| **Skipped** | The check did not run because something it needs is not stated ("Design basis not stated"). The gap is the engineer's to close. | Nothing is known about it. Counts against readiness (section 4). | `textMuted` word, `surfaceSunken` fill, hairline border | `info` | `badge--plain` | An engine check with status `skipped` (new with G13; the library import already uses it) |
| **Not checked** | No result exists yet: the checks have not run for the current files, or an upstream error stopped the engine's checks. | Nothing is known about it. | same as Skipped | `help` | `badge--plain` | The UI, when it holds no answer |

Notes that apply to the table.

- **Error against Failed.** Both are red and both use the `error` icon, so the word and the sub-line
  carry the difference: an Error row has the muted sub-line "Blocks the build", a Failed row has
  "Do not issue". The two never share a count.
- **Skipped against Not checked.** *Skipped* is a check that was looked at and cannot apply (the
  engineer can fix it by stating something). *Not checked* is a check with no answer yet (run the
  checks, or fix the errors first). They look alike on purpose, both muted and neither green, because
  in both the app does not know; the icon and the word tell them apart. If the muted pair is too quiet
  when built, the fix is the sub-line, not a new colour.
- **Accepted** is not a state. It marks a *Warning* that an engineer accepted with a reason (ADR 0036):
  the badge reads "Accepted" (`badge--info`, `check` icon) in place of "Warning", the reason follows
  in the message cell, and the row is no longer counted as a warning. The Checks filter has a chip
  "Accepted 2". Errors and failed checks cannot be accepted.
- **Assumed** is not a state either. It is a **mark** on a value the app filled in and the engineer has not
  confirmed (the design basis of a new substation, plan N8, section 6.5; an assumed issue date; an assumed
  power). The mark is the word "Assumed" on a `warn` badge with the `warn` icon. A check that rests on an
  assumed value is a **Warning**, never Skipped: Skipped means nobody stated the value, Assumed means the
  app did.
- **A Warning that an override causes** keeps its ADR 0040 behaviour: it shows "Give a reason…" or
  "Edit the reason…".
- **The import checklist** (Library import, Project import) uses the same words for its four
  statuses: `ok` is Passed, `warning` is Warning, `failed` is Failed, `skipped` is Skipped. When a
  failed check stops the rest, the later lines are Not checked.

### Count line

Counts are written in this order, most serious first, zero counts left out, separated by ` · `:
`2 errors · 3 failed · 4 warnings · 5 skipped`. One of each is `1 error`, `1 failed`, `1 warning`,
`1 skipped`. Passed is counted only on Checks (the chip, and "12 checks passed" in a footer).

**A skipped item stands for several checks (ADR 0044, built in M118).** The engine writes one item for the design basis checks that could not run ("Design basis not stated: 3 checks skipped"). The **app counts the checks an item stands for**
("3 skipped" on the rail, the status bar, the lists and Checks' banner), so the count agrees with the row's own "3 checks skipped"; the Checks chips and the command line's count line count items ("Skipped 1", "1 skipped"). Plan Q174 holds
the other choice. **A second skipped item (M176, #561):** the fibre-core check writes one when a patch panel's part states no cores ("Fibre cores of Hubbell FEUR96LCSM (PSA Cabinet - 001) not stated: 1 check skipped."), and it stands for **one** check, so the rail reads "1 skipped"; it is the first Skipped
item that is not about the design basis.

### How a state is drawn

A **state badge** is the existing badge (20 px, 12 px medium text, 2 px radius, 12 px icon, always the
word) with the kind from the table. In a table the State column is 112 px wide and holds the badge with
its muted 12 px sub-line under it. In running text the state is the word with its icon in the token
colour (the `checklist` pattern). A row's state never changes the row's own fill.

## 3. What today's screens say, and what they say instead

Inventory of the built app on `main` at `676998e` (`src/bomgen/app/ui/`, `src/bomgen/app/projects.py`).
Every word in the left column is replaced by the word in the middle.
(The inventory is as of that commit; since G9 and M133 the built screens use the middle column.)

| Where | Today's word or sentence | The word to use |
| --- | --- | --- |
| Checks, problem table, column head and cell (`screens-verify.js`) | "Level": "Error", "Warning" | The column is **State**; words **Error**, **Warning** (unchanged) |
| Checks, engine table, column head and cell | "Result": "Pass", "Flag", "Fail" | **State**: **Passed**, **Warning**, **Failed** |
| Checks, engine table, an accepted warning | "Accepted" | **Accepted** (kept, section 2) |
| Checks, banner with errors | "N errors must be fixed before you can build. Warnings do not block a build." | "**N errors block the build.** Fix them below; the checks run again when you save." |
| Checks, banner with a failed engine check | "An engine check failed. The workbook can still be built; read the failed checks below first." (amber-red mix, Go to Build) | "**N checks failed. Do not issue.** You can still build a draft." |
| Checks, banner with no errors | "No errors. You can build the workbook." and "N warnings and N engine flags worth reading first." | "**Ready.** No errors and no failed checks." then, if any, "N warnings to read first." |
| Checks, headings | "Problems" and "Engine checks" (two tables, two column sets) | One table headed **Checks**, one **Item** column (section 5.1) |
| Checks, engine checks that did not run | "Not run" and the engine's reason | **Not checked**, with the reason: "Fix the 2 errors first." |
| Checks, counts | "engine flag" | **warning** |
| Checks, where-column | `substation.yaml:12` and `design_basis.time_sync` in mono | The field's label and the panel or device by name (section 5.1, rule 4) |
| Checks, action buttons | "Show the line", "Open the panel", "Open the project", "Go to the row", "Go to the field" | Keep the five labels (each says where it lands); every button's accessible name adds the field: "Go to the field: Main MCB rating, PSA Cabinet - 001" |
| Rail, Checks tail (`ui.js` `checksTail`) | "2 errors", "Failed", "Clear" | `2 errors`, `3 failed`, `4 warnings`, `5 skipped`, **Passed**, **Not checked**, **Checking…**, **Could not run** (section 5.2) |
| Rail, Build tail (`ui.js` `buildTail`) | "Blocked", "Ready" (and "Ready" when a check failed) | **Blocked**, **Do not issue**, **Partly checked**, **Ready**, **Not checked**, **Checking…**, **Checks could not run** (section 4) |
| Rail, Project tail | the count of errors, "1" with a warning icon, a bare tick | `N errors`; `1 warning`; a tick whose accessible name is "No errors". The word "Ready" is never used here |
| Rail, Parts tail | "Not set up", "N errors" | Unchanged: "Not set up" is a setup state, not a check state; `N errors` already follows rule 2 |
| Status bar (`ui.js` `renderStatus`) | No counts. Save state, file path | The count line as a button to Checks (section 5.3) |
| Home, project status (`projects.py` `_status`) | "Ready", "N errors", "Library out of date" | The project's readiness (section 5.4). "Library out of date" becomes one **Warning**, named in the Library column |
| Project, Substations table (`screens-projects.js`) | "Ready", "N errors", "Not checked" (when the project has errors) | Readiness of the substation (section 5.4). A project error is an Error in every substation's Checks, so those rows read **Blocked** |
| Build, banner (`screens-verify.js`) | "N errors block the build." | Kept as the readiness line, in the words of section 5.5 |
| Build, button | "Build workbook" and "Build as issued…" | "**Build a draft**" and "**Build as issued…**" (section 5.5) |
| Build, success banner | "Workbook written." (amber when a check failed) | "**Draft written.**" or "**Rev B issued.**"; with a failed check: "**Written with N failed checks. Do not issue.**" in red (section 6.1) |
| Build, check report | "N checks: M pass, K to read" | "N checks: M passed, K to read" |
| Build, aside | "Warnings" | "Warnings" (a count, unchanged) |
| Device preview, banners | "N warnings from the checks", a red banner of errors | The box "If the panels were laid out automatically" (section 6.4) |
| Device preview, panel header | "N errors, see above", "No errors" | "N problems, see above", "No problems" (section 6.4) |
| Library, health | "The library could not be checked." | "The library check could not run." (the *Checks could not run* wording, section 4) |
| Library import and project import checklist (`ui.js` `CHECK`) | status icons; "N later checks were not run"; "Not signed (not used)" | Words as in section 2; "N later checks: Not checked"; the signature line reads "Signature: Skipped. Packages are not signed." |
| Settings, YAML badge | "No errors", "N errors" | Kept: it counts syntax errors of the text, not a check state |
| Parts, Part picker (was Device picker) | "Not on the list" (vendor list) | Unchanged: it is a part property, and the Checks row for it is a **Warning** |

## 4. Readiness

Readiness answers one question for a substation: **can I build, and may I issue?** It is derived from
the counts of the last run of the checks on the saved files, in this order, first match wins.

| Readiness | When | The word | Icon, token | Means |
| --- | --- | --- | --- | --- |
| Checking | A run is under way and has lasted more than 300 ms | **Checking…** | spinner, muted | Wait. Nothing is replaced until the answer arrives |
| Checks could not run | The run raised an error | **Checks could not run** | `error`, `dangerText` | Nothing is known; the old counts are removed, not kept |
| Not checked | No answer for the current files (never run in this session, or the files changed and no run has finished) | **Not checked** | `help`, muted | Nothing is known |
| Blocked | At least 1 Error | **Blocked** | `error`, `dangerText` | The build cannot run |
| Do not issue | No Error, at least 1 Failed | **Do not issue** | `error`, `dangerText` | A draft can be built; an issue cannot be recorded |
| Partly checked | No Error, no Failed, at least 1 Skipped | **Partly checked** | `info`, muted | Everything that ran is fine, but some checks did not run. Never shown as ready |
| Ready | No Error, no Failed, no Skipped | **Ready** | `check`, `success` | All checks ran and none failed. Warnings may remain and are shown beside the word |

- **One meaning of Ready.** "The checks ran on the saved files and found no error, no failed check
  and no skipped check." It is never "the project loads" (the Home meaning today) and never "the
  last Checks visit had no errors" (the rail's meaning today). Warnings do not change it, because they
  never block and only a person can judge them; they are shown beside it ("Ready · 2 warnings").
- **Before the first run: Not checked.** On opening a substation the checks run once at once, in the
  background (`run_checks` takes 0.02 to 0.03 s, decision D1). "Not checked" shows only until that
  answer arrives, and for substations in a list that has not run them (section 5.4).
- **After an edit.** After every successful save the checks run again (decision D1 (a)). Nothing is
  shown for a result that is older than the last save: the old counts are never presented as current.
  - A run that finishes within 300 ms replaces the counts without any visible change in between.
  - A run that takes longer shows **Checking…** in place of the counts.
  - If the run fails, the state is **Checks could not run**, with Retry on Checks and Build.
  - If the files changed behind the app (the disk-change banner), the state is **Not checked** until
    the run that follows the reload finishes; its tooltip reads "The files changed. The checks run
    again."
  - While a form has unsaved changes, the state describes the *saved* files, and the status bar's
    tooltip says so: "These checks ran on the saved files. 2 changes are not saved." The save bar
    already says the changes are unsaved; readiness does not turn amber for it.
- **Not checked never blocks reading**, and it does not disable Build a draft: the build writes its
  own check report. It only means no screen may say Ready.
- **Aggregating for a list** (a project over its substations): the most serious wins, in the order
  Blocked, Do not issue, Checks could not run, Not checked, Partly checked, Ready. A project with no
  substation reads "No substations".
- **Project files.** An error in the project's own files (register, defaults) is an Error in the
  Checks of every substation of that project, so each is Blocked. Today's "Not checked" on those rows
  is replaced by Blocked with the sub-line "The project has 2 errors".

## 5. What each screen shows

### 5.1 The Checks screen

**Readiness line**, one banner under the page title, by readiness:

| Readiness | Banner | Text | Action |
| --- | --- | --- | --- |
| Blocked | `bad` | "**2 errors block the build.** Fix them below; the checks run again when you save." | none |
| Do not issue | `bad` | "**3 checks failed. Do not issue.** You can still build a draft." | Go to Build |
| Partly checked | `info` | "**3 checks skipped.** The others passed or are listed below. A skipped check says what it needs." | none |
| Ready | `ok` | "**Ready.** No errors, no failed checks." and, when any, " 2 warnings to read first." | Go to Build (primary) |
| Not checked | `info` | "**Not checked yet.** Run the checks to see whether this substation is ready." | Run the checks (primary) |
| Checking | none | The page keeps its content; the Run button is busy ("Checking…") | |
| Checks could not run | the failure block ([`components.md`](components.md) "Failure block") | | Retry |

**The table.** One table headed "Checks"; the loader's problems and the engine's checks are in it
together, because the engineer's question is the same ("what needs me?").

| Column | Content |
| --- | --- |
| **State** (112 px) | The state badge, and under it the muted sub-line: "Blocks the build" (Error), "Do not issue" (Failed); nothing for the others |
| **Item** | Line 1, medium weight: **what is checked**, in words ("Main MCB rating", "Fans cover the heat load", "Design basis"). Line 2, muted 12 px: **where**, by name: "PSA Cabinet - 001" for a panel, "SEL SEL-2488 (PSA1-GPS-01)" for a device, "Loose material, item 3" for a loose line. One column; there is no separate Panel, Subject or file column |
| **What it found** | The message, then the recovery in muted text. Section 7 gives the pattern |
| **Action** (170 px) | Go to the field, Accept…, Give a reason…, Edit the reason… |

- **Order:** Error, Failed, Warning, Skipped, Not checked; inside a state by panel order, then by
  item. Passed rows are not listed in the default view (the "12 checks passed" footer says how many);
  the chip **Passed 12** shows them.
- **Filter chips:** `All 9`, `Errors 2`, `Failed 3`, `Warnings 4`, `Skipped 1`, `Accepted 2`,
  `Passed 12`. A chip with a zero count is left out. All covers everything except Passed.
- **Skipped rows** say what they need and where to state it: "Design basis not stated: 3 checks
  skipped" with the action "Go to Design basis" (section 6.3). **The fibre-core row says it in its message and has no action** (section 6.3; question 8 of section 9).
- **Not checked rows** while errors exist collapse to one: "9 checks are not checked until the 2
  errors are fixed" with the state Not checked. They are listed in full once the run has happened.
- **Empty (Ready):** the table reads "Nothing to read. 12 checks passed." with the Passed chip.
- **Run checks again** (secondary, top right) stays: it runs the same run by hand. Busy label
  "Checking…", `aria-busy`.
- **Unused acceptances** (ADR 0036) stay as a second table under it, unchanged.

### 5.2 The navigation rail

Each tail is the state badge's word and icon at the right edge (12 px, as today). The item's own name
is not repeated in its tail.

| Item | Tail |
| --- | --- |
| **Checks** | The most serious non-zero count, in this order: `2 errors`, `3 failed`, `4 warnings`, `5 skipped`; none of these and the run is done: **Passed**; **Not checked**; **Checking…**; **Could not run** (the item is already named Checks). Tooltip and accessible name give the whole count line |
| **Build** | The readiness word from section 4: **Blocked**, **Do not issue**, **Partly checked**, **Ready**, **Not checked**, **Checking…**, **Checks could not run** (if 216 px cannot hold it the tail wraps to two lines, never an ellipsis; a check for the built app) |
| **Project** | `N errors`, `1 warning` or a tick named "No errors". Never "Ready" |
| **Parts** | Unchanged ("Not set up", `N errors`) |
| **Workbook preview** | No tail |
| **Panel layout** | No tail |

### 5.3 The status bar

The bar keeps its save state and path on the left. On the right, when a substation is open, one
**button** (a link styled as the library chip, 24 px minimum target) opens Checks: the icon of the
most serious state and the count line, or the readiness word when there is nothing to count.

| Readiness | Text |
| --- | --- |
| Blocked, Do not issue, or only warnings and skips | The count line: "2 errors · 3 failed · 4 warnings · 5 skipped" |
| Ready | "Ready" and, when any, " · 2 warnings" |
| Not checked | "Not checked" |
| Checking | "Checking…" with the spinner |
| Checks could not run | "Checks could not run" |

Accessible name: "Checks: 2 errors, 3 failed. Open Checks." With no substation open there is no
button; the bar keeps the project's counts out of it, because counts belong to a substation.
The label is 12 px and one line; the button never wraps and is the last item before the right edge.

### 5.4 Home and the Project lists

- **Home, Status column:** the project's readiness (the most serious of its substations, section 4)
  as a state badge, with the count line as the muted sub-line ("2 errors · 1 warning"). **Not
  checked** until the project's substations have an answer. The Library column carries the library
  note ("Built with 1.15.0, 1.18.0 installed"), so "Library out of date" is no longer a status.
- **Project › Substations, Status column:** the substation's readiness as a badge and its count line
  as the sub-line. A substation not yet run reads **Not checked**.
- **Both lists** use the same badge as the rail's Build tail, so "Ready" in a list and "Ready" on the
  rail are one fact.
- **Where the answer comes from** is for the screens' owners (open question 1): a list may start the
  checks for the rows it shows, one at a time and in the background, or leave them Not checked until
  the substation is opened. Either way the list never shows Ready for a substation it has not
  checked.
  **Built (M150, #513):** the list's call loads each project once for all its substations and takes each
  substation's readiness from that load, inside the same "could not run" guard as Checks, so a row's
  word is the one the rail would give and the list costs one load, not one per substation. A project with
  errors reads **Blocked** on each of its rows (section 4, "Project files").

### 5.5 The Build screen

Two sentences sit above the form, under the title, before any button.

**The readiness line** (banner, as the Checks banner, same words, with the action "Open Checks"):

| Readiness | Line |
| --- | --- |
| Blocked | `bad`: "**2 errors block the build.** Fix them under Checks, then come back." |
| Do not issue | `bad`: "**3 checks failed. Do not issue.** You can build a draft; Build as issued… will refuse." |
| Partly checked | `info`: "**3 checks skipped.** Build a draft to read the full report." |
| Ready | none (a ready screen needs no banner; the status line below says the rest) |
| Not checked | `info`: "**Not checked yet.** The build runs its own check report." |
| Checking | `info`: "**Checking…**" |
| Checks could not run | the failure block with Retry |

**The issue line** (plain 13 px text, `aria-live="polite"`, from G11): the register's revision and the
last recorded issue. The engine supplies the facts; the UI composes the sentence.

| Fact | Sentence |
| --- | --- |
| No issue recorded | "Rev A. Not issued yet." |
| Register rev is ahead of the last issue | "Rev B, not issued yet. Last issued: Rev A, 12 Nov 2026." |
| Register rev was issued, no change since | "Rev B was issued on 12 Nov 2026. Nothing has changed since." |
| Register rev was issued, changed since | "Rev B was issued on 12 Nov 2026. This substation was edited since." |

While design values are assumed (section 6.5) any of these sentences is followed by " 4 design values are
still assumed.", and the *Build as issued…* dialog repeats it above its description field. **Built (M182, #558):** the clause reads "2 design values are still assumed." or "1 design value is still assumed."; it informs and blocks nothing, and with nothing
assumed the line and the dialog read as before.

**Buttons.** "Build a draft" and "Build as issued…". With decision D2 (a) *Build a draft* is primary
and *Build as issued…* secondary; with D2 (b) they swap variants and the labels stay. A button that
cannot be used is shown disabled, and the reason is on the page, not repeated beside the button:

| Disabled | Reason |
| --- | --- |
| Both, Blocked | **No sentence beside the buttons.** The readiness line above the form already says it ("2 errors block the build. Fix them under Checks, then come back."), and each button's `aria-describedby` names its own line and the line's container (`#b-readiness`), so the reason is read when the button is focused. A second sentence ("Unavailable until the 2 errors are fixed.") said the same thing twice and went stale when the count changed (built in M143, polish L1.11) |
| Both, building | The busy label "Building…" |
| Build as issued…, already issued | "Rev B is already issued. Start the next revision to issue again." (built: "Rev 02 is already issued. …"; it read "… Change the revision in the register to issue again." before M170). The one-line note under each button (what it does) becomes this sentence for *Build as issued…*; it is the button's `aria-describedby`. **Start the next revision…** appears beside it for that case (below) |

**Start the next revision…** (plan N15, M170; built, no design before it). While the register's revision is already issued, a secondary button of that name follows the two Build buttons, with the muted note "Sets a new revision and issue
date on each document of this substation." Its dialog, toast and refusals: `components.md` "Start the next revision" and `editing.md` "Start the next revision". It is not offered while the revision is not issued, and it never writes a draft or an issue.

Each button has a muted note beside it that says what it does and is its description: "Writes the workbook to
check or share. Nothing is recorded." and "Writes the workbook, then records Rev B as issued." (the second reads
"the register's revision" when the register has none).

**The switches are two groups** (polish N17.8), each a `role="group"` named by its label and described by its note,
so a screen reader says what a switch does to later builds.

| Group | Note under its label | Switches | What a change does |
| --- | --- | --- | --- |
| **Optional sheets** | "Saved with this substation: every build includes these" | Add a Summary BOM sheet, Add a Notes sheet, Add an IED Schedule sheet (each with its one-line meaning) | Writes `output.include` at once, and a toast says what every build now does: "Summary BOM sheet added to every build" or "…left out of every build". A refused write puts the switch back and says why |
| **This build** | "This build only: not remembered" | Highlight cells changed since the previous issue (with the previous-issue file and the line that says which issue is compared), Open the workbook when it is written | Nothing is written. The choices go when the substation changes |

The two notes are the whole rule: a switch that is saved says so, and one that is not says so. No switch
sits in a group under a note that is untrue of it.

**The last result clears when an input changes** and the issue line takes its place; the result area
never says "written" about a file the inputs no longer match. The result banners are in section 6.1.

## 6. The wording other items use

Written here so G10, G11, G13 and G17 do not reword anything. Text in quotes is exact; `N` is the count.

### 6.1 G10 and G11: the build result and the two buttons

| Case | Banner | Text | Actions |
| --- | --- | --- | --- |
| Draft written, no failed check | `ok` | "**Draft written.** 118 KB · 7 sheets" and, when any, " · 2 warnings · 3 skipped" | Open workbook (primary), Show in folder |
| Draft written, `N` failed checks | `bad`, `role="alert"` | "**Written with 3 failed checks. Do not issue.**" | Show in folder, Open workbook (secondary) |
| Issued | `ok` | "**Rev B issued.** The next build compares with it." | as the draft |
| Issued refused, `N` failed checks | `bad`, `role="alert"` | "**Written with 3 failed checks. Do not issue.** Rev B was not recorded as issued." | as above |
| File open in Excel | `bad` | "**The file could not be written.** *Name* is open in another program, such as Excel. Close it there and try again, or save under a different name." (unchanged) | Try again, Save as new name |
| The build itself failed | the failure block (`components.md`) | | Retry |

- **Failures first.** In the red banner case the failed checks follow at once as a list, each with
  its item line and message, before the file path, the PDF export and the check report. Warnings and
  skipped checks follow the failures.
- **The workbook is not opened by itself** when any check failed, whatever "Open the workbook when it
  is written" says. The banner states it: "It was not opened because checks failed." The Open
  workbook button is secondary.
- **The red banner uses the existing `banner--bad` and `error` icon.** It is an alert and it is
  announced at once.
- **Draft against issued.** Only the issued build records the register's revision. The draft banner
  never says "issued", and the issued banner never says "draft".

### 6.2 G9: the three phrases the plan fixes

"**Not checked**" before the first run; "**Checks could not run**" when the run fails (with Retry);
"**Ready**" only as section 4 defines it.

### 6.3 G13: a skipped check

The engine writes one item for the whole group; the UI shows its text unchanged.

- Item: "Design basis". State: **Skipped**. Message: "**Design basis not stated: 3 checks skipped.**"
  then, in muted text, the names of those checks ("Purdue scope, time sync, vendor list") and the
  recovery "State the design basis to run them." The supply voltage check is not among them: it
  compares with the station's voltage where the design basis states none (ADR 0044).
- **As built (M118, ADR 0044):** the engine's text is "Design basis not stated: 3 checks skipped (Purdue scope, time sync, vendor list). State the design basis to run them". The item has **no subject** beside its check
  name, so the Item column prints "Design basis" once. A design basis with fields left empty names those fields: "Purdue scope and vendor list not stated: 2 checks skipped. State them under Design basis to run them". The checks that
  are skipped are three, not four: the supply voltage check left the list when G14 made it compare with the station's voltage where the design basis states none. A skipped item is not a pass, a warning or a failure: it cannot be accepted, does not fail
  the report and does not stop a build or an issue (Q116 (a)).
- Action: "Go to Design basis" (opens Settings, Design basis, on the first empty field).
- The same pattern serves every future skipped group: "<What is missing> not stated: N checks
  skipped." The engine owner writes the sentence; the screens show it.
- A skipped group makes readiness **Partly checked** and never **Ready**.
- **The first skipped group outside the design basis (plan N20, M176, #561): fibre cores.** Item: "Patch panel cores cover the fibre links". State **Skipped**. Message, as built: "Fibre cores of Hubbell FEUR96LCSM (PSA Cabinet - 001 and PSA Cabinet - 002)
  not stated: 1 check skipped. Set Fibre cores on the part in the Library to run it" ("the parts" when several). It is written only when a fibre link leaves the cabinets **and** a patch panel's part states no cores
  (in the shipped library 1 of 28 patch panels has none), and it **stands for one check** (`values.skipped` is 1), so the rail and the banner read "1 skipped". It follows ADR 0044's first rule, and so it too makes the substation
  **Partly checked** and never **Ready** (section 4), cannot be accepted and does not stop a build or an issue. **Built without an action button**: the row's action cell is empty, because the item names no field to go to
  (the "Go to Design basis" button is drawn only for an item with a field); the part is named in the message and the Library finds it (question 8 of section 9; `screens.md` M191-2).
- **The same check as a Warning (M176).** When no patch panel lacks cores and the links need more cores than the panels have: "204 fibre links leave the cabinets (204 single-mode) and need 408 cores, 2 a link, but the patch
  panels have 192: Hubbell FEUR96LCSM, 96 cores, in PSA Cabinet - 001 and PSA Cabinet - 002. Add a patch panel or pick one with more fibre cores on Parts, or under a hand-written panel's Devices › Add device." The rule as built: a link takes 2 cores
  (duplex); only the links that leave the line-up count (the L2 switches' L3 uplinks and the external links), not the cords between cabinets; one total against all cores, the single-mode and multi-mode split shown in the message; the substation's
  total, not per side. **No item at all** when the links fit, when there is no patch panel or when no fibre link leaves, so a passing substation shows no new row. The row's state is Warning, its action cell is empty, and nothing is a field to go to.

### 6.4 G17: the layout screen and its box

- **The screen is "Panel layout"; the box is titled "If the panels were laid out automatically".**
  The title is a `h2` of the box; the box is not called "the checks" anywhere (no "from the checks",
  no "check report").
- **The box is not a blocking error.** It is a bordered section on `surface` (hairline border, 4 px
  radius), not a `banner--bad`, not `role="alert"`, with no red fill. A muted lede under the title:
  "A trial layout built from Parts, not your panels. The Checks screen covers the panels as they are
  saved." For a substation with generated panels the second sentence reads "The panels are generated
  from Parts, so Checks lists what the layout would write."
- **Rows** inside it use the `info` icon and no colour: "Would be an error: *sentence*" or "Would be a
  warning: *sentence*", then "Go to the row". Each sentence is the engine's and follows section 7. A
  panel that would overflow reads "Would be an error: Panel PSA Cabinet - 001 needs 35 U and has 32
  U. Move a device to PSA Cabinet - 003, or raise the rack space under Settings, Design basis."
- **Counts on the elevation header** are "N problems, see above" and "No problems" (the second line
  that keeps the frames aligned); "35 of 32 U used" stays in `dangerText`, because it is a measured
  fact of the trial layout.
- **The box never feeds readiness.** No count in the rail, the status bar or the lists comes from it.

### 6.5 N8: design values the app filled in (M126)

Plan N8, decision D8 (a). A new blank substation starts with its design basis filled in from the previous
substation of the project (else from the engine's standard values), and every filled-in value is marked
**Assumed** until the engineer confirms or changes it (`editing.md` "New substation: two steps"). Checks
says so with one row. The engine writes the row; the screens show its words.

**Status (M191):** built in #544 (M163); ADR 0046 (how an assumed value is stored: a comment in the substation file) is accepted. Its Checks row reads one Warning, "Design basis not confirmed: N values are assumed. … Confirm them or change them", with the action
**Go to Design basis** and no *Accept…*. The Parts setup card's "Confirm the design basis" step (M176, #561) and the clause on Build's issue line and in its dialog (M182, #558) are built too; `editing.md` "New substation: two steps" and `screens.md` "Departures in the built app" give their words.

| Part | Text |
| --- | --- |
| Item | "Design basis" |
| State | **Warning** (it runs the checks on assumed values; it does not skip them, and it never blocks) |
| What it found | "**Design basis not confirmed: 4 values are assumed.**" then, in muted text, "DC voltage, time sync, Purdue scope and vendor list were filled in from GIS Substation 01. Confirm them or change them." One value reads "1 value is assumed" and "was filled in". When no substation was the source the sentence says "were filled in with the standard values" |
| Action | "Go to Design basis" (opens Settings › Design basis on the first Assumed value). *Accept…* is not offered: confirming the value is the fix, and an acceptance would hide a guess |
| Counts | One warning in the count line, whatever the number of values. It leaves the list, and the row "Design basis confirmed" joins the Passed rows, when the last value is confirmed |

- **Skipped against Warning.** A value nobody stated (a substation from before D8, an emptied field, a
  value the engine has no standard for) keeps the Skipped row of section 6.3. A new substation therefore
  has one Warning and no Skipped row for the design basis, unless a value has no standard: that value stays
  "Not stated", carries no Assumed mark, and its check is Skipped.
- **Readiness does not change.** Warnings never change it (section 4): a substation whose only warning is
  this one reads "Ready · 1 warning". The Build screen's issue line adds a clause, "4 design values are
  still assumed." (**built, M182, #558: "Rev 02. Not issued yet. 2 design values are still assumed."; "1 design value is still assumed."; with none assumed the line reads as before**), and the *Build as issued…* dialog repeats it above Description; it does not refuse (open question 6).
- **The individual checks keep their own words.** The supply check, the scope check and the vendor-list
  check do not add "(assumed)" to their messages: the one row says it once.
- **Where the mark shows:** the dialog's second step, Settings › Design basis, the Parts setup card
  ("Confirm the design basis"), this row. Nowhere else.

## 7. Writing a message

A message shown on a screen has the pattern: **where, what is wrong, what to do.** Short, in the
engineer's words, no codes.

> *Panel PSA Cabinet - 001:* the main MCB is set to 7 A, but the MCB set has only 6, 10 and 16 A.
> Choose one of them.

| Part | Rule |
| --- | --- |
| Where | The panel by its name, a device by make and model then BOM tag in brackets ("SEL SEL-2488 (PSA1-GPS-01)"; the tag alone when no make and model is known), a loose line by "Loose material, item 3 (Cable manager)". Never the panel id (`psa1`), never a list index. A row that shares its label with another is named as Parts names it, all numbered ("Monitor 2"; `components.md` "Part row", "Names of rows"), and a unit of a row with several adds "(2 of 3)", counted per side, "(2 of 3, side A)" when the side is named. The Item column carries the same thing, so the message does not repeat it when the Item says it. **One name for a row, written once** (`engine/names.py`, M146): the engine's sentences (the layout's, the waist warning), a Parts override's label on Checks ("Unit power, I/O rack (SEL SEL-2240)") and a problem's place ("Parts, Fibre patch panel (Hubbell FEUR96LCSM)") take the row's name from the same function the Parts page calls, so a row is never "L1 switch" on one screen and "unit 2" on another |
| What is wrong | The field by the label on its screen ("Main MCB rating", "Fed from"), the value as typed, the rule in a clause. Units with numbers (7 A, 35 U) |
| What to do | One imperative sentence, with the choices when they are few ("Choose one of them"; "Pick a panel from the list") |
| Never | YAML keys, file names, `file:line`, Python or engine exception text, "internal", error codes, a stack |

Before and after, from the plan's examples.

| Before (an engineer reads this today) | After |
| --- | --- |
| `main_mcb_override_a: 7 is not one of 6, 10, 16` on `psa1` | Panel PSA Cabinet - 001: the main MCB is set to 7 A, but the MCB set has only 6, 10 and 16 A. Choose one of them. |
| `Loose_material.items[0].fed_from` names an unknown panel | Loose material, item 1 (Cable manager): Fed from is "psa9", and no panel has that name. Pick a panel from the list. |
| "internal" | Something went wrong inside the app while reading the panel. Nothing was changed. Try again, and if it happens again copy the details and send them to the person who supports this app. |
| `A RUGGEDCOM part: SFP of another make` | SEL SEL-2743 (PSA1-SW-01) takes SFPs of another make (Siemens 6GK6000-8FG51-0AA0). Pick an SFP from the same make, or accept this warning with a reason. |

**Built (M162, ADR 0045; M172).** The rule is the one above, applied to every check's message and every stop of the engine. A check's message names a part by make and model, a cabinet by its name, a field by its label on
the screen where it is set, and the place to fix it as a path of screens ("Project › Documents"); it has no input key, no file name, no id and no plan, question or ADR number. Where the Item cell's subject is a key (a Parts row's id, a part id,
a document key) the check carries `subject_name` and the screen prints it, because an acceptance and an override's reason are stored under the key. Examples of a check, as built:

> The main MCB is set to 16 A, but the rule gives 10 A for ΣQ 7.05 A. Remove the override, or accept it with a reason.
>
> 2 device units share this tag (PSA Cabinet - 001, PSA Cabinet - 002): give each its own.
>
> The document number is still TBD. Type it on Project › Documents before issuing.

Examples of the engine's stops, as built (what Checks shows under "The checks stopped inside the app. Nothing was changed." and what the command line prints):

| Stop | Sentence |
| --- | --- |
| A substation with no panels | GIS Substation has no panels yet. Add its equipment on Parts, or add a panel on Panels. |
| A first number below its level's | PSA Cabinet - 001: Ruggedcom RST-2228 has First number 5, below 11, the first number of its level. Raise it or clear it. |
| A part the library lacks | "NOPE" is not in this library. Pick another part. |
| Single-fed loads without diodes | PSA Cabinet - 003: Change-over diodes is set to No, but these single-fed loads need them: Annunciator Ultraview NAP-K55. Set Change-over diodes to Automatic under Panels › PSA Cabinet - 003 › Options. |
| An unknown busbar | PSA Cabinet - 001: "earth_bar" is not one of the library's busbars. Choose the grounding busbars from the list under Panels › PSA Cabinet - 001 › Options. |
| No MCB rating large enough | PSA Cabinet - 001, PSA1-Q1 and PSA1-Q2: The Schneider Acti9 2P MCB set has no rating of at least 17.30 A; its largest is 16 A. Add a larger rating under Library › Catalogues › MCBs. |
| A blank substation's layout (M177, #562) | GIS Substation has no L1 switch yet. Pick its parts on Parts and save them. (It read "the substation has no l1_switch entry yet".) |
| An SFP the network step cannot use (M176, #561) | PSA Cabinet - 001: the SFP chosen for the 1G MM ports of PSA1-L2-ESW-A01 (Ruggedcom L2), Ruggedcom SFP-FX, is not a 1G MM SFP. Choose another SFP for them on Parts. (It read "PSA1-L2-ESW-A01: SFP SFP-FX is not 1G MM"; the network step's other two stops name the cabinet, the part and one fix the same way.) |
| A heater with no rated power (M181, #560) | … No automatic rating: the heater part, <make model>, gives no rated power on an AC supply. Set its Rated power in the Library, or type the Heater breaker rating under Panels › <cabinet> › Options. A rating typed there clears the stop |
| An override on a strip the panel no longer has (M181, #560) | … Clear it under Panels › <cabinet> › Terminals, which lists it, or give the panel that strip again. It names every stray at once |

The rest are in the pull requests' tables. One stop is a backstop: the loader refuses an unknown busbar, a housekeeping part the library lacks and a rating the set lacks before the engine runs, so the app seldom reaches them. The panel editor's Terminals tab,
which used to say "The strips show once the engine runs on this substation.", says "The strips cannot show while the automatic values for this substation are stopped. The note above says why." (plan Q172 (2)).

**What the app owners build.** The engine and the API must hand each message the parts it needs (panel
name, device make and model with the BOM tag, field label), not the id or key; the screen puts them
together and never looks a name up from a key itself. A message that arrives with only a key is a bug
to report, and the failure block's Copy details (`components.md` "Failure block") carries the raw text for the log.

### 7.1 When the engine stops: the sentence in words, the engine's own sentence under it

The engine can stop on a substation it was handed (a part it cannot find, a rule it cannot satisfy). Built in
M143 (Checks) and M148 (Spares), from one function (`output.stopped` in `src/bomgen/app/output.py`) so both say
it the same way. The rule, for every screen that shows an engine's answer and may get a stop instead:

1. **The first sentence is fixed and in words:** "**The checks stopped inside the app. Nothing was changed.**"
   On Spares "The spares list stopped inside the app. Nothing was changed." The pattern is "The *what* stopped
   inside the app. Nothing was changed." It never says "engine", "exception", "internal" or "error" (section 7
   "Never"), and it says that nothing was written, because that is what the engineer fears.
2. **The engine's own sentence stays on the screen, under it, as a muted 12 px line** (`PSA Cabinet - 001: "earth_bar" is not one
   of the library's busbars. Choose the grounding busbars from the list under Panels › PSA Cabinet - 001 › Options.`), **and goes with the Copy details button.** The reason is practical: the engine's sentence
   very often *names what to fix* (the part, the busbar, the rule), and a screen that hid it behind the fixed
   sentence would leave the engineer with "something went wrong" and no next step. This is the one place a raw
   engine sentence is shown. It is allowed because it is a sentence the engine wrote to be read, not a key, a
   path or a stack; section 7 "Never" still holds for everything else (no file name, `file:line` or exception
   class). If the engine's text is such a thing, it is a bug in the engine's message, reported through Copy
   details, not a reason to hide the rest. **Since M172 (ADR 0045) every stop is written by the rule of section 7**: the cabinet by its name, the part by make
   and model, the field by its label, and where to fix it as a path of screens; the old sentences that led with a panel id or a key ("psa1: busbar 'earth_bar' is not in the library catalogue") are gone. The built sentences are
   in the tables of ADR 0045 and of the two milestone pull requests (#538 the lead's modules, #543 the panel's kit, breakers, terminals and busbars); examples are below.
3. **Copy details copies both lines** (the fixed sentence, then the engine's), says "Copied" in a toast, and is
   shown only when the engine gave a sentence.
4. **Where it sits.** On Checks: one row of the table, Item "Engine checks", State **Not checked**, the fixed
   sentence in "What it found" with the engine's line under it, and Copy details in the Action cell (accessible
   name "Copy details: Engine checks"). On Spares: a `bad` banner "**Nothing to show.**" with the same two lines
   and the actions Open checks and Copy details. A screen with its own page-level block uses the failure block
   instead ([`components.md`](components.md) "Failure block"): the block is for a *call* that failed; a stop is
   an answer ("the engine says no"), and the page around it still loads.
5. **Readiness counts a stop as one error.** `output.readiness` counts a stop as an error, because a build cannot
   run without the engine; the rail and the Checks banner therefore read **Blocked**, "1 error blocks the
   build". The row itself reads **Not checked**, since no check was made. See the open question in section 9
   (7) and "Departures" in `screens.md`.

### 7.2 A label stands for its subject: a row that prints a label does not print the subject

A check item has a *subject* (the thing it is about) and may have a *label* (the words the engine gives it). The
Checks table prints the label when there is one and the subject only when there is none (`itemName`,
`itemWhere` in `screens-verify.js`). So **a label the engine writes must carry everything the subject
carried**, or the row loses it. This is the trap that sent M133 and M142 back in review:
a mistyped key lost its key, file and line; a branch MCB's label lost the breaker's tag.

The rule for every new label (a check, a problem, an override, a summary line):

- **Put the subject's identity in the label**, in the engineer's words: the tag of the breaker, the device by
  make and model, the field's label on its screen.
- **Built example (M142, #503).** A branch MCB's check has the subject `PSA1-MCB-04` and the label "Branch MCB
  PSA1-MCB-04 for power supply 1 of SEL SEL-2488 (PSA1-GPS-01)": the breaker's own tag first, then its load by make
  and model, the supply and the unit's tag. The BOM description and the check message are unchanged.
- **When the engine has no label** the screen falls back to the check's own name and prints the subject on
  the second line, so a new check with no label still reads; it never reads blank.
- **Test it on the screen that prints it**: open Checks, read the Item column alone, and ask "could I find the
  row from this line?" If the answer needs the subject, the label is not finished.

## 8. The new screen names

Decided by Ali on 2026-11-27 (plan G17, UI 15):

| Old name | New name | Route (unchanged) | Rail icon (unchanged) |
| --- | --- | --- | --- |
| Device preview | **Panel layout** | `#/device-preview` | `elevation` |
| Preview | **Workbook preview** | `#/preview` | `preview` |

The routes and the icons stay, so a bookmark, a deep link and the code's route keys do not change.
"Panels" (the board) is a third screen and keeps its name; its page title and the rail item "Panels"
sit directly under "Panel layout", so the two must not be confused in prose: "the Panels board" for
the board, "Panel layout" for the front views.

Rename list for the agents that build G17. **A** is an app string, **C** a code comment or docstring
(optional), **T** a test that asserts the old text and must change with the string. Line numbers are
`main` at `676998e`.

| Where | Old text | New text | Kind |
| --- | --- | --- | --- |
| `src/bomgen/app/ui/ui.js:151` | rail item "Device preview" | "Panel layout" | A, T (`test_app_ui_assets.py:605`) |
| `src/bomgen/app/ui/ui.js:157` | rail item "Preview" | "Workbook preview" | A |
| `src/bomgen/app/ui/ui.js:133` | comment "Device preview waits for the first parts" | "Panel layout waits…" | C |
| `src/bomgen/app/ui/screens-device-preview.js:139` | page title "Device preview" | "Panel layout" | A |
| `src/bomgen/app/ui/screens-device-preview.js:141` | "Generating the preview…" | "Laying out the panels…" | A |
| `src/bomgen/app/ui/screens-device-preview.js:143` | "No preview." | "No panel layout." | A |
| `src/bomgen/app/ui/screens-device-preview.js` (the warnings banner) | "N warnings from the checks" | the box of section 6.4 | A |
| `src/bomgen/app/ui/screens-device-preview.js:97` | "N errors, see above" / "No errors" | "N problems, see above" / "No problems" | A |
| `src/bomgen/app/ui/screens-device-preview.js:1,236` | comments | "Panel layout" | C |
| `src/bomgen/app/ui/screens-preview.js:37,39,44,66` | page title "Preview" | "Workbook preview" | A |
| `src/bomgen/app/ui/screens-preview.js:45` | "Nothing to preview." | "No workbook preview." | A |
| `src/bomgen/app/ui/screens-panel-editor.js:222` | button "Preview BOM" | "Show in Workbook preview" | A |
| `src/bomgen/app/ui/screens-panel-editor.js:212,213` | banner and button "Open Device preview" | "…on Panel layout or the board", "Open Panel layout" | A |
| `src/bomgen/app/ui/screens-panel-editor.js:271` | "Move or pin them on Device preview or the board." | "…on Panel layout or the board." | A |
| `src/bomgen/app/ui/screens-panel-editor.js:275` | button "Show on Device preview" | "Show on Panel layout" | A, T (`test_app_ui_assets.py:868`) |
| `src/bomgen/app/ui/screens-panel-editor.js:5,27,280` | comments | "Panel layout" | C |
| `src/bomgen/app/ui/screens-parts.js:490` | button "Generate preview" (and its disabled twin) | "Show panel layout" | A, T (`test_app_ui_assets.py:545`) |
| `src/bomgen/app/ui/screens-parts.js:532` | comment | "Panel layout" | C |
| `src/bomgen/app/ui/screens-loose.js:111` | link "See it in Preview" | "See it in Workbook preview" | A |
| `src/bomgen/app/ui/screens-projects.js:64` | step "Check, preview and build the workbook" | unchanged (a verb, not the screen) | none |
| `src/bomgen/app/ui/drag.js:1` | comment | "Panel layout" | C |
| `screens-parts.js:1`, `screens-device-preview.js:1`, `test_app_ui_assets.py:384,572` | references to `components.md` "Parts and Device preview" and `screens.md` "Device preview" | `components.md` "Parts and Panel layout" and `screens.md` "Panel layout" (the headings are renamed in this change) | C |
| `src/bomgen/app/api.py:1703, 2110`, `device_preview.py:1`, `preview.py:1`, `engine/preview.py:1`, `models/preview.py:1` | docstrings | "Panel layout" and "Workbook preview" | C |
| `README.md:60` | "Checks, Preview and Build show…" | "Checks, Workbook preview and Build show…" | doc |
| `README.md:94` | "Preview tab" | "Workbook preview tab" | doc |
| `README.md:109` | "the Device preview page draws…" | "the Panel layout page draws…" | doc |
| `tests/unit/README.md:95` | row text "the device preview" | "the panel layout" | doc |
| `docs/ui/prototype/ui.js:123,128`, `screens-device-preview.js:89`, `screens-output.js:43`, `screens-parts.js:131`, `screens-project.js:94` | the same labels | the new names, when the prototype is next opened for design work | prototype |

This page and the other files of `docs/ui` (`screens.md`, `components.md`, `editing.md`,
`README.md`) already use the new names as the screens' titles; their old names appear only as "(was
Device preview)" so a reader of an older ADR can find them. The ADRs, plans and handoff notes keep the
names they were written with.

## 9. Open questions

1. **Home and Project lists: who runs the checks?** (a) Run them in the background for the substations
   a list shows, one at a time, so a row says Ready only when it is. (b) Leave a row Not checked until
   its substation has been opened. **Recommended: (a).** A run takes 0.02 to 0.03 s, so a Home with 20
   projects of 5 substations costs about 3 s in the background, and (b) leaves most rows reading
   "Not checked", which is honest but unhelpful.
2. **One table or two on Checks?** (a) One table, as section 5.1. (b) Keep Problems and Engine checks
   as two tables with the new words. **Recommended: (a)**; the engineer's question is the same, and
   the one Item column is the plan's own ask.
3. **Should a skipped check stop "Build as issued…"?** (a) No: it warns in the dialog. (b) Yes, as a
   failed check does. **Recommended: (a)**, because the engine decides what stops an issue and the
   plan does not ask for a change; the issue dialog repeats "3 checks were skipped".
4. **The rail's longest tail** ("Checks could not run" beside "Build"). If 216 px cannot hold it, the
   fallback is "Could not run". Decide on the built app at 125 % scaling.
5. **Copy details** on the failure block is a new small capability. If Ali prefers no clipboard action, the
   failure block loses that one button and nothing else changes.
6. **Assumed design values and readiness** (section 6.5, plan N8). **Answered (a), as recommended, and built (Q135 (2) (a)).** (a) A Warning that never changes
   readiness: "Ready · 1 warning", with a clause on the Build issue line and in the issue dialog.
   (b) Count them as Partly checked, so the substation never reads Ready while a guess stands.
   (c) Refuse *Build as issued…* while a value is assumed. **Recommended: (a).** The checks did run, on
   values the engineer can see and change, and (b) and (c) make a quick substation look broken for the
   whole time between creating it and reading its design basis. If a wrong supply voltage is the risk
   Ali worries about, (b) is the next step up, not (c): an issue must stay possible.

7. **A stopped engine: Blocked with a Not checked row?** (section 7.1 rule 5) Built: the banner says "1 error blocks
   the build. Fix it below" and the one row below says **Not checked** with the stop sentence, and has no field
   to go to. (a) State the stop as its own **Error** row ("Engine checks", "The checks stopped inside the app.
   Nothing was changed."), so the count, the banner and the row agree. (b) Keep the row Not checked and change
   the banner for this case to "The checks stopped. The build cannot run." **Recommended: (a)**: the count already
   treats the stop as an error, the build is blocked, and a row in a different state from the banner above it is
   the contradiction this page exists to remove. Neither changes the engine.

8. **The fibre-core row's Skipped item has no action** (M176, #561; section 6.3). It tells the engineer what to do, "Set Fibre cores on the part in the Library", names the part by make and model and gives no button: the "Go to Design basis" button is drawn only for an item
   with a field to go to, and this item has none. The engineer finds the part in the Library by hand. (a) **Add an action, "Open in Library"**, that opens the Library on the named part (a part id in the item's values; the Library's own search and *Where used* link back).
   (b) Leave it: the message names the part and the Library searches by make and model. **Recommended: (a)**, because this is the one Skipped row the engineer is asked to act on that has no way to the place, and states.md 6.3 says a skipped row says what it needs *and where to state it*; it costs one value in the engine's item and one button.

## 10. Where this page is used

[`components.md`](components.md) "Failure block", "Status bar", "Navigation rail";
[`screens.md`](screens.md) Home, Project, Checks, Build, Panel layout, Workbook preview;
`design-language.md` principle 5.
