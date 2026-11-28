# Library expansion: tasks for the library builder (M101–M105)

Written by the lead on 2026-11-27 from the [repo audit](../specs/2026-11-27-repo-audit.md)
(section 4) and the [workflow review](../specs/2026-11-27-workflow-review-after-v0.6.md)
(findings 13 to 20). Base: `main` at `92a0115`, psa-devices 1.22.0. Amended 2026-11-28 for three
decisions Ali gave on 2026-11-27 ([gap closure](2026-11-28-gap-closure.md), C11 to C13): the make
name, retired duplicates, and where a rack-mount monitor goes.

**Goal.** A SCADA or SAS engineer finds the parts a PSA cabinet needs in the shipped library, and
every feature the app offers has library data behind it.

**Who does what.** The builder is `library-parts`. It does not research: `device-research`
writes the sourced records in `data/device-db/` first, and `library-parts` turns them into parts
(`.claude/agents/library-parts.md`, "Rules of this area"). So each batch is two tasks, one after
the other, never at the same time on the same files.

| Milestone | Agent | What | Starts when |
| --- | --- | --- | --- |
| M101 | `library-parts` | Function tags from what a part already states | now |
| M102 | `device-research` | Records for the parts that complete features | now; Q111 and Q112 on their defaults |
| M103 | `library-parts` | Those records as library parts and catalogue entries | M102 merged |
| M104 | `device-research` | Records for new device classes | Q113 answered, or its default |
| M105 | `library-parts` | Those records as library parts | M104 merged |

M101 and M102 touch different files and can run together, each in its own worktree.

## Rules for every task here

- `CLAUDE.md` "Dispatched agents" and your agent file apply in full. One milestone, one branch,
  test first, the gate green before the commit, no push.
- The golden values do not move. New parts go in `data/library/additions.yaml`, never in
  `examples/library.yaml` (Q38). Never hand-edit `data/library/psa-devices.yaml`: run
  `python data/library/build.py` and commit its output.
- Every sized figure of a new part has its `sources` entry (ADR 0037). A part whose power,
  height or ports could not be sourced is not added: list it in the report.
- A RUGGEDCOM part takes the make `Siemens`, with RUGGEDCOM in the model (Q99 (a), 2026-11-27).
  Where a table below says "Siemens RUGGEDCOM" it names the product line to look at.
- A shipped library is all `released`, or retired with a successor once draft #430 and its
  ADR 0037 amendment merge (ADR 0037 item 1). A part that is not ready stays a
  device-db record.
- Each milestone that changes `psa-devices.yaml` takes the next free psa-devices version when it
  merges. Report it; the lead changes `examples/project.yaml`, `release.yml`, `README.md` and the
  test literal together (draft #430 is waiting for a version too).
- Give the report a table: part id, make and model, what was added, source.

## M101 — Function tags from what a part already states (`library-parts`)

**Why.** `_tags` in `data/library/build.py` writes the category, a switch's level and the size of
its largest port group: 42 distinct tags over 388 parts. The RST2228-L2 has 24 ports and reads
"20-port", and 25 SFPs read "1-port" (audit 4.3 item 3, review finding 14). Library search and the
part picker match on tags, so they cannot find a part by what it does.

**Do.** Change `_tags` so each part also carries, from fields it already has:

1. its ports by speed and medium, one tag per kind: `1G SFP`, `10G SFP`, `100M MM`, `1G RJ45`
   (an SFP module: the port it serves, `1G MM`);
2. the total port count as `N-port`, in place of the largest group; none on an SFP;
3. its supply: `125 V DC`, `230 V AC`, `24 V DC`; and `dual supply` when `power_supplies` is 2;
4. `-40 °C` when `operating_temp_c.min` is at or below -40;
5. `rack` when `height_u` is 1 or more.

Keep the category and level tags as they are. No model change, no new field, no research.

**Done when.**

- `tests/unit/test_shipped_library.py` has a test per rule above, named after it, and one that
  the RST2228-L2 reads `24-port`.
- Searching the tags of the built library for `1G SFP` finds every switch and firewall with 1G
  cages; for `24 V DC`, the nine 24 V parts of audit 2.3.
- `python data/library/build.py` leaves no diff after the commit; the gate is green.
- The report names any UI test that pinned a tag text and what it now pins.

## M102 — Records for the parts that complete features (`device-research`)

Each line closes a gap the audit proved. Research in this order; at about 35 fetches stop and
report what is left, and the lead dispatches the rest as a second run.

| # | Parts | Makes to look at first | Each record needs |
| --- | --- | --- | --- |
| 1 | LC-LC duplex patch cords: multimode (OM3 or OM4) 2 m and 5 m, single-mode (OS2) 2 m and 5 m | Corning, Panduit, Hubbell | ordering code per length, fibre type, connector, length in metres |
| 2 | Enclosure heater (anti-condensation, 230 V AC), hygrostat, smoke detector, door switch | Rittal first (the housekeeping default), then STEGO, Pfannenberg | ordering code, AC watts for the heater, supply voltage, mounting, operating temperature |
| 3 | SFPs for the SEL switches: 1G SX multimode, 1G LX single-mode, 100M FX multimode | SEL | SEL part number, wavelength, reach, operating temperature, the switches it is listed for |
| 4 | 10G SFP+ SR (multimode) and LR (single-mode) | Siemens RUGGEDCOM, Cisco, Fortinet, SEL | as line 3; say which host families accept it |
| 5 | 100M single-mode SFP: settle the Cisco GLC-FE-100LX-RGD and Moxa SFP-1FESLC-T tiers that sit in the 100M multimode record with no port, and find the RUGGEDCOM part | Cisco, Moxa, Siemens RUGGEDCOM | as line 3, as their own record |
| 6 | 1G LX single-mode SFP for the FortiGate Rugged | Fortinet | as line 3 |
| 7 | MCB ratings above 16 A for each of the six shipped sets: 20, 25 and 32 A, and 40 and 63 A where the family has them | Schneider iC60N and C60H-DC, ABB S200M UC, Siemens 5SY5, Hager MCN and NCN | order code per rating, 2-pole, the same curve as the set |
| 8 | Fibre count of the 21 Hubbell FEUR shelves that have no `cores` | Hubbell | cores per shelf from the catalogue page the records already cite |
| 9 | Port groups for the Hirschmann RSPE35 and ComNet RLMC1005M2-HV tiers (RedBox and media converter alternatives with no ports) | Hirschmann, ComNet | `port_groups` as the README defines them |

**Rules for this task.**

- The record format is `data/device-db/README.md`. Q112's default applies: a **new** record may
  have no alternative brand, one or two, and a tier only where a distinct part exists. Change the
  README rule and `test_two_alternative_brands_each_with_low_mid_high_part` to say so (the rule
  stays as it is for the records of the example's parts), and say in the report that this rests
  on Q112.
- Q111's default applies to line 7: ratings above 16 A only.
- Cable lengths are the defaults the suggestions use, 2 m in a cabinet and 5 m between cabinets
  (`design_basis.cables`); a make that sells only other lengths is reported, not rounded.
- For each SFP say which library switches or firewalls take it, by part id, so `library-parts`
  can check the automatic pick.
- A new finding (a figure that disagrees with the library, a part that is discontinued) goes in
  `docs/device-db-findings.md` under the next number.

**Done when.** Every line has its records or a line in the report saying what was not found and
where it was looked for; `tests/unit/test_device_db.py` passes; the gate is green.

## M103 — Those records as library parts (`library-parts`)

**Do**, in `data/library/additions.yaml` and `data/library/build.py`:

1. **Patch cords** as `cable` parts with `media` and `length_m` set.
2. **Heater, hygrostat, smoke detector, door switch** as parts, and the roles
   `catalogues.housekeeping.heater`, `hygrostat`, `smoke_detector` and `door_switch` under
   `overrides.catalogues`. The heater states its AC watts: its branch is sized from them, and it
   counts in the power and heat sheets (ADR 0032). The door switch is a new row on every panel
   BOM built with the shipped library: check the example built with the shipped library, list the
   rows that change in the report, and if that is not wanted leave the role unset and report it.
3. **SFPs** with their `ports` and `operating_temp_c`. The 100M single-mode parts leave the 100M
   multimode alternative group for their own, and `OTHER_MEDIA` in `build.py` goes.
4. **MCB ratings**: the new ratings and codes in each set of `catalogue_brands.mcb` and in the
   default set. The example library's sets do not change.
5. **`cores`** on the Hubbell shelves and **`ports`** on the two alternatives.
6. **Guards** in `tests/unit/test_shipped_library.py`: every SFP, switch, firewall, RedBox and
   media converter part lists its ports; every `cable` part with a `length_m` has a `media`; the
   housekeeping catalogue names a part for every role a panel option can ask for.

**Done when**, on a temp copy of `examples/` with the built library as its `library.yaml`:

- `suggest_cables` for `gis01` returns no "free text" warning for multimode 2 m, multimode 5 m
  or single-mode;
- `psa3` builds with `housekeeping.heater: true`, `housekeeping.hygrostat: true` and
  `smoke_detector: supplied`;
- a substation whose L1 switch is `SEL-2743` gets a SEL SFP on its `SFP (MM)` row;
- a port plan with a 10G single-mode uplink on `RST2228-28SFP-HV` builds with a RUGGEDCOM part;
- `psa1` builds with `aux_socket_a: 13` and one of the 13 A socket alternatives;
- `tests/unit/engine/test_engine_shipped_library.py` passes with its expectations unchanged, or
  the report says which moved and why;
- the CSV round trip test passes; the gate is green.

Each of these is a test, named after what it proves.

## M104 — Records for new device classes (`device-research`)

Parts a PSA or SAS cabinet commonly carries and the library has none of (audit 4.2). One record
per part under Q112's default. The models in brackets are where to start looking, not facts:
confirm each on the manufacturer's page, and prefer the high-voltage DC variant (88 to 300 V DC)
with redundant supplies where one exists.

| # | Class (library category) | Start with |
| --- | --- | --- |
| 1 | KVM switch, 1U rack console drawer and rack-mount monitor (`kvm`, `console`) | makes with a DC or wide-range supply; say the supply plainly |
| 2 | Serial device server or port server (`gateway`) | SEL (SEL-3610), Moxa (NPort, HV models), Siemens RUGGEDCOM (RS416) |
| 3 | Substation gateway or RTU of a second family, as a part of its own (`gateway`, `rtac`) | Hitachi Energy RTU500 series, GE Vernova (G500), Siemens SICAM A8000 |
| 4 | Grandmaster clock with PTP, and IRIG-B or PTP distribution (`gps_clock`, `component`) | Meinberg, GE Vernova (Reason RT430), Tekron, SEL |
| 5 | Rack server and substation-rated computer (`workstation`) | SEL (SEL-3350, SEL-3360), Advantech (ECU-4784), Siemens (IPC847E) |
| 6 | Desk monitor (`monitor`), printer (`peripheral`). M94 keeps both categories out of the generated cabinets, so a rack-mount monitor is in class 1 | makes the library has; a printer states printing and ready watts |
| 7 | Second and third RedBox and media converter (`redbox`, `media_converter`) | Siemens RUGGEDCOM, Hirschmann, Moxa |
| 8 | Copper patch panel, 24 port, 1U (`patch_panel`), and RJ45 patch cords 2 m and 5 m (`cable`) | Panduit, Corning, Hubbell |
| 9 | Station router or layer 3 switch (`network_switch`) | Siemens RUGGEDCOM (RX1500), Cisco (IR8340), Hirschmann, Moxa |
| 10 | DC/DC converter 125 V DC to 24 V DC, and inverter 125 V DC to 230 V AC | record only: the model has no place for them yet (audit 2.3, 4.4) |

**Each record needs:** make, model and the full ordering code of the variant recorded; supply
type, nominal voltage and input range; maximum power with its basis; inrush where the datasheet
gives it; number of supplies; mounting and height in U; operating temperature; port groups by
speed, medium and kind; what it is for in one line (protocols and standards such as IEC 61850-3,
IEEE 1613, PRP, HSR, PTP, IRIG-B), which `library-parts` turns into tags; sources by page.

Two or three makes per class, three records per class at most. The fetch limit makes this three
or four runs: classes 1 to 3, then 4 to 6, then 7 to 10; report after each.

## M105 — Those records as library parts (`library-parts`)

As M103, for the records of M104, classes 1 to 9. In addition:

- a tag per protocol or standard the record names;
- a `kvm` or `console` part proves the layout rule: a test places one at waist height in a
  generated panel built with the shipped library;
- every new network part has `ports` that the sizing can read; a part whose record gives no port
  groups is not added;
- class 10 stays in the device database. Report what a converter part would need from the model
  (what it feeds, how its load is counted), so the lead can put it to Ali as an ADR.

## Questions these tasks rest on

Asked in the audit, section 6; the first option is the default until Ali answers.

- **Q111** MCB ratings to add: only above 16 A.
- **Q112** Alternatives for a new device-db record: none, one or two brands; tiers only where a
  distinct part exists.
- **Q113** Makes for the new classes: the makes the library already has, another only where none
  of them builds the device. Ali can strike or add makes in the M104 table before it starts.

## Dispatch

The lead dispatches each task with the Agent tool, one agent per milestone, in a worktree:

> Do **M10x** of `docs/superpowers/plans/2026-11-27-library-expansion.md` on branch
> `<type>/m10x-<slug>` from `main`. Read that section, "Rules for every task here" and the audit
> sections it cites. The questions it rests on are on their defaults. Report as `CLAUDE.md`
> "Dispatched agents" says, with the table the plan asks for.

Branches: `feat/m101-function-tags`, `data/m102-feature-parts`, `feat/m103-feature-parts`,
`data/m104-new-classes`, `feat/m105-new-classes`.
