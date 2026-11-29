"""Group F DC distribution (spec: Derivation rules -> DC distribution (group F),
Breaker part numbers; Data model and generation order, step 7)."""

from typing import Any

import pytest
from engine_factories import device, get, library, loose, panel, powered, switch

from bomgen.engine.dc_dist import (
    DcCircuits,
    branch_sizing,
    dc_distribution,
    single_fed_loads,
)
from bomgen.engine.errors import EngineError
from bomgen.engine.items import flatten
from bomgen.engine.mcb import rating_at_least
from bomgen.engine.units import expand_devices
from bomgen.models.bom import Group
from bomgen.models.calc import BranchSizing
from bomgen.models.library import CatalogueChoice, resolve_catalogues
from bomgen.models.project import DesignConstants

PARTS = (
    switch("L2", "L2", unit_power_w=77),
    switch("L1", "L1", unit_power_w=77),
    powered("FW", "firewall", tag_type="FW", purdue_level="EXT", alarm_on_branch_mcb=True),
    powered("BIG", "rtac", tag_type="RTAC", unit_power_w=200, min_branch_mcb_a=1),
    powered("MON", "monitor", tag_type="MONITOR", tag_pattern="{prefix}-MONITOR", power_supplies=1),
    powered("ANN", "annunciator", power_supplies=1, unit_power_w=100),
    device("FOPP", "patch_panel"),
)


def build(devices: list[dict[str, Any]], change_over: bool = False, **fields: Any) -> DcCircuits:
    lib = library(*PARTS)
    p = panel(devices, **fields)
    rows = expand_devices(p, lib)
    fed = single_fed_loads(p, rows, lib, [])
    return dc_distribution(p, lib, DesignConstants(), rows, fed, change_over)


def table(circuits: DcCircuits) -> list[tuple[Any, ...]]:
    lines = flatten(circuits.items)
    assert all(line.group is Group.F for line in lines)
    return [(line.tag, line.description, line.qty, line.hwio) for line in lines]


def test_one_branch_per_supply_on_each_feed_same_n() -> None:
    circuits = build([{"part_id": "L2"}, {"part_id": "FOPP"}, {"part_id": "L1", "qty": 2}])
    assert table(circuits) == [
        ("PSA1-Q1", "6A, 2P MCB For Main DC supply-1", 1, 0),
        ("PSA1-Q1.1", "2A, 2P MCB For L2_ESW_A01 PS1", 1, 0),
        ("PSA1-Q1.2", "2A, 2P MCB For L1_ESW_A11 PS1", 1, 0),
        ("PSA1-Q1.3", "2A, 2P MCB For L1_ESW_A12 PS1", 1, 0),
        ("PSA1-Q1.4", "2A, 2P MCB For SPARE", 1, 0),
        ("PSA1-Q2", "6A, 2P MCB For Main DC supply-2", 1, 0),
        ("PSA1-Q2.1", "2A, 2P MCB For L2_ESW_A01 PS2", 1, 0),
        ("PSA1-Q2.2", "2A, 2P MCB For L1_ESW_A11 PS2", 1, 0),
        ("PSA1-Q2.3", "2A, 2P MCB For L1_ESW_A12 PS2", 1, 0),
        ("PSA1-Q2.4", "2A, 2P MCB For SPARE", 1, 0),
        (None, "DC Auxiliary Contacts (For MCB Q1, Q2)", 2, 2),
    ]
    assert circuits.branches_per_feed == 4


def test_spare_branches_per_feed_is_a_panel_input() -> None:
    circuits = build([{"part_id": "L2"}], options={"dc_spare_branches_per_feed": 3})
    tags = [row[0] for row in table(circuits)]
    assert tags[:5] == ["PSA1-Q1", "PSA1-Q1.1", "PSA1-Q1.2", "PSA1-Q1.3", "PSA1-Q1.4"]
    assert circuits.branches_per_feed == 4


def test_branch_mcb_carries_1_3_times_the_running_current() -> None:
    # Q35 (a): 1.3 x 200 W / 125 V = 2.08 A -> next catalogue size 6 A.
    rows = table(build([{"part_id": "BIG"}]))
    assert rows[1][1] == "6A, 2P MCB For RTAC PS1"


def sized(mcb: dict[str, Any] | None = None, **fields: Any) -> BranchSizing:
    part = powered("DEV", "rtac", **fields)
    return branch_sizing(
        get(library(part, mcb=mcb), "DEV"), library(part, mcb=mcb), DesignConstants()
    )


C_CURVE = {"trip_curve": "C", "magnetic_trip_multiple": 5}


def test_branch_mcb_clears_inrush_on_c_curve() -> None:
    # Q35 (b): 12 A inrush / 5 = 2.4 A -> 6 A, though 10 W needs only 0.1 A.
    sizing = sized(C_CURVE, inrush_a=12)
    assert (sizing.rating_a, sizing.set_by) == (6, ("inrush",))
    assert sizing.inrush_need_a == pytest.approx(2.4)


def test_without_an_inrush_figure_running_current_and_floor_decide() -> None:
    # Few datasheets publish inrush; condition (b) is then skipped, not a warning.
    sizing = sized(C_CURVE, unit_power_w=200)
    assert (sizing.rating_a, sizing.set_by) == (6, ("running",))
    assert (sizing.inrush_a, sizing.trip_multiple, sizing.inrush_need_a) == (None, None, None)


def test_inrush_divides_by_the_catalogues_trip_multiple() -> None:
    # A D-curve set (10 x In) clears the same 12 A inrush at 2 A.
    sizing = sized({"trip_curve": "D", "magnetic_trip_multiple": 10}, inrush_a=12)
    assert sizing.rating_a == 2


def test_trip_multiple_defaults_to_the_curves_lower_bound() -> None:
    # A C-curve set without an explicit multiple trips from 5 x In.
    assert sized({"trip_curve": "C"}, inrush_a=12).trip_multiple == 5


def test_dc_loads_use_the_sets_dc_trip_multiple() -> None:
    # The DC magnetic threshold is higher: 12 A / 7 = 1.71 A -> the 2 A floor.
    sizing = sized(C_CURVE | {"magnetic_trip_multiple_dc": 7}, inrush_a=12)
    assert (sizing.trip_multiple, sizing.rating_a) == (7, 2)


def test_inrush_shorter_than_the_minimum_duration_does_not_count() -> None:
    # A 2 ms peak is too short to trip the magnetic release (inrush_min_ms 10).
    sizing = sized(C_CURVE, inrush_a=40, inrush_ms=2)
    assert (sizing.rating_a, sizing.inrush_counted, sizing.inrush_need_a) == (2, False, None)


def test_inrush_of_the_minimum_duration_or_unknown_duration_counts() -> None:
    assert sized(C_CURVE, inrush_a=40, inrush_ms=10).rating_a == 10
    assert sized(C_CURVE, inrush_a=40).rating_a == 10


def test_inrush_minimum_duration_is_a_design_constant() -> None:
    part = powered("DEV", "rtac", inrush_a=40, inrush_ms=2)
    lib = library(part, mcb=C_CURVE)
    sizing = branch_sizing(get(lib, "DEV"), lib, DesignConstants(inrush_min_ms=1))
    assert sizing.rating_a == 10


def test_inrush_without_a_trip_curve_is_not_sized_for() -> None:
    # The catalogue gives no magnetic threshold, so (b) cannot apply; the check warns.
    sizing = sized(None, inrush_a=12)
    assert (sizing.rating_a, sizing.trip_multiple, sizing.inrush_need_a) == (2, None, None)


def ac_sized(**fields: Any) -> BranchSizing:
    """A 230 V AC unit sized against an AC set that differs from the DC set."""
    part = powered("VAC", "workstation", supply_type="VAC", voltage_v=None, power_supplies=0)
    lib = library(part | fields, mcb=C_CURVE)
    dc_set = lib.catalogues.mcb.model_copy(update={"ratings_a": [3, 20], "dc_rating_v": 250})
    lib = lib.model_copy(
        update={"catalogues": lib.catalogues.model_copy(update={"mcb_dc": dc_set})}
    )
    return branch_sizing(get(lib, "VAC"), lib, DesignConstants())


def test_an_ac_branch_is_sized_from_the_ac_catalogue() -> None:
    # 1.3 x 250 W / 230 V = 1.41 A -> 2 A in the AC set (the DC set would give 3 A).
    sizing = ac_sized(unit_power_w=250)
    assert sizing.running_a == pytest.approx(1.413, abs=0.001)
    assert sizing.rating_a == 2


def test_an_ac_branch_uses_the_ac_magnetic_multiple() -> None:
    # 40 A inrush / 5 (C curve on AC) = 8 A -> 10 A.
    sizing = ac_sized(inrush_a=40)
    assert (sizing.trip_multiple, sizing.rating_a, sizing.set_by) == (5, 10, ("inrush",))


def test_branch_mcb_floor_is_2a() -> None:
    # Q35 (c): 10 W needs 0.1 A and the catalogue has 1 A, but the floor is 2 A.
    sizing = sized(C_CURVE, min_branch_mcb_a=None)
    assert (sizing.rating_a, sizing.set_by, sizing.floor_a) == (2, ("floor",), 2)


def test_floor_is_a_design_constant() -> None:
    part = powered("DEV", "rtac")
    lib = library(part)
    sizing = branch_sizing(get(lib, "DEV"), lib, DesignConstants(min_branch_mcb_a=6))
    assert (sizing.rating_a, sizing.floor_a) == (6, 6)


def test_library_min_branch_mcb_a_no_longer_sets_the_rating() -> None:
    # The hand-typed floor is deprecated (Q35): read, reported, not used.
    sizing = sized(C_CURVE, min_branch_mcb_a=6)
    assert (sizing.rating_a, sizing.library_min_a) == (2, 6)


def test_every_condition_that_gives_the_rating_is_named() -> None:
    # 1.3 x 150 W / 125 V = 1.56 A, 8 A / 5 = 1.6 A and the 2 A floor all give 2 A.
    sizing = sized(C_CURVE, unit_power_w=150, inrush_a=8)
    assert (sizing.rating_a, sizing.set_by) == (2, ("running", "inrush", "floor"))
    assert sizing.running_a == pytest.approx(1.56)


def test_qcod_takes_the_same_rule() -> None:
    lib = library(*PARTS, powered("SF", "monitor", power_supplies=1, inrush_a=12), mcb=C_CURVE)
    p = panel([{"part_id": "L2"}, {"part_id": "SF"}])
    rows = expand_devices(p, lib)
    circuits = dc_distribution(
        p, lib, DesignConstants(), rows, single_fed_loads(p, rows, lib, []), True
    )
    assert [line.description for line in flatten(circuits.items) if "QCOD" in (line.tag or "")] == [
        "6A, 2P MCB For Monitor",
        "6A, 2P MCB For SPARE",
    ]


def test_branch_sizings_name_each_branch_mcb() -> None:
    circuits = build([{"part_id": "L2"}, {"part_id": "BIG"}], change_over=True)
    assert [(b.tag, b.rating_a, b.set_by) for b in circuits.branch_mcbs] == [
        ("PSA1-Q1.1", 2, ("floor",)),
        ("PSA1-Q1.2", 6, ("running",)),
        ("PSA1-Q2.1", 2, ("floor",)),
        ("PSA1-Q2.2", 6, ("running",)),
    ]


def test_n11_2_a_branch_mcb_names_its_load_by_make_and_model_and_the_bom_description_stays() -> (
    None
):
    """polish-v07 N11.2, Q148 (1) (a): a display field beside ``load``, which stays the BOM
    description byte for byte."""
    circuits = build([{"part_id": "L2"}, {"part_id": "MON"}], change_over=True)

    assert [(b.tag, b.load, b.make_model) for b in circuits.branch_mcbs] == [
        ("PSA1-Q1.1", "L2_ESW_A01 PS1", "Ruggedcom L2"),
        ("PSA1-Q2.1", "L2_ESW_A01 PS2", "Ruggedcom L2"),
        ("PSA1-QCOD-1", "Monitor", "Acme MON"),
    ]
    assert [r[1] for r in table(circuits) if r[0] in ("PSA1-Q1.1", "PSA1-QCOD-1")] == [
        "2A, 2P MCB For L2_ESW_A01 PS1",
        "2A, 2P MCB For Monitor",
    ]


def test_main_mcb_is_next_size_above_design_current_minimum_6a() -> None:
    # 7 x 77 W x 1.3 / 125 V = 5.6 A -> 6 A; 9 x 77 W -> 7.2 A -> 10 A.
    assert build([{"part_id": "L1", "qty": 7}]).main_a == 6
    nine = build([{"part_id": "L1", "qty": 9}])
    assert nine.main_a == 10
    assert nine.design_current_a == pytest.approx(9 * 77 * 1.3 / 125)


def test_main_mcb_override_wins() -> None:
    circuits = build([{"part_id": "L2"}], options={"main_mcb_override_a": 16})
    assert table(circuits)[0][1] == "16A, 2P MCB For Main DC supply-1"
    assert (circuits.main_a, circuits.rule_main_a) == (16, 6)  # the check report flags it


def test_a_rating_the_set_lacks_stops_the_engine_with_its_breaker_named() -> None:
    # the backstop behind the loader's check (plan M106): an EngineError, never a ValueError
    message = r"PSA1-Q1: 7 A is not in the Schneider Acti9 2P MCB set; it has 1, 2, 6, 10 and 16"
    with pytest.raises(EngineError, match=message):
        build([{"part_id": "L2"}], options={"main_mcb_override_a": 7})


def test_alarmed_branches_add_aux_contacts() -> None:
    rows = table(build([{"part_id": "L2"}, {"part_id": "FW"}]))
    assert rows[-1] == (None, "DC Auxiliary Contacts (For MCB Q1, Q2, Q1.2, Q2.2)", 4, 2)


def test_single_fed_load_goes_through_qcod_with_a_spare() -> None:
    rows = table(build([{"part_id": "L2"}, {"part_id": "MON"}], change_over=True))
    assert rows[-3:] == [
        ("PSA1-QCOD-1", "2A, 2P MCB For Monitor", 1, 0),
        ("PSA1-QCOD-2", "2A, 2P MCB For SPARE", 1, 0),
        (None, "DC Auxiliary Contacts (For MCB Q1, Q2)", 2, 2),
    ]
    assert "MONITOR" not in " ".join(r[1] for r in rows[:-3])


def test_loose_load_fed_from_the_panel_gets_a_qcod() -> None:
    lib = library(*PARTS)
    p = panel([{"part_id": "L2"}], id="psa3")
    rows = expand_devices(p, lib)
    fed = single_fed_loads(p, rows, lib, [loose("ANN", fed_from="psa3"), loose("ANN")])
    assert [f.name for f in fed] == ["Annunciator"]
    circuits = dc_distribution(p, lib, DesignConstants(), rows, fed, True)
    assert circuits.qcods == 2


def test_design_current_is_the_cabinets_own_dc_loads() -> None:
    # Power Consumption sheet: the loose annunciator is "External Equipment", so
    # cabinet 003's sum Q is ~1.5 A (DC distribution). Single-fed rows count.
    lib = library(*PARTS)
    p = panel([{"part_id": "L2"}, {"part_id": "MON"}], id="psa3")
    rows = expand_devices(p, lib)
    fed = single_fed_loads(p, rows, lib, [loose("ANN", fed_from="psa3")])
    circuits = dc_distribution(p, lib, DesignConstants(), rows, fed, True)
    assert circuits.design_current_a == pytest.approx((77 + 10) * 1.3 / 125)


def test_single_fed_load_without_change_over_is_an_error() -> None:
    with pytest.raises(EngineError, match="single-fed loads need them"):
        build([{"part_id": "MON"}], change_over=False)


def test_console_aux_contacts_carry_no_hwio() -> None:
    rows = table(build([{"part_id": "L2"}], kind="console"))
    assert rows[-1][3] == 0


def test_no_dc_loads_no_group_f() -> None:
    assert build([{"part_id": "FOPP"}]).items == []


# ADR 0023: the AC brand is ABB S200M; the library's default set (iC60N) stays the DC default.
S200M = {
    "id": "abb-s200m",
    "family": "S200M 2P",
    "make": "ABB",
    "ratings_a": [1, 2, 6, 10, 16],
    "code_pattern": "2CDS272{rating:03d}R0014",
}
C60H_DC = {
    "id": "schneider-c60h-dc",
    "family": "C60H-DC 2P",
    "make": "Schneider",
    "ratings_a": [2, 4, 10, 16],
    "code_pattern": "MGN61{rating:03d}",
    "dc_rating_v": 250,
    "ac_rated": False,
}


def dc_codes(**choice: str) -> list[tuple[Any, ...]]:
    lib = resolve_catalogues(
        library(*PARTS, mcb_brands=[S200M, C60H_DC]), CatalogueChoice(**choice)
    )
    p = panel([{"part_id": "L2"}, {"part_id": "MON"}])
    rows = expand_devices(p, lib)
    fed = single_fed_loads(p, rows, lib, [])
    lines = flatten(dc_distribution(p, lib, DesignConstants(), rows, fed, True).items)
    return [(line.tag, line.description, line.make, line.model) for line in lines if line.tag]


def test_dc_branches_follow_the_ac_mcb_choice_when_mcb_dc_is_unset() -> None:
    rows = dc_codes(mcb="abb-s200m")
    assert {row[2] for row in rows} == {"ABB"}
    assert rows[0] == ("PSA1-Q1", "6A, 2P MCB For Main DC supply-1", "ABB", "2CDS272006R0014")


def test_dc_branches_with_mcb_dc_default_use_the_librarys_default_set() -> None:
    rows = dc_codes(mcb="abb-s200m", mcb_dc="default")
    assert {row[2] for row in rows} == {"Schneider"}
    assert rows[:2] == [
        ("PSA1-Q1", "6A, 2P MCB For Main DC supply-1", "Schneider", "A9F74206"),
        ("PSA1-Q1.1", "2A, 2P MCB For L2_ESW_A01 PS1", "Schneider", "A9F74202"),
    ]


def test_dc_mains_branches_and_qcods_use_the_mcb_dc_choice() -> None:
    # The C60H-DC set has no 1 A or 6 A: the 2 A floor stays 2 A, the 6 A main becomes 10 A.
    rows = dc_codes(mcb="abb-s200m", mcb_dc="schneider-c60h-dc")
    assert {row[2] for row in rows} == {"Schneider"}
    assert rows[0] == ("PSA1-Q1", "10A, 2P MCB For Main DC supply-1", "Schneider", "MGN61010")
    assert rows[1] == ("PSA1-Q1.1", "2A, 2P MCB For L2_ESW_A01 PS1", "Schneider", "MGN61002")
    qcod = [row for row in rows if "QCOD" in row[0]]
    assert qcod[0] == ("PSA1-QCOD-1", "2A, 2P MCB For Monitor", "Schneider", "MGN61002")


def sized_dc(**fields: Any) -> BranchSizing:
    part = powered("DEV", "rtac", **fields)
    dc_set = C60H_DC | {"trip_curve": "C", "magnetic_trip_multiple_dc": 7}
    lib = resolve_catalogues(
        library(part, mcb_brands=[dc_set]), CatalogueChoice(mcb_dc="schneider-c60h-dc")
    )
    return branch_sizing(get(lib, "DEV"), lib, DesignConstants())


def test_branch_sizing_uses_the_dc_sets_ratings() -> None:
    # 1.3 x 400 W / 125 V = 4.16 A: 6 A from the AC set, 10 A from the DC set's 2/4/10/16.
    assert sized_dc(unit_power_w=400).rating_a == 10


def test_branch_sizing_uses_the_dc_sets_trip_multiple() -> None:
    # The AC set has no trip curve; the DC set trips from 7 x In: 21 A / 7 = 3 A -> 4 A.
    sizing = sized_dc(inrush_a=21)
    assert (sizing.trip_multiple, sizing.rating_a) == (7, 4)


def test_each_branch_mcb_names_its_unit_and_feed() -> None:
    circuits = build([{"part_id": "L1", "qty": 2}])
    assert [(b.tag, b.unit_tag, b.feed) for b in circuits.branch_mcbs] == [
        ("PSA1-Q1.1", "PSA1-L1-ESW-A11", 1),
        ("PSA1-Q1.2", "PSA1-L1-ESW-A12", 1),
        ("PSA1-Q2.1", "PSA1-L1-ESW-A11", 2),
        ("PSA1-Q2.2", "PSA1-L1-ESW-A12", 2),
    ]


def test_a_qcod_names_its_single_fed_unit() -> None:
    lib = library(*PARTS)
    p = panel([{"part_id": "MON"}])
    rows = expand_devices(p, lib)
    fed = single_fed_loads(p, rows, lib, [loose("ANN", fed_from="psa1")])
    circuits = dc_distribution(p, lib, DesignConstants(), rows, fed, True)
    assert [(b.tag, b.unit_tag, b.feed) for b in circuits.branch_mcbs] == [
        ("PSA1-QCOD-1", "PSA1-MONITOR", None),
        ("PSA1-QCOD-2", None, None),  # the loose annunciator has no panel tag
    ]


def test_dc_spare_rating_override() -> None:
    # Plan M58: the panel may set the DC spares' rating; unset, the largest device branch.
    circuits = build([{"part_id": "L2"}], options={"dc_spare_rating_a": 6})
    assert table(circuits)[2][:2] == ("PSA1-Q1.2", "6A, 2P MCB For SPARE")
    assert circuits.rule_spare_a == 2


def test_alarm_toggle_adds_aux_contact_and_hwio() -> None:
    # Plan M58: the row's alarm_on_branch_mcb wins over the library's either way. The DC
    # HWIO counts the mains only (Columns of a panel BOM, HWIO), so it stays 2.
    off = build([{"part_id": "L2"}, {"part_id": "FW", "alarm_on_branch_mcb": False}])
    assert table(off)[-1] == (None, "DC Auxiliary Contacts (For MCB Q1, Q2)", 2, 2)
    on = build([{"part_id": "L2", "alarm_on_branch_mcb": True}])
    assert table(on)[-1] == (None, "DC Auxiliary Contacts (For MCB Q1, Q2, Q1.1, Q2.1)", 4, 2)


# -- M172: the engine's stops in the engineer's words (ADR 0045 rule 1) --


def test_m172_single_fed_loads_with_no_diodes_name_the_loads_and_the_option() -> None:
    with pytest.raises(EngineError) as caught:
        build([{"part_id": "MON"}], options={"change_over_diodes": False})
    assert str(caught.value) == (
        "PSA Cabinet - 001: Change-over diodes is set to No, but these single-fed loads need "
        "them: Monitor Acme MON (PSA1-MONITOR). Set Change-over diodes to Automatic under "
        "Panels \u203a PSA Cabinet - 001 \u203a Options."
    )


def test_m172_a_current_above_the_largest_mcb_names_the_set_and_where_to_add_one() -> None:
    with pytest.raises(EngineError) as caught:
        rating_at_least(library().catalogues.dc_mcb, 17.3)
    assert str(caught.value) == (
        "The Schneider Acti9 2P MCB set has no rating of at least 17.30 A; its largest is "
        "16 A. Add a larger rating under Library \u203a Catalogues \u203a MCBs."
    )


def test_m172_mains_above_the_largest_mcb_name_the_cabinet_and_q1_q2() -> None:
    with pytest.raises(EngineError) as caught:
        build([{"part_id": "BIG", "qty": 12}])  # 12 x 1.3 x 200 W / 125 V = 24.96 A
    assert str(caught.value) == (
        "PSA Cabinet - 001, PSA1-Q1 and PSA1-Q2: The Schneider Acti9 2P MCB set has no rating "
        "of at least 24.96 A; its largest is 16 A. Add a larger rating under "
        "Library \u203a Catalogues \u203a MCBs."
    )


def build_hot(hot: dict[str, Any]) -> DcCircuits:
    """An L2 switch and ``hot``, a part whose branch no MCB of the set carries."""
    lib = library(*PARTS, hot)
    p = panel([{"part_id": "L2"}, {"part_id": hot["part_id"]}])
    rows = expand_devices(p, lib)
    return dc_distribution(
        p, lib, DesignConstants(), rows, single_fed_loads(p, rows, lib, []), True
    )


def test_m172_a_branch_above_the_largest_mcb_names_the_cabinet_and_its_breakers() -> None:
    with pytest.raises(EngineError) as caught:  # 1.3 x 3000 W / 125 V = 31.2 A
        build_hot(powered("HOT", "rtac", tag_type="RTAC", unit_power_w=3000))
    assert str(caught.value).startswith(
        "PSA Cabinet - 001, PSA1-Q1.2 and PSA1-Q2.2: The Schneider Acti9 2P MCB set"
    )


def test_m172_a_qcod_above_the_largest_mcb_names_the_cabinet_and_its_breaker() -> None:
    # a loose load fed from the panel: on its QCOD, not in the cabinet's mains
    lib = library(*PARTS, powered("HOT", "annunciator", power_supplies=1, unit_power_w=3000))
    p = panel([{"part_id": "L2"}])
    rows = expand_devices(p, lib)
    fed = single_fed_loads(p, rows, lib, [loose("HOT", fed_from="psa1")])
    with pytest.raises(EngineError) as caught:
        dc_distribution(p, lib, DesignConstants(), rows, fed, True)
    assert str(caught.value).startswith("PSA Cabinet - 001, PSA1-QCOD-1: The Schneider Acti9 2P")


def test_m172_a_rating_the_set_lacks_names_the_breaker_the_set_and_its_ratings() -> None:
    with pytest.raises(EngineError) as caught:
        build([{"part_id": "L2"}], options={"main_mcb_override_a": 7})
    assert str(caught.value) == (
        "PSA1-Q1: 7 A is not in the Schneider Acti9 2P MCB set; it has 1, 2, 6, 10 and 16 A. "
        "Set one of these ratings."
    )
