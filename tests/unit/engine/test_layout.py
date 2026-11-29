"""Panel layout: rules R5-R8 of the substations and auto-layout design (ADR 0013)."""

from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from bomgen.engine.cables import suggest_cables
from bomgen.engine.errors import EngineError
from bomgen.engine.layout import (
    Layout,
    LayoutResult,
    LayoutRules,
    PanelFill,
    Unit,
    auto_layout,
    blank_plates,
    fill,
    fill_lines,
    l1_candidates,
    landing_tops,
    layout_preview,
    layout_substation,
    next_place,
    pin_at,
    rack_blocks,
    reconcile_panels_list,
    render_panel_yaml,
    used_u,
    waist_u,
    with_layout,
)
from bomgen.engine.network import accessories, port_plan
from bomgen.engine.pipeline import build
from bomgen.engine.sizing import SizingError
from bomgen.engine.units import expand_devices
from bomgen.io.derived import derive_parts
from bomgen.io.loader import LoadedSubstation, load_substation
from bomgen.models.bom import Group, QtySum
from bomgen.models.library import Category, Media, PortSpeed, PurdueLevel
from bomgen.models.panel import Panel, PanelKind, PortAllocation, PortPlan
from bomgen.models.project import LayoutDefaults
from bomgen.models.substation import (
    DeviceMove,
    Equipment,
    EquipmentRole,
    ExternalLink,
    IedRow,
    Network,
    PairMove,
    PortNeed,
    Side,
    UnitRef,
)
from bomgen.models.substation import Layout as LayoutInputs

RULES = LayoutRules(capacity_u=32, blank_plate_u=1)
A, B, NONE = Side.A, Side.B, Side.NONE


def u(device: str, n: int, side: Side, h: int = 1, rank: int = 0, cm: int = 0) -> Unit:
    return Unit(device, n, side, part_id=device.upper(), rank=rank, height_u=h, cable_manager_u=cm)


def pair(device: str, n: int, h: int = 1, rank: int = 0, cm: int = 0) -> list[Unit]:
    return [u(device, n, A, h, rank, cm), u(device, n, B, h, rank, cm)]


def where(layout: Layout) -> dict[str, int]:
    """``device#n/side`` -> panel number."""
    return {f"{x.key}/{x.side.value}": p.number for p in layout.panels for x in p.units}


def kinds(layout: Layout) -> list[str]:
    return [issue.kind for issue in layout.issues]


def _stack(*blocks: tuple[int, int]) -> list[Unit]:
    """Units top to bottom from ``(height_u, cable_manager_u)`` pairs."""
    return [u(f"d{i}", 1, A, h, rank=i, cm=cm) for i, (h, cm) in enumerate(blocks)]


def test_r5_blank_plate_between_neighbours() -> None:
    assert used_u(_stack((1, 0), (2, 0), (1, 0)), 1) == 6
    assert used_u(_stack((1, 0)), 1) == 1
    assert used_u([], 1) == 0


def test_r5_din_rail_parts_cost_nothing() -> None:
    assert used_u(_stack((1, 0), (0, 0), (1, 0)), 1) == 3


def test_r5_cable_manager_needs_no_blank_plate_below_it() -> None:
    # switch + manager, then a device: the passive manager may touch it (Ali, M12)
    layout = fill([u("sw", 1, A, cm=1), u("gw", 1, A, rank=1)], RULES)
    assert layout.panels[0].used_u(RULES) == 3
    assert layout.panels[0].blank_plates() == 0


def test_r5_active_device_above_a_managed_switch_still_needs_a_plate() -> None:
    # gw over switch + manager: the switch's top touches the active gateway
    stack = _stack((1, 0), (1, 1))
    assert used_u(stack, 1) == 4
    assert blank_plates(stack) == 1


def test_r5_managed_blocks_stack_without_plates() -> None:
    # FOPP + manager, L2 + manager, L1 + manager, then a firewall: no plates at all
    stack = _stack((1, 1), (1, 1), (1, 1), (1, 0))
    assert used_u(stack, 1) == 7
    assert blank_plates(stack) == 0


def test_r5_din_rail_part_does_not_break_the_rule() -> None:
    # a DIN-rail part between two rack devices is not a rack neighbour
    assert blank_plates(_stack((1, 1), (0, 0), (1, 0))) == 0
    assert blank_plates(_stack((1, 0), (0, 0), (1, 0))) == 1


def test_r5_fill_stops_at_32u_and_opens_a_new_panel() -> None:
    units = [x for n in range(1, 18) for x in pair("sw", n)]  # 17 + 16 gaps = 33 > 32
    layout = fill(units, RULES)
    assert [len(p.units) for p in layout.panels] == [16, 16, 1, 1]
    assert [p.used_u(RULES) for p in layout.panels] == [31, 31, 1, 1]


def test_r5_exact_fit_stays_in_the_panel() -> None:
    units = [x for n in range(1, 12) for x in pair("io", n, h=2)]  # 22 + 10 = 32
    layout = fill(units, RULES)
    assert [p.used_u(RULES) for p in layout.panels] == [32, 32]


def test_r5_device_taller_than_capacity_is_reported() -> None:
    layout = fill([*pair("sw", 1), *pair("big", 1, h=40, rank=1), *pair("fw", 1, rank=2)], RULES)
    assert kinds(layout) == ["device-too-tall", "device-too-tall"]
    assert where(layout)["big#1/a"] == 3
    assert where(layout)["big#1/b"] == 4
    assert where(layout)["fw#1/a"] == 5  # the tall panel is full; the next unit opens a pair


def test_r6_a_units_odd_panels_b_units_even() -> None:
    units = [x for n in range(1, 21) for x in pair("sw", n)]
    layout = fill(units, RULES)
    for panel in layout.panels:
        expected = A if panel.number % 2 else B
        assert {x.side for x in panel.units} == {expected}
    for odd, even in zip(layout.panels[::2], layout.panels[1::2], strict=True):
        assert [x.key for x in odd.units] == [x.key for x in even.units]


def test_r6_lock_step_survives_a_one_sided_removal() -> None:
    units = [x for n in range(1, 17) for x in pair("sw", n)] + pair("gw", 1, rank=1)
    layout = auto_layout(units, RULES, removed=[UnitRef(device="sw", unit=3, side="b")])
    # Panel 2 has room for gw#1/b, but its partner gw#1/a does not fit in panel 1.
    assert where(layout)["gw#1/a"] == 3
    assert where(layout)["gw#1/b"] == 4


def test_r6_units_follow_group_order() -> None:
    units = [*pair("fw", 1, rank=3), *pair("l2", 1, rank=0), *pair("l1", 2, rank=1)]
    units += pair("l1", 1, rank=1)
    layout = fill(units, RULES)
    assert [x.key for x in layout.panels[0].units] == ["l2#1", "l1#1", "l1#2", "fw#1"]


def _thirteen_u_pair() -> list[Unit]:
    return [x for n in range(1, 8) for x in pair("sw", n)]  # 7 + 6 gaps = 13U each side


def test_r6_common_devices_go_to_most_free_panel() -> None:
    commons = [u("gps", 1, NONE, rank=1), u("rtac", 1, NONE, h=2, rank=2), u("io", 1, NONE, rank=3)]
    layout = fill([*_thirteen_u_pair(), *commons], RULES)
    assert where(layout)["gps#1/none"] == 1  # 19 free each: tie goes to panel 1
    assert where(layout)["rtac#1/none"] == 2  # 19 free vs 17
    assert where(layout)["io#1/none"] == 1  # 17 free vs 16


def test_r6_common_device_that_fits_nowhere_opens_a_new_pair() -> None:
    units = [x for n in range(1, 17) for x in pair("sw", n)]  # 31U each side
    layout = fill([*units, u("rtac", 1, NONE, h=2, rank=1)], RULES)
    assert where(layout)["rtac#1/none"] == 3
    assert [p.number for p in layout.panels] == [1, 2, 3]


def test_r6_only_common_devices_opens_one_pair_and_drops_empty_b() -> None:
    layout = fill([u("gps", 1, NONE)], RULES)
    assert [p.number for p in layout.panels] == [1]
    assert layout.issues == []
    spread = fill([u("gps", 1, NONE), u("io", 1, NONE, rank=1)], RULES)
    assert where(spread) == {"gps#1/none": 1, "io#1/none": 2}  # most free U


def test_r7_removed_unit_is_dropped_before_the_fill() -> None:
    commons = [u("gps", 1, NONE, rank=1), u("io", 1, NONE, rank=2)]
    kept = auto_layout([*_thirteen_u_pair(), *commons], RULES)
    assert where(kept)["io#1/none"] == 2
    dropped = auto_layout([*_thirteen_u_pair(), *commons], RULES, removed=[UnitRef(device="gps")])
    assert "gps#1/none" not in where(dropped)
    assert where(dropped)["io#1/none"] == 1


def test_r7_removal_by_side_keeps_the_partner() -> None:
    layout = auto_layout(pair("gw", 1), RULES, removed=[UnitRef(device="gw", side="a")])
    assert where(layout) == {"gw#1/b": 2}
    assert kinds(layout) == ["panel-empty"]


def test_r7_move_one_unit_to_another_panel() -> None:
    units = [*_thirteen_u_pair(), *pair("fw", 1, rank=1)]
    layout = auto_layout(units, RULES, moves=[DeviceMove(device="fw", side="a", panel=2)])
    assert where(layout)["fw#1/a"] == 2
    assert where(layout)["fw#1/b"] == 2
    assert layout.issues == []


def test_r7_move_a_pair_moves_both_sides() -> None:
    units = [*_thirteen_u_pair(), *pair("fw", 1, rank=1)]
    layout = auto_layout(units, RULES, moves=[PairMove(pair="fw", unit=1, panel=(3, 4))])
    assert (where(layout)["fw#1/a"], where(layout)["fw#1/b"]) == (3, 4)
    assert [p.number for p in layout.panels] == [1, 2, 3, 4]


def test_r7_move_without_unit_moves_every_unit() -> None:
    units = [*_thirteen_u_pair(), *pair("l1", 1, rank=1), *pair("l1", 2, rank=1)]
    layout = auto_layout(units, RULES, moves=[PairMove(pair="l1", panel=(4, 3))])
    assert {where(layout)[f"l1#{n}/a"] for n in (1, 2)} == {4}
    assert {where(layout)[f"l1#{n}/b"] for n in (1, 2)} == {3}


def test_r7_move_that_does_not_fit_is_reported_not_reflowed() -> None:
    full = [x for n in range(1, 17) for x in pair("sw", n)]  # 31U each side
    units = [*full, *pair("rtac", 1, h=2, rank=1)]
    before = where(fill(units, RULES))
    layout = auto_layout(units, RULES, moves=[DeviceMove(device="rtac", side="b", panel=2)])
    after = where(layout)
    assert after["rtac#1/b"] == 2
    assert kinds(layout) == ["move-does-not-fit"]  # panel 4 is left empty and dropped
    assert layout.issues[0].subject == "panel 2"
    assert layout.issues[0].message == (
        "Panel 2 cannot take RTAC (side B): that makes 34 U of 32 U. Pick another panel."
    )
    assert {k: v for k, v in after.items() if not k.startswith("rtac")} == {
        k: v for k, v in before.items() if not k.startswith("rtac")
    }


def test_r7_stale_override_is_reported_and_ignored() -> None:
    units = [*pair("l1", 1), *pair("l1", 2)]
    layout = auto_layout(
        units,
        RULES,
        moves=[DeviceMove(device="l1", unit=3, side="a", panel=2)],
        removed=[UnitRef(device="gw")],
    )
    assert kinds(layout) == ["stale-removal", "stale-override"]
    assert [i.message for i in layout.issues] == [
        "A deletion on the Panels board names a device this substation no longer has. "
        "Restore it on the Panels board to clear this.",
        "A pin on the Panels board names L1 (unit 3, side A), which this substation no "
        "longer has. Unpin it on the Panels board to clear this.",
    ]
    assert all(not issue.is_error for issue in layout.issues)
    assert where(layout) == where(fill(units, RULES))


def test_r7_pair_move_of_a_single_entry_is_stale() -> None:
    units = [*pair("fw", 1), u("gps", 1, NONE, rank=1)]
    layout = auto_layout(units, RULES, moves=[PairMove(pair="gps", panel=(1, 2))])
    assert kinds(layout) == ["stale-override"]
    assert layout.issues[0].message == (
        "A pin on the Panels board names GPS as an A and B pair, but this substation has no "
        "A and B units of it. Unpin it on the Panels board to clear this."
    )
    assert where(layout) == where(fill(units, RULES))


def test_r7_move_to_unknown_panel_is_reported() -> None:
    layout = auto_layout(pair("fw", 1), RULES, moves=[DeviceMove(device="fw", side="a", panel=9)])
    assert kinds(layout) == ["unknown-panel"]
    assert layout.issues[0].message == (
        "FW (side A) cannot go to panel 9: the layout has 2 panels. Pin it in one of them."
    )
    assert where(layout)["fw#1/a"] == 1


def test_r7_move_that_empties_a_panel_is_reported() -> None:
    units = [x for n in range(1, 17) for x in pair("sw", n)] + pair("fw", 1, rank=1)
    middle = auto_layout(
        [*units, *pair("gw", 1, rank=2)],
        RULES,
        moves=[PairMove(pair="fw", panel=(5, 6)), PairMove(pair="gw", panel=(5, 6))],
    )
    assert kinds(middle) == ["panel-empty", "panel-empty"]
    assert middle.issues[0].message == (
        "Panel 3 has no devices left. Move a device into it, or move the devices of the later "
        "panels down."
    )
    last = auto_layout(units, RULES, moves=[PairMove(pair="fw", panel=(1, 2))])
    assert [p.number for p in last.panels] == [1, 2]
    assert kinds(last) == ["move-does-not-fit", "move-does-not-fit"]


def test_r7_overrides_survive_a_rerun() -> None:
    units = [*_thirteen_u_pair(), *pair("fw", 1, rank=1), u("gps", 1, NONE, rank=2)]
    moves = [PairMove(pair="fw", panel=(3, 4))]
    assert auto_layout(units, RULES, moves=moves) == auto_layout(units, RULES, moves=moves)


def stack(layout: Layout, number: int) -> list[str]:
    """``device/side`` top to bottom in a panel."""
    return [f"{x.device}/{x.side.value}" for x in layout.panels[number - 1].units]


def _abc() -> list[Unit]:
    return [*pair("a", 1), *pair("b", 1, rank=1), *pair("c", 1, rank=2)]


def test_r7_position_orders_a_unit_within_its_panel() -> None:
    move = DeviceMove(device="c", side="a", panel=1, position=1)
    layout = auto_layout(_abc(), RULES, moves=[move])
    assert stack(layout, 1) == ["c/a", "a/a", "b/a"]
    assert stack(layout, 2) == ["a/b", "b/b", "c/b"]  # the B unit keeps the automatic order


def test_r7_pair_move_with_position_orders_both_sides() -> None:
    layout = auto_layout(_abc(), RULES, moves=[PairMove(pair="a", panel=(1, 2), position=2)])
    assert stack(layout, 1) == ["b/a", "a/a", "c/a"]
    assert stack(layout, 2) == ["b/b", "a/b", "c/b"]


def test_r7_position_counts_rack_devices_only() -> None:
    units = [*pair("a", 1), *pair("rail", 1, h=0, rank=1), *pair("b", 1, rank=2)]
    units += pair("c", 1, rank=3)
    move = DeviceMove(device="c", side="a", panel=1, position=2)
    rack = [x for x in stack(auto_layout(units, RULES, moves=[move]), 1) if x != "rail/a"]
    assert rack == ["a/a", "c/a", "b/a"]  # the DIN-rail part between a and b does not count


def test_r7_position_past_the_bottom_puts_it_last() -> None:
    move = DeviceMove(device="a", side="a", panel=1, position=9)
    layout = auto_layout(_abc(), RULES, moves=[move])
    assert stack(layout, 1) == ["b/a", "c/a", "a/a"]
    assert layout.issues == []


def test_r7_position_moves_a_unit_into_another_panel() -> None:
    units = [x for n in range(1, 17) for x in pair("sw", n)]  # 31U: panels 1 and 2
    units += [*pair("fw", 1, rank=1), *pair("gw", 1, rank=2)]  # panels 3 and 4
    move = DeviceMove(device="sw", unit=1, side="a", panel=3, position=1)
    layout = auto_layout(units, RULES, moves=[move])
    assert stack(layout, 3) == ["sw/a", "fw/a", "gw/a"]
    assert layout.panels[2].position(units[0]) == 1
    assert layout.panels[2].position(units[-2]) == 3


def test_r5_blank_plates_follow_the_pinned_order() -> None:
    # a switch with its manager above a firewall needs no plate; the other way round does
    units = [u("sw", 1, A, cm=1), u("fw", 1, A, rank=1)]
    assert fill(units, RULES).panels[0].used_u(RULES) == 3
    layout = auto_layout(units, RULES, moves=[DeviceMove(device="fw", panel=1, position=1)])
    assert stack(layout, 1) == ["fw/a", "sw/a"]
    assert layout.panels[0].used_u(RULES) == 4
    assert layout.panels[0].blank_plates() == 1


def test_r7_pin_to_the_automatic_place_stays_a_pin() -> None:
    units = [*pair("fw", 1), u("gps", 1, NONE, rank=1)]
    assert where(fill(units, RULES))["gps#1/none"] == 1  # the tie goes to panel 1
    pin = DeviceMove(device="gps", panel=1)
    layout = auto_layout(units, RULES, moves=[pin])
    assert where(layout) == where(fill(units, RULES))
    gps = units[-1]
    assert layout.panels[0].is_pinned(gps)
    assert not layout.panels[0].is_pinned(units[0])
    # A heavier A side would now send the GPS to panel 2; the pin holds it in panel 1.
    heavier = [*units, u("io", 1, A, h=5, rank=2)]
    assert where(fill(heavier, RULES))["gps#1/none"] == 2
    assert where(auto_layout(heavier, RULES, moves=[pin]))["gps#1/none"] == 1


def test_r7_a_later_move_without_position_drops_the_earlier_position() -> None:
    moves = [
        DeviceMove(device="c", side="a", panel=1, position=1),
        DeviceMove(device="c", side="a", panel=1),
    ]
    layout = auto_layout(_abc(), RULES, moves=moves)
    assert stack(layout, 1) == ["a/a", "b/a", "c/a"]
    assert layout.panels[0].is_pinned(_abc()[4])


def test_r8_fill_lines_count_the_gaps() -> None:
    layout = fill([u("a", 1, A), u("b", 1, A, h=2, rank=1), u("c", 1, A, rank=2)], RULES)
    assert fill_lines(layout, RULES) == ["Panel 1: 6 U / 32 U"]


# --- The substation adapter (R3, R4, R9) on the example substation ---------------------

EXAMPLE = Path(__file__).parents[3] / "examples" / "substations" / "gis01" / "substation.yaml"


@pytest.fixture(scope="module")
def example() -> LoadedSubstation:
    return load_substation(EXAMPLE)


def with_changes(loaded: LoadedSubstation, **changes: Any) -> LoadedSubstation:
    """The loaded substation with top-level ``Substation`` fields replaced."""
    return replace(loaded, substation=loaded.substation.model_copy(update=changes))


def test_a_substation_without_switches_cannot_be_laid_out(example: LoadedSubstation) -> None:
    # A blank substation reaches the layout from Device preview and Panels (audit APP-1); the
    # stop names the row as Parts does and where to add it (ADR 0045, M177).
    with pytest.raises(EngineError) as stop:
        layout_preview(with_changes(example, equipment=[]))
    assert str(stop.value) == (
        "GIS Substation has no L1 switch yet. Pick its parts on Parts and save them."
    )


def rows(panel: Panel) -> list[tuple[str, int, str | None, int | None]]:
    return [(d.part_id, d.qty, d.lan, d.first_nn) for d in panel.devices]


def test_r9_b_panels_are_written_in_full(example: LoadedSubstation) -> None:
    result = layout_substation(example)
    assert [p.id for p in result.panels] == ["psa1", "psa2"]
    first, second = result.panels
    assert all(p.generated for p in result.panels)
    assert (first.lan, second.lan) == ("A", "B")
    assert {d.lan for d in second.devices} <= {"B", None}
    assert [r[:2] for r in rows(first) if r[2]] == [r[:2] for r in rows(second) if r[2]]
    assert second.options.aux_socket_a == 10  # options_by_panel
    assert first.cabinet_number == "861-GIS01-PSA-0001"


def test_r9_l1_numbering_continues_across_panels(example: LoadedSubstation) -> None:
    many = with_changes(
        example, network=example.substation.network.model_copy(update={"ied_count": 19 * 14})
    )  # 14 L1 switches per side: they cannot all fit in panels 1 and 2
    result = layout_substation(many)
    l1 = [
        (p.number, r)
        for p in result.fills
        for r in rows(_panel_of(result, p.number))
        if r[0] == "RST2228-L1-24MM"
    ]
    in_first = next(r[1] for n, r in l1 if n == 1)
    later = next(r for n, r in l1 if n == 3)
    assert later[3] == 11 + in_first
    assert in_first + later[1] == 14


def _panel_of(result: LayoutResult, number: int) -> Panel:
    return result.panels[number - 1]


def test_r3_port_plans_sit_with_their_switches(example: LoadedSubstation) -> None:
    first, second = layout_substation(example).panels
    for panel in (first, second):
        l1 = panel.port_plans["RST2228-L1-24MM"]
        assert l1.uplinks == [PortAllocation(count=6, speed="1G", media="MM", spare=3)]
        l2 = panel.port_plans["RST2228-L2"]
        assert l2.uplinks_l3 == [PortAllocation(count=2, speed="1G", media="SM")]
        # 3 L1 links + ext-fw 1 + gw 1 + rtac 2 as 1G MM; the GPS on 100M MM
        assert l2.downlinks == [
            PortAllocation(count=7, speed="1G", media="MM"),
            PortAllocation(count=1, speed="100M", media="MM"),
        ]


def _row_plans(loaded: LoadedSubstation, result: LayoutResult) -> list[list[PortPlan | None]]:
    """Per panel, the port plan each generated row reads, as the BOM reads it."""
    return [
        [port_plan(p, r) for r in expand_devices(p, loaded.library, tagging=loaded.tagging)]
        for p in result.panels
    ]


def _sfp_total(loaded: LoadedSubstation) -> int:
    """The SFPs the BOM of ``loaded``'s generated panels orders."""
    built = build(replace(loaded, panels=tuple(layout_substation(loaded).panels)))
    return sum(
        sum(x.qty.parts) if isinstance(x.qty, QtySum) else int(x.qty)
        for panel in built.panels
        for x in panel.lines
        if x.group is Group.C and " SFP (" in f" {x.tag}"
    )


@pytest.mark.parametrize(
    ("device", "part_id"),
    [("l2", "RST2228-L1-24MM"), ("ext-esw", "RST2228-L2")],
    ids=["l1-part-on-the-l2-row", "l2-part-on-the-ext-row"],
)
def test_r3_a_row_sharing_its_switch_part_orders_only_its_own_sfps(
    example: LoadedSubstation, device: str, part_id: str
) -> None:
    """M96: two rows of one part each read their own port plan, not the two merged."""
    loaded = with_entry(example, device, part_id=part_id)
    assert _sfp_total(loaded) == _sfp_total(example) == 42


def test_r3_the_l2_row_on_the_l1_part_reads_the_l2_plan(example: LoadedSubstation) -> None:
    loaded = with_entry(example, "l2", part_id="RST2228-L1-24MM")
    for plans in _row_plans(loaded, layout_substation(loaded)):
        l2, l1 = [p for p in plans if p is not None and (p.uplinks_l3 or p.uplinks)][:2]
        assert l2.uplinks_l3 == [PortAllocation(count=2, speed="1G", media="SM")]
        assert l2.uplinks == []
        assert l1.uplinks == [PortAllocation(count=6, speed="1G", media="MM", spare=3)]
        assert l1.uplinks_l3 == []


def test_r3_two_other_rows_of_one_part_keep_their_own_port_plans(
    example: LoadedSubstation,
) -> None:
    # the gateway on the RTAC part: only the rtac row has 6 serial ports
    loaded = with_entry(example, "gw", part_id="SEL-3555-RTAC")
    second = _row_plans(loaded, layout_substation(loaded))[1]
    assert sum(p.serial_ports for p in second if p is not None) == 6


def test_r3_a_unit_moved_to_the_other_sides_panel_reads_its_own_plan(
    example: LoadedSubstation,
) -> None:
    # L1 B unit 1 moved into panel 1: two L1 rows of one part there
    moved = LayoutInputs(overrides=[DeviceMove(device="l1", unit=1, side="b", panel=1)])
    result = layout_preview(example, moved)
    first = _row_plans(example, result)[0]
    uplinks = [a for p in first if p is not None for a in p.uplinks]
    assert sum(a.count for a in uplinks) == 4 * 2  # 2 reserved ports on each of 4 units
    assert sum(a.spare for a in uplinks) == 3 * 2  # 3 spare per side's L1 row


def test_r3_the_l2_row_suggests_its_cords_when_the_ext_row_shares_its_part(
    example: LoadedSubstation,
) -> None:
    loaded = with_entry(example, "ext-esw", part_id="RST2228-L2")
    generated = replace(loaded, panels=tuple(layout_substation(loaded).panels))
    rows = suggest_cables(generated).rows
    uplinks = [(x.from_tag, x.qty) for x in rows if x.rule == "L2 uplinks to L3"]
    assert uplinks == [("PSA1-L2-ESW-A01", 2), ("PSA2-L2-ESW-B01", 2)]


def test_r3_a_first_number_the_rows_cannot_take_is_left_to_the_build(
    example: LoadedSubstation,
) -> None:
    # the layout tags its rows to key their port plans; the BOM reports the bad number
    loaded = with_entry(example, "l1", first_nn=1)  # L1 numbers start at 11
    assert layout_preview(loaded).panels
    with pytest.raises(EngineError, match="below 11"):
        build(replace(loaded, panels=tuple(layout_substation(loaded).panels)))


def test_r4_generated_files_never_mention_ieds(example: LoadedSubstation) -> None:
    odd = with_changes(
        example, network=example.substation.network.model_copy(update={"ied_count": 37})
    )
    result = layout_substation(odd)
    for panel in result.panels:
        text = render_panel_yaml(panel).lower()
        assert "37" not in text
        assert "ied" not in text
    assert result.report.lines()[0] == "IED count: 37"


def test_r9_rendered_yaml_loads_back_as_the_same_panel(example: LoadedSubstation) -> None:
    for panel in layout_substation(example).panels:
        assert Panel.model_validate(yaml.safe_load(render_panel_yaml(panel))) == panel


def test_r7_manual_panels_are_left_alone(example: LoadedSubstation) -> None:
    result = layout_substation(example)
    assert "ws" not in {p.id for p in result.panels}
    assert "ws" in example.manual_panel_ids


def test_r7_pinned_position_survives_a_rebuild(example: LoadedSubstation) -> None:
    pin = LayoutInputs(overrides=[DeviceMove(device="gps", panel=1, position=1)])
    first = layout_preview(example, pin)
    assert first.fills[0].units[0].device == "gps"
    # More IEDs give more L1 switches; the GPS stays on top of panel 1.
    network = example.substation.network.model_copy(update={"ied_count": 60})
    bigger = with_changes(example, network=network)
    again = layout_preview(bigger, pin)
    assert again.plan.l1_per_side > first.plan.l1_per_side
    assert again.fills[0].units[0].device == "gps"
    assert again.fills[0].is_pinned(again.fills[0].units[0])


def test_r7_preview_overrides_replace_the_files_overrides(example: LoadedSubstation) -> None:
    inputs = LayoutInputs(overrides=[PairMove(pair="gw", panel=(3, 4))])
    result = layout_preview(example, inputs)
    assert [p.id for p in result.panels] == ["psa1", "psa2", "psa3", "psa4"]
    assert rows(result.panels[2]) == [("SEL-3555-GW", 1, "A", None)]
    assert example.substation.layout.overrides == []


def _l2_downlinks(result: LayoutResult, number: int) -> list[PortAllocation]:
    return _panel_of(result, number).port_plans["RST2228-L2"].downlinks


def test_r7_removed_units_free_their_l2_ports(example: LoadedSubstation) -> None:
    result = layout_preview(example, LayoutInputs(removed=[UnitRef(device="gw")]))
    assert result.plan.l2_demand_per_side == 7
    for number in (1, 2):  # 3 L1 links + ext-fw 1 + rtac 2; no gateway SFP
        assert _l2_downlinks(result, number)[0] == PortAllocation(count=6, speed="1G", media="MM")
    assert "7 of 16 usable ports" in result.report.port_lines[1]


def test_r7_removed_l1_switch_is_a_port_capacity_error(example: LoadedSubstation) -> None:
    removed = [UnitRef(device="l1", unit=3, side="a")]
    result = layout_preview(example, LayoutInputs(removed=removed))
    assert [(i.kind, i.subject) for i in result.report.issues if i.is_error][:1] == [
        ("port-capacity", "side A L1")
    ]
    ports = 2 * result.plan.l1_usable_ports
    assert result.report.issues[0].message == (
        f"Side A has 2 L1 switches with {ports} IED ports, too few for the IEDs. "
        "Restore a deleted L1 switch on the Panels board."
    )
    assert _l2_downlinks(result, 1)[0].count == 6  # side A: 2 L1 links + 4
    assert _l2_downlinks(result, 2)[0].count == 7  # side B keeps its 3 L1 switches


def test_r7_removed_l2_switch_is_a_port_capacity_error(example: LoadedSubstation) -> None:
    removed = [UnitRef(device="l2", side="b")]
    result = layout_preview(example, LayoutInputs(removed=removed))
    issue = next(i for i in result.report.issues if i.kind == "port-capacity")
    assert issue.subject == "side B L2"
    assert issue.is_error
    assert issue.message.startswith("Side B needs ")
    assert issue.message.endswith(
        " L2 ports and its L2 switches have 0. Restore a deleted L2 switch on the Panels board."
    )


def test_r1_tool_picks_the_l1_model_unless_pinned(example: LoadedSubstation) -> None:
    equipment = [
        e.model_copy(update={"part_id": None}) if e.role is EquipmentRole.L1_SWITCH else e
        for e in example.substation.equipment
    ]
    result = layout_substation(with_changes(example, equipment=equipment))
    assert result.plan.l1_part_id == "RST2228-L1-24MM"
    l1_switches = [
        d.part_id
        for d in example.library.devices
        if d.category is Category.NETWORK_SWITCH and d.purdue_level is PurdueLevel.L1
    ]
    candidates = [c.ports.part_id for c in result.l1_candidates]
    assert candidates[0] == "RST2228-L1-24MM"
    assert sorted(candidates) == sorted(l1_switches)


def test_r5_missing_height_is_reported(example: LoadedSubstation) -> None:
    devices = [
        d.model_copy(update={"height_u": None}) if d.part_id == "SEL-2488" else d
        for d in example.library.devices
    ]
    library = example.library.model_copy(update={"devices": devices})
    result = layout_substation(replace(example, library=library))
    issue = next(i for i in result.report.issues if i.kind == "missing-height")
    assert issue.message == (
        "SEL SEL-2488 has no height in the library, so the layout gives it no rack space. "
        "Set its Height in the Library."
    )
    assert result.report.has_errors


def with_desk_rows(loaded: LoadedSubstation, monitor: str, keyboard: str) -> LoadedSubstation:
    """The example with a monitor and a keyboard row, as Parts > Add a device writes them."""
    desk = [
        Equipment(id="mon", part_id=monitor, role=EquipmentRole.OTHER),
        Equipment(id="kbd", part_id=keyboard, role=EquipmentRole.OTHER),
    ]
    return with_changes(loaded, equipment=[*loaded.substation.equipment, *desk])


def test_r5_desk_parts_stay_out_of_the_generated_panels(example: LoadedSubstation) -> None:
    # M94, Q81 (a): a monitor or keyboard sits on the workstation desk, not in a PSA cabinet
    before = layout_preview(example)
    result = layout_preview(with_desk_rows(example, "NAP-F23", "KEYTEK-KBM"))

    assert [x.device for f in result.fills for x in f.units if x.device in ("mon", "kbd")] == []
    parts = {d.part_id for p in result.panels for d in p.devices}
    assert parts.isdisjoint({"NAP-F23", "KEYTEK-KBM"})
    assert result.report.fill_lines == before.report.fill_lines  # psa1 23U, psa2 19U
    # the hand-written ws console lists both parts, so the BOM has them: no warning
    assert [i for i in result.report.issues if i.kind == "desk-part"] == []


def test_r5_a_desk_part_no_manual_panel_lists_is_a_warning(example: LoadedSubstation) -> None:
    loaded = with_desk_rows(example, "NAP-F23.ADVANTECH-LOW", "KEYTEK-KBM.IKEY-LOW")

    issues = [i for i in layout_preview(loaded).report.issues if i.kind == "desk-part"]

    assert [(i.subject, i.is_error) for i in issues] == [("mon", False), ("kbd", False)]
    monitor = loaded.library.get("NAP-F23.ADVANTECH-LOW")
    assert monitor is not None
    assert issues[0].message == (
        f"{monitor.make} {monitor.model} sits on the workstation desk, so no generated panel "
        "takes it. Add it to the console panel's devices to have it in the BOM."
    )


def test_r9_build_keeps_hand_written_panels(example: LoadedSubstation) -> None:
    assert with_layout(example) == (example, None)


def test_r9_build_lays_out_generated_panels_again(example: LoadedSubstation) -> None:
    owned = replace(
        example,
        panels=tuple(
            p.model_copy(update={"generated": True}) if p.id == "psa1" else p
            for p in example.panels
        ),
    )
    rebuilt, report = with_layout(owned)
    assert [p.id for p in rebuilt.panels] == ["psa1", "psa2", "ws"]
    assert report is not None
    assert report.lines()[0] == "IED count: 40"
    # psa2 and psa3 are hand-written but listed in panels: the layout says it replaced them
    replaced = [(i.subject, i.is_error) for i in report.issues if i.kind == "replaced-panel"]
    assert replaced == [("psa2", False), ("psa3", False)]
    assert next(i for i in report.issues if i.kind == "replaced-panel").message == (
        "PSA Cabinet - 002 is hand-written and also listed to be laid out. Keep it "
        "hand-written, or let the layout write it."
    )


SUBSTATION_YAML = """\
substation:
  id: s1
panels:  # the layout rewrites these
  - panels/psa1.yaml  # first
  - panels/old.yaml

manual_panels:
  - panels/ws.yaml
"""


def test_r9_panels_list_is_rewritten_with_its_comments() -> None:
    text = reconcile_panels_list(SUBSTATION_YAML, ["panels/psa1.yaml", "panels/psa2.yaml"])
    assert text == SUBSTATION_YAML.replace(
        "  - panels/psa1.yaml  # first\n  - panels/old.yaml\n",
        "  - panels/psa1.yaml\n  - panels/psa2.yaml\n",
    )


def test_r9_panels_flow_list_and_missing_list_become_block_lists() -> None:
    flow = "substation: {id: s1}\npanels: [a.yaml]\nlayout: {}\n"
    assert reconcile_panels_list(flow, ["b.yaml"]) == (
        "substation: {id: s1}\npanels:\n  - b.yaml\nlayout: {}\n"
    )
    flush = "panels:\n- a.yaml\n- c.yaml\nlayout: {}\n"
    assert reconcile_panels_list(flush, ["b.yaml"]) == "panels:\n- b.yaml\nlayout: {}\n"
    assert reconcile_panels_list("substation: {id: s1}", ["b.yaml"]) == (
        "substation: {id: s1}\npanels:\n  - b.yaml\n"
    )


def test_r9_loose_material_on_a_panel_the_layout_drops_is_reported(
    example: LoadedSubstation,
) -> None:
    result = layout_substation(example)  # the example feeds the annunciator from psa3
    issue = next(i for i in result.report.issues if i.kind == "missing-panel")
    assert issue.subject == "loose_material.items[0].fed_from"
    assert issue.is_error


def test_r9_a_loose_item_on_a_dropped_panel_is_named_with_its_field_and_the_panels(
    example: LoadedSubstation,
) -> None:
    """Polish N11.15: the item by its place and make and model, the field by its label, the
    panels by their names; no list path and no panel id."""
    issue = next(i for i in layout_substation(example).report.issues if i.kind == "missing-panel")
    assert issue.message == (
        'Loose material, item 1 (Ultraview NAP-K55): Fed from is "PSA Cabinet - 003", which '
        "the layout does not write. Pick one of PSA Cabinet - 001, PSA Cabinet - 002, WS Console."
    )


def test_r9_a_loose_item_fed_from_no_panel_at_all_names_the_value_as_typed(
    example: LoadedSubstation,
) -> None:
    loose = example.substation.loose_material
    assert loose is not None
    items = [loose.items[0].model_copy(update={"fed_from": "psa9"}), *loose.items[1:]]
    loaded = with_changes(example, loose_material=loose.model_copy(update={"items": items}))
    issue = next(i for i in layout_substation(loaded).report.issues if i.kind == "missing-panel")
    assert issue.message.startswith(
        'Loose material, item 1 (Ultraview NAP-K55): Fed from is "psa9", which the layout'
    )


def test_r7_a_stale_pin_or_deletion_names_the_device_as_parts_does(
    example: LoadedSubstation,
) -> None:
    """Polish N11.15: no unit key, no ``layout.`` path; the row's label (plan M146)."""
    inputs = LayoutInputs(
        removed=[UnitRef(device="gps", unit=2)],
        overrides=[DeviceMove(device="gone", panel=1)],
    )
    issues = layout_preview(example, inputs).report.issues
    assert [i.message for i in issues if i.kind.startswith("stale-")] == [
        "A deletion on the Panels board names Time server clock (unit 2), which this substation "
        "no longer has. Restore it on the Panels board to clear this.",
        "A pin on the Panels board names a device this substation no longer has. Unpin it on "
        "the Panels board to clear this.",
    ]


def test_r7_a_move_that_does_not_fit_names_the_panel_by_its_name(
    example: LoadedSubstation,
) -> None:
    tall = with_entry(example, "rtac", overrides={"height_u": 20})
    move = DeviceMove(device="rtac", panel=1)
    issue = next(
        i
        for i in layout_preview(tall, LayoutInputs(overrides=[move])).report.issues
        if i.kind == "move-does-not-fit"
    )
    assert issue.message.startswith("PSA Cabinet - 001 cannot take RTAC:")  # M146
    assert issue.message.endswith(" U of 32 U. Pick another panel.")


def test_r5_to_r9_layout_sentences_print_no_keys(example: LoadedSubstation) -> None:
    """Polish N11.15: the sentences the screens show carry no unit key, YAML key or path."""
    inputs = LayoutInputs(
        removed=[UnitRef(device="gone"), UnitRef(device="l2", side="b")],
        overrides=[DeviceMove(device="l1", unit=9, side="a", panel=1)],
        max_panels=1,
    )
    issues = layout_preview(example, inputs).report.issues
    assert len({i.kind for i in issues}) >= 4
    for issue in issues:
        for key in ("#", "layout.", "manual_panels", "loose_material", "panel_hint", "psa"):
            assert key not in issue.message, (key, issue.message)


def with_entry(loaded: LoadedSubstation, device: str, **fields: Any) -> LoadedSubstation:
    """The example with equipment ``device`` changed and its derived part in the library."""
    equipment = [
        e.model_validate({**e.model_dump(exclude_unset=True), **fields}) if e.id == device else e
        for e in loaded.substation.equipment
    ]
    substation = loaded.substation.model_copy(update={"equipment": equipment})
    library, problems = derive_parts(loaded.library, substation)
    assert problems == []
    return replace(loaded, substation=substation, library=library)


def test_override_height_moves_the_layout(example: LoadedSubstation) -> None:
    result = layout_preview(with_entry(example, "gw", overrides={"height_u": 10}))
    gw = [x for fill in result.fills for x in fill.units if x.device == "gw"]
    assert {x.height_u for x in gw} == {10}
    gw_rows = [d for p in result.panels for d in p.devices if d.part_id.startswith("SEL-3555-GW")]
    assert {d.part_id for d in gw_rows} == {"SEL-3555-GW+gw"}


def test_l1_ranking_ignores_derived_parts(example: LoadedSubstation) -> None:
    candidates = l1_candidates(with_entry(example, "l1", ordering_code="L1-CODE"))
    assert candidates
    assert not [c for c in candidates if "+" in c.ports.part_id]


def test_an_l1_override_applies_to_the_sized_switch(example: LoadedSubstation) -> None:
    result = layout_preview(with_entry(example, "l1", overrides={"unit_power_w": 50}))
    l1_rows = [d.part_id for p in result.panels for d in p.devices if "L1" in d.part_id]
    assert l1_rows
    assert set(l1_rows) == {"RST2228-L1-24MM+l1"}
    assert result.plan.l1_part_id == "RST2228-L1-24MM+l1"


def test_time_server_stacks_above_network_in_a_panel() -> None:
    gw = replace(u("gw", 1, NONE, rank=0), priority=2)
    gps = replace(u("gps", 1, NONE, rank=1), priority=1)
    assert [x.device for x in PanelFill(1, [gw, gps]).stack()] == ["gps", "gw"]


def test_priority_ties_keep_equipment_order() -> None:
    late = replace(u("late", 1, NONE, rank=1), priority=2)
    early = replace(u("early", 1, NONE, rank=0), priority=2)
    assert [x.device for x in PanelFill(1, [late, early]).stack()] == ["early", "late"]


def test_priority_does_not_choose_the_panel() -> None:
    units = [*pair("sw", 1, h=20, rank=0), *pair("gps", 1, h=20, rank=1)]
    ranked = [replace(x, priority=1) if x.device == "gps" else x for x in units]
    assert where(fill(ranked, RULES)) == where(fill(units, RULES))


def test_units_carry_priority_and_waist_from_the_category(example: LoadedSubstation) -> None:
    units = {x.device: x for f in layout_preview(example).fills for x in f.units}
    assert (units["gps"].priority, units["rtac"].priority, units["l2"].priority) == (1, 4, 2)
    assert not any(x.waist for x in units.values())


WAIST_RULES = LayoutRules(capacity_u=32, blank_plate_u=1, waist_u=18)


def kvm(rank: int, device: str = "kvm", h: int = 1) -> Unit:
    return replace(u(device, 1, NONE, h=h, rank=rank), waist=True)


def tops(panel: PanelFill, rules: LayoutRules = WAIST_RULES) -> dict[str, int] | None:
    placed = panel.place(rules)
    return None if placed is None else {x.device: top for x, top in placed.items()}


def test_waist_u_from_the_project_heights() -> None:
    assert waist_u(LayoutDefaults()) == 18
    assert waist_u(LayoutDefaults(waist_height_mm=1100, rack_start_mm=100)) == 22


def test_units_stack_from_the_top_without_a_kvm() -> None:
    panel = PanelFill(1, [u("a", 1, NONE, rank=0), u("b", 1, NONE, h=2, rank=1)])
    assert tops(panel) == {"a": 32, "b": 30}


def test_kvm_bottom_sits_at_waist_height() -> None:
    panel = PanelFill(1, [replace(u("sw", 1, NONE, h=2, rank=0), priority=2), kvm(rank=1)])
    assert tops(panel) == {"sw": 32, "kvm": 18}
    assert panel.top_u(panel.units[1], WAIST_RULES) == 18


def test_units_that_do_not_fit_above_the_kvm_go_below_it() -> None:
    panel = PanelFill(1, [*(u(f"d{i:02}", 1, NONE, rank=i) for i in range(13)), kvm(rank=13)])
    assert tops(panel) == {
        **{f"d{i:02}": 32 - 2 * i for i in range(7)},
        "kvm": 18,
        **{f"d{i:02}": 16 - 2 * (i - 7) for i in range(7, 13)},
    }


def test_a_console_stacks_above_the_kvm_at_waist_height() -> None:
    panel = PanelFill(1, [kvm(rank=0), kvm(rank=1, device="console")])
    assert tops(panel) == {"kvm": 18, "console": 20}


def test_a_panel_that_overflows_below_the_kvm_does_not_fit() -> None:
    tall = [u(f"t{i}", 1, NONE, h=10, rank=i) for i in range(3)]
    panel = PanelFill(1, [*tall[:2], kvm(rank=3)])
    assert tops(panel) == {"t0": 32, "kvm": 18, "t1": 16}
    assert not panel.fits(tall[2], WAIST_RULES)
    assert PanelFill(1, [*tall, kvm(rank=3)]).place(WAIST_RULES) is None


def test_a_pinned_kvm_ignores_waist_height() -> None:
    unit = kvm(rank=1)
    panel = PanelFill(1, [u("a", 1, NONE, rank=0), unit], pins={unit: 1})
    assert tops(panel) == {"kvm": 32, "a": 30}


def test_a_unit_pinned_by_top_u_sits_there() -> None:
    pinned = u("b", 1, NONE, rank=1)
    panel = PanelFill(1, [u("a", 1, NONE, rank=0), pinned, u("c", 1, NONE, rank=2)])
    panel.fixed[pinned] = 10
    assert tops(panel) == {"a": 32, "b": 10, "c": 30}


def test_units_fill_around_a_top_u_pin() -> None:
    pinned = u("p", 1, NONE, rank=2)
    panel = PanelFill(1, [u("a", 1, NONE, rank=0), u("b", 1, NONE, rank=1), pinned])
    panel.fixed[pinned] = 30
    assert tops(panel) == {"a": 32, "p": 30, "b": 28}


def test_a_position_pin_fills_around_a_top_u_pin() -> None:
    first, fixed = u("c", 1, NONE, rank=2), u("p", 1, NONE, rank=3)
    panel = PanelFill(1, [u("a", 1, NONE, rank=0), u("b", 1, NONE, rank=1), first, fixed])
    panel.pins[first] = 1
    panel.fixed[fixed] = 32
    assert tops(panel) == {"p": 32, "c": 30, "a": 28, "b": 26}


def test_a_top_u_pin_overlapping_another_is_an_error() -> None:
    units = [*pair("gps", 1, rank=0), u("rtac", 1, NONE, h=3, rank=1)]
    moves = [
        DeviceMove(device="gps", side="a", panel=1, top_u=30),
        DeviceMove(device="rtac", panel=1, top_u=30),
    ]
    layout = auto_layout(units, RULES, moves=moves)
    assert [(i.kind, i.subject, i.message, i.is_error) for i in layout.issues] == [
        (
            "pin-overlaps",
            "panel 1",
            "GPS (side A) at U30 overlaps RTAC at U30 to U28 in Panel 1. "
            "Pin one of them elsewhere.",
            True,
        )
    ]


def test_a_top_u_pin_outside_the_rack_is_an_error() -> None:
    layout = auto_layout(
        pair("l2", 1), RULES, moves=[DeviceMove(device="l2", side="a", panel=1, top_u=33)]
    )
    assert [(i.kind, i.subject, i.message, i.is_error) for i in layout.issues] == [
        (
            "pin-outside-rack",
            "panel 1",
            "L2 (side A) pinned at U33 leaves the rack of Panel 1 (U1 to U32). "
            "Pin it inside the rack.",
            True,
        )
    ]


def test_a_kvm_pinned_by_top_u_ignores_waist_height() -> None:
    unit = kvm(rank=1)
    panel = PanelFill(1, [u("a", 1, NONE, rank=0), unit])
    panel.fixed[unit] = 25
    assert tops(panel) == {"a": 32, "kvm": 25}


def test_an_overflowing_panel_places_what_fits() -> None:
    units = [u(f"t{i}", 1, NONE, h=2, rank=i) for i in range(3)]
    placement = PanelFill(1, units).placement(LayoutRules(capacity_u=5, blank_plate_u=1))
    assert {x.device: top for x, top in placement.tops.items()} == {"t0": 5, "t1": 2}
    assert [x.device for x in placement.unplaced] == ["t2"]
    assert (placement.used_u, placement.overflow_u) == (5, 2)
    assert PanelFill(1, units).place(LayoutRules(capacity_u=5, blank_plate_u=1)) is None


def test_a_panel_too_short_for_waist_height_is_an_error() -> None:
    rules = LayoutRules(capacity_u=16, blank_plate_u=1, waist_u=18)
    layout = fill([kvm(rank=0)], rules)
    assert [(i.kind, i.subject, i.message, i.is_error) for i in layout.issues] == [
        (
            "waist-height",
            "panel 1",
            "Panel 1 has 16 U, but a KVM or console at waist height needs U18. "
            "Pin it inside the rack, or lower the Waist height on Project.",
            True,
        )
    ]
    assert layout.panels[0].top_u(layout.panels[0].units[0], rules) == 16


def test_a_taller_anchor_names_its_top_u() -> None:
    rules = LayoutRules(capacity_u=19, blank_plate_u=1, waist_u=18)
    (issue,) = fill([kvm(rank=0, h=3)], rules).issues
    assert issue.message.startswith(
        "Panel 1 has 19 U, but a KVM or console at waist height needs U18 to U20."
    )


def test_waist_height_error_reaches_the_layout_report(example: LoadedSubstation) -> None:
    base = example.library.get("SEL-3355")
    assert base is not None
    console = base.model_copy(update={"part_id": "KVM-1", "category": Category.KVM, "height_u": 1})
    library = example.library.model_copy(update={"devices": [*example.library.devices, console]})
    entry = Equipment(id="kvm", part_id="KVM-1", role="kvm")
    substation = example.substation.model_copy(
        update={"equipment": [*example.substation.equipment, entry]}
    )
    enclosure_u = example.library.catalogues.enclosure_u
    spares = example.spares.model_copy(update={"rack_u_reserved": enclosure_u - 16})
    short = replace(example, library=library, substation=substation, spares=spares)
    kinds = [i.kind for i in layout_preview(short).report.issues]
    assert "waist-height" in kinds
    issue = next(i for i in layout_preview(short).report.issues if i.kind == "waist-height")
    assert issue.message.startswith("PSA Cabinet - 00")


def test_a_switch_without_a_cable_manager_takes_no_manager_u(example: LoadedSubstation) -> None:
    result = layout_preview(with_entry(example, "l2", cable_manager=False))
    l2 = [x for f in result.fills for x in f.units if x.device == "l2"]
    assert {x.cable_manager_u for x in l2} == {0}
    l2_rows = [d for p in result.panels for d in p.devices if d.part_id == "RST2228-L2"]
    assert {d.cable_manager for d in l2_rows} == {False}


def test_a_gateway_with_a_cable_manager_takes_a_manager_u(example: LoadedSubstation) -> None:
    result = layout_preview(with_entry(example, "gw", cable_manager=True))
    gw = [x for f in result.fills for x in f.units if x.device == "gw"]
    assert {x.cable_manager_u for x in gw} == {1}


def test_generated_rows_say_whether_a_network_device_has_a_cable_manager(
    example: LoadedSubstation,
) -> None:
    rows = {d.part_id: d.cable_manager for d in layout_preview(example).panels[0].devices}
    assert (rows["RST2228-L2"], rows["FGR-60F"], rows["SEL-3555-GW"]) == (True, False, False)
    assert rows["SEL-2240"] is None  # not a network device


def test_r5_a_rack_firewall_in_a_generated_panel_counts_its_cable_manager(
    example: LoadedSubstation,
) -> None:
    result = layout_preview(with_entry(example, "ext-fw", overrides={"height_u": 1}))
    panel = result.panels[0]
    fw = next(d for d in panel.devices if d.part_id == "FGR-60F+ext-fw")
    assert fw.cable_manager is True
    library = with_entry(example, "ext-fw", overrides={"height_u": 1}).library
    rows = expand_devices(panel, library)
    (manager,) = [i for i in accessories(panel, rows, library) if i.line.tag == "Cable Manager"]
    assert manager.line.qty == 7  # FOPP, L2, 3 x L1, EXT switch and now the firewall


@pytest.mark.parametrize(
    ("role", "code"), [("operator_ws", "OWS"), ("engineering_ws", "EWS"), ("da_server", "SRV")]
)
def test_workstation_roles_write_their_type_code_on_the_row(
    example: LoadedSubstation, role: str, code: str
) -> None:
    # ADR 0030: the three workstation rows share one library part, so the role names them
    ws = Equipment(id="ws", part_id="SEL-3355", role=role)
    loaded = with_changes(example, equipment=[*example.substation.equipment, ws])
    panels = layout_preview(loaded).panels
    (row,) = [d for p in panels for d in p.devices if d.part_id == "SEL-3355"]
    assert row.tag_type == code


def test_other_roles_leave_the_row_type_code_to_the_library(example: LoadedSubstation) -> None:
    assert all(d.tag_type is None for p in layout_preview(example).panels for d in p.devices)


def test_generated_panel_takes_its_own_enclosure_and_kind(example: LoadedSubstation) -> None:
    # Plan M50: enclosure_by_panel and kind_by_panel win for their panel only.
    generated = example.substation.generated_panels
    assert generated is not None
    narrow = generated.enclosure.model_copy(update={"w_mm": 600})
    own = generated.model_copy(
        update={"enclosure_by_panel": {2: narrow}, "kind_by_panel": {2: PanelKind.CONTROL}}
    )
    first, second = layout_substation(with_changes(example, generated_panels=own)).panels
    assert (first.enclosure, first.kind) == (generated.enclosure, generated.kind)
    assert (second.enclosure.w_mm, second.kind) == (600, PanelKind.CONTROL)


def test_generated_panel_takes_its_own_notes(example: LoadedSubstation) -> None:
    # Plan M70: notes_by_panel gives one generated panel its notes; the others have none.
    generated = example.substation.generated_panels
    assert generated is not None
    own = generated.model_copy(update={"notes_by_panel": {2: "Spare rail at the top"}})
    first, second = layout_substation(with_changes(example, generated_panels=own)).panels
    assert (first.notes, second.notes) == (None, "Spare rail at the top")


def test_natural_convection_uses_own_enclosure(example: LoadedSubstation) -> None:
    # Plan M50 acceptance: panel 1 at 600 mm wide and kind control builds its own PANEL
    # row, X4-DC1 (26, no longer rounded up to 32) and natural-convection area; panel 2 keeps the
    # shared values.
    generated = example.substation.generated_panels
    assert generated is not None
    narrow = generated.enclosure.model_copy(update={"w_mm": 600})
    own = generated.model_copy(
        update={"enclosure_by_panel": {1: narrow}, "kind_by_panel": {1: PanelKind.CONTROL}}
    )
    changed = with_changes(example, generated_panels=own)
    result = build(replace(changed, panels=tuple(layout_substation(changed).panels)))
    panel = {
        b.panel_id: next(x.description for x in b.lines if x.tag == "PANEL") for b in result.panels
    }
    assert "W600" in panel["psa1"]
    assert "W800" in panel["psa2"]
    dc1 = {
        b.panel_id: next(x.qty for x in b.lines if x.tag == f"{b.panel_id.upper()}-X4-DC1")
        for b in result.panels
    }
    assert dc1 == {"psa1": 26, "psa2": 24}
    assert result.heat is not None
    assert {c.panel_id: c.natural.w_m for c in result.heat.cabinets} == {"psa1": 0.6, "psa2": 0.8}


def test_max_panels_caps_fill() -> None:
    """M62: with a cap the fill opens no panel past it; a unit that doesn't fit is an
    error naming the unit and the U short."""
    units = [x for n in range(1, 18) for x in pair("sw", n)]  # 33 U each side
    layout = fill(units, replace(RULES, max_panels=2))
    assert [p.number for p in layout.panels] == [1, 2]
    assert kinds(layout) == ["panel-limit"]
    assert layout.issues[0].subject == "sw#17"
    assert layout.issues[0].message == (
        "SW (17 of 17) does not fit in 2 panels: it is 1 U short. "
        "Raise Most panels on Parts, or remove a device."
    )


def test_r7_m135_ruling_4_a_sentence_names_a_unit_of_a_row_with_several_n_of_count() -> None:
    """Design ruling 4 of M135: "(2 of 3, side A)", not "(unit 2, side A)", which reads as
    the row's number; a unit the row no longer has keeps "unit 4"; a row with one unit a
    side adds no count."""
    units = [*pair("l1", 1), *pair("l1", 2), *pair("l1", 3), u("rtac", 1, NONE, h=2)]
    layout = auto_layout(
        units,
        RULES,
        moves=[
            DeviceMove(device="l1", unit=2, side="a", panel=9),
            DeviceMove(device="l1", unit=4, side="a", panel=1),
            DeviceMove(device="rtac", unit=1, panel=9),
        ],
    )
    assert [i.message for i in layout.issues] == [
        "L1 (2 of 3, side A) cannot go to panel 9: the layout has 2 panels. Pin it in one of them.",
        "A pin on the Panels board names L1 (unit 4, side A), which this substation no "
        "longer has. Unpin it on the Panels board to clear this.",
        "RTAC cannot go to panel 9: the layout has 2 panels. Pin it in one of them.",
    ]


def test_q156_a_layout_sentence_names_a_row_as_parts_does(example: LoadedSubstation) -> None:
    """Plan M146 (Q156 (1) option (a)): the row's label, numbered where rows share it, in
    place of make and model, so Checks and Panel layout read alike."""
    twin = Equipment(id="rtac2", part_id="SEL-3555-RTAC", role=EquipmentRole.OTHER)
    loaded = with_changes(example, equipment=[*example.substation.equipment, twin])
    moves = [
        DeviceMove(device="l1", unit=2, side="a", panel=9),
        DeviceMove(device="rtac", panel=9),
    ]
    issues = layout_preview(loaded, LayoutInputs(overrides=moves)).report.issues
    said = [i.message for i in issues if i.kind == "unknown-panel"]
    assert [s.split(":")[0] for s in said] == [
        "L1 switch (2 of 3, side A) cannot go to panel 9",
        "RTAC 1 cannot go to panel 9",
    ]


def test_max_panels_takes_a_common_device_in_the_last_panel() -> None:
    units = [x for n in range(1, 17) for x in pair("sw", n)]  # 31 U each side
    layout = fill([*units, u("rtac", 1, NONE, h=2, rank=1)], replace(RULES, max_panels=3))
    assert where(layout)["rtac#1/none"] == 3
    assert layout.issues == []


def test_max_panels_above_the_need_changes_nothing() -> None:
    units = [x for n in range(1, 18) for x in pair("sw", n)]
    assert where(fill(units, replace(RULES, max_panels=4))) == where(fill(units, RULES))


def test_max_panels_of_one_refuses_a_redundant_pair() -> None:
    layout = fill([*pair("sw", 1), u("gps", 1, NONE, rank=1)], replace(RULES, max_panels=1))
    assert where(layout) == {"gps#1/none": 1}
    assert [(i.kind, i.message) for i in layout.issues] == [
        (
            "panel-limit",
            "SW does not fit in 1 panel: an A and B pair needs a panel for each side. "
            "Set Most panels on Parts to 2 or more.",
        )
    ]


def test_max_panels_of_the_substation_reaches_the_fill(example: LoadedSubstation) -> None:
    """M62 on the example: its devices fill two panels, so a cap of 2 changes nothing,
    and a cap of 1 refuses the redundant devices by name."""
    loaded = example
    two = layout_preview(loaded, LayoutInputs(max_panels=2))
    assert [p.id for p in two.panels] == [p.id for p in layout_preview(loaded).panels]
    one = layout_preview(loaded, LayoutInputs(max_panels=1))
    assert {i.subject for i in one.report.issues if i.kind == "panel-limit"} >= {"l2#1", "fopp#1"}
    assert one.report.has_errors


def test_equipment_tag_fields_copied_to_generated_rows(example: LoadedSubstation) -> None:
    """M59: first number, type code and tag written on equipment reach the rows the
    layout writes, so the BOM tags follow them."""
    changed: dict[str, dict[str, Any]] = {
        "l1": {"first_nn": 21},
        "gw": {"tag_type": "PCC-GW"},
        "gps": {"tag": "PSA1-GPS"},
    }
    equipment = [e.model_copy(update=changed.get(e.id, {})) for e in example.substation.equipment]
    result = layout_preview(with_changes(example, equipment=equipment))
    panel = _panel_of(result, 1)
    tags = {r.instance.part_id: r.tag for r in expand_devices(panel, result_library(example))}
    assert tags[result.plan.l1_part_id] == "PSA1-L1-ESW-A21 to A23"
    assert tags["SEL-3555-GW"] == "PSA1-L2-PCC-GW-A01"
    assert tags["SEL-2488"] == "PSA1-GPS"


def result_library(loaded: LoadedSubstation) -> Any:
    return derive_parts(loaded.library, loaded.substation)[0]


def test_equipment_alarm_toggle_reaches_the_generated_rows(example: LoadedSubstation) -> None:
    # Plan M58: Equipment.alarm_on_branch_mcb is written onto the rows the layout makes.
    equipment = [
        e.model_copy(update={"alarm_on_branch_mcb": False}) if e.id == "ext-fw" else e
        for e in example.substation.equipment
    ]
    first = layout_substation(with_changes(example, equipment=equipment)).panels[0]
    fw = next(d for d in first.devices if d.part_id == "FGR-60F")
    assert fw.alarm_on_branch_mcb is False
    assert {d.alarm_on_branch_mcb for d in first.devices if d is not fw} == {None}


# --- The IED schedule (ADR 0034) ------------------------------------------------------


CISCO_L1 = "RST2228-L1-24MM.CISCO-LOW"  # 24 100M SFP slots for IEDs


def with_schedule(loaded: LoadedSubstation, *rows: IedRow) -> LoadedSubstation:
    network = loaded.substation.network.model_copy(
        update={"ied_count": 0, "ied_schedule": list(rows)}
    )
    return with_changes(loaded, network=network)


def with_l1(loaded: LoadedSubstation, part_id: str) -> LoadedSubstation:
    return with_entry(loaded, "l1", part_id=part_id)


def test_schedule_of_dual_100m_mm_lays_out_as_the_count(example: LoadedSubstation) -> None:
    scheduled = layout_preview(with_schedule(example, IedRow(bay="E01", name="P", qty=40)))
    quick = layout_preview(example)
    assert scheduled.plan == quick.plan
    assert scheduled.panels == quick.panels
    assert scheduled.report.lines() == quick.report.lines()


def test_schedule_row_landing_on_l2_adds_l2_downlinks(example: LoadedSubstation) -> None:
    sm = PortNeed(speed=PortSpeed.G1, media=Media.SM)
    loaded = with_schedule(
        example,
        IedRow(bay="E01", name="P", qty=40),
        IedRow(bay="H01", name="Merging unit", qty=2, lands_on="l2", ports=[sm]),
    )
    result = layout_preview(loaded)
    assert result.plan.l2_demand_per_side == layout_preview(example).plan.l2_demand_per_side + 2
    l2 = result.panels[0].port_plans["RST2228-L2"]
    assert PortAllocation(count=2, speed=PortSpeed.G1, media=Media.SM) in l2.downlinks


def test_scheduled_ports_on_l1_sfp_slots_are_l1_downlinks(example: LoadedSubstation) -> None:
    loaded = with_l1(with_schedule(example, IedRow(bay="E01", name="P", qty=30)), CISCO_L1)
    first, second = layout_preview(loaded).panels
    for panel in (first, second):
        l1 = panel.port_plans[CISCO_L1]
        assert l1.downlinks == [PortAllocation(count=30, speed=PortSpeed.M100, media=Media.MM)]


def test_single_attached_ieds_land_on_side_a_switches_only(example: LoadedSubstation) -> None:
    rows = (
        IedRow(bay="E01", name="P", qty=30),
        IedRow(bay="E02", name="M", qty=10, attachment="single_a"),
    )
    loaded = with_l1(with_schedule(example, *rows), CISCO_L1)
    first, second = layout_preview(loaded).panels
    assert first.port_plans[CISCO_L1].downlinks[0].count == 40
    assert second.port_plans[CISCO_L1].downlinks[0].count == 30


def test_schedule_with_a_removed_l1_switch_reports_port_capacity(
    example: LoadedSubstation,
) -> None:
    loaded = with_schedule(example, IedRow(bay="E01", name="P", qty=40))
    removed = [UnitRef(device="l1", unit=3, side="a")]
    result = layout_preview(loaded, LayoutInputs(removed=removed))
    assert [i.subject for i in result.report.issues if i.kind == "port-capacity"] == ["side A L1"]


def test_schedule_no_l1_switch_serves_names_the_speed_and_media(
    example: LoadedSubstation,
) -> None:
    copper = PortNeed(speed=PortSpeed.G1, media=Media.RJ45)
    loaded = with_schedule(example, IedRow(bay="E01", name="C", qty=8, ports=[copper]))
    with pytest.raises(SizingError, match="1G RJ45"):
        layout_preview(loaded)


# --- External links (plan M61) --------------------------------------------------------


def with_links(loaded: LoadedSubstation, *links: ExternalLink) -> LoadedSubstation:
    network = loaded.substation.network.model_copy(update={"external_links": list(links)})
    return with_changes(loaded, network=network)


def test_two_sm_links_to_the_ccr_add_two_sm_ports_on_each_l2(example: LoadedSubstation) -> None:
    result = layout_preview(with_links(example, ExternalLink(name="CCR", count=2)))
    before = layout_preview(example)
    assert result.plan.l2_demand_per_side == before.plan.l2_demand_per_side + 2
    for panel in result.panels[:2]:
        l2 = panel.port_plans["RST2228-L2"]
        assert l2.uplinks == [PortAllocation(count=2, speed=PortSpeed.G1, media=Media.SM)]


def test_a_link_landing_on_ext_is_on_the_ext_switch_port_plan(example: LoadedSubstation) -> None:
    link = ExternalLink(name="Telecom", lands_on="ext", media=Media.MM, redundant=False)
    first, second = layout_preview(with_links(example, link)).panels[:2]
    ext = first.port_plans["SEL-2730M-EXT"]
    assert PortAllocation(count=1, speed=PortSpeed.G1, media=Media.MM) in ext.uplinks
    assert not second.port_plans.get("SEL-2730M-EXT", PortPlan()).uplinks


# --- Switch-count override (plan M72, Q72) ---------------------------------------------


def with_counts(loaded: LoadedSubstation, **counts: int) -> LoadedSubstation:
    network = Network.model_validate({**loaded.substation.network.model_dump(), **counts})
    return with_changes(loaded, network=network)


def test_switch_count_override_adds_l1_and_l2_units(example: LoadedSubstation) -> None:
    before = layout_preview(example).plan
    result = layout_preview(with_counts(example, l1_per_side=before.l1_per_side + 1, l2_per_side=2))
    assert (result.plan.l1_per_side, result.plan.l2_per_side) == (before.l1_per_side + 1, 2)
    assert (result.plan.l1_needed, result.plan.l2_needed) == (before.l1_per_side, 1)
    l2_units = [u for f in result.fills for u in f.units if u.device == "l2"]
    assert len(l2_units) == 4  # two per side


def test_switch_count_override_below_the_sizing_fails(example: LoadedSubstation) -> None:
    with pytest.raises(SizingError, match="L1 switches per side is set to 1"):
        layout_preview(with_counts(example, l1_per_side=1))


# --- Steer a common device to a panel (plan M74, ADR 0013 amended) ---------------------


def hinted(device: str, hint: int, h: int = 1, rank: int = 1) -> Unit:
    return replace(u(device, 1, NONE, h, rank), panel_hint=hint)


def test_a_panel_hint_puts_a_common_unit_in_that_panel() -> None:
    layout = fill([*_thirteen_u_pair(), hinted("rtac", 2, h=2), hinted("io", 2, rank=2)], RULES)
    assert where(layout)["rtac#1/none"] == 2
    assert where(layout)["io#1/none"] == 2  # most free U would be panel 1
    assert layout.issues == []


def test_a_hinted_unit_is_not_pinned() -> None:
    layout = fill([*_thirteen_u_pair(), hinted("io", 2)], RULES)
    panel = layout.panels[1]
    assert not panel.is_pinned(next(x for x in panel.units if x.device == "io"))


def test_a_hint_that_does_not_fit_places_the_unit_as_usual_and_says_so() -> None:
    units = [x for n in range(1, 17) for x in pair("sw", n)]  # 31U each side
    layout = fill([*units, hinted("rtac", 1, h=2)], RULES)
    assert where(layout)["rtac#1/none"] == 3
    (issue,) = layout.issues
    assert (issue.kind, issue.is_error) == ("panel-hint", False)
    assert issue.message == (
        "RTAC does not fit in Panel 1, the panel set for it on Parts, so it goes in Panel 3."
    )


def test_a_hint_past_the_last_panel_places_the_unit_as_usual_and_says_so() -> None:
    layout = fill([*_thirteen_u_pair(), hinted("io", 5)], RULES)
    assert where(layout)["io#1/none"] == 1
    (issue,) = layout.issues
    assert issue.message == (
        "IO is set on Parts to go in panel 5, but the layout has 2 panels, so it goes in Panel 1."
    )


def test_panel_hint_reaches_the_units_of_a_common_row(example: LoadedSubstation) -> None:
    before = layout_preview(example)
    assert [n for n, f in enumerate(before.fills, 1) for x in f.units if x.device == "gps"] == [1]
    rows = [
        e.model_validate({**e.model_dump(exclude_unset=True), "panel_hint": 2})
        if e.id == "gps"
        else e
        for e in example.substation.equipment
    ]
    result = layout_preview(with_changes(example, equipment=rows))
    assert [n for n, f in enumerate(result.fills, 1) for x in f.units if x.device == "gps"] == [2]


def test_panel_hint_is_for_a_common_row() -> None:
    with pytest.raises(ValidationError, match="panel_hint steers a common device"):
        Equipment(id="l2", part_id="X", role=EquipmentRole.OTHER, redundant=True, panel_hint=1)


# --- Rack priority per row (plan M76) --------------------------------------------------


def with_field(loaded: LoadedSubstation, device: str, **fields: Any) -> LoadedSubstation:
    rows = [
        e.model_validate({**e.model_dump(exclude_unset=True), **fields}) if e.id == device else e
        for e in loaded.substation.equipment
    ]
    return with_changes(loaded, equipment=rows)


def test_a_rows_rack_priority_replaces_its_categorys(example: LoadedSubstation) -> None:
    before = {x.device: x.priority for f in layout_preview(example).fills for x in f.units}
    assert before["rtac"] == 4  # the rest
    result = layout_preview(with_field(example, "rtac", priority=1))
    (fill,) = [f for f in result.fills if any(x.device == "rtac" for x in f.units)]
    assert fill.stack()[0].device == "rtac"  # above the network devices (2)


def test_rack_priority_is_one_to_four() -> None:
    with pytest.raises(ValidationError):
        Equipment(id="x", part_id="X", role=EquipmentRole.OTHER, priority=5)


def test_m92_a_network_device_stacks_with_the_switches() -> None:
    """plan M92: the stack order, the loader's cable-manager rule and the Parts page read one
    definition of a network device (`io/references.py` NETWORK_DEVICES)."""
    from bomgen.engine.layout import PRIORITY
    from bomgen.io.references import NETWORK_DEVICES

    assert {c for c, p in PRIORITY.items() if p == 2} == NETWORK_DEVICES


# --- One rack for the Panels board and Panel layout (plan N9, M164) ---------------------
# docs/ui/editing.md "Racks: one component and one key map": the engine gives each panel's
# blocks, the next place Alt+Up and Alt+Down pin a unit at, and the U a pin is written at.


def _blocks(panel: PanelFill, rules: LayoutRules = RULES) -> list[tuple[str, str, int, int]]:
    return [
        (b.kind, b.unit.device if b.unit else "", b.top_u, b.height_u)
        for b in rack_blocks(panel, rules)
    ]


def test_r5_rack_blocks_draw_each_unit_its_plate_and_the_free_run() -> None:
    panel = fill(_stack((1, 0), (1, 1), (2, 0)), RULES).panels[0]
    assert _blocks(panel) == [
        ("unit", "d0", 32, 1),
        ("plate", "", 31, 1),  # under a unit that ends in its active device
        ("unit", "d1", 30, 2),  # its cable manager touches the unit below (M12)
        ("unit", "d2", 28, 2),  # the last unit: no plate under it
        ("free", "", 26, 26),
    ]


def test_r5_rack_blocks_cover_the_rack_once(example: LoadedSubstation) -> None:
    result = layout_preview(example)
    for panel in result.fills:
        blocks = rack_blocks(panel, result.rules)
        tops = [b.top_u for b in blocks]
        assert tops == sorted(tops, reverse=True)
        assert sum(b.height_u for b in blocks) == result.rules.capacity_u
        plates = sum(b.height_u for b in blocks if b.kind == "plate")
        assert plates == panel.blank_plates() * result.rules.blank_plate_u


def test_r7_rack_blocks_draw_a_top_u_pin_at_its_u_with_free_space_around_it() -> None:
    pinned = u("p", 1, NONE, rank=1)
    panel = PanelFill(1, [u("a", 1, NONE, rank=0), pinned])
    panel.fixed[pinned] = 10
    assert _blocks(panel) == [
        ("unit", "a", 32, 1),
        ("plate", "", 31, 1),
        ("free", "", 30, 20),
        ("unit", "p", 10, 1),
        ("free", "", 9, 9),
    ]


def _example_tops(loaded: LoadedSubstation, number: int) -> dict[str, int]:
    result = layout_preview(loaded)
    panel = result.fills[number - 1]
    return {f"{x.key}/{x.side.value}": t for x, t in panel.placement(result.rules).tops.items()}


def with_moves(loaded: LoadedSubstation, *moves: DeviceMove | PairMove) -> LoadedSubstation:
    layout = loaded.substation.layout.model_copy(update={"overrides": list(moves)})
    return with_changes(loaded, layout=layout)


def test_r7_alt_up_swaps_a_unit_past_the_neighbour_above(example: LoadedSubstation) -> None:
    # panel 1: L1 switch 2 (24 to 23) sits under L1 switch 1 (26 to 25), nothing between
    move = next_place(example, UnitRef(device="l1", unit=2, side="a"), up=True)
    assert move == PairMove(pair="l1", unit=2, panel=(1, 2), top_u=26)
    tops = _example_tops(with_moves(example, move), 1)
    assert (tops["l1#2/a"], tops["l1#1/a"]) == (26, 24)  # the neighbour takes its place
    assert tops["l2#1/a"] == 28  # nothing else moves


def test_r7_alt_down_swaps_a_unit_past_the_neighbour_below(example: LoadedSubstation) -> None:
    move = next_place(example, UnitRef(device="l1", unit=1, side="a"), up=False)
    assert move == PairMove(pair="l1", unit=1, panel=(1, 2), top_u=24)
    tops = _example_tops(with_moves(example, move), 1)
    assert (tops["l1#2/a"], tops["l1#1/a"]) == (26, 24)


def test_r7_alt_down_moves_the_last_unit_one_u_into_free_space(
    example: LoadedSubstation,
) -> None:
    # the I/O rack (14 to 10) is panel 1's last unit, with 9 U free under it
    move = next_place(example, UnitRef(device="hwio", unit=1), up=False)
    assert move == DeviceMove(device="hwio", unit=1, panel=1, top_u=13)


def test_r7_alt_up_from_the_top_of_the_rack_finds_no_place(example: LoadedSubstation) -> None:
    assert next_place(example, UnitRef(device="gps", unit=1), up=True) is None
    assert next_place(example, UnitRef(device="nothing", unit=1), up=True) is None


def test_r7_alt_down_finds_no_place_the_layout_refuses(example: LoadedSubstation) -> None:
    # the gateway is pinned at its U, so the external switch above cannot swap past it
    pinned = with_moves(example, PairMove(pair="gw", unit=1, panel=(1, 2), top_u=18))
    assert next_place(pinned, UnitRef(device="ext-esw", unit=1, side="a"), up=False) is None


def test_r7_a_pin_is_written_at_the_u_the_layout_gives_it(example: LoadedSubstation) -> None:
    at_top = PairMove(pair="l1", unit=3, panel=(1, 2), position=1)
    pinned = pin_at(example, [], at_top)
    tops = _example_tops(with_moves(example, at_top), 1)
    assert pinned == PairMove(pair="l1", unit=3, panel=(1, 2), top_u=tops["l1#3/a"])
    # a pin by U holds the unit where the position put it: the panel file is the same
    by_position = render_panel_yaml(layout_preview(with_moves(example, at_top)).panels[0])
    by_u = render_panel_yaml(layout_preview(with_moves(example, pinned)).panels[0])
    assert by_u == by_position


def test_r7_a_move_names_the_u_each_of_its_units_lands_at(example: LoadedSubstation) -> None:
    # M177: the Move… dialog and the board's drag line show it before anything is written
    pair = PairMove(pair="l1", unit=2, panel=(1, 2))
    assert landing_tops(example, [], pair) == [24, 26]  # side A in panel 1, side B in panel 2
    assert pin_at(example, [], pair) == pair  # no one U, so the pin keeps its place by panel
    at_top = PairMove(pair="l1", unit=2, panel=(1, 2), position=1)
    assert landing_tops(example, [], at_top) == [32, 32]
    assert landing_tops(example, [], DeviceMove(device="hwio", unit=1, panel=1)) == [14]


def test_r7_a_pin_that_already_names_its_u_is_written_as_it_is(
    example: LoadedSubstation,
) -> None:
    move = DeviceMove(device="hwio", unit=1, panel=1, top_u=9)
    assert pin_at(example, [], move) == move
    to_panel = DeviceMove(device="rtac", unit=1, panel=1)
    assert pin_at(example, [], to_panel).top_u is not None
