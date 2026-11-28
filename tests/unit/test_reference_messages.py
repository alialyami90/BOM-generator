"""The loader's reference messages in the engineer's words (polish-v07 N11.11; states.md
section 7): the value as typed in quotes, what exists instead, where the first of a pair is,
then one thing to do. The screen prints the place and the field's label in front, so the
message repeats neither; the command line prints the location in front."""

import dataclasses
from pathlib import Path
from typing import Any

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
from test_catalogue_choice_loader import branded_library, dc_library, dc_only_library
from test_loader import issues_for, with_third_panel
from test_substation_loader import library_with_heights, with_equipment

from bomgen.app.substations import described, places


def _m158_messages(project_file: Path) -> dict[str, str]:
    """Each problem's message by its location."""
    return {issue.location: issue.message for issue in issues_for(project_file)}


def _m158_layout(tmp_path: Path, layout: dict[str, Any]) -> dict[str, str]:
    substation = with_equipment(default_substation())
    gateway = {"id": "gw", "part_id": "RST2228-L2", "role": "other"}
    substation["equipment"] += [{**gateway, "qty": 2}]
    substation["layout"] = layout
    project_file = write_project(tmp_path, library=library_with_heights(), substation=substation)
    return _m158_messages(project_file)


# -- a name that does not exist ---------------------------------------------------------------


def test_n11_11_a_loose_item_fed_from_a_panel_that_is_not_there_says_so_in_words(
    tmp_path: Path,
) -> None:
    substation = default_substation()
    substation["loose_material"] = {
        "host_panel": "psa9",
        "items": [{"part_id": "SFP-1G-SM", "fed_from": "psa8"}],
    }
    messages = _m158_messages(write_project(tmp_path, substation=substation))
    assert messages["loose_material.items[0].fed_from"] == (
        '"psa8" is not one of this substation\'s panels. Pick a panel from the list.'
    )
    assert messages["loose_material.host_panel"] == (
        '"psa9" is not one of this substation\'s panels. Pick a panel from the list.'
    )


def test_n11_11_a_part_not_in_the_library_names_the_library_and_asks_for_another(
    tmp_path: Path,
) -> None:
    p1 = default_p1()
    p1["devices"][1]["part_id"] = "NOPE"
    messages = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert messages["devices[1].part_id"] == '"NOPE" is not in library.yaml. Pick another part.'


def test_n11_11_a_library_part_naming_a_part_it_lacks_says_this_library(tmp_path: Path) -> None:
    library = default_library()
    library["devices"][0]["children"] = [{"part_id": "GHOST-CHILD"}]
    messages = _m158_messages(write_project(tmp_path, library=library))
    assert messages["devices[0].children[0].part_id"] == (
        '"GHOST-CHILD" is not in this library. Pick another part.'
    )


def test_n11_11_a_terminal_block_not_in_the_catalogue_says_so_in_words(tmp_path: Path) -> None:
    library = default_library()
    library["devices"][0]["terminals"] = [{"strip": "X1", "block": "NO-BLOCK", "count": 2}]
    messages = _m158_messages(write_project(tmp_path, library=library))
    assert messages["devices[0].terminals[0].block"] == (
        '"NO-BLOCK" is not in the library\'s terminal blocks. '
        "Pick a terminal block from the catalogue."
    )


def test_n11_11_a_busbar_not_in_the_library_says_so_in_words(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["options"] = {"grounding_busbars": ["ac_safety_ground", "nope"]}
    messages = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert messages["options.grounding_busbars[1]"] == (
        '"nope" is not one of the library\'s busbars. Choose the busbars from the list.'
    )


def test_n11_11_a_socket_that_is_not_there_or_not_a_socket_says_which(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["options"] = {"housekeeping": {"socket": "NOPE"}}
    messages = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert messages["options.housekeeping.socket"] == (
        '"NOPE" is not in the library. Pick a socket from the list.'
    )
    p1["options"] = {"housekeeping": {"socket": "RST2228-L2"}}
    messages = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert messages["options.housekeeping.socket"] == (
        '"RST2228-L2" is not a socket (its category is network switch). '
        "Pick a socket from the list."
    )


def test_n11_11_a_port_plan_for_no_device_names_the_key_as_typed(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["port_plans"]["NO-SUCH"] = {"serial_ports": 1}
    messages = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert messages["port_plans.NO-SUCH"] == (
        'No device in this panel has the part or tag "NO-SUCH". '
        "Use the part or the tag of one of its devices."
    )


def test_n11_11_an_unknown_brand_keeps_the_list_of_what_the_library_has(tmp_path: Path) -> None:
    substation = default_substation()
    substation["catalogue_choice"] = {"mcb": "siemens-5sy"}
    messages = _m158_messages(
        write_project(tmp_path, substation=substation, library=branded_library())
    )
    assert messages["catalogue_choice.mcb"] == (
        '"siemens-5sy" is not in library.yaml, which has default, abb-s200m. Pick one of them.'
    )


def test_n11_11_a_dc_only_brand_as_the_mcb_choice_names_the_ac_rated_ones(
    tmp_path: Path,
) -> None:
    substation = default_substation()
    substation["catalogue_choice"] = {"mcb": "c60h-dc"}
    messages = _m158_messages(
        write_project(tmp_path, substation=substation, library=dc_only_library())
    )
    assert messages["catalogue_choice.mcb"] == (
        '"c60h-dc" is not rated for AC, and this choice also sizes the AC branches. '
        "Pick an AC-rated one: default, abb-s200m."
    )


def test_n11_11_a_brand_without_a_dc_rating_names_the_dc_rated_ones(tmp_path: Path) -> None:
    substation = default_substation()
    substation["catalogue_choice"] = {"mcb_dc": "abb-s200m"}
    messages = _m158_messages(write_project(tmp_path, substation=substation, library=dc_library()))
    assert messages["catalogue_choice.mcb_dc"] == (
        '"abb-s200m" has no DC rating, so it cannot size the DC branches. '
        "Pick a DC-rated one: c60h-dc."
    )


def test_n11_11_a_vendor_list_the_project_lacks_keeps_the_list_it_has(tmp_path: Path) -> None:
    project = default_project()
    project["vendor_lists"] = [{"key": "avl", "name": "Client AVL"}]
    substation = default_substation()
    substation["design_basis"] = {"vendor_list": "avl2"}
    messages = _m158_messages(write_project(tmp_path, project=project, substation=substation))
    assert messages["design_basis.vendor_list"] == (
        '"avl2" is not in the project, which has avl. Pick one of them.'
    )
    del project["vendor_lists"]
    messages = _m158_messages(write_project(tmp_path, project=project, substation=substation))
    assert messages["design_basis.vendor_list"] == (
        '"avl2" is not in the project, which has no vendor list. '
        "Leave it empty, or add the list to the project."
    )


def test_n11_11_a_document_not_in_the_register_says_so_in_words(tmp_path: Path) -> None:
    p1 = default_p1()
    p1["document"] = "nope"
    messages = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert messages["document"] == (
        '"nope" is not in the project\'s documents. Pick a document from the list.'
    )


def test_n11_11_a_document_of_another_substation_names_it(tmp_path: Path) -> None:
    project = default_project()
    project["documents"][1]["substation"] = "s2"
    project["substations"].append("substations/s2/substation.yaml")
    project_file = write_project(tmp_path, project=project)
    s2 = default_substation()
    s2["substation"]["id"] = "s2"
    s2["panels"] = []
    s2["manual_panels"] = ["panels/q1.yaml"]
    s2_dir = tmp_path / "substations" / "s2"
    write_yaml(s2_dir / "substation.yaml", s2)
    write_yaml(s2_dir / "panels" / "q1.yaml", default_p1() | {"document": "p2-bom"})
    found = {(i.file.name, i.location): i.message for i in issues_for(project_file)}
    assert found["p1.yaml", "document"] == (
        '"p1-bom" belongs to substation "s2", not this one. '
        "Pick one of this substation's documents."
    )


def test_n11_11_a_register_entry_for_no_substation_says_so_in_words(tmp_path: Path) -> None:
    project = default_project()
    project["documents"][3]["substation"] = "s9"
    messages = _m158_messages(write_project(tmp_path, project=project))
    assert messages["documents[3].substation"] == (
        '"s9" is not one of the project\'s substations. Pick a substation from the list.'
    )


# -- a row that cannot take what it names -----------------------------------------------------


def test_n11_11_a_part_without_a_rack_height_says_what_to_do(tmp_path: Path) -> None:
    substation = with_equipment(default_substation())
    messages = _m158_messages(write_project(tmp_path, substation=substation))
    assert messages["equipment[0].part_id"] == (
        '"RST2228-L2" has no rack height, and the panel layout needs one. '
        "Add it in the library, or pick another part."
    )


def test_n11_11_no_l1_switch_to_pick_names_the_library(tmp_path: Path) -> None:
    library = default_library()
    library["devices"][0]["height_u"] = 1
    substation = with_equipment(default_substation())
    messages = _m158_messages(write_project(tmp_path, library=library, substation=substation))
    assert messages["equipment[1]"] == (
        "library.yaml has no L1 switch with a rack height to pick. "
        "Add one to the library, or pick the part for this row."
    )


def test_n11_11_a_switch_row_given_another_part_names_its_category(tmp_path: Path) -> None:
    substation = with_equipment(default_substation())
    substation["equipment"][1]["part_id"] = "LAMP"
    library = library_with_heights()
    library["devices"][2]["height_u"] = 0
    messages = _m158_messages(write_project(tmp_path, library=library, substation=substation))
    assert messages["equipment[1].part_id"] == (
        '"LAMP" is not a network switch (its category is lamp), so it cannot be an L1 switch. '
        "Pick a switch."
    )


def test_n11_11_a_pinned_l1_switch_of_another_level_names_its_level(tmp_path: Path) -> None:
    substation = with_equipment(default_substation())
    substation["equipment"][1]["part_id"] = "RST2228-L2"
    project_file = write_project(tmp_path, library=library_with_heights(), substation=substation)
    assert _m158_messages(project_file)["equipment[1].part_id"] == (
        '"RST2228-L2" is an L2 switch, and this row needs an L1 switch. Pick an L1 switch.'
    )


def test_n11_11_a_cable_manager_on_a_part_that_takes_none_says_what_to_do(
    tmp_path: Path,
) -> None:
    p1 = default_p1()
    p1["devices"][1]["cable_manager"] = True  # the SFP
    messages = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert messages["devices[1].cable_manager"] == (
        "Only network devices have a cable manager. Leave it unset for this part."
    )


# -- a name given twice: where the first one is, in words -------------------------------------


def test_n11_11_a_part_id_given_twice_names_the_first_by_make_and_model(tmp_path: Path) -> None:
    library = default_library()
    library["devices"].append(dict(library["devices"][0], model="RST-2228 copy"))
    messages = _m158_messages(write_project(tmp_path, library=library))
    assert messages["devices[11].part_id"] == (
        '"RST2228-L2" is already used by Ruggedcom RST-2228. Give each part its own Part ID.'
    )


def test_n11_11_a_panel_id_given_twice_names_the_first_panel_by_name(tmp_path: Path) -> None:
    p3 = default_p1() | {"cabinet_name": "Cabinet 3", "tag_prefix": "P3", "sheet_name": "3"}
    issues = issues_for(with_third_panel(tmp_path, p3))
    assert [(i.file.name, i.location, i.message) for i in issues] == [
        ("p3.yaml", "id", '"p1" is already used by panel Cabinet 1. Give each panel its own.')
    ]


def test_n11_11_a_tag_prefix_given_twice_names_the_first_panel_by_name(tmp_path: Path) -> None:
    p2 = default_p2()
    p2["tag_prefix"] = "P1"
    messages = _m158_messages(write_project(tmp_path, panels={"p2.yaml": p2}))
    assert messages["tag_prefix"] == (
        '"P1" is already used by panel Cabinet 1. Give each panel its own.'
    )


def test_n11_11_a_sheet_name_given_twice_names_the_other_sheet(tmp_path: Path) -> None:
    substation = default_substation()
    substation["output"] = {"sheet_names": {"heat_calculations": "HEAT DISSIPATION"}}
    messages = _m158_messages(write_project(tmp_path, substation=substation))
    assert messages["output.sheet_names.heat_calculations"] == (
        '"HEAT DISSIPATION" is already the name of the Heat Dissipation sheet. '
        "Give each sheet its own name."
    )
    p2 = default_p2()
    p2["sheet_name"] = "1"
    messages = _m158_messages(write_project(tmp_path, panels={"p2.yaml": p2}))
    assert messages["sheet_name"] == (
        '"1" is already the name of the sheet of panel Cabinet 1. Give each sheet its own name.'
    )


def test_n11_11_a_substation_id_given_twice_names_the_first_by_name(tmp_path: Path) -> None:
    project = default_project()
    project["substations"].append("substations/s2/substation.yaml")
    project_file = write_project(tmp_path, project=project)
    s2 = default_substation()
    s2["substation"]["name"] = "Abqaiq"
    s2["panels"] = ["../s1/panels/p1.yaml"]
    write_yaml(tmp_path / "substations" / "s2" / "substation.yaml", s2)
    found = {(i.file.parent.name, i.location): i.message for i in issues_for(project_file)}
    assert found["s2", "substation.id"] == (
        '"s1" is already used by substation Dhahran. Give each substation its own.'
    )


def test_n11_11_an_equipment_id_given_twice_names_the_first_row_as_parts_does(
    tmp_path: Path,
) -> None:
    substation = with_equipment(default_substation())
    gateway = {"id": "gw", "part_id": "RST2228-L2", "role": "other"}
    substation["equipment"] += [gateway, gateway]
    project_file = write_project(tmp_path, library=library_with_heights(), substation=substation)
    assert _m158_messages(project_file)["equipment[3].id"] == (
        '"gw" is already used by the row Switch 1 (Ruggedcom RST-2228). Give each row its own.'
    )


# -- the board's pins and removals ------------------------------------------------------------


def test_n11_11_a_pin_of_a_row_that_is_not_there_asks_to_check_the_spelling(
    tmp_path: Path,
) -> None:
    messages = _m158_layout(tmp_path, {"removed": [{"device": "ghost"}]})
    assert messages["layout.removed[0].device"] == (
        '"ghost" names no row of Parts. Check the spelling.'
    )


def test_n11_11_a_pin_and_the_a_and_b_sides_say_what_to_do(tmp_path: Path) -> None:
    messages = _m158_layout(
        tmp_path,
        {
            "overrides": [
                {"device": "l1", "panel": 2},
                {"pair": "gw", "panel": [1, 2]},
                {"device": "gw", "side": "a", "panel": 1},
            ]
        },
    )
    assert messages["layout.overrides[0].side"] == (
        '"l1" is set to A and B. Name the side to move, a or b.'
    )
    assert messages["layout.overrides[1].pair"] == (
        '"gw" is not set to A and B, so it has no pair. Move it as one device.'
    )
    assert messages["layout.overrides[2].side"] == (
        '"gw" is not set to A and B. Leave the side out.'
    )


def test_n11_11_a_unit_beyond_the_qty_names_the_units_there_are(tmp_path: Path) -> None:
    messages = _m158_layout(
        tmp_path, {"removed": [{"device": "gw", "unit": 3}, {"device": "l2", "unit": 2}]}
    )
    assert messages["layout.removed[0].unit"] == (
        '"gw" has a Qty of 2, so it has no unit 3. Name a unit from 1 to 2.'
    )
    assert messages["layout.removed[1].unit"] == (
        '"l2" has a Qty of 1, so it has no unit 2. Name unit 1.'
    )


# -- an MCB rating or a housekeeping part: the place and the field come from the screen -------


def test_n11_11_a_rating_the_set_lacks_leaves_the_panel_and_the_field_to_the_screen(
    tmp_path: Path,
) -> None:
    p1 = default_p1()
    p1["options"] = {"main_mcb_override_a": 7}
    project_file = write_project(tmp_path, panels={"p1.yaml": p1})
    (issue,) = issues_for(project_file)
    assert issue.message == (
        "7 A is not in the DC MCB set (Acti9 iC60N); it has 1, 2, 6, 10 and 16 A."
    )
    # Checks, Settings and the Project page print the panel and the field in front
    at = places(project_file, tmp_path / SUBSTATION_DIR / "substation.yaml", None, None)
    shown = described(dataclasses.asdict(issue), at)
    assert (shown["where"], shown["label"]) == ("Cabinet 1", "Main MCB rating")


def test_n11_11_a_housekeeping_part_the_library_lacks_leaves_the_panel_to_the_screen(
    tmp_path: Path,
) -> None:
    p1 = default_p1()
    p1["options"] = {"housekeeping": {"heater": True}}
    messages = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert messages["options.housekeeping.heater"] == "This library has no heater part."


def test_n11_11_a_generated_panel_rating_names_no_panel_in_the_message(tmp_path: Path) -> None:
    substation = with_equipment(default_substation())
    substation["generated_panels"]["options_by_panel"] = {2: {"ac_spare_rating_a": 7}}
    project_file = write_project(tmp_path, library=library_with_heights(), substation=substation)
    messages = _m158_messages(project_file)
    assert messages["generated_panels.options_by_panel[2].ac_spare_rating_a"] == (
        "7 A is not in the AC MCB set (Acti9 iC60N); it has 1, 2, 6, 10 and 16 A."
    )


# -- the loader's own messages ----------------------------------------------------------------


def test_n11_11_a_substation_file_listed_twice_names_the_substation(tmp_path: Path) -> None:
    project = default_project()
    project["substations"] = [
        "substations/s1/substation.yaml",
        "substations/../substations/s1/substation.yaml",
    ]
    messages = _m158_messages(write_project(tmp_path, project=project))
    assert messages["substations[1]"] == (
        '"substations/../substations/s1/substation.yaml" is substation Dhahran, listed already. '
        "List each substation once."
    )


def test_n11_11_a_panel_file_listed_twice_names_the_panel_and_its_list(tmp_path: Path) -> None:
    substation = default_substation()
    substation["manual_panels"] = ["panels/../panels/p1.yaml"]
    messages = _m158_messages(write_project(tmp_path, substation=substation))
    assert messages["manual_panels[0]"] == (
        '"panels/../panels/p1.yaml" is panel Cabinet 1, listed already. List each panel once.'
    )
    substation["manual_panels"] = ["panels/p3.yaml", "panels/../panels/p3.yaml"]
    p3 = default_p1() | {"id": "p3", "cabinet_name": "Cabinet 3", "tag_prefix": "P3"}
    p3["sheet_name"] = "3"
    project_file = write_project(tmp_path, substation=substation, panels={"p3.yaml": p3})
    assert _m158_messages(project_file)["manual_panels[1]"] == (
        '"panels/../panels/p3.yaml" is panel Cabinet 3, listed already as a manual panel. '
        "List each panel once."
    )


def test_n11_11_a_manual_panel_marked_generated_says_what_to_do(tmp_path: Path) -> None:
    substation = default_substation()
    substation["manual_panels"] = ["panels/p3.yaml"]
    p3 = default_p1() | {"id": "p3", "tag_prefix": "P3", "sheet_name": "3", "generated": True}
    project_file = write_project(tmp_path, substation=substation, panels={"p3.yaml": p3})
    assert _m158_messages(project_file)["generated"] == (
        '"true" asks the layout to write this panel, but it is a manual panel, '
        "which the layout never writes. Remove it."
    )


def test_n11_11_a_mirror_of_a_panel_that_is_not_there_says_so_in_words(tmp_path: Path) -> None:
    p2 = default_p2()
    p2["mirror_of"] = "zz"
    messages = _m158_messages(write_project(tmp_path, panels={"p2.yaml": p2}))
    assert messages["mirror_of"] == (
        '"zz" is not one of this substation\'s panels. Pick the panel to mirror.'
    )


def test_n11_11_a_generated_panel_busbar_reads_as_a_panel_file_busbar(tmp_path: Path) -> None:
    substation = with_equipment(default_substation())
    substation["generated_panels"]["options"] = {"grounding_busbars": ["nope"]}
    project_file = write_project(tmp_path, library=library_with_heights(), substation=substation)
    generated = _m158_messages(project_file)["generated_panels.options.grounding_busbars[0]"]
    p1 = default_p1()
    p1["options"] = {"grounding_busbars": ["nope"]}
    own = _m158_messages(write_project(tmp_path, panels={"p1.yaml": p1}))
    assert generated == own["options.grounding_busbars[0]"]
