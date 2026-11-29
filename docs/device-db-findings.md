# Research findings to review

The datasheet research turned up places where the example workbook (and so the spec's
example values) disagrees with the manufacturer's data, or where a part could not be
found. None of these is changed anywhere: the library and golden values still follow
the workbook. Each item is a question for Ali unless marked resolved. Details and source links are in the
matching record in `data/device-db/`.

## Could change the power, heat or airflow results

1. **Thermostat SK 3110.000 "30 W" is a switching rating, not a load.** Rittal gives
   30 W as the maximum DC switching capacity of the bimetal contact. The thermostat
   draws nothing itself. The workbook counts 3 × 30 W per PSA cabinet and 30 W in the
   console as AC load and heat. (`SK3110-TH`)
   *Resolved 2026-10-28:* Ali: the example keeps the workbook's 30 W so the golden test
   still reproduces the issued document; library defaults for new projects use 0 W
   (future plan fix).
2. **Fan SK 3243.100 airflow depends on frequency and filters.** Free-blowing it moves
   625 m³/h at 50 Hz and 716 m³/h at 60 Hz, drawing 70 W and 87 W. With one outlet filter
   (SK 3243.200) it moves 405 m³/h at 50 Hz and 460 m³/h at 60 Hz. The heat check compares
   against 716 m³/h, which is the free-blowing 60 Hz figure. (`SK3243-FAN`)
   *Resolved 2026-10-28:* Ali: the example keeps 716 m³/h; library defaults for new
   projects use the with-filter 60 Hz figure, 460 m³/h per fan-and-filter unit, and do not
   add an inlet/exhaust pair together (future plan fix).
   *Pfannenberg alternative, 2026-11-28:* the low tier's 65 W is the 50 Hz figure of an older PF 65.000
   catalogue sheet (Farnell copy 1443624, articles 11665102055/103055). Pfannenberg's page for 11665104055
   gives 80 W at 50 Hz and 100 W at 60 Hz, so the tier now carries 100 W (60 Hz, as the mid tier) with that
   page as `power_source`; the shipped library still has 65 W until `library-parts` rebuilds it. The same
   page gives 380 m³/h with the PFA 60.000 outlet filter and 480 / 505 m³/h unimpeded (50 / 60 Hz); the
   tier's `airflow_m3h: 505` is the unimpeded figure, left unchanged. The two distributor pages refuse download.
   *Resolved 2026-11-28 (psa-devices 1.27.0):* the shipped tier now carries 100 W and `airflow_m3h: 380`
   (with the outlet filter, the README's definition). The record's `airflow_free_m3h` is now 505 (60 Hz,
   the maker's page; it was 831 from an RS listing title, which the maker's page does not contain).
3. **Several device wattages are not published.** SEL gives no typical power for the
   SEL-3555 (62 W and 73 W in the workbook) or the Axion system (31 W). For the SEL-2488
   it gives under 45 W per power supply, not 50 W total. For the SEL-3355 it gives only the
   supply rating (189 W continuous). The NAP-K55 lists 100 W typical but its 125 V DC module
   is rated 150 W. The workbook values are kept. (`SEL-3555-*`, `SEL-2240`, `SEL-2488`,
   `SEL-3355`, `NAP-K55`)

## Ordering codes and quantities

4. **RST2228 L1 option `A05` is not valid.** Option A only sets the service panel position
   (A00 front, A01 rear). The L2 switch uses A00. Verify on the cited Siemens page before
   acting. (`RST2228-L1-24MM`)
5. **FPLCS3SM pigtails come as 6-fibre bundles.** Hubbell lists FPLCS3SM as a 3 m bundle of
   6 OS2 LC pigtails, so a 96-fibre panel needs 16, not 96. (`FOPP-PIGTAIL-LC-SM`)
6. **Phoenix 3064086 does not exist.** PSA2-XPS uses it. It is almost certainly a typo for
   3064085 (UT 2,5-MTD). Already decided in `examples/README.md` (plan Q22).
   (`TB-UT-2.5-MTD`)
7. **UT 2,5-MTD is a feed-through block, not a knife-disconnect.** Phoenix lists 3064085 as a
   feed-through terminal block (24 A, 800 V). Only UT 2,5-MT (3046362) is a knife-disconnect
   block. The BOM uses each in the right place, but the wording in descriptions should match.
   This reading may be the wrong way round; verify on the cited Phoenix pages before acting.
   (`TB-UT-2.5-MTD`, `TB-UT-2.5-MT`)
8. **Vent filter SK 3238.200 fits the small 148.5 mm fan range.** It is right only if the
   console has an SK 3238.100 fan. As the outlet for an SK 3243.100 fan the part is
   SK 3243.200. (`SK3238-FILTER`)
9. **SEL-2488 ports are fixed fibre, not SFP.** SEL describes fixed 100BASE-FX/LX10 LC ports
   ordered in pairs. The BOM description says "100mbps SFP ports". (`SEL-2488`)
10. **SEL-2730M redundant supply is an option.** Check that `2730M#2CF9` includes the second
    power supply, since the cabinet feeds it from Q1 and Q2. (`SEL-2730M-EXT`)

## Ratings to check

11. **Legrand 730076 is a wall socket, not a DIN-rail socket.** It is a Synergy 2-gang
    13 A switched BS 1363 socket outlet. It needs a 2-gang back box or mounting plate in
    the cabinet, and its rating is 13 A where the BOM sizes a 10 A circuit. (`SOCKET-730076`)

12. **Acti9 iC60N on 125 V DC.** Schneider rates the 2P iC60N at 10 kA up to 125 V DC
    (IEC 60947-2). A 125 V station battery's float and boost voltage is typically above
    125 V (check the project's battery data; no source was found for a figure).
    The high tier of each MCB alternative is a DC-rated (UC) range for this reason.
    (`MCB-*`)
13. **Interposing relay 2903685 is a 230 V AC relay with gold contacts.** It is
    REL-IR4/L-230AC/4X21AU: four changeover contacts, 1.5 W coil. Gold contacts are rated
    50 mA / 30 V while the gold is intact. That suits a DI input, but not switching
    125 V DC loads. (`IPR-2903685`)
14. **Annunciator wall mount LPA37-696 is rated for 60–100 inch screens.** The annunciator
    is 55 inch. Load (80 kg) and VESA 600 × 400 fit. Peerless-AV SA771PU (50–90 inch,
    90.7 kg, up to VESA 800 × 400) is a closer fit. (`LPA37-696`)
15. **NAP-F23 has HDMI and VGA as standard; DVI-D is an option.** The loose material lists
    a DVI cable. An HDMI-to-DVI-D cable (StarTech HDDVIMM3M, Lindy 36273) or an HDMI cable
    avoids ordering the option. (`NAP-F23`, `MON-DVI-CABLE-3M`)
16. **No alternative display takes 125 V DC.** The Advantech and Siemens monitors run on
    12/24 V DC and the 55 inch alternatives on 100–240 V AC, so each needs a DC-DC converter
    or inverter. (`NAP-F23`, `NAP-K55`)
17. **Neither display is IEC 61850-3 or IEEE 1613 rated**, and both run 0 to 55 °C.
    The SEL-3555 literature lists no IEC 61850-3 / IEEE 1613 type tests either, unlike the
    SEL-3355 and SEL-2488. (`NAP-F23`, `NAP-K55`, `SEL-3555-*`)
18. **SZ 2500.210 lamp has a Schuko socket outlet.** Saudi sites use BS 1363. (`SZ2500-LAMP`)

19. **Some alternatives are discontinued.** Meinberg LANTIME M300, Arbiter 1088B and the
    Arbiter AS0087800 antenna are discontinued, so their successors are listed instead.

## Software

20. **Office 2021 support ended on 13 Oct 2026.** Office LTSC 2024 is the current
    perpetual release. (`MS-OFFICE-2021`)
21. **zenon 12 is from 2023; zenon 15 is current.** Check whether V12 is a project
    requirement. (`ZENON-V12`)

## Parts that could not be found online

- **Rawabi "Fixed Frame" cabinet**: no product data online, so only alternatives are given.
- **Hubbell FEUR96LCSM**: the FEUR enclosure family exists, but not this exact code.
- **Marshcom PL1U12NEBK**: neither the brand nor the part number was found.
- **Ruttonsha IRND150F12 / IRMD150F12**: no datasheet online (Ruttonsha is now RIR Power
  Electronics). Ratings are inferred from the matching Semikron SKND/SKMD 150F12 parts.
- **SEL configured codes** (`#xxxx`, e.g. 3555#0KVC) are configuration hashes; SEL does not
  publish how to decode them. The options need the SEL quote or configurator.

## M14: library data for the alternatives and MCB sizing

From the 2026-10-28 research of the alternatives' electrical data (power, supply, inrush,
height, ports) and the MCB brand sets. Ali chose to keep the iC60N as the default MCB.

22. **The 125 V DC rating of the default MCB is at its limit.** Acti9 iC60N 2P (A9F742xx)
    is rated up to 125 V DC; a 125 V battery floats at about 135–140 V. ABB S200/S200M and
    Siemens 5SY4/5SY6 are 60 V DC per pole (125 V DC multi-pole for ABB; Siemens states no
    2-pole series rating). The DC-rated ranges are Schneider C60H-DC (500 V DC 2P, DC only,
    no 8 A), ABB S200M UC (440 V DC 2P) and Siemens 5SY5 (440 V DC 2P); all three are
    polarity-sensitive. Decided: iC60N stays the default, the three DC ranges become brand
    sets, and the check report warns against the float voltage (`MCB-*`).
23. **On DC the magnetic trip is higher than on AC.** C curve: iC60N 9.05–13.6 In (Schneider's
    √2 factor), ABB S200M 7.5–15 In (×1.5), Siemens 5SY 7–14 In (×1.4), C60H-DC 6.8–10.2 In.
    The S200M UC DC band (7–15 In) is the IEC 60898-2 band ABB's curve cites; ABB prints no
    number. (`MCB-*`)
24. **The FGR-60F takes 12–125 V DC.** 125 V is the top of its range, so a floating battery
    exceeds it. Fortinet should confirm before it is fed from station DC. (`FGR-60F`)
25. **Few datasheets give inrush.** Found: SEL-3555 20 A per SEL-9331 supply, SEL-3355 20 A,
    SEL-2240 17 A per power coupler, SEL-2488 8 A per supply, and Cisco's PWR-RGD-AC-DC(-H)
    under 30 A at 125 V DC (the IE9320 and IR8340 alternatives). Nothing for the Ruggedcom,
    SEL-2730M, Moxa, Fortinet, monitors, fans or lamps. The sizing rule skips the inrush
    check when the figure is unknown (plan Q35).
26. **Many alternatives take no 125 V DC.** All monitor and annunciator alternatives (12/24 V
    DC or 100–240 V AC), Cisco ISA3000, Moxa EDR-G9010 LV, Meinberg microSyncHR and LANTIME
    M600, and the Siemens SIMATIC IPCs. They carry `supply_ok: false` and need a 125/24 V DC
    converter or an AC feed.
27. **Alternatives found wrong or discontinued.** The SCALANCE code 6GK5324-4QG10-3HR2 is the
    230 V AC PoE model; the 125 V DC EEC model is 6GK5324-4GG10-4JR2 (notes only, code kept).
    Meinberg LANTIME M600 is replaced by the M1000. Hitachi RTU540 is discontinued and
    560CMG10 was not found. The RSG2300 code was changed to its 125 V DC version. IR8340
    and IPC647E are 2U, not 1U.
28. **Phoenix UT 2,5-MTD alternatives.** As item 7, the alternatives are feed-through blocks.
    WAGO 2002-1671 carries 16 A against the UT 2,5-MT's 20 A. WAGO has no screw-clamp blocks.
29. **The C60H-DC needs its own auxiliary contact**, A9N26924, not the iOF A9A26924. The ABB
    S2C-H6R's rating at 110–125 V DC was not found.
30. **Eleven alternatives are not library parts yet** because no power figure was found:
    Siemens SCALANCE XR324-4M EEC (`SEL-2730M-EXT` low); Hitachi RTU540 and 560CMG10
    (`SEL-3555-GW` and `SEL-3555-RTAC`, low and high); Arbiter 1202B/C (`SEL-2488` mid);
    Hitachi low and high for `SEL-2240`; Siemens SIMATIC IPC427E, IPC647E and IPC847E
    (`SEL-3355`). They stay in `data/device-db` and join psa-devices once a figure is found.
    *Researched again 2026-11-01 (M41b):* the SCALANCE tier now has the 125 V DC EEC code
    6GK5324-4GG10-4JR2 with its data sheet's 42 W and 60-250 V DC range, and the Arbiter
    1202B/C has its catalogue page's 30 W maximum. The other nine publish no figure (the RTU540
    is discontinued, the 560CMG10 does not exist, and the IPC pages give only supply ratings);
    they say `power_basis: not_given` with what was searched.
    *Researched again 2026-11-21 (first PR of two):* the three Siemens IPCs now have figures from
    their operating instructions: IPC427E 64.8 W maximum at 24 V (A5E37454814-AB p. 105), IPC647E
    103 W typical for the Core i7 base device with an 80 A, 3.6 ms inrush (A5E45589180-AA pp. 144-145)
    and IPC847E 120 W typical for the Xeon base device (A5E43920357-AA p. 153). Six stay
    `not_given`: the RTU540 (discontinued; a 5.4 W figure seen in a search summary of the Scribd copy
    could not be read, so it is not recorded) and the 560CMG10 (no data sheet; it appears in an ABB
    module overview next to the 560CIG10, so it may not be a CMU) in `SEL-3555-GW`, `SEL-3555-RTAC`
    and `SEL-2240`. Their notes propose replacements: the RTU530 line (530CID01 or 530CID02), which
    Hitachi names as the RTU540's successor, and the 560CMR02 on two 560PSU01. No figure was found for
    either: Hitachi gives the 560CMR02 about 2.5 W alone (CMU only, release 12 page) and the
    560PSU01 only a 44 W output. The second PR adds the tiers with a figure to the library.
    *Sources re-read 2026-11-28:* (a) `SEL-3355.SIEMENS-LOW`: the standardelectricsupply
    `...BB020DA0_Manual.pdf` is the SIMATIC IPC427E Operating Instructions 09/2017, A5E37454814-AB; p. 105
    gives "Max. power consumption 64.8 W (at 24 V)"; confirmed, no change. (b) `SEL-2730M-EXT.SIEMENS-LOW`:
    both mouser copies refuse download (bot block). The 42 W and 0.7 A of 6GK5324-4GG10-4JR2 are confirmed
    in its 12/01/2020 data sheet (mercateo copy, now the `power_source`), which lists supply 1 only
    (230 V AC, 80-276 V); the 60-250 V DC supply 2 appears in the sibling 4ER2 sheet (11/15/2023), not in
    the 2020 sheet, and the 5/29/2025 sheet could not be read, so the DC range of the 4JR2 itself is
    unconfirmed. (c) `SEL-2730M-EXT.SIEMENS-HIGH`: manualslib refuses; the figure is in Siemens' own
    installation manual C79000-G8976-1359-16 (01/2022), section 5.2 (not 5.1), p. 35: HI AC/DC 77 W / 76 W
    at 60 W output load; key and note corrected to that PDF.
31. **DI-module alternatives carry no `di_inputs`.** Their input counts differ from the
    original's and were not researched per module, so the library leaves the field out.
    A project that swaps in one of them needs the count added first. (`SEL-2244-2`)
    *Researched 2026-11-01 (M41b):* the Siemens tiers give 16, 32 and 32 inputs (one or two
    SICAM A8000 DI-8112 or DI-8113 modules of 16 inputs each, RS listings). The Hitachi tiers'
    boards are not identified, so they still have none.
    *Sourced to the manufacturer 2026-11-21 (finding 31 PR 1):* Siemens' SICAM A8000 partner
    presentation (VAR Partner Day 2019, slide 7) lists DI-8112 (DC 110 V) and DI-8113 (DC 220 V)
    as "16 binary inputs", and the A8000 Industry Profile (p. 2) lists DI-8110/11/12/13 as 2x8
    inputs. `di_inputs` is per unit as ordered: 16 (low, one DI-8112), 32 (mid, 2 x DI-8112),
    32 (high, 2 x DI-8113); both URLs are in each tier's `sources`. The Siemens mall pages
    returned 403 and no data sheet was found. The library parts follow in a second PR.
32. **No published inrush to apply (audit ALI-9, M42).** 91 powered parts of psa-devices 1.13.0
    have no `inrush_a`. Contractor library v2 searched the full datasheet or manual of 63 of
    them and found no supply inrush (`inrush_a` `not_given` in
    `contractor-2026-10-31/sources.csv`, with document and page), and the SICAM A8000 PS-8642
    data sheet, the Meinberg LANTIME M1000/S manual and the Rittal SK 3244.100 page give none
    either. Every device-db tier without a figure says `inrush_basis: not_given`. The parts
    with no device-db record are cited in the same CSV: C9300-24T-A (Cisco hardware
    installation guide, technical specifications, p. 6), RST2228-28SFP-HV (C79000-G8976-1359-20,
    p. 58), SEL-2743 and SEL-2744 (switch manuals, p. 15), SEL-2407 (PM2407-01, p. 31), and the
    FortiGate 60F, 70F, Rugged 70F, 121G, 401G, 701G, 600F and 601F data sheets. The SK 3244.500
    and SK 3244.100 fans' Rittal pages give rated current only. Their branches stay sized from
    running current and the 2 A floor (ADR 0019); a figure joins the library when a maker
    publishes one.
33. **Duplicates and data defects (M93, researched 2026-11-21).**
    *Duplicates.* The alternatives of `SFP-1G-SX-MM` (RUGGEDCOM 6GK6000-8FG51-0AA0) and `FR-TRAN-SX`
    (Fortinet) are the same six parts by maker and ordering code: Cisco GLC-SX-MMD, SFP-GE-S and
    GLC-SX-MM-RGD, Moxa SFP-1GSXLC, SFP-1GSXLC-T and SFP-1GLSXLC-T. Cisco's SFP datasheet
    (datasheet-c78-366584) lists GLC-SX-MMD (-5 to 85 C) and GLC-SX-MM-RGD (-40 to 85 C) as
    1000BASE-SX; SFP-GE-S is not in it and rests on the distributor page. Moxa's SFP-1G series page
    lists the Moxa three. The library's automatic SFP pick (`automatic_sfp`) takes the first match
    in library order, so the `SFP-1G-SX-MM.*` part is the one it reaches and stays the successor.
    The originals `SFP-1G-SX-MM` and `FR-TRAN-SX` are different items and stay.
    `FGR-60F.MOXA-MID` and `-HIGH` carried the same code EDR-G9010-VPN-2MGSFP-HV-T; the high tier
    differs only by the MXsecurity software (Moxa LIC-MXsecurity-NEW-XN-SR, a perpetual per-node
    licence listing the EDR-G9010 series). With that licence added to the code they would no longer be
    one orderable item. The record keeps the hardware code, because `examples/library.yaml` holds
    these alternatives and `test_device_db_tools` requires the two to match; the IPS licence SKU is
    still not confirmed. *Changed 2026-11-28 (Ali's Q98 (a)):* the high tier's code adds the
    licence, `EDR-G9010-VPN-2MGSFP-HV-T + LIC-MXsecurity-NEW-XN-SR`, in the record and the example
    library, so the two tiers are no longer one orderable item.
    *Defects found.* (a) and (b) were changed in the records and in `examples/library.yaml`
    together (`test_device_db_tools` requires the two to match), and (e) in `build.py`, by M93's
    library half (psa-devices 1.20.0). (a) `SEL-2241` high (CP-8050
    redundant pair) and `SEL-2244-2` mid and high (DI-8112 and DI-8113, two modules each) carried
    one module's code; they now read `2 x` (a CP-8050 redundancy runtime licence, 6MF2750-0RE00,
    phase-out, successor 6MF2750-2RE00, also exists; the pair's composition is not verified).
    (b) The 25 ft and 50 ft antenna cables shared `LMR-400 + 2 x TC-400-TM-X` (and the `-FR` code);
    the code now carries the length, e.g. `LMR-400 (25 ft) + 2 x TC-400-TM-X`. No Times assembly code exists for them in what was found
    (L-com sells LCCA30196-FT2/4/5/10 with Times parts, not FT25 or FT50). (c) Cable alternatives without a code stay without one: the Times LMR-240 tier and the three
    Meinberg tiers (Meinberg names Ultraflex-10/H2010 and RG-58 C/U but no article number, and a
    non-standard length is given at order). (d) The make "Ruggedcom" on the five RUGGEDCOM
    originals (RST2228 L2 and L1, the three SFPs) should be "Siemens", the make of the 30 other
    Siemens-family parts (RUGGEDCOM stays in the model name). Not changed here: the example
    library, the golden values and a UI test (changed on 2026-11-28 after Ali's Q99 (a), with
    ADR 0043: the five records, the example library and the golden MAKE cells read "Siemens")
    (`test_a_library_row_is_named_by_make_and_model_not_by_its_id`) read "Ruggedcom". (e) The tag "Rtac" (also "Sfp") came from
    `data/library/build.py` `_tags()` capitalising the category; it now reads "RTAC" (and "SFP",
    "GPS clock", "IO chassis"). That was a build.py change, not a record. Not confirmed: the
    SICAM CP-8050 pair composition (the Siemens redundancy page was unreadable), and the Rittal
    VX25 800x2000x1000 code (`ENCL-RAWABI-2100` high) is still missing.
34. **A RedBox and a media converter for ADR 0038 (researched 2026-11-21).**
    psa-devices has no part for the `redbox` and `media_converter` roles, so two records are in
    `redbox-media-converter.yaml`. The library-parts PR adds the parts (its test list
    `NOT_YET_IN_LIBRARY` then empties). *RedBox:* Moxa PT-G503-PHR-PTP-HV (datasheet v1.1, Jan 2021): 3 combo
    ports (one INTERLINK, LAN A, LAN B), DIN rail, 88-300 VDC dual inputs, -40 to 85 C. Power is only
    given as current (0.150 A at 110 VDC, 0.080 A at 220 VDC); the 17.6 W recorded is computed. The
    spec table says -40 C and the ordering table -45 C. No inrush is published. *Media converter:*
    Siemens RUGGEDCOM RMC41 (RuggedCom datasheet Rev 1a, 2012): 1 x 10/100TX + 1 x 100FX MM SC,
    5 W max, HI 88-300 VDC, -40 to 85 C. The HI article number 6GK6004-1AC03-0BA0-Z A04 is built from
    Siemens' published 48 VDC example (p. 17 of the compact-switch ordering overview), so it is not
    verified as seen. Alternatives: Siemens RSG907R (published example 6GK6490-7RB00-1CN1-Z) and
    RSG909R (derived code), Hirschmann RSPE35 (0 to 60 C, RedBox mode not stated on the page);
    Moxa PTC-101-M-SC-HV and -S-SC-HV (no wattage: the datasheet gives 350 to 200 mA at 100 to
    240 V and repeats "VAC" in the DC row), ComNet RLMC1005M2-HV (5 W from a search summary, page
    not opened) and RLMCSFP-HV. Not found: any power figure for the Siemens RedBoxes and the ComNet
    RLMCSFP-HV; an inrush figure for any part; a Hirschmann RedBox with 125 VDC and -40 C (the
    RED25 takes 12-48 VDC and 0 to 60 C). The RMC30, named in the task, is a serial device
    server, not a media converter; Moxa IMC-21GA takes 12-48 VDC only, so it was not recorded.
    *Re-sourced 2026-11-28:* the RSPE35 alternative took 18 W and 0 to 60 C from a distributor. The
    maker's RSPE brochure (Belden, 2020-07) gives maximum 36 W plus PoE for RSPE35/37 (34 W for
    RSPE30/32), so 18 W became 36 W (this code has no PoE). `RBX-PT-G503-PHR-PTP-HV.HIRSCHMANN-LOW` in
    psa-devices still carried 18 W until `library-parts` rebuilt the library. *Resolved 2026-11-28
    (psa-devices 1.27.0):* the shipped part carries 36 W. The -40 to +70 C range is the extended (EEC)
    models'; the brochure says the standard model is 0 to +60 C and this code's `S` reads as standard
    (from a search summary of the RSP order-code key; the RSPE35 manual was refused), so 0 to +60 C stays.
35. **Parts that complete features (plan M102, researched 2026-11-28).** New records in
    `fibre-feature-parts.yaml`, `housekeeping-feature-parts.yaml` and `mcb-ratings.yaml`
    (Q111 (a), Q112 (a)). Things that disagree with the plan or the library: (a) The shipped
    Schneider C60H-DC set cannot take a 32 A rating: the 2P C range has 20 A (A9N61532), 25 A
    (A9N61533), 30 A (A9N61534, a Schneider eshop listing), 40 A (A9N61537) and 63 A (A9N61539),
    no 32 A. (b) The ABB S200M UC 2P 32 A code 2CDS272061R0324 was not found (ABB's catalogue
    shows only the 1-pole S201M-C32UC, 2CDS271061R0324); it is recorded built from the pattern,
    `verified: false`. Hager MCN225, MCN232, NCN232A and NCN240A were not seen on a Hager page
    either. *Resolved 2026-11-28 (Q138 (2)):* all five codes are now confirmed on the maker's own
    document and `verified: true`. ABB's catalogue 1SXU400144L0201 (page 9) lists S202M-C32UC as
    2CDS272061R0324, so the pattern-built code was right (2P, C, 32 A, Icn 10 kA, 400 V AC / 440 V DC).
    Hager's pages give MCN225 (25 A) and MCN232 (32 A) as 2P, C, 6 kA at 400 V AC, and NCN232A
    (32 A) and NCN240A (40 A) as 2P, C, 10 kA at 400 V AC; none disagrees with the records. (c) The two single-mode parts in the 100M multimode record `SFP-100M-FX-MM` (Cisco
    GLC-FE-100LX-RGD, Moxa SFP-1FESLC-T) are copied as the alternatives of the new
    `SFP-100M-LX-SM`; the old tiers were left in place so the shipped library stays as built, and
    M103 should replace them with `same_as` when it moves them. (d) Siemens publishes no
    RUGGEDCOM 10GBASE-SR SFP+ for the RST2228 (the brochure's accessories list has 10G LR, ER and ZR
    only), so the multimode 10G record is Cisco's SFP-10G-SR-X with a Fortinet alternative. (e)
    SEL's SFP page gives no operating temperature per part (only +50 C for CWDM) and the SEL
    data sheets could not be fetched, so the six SEL SFP records leave `operating_temp_c` out.
    *Looked again 2026-11-28, still not found:* SEL's SFP page, the SEL-2730M specifications page, data
    sheet and ordering sheet (selinc.com/api/download/10000 and 100440) and the accessories catalogue
    (api/download/129976) give no per-SFP temperature, only the switch's -40 to +85 C and +50 C for
    CWDM parts; the application guide (api/download/103403) returns a web page, not a PDF. The six
    records still leave `operating_temp_c` out.
    (f) Fortinet's current transceiver data sheet no longer lists the FR-series; FN-TRAN-LX has the
    same rating as FR-TRAN-LX. (g) DigiKey shows the Panduit cord FX2ELLNLNSNM005 as 13.1 ft
    (4.0 m) although the code's M005 and the riser sibling at Element14 say 5 m; treated as a
    DigiKey error. (h) No smoke detector is recorded: Rittal's only one (CMC III DK 7030.400) is
    powered from the CAN bus of a CMC III processing unit and gives no power figure. The Rittal
    hygrostat SK 3118.000 and door switch SZ 4127.010 sheets give no power consumption and no
    operating temperature; none is invented. (i) The fibre count of the 20 loaded Hubbell FEUR
    shelves comes from the catalogue extract (VD-EL0009-007 p. 341, via the contractor CSV), not a
    re-read of the catalogue.
36. **New device classes (plan M104, researched 2026-11-28).** Fifteen new records in
    `new-class-parts.yaml` (Q112 (a), Q113 (a), M94). Things that disagree with the plan or the
    library: (a) Advantech's console drawers (96KVM-R17V1C) take 100-240 V AC only; the 125 V DC
    option is Austin Hughes' (F1417, F1417-801K), listed as "DC power 12/24/48/125/250 V" with no
    ordering suffix, input range or power figure, so those two records are `partial`. (b) The SEL-3610
    ordering sheet's part number grid could not be decoded, so no full code is recorded. (c) The Moxa
    NPort 6650-16-HV-T power (17.6 W) is computed from a series-level current row, not a figure for the
    model. (d) The Siemens IPC847E (6AG4114-3GQ02-0XX0) data sheet gives no power consumption, so it is
    not recorded; the SEL-3360E (48 W typical, 157 W cold start) is. (e) The Cisco IR8340 data sheet gives
    "67.5 base watts" for the chassis only and no maximum. (f) The Panduit patch cord pages
    (UTP28SP2MBU, UTP28SP5MBU) did not render their data fields in the fetch tool; the cords are
    `partial`. (g) The Advantech FPM-3171G has two datasheet figures: 23 W (2013 catalogue) and
    35 W + 20 % (2015 sheet, recorded). (h) Not recorded: a second substation gateway or RTU family
    (class 3; Hitachi Energy RTU500 and Siemens SICAM A8000 datasheets gave no usable power and mounting
    figures), RedBox and media converter of a second and third make (class 7; Siemens RSG907R power not
    found), and the DC/DC converter and inverter of class 10.
37. **New device classes, second run (plan M104, researched 2026-11-28).** Seven records added to
    `new-class-parts.yaml`. (a) *Gateway:* `SICAM-A8000-CP-8031` (CP-8031 + PS-8622). Siemens gives
    the supply module's rating (12 W; PS-8642 45 W) and the 82.5 to 286 V DC operating range (2021
    presentation); the catalogue (Edition 5.0) says "DC 110 V to 220 V". No input power for the
    CP-8031 alone and no Ethernet speed class were found (the manual DC8-027 could not be fetched);
    the 12 W is recorded as `datasheet_max`, the port group as 100M with a note. The 2,200 mW in the
    catalogue belongs to the analog output module, not the CP-8031. Hitachi Energy RTU520, RTU530 and
    RTU560: no usable data sheet (Hitachi's site gives the 560PSU01 as 110 to 220 V DC with 5 V and 24 V
    outputs and no wattage; the 44 W figure is a Scribd copy, the library's 44.3 W is "assumed"), so no
    Hitachi record. (b) *RedBox and media converters taking 88 to 300 V DC:* RSG907R (15.3 W DC maximum,
    manual 02/2025 section 5.2), RMC40 (5 W, data sheet; the installation guide's table seems to say 3 W)
    and Moxa PTC-101-M-SC-HV (4.1 W computed from 47 mA at 88 V DC in the v1.4 data sheet; the v1.7 sheet
    repeated "VAC", which is why finding 34 had no wattage). The RSG907R brochure gives 91 x 177 x 173 mm
    and 2.9 kg, the equipment manual 2.4 kg and a drawing of 90 x 176.5 x 162.7 mm. No third RedBox: the
    Hirschmann RSPE30-8TX/4C-EEC-2HV-3S sheet (Belden) gives 2 x 60-250 V DC, "maximum 36 W" and -40 to +70 C,
    but lists HSR and PRP only as options, not a RedBox mode; the RSPE35 alternative in
    `redbox-media-converter.yaml` carries 18 W and 0 to 60 C from a distributor, which this sheet
    contradicts (36 W maximum, -40 C): left unchanged, to be reviewed. (c) *Class 10, records only:*
    Phoenix Contact QUINT4-PS/48-110DC/24DC/2.5/PT (input 30 to 154 V DC, 93.7 % at 110 V DC, 60 W,
    from Perle's catalogue page, as Phoenix refused the fetch), ABB CP-E 24/2.5 (an AC/DC supply with 90 to
    375 V DC input, 89 %, 60 W) and the HPS CSI500-5E-FX inverter (125 V DC, 105 to 145 V, 500 VA, 80 %,
    another make because Phoenix Contact's QUINT4-INV takes 24 V DC only; Siemens, Schneider and ABB
    inverters for 125 V DC were not searched for in depth). Their `max_w` is the input power at the rated
    output, computed; the inverter's 625 W assumes power factor 1.
38. **New device classes, open ends of M105 (researched 2026-11-28).** Read again for the records the
    shipped parts left out. (a) *Austin Hughes F1417 and F1417-801K:* the datasheet PS-CV-751-F1417-Q326V3,
    the product page (austin-hughes.com/?p=3513) and the datasheets of the maker's other console drawers
    give the DC option only as "DC power : 12V / 24V / 48V / 125V / 250V": no ordering suffix, no DC input
    range, no DC power. Not published, so the records stay `partial`. The AC standard models are fully
    sourced: F1417 (screen on max. 14 W) and F1417-801K (max. 45 W), both "Auto-sensing 100 to 240VAC,
    50 / 60Hz" (datasheet p. 1, power table). Austin Hughes must be asked for the DC code, range and power.
    (b) *SICAM A8000 CP-8031:* the Siemens data sheet of 6MF2803-1AA00 gives "consumed active power" 4 200 mW
    for the CP-8031 and 2 Ethernet ports, no speed. No document read gives the PS-8622's input power or
    efficiency (the manual DC8-027 is not reachable; Siemens' Mall and support site refuse the fetch). The 12 W
    in the record is the supply's output rating, kept as `max_w`; the CP-8031's own consumption is 4.2 W
    (`cp8031_consumed_power_w`). The library's 15 W (12 W / 0.8) for the unit as the SEL-3555 alternative is
    neither confirmed nor refuted: it is a ceiling for a fully loaded supply, not the CP-8031's draw. (c) *Cisco
    IR8340:* the data sheet's Table 3 orders PWR-RGD-AC-DC (no -H); Table 10 groups the -H names with their base
    SKU without explaining the suffix. Inrush per 150 W module: DC less than 30 A at cold start, maximum
    load, 25 C and 125 V (less than 60 A at 250 V), no duration. `new-class-parts.yaml` (IR8340-K9) and the
    Cisco high tier of FGR-60F in `network.yaml` now agree on the inrush and the power (67.5 base watts, no
    maximum). The supply to order is PWR-RGD-AC-DC; the `ordering_code` of the FGR-60F tier (and of
    `FGR-60F.CISCO-HIGH` in `examples/library.yaml`, which a test pins to it) still reads -H until both are
    changed together; the IE9320 tiers keep -H (IE9300 data sheet). (d) *Ordering codes:*
    Siemens' RUGGEDCOM Compact Switches Ordering Overview (07/2022) and the RMC40 order code table give the
    structure of the codes; none prints the HI unit itself, so the codes are built from the structure and
    stay unverified: RMC30 6GK6003-0AC23-0AA0; RMC8388 6GK6083-8AC23-0BA0-Z A00 (variant A, TTL out; B is AM
    out); RMC40 6GK6004-0AC03-0BA0-Z A22 (RMC40-HI-MLML-XX seen only as a reseller listing title); RSG907R
    6GK6490-7RB00-1CN0-Z (the newer ordering overview gives HI as 100-240 VAC / 100-300 VDC, the brochure
    and manual 88 V: a 125 V DC bus is inside both). SEL-3610: the ordering sheet WI-8673 has four option cells
    in the order mounting, power, Ethernet, coating, so a rack unit with the 125/250 V supply and two copper
    ports reads 3610HA00, not printed by SEL.
