# Unit tests

One module per rule area of the spec (tags, DC distribution, AC distribution,
terminal blocks, HWIO, power, heat, writer). Each test names the rule it pins.
A milestone with several modules may group them in a subfolder,
`tests/unit/<area>/`.

| Module | Milestone | What it checks |
| --- | --- | --- |
| `test_models_base.py` | M1 | shared field types: quantities, revisions, Excel sheet names, text templates |
| `test_library_model.py`, `test_panel_model.py`, `test_project_model.py` | M1 | input models: accepted and rejected values, defaults, cross-field rules |
| `test_yaml_source.py`, `test_loader.py`, `test_mirror.py`, `test_errors.py` | M1 | YAML loading, relative file references, panel mirroring, readable errors with file and path |
| `test_schema.py` | M1 | JSON Schema export, and that `schemas/` matches the models |
| `test_build.py` | M7 | the shared build sequence `bomgen build` and the app call: workbook name, the workbook and its check report, `--no-checks`, comparison with a previous issue |
| `test_cli.py` | M1, M7 | `bomgen validate`, `bomgen build` (input problems, unknown substation), `bomgen schema`, `--version`, UTF-8 output on a Windows console |
| `test_device_db.py` | device DB | `data/device-db/` covers every example-library part both ways, cites sources, gives two alternative brands with low/mid/high parts, repeats no library fields; the plan M102 and M104 records follow their own looser rules (Q112) |
| `library_store/test_library_manifest.py`, `test_library_package.py` | M8 | `.bomlib` manifest and versions; packing, checksums, tampered or mismatched packages rejected |
| `library_store/test_library_store.py`, `test_library_diff.py` | M8 | per-user store: install, activate, downgrade refusal, rollback, safe failed imports; part diff |
| `library_store/test_library_service.py`, `test_library_cli.py`, `test_library_wiring.py` | M8 | `bomgen library` commands and their wiring into `bomgen`, schema validation on pack and import |
| `test_launcher.py` | M11 | frozen-app entry points: `.bomlib` double-click import, `.bomproj` and window placeholders, `BOMGEN_NO_DIALOGS`, CLI delegation, self-test module manifest |
| `test_packaging.py` | M11 | Inno Setup script and PyInstaller spec: per-user install, Windows versions, `.bomlib` and `.bomproj` associations, kept libraries on uninstall |
| `test_bundle_container.py` | M8b | the zip container `.bomlib` and `.bomproj` packages share: round trip, changed-file and size-cap checks, Windows-unsafe or case-clashing names, skipped symlinks |
| `project_store/test_project_export.py`, `test_project_import.py`, `test_project_backup.py`, `test_project_workspace.py` | M8b | `.bomproj` export without `out/`, import into the workspace with overwrite refusal and safety backup, library-version note, `Backups/`, workspace location |
| `project_store/test_project_cli.py`, `test_project_public_api.py` | M8b | `bomgen project export\|import\|backup` and what the launcher and app may import |
| `engine/test_engine_bom_model.py` | M2 | BOM line, quantity, separator and table models (ADR 0014) |
| `engine/test_engine_tags.py` | M2 | tag naming: range tags, LAN and level tokens, gateway numbering, FOPP tag |
| `engine/test_engine_kits.py`, `test_engine_network.py`, `test_engine_housekeeping.py` | M2 | groups A–D: enclosure and devices with kit children, network accessories (SFPs, FOPP, cable managers, serial cables), housekeeping kit |
| `engine/test_engine_pipeline.py` | M2–M4 | `pipeline.build`: groups A–H in two passes, the loose-material table, power and heat |
| `writer/test_sheet_model.py` | M6 | sheet model defaults and the inputs it rejects before writing |
| `writer/test_xlsx_cells.py`, `test_xlsx_layout.py` | M6 | values, live formulas, styles, merges, column widths, row heights, hidden columns, read back with openpyxl |
| `writer/test_xlsx_print.py`, `test_xlsx_header_footer.py` | M6 | print setup, sheet view, page header and footer |
| `writer/test_no_xlsx_in_repo.py` | M6 | no generated `.xlsx` is committed |
| `writer/test_xlsx_replace.py` | M6 | a workbook replaces the file at its path only once complete, so a failed write or replace keeps the issued one |
| `test_substation_model.py` | M1b | substation model: documents, panels, equipment, network, spares, layout (ADR 0012/0013) |
| `test_substation_loader.py` | M1b | loading a project with substations: key-by-key defaults, document register keys, equipment, library |
| `library_store/test_library_preview.py` | M8b | library import dry-run: every check listed, nothing written |
| `project_store/test_project_preview.py`, `test_project_backups.py` | M8b | project import dry-run; listing and restoring the backups in `Backups/` |
| `project_store/test_project_restore_preview.py` | M8b | the restore dry-run: `restore_backup`'s two refusals as checks before the import checks, nothing written |
| `project_store/test_project_rename.py` | M8b | importing under a new id (keep both): only `project.id` changes, taken and unsafe ids refused, the suggested free id |
| `app/test_app_window.py`, `test_app_api.py` | M10a | the pywebview window and its refusals (missing UI files or WebView2), the Python API the UI calls (ADR 0015) |
| `app/test_app_ui_assets.py` | M10a | the app's UI files are complete, offline and in step with the M9 design |
| `engine/test_engine_ac_dist.py` | M3 | group E AC distribution: branches in load order with spares, CINC, breaker catalogue codes, MCB count |
| `engine/test_engine_dc_dist.py` | M3 | group F DC distribution: branches per feed, spares, branch and main MCB ratings, overrides, aux contacts |
| `engine/test_engine_terminals.py` | M3 | group G terminal strips: the terminal block table per panel kind, X3/X4 rules, device strips (XDIP, XDIN, XRTAC) |
| `engine/test_engine_grounding.py` | M3 | group H grounding busbars |
| `engine/test_engine_assemble.py` | M3 | revision marks per cell (OUT-8) |
| `library_store/test_library_device_db.py` | M8 | device-database records packed in a `.bomlib`, checked on pack and loaded after import |
| `engine/test_engine_calc_model.py` | M4 | power and heat formulas: total power, sizing columns N–R, supply label, block margin, BTU |
| `engine/test_engine_power.py` | M4 | Power Consumption rows: powered rows DC then AC in BOM order, voltages, external block at 125 V, summary |
| `engine/test_engine_thermal.py` | M4 | required airflow, surface area, natural-convection rise, line-up check, the automatic ventilation choice |
| `sheets/test_grid.py` | M5 | sheet builder helpers: quoted sheet references, frames, merges |
| `sheets/test_bom_sheet.py` | M5 | panel BOM sheet: title, header row, SR.NO formula, separators, quantities |
| `sheets/test_power_sheet.py` | M5 | Power Consumption sheet: layout, references to the BOM sheets, power, sizing and block-total formulas |
| `sheets/test_heat_sheets.py` | M5 | Heat Dissipation and Heat Calculations sheets: blocks, formulas, notes, frames, print setup |
| `sheets/test_header_footer.py` | M5 | page header and footer per sheet, logo, calculation-sheet header size |
| `app/test_app_library_api.py` | M10b | the Library screens' API: browse with device-database records, import review, import, versions |
| `app/test_app_projects_api.py` | M10b | the Home and Project page API: the project list and status, recent folders in the app home, open, export, backup, import and restore, `show_in_folder` limited to listed files |
| `engine/test_sizing.py` | M1c | network sizing rules R1–R4 (ADR 0013): reserved and spare ports, L1 and L2 switch counts, the L1 switch the tool picks |
| `engine/test_layout.py` | M1c | panel layout rules R5–R8: 32U fill, blank plates, cable managers, A/B streams, common devices, overrides and removals |
| `engine/test_layout_cli.py` | M1c | `bomgen layout` writes and relists the generated panel files and keeps hand-written ones; `bomgen build` lays them out again unless `--no-layout` |
| `engine/test_checks.py` | M7 | the step 15 check report: SFPs against slots, DC mains against ΣQ, ventilation, DI capacity (ADR 0016) |
| `test_revision.py` | M7 | comparison with the previous issue (OUT-8, Q10): changed, added and removed rows and sheets |
| `app/test_app_substation_api.py` | M10c | the Settings and Network API, read-only: register documents, output file name, constants against the project defaults, equipment, located problems |
| `app/test_app_preview_api.py` | M10d | the Preview API: each panel sheet's rows and the calculation sheets from the engine's build result, or why there is nothing to show |
| `app/test_app_output_api.py` | M10d | the Checks and Build API: checks, build target, the workbook and its report, every Build refusal (`has_errors`, `file_exists`, `file_open`, `bad_name`, `bad_folder`, `bad_previous`, `engine`) |
| `app/test_app_network_api.py` | M10c | the Network result, L1 ranking and Panels board against the layout golden: the tool's L1 pick, moved devices, hand-written panels, layout errors |
| `app/test_app_layout_api.py` | M10d | Checks, Build and Preview lay out generated panels as `bomgen build` does; layout errors block, warnings show, hand-written panels are built as they are |
| `test_library_alternatives.py` | M13 | alternatives as parts (`alt_group`, `tier`), MCB trip curve, magnetic multiples, DC rating and codes, catalogue brands and the brand choice, input voltage range (ADR 0017) |
| `test_catalogue_choice_loader.py` | M13 | the loader resolves the catalogue brand choice per substation: project default, key-by-key substation override, unknown brands named (ADR 0017) |
| `library_store/test_library_local.py` | M16 | an edited library saved as the next local version (`+local.N`) with its manifest, refusals that write nothing, the `.bomlib` backup (ADR 0018) |
| `library_store/test_library_edit.py` | M16 | library edit operations by path, problems located by part id, references kept, per-field validation for the editors |
| `library_store/test_library_csv_export.py` | M16 | CSV export for Excel: one table per file, child tables keyed by part id and position, UTF-8 with a byte order mark, same bytes every time (ADR 0018) |
| `library_store/test_library_csv_import.py` | M16 | CSV import: dry-run checks, Excel's semicolons and decimal commas, cell problems by table, row and column, formula warnings, `--skip-invalid`, the saved local version |
| `library_store/test_library_alt_comparison.py` | M16 | the comparison rows of a device and its alternatives: order, deltas against the device, data quality from the device database |
| `test_round_trip.py` | M17a | round-trip YAML writing keeps comments, quoting and blank lines of hand-written files; atomic replace (ADR 0021) |
| `test_edit.py` | M17a | substation writers for the panel editor and board: only edited lines change, invalid values not written, options, port plan, layout overrides |
| `test_panel_edit.py` | M17b | writers for hand-written panel files: write, create, delete, and the refusals |
| `test_fields.py` | M17c | field writers for project defaults and substation overrides, per-field validation, list rows, the document register's users, assumed values |
| `test_lifecycle.py` | M17d | create and delete projects and substations: ids, copies with panels and documents, backups before a delete |
| `app/test_app_edit_api.py` | M17 | the app's editing endpoints: what is written, refused edits, the refreshed board, whether a move fits and the rack space it leaves (ADR 0021) |
| `test_shipped_library.py` | M14 | the shipped `data/library/psa-devices.yaml`: up to date with its sources, the example plus the originals' datasheet inrush and input range, builds the example project, C60H-DC is DC only (plan Q38) |
| `engine/test_engine_shipped_library.py` | M15 | MCB sizing with the shipped library: 6 A for the SEL branches that clear their inrush, the 2 A floor elsewhere, spares, unchanged mains, the float-voltage warnings |
| `library_store/test_library_record_edits.py` | M16 | device-database record edits: one field at a time, new and removed records, problems by part and field, saved in a local version with its release notes (ADR 0018) |
| `app/test_app_library_edit.py` | M16 | the device editor's pending set and endpoints: kept between sessions, review entries, refused edits, new and copied devices, deletes, saving a local version, part users |
| `app/test_app_library_csv.py` | M16 | the app's library export and CSV import: one folder per export, the review of changed and bad rows, accepted rows reaching the pending set |
| `app/test_app_project_fields.py` | M17c | the Project page's fields: client, shared defaults, refused values, the logo copy, catalogue brand choices |
| `app/test_app_substation_fields.py` | M17c | a substation's Network inputs and equipment rows: writes, emptied spares, refused values, added and removed rows with Undo, brand choices |
| `app/test_app_next_revision.py` | M170 | Start the next revision on Build: each document's rev now and next, one write of the new revs and date, Build as issued again, the Revision History after two issues, Undo, and the refusals (`already_issued`, `bad_revision`, `bad_date`, `register_changed`, `has_errors`) |
| `app/test_app_register.py` | M17c | the document register: what uses each document, assumed dates and Confirm, Add with a free key, Remove and a refused remove, dates written as dates |
| `app/test_app_lifecycle_api.py` | M17d | create, rename and delete projects and substations in the app: ids from names, copies, backups before a delete, the first core switches |
| `test_loose_edit.py` | M18 | loose-material writers: library and free-text items, move, remove, host panel, per-field checks (ADR 0022) |
| `app/test_app_loose_api.py` | M18 | the Loose material page's API: the list with its library parts, add, edit, move and remove, refused edits not written, per-field messages, the host panel's document |
| `engine/test_layout_write.py` | M19 | `write_generated_panels`: the panel files `bomgen layout` and the app's Lay out panels button write |
| `test_derived_parts.py` | M20 | derived parts: an equipment entry's part number, overrides and SFP choice (ADR 0024) |
| `test_parts_edit.py`, `app/test_app_parts_api.py` | M23 | the Parts page: its writers and its API (ADR 0024) |
| `engine/test_preview.py`, `app/test_app_device_preview_api.py` | M24 | the panel layout: every generated unit with its U, MCBs and strips, and the page's API |
| `engine/test_engine_nameplates.py`, `sheets/test_nameplate_sheet.py` | M26 | device nameplates: one BOM row per panel, the plates' text and the Nameplates sheet (ADR 0026) |
| `test_ci_workflow.py` | CI | the CI workflow's docs-only gating keeps `docs/ui/` and `data/` out of the skip (ADR 0006) |
| `app/test_app_panel_page.py` | M32a | the panel editor's page: header facts, enclosure, document, options, devices and their source, port plans, YAML |
| `app/test_app_hand_panels.py` | M32b | hand-written panels: add to `manual_panels`, per-field edits, delete only when nothing names the panel |
| `app/test_app_library_catalogues.py` | M36 | Library › Catalogues: brand sets per catalogue edited as pending changes, Add brand, Make default |
| `test_device_db_tools.py` | M41 | the M14 generator in `data/device-db/tools/`: alternative tiers as library parts, idempotent, skipped tiers listed |
| `engine/test_annunciator_row.py` | M45 | an annunciator equipment row goes to loose material with its part's `loose_items` as its kit, fed from panel 001 |
| `engine/test_engine_summary.py`, `sheets/test_summary_sheet.py` | M63 | the Summary BOM: lines consolidated by ordering code across panels and loose material, and its sheet (ADR 0035) |
| `engine/test_engine_spares.py`, `sheets/test_spares_sheet.py`, `app/test_app_spares_api.py` | M64 | the spares list: quantities from the policy (Q65), then overrides, exclusions and extras; its sheet and the Spares page |
| `engine/test_engine_cables.py`, `sheets/test_cable_sheet.py` | M65 | cable suggestions from the port plans, one cord per link at its upper end (Q66, Q71), and the Cable Schedule sheet |
| `engine/test_fibre_cores.py` | M176 | the fibre links that leave the cabinets, two cores each, against the patch panels' cores (plan N20): a warning when they outnumber them, Skipped for a patch panel with no cores, no item when they fit; accepted cable rows still count |
| `test_recorded_issue.py`, `test_cli_issue.py`, `sheets/test_history_sheet.py` | M66 | recorded issues (ADR 0036): the previous issue from the record, `bomgen build --issue`, and the Revision History sheet |
| `test_ied_csv.py` | M60 | the IED schedule CSV's port text (ADR 0034 item 5): count, speed and media read, defaulted, refused and round-tripped |
| `library_store/test_health.py` | M68 | library health: parts by state, assumed sources, parts without an alternative, obsolete parts projects use |
| `engine/test_redbox_and_converter.py` | M73 | RedBox and media converter roles (ADR 0038): names, tags, MCBs, power and L2 ports of a mixed network |
| `engine/test_overrides.py`, `engine/test_rules_text.py`, `app/test_app_derived_values.py` | M77 | every override a build applied, the Overrides check group and its reasons, the recorded risky overrides (ADR 0040); the rule texts; the app's derived values and their rules |
| `sheets/test_notes_sheet.py` | M71 | row notes reach their BOM lines, print nowhere on a BOM sheet, and the optional Notes sheet |
| `sheets/test_ied_sheet.py` | M80 | the optional IED Schedule sheet: one row per schedule row and port need, side ports as formulas, totals per speed, media and landing |
| `test_pdf.py` | M78 | PDF export (ADR 0039): the built-in renderer's pages, paper, headers and the header logo, repeated title rows and hidden columns, chosen sheets, and the Excel script and its refusals |
| `test_revision_marks.py` | M79 | rows marked as revised: highlighted on their sheet, the change list before issuing, recorded with the issue and cleared |
| `app/test_app_part_choices.py` | M83 | the parts a Parts row offers: its role's level for a switch, the alternatives of its own part only, no obsolete part, its current part always, the whole category still searchable, Add a device's switch list, and the choices that share a make and model in the shipped library |
| `app/test_app_l2_link_rows.py` | M89 | which Parts rows have a link to the L2 switch: none for a monitor, a keyboard or a KVM with no network port; one for a part that lists a network port, the I/O chassis and the EXT switch; a written link always shown |
| `app/test_app_parts_row_controls.py` | M90 | the controls a Parts row offers: no cable manager on a 0 U part unless one is written, its height override deciding; no A and B box on the L1 and L2 rows; no A and B, panel, rack priority, BOM text or alarm on an annunciator row; the alarm from the row's supply overrides |
| `app/test_app_add_a_device.py` | M91 | Add a device offers each default row's role (time server while there is none, workstations, KVM, console, annunciator), then the categories, never a sized switch; an added row is the set-up card's row in the file; an added workstation's tag takes its role's OWS, EWS or SRV; A and B only where the row offers it |
| `test_mcb_rating_not_in_set.py` | M106 | an MCB rating the catalogue set lacks (main MCB, DC and AC spares, a housekeeping branch), in a panel file or the generated panels' shared or own options: refused by `bomgen validate` and the panel editor's field check, one located line from `bomgen build`, and a file that holds one still opens in the panel editor with the message on the field |
| `app/test_app_design_basis_fields.py` | M123 | the spares policy and the cord lengths on Settings › Design basis (G18): each field set, changed and cleared back to the default byte for byte; the defaults an empty field shows; a bad percentage or length refused in words before anything is written |
| `test_housekeeping_role_not_in_library.py` | M124 | a heater, hygrostat or supplied smoke detector the library has no part for, asked for in a panel file, a mirror or the generated panels' shared or own options: refused by `bomgen validate` and the panel editor's field check with "This library has no … part", one located line from `bomgen build`, a file that asks still opens in the panel editor with the message on the field; with a library that has the parts, each can be chosen and builds |
| `engine/test_names.py` | M146 | the names of Parts rows below the app (Q156 (1)): role or category label, rows that share a label all numbered, each row's name by id; the engine imports no app module |
| `test_reference_messages.py` | M158 | the loader's reference messages in the engineer's words (polish-v07 N11.11): the value as typed, what exists instead, the first of a pair by name, one thing to do; no key or list index |
| `app/test_app_part_picker.py`, `app/test_app_part_picker_ui.py` | M168 | the one part picker (plan N19): every part of a row's category offered or not offered with its reason, the rule line, each part's facts, marks (worst first, none for a confirmed record) and tags in groups, the supply mark against the row's part, the SFP and accessory rules, the `part_picker` list of every part; in node (`picker.js`, its own file since M183, Q184, loaded after `keys.js`), the field, the list, the Library's one search, the chips, "not offered for this row", the keys, a click, a first option with no part and a list read from the API; M183: the rows' parts as ordered (`substation_part_picker`, `App.substationParts`), first under their own heading and named by their row, and a hand-written panel device and a spare item of one |
| `app/test_app_library_list.py` | M166 | the Library list's reply (plan N2, C3): exactly the 22 fields per part, in the library's order, the description without placeholders, the port total, data quality from the records, and the shipped list under 300 KB |
| `app/test_app_library_detail.py` | M168 | the Library detail pane's data (plan N19): the figures the engine uses with the model's sources, "Not given" and "No source", the parts that bring a part, Where used across the projects Home lists (unreadable files listed, not raised), the list's Assumed figures and the trimmed overview |

`builders.py`, `engine/engine_factories.py`, `project_store/project_builders.py`
and `writer/writer_helpers.py` hold the small builders those tests share.
