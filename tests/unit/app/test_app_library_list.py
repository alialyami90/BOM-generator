"""The Library's Devices list (plan N2, M166): the fields it shows, searches, filters and sorts
(docs/ui/screens.md "Library list: search, filters and sort", "The list's field set")."""

import json
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api
from bomgen.app.library_list import list_parts
from bomgen.io.loader import load_library
from bomgen.library_store.package import pack
from bomgen.models.library import DeviceType, Library

REPO = Path(__file__).parents[3]
EXAMPLE_LIBRARY = REPO / "examples" / "library.yaml"
SHIPPED_LIBRARY = REPO / "data" / "library" / "psa-devices.yaml"
DEVICE_DB = REPO / "data" / "device-db"

# the field set of screens.md "The list's field set (conflict C3)", rows 1 to 22
FIELDS = {
    "part_id",
    "make",
    "model",
    "ordering_code",
    "description",
    "category",
    "purdue_level",
    "tier",
    "original",
    "state",
    "tags",
    "supply_type",
    "voltage_v",
    "power_supplies",
    "unit_power_w",
    "ports",
    "port_total",
    "height_u",
    "operating_temp_c",
    "verified",
    "has_alternatives",
    "assumed",
}


@pytest.fixture
def app(tmp_path: Path) -> api.Api:
    return api.Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
        }
    )


def ok(envelope: dict[str, object]) -> Any:
    assert envelope["ok"] is True, envelope
    json.dumps(envelope)  # pywebview sends it to the page as JSON
    return envelope["data"]


def _install(app: api.Api, tmp_path: Path, library: Path, device_db: bool = True) -> None:
    out = tmp_path / "lib.bomlib"
    pack(library, out, name="psa", version="1.0.0", extra_dirs=[DEVICE_DB] if device_db else [])
    ok(app.import_library(str(out)))


def _library(*devices: dict[str, Any]) -> Library:
    """The example library holding only these parts (its catalogues are not read here)."""
    parts = [DeviceType.model_validate(d) for d in devices]
    return load_library(EXAMPLE_LIBRARY).model_copy(update={"devices": parts})


def _part(**fields: Any) -> dict[str, Any]:
    return {"part_id": "P-1", "category": "component", "description_template": "A part", **fields}


def test_n2_the_list_has_no_parts_when_no_library_is_installed(app: api.Api) -> None:
    assert ok(app.library_list()) == {"parts": []}


def test_n2_each_part_carries_exactly_the_22_fields_of_the_list(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path, EXAMPLE_LIBRARY)

    parts = ok(app.library_list())["parts"]

    assert parts
    for part in parts:
        assert set(part) == FIELDS, part["part_id"]


def test_n2_the_list_keeps_the_library_order(app: api.Api, tmp_path: Path) -> None:
    _install(app, tmp_path, EXAMPLE_LIBRARY)

    parts = ok(app.library_list())["parts"]

    assert [p["part_id"] for p in parts] == load_library(EXAMPLE_LIBRARY).part_ids()


def test_n2_an_alternative_names_its_original_and_an_original_none(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path, EXAMPLE_LIBRARY)

    parts = {p["part_id"]: p for p in ok(app.library_list())["parts"]}

    assert parts["SEL-2730M-EXT.MOXA-LOW"]["original"] == "SEL-2730M-EXT"
    assert parts["SEL-2730M-EXT"]["original"] is None


def test_n2_data_quality_and_alternatives_come_from_the_device_records(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path, EXAMPLE_LIBRARY)

    switch = next(p for p in ok(app.library_list())["parts"] if p["part_id"] == "RST2228-L1-24MM")

    assert switch["verified"] in {"confirmed", "partial", "unverified"}
    assert switch["has_alternatives"] is True


def test_n2_without_a_device_database_no_part_has_a_data_quality(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path, EXAMPLE_LIBRARY, device_db=False)

    parts = ok(app.library_list())["parts"]

    assert {p["verified"] for p in parts} == {None}
    assert {p["has_alternatives"] for p in parts} == {False}


def test_n2_the_description_loses_its_placeholders_and_the_spaces_round_them() -> None:
    library = _library(
        _part(part_id="A", description_template="LC, 96 core SM FOPP for {purpose}"),
        _part(part_id="B", description_template="Switch LAN-{lan} for {level}  network"),
    )

    parts = list_parts(library, {})

    assert [p["description"] for p in parts] == [
        "LC, 96 core SM FOPP for",
        "Switch LAN- for network",
    ]


def test_n2_the_port_total_counts_every_port_and_none_on_an_sfp() -> None:
    sfp_slots = {"count": 4, "speed": "1G", "kind": "sfp_slot"}
    library = _library(
        _part(
            part_id="SW",
            category="network_switch",
            ports=[{"count": 24, "speed": "100M", "media": "MM", "kind": "fixed"}, sfp_slots],
        ),
        _part(
            part_id="SFP",
            category="sfp",
            ports=[{"count": 1, "speed": "1G", "media": "MM", "kind": "fixed"}],
        ),
        _part(part_id="NONE"),
    )

    parts = {p["part_id"]: p for p in list_parts(library, {})}

    assert parts["SW"]["port_total"] == 28
    assert parts["SW"]["ports"][1] == {"count": 4, "speed": "1G", "media": None, "kind": "sfp_slot"}
    assert parts["SFP"]["port_total"] is None
    assert parts["NONE"]["port_total"] is None
    assert parts["NONE"]["ports"] == []


def test_n2_a_part_with_an_assumed_figure_says_so() -> None:
    powered = {
        "supply_type": "VDC",
        "voltage_v": 125,
        "unit_power_w": 20,
        "load_type": "CONTINUOUS",
        "power_supplies": 2,
    }
    library = _library(
        _part(
            part_id="A",
            **powered,
            sources={"unit_power_w": {"kind": "assumed", "ref": "like the RST2228"}},
        ),
        _part(
            part_id="D",
            **powered,
            sources={"unit_power_w": {"kind": "datasheet", "ref": "p. 3"}},
        ),
    )

    parts = {p["part_id"]: p for p in list_parts(library, {})}

    assert parts["A"]["assumed"] == ["rated power"]  # plan N19: the figures, in words
    assert parts["D"]["assumed"] == []
    assert (parts["A"]["supply_type"], parts["A"]["voltage_v"], parts["A"]["power_supplies"]) == (
        "VDC",
        125,
        2,
    )


def test_n2_the_list_of_the_shipped_library_is_a_fraction_of_the_overview() -> None:
    """Conflict C3: the 22 fields of every shipped part, without the device records, stay
    under 300 KB of compact JSON (the overview sent 1.3 MB for psa-devices 1.31.0)."""
    parts = list_parts(load_library(SHIPPED_LIBRARY), {})

    assert len(json.dumps(parts, separators=(",", ":"))) < 300_000
