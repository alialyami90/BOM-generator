"""Step 15 check report (spec: Data model and generation order, step 15; plan M7, Q3)."""

import json
from datetime import date
from typing import Any

import pytest
from engine_factories import device, get, library, panel, powered, sfp, switch

from bomgen.checks import (
    ac_main_checks,
    apply_acceptances,
    branch_mcb_checks,
    dc_float_checks,
    dc_main_checks,
    di_capacity_check,
    document_number_checks,
    duplicate_tag_checks,
    external_ac_checks,
    external_link_checks,
    l2_link_checks,
    library_check,
    part_number_checks,
    part_source_checks,
    render_json,
    render_text,
    sfp_choice_checks,
    sfp_make_checks,
    sfp_slot_checks,
    untagged_device_checks,
    unused_acceptances,
    ventilation_checks,
)
from bomgen.engine.mcb import mcb_line
from bomgen.engine.units import expand_devices
from bomgen.library_store.store import LibraryRef
from bomgen.models.bom import BomLine, Group, LooseTable, PanelBom
from bomgen.models.calc import (
    BranchMcb,
    CabinetThermal,
    DcMains,
    ForcedVentCheck,
    HeatResult,
    HousekeepingBranch,
    LineUpCheck,
    NaturalConvCheck,
)
from bomgen.models.library import (
    CatalogueChoice,
    Library,
    Media,
    PortSpeed,
    SfpChoice,
    resolve_catalogues,
)
from bomgen.models.panel import Ventilation
from bomgen.models.project import DesignConstants
from bomgen.models.report import CheckItem, CheckReport, CheckStatus
from bomgen.models.substation import AcceptedWarning, Equipment, ExternalLink

SLOTTED = switch(
    "SW",
    "L2",
    ports=[
        {"count": 2, "speed": "1G", "kind": "sfp_slot"},
        {"count": 2, "speed": "100M", "kind": "sfp_slot"},
        {"count": 4, "speed": "1G", "media": "RJ45", "kind": "fixed"},
    ],
)
NO_INVENTORY = powered("FW", "firewall", tag_type="FW", purdue_level="EXT")
SFPS = (
    device("SFP-1G", "sfp", ports=[{"count": 1, "speed": "1G", "media": "MM", "kind": "fixed"}]),
    device(
        "SFP-100M", "sfp", ports=[{"count": 1, "speed": "100M", "media": "MM", "kind": "fixed"}]
    ),
)


def sfp_items(part_id: str, *allocations: dict[str, object], qty: int = 1) -> list[CheckItem]:
    plan = {"downlinks": list(allocations)}
    p = panel([{"part_id": part_id, "qty": qty}], port_plans={part_id: plan})
    lib = library(SLOTTED, NO_INVENTORY, *SFPS)
    return sfp_slot_checks(p, expand_devices(p, lib))


def mm(count: int, speed: str = "1G", spare: int = 0) -> dict[str, object]:
    return {"count": count, "speed": speed, "media": "MM", "spare": spare}


def test_sfps_within_the_hosts_slots_pass() -> None:
    (item,) = sfp_items("SW", mm(2), mm(2, "100M"))
    assert (item.check, item.status, item.subject) == (
        "sfp_slots",
        CheckStatus.PASS,
        "PSA1-L2-ESW-A01",
    )
    assert item.values == {"sfps": 4, "slots": 4}


def test_slower_sfps_may_use_faster_slots() -> None:
    (item,) = sfp_items("SW", mm(1), mm(3, "100M"))
    assert item.status is CheckStatus.PASS


def test_faster_sfps_need_slots_of_their_speed() -> None:
    (item,) = sfp_items("SW", mm(3), mm(1, "100M"))
    assert item.status is CheckStatus.FAIL
    assert "1G" in item.message


def test_spare_sfps_are_not_fitted() -> None:
    (item,) = sfp_items("SW", mm(2, spare=3), mm(2, "100M"))
    assert item.status is CheckStatus.PASS


def test_rj45_allocations_take_no_slot() -> None:
    rj45 = {"count": 4, "speed": "1G", "media": "RJ45"}
    (item,) = sfp_items("SW", mm(2), rj45)
    assert item.values == {"sfps": 2, "slots": 4}


def test_slots_scale_with_the_rows_units() -> None:
    (item,) = sfp_items("SW", mm(4), qty=2)
    assert item.status is CheckStatus.PASS


def test_host_without_port_inventory_is_a_warning() -> None:
    (item,) = sfp_items("FW", mm(2))
    assert item.status is CheckStatus.WARN


# Plan M121 (G16): an automatic SFP of another make than its host's is flagged.

SEL_SWITCH = switch(
    "SEL-SW",
    "L1",
    make="SEL",
    model="SEL-2743",
    ports=[{"count": 8, "speed": "1G", "kind": "sfp_slot"}],
)
SIEMENS_SFPS = (
    sfp("SX", "1G", "MM", make="Siemens") | {"model": "6GK6000-8FG51-0AA0"},
    sfp("LX", "1G", "SM", make="Siemens") | {"model": "6GK6000-8FG52-0AA0"},
)


def make_items(
    host: dict[str, Any], *sfps: dict[str, Any], choice: list[dict[str, Any]] | None = None
) -> list[CheckItem]:
    """``host`` with 1G MM up- and downlinks and 1G SM downlinks, choosing ``choice``."""
    lib = library(host, *SIEMENS_SFPS, *sfps)
    part = get(lib, host["part_id"])
    if choice:  # the host carries the choice, as its derived part does (ADR 0024)
        part = part.model_copy(update={"sfp_choice": [SfpChoice.model_validate(c) for c in choice]})
        devices = [part if d.part_id == part.part_id else d for d in lib.devices]
        lib = lib.model_copy(update={"devices": devices})
    plan = {"uplinks": [mm(1)], "downlinks": [mm(4), {"count": 2, "speed": "1G", "media": "SM"}]}
    p = panel([{"part_id": part.part_id}], port_plans={part.part_id: plan})
    return sfp_make_checks(p, expand_devices(p, lib), lib)


def test_m121_an_automatic_sfp_of_another_make_warns_once_per_speed_and_media() -> None:
    items = make_items(SEL_SWITCH)

    assert [(i.check, i.status, i.panel_id, i.subject) for i in items] == [
        ("sfp_make", CheckStatus.WARN, "psa1", "PSA1-L1-ESW-A11"),
        ("sfp_make", CheckStatus.WARN, "psa1", "PSA1-L1-ESW-A11"),
    ]
    assert items[0].message == (
        "PSA1-L1-ESW-A11: SEL SEL-2743 takes Siemens 6GK6000-8FG51-0AA0 SFPs for its 1G MM "
        "ports, as the library has no SEL SFP for 1G MM. Choose an SFP for this row on Parts, "
        "or add one of that make to the library"
    )
    assert "Siemens 6GK6000-8FG52-0AA0 SFPs for its 1G SM ports" in items[1].message
    assert items[0].values == {"speed": "1G", "media": "MM", "sfp": "SX"}


def test_m121_an_automatic_sfp_of_the_hosts_own_make_passes_silently() -> None:
    own = (sfp("SEL-SX", "1G", "MM", make="SEL"), sfp("SEL-LX", "1G", "SM", make="SEL"))
    assert make_items(SEL_SWITCH, *own) == []


def test_m121_an_sfp_chosen_on_parts_is_never_flagged_whatever_its_make() -> None:
    chosen: list[dict[str, Any]] = [
        {"speed": "1G", "media": "MM", "part_id": "SX"},
        {"speed": "1G", "media": "SM", "spare": 1},  # no part chosen: still automatic
    ]
    (item,) = make_items(SEL_SWITCH, choice=chosen)
    assert item.values["media"] == "SM"


def test_m121_a_firewall_with_fibre_is_checked_as_a_switch_is() -> None:
    """M88: every row that takes an automatic SFP, not only the sized switches."""
    firewall = powered("FW", "firewall", make="Fortinet", model="FortiGate 60F", tag_type="FW")
    items = make_items(firewall | {"purdue_level": "EXT"})
    assert [i.subject for i in items] == ["PSA1-EXT-FW-A01", "PSA1-EXT-FW-A01"]
    assert items[0].message.startswith("PSA1-EXT-FW-A01: Fortinet FortiGate 60F takes Siemens")


def test_m121_check_report_flags_the_siemens_sfps_of_a_sel_l1_switch(tmp_path: Any) -> None:
    """The audit's 2.4: SEL-2743 as the L1 switch, laid out with the shipped library as it was
    before M103 gave it SEL SFPs (they are left out here, so the case stays a library with no
    SFP of the switch's make)."""
    import shutil
    from pathlib import Path

    import yaml

    from bomgen.checks import check_report
    from bomgen.engine.layout import write_generated_panels
    from bomgen.engine.pipeline import build
    from bomgen.io.loader import load_substation

    repo = Path(__file__).resolve().parents[3]
    shutil.copytree(repo / "examples", tmp_path / "ex")
    shipped = yaml.safe_load((repo / "data" / "library" / "psa-devices.yaml").read_text("utf-8"))
    shipped["devices"] = [
        d for d in shipped["devices"] if not (d.get("make") == "SEL" and d["category"] == "sfp")
    ]
    (tmp_path / "ex" / "library.yaml").write_text(
        yaml.safe_dump(shipped, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    file = tmp_path / "ex" / "substations" / "gis01" / "substation.yaml"
    loaded = load_substation(file)
    assert [i for i in check_report(loaded, build(loaded)).items if i.check == "sfp_make"] == []
    text = file.read_text(encoding="utf-8").replace("RST2228-L1-24MM", "SEL-2743")
    file.write_text(text.replace("fed_from: psa3", "fed_from: psa1"), encoding="utf-8")
    write_generated_panels(file, replace_hand_written=True, backup=False)
    loaded = load_substation(file)

    items = [i for i in check_report(loaded, build(loaded)).items if i.check == "sfp_make"]

    assert [(i.panel_id, i.subject, i.status) for i in items] == [
        ("psa1", "PSA1-L1-ESW-A11 to A18", CheckStatus.WARN),
        ("psa2", "PSA2-L1-ESW-B11 to B18", CheckStatus.WARN),
    ]
    assert items[0].message.startswith(
        "PSA1-L1-ESW-A11 to A18: SEL SEL-2743 takes Siemens 6GK6000-8FG51-0AA0 SFPs for its "
        "1G MM ports, as the library has no SEL SFP for 1G MM."
    )


def test_n11_10_every_item_on_a_panel_carries_the_panels_name() -> None:
    """polish-v07 N11.10: the screens print the name; the id stays to navigate."""
    from pathlib import Path

    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build
    from bomgen.io.loader import load_substation

    repo = Path(__file__).resolve().parents[3]
    loaded = load_substation(repo / "examples" / "substations" / "gis01" / "substation.yaml")
    names = {p.id: p.cabinet_name for p in loaded.panels}

    items = check_report(loaded, build(loaded)).items

    assert {i.panel_name for i in items if i.panel_id is None} == {None}
    on_panels = [i for i in items if i.panel_id is not None]
    assert on_panels
    assert all(i.panel_name == names[i.panel_id or ""] for i in on_panels)


def test_main_below_design_current_fails() -> None:
    (item,) = dc_main_checks(
        [DcMains(panel_id="p", design_current_a=7.1, rating_a=6, rule_rating_a=6)]
    )
    assert item.status is CheckStatus.FAIL


def test_main_override_differing_from_the_rule_is_a_warning() -> None:
    # Plan Q3: the example sets 16 A where the rule gives 10 A for sum Q = 7.1 A.
    (item,) = dc_main_checks(
        [DcMains(panel_id="p", design_current_a=7.1, rating_a=16, rule_rating_a=10)]
    )
    assert item.status is CheckStatus.WARN
    # polish-v07 N11.1 (ADR 0045): no input key and no plan number
    assert item.message == (
        "The main MCB is set to 16 A, but the rule gives 10 A for \u03a3Q 7.10 A. Remove the "
        "override, or accept it with a reason."
    )


def test_main_by_the_rule_passes_and_panels_without_dc_are_skipped() -> None:
    mains = [
        DcMains(panel_id="p", design_current_a=1.5, rating_a=6, rule_rating_a=6),
        DcMains(panel_id="q", design_current_a=0, rating_a=0, rule_rating_a=0),
    ]
    assert [item.status for item in dc_main_checks(mains)] == [CheckStatus.PASS]


def fed(tag: str, load: str, rating: int, feed: int | None) -> BranchMcb:
    return BranchMcb.model_validate(
        {
            "panel_id": "psa3",
            "tag": tag,
            "load": load,
            "feed": feed,
            "rating_a": rating,
            "running_a": 0.5,
            "floor_a": 2,
            "set_by": ("floor",),
        }
    )


PSA3_MAIN = DcMains(panel_id="psa3", design_current_a=1.5, rating_a=6, rule_rating_a=6)
PSA3_BRANCHES = [
    fed("PSA3-Q1.1", "L2_GPS_A01 PS1", 2, 1),
    fed("PSA3-Q1.2", "L2_RTAC_A01 PS1", 6, 1),
    fed("PSA3-Q2.1", "L2_GPS_A01 PS2", 2, 2),
    fed("PSA3-Q2.2", "L2_RTAC_A01 PS2", 6, 2),
    fed("PSA3-QCOD-1", "Annunciator", 2, None),
]


def test_q110_a_dc_main_not_above_its_largest_branch_warns_naming_it() -> None:
    items = dc_main_checks([PSA3_MAIN], PSA3_BRANCHES, {"psa3": "PSA Cabinet - 003"})

    sizing, (warning,) = items[0], items[1:]
    assert sizing.status is CheckStatus.PASS  # the ΣQ item is unchanged
    assert (warning.check, warning.status, warning.panel_id, warning.subject) == (
        "dc_main",
        CheckStatus.WARN,
        "psa3",
        "PSA3-Q1.2",
    )
    assert warning.message == (
        "PSA Cabinet - 003: the main MCBs PSA3-Q1 and PSA3-Q2 (6 A) are not above "
        "PSA3-Q1.2 (L2_RTAC_A01 PS1) and PSA3-Q2.2 (L2_RTAC_A01 PS2) (6 A), so a fault "
        "on that branch can trip the whole feed. Raise the main with Main MCB on the "
        "Options tab, or lower the branch."
    )
    assert warning.values == {"rating_a": 6, "branch_a": 6}


def test_q110_a_qcod_branch_above_the_dc_main_warns() -> None:
    qcod = fed("PSA3-QCOD-1", "Annunciator", 10, None)

    (_sizing, warning) = dc_main_checks([PSA3_MAIN], [qcod])

    assert warning.subject == "PSA3-QCOD-1"
    assert "psa3: the main MCBs" in warning.message  # no name given: the panel's id
    assert "PSA3-QCOD-1 (Annunciator) (10 A)" in warning.message


def test_q110_a_dc_main_above_every_branch_gets_no_branch_warning() -> None:
    main = PSA3_MAIN.model_copy(update={"rating_a": 10, "rule_rating_a": 10})
    ac_unit = fed("PSA3-C5", "L2_HMI_A01", 16, None)  # an AC branch is under CINC, not Q1

    items = dc_main_checks([main], [*PSA3_BRANCHES, ac_unit])

    assert [(i.check, i.status) for i in items] == [("dc_main", CheckStatus.PASS)]


def hk(tag: str, load: str, key: str, rating: int) -> HousekeepingBranch:
    return HousekeepingBranch.model_validate(
        {
            "panel_id": "psa1",
            "tag": tag,
            "load": load,
            "key": key,
            "rating_a": rating,
            "rule_rating_a": 2,
            "rule": "2 A",
        }
    )


def cinc_table(rating: int, lib: Library) -> PanelBom:
    cinc = mcb_line(lib.catalogues.mcb, Group.E, "PSA1-CINC", rating, "Main Auxiliary AC Supply")
    return PanelBom(panel_id="psa1", sheet_name="1", title=("001", "S - P"), lines=(cinc,))


def test_q110_a_housekeeping_branch_at_or_above_cinc_warns_naming_it() -> None:
    lib = library()
    branches = [
        hk("PSA1-C1", "Illumination Lamp", "lamp", 1),
        hk("PSA1-C2", "Fan-1 and TH-1", "fan", 16),
        hk("PSA1-C3", "Fan-2 and TH-2", "fan", 16),
    ]

    (item,) = ac_main_checks(
        [cinc_table(6, lib)], branches, lib.catalogues.mcb, {"psa1": "PSA Cabinet - 001"}
    )

    assert (item.check, item.status, item.panel_id, item.subject) == (
        "ac_main",
        CheckStatus.WARN,
        "psa1",
        "PSA1-C2",
    )
    assert item.message == (
        "PSA Cabinet - 001: the incoming AC MCB PSA1-CINC (6 A) is not above "
        "PSA1-C2 (Fan-1 and TH-1) and PSA1-C3 (Fan-2 and TH-2) (16 A), so a fault on that "
        "branch can trip the whole AC supply. Lower the branch with Fan and thermostat "
        "breaker under Cabinet housekeeping."
    )
    assert item.values == {"rating_a": 6, "branch_a": 16}


def test_q110_cinc_above_every_housekeeping_branch_gets_no_warning() -> None:
    lib = library()
    branches = [hk("PSA1-C1", "Illumination Lamp", "lamp", 1), hk("PSA1-C2", "Fan-1", "fan", 2)]

    assert ac_main_checks([cinc_table(6, lib)], branches, lib.catalogues.mcb) == []


def branch(rating: int, set_by: tuple[str, ...], **fields: object) -> BranchMcb:
    values: dict[str, object] = {
        "panel_id": "p",
        "tag": "PSA1-Q1.1",
        "load": "L2_ESW_A01 PS1",
        "rating_a": rating,
        "running_a": 0.8,
        "floor_a": 2,
        "set_by": set_by,
    }
    return BranchMcb.model_validate(values | fields)


def test_each_branch_mcb_reports_the_numbers_behind_it() -> None:
    (item,) = branch_mcb_checks(
        [branch(6, ("inrush",), inrush_a=12, trip_multiple=5, inrush_need_a=2.4)]
    )
    assert (item.check, item.status, item.subject) == ("branch_mcb", CheckStatus.PASS, "PSA1-Q1.1")
    assert item.message == (
        "6 A for L2_ESW_A01 PS1: it runs at 0.80 A, its inrush of 12 A needs 2.40 A (12 A / 5) "
        "and the smallest branch MCB is 2 A. Set by the inrush."
    )
    assert item.values == {
        "rating_a": 6,
        "running_a": 0.8,
        "inrush_a": 12,
        "trip_multiple": 5,
        "inrush_need_a": 2.4,
        "floor_a": 2,
        "set_by": "inrush",
    }


def test_a_higher_library_min_branch_mcb_a_is_a_warning() -> None:
    (item,) = branch_mcb_checks([branch(2, ("floor",), library_min_a=6)])
    assert item.status is CheckStatus.WARN
    assert item.message.endswith(
        "Set by the smallest branch MCB. The library's minimum branch MCB (6 A) is no longer used."
    )
    assert "inrush" not in item.message  # no inrush figure: condition (b) does not apply


def test_no_inrush_figure_passes_without_a_warning() -> None:
    (item,) = branch_mcb_checks([branch(2, ("floor",))])
    assert item.status is CheckStatus.PASS
    assert item.message == (
        "2 A for L2_ESW_A01 PS1: it runs at 0.80 A and the smallest branch MCB is 2 A. "
        "Set by the smallest branch MCB."
    )


def test_a_short_inrush_is_reported_as_too_short_to_trip() -> None:
    (item,) = branch_mcb_checks(
        [branch(2, ("floor",), inrush_a=40, inrush_ms=2, trip_multiple=5, inrush_counted=False)]
    )
    assert item.status is CheckStatus.PASS
    assert "its inrush of 40 A for 2 ms is too short to trip" in item.message
    assert item.values["inrush_ms"] == 2


def test_inrush_the_catalogue_cannot_check_is_a_warning() -> None:
    (item,) = branch_mcb_checks([branch(2, ("floor",), inrush_a=12)])
    assert item.status is CheckStatus.WARN
    assert "its inrush is 12 A, but the MCB catalogue has no trip curve" in item.message


def test_n11_2_a_branch_mcbs_label_names_its_load_by_make_and_model_and_the_message_stays() -> None:
    """polish-v07 N11.2, Q148 (1) (a): the label says which breaker, and which supply of which
    unit it feeds (a screen that prints a label does not print the subject as well); the
    message gives the numbers in the row's words and leaves the load to the label (ADR 0045)."""
    unit = {"make_model": "Siemens RST-2228", "unit_tag": "PSA1-L2-ESW-A01"}
    fed, qcod, loose, unnamed = branch_mcb_checks(
        [
            branch(2, ("floor",), feed=1, **unit),
            branch(2, ("floor",), tag="WS-QCOD-1", load="Monitor", **unit),
            branch(2, ("floor",), tag="PSA3-QCOD-1", load="Annunciator", make_model="SEL SEL-2523"),
            branch(2, ("floor",)),
        ]
    )

    assert fed.label == (
        "Branch MCB PSA1-Q1.1 for power supply 1 of Siemens RST-2228 (PSA1-L2-ESW-A01)"
    )
    # plan Q158 (2): the label names the load, so the message does not name it again
    assert fed.message == (
        "2 A: it runs at 0.80 A and the smallest branch MCB is 2 A. Set by the smallest branch MCB."
    )
    assert qcod.label == "Branch MCB WS-QCOD-1 for Siemens RST-2228 (PSA1-L2-ESW-A01)"
    assert loose.label == "Branch MCB PSA3-QCOD-1 for SEL SEL-2523"
    assert unnamed.label is None  # the screens print the check's name and the subject


def float_items(
    mcb: dict[str, object] | None = None, *parts: dict[str, object], dc: bool = True
) -> list[CheckItem]:
    lib = library(*parts, mcb=mcb)
    lines = [
        BomLine(
            group=Group.B, description=str(part["part_id"]), qty=1, part_id=str(part["part_id"])
        )
        for part in parts
    ]
    mains = [DcMains(panel_id="p1", design_current_a=1.0, rating_a=6 if dc else 0, rule_rating_a=6)]
    return dc_float_checks([bom(*lines)], mains, lib, DesignConstants())


def test_mcbs_rated_below_the_float_voltage_warn() -> None:
    # iC60N 2P: 125 V DC against the 140 V battery float, one item for the catalogue.
    (item,) = float_items({"dc_rating_v": 125})
    assert (item.check, item.status, item.subject) == ("dc_float", CheckStatus.WARN, "Acti9 2P")
    assert item.values == {"dc_rating_v": 125, "dc_float_v": 140}
    assert "125 V DC" in item.message
    assert "140 V float" in item.message


def test_mcbs_rated_for_the_float_voltage_pass() -> None:
    (item,) = float_items({"dc_rating_v": 250})
    assert item.status is CheckStatus.PASS


def test_mcbs_without_a_dc_rating_cannot_be_checked() -> None:
    (item,) = float_items(None)
    assert item.status is CheckStatus.WARN
    assert item.message == (
        "Schneider Acti9 2P: the catalogue gives no DC voltage rating, so the DC MCBs cannot "
        "be checked against the 140 V float"
    )


def test_float_check_names_the_mcb_dc_choice() -> None:
    # ADR 0023: the DC set is checked against the float, not the AC set.
    dc_set = {
        "id": "c60h-dc",
        "family": "C60H-DC 2P",
        "make": "Schneider",
        "ratings_a": [2, 4, 10, 16],
        "code_pattern": "MGN61{rating:03d}",
        "dc_rating_v": 250,
    }
    lib = resolve_catalogues(
        library(mcb={"dc_rating_v": 125}, mcb_brands=[dc_set]), CatalogueChoice(mcb_dc="c60h-dc")
    )
    mains = [DcMains(panel_id="p1", design_current_a=1.0, rating_a=10, rule_rating_a=10)]
    (item,) = dc_float_checks([bom()], mains, lib, DesignConstants())
    assert (item.status, item.subject) == (CheckStatus.PASS, "C60H-DC 2P")
    assert item.values == {"dc_rating_v": 250, "dc_float_v": 140}


def test_no_dc_feeds_no_mcb_float_check() -> None:
    assert float_items({"dc_rating_v": 125}, dc=False) == []


def test_dc_fed_devices_below_the_float_voltage_warn() -> None:
    low = powered("LOW", "rtac", input_v_min=88, input_v_max=137)
    wide = powered("WIDE", "rtac", input_v_min=88, input_v_max=300)
    unknown = powered("UNK", "rtac")
    ac = powered("AC", "rtac", supply_type="VAC", voltage_v=230, input_v_max=100, power_supplies=0)
    items = float_items({"dc_rating_v": 250}, low, wide, unknown, ac)[1:]
    assert [(i.subject, i.status) for i in items] == [
        ("LOW", CheckStatus.WARN),
        ("WIDE", CheckStatus.PASS),
    ]
    assert items[0].values == {"input_v_max": 137, "dc_float_v": 140}


def thermal(
    panel_id: str, ventilation: Ventilation, required: float, delta_t: float
) -> CabinetThermal:
    return CabinetThermal(
        panel_id=panel_id,
        ventilation=ventilation,
        forced=ForcedVentCheck(panel_id=panel_id, heat_w=1, required_m3h=required, fan_m3h=716),
        natural=NaturalConvCheck(
            panel_id=panel_id,
            heat_w=1,
            h_m=2,
            w_m=1,
            d_m=1,
            area_m2=8,
            delta_t_c=delta_t,
            limit_c=10,
        ),
    )


def test_ventilation_checks_use_the_chosen_ventilation() -> None:
    heat = HeatResult(
        dissipation=(),
        cabinets=(
            thermal("psa1", Ventilation.FORCED, 391, 22),
            thermal("ws", Ventilation.NATURAL, 76, 6.96),
            thermal("hot", Ventilation.FORCED, 800, 30),
            thermal("warm", Ventilation.NATURAL, 200, 12),
        ),
        line_up=LineUpCheck(panel_ids=("psa1", "hot"), required_m3h=1191, fan_m3h=1432),
    )
    items = ventilation_checks(heat)
    assert [(i.check, i.panel_id, i.status) for i in items] == [
        ("airflow", "psa1", CheckStatus.PASS),
        ("natural_convection", "ws", CheckStatus.PASS),
        ("airflow", "hot", CheckStatus.FAIL),
        ("natural_convection", "warm", CheckStatus.FAIL),
        ("line_up", None, CheckStatus.PASS),
    ]


def test_adr_0045_the_line_up_names_its_cabinets() -> None:
    heat = HeatResult(
        dissipation=(),
        cabinets=(),
        line_up=LineUpCheck(panel_ids=("psa1", "hot"), required_m3h=1191, fan_m3h=1432),
    )
    (item,) = ventilation_checks(heat, {"psa1": "PSA Cabinet - 001", "hot": "PSA Cabinet - 002"})
    assert item.message == (
        "PSA Cabinet - 001, PSA Cabinet - 002: fans 1432 m³/h for 1191.0 m³/h required"
    )
    (unnamed,) = ventilation_checks(heat)  # a caller with no names keeps the ids
    assert unnamed.message.startswith("psa1, hot: fans")


def test_adr_0045_a_host_with_no_ports_listed_is_named_by_make_and_model() -> None:
    from bomgen.checks import sfp_slot_checks

    lib = library(NO_INVENTORY, *SFPS)
    plans = {"FW": {"downlinks": [{"count": 2, "speed": "1G", "media": "MM"}]}}
    p = panel([{"part_id": "FW"}], port_plans=plans)
    (item,) = sfp_slot_checks(p, expand_devices(p, lib))
    assert item.message == (
        "2 SFPs; the library lists no ports for Acme FW, so the slots cannot be checked"
    )


DI_CARD = device("DI-24", di_inputs=24)
RACK = device("RACK", "io_chassis")
CABINET = panel([{"part_id": "RACK"}], id="p1")  # "PSA Cabinet - 001", hand-written


def bom(*lines: BomLine) -> PanelBom:
    return PanelBom(panel_id="p1", sheet_name="1", title=("001", "S - P"), lines=lines)


def di_lines(cards: int, hwio: int) -> PanelBom:
    return bom(
        BomLine(group=Group.B, description="DI card", qty=cards, part_id="DI-24"),
        BomLine(group=Group.B, tag="IED", description="IED", qty=1, hwio=hwio),
    )


def rack_lines(cards: int, hwio: int) -> PanelBom:
    """An I/O rack tagged PSA1-HWIO whose kit carries ``cards`` DI cards."""
    return bom(
        BomLine(group=Group.B, tag="PSA1-HWIO", description="Rack", qty=1, part_id="RACK"),
        BomLine(group=Group.B, description="DI card", qty=cards, part_id="DI-24", parent=0),
        BomLine(group=Group.B, tag="IED", description="IED", qty=1, hwio=hwio),
    )


def test_di_capacity_covers_the_hwio_total() -> None:
    item = di_capacity_check([di_lines(2, 30), di_lines(0, 18)], library(DI_CARD), [CABINET])
    assert item is not None
    assert (item.check, item.status) == ("di_capacity", CheckStatus.PASS)
    assert item.values == {"di_inputs": 48, "hwio": 48}
    assert item.message == "48 DIs for 48 HWIO points"


def test_di_capacity_below_the_hwio_total_fails() -> None:
    item = di_capacity_check([di_lines(2, 49)], library(DI_CARD), [CABINET])
    assert item is not None
    assert item.status is CheckStatus.FAIL


def test_di_shortfall_names_the_modules_the_chassis_carries_and_the_panel_editor() -> None:
    # 48 DIs for 73 points: 25 short, two more 24 DI cards on the rack (plan M128, D10 (a))
    item = di_capacity_check([rack_lines(2, 73)], library(DI_CARD, RACK), [CABINET])
    assert item is not None
    assert item.status is CheckStatus.FAIL
    assert item.message == (
        "48 DIs for 73 HWIO points; too few DIs: 25 more points, 2 more Acme DI-24 modules"
        " (24 DIs each) on PSA1-HWIO in PSA Cabinet - 001. Add them under"
        " Panels \u203a PSA Cabinet - 001 \u203a Devices \u203a Add device."
    )


def test_di_shortfall_values_carry_the_points_and_the_modules_to_add() -> None:
    item = di_capacity_check([rack_lines(2, 49)], library(DI_CARD, RACK), [CABINET])
    assert item is not None
    assert item.values == {"di_inputs": 48, "hwio": 49, "shortfall": 1, "modules_to_add": 1}
    assert "too few DIs: 1 more point, 1 more Acme DI-24 module (24 DIs each)" in item.message


def test_di_shortfall_in_a_layout_panel_points_to_an_io_rack_on_parts() -> None:
    laid_out = CABINET.model_copy(update={"generated": True})
    item = di_capacity_check([rack_lines(2, 73)], library(DI_CARD, RACK), [laid_out])
    assert item is not None
    assert item.message.endswith(
        "on PSA1-HWIO in PSA Cabinet - 001."
        " Add an I/O rack that carries them under Parts \u203a Add a device \u203a I/O rack."
    )


def test_di_shortfall_of_a_module_row_without_a_chassis_names_only_the_panel() -> None:
    item = di_capacity_check([di_lines(2, 49)], library(DI_CARD), [CABINET])
    assert item is not None
    assert "(24 DIs each) in PSA Cabinet - 001. Add them under" in item.message


def test_hwio_without_di_inputs_in_the_library_is_a_warning() -> None:
    item = di_capacity_check([di_lines(2, 10)], library(device("DI-24")), [CABINET])
    assert item is not None
    assert item.status is CheckStatus.WARN
    assert item.message == (
        "0 DIs for 10 HWIO points; no panel has an I/O rack or a part with digital inputs,"
        " so the capacity cannot be checked. Add an I/O rack under Parts \u203a Add a device"
        " \u203a I/O rack or under a panel's Devices \u203a Add device, or set Digital inputs"
        " on the DI module in the Library."
    )


def test_hwio_on_a_chassis_whose_modules_list_no_inputs_names_the_chassis() -> None:
    lib = library(device("DI-24"), RACK)
    item = di_capacity_check([rack_lines(2, 10)], lib, [CABINET])
    assert item is not None
    assert item.status is CheckStatus.WARN
    assert item.message == (
        "0 DIs for 10 HWIO points; the library gives no digital inputs for the modules of"
        " PSA1-HWIO (Acme RACK) in PSA Cabinet - 001, so the shortfall cannot be counted."
        " Set Digital inputs on its DI module in the Library."
    )
    assert item.values == {"di_inputs": 0, "hwio": 10}


def test_no_hwio_and_no_di_inputs_is_not_checked() -> None:
    assert di_capacity_check([di_lines(0, 0)], library(DI_CARD), [CABINET]) is None


def test_library_version_mismatch_is_a_warning() -> None:
    recorded = LibraryRef(name="lib", version="1.0.0")
    item = library_check(recorded, LibraryRef(name="lib", version="1.1.0"))
    assert item.status is CheckStatus.WARN
    assert "1.1.0" in item.message
    assert library_check(recorded, recorded).status is CheckStatus.PASS


def test_report_fails_on_any_failed_check() -> None:
    ok = CheckItem(check="x", status=CheckStatus.PASS, message="fine")
    bad = CheckItem(check="y", status=CheckStatus.FAIL, message="broken")
    warn = CheckItem(check="z", status=CheckStatus.WARN, message="look")
    assert not CheckReport(items=(ok, warn)).failed
    assert CheckReport(items=(ok, bad)).failed


def test_text_and_json_rendering() -> None:
    report = CheckReport(
        items=(
            CheckItem(check="dc_main", status=CheckStatus.PASS, panel_id="psa3", message="6 A"),
            CheckItem(check="airflow", status=CheckStatus.FAIL, panel_id="hot", message="short"),
        )
    )
    text = render_text(report)
    assert "PASS  psa3  dc_main  6 A" in text
    assert "FAIL  hot  airflow  short" in text
    assert text.rstrip().endswith("1 failed, 0 warnings, 1 passed")
    data = json.loads(render_json(report))
    assert data["failed"] is True
    assert data["items"][1] == {
        "check": "airflow",
        "status": "fail",
        "panel_id": "hot",
        "subject": None,
        "message": "short",
        "values": {},
    }


@pytest.mark.parametrize("status", list(CheckStatus))
def test_every_status_renders(status: CheckStatus) -> None:
    item = CheckItem(check="c", status=status, message="m")
    assert status.value.upper() in render_text(CheckReport(items=(item,)))


def test_a_device_without_a_part_number_warns() -> None:
    lib = library(powered("NOCODE", "rtac", ordering_code=None), powered("CODED", "rtac"))
    equipment = [
        Equipment(id="a", part_id="NOCODE", role="other"),
        Equipment(id="b", part_id="NOCODE", role="other", ordering_code="PN-1"),
        Equipment(id="c", part_id="CODED", role="other"),
        Equipment(id="l1", role="l1_switch", redundant=True),
    ]
    assert part_number_checks(equipment, lib) == [
        CheckItem(
            check="part_number",
            status=CheckStatus.WARN,
            subject="a",
            message="no part number; the BOM prints the library model",
        )
    ]


def test_assumed_power_warns() -> None:
    # ADR 0037: a picked part whose power or inrush is assumed is named, with what it rests on.
    assumed = {"kind": "assumed", "ref": "no datasheet figure"}
    sourced = {"kind": "datasheet", "ref": "p. 12"}
    lib = library(
        powered(
            "GUESS", "rtac", inrush_a=20, sources={"unit_power_w": assumed, "inrush_a": assumed}
        ),
        powered("READ", "rtac", sources={"unit_power_w": sourced}),
        powered("BARE", "rtac"),
    )
    equipment = [
        Equipment(id="a", part_id="GUESS", role="other"),
        Equipment(id="b", part_id="READ", role="other"),
        Equipment(id="c", part_id="BARE", role="other"),
        Equipment(id="l1", role="l1_switch", redundant=True),
    ]
    assert part_source_checks(equipment, lib) == [
        CheckItem(
            check="part_source",
            status=CheckStatus.WARN,
            subject="a",
            message="Acme GUESS: its rated power and inrush current are assumed (no datasheet "
            "figure). Confirm them against a datasheet or a measurement.",
            values={"part_id": "GUESS", "fields": "unit_power_w, inrush_a"},
        )
    ]


def loose_line(part: str) -> BomLine:
    return BomLine(group=Group.B, description=part, qty=2, part_id=part)


def test_an_ac_loose_load_is_reported_as_left_out_of_the_totals() -> None:
    # Power Consumption: External Equipment holds station DC loads only, so an AC loose
    # load is named rather than dropped silently.
    lib = library(
        powered(
            "PRN", "component", supply_type="VAC", voltage_v=230, unit_power_w=622, power_supplies=0
        ),
        powered("ANN", "annunciator", power_supplies=1),
        device("CABLE"),
    )
    loose = LooseTable(
        title=("t", "t"),
        lines=tuple(loose_line(p) for p in ("PRN", "ANN", "CABLE")),
        host_panel="ws",
    )
    assert external_ac_checks(loose, lib) == [
        CheckItem(
            check="external_ac",
            status=CheckStatus.WARN,
            subject="PRN",
            message="2 x 622 W AC left out of the power and heat totals: "
            "External Equipment counts station DC loads only",
        )
    ]
    assert external_ac_checks(None, lib) == []


def test_a_networked_device_without_an_l2_link_warns() -> None:
    # M31: with no L2 link the device gets no downlink SFP on the L2 switch.
    lib = library(powered("GW", "gateway"), powered("IO", "io_chassis"))
    equipment = [
        Equipment(id="gw", part_id="GW", role="other"),
        Equipment(id="gw-2", part_id="GW", role="other", l2_ports=1),
        Equipment(id="io", part_id="IO", role="other"),
        Equipment(id="l1", role="l1_switch", redundant=True),
    ]
    assert l2_link_checks(equipment, lib) == [
        CheckItem(
            check="l2_link",
            status=CheckStatus.WARN,
            subject="gw",
            message="The link to the L2 switch has no ports, so the L2 switch gets no SFP for "
            "it. Set the ports on Parts.",
        )
    ]


# Tag naming conventions (ADR 0030): every device unit has its own tag.

TAGGED = library(
    powered("GPS", "gps_clock", tag_type="GPS", tag_pattern="{prefix}-GPS"),
    powered("GW", "gateway", tag_type="GW", purdue_level="L2"),
    device("KBM", "peripheral", tag_pattern="Keyboard & Mouse"),
    powered("FW", "firewall", model="FortiGate 60F"),  # no level, no type code
)


def tag_items(*panels: tuple[str, list[dict[str, Any]]]) -> list[CheckItem]:
    built = [
        panel(devices, id=pid, tag_prefix="PSA1", cabinet_name=f"Cabinet {pid}")
        for pid, devices in panels
    ]
    return duplicate_tag_checks([(p, expand_devices(p, TAGGED)) for p in built])


def test_a_tag_two_device_units_share_is_an_error() -> None:
    items = tag_items(("psa1", [{"part_id": "GPS"}]), ("psa3", [{"part_id": "GPS"}]))
    assert items == [
        CheckItem(
            check="duplicate_tag",
            status=CheckStatus.FAIL,
            panel_id="psa1",
            subject="PSA1-GPS",
            message="2 device units share this tag (Cabinet psa1, Cabinet psa3): give each "
            "its own.",
        )
    ]


def test_numbered_device_tags_and_untyped_labels_pass() -> None:
    # two gateways number A01, A02; "Keyboard & Mouse" is a label, not a device tag
    devices = [{"part_id": "GW"}, {"part_id": "GW"}, {"part_id": "KBM"}, {"part_id": "KBM"}]
    assert tag_items(("psa1", devices)) == []


def test_a_device_that_should_carry_a_tag_but_has_none_warns() -> None:
    # M45: a firewall part with no type code prints untagged; duplicate_tag cannot see it
    built = panel([{"part_id": "FW", "qty": 2}, {"part_id": "GW"}, {"part_id": "KBM"}], id="psa1")
    assert untagged_device_checks([(built, expand_devices(built, TAGGED))]) == [
        CheckItem(
            check="untagged_device",
            status=CheckStatus.WARN,
            panel_id="psa1",
            subject="FW",
            message="Acme FortiGate 60F prints with no device tag, so it gets no nameplate and "
            "its MCB is named by its model. Set its Tag type and Purdue level in the Library.",
        )
    ]


def sfp_items_with_extra(extra: int) -> list[CheckItem]:
    """The SW host carrying ``extra`` 1G MM SFPs on its derived part (plan M49)."""
    lib = library(SLOTTED, NO_INVENTORY, *SFPS)
    choice = SfpChoice(speed=PortSpeed.G1, media=Media.MM, extra=extra)
    devices = [
        d.model_copy(update={"sfp_choice": [choice]}) if d.part_id == "SW" else d
        for d in lib.devices
    ]
    lib = lib.model_copy(update={"devices": devices})
    p = panel([{"part_id": "SW"}], port_plans={"SW": {"downlinks": [mm(1), mm(1, "100M")]}})
    return sfp_slot_checks(p, expand_devices(p, lib))


def test_sfp_extra_within_free_slots_passes() -> None:
    (item,) = sfp_items_with_extra(1)
    assert item.status is CheckStatus.PASS


def test_sfp_extra_beyond_slots_warns() -> None:
    (item,) = sfp_items_with_extra(2)
    assert item.status is CheckStatus.WARN
    assert item.message == (
        "2 SFPs in 4 SFP slots; the 2 extra SFPs need more 1G slots than are free"
    )
    assert item.values == {"sfps": 2, "slots": 4, "extra": 2}


def test_tbd_document_number_warns() -> None:
    from datetime import date

    from bomgen.models.project import RegisterEntry

    def entry(key: str, doc_no: str) -> RegisterEntry:
        return RegisterEntry(
            key=key, substation="s1", doc_no=doc_no, rev="00", issue_date=date(2026, 11, 3)
        )

    items = document_number_checks(
        {"s1-bom": entry("s1-bom", "TBD"), "s1-power": entry("s1-power", "DHN-PWR-001")}
    )
    assert [(i.check, i.status, i.subject) for i in items] == [
        ("document_number_placeholder", CheckStatus.WARN, "s1-bom")
    ]
    to = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "
    assert items[0].message == (
        f"The document number is still TBD. Type it on Project{to}Documents before issuing."
    )
    assert items[0].subject_name is None  # no title: the screens fall back to the key


def test_part_outside_vendor_list_warns() -> None:
    from bomgen.checks import vendor_list_checks
    from bomgen.models.library import CatalogueChoice
    from bomgen.models.project import VendorList

    avl = VendorList.model_validate(
        {"key": "avl", "name": "Client AVL", "makes": ["Siemens"], "brands": {"mcb": ["abb"]}}
    )
    lib = library(switch("L2", "L2"))
    items = vendor_list_checks({"L2": ()}, CatalogueChoice(mcb="schneider"), lib, avl)
    assert [(i.check, i.status, i.subject) for i in items] == [
        ("vendor_list", CheckStatus.WARN, "L2"),
        ("vendor_list", CheckStatus.WARN, "mcb"),
    ]
    assert all("Client AVL" in i.message for i in items)


def test_obsolete_part_names_successor() -> None:
    from bomgen.checks import part_state_checks

    lib = library(
        switch("L2", "L2"),
        {**switch("OLD", "L2"), "state": "obsolete", "successor": "L2"},
        {**switch("NEW", "L2"), "state": "draft"},
    )
    items = part_state_checks({"OLD": (), "NEW": (), "L2": ()}, lib)
    assert [(i.subject, i.status) for i in items] == [
        ("NEW", CheckStatus.WARN),
        ("OLD", CheckStatus.WARN),
    ]
    assert "draft" in items[0].message
    assert "replaced by Ruggedcom L2" in items[1].message


def test_check_report_warns_by_the_design_basis_vendor_list() -> None:
    from dataclasses import replace
    from pathlib import Path

    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build
    from bomgen.io.loader import load_substation
    from bomgen.models.project import VendorList
    from bomgen.models.substation import DesignBasis

    example = Path(__file__).resolve().parents[3] / "examples" / "substations" / "gis01"
    loaded = load_substation(example / "substation.yaml")
    avl = VendorList(key="avl", name="Client AVL", makes=["Siemens"], parts_allowed=[])
    project = loaded.project.model_copy(update={"vendor_lists": [avl]})
    substation = loaded.substation.model_copy(
        update={"design_basis": DesignBasis(vendor_list="avl")}
    )
    with_list = replace(loaded, project=project, substation=substation)
    items = check_report(with_list, build(with_list)).items
    flagged = {i.subject for i in items if i.check == "vendor_list"}
    assert "SEL-2488" in flagged  # a SEL part on a Siemens-only list
    assert "RST2228-L2" not in flagged
    plain = check_report(loaded, build(loaded)).items
    assert not [i for i in plain if i.check == "vendor_list"]


def _example() -> Any:
    from pathlib import Path

    from bomgen.io.loader import load_substation

    example = Path(__file__).resolve().parents[3] / "examples" / "substations" / "gis01"
    return load_substation(example / "substation.yaml")


def _with_vendor_list(loaded: Any, makes: list[str]) -> Any:
    from dataclasses import replace

    from bomgen.models.project import VendorList
    from bomgen.models.substation import DesignBasis

    avl = VendorList(key="avl", name="Client AVL", makes=makes)
    project = loaded.project.model_copy(update={"vendor_lists": [avl]})
    basis = DesignBasis(vendor_list="avl")
    substation = loaded.substation.model_copy(update={"design_basis": basis})
    return replace(loaded, project=project, substation=substation)


def _tables(result: Any) -> list[Any]:
    return [*result.panels, *([result.loose] if result.loose else [])]


def _bom_part_ids(result: Any) -> set[str]:
    return {line.part_id for table in _tables(result) for line in table.lines if line.part_id}


def test_vendor_list_and_lifecycle_checks_cover_every_part_on_the_built_bom() -> None:
    from dataclasses import replace

    from bomgen.checks import bom_parts, check_report
    from bomgen.engine.pipeline import build

    loaded = _example()
    result = build(loaded)
    on_bom = _bom_part_ids(result)
    assert len(on_bom) == 51
    assert set(bom_parts(_tables(result))) == on_bom
    # A vendor list naming one make nobody uses flags every part the BOM carries.
    with_list = _with_vendor_list(loaded, ["Nobody"])
    flagged = {
        i.subject
        for i in check_report(with_list, build(with_list)).items
        if i.check == "vendor_list" and i.subject in on_bom
    }
    assert flagged == on_bom
    # Every part a draft: the lifecycle check names every part the BOM carries.
    devices = [d.model_copy(update={"state": "draft"}) for d in loaded.library.devices]
    drafts = replace(loaded, library=loaded.library.model_copy(update={"devices": devices}))
    states = {
        i.subject for i in check_report(drafts, build(drafts)).items if i.check == "part_state"
    }
    assert states == on_bom


def test_an_obsolete_sfp_on_the_bom_warns_naming_its_successor() -> None:
    from dataclasses import replace

    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build

    loaded = _example()
    update = {"state": "obsolete", "successor": "SFP-1G-LX-SM"}
    devices = [
        d.model_copy(update=update) if d.part_id == "SFP-1G-SX-MM" else d
        for d in loaded.library.devices
    ]
    old = replace(loaded, library=loaded.library.model_copy(update={"devices": devices}))
    (item,) = [i for i in check_report(old, build(old)).items if i.check == "part_state"]
    assert (item.status, item.subject) == (CheckStatus.WARN, "SFP-1G-SX-MM")
    assert item.message.startswith(
        "Siemens 6GK6000-8FG51-0AA0 is obsolete; replaced by Siemens 6GK6000-8FG52-0AA0"
    )
    assert "L2-ESW-A01 SFP (MM)" in item.message
    assert "L1-ESW-B11 to B16 SFP (MM)" in item.message


def test_a_housekeeping_part_off_the_vendor_list_warns() -> None:
    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build

    loaded = _example()
    makes = {loaded.library.get(p).make for p in _bom_part_ids(build(loaded))} - {"Rittal"}
    with_list = _with_vendor_list(loaded, sorted(m for m in makes if m))
    items = [i for i in check_report(with_list, build(with_list)).items if i.check == "vendor_list"]
    part = loaded.library.get
    by_part = {i.subject: i for i in items if part(i.subject or "") and part(i.subject).make}
    assert set(by_part) == {"SK3110-TH", "SK3238-FILTER", "SK3243-FAN", "SZ2500-LAMP"}
    fan = by_part["SK3243-FAN"]
    assert fan.status is CheckStatus.WARN
    assert fan.message.startswith("Rittal SK 3243.100 is not on Client AVL")
    assert "PSA1-FAN-1,2" in fan.message
    assert "SK3243-FAN" not in fan.message


# -- Accepted warnings (ADR 0036, plan M66) --


def _warn(check: str = "dc_float", subject: str | None = "Acti9 2P") -> CheckItem:
    return CheckItem(check=check, status=CheckStatus.WARN, subject=subject, message="m")


def _accepted(check: str = "dc_float", subject: str | None = "Acti9 2P") -> AcceptedWarning:
    return AcceptedWarning(
        check=check, subject=subject, reason="Vendor letter VL-12", date=date(2026, 11, 3)
    )


def test_accepted_warning_shows_reason() -> None:
    report = apply_acceptances(CheckReport(items=(_warn(),)), [_accepted()])
    (item,) = report.items
    assert item.status is CheckStatus.WARN
    assert item.accepted == "Vendor letter VL-12"
    assert report.open_warnings == 0


def test_an_acceptance_matches_check_panel_and_subject() -> None:
    report = apply_acceptances(
        CheckReport(items=(_warn(subject="Other"), _warn(check="ventilation"))), [_accepted()]
    )
    assert [item.accepted for item in report.items] == [None, None]
    assert report.open_warnings == 2


def test_a_failure_is_never_accepted() -> None:
    failed = CheckItem(check="dc_float", status=CheckStatus.FAIL, subject="Acti9 2P", message="m")
    report = apply_acceptances(CheckReport(items=(failed,)), [_accepted()])
    assert report.items[0].accepted is None
    assert report.failed


def test_unused_acceptances_are_listed() -> None:
    unused = _accepted(subject="Gone")
    report = apply_acceptances(CheckReport(items=(_warn(),)), [_accepted(), unused])
    assert unused_acceptances(report, [_accepted(), unused]) == [unused]


def test_text_report_marks_an_accepted_warning() -> None:
    text = render_text(apply_acceptances(CheckReport(items=(_warn(),)), [_accepted()]))
    assert "accepted: Vendor letter VL-12" in text
    assert "0 failed, 0 open warnings (1 accepted), 0 passed" in text


# External links (plan M61): where a link goes needs its device row.


def test_firewall_link_needs_firewall_row() -> None:
    links = [ExternalLink(name="CCR", through_firewall=True)]
    l2 = Equipment(id="l2", part_id="L2", role="l2_switch", redundant=True)
    (item,) = external_link_checks(links, [l2])
    assert (item.check, item.status, item.subject) == ("external_link", CheckStatus.FAIL, "CCR")
    assert item.message == "the link goes through the firewall, but no equipment row is a firewall"
    fw = Equipment(id="fw", part_id="FW", role="firewall", redundant=True)
    assert external_link_checks(links, [l2, fw]) == []


def test_ext_landing_needs_ext_switch_row() -> None:
    links = [ExternalLink(name="Telecom", lands_on="ext")]
    (item,) = external_link_checks(links, [])
    assert item.message == "the link lands on the external switch, but no equipment row is one"
    ext = Equipment(id="ext", part_id="EXT", role="ext_switch")
    assert external_link_checks(links, [ext]) == []


def _basis(**fields: Any) -> Any:
    from bomgen.models.substation import DesignBasis

    return DesignBasis.model_validate(fields)


def ran(items: list[CheckItem]) -> list[CheckItem]:
    """The design basis items of the checks that ran; the fields a test leaves unstated
    add a Skipped item (plan G13)."""
    return [i for i in items if i.status is not CheckStatus.SKIPPED]


def _basis_lib() -> Any:
    return library(
        switch("L2", "L2", input_v_min=88, input_v_max=150),
        switch("L1", "L1"),  # no input range: not checked
        switch("EXT", "EXT"),
        powered("FW", "firewall", purdue_level="EXT"),
        powered("GPS", "gps_clock", purdue_level="L2"),
        powered(
            "WS",
            "workstation",
            supply_type="VAC",
            voltage_v=230,
            power_supplies=0,
            purdue_level="L2",
        ),
    )


def test_dc_part_whose_input_range_excludes_the_design_basis_voltage_fails() -> None:
    from bomgen.checks import design_basis_checks

    items = ran(design_basis_checks({"L2", "L1"}, _basis_lib(), _basis(dc_voltage_v=220)))
    assert [(i.check, i.status, i.subject) for i in items] == [
        ("design_basis", CheckStatus.FAIL, "L2")
    ]
    assert items[0].message == "Ruggedcom L2 is rated 88-150 V DC, outside the 220 V design basis"
    assert items[0].values["field"] == "design_basis.dc_voltage_v"


def test_ac_part_at_another_voltage_than_the_design_basis_warns() -> None:
    from bomgen.checks import design_basis_checks

    items = ran(design_basis_checks({"WS"}, _basis_lib(), _basis(ac_voltage_v=120)))
    assert [(i.status, i.subject) for i in items] == [(CheckStatus.WARN, "WS")]
    assert items[0].message == "Acme WS takes 230 V AC; the design basis says 120 V"
    assert items[0].values["field"] == "design_basis.ac_voltage_v"


def test_purdue_level_out_of_the_scope_warns() -> None:
    from bomgen.checks import design_basis_checks

    items = ran(design_basis_checks({"L2", "L1"}, _basis_lib(), _basis(purdue_scope=["L2"])))
    assert [(i.status, i.subject) for i in items] == [(CheckStatus.WARN, "L1")]
    assert items[0].message == "Ruggedcom L1 at L1, outside the Purdue scope L2"
    assert items[0].values["field"] == "design_basis.purdue_scope"


def test_gps_clock_with_no_time_sync_warns() -> None:
    from bomgen.checks import design_basis_checks

    items = ran(design_basis_checks({"GPS"}, _basis_lib(), _basis(time_sync="none")))
    assert [(i.status, i.subject) for i in items] == [(CheckStatus.WARN, "GPS")]
    assert items[0].message == "Acme GPS is a GPS clock, but the design basis has no time sync"
    assert items[0].values["field"] == "design_basis.time_sync"


def test_ext_devices_without_a_firewall_warn() -> None:
    from bomgen.checks import design_basis_checks

    scope = ["L1", "L2", "EXT"]
    items = ran(design_basis_checks({"EXT"}, _basis_lib(), _basis(purdue_scope=scope)))
    assert [(i.status, i.subject) for i in items] == [(CheckStatus.WARN, "EXT")]
    assert items[0].message == "Ruggedcom EXT at EXT with no firewall picked"
    assert not [
        i
        for i in ran(design_basis_checks({"EXT", "FW"}, _basis_lib(), _basis(purdue_scope=scope)))
        if i.status is not CheckStatus.PASS
    ]


def test_a_substation_matching_its_design_basis_passes_once() -> None:
    from bomgen.checks import design_basis_checks

    basis = _basis(dc_voltage_v=125, ac_voltage_v=230, purdue_scope=["L1", "L2", "EXT"])
    items = design_basis_checks({"L2", "L1", "EXT", "FW", "WS"}, _basis_lib(), basis)
    assert [(i.check, i.status) for i in items] == [
        ("design_basis", CheckStatus.PASS),
        ("design_basis", CheckStatus.SKIPPED),  # no time sync, no vendor list
    ]


# Plan G13, docs/ui/states.md 6.3: a check that cannot run says so; it is not a pass.


def test_g13_with_no_design_basis_one_item_says_its_3_checks_were_skipped() -> None:
    from bomgen.checks import design_basis_checks

    (item,) = design_basis_checks({"L2", "GPS", "WS"}, _basis_lib(), None)
    # no subject: the check's own name, "Design basis", is what a screen prints as the item
    assert (item.check, item.status, item.subject) == ("design_basis", CheckStatus.SKIPPED, None)
    assert item.message == (
        "Design basis not stated: 3 checks skipped (Purdue scope, time sync, vendor list). "
        "State the design basis to run them"
    )
    assert item.values == {
        "field": "design_basis.time_sync",  # Go to Design basis: the first of its empty fields
        "skipped": 3,
        "checks": "Purdue scope, time sync, vendor list",
    }


def test_g13_a_stated_design_basis_skips_each_check_whose_field_is_not_stated() -> None:
    from bomgen.checks import design_basis_checks

    items = design_basis_checks({"L2"}, _basis_lib(), _basis(dc_voltage_v=125))
    assert [i.status for i in items] == [CheckStatus.PASS, CheckStatus.SKIPPED]
    assert items[1].message == (
        "Purdue scope, time synchronisation and vendor list not stated: 3 checks skipped. "
        "State them under Design basis to run them"
    )
    assert items[1].values == {
        "field": "design_basis.time_sync",
        "skipped": 3,
        "checks": "Purdue scope, time sync, vendor list",
    }


def test_g13_the_supply_voltage_check_is_never_skipped() -> None:
    """Plan M119 checks a part's supply against the station's voltage when the design basis
    states none, so an unstated voltage skips nothing (ADR 0044, Consequences)."""
    from bomgen.checks import design_basis_checks

    basis = _basis(time_sync="none", purdue_scope=["L2"], vendor_list="avl")
    items = design_basis_checks({"WS"}, _basis_lib(), basis)
    assert [(i.status, i.subject) for i in items] == [(CheckStatus.PASS, "Design basis")]


def test_g13_a_stated_voltage_alone_still_passes_its_own_check() -> None:
    """The pass item says a check ran: the voltage comparison did, the other three did not."""
    from bomgen.checks import design_basis_checks

    items = design_basis_checks({"L2"}, _basis_lib(), _basis(ac_voltage_v=230))
    assert [(i.status, i.values.get("skipped")) for i in items] == [
        (CheckStatus.PASS, None),
        (CheckStatus.SKIPPED, 3),
    ]


def test_g13_a_design_basis_with_every_check_field_empty_passes_nothing() -> None:
    from bomgen.checks import design_basis_checks

    items = design_basis_checks({"L2"}, _basis_lib(), _basis(notes="client spec rev 3"))
    assert [(i.status, i.values["skipped"]) for i in items] == [(CheckStatus.SKIPPED, 3)]


def test_g13_a_check_report_without_a_design_basis_holds_one_skipped_item() -> None:
    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build

    loaded = _example()
    assert loaded.substation.design_basis is None
    report = check_report(loaded, build(loaded))
    (item,) = [i for i in report.items if i.status is CheckStatus.SKIPPED]
    assert item.message.startswith("Design basis not stated: 3 checks skipped")
    assert report.count(CheckStatus.SKIPPED) == 1
    assert not report.failed


def test_g13_a_skipped_item_is_counted_on_its_own_in_text_and_json() -> None:
    skipped = CheckItem(check="design_basis", status=CheckStatus.SKIPPED, message="not stated")
    ok = CheckItem(check="dc_main", status=CheckStatus.PASS, message="6 A")
    report = CheckReport(items=(ok, skipped))
    assert not report.failed
    assert report.open_warnings == 0
    text = render_text(report)
    assert "SKIPPED  design_basis  not stated" in text
    assert text.rstrip().endswith("0 failed, 0 warnings, 1 skipped, 1 passed")
    assert render_text(CheckReport(items=(ok,))).rstrip().endswith("0 failed, 0 warnings, 1 passed")
    data = json.loads(render_json(report))
    assert (data["failed"], data["items"][1]["status"]) == (False, "skipped")


# Plan N8 (M163, ADR 0046), docs/ui/states.md 6.5: the design values the app filled in for a
# new substation are one warning until the engineer confirms them.


def _assumed(fields: tuple[str, ...], filled_in: str | None) -> list[CheckItem]:
    from bomgen.checks import assumed_basis_checks
    from bomgen.io.lifecycle import AssumedBasis

    return assumed_basis_checks(AssumedBasis(fields, filled_in))


def test_n8_assumed_design_values_are_one_warning_naming_them_and_their_source() -> None:
    four = ("dc_voltage_v", "time_sync", "purdue_scope", "vendor_list")
    (item,) = _assumed(four, "filled in from GIS Substation 01")
    assert (item.check, item.status, item.subject, item.label) == (
        "design_basis",
        CheckStatus.WARN,
        None,
        None,
    )
    assert item.message == (
        "Design basis not confirmed: 4 values are assumed. DC voltage, time sync, Purdue "
        "scope and vendor list were filled in from GIS Substation 01. Confirm them or change "
        "them"
    )
    assert item.values == {"field": "design_basis.dc_voltage_v", "assumed": 4}


def test_n8_one_assumed_value_reads_in_the_singular() -> None:
    (item,) = _assumed(("time_sync",), "filled in with the standard values")
    assert item.message == (
        "Design basis not confirmed: 1 value is assumed. Time sync was filled in with the "
        "standard values. Confirm it or change it"
    )
    assert item.values["field"] == "design_basis.time_sync"  # Go to Design basis lands on it


def test_n8_a_mark_with_no_source_says_when_it_was_filled_in() -> None:
    (item,) = _assumed(("ac_voltage_v",), None)
    assert item.message.endswith(
        "AC voltage was filled in when this substation was created. Confirm it or change it"
    )


def test_n8_the_last_value_confirmed_turns_the_warning_into_a_pass() -> None:
    (item,) = _assumed((), "filled in from GIS Substation 01")
    assert (item.check, item.status, item.message) == (
        "design_basis",
        CheckStatus.PASS,
        "Design basis confirmed: no value is assumed",
    )
    assert _assumed((), None) == []  # a design basis nobody filled in: nothing to say


def test_n8_a_check_report_warns_once_and_still_skips_what_is_not_stated(
    tmp_path: Any,
) -> None:
    """A new substation's voltages are the standard ones, assumed; the engine has no
    standard for the rest, which stay not stated and keep the Skipped item of G13."""
    import shutil
    from pathlib import Path

    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build
    from bomgen.io.loader import load_substation

    shutil.copytree(Path(__file__).resolve().parents[3] / "examples", tmp_path / "p")
    file = tmp_path / "p" / "substations" / "gis01" / "substation.yaml"
    file.write_text(
        file.read_text("utf-8") + "\ndesign_basis:  # filled in with the standard values\n"
        "  dc_voltage_v: 125  # ASSUMED\n  ac_voltage_v: 230  # ASSUMED\n",
        "utf-8",
    )
    loaded = load_substation(file)
    report = check_report(loaded, build(loaded))
    basis = [(i.status, i.message) for i in report.items if i.check == "design_basis"]
    assert [s for s, _ in basis].count(CheckStatus.WARN) >= 1
    (warning,) = [m for s, m in basis if m.startswith("Design basis not confirmed")]
    assert warning.startswith(
        "Design basis not confirmed: 2 values are assumed. DC voltage and AC voltage were "
        "filled in with the standard values."
    )
    (skipped,) = [m for s, m in basis if s is CheckStatus.SKIPPED]
    assert skipped.startswith("Purdue scope, time synchronisation and vendor list not stated")


def test_n8_a_substation_with_no_design_basis_gets_no_assumed_item() -> None:
    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build

    loaded = _example()
    report = check_report(loaded, build(loaded))
    words = ("Design basis not confirmed", "Design basis confirmed")
    assert not [i for i in report.items if i.message.startswith(words)]


# Plan M119 (G14, D3 (a)): every picked part against the station supply, with or without a
# design basis, as a warning that names the row by its BOM tag and the part by make and model.

SUPPLY_PARTS = (
    powered(
        "FGR-60F.MOXA-LOW",
        "firewall",
        make="Moxa",
        model="EDR-G9010 series",
        voltage_v=24,
        input_v_min=9.6,
        input_v_max=60,
    ),
    powered("NAP-F23.ADVANTECH-MID", "monitor", make="Advantech", model="FPM-7211W", voltage_v=24),
    powered("WIDE", "rtac", voltage_v=110, input_v_min=88, input_v_max=300),
    powered("DC125", "rtac"),
    powered("AC230", "workstation", supply_type="VAC", voltage_v=230, power_supplies=0),
    powered("AC120", "workstation", supply_type="VAC", voltage_v=120, power_supplies=0),
    powered("FED", "rtac", voltage_v=24, excluded_from_power=True, power_supplies=0),
    device("CABLE"),
)


def supply_items(
    *tagged: tuple[str, str | None],
    constants: DesignConstants | None = None,
    basis: Any = None,
    picked: set[str] | None = None,
) -> list[CheckItem]:
    from bomgen.checks import supply_checks

    lines = [
        BomLine(group=Group.B, tag=tag, description=part, qty=1, part_id=part)
        for part, tag in tagged
    ]
    picked = {part for part, _ in tagged} if picked is None else picked
    lib = library(*SUPPLY_PARTS)
    return supply_checks([bom(*lines)], picked, lib, constants or DesignConstants(), basis)


def test_m119_a_part_whose_input_range_excludes_the_station_voltage_warns() -> None:
    (item,) = supply_items(("FGR-60F.MOXA-LOW", "PSA1-EXT-FW-A"))
    assert (item.check, item.status, item.panel_id, item.subject) == (
        "supply",
        CheckStatus.WARN,
        "p1",
        "PSA1-EXT-FW-A",
    )
    assert item.message == (
        "PSA1-EXT-FW-A: Moxa EDR-G9010 series is rated 9.6 to 60 V DC; "
        "the station supply is 125 V DC"
    )


def test_m119_a_part_with_no_input_range_is_checked_by_its_voltage() -> None:
    (item,) = supply_items(("NAP-F23.ADVANTECH-MID", "WS-MONITOR"))
    assert (item.status, item.subject) == (CheckStatus.WARN, "WS-MONITOR")
    assert item.message == (
        "WS-MONITOR: Advantech FPM-7211W takes 24 V DC; the station supply is 125 V DC"
    )


def test_m119_parts_on_the_station_supply_pass_silently() -> None:
    # a range that holds 125 V wins over another nominal voltage; an unpowered part, a part
    # fed from elsewhere and a part nobody picked are not checked
    tagged = [("WIDE", "R1"), ("DC125", "R2"), ("AC230", "W1"), ("FED", None), ("CABLE", None)]
    assert supply_items(*tagged) == []
    assert supply_items(("FGR-60F.MOXA-LOW", "FW"), picked=set()) == []


def test_m119_an_ac_part_at_another_voltage_warns() -> None:
    (item,) = supply_items(("AC120", None))
    assert item.subject == "Acme AC120"  # no BOM tag: the make and model
    assert item.message == "Acme AC120 takes 120 V AC; the station supply is 230 V AC"


def test_m119_the_station_voltage_is_the_effective_constant() -> None:
    at_48 = DesignConstants(dc_voltage_v=48)
    assert supply_items(("FGR-60F.MOXA-LOW", "FW"), constants=at_48) == []
    (item,) = supply_items(("DC125", "R1"), constants=at_48)
    assert item.message == "R1: Acme DC125 takes 125 V DC; the station supply is 48 V DC"


def test_m119_a_voltage_the_design_basis_compares_is_not_reported_twice() -> None:
    # design_basis_checks fails a DC range outside its stated voltage and warns an AC part
    # at another stated voltage (ADR 0031); the parts it does not compare still warn here
    basis = _basis(dc_voltage_v=125, ac_voltage_v=230)
    tagged = [("FGR-60F.MOXA-LOW", "FW"), ("AC120", "W1"), ("NAP-F23.ADVANTECH-MID", "MON")]
    assert [i.subject for i in supply_items(*tagged, basis=basis)] == ["MON"]
    assert [i.subject for i in supply_items(*tagged, basis=_basis())] == ["FW", "W1", "MON"]


def test_m119_check_report_flags_24_v_parts_on_a_substation_with_no_design_basis(
    tmp_path: Any,
) -> None:
    import re
    import shutil
    from pathlib import Path

    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build
    from bomgen.io.loader import load_substation

    shutil.copytree(Path(__file__).resolve().parents[3] / "examples", tmp_path / "ex")
    gis01 = tmp_path / "ex" / "substations" / "gis01"
    for name, old, new in [
        ("panels/psa1.yaml", "FGR-60F", "FGR-60F.MOXA-LOW"),
        ("substation.yaml", "FGR-60F", "FGR-60F.MOXA-LOW"),
        ("panels/ws.yaml", "NAP-F23", "NAP-F23.ADVANTECH-MID"),
    ]:
        path = gis01 / name
        text = path.read_text(encoding="utf-8")
        path.write_text(re.sub(rf"\b{old}\b(?![.-])", new, text), encoding="utf-8")
    loaded = load_substation(gis01 / "substation.yaml")
    assert loaded.substation.design_basis is None
    items = [i for i in check_report(loaded, build(loaded)).items if i.check == "supply"]
    assert [(i.panel_id, i.subject, i.status) for i in items] == [
        ("psa1", "PSA1-EXT-FW-A01", CheckStatus.WARN),
        ("psa2", "PSA2-EXT-FW-B01", CheckStatus.WARN),  # psa2 mirrors psa1
        ("ws", "WS-MONITOR", CheckStatus.WARN),
    ]
    assert "PSA1-EXT-FW-A01: Moxa EDR-G9010 series is rated 9.6 to 60 V DC" in items[0].message
    assert "WS-MONITOR: Advantech FPM-7211W takes 24 V DC" in items[2].message
    assert all("125 V DC" in i.message for i in items)


# ADR 0041 (i) (a): an SFP choice no port of its row uses is kept, and Checks warns.

FW_CHOICES = [
    SfpChoice(speed=PortSpeed.G1, media=Media.MM, part_id="SFP-1G"),
    SfpChoice(speed=PortSpeed.G1, media=Media.SM, extra=1),
]


def sfp_choice_items(port_plans: dict[str, Any]) -> list[CheckItem]:
    """The firewall row ``fw`` with ``FW_CHOICES``, placed as its derived part (ADR 0024)."""
    lib = library(NO_INVENTORY, *SFPS)
    fw = get(lib, "FW").model_copy(
        update={"part_id": "FW+fw", "derived_from": "FW", "sfp_choice": FW_CHOICES}
    )
    lib = lib.model_copy(update={"devices": [*lib.devices, fw]})
    p = panel([{"part_id": "FW+fw"}], port_plans=port_plans)
    entry = Equipment(id="fw", part_id="FW", role="firewall", sfp=FW_CHOICES)
    return sfp_choice_checks([entry], [(p, expand_devices(p, lib))])


def test_adr_0041_an_sfp_choice_no_port_of_its_row_uses_warns() -> None:
    (item,) = sfp_choice_items({"FW+fw": {"downlinks": [mm(2)]}})

    assert (item.check, item.status, item.subject) == ("sfp_choice", CheckStatus.WARN, "fw")
    assert item.message == (
        "SFP choice for 1G SM is not used: PSA1-EXT-FW-A01 has no 1G SM ports. Clear it on "
        "Parts, or keep it for when the row has such ports again"
    )


def test_adr_0041_sfp_choices_the_ports_use_pass_silently() -> None:
    sm = {"count": 1, "speed": "1G", "media": "SM"}
    assert sfp_choice_items({"FW+fw": {"downlinks": [mm(2)], "uplinks": [sm]}}) == []


def test_adr_0041_a_choice_on_a_row_whose_part_is_not_placed_is_not_checked() -> None:
    """Hand-written panels name the library part, never the derived one (Q87)."""
    lib = library(NO_INVENTORY, *SFPS)
    p = panel([{"part_id": "FW"}], port_plans={"FW": {"downlinks": [mm(2)]}})
    entry = Equipment(id="fw", part_id="FW", role="firewall", sfp=FW_CHOICES)
    assert sfp_choice_checks([entry], [(p, expand_devices(p, lib))]) == []


def _n14_items(serial_ports: int = 2, **roles: Any) -> list[CheckItem]:
    """The commodity role checks of a panel with the L2 switch and an RTAC (N14)."""
    from bomgen.checks import commodity_role_checks

    lib = library(
        switch("L2", "L2"),
        powered("RTAC", "rtac", tag_type="RTAC", tag_pattern="{prefix}-RTAC"),
        device("CM", "cable_manager", make="Marshcom", model="PL1U12NEBK"),
        device("CM-2", "cable_manager", make="Panduit", model="NM1"),
        device("C607", "serial_cable", make="SEL", model="SEL-C607"),
        **roles,
    )
    plans = {"RTAC": {"serial_ports": serial_ports}}
    p = panel([{"part_id": "L2"}, {"part_id": "RTAC"}], port_plans=plans)
    return commodity_role_checks([(p, expand_devices(p, lib))], lib)


def test_n14_a_role_the_catalogue_leaves_unset_warns_with_the_part_the_bom_takes() -> None:
    items = _n14_items()

    assert [(i.check, i.status, i.panel_id, i.subject) for i in items] == [
        ("commodity_role", CheckStatus.WARN, None, "cable manager"),
        ("commodity_role", CheckStatus.WARN, None, "serial cable"),
    ]
    # what a screen prints as the item, so the row does not need the subject beside a name
    assert [i.label for i in items] == [
        "Cable manager named in the library",
        "Serial cable named in the library",
    ]
    to = " \N{SINGLE RIGHT-POINTING ANGLE QUOTATION MARK} "
    assert items[0].message == (
        "The library's housekeeping catalogue names no cable manager, so the BOM takes "
        "Marshcom PL1U12NEBK, the first cable manager in the library file. Name the cable "
        f"manager under Library{to}Catalogues{to}Housekeeping."
    )
    assert items[0].values == {"role": "cable_manager", "part": "CM"}
    assert items[1].values == {"role": "serial_cable", "part": "C607"}


def test_n14_a_role_the_catalogue_names_passes_silently() -> None:
    roles: dict[str, Any] = {
        "cable_manager": {"part_id": "CM-2"},
        "serial_cable": {"part_id": "C607"},
    }
    assert _n14_items(**roles) == []


def test_n14_a_role_the_bom_does_not_take_is_not_flagged() -> None:
    assert [i.subject for i in _n14_items(serial_ports=0)] == ["cable manager"]


def test_n14_the_example_names_both_roles_so_its_report_has_no_role_warning() -> None:
    """Q151 (a): the warning lands with no golden move, as the example's library and the
    shipped library name the cable manager and the serial cable."""
    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build

    loaded = _example()
    housekeeping = loaded.library.catalogues.housekeeping
    assert housekeeping.cable_manager is not None
    assert housekeeping.serial_cable is not None
    assert housekeeping.cable_manager.part_id == "PL1U12NEBK"
    assert housekeeping.serial_cable.part_id == "SEL-C607"
    report = check_report(loaded, build(loaded))
    assert not [i for i in report.items if i.check == "commodity_role"]


# ADR 0045: ``subject`` stays the key an acceptance is stored under; ``subject_name`` is what
# the screens print for it.


def test_adr_0045_a_tbd_document_is_named_by_its_title() -> None:
    from datetime import date

    from bomgen.models.project import RegisterEntry

    entry = RegisterEntry(
        key="s1-bom",
        substation="s1",
        doc_no="TBD",
        rev="00",
        issue_date=date(2026, 11, 3),
        title="Bill of Material",
    )
    (item,) = document_number_checks({"s1-bom": entry})
    assert (item.subject, item.subject_name) == ("s1-bom", "Bill of Material")


def test_adr_0045_the_dc_mcb_set_is_named_by_make_and_family() -> None:
    (item,) = float_items({"dc_rating_v": 250})
    assert (item.subject, item.subject_name) == ("Acti9 2P", "Schneider Acti9 2P")


def test_adr_0045_the_example_report_names_a_row_and_a_part_as_the_screens_do() -> None:
    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build

    loaded = _example()
    report = check_report(loaded, build(loaded))
    named = {(i.check, i.subject): i.subject_name for i in report.items}
    # a Parts row: its name on Parts, then its part by make and model
    assert named[("part_number", "hwio")] == "I/O rack, SEL SEL-2240"
    # a tag is its own name
    assert named[("sfp_slots", "PSA1-L2-ESW-A01")] is None
    # the keys an acceptance is stored under have not moved
    assert ("dc_float", "Acti9 2P") in named
    assert not [i for i in report.items if i.check == "override" and i.subject_name]


def test_adr_0045_a_part_id_subject_is_named_by_make_and_model() -> None:
    import dataclasses

    from bomgen.checks import check_report
    from bomgen.engine.pipeline import build

    loaded = _example()
    basis = _basis(time_sync="none")
    substation = loaded.substation.model_copy(update={"design_basis": basis})
    loaded = dataclasses.replace(loaded, substation=substation)
    report = check_report(loaded, build(loaded))
    (clock,) = [
        i for i in report.items if i.check == "design_basis" and i.status is CheckStatus.WARN
    ]
    assert (clock.subject, clock.subject_name) == ("SEL-2488", "SEL SEL-2488")
    assert clock.message == "SEL SEL-2488 is a GPS clock, but the design basis has no time sync"


def test_adr_0045_the_json_report_carries_a_subject_name_only_when_there_is_one() -> None:
    bare = CheckItem(check="airflow", status=CheckStatus.PASS, message="m")
    named = CheckItem(
        check="part_number",
        status=CheckStatus.WARN,
        subject="hwio",
        subject_name="I/O rack",
        message="m",
    )
    first, second = json.loads(render_json(CheckReport(items=(bare, named))))["items"]
    assert "subject_name" not in first
    assert (second["subject"], second["subject_name"]) == ("hwio", "I/O rack")
