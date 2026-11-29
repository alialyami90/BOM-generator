"""Field-level writers and checks for the app's forms (plan M17c, ADR 0021)."""

import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pytest

from bomgen.io import fields
from bomgen.io.edit import EditError
from bomgen.io.errors import Loc, format_location
from bomgen.io.loader import LoadedSubstation, load_project

EXAMPLES = Path(__file__).parents[2] / "examples"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    shutil.copytree(EXAMPLES, tmp_path / "jfgp2")
    return tmp_path / "jfgp2" / "project.yaml"


def gis01(project: Path) -> LoadedSubstation:
    (target,) = load_project(project).substations
    return target


def substation_yaml(project: Path) -> Path:
    return project.parent / "substations" / "gis01" / "substation.yaml"


def test_set_a_project_default(project: Path) -> None:
    result = fields.set_field(project, ("defaults", "spares", "port_fraction"), 0.25)
    assert result.written
    assert gis01(project).spares.port_fraction == 0.25
    assert "    port_fraction: 0.25" in project.read_text("utf-8")


def test_set_a_substation_override_and_remove_it_again(project: Path) -> None:
    path = ("constants", "t_max_c")
    assert fields.set_field(project, path, 40, substation="gis01").written
    assert gis01(project).constants.t_max_c == 40
    assert fields.remove_field(project, path, substation="gis01").written
    assert gis01(project).constants.t_max_c == 35
    assert "\nconstants:" not in substation_yaml(project).read_text("utf-8")  # emptied, gone


def test_validate_field_returns_the_engines_message(project: Path) -> None:
    before = project.read_text("utf-8")
    message = fields.validate_field(project, ("defaults", "spares", "port_fraction"), 1.5)
    assert message == "Enter a number below 1."
    assert fields.validate_field(project, ("defaults", "spares", "port_fraction"), 0.3) is None
    assert project.read_text("utf-8") == before


def test_validate_field_reports_a_rule_over_several_keys(project: Path) -> None:
    message = fields.validate_field(project, ("constants", "t_max_c"), 20, substation="gis01")
    assert message == "t_max_c must be greater than t_int_c"


def test_validate_field_checks_against_the_other_files(project: Path) -> None:
    message = fields.validate_field(project, ("document",), "nope", substation="gis01")
    assert message is not None
    assert "nope" in message


def test_equipment_rows_are_added_moved_and_removed(project: Path) -> None:
    row = {"id": "gps2", "part_id": "SEL-2488", "role": "other", "l2_ports": 1}
    assert fields.insert_item(project, ("equipment",), None, row, substation="gis01").written
    ids = [e.id for e in gis01(project).substation.equipment]
    assert ids[-1] == "gps2"
    assert fields.move_item(project, ("equipment",), len(ids) - 1, 0, substation="gis01").written
    assert gis01(project).substation.equipment[0].id == "gps2"
    assert fields.remove_item(project, ("equipment",), 0, substation="gis01").written
    assert [e.id for e in gis01(project).substation.equipment] == ids[:-1]
    assert "  - id: fopp\n    part_id: FOPP-96SM\n" in substation_yaml(project).read_text("utf-8")


def test_a_hand_written_panel_device_is_updated(project: Path) -> None:
    path = ("devices", 0, "purpose")
    result = fields.set_field(project, path, "Interface", substation="gis01", panel="psa1")
    assert result.written
    psa1 = next(p for p in gis01(project).panels if p.id == "psa1")
    assert psa1.devices[0].purpose == "Interface"


def test_bad_paths_are_refused(project: Path) -> None:
    with pytest.raises(EditError, match=r"no item 99 at equipment\[99\]\.qty"):
        fields.set_field(project, ("equipment", 99, "qty"), 2, substation="gis01")
    with pytest.raises(EditError, match="not a list"):
        fields.insert_item(project, ("document",), None, "x", substation="gis01")
    with pytest.raises(EditError, match="within its substation"):
        fields.set_field(project, ("x",), 1, panel="psa1")


def test_document_users_name_every_sheet_and_panel(project: Path) -> None:
    loaded = load_project(project)
    assert fields.document_users(loaded, "gis01-heat") == [
        "gis01: heat dissipation sheet",
        "gis01: heat calculations sheet",
    ]
    users = fields.document_users(loaded, "gis01-bom")
    assert users[:2] == ["gis01: workbook", "gis01: generated panels"]
    assert "gis01: panel ws" in users
    assert fields.document_users(loaded, "nope") == []


def test_assumed_values_are_listed_and_confirmed(project: Path) -> None:
    assert fields.assumed_fields(project) == [
        ("documents", 0, "issue_date"),
        ("documents", 1, "issue_date"),
        ("documents", 2, "issue_date"),
    ]
    assert fields.confirm_field(project, ("documents", 0, "issue_date")).written
    assert fields.assumed_fields(project)[0] == ("documents", 1, "issue_date")
    text = project.read_text("utf-8")
    assert "    issue_date: 2026-10-28\n  - key: gis01-power" in text
    assert ("equipment", 4, "l2_ports") in fields.assumed_fields(substation_yaml(project))
    with pytest.raises(EditError, match="not marked ASSUMED"):
        fields.confirm_field(project, ("documents", 0, "issue_date"))


def test_m170_several_fields_are_written_in_one_edit_with_their_marks(project: Path) -> None:
    """Start the next revision writes every document of a substation at once; ``assumed``
    drops a mark (False) or puts it back (True, for Undo)."""
    day = date(2026, 11, 29)
    values: dict[Loc, Any] = {}
    for i, rev in ((0, "03"), (2, "01")):  # the last also keeps the blank line after it
        values |= {("documents", i, "rev"): rev, ("documents", i, "issue_date"): day}
    marks: dict[Loc, bool] = {("documents", i, "issue_date"): False for i in (0, 2)}
    assert fields.set_fields(project, values, assumed=marks).written
    text = project.read_text("utf-8")
    assert '    rev: "03"\n    issue_date: 2026-11-29\n  - key: gis01-power' in text
    assert '    rev: "01"\n    issue_date: 2026-11-29\n\ndefaults:' in text
    assert fields.assumed_fields(project) == [("documents", 1, "issue_date")]

    old = date(2026, 10, 28)
    back: dict[Loc, Any] = {}
    for i, rev in ((0, "02"), (2, "00")):
        back |= {("documents", i, "rev"): rev, ("documents", i, "issue_date"): old}
    marks = {("documents", i, "issue_date"): True for i in (0, 2)}
    assert fields.set_fields(project, back, assumed=marks).written
    assert project.read_text("utf-8") == (EXAMPLES / "project.yaml").read_text("utf-8")


def test_m170_several_fields_are_refused_together(project: Path) -> None:
    before = project.read_text("utf-8")
    values: dict[Loc, Any] = {("documents", 0, "rev"): "03", ("documents", 1, "rev"): ""}
    result = fields.set_fields(project, values)
    assert not result.written
    assert result.issues
    assert project.read_text("utf-8") == before


def test_fingerprint_changes_with_the_file(project: Path) -> None:
    before = fields.file_fingerprint(project)
    assert fields.file_fingerprint(project) == before
    fields.set_field(project, ("project", "client"), "SEC")
    assert fields.file_fingerprint(project) != before


def uses(target: LoadedSubstation, part_id: str) -> list[tuple[str, str, str, str]]:
    return [
        (use.where, use.file.name if use.file else "", format_location(use.path), use.name)
        for use in fields.part_users(target, part_id)
    ]


def test_part_users_list_equipment_rows_and_hand_written_panel_rows(project: Path) -> None:
    target = gis01(project)
    gps = [row.id for row in target.substation.equipment].index("gps")
    assert uses(target, "SEL-2488") == [
        ("equipment", "substation.yaml", f"equipment[{gps}]", "gps"),
        ("panel", "psa3.yaml", "devices[0]", "psa3: SEL-2488"),
    ]


def test_part_users_skip_a_mirror_whose_rows_come_from_its_source(project: Path) -> None:
    panels = [use for use in uses(gis01(project), "FOPP-96SM") if use[0] == "panel"]
    assert panels == [("panel", "psa1.yaml", "devices[0]", "psa1: FOPP-96SM")]


def test_part_users_name_a_tagged_panel_row_by_its_tag(project: Path) -> None:
    (use,) = uses(gis01(project), "SEL-3355")
    assert use[:3] == ("panel", "ws.yaml", "devices[0]")


def test_part_users_list_loose_items_and_what_they_bring(project: Path) -> None:
    assert uses(gis01(project), "NAP-K55") == [
        (
            "loose material",
            "substation.yaml",
            "loose_material.items[0]",
            '55" LCD Alarm Annunciator',
        )
    ]
    assert uses(gis01(project), "LPA37-696") == [
        (
            "loose material",
            "substation.yaml",
            "loose_material.items[0].children[0]",
            '55" LCD Alarm Annunciator',
        )
    ]


def test_part_users_list_library_parts_that_bring_the_part(project: Path) -> None:
    first, *_alternatives = uses(gis01(project), "FOPP-SPOOL")
    assert first == ("library", "", "devices[0].children[0]", "FOPP-96SM")


def test_part_users_of_an_unused_part_is_empty(project: Path) -> None:
    assert uses(gis01(project), "NOPE-1") == []


def test_a_new_mapping_is_written_in_block_style(project: Path) -> None:
    assert fields.set_field(project, ("constants", "t_max_c"), 40, substation="gis01").written
    text = substation_yaml(project).read_text("utf-8")
    assert "\nconstants:\n  t_max_c: 40\n" in text
    assert "constants: {" not in text


def test_new_nested_mappings_are_written_in_block_style(project: Path) -> None:
    path = ("spares", "port_fraction")
    assert fields.set_field(project, path, 0.25, substation="gis01").written
    assert "\nspares:\n  port_fraction: 0.25\n" in substation_yaml(project).read_text("utf-8")


# The YAML tab: a whole file's new text, checked before it is applied (plan M37, APP-21).


def test_check_yaml_reads_a_sound_text_without_writing_it(project: Path) -> None:
    file = substation_yaml(project)
    before = file.read_text("utf-8")
    text = before.replace('name: "GIS Substation"', 'name: "GIS Two"', 1)
    check = fields.check_yaml(project, text, substation="gis01")
    assert check.issues == ()
    assert check.data is not None
    assert check.data["substation"]["name"] == "GIS Two"
    assert file.read_text("utf-8") == before


def test_check_yaml_reports_a_refused_value_on_its_line(project: Path) -> None:
    text = substation_yaml(project).read_text("utf-8") + "constants:\n  t_max_c: hot\n"
    check = fields.check_yaml(project, text, substation="gis01")
    (issue,) = check.issues
    assert (issue.location, issue.line) == ("constants.t_max_c", len(text.splitlines()))
    assert check.data is not None  # it parses; the value is refused


def test_check_yaml_reports_a_syntax_error_on_its_line(project: Path) -> None:
    check = fields.check_yaml(project, "substation:\n  id: [gis01\n", substation="gis01")
    (issue,) = check.issues
    assert issue.line is not None
    assert check.data is None


def test_own_enclosure_and_kind_round_trip_and_removal_returns_to_shared(project: Path) -> None:
    # Plan M50: enclosure_by_panel and kind_by_panel are written and removed as fields.
    shared = gis01(project).substation.generated_panels
    assert shared is not None
    own = shared.enclosure.model_dump(mode="json", exclude_none=True)
    path = ("generated_panels", "enclosure_by_panel", 2)
    assert fields.set_field(project, path, own, substation="gis01").written
    assert fields.set_field(project, (*path, "w_mm"), 600, substation="gis01").written
    kind = ("generated_panels", "kind_by_panel", 2)
    assert fields.set_field(project, kind, "control", substation="gis01").written
    generated = gis01(project).substation.generated_panels
    assert generated is not None
    assert generated.enclosure_by_panel[2].w_mm == 600
    assert generated.kind_by_panel == {2: "control"}
    assert fields.remove_field(project, path, substation="gis01").written
    assert fields.remove_field(project, kind, substation="gis01").written
    text = substation_yaml(project).read_text("utf-8")
    assert "enclosure_by_panel" not in text
    assert "kind_by_panel" not in text


def test_design_basis_round_trips_and_feeds_the_constants(project: Path) -> None:
    basis = {
        "dc_voltage_v": 110,
        "purdue_scope": ["L1", "L2"],
        "time_sync": "gps_clock",
        "tagging": {"first_numbers": {"L1": 21}},
        "notes": "Client spec rev 2",
    }
    assert fields.set_field(project, ("design_basis",), basis, substation="gis01").written
    path = ("design_basis", "ac_voltage_v")
    assert fields.set_field(project, path, 220, substation="gis01").written
    (loaded,) = load_project(project).substations
    design = loaded.substation.design_basis
    assert design is not None
    assert design.notes == "Client spec rev 2"
    assert (loaded.constants.dc_voltage_v, loaded.constants.ac_voltage_v) == (110, 220)
    redundancy = ("design_basis", "redundancy")
    message = fields.validate_field(project, redundancy, "prp", substation="gis01")
    assert message is not None
    assert "not supported yet" in message
