"""The Device preview page of the desktop app (plan M24 Task 5; docs/ui/screens.md)."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api
from bomgen.app.device_preview import device_preview_page
from bomgen.app.parts import parts_page
from bomgen.io import lifecycle
from bomgen.library_store.store import LibraryStore

EXAMPLES = Path(__file__).parents[3] / "examples"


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


def unit(page: Any, tag: str) -> Any:
    return next(u for p in page["panels"] for u in p["units"] if u["tag"] == tag)


def test_device_preview_page_labels_each_unit_by_its_row(tmp_path: Path, project: Path) -> None:
    page = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))
    json.dumps(page)

    assert unit(page, "PSA1-L2-GPS-A01")["label"] == "Time server clock"
    assert unit(page, "PSA1-L2-ESW-A01")["label"] == "L2 switch"
    assert page["waist_u"] == 18
    assert page["saved_at"]


def test_a_blank_substation_shows_why_there_is_no_preview(tmp_path: Path, project: Path) -> None:
    store = LibraryStore(tmp_path / "libraries")
    lifecycle.create_substation(project, "b", "b", store=store)

    page = device_preview_page(project, "b", store)

    assert page["blank"] is True
    assert page["reason"] is None


def test_a_pin_by_top_u_is_written_and_the_page_shows_it_pinned(
    app: api.Api, project: Path
) -> None:
    ok(
        app.set_layout_overrides(
            str(project), "gis01", [{"device": "rtac", "panel": 2, "top_u": 10}]
        )
    )

    rtac = unit(ok(app.device_preview(str(project), "gis01")), "PSA2-L2-RTAC-B01")

    assert (rtac["pinned"], rtac["top_u"]) == (True, 10)


def test_unpin_removes_only_that_override(app: api.Api, project: Path) -> None:
    pins = [
        {"device": "rtac", "panel": 2, "top_u": 10},
        {"device": "hwio", "panel": 1, "top_u": 8},
    ]
    ok(app.set_layout_overrides(str(project), "gis01", pins))

    ok(app.set_layout_overrides(str(project), "gis01", pins[1:]))

    page = ok(app.device_preview(str(project), "gis01"))
    assert unit(page, "PSA2-L2-RTAC-B01")["pinned"] is False
    assert (unit(page, "PSA1-HWIO")["pinned"], unit(page, "PSA1-HWIO")["top_u"]) == (True, 8)


def test_check_layout_refuses_a_top_u_that_overlaps_with_the_layout_sentence(
    app: api.Api, project: Path
) -> None:
    both = [
        {"device": "gps", "panel": 1, "top_u": 32},
        {"device": "hwio", "panel": 1, "top_u": 32},  # the I/O rack is 5 U: U32 to U28
    ]

    check = ok(app.check_layout(str(project), "gis01", both, []))

    assert check["fits"] is False
    assert "overlaps" in check["issues"][0]["message"]


def test_the_page_says_whether_the_panels_are_generated(tmp_path: Path, project: Path) -> None:
    page = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))

    assert (
        page["generated"] is False
    )  # the example's panels are hand-written: pins do not reach Build


def test_an_issue_about_an_equipment_row_can_go_to_that_row(tmp_path: Path, project: Path) -> None:
    page = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))

    no_number = next(i for i in page["issues"] if i["kind"] == "part_number")
    assert no_number["device"] == "hwio"  # its subject is the equipment id
    assert no_number["message"] == "I/O rack: no part number; the BOM prints the library model"


def test_a_layout_sentence_that_names_its_device_is_not_prefixed_with_the_row_label(
    tmp_path: Path, project: Path
) -> None:
    """Polish N11.15: the layout names the device by make and model itself; the row is still
    the place Go to the row opens."""
    substation = project.parent / "substations" / "gis01" / "substation.yaml"
    row = "  - { id: hwio, part_id: SEL-2240, role: other }"
    text = substation.read_text(encoding="utf-8")
    assert row in text
    monitor = "\n  - { id: mon, part_id: NAP-F23.ADVANTECH-LOW, role: other }"
    substation.write_text(text.replace(row, row + monitor, 1), encoding="utf-8")

    page = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))

    issue = next(i for i in page["issues"] if i["kind"] == "desk-part")
    assert issue["device"] == "mon"
    assert " sits on the workstation desk" in issue["message"]
    assert not issue["message"].startswith("Monitor")


def test_preview_units_carry_their_part_by_make_and_model(tmp_path: Path, project: Path) -> None:
    """Polish N11.39: the Part column prints make and model with the part id under it."""
    page = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))

    gps = unit(page, "PSA1-L2-GPS-A01")
    assert (gps["part_name"], gps["library_part_id"]) == ("SEL SEL-2488", "SEL-2488")


def test_an_ac_unit_shows_its_ac_branch_mcb(tmp_path: Path, project: Path) -> None:
    """ADR 0025: each VAC unit gets its own AC branch MCB, shown as its PS1."""
    yaml = project.parent / "substations" / "gis01" / "substation.yaml"
    text = yaml.read_text("utf-8")
    old = "    part_id: SEL-3555-GW\n"
    assert old in text
    ac = old + "    overrides: { supply_type: VAC, voltage_v: 230, power_supplies: 0 }\n"
    yaml.write_text(text.replace(old, ac, 1), "utf-8")

    page = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))

    gw = next(u for p in page["panels"] for u in p["units"] if u["device"] == "gw")
    assert gw["supply"] == "230 VAC"
    assert gw["ps1"]["tag"].startswith("PSA1-C")
    assert gw["ps2"] is None


def test_m152_a_branch_mcb_row_names_its_breaker_and_its_load_as_checks_does(
    tmp_path: Path, project: Path
) -> None:
    """Plan M152: a branch MCB's row in the trial layout's list reads as its line on Checks,
    the label (the breaker's tag, the supply, the load by make and model and the unit's tag)
    and then the check's sentence, which keeps the BOM description of the load."""
    library = project.parent / "library.yaml"
    text = library.read_text(encoding="utf-8")
    floor = "    power_supplies: 2\n    min_branch_mcb_a: 2\n    hwio_points: 1  # 'Panel 3'!H4\n"
    assert text.count(floor) == 1  # SEL-2488's
    library.write_text(text.replace(floor, floor.replace("a: 2", "a: 10")), "utf-8")

    page = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))

    rows = {i["subject"]: i["message"] for i in page["issues"] if i["kind"] == "branch_mcb"}
    assert rows["PSA1-Q1.8"] == (
        "Branch MCB PSA1-Q1.8 for power supply 1 of SEL SEL-2488 (PSA1-L2-GPS-A01): "
        "2 A: it runs at 0.52 A and the smallest branch MCB is 2 A. Set by the smallest "
        "branch MCB. The library's minimum branch MCB (10 A) is no longer used."
    )
    assert rows["PSA1-Q2.8"].startswith("Branch MCB PSA1-Q2.8 for power supply 2 of SEL SEL-2488")


def test_the_page_counts_the_panel_files_so_no_panels_is_not_called_hand_written(
    tmp_path: Path, project: Path
) -> None:
    """Audit 2026-10-31 APP-15: with no panel files the screen offers to lay them out."""
    store = LibraryStore(tmp_path / "libraries")
    assert device_preview_page(project, "gis01", store)["panel_files"] == 4

    file = project.parent / "substations" / "gis01" / "substation.yaml"
    text = file.read_text("utf-8")
    start, end = text.index("panels:  #"), text.index("output:  #")
    text = text[:start] + text[end:]
    file.write_text(text[: text.index("\nloose_material:") + 1], "utf-8")  # it is hosted on ws

    page = device_preview_page(project, "gis01", store)
    assert page["panel_files"] == 0
    assert page["generated"] is False
    assert page["panels"]  # what the layout would place


# Design ruling 4 of M135 (M139): Panel layout names a unit as Parts names its row
# (docs/ui/components.md "Names of rows")


def test_m135_ruling_4_panel_layout_numbers_shared_labels_as_parts_does(
    tmp_path: Path, project: Path
) -> None:
    substation = project.parent / "substations" / "gis01" / "substation.yaml"
    row = "  - { id: hwio, part_id: SEL-2240, role: other }"
    text = substation.read_text(encoding="utf-8")
    assert row in text
    substation.write_text(
        text.replace(row, row + "\n  - { id: hwio-2, part_id: SEL-2240, role: other }", 1),
        encoding="utf-8",
    )
    store = LibraryStore(tmp_path / "libraries")
    parts = {r["id"]: r["label"] for r in parts_page(project, "gis01", store)["parts"]["rows"]}

    page = device_preview_page(project, "gis01", store)

    units = [u for p in page["panels"] for u in p["units"]]
    assert {u["device"]: u["label"] for u in units} == {
        u["device"]: parts[u["device"]] for u in units
    }
    names = {u["device"]: u["name"] for u in units}
    assert (names["hwio"], names["hwio-2"]) == ("I/O rack 1", "I/O rack 2")
    no_number = next(
        i for i in page["issues"] if i["kind"] == "part_number" and i["device"] == "hwio-2"
    )
    assert no_number["message"].startswith("I/O rack 2: ")


def test_m135_ruling_4_a_unit_of_a_pair_reads_2_of_3_on_panel_layout(
    tmp_path: Path, project: Path
) -> None:
    page = device_preview_page(project, "gis01", LibraryStore(tmp_path / "libraries"))

    l1 = unit(page, "PSA1-L1-ESW-A12")
    assert (l1["label"], l1["n"], l1["of"]) == ("L1 switch", 2, 3)
    assert l1["name"] == "L1 switch (2 of 3)"
    assert unit(page, "PSA1-L2-ESW-A01")["name"] == "L2 switch"
