# STATE

Where the project stands, what each part of the code does, and what is known to be missing. Read it
first, then [NEXT.md](NEXT.md), [LESSONS.md](LESSONS.md) and [CHECKPOINT.md](CHECKPOINT.md).

Stable knowledge stays where it lives ([`CLAUDE.md`](../../CLAUDE.md), [`docs/plan.md`](../plan.md),
[`docs/spec/`](../spec/), the ADRs in [`docs/decisions/`](../decisions/)); these files link to it
rather than copy it.

## 1. Overview (2026-11-04)

- **v0.9.0 is released** (#578, 2026-11-29, `b3039cd`) with `bomgen-setup-0.9.0.exe` and the
  same shipped library as v0.8.0: https://github.com/alialyami90/BOM-generator/releases/tag/v0.9.0. It ships M176 to M191 (#557 to #576; changelog
  section #577), listed in the next bullet.
- **What v0.9.0 added to the code** (M176 to M182, #557 to #563): the check
  `fibre_cores` (`checks.fibre_core_checks`; a Skipped item outside the design basis);
  `App.nextRevision(sub, after)` and `issued_rev` on the project page's substation rows;
  the endpoints `rack_place` (`engine.layout.landing_tops`) and `library_part_picker`;
  `library_edit.in_use(part_usage(...))` for Health (`health.parts_in_use` is gone);
  `HousekeepingBranch.rule_rating_a` 0 for no rule, `ac_dist.kit_loads`,
  `terminals.StrayStripOverridesError`, `stray_strips` on the panel page; `supply_note` on
  a Parts row; a `line` beside `does` on the racks' registered key rows; the `spares`
  reply without `parts`. Then M183 to M190 (#564, #566 to #572): the picker in `picker.js`
  with `App.substationParts` (endpoint `substation_part_picker`, `parts.as_ordered_options`)
  beside `App.allParts`; `App.partUsage` and `App.showWhereUsed` (the editor and the Library
  share one usage scan per visit); `App.rowMenu` items take a `key`; Loose material's page
  without `data_quality`; the `panel_parts` endpoint and `library_device`'s `part_names` are
  gone; `round_trip.set_comment` ends a new comment's line.
- **v0.8.0 is released** (#555, 2026-11-29, `fbd76b8`) with `bomgen-setup-0.8.0.exe` and the
  same shipped library as v0.7.0: https://github.com/alialyami90/BOM-generator/releases/tag/v0.8.0. It ships M162 to M175 (#534 to #553; changelog
  section #554): the check and stop messages in words (ADR 0045), the Keys and words dialog
  (`keys.js`, `App.registerKeys`), the Library list's search and filters (`library_list`),
  the detail pane and where used (`library_detail.py`, `library_part_figures`,
  `library_part_usage`; `library_overview` is 6 KB), the device editor's seven fields, the
  Parts rows and the one part picker (`part_picker`, `App.partField`), one rack (`App.rack`
  in `drag.js`; `next_place`, `rack_blocks`; a pin is a panel and a `top_u`), the
  new-substation setup (ADR 0046: `# ASSUMED` marks), *Start the next revision*
  (`revision.next_rev`, `io/fields.set_fields`), spares for catalogue lines (ADR 0047:
  `spares_policy.families`, `family_percent`), a note alone as a change (ADR 0037
  amended), `App.renderSoon`.
- **v0.7.0 is released** (#531, 2026-11-29, `f8af61b`) with `bomgen-setup-0.7.0.exe` and
  psa-devices 1.31.0: https://github.com/alialyami90/BOM-generator/releases/tag/v0.7.0. It ships M96 to M105 and the gap closure's work (#445 to #531,
  CHECKPOINT.md has the list; changelog section #530). The must-do list is 20 of 20.
  psa-devices' version is written once in `data/library/VERSION` with its notes in
  `data/library/NOTES.md` (N5). New since v0.6.0, in short: the check status `skipped` (ADR
  0044) and the check `commodity_role` (N14); the checks `supply`, `sfp_make`,
  `sfp_choice` and `ac_main`, and `dc_main`'s branch warning; `App.failure` (the failure block),
  focus kept across a redraw and the 960 x 480 page floor in `ui.js` and `styles.css`; an issue
  record's `inputs_sha256`; `io/yaml_source.py` on libyaml; the screens named Panel layout and
  Workbook preview (routes and files keep their names); `docs/ui/states.md` and
  `docs/ui/polish-v07.md`; `bomgen.app.output.readiness` and the shell's one checks answer
  (`App.checks`, `App.readiness`, G9); `engine.layout.Names` and `make_model`, with
  `part_name` on board and preview units (M132); `settings.json` in the app home for a
  dismissed library banner (M129) and the theme (`app/settings.py`, M137); `readiness` on
  each row of the Home and Project lists (`app/projects.py`, G9); function tags written by
  `data/library/build.py` `_tags` (M101); `label`, `where` and `panel_name` on every located
  problem and `label` and `panel_name` on every check item, made by `described()` in
  `app/substations.py` (M133); the parsed device records cached in
  `library_store/device_db.py`, read-only (M138); one numbering of rows that share a label,
  `numbered_labels` in `app/parts.py` with `row_names` and `unit_name` in
  `app/device_preview.py` (M139); `BranchMcb.make_model` (M142); the row labels and their
  numbering in `engine/names.py`, which the engine and the app both import (M146);
  `output.loaded_readiness` and `output.stopped` (M143, M148); a new part's `draft` state
  (M149); the shared spacing classes and the style-attribute ratchet test (M145); a model
  error worded by kind in `io/errors.py`, with a sentence for every pattern a model uses
  (M156); `reason` and `detail` on every reply that can carry an engine stop (M151);
  `PanelFill.away_from_waist` and `engine.layout.unit_names` (M152); `App.rowMenu` and
  `toastLane` in `ui.js` (M157, M161); the loader's reference messages in words, with
  `unknown_busbar` shared by the loader (M158). The
  sections below are
  not rewritten for these yet.
- Repo `alialyami90/BOM-generator`, default branch `main`, at `6bc9721` (#392, the v0.5.0
  release). Check open PRs with `list_pull_requests` before starting.
- **Where work runs (2026-11-10):** Claude cloud sessions and GitHub Actions, with Ali's Windows
  PC only for what needs Excel or a person at the screen (NEXT.md §1). The main session is the
  lead; the nine agents are in `.claude/agents/` (`CLAUDE.md` "Agents") and their state in
  [CLI-HANDOFF.md](CLI-HANDOFF.md).
- **v0.6.0 is released** (#415, 2026-11-19, `ecef241`) with `bomgen-setup-0.6.0.exe` and
  psa-devices 1.18.0: https://github.com/alialyami90/BOM-generator/releases/tag/v0.6.0. It
  ships M82–M87, M89, M90, M91 and M95 (#397–#411), Ali's six points on v0.5.0. Changelog
  section #414.
- **v0.5.0 is released** (#392, 2026-11-04) with `bomgen-setup-0.5.0.exe` and psa-devices 1.17.0.
  It ships M70–M81 (#373–#389; `plan.md` "M70–M81" has
  each PR number and the coverage table of the workflow review): panel and row notes with a
  Notes sheet (M70, M71), switch counts and the port budget (M72, Q72), RedBox and media
  converter roles (M73, ADR 0038), steering and rack priority per row (M74, M76), PANEL row
  details and nameplate text (M75), overrides in Checks with reasons and the Revision History
  OVERRIDES column (M77, ADR 0040), PDF export (M78, ADR 0039, Q73), mark as revised with a
  change list (M79), the IED Schedule sheet (M80) and function tags (M81, psa-devices 1.17.0).
  The golden values are unchanged except five more `override` passes in the check counts.
  reportlab is a new runtime dependency (M78).
- **v0.4.0 is released** (#370, 2026-11-04) with `bomgen-setup-0.4.0.exe` and psa-devices 1.16.0.
  It is the engineer-controlled workflow, M48–M69 of the
  [agent implementation plan](../superpowers/plans/2026-11-03-agent-implementation-plan.md)
  (#318–#367; ADRs 0031–0037 Accepted; Q62–Q71 answered), delivered by five parallel workstreams
  whose checkpoints are in CHECKPOINT.md: W1 Library M67–M69, W2 Issue outputs M63–M66, W3 Panel
  detailing M50 and M56–M58, W4 Parts and network M49 and M59–M62, W5 Setup and design basis
  M51–M55, plus the lead's M48 (#321). Every new input is unset in `examples/`, so the golden
  values are unchanged. The review points M48–M69 left out are planned as M70–M81 in `plan.md`
  (#364, with a coverage table of the review); they are merged, see above.
- **v0.3.4 is released** (#314, 2026-11-01) with `bomgen-setup-0.3.4.exe` and psa-devices 1.15.0.
  It finishes the v0.3 roadmap, M35–M47 (#297–#313): the spec's "Automatic panel layout" section
  (M35, ALI-14), Library › Catalogues brand editing (M36), Settings YAML apply and defaults
  (M37), monitor and keyboard parts, Parts "Not set up" and generated-panel numbering in the app
  (M38), desktop conveniences (M39), the derived DC MCB choice (M40), alternatives' power and
  di_inputs with the M14 generator in the repo (M41), no published inrush to apply (M42),
  alternatives' own descriptions (M43), and the fixes from a fresh-project pre-release check
  (M44 tags for the contractor's networked parts, M45 annunciator to loose material and the
  `untagged_device` warning, M46 a missing SFP located on Parts, M47 numbering polish). The
  recheck is in `/mnt/project-files/pre-release-check/findings-2.md` (clean). Ali's open
  questions are in the Claude Doc "v0.3.4 review list"
  (https://claude.ai/artifact/M6ZNouNYca7EJ8qdPaS3BV).
- **v0.3.3 is released** (#294, 2026-11-01) and completes the audit's fix plan: M30 device tags
  (#287, ADR 0030 Accepted; edge cases Q56–Q60 keep today's tags, #289), larger fans in
  psa-devices 1.11.0 (#292: Rittal SK 3244.500 485 m³/h and SK 3244.100 520 m³/h; the IP 51
  SK 3245.500 left out; ADR 0029 Accepted, #291), the console sheet's 53.1 pt header (#293, Q61,
  read as the `kind: console` panel), and docs #288 (spec tag section), #290 (plan and backlog
  catch-up). Still open from the audit: the auto-layout rules in the spec (ALI-14).
- **v0.3.2 is released** (#280, 2026-11-01), the first batch of fixes from Ali's specs-vs-app audit
  ([Claude Doc "Audit: specs vs app (v0.3.1)"](https://claude.ai/artifact/5JGc6RakHiQyFunApSao4H)). It
  carries M27 new substation from first parts to Build (#272), M28 psa-devices 1.9.0 (#270, #271,
  #275), M29 unsaved-changes prompt and app polish (#274), M31 L2 link inputs on Parts with category
  defaults (#283, #284), M32 panel editor (#281, #282), M33 sheet consistency (#273, #285), M34
  larger fans (#278, ADR 0029 Proposed; no library lists a larger fan yet) and #277. Ali rejected
  ADR 0028 (Power Consumption P follows the branch MCB), so #285 put P back to `=ROUNDUP(O,0)` and
  V to 125/230 before the release. Ali confirmed "bigger fan per cabinet" for ENG-6.
- **Part picking, M19–M26 (2026-10-31).** Ali's feedback on v0.2.1, designed in
  [`part-picking-design`](../superpowers/specs/2026-10-31-part-picking-design.md), questions Q42–Q53.
  All merged:
  - M19 Panels board pointer drag (#238).
  - M20 part overrides, BOM part number and SFP choice as derived parts (#239, ADR 0024).
  - M21 panel priority and waist-height placement (#241).
  - M22 Parts page and Device preview design (#240).
  - M23 Parts page replaces Network (#244), plus a cable manager per network device (#243) and the
    M23 follow-ups (#250).
  - M24 Device preview: the engine (#245, `top_u` pins and `engine/preview.py`) and the app (#247).
  - M25 one AC branch MCB per VAC device (#248, ADR 0025), shown in the preview (#252).
  - M26 device nameplates (#253, ADR 0026): a group H row per panel and a Nameplates sheet.
  - The shipped library went psa-devices 1.2.0 (#249) → 1.3.0 (#251, twelve researched parts in
    `data/library/additions.yaml`) → **1.4.0** (#253, the nameplate part and role).
    `examples/project.yaml` pins it, and the app tests read the version from there.
- **v0.3.0 is released** (#263, tag on `46fcbe2`, release run 41234995752), with
  `bomgen-setup-0.3.0.exe` and `default.bomlib` built from psa-devices 1.6.0. It holds M19–M26 and,
  after #255: #256 (Preview shows the Nameplates sheet), #257 (psa-devices 1.5.0, Hager MCN and NCN
  AC MCB sets), #258 (2.5G, 5G and 25G port speeds, never sized for SFPs, ADR 0027), #259
  (psa-devices 1.6.0, FortiGate 401G and 701G), #260 (the list of what goes back to the contractor)
  and #261 (the changelog section).
- **v0.3.1 is released** (#268, tag on `f0fa53c`, release run 41241782759), with
  `bomgen-setup-0.3.1.exe` and `default.bomlib` built from psa-devices 1.7.0. It adds #265
  (psa-devices 1.7.0, 21 Hubbell FEUR fibre shelves as `patch_panel`), #266 (ADR 0027 Accepted) and
  #267 (Settings and Parts crashed with "StopIteration:" on a new, blank substation: `parts_page`
  sized SFPs through `layout_preview`, which needs the switches; it now skips that with no
  equipment). `pyproject.toml` and `bomgen.__version__` are `0.3.1`.
- **Gate on Windows, `3fff89d` (2026-11-11, Ali's PC, Python 3.13):** ruff, ruff format and mypy
  pass; pytest has **3622 passed, 16 skipped, 0 failed** in about 5 min 40 s. The first run
  that morning, on `246eecb`, had 16 failed; M95 (#405–#407) fixed twelve test faults and two
  faults of the app and added the CI job `test-windows`, so CI now runs the suite on Linux
  and on Windows.
- **Gate on `670d3a6` (v0.9.0, Ali's PC, 2026-12-01):** ruff and format pass (436 files), mypy
  passes (308 source files), pytest has 5555 passed, 7 skipped.
- **Gate on `628ff1c`:** ruff and format pass (319 files), mypy passes (240 files), pytest has
  2852 passed. The table under "Verification" below is from 2026-10-30.
- **Audit of 2026-10-30** ([Claude Doc "Repo audit after v0.2.1"](https://claude.ai/artifact/DXyJnufrHguPCCVWgeLGPh)): no code defect; 14
  findings, one a product risk (the installed app fell back to the prototype's illustrative data when
  the bridge was missing) and the rest documents behind the code. Fixed in #227 (app fallback
  removed), #228 (`min_branch_mcb_a` read-only in the device editor), #229 (plan status, module tree,
  question order, backlog intake table), #230 (UI departures and status), #231 (release steps,
  README versions, handoff numbers) and #234 (spec v2.1, finding 2); finding 14 stays on NEXT.md §7.
  The doc also recommends a four-role agent team (NEXT.md §1). Ali's behavioural commandments are
  the first section of `CLAUDE.md` (#233).
- **Releases.** v0.1.0 (tag on `2064227`), v0.1.1 (`135d7ee`), v0.2.0 (`f65a5fe`, #195, the first
  release from main) and **v0.2.1** (`1678343`, #211, published 2026-10-29 03:17 UTC with
  `bomgen-setup-0.2.1.exe`, 29.7 MB, and `default.bomlib` built from psa-devices 1.1.0):
  https://github.com/alialyami90/BOM-generator/releases/tag/v0.2.1. `pyproject.toml` and
  `bomgen.__version__` were `0.2.1` until **v0.3.0** (`46fcbe2`, #263, 2026-10-31):
  https://github.com/alialyami90/BOM-generator/releases/tag/v0.3.0, then **v0.3.1** (`f0fa53c`,
  #268, 2026-10-31): https://github.com/alialyami90/BOM-generator/releases/tag/v0.3.1. Check tags with
  `git ls-remote origin 'refs/tags/v0.*'`.
- **Product.** v0.1 is M0–M11 (engine, sheets, checks, desktop app, installer). v0.2 is Ali's ten
  points on v0.1.0 ([`docs/backlog.md`](../backlog.md), all "Done in v0.2.0"; milestones M12–M18 in
  `docs/plan.md`): layout fixes, alternatives as library parts with per-project/substation brand sets
  (ADR 0017), a separate DC MCB brand (ADR 0023), the shipped library psa-devices 1.1.0 in
  `data/library/` (Q38), branch MCB sizing from running and inrush current (ADR 0019), in-app library
  editing with local versions and CSV (ADR 0018), in-app project/substation/panel editing with
  round-trip writers (ADR 0021), and the loose material sheet and page (ADR 0020, ADR 0022). v0.2.1 is
  the UI polish pass from [`docs/ui/polish-v02.md`](../ui/polish-v02.md) (items 1–16, #205–#208) plus
  #194, #198–#201.
- **Numbers (2026-12-01, after v0.9.0).** The next free ADR is **0048**, the next free
  question **Q205** and the next milestone **M192**. ADRs 0041 to 0047 are Accepted (the
  index in `docs/decisions/README.md`); M106 to M191 and Q114 to Q200 are the gap closure's.
  The next bullet is the record up to 2026-11-27.
- **Numbers (2026-11-04, after v0.5.0).** ADRs 0001–0027 and 0029–0040 are Accepted and 0028
  is Rejected. The next free ADR was then **0043**, the next free question **Q114** and the next
  milestone **M106** (2026-11-27; M101–M105 and Q110–Q113 are the proposed library expansion,
  `plan.md` "M101–M105", from the audit of 2026-11-27) (M70–M81 are done; Q72 "only above", Q73 "both, built-in by default").
  M82–M96 are planned (2026-11-11), ADR 0041 is reserved for M88 and Q74–Q84 belong to them
  (Q75, Q82 and Q85 answered, Q78 partly; Q86–Q92 came out of the work). M82–M87, M89, M90,
  M91 and M95 shipped in v0.6.0. On main, not released: M97 (#417, Q83 (a)) and M98 (#418,
  #419; `operating_temp_c` on library parts, psa-devices 1.19.0) and M99 (#421, the automatic
  SFP reads the temperature). ADR 0042 Accepted by Ali on 2026-11-21; Q93 and Q94 answered.
  On 2026-11-21 (night, Ali asleep): M96 (#425), M92 in part (#426), M93 research and fixes
  (#424, #428, psa-devices 1.20.0), M100 (#431), the Library detail pane's tags (#432), the
  design docs (#433), findings 30 and 31 (#435, #436, #437, psa-devices 1.21.0) and the socket
  pick list (#438), the RedBox and media converter (#439 records, then the parts, psa-devices
  1.22.0, #440) and their nameplate patterns (#441) merged. Drafts waiting for Ali: M94 (#427, R5), the M93 retirement (#430,
  ADR 0037, Q80) and the PDF header logo (#434, ADR 0039). ADR 0041 (M88) is Proposed (#423).
  Q95–Q109 came out of the night's work (plan §6). Q51 (annunciator) and Q55 (categories for the contractor's other part types) are open.
- **Changelog** has a `[0.6.0]` section; `[Unreleased]` holds M92 (part), M93 (fixes), M96 to
  M100, the Library tags, findings 30 and 31 and the socket pick list.
- **Next work:** the rest of M82–M96, Ali's six points on v0.5.0 of 2026-11-11 (`plan.md`
  "M82–M94", `backlog.md` "v0.6"). Done on main: the substation switch (M82), the part picker
  (M83), the Library list (M84), SFP alternatives (M85), SFP rows and a typed quantity (M86,
  M87), the L2 link line on Parts and on Panels › Ports (M89), the row controls (M90), and
  the suite green on Windows with a CI job (M95), and Add a device's roles (M91). Next: the
  only what waits for Ali (NEXT §3). Still
  waiting on Ali: try *Use Excel* in PDF export on Windows (NEXT §3), his hand test of drag
  and drop on Windows (ALI-8), and his answers on the v0.3.4 review list (keyboard nameplate, a
  DC supply-voltage check, Q51, Q55, reviewer mode, Q11/Q23). Open ends the workstreams left:
  the built-in PDF renderer's header logo is built in draft #434. The RedBox and media
  converter parts shipped in psa-devices 1.22.0 (#440) with their Design basis nameplate
  patterns (#441). The Library tags (#432) and the socket pick list (#438) are done.

### Verification (`f2234f7`, after #227)

| Command | Result |
| --- | --- |
| `ruff check . && ruff format --check .` | All checks passed; 291 files formatted (2026-10-30 count) |
| `python -m mypy` | no issues in 224 source files |
| `python -m pytest -q -p no:cacheprovider` | 2669 passed, 0 failed, 0 skipped (5–7 min; 2672 before #227 dropped five cases for deleted UI files and added two) |
| `python -m pytest -q tests/golden` | 95 passed |
| `pytest tests/unit/library_store tests/unit/test_bundle_container.py` | 378 passed |
| `pytest` on the sizing/layout tests and `tests/golden/layout` | 99 passed |
| `pytest tests/unit/sheets tests/unit/writer` | 139 passed |
| `python data/library/build.py` | no diff |
| `node --check src/bomgen/app/ui/*.js` and Playwright E2E | pass, no console errors |
| `impeccable detect --json` on `src/bomgen/app/ui` and `docs/ui/prototype` | `[]` (at #204) |

CI on #211 (the v0.2.1 bump): ruff, mypy, pytest and "Build Windows installer" all green. Not run on
Linux: the Windows installer, the WebView2 window and real Excel. The CI job "Build Windows
installer" is the check for the first two.

### Waiting on Ali

- **What comes after v0.2.1:** test it and send feedback, or describe v0.3. No answer yet; Ali asked
  for the repo audit first.
- **Q11 header fit:** does the calc-sheet header overlap the table in Excel's Print Preview?
- **Q23** (issued sheets vs masters, plan §6): the default is the masters.
- **ASSUMED seed values** for a new substation (see "Known gaps").

### Known gaps and risks

- **The spec master is behind the Markdown.** `docs/spec/generator-spec-v2.md` is v2.1 (#234,
  hand-edited from the [Spec v2.1 draft](https://claude.ai/artifact/Q2SsFCKM4y7vHhAJjkir43)) and matches the code, but the master Claude Doc
  still reads v2. The next spec change must either bring the master to v2.1 first and export, or
  continue hand-editing the Markdown and say so ([`docs/spec/`](../spec/)).
- **ASSUMED seeds.** `src/bomgen/io/lifecycle.py` `_blank` seeds a new substation with
  `generated_panels`, a cabinet number pattern `f"{substation_id.upper()}-PSA-{{n:04d}}"`, the
  example's Rawabi Fixed Frame enclosure and document numbers/dates, each with an `# ASSUMED` YAML
  comment (#189, #192). No source gives these.
- The Windows installer and GUI can't run on Linux; "Build Windows installer" (which also runs the
  launcher self-test, #186) is their check.

## 2. How a release happens (ADR 0009, amended by #153)

1. A docs PR adds a `## [x.y.z] - YYYY-MM-DD` CHANGELOG section and updates the compare links.
   Version bumps, docs, chore and refactor PRs get no entry. Never release without a changelog section.
2. A bump PR changes only `version` in `pyproject.toml`, `__version__` in `src/bomgen/__init__.py` and
   the assert in `tests/test_package.py` (examples #195, #211). Merging it publishes.
3. It is squash-merged once CI and "Build Windows installer" are green. The push to main runs
   `release.yml` (path-filtered to those version and changelog files):
   - `plan` reads `__version__`. If tag `vX.Y.Z` exists it builds nothing; otherwise it checks
     pyproject agrees and the CHANGELOG section exists, and fails (nothing created) or prints
     `Releasing vX.Y.Z from <sha>`.
   - `installer` freezes, smoke-tests the frozen app, packs `default.bomlib` from
     `data/library/psa-devices.yaml` plus `data/device-db`, compiles with Inno Setup, then installs,
     smoke-tests and uninstalls.
   - `release` runs `gh release create vX.Y.Z --target <sha>` with both assets, which also creates the
     tag. If a release already exists for the tag (made in the UI), it uploads with `--clobber` and
     fills an empty body.
4. Check with `get_release_by_tag` and send Ali the link. About 6 minutes from merge to release.
5. Hold all other merges from the CHANGELOG merge until the release is published, so the tag matches
   the changelog. Nobody pushes tags by hand.

Also supported: a hand-pushed `v*` tag equal to `__version__` releases that commit (how v0.1.x went),
and `workflow_dispatch` builds without publishing. PRs touching `packaging/**`, `src/bomgen/app/**`,
`data/library/**`, `data/device-db/**`, `pyproject.toml` or `release.yml` run the same build without
publishing. Release runs never cancel each other; PR runs do.

## 3. Input models and I/O

`src/bomgen/models/`, `src/bomgen/io/`, `src/bomgen/cli.py`, `src/bomgen/build.py`, `examples/`,
`schemas/`.

### Code map

- `models/`: pydantic v2 input models, all `extra="forbid"` (`_base.InputModel`). `project.py`
  (project, register, defaults, output settings), `substation.py` (substation, equipment, network,
  layout, `generated_panels`), `panel.py` (panels, enclosures), `library.py` (devices, catalogues,
  brand sets, `resolve_catalogues`). `bom.py`, `calc.py`, `sheet.py`, `report.py`, `output.py` are the
  engine's output models.
- `io/loader.py`: `load_project`, `load_substation`, `load_library`, `load_inputs`; YAML to models
  plus located issues (`io/errors.py`). `io/references.py`: cross-file checks (unknown part ids,
  register keys, catalogue choices, mirrors, equipment, layout). `io/yaml_source.py`: YAML with line
  numbers through a parse cache (an LRU of 64 texts, returning deep copies; #149 halved suite time).
  `io/round_trip.py`: ruamel round-trip load/dump keeping comments and byte-identical output
  (`load_text`, `dump_text`, `set_entry`, `edit_document`, `write_atomic`).
- Writers (ADR 0021), each refusing an edit that adds a problem: `io/edit.py` (`edit_substation`,
  `commit`, enclosure/options/port plan/layout helpers), `io/fields.py` (`set_field`, `insert_item`,
  `move_item`, `validate_field`, `assumed_fields`, `document_users`, `part_users`), `io/panel_edit.py`,
  `io/loose_edit.py`, `io/mirror.py`, `io/lifecycle.py` (create or delete projects and substations).
- `io/schema.py` plus `bomgen schema` write `schemas/*.json`. Regenerate them in the same PR as any
  model change; no test compares the committed files. They were in sync at `032bbea`.
- `cli.py`: `validate`, `build`, `layout`, `schema`. `build.py`: inputs to workbook.

### Recent changes

| PR | What | Decision |
| --- | --- | --- |
| #189 | `create_substation` seeds a blank substation with `generated_panels`, so equipment can be added (`Substation._consistent` refuses equipment without it, ADR 0013). `cabinet_number` (`<ID UPPER>-PSA-{n:04d}`) and the enclosure are marked `# ASSUMED`; `options` are empty; a copy keeps its source's block. | values unsourced |
| #187 | Writers emit a mapping that gains its first entry in block style, and write a repeated scalar (the register's issue dates) in full, with no `&id001` anchors. | `io/round_trip.py` |
| #182 | `delete_project` refuses `.git`, the home folder and drive roots; deletes only the files `.bomproj` export saved, plus `out/` and `__pycache__/`; removes the folder only when empty. | ADR 0021 |
| #163 | `fields.part_users(substation, part_id)` lists every row that uses a part (equipment, panel devices with mirrors skipped, loose items and children, library children and loose_items). | — |
| #152 | `output.power_footnotes` on the substation; gis01 has the printer footnote. | Q40 |
| #151 | `catalogue_choice.mcb_dc`, `Catalogues.mcb_dc`, `Catalogues.dc_mcb` | Q39, ADR 0023 |
| #149 | YAML parse cache | — |
| #145 | `McbBrand.ac_rated` (default true); the loader refuses an `ac_rated: false` brand as `mcb`. | ADR 0023 |
| earlier | #97, #104 (M13); #106, #112, #115, #119 (M17 writers); #122, #124 (M18 loose items) | ADR 0017, 0021, 0022 |

### What works

- Every `examples/` file round-trips byte-identical (`tests/unit/test_round_trip.py`); the golden test
  reproduces the spec's example values; a blank substation from `create_substation` takes equipment and
  loads (`test_lifecycle.py`).
- MCB choice: `mcb` sizes AC and refuses a DC-only brand; `mcb_dc` (unset: follows `mcb`; `default`:
  the library's DC set) must resolve to a set with `dc_rating_v`. The engine sizes DC from
  `catalogues.dc_mcb`. `examples/library.yaml` marks `schneider-c60h-dc` `ac_rated: false`.

### Known gaps

- **The unset `mcb_dc` fallback is stored, not computed.** When `mcb` names a brand with no
  `dc_rating_v`, `resolve_catalogues` copies it into `Catalogues.mcb_dc` with `model_copy`, skipping
  the `_dc_set_is_dc_rated` validator. Re-validating a resolved library would refuse a project that
  loads today. See NEXT.md.
- `fed_from` accepts any panel id (ADR 0022 point 4) and `bomgen layout` writes generated panels with
  PyYAML (ADR 0021), both by design.
- A copied substation keeps the source's `generated_panels.cabinet_number`, so a copy of gis01 renders
  `861-GIS01-PSA-0001` too and the user must edit it (intended).

## 4. Device database and shipped library

`data/device-db/`, `data/library/`, `docs/device-db-findings.md`, `tests/unit/test_device_db.py`,
`tests/unit/test_shipped_library.py`.

| Piece | Path | Source of truth | Read by |
| --- | --- | --- | --- |
| Device database (reference data) | `data/device-db/*.yaml`, its `README.md` | Web research, every figure sourced | Humans; `build.py`; packed into `.bomlib` with `--add data\device-db` |
| Findings | `docs/device-db-findings.md`, items 1–31 | Research notes | Ali |
| Database checks | `tests/unit/test_device_db.py` (18 tests) | README "Record format", "Field rules", "Checks" | CI |
| Example library | `examples/library.yaml` | The spec's example workbook plus M14 alternatives | Goldens |
| Shipped library | `data/library/psa-devices.yaml` | **Generated** by `data/library/build.py` | `release.yml` packs it as psa-devices 1.1.0 |
| Part sources (ADR 0037) | `sources:` on every shipped part | `build.py` `_source`: the contractor's `sources.csv` row when the delivered value matches, the device-db datasheet when it gives the same value, a tier's basis, else `assumed` naming the example workbook (Q69) | `test_shipped_library.py`; the `part_source` check |
| Shipped library checks | `tests/unit/test_shipped_library.py` (5 tests), `tests/unit/engine/test_engine_shipped_library.py` (6 tests, #171) | — | CI |

The engine never reads `data/device-db/` directly. The M14 generator is
`data/device-db/tools/library_entries.py` (M41a: idempotent, appends to `data/library/additions.yaml`).
**Off-repo:** the M14 research files and the original scripts are in the project files folder
`/mnt/project-files/handoff/03-device-db/`
(`q38-shipped-library.patch` there is obsolete; #161 merged it).

### `data/device-db` layout

63 records with 126 alternatives (2 brands × low/mid/high tiers): `electrical.yaml` 11/22,
`housekeeping.yaml` 13/26, `network.yaml` 13/26, `sel-automation.yaml` 15/30,
`workstation-loose.yaml` 11/22. Each record has a `part_id` (a library part id, or a local catalogue
id such as `MCB-*`, `AUX-*`, `TB-*`, `BUSBAR-*` with `library_refs`), `kind`, `datasheet`,
`alternatives` and `sources`. Each tier has `make`/`model`/`ordering_code`, `verified`, the electrical
keys (README "Electrical data for the library (M14)") and `sources`. Read `data/device-db/README.md`
before editing.

### How M14 turned the database into library parts (#130)

Generator files (off-repo): `library_entries.py` (run `python3 <path>/library_entries.py .` from the
repo root; it imports `bomgen.io.round_trip` from `src/`, so not with `-I`), `m14_merge.py` (imported
by it), `assemble.py` and `layout_data.py` (merged the research into `data/device-db`), and
`research-m14/` (briefs, inputs, raw outputs). `library_entries.py` was written against the
**pre-M14** `examples/library.yaml` and is **not idempotent**: on today's file it appends a second
copy. To add parts now, run the in-repo `data/device-db/tools/library_entries.py` (M41a): it skips
part ids the example or the additions already have and appends to `data/library/additions.yaml`.

Rules it applied:
- **Part id** `f"{original}.{slug(make)}-{TIER}"`, upper case (`SEL-2730M-EXT.MOXA-LOW`).
- Every original gets `alt_group: <its part_id>  # M14 (ADR 0017)` after `category:`; alternatives get
  the same `alt_group` and `tier: low|mid|high`. A tier marked `same_as` is not a separate part.
- **Copied** from the original: `description_template`, `tag_type`, `purdue_level`, `tag_pattern`,
  `load_type`, `alarm_on_branch_mcb`, `hwio_points`, `cores`, `terminals`. **Not copied:**
  `di_inputs` (finding 31) and `min_branch_mcb_a` (deprecated by Q35).
- Children and loose items map to the same-brand, same-tier alternative where one exists, otherwise
  to the original child.
- **Supply:** VDC/VAC gives `voltage_v`, `unit_power_w`, `load_type`; VDC also `power_supplies` (1 or
  2); adds `inrush_a`/`inrush_ms`/`input_v_min`/`input_v_max` when the tier states them.
- A rack part with unknown height leaves `height_u` out (the loader rejects 0). `port_groups` become
  `ports`; SFP slots get `media: null`. A powered tier with no power figure is skipped (11; finding 30).
- **Catalogue brands** (lower-case ids): `mcb`: `schneider-c60h-dc` (`codes` for 1/2/6/10/16 A, no
  8 A, `ac_rated: false`), `abb-s200m-uc` (`code_pattern` `2CDS272061R0{rating:02d}4`), `siemens-5sy5`
  (`5SY52{rating:02d}-7`); all carry `trip_curve: C`, `magnetic_trip_multiple` (AC, absent for
  C60H-DC), `magnetic_trip_multiple_dc`, `dc_rating_v`. `aux_contact`: `schneider-c60h-dc` A9N26924,
  `abb-s2c-h6r` 2CDS200912R0001, `siemens-5st3010`. `terminal_blocks`: `weidmuller`, `wago` (each must
  list every default type UT-16, UT-2.5-MTD, UT-2.5-MT). `busbars`: `phoenix-contact`, `nvent-erico`.
  `housekeeping`: `alternatives-a`, `alternatives-b` (from the mid tiers).
- **Default MCB** iC60N stays (Q37) with `trip_curve: C`, `magnetic_trip_multiple: 6.4` (8 In ±20 %)
  and `magnetic_trip_multiple_dc: 9.05`.
- Output is normalised with `dump_text(load_text(text))` and checked idempotent
  (`tests/unit/test_round_trip.py` requires that fixed point).

### The shipped library (Q38, #161)

- `data/library/build.py`: `datasheets()` reads every record's `datasheet` for `inrush_a`,
  `inrush_ms`, `input_v_min`, `input_v_max`; `build(example_text, figures)` inserts them into each
  **original** (no `tier`) after `alt_group`, with a `# datasheet (data/device-db)` comment on the
  first, raising if the example already has the key; then swaps the header for a GENERATED one.
- It adds input ranges to 11 originals (RST2228-L2, RST2228-L1-24MM, SEL-2730M-EXT, FGR-60F,
  SEL-3555-GW, SEL-3555-RTAC, SEL-2488, SEL-2240, SEL-3355, NAP-F23, NAP-K55) and inrush to the 5 SEL
  ones (20, 20, 8, 17, 20 A).
- Effect (pinned by #171): SEL-3555-GW/RTAC and SEL-3355 branches size to 6 A (20 A inrush exceeds
  2 A × 9.05); the others stay at the 2 A floor; mains unchanged; `dc_float` warns for the iC60N (Q37)
  and the FGR-60F (Q41).
- `release.yml` packs it with `--add data\device-db` as psa-devices 1.1.0. Name and version must match
  `examples/project.yaml` `library:` (`test_packaging.py`).

### What works, gaps, risks

- The example library loads 329 devices (50 originals, 279 alternatives); goldens unchanged;
  `build.py` reproduces the committed file byte for byte; the example builds with the shipped library.
- Data gaps (not bugs): finding 30 (11 alternatives have no power figure, so they are not library
  parts); finding 31 (SEL-2244-2 alternatives have no `di_inputs`); 83 of 378 alternative tiers are
  `verified: false` (codes from a naming pattern; check before ordering).
- Risks: any edit to `examples/library.yaml` must be
  followed by `python data/library/build.py`, or
  `test_the_shipped_library_is_up_to_date_with_its_sources` fails and the shipped-library engine test
  may shift. Bumping psa-devices past 1.1.0 means changing `examples/project.yaml` `library:` and
  `release.yml` together.
- History: #6, #18 (initial database; rack heights, mounting, switch port roles); #30 (FOPP-96SM 1U,
  Q33); #40, #42 (README field rules; `pack` checks records); #121 (M14 research, findings 22–29); #130
  (M14 library entries: 279 alternatives, brand sets, findings 30–31); #161 (Q38 shipped library and
  build script, C60H-DC `ac_rated: false`, release.yml and ADR 0009).
- Settled questions: Q33 (FOPP-96SM is 1U), Q35 (branch MCB rule: 1.3 × running current, inrush ÷
  magnetic multiple, 2 A floor; DC multiple for DC loads), Q37 (iC60N stays default; DC ranges are
  brand sets; the float warns), Q38 (datasheet inrush and input ranges only in the shipped library),
  Q39/ADR 0023 (separate `mcb_dc`; a DC-only brand only there), Q41 (FGR-60F stays, warning accepted;
  no DC-rated firewall researched).

## 5. UI design

`docs/ui/` (design docs, `tokens.json`, fonts, prototype, tools) and the M9 plan section.

| PR | What (all docs-only inside `docs/ui/`) |
| --- | --- |
| #82 | "Departures in the built app" for v0.1 (`screens.md`) |
| #91 | v0.2 part 1: `editing.md` (three kinds of write, save bar, validation, create/rename/delete, field inventory) |
| #94 | v0.2 part 2: Panels board pins, drag contract, keyboard, editable panel editor |
| #99 | v0.2 part 3: Library editors (pending set, catalogues and brands, device editor, alternatives, CSV, review and apply) |
| #102 | v0.2 part 4: Loose material page on its own sheet (ADR 0020), substation catalogue brand |
| #142 | Loose material follows ADR 0022: a free-text item has no Fed from and no children; Qty is a whole number ≥ 1 or `1 Lot` |
| #191 | The substation name is the BOM title's second line; the "Title line" field is gone |
| #204 | `polish-v02.md` (16 ranked findings), the **Changed marker** in `components.md`, save-bar invalid sentence as one control, validation wording in `editing.md` |

Polish fixes were screen-checked in the real app: #205 passed (and found a dialog race, fixed in
#207), #206 passed, #207 failed once (Role select clipped, table hit the Result card, part ids broke
mid-id, brand names clipped) and then passed at `e4b5294`. **#208 was never screen-checked; the rows
and the editor it touched were rebuilt since (M165, M167), so the check no longer applies.** All 16
`polish-v02.md` items are done.

#230 recorded the v0.2 departures in `screens.md`, the hand-written-panels rule in `editing.md` and
the design's current status in `docs/ui/README.md` (audit findings 6 and 9). Drift that remains:
1. The prototype shows v0.2 as designed, not as built (no Changed marker, no #205–#208 polish). By the
   house rule in `screens.md` "Departures" the prototype isn't changed; the departures list records it.
   The prototype's `data.js` and `engine-stub.js` now live only under `docs/ui/prototype/` (#227).
2. Unfiled nits: the device editor save bar reads "1 unsaved change · added to pending changes" before
   saving; Project › Overview showed "psa-devices 1.1.0" in the Home table while the header badge said
   1.0.0 (seen after a local library edit, maybe correct, not investigated); "Same as the project
   (Library default)" has a capital L mid-sentence.

Off-repo: the real-app screen-check harness is in `/mnt/project-files/ui/harness/` (`README.md`,
`serve.py`, `shoot.js`).

## 6. Library store and packages

`src/bomgen/library_store/`, `src/bomgen/project_store/` (M8b, ADR 0012), `tests/unit/library_store/`,
ADR 0008, ADR 0018.

- M8/M8b (#9, #31, #41, #50, #53, #59): `.bomlib` pack/verify/manifest with checksums, per-user store
  with rollback, import dry-run, `bomgen library …`, `.bomproj` export/import/backup with dry-runs,
  device-db records inside a `.bomlib`.
- M16 store side: #92 ADR 0018; #95 device-db checker accepts M14 keys; #105 local versions
  `<base>+local.N`; #113 `save_local_version` and `.bomlib` backup (`export_package`,
  `bomgen library export`); #114 edit operations by path; #116 `export_csv` and
  `bomgen library export-csv`; #118 `preview_csv_import`/`import_csv` and `import-csv` (with the
  "probably an Excel formula" hint); #120 `compare_alternatives`; #127 `write_bundle` creates folders
  and a failed `active` write restores the previous version; #164 device-record edits (`records.py`)
  for the Datasheet tab; #170 ADR 0018 amendment "device-record edits"; #179 `catalogues.mcb_dc` in the
  CSV as the `default_dc` row, `plain_message` row messages, "Compared with … Saving makes …" wording;
  #165 `ac_rated` CSV column and brand sets counted in `diff_libraries`.
- M67–M69 (ADR 0037, #331, #335, #337, #339, #342): a part's `state`, `successor`, `sources` per
  sized field and `changed_by`/`changed_on`/`note`. `save_local_version` refuses a sized change
  without its source and stamps the parts it touched (a note the set gives a part is kept); a library
  using these fields raises `min_app_version`. `health.py` measures states, assumed figures, parts
  without an alternative, obsolete parts in use on this PC, MCB and housekeeping brand gaps (Library ›
  Review and Health). Parts' *Propose for the library…* calls `propose_library_edit`.

| Module (API re-exported in `__init__.py`) | What it holds |
| --- | --- |
| `manifest.py` | `Manifest` (`manifest.json` of a `.bomlib`), `LIBRARY_FILE`, `LIBRARY_SCHEMA_VERSION = 1`, `FORMAT_VERSION` |
| `package.py` | `pack`, `read_package`, `PackageContents`; uses the shared `bomgen.bundle.container` zip code |
| `store.py` | `LibraryStore` (`<name>/<version>/…` plus `<name>/active`), `install`, `rollback`, `read_version`, `export_package`; `default_library_home()` (`BOMGEN_LIBRARY_HOME`, else `%LOCALAPPDATA%\bomgen\libraries` / XDG) |
| `service.py` | `validate_library`, `import_library` (CLI, launcher and app share them) |
| `preview.py` | `preview_library_import`: the `.bomlib` dry-run (`Check` list, first failure stops) |
| `diff.py` | `LibraryDiff`, `diff_libraries` (parts added/changed/removed, catalogues and brand sets as `kind:id`, files) |
| `versions.py` | `Version` (MAJOR.MINOR.PATCH with optional `+local.N`) |
| `device_db.py` | `DeviceRecord` and models, `parse_device_records`, `load_device_records` |
| `edit.py` | `SetValue`/`Insert`/`Remove`, `parse_edits`, `apply_edits`, `check_field` (paths into `library.yaml`) |
| `records.py` | `apply_record_edits`, `check_record_field`, `write_records`, `changed_records` (keyed by `part_id`) |
| `local.py` | `save_local_version`, `save_edits(edits, record_edits=…)`, `next_local_version`, `dump_library` |
| `csv_export.py` | `TABLES`, `library_tables`, `export_csv`, `export_installed_csv`, `DEFAULT_DC_ID = "default_dc"` |
| `csv_import.py` | `preview_csv_import` → `CsvPreview`, `import_csv`, `plain_message` |
| `alternatives.py` | `compare_alternatives` → `AlternativeRow`s for a device and its `alt_group` |
| `cli.py` | `bomgen library pack | import | list | export | export-csv | import-csv | rollback` |

Callers: `src/bomgen/app/` (api, catalogues, editing, launcher, library_csv, library_edit, …),
`src/bomgen/io/` (loader, edit, fields, lifecycle), `checks.py`, `cli.py`. The shared container
(`src/bomgen/bundle/container.py`, `errors.py`, `checks.py`) serves both stores. Related changes
outside the folder: `bundle/` (#127, #113 `RefusalKind.NO_CHANGES`); `models/project.py` and
`schemas/project.schema.json` (#105, `LibraryVersion` accepts `+local.N`).

Known gaps (none requested): the CSV doesn't carry device-database records (an import keeps the base
version's `device-db/`); `LibraryPackageError` carries only a message and a kind; a rewritten
`device-db/*.yaml` or `library.yaml` loses its YAML comments (documented in ADR 0018).

## 7. Windows installer and release

Design in [ADR 0009](../decisions/0009-installer-layout-and-releases.md); user steps in
[docs/install.md](../install.md); build steps in [packaging/README.md](../../packaging/README.md).

| File | What it is |
| --- | --- |
| `packaging/bomgen.spec` | PyInstaller spec: one folder `dist/bomgen/`, two exes (`BOM Generator.exe` windowed, `bomgen.exe` console). Bundles all of `src/bomgen/app/ui/` and writes `bomgen_modules.txt` for `--self-test`. |
| `packaging/bomgen.iss` | Inno Setup. Per-user install (`PrivilegesRequired=lowest`) to `%LOCALAPPDATA%\Programs\BOM Generator`; Start-menu shortcut; `.bomlib`/`.bomproj` associations (HKCU); `default.bomlib` to `{app}\library`; WebView2 bootstrapper check (warn only). **AppId `{9B1E5C2A-4F37-4E8B-9D61-2C7A0F3B8E15}` must never change.** |
| `packaging/entry_app.py`, `entry_cli.py` | Entry scripts calling `launcher.app_main` and `launcher.cli_main` |
| `packaging/requirements.txt` | Build-only deps (`pyinstaller==6.22.3`), kept out of pyproject on purpose |
| `packaging/release-notes.md` | Header of every Release body; GitHub's generated notes are appended |
| `.github/workflows/release.yml` | `plan` (ubuntu) → `installer` (windows) → `release` (ubuntu) |
| `src/bomgen/app/launcher.py` | `parse_args`, `app_main` (window, `.bomlib` import, `.bomproj` open, `--self-test`, first-start default library), `cli_main` (typer app with UTF-8 console), `self_test`, `ui_files`/`ui_files_missing`, `install_bundled_library` |
| `tests/unit/test_launcher.py` (43), `tests/unit/test_packaging.py` (22) | `test_packaging` reads release.yml, the spec and the iss as text and pins key lines |

What the Windows job proves each run: **frozen app** `--version`, `--help`, `validate` and `build` on
`examples/project.yaml` (checks `.checks.json` exists and "0 failed"), `--self-test` (every module in
the build-time manifest imports; since #186 every script, stylesheet and font `index.html` loads is
bundled), then the real window with title "BOM Generator". **Installed app** on a fresh
`BOMGEN_LIBRARY_HOME`: first start lists `psa-devices\s+<version> (active)` (version pinned to
`examples/project.yaml` `library:`); reinstall plus second start leaves the store unchanged; `.bomlib`
double-click import; `build` with the installed `bomgen.exe`; shortcut and both associations.
**Uninstall** removes exe, ProgIDs, extension keys and shortcut.

Known issues: an existing install keeps its library store on upgrade by design (double-click the
release's `default.bomlib` to move; Ali was told at v0.2.0); a broken bundled default library shows its
message on every start while the store is empty (accepted); first-start and import messages show the
raw refusal kind (e.g. `invalid_package`, a nit left as is); unsigned builds, so SmartScreen warns
(plan Q19).

History: #2 installer pipeline · #15 `.bomlib` import and `.bomproj` association · #38 launcher runs
`run_window` with UI and pywebview bundled · #47 frozen `validate` smoke · #55 frozen `build` smoke ·
#57 PowerShell `$name:` fix · #70 UTF-8 console (`utf8_console` made public in `cli.py`) · #84 v0.1.0 ·
#86 default library bundled and installed on first start, v0.1.1, attach to an existing release · #153
release from main · #186 self-test checks every UI file · #195 v0.2.0 · #211 v0.2.1. Release runs:
v0.2.0 run 40797286698, v0.1.1 run 40773272092, v0.1.0 run 40736513114 (attempt 2).

## 8. Documentation and changelog

`README.md`, `CHANGELOG.md`, `tests/unit/README.md`, `tests/golden/README.md`.

- `README.md`: overview, Status (v0.2.1 released, next work waits on Ali's feedback; "Done in v0.1"
  M0–M11, "Done in v0.2" M12–M18), Usage (validate, build, layout, library, CSV editing, project
  sharing), Development, CI. Every command was run on a scratch copy of `examples/`.
- `CHANGELOG.md`: Keep a Changelog with `[Unreleased]` (#228 under Changed, #227 under Fixed),
  `[0.2.1]`, `[0.2.0]`, `[0.1.1]`, `[0.1.0]` and compare links. The last commit covered is `723507a`
  (#228). Every non-docs PR up to #228 has an entry or was ruled out (#195 and #211 bumps, #197
  refactor, #213–#226 and #229–#231 docs).
- Both test READMEs have one row per test module; the row and link loops (LESSONS.md) print nothing.

## 9. Sizing and layout engine

`src/bomgen/engine/sizing.py`, `src/bomgen/engine/layout.py`, `tests/golden/layout/`, plan M1c and
[`docs/superpowers/plans/2026-10-28-m1c-sizing-and-layout.md`](../superpowers/plans/2026-10-28-m1c-sizing-and-layout.md).
The rules (R1–R10) are in [ADR 0013](../decisions/0013-network-sizing-and-panel-layout.md) and
[the approved design, section 4](../superpowers/specs/2026-10-28-substations-and-auto-layout-design.md).
Last code change: `ef65800` (#100).

- History: #19 M1c (`sizing.py` R1–R4, `layout.py` R5–R9, `bomgen layout`, `build --no-layout`,
  `with_layout`, golden `tests/golden/layout/`, confirmed by Ali); #90 M12 (blank plate only under a
  rack block ending in its active device, ADR 0013 R5 amendment); #100 M17 engine
  (`DeviceMove.position`/`PairMove.position`, every override pins its units, `PanelFill.is_pinned` /
  `position`, R7 amendment, plus the `position` model fields and schema); #176 plan §3 `position`
  example; #241 M21 (panel priority, waist-height anchor for KVM/console); #245 M24 (`top_u` pins on
  `DeviceMove`/`PairMove`, exclusive with `position`; `placement()` → `Placement`; `blocks()`;
  `runs()`; issues `pin-overlaps`, `pin-outside-rack`, `pinned-away-from-waist`; ADR 0013 amended).
- What works: L1 ranked then picked, L2 from kept units, generated port plans, the 32U fill with A/B
  streams, common devices spread, removals, overrides with positions and pins, blank plates,
  `port-capacity`/`replaced-panel`/`missing-panel`/`stale-*` issues, `panels:` list reconciliation. The
  app drives the engine for the Panels board (#126, #129) and for edits that re-lay out (`io/edit.py`),
  refusing a move when `layout_preview` with the candidate reports a new error. No known bugs.

### Code map

`src/bomgen/engine/sizing.py` (R1–R4, pure, no I/O):

| Name | What it does |
| --- | --- |
| `SwitchPorts`, `switch_ports(device)` | A library switch's ports by what they may connect (`usable_for`) |
| `NetworkInputs` | `ied_count`, topology, ring size, uplinks, spare fraction |
| `l1_reserved_ports`, `usable_ports`, `l1_links` | R1 port arithmetic (uplinks/ring ports reserved, spare taken off) |
| `rank_l1_switches`, `pick_l1_switch`, `L1Candidate` | R1 model choice: fewest per side, then fewest ports, then `part_id`; a pinned `part_id` wins |
| `size_network` → `NetworkPlan` | L1 and L2 counts per side (R1, R2); `ied_count` kept for the check report (R4) |
| `L2Link`, `l2_port_plan`, `l1_port_plan` | Generated port plans (R3) |
| `SizingError` | Inputs no library switch can meet |
| `PortPool`, `ied_ports_per_side`, `ied_l2_links`, `l1_slot_downlinks` | IED schedule (ADR 0034, M60): per-side pools, fixed ports by speed and media, SFP slots by speed; `NetworkPlan.l1_by_side` |
| `external_sides`, `external_l2_links` | External links on L2 (M61, Q64) |

`src/bomgen/engine/layout.py` (R5–R10), bottom up:
1. **Fill (pure):** `Unit`, `LayoutRules` (capacity, blank plate U), `blank_plates`, `used_u`,
   `PanelFill` (`stack()`, `is_pinned`, `position`, `fits`), `_Builder`, `fill()` (R5, R6: A stream in
   odd panels, B in even, lock-step; common units into the panel with most free U).
2. **Overrides:** `auto_layout(units, rules, removed=, moves=)` drops removals, fills, then applies
   `DeviceMove`/`PairMove` in order (R7), recording a pin with optional `position`. Issues:
   `stale-override`, `stale-removal`, `move-does-not-fit`, `unknown-panel`, `device-too-tall`,
   `panel-empty`, `missing-height`.
3. **Substation mapping:** `network_inputs`, `l1_candidates`, `_size`, `_units`, `_side_ports`,
   `_capacity_issues` (`port-capacity`), `_rows`, `_port_plans`, `_panel` turn a `LoadedSubstation` into
   `Panel` models with `generated=True`.
4. **Entry points:** `layout_preview(loaded, overrides=None) -> LayoutResult` (`overrides` replaces the
   file's `layout:` block; L2 re-sized from kept units); `layout_substation(loaded)` (CLI);
   `with_layout(loaded)` (used by `bomgen build`; replaces `panels:` only when a listed panel file is
   `generated: true`, adds `replaced-panel` for hand-written files still listed);
   `render_panel_yaml(panel)` (with `GENERATED_HEADER`); `reconcile_panels_list(text, files)` (rewrites
   `panels:` as text so comments survive); `_loose_material_issues` (`missing-panel`).

`WARNING_KINDS` = `stale-override`, `stale-removal`, `replaced-panel`; every other `IssueKind` is an
error (`LayoutIssue.is_error`).

| Caller | Uses |
| --- | --- |
| `src/bomgen/cli.py` (`bomgen layout`, `build --no-layout`) | `with_layout`, `layout_substation`, `render_panel_yaml`, `reconcile_panels_list` |
| `src/bomgen/build.py` | lays out first with `with_layout` |
| `src/bomgen/app/network.py` (Panels board) | `layout_preview`, `LayoutResult`, `Unit`, `blank_plates`; sends `pinned`, `position`, `plate_below_u` |
| `src/bomgen/app/editing.py` | `layout_preview(loaded, candidate)`, `is_error` |
| `src/bomgen/app/substations.py` | `with_layout`, `LayoutIssue` |
| `src/bomgen/io/edit.py` | `layout_preview` after an edit |

Any change to `LayoutResult`, `PanelFill`, `Unit` or the issue kinds is an API change for these callers.

| Test | Covers |
| --- | --- |
| `tests/unit/engine/test_sizing.py` | R1–R4, named `test_r<N>_...` |
| `tests/unit/engine/test_layout.py` | R5–R10, overrides, pins, positions, blank plates, issues |
| `tests/unit/engine/test_layout_cli.py` | `bomgen layout`, `build --no-layout`, `panels:` reconciliation |
| `tests/golden/layout/` | gis01 laid out: 3 L1 per side, demand 8, psa1 23U, psa2 19U (Ali confirmed) |
| `tests/unit/test_substation_model.py` | the `position` fields |
| `tests/unit/app/test_app_network_api.py` | board values that follow from the engine |

Risks: `Equipment.l2_ports` counts once per entry (R2 text), so an entry with `qty` > 1 and L2 ports
would be under-counted (no example has one). The board contract is that a move never re-flows other
devices, which is why overrides apply after the fill (R7). Spec vs code: the spec example shows 6 L1
per side; the rules give 3 and Ali confirmed 3 (`expected_panels.yaml` header).

## 10. BOM rule engine

The rest of `src/bomgen/engine/`, `src/bomgen/checks.py`, `src/bomgen/revision.py`, the output models
`src/bomgen/models/bom.py`, `calc.py`, `output.py`, `report.py`, `tests/golden/` (except `layout/`),
`tests/unit/test_revision.py`, the engine tests in `tests/unit/engine/` (helper
`engine_factories.py`), and the plan's M2–M4, M7 engine and M15 sections. The free-text loose line in
`engine/kits.py` came with #122 (ADR 0022).

`engine/pipeline.py` `build(loaded) -> BuildResult` runs steps 1–12 in the spec's "Data model and
generation order". Callers: `build.py`, `app/output.py`, `app/preview.py`. `sheets/` and `writer/`
consume `BuildResult`.

| Module | What it does |
| --- | --- |
| `engine/units.py` | step 1: expands a panel's device instances into tagged `DeviceRow`s |
| `engine/tags.py` | tag naming (`<PANEL>-<LEVEL>-<TYPE>-<LAN><NN>`, `tag_pattern`, panel overrides) |
| `engine/enclosure.py` | group A: the enclosure row, with the IP rating and colour when given (M75) |
| `engine/kits.py` | step 2: device rows with kit children (group B), and `loose_table` (None with no rows) |
| `engine/network.py` | group C: SFPs, cable managers, serial cables |
| `engine/housekeeping.py` | group D: lamp, fans, filters, thermostats, heater, hygrostat, smoke detector, IPR kit, change-over diodes, socket; `kit_counts` reads `options.housekeeping` over the spec's kit (ADR 0032) |
| `engine/ac_dist.py` | group E: CINC and the AC branches, from `catalogues.mcb`; `housekeeping_branches` rates each kit branch from `branch_ratings`, the part's AC watts or the spec's value, with its rule (`BuildResult.housekeeping`) |
| `engine/dc_dist.py` | group F: Q1/Q2 mains, Q1.n/Q2.n branches, spares, QCODs, `branch_sizing` (ADR 0019), all from `catalogues.dc_mcb` (ADR 0023) |
| `engine/mcb.py` | `rating_at_least`, `rating_above`, `mcb_line` take an `McbCatalogue`; aux contact rows; `alarms_wired` |
| `engine/terminals.py` | group G: terminal strips (X1, X3-AC, X4-DC1/DC2, XDIN, …); `strip_table` gives each strip its rule, the spare fraction and the panel's quantity and block overrides (ADR 0033, `BuildResult.strips`); THF follows the kit (ADR 0032); `unit_strips` for the preview |
| `engine/grounding.py` | group H: grounding busbars, and `misc_items`: the panel's "1 Lot" rows, printed last (M70) |
| `engine/nameplates.py` | group H: the nameplate row (last before any misc rows) and each plate's text, the MCB short tag or the design basis tagging's `nameplate_pattern` for its category (M26, ADR 0026, M75) |
| `engine/preview.py` | `device_preview(loaded, overrides)`: every unit with its U, MCBs (`BranchMcb.unit_tag`, `feed`) and strips (M24) |
| `engine/assemble.py` | step 11: separators and SR.NO in group order |
| `engine/power.py` | step 4: Power Consumption rows and totals (2,177.5 W DC, 1,090.3 W AC on the example) |
| `engine/thermal.py` | heat checks and the ventilation choice (forced and natural) |
| `engine/items.py`, `errors.py` | `BomItem` with kit children and `flatten`; `EngineError` |
| `checks.py` | `check_report(loaded, result) -> CheckReport`; ids `sfp_slots`, `dc_main`, `branch_mcb`, `dc_float`, `airflow`, `natural_convection`, `line_up`, `di_capacity`, `library_version`, `override`; `render_text`, `render_json` |
| `engine/overrides.py` | every override the build applied (`overrides`), the *Overrides* check group (`override_checks`: a risky one without a reason warns) and the risky notes an issue records (`risky_notes`) (M77, ADR 0040) |
| `engine/rules_text.py` | the rule texts the derived values carry: main MCB, SFPs, spare ratings, switch counts (M72), grounding busbars, cable managers and the fan choice (M77) |
| `revision.py` | `read_previous_issue(path)`, `compare_with_previous(...)`, `render_revisions` (ADR 0016) |

History: M2 #22; M3 #36; M4 #44, #46; M7 engine #58 (ADR 0016), #67 (Q34, ADR 0014); M15 #103 (ADR
0019, Q35); `dc_float` #109 (ADR 0019 item 7, Q37); M18 engine #123 (no loose table without rows); ADR
0023 engine side #154 (`f319f64`; group F, branch sizing and the `dc_float` item use
`catalogues.dc_mcb`; group E and CINC keep `catalogues.mcb`); shipped-library sizing tests #171
(`8be24d5`: SEL-3555-GW/RTAC and SEL-3355 at 6 A, set by inrush 20 A ÷ 9.05 = 2.2 A; their feeds'
spares 6 A; QCOD spares and others 2 A; mains unchanged); #157 power footnote fields in `models/calc.py`;
#239 M20 derived parts (ADR 0024); #248 M25 (a VAC unit gets its own group E branch from
`catalogues.mcb`, CINC carries them, ADR 0025); #253 M26 (`engine/tags.short_tag` shared by groups
E, F and the plates; the nameplate role `catalogues.housekeeping.nameplate`; `BuildResult.nameplates`).

What works: the example reproduces the spec's values with goldens citing their sections (power and
heat in `test_engine_power_heat.py`; groups A–H in `expected_groups_*.py`/`test_engine_groups_*.py`;
the check report in `test_check_report.py`: 0 failed, 50 branch MCBs at 2 A, the iC60N `dc_float` WARN
at 125 V against 140 V, two `dc_main` WARNs where the workbook's 16 A mains differ from the rule's 10 A,
Q3). `bomgen build` prints "0 failed, 3 warnings, 64 passed" (`test_cli_build.py`). Revision round trip
(`test_revision_round_trip.py`). ADR 0023 choices in `test_engine_dc_dist.py`, `test_engine_ac_dist.py`,
`test_checks.py`. No known bugs. Q3–Q8 run on their defaults; Q30, Q31, Q35, Q37, Q39, Q41 are answered.

Risks: DC aux contacts still come from `aux_contact` even when `mcb_dc` names another brand (ADR 0023
consequences). The app's Catalogues tab lists only `catalogues.mcb` (accepted for now). Shipped devices
with `inrush_a` and no `inrush_ms` count the inrush (ADR 0019 item 1b); if `inrush_ms` values under
`inrush_min_ms` (10 ms) are added, those branches drop to the floor and `test_engine_shipped_library.py`
says so: update its expectations, not the engine. That test copies `examples/` and swaps in the
shipped library, so recheck it after changes there. Spec vs code: Q3–Q6 and Q8 run on defaults with
warnings; Q7 was replaced by Q35 and ADR 0019.

## 11. Excel workbook writer

`src/bomgen/sheets/`, `src/bomgen/writer/`, `src/bomgen/models/sheet.py`, `tests/unit/sheets/`,
`tests/unit/writer/`, the M5/M6 plan sections, ADR 0020 and the plans
`docs/superpowers/plans/2026-10-28-m5-sheet-models.md` and `…-m6-excel-writer.md`.

| PR | Commit | What |
| --- | --- | --- |
| #21 | e37d9a6 | M6: `models/sheet.py`, `writer/xlsx.py` (XlsxWriter, ADR 0003) |
| #48 | 02241ed | M5: `sheets/` (BOM, Power Consumption, Heat Dissipation, Heat Calculations, header/footer, `build_workbook`), pycel golden |
| #69 | d01dcbe | Writes `<stem>.tmp-<hex><suffix>` beside the target, then `os.replace`; failures raise `WriterError`, target untouched |
| #96 | 4c97af7 | M18 sheet side (ADR 0020): Loose Material sheet; `output.sheet_names.loose_material`; revision compare falls back to host sheet table 1 for older issues |
| #253 | 628ff1c | M26: Nameplates sheet after Loose Material (`sheets/nameplate_sheet.py`, `output.sheet_names.nameplates`), only when the build has plates |
| #157 | a21e675 | Power footnotes: one row per `output.power_footnotes` entry, two rows below the NOTES, merged B:L, wrapped, 15 pt per line, inside the print area (Q40) |

- `build_workbook(loaded, result, *, logo=None) -> WorkbookModel` (`sheets/workbook.py`). Sheet order:
  panel BOMs, Loose Material (only when `result.loose` is not None), Power Consumption, Heat
  Dissipation, Heat Calculations. `write_workbook(workbook, path) -> Path` (`writer/xlsx.py` is the only
  module importing XlsxWriter).
- `tests/golden/test_workbook.py` recalculates all 924 formula cells with pycel and checks 2,177.5 W
  DC, 1,090.3 W AC, 3,267.8 W; airflow 391/391/172 vs 716; line-up 954.8 vs 2,148; console A = 4.848
  m², ΔT = 6.96 °C; and the printer footnote (text, `\n`, wrap, B:L merge, 30 pt height, print area).
- Callers: `build.py` and `app/output.py` call `build_workbook` then `write_workbook`; `app/api.py`
  exposes `build_workbook` for the Preview tab, so a change to the sheet models' shape reaches Preview.
- Decisions by Ali: Q36 → ADR 0020 (loose material is its own sheet under its host panel's header,
  overriding OUT-3 and the spec's sheet-4 loose table); Q40 (footnotes print; print area ends after the
  last footnote, not the reference's A1:L97); Q11 (header size computed by `fitting_size`, at most 20 pt).
- Limits: Excel header fit is unverified (`fitting_size` gives 17 pt at 49–50 % print scale and 11 pt at
  78 % with `LINE_SPACING = 1.2`; LibreOffice can't settle it). pycel 1.0b30 is a pre-release dev
  dependency (its `ast` warnings are filtered). `FORMULA_COUNT = 924` moves whenever the layout adds or
  removes formulas (update it with a comment). Footnote height is estimated (lines plus overflow at
  about 255 characters × 15 pt).
- Seen working on Python 3.12 and 3.13.17, XlsxWriter 3.3.0 and 3.2.9, openpyxl 3.1.5. pyproject pins
  only `XlsxWriter>=3.2`, `openpyxl>=3.1`, `pycel>=1.0b30`.

## 12. Desktop app

`src/bomgen/app/` (with `launcher.py` covered under the installer), `src/bomgen/app/ui/`,
`tests/unit/app/`, the M10 plan section. Design source: [editing.md](../ui/editing.md),
[screens.md](../ui/screens.md), [components.md](../ui/components.md), tokens `docs/ui/tokens.json` →
`src/bomgen/app/ui/tokens.css`, prototype `docs/ui/prototype/`, last audit
[polish-v02.md](../ui/polish-v02.md). Screenshots of recent PRs are in the project files folder
`a11-screens/` (not in git).

History: #117, #126 (board drag), #129 (Move… dialog); Loose material page #146; library editing (M16
app side) #155 device editor and pending set, #166 lists/Add device/Delete/In use, #175 Datasheet tab,
#178 export and CSV import, #180 Alternatives; #181 create/rename/delete projects and substations
(M17d); every field editable (M17c): #185 Overview and Network inputs with the setup card, #188
equipment rows, #190 Settings tabs and the shared `App.draftForm`, #192 document register and "Add the
core switches"; #194 "Use this instead"; #197 Overview and Network onto `App.draftForm`; follow-ups
#198–#201; v0.2 polish (in v0.2.1): #205 (changed dot, "N fields need fixing" button, tabular numbers,
route change closes dialogs), #206 (errors in words, unfinished rows unchecked until save, choice
labels, datasheet height, muted delete), #207 (two-line equipment rows with Change… inline, Role 170 px,
busy state and route-race guard, resolved brand names, register two-line rows, save bar flush with the
window bottom), #208 (ids never break; device editor tab offset).

What works: every v0.2 field is editable (Overview, Settings General/Documents/Output/Constants, Parts
(M23: network inputs, equipment rows with part, BOM part number, overrides, SFP choices, cable manager,
time accessories; it replaced Network, and `#/network` redirects), document register, Loose material, library devices and datasheets). Panels are
edited on the board (generated panels) and read-only for hand-written ones. Forms share `App.draftForm`
(draft of changed fields, each checked by a `check_*` endpoint, one save bar, Ctrl+S, reset on route
change; prefixes `po-` Overview, `st-` Settings, `p-` Parts, `rg-` register); Loose material and the
device editor keep their own bars. Library pending set → Review and apply writes a new local version.
Alternatives, and Use this instead, which holds the other part on Parts rows. Device preview (M24)
shows the engine's front views and device table and pins units by drag or Up/Down, through the
board's `set_layout_overrides`; both views drag through `drag.js`. Checks, Preview, Build, Backup and share, CSV,
project import, backup restore.

### Code map

- **Python** (`src/bomgen/app/`): `api.py` is the pywebview `js_api`; each public `Api` method is an
  endpoint returning `{"ok": true, "data": …}` or `{"ok": false, "error": {"kind", "message"}}`,
  reshaping engine results with no business rules. `projects.py` (Home, Project, Settings, `brands`),
  `substations.py`, `parts.py` (Parts page rows), `device_preview.py` (Device preview, M24), `network.py`
  (sizing result and board), `loose.py`, `library_edit.py` (device
  editor, pending set, `in_words`), `library_csv.py`, `output.py` (Checks and Build), `preview.py`,
  `editing.py` (edit replies `{written, issues, page}`, layout pre-checks), `catalogues.py`, `window.py`
  (the WebView2 window). Writers live in `bomgen.io.fields`: `set_field`, `remove_field`,
  `insert_item`, `remove_item`, `move_item`, `validate_field`, `confirm_field`, `part_users`,
  `document_users`; each goes through `io.edit.edit_file`.
- **UI** (`src/bomgen/app/ui/`): plain scripts, no build step, loaded by `index.html` in order:
  `bridge.js icons.js ui.js screens-projects.js screens-substation.js screens-panels.js screens-loose.js
  screens-library.js screens-libcsv.js screens-libedit.js screens-verify.js screens-preview.js app.js`.
  A later script may wrap an earlier `SCREENS.x` (`screens-libedit.js` wraps `SCREENS.library`). `ui.js`
  holds `App` helpers (`draftForm`, `changedField`, `changedCell`, `fixLine`, `route`, dialogs, toasts);
  `icon` is a global. The prototype's `data.js`, `engine-stub.js` and example screens are no longer
  shipped (audit 2026-10-30): without a bridge every page is `noBackend()`, "could not reach its
  engine". Styles: `tokens.css` and `styles.css`.
- **Tests** (`tests/unit/app/`): `test_app_*_api.py` per endpoint group; `test_app_ui_assets.py`
  asserts strings in the UI files; `test_every_endpoint_the_screens_call_exists` parses literal
  `Bridge.call('name', …)` calls.

Risks: the Change… and Add device pickers list the **active** library, so a project pinned to an older
version may refuse a part (the model's message shows on the row). No undo for a dropped pending library
device (only the confirm dialog).
