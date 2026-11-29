"""Group C network and IO accessories (spec: Derivation rules -> Network accessories
(group C); Data model and generation order, step 3)."""

from pathlib import Path
from typing import Any

import pytest
from engine_factories import device, library, panel, powered, sfp, switch

from bomgen.engine import layout
from bomgen.engine.errors import EngineError
from bomgen.engine.items import BomItem
from bomgen.engine.network import accessories, automatic_sfp
from bomgen.engine.units import expand_devices
from bomgen.io.loader import load_library
from bomgen.models.bom import Group, QtySum
from bomgen.models.library import DeviceType, Media, PortSpeed, SfpChoice

PARTS = (
    switch("L2", "L2"),
    switch("L1", "L1"),
    powered("FW", "firewall", make="Fortigate", tag_type="FW", purdue_level="EXT"),
    device("FOPP", "patch_panel", tag_type="FOPP", tag_pattern="{prefix}-FOPP-CCR-{lan}01"),
    powered("RTAC", "rtac", tag_type="RTAC", tag_pattern="{prefix}-RTAC"),
    sfp("SFP-LX", "1G", "SM"),
    sfp("SFP-SX", "1G", "MM"),
    sfp("SFP-FX", "100M", "MM"),
    sfp("FR-SX", "1G", "MM", make="Fortigate"),
    device("CM", "cable_manager", tag_pattern="Cable Manager"),
    device("C607", "serial_cable", tag_pattern="COM-CABLE"),
)


def build(devices: list[dict[str, Any]], plans: dict[str, Any], **fields: Any) -> list[BomItem]:
    lib = library(*PARTS)
    p = panel(devices, port_plans=plans, **fields)
    return accessories(p, expand_devices(p, lib), lib)


def summary(items: list[BomItem]) -> list[tuple[str | None, Any, str | None]]:
    return [(i.line.tag, i.line.qty, i.line.part_id) for i in items]


def test_l2_switch_gets_sm_sfps_for_l3_uplinks() -> None:
    plans = {
        "L2": {
            "uplinks_l3": [{"count": 2, "speed": "1G", "media": "SM"}],
            "downlinks": [
                {"count": 15, "speed": "1G", "media": "MM"},
                {"count": 2, "speed": "100M", "media": "MM"},
            ],
        }
    }
    items = build([{"part_id": "L2"}], plans)
    assert summary(items) == [
        ("L2-ESW-A01 SFP (SM)", 2, "SFP-LX"),
        ("L2-ESW-A01 SFP (MM)", 15, "SFP-SX"),
        ("L2-ESW-A01 SFP (MM)", 2, "SFP-FX"),
        ("Cable Manager", 1, "CM"),
    ]
    assert all(i.line.group is Group.C for i in items)


def test_spare_ports_give_formula_quantity() -> None:
    plans = {"L1": {"uplinks": [{"count": 24, "speed": "1G", "media": "MM", "spare": 3}]}}
    (sfps, _managers) = build([{"part_id": "L1", "qty": 6}], plans)
    assert sfps.line.tag == "L1-ESW-A11 to A16 SFP (MM)"
    assert sfps.line.qty == QtySum(parts=(24, 3))


def test_sfp_choice_prefers_host_make() -> None:
    plans = {"FW": {"downlinks": [{"count": 2, "speed": "1G", "media": "MM"}]}}
    items = build([{"part_id": "FW"}], plans)
    assert summary(items) == [("EXT-FW-A01 SFP (MM)", 2, "FR-SX"), ("Cable Manager", 1, "CM")]


def test_sfp_falls_back_to_library_order() -> None:
    plans = {"RTAC": {"downlinks": [{"count": 1, "speed": "1G", "media": "MM"}]}}
    (item,) = build([{"part_id": "RTAC"}], plans)
    assert item.line.part_id == "SFP-SX"


def test_one_host_with_one_part_twice_gets_one_row() -> None:
    plans = {
        "L2": {
            "uplinks": [{"count": 6, "speed": "1G", "media": "MM"}],
            "downlinks": [{"count": 2, "speed": "1G", "media": "MM"}],
        }
    }
    (item, _manager) = build([{"part_id": "L2"}], plans)
    assert item.line.qty == QtySum(parts=(6, 2))


def test_port_plan_by_tag_wins_over_part_id() -> None:
    plans = {
        "L2": {"downlinks": [{"count": 1, "speed": "1G", "media": "MM"}]},
        "PSA1-L2-ESW-A01": {"downlinks": [{"count": 4, "speed": "1G", "media": "MM"}]},
    }
    (item, _manager) = build([{"part_id": "L2"}], plans)
    assert item.line.qty == 4


def test_copper_ports_need_no_sfp() -> None:
    plans = {"L2": {"downlinks": [{"count": 4, "speed": "1G", "media": "RJ45"}]}}
    assert summary(build([{"part_id": "L2"}], plans)) == [("Cable Manager", 1, "CM")]


def test_missing_sfp_is_an_error() -> None:
    """ADR 0045: the cabinet by its name, the host by its tag and make and model, one fix."""
    plans = {"L2": {"downlinks": [{"count": 1, "speed": "10G", "media": "SM"}]}}
    with pytest.raises(EngineError) as stop:
        build([{"part_id": "L2"}], plans)
    assert str(stop.value) == (
        "PSA Cabinet - 001: PSA1-L2-ESW-A01 (Ruggedcom L2) has 10G SM ports, but the library "
        "has no 10G SM SFP. Add one to the Library."
    )


def test_cable_managers_one_per_switch_patch_panel_and_firewall() -> None:
    # FOPP + L2 + 6 x L1 + the firewall = 9: a hand-written panel follows the layout's rule (Q101).
    devices: list[dict[str, Any]] = [
        {"part_id": "FOPP"},
        {"part_id": "L2"},
        {"part_id": "L1", "qty": 6},
        {"part_id": "FW"},
    ]
    (item,) = build(devices, {})
    assert (item.line.tag, item.line.qty, item.line.description) == ("Cable Manager", 9, "CM")


def test_a_firewall_row_can_turn_its_cable_manager_off() -> None:
    # 001 of the example: FOPP + L2 + 6 x L1 = 8, the firewall row says it has none.
    devices: list[dict[str, Any]] = [
        {"part_id": "FOPP"},
        {"part_id": "L2"},
        {"part_id": "L1", "qty": 6},
        {"part_id": "FW", "cable_manager": False},
    ]
    (item,) = build(devices, {})
    assert item.line.qty == 8


def test_hand_written_panels_take_the_layouts_cable_manager_rule() -> None:
    category = {part.part_id: part.category for part in library(*PARTS).devices}
    managed = {
        part for part in ("FOPP", "L2", "L1", "FW", "RTAC") if build([{"part_id": part}], {})
    }
    assert {category[part] for part in managed} == layout.CABLE_MANAGED


def test_no_cable_managers_without_switches() -> None:
    assert build([{"part_id": "RTAC"}], {}) == []


def test_serial_cables_one_per_used_rtac_port() -> None:
    (item,) = build([{"part_id": "RTAC"}], {"RTAC": {"serial_ports": 6}}, lan=None)
    assert (item.line.tag, item.line.qty, item.line.part_id) == ("COM-CABLE", 6, "C607")


def test_sfps_come_before_cable_managers_and_serial_cables() -> None:
    plans = {
        "RTAC": {"serial_ports": 2, "downlinks": [{"count": 1, "speed": "100M", "media": "MM"}]}
    }
    items = build([{"part_id": "L2"}, {"part_id": "RTAC"}], plans)
    assert [i.line.part_id for i in items] == ["SFP-FX", "CM", "C607"]


def test_one_sfp_part_serving_two_media_gets_one_row_per_media() -> None:
    # Review on #22: the SM uplinks must not disappear into an "SFP (MM)" row.
    combo = device(
        "SFP-COMBO",
        "sfp",
        make="Ruggedcom",
        ports=[
            {"count": 1, "speed": "1G", "media": "SM", "kind": "fixed"},
            {"count": 1, "speed": "1G", "media": "MM", "kind": "fixed"},
        ],
    )
    lib = library(switch("L2", "L2"), combo, device("CM", "cable_manager"))
    plans = {
        "L2": {
            "uplinks_l3": [{"count": 2, "speed": "1G", "media": "SM"}],
            "downlinks": [{"count": 15, "speed": "1G", "media": "MM"}],
        }
    }
    p = panel([{"part_id": "L2"}], port_plans=plans)
    items = accessories(p, expand_devices(p, lib), lib)
    assert summary(items)[:2] == [
        ("L2-ESW-A01 SFP (SM)", 2, "SFP-COMBO"),
        ("L2-ESW-A01 SFP (MM)", 15, "SFP-COMBO"),
    ]


def build_with_choice(choice: list[dict[str, Any]], plans: dict[str, Any]) -> list[BomItem]:
    """As ``build`` with the L2 switch carrying an SFP choice, as a derived part does."""
    lib = library(*PARTS)
    devices = [
        d.model_copy(update={"sfp_choice": [SfpChoice.model_validate(c) for c in choice]})
        if d.part_id == "L2"
        else d
        for d in lib.devices
    ]
    lib = lib.model_copy(update={"devices": devices})
    p = panel([{"part_id": "L2"}], port_plans=plans)
    return accessories(p, expand_devices(p, lib), lib)


MM_DOWNLINKS = {
    "L2": {
        "downlinks": [
            {"count": 4, "speed": "1G", "media": "MM"},
            {"count": 2, "speed": "1G", "media": "SM"},
        ]
    }
}


def test_sfp_choice_replaces_the_automatic_pick() -> None:
    items = build_with_choice([{"speed": "1G", "media": "MM", "part_id": "FR-SX"}], MM_DOWNLINKS)
    assert summary(items)[:2] == [
        ("L2-ESW-A01 SFP (MM)", 4, "FR-SX"),
        ("L2-ESW-A01 SFP (SM)", 2, "SFP-LX"),
    ]


def test_sfp_choice_for_another_media_keeps_the_automatic_pick() -> None:
    items = build_with_choice([{"speed": "100M", "media": "MM", "part_id": "SFP-FX"}], MM_DOWNLINKS)
    assert [part for _tag, _qty, part in summary(items)[:2]] == ["SFP-SX", "SFP-LX"]


def test_an_sfp_choice_that_does_not_fit_the_ports_is_an_engine_error() -> None:
    choice = [{"speed": "1G", "media": "MM", "part_id": "SFP-FX"}]
    with pytest.raises(EngineError) as stop:
        build_with_choice(choice, MM_DOWNLINKS)
    assert str(stop.value) == (
        "PSA Cabinet - 001: the SFP chosen for the 1G MM ports of PSA1-L2-ESW-A01 (Ruggedcom "
        "L2), Ruggedcom SFP-FX, is not a 1G MM SFP. Choose another SFP for them on Parts."
    )


def test_an_sfp_choice_the_library_lacks_is_an_engine_error() -> None:
    choice = [{"speed": "1G", "media": "MM", "part_id": "SFP-GONE"}]
    with pytest.raises(EngineError) as stop:
        build_with_choice(choice, MM_DOWNLINKS)
    assert str(stop.value) == (
        "PSA Cabinet - 001: the SFP chosen for the 1G MM ports of PSA1-L2-ESW-A01 (Ruggedcom "
        "L2), SFP-GONE, is not in the library. Choose another SFP for them on Parts."
    )


def test_a_switch_without_a_cable_manager_adds_no_manager_row() -> None:
    devices: list[dict[str, Any]] = [
        {"part_id": "L2", "cable_manager": False},
        {"part_id": "L1", "qty": 2},
    ]
    (item,) = build(devices, {})
    assert item.line.qty == 2


def test_a_firewall_with_a_cable_manager_adds_a_manager_row() -> None:
    (item,) = build([{"part_id": "FW", "cable_manager": True}], {})
    assert (item.line.tag, item.line.qty) == ("Cable Manager", 1)


def build_l1_with_choice(choice: dict[str, Any]) -> BomItem:
    """The L1 row's SFP item, its derived part carrying ``choice`` (plan M49)."""
    lib = library(*PARTS)
    devices = [
        d.model_copy(update={"sfp_choice": [SfpChoice.model_validate(choice)]})
        if d.part_id == "L1"
        else d
        for d in lib.devices
    ]
    lib = lib.model_copy(update={"devices": devices})
    plans = {"L1": {"uplinks": [{"count": 24, "speed": "1G", "media": "MM", "spare": 3}]}}
    p = panel([{"part_id": "L1", "qty": 6}], port_plans=plans)
    return accessories(p, expand_devices(p, lib), lib)[0]


def test_sfp_qty_is_used_plus_spare_plus_extra() -> None:
    item = build_l1_with_choice({"speed": "1G", "media": "MM", "extra": 2})
    assert item.line.qty == QtySum(parts=(24, 3, 2))
    assert item.line.part_id == "SFP-SX"


def test_sfp_spare_per_choice_overrides_project_spare() -> None:
    item = build_l1_with_choice({"speed": "1G", "media": "MM", "spare": 5})
    assert item.line.qty == QtySum(parts=(24, 5))


def test_sfp_spare_zero_leaves_the_links_alone() -> None:
    item = build_l1_with_choice({"speed": "1G", "media": "MM", "spare": 0})
    assert item.line.qty == 24


def test_sfp_extra_on_a_row_without_spares() -> None:
    items = build_with_choice([{"speed": "1G", "media": "MM", "extra": 2}], MM_DOWNLINKS)
    assert summary(items)[0] == ("L2-ESW-A01 SFP (MM)", QtySum(parts=(4, 2)), "SFP-SX")


def test_the_automatic_sfp_the_parts_page_names_is_the_one_the_bom_takes() -> None:
    """plan M86: the page names the pick before any choice; same make first, else library order."""
    lib = library(*PARTS)
    fw, rtac = lib.get("FW"), lib.get("RTAC")
    assert fw is not None
    assert rtac is not None

    def pick(host: DeviceType, speed: PortSpeed) -> str | None:
        part = automatic_sfp(host, speed, Media.MM, lib)
        return part.part_id if part is not None else None

    plans = {"FW": {"downlinks": [{"count": 2, "speed": "1G", "media": "MM"}]}}
    assert pick(fw, PortSpeed.G1) == summary(build([{"part_id": "FW"}], plans))[0][2] == "FR-SX"
    assert pick(rtac, PortSpeed.G1) == "SFP-SX"
    assert pick(rtac, PortSpeed.G10) is None


# plan M97, Q83 (a): among the switch's own make, the extended-temperature tier, which is
# the mid tier in the library's data; a make without one picks as before
def tiered(part_id: str, make: str, tier: str) -> dict[str, Any]:
    return sfp(part_id, "1G", "MM", make=make) | {"alt_group": "SFP-SX", "tier": tier}


TIERED = (
    switch("CISCO-SW", "L1", make="Cisco"),
    switch("MOXA-SW", "L1", make="Moxa"),
    switch("RC-SW", "L1"),
    sfp("SFP-SX", "1G", "MM"),
    tiered("SFP-SX.CISCO-LOW", "Cisco", "low"),
    tiered("SFP-SX.CISCO-MID", "Cisco", "mid"),
    tiered("SFP-SX.CISCO-HIGH", "Cisco", "high"),
    tiered("SFP-SX.MOXA-LOW", "Moxa", "low"),
    tiered("SFP-SX.MOXA-HIGH", "Moxa", "high"),
    device("CM", "cable_manager", tag_pattern="Cable Manager"),
)


def tiered_pick(host_id: str) -> tuple[str | None, str | None]:
    """The host's automatic 1G MM SFP, as the Parts page names it and as the BOM takes it."""
    lib = library(*TIERED)
    host = lib.get(host_id)
    assert host is not None
    named = automatic_sfp(host, PortSpeed.G1, Media.MM, lib)
    p = panel(
        [{"part_id": host_id}],
        port_plans={host_id: {"uplinks": [{"count": 4, "speed": "1G", "media": "MM"}]}},
    )
    taken = accessories(p, expand_devices(p, lib), lib)[0].line.part_id
    return (named.part_id if named is not None else None, taken)


def test_cisco_switch_takes_its_make_extended_temperature_sfp() -> None:
    assert tiered_pick("CISCO-SW") == ("SFP-SX.CISCO-MID", "SFP-SX.CISCO-MID")


def test_make_without_mid_tier_falls_back_to_first_same_make_sfp() -> None:
    assert tiered_pick("MOXA-SW") == ("SFP-SX.MOXA-LOW", "SFP-SX.MOXA-LOW")


def test_ruggedcom_switch_sfp_unchanged() -> None:
    assert tiered_pick("RC-SW") == ("SFP-SX", "SFP-SX")


SHIPPED = Path(__file__).resolve().parents[3] / "data" / "library" / "psa-devices.yaml"


@pytest.mark.parametrize(
    ("make", "expected"),
    [
        (
            "Cisco",  # GLC-LX-SM-RGD, GLC-SX-MM-RGD (M99), GLC-FE-100FX-RGD
            ["SFP-1G-LX-SM.CISCO-MID", "SFP-1G-SX-MM.CISCO-HIGH", "SFP-100M-FX-MM.CISCO-MID"],
        ),
        (
            "Moxa",  # the -T parts; Moxa's one 100M MM SFP, SFP-1FEMLC-T, is its low tier
            ["SFP-1G-LX-SM.MOXA-MID", "SFP-1G-SX-MM.MOXA-MID", "SFP-100M-FX-MM.MOXA-LOW"],
        ),
        ("Siemens", ["SFP-1G-LX-SM", "SFP-1G-SX-MM", "SFP-100M-FX-MM"]),  # RUGGEDCOM
    ],
)
def test_shipped_library_switch_takes_its_make_extended_temperature_sfp(
    make: str, expected: list[str]
) -> None:
    lib = load_library(SHIPPED)
    host = next(d for d in lib.devices if d.category == "network_switch" and d.make == make)
    links = [(PortSpeed.G1, Media.SM), (PortSpeed.G1, Media.MM), (PortSpeed.M100, Media.MM)]

    picks = [automatic_sfp(host, speed, media, lib) for speed, media in links]

    assert [p.part_id if p is not None else None for p in picks] == expected


# plan M99, ADR 0042 item 7: among the switch's own make, the lowest tier rated down to
# -40 °C; a part with no figure does not count, and with none rated the M97 rule picks
def rated(part_id: str, make: str, tier: str | None, low: float | None) -> dict[str, Any]:
    record = sfp(part_id, "1G", "MM", make=make)
    if tier is not None:
        record |= {"alt_group": "SFP-SX", "tier": tier}
    if low is not None:
        record["operating_temp_c"] = {"min": low, "max": 85}
    return record


def rated_pick(*sfps: dict[str, Any], host_make: str = "Cisco") -> str | None:
    lib = library(switch("SW", "L1", make=host_make), *sfps)
    host = lib.get("SW")
    assert host is not None
    picked = automatic_sfp(host, PortSpeed.G1, Media.MM, lib)
    return picked.part_id if picked is not None else None


def test_m99_the_make_tier_rated_to_minus_40_wins_over_the_mid_tier() -> None:
    assert (
        rated_pick(
            rated("LOW", "Cisco", "low", -5),
            rated("MID", "Cisco", "mid", -5),
            rated("HIGH", "Cisco", "high", -40),
        )
        == "HIGH"
    )


def test_m99_the_lowest_rated_tier_wins() -> None:
    assert (
        rated_pick(
            rated("HIGH", "Cisco", "high", -40),
            rated("MID", "Cisco", "mid", -40),
            rated("LOW", "Cisco", "low", -40),
        )
        == "LOW"
    )


def test_m99_a_part_rated_to_exactly_minus_40_counts() -> None:
    assert rated_pick(rated("MID", "Cisco", "mid", -5), rated("LOW", "Cisco", "low", -40)) == "LOW"


def test_m99_a_part_without_a_tier_comes_after_the_tiers() -> None:
    assert (
        rated_pick(rated("PLAIN", "Cisco", None, -40), rated("HIGH", "Cisco", "high", -40))
        == "HIGH"
    )
    assert rated_pick(rated("MID", "Cisco", "mid", -5), rated("PLAIN", "Cisco", None, -40)) == (
        "PLAIN"
    )


def test_m99_a_part_without_a_figure_does_not_count() -> None:
    assert rated_pick(rated("LOW", "Cisco", "low", None), rated("MID", "Cisco", "mid", -5)) == (
        "MID"
    )


def test_m99_with_no_part_of_the_make_rated_the_m97_rule_picks() -> None:
    assert (
        rated_pick(
            rated("OTHER", "Ruggedcom", None, -40),
            rated("LOW", "Moxa", "low", 0),
            rated("HIGH", "Moxa", "high", -20),
            host_make="Moxa",
        )
        == "LOW"
    )


# N14: the cable manager and the serial cable are roles of the library's housekeeping catalogue
_N14_PARTS = (
    switch("L2", "L2"),
    powered("RTAC", "rtac", tag_type="RTAC", tag_pattern="{prefix}-RTAC"),
    device("CM-A", "cable_manager", tag_pattern="Cable Manager"),
    device("CM-B", "cable_manager", tag_pattern="Cable Manager"),
    device("C607-A", "serial_cable", tag_pattern="COM-CABLE"),
    device("C607-B", "serial_cable", tag_pattern="COM-CABLE"),
)
_N14_ROLES = {"cable_manager": {"part_id": "CM-B"}, "serial_cable": {"part_id": "C607-B"}}


def _n14_rows(parts: Any, **roles: Any) -> list[tuple[str | None, Any, str | None]]:
    """The group C rows of a panel with the L2 switch and an RTAC using 2 serial ports."""
    lib = library(*parts, **roles)
    p = panel([{"part_id": "L2"}, {"part_id": "RTAC"}], port_plans={"RTAC": {"serial_ports": 2}})
    return summary(accessories(p, expand_devices(p, lib), lib))


def test_n14_the_cable_manager_is_the_catalogue_role_whatever_the_file_order() -> None:
    rows = _n14_rows(_N14_PARTS, **_N14_ROLES)
    assert rows[0] == ("Cable Manager", 1, "CM-B")
    assert _n14_rows(reversed(_N14_PARTS), **_N14_ROLES) == rows


def test_n14_the_serial_cable_is_the_catalogue_role_whatever_the_file_order() -> None:
    rows = _n14_rows(_N14_PARTS, **_N14_ROLES)
    assert rows[1] == ("COM-CABLE", 2, "C607-B")
    assert _n14_rows(reversed(_N14_PARTS), **_N14_ROLES) == rows


def test_n14_a_library_that_names_no_role_takes_its_first_part_as_before() -> None:
    """An older library (a pinned version, an import) builds as it did."""
    assert [part for _tag, _qty, part in _n14_rows(_N14_PARTS)] == ["CM-A", "C607-A"]


def test_n14_with_no_role_and_no_part_the_error_names_the_role() -> None:
    parts = [p for p in _N14_PARTS if p["category"] != "cable_manager"]
    with pytest.raises(EngineError) as stop:
        _n14_rows(parts)
    assert str(stop.value) == (
        "PSA Cabinet - 001: the panel takes 1 cable manager, but the library has no cable "
        "manager part. Add one to the Library."
    )


def test_n14_with_no_serial_cable_part_the_error_counts_the_cables() -> None:
    parts = [p for p in _N14_PARTS if p["category"] != "serial_cable"]
    with pytest.raises(EngineError) as stop:
        _n14_rows(parts)
    assert str(stop.value) == (
        "PSA Cabinet - 001: the panel takes 2 serial cables, but the library has no serial "
        "cable part. Add one to the Library."
    )


_N14_EXAMPLES = Path(__file__).resolve().parents[3] / "examples"
_N14_ORIGINALS = ("PL1U12NEBK", "SEL-C607")  # the example's cable manager and serial cable


def _n14_example_panels(tmp_path: Path, *, roles: bool, moved: bool) -> Any:
    """The example's panel BOMs, built from a copy of its library that names the two roles
    (as the example does) or names none, and/or lists those parts after their alternatives."""
    import shutil

    import yaml

    from bomgen.engine.pipeline import build as build_bom
    from bomgen.io.loader import load_substation

    shutil.copytree(_N14_EXAMPLES, tmp_path / "ex")
    file = tmp_path / "ex" / "library.yaml"
    data = yaml.safe_load(file.read_text(encoding="utf-8"))
    named = {"cable_manager": {"part_id": "PL1U12NEBK"}, "serial_cable": {"part_id": "SEL-C607"}}
    housekeeping = data["catalogues"]["housekeeping"]
    assert {role: housekeeping.pop(role) for role in named} == named  # the example names both
    if roles:
        housekeeping |= named
    if moved:
        devices = data["devices"]
        data["devices"] = [d for d in devices if d["part_id"] not in _N14_ORIGINALS] + [
            d for d in devices if d["part_id"] in _N14_ORIGINALS
        ]
    file.write_text(yaml.safe_dump(data, sort_keys=False, allow_unicode=True), encoding="utf-8")
    loaded = load_substation(tmp_path / "ex" / "substations" / "gis01" / "substation.yaml")
    return build_bom(loaded).panels


def test_n14_the_example_builds_the_same_rows_with_its_library_in_another_order(
    tmp_path: Path,
) -> None:
    from bomgen.engine.pipeline import build as build_bom
    from bomgen.io.loader import load_substation

    today = build_bom(load_substation(_N14_EXAMPLES / "substations" / "gis01" / "substation.yaml"))

    assert _n14_example_panels(tmp_path / "a", roles=True, moved=False) == today.panels
    assert _n14_example_panels(tmp_path / "b", roles=True, moved=True) == today.panels
    # without the roles the same re-ordered file takes other parts: the file order chose them
    assert _n14_example_panels(tmp_path / "c", roles=False, moved=True) != today.panels
