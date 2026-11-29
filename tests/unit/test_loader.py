"""Project loading: file resolution, mirroring and cross-file reference checks."""

from pathlib import Path
from typing import Any

import pytest
from builders import (
    SUBSTATION_DIR,
    default_library,
    default_p1,
    default_p2,
    default_project,
    default_substation,
    write_project,
    write_yaml,
)

from bomgen.io.errors import InputError, Issue
from bomgen.io.loader import LoadedSubstation, load_library, load_project


def issues_for(project_file: Path) -> list[Issue]:
    with pytest.raises(InputError) as caught:
        load_project(project_file)
    return list(caught.value.issues)


def load_s1(project_file: Path) -> LoadedSubstation:
    """Load the project and return its only substation."""
    (substation,) = load_project(project_file).substations
    return substation


def texts(project_file: Path) -> list[str]:
    return [str(issue) for issue in issues_for(project_file)]


def line_of(path: Path, needle: str) -> int:
    """1-based line of the first line of ``path`` containing ``needle``."""
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if needle in line:
            return number
    raise AssertionError(f"{needle!r} not in {path}")


def with_third_panel(tmp_path: Path, panel: dict[str, Any]) -> Path:
    substation = default_substation()
    substation["panels"] = [*substation["panels"], "panels/p3.yaml"]
    return write_project(tmp_path, substation=substation, panels={"p3.yaml": panel})


def test_loads_minimal_project_in_panel_order(tmp_path: Path) -> None:
    project_file = write_project(tmp_path)
    loaded = load_s1(project_file)
    assert loaded.file == tmp_path / SUBSTATION_DIR / "substation.yaml"
    assert [panel.id for panel in loaded.panels] == ["p1", "p2"]
    assert loaded.project.project.name == "GIS 01"
    assert loaded.library.get("RST2228-L2") is not None
    assert loaded.panel_files == {
        "p1": tmp_path / SUBSTATION_DIR / "panels" / "p1.yaml",
        "p2": tmp_path / SUBSTATION_DIR / "panels" / "p2.yaml",
    }


def test_mirror_panel_is_resolved(tmp_path: Path) -> None:
    loaded = load_s1(write_project(tmp_path))
    p1, p2 = loaded.panels
    assert (p2.tag_prefix, p2.lan, p2.sheet_name) == ("P2", "B", "2")
    assert p2.devices[0].tag == "P2-L2-ESW-B01"
    assert [d.part_id for d in p2.devices] == [d.part_id for d in p1.devices]
    assert list(p2.port_plans) == ["P2-L2-ESW-B01"]
    assert p2.enclosure == p1.enclosure


def test_unknown_part_id_reports_file_path_and_line(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["devices"][1]["part_id"] = "NOPE"
    project_file = write_project(tmp_path, panels={"p1.yaml": p1})
    panel_file = tmp_path / SUBSTATION_DIR / "panels" / "p1.yaml"
    line = line_of(panel_file, "NOPE")
    assert texts(project_file) == [
        f"{panel_file.as_posix()}:{line}: devices[1].part_id: "
        '"NOPE" is not in library.yaml. Pick another part.'
    ]


def test_project_schema_error_stops_before_reading_other_files(tmp_path: Path) -> None:
    project = default_project()
    project["colour"] = "red"
    project_file = write_project(tmp_path, project=project)
    (tmp_path / "library.yaml").unlink()
    issues = issues_for(project_file)
    assert [(i.file, i.location) for i in issues] == [(project_file, "colour")]


def test_reports_issues_from_several_files_at_once(tmp_path: Path) -> None:
    library = default_library()
    library["catalogues"]["extra"] = 1
    p1 = default_p1()
    p1["devices"] = []
    p2 = default_p2()
    p2["sheet_name"] = "bad/name"
    project_file = write_project(tmp_path, library=library, panels={"p1.yaml": p1, "p2.yaml": p2})
    files = {issue.file for issue in issues_for(project_file)}
    assert files == {
        tmp_path / "library.yaml",
        tmp_path / SUBSTATION_DIR / "panels" / "p1.yaml",
        tmp_path / SUBSTATION_DIR / "panels" / "p2.yaml",
    }


def test_issues_are_sorted_by_file_then_line(tmp_path: Path) -> None:
    library = default_library()
    library["devices"].append(dict(library["devices"][1]))
    library["catalogues"]["housekeeping"]["lamp"]["part_id"] = "NOLAMP"
    p1 = default_p1()
    p1["devices"][0]["part_id"] = "NOPE"
    p1["devices"][1]["part_id"] = "NOPE"
    issues = issues_for(write_project(tmp_path, library=library, panels={"p1.yaml": p1}))
    keys = [(issue.file.as_posix(), issue.line or 0) for issue in issues]
    assert len(issues) == 4
    assert keys == sorted(keys)


def test_duplicate_library_part_id(tmp_path: Path) -> None:
    library = default_library()
    library["devices"].append(dict(library["devices"][1]))
    issues = issues_for(write_project(tmp_path, library=library))
    assert [(i.location, i.message) for i in issues] == [
        (
            "devices[11].part_id",
            '"SFP-1G-SM" is already used by Acme SFP-1G-SM. Give each part its own Part ID.',
        )
    ]


def test_unknown_child_and_terminal_block(tmp_path: Path) -> None:
    library = default_library()
    switch = library["devices"][0]
    switch["children"] = [{"part_id": "GHOST-CHILD"}]
    switch["loose_items"] = [{"part_id": "GHOST-LOOSE"}]
    switch["terminals"] = [{"strip": "X1", "block": "NO-BLOCK", "count": 2}]
    library["catalogues"]["housekeeping"]["lamp"]["part_id"] = "NO-LAMP"
    issues = issues_for(write_project(tmp_path, library=library))
    assert [(i.location, i.message) for i in issues] == [
        (
            "devices[0].children[0].part_id",
            '"GHOST-CHILD" is not in this library. Pick another part.',
        ),
        (
            "devices[0].loose_items[0].part_id",
            '"GHOST-LOOSE" is not in this library. Pick another part.',
        ),
        (
            "devices[0].terminals[0].block",
            '"NO-BLOCK" is not in the library\'s terminal blocks. '
            "Pick a terminal block from the catalogue.",
        ),
        (
            "catalogues.housekeeping.lamp.part_id",
            '"NO-LAMP" is not in this library. Pick another part.',
        ),
    ]
    assert all(issue.line is not None for issue in issues)


def test_unknown_change_over_diode_part_is_reported(tmp_path: Path) -> None:
    library = default_library()
    library["catalogues"]["housekeeping"]["change_over_diodes"]["positive"] = "NO-COD"
    issues = issues_for(write_project(tmp_path, library=library))
    assert [(i.location, i.message) for i in issues] == [
        (
            "catalogues.housekeeping.change_over_diodes.positive",
            '"NO-COD" is not in this library. Pick another part.',
        )
    ]


def test_n14_an_unknown_cable_manager_or_serial_cable_part_is_reported(tmp_path: Path) -> None:
    library = default_library()
    library["catalogues"]["housekeeping"]["cable_manager"] = {"part_id": "NO-CM"}
    library["catalogues"]["housekeeping"]["serial_cable"] = {"part_id": "NO-C607"}
    issues = issues_for(write_project(tmp_path, library=library))
    assert [(i.location, i.message) for i in issues] == [
        (
            "catalogues.housekeeping.cable_manager.part_id",
            '"NO-CM" is not in this library. Pick another part.',
        ),
        (
            "catalogues.housekeeping.serial_cable.part_id",
            '"NO-C607" is not in this library. Pick another part.',
        ),
    ]


def test_port_plan_key_must_match_a_device(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["port_plans"]["SFP-1G-SM"] = {"serial_ports": 1}  # a part_id key is fine
    p1["port_plans"]["NO-SUCH"] = {"serial_ports": 1}
    issues = issues_for(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert [(i.file.name, i.location, i.message) for i in issues] == [
        (
            "p1.yaml",
            "port_plans.NO-SUCH",
            'No device in this panel has the part or tag "NO-SUCH". '
            "Use the part or the tag of one of its devices.",
        )
    ]


def test_r3_a_generated_panel_keys_a_row_by_its_bom_tag(tmp_path: Path) -> None:
    """plan M96, Q95: the layout keys a row that shares its part by the row's BOM tag, which
    the file does not write; the layout rewrites the file on every build, so it is not checked."""
    p1 = default_p1() | {"generated": True}
    p1["port_plans"]["P1-ESW-A11"] = {"serial_ports": 1}
    load_project(write_project(tmp_path, panels={"p1.yaml": p1}))  # no InputError


def test_unknown_grounding_busbar(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["options"] = {"grounding_busbars": ["ac_safety_ground", "nope"]}
    issues = issues_for(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert [(i.file.name, i.location, i.message) for i in issues] == [
        (
            "p1.yaml",
            "options.grounding_busbars[1]",
            '"nope" is not one of the library\'s busbars. Choose the busbars from the list.',
        )
    ]


def test_mirror_unknown_grounding_busbar_is_reported_in_mirror_file(tmp_path: Path) -> None:
    p2 = default_p2()
    p2["options"] = {"grounding_busbars": ["ac_safety_ground", "nope"]}
    project_file = write_project(tmp_path, panels={"p2.yaml": p2})
    panel_file = tmp_path / SUBSTATION_DIR / "panels" / "p2.yaml"
    assert texts(project_file) == [
        f"{panel_file.as_posix()}:{line_of(panel_file, 'nope')}: options.grounding_busbars[1]: "
        '"nope" is not one of the library\'s busbars. Choose the busbars from the list.'
    ]


@pytest.mark.parametrize(
    ("part_id", "message"),
    [
        ("NOPE", '"NOPE" is not in the library. Pick a socket from the list.'),
        (
            "RST2228-L2",
            '"RST2228-L2" is not a socket (its category is network switch). '
            "Pick a socket from the list.",
        ),
    ],
)
def test_the_chosen_socket_must_be_a_library_socket(
    tmp_path: Path, part_id: str, message: str
) -> None:
    p1 = default_p1()
    p1["options"] = {"housekeeping": {"socket": part_id}}
    issues = issues_for(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert [(i.file.name, i.location, i.message) for i in issues] == [
        ("p1.yaml", "options.housekeeping.socket", message)
    ]


def test_a_library_socket_is_a_valid_choice(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["options"] = {"aux_socket_a": 10, "housekeeping": {"socket": "SOCKET-10"}}
    loaded = load_s1(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert loaded.panels[0].options.housekeeping.socket == "SOCKET-10"


def test_mirror_chosen_socket_is_reported_in_mirror_file(tmp_path: Path) -> None:
    p2 = default_p2()
    p2["options"] = {"housekeeping": {"socket": "NOPE"}}
    issues = issues_for(write_project(tmp_path, panels={"p2.yaml": p2}))
    assert [(i.file.name, i.location) for i in issues] == [
        ("p2.yaml", "options.housekeeping.socket")
    ]


def test_a_mirror_own_rating_the_set_lacks_is_reported_in_the_mirror_file(tmp_path: Path) -> None:
    p2 = default_p2()
    p2["options"] = {"main_mcb_override_a": 7}
    issues = issues_for(write_project(tmp_path, panels={"p2.yaml": p2}))
    assert [(i.file.name, i.location) for i in issues] == [
        ("p2.yaml", "options.main_mcb_override_a")
    ]
    assert issues[0].message.endswith(
        "7 A is not in the DC MCB set (Acti9 iC60N); it has 1, 2, 6, 10 and 16 A."
    )


def test_duplicate_sheet_names_ignore_case(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["sheet_name"] = "power consumption"
    issues = issues_for(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert [(i.file.name, i.location) for i in issues] == [("p1.yaml", "sheet_name")]
    assert "power consumption" in issues[0].message


def test_duplicate_sheet_name_between_panels_is_reported_in_the_later_panel(
    tmp_path: Path,
) -> None:
    p2 = default_p2()
    p2["sheet_name"] = "1"
    p1 = default_p1()
    p1["sheet_name"] = "1"
    issues = issues_for(write_project(tmp_path, panels={"p1.yaml": p1, "p2.yaml": p2}))
    assert [(i.file.name, i.location) for i in issues] == [("p2.yaml", "sheet_name")]


def test_duplicate_calculation_sheet_names_are_reported_in_the_substation_file(
    tmp_path: Path,
) -> None:
    substation = default_substation()
    substation["output"] = {"sheet_names": {"heat_calculations": "HEAT DISSIPATION"}}
    project_file = write_project(tmp_path, substation=substation)
    issues = issues_for(project_file)
    assert [(i.file, i.location) for i in issues] == [
        (tmp_path / SUBSTATION_DIR / "substation.yaml", "output.sheet_names.heat_calculations")
    ]


def test_duplicate_tag_prefix(tmp_path: Path) -> None:
    p2 = default_p2()
    p2["tag_prefix"] = "P1"
    issues = issues_for(write_project(tmp_path, panels={"p2.yaml": p2}))
    assert [(i.file.name, i.location) for i in issues] == [("p2.yaml", "tag_prefix")]
    assert '"P1" is already used by panel Cabinet 1' in issues[0].message


def test_duplicate_panel_id(tmp_path: Path) -> None:
    p3 = default_p1() | {"tag_prefix": "P3", "sheet_name": "3"}
    issues = issues_for(with_third_panel(tmp_path, p3))
    assert [(i.file.name, i.location) for i in issues] == [("p3.yaml", "id")]
    assert '"p1" is already used by panel Cabinet 1' in issues[0].message


def test_same_panel_file_listed_twice(tmp_path: Path) -> None:
    substation = default_substation()
    substation["panels"] = ["panels/p1.yaml", "panels/p2.yaml"]
    substation["manual_panels"] = ["panels/../panels/p1.yaml"]
    project_file = write_project(tmp_path, substation=substation)
    issues = issues_for(project_file)
    assert [(i.file, i.location, i.message) for i in issues] == [
        (
            tmp_path / SUBSTATION_DIR / "substation.yaml",
            "manual_panels[0]",
            '"panels/../panels/p1.yaml" is panel Cabinet 1, listed already. List each panel once.',
        )
    ]


def test_mirror_of_unknown_panel(tmp_path: Path) -> None:
    p2 = default_p2()
    p2["mirror_of"] = "zz"
    project_file = write_project(tmp_path, panels={"p2.yaml": p2})
    panel_file = tmp_path / SUBSTATION_DIR / "panels" / "p2.yaml"
    assert texts(project_file) == [
        f"{panel_file.as_posix()}:{line_of(panel_file, 'mirror_of')}: mirror_of: "
        '"zz" is not one of this substation\'s panels. Pick the panel to mirror.'
    ]


def test_mirror_of_a_mirror_is_rejected(tmp_path: Path) -> None:
    p3 = default_p2() | {"id": "p3", "mirror_of": "p2", "tag_prefix": "P3", "sheet_name": "3"}
    issues = issues_for(with_third_panel(tmp_path, p3))
    assert [(i.file.name, i.location, i.message) for i in issues] == [
        (
            "p3.yaml",
            "mirror_of",
            "mirror_of 'p2' is itself a mirror; mirror the original panel instead",
        )
    ]


def test_mirror_bad_option_is_reported_in_mirror_file(tmp_path: Path) -> None:
    p2 = default_p2()
    p2["options"] = {"ac_spare_branches": -1, "bogus": True}
    project_file = write_project(tmp_path, panels={"p2.yaml": p2})
    panel_file = tmp_path / SUBSTATION_DIR / "panels" / "p2.yaml"
    issues = issues_for(project_file)
    assert {(i.file, i.location) for i in issues} == {
        (panel_file, "options.ac_spare_branches"),
        (panel_file, "options.bogus"),
    }
    assert {i.line for i in issues} == {
        line_of(panel_file, "ac_spare_branches"),
        line_of(panel_file, "bogus"),
    }


def test_missing_panel_file_is_reported(tmp_path: Path) -> None:
    substation = default_substation()
    substation["panels"] = ["panels/p1.yaml", "panels/missing.yaml"]
    issues = issues_for(write_project(tmp_path, substation=substation))
    assert [(i.file, i.message) for i in issues] == [
        (tmp_path / SUBSTATION_DIR / "panels" / "missing.yaml", "file not found")
    ]


def test_missing_logo_is_reported(tmp_path: Path) -> None:
    project = default_project()
    project["project"]["logo"] = "assets/logo.png"
    project_file = write_project(tmp_path, project=project)
    assert texts(project_file) == [
        f"{project_file.as_posix()}:{line_of(project_file, 'logo')}: project.logo: "
        f"file not found: {(tmp_path / 'assets' / 'logo.png').as_posix()}"
    ]
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "logo.png").write_bytes(b"")
    loaded = load_project(project_file)
    assert loaded.project.project.logo == Path("assets/logo.png")
    assert loaded.logo == tmp_path / "assets" / "logo.png"
    assert loaded.substations[0].logo == tmp_path / "assets" / "logo.png"


def test_no_logo_resolves_to_none(tmp_path: Path) -> None:
    loaded = load_project(write_project(tmp_path))
    assert loaded.logo is None
    assert loaded.substations[0].logo is None


def test_loose_material_references_are_checked(tmp_path: Path) -> None:
    substation = default_substation()
    substation["loose_material"] = {
        "host_panel": "p1",
        "items": [{"part_id": "SFP-1G-SM", "children": ["SFP-1G-SM"], "fed_from": "p2"}],
    }
    load_project(write_project(tmp_path, substation=substation))

    substation["loose_material"] = {
        "host_panel": "zz",
        "items": [{"part_id": "GHOST", "children": ["SFP-1G-SM", "GHOST-KID"], "fed_from": "yy"}],
    }
    project_file = write_project(tmp_path, substation=substation)
    issues = issues_for(project_file)
    assert all(issue.file == tmp_path / SUBSTATION_DIR / "substation.yaml" for issue in issues)
    assert [(i.location, i.message) for i in issues] == [
        (
            "loose_material.host_panel",
            '"zz" is not one of this substation\'s panels. Pick a panel from the list.',
        ),
        ("loose_material.items[0].part_id", '"GHOST" is not in library.yaml. Pick another part.'),
        (
            "loose_material.items[0].children[1]",
            '"GHOST-KID" is not in library.yaml. Pick another part.',
        ),
        (
            "loose_material.items[0].fed_from",
            '"yy" is not one of this substation\'s panels. Pick a panel from the list.',
        ),
    ]


def test_free_text_loose_item_loads_without_a_library_part(tmp_path: Path) -> None:
    substation = default_substation()
    substation["loose_material"] = {
        "host_panel": "p1",
        "items": [{"description": "Cable tray, 300 mm", "qty": "1 Lot", "tag": "Tray"}],
    }
    loaded = load_project(write_project(tmp_path, substation=substation))
    material = loaded.substations[0].substation.loose_material
    assert material is not None
    assert material.items[0].part_id is None


def library_file_for(tmp_path: Path, library: dict[str, Any]) -> Path:
    path = tmp_path / "library.yaml"
    write_yaml(path, library)
    return path


def test_load_library_returns_library(tmp_path: Path) -> None:
    library = load_library(library_file_for(tmp_path, default_library()))
    assert library.get("RST2228-L2") is not None
    assert len(library.devices) == 11


def test_load_library_reports_duplicate_part_id(tmp_path: Path) -> None:
    data = default_library()
    data["devices"].append(dict(data["devices"][1]))
    path = library_file_for(tmp_path, data)
    with pytest.raises(InputError) as caught:
        load_library(path)
    assert [(i.file, i.location, i.message) for i in caught.value.issues] == [
        (
            path,
            "devices[11].part_id",
            '"SFP-1G-SM" is already used by Acme SFP-1G-SM. Give each part its own Part ID.',
        )
    ]


def test_load_library_reports_schema_error_with_line(tmp_path: Path) -> None:
    data = default_library()
    data["devices"][1]["category"] = "toaster"
    path = library_file_for(tmp_path, data)
    with pytest.raises(InputError) as caught:
        load_library(path)
    (issue,) = caught.value.issues
    assert issue.file == path
    assert issue.location == "devices[1].category"
    assert issue.line == line_of(path, "category: toaster")


def test_the_example_carries_the_printer_footnote() -> None:
    examples = Path(__file__).parents[2] / "examples"
    (gis01,) = load_project(examples / "project.yaml").substations
    (footnote,) = gis01.substation.output.power_footnotes
    assert footnote.startswith("*Printer Power Consumption: 622 watts (Printing), ")
    assert footnote.endswith("0.69 watts (Auto-Off/Auto-On/Wake on\nLAN);")


def test_successor_names_a_part_of_the_library(tmp_path: Path) -> None:
    data = default_library()
    data["devices"][0].update(state="obsolete", successor="SFP-1G-SM")
    load_library(library_file_for(tmp_path, data))
    data["devices"][0]["successor"] = "NOT-THERE"
    with pytest.raises(InputError) as caught:
        load_library(library_file_for(tmp_path, data))
    assert [(i.location, i.message) for i in caught.value.issues] == [
        ("devices[0].successor", '"NOT-THERE" is not in this library. Pick another part.')
    ]
