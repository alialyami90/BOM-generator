"""The Network result, the L1 ranking and the Panels board of the desktop app (plan M10c).

The expected values are the example substation's layout golden (tests/golden/layout).
"""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from bomgen.app import api
from bomgen.app.device_preview import device_preview_page
from bomgen.app.parts import parts_page
from bomgen.cli import app as cli
from bomgen.engine.layout import l1_candidates
from bomgen.io.loader import load_substation
from bomgen.library_store.store import LibraryStore

EXAMPLES = Path(__file__).parents[3] / "examples"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3")
    return tmp_path / "workspace" / "jfgp2-pkg3" / "project.yaml"


@pytest.fixture
def substation(project: Path) -> Path:
    return project.parent / "substations" / "gis01" / "substation.yaml"


@pytest.fixture
def app(tmp_path: Path) -> api.Api:
    return api.Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )


def ok(envelope: dict[str, object]) -> Any:
    assert envelope["ok"] is True, envelope
    json.dumps(envelope)
    return envelope["data"]


def edit(file: Path, old: str, new: str) -> None:
    text = file.read_text(encoding="utf-8")
    assert old in text
    file.write_text(text.replace(old, new, 1), encoding="utf-8")


def page(app: api.Api, project: Path) -> Any:
    return ok(app.substation_layout(str(project), "gis01"))


def test_the_result_card_is_the_engines_network_plan(app: api.Api, project: Path) -> None:
    plan = page(app, project)["plan"]

    assert plan["ied_count"] == 40
    assert plan["topology"] == "star"
    assert (plan["l1_per_side"], plan["l2_per_side"], plan["l2_demand_per_side"]) == (3, 1, 8)
    assert plan["l1_usable_ports"] == 19
    assert plan["l2_usable_ports"] == 16
    assert plan["l1_part_id"] == "RST2228-L1-24MM"
    assert plan["l1_pinned"] is True  # the example names its L1 part


def test_the_result_card_names_the_library_part_not_a_derived_one(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(
        substation,
        "{ id: l1, part_id: RST2228-L1-24MM, role:",
        "{ id: l1, part_id: RST2228-L1-24MM, "
        "sfp: [{ speed: 1G, media: MM, part_id: SFP-1G-SX-MM }], role:",
    )

    plan = page(app, project)["plan"]

    assert plan["l1_part_id"] == "RST2228-L1-24MM"  # not RST2228-L1-24MM+l1 (ADR 0024)


def test_the_result_card_names_each_switch_by_make_and_model(app: api.Api, project: Path) -> None:
    """Polish N11.36: the card prints the switch as the engineer knows it, not its part id."""
    plan = page(app, project)["plan"]

    assert (plan["l1_name"], plan["l2_name"]) == ("Siemens RST-2228", "Siemens RST-2228")


def test_each_board_unit_carries_its_part_by_make_and_model(app: api.Api, project: Path) -> None:
    """Polish N11.39: the block's second line and the selection bar print this."""
    units = page(app, project)["panels"][0]["units"]

    gps = next(u for u in units if u["device"] == "gps")
    assert gps["part_name"] == "SEL SEL-2488"


def test_an_unpinned_l1_uses_the_tools_pick(app: api.Api, project: Path, substation: Path) -> None:
    edit(substation, "part_id: RST2228-L1-24MM, ", "")

    data = page(app, project)

    assert data["plan"]["l1_pinned"] is False
    assert data["plan"]["l1_part_id"] == l1_candidates(load_substation(substation))[0].ports.part_id


def test_the_board_has_the_golden_panels(app: api.Api, project: Path) -> None:
    panels = page(app, project)["panels"]

    assert [(p["id"], p["number"], p["side"], p["pair"]) for p in panels] == [
        ("psa1", 1, "A", 1),
        ("psa2", 2, "B", 1),
    ]
    first = panels[0]
    assert (first["used_u"], first["capacity_u"], first["free_u"]) == (23, 32, 9)
    assert first["cabinet_name"] == "PSA Cabinet - 001"
    devices = [u["device"] for u in first["units"]]
    assert devices[:4] == ["gps", "fopp", "l2", "l1"]  # time server on top (M21 priority)
    assert devices.count("l1") == 3
    assert first["blank_plates"] == 2  # under the gateway and the GPS (R5, backlog point 8)
    firewall = next(u for u in first["units"] if u["device"] == "ext-fw")
    assert firewall["block_u"] == 0  # DIN rail
    assert first["din_rail"] >= 1
    l2 = next(u for u in first["units"] if u["device"] == "l2")
    assert l2["cable_manager_u"] == 1
    assert l2["block_u"] == l2["height_u"] + 1
    assert {"key", "n", "part_id", "label", "pinned", "position"} <= set(l2)
    l1 = [u for u in first["units"] if u["device"] == "l1"]
    assert [(u["role"], u["n"], u["of"]) for u in l1] == [("l1_switch", n, 3) for n in (1, 2, 3)]


def test_the_board_places_each_blank_plate_where_the_engine_counts_it(
    app: api.Api, project: Path
) -> None:
    for panel in page(app, project)["panels"]:
        rack = [u for u in panel["units"] if u["block_u"]]
        # R5 as amended for backlog point 8: no plate under a cable manager or the last unit
        assert [u["plate_below_u"] for u in rack] == [
            0 if u["cable_manager_u"] or i == len(rack) - 1 else 1 for i, u in enumerate(rack)
        ]
        assert sum(u["plate_below_u"] for u in rack) == panel["blank_plates"]
        assert all(u["plate_below_u"] == 0 for u in panel["units"] if not u["block_u"])


def test_a_device_moved_by_an_override_is_pinned(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "  overrides: []", "  overrides: [{device: gps, panel: 2}]")

    panels = page(app, project)["panels"]

    gps = next(u for p in panels for u in p["units"] if u["device"] == "gps")
    assert gps["pinned"] is True
    assert next(p for p in panels if any(u is gps for u in p["units"]))["number"] == 2
    assert not any(u["pinned"] for p in panels for u in p["units"] if u["device"] != "gps")
    assert page(app, project)["overrides"] == [
        {"device": "gps", "unit": None, "side": None, "panel": 2, "position": None, "top_u": None}
    ]


def test_a_pin_where_the_layout_would_place_it_is_still_a_pin(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "  overrides: []", "  overrides: [{device: gps, panel: 1}]")

    [gps] = [u for p in page(app, project)["panels"] for u in p["units"] if u["device"] == "gps"]

    assert gps["pinned"] is True


def test_a_pinned_position_orders_the_board(app: api.Api, project: Path, substation: Path) -> None:
    edit(substation, "  overrides: []", "  overrides: [{device: gps, panel: 1, position: 1}]")

    first = page(app, project)["panels"][0]

    rack = [u for u in first["units"] if u["block_u"]]
    assert rack[0]["device"] == "gps"
    assert [u["position"] for u in rack] == list(range(1, len(rack) + 1))
    assert all(u["position"] is None for u in first["units"] if not u["block_u"])


def test_hand_written_panels_are_listed_and_the_board_is_what_the_layout_would_write(
    app: api.Api, project: Path
) -> None:
    data = page(app, project)

    # the example still feeds the annunciator from psa3, which the layout does not write
    [issue] = data["issues"]
    assert issue["subject"] == "loose_material.items[0].fed_from"
    assert issue["message"].startswith(
        'Loose material, item 1 (Ultraview NAP-K55): Fed from is "PSA'
    )
    assert data["generated"] is False
    assert [(p["id"], p["generated"]) for p in data["list"]] == [
        ("psa1", False),
        ("psa2", False),
        ("psa3", False),
        ("ws", False),
    ]
    assert data["list"][0]["sheet"] == "1"
    assert data["list"][0]["cabinet_number"] == "861-GIS01-PSA-0001"
    assert data["list"][3]["manual"] is True


def test_layout_errors_show_on_the_board(app: api.Api, project: Path, substation: Path) -> None:
    edit(substation, "  overrides: []", "  overrides: [{pair: gw, panel: [9, 10]}]")

    data = page(app, project)

    assert data["panels"]
    errors = [i for i in data["issues"] if i["level"] == "error"]
    assert any(i["subject"].startswith("gw") for i in errors)


def test_a_substation_without_equipment_has_no_network_yet(
    app: api.Api, project: Path, substation: Path
) -> None:
    text = substation.read_text(encoding="utf-8")
    start = text.index("equipment:")
    end = text.index("\nnetwork:")
    substation.write_text(text[:start] + "equipment: []\n" + text[end:], encoding="utf-8")

    data = page(app, project)

    assert data["plan"] is None
    assert data["panels"] == []
    assert data["reason"] is None


def test_a_substation_with_input_errors_gives_the_reason(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "ied_count: 40", "ied_count: lots")

    data = page(app, project)

    assert data["reason"]
    assert data["plan"] is None
    assert data["problems"]


def test_generated_panels_with_a_layout_error_still_show_the_board(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "fed_from: psa3", "fed_from: psa1")
    result = CliRunner().invoke(cli, ["layout", "--substation", str(substation), "--force"])
    assert result.exit_code == 0, result.output
    edit(substation, "  overrides: []", "  overrides: [{pair: gw, panel: [9, 10]}]")

    data = page(app, project)

    assert data["generated"] is True
    assert data["reason"] is None
    assert data["panels"]
    assert any(i["level"] == "error" for i in data["issues"])
    assert any(p["level"] == "error" for p in data["problems"])  # Build is blocked


def test_the_result_card_has_each_switch_levels_port_budget(app: api.Api, project: Path) -> None:
    plan = page(app, project)["plan"]
    l1, l2 = plan["budget"]
    # three RST2228-L1-24MM of 28 ports: 2 reserved each, 24 - 19 spare each, 40 IEDs
    assert (l1["level"], l1["ports"], l1["reserved"], l1["spare"], l1["used"]) == (
        "L1",
        84,
        6,
        15,
        40,
    )
    assert l1["free"] == 84 - 6 - 15 - 40
    assert l1["reserved_rule"] == "1 uplink and the A\u2013B interlink on each switch"
    assert l1["spare_rule"] == "20% of the device ports kept free"
    assert (l2["level"], l2["used"], l2["reserved_rule"]) == ("L2", 8, "2 uplinks on each switch")


def test_switch_counts_are_derived_values_with_their_rule(app: api.Api, project: Path) -> None:
    plan = page(app, project)["plan"]
    assert plan["l1_count"] == {
        "value": 3,
        "rule": "3: 40 IED ports per side, 19 usable on each",
        "override": None,
        "unit": None,
        "source": "engine",
    }
    assert plan["l2_count"]["rule"] == "1: 8 ports per side, 16 usable on each"


def test_a_switch_count_override_is_shown_beside_the_engines(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "  l3_uplinks_per_l2: 2\n", "  l3_uplinks_per_l2: 2\n  l1_per_side: 4\n")
    plan = page(app, project)["plan"]
    assert plan["l1_per_side"] == 4
    assert (plan["l1_count"]["value"], plan["l1_count"]["override"]) == (3, 4)


def test_a_switch_count_below_the_sizing_gives_the_reason(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "  l3_uplinks_per_l2: 2\n", "  l3_uplinks_per_l2: 2\n  l1_per_side: 2\n")
    data = page(app, project)
    assert data["plan"] is None
    # M151 (Q161): the engine's own sentence, which names the count to fix, is the detail
    assert data["reason"] == "The panel layout stopped inside the app. Nothing was changed."
    assert data["detail"] == (
        "L1 switches per side is set to 2, fewer than the 3 the sizing needs: "
        "40 IED ports per side, 19 usable on each switch"
    )


def test_a_layout_with_no_stop_has_no_detail(app: api.Api, project: Path) -> None:
    assert page(app, project)["detail"] is None


def test_r5_a_desk_part_row_offers_no_panel_or_rack_priority(
    project: Path, substation: Path, tmp_path: Path
) -> None:
    edit(
        substation,
        "\nnetwork:\n",
        "  - { id: mon, part_id: NAP-F23, role: other }\n"
        "  - { id: kbd, part_id: KEYTEK-KBM, role: other }\n\nnetwork:\n",
    )
    rows = parts_page(project, "gis01", LibraryStore(tmp_path / "libraries"))["parts"]["rows"]
    desk = {r["id"]: r["placement"] for r in rows if r["id"] in ("mon", "kbd")}
    assert desk == {"mon": None, "kbd": None}


# Design ruling 4 of M135 (M139): rows that share a label are numbered as Parts numbers
# them, and a unit of a row with several reads "(1 of 3)" (docs/ui/components.md "Names
# of rows")


def _m139_second_io_rack(substation: Path) -> None:
    row = "  - { id: hwio, part_id: SEL-2240, role: other }"
    edit(substation, row, row + "\n  - { id: hwio-2, part_id: SEL-2240, role: other }")


def _m139_units(found: Any) -> list[Any]:
    return [u for p in found["panels"] for u in p["units"]]


def test_m135_ruling_4_the_board_numbers_shared_labels_as_parts_does(
    tmp_path: Path, app: api.Api, project: Path, substation: Path
) -> None:
    _m139_second_io_rack(substation)
    rows = parts_page(project, "gis01", LibraryStore(tmp_path / "libraries"))["parts"]["rows"]
    parts = {r["id"]: r["label"] for r in rows}
    units = _m139_units(page(app, project))
    assert (parts["hwio"], parts["hwio-2"]) == ("I/O rack 1", "I/O rack 2")
    assert {u["device"]: u["row"] for u in units} == {
        u["device"]: parts[u["device"]] for u in units
    }
    names = {u["device"]: u["name"] for u in units}
    assert (names["hwio"], names["hwio-2"], names["rtac"]) == ("I/O rack 1", "I/O rack 2", "RTAC")


def test_m135_ruling_4_a_unit_of_a_row_with_several_reads_n_of_count(
    app: api.Api, project: Path
) -> None:
    """The count is per side, as the side is in the badge: "L1 switch (2 of 3)" on side A
    and on side B; a row with one unit a side adds nothing."""
    units = _m139_units(page(app, project))
    l1 = sorted((u["side"], u["n"], u["name"]) for u in units if u["device"] == "l1")
    assert l1 == [(s, n, f"L1 switch ({n} of 3)") for s in "AB" for n in (1, 2, 3)]
    assert {u["name"] for u in units if u["device"] == "l2"} == {"L2 switch"}


def test_m135_ruling_4_a_deleted_unit_does_not_renumber_the_others(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "  removed: []", "  removed: [{ device: l1, unit: 2 }]")
    units = [u for u in _m139_units(page(app, project)) if u["device"] == "l1"]
    assert sorted({(u["n"], u["of"], u["name"]) for u in units}) == [
        (1, 3, "L1 switch (1 of 3)"),
        (3, 3, "L1 switch (3 of 3)"),
    ]


# Plan M152, Q156 (3) option (a): the board marks a KVM or console at waist height as Panel
# layout does (docs/ui/components.md "Rack", "Two marks, two meanings")


def _m152_gps_as_kvm(project: Path) -> None:
    """The example's GPS clock, 1 U in panel 1, made a KVM outside its clocks' alt group."""
    head = "  - part_id: SEL-2488  # 'Panel 3' row 4: PSA3-GPS\n"
    clock = f"{head}    category: gps_clock\n    alt_group: SEL-2488  # M14 (ADR 0017)\n"
    edit(project.parent / "library.yaml", clock, f"{head}    category: kvm\n")


def _m152_marks(found: Any) -> dict[tuple[str, int, str | None], tuple[bool, bool]]:
    return {
        (u["device"], u["n"], u["side"] and u["side"].lower()): (u["waist"], u["away_from_waist"])
        for u in _m139_units(found)
    }


def test_q156_the_board_marks_a_kvm_at_waist_height(app: api.Api, project: Path) -> None:
    _m152_gps_as_kvm(project)
    marks = _m152_marks(page(app, project))
    assert marks.pop(("gps", 1, None)) == (True, False)
    assert set(marks.values()) == {(False, False)}  # no other unit is a KVM or console


def test_q156_the_board_flags_a_kvm_pinned_away_from_waist_height(
    app: api.Api, project: Path, substation: Path
) -> None:
    _m152_gps_as_kvm(project)
    edit(substation, "  overrides: []", "  overrides: [{ device: gps, panel: 1, top_u: 30 }]")
    assert _m152_marks(page(app, project))[("gps", 1, None)] == (True, True)


def test_q156_the_board_and_panel_layout_mark_waist_height_by_one_rule(
    tmp_path: Path, app: api.Api, project: Path, substation: Path
) -> None:
    _m152_gps_as_kvm(project)
    edit(substation, "  overrides: []", "  overrides: [{ device: gps, panel: 1, top_u: 30 }]")
    preview = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))
    layout = {
        (u["device"], u["n"], u["side"]): (u["waist"], u["away_from_waist"])
        for p in preview["panels"]
        for u in p["units"]
    }
    assert _m152_marks(page(app, project)) == layout


# Plan N9 (M164; docs/ui/editing.md "Racks: one component and one key map"): both screens draw
# one rack from the engine's blocks, name a unit by its BOM tag, and pin a panel and a U.


def _m164_block(panel: Any, block: Any) -> tuple[Any, ...]:
    """A block of the rack, a unit block with its device, unit number and side."""
    place = (block["kind"], block["top_u"], block["height_u"])
    if block["unit"] is None:
        return place
    unit = panel["units"][block["unit"]]
    return (*place, unit["device"], unit["n"], (unit["side"] or "").lower())


def _m164_racks(panels: list[Any]) -> list[list[tuple[Any, ...]]]:
    return [[_m164_block(p, b) for b in p["blocks"]] for p in panels]


def test_r5_the_board_and_panel_layout_draw_one_rack_from_the_engines_blocks(
    tmp_path: Path, app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "  overrides: []", "  overrides: [{ device: hwio, panel: 1, top_u: 6 }]")
    board = page(app, project)
    preview = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))

    assert _m164_racks(board["panels"]) == _m164_racks(preview["panels"])
    first = _m164_racks(board["panels"])[0]
    assert first[:3] == [
        ("unit", 32, 1, "gps", 1, ""),
        ("plate", 31, 1),
        ("unit", 30, 2, "fopp", 1, "a"),
    ]
    assert ("unit", 6, 5, "hwio", 1, "") in first  # a pin by U, drawn at its U
    assert board["waist_u"] == preview["waist_u"] == 18
    assert board["waist_height_mm"] == preview["waist_height_mm"]
    assert preview["reserved_u"] == board["reserved_u"]


def test_q135_7_each_board_unit_carries_its_bom_tag_and_top_u(
    tmp_path: Path, app: api.Api, project: Path
) -> None:
    preview = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))
    tags = {
        (u["device"], u["n"], u["side"]): (u["tag"], u["top_u"])
        for p in preview["panels"]
        for u in p["units"]
    }
    board = {
        (u["device"], u["n"], u["side"] and u["side"].lower()): (u["tag"], u["top_u"])
        for p in page(app, project)["panels"]
        for u in p["units"]
    }
    assert board == tags
    assert board[("l1", 2, "a")] == ("PSA1-L1-ESW-A12", 24)


def test_a_board_problem_names_its_panel_for_the_racks_problem_line(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(substation, "  overrides: []", "  overrides: [{ device: hwio, panel: 1, top_u: 33 }]")
    issues = page(app, project)["issues"]
    assert {i["panel"] for i in issues if "leaves the rack" in i["message"]} == {1}


def test_r7_alt_up_and_alt_down_write_what_the_engine_finds(app: api.Api, project: Path) -> None:
    steps = ok(app.rack_steps(str(project), "gis01", {"device": "l1", "n": 2, "side": "a"}))
    assert steps["up"] == [
        {"pair": "l1", "unit": 2, "panel": [1, 2], "position": None, "top_u": 26}
    ]
    assert steps["down"][-1]["top_u"] == 22
    top = ok(app.rack_steps(str(project), "gis01", {"device": "gps", "n": 1, "side": None}))
    assert top["up"] is None


def test_r7_a_step_replaces_the_units_own_pin_and_keeps_the_others(
    app: api.Api, project: Path, substation: Path
) -> None:
    edit(
        substation,
        "  overrides: []",
        "  overrides: [{ device: hwio, panel: 1, top_u: 6 }, { device: rtac, panel: 2 }]",
    )
    steps = ok(app.rack_steps(str(project), "gis01", {"device": "hwio", "n": 1, "side": None}))
    assert [o.get("device") for o in steps["up"]] == ["rtac", "hwio"]
    assert steps["up"][-1]["top_u"] == 7


def test_q135_6_a_pin_on_either_screen_writes_a_panel_and_a_u(
    app: api.Api, project: Path, substation: Path
) -> None:
    moves = [{"pair": "l1", "unit": 3, "panel": [1, 2], "position": 1}]
    reply = ok(app.pin_layout(str(project), "gis01", moves))

    assert reply["written"] is True
    assert reply["page"]["overrides"] == [
        {"pair": "l1", "unit": 3, "panel": [1, 2], "position": None, "top_u": 32}
    ]
    assert "top_u: 32" in substation.read_text(encoding="utf-8")
    l1 = next(u for u in reply["page"]["panels"][0]["units"] if u["key"] == "l1#3")
    assert (l1["pinned"], l1["top_u"]) == (True, 32)


def test_q179_the_u_a_drop_or_move_would_pin_is_the_one_pin_layout_writes(
    app: api.Api, project: Path, substation: Path
) -> None:
    """M177: the drag line and the Move… dialog name the U before anything is written."""
    before = substation.read_text(encoding="utf-8")
    first = [{"pair": "l1", "unit": 3, "panel": [1, 2], "position": 1}]
    assert ok(app.rack_place(str(project), "gis01", first)) == {"tops": [32, 32]}
    pair = [{"pair": "l1", "unit": 2, "panel": [1, 2]}]  # each side at its own U
    assert ok(app.rack_place(str(project), "gis01", pair)) == {"tops": [24, 26]}
    auto = [{"device": "hwio", "unit": 1, "panel": 1}]
    assert ok(app.rack_place(str(project), "gis01", auto)) == {"tops": [14]}
    assert ok(app.rack_place(str(project), "gis01", [])) == {"tops": []}
    assert substation.read_text(encoding="utf-8") == before


def test_q135_6_a_pin_the_layout_cannot_take_is_refused_and_nothing_is_written(
    app: api.Api, project: Path, substation: Path
) -> None:
    before = substation.read_text(encoding="utf-8")
    moves = [{"device": "hwio", "unit": 1, "panel": 1, "top_u": 40}]
    reply = ok(app.pin_layout(str(project), "gis01", moves))
    assert reply["written"] is False
    assert "leaves the rack" in reply["issues"][0]["message"]
    assert substation.read_text(encoding="utf-8") == before
