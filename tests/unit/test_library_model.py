"""Device library model: DeviceType, port groups, rules and catalogues."""

import copy
from typing import Any

import pytest
from pydantic import ValidationError

from bomgen.models.library import (
    Busbar,
    DeviceType,
    Library,
    McbCatalogue,
    PortGroup,
    SfpChoice,
    TerminalRule,
)

SWITCH_CODE = "6GK6222-6AB00-5CC0-Z A05+B05+C05+D05+E05+F05+G05"


def switch_dict() -> dict[str, Any]:
    return {
        "part_id": "RST2228-L1-24MM",
        "category": "network_switch",
        "make": "Ruggedcom",
        "model": "RST-2228",
        "ordering_code": SWITCH_CODE,
        "description_template": "LAN-{lan} Industrial Ethernet switch (Level-1) (24 MM FO Ports)",
        "tag_type": "ESW",
        "purdue_level": "L1",
        "supply_type": "VDC",
        "voltage_v": 125,
        "unit_power_w": 77,
        "load_type": "CONTINUOUS",
        "power_supplies": 2,
        "min_branch_mcb_a": 2,
        "hwio_points": 1,
        "ports": [
            {"count": 24, "speed": "100M", "media": "MM", "kind": "fixed"},
            {"count": 4, "speed": "1G", "kind": "sfp_slot"},
        ],
    }


def passive_dict() -> dict[str, Any]:
    return {
        "part_id": "SFP-1G-SM",
        "category": "sfp",
        "make": "Ruggedcom",
        "model": "SFP-1G-SM",
        "description_template": "1G SM SFP transceiver",
    }


def minimal_library_dict() -> dict[str, Any]:
    ref = {"part_id": "X"}
    return {
        "devices": [switch_dict(), passive_dict()],
        "catalogues": {
            "mcb": {
                "family": "Acti9 iC60N",
                "make": "Schneider",
                "ratings_a": [1, 2, 6, 10, 16],
                "code_pattern": "A9F742{rating:02d}",
            },
            "aux_contact": {"make": "Schneider", "model": "iACT24", "ordering_code": "A9A26924"},
            "terminal_blocks": {"UT-16": {"make": "Phoenix", "ordering_code": "3044199"}},
            "busbars": {"PE": {"description": "PE busbar"}},
            "housekeeping": {
                "lamp": ref,
                "door_switch": ref,
                "fan": {"part_id": "X", "airflow_m3h": 110.0},
                "vent_filter": ref,
                "thermostat": ref,
                "ipr_kit": ref,
                "change_over_diodes": {"negative": "X", "positive": "X"},
                "socket": {"part_id": "X", "rating_a": 10},
            },
        },
    }


def device(**overrides: Any) -> DeviceType:
    data = switch_dict()
    data.update(overrides)
    return DeviceType.model_validate(data)


def test_l1_switch_record_from_spec_validates() -> None:
    d = DeviceType.model_validate(switch_dict())
    assert d.part_id == "RST2228-L1-24MM"
    assert d.category == "network_switch"
    assert d.code == SWITCH_CODE
    assert d.unit_power_w == 77
    assert d.voltage_v == 125
    assert d.supply_type == "VDC"
    assert d.load_type == "CONTINUOUS"
    assert d.power_supplies == 2
    assert d.min_branch_mcb_a == 2
    assert d.hwio_points == 1
    assert d.excluded_from_power is False
    assert [(p.count, p.speed, p.media, p.kind) for p in d.ports] == [
        (24, "100M", "MM", "fixed"),
        (4, "1G", None, "sfp_slot"),
    ]


def test_di_inputs_default_to_zero_and_are_non_negative() -> None:
    assert device().di_inputs == 0
    assert device(di_inputs=24).di_inputs == 24
    with pytest.raises(ValidationError, match="di_inputs"):
        device(di_inputs=-1)


def test_code_falls_back_to_model_when_no_ordering_code() -> None:
    assert device(ordering_code=None).code == "RST-2228"


def test_child_part_may_omit_make_and_model() -> None:
    data = passive_dict()
    del data["make"], data["model"]
    part = DeviceType.model_validate(data)
    assert (part.make, part.model) == (None, None)
    no_make = passive_dict()
    del no_make["make"]
    assert DeviceType.model_validate(no_make).make is None


def test_code_is_none_without_ordering_code_or_model() -> None:
    assert device(ordering_code=None, model=None).code is None
    assert device(ordering_code="X-1", model=None).code == "X-1"


def test_passive_part_defaults_to_excluded_from_power() -> None:
    assert DeviceType.model_validate(passive_dict()).excluded_from_power is True


def test_explicit_excluded_from_power_is_kept() -> None:
    assert device(excluded_from_power=True, power_supplies=0).excluded_from_power is True


@pytest.mark.parametrize("missing", ["supply_type", "unit_power_w", "load_type"])
def test_powered_device_requires_supply_power_and_load_type(missing: str) -> None:
    data = switch_dict()
    del data[missing]
    data["excluded_from_power"] = False
    with pytest.raises(ValidationError, match=missing):
        DeviceType.model_validate(data)


def test_dual_feed_requires_vdc() -> None:
    with pytest.raises(ValidationError, match="VDC"):
        device(supply_type="VAC", voltage_v=230)


def test_excluded_device_cannot_have_power_supplies() -> None:
    with pytest.raises(ValidationError, match="power_supplies"):
        device(excluded_from_power=True)


def test_cores_child_requires_parent_cores() -> None:
    data = passive_dict()
    data["children"] = [{"part_id": "PIGTAIL", "qty": "cores"}]
    with pytest.raises(ValidationError, match="cores"):
        DeviceType.model_validate(data)
    data["cores"] = 12
    assert DeviceType.model_validate(data).children[0].qty == "cores"


def test_child_quantity_defaults_to_one() -> None:
    data = passive_dict()
    data["children"] = [{"part_id": "SPOOL"}]
    assert DeviceType.model_validate(data).children[0].qty == 1


def test_unknown_key_is_rejected() -> None:
    with pytest.raises(ValidationError) as excinfo:
        device(colour="red")
    assert [e["type"] for e in excinfo.value.errors()] == ["extra_forbidden"]


def test_device_is_frozen() -> None:
    d = device()
    with pytest.raises(ValidationError):
        setattr(d, "make", "Other")  # noqa: B010


def test_description_template_rejects_unknown_placeholder() -> None:
    with pytest.raises(ValidationError, match="'colour'"):
        device(description_template="LAN-{lan} {colour}")


def test_tag_pattern_rejects_unknown_placeholder() -> None:
    with pytest.raises(ValidationError, match="'colour'"):
        device(tag_pattern="{prefix}-{colour}")
    assert device(tag_pattern="{prefix}-{level}{type}-{lan}{nn}").tag_pattern is not None


def test_part_id_rejects_spaces() -> None:
    with pytest.raises(ValidationError):
        device(part_id="bad id")


def test_fixed_port_group_requires_media() -> None:
    with pytest.raises(ValidationError, match="media"):
        PortGroup.model_validate({"count": 4, "speed": "1G", "kind": "fixed"})
    assert PortGroup.model_validate({"count": 4, "speed": "1G", "kind": "sfp_slot"}).media is None


def test_port_speed_values_are_the_yaml_strings() -> None:
    assert PortGroup.model_validate({"count": 1, "speed": "10G", "kind": "sfp_slot"}).speed == "10G"
    with pytest.raises(ValidationError):
        PortGroup.model_validate({"count": 1, "speed": "10", "kind": "sfp_slot"})


def test_slot_strip_requires_first_slot() -> None:
    with pytest.raises(ValidationError, match="first_slot"):
        TerminalRule.model_validate({"strip": "XDIP{slot}", "block": "UT-2.5-MTD", "count": 58})
    rule = TerminalRule.model_validate(
        {"strip": "XDIP{slot}", "block": "UT-2.5-MTD", "count": 58, "first_slot": "A"}
    )
    assert rule.first_slot == "A"


def test_first_slot_without_slot_placeholder_is_rejected() -> None:
    with pytest.raises(ValidationError, match="slot"):
        TerminalRule.model_validate(
            {"strip": "XRTAC-C{n}", "block": "UT-2.5-MT", "count": 5, "first_slot": "A"}
        )


@pytest.mark.parametrize("bad", ["a", "AB", "1", ""])
def test_first_slot_must_be_one_uppercase_letter(bad: str) -> None:
    with pytest.raises(ValidationError):
        TerminalRule.model_validate(
            {"strip": "XDIP{slot}", "block": "UT", "count": 1, "first_slot": bad}
        )


def test_terminal_strip_rejects_unknown_placeholder() -> None:
    with pytest.raises(ValidationError, match="'colour'"):
        TerminalRule.model_validate({"strip": "X{colour}", "block": "UT", "count": 1})


def test_terminal_rule_defaults_per_unit() -> None:
    rule = TerminalRule.model_validate({"strip": "XRTAC-C{n}", "block": "UT", "count": 5})
    assert rule.per == "unit"
    assert rule.first_slot is None


def mcb(**overrides: Any) -> McbCatalogue:
    data = copy.deepcopy(minimal_library_dict()["catalogues"]["mcb"])
    data.update(overrides)
    return McbCatalogue.model_validate(data)


def test_mcb_code_for_rating() -> None:
    cat = mcb()
    assert cat.code_for(1) == "A9F74201"
    assert cat.code_for(16) == "A9F74216"
    assert cat.poles == 2
    with pytest.raises(ValueError, match="3"):
        cat.code_for(3)


def test_mcb_ratings_must_increase() -> None:
    with pytest.raises(ValidationError, match="increasing"):
        mcb(ratings_a=[2, 1])
    with pytest.raises(ValidationError, match="increasing"):
        mcb(ratings_a=[2, 2])
    with pytest.raises(ValidationError):
        mcb(ratings_a=[])


def test_mcb_code_pattern_must_use_only_rating() -> None:
    with pytest.raises(ValidationError, match="'amps'"):
        mcb(code_pattern="A9F{amps}")
    with pytest.raises(ValidationError, match="rating"):
        mcb(code_pattern="A9F74201")
    with pytest.raises(ValidationError, match="code_pattern"):
        mcb(code_pattern="A9F{rating:s}")


@pytest.mark.parametrize("pattern", ["A{rating.foo}", "A{rating[0]}", "A{rating!z}"])
def test_mcb_code_pattern_rejects_access_that_cannot_be_formatted(pattern: str) -> None:
    with pytest.raises(ValidationError, match="code_pattern cannot be formatted"):
        mcb(code_pattern=pattern)


def test_library_get_returns_device_or_none() -> None:
    lib = Library.model_validate(minimal_library_dict())
    found = lib.get("SFP-1G-SM")
    assert found is not None
    assert found.model == "SFP-1G-SM"
    assert lib.get("NOPE") is None
    assert lib.part_ids() == ["RST2228-L1-24MM", "SFP-1G-SM"]


def test_library_requires_devices_and_catalogue_entries() -> None:
    data = minimal_library_dict()
    data["devices"] = []
    with pytest.raises(ValidationError):
        Library.model_validate(data)
    data = minimal_library_dict()
    data["catalogues"]["terminal_blocks"] = {}
    with pytest.raises(ValidationError):
        Library.model_validate(data)
    data = minimal_library_dict()
    data["catalogues"]["busbars"] = {}
    with pytest.raises(ValidationError):
        Library.model_validate(data)


def test_housekeeping_fan_needs_airflow_and_socket_needs_rating() -> None:
    data = minimal_library_dict()
    del data["catalogues"]["housekeeping"]["fan"]["airflow_m3h"]
    with pytest.raises(ValidationError, match="airflow_m3h"):
        Library.model_validate(data)
    data = minimal_library_dict()
    data["catalogues"]["housekeeping"]["socket"]["rating_a"] = 0
    with pytest.raises(ValidationError, match="rating_a"):
        Library.model_validate(data)


def test_door_switch_is_optional_when_the_lamp_part_includes_it() -> None:
    data = minimal_library_dict()
    del data["catalogues"]["housekeeping"]["door_switch"]
    assert Library.model_validate(data).catalogues.housekeeping.door_switch is None


def test_change_over_diodes_name_negative_and_positive_parts() -> None:
    data = minimal_library_dict()
    data["catalogues"]["housekeeping"]["change_over_diodes"] = {
        "negative": "COD-NEG",
        "positive": "COD-POS",
    }
    diodes = Library.model_validate(data).catalogues.housekeeping.change_over_diodes
    assert (diodes.negative, diodes.positive) == ("COD-NEG", "COD-POS")
    data["catalogues"]["housekeeping"]["change_over_diodes"] = {"part_id": "COD-NEG"}
    with pytest.raises(ValidationError, match="positive"):
        Library.model_validate(data)


def test_height_u_defaults_to_none_and_accepts_zero() -> None:
    assert device().height_u is None
    assert device(height_u=0).height_u == 0
    assert device(height_u=2).height_u == 2


def test_height_u_rejects_negative() -> None:
    with pytest.raises(ValidationError, match="height_u"):
        device(height_u=-1)


def test_port_group_usable_for_defaults_to_any_and_rejects_other() -> None:
    group = {"count": 24, "speed": "1G", "media": "RJ45", "kind": "fixed"}
    assert PortGroup.model_validate(group).usable_for == "any"
    assert PortGroup.model_validate({**group, "usable_for": "ied"}).usable_for == "ied"
    with pytest.raises(ValidationError, match="usable_for"):
        PortGroup.model_validate({**group, "usable_for": "field"})


def test_catalogue_enclosure_u_defaults_to_42() -> None:
    assert Library.model_validate(minimal_library_dict()).catalogues.enclosure_u == 42


def test_terminal_rule_description_uses_strip_placeholders() -> None:
    rule = TerminalRule.model_validate(
        {
            "strip": "XDIP{slot}",
            "block": "UT-2.5-MT",
            "count": 58,
            "first_slot": "D",
            "description": 'Knife Disconnect Terminal Blocks For Axion "{slot} Slot" (DI)',
        }
    )
    assert rule.description is not None
    assert rule.description.format(slot="D") == (
        'Knife Disconnect Terminal Blocks For Axion "D Slot" (DI)'
    )
    plain = {"strip": "X1", "block": "UT-16", "count": 4}
    assert TerminalRule.model_validate(plain).description is None
    with pytest.raises(ValidationError, match="description"):
        TerminalRule.model_validate(plain | {"description": "Blocks {colour}"})


def test_busbar_tag_is_optional() -> None:
    assert Busbar(description="PE").tag is None
    assert Busbar(description="PE", tag="AC SAFETY POWER-GROUND").tag == "AC SAFETY POWER-GROUND"


@pytest.mark.parametrize("category", ["kvm", "console"])
def test_kvm_and_console_categories_parse(category: str) -> None:
    assert DeviceType.model_validate({**switch_dict(), "category": category}).category == category


@pytest.mark.parametrize(
    "field",
    [
        {"derived_from": "RST2228-L1-24MM"},
        {"sfp_choice": [{"speed": "1G", "media": "MM", "part_id": "SFP-1"}]},
    ],
)
def test_a_library_file_cannot_hold_derived_parts(field: dict[str, Any]) -> None:
    data = minimal_library_dict()
    data["devices"][0] = {**data["devices"][0], **field}
    with pytest.raises(ValidationError, match="is set by the loader"):
        Library.model_validate(data)


@pytest.mark.parametrize("speed", ["2.5G", "5G", "25G"])
def test_a_port_group_can_describe_2_5g_5g_and_25g_ports(speed: str) -> None:
    group = PortGroup.model_validate({"count": 4, "speed": speed, "kind": "sfp_slot"})

    assert group.speed == speed


@pytest.mark.parametrize("speed", ["2.5G", "5G", "25G"])
def test_new_port_speeds_are_never_sfp_picks(speed: str) -> None:
    with pytest.raises(ValidationError, match="not sized for SFPs"):
        SfpChoice.model_validate({"speed": speed, "media": "MM", "part_id": "SFP-X"})


# ADR 0037: record lifecycle and sources


def test_state_defaults_to_released_so_existing_libraries_mean_what_they_did() -> None:
    part = device()
    assert part.state == "released"
    assert part.successor is None
    assert part.sources == {}


@pytest.mark.parametrize("state", ["draft", "reviewed", "released", "obsolete"])
def test_state_is_one_of_the_four_lifecycle_states(state: str) -> None:
    assert device(state=state).state == state


def test_unknown_state_is_refused() -> None:
    with pytest.raises(ValidationError, match="state"):
        device(state="approved")


def test_successor_only_on_an_obsolete_part() -> None:
    assert device(state="obsolete", successor="SFP-1G-SM").successor == "SFP-1G-SM"
    with pytest.raises(ValidationError, match="successor is only for an obsolete part"):
        device(state="released", successor="SFP-1G-SM")


def test_successor_is_not_the_part_itself() -> None:
    with pytest.raises(ValidationError, match="its own successor"):
        device(state="obsolete", successor="RST2228-L1-24MM")


def test_source_per_sized_field() -> None:
    sources = {
        "unit_power_w": {"kind": "datasheet", "ref": "RST2228 p. 12", "date": "2026-10-31"},
        "ports": {"kind": "contractor", "ref": "devices.csv 2026-10-31"},
    }
    part = device(sources=sources)
    assert part.sources["unit_power_w"].kind == "datasheet"
    assert str(part.sources["unit_power_w"].date) == "2026-10-31"
    assert part.sources["ports"].date is None


@pytest.mark.parametrize("kind", ["datasheet", "contractor", "assumed", "measured"])
def test_source_kind_is_one_of_four(kind: str) -> None:
    part = device(sources={"unit_power_w": {"kind": kind, "ref": "x"}})
    assert part.sources["unit_power_w"].kind == kind


def test_source_kind_outside_the_four_is_refused() -> None:
    with pytest.raises(ValidationError):
        device(sources={"unit_power_w": {"kind": "guess", "ref": "x"}})


def test_source_needs_a_ref() -> None:
    with pytest.raises(ValidationError):
        device(sources={"unit_power_w": {"kind": "assumed", "ref": ""}})


def test_source_only_for_a_sized_field() -> None:
    with pytest.raises(ValidationError):
        device(sources={"make": {"kind": "datasheet", "ref": "x"}})


def test_source_for_an_unset_field_is_refused() -> None:
    with pytest.raises(ValidationError, match="a source for inrush_a, which the part leaves unset"):
        device(sources={"inrush_a": {"kind": "datasheet", "ref": "x"}})
    with pytest.raises(ValidationError, match="ports, which the part leaves unset"):
        DeviceType.model_validate(
            {**passive_dict(), "sources": {"ports": {"kind": "datasheet", "ref": "x"}}}
        )


def test_height_zero_is_a_set_value_and_takes_a_source() -> None:
    part = device(height_u=0, sources={"height_u": {"kind": "datasheet", "ref": "DIN rail"}})
    assert part.sources["height_u"].ref == "DIN rail"


def test_change_metadata_is_optional() -> None:
    part = device(changed_by="ali", changed_on="2026-11-03", note="power from datasheet")
    assert (part.changed_by, str(part.changed_on), part.note) == (
        "ali",
        "2026-11-03",
        "power from datasheet",
    )


# M81: function tags for library search


def test_function_tags_default_to_none_and_are_trimmed() -> None:
    assert device().tags == []
    assert device(tags=["  L1 access switch ", "24-port"]).tags == ["L1 access switch", "24-port"]


def test_a_blank_function_tag_is_refused() -> None:
    with pytest.raises(ValidationError, match="tags"):
        device(tags=["24-port", "  "])


# M98, ADR 0042: the rated operating temperature of a part


def test_operating_temperature_is_optional_and_unset_by_default() -> None:
    assert device().operating_temp_c is None


def test_operating_temperature_gives_its_lowest_and_highest_degrees_c() -> None:
    rated = device(operating_temp_c={"min": -40, "max": 85}).operating_temp_c

    assert rated is not None
    assert (rated.min, rated.max) == (-40, 85)


@pytest.mark.parametrize("ends", [{"min": 85, "max": -40}, {"min": 70, "max": 70}])
def test_operating_temperature_min_is_below_its_max(ends: dict[str, int]) -> None:
    with pytest.raises(ValidationError, match="lowest operating temperature must be below"):
        device(operating_temp_c=ends)


@pytest.mark.parametrize("ends", [{"min": -40}, {"max": 85}])
def test_operating_temperature_needs_both_ends(ends: dict[str, int]) -> None:
    with pytest.raises(ValidationError, match="operating_temp_c"):
        device(operating_temp_c=ends)
