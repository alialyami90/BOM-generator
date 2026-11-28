# 0044. A check that cannot run is reported as Skipped

- Status: Proposed
- Date: 2026-11-28
- Spec sections: Data model and generation order (step 15)

## Context

Plan item G13 (milestone M118) of `docs/superpowers/plans/2026-11-28-gap-closure.md`. The design
basis checks (ADR 0031: supply voltage, Purdue scope, time sync; and the vendor list) run only on
what the design basis states. A substation with no design basis, which every new substation and
the example project are, got no item for them at all. A check that never ran looked like one that
passed, and Checks and the rail read "Clear" and "Ready".

`docs/ui/states.md` (plan G8) fixes the words: section 2 adds the state **Skipped**, section 4
makes it count against readiness ("Partly checked"), and section 6.3 gives the item's sentence.
Q116 was answered (a): a skipped check does not stop "Build as issued…".

## Decision

1. **A fourth check status, `skipped`** (`CheckStatus.SKIPPED`): the check did not run because
   something it needs is not stated. A skipped item is not a pass, not a warning and not a
   failure: it does not make the report failed, does not count as an open warning, cannot be
   accepted, and does not change `bomgen build`'s exit code.
2. **One item per substation for the design basis.** `design_basis_checks` writes it after its
   findings, with item "Design basis" and the field of the first empty field on the Design basis
   screen, so Checks' button leads there ("Go to Design basis"). The engine counts N.
   - No design basis: "Design basis not stated: 4 checks skipped (Purdue scope, time sync, vendor
     list, supply voltage). State the design basis to run them".
   - A design basis with fields left empty names those fields by their labels, in the same
     pattern: "Purdue scope, time synchronisation and vendor list not stated: 3 checks skipped.
     State them under Design basis to run them".
   - Supply voltage is skipped only when neither the DC nor the AC supply voltage is stated; one
     stated voltage runs the check for its parts.
   - The pass item "the parts match the design basis" appears only when at least one of these
     checks ran.
3. **It does not stop an issue** (Q116 (a)): "Build as issued…" refuses on failed checks only.
4. **Counts.** The CLI count line shows "N skipped" between the warnings and the passes, only
   when N is above 0, so a report without a skipped item reads as before. The JSON report carries
   the item with `"status": "skipped"`; `failed` is unchanged. The Device preview does not list a
   skipped item as a layout issue.
5. **Screens** follow `states.md`: Checks draws the Skipped badge and does not fold a skipped
   group under "Pass"; the rail's Checks tail reads "N skipped" and its Build tail "Partly
   checked", never "Clear" or "Ready", while a check is skipped.

## Consequences

**Golden values.** The example project states no design basis, so its check report gains one
item. `tests/golden/test_cli_build.py` moves:

- the CLI count line from `0 failed, 4 warnings, 69 passed` to
  `0 failed, 4 warnings, 1 skipped, 69 passed`;
- the `.checks.json` report from 73 to 74 items.

No BOM, power, heat or airflow value moves, and the workbook does not change: no sheet lists
check items.

Code that treats "not pass" as a warning miscounts a skipped item; the Device preview and Build's
result list were changed for it. A later check that cannot run uses the same status and the same
sentence pattern ("<What is missing> not stated: N checks skipped"). When plan G14 checks the
supply voltage without a design basis, "supply voltage" leaves the no-design-basis list.

Only Ali accepts this decision.
