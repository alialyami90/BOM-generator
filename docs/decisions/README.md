# Architecture decision records

One ADR per significant design choice. Copy `0000-template.md` to the next free
number, keep it short, and link it from `docs/plan.md` when it changes the plan.
An ADR stays "Proposed" until Ali accepts it in review.

| # | Decision | Status |
| --- | --- | --- |
| 0001 | [Record decisions as ADRs](0001-record-decisions.md) | Accepted |
| 0002 | [Tech stack: Python 3.12, pydantic, YAML, typer](0002-tech-stack.md) | Accepted |
| 0003 | [Write .xlsx with XlsxWriter, read back with openpyxl](0003-xlsx-writer-library.md) | Accepted |
| 0004 | [One BOM sheet per cabinet with hidden HWIO column](0004-single-bom-sheet-per-cabinet.md) | Accepted (Ali, 2026-10-28) |
| 0005 | [Pipeline: rule engine → sheet models → thin writer](0005-pipeline-architecture.md) | Accepted (Ali, 2026-10-28) |
| 0006 | [CI gated by paths-filter with an always-on ci-status job](0006-ci-docs-only-gating.md) | Accepted |
| 0007 | [Windows desktop app: pywebview + PyInstaller + Inno Setup](0007-windows-desktop-app-stack.md) | Accepted (Ali, 2026-10-28) |
| 0008 | [Device library updates as `.bomlib` packages](0008-library-update-packages.md) | Accepted (Ali, 2026-10-28) |
| 0009 | [Installer layout and releases](0009-installer-layout-and-releases.md) | Accepted (Ali, 2026-10-28) |
| 0010 | [Input schema details and validation behaviour](0010-input-schema.md) | Accepted (Ali, 2026-10-28) |
| 0011 | [UI design language and bundled fonts](0011-ui-design-language.md) | Accepted (Ali, 2026-10-28) |
| 0012 | [Projects hold substations; sharing by `.bomproj` export](0012-projects-substations-bomproj.md) | Accepted |
| 0013 | [Switches sized from the IED count; panels laid out automatically](0013-network-sizing-and-panel-layout.md) | Accepted |
| 0014 | [Engine output model and group A–H derivation choices](0014-engine-data-model.md) | Accepted |
| 0015 | [Desktop app: how the UI calls the engine](0015-desktop-app-bridge.md) | Accepted (Ali, 2026-10-28) |
| 0016 | [Check report and revision comparison](0016-check-report-and-revision-comparison.md) | Accepted (Ali, 2026-10-28) |
| 0017 | [Alternatives as library parts; catalogue brand sets](0017-alternatives-and-catalogue-brands.md) | Accepted (Ali, 2026-10-28) |
| 0018 | [Library CSV exchange](0018-library-csv-exchange.md) | Accepted (Ali, 2026-10-28) |
| 0019 | [Branch MCBs sized from device data](0019-branch-mcb-sizing.md) | Accepted (Ali, 2026-10-28) |
| 0020 | [Loose material on its own sheet](0020-loose-material-sheet.md) | Accepted |
| 0021 | [Round-trip YAML writers, checked before they write](0021-round-trip-writers.md) | Accepted (Ali, 2026-10-28) |
| 0022 | [Free-text loose items](0022-free-text-loose-items.md) | Accepted (Ali, 2026-10-28) |
| 0023 | [Separate AC and DC MCB choices](0023-separate-ac-and-dc-mcb-choices.md) | Accepted (Ali, 2026-10-28) |
| 0024 | [Part overrides and derived parts](0024-part-overrides-and-derived-parts.md) | Accepted (Ali, 2026-10-31) |
| 0025 | [One AC branch MCB per AC-powered device](0025-ac-branch-per-vac-device.md) | Accepted (Ali, 2026-10-31) |
| 0026 | [Device nameplates](0026-device-nameplates.md) | Accepted (Ali, 2026-10-31) |
| 0027 | [Port speeds 2.5G, 5G and 25G](0027-port-speeds-2-5g-5g-25g.md) | Accepted (Ali, 2026-10-31) |
| 0028 | [Power Consumption follows the branch MCB](0028-power-consumption-follows-the-branch-mcb.md) | Rejected (Ali, 2026-11-01) |
| 0029 | [Larger fans for hot cabinets](0029-larger-fans-for-hot-cabinets.md) | Accepted (Ali, 2026-11-01) |
| 0030 | [Every device tag has level, type, side and number](0030-every-device-tag-has-level-type-side-and-number.md) | Accepted (Ali, 2026-11-01) |
| 0031 | [Design basis](0031-design-basis.md) | Accepted (Ali, 2026-11-03) |
| 0032 | [Housekeeping as panel inputs](0032-housekeeping-as-panel-inputs.md) | Accepted (Ali, 2026-11-03) |
| 0033 | [Terminal rules as panel inputs](0033-terminal-rules-as-panel-inputs.md) | Accepted (Ali, 2026-11-03) |
| 0034 | [IED schedule](0034-ied-schedule.md) | Accepted (Ali, 2026-11-03) |
| 0035 | [Issue sheets](0035-issue-sheets.md) | Accepted (Ali, 2026-11-03) |
| 0036 | [Recorded issues](0036-recorded-issues.md) | Accepted (Ali, 2026-11-03) |
| 0037 | [Record lifecycle and sources](0037-record-lifecycle-and-sources.md) | Accepted (Ali, 2026-11-03) |
| 0038 | [RedBox and media converter roles](0038-redbox-and-media-converter-roles.md) | Accepted (Ali, 2026-11-04) |
| 0039 | [PDF export of the issued sheets](0039-pdf-export.md) | Accepted (Ali, 2026-11-04) |
| 0040 | [Overrides listed in Checks, reasons for risky ones](0040-overrides-in-checks-and-reasons.md) | Accepted |
| 0041 | [An SFP choice on any row with fibre ports](0041-sfp-choice-on-any-fibre-row.md) | Accepted (Ali, 2026-11-27) |
| 0042 | [Operating temperature on library parts](0042-operating-temperature-on-library-parts.md) | Accepted |
| 0043 | [One make name for the RUGGEDCOM family](0043-one-make-name-for-the-ruggedcom-family.md) | Accepted (Ali, 2026-11-27) |
| 0044 | [A check that cannot run is reported as Skipped](0044-a-check-that-cannot-run-is-reported-as-skipped.md) | Accepted (Ali, 2026-11-29) |
| 0045 | [A check names things as the screens do](0045-a-check-names-things-as-the-screens-do.md) | Accepted (Ali, 2026-11-29) |
| 0046 | [An assumed design value is marked in the substation file](0046-an-assumed-design-value-is-marked-in-the-file.md) | Accepted (Ali, 2026-11-29) |
| 0047 | [A spares rule per catalogue family](0047-spares-rule-per-catalogue-family.md) | Accepted (Ali, 2026-11-29) |
