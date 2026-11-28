"""Branch MCB sizing and the float checks with the shipped library (plan Q38, M15).

The example project is built twice: with its own library, whose devices carry no inrush
figures, and with data/library/psa-devices.yaml, which adds each original's datasheet
inrush and input range. The goldens stay on examples/ (Q38).
"""

import dataclasses
import re
import shutil
from pathlib import Path

import pytest
import yaml

from bomgen.checks import check_report
from bomgen.engine.cables import suggest_cables
from bomgen.engine.layout import l1_candidates, with_layout
from bomgen.engine.network import automatic_sfp
from bomgen.engine.pipeline import build
from bomgen.io.loader import LoadedSubstation, load_library, load_substation
from bomgen.models.bom import BuildResult, Group
from bomgen.models.library import Media, PortSpeed, SfpChoice
from bomgen.models.report import CheckReport, CheckStatus
from bomgen.models.substation import Equipment

REPO = Path(__file__).resolve().parents[3]
SHIPPED = REPO / "data" / "library" / "psa-devices.yaml"
SEL_LOADS = {
    ("psa1", "L2_GW_A01"),  # SEL-3555-GW (ADR 0030 tags)
    ("psa2", "L2_GW_B01"),
    ("psa3", "L2_RTAC_A01"),  # SEL-3555-RTAC
    ("ws", "L2_SRV/OAS/EAS_A01"),  # SEL-3355
}

Built = tuple[BuildResult, CheckReport]


def _build(tmp: Path, library: Path | None) -> Built:
    project = tmp / "examples"
    shutil.copytree(REPO / "examples", project)
    if library is not None:
        shutil.copyfile(library, project / "library.yaml")
    loaded = load_substation(project / "substations" / "gis01" / "substation.yaml")
    result = build(loaded)
    return result, check_report(loaded, result)


@pytest.fixture(scope="module")
def shipped(tmp_path_factory: pytest.TempPathFactory) -> Built:
    return _build(tmp_path_factory.mktemp("shipped"), SHIPPED)


@pytest.fixture(scope="module")
def example(tmp_path_factory: pytest.TempPathFactory) -> Built:
    return _build(tmp_path_factory.mktemp("example"), None)


def _ratings(result: BuildResult) -> dict[tuple[str, str], set[int]]:
    ratings: dict[tuple[str, str], set[int]] = {}
    for branch in result.branch_mcbs:
        load = branch.load.removesuffix(" PS1").removesuffix(" PS2")
        ratings.setdefault((branch.panel_id, load), set()).add(branch.rating_a)
    return ratings


def test_sel_branches_clear_their_datasheet_inrush_at_6a(shipped: Built) -> None:
    # 20 A inrush / the iC60N's DC trip multiple 9.05 = 2.2 A -> 6 A (ADR 0019 item 1).
    result, _report = shipped
    for branch in result.branch_mcbs:
        load = branch.load.removesuffix(" PS1").removesuffix(" PS2")
        if (branch.panel_id, load) in SEL_LOADS:
            assert (branch.rating_a, branch.set_by) == (6, ("inrush",)), branch.tag


def test_other_branches_keep_the_2a_floor(shipped: Built) -> None:
    result, _report = shipped
    others = {key: r for key, r in _ratings(result).items() if key not in SEL_LOADS}
    assert others
    assert all(r == {2} for r in others.values()), others


def test_spares_repeat_the_largest_branch_on_their_feed(shipped: Built) -> None:
    # ADR 0019: spares take the largest used branch, so every feed with a SEL is 6 A.
    result, _report = shipped
    spares = {
        panel.panel_id: {
            line.description
            for line in panel.lines
            if line.group is Group.F and line.description.endswith("MCB For SPARE")
        }
        for panel in result.panels
    }
    assert spares == {
        "psa1": {"6A, 2P MCB For SPARE"},
        "psa2": {"6A, 2P MCB For SPARE"},
        "psa3": {"6A, 2P MCB For SPARE", "2A, 2P MCB For SPARE"},  # the QCOD spare: 2 A
        "ws": {"6A, 2P MCB For SPARE", "2A, 2P MCB For SPARE"},
    }


def test_the_example_library_keeps_every_branch_at_2a(example: Built) -> None:
    # Q38: the example library has no inrush figures, so the goldens' 2 A hold.
    result, _report = example
    assert all(r == {2} for r in _ratings(result).values())


def test_mains_do_not_change_with_the_shipped_library(shipped: Built, example: Built) -> None:
    assert shipped[0].mains == example[0].mains


def _not_above(report: CheckReport) -> dict[str | None, tuple[str | None, str]]:
    return {
        i.panel_id: (i.subject, i.message)
        for i in report.items
        if i.check in ("dc_main", "ac_main") and i.subject is not None
    }


def test_q110_the_6a_mains_of_psa3_and_ws_warn_they_are_not_above_their_6a_branch(
    shipped: Built,
) -> None:
    warned = _not_above(shipped[1])

    assert set(warned) == {"psa3", "ws"}
    tag, message = warned["psa3"]
    assert tag == "PSA3-Q1.2"
    assert "PSA Cabinet - 003: the main MCBs PSA3-Q1 and PSA3-Q2 (6 A)" in message
    assert "PSA3-Q1.2 (L2_RTAC_A01 PS1) and PSA3-Q2.2 (L2_RTAC_A01 PS2) (6 A)" in message
    assert warned["ws"][0] == "WS-Q1.1"
    assert "WS Console: the main MCBs WS-Q1 and WS-Q2 (6 A)" in warned["ws"][1]
    assert {m.panel_id: m.rating_a for m in shipped[0].mains} == {
        "psa1": 16,
        "psa2": 16,
        "psa3": 6,
        "ws": 6,
    }


def test_q110_the_example_library_keeps_its_check_counts(example: Built) -> None:
    assert _not_above(example[1]) == {}


def test_q110_a_fan_branch_rating_at_cinc_warns(tmp_path: Path) -> None:
    project = tmp_path / "examples"
    shutil.copytree(REPO / "examples", project)
    psa1 = project / "substations" / "gis01" / "panels" / "psa1.yaml"
    text = psa1.read_text(encoding="utf-8")
    psa1.write_text(
        text.replace("options:\n", "options:\n  housekeeping: { branch_ratings: { fan: 6 } }\n"),
        encoding="utf-8",
    )
    loaded = load_substation(project / "substations" / "gis01" / "substation.yaml")

    report = check_report(loaded, build(loaded))

    assert _not_above(report) == {
        "psa1": (
            "PSA1-C2",
            "PSA Cabinet - 001: the incoming AC MCB PSA1-CINC (6 A) is not above "
            "PSA1-C2 (Fan-1 and TH-1) and PSA1-C3 (Fan-2 and TH-2) (6 A), so a fault on that "
            "branch can trip the whole AC supply. Lower the branch with Fan and thermostat "
            "breaker under Cabinet housekeeping.",
        )
    }


def test_float_check_warns_for_the_ic60n_and_the_125v_firewall(shipped: Built) -> None:
    _result, report = shipped
    warned = {
        item.subject
        for item in report.items
        if item.check == "dc_float" and item.status is CheckStatus.WARN
    }
    assert warned == {"Acti9 2P", "FGR-60F"}
    passed = {
        item.subject
        for item in report.items
        if item.check == "dc_float" and item.status is CheckStatus.PASS
    }
    assert {"SEL-3555-GW", "SEL-3555-RTAC", "SEL-3355"} <= passed
    assert not report.failed


def _sfp_lines(result: BuildResult) -> list[tuple[str, str | None, str | None]]:
    return [
        (panel.panel_id, line.tag, line.part_id)
        for panel in result.panels
        for line in panel.lines
        if line.tag is not None and "SFP" in line.tag
    ]


def test_m85_the_alternative_sfps_leave_the_automatic_picks_as_the_examples(
    shipped: Built, example: Built
) -> None:
    # The switch's make first, else library order: the originals still come first.
    picks = _sfp_lines(shipped[0])

    assert picks
    assert picks == _sfp_lines(example[0])


def test_m93_no_automatic_sfp_pick_is_a_retired_duplicate() -> None:
    library = load_library(SHIPPED)
    links = {(p.speed, p.media) for d in library.devices if d.category == "sfp" for p in d.ports}
    hosts = [d for d in library.devices if d.category in ("network_switch", "firewall")]

    picks = {
        (host.make, speed, media): automatic_sfp(host, speed, media, library)
        for host in hosts
        for speed, media in links
        if media is not None
    }

    assert picks
    assert [key for key, pick in picks.items() if pick and pick.state == "obsolete"] == []
    fortinet = picks[("Fortinet", PortSpeed.G1, Media.MM)]
    assert fortinet is not None
    assert fortinet.part_id == "FR-TRAN-SX"  # the Fortinet firewall keeps its own SFP


def test_m85_a_switch_takes_a_chosen_alternative_sfp(tmp_path: Path) -> None:
    project = tmp_path / "examples"
    shutil.copytree(REPO / "examples", project)
    shutil.copyfile(SHIPPED, project / "library.yaml")
    loaded = load_substation(project / "substations" / "gis01" / "substation.yaml")
    choice = SfpChoice.model_validate(
        {"speed": "1G", "media": "SM", "part_id": "SFP-1G-LX-SM.CISCO-MID"}
    )
    devices = [  # the L2 switch carrying the choice, as its derived part does (ADR 0024)
        d.model_copy(update={"sfp_choice": [choice]}) if d.part_id == "RST2228-L2" else d
        for d in loaded.library.devices
    ]
    library = loaded.library.model_copy(update={"devices": devices})

    result = build(dataclasses.replace(loaded, library=library))

    sm = {part for _panel, tag, part in _sfp_lines(result) if tag and tag.endswith("SFP (SM)")}
    assert sm == {"SFP-1G-LX-SM.CISCO-MID"}


@pytest.mark.parametrize(("dc", "failed"), [(125, set()), (220, {"FGR-60F", "NAP-F23", "NAP-K55"})])
def test_the_example_against_a_design_basis(tmp_path: Path, dc: int, failed: set[str]) -> None:
    """Plan M54: the example is clean at its own 125 V; at 220 V the parts rated below fail."""
    project = tmp_path / "examples"
    shutil.copytree(REPO / "examples", project)
    shutil.copyfile(SHIPPED, project / "library.yaml")
    substation = project / "substations" / "gis01" / "substation.yaml"
    with substation.open("a", encoding="utf-8") as f:
        f.write(f"design_basis: {{ dc_voltage_v: {dc}, purdue_scope: [L1, L2, EXT] }}\n")
    loaded = load_substation(substation)
    items = [i for i in check_report(loaded, build(loaded)).items if i.check == "design_basis"]
    assert {i.subject for i in items if i.status is CheckStatus.FAIL} == failed
    assert not [i for i in items if i.status is CheckStatus.WARN]
    assert all((i.subject or "") in i.message for i in items if i.status is CheckStatus.FAIL)


# plan M103: the parts M102 researched complete the features that asked for them


def _gis01(tmp: Path) -> Path:
    """gis01 of a copy of examples/ with the shipped library as its library.yaml."""
    project = tmp / "examples"
    shutil.copytree(REPO / "examples", project)
    shutil.copyfile(SHIPPED, project / "library.yaml")
    return project / "substations" / "gis01"


def _edit(file: Path, *changes: tuple[str, str]) -> None:
    text = file.read_text(encoding="utf-8")
    for old, new in changes:
        assert old in text, old
        text = text.replace(old, new)
    file.write_text(text, encoding="utf-8")


def test_m103_the_cable_suggestions_find_a_library_cord_for_every_multimode_link(
    tmp_path: Path,
) -> None:
    loaded = load_substation(_gis01(tmp_path) / "substation.yaml")

    suggestions = suggest_cables(loaded)

    assert not [w for w in suggestions.warnings if "MM" in w]
    found = {(r.length_m, r.part_id) for r in suggestions.rows if r.media is Media.MM}
    assert found == {(2, "PATCH-LC-MM-2M"), (5, "PATCH-LC-MM-5M")}


def test_m103_a_single_mode_link_of_a_cord_length_takes_the_library_cord(
    tmp_path: Path,
) -> None:
    # gis01's single-mode links leave the substation, and an external link has no length
    # until the design basis gives one (M65, Q66): no 2 m or 5 m cord stands for it then
    substation = _gis01(tmp_path) / "substation.yaml"
    with substation.open("a", encoding="utf-8") as f:
        f.write("design_basis: { cables: { external_m: 5 } }\n")

    suggestions = suggest_cables(load_substation(substation))

    assert suggestions.warnings == ()
    assert {r.part_id for r in suggestions.rows if r.media is Media.SM} == {"PATCH-LC-SM-5M"}


def test_m103_psa3_builds_with_a_heater_and_a_hygrostat_sized_from_their_parts(
    tmp_path: Path,
) -> None:
    gis01 = _gis01(tmp_path)
    options = "  housekeeping: { heater: true, hygrostat: true }\n  ventilation: forced"
    _edit(gis01 / "panels" / "psa3.yaml", ("  ventilation: forced", options))
    loaded = load_substation(gis01 / "substation.yaml")

    result = build(loaded)

    psa3 = next(p for p in result.panels if p.panel_id == "psa3")
    group_d = {line.part_id for line in psa3.lines if line.group is Group.D}
    assert {"SK3105-HEATER", "SK3118-HYGROSTAT"} <= group_d
    branches = {b.load: b for b in result.housekeeping if b.panel_id == "psa3"}
    assert "from the part's watts" in branches["Heater"].rule  # 100 W at 230 V AC (ADR 0032)
    assert branches["Hygrostat"].rule == "1 A: the spec's thermostat rating"
    assert result.power is not None
    cabinet = next(c for c in result.power.cabinets if c.panel_id == "psa3")
    assert cabinet.ac is not None
    watts = {psa3.lines[line.source.line].part_id: line.unit_w for line in cabinet.ac.lines}
    assert (watts["SK3105-HEATER"], watts["SK3118-HYGROSTAT"]) == (100, 0)


def test_m103_an_sel_2743_l1_switch_takes_a_sel_sfp_on_its_mm_row(tmp_path: Path) -> None:
    gis01 = _gis01(tmp_path)
    _edit(gis01 / "panels" / "psa1.yaml", ("RST2228-L1-24MM", "SEL-2743"))

    lines = _sfp_lines(build(load_substation(gis01 / "substation.yaml")))

    l1 = {part for panel, tag, part in lines if panel == "psa1" and tag and "L1-ESW" in tag}
    assert l1 == {"SEL-8131-01"}


def test_m103_a_10g_single_mode_uplink_on_the_rst2228_28sfp_hv_takes_a_ruggedcom_sfp(
    tmp_path: Path,
) -> None:
    gis01 = _gis01(tmp_path)
    _edit(
        gis01 / "panels" / "psa1.yaml",
        ("RST2228-L2", "RST2228-28SFP-HV"),
        ("- { count: 2, speed: 1G, media: SM }", "- { count: 2, speed: 10G, media: SM }"),
    )
    loaded = load_substation(gis01 / "substation.yaml")

    lines = _sfp_lines(build(loaded))

    sm = {part for panel, tag, part in lines if panel == "psa1" and tag and "(SM)" in tag}
    assert sm == {"SFP-10G-LR-SM"}
    part = loaded.library.get("SFP-10G-LR-SM")
    assert part is not None
    assert (part.make, part.model) == ("Siemens", "RUGGEDCOM SFP2133-1LR10")  # ADR 0043


def test_m103_psa1_builds_with_a_13a_socket_alternative(tmp_path: Path) -> None:
    # a 13 A socket takes a 16 A branch and CINC the rating above it: 20 A, which the
    # shipped MCB set has since M103 (the example's stops at 16 A)
    gis01 = _gis01(tmp_path)
    socket = "SOCKET-730076.SCHNEIDER-ELECTRIC-MID"
    spare = "  ac_spare_branches: 1  # PSA1-C5"
    own = f"{spare}\n  aux_socket_a: 13\n  housekeeping: {{ socket: {socket} }}"
    _edit(gis01 / "panels" / "psa1.yaml", (spare, own))

    result = build(load_substation(gis01 / "substation.yaml"))

    psa1 = next(p for p in result.panels if p.panel_id == "psa1")
    assert socket in {line.part_id for line in psa1.lines if line.group is Group.D}
    group_e = [line.description for line in psa1.lines if line.group is Group.E]
    assert "20A, 2P MCB For Main Auxiliary AC Supply" in group_e


# plan M105: the records of M104 (data/device-db/new-class-parts.yaml) as shipped parts


def _m105_without_them(loaded: LoadedSubstation) -> LoadedSubstation:
    """``loaded`` on the shipped library less the parts M105 added."""
    records = yaml.safe_load(
        (REPO / "data" / "device-db" / "new-class-parts.yaml").read_text(encoding="utf-8")
    )["records"]
    new = {r["part_id"] for r in records}
    assert new & set(loaded.library.part_ids())
    devices = [d for d in loaded.library.devices if d.part_id not in new]
    return dataclasses.replace(
        loaded, library=loaded.library.model_copy(update={"devices": devices})
    )


def test_m105_the_new_parts_leave_the_examples_automatic_picks_alone(tmp_path: Path) -> None:
    loaded = load_substation(_gis01(tmp_path) / "substation.yaml")
    before = _m105_without_them(loaded)
    hosts = [d for d in before.library.devices if d.category in ("network_switch", "firewall")]
    links = [(speed, media) for speed in PortSpeed for media in Media if media is not Media.RJ45]

    result, older = build(loaded), build(before)

    assert result == older  # every line, tag, MCB and power and heat figure
    assert check_report(loaded, result) == check_report(before, older)
    assert suggest_cables(loaded) == suggest_cables(before)
    assert l1_candidates(loaded) == l1_candidates(before)
    for host in hosts:  # no new part is an automatic SFP pick of a host that was there
        for speed, media in links:
            now = automatic_sfp(host, speed, media, loaded.library)
            then = automatic_sfp(host, speed, media, before.library)
            assert now == then, (host.part_id, speed, media)


def test_m105_an_rj45_cord_of_a_cord_length_is_the_cable_suggestions_pick(
    tmp_path: Path,
) -> None:
    # the one automatic pick M105 adds: an RJ45 cord of 2 m or 5 m names the library cord
    # where it was free text ("RJ45 patch cord"), as the LC-LC cords of M103 do for fibre
    substation = _gis01(tmp_path) / "substation.yaml"
    _edit(
        substation.parent / "panels" / "psa1.yaml",
        ("- { count: 2, speed: 1G, media: SM }", "- { count: 2, speed: 1G, media: RJ45 }"),
    )
    with substation.open("a", encoding="utf-8") as f:
        f.write("design_basis: { cables: { external_m: 5 } }\n")
    loaded = load_substation(substation)

    now, before = suggest_cables(loaded), suggest_cables(_m105_without_them(loaded))

    copper = [r for r in now.rows if r.media is Media.RJ45]
    assert copper
    assert {r.part_id for r in copper} == {"PATCH-RJ45-5M"}
    assert {r.part_id for r in before.rows if r.media is Media.RJ45} == {None}
    assert [r for r in now.rows if r.media is not Media.RJ45] == [
        r for r in before.rows if r.media is not Media.RJ45
    ]


def test_m105_a_serial_server_a_time_converter_and_a_console_build_with_their_mcbs(
    tmp_path: Path,
) -> None:
    loaded = load_substation(_gis01(tmp_path) / "substation.yaml")
    panels = tuple(p.model_copy(update={"generated": True}) for p in loaded.panels)
    rows = [
        Equipment.model_validate({"id": "sps", "part_id": "SEL-3610", "role": "other"}),
        Equipment.model_validate(
            {"id": "console", "part_id": "CONSOLE-ADV-96KVM-R17V1C", "role": "console"}
        ),
        Equipment.model_validate({"id": "ptp", "part_id": "RMC8388-HI", "role": "other"}),
    ]
    equipment = [*loaded.substation.equipment, *rows]
    without = dataclasses.replace(loaded, panels=panels)
    with_rows = dataclasses.replace(
        without, substation=loaded.substation.model_copy(update={"equipment": equipment})
    )

    built, before = build(with_layout(with_rows)[0]), build(with_layout(without)[0])

    for part_id in ("SEL-3610", "CONSOLE-ADV-96KVM-R17V1C", "RMC8388-HI"):
        lines = [x for p in built.panels for x in p.lines if x.part_id == part_id]
        assert len(lines) == 1, part_id
    assert len(built.branch_mcbs) == len(before.branch_mcbs) + 3  # one feed each
    server = next(x for p in built.panels for x in p.lines if x.part_id == "SEL-3610")
    assert server.tag is not None
    assert "-L2-GW-" in server.tag  # ADR 0030
    assert [m.rating_a for m in built.branch_mcbs if m.unit_tag == server.tag] == [2]


# plan M153 (Q159 (3) (a)): the Austin Hughes drawers as their AC standard models


def test_q159_the_austin_hughes_drawer_and_kvm_build_on_the_ac_supply(tmp_path: Path) -> None:
    loaded = load_substation(_gis01(tmp_path) / "substation.yaml")
    panels = tuple(p.model_copy(update={"generated": True}) for p in loaded.panels)
    rows = [
        Equipment.model_validate(
            {"id": "drawer", "part_id": "CONSOLE-AH-F1417", "role": "console"}
        ),
        Equipment.model_validate({"id": "kvm", "part_id": "KVM-AH-F1417-801K", "role": "kvm"}),
    ]
    equipment = [*loaded.substation.equipment, *rows]
    without = dataclasses.replace(loaded, panels=panels)
    with_rows = dataclasses.replace(
        without, substation=loaded.substation.model_copy(update={"equipment": equipment})
    )

    built, before = build(with_layout(with_rows)[0]), build(with_layout(without)[0])

    for part_id, model in (("CONSOLE-AH-F1417", "F1417"), ("KVM-AH-F1417-801K", "F1417-801K")):
        lines = [x for p in built.panels for x in p.lines if x.part_id == part_id]
        assert len(lines) == 1, part_id
        mcbs = [m for m in built.branch_mcbs if m.load == model]
        # one AC branch MCB (Cn), no DC feed
        assert [(re.sub(r"\d+$", "n", m.tag), m.feed, m.rating_a) for m in mcbs] == [
            ("PSA2-Cn", None, 2)
        ], part_id
    assert len(built.branch_mcbs) == len(before.branch_mcbs) + 2
