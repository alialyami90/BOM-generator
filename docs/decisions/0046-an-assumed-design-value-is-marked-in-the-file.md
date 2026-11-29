# 0046. An assumed design value is marked in the substation file

- Status: Accepted (Ali, 2026-11-29)
- Date: 2026-11-29
- Spec sections: Inputs the tool needs (3. Project settings); Data model and generation order (step 15)

## Context

Plan item N8 (milestone M163, design M126, decision D8 (a); plan Q135 (1) (a) and (2) (a)). The
New substation dialog asks for the design basis in a second step: DC and AC supply voltage, time
synchronisation, Purdue scope and vendor list, each filled in from the substation made last in
the project, else from the engine's standard. A value nobody changed or confirmed is **Assumed**
(`docs/ui/states.md` 6.5): the dialog and Settings › Design basis mark it, and Checks reports the
assumed values as one Warning until the last is confirmed. `docs/ui/editing.md` leaves how the
mark is stored to the engine owner, with the existing `# ASSUMED` comment as the model.

The mark has to outlive the dialog, travel with the file, be read by the engine's checks (the app
and `bomgen build`), and go when the engineer confirms or changes the value, in the app or by
hand. The checks also say where the values came from ("filled in from GIS Substation 01").

## Decision

1. **The mark is the `# ASSUMED` comment on the value's line** in `substation.yaml`, as for the
   register's document numbers and dates, the cabinet number and the enclosure:
   `dc_voltage_v: 125  # ASSUMED`. No model field is added, so `schemas/` and every existing file
   are unchanged.
2. **Where the values came from is the comment on the `design_basis:` line**:
   `# filled in from GIS Substation 01`, `# filled in with the standard values`, or
   `# filled in from GIS Substation 01 and the standard values`. It is written only when a value
   is assumed at creation, and it stays when the last is confirmed: it records how the
   substation began, so Checks can say "Design basis confirmed". The name is the source's name
   when the substation was created.
3. **The standard values** are the project's supply voltages (`defaults.constants`, else the
   spec's 125 V DC and 230 V AC). The engine has no standard for time synchronisation, Purdue
   scope or the vendor list: without a previous substation stating them they stay not stated,
   carry no mark, and their checks are Skipped (ADR 0044).
4. **Confirming drops the mark**: the dialog writes no mark on a value the engineer changed or
   confirmed; Settings' Confirm and a changed assumed value go through
   `lifecycle.confirm_design_basis`, which drops the word and keeps the rest of the comment. A
   value removed from the file takes its mark with it. Editing the file by hand works the same
   way: delete the comment.
5. **Checks reads the marks from the file** (`lifecycle.assumed_design_basis`) when the
   substation states a design basis, and writes one item, check `design_basis`, no subject:
   - assumed values: a Warning, "Design basis not confirmed: N values are assumed. <names> were
     filled in from <source>. Confirm them or change them", whose field is the first assumed
     value, so the screen's button lands on it;
   - none left, the `filled in` comment present: a Pass, "Design basis confirmed: no value is
     assumed";
   - otherwise nothing. The individual checks keep their words and run on the assumed values.
   The Warning never changes readiness (Q135 (2) (a)) and does not change `bomgen build`'s exit
   code.
6. **Copies and templates.** A copy keeps the source's comments, so its assumed values stay
   assumed. A template is read without comments, so a substation started from one has no
   assumed design value (the template is the engineer's statement).
7. **The enclosure** of a blank substation is the previous substation's generated panels'
   enclosure, still marked `ASSUMED`; the three documents keep today's seeds (TBD, 00, today),
   marked as before.

## Consequences

The marks are visible and editable in the YAML, and every writer that round-trips the file keeps
them; a tool that rewrites `substation.yaml` without its comments (none today: `bomgen layout`
writes panel files only) would silently confirm every value. The check run reads the substation
file a second time, with comments, for a substation that states a design basis; the example
states none, so no golden value moves.

A substation is only checked by the engine once it has parts and panels, so a brand-new
substation shows the marks on Settings and in the dialog, and the Checks Warning only once its
checks can run (as for G13's Skipped item).

The source's name is not updated when that substation is renamed or deleted.
