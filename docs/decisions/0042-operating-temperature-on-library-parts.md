# 0042. Operating temperature on library parts

- Status: Accepted (Ali, 2026-11-21)
- Date: 2026-11-19
- Spec sections: Inputs the tool needs → 1. Device library; Generation steps (step 3, the SFPs a
  switch takes)

## Context

Plan M97 (Q83 (a)) makes a Cisco or Moxa switch with no SFP choice take its own make's
"extended-temperature" SFP. The library had no mark of temperature, so `automatic_sfp`
(`engine/network.py`) reads the mid tier as that mark. Q94 (b) asked for a real field instead,
so that a library whose mid tier is not the extended part cannot change the pick silently.

The device database already records `operating_temp_c: {min, max}` (°C) on the original parts'
datasheets, and the M98 research added a sourced range to every SFP alternative tier. The data
shows the tier is a poor mark: Cisco's 1G SX mid tier, SFP-GE-S, is Cisco's "EXT" range (-5 to
85 °C), while the high tier, GLC-SX-MM-RGD, is "IND" (-40 to 85 °C); Cisco's low tiers are EXT
too, not commercial; every other Cisco and Moxa mid tier is -40 to 85 °C; the Moxa low tiers are
0 to 60 °C. The -40 to 85 °C of the three Siemens (Ruggedcom) SFP originals is assumed from the
family, not read on a Siemens data sheet for those codes.

## Decision

1. **Field.** `DeviceType` gets an optional `operating_temp_c` with `min` and `max` in °C
   (default none). When given, both ends are required and `min` is below `max`. It is not one of
   ADR 0037's sized figures: it needs no `sources` entry; its device-database record is its
   source.
2. **Device database.** An alternative tier may give `operating_temp_c: {min, max}` like the
   datasheet does (`library_store/device_db.py` `Tier`, `data/device-db/README.md`). The M98
   research wrote the SFP ranges under `ratings.operating_temp_c`, the only place the tier model
   then accepted; this change moves them to the tier key.
3. **Shipped library.** `data/library/build.py` gives every part the range its record gives: an
   original the record's `datasheet.operating_temp_c`, an alternative its tier's (a `same_as`
   tier is not a part). As with Q38's inrush and input ranges, `examples/library.yaml` carries
   none, so the golden values cannot move. A source file that writes the key itself is refused
   by the build, so the database stays the one place the figure lives.
4. **Packages.** A `.bomlib` carries the key inside `library.yaml`; the format and
   `LIBRARY_SCHEMA_VERSION` do not change. An app older than this one refuses a library with the
   key (unknown field), which the package's `min_app_version` (the packing app's version) and a
   local save's raised `min_app_version` (ADR 0037 item 8) already express.
5. **CSV (ADR 0018).** `devices.csv` writes the range as two columns in the field's place,
   `operating_temp_c_min` and `operating_temp_c_max`. On import, both blank clear the range, one
   blank or a bad number is a row problem on that column, a lowest end not below the highest is a
   problem on `operating_temp_c_min`, and a file without a column keeps the installed end.
6. **Device editor.** Electrical shows *Lowest operating temperature* and *Highest operating
   temperature* (°C). The two ends are checked and saved as the one field
   (`docs/ui/editing.md`, Device editor).
7. **The SFP pick** (built later, in `parts-network`): among the SFPs of the host switch's make
   that serve the link, the lowest tier (low, mid, high, then a part without a tier) whose range
   is "extended temperature", then library order. What "extended" means and what a part without
   a figure does are the two questions below; until Ali answers them, `automatic_sfp` keeps the
   M97 rule.
   *Answered (Ali, 2026-11-19):* (i) (a), "extended" is `min` ≤ -40 °C, which supersedes Q93;
   (ii) (a), a part with no figure does not count and the pick falls back to the M97 rule.
   Built in `parts-network` as M99.

### Question (i): what "extended temperature" means for the pick

Effect on the shipped library (psa-devices built by this change) against today's M97 pick:

| Link | Make | M97 (mid tier) | (a) min ≤ -40 °C | (b) covers -5 to 85 °C | (c) widest range |
| --- | --- | --- | --- | --- | --- |
| 100M MM | Cisco | GLC-FE-100FX-RGD | same | GLC-FE-100FX (-5 to 85) | same as (a) |
| 1G MM (SX) | Cisco | SFP-GE-S (-5 to 85) | **GLC-SX-MM-RGD** (-40 to 85) | GLC-SX-MMD (-5 to 85) | same as (a) |
| 1G SM (LX) | Cisco | GLC-LX-SM-RGD | same | GLC-LH-SMD (-5 to 85) | same as (a) |
| 100M MM | Moxa | SFP-1FEMLC-T (no mid; first) | same | same | same |
| 1G MM, 1G SM | Moxa | the -T mid tier | same | same | same |

- **(a) Industrial: `min` ≤ -40 °C (recommended; the research's recommendation).** The range
  the substation switches themselves are rated for (RST2228 and SEL-2730M: -40 to 85 °C) and the
  plain meaning of Q83 (a), "a substation cabinet is not an office". On today's data it keeps
  every M97 pick except Cisco 1G SX, which moves from SFP-GE-S to GLC-SX-MM-RGD. That reverses
  the effect of Q93 (a), so Ali confirms Q93 is superseded; the engineer can still choose
  SFP-GE-S on Parts.
- **(b) Cisco's "extended": covers -5 to 85 °C.** Keeps Q93's reasoning (a cabinet stays above
  -5 °C) but moves all three Cisco picks to the low tier, the cheapest -5 °C part, including
  SFP-GE-S's place for SX (GLC-SX-MMD).
- **(c) The widest range of the make, no threshold.** Same picks as (a) today, but a make whose
  best part is 0 to 60 °C would still be called "extended".

### Question (ii): a part with no figure

Every shipped SFP has a figure; this decides a part a user adds without one.

- **(a) It does not count as extended; when no part of the make qualifies, the pick falls back
  to the M97 rule (the make's mid tier, else its first SFP, else library order)
  (recommended).** No pick is worse than today's, and a figure added later takes over.
- **(b) It counts as commercial and the fallback is the make's first SFP** (the pre-M97 rule):
  simpler, but a make without figures goes back to its low tier, which may be a 0 to 60 °C part.
- **(c) The pick leaves the make** for the first qualifying SFP of any make (often the
  Ruggedcom original): a qualified part always, but it overrides Q83 (a)'s "own make first".

## Consequences

- The pick rule, once answered, reads data the engineer can see and edit (device editor, CSV)
  instead of a tier name. `engine/network.py`, the spec's generation step 3 and ADR 0014 item 1
  change in that later step, not here.
- The shipped library's content changes (every SFP and the originals whose record gives a
  range), so the next release ships psa-devices 1.19.0; `examples/project.yaml` `library:` and
  `release.yml`'s pack step change together.
- The example library carries no ranges, so with (ii) (a) the example project's picks stay the
  M97 ones and the golden values cannot move.
- Not done, only if asked: a Check that warns when an automatic SFP is not extended
  temperature; a cabinet-ambient setting in the design basis that the pick compares against;
  ranges on parts other than SFPs beyond what the database already gives.
