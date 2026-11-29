"""The Library detail pane's data (plan N19, M168): the figures the engine sizes with and
where each comes from (docs/ui/components.md "Figures the engine uses"), and where a part is
used across the projects Home lists ("Where used")."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api
from bomgen.app.library_detail import brought_by, part_figures, part_usage
from bomgen.io.loader import load_library
from bomgen.library_store.package import pack
from bomgen.library_store.store import LibraryStore
from bomgen.models.library import DeviceType

REPO = Path(__file__).parents[3]
EXAMPLES = REPO / "examples"
SHIPPED_LIBRARY = REPO / "data" / "library" / "psa-devices.yaml"
DEVICE_DB = REPO / "data" / "device-db"
SIEMENS = (
    "https://assets.new.siemens.com/siemens/assets/api/uuid:7c5d5b6f-4c7a-4917-b9d4-"
    "4781694f0bb6/di-pa-ci-rst2228-brochure-en.pdf"
)
MINUS = "\u2212"


@pytest.fixture(scope="module")
def shipped() -> Any:
    return load_library(SHIPPED_LIBRARY)


def ok(envelope: dict[str, object]) -> Any:
    assert envelope["ok"] is True, envelope
    json.dumps(envelope)  # pywebview sends it to the page as JSON
    return envelope["data"]


def rows(device: DeviceType) -> dict[str, dict[str, Any]]:
    return {row["key"]: row for row in part_figures(device)}


def _device(**fields: Any) -> DeviceType:
    powered = {
        "supply_type": "VDC",
        "voltage_v": 125,
        "unit_power_w": 20,
        "load_type": "CONTINUOUS",
        "power_supplies": 1,
    }
    return DeviceType.model_validate(
        {"part_id": "P-1", "category": "component", "description_template": "A part"}
        | powered
        | fields
    )


# -- the figures the engine uses ----------------------------------------------------------------


def test_n19_a_switch_lists_its_figures_in_the_designs_order_and_words(shipped: Any) -> None:
    figures = part_figures(shipped.get("RST2228-L2"))

    assert [(f["label"], f["value"]) for f in figures] == [
        ("Rated power", ["77 W, continuous"]),
        ("Supply", ["125 V DC, 2 supplies"]),
        ("Input range", ["88 to 300 V"]),
        ("Inrush", ["Not given"]),
        ("Mounting", ["Rack, 1 U"]),
        ("Ports", ["20 \u00d7 1G SFP slot", "4 \u00d7 1G SFP slot, uplink"]),
        ("Temperature", [f"{MINUS}40 to 85 \u00b0C"]),
    ]


def test_n19_each_sized_figure_carries_the_source_the_model_records(shipped: Any) -> None:
    figures = rows(shipped.get("RST2228-L2"))

    assert figures["power"]["source"] == {"kind": "datasheet", "ref": SIEMENS, "date": None}
    assert figures["ports"]["source"] == {
        "kind": "assumed",
        "ref": "the spec's example workbook",
        "date": None,
    }
    assert figures["mount"]["source"]["kind"] == "datasheet"


def test_n19_the_input_range_source_covers_its_highest_value_only(shipped: Any) -> None:
    rng = rows(shipped.get("RST2228-L2"))["range"]

    assert rng["source"]["ref"] == SIEMENS
    assert rng["note"] == "for the highest value"


def test_n19_supply_cores_and_temperature_have_no_source_in_the_model(shipped: Any) -> None:
    figures = rows(shipped.get("RST2228-L2"))

    for key in ("supply", "temp"):
        assert figures[key]["source"] is None
        assert figures[key]["sized"] is False  # so no "No source" badge either
    assert rows(shipped.get("FOPP-96SM"))["cores"] == {
        "key": "cores",
        "label": "Fibre cores",
        "value": ["96"],
        "source": None,
        "sized": False,
        "missing": False,
        "note": None,
    }


def test_n19_a_figure_a_powered_part_lacks_reads_not_given_with_no_source(shipped: Any) -> None:
    inrush = rows(shipped.get("RST2228-L2"))["inrush"]

    assert (inrush["value"], inrush["missing"], inrush["source"], inrush["sized"]) == (
        ["Not given"],
        True,
        None,
        False,
    )


def test_n19_a_passive_part_is_left_out_of_the_power_total(shipped: Any) -> None:
    figures = rows(shipped.get("FOPP-96SM"))

    assert list(figures) == ["power", "mount", "cores"]  # no supply, range or inrush to give
    assert figures["power"]["value"] == ["Left out of the power total"]
    assert figures["power"]["sized"] is False
    assert figures["mount"]["source"]["kind"] == "assumed"


def test_n19_a_sized_figure_without_a_source_says_it_has_none() -> None:
    """ADR 0037 lets a part that predates it keep a figure with no source: "No source"."""
    power = rows(_device())["power"]

    assert (power["source"], power["sized"]) == (None, True)


def test_n19_inrush_mounting_and_one_ended_ranges_read_in_words() -> None:
    figures = rows(
        _device(
            inrush_a=3,
            inrush_ms=10,
            height_u=0,
            input_v_min=88,
            ports=[
                {"count": 16, "speed": "100M", "media": "MM", "kind": "fixed", "usable_for": "ied"}
            ],
            sources={
                "inrush_a": {"kind": "contractor", "ref": "sheet DS-2210", "date": "2026-10-31"}
            },
        )
    )

    assert figures["inrush"]["value"] == ["3 A for 10 ms"]
    assert figures["inrush"]["source"] == {
        "kind": "contractor",
        "ref": "sheet DS-2210",
        "date": "2026-10-31",
    }
    assert figures["mount"]["value"] == ["DIN rail"]
    assert figures["range"]["value"] == ["88 V or more"]
    assert figures["range"]["source"] is None  # the model records the highest value's only
    assert figures["range"]["sized"] is False
    assert figures["ports"]["value"] == ["16 \u00d7 100M MM, for IEDs"]
    assert rows(_device(input_v_max=300))["range"]["value"] == ["up to 300 V"]
    assert rows(_device(inrush_a=20))["inrush"]["value"] == ["20 A"]


def test_n19_the_parts_that_bring_a_part_are_its_parents_in_the_library(shipped: Any) -> None:
    assert brought_by(shipped, "LPA37-696") == ["NAP-K55"]
    assert brought_by(shipped, "FOPP-SPOOL")[0] == "FOPP-96SM"
    assert brought_by(shipped, "RST2228-L2") == []


# -- the endpoint the pane calls per part ---------------------------------------------------------


@pytest.fixture
def app(tmp_path: Path) -> api.Api:
    return api.Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )


def _install(app: api.Api, tmp_path: Path, library: Path = SHIPPED_LIBRARY) -> None:
    out = tmp_path / "lib.bomlib"
    pack(library, out, name="psa-devices", version="1.0.0", extra_dirs=[DEVICE_DB])
    ok(app.import_library(str(out)))


def test_n19_the_pane_reads_one_part_by_a_call_of_its_own(app: api.Api, tmp_path: Path) -> None:
    _install(app, tmp_path)

    part = ok(app.library_part_figures("NAP-K55"))

    assert part["part_id"] == "NAP-K55"
    assert part["figures"][0]["label"] == "Rated power"
    assert part["record"]["datasheet"]["summary"]  # the Datasheet tab's record
    assert part["record"]["alternatives"]
    assert part["brought_by"] == []
    assert ok(app.library_part_figures("LPA37-696"))["brought_by"] == ["NAP-K55"]
    assert set(part) == {
        "part_id",
        "tag_type",
        "min_branch_mcb_a",
        "figures",
        "brought_by",
        "record",
    }


def test_n19_a_part_the_library_lacks_is_not_found(app: api.Api, tmp_path: Path) -> None:
    _install(app, tmp_path)

    envelope = app.library_part_figures("NO-SUCH-PART")

    assert envelope["ok"] is False
    assert envelope["error"]["kind"] == "not_found"  # type: ignore[index]


def test_n19_a_part_without_a_record_has_none(app: api.Api, tmp_path: Path) -> None:
    _install(app, tmp_path)

    assert ok(app.library_part_figures("C9300-24T-A"))["record"] is None


# -- where used -----------------------------------------------------------------------------------


def _project(workspace: Path, folder: str, *, own_library: bool = True) -> Path:
    """A copy of the example project; without its own library it is built with the
    installed psa-devices 1.0.0."""
    target = workspace / folder
    shutil.copytree(EXAMPLES, target)
    project = target / "project.yaml"
    text = project.read_text(encoding="utf-8")
    if not own_library:
        text = text.replace("  version: 1.31.0\n  file: library.yaml\n", "  version: 1.0.0\n")
    project.write_text(text, encoding="utf-8")
    return project


def _uses(usage: dict[str, Any], part_id: str) -> dict[str, list[dict[str, str]]]:
    return {
        f"{p['name']} / {s['name']}": s["uses"][part_id]
        for p in usage["projects"]
        for s in p["substations"]
        if s["uses"] and part_id in s["uses"]
    }


def test_n19_where_used_lists_every_place_a_substation_names_the_part(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path)
    _project(tmp_path / "workspace", "example", own_library=False)

    usage = ok(app.library_part_usage())

    [project] = usage["projects"]
    assert project["library"] is None  # built with the active version
    [substation] = project["substations"]
    assert (substation["id"], substation["name"], substation["problem"]) == (
        "gis01",
        "GIS Substation",
        None,
    )
    assert substation["uses"]["RST2228-L1-24MM"] == [
        {"text": "Parts: L1 switch", "go": "#/parts/l1"},
        {"text": "PSA Cabinet - 001, hand-written: 1 device", "go": "#/panels/psa1/devices"},
        # psa2 mirrors psa1: its rows are psa1's, listed there
    ]
    assert substation["uses"]["LPA37-696"] == [{"text": "Loose material: 1 item", "go": "#/loose"}]
    assert substation["uses"]["SEL-3355"] == [
        {"text": "WS Console, hand-written: 1 device", "go": "#/panels/ws/devices"}
    ]
    assert usage["counted"] == {"projects": 1, "substations": 1, "unreadable": 0}


def test_n19_where_used_counts_a_spare_and_an_sfp_choice(tmp_path: Path) -> None:
    project = _project(tmp_path, "example")
    sub = project.parent / "substations" / "gis01" / "substation.yaml"
    row = "{ id: l1, part_id: RST2228-L1-24MM, role: l1_switch, redundant: true"
    text = sub.read_text(encoding="utf-8")
    assert row in text
    text = text.replace(row, f"{row}, sfp: [{{ speed: 1G, media: MM, part_id: SFP-1G-SX-MM }}]")
    sub.write_text(
        text + "\nspares_list:\n  extra:\n    - { part_id: SEL-C607, qty: 2 }\n", encoding="utf-8"
    )

    [project_usage] = part_usage([project], LibraryStore(tmp_path / "libraries"), None)["projects"]

    uses = project_usage["substations"][0]["uses"]
    assert uses["SEL-C607"] == [{"text": "Spares: 1 item", "go": "#/spares"}]
    assert {"text": "Parts: L1 switch, SFP", "go": "#/parts/l1"} in uses["SFP-1G-SX-MM"]


def test_n19_where_used_names_the_library_a_project_is_built_with(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path)
    _project(tmp_path / "workspace", "example")

    [project] = ok(app.library_part_usage())["projects"]

    assert project["library"] == "its own library file"
    assert project["name"].startswith("JAFURAH JFGP2")
    assert Path(project["folder"]).name == "example"


def test_n19_a_substation_that_does_not_load_is_skipped_and_says_why(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path)
    _project(tmp_path / "workspace", "good", own_library=False)
    broken = _project(tmp_path / "workspace", "broken", own_library=False)
    sub = broken.parent / "substations" / "gis01" / "substation.yaml"
    sub.write_text(sub.read_text(encoding="utf-8") + "\nno_such_key: 1\n", encoding="utf-8")

    usage = ok(app.library_part_usage())

    by_folder = {Path(p["folder"]).name: p for p in usage["projects"]}
    [unread] = by_folder["broken"]["substations"]
    assert unread["uses"] is None
    assert unread["name"] == "GIS Substation"
    assert (
        unread["problem"] == "Its files have 1 error, so its rows were not read. Open Checks there."
    )
    assert by_folder["good"]["substations"][0]["uses"]["RST2228-L2"]
    assert usage["counted"] == {"projects": 2, "substations": 2, "unreadable": 1}


def test_n19_a_project_file_that_does_not_load_is_skipped_and_says_why(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path)
    broken = _project(tmp_path / "workspace", "broken")
    broken.write_text("project: [\n", encoding="utf-8")

    [project] = ok(app.library_part_usage())["projects"]

    assert project["name"] == "broken"
    assert project["substations"] == []
    assert project["problem"] == (
        "Its project file has errors, so its substations were not read. Open it from Home to "
        "see them."
    )


def test_n19_where_used_reads_nothing_when_no_project_is_listed(
    app: api.Api, tmp_path: Path
) -> None:
    _install(app, tmp_path)

    assert ok(app.library_part_usage()) == {
        "projects": [],
        "counted": {"projects": 0, "substations": 0, "unreadable": 0},
    }


def test_n19_part_usage_reads_the_project_files_it_is_given(tmp_path: Path) -> None:
    store = LibraryStore(tmp_path / "libraries")
    project = _project(tmp_path, "example")

    usage = part_usage([project], store, active=None)

    assert usage["counted"]["substations"] == 1
    assert usage["projects"][0]["file"] == str(project)


# -- the list and the overview the pane no longer needs --------------------------------------------


def test_n19_the_lists_assumed_mark_names_the_assumed_figures(app: api.Api, tmp_path: Path) -> None:
    """The Data column's Assumed mark has the figures in its tooltip (screens.md N19)."""
    _install(app, tmp_path)

    parts = {p["part_id"]: p for p in ok(app.library_list())["parts"]}

    assert parts["RST2228-L2"]["assumed"] == ["ports"]
    assert parts["SEL-3555-GW"]["assumed"] == ["rated power"]
    assert parts["SEL-2730M-EXT"]["assumed"] == []


def test_n19_the_overview_keeps_only_what_its_readers_need(app: api.Api, tmp_path: Path) -> None:
    """Conflict C3: the pane reads its part per call and the list has its own reply, so the
    overview keeps the library's facts, the catalogues and each record's grade."""
    _install(app, tmp_path)

    overview = ok(app.library_overview())

    assert set(overview) == {"library", "records_problem", "catalogues", "verified"}
    assert overview["verified"]["RST2228-L2"] in {"confirmed", "partial", "unverified"}
    assert overview["verified"]["MCB-A9F74201"]  # the Catalogues tab's Data column
    assert len(json.dumps(overview, separators=(",", ":"))) < 20_000
