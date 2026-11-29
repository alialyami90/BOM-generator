"""Preview endpoint of the desktop app (plan M10d)."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api
from bomgen.app import preview as preview_module
from bomgen.engine.errors import EngineError

EXAMPLES = Path(__file__).parents[3] / "examples"
SUBSTATION = Path("substations") / "gis01" / "substation.yaml"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3")
    return tmp_path / "workspace" / "jfgp2-pkg3" / "project.yaml"


@pytest.fixture
def app(tmp_path: Path) -> api.Api:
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


@pytest.fixture
def page(app: api.Api, project: Path) -> Any:
    return ok(app.preview_substation(str(project), "gis01"))


def test_preview_lists_one_sheet_per_panel_with_its_cabinet(page: Any) -> None:
    assert [(p["panel_id"], p["sheet"]) for p in page["panels"]] == [
        ("psa1", "1"),
        ("psa2", "2"),
        ("psa3", "3"),
        ("ws", "4"),
    ]
    assert page["panels"][0]["cabinet"] == "PSA Cabinet - 001"
    assert page["panels"][0]["title"] == [
        "861-GIS01-PSA-0001",
        "GIS Substation - PSA Cabinet - 001",
    ]
    assert page["calc_sheets"]["power"] == "Power Consumption"
    assert page["reason"] is None


def test_bom_rows_number_in_order_and_span_parent_tags(page: Any) -> None:
    rows = page["panels"][0]["rows"]
    assert [r["sr"] for r in rows] == list(range(1, len(rows) + 1))
    parents = [r for r in rows if r["tag_rows"] > 1]
    assert parents
    first = parents[0]
    children = [r for r in rows if r["parent"] == first["sr"] - 1]
    assert first["tag_rows"] == children[-1]["sr"] - first["sr"] + 1
    assert any(r["separator_before"] for r in rows)
    assert page["panels"][0]["hwio_total"] == sum(r["hwio"] for r in rows)


def test_a_quantity_written_as_a_sum_keeps_its_parts(page: Any) -> None:
    quantities = [r["qty"] for p in page["panels"] for r in p["rows"]]
    assert any(isinstance(q, str) and "+" in q for q in quantities)


def test_power_totals_are_the_spec_example(page: Any) -> None:
    assert page["power"]["dc_total_w"] == pytest.approx(2177.5)
    assert page["power"]["ac_total_w"] == pytest.approx(1090.3, abs=0.05)
    line = page["power"]["cabinets"][0]["dc"]["lines"][0]
    assert line["description"]
    assert line["total_w"] == pytest.approx(line["qty"] * line["unit_w"])


def test_heat_sheets_carry_the_engine_results(page: Any) -> None:
    dissipation = page["heat_dissipation"]
    assert dissipation[0]["lines"][0]["total_btu_h"] > 0
    calc = page["heat_calculations"]
    assert {c["panel_id"] for c in calc["cabinets"]} == {"psa1", "psa2", "psa3", "ws"}
    assert all(isinstance(c["forced"]["passes"], bool) for c in calc["cabinets"])


def test_loose_material_is_its_own_sheet(page: Any) -> None:
    loose = page["loose"]
    assert loose["sheet"] == "Loose Material"  # ADR 0020 default name
    assert loose["rows"]
    assert loose["title"]
    assert loose["hwio_total"] == sum(r["hwio"] for r in loose["rows"])
    assert all("loose" not in p for p in page["panels"])


def test_the_tabs_follow_the_workbooks_sheet_order(app: api.Api, project: Path, page: Any) -> None:
    target = ok(app.build_target(str(project), "gis01"))

    calc = page["calc_sheets"]
    tabs = [p["sheet"] for p in page["panels"]] + [page["loose"]["sheet"]]
    tabs += [page["nameplates"]["sheet"]]  # ADR 0026
    tabs += [calc["power"], calc["heat_dissipation"], calc["heat_calculations"]]
    assert tabs == [s["name"] for s in target["sheets"]]


def test_a_substation_with_errors_has_no_sheets(app: api.Api, project: Path) -> None:
    file = project.parent / SUBSTATION
    file.write_text(file.read_text().replace("ied_count: 40", "ied_count: lots"))

    page = ok(app.preview_substation(str(project), "gis01"))

    assert page["reason"].startswith("1 error")
    assert "panels" not in page
    assert page["problems"][0]["level"] == "error"
    assert page["detail"] is None


def test_an_engine_stop_on_workbook_preview_says_so_in_words_and_keeps_the_engines_text(
    app: api.Api, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M151 (Q161): as on Checks and Spares, the reason is a sentence in words and the
    engine's own text, which often names what to fix, comes with it as ``detail``."""

    def stops(loaded: object) -> object:
        raise EngineError("psa1: busbar 'x' is not in the library catalogue")

    monkeypatch.setattr(preview_module, "build_bom", stops)
    page = ok(app.preview_substation(str(project), "gis01"))

    assert page["reason"] == "The workbook preview stopped inside the app. Nothing was changed."
    assert page["detail"] == "psa1: busbar 'x' is not in the library catalogue"
    assert "panels" not in page


def test_a_workbook_preview_with_no_stop_has_no_detail(page: Any) -> None:
    assert page["detail"] is None


def test_the_page_lists_each_panels_nameplates(page: Any) -> None:
    # ADR 0026: the Nameplates sheet's plates, panel by panel.
    plates = page["nameplates"]["panels"][0]
    assert plates["panel_id"] == "psa1"
    assert plates["plates"][0]["text"] == "FOPP_CCR_A01"
    assert len(plates["plates"]) == 11


def test_summary_tab_only_when_included(app: api.Api, project: Path, page: Any) -> None:
    # ADR 0035: the Preview mirrors the workbook, so the summary shows once it is included.
    assert page["summary"] is None
    ok(app.set_substation_field(str(project), "gis01", ["output", "include"], ["summary_bom"]))
    summary = ok(app.preview_substation(str(project), "gis01"))["summary"]
    assert summary["sheet"] == "Summary BOM"
    mcb = next(r for r in summary["rows"] if r["ordering_code"] == "A9F74202")
    assert mcb["qty"] == 77
    assert mcb["where_used"].startswith("1: PSA1-C2")


def test_revision_history_tab_once_a_name_is_set(app: api.Api, project: Path, page: Any) -> None:
    # ADR 0035/0036: the sheet is written once the main document has a name or a record.
    assert page["history"] is None
    ok(app.set_project_field(str(project), ["documents", 0, "prepared"], "A. Engineer"))
    history = ok(app.preview_substation(str(project), "gis01"))["history"]
    assert history["sheet"] == "Revision History"
    assert history["rows"] == [
        {
            "rev": "02",
            "date": "2026-10-28",
            "description": "",
            "prepared": "A. Engineer",
            "checked": None,
            "approved": None,
            "overrides": "",
        }
    ]


def test_spare_parts_tab_once_the_policy_gives_a_line(
    app: api.Api, project: Path, page: Any
) -> None:
    # plan M64: the Preview mirrors the workbook.
    assert page["spares"] is None
    policy = {"percent": {"sfp": 10}, "minimum_per_part": 1, "categories": ["sfp"]}
    ok(app.set_substation_field(str(project), "gis01", ["design_basis", "spares_policy"], policy))
    spares = ok(app.preview_substation(str(project), "gis01"))["spares"]
    assert spares["sheet"] == "Spare Parts"
    sx = next(r for r in spares["rows"] if r["ordering_code"] == "6GK6000-8FG51-0AA0")
    assert (sx["installed"], sx["spare"], sx["basis"]) == (84, 9, "10% of 84, min 1 = 9")


def test_cable_schedule_tab_once_a_loose_row_has_cable_data(
    app: api.Api, project: Path, page: Any
) -> None:
    # plan M65: the Preview mirrors the workbook.
    assert page["cables"] is None
    cable = {"from_tag": "PSA1-L2-ESW-A01", "to_tag": "PSA1-EXT-FW-A01", "length_m": 2}
    item = {"description": "LC-LC duplex patch cord", "qty": 2, "cable": cable | {"media": "MM"}}
    ok(app.accept_cables(str(project), "gis01", [item], None))
    cables = ok(app.preview_substation(str(project), "gis01"))["cables"]
    assert cables["sheet"] == "Cable Schedule"
    assert cables["rows"] == [
        {
            "from_tag": "PSA1-L2-ESW-A01",
            "to_tag": "PSA1-EXT-FW-A01",
            "type": "LC-LC duplex patch cord (MM)",
            "length_m": 2,
            "qty": 2,
            "make": None,
            "model": None,
            "ordering_code": None,
        }
    ]


def test_a_loose_note_shows_in_the_notes_column_and_the_notes_tab_when_chosen(
    app: api.Api, project: Path, page: Any
) -> None:
    # plan M71: a note shows in Preview, and on the Notes sheet only when Build adds it.
    assert page["notes"] is None
    assert all(r["note"] is None for r in page["loose"]["rows"])
    ok(
        app.set_substation_field(
            str(project), "gis01", ["loose_material", "items", 0, "note"], "Hi"
        )
    )
    shown = ok(app.preview_substation(str(project), "gis01"))
    assert shown["loose"]["rows"][0]["note"] == "Hi"
    assert shown["notes"] is None
    ok(app.set_substation_field(str(project), "gis01", ["output", "include"], ["notes"]))
    notes = ok(app.preview_substation(str(project), "gis01"))["notes"]
    assert notes["sheet"] == "Notes"
    assert [(r["sheet"], r["note"]) for r in notes["rows"]] == [("Loose Material", "Hi")]


def test_ied_schedule_tab_when_chosen_and_a_schedule_exists(
    app: api.Api, project: Path, page: Any
) -> None:
    # plan M80: the Preview mirrors the workbook.
    assert page["ied_schedule"] is None
    file = str(project)
    rows = [{"bay": "E01", "name": "P546", "qty": 4}]
    ok(app.set_substation_field(file, "gis01", ["network", "ied_count"], None))
    ok(app.set_substation_field(file, "gis01", ["network", "ied_schedule"], rows))
    ok(app.set_substation_field(file, "gis01", ["output", "include"], ["ied_schedule"]))
    ieds = ok(app.preview_substation(file, "gis01"))["ied_schedule"]
    assert ieds["sheet"] == "IED Schedule"
    assert ieds["rows"] == [
        {
            "bay": "E01",
            "ied": "P546",
            "qty": 4,
            "ports": 1,
            "speed": "100M",
            "media": "MM",
            "attachment": "Dual (A and B)",
            "lands_on": "L1",
            "side_a": 4,
            "side_b": 4,
        }
    ]
