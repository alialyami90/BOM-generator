"""Library editing in the app: the pending set and the endpoints over it (M16, ADR 0018).

The edit operations and local versions are tested in the library store's own tests; these
cover what the app adds: keeping the set between sessions, describing it for review, and
the bridge replies.
"""

import json
import shutil
from collections import OrderedDict
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api
from bomgen.app.library_edit import Pending, PendingEdits, describe, in_use, merge
from bomgen.engine.dc_dist import branch_sizing
from bomgen.io.loader import load_library
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store import device_db
from bomgen.library_store.csv_export import export_installed_csv
from bomgen.library_store.csv_import import preview_csv_import
from bomgen.library_store.package import pack
from bomgen.library_store.store import LibraryStore
from bomgen.models.library import TAG_PLACEHOLDERS
from bomgen.models.project import DesignConstants

EXAMPLES = Path(__file__).parents[3] / "examples"
# the shipped library's version, written once (plan N5)
SHIPPED_VERSION = (EXAMPLES.parent / "data" / "library" / "VERSION").read_text("utf-8").strip()
NAME = "psa-devices"
PART = "SEL-3555-RTAC"


def power(part: str, watts: float) -> dict[str, object]:
    return {"op": "set", "path": ["devices", part, "unit_power_w"], "value": watts}


def measured(part: str) -> dict[str, object]:
    """The source a power change needs (ADR 0037)."""
    source = {"unit_power_w": {"kind": "measured", "ref": "bench test"}}
    return {"op": "set", "path": ["devices", part, "sources"], "value": source}


# -- the pending set ------------------------------------------------------------------------


def test_pending_edits_survive_a_new_store_instance(tmp_path: Path) -> None:
    PendingEdits(tmp_path).save(NAME, Pending(base="1.0.0", edits=[power(PART, 80)]))
    again = PendingEdits(tmp_path).load(NAME)
    assert again == Pending(base="1.0.0", edits=[power(PART, 80)])


def test_no_pending_file_loads_as_none(tmp_path: Path) -> None:
    assert PendingEdits(tmp_path).load(NAME) is None


def test_a_damaged_pending_file_reports_a_problem_and_loads_empty(tmp_path: Path) -> None:
    store = PendingEdits(tmp_path)
    store.save(NAME, Pending(base="1.0.0", edits=[]))
    store.file(NAME).write_text("{not json", encoding="utf-8")
    loaded = store.load(NAME)
    assert loaded is not None
    assert loaded.edits == []
    assert loaded.base is None
    assert loaded.problem


def test_clear_removes_the_set(tmp_path: Path) -> None:
    store = PendingEdits(tmp_path)
    store.save(NAME, Pending(base="1.0.0", edits=[power(PART, 80)]))
    store.clear(NAME)
    assert store.load(NAME) is None


# -- merging and describing -----------------------------------------------------------------


def test_a_second_set_on_the_same_field_replaces_the_first() -> None:
    assert merge([power(PART, 80)], [power(PART, 90)], base={}) == [power(PART, 90)]


def test_setting_a_field_back_drops_its_entry() -> None:
    saved = {("devices", PART, "unit_power_w"): 25.0}
    assert merge([power(PART, 80)], [power(PART, 25.0)], base=saved) == []


def test_describe_lists_one_entry_per_changed_field_with_from_and_to() -> None:
    library = load_library(EXAMPLES / "library.yaml")
    data = library.model_dump(mode="json")
    device = next(d for d in data["devices"] if d["part_id"] == PART)
    assert device["unit_power_w"] == 62
    device["unit_power_w"] = 99.5
    device["ordering_code"] = None
    edited = type(library).model_validate(data)
    entries = describe(library, edited)
    by_field = {e["field"]: e for e in entries}
    assert by_field["unit_power_w"] == {
        "area": "Device",
        "label": PART,
        "kind": "changed",
        "field": "unit_power_w",
        "from": "62",
        "to": "99.5",
    }
    assert by_field["ordering_code"]["to"] == ""


def test_describe_lists_added_and_removed_devices() -> None:
    library = load_library(EXAMPLES / "library.yaml")
    data = library.model_dump(mode="json")
    gone = data["devices"].pop()
    clone = {**data["devices"][0], "part_id": "NEW-1"}
    data["devices"].append(clone)
    entries = describe(library, type(library).model_validate(data))
    kinds = {(e["label"], e["kind"]) for e in entries}
    assert ("NEW-1", "added") in kinds
    assert (gone["part_id"], "removed") in kinds


# -- the bridge -----------------------------------------------------------------------------


@pytest.fixture
def app(tmp_path: Path) -> api.Api:
    package = tmp_path / "lib.bomlib"
    pack(EXAMPLES / "library.yaml", package, name=NAME, version="1.0.0")
    LibraryStore(tmp_path / "libraries").import_package(package)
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


def refused(envelope: dict[str, object]) -> dict[str, str]:
    assert envelope["ok"] is False, envelope
    return envelope["error"]  # type: ignore[return-value]


def test_an_empty_pending_set_has_no_entries(app: api.Api) -> None:
    page = ok(app.library_pending())
    assert page["count"] == 0
    assert page["entries"] == []
    assert page["base"] == "1.0.0"
    assert page["next_version"] == "1.0.0+local.1"


def test_a_power_edit_without_a_source_is_refused_on_apply_naming_the_field(app: api.Api) -> None:
    ok(app.add_library_edits([power(PART, 99.5)]))
    error = refused(app.apply_library_edits("no source"))
    assert error["kind"] == "validation_failed"
    assert f"{PART}: unit_power_w changed without its source" in error["message"]
    assert ok(app.library_pending())["count"] == 1


def test_an_edited_device_is_saved_as_a_new_local_version(app: api.Api) -> None:
    page = ok(app.add_library_edits([power(PART, 99.5), measured(PART)]))
    assert page["count"] == 2
    assert ok(app.library_device(PART))["device"]["unit_power_w"] == 99.5
    applied = ok(app.apply_library_edits("Checked against the datasheet"))
    assert applied["version"] == "1.0.0+local.1"
    assert applied["previous"] == "1.0.0"
    assert ok(app.library_pending())["count"] == 0
    versions = ok(app.library_versions())["versions"]
    assert [v["version"] for v in versions if v["active"]] == ["1.0.0+local.1"]
    assert any(v["version"] == "1.0.0" for v in versions)


def test_a_set_whose_only_edit_is_a_note_is_applied(app: api.Api) -> None:
    # ADR 0037 amendment (M174), plan Q183 (1)
    note = {"op": "set", "path": ["devices", PART, "note"], "value": "Waiting for the datasheet"}
    ok(app.add_library_edits([note]))

    applied = ok(app.apply_library_edits("Local edits"))

    assert applied["version"] == "1.0.0+local.1"
    assert applied["diff"]["changed"] == {PART: ["note"]}
    device = ok(app.library_device(PART))["device"]
    assert device["note"] == "Waiting for the datasheet"
    assert device["changed_on"] is not None


def test_check_field_reports_the_models_message(app: api.Api) -> None:
    assert ok(app.check_library_field(PART, "unit_power_w", 30)) is None
    message = ok(app.check_library_field(PART, "voltage_v", -5))
    assert message
    assert "Enter a number above 0." in message


def test_an_edit_that_breaks_the_library_is_refused_and_not_kept(app: api.Api) -> None:
    error = refused(app.add_library_edits([power(PART, -1)]))
    assert error["kind"] == "invalid_edit"
    assert PART in error["message"]
    assert ok(app.library_pending())["count"] == 0


def test_an_emptied_optional_field_is_saved_as_a_remove(app: api.Api) -> None:
    ok(app.add_library_edits([{"op": "remove", "path": ["devices", PART, "ordering_code"]}]))
    assert ok(app.library_device(PART))["device"]["ordering_code"] is None
    entry = ok(app.library_pending())["entries"][0]
    assert entry["field"] == "ordering_code"
    assert entry["to"] == ""


def test_discard_returns_the_edits_for_undo(app: api.Api) -> None:
    ok(app.add_library_edits([power(PART, 99.5)]))
    reply = ok(app.discard_library_edits())
    assert reply["page"]["count"] == 0
    ok(app.add_library_edits(reply["discarded"]))
    assert ok(app.library_pending())["count"] == 1


def test_pending_keeps_its_base_when_another_version_is_activated(
    app: api.Api, tmp_path: Path
) -> None:
    ok(app.add_library_edits([power(PART, 99.5), measured(PART)]))
    second = tmp_path / "lib2.bomlib"
    pack(EXAMPLES / "library.yaml", second, name=NAME, version="1.1.0")
    LibraryStore(tmp_path / "libraries").import_package(second)
    page = ok(app.library_pending())
    assert page["base"] == "1.0.0"
    assert page["active"] == "1.1.0"
    assert page["count"] == 2
    assert ok(app.apply_library_edits(""))["previous"] == "1.0.0"


def test_a_pending_set_on_an_uninstalled_base_can_be_discarded(
    app: api.Api, tmp_path: Path
) -> None:
    PendingEdits(tmp_path / "app").save(NAME, Pending(base="9.9.9", edits=[power(PART, 1)]))
    page = ok(app.library_pending())
    assert page["problem"]
    assert "9.9.9" in page["problem"]
    assert ok(app.discard_library_edits())["page"]["count"] == 0


def test_an_unknown_device_is_refused(app: api.Api) -> None:
    assert refused(app.library_device("NOPE"))["kind"] == "not_found"


def test_library_device_shows_the_saved_value_beside_the_pending_one(app: api.Api) -> None:
    saved = ok(app.library_device(PART))["device"]["unit_power_w"]
    ok(app.add_library_edits([power(PART, 99.5)]))
    reply = ok(app.library_device(PART))
    assert reply["saved"]["unit_power_w"] == saved
    assert reply["pending_fields"] == ["unit_power_w"]


def test_m184_library_device_names_the_parts_that_bring_it_with_the_pending_edits(
    app: api.Api,
) -> None:
    """The In use banner's "In the library it comes with …" (editing.md "Device editor")."""
    assert ok(app.library_device("SEL-2241"))["brought_by"] == ["SEL-2240"]
    assert ok(app.library_device(PART))["brought_by"] == []
    ok(app.add_library_edits([{"op": "remove", "path": ["devices", "SEL-2240"]}]))
    assert ok(app.library_device("SEL-2241"))["brought_by"] == []


def test_library_device_lists_the_models_choices(app: api.Api) -> None:
    choices = ok(app.library_device(PART))["choices"]
    assert "rtac" in choices["category"]
    assert choices["supply_type"] == ["VDC", "VAC"]
    assert "CONTINUOUS" in choices["load_type"]
    assert "L2" in choices["purdue_level"]


# -- lists, new devices and deletes (PR a2) ---------------------------------------------------


def test_removing_a_device_added_in_the_set_drops_its_insert_and_its_edits() -> None:
    insert = {"op": "insert", "path": ["devices"], "value": {"part_id": "NEW-1"}}
    edit = power("NEW-1", 5)
    remove = {"op": "remove", "path": ["devices", "NEW-1"]}
    assert merge([insert, edit, power(PART, 80)], [remove], base={}) == [power(PART, 80)]


def test_describe_shows_a_changed_list_as_readable_text() -> None:
    library = load_library(EXAMPLES / "library.yaml")
    data = library.model_dump(mode="json")
    device = next(d for d in data["devices"] if d["part_id"] == "RST2228-L2")
    device["ports"] = [{"count": 4, "speed": "1G", "media": None, "kind": "sfp_slot"}]
    entry = next(
        e for e in describe(library, type(library).model_validate(data)) if e["field"] == "ports"
    )
    assert entry["to"] == "4 x 1G sfp_slot any"
    assert "{" not in entry["from"]


# M98, ADR 0042: the operating temperature in the device editor


def temperature(part: str, low: float, high: float) -> dict[str, object]:
    rated = {"min": low, "max": high}
    return {"op": "set", "path": ["devices", part, "operating_temp_c"], "value": rated}


def test_describe_shows_an_operating_temperature_as_a_range() -> None:
    library = load_library(EXAMPLES / "library.yaml")
    data = library.model_dump(mode="json")
    device = next(d for d in data["devices"] if d["part_id"] == PART)
    device["operating_temp_c"] = {"min": -40, "max": 75}

    entry = next(
        e
        for e in describe(library, type(library).model_validate(data))
        if e["field"] == "operating_temp_c"
    )

    assert (entry["from"], entry["to"]) == ("", "-40 to 75")


def test_check_field_refuses_a_lowest_temperature_above_the_highest(app: api.Api) -> None:
    rated = {"min": -40, "max": 85}
    assert ok(app.check_library_field(PART, "operating_temp_c", rated)) is None

    message = ok(app.check_library_field(PART, "operating_temp_c", {"min": 85, "max": -40}))

    assert message == "the lowest operating temperature must be below the highest"


def test_an_operating_temperature_is_saved_without_a_source(app: api.Api) -> None:
    ok(app.add_library_edits([temperature(PART, -40, 75)]))

    assert ok(app.library_device(PART))["device"]["operating_temp_c"] == {"min": -40, "max": 75}
    assert ok(app.apply_library_edits("Datasheet range"))["version"] == "1.0.0+local.1"


def test_library_device_lists_the_part_ids_and_the_list_choices(app: api.Api) -> None:
    reply = ok(app.library_device(PART))
    assert PART in reply["part_ids"]
    assert reply["choices"]["speed"] == ["10M", "100M", "1G", "2.5G", "5G", "10G", "25G"]
    assert reply["choices"]["per"] == ["unit", "serial_port"]
    assert "sfp_slot" in reply["choices"]["kind"]


def test_a_whole_port_list_is_set_and_checked(app: api.Api) -> None:
    ports = [{"count": 8, "speed": "1G", "kind": "sfp_slot", "usable_for": "uplink"}]
    edit = {"op": "set", "path": ["devices", "RST2228-L2", "ports"], "value": ports}
    assert ok(app.check_library_field("RST2228-L2", "ports", ports)) is None
    ok(app.add_library_edits([edit]))
    assert ok(app.library_device("RST2228-L2"))["device"]["ports"][0]["count"] == 8
    bad = [{"count": 0, "speed": "1G", "kind": "sfp_slot"}]
    assert ok(app.check_library_field("RST2228-L2", "ports", bad))


def test_a_new_device_copies_the_electrical_data_ports_and_parts(app: api.Api) -> None:
    page = ok(app.add_library_device("SEL-3555-RTAC-B", "rtac", "SEL", "SEL-3555 B", PART))
    assert [(e["label"], e["kind"]) for e in page["entries"]] == [("SEL-3555-RTAC-B", "added")]
    new = ok(app.library_device("SEL-3555-RTAC-B"))
    source = ok(app.library_device(PART))["device"]
    assert new["saved"] is None
    assert new["device"]["unit_power_w"] == source["unit_power_w"]
    assert new["device"]["ports"] == source["ports"]
    assert new["device"]["model"] == "SEL-3555 B"
    assert new["device"]["alt_group"] is None


def test_a_blank_device_needs_only_its_identity(app: api.Api) -> None:
    ok(app.add_library_device("SITE-CABLE", "component", "Local", "Cable", None))
    device = ok(app.library_device("SITE-CABLE"))["device"]
    assert device["description_template"] == "Local Cable"
    assert device["excluded_from_power"] is True


def test_the_library_part_picker_lists_every_part_with_the_pending_changes(
    app: api.Api,
) -> None:
    # plan N19: Start from, Parts it brings and Housekeeping pick from the one picker (M178)
    ok(app.add_library_device("SITE-CABLE", "component", "Local", "Cable", None))
    ok(app.add_library_edits([{"op": "remove", "path": ["devices", "SEL-2488"]}]))

    reply = ok(app.library_part_picker())

    assert reply["library"] == {"name": NAME, "version": "1.0.0"}
    assert reply["rule"] == "Any library part"
    ids = [o["part_id"] for o in reply["parts"]]
    assert "SITE-CABLE" in ids
    assert "SEL-2488" not in ids
    assert len(ids) == len(ok(app.library_device(PART))["part_ids"])
    rtac = next(o for o in reply["parts"] if o["part_id"] == PART)
    assert {"make", "model", "facts", "chips", "marks", "tags"} <= set(rtac)


def test_a_new_device_with_a_part_id_in_use_is_refused(app: api.Api) -> None:
    error = refused(app.add_library_device(PART, "rtac", "SEL", "x", None))
    assert error["kind"] == "invalid_edit"
    assert ok(app.library_pending())["count"] == 0


# Plan N13 (D11 (a)): a part the engineer adds starts as a draft, so Review lists it


def test_n13_a_part_added_in_the_library_starts_as_draft(app: api.Api) -> None:
    ok(app.add_library_device("SITE-CABLE", "component", "Local", "Cable", None))

    assert ok(app.library_device("SITE-CABLE"))["device"]["state"] == "draft"
    assert [r["part_id"] for r in ok(app.library_health())["review"]] == ["SITE-CABLE"]


def test_n13_a_copy_starts_as_a_draft_with_no_successor_or_last_change(app: api.Api) -> None:
    ok(
        app.add_library_edits(
            [
                {"op": "set", "path": ["devices", PART, "state"], "value": "obsolete"},
                {"op": "set", "path": ["devices", PART, "successor"], "value": "SEL-2488"},
                {"op": "set", "path": ["devices", PART, "note"], "value": "replaced, ECN 12"},
            ]
        )
    )

    ok(app.add_library_device("SEL-3555-RTAC-B", "rtac", "SEL", "SEL-3555 B", PART))

    device = ok(app.library_device("SEL-3555-RTAC-B"))["device"]
    assert device["state"] == "draft"
    assert device["successor"] is None
    assert device["note"] is None
    assert device["unit_power_w"] == ok(app.library_device(PART))["device"]["unit_power_w"]


def test_n13_an_added_alternative_starts_as_a_draft(app: api.Api) -> None:
    ok(app.add_library_device("RST-NEW", "network_switch", "X", "Y", "RST2228-L2", "RST2228-L2"))

    assert ok(app.library_device("RST-NEW"))["device"]["state"] == "draft"


def test_n13_a_new_part_is_saved_as_a_draft(app: api.Api) -> None:
    ok(app.add_library_device("SITE-CABLE", "component", "Local", "Cable", None))

    ok(app.apply_library_edits("site cable"))

    reply = ok(app.library_device("SITE-CABLE"))
    assert reply["saved"]["state"] == "draft"
    assert ok(app.library_pending())["count"] == 0


def test_n13_an_edit_keeps_the_state_of_a_part_in_the_library(app: api.Api) -> None:
    ok(app.add_library_edits([state(PART, "reviewed")]))

    ok(app.add_library_edits([{"op": "set", "path": ["devices", PART, "make"], "value": "Acme"}]))

    assert ok(app.library_device(PART))["device"]["state"] == "reviewed"


def test_a_deleted_device_is_listed_as_removed(app: api.Api) -> None:
    ok(app.add_library_edits([{"op": "remove", "path": ["devices", "SEL-2488"]}]))
    entries = ok(app.library_pending())["entries"]
    assert ("SEL-2488", "removed") in {(e["label"], e["kind"]) for e in entries}


# -- who uses a part in the open substation (Use this instead) ---------------------------------


def test_part_users_lists_the_open_substations_rows(app: api.Api, tmp_path: Path) -> None:
    project = Path(shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3"))
    reply = ok(app.library_part_users(PART, str(project / "project.yaml"), "gis01"))
    assert reply["substation"]
    wheres = {u["where"] for u in reply["uses"]}
    assert "equipment" in wheres
    assert all(set(u) == {"where", "name", "panel", "index"} for u in reply["uses"])


def test_an_equipment_use_gives_its_row_for_use_this_instead(app: api.Api, tmp_path: Path) -> None:
    project = Path(shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3"))
    uses = ok(app.library_part_users(PART, str(project / "project.yaml"), "gis01"))["uses"]
    row = next(u for u in uses if u["where"] == "equipment")
    ids = [
        e["id"]
        for e in read_yaml(project / "substations" / "gis01" / "substation.yaml").data["equipment"]
    ]
    assert ids[row["index"]] == row["name"]
    assert all(u["index"] is None for u in uses if u["where"] != "equipment")


def test_a_panel_row_names_its_panel_apart(app: api.Api, tmp_path: Path) -> None:
    project = Path(shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3"))
    uses = ok(app.library_part_users(PART, str(project / "project.yaml"), "gis01"))["uses"]
    panel = next(u for u in uses if u["where"] == "panel")
    assert panel["panel"] == "psa3"
    assert ":" not in panel["name"]
    assert all(u["panel"] is None for u in uses if u["where"] != "panel")


def test_an_unused_part_has_no_users(app: api.Api, tmp_path: Path) -> None:
    project = Path(shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3"))
    assert (
        ok(app.library_part_users("NOPE-1", str(project / "project.yaml"), "gis01"))["uses"] == []
    )


# -- datasheet records (device-db record edits) -----------------------------------------


@pytest.fixture
def app_db(tmp_path: Path) -> api.Api:
    package = tmp_path / "lib.bomlib"
    db = Path(__file__).parents[3] / "data" / "device-db"
    pack(EXAMPLES / "library.yaml", package, name=NAME, version="1.0.0", extra_dirs=[db])
    LibraryStore(tmp_path / "libraries").import_package(package)
    return api.Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )


def test_library_device_carries_its_datasheet_record(app_db: api.Api) -> None:
    reply = ok(app_db.library_device(PART))
    assert reply["record"]["datasheet"]["weight_kg"] == 9.07
    assert reply["saved_record"]["verified"] == "partial"


def test_a_datasheet_field_is_checked_with_the_records_message(app_db: api.Api) -> None:
    assert ok(app_db.check_library_record(PART, "datasheet.weight_kg", 10)) is None
    assert ok(app_db.check_library_record(PART, "verified", "maybe"))


def test_datasheet_fields_are_saved_as_a_local_version(app_db: api.Api) -> None:
    fields = {
        "datasheet.weight_kg": 10.5,
        "datasheet.power.typical_w": 60,
        "datasheet.dimensions_mm.h": 133,
        "verified": "confirmed",
    }
    page = ok(app_db.set_library_record_fields(PART, fields))
    labels = {e["field"] for e in page["entries"] if e["area"] == "Datasheet"}
    assert {"datasheet.weight_kg", "datasheet.power.typical_w", "verified"} <= labels
    assert "datasheet.dimensions_mm.h" in labels
    record = ok(app_db.library_device(PART))["record"]
    assert record["datasheet"]["dimensions_mm"]["h"] == 133
    applied = ok(app_db.apply_library_edits("datasheet"))
    assert applied["version"] == "1.0.0+local.1"
    assert ok(app_db.library_device(PART))["saved_record"]["datasheet"]["weight_kg"] == 10.5


def test_an_emptied_datasheet_field_is_removed_and_set_back_drops_it(app_db: api.Api) -> None:
    ok(app_db.set_library_record_fields(PART, {"datasheet.weight_kg": None}))
    assert ok(app_db.library_device(PART))["record"]["datasheet"]["weight_kg"] is None
    page = ok(app_db.set_library_record_fields(PART, {"datasheet.weight_kg": 9.07}))
    assert page["count"] == 0


def test_a_record_field_the_model_refuses_is_not_kept(app_db: api.Api) -> None:
    error = refused(app_db.set_library_record_fields(PART, {"verified": "maybe"}))
    assert error["kind"] == "invalid_edit"
    assert ok(app_db.library_pending())["count"] == 0


def test_a_device_without_a_record_has_none(app: api.Api) -> None:
    reply = ok(app.library_device(PART))
    assert reply["record"] is None
    assert reply["saved_record"] is None


def test_discarded_datasheet_edits_come_back_on_undo(app_db: api.Api) -> None:
    ok(app_db.set_library_record_fields(PART, {"datasheet.weight_kg": 10.5}))
    gone = ok(app_db.discard_library_edits())
    assert ok(app_db.library_pending())["count"] == 0
    page = ok(app_db.add_library_edits(gone["discarded"], gone["discarded_records"]))
    assert page["count"] == 1


def test_the_record_choices_come_from_the_model(app_db: api.Api) -> None:
    choices = ok(app_db.library_device(PART))["choices"]
    assert choices["verified"] == ["confirmed", "partial", "unverified"]
    assert "din_rail" in choices["mounting_kind"]


def test_a_record_message_reads_as_the_rule(app_db: api.Api) -> None:
    message = ok(app_db.check_library_record(PART, "datasheet.mounting_kind", "din_rail"))
    assert message.startswith("height_u is above 0")


def test_a_list_of_words_is_reviewed_as_words(app_db: api.Api) -> None:
    fields = {"datasheet.certifications": ["IEC 61850-3", "IEEE 1613"]}
    entries = ok(app_db.set_library_record_fields(PART, fields))["entries"]
    assert entries[0]["to"] == "IEC 61850-3, IEEE 1613"


# -- alternatives (ADR 0017) -------------------------------------------------------------------

SWITCH = "RST2228-L2"


def test_alternatives_list_the_device_first_with_deltas(app: api.Api) -> None:
    rows = ok(app.library_alternatives(SWITCH))["rows"]
    assert rows[0]["part_id"] == SWITCH
    assert rows[0]["is_self"] is True
    assert {r["tier"] for r in rows[1:]} == {"low", "mid", "high"}
    assert all("power_delta_w" in r for r in rows)


def test_alternatives_follow_pending_edits(app: api.Api) -> None:
    ok(app.add_library_edits([power(f"{SWITCH}.MOXA-LOW", 999)]))
    rows = ok(app.library_alternatives(SWITCH))["rows"]
    moxa = next(r for r in rows if r["part_id"] == f"{SWITCH}.MOXA-LOW")
    assert moxa["unit_power_w"] == 999


def test_a_device_without_a_group_has_only_itself(app: api.Api) -> None:
    ok(app.add_library_edits([{"op": "remove", "path": ["devices", PART, "alt_group"]}]))
    reply = ok(app.library_alternatives(PART))
    assert reply["group"] is None
    assert [r["part_id"] for r in reply["rows"]] == [PART]


def test_an_added_alternative_joins_the_group_as_a_copy(app: api.Api) -> None:
    ok(app.add_library_device("RST-NEW", "network_switch", "X", "Y", SWITCH, SWITCH))
    device = ok(app.library_device("RST-NEW"))["device"]
    assert device["alt_group"] == SWITCH
    assert "RST-NEW" in [r["part_id"] for r in ok(app.library_alternatives(SWITCH))["rows"]]


def test_tier_choices_come_from_the_model(app: api.Api) -> None:
    assert ok(app.library_device(SWITCH))["choices"]["tier"] == ["low", "mid", "high"]


def test_deleting_a_device_added_in_the_set_leaves_no_pending_change(app: api.Api) -> None:
    ok(app.add_library_device("SITE-CABLE", "component", "Local", "Cable", None))
    ok(app.add_library_edits([{"op": "remove", "path": ["devices", "SITE-CABLE"]}]))
    assert ok(app.library_pending())["count"] == 0


def test_library_device_names_each_part_by_make_and_model(app: api.Api) -> None:
    ok(app.add_library_device("SITE-CABLE", "component", "Local", "Cable", None))
    ok(app.add_library_device("SITE-BARE", "component", "", "", None))
    names = ok(app.library_device(PART))["part_names"]
    assert names["SITE-CABLE"] == "Local Cable"
    assert names["SITE-BARE"] == ""
    assert set(names) == set(ok(app.library_device(PART))["part_ids"])


# -- messages in words (docs/ui/polish-v02.md item 2; editing.md "Validation") -----------------


def test_a_blank_child_part_asks_to_pick_a_part(app: api.Api) -> None:
    message = ok(app.check_library_field(PART, "children", [{"part_id": "", "qty": 1}]))
    assert message == "Pick a part from the library."


def test_a_type_error_in_a_list_is_given_in_words(app: api.Api) -> None:
    port = {"count": "a", "speed": "100M", "media": "RJ45", "kind": "fixed", "usable_for": "any"}
    message = ok(app.check_library_field(PART, "ports", [port]))
    assert message == "Enter a whole number, for example 2."


def test_an_engine_message_already_in_words_is_kept(app: api.Api) -> None:
    message = ok(app.check_library_field(PART, "children", [{"part_id": "NOPE", "qty": 1}]))
    assert message == '"NOPE" is not in this library. Pick another part.'


# ADR 0037 in the device editor (M67c)


def test_the_state_and_source_kind_choices_come_from_the_model(app: api.Api) -> None:
    choices = ok(app.library_device(SWITCH))["choices"]
    assert choices["state"] == ["draft", "reviewed", "released", "obsolete"]
    assert choices["source_kind"] == ["datasheet", "contractor", "assumed", "measured"]


def test_describe_lists_one_entry_per_changed_source() -> None:
    library = load_library(EXAMPLES / "library.yaml")
    data = library.model_dump(mode="json")
    device = next(d for d in data["devices"] if d["part_id"] == PART)
    device["sources"] = {"unit_power_w": {"kind": "measured", "ref": "bench test", "date": None}}
    entries = describe(library, type(library).model_validate(data))
    assert entries == [
        {
            "area": "Device",
            "label": PART,
            "kind": "changed",
            "field": "sources.unit_power_w",
            "from": "",
            "to": "measured: bench test",
        }
    ]


# -- review and health (M68) ------------------------------------------------------------------


def state(part: str, value: str) -> dict[str, object]:
    return {"op": "set", "path": ["devices", part, "state"], "value": value}


def test_health_counts_states_with_the_pending_edits(app: api.Api) -> None:
    ok(app.add_library_edits([state(PART, "draft")]))

    health = ok(app.library_health())

    assert health["states"]["draft"] == 1
    assert health["states"]["obsolete"] == 0


def test_review_lists_draft_and_reviewed_parts_with_their_missing_sources(app: api.Api) -> None:
    ok(app.add_library_edits([state(PART, "reviewed")]))

    review = ok(app.library_health())["review"]

    assert [r["part_id"] for r in review] == [PART]
    assert review[0]["state"] == "reviewed"
    assert "unit_power_w" in review[0]["missing"]


def test_health_says_where_projects_on_this_pc_use_an_obsolete_part(
    app: api.Api, tmp_path: Path
) -> None:
    shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2")
    ok(app.add_library_edits([state(PART, "obsolete")]))

    obsolete = ok(app.library_health())["obsolete_in_use"]

    assert [o["part_id"] for o in obsolete] == [PART]
    assert obsolete[0]["where"] == [
        "JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS · gis01"
    ]


def test_health_sees_an_obsolete_part_on_a_hand_written_panel_or_in_loose_material(
    app: api.Api, tmp_path: Path
) -> None:
    # plan Q185 (2) (a): the Where used scan, not the Parts rows alone (M178)
    shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2")
    ok(app.add_library_edits([state("SEL-3355", "obsolete"), state("NAP-K55", "obsolete")]))

    obsolete = ok(app.library_health())["obsolete_in_use"]

    where = "JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS · gis01"
    assert [(o["part_id"], o["where"]) for o in obsolete] == [
        ("SEL-3355", [where]),
        ("NAP-K55", [where]),
    ]


def test_health_leaves_out_a_substation_the_where_used_scan_could_not_read() -> None:
    usage = {
        "projects": [
            {
                "name": "P",
                "substations": [
                    {"id": "s1", "uses": {PART: [{"text": "Parts: RTAC", "go": "#/parts/r"}]}},
                    {"id": "s2", "uses": None},
                ],
            },
            {"name": "Q", "substations": []},  # its project file has errors
            # a copy of P in another folder says the same, so once (as before M178)
            {"name": "P", "substations": [{"id": "s1", "uses": {PART: []}}]},
        ]
    }

    assert in_use(usage) == {PART: ["P · s1"]}


def test_health_lists_the_weak_spots_as_rows(app: api.Api) -> None:
    health = ok(app.library_health())

    assert set(health) >= {"assumed", "alone", "mcb_gaps", "housekeeping_gaps"}
    assert all({"part_id", "name"} <= set(row) for row in health["alone"])


# -- propose from project (M69) ---------------------------------------------------------------


def project_on_installed_library(tmp_path: Path) -> tuple[str, int]:
    """The example project in the workspace, built with the installed library; the RTAC's row."""
    folder = tmp_path / "workspace" / "jfgp2"
    shutil.copytree(EXAMPLES, folder)
    text = (folder / "project.yaml").read_text(encoding="utf-8")
    text = text.replace("  file: library.yaml\n", "").replace(
        f"version: {SHIPPED_VERSION}", "version: 1.0.0"
    )
    (folder / "project.yaml").write_text(text, encoding="utf-8")
    equipment = read_yaml(folder / "substations" / "gis01" / "substation.yaml").data["equipment"]
    index = next(i for i, e in enumerate(equipment) if e.get("part_id") == PART)
    return str(folder / "project.yaml"), index


def test_propose_from_project_creates_pending_edit_with_source(
    app: api.Api, tmp_path: Path
) -> None:
    project, index = project_on_installed_library(tmp_path)
    ok(app.set_part_override(project, "gis01", index, "unit_power_w", 31.5))

    ok(app.propose_library_edit(project, "gis01", index, "unit_power_w", "measured", "bench test"))

    device = ok(app.library_device(PART))["device"]
    assert device["unit_power_w"] == 31.5
    assert device["sources"]["unit_power_w"] == {
        "kind": "measured",
        "ref": "bench test",
        "date": None,
    }
    assert device["state"] == "draft"
    review = ok(app.library_health())["review"]
    assert [r["part_id"] for r in review] == [PART]
    assert "JAFURAH JFGP2" in review[0]["note"]
    assert "bench test" in review[0]["note"]


def test_a_released_part_stays_released_when_the_owner_confirms(
    app: api.Api, tmp_path: Path
) -> None:
    project, index = project_on_installed_library(tmp_path)
    ok(app.set_part_override(project, "gis01", index, "unit_power_w", 31.5))

    ok(
        app.propose_library_edit(
            project, "gis01", index, "unit_power_w", "datasheet", "p. 4", keep_released=True
        )
    )

    assert ok(app.library_device(PART))["device"]["state"] == "released"


def test_a_value_the_row_does_not_override_cannot_be_proposed(app: api.Api, tmp_path: Path) -> None:
    project, index = project_on_installed_library(tmp_path)

    error = refused(
        app.propose_library_edit(project, "gis01", index, "unit_power_w", "measured", "x")
    )

    assert error["kind"] == "invalid_edit"
    assert ok(app.library_pending())["count"] == 0


def test_a_project_on_its_own_library_file_cannot_propose(app: api.Api, tmp_path: Path) -> None:
    folder = tmp_path / "workspace" / "jfgp2"
    shutil.copytree(EXAMPLES, folder)
    project = str(folder / "project.yaml")

    error = refused(app.propose_library_edit(project, "gis01", 0, "unit_power_w", "measured", "x"))

    assert error["kind"] == "invalid_edit"


# -- the device records are read once (gap-closure N4, audit 3.3) ---------------------------


@pytest.fixture
def n4_app_parses(monkeypatch: pytest.MonkeyPatch) -> list[int]:
    """An empty records cache, and one entry per parse of a device database."""
    monkeypatch.setattr(device_db, "_RECORDS", OrderedDict())
    parses: list[int] = []
    real = device_db.parse_device_records

    def counted(*args: Any, **kwargs: Any) -> Any:
        parses.append(1)
        return real(*args, **kwargs)

    monkeypatch.setattr(device_db, "parse_device_records", counted)
    return parses


def test_n4_the_records_are_read_once_for_two_library_calls(
    app_db: api.Api, n4_app_parses: list[int]
) -> None:
    ok(app_db.library_overview())
    ok(app_db.library_device(PART))
    ok(app_db.library_alternatives(PART))
    ok(app_db.library_catalogues())
    ok(app_db.library_health())

    assert len(n4_app_parses) == 1


def test_n4_an_edit_that_writes_a_local_version_is_seen_at_once(
    app_db: api.Api, n4_app_parses: list[int]
) -> None:
    assert ok(app_db.library_part_figures(PART))["record"]["datasheet"]["weight_kg"] == 9.07
    ok(app_db.set_library_record_fields(PART, {"datasheet.weight_kg": 10.5}))

    ok(app_db.apply_library_edits("datasheet"))

    assert ok(app_db.library_overview())["library"]["version"] == "1.0.0+local.1"
    assert ok(app_db.library_part_figures(PART))["record"]["datasheet"]["weight_kg"] == 10.5


# -- plan N12 (M167): the seven fields the device editor gained ---------------------------------

CABLE = "SEL-C961-050"


def put(part: str, key: str, value: object) -> dict[str, object]:
    return {"op": "set", "path": ["devices", part, key], "value": value}


def test_n12_a_figure_of_0_is_refused_in_the_fields_own_words(app: api.Api) -> None:
    """editing.md "the seven fields of plan N12": the model's "Enter a number above 0." is
    never shown; each field says it with its own example."""
    assert ok(app.check_library_field(PART, "input_v_min", 0)) == (
        "Enter a number above 0, for example 88."
    )
    assert ok(app.check_library_field(PART, "input_v_max", 0)) == (
        "Enter a number above 0, for example 300."
    )
    assert ok(app.check_library_field(PART, "inrush_ms", 0)) == (
        "Enter a number above 0, for example 3.6."
    )
    assert ok(app.check_library_field(CABLE, "length_m", 0)) == (
        "Enter a length in metres above 0, for example 2."
    )


def test_n12_a_lowest_input_voltage_above_the_highest_is_refused_in_words(app: api.Api) -> None:
    source = {"input_v_max": {"kind": "datasheet", "ref": "p. 4"}}
    edits = [put(PART, "input_v_min", 88), put(PART, "input_v_max", 300)]
    ok(app.add_library_edits([*edits, put(PART, "sources", source)]))
    pair = "The lowest input voltage must not be above the highest."

    assert ok(app.check_library_field(PART, "input_v_max", 50)) == pair
    assert ok(app.check_library_field(PART, "input_v_min", 400)) == pair
    assert ok(app.check_library_field(PART, "input_v_min", 100)) is None


def test_n12_an_unknown_word_in_a_tag_pattern_is_named(app: api.Api) -> None:
    message = ok(app.check_library_field(PART, "tag_pattern", "{prefix}-{unit}"))

    assert message == (
        "Use only {prefix}, {level}, {type}, {lan}, {lan_index} and {nn}. "
        "{unit} is not one of them."
    )
    assert all(f"{{{word}}}" in message for word in TAG_PLACEHOLDERS)


def test_n12_two_unknown_words_in_a_tag_pattern_are_both_named(app: api.Api) -> None:
    message = ok(app.check_library_field(PART, "tag_pattern", "{prefix}-{unit}-{foo}"))

    assert message.endswith(" {foo} and {unit} are not among them.")


def test_n12_a_brace_left_open_or_never_opened_in_a_tag_pattern_is_named(app: api.Api) -> None:
    assert ok(app.check_library_field(PART, "tag_pattern", "{prefix}-{nn")) == (
        "Close each brace. Write {nn}, not {nn."
    )
    assert ok(app.check_library_field(PART, "tag_pattern", "{prefix}-nn}")) == (
        "Open each brace. Write {nn}, not nn}."
    )
    assert ok(app.check_library_field(PART, "tag_pattern", "{prefix}-{nn}")) is None
    assert ok(app.check_library_field(PART, "tag_pattern", "{pre{fix}")) == (
        "Write each word in braces, for example {nn}."
    )


def test_n12_a_highest_input_voltage_without_its_source_is_refused_on_apply(
    app: api.Api,
) -> None:
    ok(app.add_library_edits([put(PART, "input_v_max", 280)]))

    error = refused(app.apply_library_edits("no source"))

    assert f"{PART}: input_v_max changed without its source" in error["message"]


def test_n12_the_seven_fields_are_reviewed_applied_and_round_trip_through_the_csv(
    app: api.Api, tmp_path: Path
) -> None:
    note = "Waiting for the datasheet of the 125 V version"
    source = {"input_v_max": {"kind": "datasheet", "ref": "SEL-3555 datasheet p. 4"}}
    seven = [
        put(PART, "input_v_min", 88),
        put(PART, "input_v_max", 300),
        put(PART, "sources", source),
        put(PART, "inrush_ms", 3.6),
        put(PART, "tag_pattern", "{prefix}-RTAC{nn}"),
        put(PART, "note", note),
        put(CABLE, "media", "SM"),
        put(CABLE, "length_m", 2),
    ]
    expected = {
        (PART, "input_v_min", "88"),
        (PART, "input_v_max", "300"),
        (PART, "inrush_ms", "3.6"),
        (PART, "tag_pattern", "{prefix}-RTAC{nn}"),
        (CABLE, "media", "SM"),
        (CABLE, "length_m", "2"),
    }

    page = ok(app.add_library_edits(seven))
    reviewed = {(e["label"], e["field"], e["to"]) for e in page["entries"]}
    assert expected | {(PART, "note", note)} <= reviewed

    version = ok(app.apply_library_edits("Input ranges"))["version"]

    device = ok(app.library_device(PART))["device"]
    assert (device["input_v_min"], device["input_v_max"], device["inrush_ms"]) == (88, 300, 3.6)
    assert device["note"] == note  # the part's own note is kept over the set's
    store = LibraryStore(tmp_path / "libraries")
    export_installed_csv(store, NAME, tmp_path / "csv", version=version)
    assert preview_csv_import(tmp_path / "csv", store, NAME, base=version).changes == []
    against_base = preview_csv_import(tmp_path / "csv", store, NAME, base="1.0.0")
    assert {
        (PART, "input_v_min", "88.0"),
        (PART, "input_v_max", "300.0"),
        (PART, "inrush_ms", "3.6"),
        (PART, "tag_pattern", "{prefix}-RTAC{nn}"),
        (PART, "note", note),
        (CABLE, "media", "SM"),
        (CABLE, "length_m", "2.0"),
    } <= {(c.key, c.field, c.new) for c in against_base.changes}


def test_n12_a_short_inrush_set_in_the_editor_does_not_size_the_branch_mcb(
    app: api.Api, tmp_path: Path
) -> None:
    source = {"inrush_a": {"kind": "datasheet", "ref": "p. 4"}}
    ok(app.add_library_edits([put(PART, "inrush_a", 20), put(PART, "sources", source)]))
    ok(app.apply_library_edits("inrush"))
    ok(app.add_library_edits([put(PART, "inrush_ms", 3.6)]))
    ok(app.apply_library_edits("short inrush"))

    store = LibraryStore(tmp_path / "libraries")
    rating = {}
    for version in ("1.0.0+local.1", "1.0.0+local.2"):
        library = load_library(store.library_file(NAME, version))
        device = library.get(PART)
        assert device is not None
        rating[version] = branch_sizing(device, library, DesignConstants()).rating_a

    assert rating["1.0.0+local.2"] < rating["1.0.0+local.1"]
