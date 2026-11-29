# 0047. A spares rule per catalogue family

- Status: Accepted (Ali, 2026-11-29)
- Date: 2026-11-29
- Spec sections: Inputs, commodity catalogues; Output requirements (OUT-5)

## Context

The spares list (ADR 0035, plan M64) gives a policy line only to a Summary BOM line whose library
part has a category the design basis `spares_policy` names. MCBs, auxiliary contacts and terminal
blocks come from the library's commodity catalogues, not from library parts, so they have no
category and get a spare only when the engineer types one on the Spares page. The breakers are
the largest spares list a client asks for (workflow review of 2026-11-27, finding 7, question 6).
Ali chose "a rule per family" (decision D12 (a), 2026-11-29). Spare Parts values change wherever a
project uses it, so the rule needs his acceptance of this record.

## Decision

1. **Two new fields on `design_basis.spares_policy`**, beside `categories` and `percent` and
   shaped like them: `families` (the families that get spares) and `family_percent` (a percentage
   per family). Both default to empty, so a policy that names no family gives the Spare Parts sheet
   it gives today, byte for byte.

   ```yaml
   design_basis:
     spares_policy:
       minimum_per_part: 1
       categories: [sfp]
       percent: { sfp: 10 }
       families: [mcb, terminal_blocks]
       family_percent: { mcb: 10, terminal_blocks: 5 }
   ```

2. **The families are the catalogue lines the Summary BOM lists by an ordering code:**
   `mcb` (every rating of the AC set `catalogues.mcb` and of the DC set `catalogues.mcb_dc`),
   `aux_contact` (`catalogues.aux_contact`) and `terminal_blocks` (each type in
   `catalogues.terminal_blocks`). Grounding busbars are not a family: their rows carry a
   description only, so the spares list has no key to give, override or leave out a busbar line by.

3. **A line's family is known from the catalogue.** A Summary BOM line with a library part follows
   its part's category, as today. A line without one is in a family when its make, model and
   ordering code are one of that catalogue's entries as the substation's chosen brand sets give
   them (ADR 0017): an MCB set's code for one of its ratings, the auxiliary contact, or a terminal
   block type. A line that matches none, a cabinet for instance, gets no policy line.

4. **The rule is a category's rule, per line.** Each MCB code, the auxiliary contact and each
   terminal block type is its own Summary BOM line, so each gets
   `max(minimum_per_part, ceil(percent × installed))`, rounded up, with the policy's one minimum. A
   named family without a percentage gets the minimum; a family not named gets no line; a zero is
   left out.

5. **Everything after the rule is unchanged.** The line is keyed by its ordering code, so the
   Spares page's override (`spares_list.items`), Leave out (`spares_list.excluded`) and an override
   below the rule (a risky override needing a reason, ADR 0040) work on it as on a library part's
   line. The basis text is the same words: `10% of 77, min 1 = 8`, or `set to 12 (rule gives 8)`.

6. **What shows.** The Spare Parts sheet writes a family line as a category line: INSTALLED QTY a
   formula on the Summary BOM when that sheet is written, SPARE QTY
   `=MAX(min,ROUNDUP(C×pct/100,0))` (OUT-5). The Spares page lists the lines and its policy
   sentence names each family after the kinds of library part ("MCBs 10%, terminal blocks 5%").
   Settings › Design basis gets one tick and one percentage per family under Spare parts, as the
   kinds of library part have (built separately, by `setup-design-basis`).

## Options considered

- **One minimum for the whole policy (chosen) or a minimum per family.** The review's question 6
  says "a percent and a minimum per MCB rating and terminal type". One minimum keeps the policy one
  number the engineer already sets; a family that needs more takes a higher percentage or an
  override. A minimum per family would add three fields and a second rule beside the categories'.
- **A rule per family (chosen), per brand set, or per MCB rating.** Per brand set would let two
  MCB makes differ, but a substation uses one AC and one DC set at a time, so the family is the
  set. Per rating (a spare count for 2 A, another for 16 A) is what an override already does for
  one line.
- **AC and DC MCBs as one family (chosen) or two.** One `mcb` family covers both sets; two would
  let the DC breakers take a different percentage. When the sets share codes (the example's do),
  an AC and a DC breaker of the same code are one Summary BOM line, so two families could not both
  apply to it.
- **The family from the catalogue (chosen) or from the BOM group.** Groups E and F hold the MCBs,
  the auxiliary contacts and library parts such as change-over diodes, and the Summary BOM line
  carries no group, so the group alone cannot tell an MCB from an auxiliary contact.
- **Rounding up (chosen), as the categories do (Q65).** No rounding field.
- **Fields beside the categories (chosen) or families inside `categories` and `percent`.** One
  list with library categories and catalogue families mixed would make one key type hold two
  enumerations; separate fields keep each validated by its own list.

## Consequences

- A project whose policy names a family gets more Spare Parts lines on its next build; its earlier
  issues keep theirs. The example names no design basis, so no golden value moves.
- The Settings field must come before an engineer can set a family without editing the YAML.
- Busbars still take a spare only as an extra on the Spares page.
