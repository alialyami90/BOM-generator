"""Group G terminal strips (spec: Derivation rules -> Terminal block quantities (group G);
Tag naming conventions, circuit and strip codes; Data model and generation order, step 8)."""

from typing import Any

import pytest
from engine_factories import device, library, panel, powered

from bomgen.engine.errors import EngineError
from bomgen.engine.housekeeping import KitCounts
from bomgen.engine.items import flatten
from bomgen.engine.terminals import (
    StrayStripOverridesError,
    StripInputs,
    strip_table,
    terminal_strips,
)
from bomgen.engine.units import expand_devices
from bomgen.models.bom import Group, StripRow
from bomgen.models.library import Library
from bomgen.models.panel import Ventilation

SWITCH = powered("SW", "network_switch", tag_type="ESW", purdue_level="L2")


def lib() -> Library:
    return library(SWITCH)


def inputs(**fields: Any) -> StripInputs:
    values: dict[str, Any] = {
        "ventilation": Ventilation.FORCED,
        "ac_mcbs": 6,
        "dc_branches_per_feed": 13,
        "change_over": False,
        "annunciator_feeds": 0,
        "xdin_default": 0,
    }
    return StripInputs(**(values | fields))


def strips(strip_inputs: StripInputs, **fields: Any) -> dict[str, object]:
    p = panel([{"part_id": "SW"}], **fields)
    library_ = lib()
    lines = flatten(terminal_strips(p, library_, expand_devices(p, library_), strip_inputs))
    assert all(line.group is Group.G for line in lines)
    return {str(line.tag).removeprefix(f"{p.tag_prefix}-"): line.qty for line in lines}


def test_network_cabinet_001() -> None:
    assert strips(inputs(), options={"inter_panel_terminals": 40}) == {
        "X-AC": 6,
        "X3-AC": 12,
        "TBL": 4,
        "THF": 12,
        "XSD": 4,
        "X-DC1": 6,
        "X-DC2": 6,
        "X4-DC1": 32,
        "X4-DC2": 32,
        "XIP": 40,
    }


def test_x3_ac_is_two_per_ac_mcb_including_cinc() -> None:
    assert strips(inputs(ac_mcbs=7))["X3-AC"] == 14


def test_x4_dc_is_two_per_branch_plus_one_rounded_in_network_cabinets() -> None:
    assert strips(inputs(dc_branches_per_feed=4))["X4-DC1"] == 16
    control = strips(inputs(dc_branches_per_feed=4), kind="control")
    assert (control["X4-DC1"], control["X4-DC2"]) == (10, 10)


def test_socket_adds_xps() -> None:
    assert strips(inputs(), options={"aux_socket_a": 10})["XPS"] == 4


def test_no_smoke_detector_no_xsd() -> None:
    assert "XSD" not in strips(inputs(), options={"smoke_detector": False})


def test_change_over_and_annunciator_strips() -> None:
    result = strips(inputs(change_over=True, annunciator_feeds=1), kind="control")
    assert (result["X4-COD"], result["X-ANN"]) == (8, 4)


def test_console_fixed_strips_and_xip_block() -> None:
    p = panel(
        [{"part_id": "SW"}], kind="console", tag_prefix="WS", options={"inter_panel_terminals": 12}
    )
    library_ = lib()
    strip_inputs = inputs(
        ventilation=Ventilation.NATURAL, ac_mcbs=4, dc_branches_per_feed=2, change_over=True
    )
    lines = flatten(terminal_strips(p, library_, expand_devices(p, library_), strip_inputs))
    assert {(x.tag, x.qty, x.model) for x in lines} >= {
        ("WS-X-AC", 4, "UT-16"),
        ("WS-X3-AC", 8, "UT-2.5-MTD"),
        ("WS-X-DC1", 4, "UT-16"),
        ("WS-X4-DC1", 6, "UT-2.5-MTD"),
        ("WS-THF", 5, "UT-2.5-MTD"),
        ("WS-X4-COD", 6, "UT-2.5-MTD"),
        ("WS-XIP", 12, "UT-2.5-MTD"),
    }


def test_strip_rows_carry_block_make_model_and_code() -> None:
    p = panel([{"part_id": "SW"}])
    library_ = lib()
    first = terminal_strips(p, library_, expand_devices(p, library_), inputs())[0].line
    assert (first.tag, first.description, first.make, first.model, first.ordering_code) == (
        "PSA1-X-AC",
        "Terminal Blocks For AC Input Circuits",
        "Phoenix",
        "UT-16",
        "3044199",
    )


def test_terminal_override_wins() -> None:
    assert strips(inputs(), options={"terminal_overrides": {"THF": 10}})["THF"] == 10


def test_override_of_a_missing_strip_is_an_error() -> None:
    with pytest.raises(EngineError, match="XYZ"):
        strips(inputs(), options={"terminal_overrides": {"XYZ": 1}})


RTAC = powered(
    "RTAC",
    "rtac",
    tag_type="RTAC",
    tag_pattern="{prefix}-RTAC",
    terminals=[
        {
            "strip": "XRTAC-C{n}",
            "block": "UT-2.5-MT",
            "count": 5,
            "per": "serial_port",
            "description": "Terminal Blocks for RTAC COM Port",
        }
    ],
)
DI_MODULE = device(
    "DI",
    terminals=[
        {
            "strip": "XDIP{slot}",
            "block": "UT-2.5-MT",
            "count": 58,
            "first_slot": "D",
            "description": 'Knife Disconnect Terminal Blocks For Axion "{slot} Slot" (DI)',
        }
    ],
)
CHASSIS = powered(
    "AXION",
    "io_chassis",
    tag_type="HWIO",
    tag_pattern="{prefix}-HWIO",
    children=[{"part_id": "DI", "qty": 4}],
)


def device_strips(xdin_default: int = 40, **options: Any) -> list[tuple[object, ...]]:
    p = panel(
        [{"part_id": "RTAC"}, {"part_id": "AXION"}],
        kind="control",
        tag_prefix="PSA3",
        port_plans={"RTAC": {"serial_ports": 6}},
        options=options,
    )
    library_ = library(RTAC, DI_MODULE, CHASSIS)
    rows = expand_devices(p, library_)
    lines = flatten(terminal_strips(p, library_, rows, inputs(xdin_default=xdin_default)))
    return [(x.tag, x.description, x.qty, x.model) for x in lines]


def test_di_module_adds_one_58_way_strip_per_slot_from_first_slot() -> None:
    di = [x for x in device_strips() if str(x[0]).startswith("PSA3-XDIP")]
    assert di == [
        (
            f"PSA3-XDIP{slot}",
            f'Knife Disconnect Terminal Blocks For Axion "{slot} Slot" (DI)',
            58,
            "UT-2.5-MT",
        )
        for slot in "DEFG"
    ]


def test_xdin_defaults_to_the_project_hwio_total() -> None:
    xdin = [x for x in device_strips(xdin_default=40) if x[0] == "PSA3-XDIN"]
    assert xdin == [
        ("PSA3-XDIN", "Knife Disconnect Terminal Blocks For DI Negative", 40, "UT-2.5-MT")
    ]


def test_xdin_override_wins() -> None:
    xdin = [x[2] for x in device_strips(terminal_overrides={"XDIN": 36}) if x[0] == "PSA3-XDIN"]
    assert xdin == [36]


def test_no_di_module_no_xdin() -> None:
    assert "XDIN" not in strips(inputs(xdin_default=40))


def test_rtac_adds_five_terminals_per_used_serial_port() -> None:
    rtac = [x for x in device_strips() if str(x[0]).startswith("PSA3-XRTAC")]
    assert rtac == [
        (f"PSA3-XRTAC-C{n}", "Terminal Blocks for RTAC COM Port", 5, "UT-2.5-MT")
        for n in range(1, 7)
    ]


def test_device_strips_follow_x_ann_di_then_xdin_then_rtac_before_xip() -> None:
    tags = [str(x[0]).removeprefix("PSA3-") for x in device_strips(inter_panel_terminals=8)]
    assert tags[-12:] == [
        "XDIPD",
        "XDIPE",
        "XDIPF",
        "XDIPG",
        "XDIN",
        *(f"XRTAC-C{n}" for n in range(1, 7)),
        "XIP",
    ]


def test_strip_without_placeholder_sums_its_units() -> None:
    relay = device("RLY", terminals=[{"strip": "XRLY", "block": "UT-2.5-MT", "count": 3}])
    p = panel([{"part_id": "RLY", "qty": 2}])
    library_ = library(relay)
    lines = flatten(terminal_strips(p, library_, expand_devices(p, library_), inputs()))
    assert [(x.tag, x.description, x.qty) for x in lines if x.tag == "PSA1-XRLY"] == [
        ("PSA1-XRLY", "Terminal Blocks For XRLY", 6)
    ]


# --- ADR 0033: the quantities are defaults, with a rule, a spare fraction and a block type ---


def table(strip_inputs: StripInputs, **fields: Any) -> dict[str, StripRow]:
    p = panel([{"part_id": "SW"}], **fields)
    library_ = lib()
    return {r.code: r for r in strip_table(p, library_, expand_devices(p, library_), strip_inputs)}


def test_spare_fraction_rounds_up_before_override() -> None:
    # 10% on Cabinet 001: X3-AC 12 -> 14, X4-DC1 32 -> 36; an override still wins.
    spared = inputs(spare_fraction=0.1)
    result = strips(spared, options={"terminal_overrides": {"THF": 10}})
    assert (result["X3-AC"], result["X4-DC1"], result["X-AC"]) == (14, 36, 7)
    assert result["THF"] == 10
    assert strips(inputs(spare_fraction=0.0))["X3-AC"] == 12


def test_spare_fraction_leaves_device_strips_alone() -> None:
    rows = table(inputs(spare_fraction=0.5, xdin_default=21), options={})
    assert all(not r.spared for r in rows.values() if r.code.startswith("XD"))


def test_rule_text_names_the_mcb_count() -> None:
    rows = table(inputs(spare_fraction=0.1))
    assert rows["X3-AC"].rule == "2 x 6 AC MCBs = 12, +10% spare = 14"
    assert (
        rows["X4-DC1"].rule
        == "2 x (13 branches + 1) = 28, up to a multiple of 8 = 32, +10% spare = 36"
    )
    assert (rows["X3-AC"].auto_qty, rows["X3-AC"].qty, rows["X3-AC"].override) == (14, 14, None)


def test_override_keeps_the_rule_and_says_so() -> None:
    rows = table(inputs(), options={"terminal_overrides": {"THF": 10}})
    thf = rows["THF"]
    assert (thf.auto_qty, thf.override, thf.qty) == (12, 10, 10)
    assert thf.rule == "12: two fans and three thermostats"


def test_block_type_override_changes_part_number() -> None:
    p = panel([{"part_id": "SW"}], options={"terminal_block_overrides": {"X3-AC": "UT-16"}})
    library_ = lib()
    lines = flatten(terminal_strips(p, library_, expand_devices(p, library_), inputs()))
    x3 = next(x for x in lines if x.tag == "PSA1-X3-AC")
    assert (x3.model, x3.ordering_code) == ("UT-16", "3044199")


def test_block_type_override_of_a_missing_strip_is_an_error() -> None:
    with pytest.raises(EngineError, match="XYZ"):
        strips(inputs(), options={"terminal_block_overrides": {"XYZ": "UT-16"}})


def test_thf_follows_fan_and_thermostat_count() -> None:
    """ADR 0032 item 5: the spec's 12 or 5, plus 3 per fan and 2 per thermostat more than
    the spec's kit."""
    kit = KitCounts(lamps=1, fans=3, thermostats=2, filters=0, heater=False, hygrostat=False)
    p = panel([{"part_id": "SW"}])
    (thf,) = [s for s in strip_table(p, lib(), [], inputs(kit=kit)) if s.code == "THF"]
    assert (thf.qty, thf.rule) == (
        13,
        "12 for two fans and three thermostats, +3 x 1 fan, -2 x 1 thermostat = 13",
    )
    assert strips(inputs())["THF"] == 12
    assert strips(inputs(ventilation=Ventilation.NATURAL))["THF"] == 5


def test_heater_brings_its_parts_own_strip_and_leaves_thf() -> None:
    """ADR 0032 item 5: a heater adds the strip rows its library part gives."""
    heater = device("HEATER", terminals=[{"strip": "XHT", "block": "UT-2.5-MTD", "count": 3}])
    lib_ = library(SWITCH, heater, heater={"part_id": "HEATER"})
    kit = KitCounts(lamps=1, fans=2, thermostats=3, filters=0, heater=True, hygrostat=False)
    table = {
        s.code: s.qty for s in strip_table(panel([{"part_id": "SW"}]), lib_, [], inputs(kit=kit))
    }
    assert (table["THF"], table["XHT"]) == (12, 3)


def test_chosen_socket_brings_its_parts_own_strip_beside_xps() -> None:
    socket = device(
        "SOCKET-13",
        "socket",
        tag_type="AUX PS",
        terminals=[{"strip": "XSO", "block": "UT-2.5-MTD", "count": 2}],
    )
    lib_ = library(SWITCH, socket)
    options = {"aux_socket_a": 10, "housekeeping": {"socket": "SOCKET-13"}}
    p = panel([{"part_id": "SW"}], options=options)
    table = {s.code: s.qty for s in strip_table(p, lib_, [], inputs())}
    assert (table["XPS"], table["XSO"]) == (4, 2)
    p = panel([{"part_id": "SW"}], options={"housekeeping": {"socket": "SOCKET-13"}})
    assert "XSO" not in {s.code for s in strip_table(p, lib_, [], inputs())}


# -- M172: the engine's stops in the engineer's words (ADR 0045 rule 1) --


def test_m181_a_quantity_for_a_strip_the_panel_lacks_says_the_tab_lists_it_to_clear() -> None:
    """Q180 (3) (a): the Terminals tab lists the override with Clear even while stopped."""
    with pytest.raises(EngineError) as caught:
        strips(inputs(), options={"terminal_overrides": {"XYZ": 1}})
    assert str(caught.value) == (
        "PSA Cabinet - 001: the Terminals tab sets a Quantity for strip XYZ, which this panel "
        "does not have. Clear it under Panels \u203a PSA Cabinet - 001 \u203a Terminals, "
        "which lists it, or give the panel that strip again."
    )


def test_m181_block_types_for_strips_the_panel_lacks_name_each_strip() -> None:
    with pytest.raises(EngineError) as caught:
        strips(inputs(), options={"terminal_block_overrides": {"XZ": "UT-16", "XY": "UT-16"}})
    assert str(caught.value) == (
        "PSA Cabinet - 001: the Terminals tab sets a Block type for strips XY, XZ, which this "
        "panel does not have. Clear them under Panels \u203a PSA Cabinet - 001 \u203a "
        "Terminals, which lists them, or give the panel those strips again."
    )


def test_m181_one_stop_names_every_stray_override_and_carries_them_for_the_editor() -> None:
    """Both fields at once, so clearing one does not reveal the next stop; the error says
    which panel and which overrides, for the Terminals tab to list."""
    options = {"terminal_overrides": {"XYZ": 1}, "terminal_block_overrides": {"XYZ": "UT-16"}}
    with pytest.raises(StrayStripOverridesError) as caught:
        strips(inputs(), options=options)
    assert str(caught.value) == (
        "PSA Cabinet - 001: the Terminals tab sets a Quantity for strip XYZ and a Block type "
        "for strip XYZ, which this panel does not have. Clear them under Panels \u203a PSA "
        "Cabinet - 001 \u203a Terminals, which lists them, or give the panel that strip again."
    )
    assert caught.value.panel_id == "psa1"
    assert caught.value.strays == (
        ("terminal_overrides", "XYZ"),
        ("terminal_block_overrides", "XYZ"),
    )


def test_m172_a_block_the_library_lacks_names_the_cabinet_strip_and_where_to_add_it() -> None:
    with pytest.raises(EngineError) as caught:
        strips(inputs(), options={"terminal_block_overrides": {"X3-AC": "UT-99"}})
    assert str(caught.value) == (
        "PSA Cabinet - 001: strip X3-AC takes terminal block UT-99, which is not in the "
        "library's terminal blocks. Add it under Library \u203a Catalogues \u203a Terminal blocks."
    )
