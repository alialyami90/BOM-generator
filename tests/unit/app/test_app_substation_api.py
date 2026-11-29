"""Substation endpoints of the desktop app: Settings and the Network inputs (plan M10c)."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api, substations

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


def edit(file: Path, old: str, new: str) -> None:
    text = file.read_text(encoding="utf-8")
    assert old in text
    file.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_open_substation_gives_its_name_file_and_project(app: api.Api, project: Path) -> None:
    page = ok(app.open_substation(str(project), "gis01"))

    assert page["id"] == "gis01"
    assert page["name"] == "GIS Substation"
    assert page["file"] == str(project.parent / SUBSTATION)
    assert page["project"]["name"].startswith("JAFURAH JFGP2")
    assert page["problems"] == []


def test_calculation_sheets_print_their_register_documents(app: api.Api, project: Path) -> None:
    page = ok(app.open_substation(str(project), "gis01"))

    sheets = {c["key"]: c for c in page["calculations"]}
    assert sheets["power_consumption"]["document"] == "gis01-power"
    assert sheets["power_consumption"]["entry"]["doc_no"] == "VD-EL0009-861GISPSA-002"
    assert sheets["heat_calculations"]["scope"] == "861-GIS01-PSA-001/002"
    assert [d["key"] for d in page["documents"]] == ["gis01-bom", "gis01-power", "gis01-heat"]


def test_output_gives_the_workbook_file_name_from_the_main_document(
    app: api.Api, project: Path
) -> None:
    output = ok(app.open_substation(str(project), "gis01"))["output"]

    assert output["document"] == "gis01-bom"
    assert output["file_name"] == "{doc_no}_PSA_BOM_Rev{rev}.xlsx"
    assert output["result"] == "VD-EL0009-861GISPSA-001_PSA_BOM_Rev02.xlsx"
    assert output["sheet_names"]["heat_dissipation"] == "Heat Dissipation"


def test_constants_show_the_project_default_and_mark_a_changed_one(
    app: api.Api, project: Path
) -> None:
    substation = project.parent / SUBSTATION
    edit(substation, "\nequipment:", "\nconstants: { power_margin: 0.3 }\n\nequipment:")

    page = ok(app.open_substation(str(project), "gis01"))

    constants = {c["key"]: c for c in page["constants"]}
    assert len(constants) == 13
    assert constants["power_margin"] == {
        "key": "power_margin",
        "value": 0.3,
        "default": 0.25,
        "changed": True,
    }
    assert constants["dc_voltage_v"]["changed"] is False
    assert constants["dc_voltage_v"]["value"] == 125


def test_spares_and_network_inputs_are_read(app: api.Api, project: Path) -> None:
    page = ok(app.open_substation(str(project), "gis01"))

    spares = {s["key"]: s for s in page["spares"]}
    assert spares["port_fraction"]["value"] == 0.2
    assert spares["rack_u_reserved"]["changed"] is False
    assert page["network"]["ied_count"] == 40
    assert page["network"]["topology"] == "star"


def test_equipment_rows_carry_the_library_device(app: api.Api, project: Path) -> None:
    page = ok(app.open_substation(str(project), "gis01"))

    rows = {e["id"]: e for e in page["equipment"]}
    assert list(rows)[:3] == ["fopp", "l2", "l1"]
    assert rows["l1"]["role"] == "l1_switch"
    assert rows["l1"]["redundant"] is True
    assert rows["gps"]["l2_ports"] == 1
    assert rows["l2"]["device"]["model"]
    assert rows["l2"]["device"]["known"] is True


def test_loose_material_and_the_yaml_source(app: api.Api, project: Path) -> None:
    page = ok(app.open_substation(str(project), "gis01"))

    assert page["loose_material"]["items"]
    assert page["yaml"].startswith("# yaml-language-server")


def test_a_substation_with_errors_still_opens_with_located_problems(
    app: api.Api, project: Path
) -> None:
    edit(project.parent / SUBSTATION, "ied_count: 40", "ied_count: lots")

    page = ok(app.open_substation(str(project), "gis01"))

    assert page["name"] == "gis01"
    assert page["problems"]
    assert all(p["file"].endswith("substation.yaml") for p in page["problems"])
    assert "ied_count" in page["yaml"]


def test_n11_13_settings_and_parts_get_each_problem_s_label_and_place(
    app: api.Api, project: Path
) -> None:
    """polish-v07 N11.13 for N11.22: the page that opens with problems names each one."""
    edit(project.parent / SUBSTATION, "ied_count: 40", "ied_count: lots")

    for page in (
        ok(app.open_substation(str(project), "gis01")),
        ok(app.parts_page(str(project), "gis01")),
    ):
        (found,) = [p for p in page["problems"] if p["location"] == "network.ied_count"]
        assert (found["label"], found["where"]) == ("Field IEDs", "Parts")


def test_a_problem_on_settings_and_parts_is_marked_as_an_error(app: api.Api, project: Path) -> None:
    """The fix buttons look for an error among a page's problems (`fixButtons` in ui.js); the
    page says so itself, as Checks and the failure block do (M145)."""
    file = project.parent / SUBSTATION
    file.write_text(file.read_text(encoding="utf-8") + "not_a_field: 1\n", encoding="utf-8")

    for page in (
        ok(app.open_substation(str(project), "gis01")),
        ok(app.parts_page(str(project), "gis01")),
    ):
        assert [p["level"] for p in page["problems"]] == ["error"]


def test_n11_13_settings_and_parts_name_an_unknown_key_by_its_file_and_line(
    app: api.Api, project: Path
) -> None:
    file = project.parent / SUBSTATION
    file.write_text(file.read_text(encoding="utf-8") + "not_a_field: 1\n", encoding="utf-8")
    line = len(file.read_text(encoding="utf-8").splitlines())

    for page in (
        ok(app.open_substation(str(project), "gis01")),
        ok(app.parts_page(str(project), "gis01")),
    ):
        (found,) = [p for p in page["problems"] if p["location"] == "not_a_field"]
        assert (found["label"], found["where"]) == (None, f"substation.yaml, line {line}")


@pytest.mark.parametrize(
    ("location", "label", "where", "panel"),
    [
        (
            "layout: loose_material.items[0].fed_from",
            "Panel layout",
            "Loose material, item 1 (Ultraview NAP-K55)",
            None,
        ),
        ("layout: panel 2", "Panel layout", "PSA Cabinet - 002", "PSA Cabinet - 002"),
        ("layout: psa3", "Panel layout", "PSA Cabinet - 003", "PSA Cabinet - 003"),
        ("layout: gw#1/A", "Panel layout", "Parts, Gateway (SEL SEL-3555)", None),
        ("design_basis.time_sync", "Time synchronisation", "Settings, Design basis", None),
        ("constants.dc_float_v", "Battery float voltage", "Settings, Design constants", None),
        ("generated_panels.options_by_panel[2].ventilation", "Ventilation", "PSA Cabinet - 002",
         "PSA Cabinet - 002"),
        ("generated_panels.options.main_mcb_override_a", "Main MCB rating",
         "All generated panels", None),
    ],
)  # fmt: skip
def test_n11_13_each_kind_of_place_is_named_as_the_screens_name_it(
    project: Path, location: str, label: str, where: str, panel: str | None
) -> None:
    from bomgen.app.substations import described, places
    from bomgen.io.loader import load_substation

    file = project.parent / SUBSTATION
    loaded = load_substation(file)
    at = places(project, file, loaded, loaded.library)

    found = described({"file": file, "location": location, "message": "m"}, at)

    assert (found["label"], found["where"], found["panel_name"]) == (label, where, panel)


def test_q154_a_an_equipment_problem_names_the_row_as_parts_does(project: Path) -> None:
    """Plan M146: the row's label, numbered where rows share it, then its part in brackets;
    the rows are read as written, so a file that does not load is named too."""
    from bomgen.app.substations import Places, described
    from bomgen.io.loader import load_substation

    file = project.parent / SUBSTATION
    rows = [
        {"id": "a", "part_id": "SEL-3555-RTAC", "role": "other"},
        {"id": "l1", "role": "l1_switch"},  # the sizing picks its part
        {"id": "b", "part_id": "SEL-3555-RTAC", "role": "other"},
        {"id": "c", "part_id": "NOT-IN-LIBRARY", "role": "not a role"},
    ]
    library = load_substation(file).library
    at = Places(project, file, {"equipment": rows}, {}, library)

    def where(index: int) -> str:
        found = described({"file": file, "location": f"equipment[{index}].qty", "message": "m"}, at)
        return str(found["where"])

    assert [where(i) for i in range(4)] == [
        "Parts, RTAC 1 (SEL SEL-3555)",
        "Parts, L1 switch",
        "Parts, RTAC 2 (SEL SEL-3555)",
        "Parts, Other (NOT-IN-LIBRARY)",
    ]


def test_an_unknown_substation_is_refused(app: api.Api, project: Path) -> None:
    envelope = app.open_substation(str(project), "nope")

    assert envelope["ok"] is False
    assert envelope["error"]["kind"] == "not_found"  # type: ignore[index]


def test_a_constant_the_project_defaults_reject_shows_as_written(
    app: api.Api, project: Path
) -> None:
    edit(project.parent / SUBSTATION, "\nequipment:", "\nconstants: { t_max_c: 1 }\nequipment:")

    page = ok(app.open_substation(str(project), "gis01"))

    t_max = next(c for c in page["constants"] if c["key"] == "t_max_c")
    assert t_max["value"] == 1
    assert t_max["changed"] is True
    assert any(p["location"].startswith("constants") for p in page["problems"])


@pytest.mark.parametrize(
    "damage",
    [
        pytest.param(lambda p: p.unlink(), id="missing"),
        pytest.param(lambda p: edit(p, "\nlibrary:", "\nlibary:"), id="unknown-key"),
        pytest.param(lambda p: shutil.copy(p.parent / SUBSTATION, p), id="a-substation-yaml"),
    ],
)
def test_a_project_that_cannot_be_read_gives_its_own_problems(
    app: api.Api, project: Path, damage: Any
) -> None:
    damage(project)

    envelope = app.open_substation(str(project), "gis01")

    assert envelope["ok"] is False
    assert envelope["error"]["kind"] == "project_invalid"  # type: ignore[index]
    assert "project.yaml" in envelope["error"]["message"]  # type: ignore[index]


def test_q140_a_page_that_fails_on_the_project_s_problems_carries_them_located(
    app: api.Api, project: Path
) -> None:
    """Plan Q140 (1): the failure block's Go to the field needs the problems themselves."""
    edit(project, "\nlibrary:", "\nlibary:")

    envelope = app.open_substation(str(project), "gis01")

    error: dict[str, Any] = envelope["error"]  # type: ignore[assignment]
    assert error["kind"] == "project_invalid"
    (problem,) = [p for p in error["problems"] if p["location"] == "libary"]
    assert problem["level"] == "error"
    assert problem["file"].endswith("project.yaml")
    assert problem["message"]
    assert problem["line"]
    # an unknown key has no field in words: its file and line say where (polish-v07 N11.13)
    assert (problem["label"], problem["where"]) == (None, f"project.yaml, line {problem['line']}")
    json.dumps(envelope)


def test_a_library_that_is_not_installed_is_a_problem(app: api.Api, project: Path) -> None:
    edit(project, "  file: library.yaml\n", "")

    page = ok(app.open_substation(str(project), "gis01"))

    assert [p["location"] for p in page["problems"]] == ["library"]
    assert page["problems"][0]["file"].endswith("project.yaml")


def test_an_equipment_part_missing_from_the_library_is_marked_unknown(
    app: api.Api, project: Path
) -> None:
    edit(project.parent / SUBSTATION, "part_id: FOPP-96SM", "part_id: NO-SUCH-PART")

    page = ok(app.open_substation(str(project), "gis01"))

    rows = {e["id"]: e for e in page["equipment"]}
    assert rows["fopp"]["device"] == {"known": False}
    assert rows["l2"]["device"]["known"] is True
    assert page["problems"]


def test_design_basis_page_reports_sources(app: api.Api, project: Path) -> None:
    substation = project.parent / SUBSTATION
    page = ok(app.open_substation(str(project), "gis01"))
    assert page["design_basis"]["written"] == {}
    assert page["design_basis"]["tagging"]["first_numbers"] == {"L2": 1, "L1": 11, "L3": 1}
    assert page["design_basis"]["feeds"] == {}

    edit(
        substation,
        "\nequipment:",
        "\ndesign_basis: { dc_voltage_v: 110, ac_voltage_v: 220 }\n"
        "constants: { ac_voltage_v: 240 }\n\nequipment:",
    )
    page = ok(app.open_substation(str(project), "gis01"))
    assert page["design_basis"]["written"] == {"dc_voltage_v": 110, "ac_voltage_v": 220}
    # the design basis feeds DC; the substation's own AC value wins over it
    assert page["design_basis"]["feeds"] == {
        "dc_voltage_v": "design_basis",
        "ac_voltage_v": "substation",
    }
    constants = {c["key"]: c for c in page["constants"]}
    assert (constants["dc_voltage_v"]["value"], constants["dc_voltage_v"]["default"]) == (110, 110)
    assert constants["ac_voltage_v"]["default"] == 220  # Reset goes back to the design basis


def test_design_basis_page_lists_the_project_vendor_lists(app: api.Api, project: Path) -> None:
    edit(
        project,
        "substations:",
        "vendor_lists:\n  - { key: avl, name: Client AVL }\nsubstations:",
    )
    page = ok(app.open_substation(str(project), "gis01"))
    assert page["design_basis"]["vendor_lists"] == [{"key": "avl", "name": "Client AVL"}]


@pytest.mark.parametrize(
    ("tokens", "label"),
    [
        (("options", "housekeeping", "heater"), "Heater"),
        (("options", "housekeeping", "hygrostat"), "Hygrostat"),
        (("options", "smoke_detector"), "Smoke detector"),
        (("generated_panels", "options_by_panel", 1, "housekeeping", "heater"), "Heater"),
        (("generated_panels", "options", "smoke_detector"), "Smoke detector"),
        (("options", "housekeeping", "branch_ratings", "heater"), "Heater breaker rating"),
    ],
)
def test_n11_11_a_housekeeping_part_is_labelled_as_the_panel_editor_labels_it(
    tokens: tuple[str | int, ...], label: str
) -> None:
    """polish-v07 N11.11 (M158): "This library has no heater part." no longer names its field,
    so the label in front must: the part's own, not its branch breaker's rating."""
    assert substations._field_label(tokens) == label
