# psa-devices release notes

One line per version, newest first, each starting with its number and a colon. The
release workflow joins these lines into the notes of the package the installer ships,
and [`VERSION`](VERSION) holds the number of the first one (plan N5). A library
milestone adds a line here, changes `VERSION` and `examples/project.yaml`, and rebuilds
`psa-devices.yaml`.

1.31.0: the housekeeping catalogue and both of its brand sets name the cable manager (Marshcom PL1U12NEBK) and the serial cable (SEL-C607) a build orders, the parts it took before as the first of their kind in the file; no part and no figure changes (plan N14).
1.30.0: an Austin Hughes F1417 console drawer for the console role and an F1417-801K drawer with an 8-port HDMI KVM switch for the KVM role, both their AC standard models at 230 V AC (14 W and 45 W; the maker publishes nothing for their 125 V DC option); the Cisco IR8340 alternative of the FGR-60F orders 2 x PWR-RGD-AC-DC, the supply its data sheet lists, not PWR-RGD-AC-DC-H (plan M153, finding 38).
1.29.0: new device classes from the device database: an Advantech console drawer and 8U rack monitor for the console role; serial port and device servers as gateways (SEL-3610, Moxa NPort 6650-16-HV-T, Siemens RUGGEDCOM RMC30); a Meinberg LANTIME IMS-M1000S time server and a RUGGEDCOM RMC8388 PTP to IRIG-B converter; an SEL-3360E substation computer; an HP laser printer; Cat6 RJ45 patch cords of 2 m and 5 m that the cable suggestions pick; a RUGGEDCOM RSG907R RedBox and RMC40 and Moxa PTC-101 media converters (plan M105).
1.28.0: each part carries function tags from what it already states: its total port count (none on an SFP), each kind of port ("1G SFP", "100M MM", "1G RJ45"; an SFP the port it serves), its supply ("125 V DC", "230 V AC", "24 V DC"), "dual feed" for two supplies, "-40 °C" when rated down to -40 °C and "rack" at 1 U or more, so Library search and the part picker find a part by what it does; the RST2228-L2 reads 24-port, not 20-port (plan M101).
1.27.0: the Pfannenberg PF 65.000 fan alternative draws 100 W (its maker's 60 Hz figure, not 65 W) and its description gives 380 m3/h with its outlet filter; the Hirschmann RSPE35 RedBox alternative draws 36 W (its maker's brochure maximum, not 18 W); the SCALANCE XR324-4M EEC and RST2228 alternatives of the SEL-2730M-EXT cite Siemens' own data sheet and installation manual (findings 2, 30, 34).
1.26.0: LC-LC patch cords (OM3 and OS2, 2 m and 5 m) that the cable suggestions pick; a Rittal enclosure heater and hygrostat as the heater and hygrostat roles; SFPs for the SEL switches, 100M and 10G single-mode RUGGEDCOM SFPs, a 10G SR SFP and the FortiGate Rugged 1G LX; MCB ratings of 20 to 63 A in every set (the C60H-DC set has no 32 A); the fibre count of the Hubbell FEUR shelves and the ports of the RSPE35 and RLMC1005M2-HV alternatives; the two 100M single-mode SFPs listed under the multimode group are retired for the same parts in their own group (plan M103).
1.25.0: an alternative's datasheet power cites the document its power note names, and its inrush is cited by its inrush basis; 30 parts' sources change, no figure changes (plan Q106, Q107).
1.24.0: the five RUGGEDCOM originals (the RST-2228 switches and their three SFPs) carry the make Siemens (plan Q99, ADR 0043); the FGR-60F Moxa high tier orders the MXsecurity licence with the hardware (Q98).
1.23.0: the six FR-TRAN-SX alternatives that repeat the SFP-1G-SX-MM ones are obsolete and name their successor (plan M93, Q80).
1.22.0: a RedBox (Moxa PT-G503-PHR-PTP-HV) and a media converter (Siemens RUGGEDCOM RMC41) for the ADR 0038 roles, with the Hirschmann RSPE35 and ComNet RLMC1005M2-HV alternatives that give a power figure (finding 34).
1.21.0: the Siemens SIMATIC IPC427E, IPC647E and IPC847E as the SEL-3355's low, mid and high alternatives, with the power their operating instructions give (finding 30); alternatives from the device database cite their own tier as source, not the contractor delivery.
1.20.0: the two-module SICAM tiers order 2 x, the LMR-400 antenna cables carry their length, and the RTAC, SFP, GPS clock and IO chassis tags are in capitals (plan M93).
1.19.0: every SFP and 25 original parts carry their rated operating temperature (ADR 0042).
1.18.0: each SFP alternative carries the port of the part it replaces, so it is offered and picked for its link (plan M85).
1.17.0: every part carries function tags from its category, switch level and port count (plan M81).
1.16.0: every part says where its power, inrush, height, input voltage and ports come from (ADR 0037).
1.15.0: the contractor switches, firewalls and Hubbell FEUR shelves carry their tag level and type.
1.14.0: each alternative's description gives its own ports, ratings and name.
1.13.0: two alternatives with sourced power (SCALANCE XR324-4M EEC, Arbiter 1202B/C), six nameplate alternatives, DI counts for the SICAM DI modules.
1.12.0: SEL-3555-2, SEL-3355-2, SEL-3560E and SEL-3560S at SEL's typical power (plan Q54).
1.11.0: larger fans for hot cabinets, Rittal SK 3244.500 and SK 3244.100 (ADR 0029).
1.10.0: gateway, GPS clock, RTAC and workstation parts at L2 with no tag pattern (ADR 0030).
1.9.0: Plan Q29: thermostat 0 W, fan 460 m3/h per fan with the SK 3243.200 outlet filter; NAP-K55 0U; Purdue levels for the five contractor switches; gateway tags without a project name.
1.8.0: FortiGate 600F and 601F firewalls; the Hager NCN 2P set rated 250 V DC (contractor library v2).
1.7.0: 21 Hubbell FEUR fibre shelves as patch panels.
1.6.0: FortiGate 401G and 701G firewalls with 2.5G, 5G and 25G ports (ADR 0027).
1.5.0: Hager MCN and NCN 2P C MCB brand sets (AC).
1.4.0: device nameplate part NAMEPLATE-0828805 (Phoenix Contact) and its housekeeping role (ADR 0026).
1.3.0: twelve researched parts (Cisco, Siemens and SEL switches, FortiGate firewalls, SEL RTACs and the SEL-2407 clock).
1.2.0: cited inrush for the SEL-2730M-EXT and coil range for the IPR-2903685 relay; manufacturer makes for eight original parts (contractor delivery 2026-10-31). Builds on 1.1.0: alternatives as library parts, datasheet inrush and input voltage ranges, DC-rated brand sets.
