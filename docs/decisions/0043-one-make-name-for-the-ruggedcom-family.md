# 0043. One make name for the RUGGEDCOM family

- Status: Accepted (Ali, 2026-11-27, Q99 (a))
- Date: 2026-11-28
- Spec sections: Inputs the tool needs (1. Device library, the `make` example); the BOM sheet's
  column table (E, MAKE)

## Context

Five parts of the example library carry the make `Ruggedcom`: the switches `RST2228-L2` and
`RST2228-L1-24MM` and the SFPs `SFP-1G-LX-SM`, `SFP-1G-SX-MM` and `SFP-100M-FX-MM`. Every other
part of the same maker in the shipped library carries `Siemens`, with the product line in the
model where it has one ("RUGGEDCOM RSG2300", "RUGGEDCOM RMC41"). The research of M93 (finding 33
(d) in `docs/device-db-findings.md`) found that the data sheets name Siemens as the maker and
RUGGEDCOM as its product line.

The make is compared as text in four places, so two names for one maker split them:

- the automatic SFP of a switch prefers an SFP of the switch's make (`engine/network.py`
  `automatic_sfp`);
- a vendor list allows a part by its make (ADR 0031);
- the part picker and the Library list name a part by make and model (M83, M84);
- the workbook prints it in BOM column E.

Q99 asked which name the family takes. The example library, the golden values and several tests
read "Ruggedcom", so the answer needs this ADR.

## Decision

1. The five parts take the make `Siemens`. Their `model` and `ordering_code` do not change
   ("RST-2228" and the three 6GK6000 codes). A model that already names RUGGEDCOM keeps it.
2. The records in `data/device-db/network.yaml`, `examples/library.yaml` and the built
   `data/library/psa-devices.yaml` change together, with a psa-devices minor version.
3. **Golden values.** The MAKE cell of the switch and SFP rows in
   `tests/golden/expected_groups_a_d.py`, and the make read in
   `tests/golden/test_example_inputs.py`, change from "Ruggedcom" to "Siemens". No tag, quantity,
   rating, power, heat or airflow value moves.
4. **Spec.** The example cell "Ruggedcom" in "Inputs the tool needs", 1. Device library (`make`)
   and in the BOM column table (E, MAKE) becomes "Siemens", in the PR that changes the data.
5. A new device record of the family uses `Siemens`, with RUGGEDCOM in the model (the library
   expansion plan, M102 and M104).

## Consequences

- The example BOM prints "Siemens" where the workbook it was taken from printed "Ruggedcom".
  It is the one place the golden values leave that workbook's text on purpose.
- A Siemens-made host (a RUGGEDCOM or SCALANCE alternative, `RST2228-28SFP-HV`) now finds the
  RUGGEDCOM SFPs as its own make. The check for an automatic SFP of another make (gap closure
  G16) is built after this, so it compares one name.
- A vendor list that names `Ruggedcom` no longer allows these five parts once the new library
  is imported: the vendor-list check flags them until the list says `Siemens`. Nothing is
  migrated; an installed library and its projects keep the old name until the engineer imports
  the new package.
- Tests that build their own parts with the make "Ruggedcom" stay as they are; only tests that
  read the example or the shipped library change.
