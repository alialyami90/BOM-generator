# Workflow review after v0.6: the SCADA engineer's BOM, and the library as the app presents it

2026-11-27 · `bom-workflow-reviewer`. Reviewed on `main` at `92a0115` (v0.6.0 plus the unreleased M96 to
M100 and psa-devices 1.22.0; the shipped library has 388 parts, all `released`).

This review follows [`2026-11-03-engineering-workflow-review.md`](2026-11-03-engineering-workflow-review.md)
and the coverage table under "M70–M81" in `docs/plan.md`. It does not repeat what those milestones
delivered, what M88, M92, M93 and M94 plan, the open questions Q51, Q55 and Q74 to Q109, or what Ali left
out on purpose (pricing, multi-user editing, PRP and HSR). The lead audits the engine code, performance and
the library's content; where a finding touches them, it says so and stops at the screen or the model.

Method: each finding was confirmed by reading the file that would hold the missing thing, and the shipped
library was read as data (`data/library/psa-devices.yaml`, `data/library/build.py`). Nothing was run
against the suite, and no code, test or input was changed.

## Summary

The middle of the workflow (Parts, Panels, Preview, Build) is complete enough for a BOM. What is left sits
at three places:

1. **Both ends of the design basis.** A new substation starts with no design basis, so the voltage,
   vendor-list and scope checks never run, and the spares policy and cable lengths that the design basis
   holds cannot be typed anywhere in the app (findings 1 to 3).
2. **Quantities that are checked but not sized, or not modelled at all.** I/O capacity, time sync, serial
   ports and fibre cores have a number in the BOM and no rule or check behind it (findings 4, 5, 6, 11).
3. **The library as a place to find a part.** Search covers id, make, model and a category-sized tag. The
   engineer cannot find a part by what it does, cannot see its supply range or ports in the list, and
   several pickers still show ids (findings 13 to 20).

Ranks: high (changes a BOM or blocks a deliverable), medium (costs the engineer time or hides a risk),
low (worth having).

## A. Findings on the workflow

### 1. High: the spares policy and the cable lengths have no input in the app

- **Step:** 2 Design basis, 8 Spares, 7 Loose material and cables.
- **Cannot do:** type the percentage per category, the minimum per part, the categories included
  (`design_basis.spares_policy`) or the in-cabinet, inter-cabinet and external cord lengths
  (`design_basis.cables`). The Spares page opens with *Edit the policy*, a link to Settings › Design basis;
  that tab has no such field. The only way is the YAML tab.
- **Where:** `src/bomgen/app/ui/screens-spares.js:50-51` (the link) and `:28-31` (the policy line it
  prints); `src/bomgen/app/ui/screens-substation.js:131-150` (every field the Design basis tab has: DC and
  AC voltage, time sync, Purdue scope, vendor list, side letters, first numbers, nameplate text, notes);
  `src/bomgen/models/substation.py:382-388` and `:416-422` (the models); `src/bomgen/app/substations.py:218-231`
  (the page reads `written` only). `grep` for `spares_policy` and `in_cabinet_m` finds no other writer.
- **Why it matters:** with no policy the Spare Parts sheet lists only the lines typed by hand, and the
  suggested cords use 2 m and 5 m whatever the project is. Both are client deliverables, and the engineer
  edits YAML to get them. M52 and M64 list both as delivered ("Design basis tab", "Policy from the design
  basis"); the screen half was left out.

### 2. High: a new substation has no design basis, and nothing says that its checks were skipped

- **Step:** 1 New substation, 9 Checks.
- **Cannot do:** be asked for the design basis when creating a substation. The setup step asks for
  cabinets, enclosure and documents only; a blank substation is written without a `design_basis` block.
  The station voltage then stays at the project's 125 V without being stated, and the Checks page shows no
  design-basis line at all, so a missing check looks the same as a passed one.
- **Where:** `src/bomgen/io/lifecycle.py:205-236` (`_blank` has no `design_basis`; only a template brings
  one, `:229-231`); `src/bomgen/app/ui/screens-projects.js:370-385` (the setup dialog's fields);
  `src/bomgen/checks.py:79-87` (`design_basis_checks` and `vendor_list_checks` run only `if basis is not
  None`; no item is written otherwise); `src/bomgen/io/loader.py:325-338` (the design basis voltages are the
  constants only when set).
- **Why it matters:** every check of M53, M54 and M63 (voltage, Purdue scope, time sync, vendor list)
  depends on the engineer opening a tab nobody sends them to. A substation built from a template is fine; a
  blank one, the usual start for a new client, is not.

### 3. High: a part with another supply voltage or supply type is offered, and picked, without being flagged

- **Step:** 4 Parts, 9 Checks (and the library, section B).
- **Cannot do:** see, when picking or comparing, that an alternative runs on another supply. In the
  shipped library the alternatives of the 125 V parts include 24 V DC parts (`FGR-60F.CISCO-LOW`, `-MID`,
  `FGR-60F.MOXA-LOW`, `NAP-F23.ADVANTECH-MID`, `-HIGH`, the three `NAP-F23.SIEMENS-*`,
  `SEL-3355.SIEMENS-LOW`) and 230 V AC parts (`NAP-F23.ADVANTECH-LOW`, `SEL-3355.SIEMENS-MID`, `-HIGH`).
  The picker shows "DC" or "AC" and the watts, no voltage; the *Use this instead* comparison shows power,
  inrush, ports and height, no supply.
- **Where:** `src/bomgen/app/parts.py:622-642` (the option the picker gets: `supply_type`, `unit_power_w`,
  no `voltage_v`, no input range); `src/bomgen/app/ui/screens-parts.js:349-350` (the line it prints);
  `src/bomgen/app/ui/screens-libedit.js:212` (comparison columns); `src/bomgen/checks.py:677-693` (the
  one voltage check: it runs only when `design_basis.dc_voltage_v` is stated, only for `VDC` parts and
  only when the part has `input_v_min` or `input_v_max`; the two `NAP-F23.ADVANTECH` parts have neither, so
  they are never checked); `src/bomgen/checks.py:696-700` (AC compares `voltage_v` for equality only).
- **Why it matters:** the BOM changes without a message. A 230 V AC substitute for a 125 V DC computer
  loses its two DC branch MCBs and gains an AC branch and a larger CINC (ADR 0025); a 24 V part's branch is
  sized from `voltage_v` 24 (`src/bomgen/engine/dc_dist.py:75-80`) while the Power sheet divides by the
  constants' 125 V (`src/bomgen/engine/power.py:29`), so the two disagree for it (for the lead's engine
  audit). Ali's v0.3.4 list holds "a DC supply-voltage check" as a question; this finding is its remainder
  after M54.

### 4. High: hardwired I/O is checked against the DI modules but never sized, and a failed check has no remedy

- **Step:** 3 to 4 (equipment) and 9 Checks.
- **Cannot do:** get the DI modules or I/O chassis the HWIO total needs. The engine sums the HWIO points
  (`pipeline.py` `hwio_total`) and prints XDIN as that total, but the I/O chassis row carries a fixed
  child kit. When the total exceeds the modules' inputs the check fails with "too few DIs", with no
  shortfall in modules and no pointer to Parts › Add a device › I/O chassis.
- **Where:** `src/bomgen/checks.py:460-487` (`di_capacity_check`); `src/bomgen/engine/pipeline.py:71-74`;
  `src/bomgen/engine/terminals.py:62,256` (XDIN default); the shipped library gives `di_inputs` to 4 parts
  only. No engine module sizes modules from `hwio` (`grep -rn "di_inputs" src/bomgen/engine` finds no use).
- **Why it matters:** the HWIO column is the main hand-off from the BOM to the I/O design. Every IED alarm
  the engineer adds on Parts raises the total; at some point the BOM is wrong in a way the app can see
  and does not help to fix.

### 5. Medium: the time-synchronisation need is not modelled, and the design-basis choice does almost nothing

- **Step:** 2 Design basis, 4 Parts, 9 Checks.
- **Cannot do:** state how many IEDs or devices need IRIG-B, PTP or NTP and compare it with what the clock
  offers. `time_sync` has one use: a warning when it is `none` and a GPS clock is picked. `gps_clock` or
  `ptp_from_clock` with no clock row, or a clock with no free output, produce nothing. The library has no way
  to say a clock has outputs: `PortKind` is `fixed` or `sfp_slot`, `Media` is `MM`, `SM` or `RJ45`, and the
  8 shipped GPS clocks carry no `ports`.
- **Where:** `src/bomgen/checks.py:713-717`; `src/bomgen/models/substation.py:433`;
  `src/bomgen/models/library.py:108-117` (the only port vocabulary); `src/bomgen/models/substation.py:168-187`
  (`PortNeed` and `IedRow`: speed, media, count; no sync need).
- **Why it matters:** a second clock, a PTP-capable switch or an IRIG-B distribution box is a BOM line the
  engineer works out outside the app. Needs a model decision (question 4).

### 6. Medium: serial ports on the RTAC and gateway are a typed number with no capacity behind them

- **Step:** 4 Parts (the *COM ports used* input), 9 Checks.
- **Cannot do:** be told that the RTAC has fewer COM ports than the typed number. `PortPlan.serial_ports`
  is a free count; the number drives the serial cables and the `XRTAC-Cn` strips, and no library part says
  how many serial ports it has.
- **Where:** `src/bomgen/models/panel.py:102`; `src/bomgen/app/ui/screens-parts.js:246`;
  `src/bomgen/engine/network.py:26-28`; `src/bomgen/engine/terminals.py:236-243`; `src/bomgen/models/library.py:108-117`
  (no serial media or kind).
- **Why it matters:** six strips of five terminals and six SEL-C607 cables are printed for whatever number
  is typed. Same model decision as finding 5.

### 7. Medium: the spares policy reaches library parts only, not breakers or terminals

- **Step:** 8 Spares.
- **Cannot do:** have the policy give spare MCBs, aux contacts, terminal blocks or busbars. Only a part with
  a library `category` takes a policy line; catalogue lines "get a spare by override only", so each is typed
  by hand.
- **Where:** `src/bomgen/engine/spares.py:3-5` (the docstring says so), `:41-43` (`_category` needs a
  `part_id`); `docs/plan.md` M64 ("the plan's 'MCB lines at their minimums' ... is left out").
- **Why it matters:** the breakers are the largest spares list a client asks for (spares per rating, per
  feed). The Spare Parts sheet is incomplete until the engineer adds each one in the Spares page.

### 8. Medium: the next revision is a manual edit of the register

- **Step:** 11 Build, revise and re-issue.
- **Cannot do:** start Rev C after Rev B is issued. *Build as issued* is disabled with "Rev B is already
  issued; change the document's rev in the register first". The rev and the issue date of the BOM, power
  and heat documents are three rows of cells in Project › Documents.
- **Where:** `src/bomgen/build.py:81-86` (`issue_refusal`); `src/bomgen/app/ui/screens-verify.js:170`
  (the disabled button); `src/bomgen/app/ui/screens-projects.js:230-247` (the register's cells);
  `src/bomgen/app/output.py:152,193`.
- **Why it matters:** a small cost per issue, with a larger one: a rev bumped on one document and not the
  others prints a workbook whose sheets disagree. A "Start Rev X" action that sets the rev and date of
  every document of the substation, with the prepared, checked and approved names kept, removes it.

### 9. Medium: nothing consolidates the substations of a project

- **Step:** 11 Build, 12 Handover.
- **Cannot do:** get one procurement list or one build for a project with several substations. Build,
  Summary BOM, CSV export, issue and compare are all per substation; the Project page lists substations and
  the register only.
- **Where:** `src/bomgen/app/api.py:2136` (`build_workbook` takes one `substation_id`) and `:2163`
  (`export_summary_csv`); `src/bomgen/app/ui/screens-projects.js:124` (the project tabs: Overview,
  Substations, Documents, Vendor lists, Backup and share).
- **Why it matters:** the earlier review asked "consolidated per substation only, or also across the
  project's substations?" (its last questions); no answer is recorded in `docs/plan.md` §6 or ADR 0035. A
  client with eight substations gets eight CSVs to add up by hand. Needs a decision (question 5).

### 10. Low: the heat check is complete for the cabinet, and silent about the site temperature

- **Step:** 9 Checks.
- **Cannot do:** compare a part's `operating_temp_c` with the site. `TMax` and `TInt` are constants for the
  fan check; the design basis has no site minimum or maximum, and `operating_temp_c` (51 of 388 parts) is
  read only by the automatic SFP pick (rated down to -40 °C, ADR 0042).
- **Where:** `src/bomgen/engine/network.py:126` (the only use); `src/bomgen/models/substation.py:425-438`
  (no temperature in `DesignBasis`); `src/bomgen/checks.py:409-457` (the airflow and natural-convection
  checks, which are complete).
- **Why it matters:** a 0 to 60 °C part on a site that reaches -5 °C is picked on Parts and passes every
  check. The example the lead gave ("total heat vs ambient") is covered; this is its remainder.

### 11. Low: fibre cores and patch panel capacity are not compared

- **Step:** 3 Network, 9 Checks.
- **Cannot do:** be told that the fibre links outnumber the patch panel's cores, or that a second panel is
  needed. The FOPP's pigtails are its `cores` (96), whatever the fibre count.
- **Where:** `src/bomgen/engine/kits.py:36` (`qty == "cores"`); `src/bomgen/checks.py` (no patch-panel
  check; `grep PATCH_PANEL` finds only the duplicate-tag list at `:221`); `data/library/psa-devices.yaml`
  (21 of 28 patch panels have no `cores`).
- **Why it matters:** a SCADA engineer counts fibres. The suggested cords (M65) already know the number of
  SM and MM links; the comparison is one line.

### 12. Low: the Power sheet total is not compared with a station allocation

- **Step:** 2 Design basis, 9 Checks.
- **Cannot do:** state the DC and AC load the power system designer allotted to the PSA panels and be warned
  when the Power Consumption total exceeds it. `DesignBasis` has no such value.
- **Where:** `src/bomgen/models/substation.py:425-438`; `src/bomgen/checks.py` (no total-power check;
  `ventilation_checks` and `dc_main_checks` work per cabinet).
- **Why it matters:** the Power sheet is the document the engineer hands to the power designer; the app
  produces its total (2,177.5 W DC in the example) and never asks whether it fits.

## B. How the library is presented and used

### 13. High: a part cannot be found by what it does

- **Step:** the Library list, the detail pane, and the Parts picker.
- **Cannot do:** search by ordering code or description, or filter by Purdue level, supply, voltage,
  temperature class, mounting, speed or media. The search box matches `id`, `make`, `model` and `tags`;
  the filters are category, data quality, "has alternatives" and "assumed values". The picker matches
  `part_id`, make, model, the alternative line and tags; Loose material's list matches id, make and model.
- **Where:** `src/bomgen/app/ui/screens-library.js:186-187` (`matches`) and `:197-204` (the toolbar);
  `src/bomgen/app/ui/screens-parts.js:339`; `src/bomgen/app/ui/screens-loose.js:195`.
- **Why it matters:** an engineer holding the client's specification ("24 port, fibre, -40 to 85 °C,
  125 V DC") has to open parts one by one; one holding an order code from a quotation cannot find the
  part at all.

### 14. High: the function tags are the category, the level and one port count, so they add little to search

- **What they hold:** `data/library/build.py:214-223` writes three things: the category name, a switch's
  level ("L2 switch"), and the largest single port group as "N-port". In `psa-devices.yaml` the 388 parts
  have 42 distinct tags: 66 "Component", 49 "Cable", 31 "Accessory", 28 "Patch panel", 27 "SFP", 26
  "Network switch", 26 "1-port", 15 "Firewall" and so on; 318 parts have one tag, 44 two, 26 three.
- **Gaps:** none mentions speed, media, voltage, temperature, mounting or protocol (0 of 388). "1-port" is on
  25 SFPs and a media converter and tells nothing. "N-port" is the largest group, so the L2 `RST2228-L2`
  (20 SFP slots plus 4 uplink slots) reads "20-port". Category and level are already the category filter
  and the Role label, so a search for "L1 switch" finds what the category filter finds.
- **Where:** `data/library/build.py:214-223`; `src/bomgen/app/ui/screens-library.js:17,186`;
  `src/bomgen/app/ui/screens-libedit.js:80` (a part added in the app has no tag unless typed).
- **Why it matters:** M81 closed the review's "classification for search" with this; it is not enough for
  the search the review described. Better tags (speed and media of the port groups, supply and voltage,
  temperature class, mounting) can be derived from fields the model already holds; a protocol tag needs
  data the library does not have (question 4).

### 15. Medium: the list and the detail pane show 10 of the model's fields; the rest needs the editor

- **Cannot do:** see, without opening *Edit device*, a part's ports, height, inrush, input voltage range,
  operating temperature, hardwired points or successor. The list has two data columns (supply and watts,
  and the device-database quality when a record exists); the Overview shows part id, make, model,
  ordering code, category, tags, tag, supply, power, rated power. The Datasheet tab shows the
  device-database record, which exists only for parts that have one. The table cannot be sorted and two
  arbitrary parts cannot be compared: the comparison is the part's own alternative group.
- **Where:** `src/bomgen/app/ui/screens-library.js:206-207` (columns), `:232` (Overview), `:233-234`
  (Datasheet, from the record); `src/bomgen/models/library.py:230-282` (`DeviceType`); the overview
  payload carries every field (`src/bomgen/app/api.py:423`), the screen does not use them.
- **Why it matters:** the figures that the BOM uses (ports for SFPs, `height_u` for the rack, `inrush_a`
  for the MCB) are the ones the browsing engineer cannot see.

### 16. Medium: the editor cannot set six model fields, two of which other features read

- **Not editable in the device editor, and in no other screen:** `input_v_min`, `input_v_max`
  (`input_v_max` appears only as a Sources row once it is set), `inrush_ms`, `tag_pattern`, `media`,
  `length_m`, and `note` (written only by *Send back*). The CSV export has all of them (it is built from
  `DeviceType.model_fields`).
- **Where:** `src/bomgen/app/ui/screens-libedit.js:78-103` (`TABS`: Electrical lists supply type,
  voltage, supplies, power, inrush, load, hwio, DIs, temperature, two flags; Ports and mounting lists
  height and cores); `src/bomgen/models/library.py:241,254-255,266-268,275`;
  `src/bomgen/library_store/csv_export.py:91-101`.
- **Why it matters:** the supply range is what the DC check of finding 3 reads (`checks.py:687`);
  `media` and `length_m` are what the cable suggestions match a library cord by
  (`src/bomgen/engine/cables.py:82`), so a cord added in the app is never suggested; `inrush_ms` decides
  whether an inrush counts for the branch MCB (`engine/dc_dist.py`, 10 ms). All three need a spreadsheet
  round trip today.

### 17. Medium: the app cannot say which projects use a part

- **Cannot do:** open a part and see which projects, substations and rows use it. The editor shows "This
  device is in use" for the one open substation. Health lists *obsolete* parts in use, and reads only each
  substation's `equipment` list: a part on a hand-written panel, in loose material or as a child is not
  counted.
- **Where:** `src/bomgen/app/ui/screens-libedit.js:131-134` (users only when a project and substation are
  open); `src/bomgen/app/api.py:641` (`library_part_users` takes one project file and substation);
  `src/bomgen/library_store/health.py:81-95` (`parts_in_use`, equipment only) and `:63-67` (obsolete only).
- **Why it matters:** before deleting, retiring or editing a part (the M93 retirement of true duplicates
  is the next case) the owner must know what it touches; and Q80's plan to retire parts rests on it.

### 18. Medium: a part added in the app, or imported from a CSV, starts as `released`, so the Review queue is not fed

- **Cannot do:** use the draft, reviewed and released flow of ADR 0037 for new parts. *Add a device* (blank
  or a copy) writes no `state`, so the part is `released`; a copy keeps the source's state; the CSV import
  has no draft step. The Review tab lists only parts that someone set to draft or that *Propose for the
  library* (M69) wrote as draft. The shipped library is 388 `released`, so the tab is empty on a fresh
  install.
- **Where:** `src/bomgen/app/library_edit.py:356-382` (`add_device`, no state); `:426-439` (the one place
  that writes `draft`); `grep -rn '"draft"' src/bomgen/library_store` finds nothing; `docs/decisions/0037`
  item 1 (default `released`); the earlier review's "Intake ... accepts rows into `draft`".
- **Why it matters:** the engineer who adds a part from a datasheet and the owner who must review it are
  not told apart; a part that has just been typed can be on a BOM with no warning (`part_state_checks`
  warns only on draft or obsolete).

### 19. Medium: the part pickers are not one component, and the ones outside Parts show ids and no state

- **Cannot do:** pick a part by make and model, with its role, state, quality and alternatives, anywhere but
  Parts. Elsewhere: Loose material's *Add* lists id first with a make and model sub-line, capped at 40;
  Spares' *Add a spare item* is a plain `<select>` of all 388 parts as "id: description" with no search;
  the hand-written panel editor's *Add device* is a `<select>` grouped by category with "id · label"; *Add
  a device* in the library has "Start from" as a select of "A copy of id"; Catalogues › Housekeeping lists
  raw ids. None shows state, assumed figures or the vendor list. On Parts the picker itself shows no state
  (`option()` has no `state`, so a draft part shows no chip and "Search all parts" offers obsolete parts
  unmarked) and no `assumed` mark; the *assumed* chip appears only after the pick (`screens-parts.js:119`).
- **Where:** `src/bomgen/app/ui/screens-loose.js:195-196`; `src/bomgen/app/spares.py:45-48` and
  `src/bomgen/app/ui/screens-spares.js:76-80`; `src/bomgen/app/ui/screens-panel-editor.js:294`;
  `src/bomgen/app/ui/screens-libedit.js:451-458`; `src/bomgen/app/ui/screens-library.js:306`;
  `src/bomgen/app/parts.py:622-642` and `:154-173` (`row_choices` drops obsolete parts only).
- **Why it matters:** Ali's rule is that a part is named by make and model, not by id (Q82, M83, M84).
  `docs/plan.md` M84 records that Review, Health and the Alternatives tab still lead with the id; the
  other lists were not on any list.

### 20. Low: sourced or assumed is shown in two systems, and neither is on the list or in the picker

- **Cannot do:** see in one place whether a figure is sourced. The library list's *Data* column and the
  picker's badge are the device database's `verified` flag (confirmed, partial, unverified); the model's
  per-field `sources` (ADR 0037, 114 shipped parts carry an `assumed` one) show as an *Assumed values*
  filter, in the editor's Sources table, in Health, and as a chip on a Parts row after picking. The detail
  pane's "Sources" is the record's URL list, not the model's sources.
- **Where:** `src/bomgen/app/ui/screens-library.js:84` (`assumed` computed, used only by the filter),
  `:206-207` (the Data column), `:234` (record sources); `src/bomgen/app/parts.py:632` (`data_quality`
  only); `src/bomgen/app/ui/screens-libedit.js:263-283`.
- **Why it matters:** an engineer judging a pick sees "Confirmed" next to a part whose power is assumed.

## C. Checks the lead asked about

| Check | Result | Evidence |
| --- | --- | --- |
| Supply voltage of a device against the station DC voltage | Partly there; gaps in finding 3 | `checks.py:677-700`, only with a stated `dc_voltage_v`, only with an input range, AC by equality |
| An AC-only device in a DC-only panel | Rejected as stated: no panel is DC-only (every panel has CINC and an AC section) and a `VAC` part gets its own AC branch (ADR 0025, spec "AC-powered devices"). The real gap is the unflagged switch of supply (finding 3) | `docs/spec/generator-spec-v2.md` "AC distribution" |
| Total heat against ambient | There for the cabinet: forced airflow, natural convection, line-up. Missing: part ratings against the site (finding 10) | `checks.py:409-457` |
| Time-sync port needs | Not made, not possible today (finding 5) | `checks.py:713-717` |
| Serial port counts on the RTAC | Not made, not possible today (finding 6) | `models/panel.py:102` |
| Fibre cores against patch panel capacity | Not made (finding 11) | `engine/kits.py:36` |
| A 10G port plan with no 10G SFP | Covered by M46: the build stops with "no SFP in the library for 10G ..." and Parts shows it on the row (`engine/network.py:110-113`; `screens-parts.js:178`). It is an error found at build, not a line on Checks. Content for the lead: the library has no 10G SFP among its 27 SFPs, while 8 shipped switches have 10G ports | `data/library/psa-devices.yaml` |
| I/O capacity | Checked, not sized (finding 4) | `checks.py:460-487` |

## D. Proposed milestones

Numbers are left blank for the lead. "Area" names the agent that owns the files; `checks.py` and the Loose
material page are the lead's.

| Milestone | Goal | Findings | Area | Needs Ali |
| --- | --- | --- | --- | --- |
|  | Design basis tab gets the spares policy (percent per category, minimum, categories) and the cord lengths; Spares and Loose material link to them; round-trip writers and tests | 1 | `setup-design-basis` | No |
|  | A new substation asks for its design basis (DC and AC voltage, time sync, scope, vendor list) in the setup step, or Checks says "no design basis stated, N checks skipped" | 2 | `setup-design-basis` (dialog, seeds), lead (`checks.py` line) | Yes, question 1 |
|  | Supply shown and checked: voltage and input range on the picker option and the alternatives comparison, a "different supply from the part it replaces" chip, and a voltage check that falls back to the constants when no basis is stated and covers parts with only `voltage_v` | 3 | `parts-network` (picker), `library-parts` (comparison), lead (`checks.py`) | Yes, question 2 |
|  | I/O sizing: from the HWIO total, the number of DI modules or chassis the BOM needs, or at least a failed check that names the shortfall and the remedy | 4 | `parts-network`, lead (`checks.py`) | Yes, question 3 |
|  | Model time sync, serial ports and protocols on library parts (port kinds, counts, protocol list), then checks on the clock, the RTAC and the gateway; research for the shipped parts | 5, 6, 14 | `library-parts` (model, ADR), `device-research`, lead (`checks.py`) | Yes, question 4 |
|  | Spares policy for catalogue lines (a spare per MCB rating, terminal type, aux contact) | 7 | `issue-outputs` | Yes, question 6 |
|  | *Start the next revision*: sets the rev and issue date of every document of the substation after an issue | 8 | `issue-outputs`, `setup-design-basis` (the register) | No |
|  | A project-wide Summary BOM and CSV (and a build of every substation) | 9 | `issue-outputs` | Yes, question 5 |
|  | Site temperature range in the design basis and a check of `operating_temp_c` against it; a total-power allocation and its check | 10, 12 | `setup-design-basis`, lead (`checks.py`) | Yes, question 7 |
|  | Fibre core check: the SM and MM links against the patch panel's cores | 11 | lead (`checks.py`), `issue-outputs` (the link count in `engine/cables.py`) | No |
|  | Library search and filters: ordering code and description in the search; filters for level, supply, voltage, temperature, mounting, port speed and media; sortable columns; richer tags derived from existing fields | 13, 14 | `library-parts` | No (a protocol tag is in question 4) |
|  | Library detail pane shows the sized fields (ports, height, inrush, input range, temperature, hardwired points, successor) and the model's sources; side-by-side compare of two chosen parts | 15, 20 | `library-parts`, `ui-design` | No |
|  | Device editor: the six missing fields (`input_v_min`, `input_v_max`, `inrush_ms`, `tag_pattern`, `media`, `length_m`) and `note` | 16 | `library-parts` | No |
|  | *Where used*: every project and substation on this PC, on the part's detail pane and in Health, reading equipment, panels, loose material and children | 17 | `library-parts` | No |
|  | New parts start as `draft` (Add a device and CSV intake), so the Review queue is fed | 18 | `library-parts` | Yes, question 8 |
|  | One part picker (make and model, role, state, quality, assumed, vendor list, alternatives) used by Parts, Loose material, Spares, the panel editor, Add a device and Catalogues | 19 | `parts-network` (component), `ui-design`, `library-parts`, `issue-outputs`, lead (Loose material) | No |

Suggested order: 1, 2 and 3 first (they change BOMs or hide checks), then 13 to 16 (the library as a tool),
then the rest. Findings 1, 13, 16 and 17 need no decision and can start at once.

## E. Questions for Ali

1. **A new substation and its design basis (finding 2).** (a) The setup step asks for the design basis
   (DC and AC voltage, time sync, scope, vendor list) with the previous substation's values as defaults,
   and Checks says so when none is stated (recommended: one place, no hidden skips). (b) Only Checks says
   "no design basis stated"; the engineer finds the tab. (c) Leave as it is.
2. **A supply check without a stated design basis (finding 3).** (a) Always check a picked part's input
   range and voltage against the effective station voltage, 125 V by default, as a warning, and show the
   voltage on the picker and the alternatives (recommended: the 125 V default is already used for the
   sizing; golden values unchanged, the example's parts pass). (b) Keep the check tied to a stated design
   basis and only show the voltage. (c) Make a mismatch a failure, not a warning.
3. **I/O capacity (finding 4).** (a) Keep the check, name the shortfall in modules and say what to do
   (recommended: no rule changes, cheap). (b) Size the DI modules or chassis from the HWIO total, with a
   quantity override (changes the BOM of any project over capacity; needs an ADR). (c) Leave it.
4. **Time sync, serial ports and protocols (findings 5, 6, 14).** (a) Add serial and sync port kinds and
   a protocol list to `DeviceType`, and checks on the clock, the RTAC and the gateway (recommended once a
   project needs one; an ADR and datasheet research for the shipped parts). (b) Only richer function tags
   from existing fields now, no new model. (c) Leave them to the engineer.
5. **Several substations (finding 9).** (a) A project-wide Summary BOM and CSV (recommended: the
   procurement hand-off is per project). (b) Per substation only, as today (the earlier review's open
   question stays closed by default). (c) Also a build of every substation at once.
6. **Spares for breakers and terminals (finding 7).** (a) A spares rule per catalogue family (a percent and
   a minimum per MCB rating and terminal type) in the policy (recommended). (b) Keep it by hand in the
   Spares page. (c) A fixed list in the design basis.
7. **Site temperature and power allocation (findings 10, 12).** (a) Add `ambient_min_c` and `ambient_max_c`
   to the design basis with a check of parts' `operating_temp_c`, and leave the power allocation out
   (recommended: the temperature data already exists on 51 parts). (b) Both. (c) Neither.
8. **New parts and the review queue (finding 18).** (a) A part added in the app or from a CSV starts as
   `draft`; the engineer marks it reviewed and the owner releases it (recommended: it makes ADR 0037's
   intake real; a local part is warned on until reviewed). (b) Keep `released` and rely on *Propose for the
   library*. (c) Draft only for the CSV import.
