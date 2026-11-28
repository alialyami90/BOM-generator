# 0041. An SFP choice on any row with fibre ports

- Status: Accepted (Ali, 2026-11-27)
- Date: 2026-11-21
- Spec sections: Inputs the tool needs (2. Substation and its panels); Data model and generation
  order (steps 0 and 3); Derivation rules (group C, SFPs)

## Context

Ali's point 2 on v0.5.0 (`docs/backlog.md` "v0.6"): "I still cant override or select the SFP
quantity." M85 to M87 answered it for the L1 and L2 switches. The fourth cause is left: ADR 0024
allows `sfp` on L1 and L2 switch entries only (`models/substation.py`, "sfp is for L1 and L2
switches"), so a firewall's, an EXT switch's or any other row's SFP part is always the automatic
one (`engine/network.py` `automatic_sfp`), and its count is edited only on Panels › Ports.

The engine does not need to change for the part: the SFP sizing already reads the choice from any
derived part's `sfp_choice` (ADR 0024). The fibre of such a row comes from two places the
generated port plan merges: the entry's own `port_plan` (Panels › Ports) and, on the first EXT
switch unit of a side, the external links that land on EXT (plan M61, `network.external_links`).

## Decision

1. **Where a choice is allowed.** `sfp` is allowed on any equipment entry that has a `part_id`,
   not only the L1 and L2 switches. The model cannot see the external links, so it does not try
   to decide which rows have fibre.
2. **Where the Parts page offers it.** A row shows SFP rows for each speed and media of fibre its
   generated port plan holds (the same `_sfp_needs` the switch rows use), and none otherwise. A
   monitor or KVM keeps no SFP rows (M89).
3. **A choice nothing uses** (the plan lost that fibre after the choice was made): see question
   (i), answered (a): the choice is kept and Checks warns. The project always still loads.
4. **The quantity on a row that is not a sized switch**: see question (ii), answered (a): as
   on a switch.
5. Derived parts, the library and the golden values are unchanged; the example project sets no
   such choice. ADR 0024's "`sfp` (L1 and L2 switches only)" is amended by this ADR.

### Question (i): a choice that no allocation of the row uses

*Answered (Ali, 2026-11-27): (a).*

- **(a) A Check warning on the row ("SFP choice for 1G SM is not used"), the choice kept
  (recommended).** The engineer sees it and can clear it; changing the port plan back brings it
  into use again.
- **(b) The choice is dropped silently** when the row's plan has no such fibre.
- **(c) Refused at load.** Strict, but a change on Panels › Ports could stop a project loading.

### Question (ii): the SFP quantity on a firewall, EXT switch or other row

*Answered (Ali, 2026-11-27): (a).*

- **(a) As on a switch (M87): the typed total is stored as the spare of that speed and media in
  the row's own `port_plan`; a total below the links is refused, naming them (recommended).**
  For the external links on an EXT switch the links are set on Network › External links and
  only the spare is typed here.
- **(b) Part only.** The quantity stays read-only on Parts and is edited on Panels › Ports, as
  today.

## Consequences

- Point 2 is answered for every row with fibre, in one place (Parts).
- `io/parts_edit.py`, `app/parts.py` and `screens-parts.js` change (`parts-network`, M88);
  `models/substation.py` drops one validator line; `checks.py` gains the warning of (i) (a).
- Spec "Inputs the tool needs" (2.) and ADR 0024 get a dated note when this is accepted.
