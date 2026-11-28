"""Checks on the researched device database in data/device-db/.

The database adds datasheet facts and alternative brands to the parts of the example
project's device library (spec: Inputs the tool needs, 1. Device library). It keys on
the library's part ids and does not repeat library fields. These tests pin its shape so
later edits keep every record complete and sourced.
"""

from pathlib import Path
from typing import Any

import pytest
import yaml

TIERS = ("low", "mid", "high")
VERIFIED_LEVELS = {"confirmed", "partial", "unverified"}
KINDS = {"device", "catalogue"}
MOUNTING_KINDS = {"rack", "din_rail", "plug_in", "enclosure", "external"}
PORT_ROLES = {"ied", "uplink", "any"}
PORT_GROUP_KEYS = {"ports", "count", "speed", "media", "kind", "usable_for"}
PORT_SPEEDS = {"100M", "1G", "10G"}
PORT_KINDS = {"fixed", "sfp_slot"}

REPO = Path(__file__).resolve().parents[2]
DB_DIR = REPO / "data" / "device-db"
LIBRARY = yaml.safe_load((REPO / "examples" / "library.yaml").read_text(encoding="utf-8"))

# Catalogue ids are local to the database; each names the library catalogue entries it
# describes in `library_refs`. Enclosures are per panel in the library, so have none.
EXPECTED_CATALOGUE_IDS = {
    "ENCL-RAWABI-2100", "ENCL-RITTAL-PC5386",
    "MCB-A9F74201", "MCB-A9F74202", "MCB-A9F74206", "MCB-A9F74210", "MCB-A9F74216",
    "AUX-A9A26924", "TB-UT-16", "TB-UT-2.5-MTD", "TB-UT-2.5-MT",
    "BUSBAR-AC-SAFETY-GND", "BUSBAR-INSTRUMENT-GND",
}  # fmt: skip


# Originals only the shipped library has (plan Q38): the contractor's parts and those researched
# in data/device-db, such as the RedBox and media converter of ADR 0038 (finding 34)
SHIPPED_ONLY = {
    d["part_id"]
    for d in yaml.safe_load(
        (REPO / "data" / "library" / "additions.yaml").read_text(encoding="utf-8")
    )["devices"]
    if "tier" not in d
}


def _originals() -> list[dict[str, Any]]:
    # The parts the device database describes; the alternatives made from its tiers
    # (M14) carry a `tier` and are not records of their own.
    return [d for d in LIBRARY["devices"] if "tier" not in d]


def _library_device_ids() -> set[str]:
    ids: set[str] = set()
    for device in _originals():
        ids.add(device["part_id"])
        ids.update(child["part_id"] for child in device.get("children", []))
        ids.update(item["part_id"] for item in device.get("loose_items", []))
    for entry in LIBRARY["catalogues"]["housekeeping"].values():
        ids.update(v for k, v in entry.items() if k in {"part_id", "negative", "positive"})
    return ids


def _library_switches() -> dict[str, dict[str, Any]]:
    return {d["part_id"]: d for d in _originals() if d["category"] == "network_switch"}


def _library_catalogue_refs() -> set[str]:
    catalogues = LIBRARY["catalogues"]
    refs = {f"mcb.{rating}" for rating in catalogues["mcb"]["ratings_a"]}
    refs.add("aux_contact")
    refs.update(f"terminal_blocks.{key}" for key in catalogues["terminal_blocks"])
    refs.update(f"busbars.{key}" for key in catalogues["busbars"])
    return refs


# Files of records added by plan M102 and M104 under Q112 (a): parts the example library does not
# have, with none, one or two alternative brands and a tier only where a distinct part exists.
# library-parts turns them into shipped-library parts (M103, M105); the example library never gets
# them (Q38).
FEATURE_FILES = {
    "fibre-feature-parts.yaml",
    "housekeeping-feature-parts.yaml",
    "mcb-ratings.yaml",
    "new-class-parts.yaml",
}


def _load_records() -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for path in sorted(DB_DIR.glob("*.yaml")):
        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
        records.extend(doc["records"])
    return records


RECORDS = _load_records()
FEATURE_RECORDS = [
    record
    for name in sorted(FEATURE_FILES)
    for record in yaml.safe_load((DB_DIR / name).read_text(encoding="utf-8"))["records"]
]
FEATURE_IDS = {r["part_id"] for r in FEATURE_RECORDS}
FEATURE_CATALOGUE_IDS = {r["part_id"] for r in FEATURE_RECORDS if r["kind"] == "catalogue"}
FEATURE_REFS = {ref for r in FEATURE_RECORDS for ref in r.get("library_refs", [])}


def _ids(records: list[dict[str, Any]]) -> list[str]:
    return [r["part_id"] for r in records]


def test_part_ids_are_unique() -> None:
    ids = _ids(RECORDS)
    assert len(ids) == len(set(ids))


def test_device_records_match_the_example_library_parts_both_ways() -> None:
    devices = {r["part_id"] for r in RECORDS if r["kind"] == "device"}
    assert devices - SHIPPED_ONLY - FEATURE_IDS == _library_device_ids()


def test_catalogue_records_cover_every_library_catalogue_entry() -> None:
    catalogues = [r for r in RECORDS if r["kind"] == "catalogue"]
    assert {r["part_id"] for r in catalogues} == EXPECTED_CATALOGUE_IDS | FEATURE_CATALOGUE_IDS
    refs = [ref for r in catalogues for ref in r.get("library_refs", [])]
    assert len(refs) == len(set(refs))
    assert set(refs) == _library_catalogue_refs() | FEATURE_REFS


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_record_kind_and_verified_level_are_known(record: dict[str, Any]) -> None:
    assert record["kind"] in KINDS
    assert record["verified"] in VERIFIED_LEVELS


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_record_does_not_repeat_library_fields(record: dict[str, Any]) -> None:
    assert record["description"]
    assert not {"model", "ordering_code", "unit_power_w", "category"} & record.keys()


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_record_cites_at_least_one_source_url(record: dict[str, Any]) -> None:
    sources = record["sources"]
    assert sources
    assert all(str(url).startswith(("http://", "https://")) for url in sources)


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_two_alternative_brands_each_with_low_mid_high_part(record: dict[str, Any]) -> None:
    alternatives = record["alternatives"]
    if record["part_id"] in FEATURE_IDS:  # Q112 (a): none, one or two brands
        assert len(alternatives) <= 2
    else:
        assert len(alternatives) == 2
    for alt in alternatives:
        assert alt["make"]
        assert tuple(alt["tiers"]) == TIERS
        for tier in TIERS:
            part = alt["tiers"][tier]
            assert part.get("model"), f"{alt['make']} {tier} has no model"
            assert isinstance(part["verified"], bool)


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_a_tier_repeats_a_lower_tier_part_only_when_marked_same_as(
    record: dict[str, Any],
) -> None:
    for alt in record["alternatives"]:
        seen: dict[tuple[str, str], str] = {}
        for tier in TIERS:
            part = alt["tiers"][tier]
            key = (part["model"], part.get("ordering_code", ""))
            if key in seen:
                assert part.get("same_as") == seen[key], f"{alt['make']} {tier}"
            else:
                assert "same_as" not in part
                seen[key] = tier


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_alternative_brands_differ_from_original_and_each_other(record: dict[str, Any]) -> None:
    makes = [str(alt["make"]).casefold() for alt in record["alternatives"]]
    assert len(set(makes)) == len(makes)
    if record["part_id"] not in FEATURE_IDS:
        assert len(makes) == 2
    original = str(record.get("make") or "").casefold()
    if original:
        assert not any(original in make or make in original for make in makes)


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_record_states_mounting_and_whole_rack_units(record: dict[str, Any]) -> None:
    datasheet = record["datasheet"]
    assert datasheet["mounting_kind"] in MOUNTING_KINDS
    height = datasheet["height_u"]
    assert type(height) is int
    if datasheet["mounting_kind"] == "rack":
        assert height >= 1
    else:
        assert height == 0


@pytest.mark.parametrize("part_id", sorted(_library_switches()))
def test_switch_lists_port_groups_with_a_role_for_the_sizer(part_id: str) -> None:
    record = next(r for r in RECORDS if r["part_id"] == part_id)
    groups = record["datasheet"]["port_groups"]
    assert groups
    for group in groups:
        assert group.keys() >= PORT_GROUP_KEYS, group
        assert group["usable_for"] in PORT_ROLES
        assert group["speed"] in PORT_SPEEDS
        assert group["kind"] in PORT_KINDS
        assert type(group["count"]) is int
        assert group["count"] > 0
    assert any(g["usable_for"] in {"ied", "any"} for g in groups)
    assert any(g["usable_for"] in {"uplink", "any"} for g in groups)


def test_only_switches_carry_port_groups() -> None:
    # a new record (plan M104, Q112 (a)) may list the port groups of a router, converter or server
    with_groups = {r["part_id"] for r in RECORDS if "port_groups" in r["datasheet"]} - FEATURE_IDS
    assert with_groups == set(_library_switches())


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_datasheet_figures_are_numbers_and_flags_are_booleans(record: dict[str, Any]) -> None:
    datasheet = record["datasheet"]
    assert datasheet["summary"]
    power = datasheet.get("power", {})
    figures = [power.get("typical_w"), power.get("max_w")]
    figures += [datasheet.get("rack_units"), datasheet.get("weight_kg")]
    figures += list(datasheet.get("dimensions_mm", {}).values())
    figures += list(datasheet.get("operating_temp_c", {}).values())
    for alt in record["alternatives"]:
        figures += [part.get("unit_power_w") for part in alt["tiers"].values()]
    assert all(_is_number(v) for v in figures if v is not None)
    assert isinstance(power.get("redundant_psu", False), bool)


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_record_writes_no_null_values(record: dict[str, Any]) -> None:
    def nulls(node: object, path: str) -> list[str]:
        if node is None:
            return [path]
        if isinstance(node, dict):
            return [p for k, v in node.items() for p in nulls(v, f"{path}.{k}")]
        if isinstance(node, list):
            return [p for i, v in enumerate(node) for p in nulls(v, f"{path}[{i}]")]
        return []

    assert nulls(record, record["part_id"]) == []


SUPPLY_TYPES = {"VDC", "VAC", "none"}
POWER_BASES = {"datasheet_max", "datasheet_typical", "computed", "assumed"}


def _tiers(record: dict[str, Any]) -> list[dict[str, Any]]:
    return [tier for alt in record["alternatives"] for tier in alt["tiers"].values()]


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_every_alternative_states_its_mounting_and_supply(record: dict[str, Any]) -> None:
    for tier in _tiers(record):
        assert tier["mounting_kind"] in MOUNTING_KINDS, tier["model"]
        assert tier["supply_type"] in SUPPLY_TYPES, tier["model"]
        if tier["mounting_kind"] != "rack":
            assert tier["height_u"] == 0, tier["model"]
        elif "height_u" in tier:
            assert tier["height_u"] >= 1, tier["model"]


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_a_powered_alternative_says_where_its_power_figure_comes_from(
    record: dict[str, Any],
) -> None:
    for tier in _tiers(record):
        if tier["supply_type"] == "none":
            assert not {"voltage_v", "inrush_a", "input_v_min"} & tier.keys(), tier["model"]
        elif "unit_power_w" in tier:
            assert tier["power_basis"] in POWER_BASES, tier["model"]
        else:  # finding 30: what was searched, when no figure is published
            assert tier["power_basis"] == "not_given", tier["model"]
            assert tier["power_note"], tier["model"]
        if "inrush_a" in tier:
            assert tier["inrush_basis"] in {"datasheet", "assumed"}, tier["model"]


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_a_dc_input_range_contains_the_nominal_voltage(record: dict[str, Any]) -> None:
    for part in [record["datasheet"], *_tiers(record)]:
        if "input_v_min" in part:
            assert part["input_v_min"] < part["input_v_max"]
            if part.get("supply_type") == "VDC":
                assert part["input_v_min"] <= part["voltage_v"] <= part["input_v_max"]


MCB_RECORDS = [r for r in RECORDS if r["part_id"].startswith("MCB-")]


@pytest.mark.parametrize("record", MCB_RECORDS, ids=_ids(MCB_RECORDS))
def test_every_mcb_states_its_trip_curve_and_dc_magnetic_multiple(record: dict[str, Any]) -> None:
    for ratings in [record["datasheet"]["ratings"], *(t["ratings"] for t in _tiers(record))]:
        assert ratings["trip_curve"] == "C"
        assert ratings["magnetic_trip_multiple_dc"] >= ratings["magnetic_trip_multiple"]
    assert "same_brand_dc_range" in record["datasheet"]["ratings"]


def _tier(part_id: str, make: str, tier: str) -> dict[str, Any]:
    record = next(r for r in RECORDS if r["part_id"] == part_id)
    alternative = next(a for a in record["alternatives"] if a["make"] == make)
    return dict(alternative["tiers"][tier])


def test_finding_30_the_scalance_and_arbiter_tiers_have_their_datasheet_power() -> None:
    scalance = _tier("SEL-2730M-EXT", "Siemens", "low")
    arbiter = _tier("SEL-2488", "Arbiter Systems", "mid")

    assert scalance["ordering_code"] == "6GK5324-4GG10-4JR2"  # the EEC code, finding 27
    assert (scalance["unit_power_w"], scalance["supply_type"], scalance["voltage_v"]) == (
        42,
        "VDC",
        125,
    )
    assert (scalance["input_v_min"], scalance["input_v_max"]) == (60, 250)
    assert (arbiter["unit_power_w"], arbiter["power_basis"]) == (30, "datasheet_max")


def test_finding_31_the_sicam_di_modules_give_16_inputs_each() -> None:
    # SEL-2244-2's Siemens tiers: one DI-8112, two DI-8112, two DI-8113.
    inputs = [_tier("SEL-2244-2", "Siemens", tier).get("di_inputs") for tier in TIERS]

    assert inputs == [16, 32, 32]


@pytest.mark.parametrize("record", RECORDS, ids=_ids(RECORDS))
def test_ali_9_a_powered_tier_without_inrush_says_none_is_published(
    record: dict[str, Any],
) -> None:
    for tier in _tiers(record):
        if tier["supply_type"] != "none" and "inrush_a" not in tier:
            assert tier.get("inrush_basis") == "not_given", tier["model"]


# --- Plan M102: records for the parts that complete features (Q111, Q112) ---------------------

SHIPPED = yaml.safe_load(
    (REPO / "data" / "library" / "psa-devices.yaml").read_text(encoding="utf-8")
)
SHIPPED_IDS = {d["part_id"] for d in SHIPPED["devices"]}
FEATURE_BY_ID = {r["part_id"]: r for r in FEATURE_RECORDS}


def test_m102_a_patch_cord_gives_fibre_connector_and_length_in_metres() -> None:
    cords = {pid: r for pid, r in FEATURE_BY_ID.items() if pid.startswith("PATCH-LC-")}
    assert set(cords) == {"PATCH-LC-MM-2M", "PATCH-LC-MM-5M", "PATCH-LC-SM-2M", "PATCH-LC-SM-5M"}
    for pid, record in cords.items():
        ratings = record["datasheet"]["ratings"]
        assert ratings["length_m"] == int(pid.removesuffix("M").rsplit("-", 1)[1])
        assert ratings["fibre_type"].startswith("OM3" if "-MM-" in pid else "OS2")
        assert ratings["connector"] == "LC duplex to LC duplex"
        code = record["datasheet"]["ordering_code_decoded"]["ordering_code"]
        assert code.endswith(f"NM00{ratings['length_m']}")


def test_m102_the_heater_states_its_ac_watts_supply_mounting_and_temperature() -> None:
    heater = FEATURE_BY_ID["SK3105-HEATER"]["datasheet"]
    assert heater["power"]["max_w"] == 100
    assert "230 V AC" in heater["power"]["input"]
    assert heater["mounting_kind"] == "din_rail"
    assert heater["operating_temp_c"] == {"min": -33, "max": 65}
    assert heater["inrush_basis"] == "datasheet"


def test_m102_a_part_without_a_published_power_figure_records_none() -> None:
    # The hygrostat and the door switch are contacts: no consumption is given, so none is invented.
    for pid in ("SK3118-HYGROSTAT", "SZ4127-DOORSWITCH"):
        power = FEATURE_BY_ID[pid]["datasheet"]["power"]
        assert "typical_w" not in power
        assert "max_w" not in power


SFP_HOST_RECORDS = [
    r for r in FEATURE_RECORDS if "library_hosts" in r["datasheet"].get("ratings", {})
]


@pytest.mark.parametrize("record", SFP_HOST_RECORDS, ids=_ids(SFP_HOST_RECORDS))
def test_m102_an_sfp_names_its_library_hosts_by_part_id(record: dict[str, Any]) -> None:
    hosts = record["datasheet"]["ratings"]["library_hosts"]
    assert hosts
    assert set(hosts) <= SHIPPED_IDS
    assert record["datasheet"]["mounting_kind"] == "plug_in"


def test_m102_the_sel_sfps_are_listed_for_the_sel_switches_only() -> None:
    sel = [r for pid, r in FEATURE_BY_ID.items() if pid.startswith("SEL-81")]
    assert len(sel) == 6
    for record in sel:
        hosts = record["datasheet"]["ratings"]["library_hosts"]
        assert set(hosts) <= {"SEL-2730M-EXT", "SEL-2743", "SEL-2744"}
        assert record["make"] == "SEL"


def test_m102_a_ruggedcom_part_takes_the_make_siemens() -> None:
    # Q99 (a), ADR 0043: Siemens as the make, RUGGEDCOM in the model
    for pid in ("SFP-100M-LX-SM", "SFP-10G-LR-SM"):
        record = FEATURE_BY_ID[pid]
        assert record["make"] == "Siemens"
        assert "RUGGEDCOM" in record["datasheet"]["full_name"]


def test_m102_mcb_ratings_are_above_16_a_and_cover_all_six_shipped_sets() -> None:
    mcbs = sorted(pid for pid in FEATURE_BY_ID if pid.startswith("MCB-"))
    assert mcbs == [f"MCB-A9F742{n}" for n in (20, 25, 32, 40, 63)]
    for pid in mcbs:
        n = int(pid[-2:])
        record = FEATURE_BY_ID[pid]
        ratings = record["datasheet"]["ratings"]
        assert record["library_refs"] == [f"mcb.{n}"]
        assert ratings["rated_current_a"] == n > 16
        assert {"same_brand_dc_range", "hager_mcn", "hager_ncn"} <= ratings.keys()
        assert ratings["hager_mcn"]["ordering_code"] == f"MCN2{n:02d}"
        assert ratings["hager_ncn"]["ordering_code"] == f"NCN2{n:02d}A"
        abb = next(a for a in record["alternatives"] if a["make"] == "ABB")["tiers"]["low"]
        siemens = next(a for a in record["alternatives"] if a["make"] == "Siemens")["tiers"]["low"]
        assert abb["ordering_code"] == f"2CDS272061R0{n:02d}4"
        assert siemens["ordering_code"] == f"5SY52{n:02d}-7"


def test_q138_the_abb_32_a_code_is_verified_from_the_makers_catalogue() -> None:
    """M102 built this code from the S 200 M UC pattern and left it unverified; the maker's
    catalogue now confirms it, and the note says where."""
    record = FEATURE_BY_ID["MCB-A9F74232"]
    abb = next(a for a in record["alternatives"] if a["make"] == "ABB")
    low = abb["tiers"]["low"]
    assert low["verified"] is True
    assert "1SXU400144L0201" in low["notes"]
    assert "2CDS272061R0324" in low["notes"]
    assert record["datasheet"]["ratings"]["same_brand_dc_range"]["available"] is False


def test_m102_hubbell_cores_cover_the_twenty_loaded_feur_shelves() -> None:
    cores = FEATURE_BY_ID["HUBBELL-FEUR-SHELVES"]["datasheet"]["ratings"]["cores_by_part_id"]
    additions = yaml.safe_load(
        (REPO / "data" / "library" / "additions.yaml").read_text(encoding="utf-8")
    )["devices"]
    shelves = {d["part_id"] for d in additions if d["part_id"].startswith("HUBBELL-FEUR")}
    assert set(cores) == shelves - {"HUBBELL-FEURFSPD"}
    for pid, count in cores.items():
        assert count in (12, 24, 48)
        assert pid.startswith(f"HUBBELL-FEUR{count}")


def test_m102_the_redbox_and_converter_alternatives_list_port_groups() -> None:
    rspe35 = _tier("RBX-PT-G503-PHR-PTP-HV", "Hirschmann", "low")["port_groups"]
    comnet = _tier("MC-RMC41-HI-MC", "ComNet", "low")["port_groups"]
    assert sum(g["count"] for g in rspe35) == 12
    assert sum(g["count"] for g in comnet) == 2
    for group in [*rspe35, *comnet]:
        assert group.keys() >= PORT_GROUP_KEYS
        assert group["speed"] in PORT_SPEEDS
        assert group["kind"] in PORT_KINDS
        assert group["usable_for"] in PORT_ROLES


# --- Plan M104: records for new device classes (Q112, Q113, M94) -------------------------------

NEW_CLASS_RECORDS = yaml.safe_load((DB_DIR / "new-class-parts.yaml").read_text(encoding="utf-8"))[
    "records"
]
NEW_CLASS_CATEGORIES = {
    "kvm", "console", "gateway", "rtac", "gps_clock", "component", "workstation", "monitor",
    "peripheral", "redbox", "media_converter", "patch_panel", "cable", "network_switch",
    "dc_dc_converter", "dc_ac_inverter",
}  # fmt: skip


@pytest.mark.parametrize("record", NEW_CLASS_RECORDS, ids=_ids(NEW_CLASS_RECORDS))
def test_m104_a_new_class_record_names_the_library_category_it_becomes(
    record: dict[str, Any],
) -> None:
    assert record["datasheet"]["ratings"]["library_category"] in NEW_CLASS_CATEGORIES


@pytest.mark.parametrize("record", NEW_CLASS_RECORDS, ids=_ids(NEW_CLASS_RECORDS))
def test_m104_a_rack_mount_monitor_or_console_is_a_console_never_a_monitor(
    record: dict[str, Any],
) -> None:
    # M94: `monitor` and `peripheral` are desk parts the layout puts in no generated panel
    ratings = record["datasheet"]["ratings"]
    if ratings["library_category"] in {"monitor", "peripheral"}:
        assert record["datasheet"]["mounting_kind"] == "external"
    if record["datasheet"]["mounting_kind"] == "rack" and "LCD" in record["description"]:
        assert ratings["library_category"] in {"console", "kvm"}


@pytest.mark.parametrize("record", NEW_CLASS_RECORDS, ids=_ids(NEW_CLASS_RECORDS))
def test_m104_a_powered_new_part_states_supply_voltage_and_where_the_power_comes_from(
    record: dict[str, Any],
) -> None:
    ratings = record["datasheet"]["ratings"]
    assert ratings["supply_type"] in SUPPLY_TYPES
    if ratings["supply_type"] == "none":
        assert "power" not in record["datasheet"]
        return
    assert ratings["nominal_voltage_v"] > 0
    assert ratings["power_basis"] in POWER_BASES
    assert ratings["power_note"]
    assert record["datasheet"]["power"]["input"]
    assert _is_number(
        record["datasheet"]["power"].get("max_w", record["datasheet"]["power"].get("typical_w"))
    )


def test_m104_a_ruggedcom_part_takes_the_make_siemens() -> None:
    for record in NEW_CLASS_RECORDS:
        if "RUGGEDCOM" in record["datasheet"]["full_name"]:
            assert record["make"] == "Siemens"


def test_m104_every_new_network_part_lists_port_groups_the_sizing_can_read() -> None:
    network = [
        r
        for r in NEW_CLASS_RECORDS
        if r["datasheet"]["ratings"]["library_category"]
        in {"gateway", "gps_clock", "component", "network_switch", "redbox", "media_converter"}
        and r["datasheet"]["mounting_kind"] in {"rack", "din_rail"}
    ]
    assert network
    for record in network:
        groups = record["datasheet"]["port_groups"]
        assert groups, record["part_id"]
        for group in groups:
            assert group.keys() >= PORT_GROUP_KEYS, group
            assert group["speed"] in PORT_SPEEDS
            assert group["kind"] in PORT_KINDS
            assert group["usable_for"] in PORT_ROLES


def test_m104_a_kvm_or_console_record_exists_for_the_layout_rule() -> None:
    categories = {r["datasheet"]["ratings"]["library_category"] for r in NEW_CLASS_RECORDS}
    assert {"kvm", "console"} <= categories


# --- Plan M104, second run: a second gateway family, DC-input RedBoxes, converters -------------


def _new_class(part_id: str) -> dict[str, Any]:
    return next(r for r in NEW_CLASS_RECORDS if r["part_id"] == part_id)


def test_m104b_class_3_the_sicam_a8000_gateway_gives_supply_range_power_and_mounting() -> None:
    record = _new_class("SICAM-A8000-CP-8031")
    data = record["datasheet"]
    assert record["make"] == "Siemens"
    assert data["ratings"]["library_category"] == "gateway"
    assert data["ratings"]["supply_type"] == "VDC"
    assert (data["input_v_min"], data["input_v_max"]) == (82.5, 286)
    assert data["power"]["max_w"] == 12
    assert data["mounting_kind"] == "din_rail"
    assert data["height_u"] == 0
    assert data["port_groups"]


def test_m104b_class_7_each_new_redbox_and_converter_takes_125_v_dc_directly() -> None:
    expected = {
        "RBX-RSG907R-HI": ("Siemens", "redbox", 15.3, "datasheet_max"),
        "MC-RMC40-HI": ("Siemens", "media_converter", 5, "datasheet_max"),
        "MC-PTC-101-M-SC-HV": ("Moxa", "media_converter", 4.1, "computed"),
    }
    for part_id, (make, category, watts, basis) in expected.items():
        record = _new_class(part_id)
        data = record["datasheet"]
        assert record["make"] == make
        assert data["ratings"]["library_category"] == category
        assert data["ratings"]["supply_type"] == "VDC"
        assert data["ratings"]["supply_ok_125vdc"] is True
        assert data["input_v_min"] <= 125 <= data["input_v_max"]
        assert (data["input_v_min"], data["input_v_max"]) == (88, 300)
        assert data["power"]["max_w"] == watts
        assert data["ratings"]["power_basis"] == basis
        assert data["mounting_kind"] == "din_rail"
        assert data["operating_temp_c"]["min"] == -40
        assert data["port_groups"]


CONVERTER_CATEGORIES = {"dc_dc_converter", "dc_ac_inverter"}


def _converters() -> list[dict[str, Any]]:
    return [
        r
        for r in NEW_CLASS_RECORDS
        if r["datasheet"]["ratings"]["library_category"] in CONVERTER_CATEGORIES
    ]


def test_m104b_class_10_both_a_dc_dc_converter_and_a_dc_ac_inverter_are_recorded() -> None:
    categories = {r["datasheet"]["ratings"]["library_category"] for r in _converters()}
    assert categories == CONVERTER_CATEGORIES
    assert {r["part_id"] for r in _converters()} >= {
        "DCDC-QUINT4-PS-48-110DC-24DC-2-5",
        "DCDC-CP-E-24-2-5",
        "INV-CSI500-5E-FX",
    }


def test_m104b_class_10_a_converter_gives_input_output_efficiency_and_mounting() -> None:
    for record in _converters():
        data = record["datasheet"]
        ratings = data["ratings"]
        assert data["input_v_min"] <= 125 <= data["input_v_max"], record["part_id"]
        assert ratings["output_voltage_v"] in {24, 230}
        assert ratings["rated_output_w"] > 0
        assert 0 < ratings["efficiency_pct"] <= 100
        assert ratings["power_basis"] == "computed"  # input power = rated output / efficiency
        assert data["mounting"]
        assert data["mounting_kind"] in {"din_rail", "enclosure"}
        assert data["power"]["max_w"] >= ratings["rated_output_w"]
        assert record["part_id"].startswith(("DCDC-", "INV-"))


def test_m104b_class_10_the_input_power_is_the_rated_output_over_the_efficiency() -> None:
    for record in _converters():
        ratings = record["datasheet"]["ratings"]
        expected = ratings["rated_output_w"] / (ratings["efficiency_pct"] / 100)
        assert abs(record["datasheet"]["power"]["max_w"] - expected) < 0.06, record["part_id"]


def test_m104b_class_10_an_inverter_is_the_dc_ac_one_and_a_converter_gives_24_v() -> None:
    for record in _converters():
        ratings = record["datasheet"]["ratings"]
        if ratings["library_category"] == "dc_dc_converter":
            assert ratings["output_voltage_v"] == 24
        else:
            assert ratings["output_voltage_v"] == 230


def test_m104b_class_7_a_converter_input_range_is_never_the_12_to_48_v_of_the_imc_21ga() -> None:
    for record in NEW_CLASS_RECORDS:
        if record["datasheet"]["ratings"]["library_category"] in {"redbox", "media_converter"}:
            assert record["datasheet"]["input_v_max"] >= 250, record["part_id"]
