# 0045. A check names things as the screens do

- Status: Proposed
- Date: 2026-11-29
- Spec sections: Data model and generation order (step 15)

## Context

Milestone M162 of `docs/plan.md`; rows N11.1 and N11.3 to N11.8 of `docs/ui/polish-v07.md` and
plan Q158 (2). Checks, Build and Panel layout show a check's message as the engine wrote it.
Several messages still carried an input key (`main_mcb_override_a`, `l2_ports`, `dc_rating_v`,
`tag_type`, `unit_power_w`), a plan number ("plan Q3", "plan Q35"), a part id where the part has
a make and a model, or a panel id ("psa1").

The Item cell prints a check's `subject`. For six checks the subject is a key: the id of a Parts
row ("hwio"), a part id ("SEL-2488") or a document key ("gis01-bom"). It cannot simply become a
name: `check`, `panel_id` and `subject` together are what an acceptance (ADR 0036) and an
override's reason (ADR 0040) are stored under, and the golden check report pins the subjects.

## Decision

1. **The rule for a check's message.** It names a part by its make and model, a cabinet by its
   name, a field by its label on the screen where it is set, and the place to fix it as a path of
   screens ("Project › Documents"). It has no input key, no file name, no id, and no plan,
   question or ADR number.
2. **`CheckItem.subject_name`** is what the screens print for a subject that is a key. `subject`
   does not change, so every stored acceptance and reason still matches.
   - A Parts row (`part_number`, `part_source`, `l2_link`, `sfp_choice`): the row's name on Parts,
     then its part: "I/O rack, SEL SEL-2240".
   - A part (`untagged_device`, `dc_float`, `external_ac`, `part_state`, `design_basis`,
     `vendor_list`, and an `sfp_slots` row with no tag): its make and model.
   - The DC MCB set (`dc_float`): its make and family, "Schneider Acti9 2P".
   - A document (`document_number_placeholder`): its title, when it has one.
   - A subject that is already a name (a device tag, a breaker tag, a link's name) has none, and
     the screens print the subject.
   The JSON report carries `subject_name` only where there is one, as it does `label` and
   `panel_name`. The command line's lines print `panel_id` and `subject` as before.
3. **The messages that change** are in the table below.
4. **A branch MCB's message leaves the load to its label** (M142: "Branch MCB PSA1-Q1.1 for
   power supply 1 of Siemens RST-2228 (PSA1-L2-ESW-A01)"). Where the engine has no make and model
   for the load, there is no label and the message keeps "for <load>".

| Check | Before | After |
| --- | --- | --- |
| Main MCB, set by hand | Q1/Q2 16 A for ΣQ 7.05 A; main_mcb_override_a, the rule gives 10 A (plan Q3) | The main MCB is set to 16 A, but the rule gives 10 A for ΣQ 7.05 A. Remove the override, or accept it with a reason. |
| Branch MCB | 2 A for L2_ESW_A01 PS1: running 0.80 A, floor 2 A; set by floor | 2 A: it runs at 0.80 A and the smallest branch MCB is 2 A. Set by the smallest branch MCB. |
| Branch MCB, with an inrush | 6 A for L2_ESW_A01 PS1: running 0.80 A, inrush 12 A / 5 = 2.40 A, floor 2 A; set by inrush | 6 A: it runs at 0.80 A, its inrush of 12 A needs 2.40 A (12 A / 5) and the smallest branch MCB is 2 A. Set by the inrush. |
| Branch MCB, an older library | …; the library's min_branch_mcb_a 4 A is no longer used (plan Q35) | … The library's minimum branch MCB (4 A) is no longer used. |
| A tag used twice | 2 device units share this tag (psa1, psa2): each needs its own | 2 device units share this tag (PSA Cabinet - 001, PSA Cabinet - 002): give each its own. |
| A device with no tag | SEL-2488 prints with no device tag, so it gets no nameplate and its MCB is named by its model: give the library part a tag_type and purdue_level | SEL SEL-2488 prints with no device tag, so it gets no nameplate and its MCB is named by its model. Set its Tag type and Purdue level in the Library. |
| DC MCBs with no DC rating | Schneider Acti9 2P: the catalogue gives no dc_rating_v, so the DC MCBs cannot be checked against the 140 V float | Schneider Acti9 2P: the catalogue gives no DC voltage rating, so the DC MCBs cannot be checked against the 140 V float |
| Assumed power or inrush | FGR-60F.MOXA-LOW: unit_power_w and inrush_a are assumed (…); confirm them against a datasheet or a measurement | Moxa EDR-G9010 series: its rated power and inrush current are assumed (…). Confirm them against a datasheet or a measurement. |
| No link to the L2 switch | no L2 link (l2_ports is 0), so the L2 switch gets no SFP for it | The link to the L2 switch has no ports, so the L2 switch gets no SFP for it. Set the ports on Parts. |
| Design basis: DC voltage | FGR-60F.MOXA-LOW is rated 9.6-60 V DC, outside the 125 V design basis | Moxa EDR-G9010 series is rated 9.6-60 V DC, outside the 125 V design basis |
| Design basis: AC voltage, Purdue scope, firewall, time sync | the part by its id | the part by its make and model |
| Document number | document number is still TBD; type it in the register before issuing | The document number is still TBD. Type it on Project › Documents before issuing. |
| Line-up airflow | psa1, psa2, psa3: fans 2148 m³/h for 954.8 m³/h required | PSA Cabinet - 001, PSA Cabinet - 002, PSA Cabinet - 003: fans 2148 m³/h for 954.8 m³/h required |
| SFP slots, a host with no ports listed | … the library lists no ports for FGR-60F, … | … the library lists no ports for Fortinet FGR-60F, … |

What the Item cell prints, on the example: "Part number on the BOM · I/O rack, SEL SEL-2240"
where it printed "… · hwio"; "Rated for the battery float voltage · Schneider Acti9 2P" where it
printed "… · Acti9 2P".

## Consequences

**No golden value moves.** The golden check report pins each item's status, subject and values
and the report's counts, and `bomgen build`'s golden output pins one line of a passed check and
the count line; none of these changes. The record expected golden lines to move and found none,
because the keys stay and the names are added beside them.

A message is still one string. Tests that pinned the old words were updated with this change;
the Device preview and Panel layout, which list the same items, show the new words.

One sentence departs from the polish list's: "Remove the override, or accept it with a reason"
where the list had "or give a reason", because the action on that row is *Accept…*.

Left as they are: the messages of a passed check ("Q1/Q2 6 A for ΣQ 1.49 A"), "no part number;
the BOM prints the library model", and the sentences that already follow the rule. Not part of
this decision: the engine's stops (plan Q161 (3)), about twenty sentences in the engine's
modules, which follow under rule 1 in a milestone of their own.

Only Ali accepts this decision.
