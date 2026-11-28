"""Parts page writers (plan M23, ADR 0024)."""

import shutil
from pathlib import Path
from typing import Any

import pytest
import yaml

from bomgen.io import fields, parts_edit
from bomgen.io.edit import EditError
from bomgen.io.loader import load_library, load_project
from bomgen.io.parts_edit import SfpBasis
from bomgen.io.yaml_source import read_yaml
from bomgen.models.library import DeviceType, PortGroup
from bomgen.models.substation import Equipment

EXAMPLES = Path(__file__).parents[2] / "examples"
GPS, L2, L1, GW = 6, 1, 2, 4  # the example's equipment rows


@pytest.fixture
def project(tmp_path: Path) -> Path:
    shutil.copytree(EXAMPLES, tmp_path / "jfgp2")
    return tmp_path / "jfgp2" / "project.yaml"


def substation_yaml(project: Path) -> Path:
    return project.parent / "substations" / "gis01" / "substation.yaml"


def text(project: Path) -> str:
    """The substation file with runs of spaces closed up: a rewritten flow mapping moves
    its end-of-line comment's column, which changes nothing the file says."""
    return " ".join(substation_yaml(project).read_text(encoding="utf-8").split())


def equipment(project: Path) -> tuple[Equipment, ...]:
    (target,) = load_project(project).substations
    return tuple(target.substation.equipment)


def test_an_override_is_written_on_its_row(project: Path) -> None:
    assert parts_edit.set_override(project, "gis01", GPS, "unit_power_w", "60").written

    overrides = equipment(project)[GPS].overrides
    assert overrides is not None
    assert overrides.values() == {"unit_power_w": 60}


def test_an_override_equal_to_the_library_value_is_not_written(project: Path) -> None:
    before = text(project)

    parts_edit.set_override(project, "gis01", GPS, "unit_power_w", 50)  # SEL-2488 is 50 W

    assert text(project) == before


def test_typing_the_library_value_back_removes_the_override(project: Path) -> None:
    before = text(project)
    assert parts_edit.set_override(project, "gis01", GPS, "unit_power_w", 60).written

    assert parts_edit.set_override(project, "gis01", GPS, "unit_power_w", "50").written

    assert equipment(project)[GPS].overrides is None
    assert text(project) == before


def test_removing_the_last_override_removes_the_overrides_mapping(project: Path) -> None:
    before = text(project)
    parts_edit.set_override(project, "gis01", GPS, "unit_power_w", 60)
    parts_edit.set_override(project, "gis01", GPS, "height_u", 2)

    parts_edit.set_override(project, "gis01", GPS, "unit_power_w", None)
    assert equipment(project)[GPS].overrides.values() == {"height_u": 2}  # type: ignore[union-attr]
    parts_edit.set_override(project, "gis01", GPS, "height_u", None)

    assert equipment(project)[GPS].overrides is None
    assert text(project) == before


def test_an_override_on_a_sized_switch_without_a_part_is_refused(project: Path) -> None:
    assert fields.remove_field(project, ("equipment", L1, "part_id"), substation="gis01").written

    result = parts_edit.set_override(project, "gis01", L1, "unit_power_w", 30)

    assert not result.written
    assert any("pick the switch to override its data" in i.message for i in result.issues)


def test_an_override_that_breaks_a_library_rule_is_refused_with_its_sentence(
    project: Path,
) -> None:
    result = parts_edit.set_override(project, "gis01", GPS, "supply_type", "VAC")  # 2 supplies

    assert not result.written
    assert result.issues


def test_an_unknown_override_field_is_an_edit_error(project: Path) -> None:
    with pytest.raises(EditError):
        parts_edit.set_override(project, "gis01", GPS, "colour", "red")


def test_an_sfp_choice_replaces_the_automatic_pick_for_its_speed_and_media(
    project: Path,
) -> None:
    library = load_project(project).library
    sfp = next(
        d.part_id
        for d in library.devices
        if d.category == "sfp" and any(p.speed == "1G" and p.media == "MM" for p in d.ports)
    )

    assert parts_edit.set_sfp_choice(project, "gis01", L1, "1G", "MM", sfp).written

    choices = equipment(project)[L1].sfp
    assert [(c.speed.value, c.media.value, c.part_id) for c in choices] == [("1G", "MM", sfp)]


def test_clearing_the_last_sfp_choice_removes_sfp(project: Path) -> None:
    before = text(project)
    library = load_project(project).library
    sfp = next(d.part_id for d in library.devices if d.category == "sfp")
    parts_edit.set_sfp_choice(project, "gis01", L1, "1G", "MM", sfp)

    assert parts_edit.set_sfp_choice(project, "gis01", L1, "1G", "MM", None).written

    assert text(project) == before


def test_sfp_spare_and_extra_round_trip(project: Path) -> None:
    assert parts_edit.set_sfp_count(project, "gis01", L1, "1G", "MM", "spare", 5).written
    assert parts_edit.set_sfp_count(project, "gis01", L1, "1G", "MM", "extra", 2).written

    (choice,) = equipment(project)[L1].sfp
    assert (choice.part_id, choice.spare, choice.extra) == (None, 5, 2)


def test_clearing_the_sfp_part_keeps_its_spare_and_extra(project: Path) -> None:
    sfp = next(d.part_id for d in load_project(project).library.devices if d.category == "sfp")
    parts_edit.set_sfp_choice(project, "gis01", L1, "1G", "MM", sfp)
    parts_edit.set_sfp_count(project, "gis01", L1, "1G", "MM", "extra", 2)

    assert parts_edit.set_sfp_choice(project, "gis01", L1, "1G", "MM", None).written

    (choice,) = equipment(project)[L1].sfp
    assert (choice.part_id, choice.extra) == (None, 2)


def test_clearing_the_sfp_counts_removes_sfp(project: Path) -> None:
    before = text(project)
    parts_edit.set_sfp_count(project, "gis01", L1, "1G", "MM", "spare", 0)
    parts_edit.set_sfp_count(project, "gis01", L1, "1G", "MM", "extra", 2)

    parts_edit.set_sfp_count(project, "gis01", L1, "1G", "MM", "spare", None)
    parts_edit.set_sfp_count(project, "gis01", L1, "1G", "MM", "extra", 0)

    assert text(project) == before


def test_changing_the_part_clears_its_overrides_sfp_choices_and_part_number(
    project: Path,
) -> None:
    parts_edit.set_override(project, "gis01", GW, "unit_power_w", 99)
    fields.set_field(project, ("equipment", GW, "ordering_code"), "GW-1", substation="gis01")
    other = next(
        d.part_id
        for d in load_project(project).library.devices
        if d.category == "gateway" and d.part_id != "SEL-3555-GW"
    )

    result, cleared = parts_edit.set_equipment_part(project, "gis01", GW, other)

    assert result.written
    assert cleared == ("overrides", "ordering_code")
    row = equipment(project)[GW]
    assert (row.part_id, row.overrides, row.ordering_code) == (other, None, None)


def test_picking_the_same_part_writes_nothing(project: Path) -> None:
    result, cleared = parts_edit.set_equipment_part(project, "gis01", GW, "SEL-3555-GW")

    assert (result.written, cleared) == (False, ())


def test_moving_a_row_keeps_its_id(project: Path) -> None:
    assert fields.move_item(project, ("equipment",), GPS, 0, substation="gis01").written

    ids = [e.id for e in equipment(project)]
    assert ids[0] == "gps"
    assert len(ids) == 9


def empty(project: Path) -> None:
    assert fields.remove_field(project, ("equipment",), substation="gis01").written


def test_start_parts_writes_the_picked_rows_and_the_sized_l1_together(project: Path) -> None:
    empty(project)
    rows: list[dict[str, object]] = [
        {"role": "time_server", "part_id": "SEL-2488"},
        {"role": "l2_switch", "part_id": "RST2228-L2", "redundant": True},
        {"role": "operator_ws", "part_id": ""},  # not picked: dropped
    ]

    assert parts_edit.start_parts(project, "gis01", rows).written

    found = [(e.id, e.role.value, e.part_id) for e in equipment(project)]
    assert found == [
        ("gps", "time_server", "SEL-2488"),
        ("l2", "l2_switch", "RST2228-L2"),
        ("l1", "l1_switch", None),
    ]


def test_start_parts_without_an_l2_switch_is_refused(project: Path) -> None:
    empty(project)

    with pytest.raises(EditError, match="Pick the L2 switch first"):
        parts_edit.start_parts(project, "gis01", [{"role": "time_server", "part_id": "SEL-2488"}])


def test_start_parts_on_a_substation_with_equipment_is_refused(project: Path) -> None:
    with pytest.raises(EditError, match="already has equipment"):
        parts_edit.start_parts(project, "gis01", [{"role": "l2_switch", "part_id": "RST2228-L2"}])


def test_turning_the_cable_manager_off_writes_false(project: Path) -> None:
    assert parts_edit.set_cable_manager(project, "gis01", L2, False).written

    assert equipment(project)[L2].cable_manager is False


def test_turning_it_back_to_the_category_default_removes_the_key(project: Path) -> None:
    before = text(project)
    parts_edit.set_cable_manager(project, "gis01", L2, False)

    assert parts_edit.set_cable_manager(project, "gis01", L2, True).written

    assert equipment(project)[L2].cable_manager is None
    assert text(project) == before


def test_a_gateway_gets_a_cable_manager_only_when_asked(project: Path) -> None:
    before = text(project)
    parts_edit.set_cable_manager(project, "gis01", GW, False)  # its default: nothing to write
    assert text(project) == before

    assert parts_edit.set_cable_manager(project, "gis01", GW, True).written

    assert equipment(project)[GW].cable_manager is True


def test_a_sized_l1_without_a_part_takes_the_switch_default(project: Path) -> None:
    assert fields.remove_field(project, ("equipment", L1, "part_id"), substation="gis01").written

    assert parts_edit.set_cable_manager(project, "gis01", L1, False).written

    assert equipment(project)[L1].cable_manager is False


# M31 (design note 2026-10-31, ENG-3): a new row's L2 link and own SFPs, seeded by the
# library part's category so a fresh project gets its network accessories.

FW = 5  # the example's ext-fw row (FGR-60F, two 1G SFP slots)


def started(project: Path) -> dict[str, Equipment]:
    empty(project)
    rows: list[dict[str, object]] = [
        {"role": "l2_switch", "part_id": "RST2228-L2", "redundant": True},
        {"role": "other", "part_id": "SEL-3555-GW", "redundant": True},
        {"role": "firewall", "part_id": "FGR-60F", "redundant": True},
        {"role": "time_server", "part_id": "SEL-2488"},
        {"role": "other", "part_id": "SEL-3555-RTAC"},
        {"role": "da_server", "part_id": "SEL-3355"},
        {"role": "other", "part_id": "SEL-2240"},
    ]
    assert parts_edit.start_parts(project, "gis01", rows).written
    return {e.part_id or e.id: e for e in equipment(project)}


def link(row: Equipment) -> tuple[int, str]:
    return row.l2_ports, row.l2_speed.value


def test_start_parts_seeds_each_networked_rows_l2_link_by_category(project: Path) -> None:
    rows = started(project)
    assert link(rows["SEL-3555-GW"]) == (1, "1G")
    assert link(rows["FGR-60F"]) == (1, "1G")
    assert link(rows["SEL-2488"]) == (1, "100M")
    assert link(rows["SEL-3555-RTAC"]) == (2, "1G")
    assert link(rows["SEL-3355"]) == (1, "1G")


def test_start_parts_writes_id_part_id_and_role_before_the_l2_link(project: Path) -> None:
    started(project)
    rows = read_yaml(substation_yaml(project)).data["equipment"]
    gateway = next(r for r in rows if r.get("part_id") == "SEL-3555-GW")
    keys = list(gateway)
    assert keys[:3] == ["id", "part_id", "role"]
    assert keys[-2:] == ["l2_ports", "l2_speed"]


def test_rows_without_an_l2_link_are_not_seeded(project: Path) -> None:
    rows = started(project)
    assert rows["SEL-2240"].l2_ports == 0  # I/O chassis
    assert rows["RST2228-L2"].l2_ports == 0  # the switches are sized, not linked
    assert "l2_ports" not in text(project).split("SEL-2240")[1].split("}")[0]


def test_a_firewalls_own_sfps_follow_its_sfp_slots(project: Path) -> None:
    plan = started(project)["FGR-60F"].port_plan
    assert plan is not None
    assert [(a.count, a.speed.value, a.media.value) for a in plan.downlinks] == [(2, "1G", "MM")]


def test_the_rtac_com_ports_stay_for_the_engineer_to_enter(project: Path) -> None:
    assert started(project)["SEL-3555-RTAC"].port_plan is None


def test_a_new_part_reseeds_a_link_still_at_the_old_parts_defaults(project: Path) -> None:
    rows = started(project)
    index = list(rows).index("FGR-60F")
    parts_edit.set_equipment_part(project, "gis01", index, "FGR-60F.CISCO-LOW")  # RJ45 only
    row = equipment(project)[index]
    assert (link(row), row.port_plan) == ((1, "1G"), None)


def test_a_new_part_keeps_a_link_the_engineer_changed(project: Path) -> None:
    fields.set_field(project, ("equipment", GW, "l2_ports"), 3, substation="gis01")
    other = "SEL-3555-GW.SIEMENS-LOW"
    parts_edit.set_equipment_part(project, "gis01", GW, other)
    assert equipment(project)[GW].l2_ports == 3


def test_m31_a_workstation_row_is_seeded_rj45(project: Path) -> None:
    """Q79 (a): the library's workstations list no fibre port, so no SFP on the L2 switch."""
    row = started(project)["SEL-3355"]  # the DA server
    assert (row.l2_ports, row.l2_speed.value, row.l2_media.value) == (1, "1G", "RJ45")


def test_m31_a_new_part_reseeds_a_workstations_rj45_link(project: Path) -> None:
    """The media is seeded, so a part change with the seeded link unchanged reseeds it too."""
    rows = started(project)
    index = list(rows).index("SEL-3355")
    parts_edit.set_equipment_part(project, "gis01", index, "SEL-3555-GW")
    row = equipment(project)[index]
    assert (row.l2_ports, row.l2_speed.value, row.l2_media.value) == (1, "1G", "MM")
    assert "RJ45" not in text(project)


def test_an_added_row_gets_the_defaults_for_the_fields_it_leaves_out() -> None:
    lib = load_project(EXAMPLES / "project.yaml").library
    row = {"id": "gw-2", "role": "other", "part_id": "SEL-3555-GW", "l2_speed": "100M"}
    assert parts_edit.with_link_defaults(row, lib) == {**row, "l2_ports": 1}


def test_a_firewall_with_many_sfp_slots_is_seeded_two_sfps() -> None:
    # A1, 2026-11-01: min(2, the part's SFP slots); FGR-60F.CISCO-HIGH has 10 slots.
    lib = load_project(EXAMPLES / "project.yaml").library
    seeded = parts_edit.link_defaults(lib.get("FGR-60F.CISCO-HIGH"), "firewall")
    assert seeded["port_plan"] == {"downlinks": [{"count": 2, "speed": "1G", "media": "MM"}]}


SHIPPED = EXAMPLES.parent / "data" / "library" / "psa-devices.yaml"
MC, MC_NO_PORTS = "MC-RMC41-HI-MC", "MC-RMC41-HI-MC.COMNET-LOW"  # 100M MM; no ports stated


def converter(**ports: Any) -> DeviceType:
    """The shipped RMC41 with the port list ``ports["ports"]``."""
    part = load_library(SHIPPED).get(MC)
    assert part is not None
    return part.model_copy(update={"ports": [PortGroup.model_validate(p) for p in ports["ports"]]})


def test_q109_a_media_converter_row_starts_at_its_fibre_ports_speed_and_media() -> None:
    """Q109 (a): the shipped RMC41 is 1 x 10/100TX + 1 x 100FX MM, so its link is 100M MM."""
    row = {"id": "mc", "role": "media_converter", "part_id": MC}
    seeded = parts_edit.with_link_defaults(row, load_library(SHIPPED))
    assert seeded == {**row, "l2_ports": 1, "l2_speed": "100M", "l2_media": "MM"}


def test_q109_a_converter_with_several_fibre_ports_takes_the_first() -> None:
    part = converter(
        ports=[
            {"count": 1, "speed": "100M", "media": "RJ45", "kind": "fixed"},
            {"count": 1, "speed": "1G", "media": "SM", "kind": "sfp_slot"},
            {"count": 1, "speed": "100M", "media": "MM", "kind": "fixed"},
        ]
    )
    assert parts_edit.link_defaults(part, "media_converter") == {
        "l2_ports": 1,
        "l2_speed": "1G",
        "l2_media": "SM",
    }


def test_q109_a_fibre_port_whose_speed_is_not_sized_is_passed_over() -> None:
    """ADR 0027: a 25G port is never sized for SFPs, so the link cannot take its speed."""
    part = converter(
        ports=[
            {"count": 1, "speed": "25G", "media": "SM", "kind": "fixed"},
            {"count": 1, "speed": "100M", "media": "MM", "kind": "fixed"},
        ]
    )
    assert parts_edit.link_defaults(part, "media_converter")["l2_speed"] == "100M"


@pytest.mark.parametrize(
    "ports",
    [
        [],  # no ports stated
        [{"count": 2, "speed": "100M", "media": "RJ45", "kind": "fixed"}],
        [{"count": 1, "speed": "1G", "kind": "sfp_slot"}],  # an SFP slot of no stated media
    ],
)
def test_q109_a_converter_with_no_fibre_port_keeps_the_1g_default(
    ports: list[dict[str, Any]],
) -> None:
    part = converter(ports=ports)
    assert parts_edit.link_defaults(part, "media_converter") == {"l2_ports": 1, "l2_speed": "1G"}


def test_q109_a_redbox_keeps_its_100m_default_whatever_its_ports() -> None:
    """Q109 covers the media converter; a RedBox's fibre port need not be its LAN port."""
    part = converter(ports=[{"count": 2, "speed": "1G", "media": "SM", "kind": "fixed"}])
    redbox = part.model_copy(update={"category": "redbox"})
    assert parts_edit.link_defaults(redbox, "redbox") == {"l2_ports": 1, "l2_speed": "100M"}


@pytest.fixture
def shipped(project: Path) -> Path:
    """The example project on the shipped library, which carries both RMC41 records. The
    ComNet one is written with no ports here, so these tests keep a converter that states
    none whatever the shipped library holds for it (M103 gave it its ports)."""
    library = yaml.safe_load(SHIPPED.read_text(encoding="utf-8"))
    bare = next(d for d in library["devices"] if d["part_id"] == MC_NO_PORTS)
    bare.pop("ports", None)
    bare.get("sources", {}).pop("ports", None)
    text = yaml.safe_dump(library, sort_keys=False, allow_unicode=True)
    (project.parent / "library.yaml").write_text(text, encoding="utf-8")
    return project


def add_converter(project: Path, **written: Any) -> int:
    """A media converter row added on Parts, with ``written`` over its seeded link."""
    row = parts_edit.seeded_row(project, {"id": "mc", "role": "media_converter", "part_id": MC})
    fields.insert_item(project, ("equipment",), None, {**row, **written}, substation="gis01")
    return len(equipment(project)) - 1


def mc_link(project: Path, index: int) -> tuple[int, str, str]:
    row = equipment(project)[index]
    return row.l2_ports, row.l2_speed.value, row.l2_media.value


def test_q109_a_new_part_reseeds_a_converter_link_still_on_its_default(shipped: Path) -> None:
    index = add_converter(shipped)
    assert mc_link(shipped, index) == (1, "100M", "MM")

    parts_edit.set_equipment_part(shipped, "gis01", index, MC_NO_PORTS)

    assert mc_link(shipped, index) == (1, "1G", "MM")
    assert "l2_media" not in read_yaml(substation_yaml(shipped)).data["equipment"][index]


def test_q109_a_new_part_keeps_a_converter_link_the_engineer_set(shipped: Path) -> None:
    index = add_converter(shipped, l2_media="SM")

    parts_edit.set_equipment_part(shipped, "gis01", index, MC_NO_PORTS)

    assert mc_link(shipped, index) == (1, "100M", "SM")


def test_q109_a_link_written_at_the_old_1g_default_is_kept(shipped: Path) -> None:
    """A file from before Q109 holds 1G for the RMC41: nothing rewrites a written link."""
    row = {"id": "mc", "part_id": MC, "role": "media_converter", "l2_ports": 1, "l2_speed": "1G"}
    fields.insert_item(shipped, ("equipment",), None, row, substation="gis01")
    before = substation_yaml(shipped).read_text(encoding="utf-8")

    assert mc_link(shipped, len(equipment(shipped)) - 1) == (1, "1G", "MM")
    assert substation_yaml(shipped).read_text(encoding="utf-8") == before


def test_bom_text_fields_round_trip(project: Path) -> None:
    """M59: purpose, tag, type code, first number and HWIO points are equipment fields."""
    values = {
        "purpose": "for the PCC link",
        "tag": "PSA1-GW-PCC",
        "tag_type": "PCC",
        "first_nn": 21,
        "hwio_points": 12,
    }
    for name, value in values.items():
        path = ("equipment", GW, name)
        assert fields.set_field(project, path, value, substation="gis01").written

    row = equipment(project)[GW]
    assert {name: getattr(row, name) for name in values} == values


# --- The IED schedule (plan M60, ADR 0034) ---------------------------------------------


def network(project: Path) -> dict[str, Any]:
    return dict(read_yaml(substation_yaml(project)).data["network"])


def test_first_ied_row_replaces_the_count(project: Path) -> None:
    assert parts_edit.add_ied_row(
        project, "gis01", {"bay": "E01", "name": "SEL-411L", "qty": 40}
    ).written
    net = network(project)
    assert "ied_count" not in net
    assert [dict(r) for r in net["ied_schedule"]] == [{"bay": "E01", "name": "SEL-411L", "qty": 40}]


def test_ied_fields_round_trip(project: Path) -> None:
    parts_edit.add_ied_row(project, "gis01", {"bay": "E01", "name": "P"})
    assert parts_edit.set_ied_field(project, "gis01", 0, "ports", "2x1G RJ45").written
    assert parts_edit.set_ied_field(project, "gis01", 0, "attachment", "single_b").written
    assert parts_edit.set_ied_field(project, "gis01", 0, "notes", "relay room").written
    assert parts_edit.set_ied_field(project, "gis01", 0, "notes", "").written
    (row,) = load_project(project).substations[0].substation.network.ied_schedule
    assert [(p.count, p.speed, p.media) for p in row.ports] == [(2, "1G", "RJ45")]
    assert (row.attachment, row.notes) == ("single_b", None)


def test_unreadable_ports_text_is_refused(project: Path) -> None:
    parts_edit.add_ied_row(project, "gis01", {"bay": "E01", "name": "P"})
    with pytest.raises(EditError, match="fast"):
        parts_edit.set_ied_field(project, "gis01", 0, "ports", "fast")


def test_removing_an_ied_row(project: Path) -> None:
    parts_edit.add_ied_row(project, "gis01", {"bay": "E01", "name": "P"})
    parts_edit.add_ied_row(project, "gis01", {"bay": "E02", "name": "Q"})
    assert parts_edit.remove_ied_row(project, "gis01", 0).written
    assert [r["bay"] for r in network(project)["ied_schedule"]] == ["E02"]


def test_importing_a_schedule_replaces_the_rows_and_the_count(project: Path) -> None:
    rows = [{"bay": "E01", "name": "P", "qty": 30}, {"bay": "E02", "name": "C", "qty": 8}]
    dry = parts_edit.set_ied_schedule(project, "gis01", rows, dry_run=True)
    assert dry.written
    assert network(project)["ied_count"] == 40  # a dry run writes nothing
    assert parts_edit.set_ied_schedule(project, "gis01", rows).written
    net = network(project)
    assert "ied_count" not in net
    assert [r["bay"] for r in net["ied_schedule"]] == ["E01", "E02"]


def test_a_schedule_no_l1_switch_serves_is_still_written(project: Path) -> None:
    # The Parts Result card then names what does not fit (ADR 0034).
    copper = {"bay": "E01", "name": "C", "ports": [{"speed": "1G", "media": "RJ45"}]}
    result = parts_edit.add_ied_row(project, "gis01", copper)
    assert result.written
    assert result.preview is None


# --- External links (plan M61) --------------------------------------------------------


def test_external_links_round_trip(project: Path) -> None:
    assert parts_edit.add_external_link(project, "gis01", {"name": "CCR", "count": 2}).written
    assert parts_edit.set_external_link_field(project, "gis01", 0, "media", "MM").written
    assert parts_edit.set_external_link_field(project, "gis01", 0, "through_firewall", True).written
    assert parts_edit.set_external_link_field(project, "gis01", 0, "cable_length_m", "").written
    (link,) = load_project(project).substations[0].substation.network.external_links
    assert (link.name, link.count, link.media, link.through_firewall) == ("CCR", 2, "MM", True)
    assert parts_edit.remove_external_link(project, "gis01", 0).written
    assert "external_links" not in network(project) or not network(project)["external_links"]


# --- A typed SFP quantity (plan M87, Q77 (a)) -----------------------------------------

L1_ROW = "{ id: l1, part_id: RST2228-L1-24MM, role: l1_switch, redundant: true }"
L1_SFP = (
    "{ id: l1, part_id: RST2228-L1-24MM, role: l1_switch, redundant: true,"
    " sfp: [{ speed: 1G, media: MM, spare: 5, extra: 2 }] }"
)


def test_m49_a_file_with_spare_and_extra_reads_and_writes_unchanged(project: Path) -> None:
    file = substation_yaml(project)
    file.write_text(file.read_text(encoding="utf-8").replace(L1_ROW, L1_SFP), encoding="utf-8")
    before = file.read_text(encoding="utf-8")
    (choice,) = equipment(project)[L1].sfp
    assert (choice.spare, choice.extra) == (5, 2)

    # the total the row already carries (6 links + 5 spare + 2 extra) writes the same file
    assert parts_edit.set_sfp_total(
        project, "gis01", L1, "1G", "MM", 13, basis=SfpBasis(links=6)
    ).written
    assert file.read_text(encoding="utf-8") == before
    # and a new one moves the spare only
    assert parts_edit.set_sfp_total(
        project, "gis01", L1, "1G", "MM", 20, basis=SfpBasis(links=6)
    ).written
    (choice,) = equipment(project)[L1].sfp
    assert (choice.spare, choice.extra) == (12, 2)


def test_m49_a_total_below_the_links_and_the_extra_is_refused(project: Path) -> None:
    file = substation_yaml(project)
    file.write_text(file.read_text(encoding="utf-8").replace(L1_ROW, L1_SFP), encoding="utf-8")
    before = file.read_text(encoding="utf-8")

    with pytest.raises(EditError, match=r"^Enter at least 8: the switch has 6 1G MM links"):
        parts_edit.set_sfp_total(project, "gis01", L1, "1G", "MM", 7, basis=SfpBasis(links=6))
    assert file.read_text(encoding="utf-8") == before


# --- The SFP quantity off a sized switch (plan M88, ADR 0041 (ii) (a)) -----------------

FW = 5  # the example's firewall row: 2 1G MM ports per unit, in its own port plan
FW_PLAN = "downlinks: [{ count: 2, speed: 1G, media: MM }]"


def fw_plan(project: Path) -> Any:
    return read_yaml(substation_yaml(project)).data["equipment"][FW]["port_plan"]


def with_fw_plan(project: Path, plan: str) -> None:
    file = substation_yaml(project)
    file.write_text(file.read_text(encoding="utf-8").replace(FW_PLAN, plan), encoding="utf-8")


def test_m88_a_spare_on_a_bom_row_of_several_units_is_shared_out_per_unit(
    project: Path,
) -> None:
    """The port plan is per unit, so two units on one BOM row each take half the spare."""
    two = SfpBasis(links=4, units=2, host="PSA1-EXT-FW-A01 to A02")

    assert parts_edit.set_sfp_total(project, "gis01", FW, "1G", "MM", 8, basis=two).written
    assert fw_plan(project)["downlinks"] == [{"count": 2, "speed": "1G", "media": "MM", "spare": 2}]
    with pytest.raises(EditError) as refused:
        parts_edit.set_sfp_total(project, "gis01", FW, "1G", "MM", 7, basis=two)
    assert str(refused.value) == (
        "Enter 6 or 8: PSA1-EXT-FW-A01 to A02 has 2 units, and each takes the same spare SFPs."
    )


def test_m88_the_spare_goes_on_the_first_allocation_of_its_speed_and_media(
    project: Path,
) -> None:
    with_fw_plan(
        project,
        "uplinks: [{ count: 1, speed: 1G, media: MM, spare: 4 }]\n      "
        "downlinks: [{ count: 2, speed: 1G, media: MM, spare: 1 }, "
        "{ count: 1, speed: 1G, media: SM, spare: 1 }]",
    )

    parts_edit.set_sfp_total(project, "gis01", FW, "1G", "MM", 5, basis=SfpBasis(links=3))

    plan = fw_plan(project)
    assert plan["uplinks"] == [{"count": 1, "speed": "1G", "media": "MM", "spare": 2}]
    assert plan["downlinks"] == [
        {"count": 2, "speed": "1G", "media": "MM"},
        {"count": 1, "speed": "1G", "media": "SM", "spare": 1},  # another media: untouched
    ]


def test_m88_a_port_plan_spare_takes_the_place_of_the_rows_sfp_spare(project: Path) -> None:
    """The engine lets an SFP choice's spare replace the port plan's; the total typed on a
    row with a port plan of its own is the port plan's, so the choice keeps only its part."""
    file = substation_yaml(project)
    text = file.read_text(encoding="utf-8").replace(
        "    l2_ports: 1\n    port_plan:  # per unit",
        "    l2_ports: 1\n    sfp: [{ speed: 1G, media: MM, part_id: SFP-1G-SX-MM, spare: 7 }]\n"
        "    port_plan:  # per unit",
    )
    file.write_text(text, encoding="utf-8")

    parts_edit.set_sfp_total(project, "gis01", FW, "1G", "MM", 3, basis=SfpBasis(links=2))

    (choice,) = equipment(project)[FW].sfp
    assert (choice.part_id, choice.spare) == ("SFP-1G-SX-MM", None)
    assert fw_plan(project)["downlinks"][0]["spare"] == 1
