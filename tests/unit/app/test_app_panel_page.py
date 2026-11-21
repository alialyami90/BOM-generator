"""The panel editor's page (plan M32a; the M32 design brief in docs/superpowers/specs).

``panel_page`` gives one panel: its header facts, enclosure, document, options, devices
with where they came from, the port plans and what the engine made of them, and its YAML.
"""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.package import pack
from bomgen.library_store.store import LibraryStore

EXAMPLES = Path(__file__).parents[3] / "examples"


@pytest.fixture
def app(tmp_path: Path) -> api.Api:
    return api.Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )


@pytest.fixture
def project(tmp_path: Path) -> Path:
    """The example with hand-written panels (its loose material is hosted on ws)."""
    shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3")
    return tmp_path / "workspace" / "jfgp2-pkg3" / "project.yaml"


@pytest.fixture
def generated(app: api.Api, project: Path) -> Path:
    """The example laid out: psa1 and psa2 generated, ws hand-written (manual)."""
    file = project.parent / "substations" / "gis01" / "substation.yaml"
    text = file.read_text("utf-8")
    file.write_text(text[: text.index("\nloose_material:") + 1], "utf-8")  # fed from psa3
    ok(app.generate_panels(str(project), "gis01"))
    return project


def ok(envelope: dict[str, object]) -> Any:
    assert envelope["ok"] is True, envelope
    json.dumps(envelope)
    return envelope["data"]


def test_a_generated_panel_page_gives_its_header_facts(app: api.Api, generated: Path) -> None:
    page = ok(app.panel_page(str(generated), "gis01", "psa2"))

    assert page["reason"] is None
    head = page["panel"]
    assert (head["id"], head["number"], head["side"], head["pair"]) == ("psa2", 2, "B", 1)
    assert head["cabinet_number"] == "861-GIS01-PSA-0002"
    assert head["cabinet_name"] == "PSA Cabinet - 002"
    assert (head["kind"], head["generated"], head["manual"]) == ("network", True, False)
    assert head["file"].endswith("psa2.yaml")
    assert page["yaml"].startswith("#") or "psa2" in page["yaml"]


def test_enclosure_document_and_register_come_with_the_page(app: api.Api, generated: Path) -> None:
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))

    assert page["enclosure"]["make"] == "Rawabi"
    assert page["enclosure"]["h_mm"] == 2100
    assert page["document"] == "gis01-bom"
    assert "gis01-bom" in [d["key"] for d in page["documents"]]


def test_options_of_a_generated_panel_say_which_are_its_own(app: api.Api, generated: Path) -> None:
    ok(app.set_panel_option(str(generated), "gis01", "aux_socket_a", 10, 2))

    options = {o["key"]: o for o in ok(app.panel_page(str(generated), "gis01", "psa2"))["options"]}
    assert (options["aux_socket_a"]["value"], options["aux_socket_a"]["own"]) == (10, True)
    assert options["smoke_detector"]["own"] is False
    first = {o["key"]: o for o in ok(app.panel_page(str(generated), "gis01", "psa1"))["options"]}
    assert first["aux_socket_a"]["own"] is False


def test_enclosure_scope_own_and_shared(app: api.Api, generated: Path) -> None:
    # Plan M50: a generated panel may take its own enclosure and kind; the page says which.
    page = ok(app.panel_page(str(generated), "gis01", "psa2"))
    assert page["shared"] == {
        "enclosure": page["enclosure"],
        "kind": "network",
        "own_enclosure": False,
        "own_kind": False,
    }
    narrow = page["enclosure"] | {"w_mm": 600, "cable_entry": "bottom"}
    assert ok(app.set_enclosure(str(generated), "gis01", narrow, 2))["written"]
    path: list[str | int] = ["generated_panels", "kind_by_panel", 2]
    ok(app.set_substation_field(str(generated), "gis01", path, "control"))

    page = ok(app.panel_page(str(generated), "gis01", "psa2"))
    assert (page["enclosure"]["w_mm"], page["shared"]["enclosure"]["w_mm"]) == (600, 800)
    assert (page["panel"]["kind"], page["shared"]["kind"]) == ("control", "network")
    assert page["shared"]["own_enclosure"] is page["shared"]["own_kind"] is True
    first = ok(app.panel_page(str(generated), "gis01", "psa1"))
    assert (first["enclosure"]["w_mm"], first["panel"]["kind"]) == (800, "network")
    assert ok(app.panel_page(str(generated), "gis01", "ws"))["shared"] is None

    ok(app.set_substation_field(str(generated), "gis01", path, None))
    ok(
        app.set_substation_field(
            str(generated), "gis01", ["generated_panels", "enclosure_by_panel", 2], None
        )
    )
    page = ok(app.panel_page(str(generated), "gis01", "psa2"))
    assert page["shared"]["own_enclosure"] is page["shared"]["own_kind"] is False


def test_devices_of_a_generated_panel_say_where_they_came_from(
    app: api.Api, generated: Path
) -> None:
    pin = {"device": "gps", "panel": 1, "unit": None, "side": None, "position": None, "top_u": None}
    ok(app.set_layout_overrides(str(generated), "gis01", [pin]))

    devices = ok(app.panel_page(str(generated), "gis01", "psa1"))["devices"]
    origin = {d["device"]: d["origin"] for d in devices}
    assert origin["gps"] == "pinned"
    assert origin["l2"] == "layout"
    assert {"part_id", "label", "role", "side", "n", "height_u"} <= set(devices[0])


def test_port_plans_are_editable_except_for_the_sized_switches(
    app: api.Api, generated: Path
) -> None:
    ports = {p["device"]: p for p in ok(app.panel_page(str(generated), "gis01", "psa2"))["ports"]}

    assert ports["l2"]["editable"] is False
    assert ports["l1"]["editable"] is False
    assert ports["l2"]["used"]["uplinks_l3"] == [
        {"count": 2, "speed": "1G", "media": "SM", "spare": 0}
    ]
    rtac = ports["rtac"]
    assert rtac["editable"] is True
    assert rtac["equipment"] == 7  # its index in substation.yaml equipment
    assert rtac["own"]["serial_ports"] == 6
    assert ports["gw"]["own"] is None
    assert rtac["l2"] == {"ports": 2, "speed": "1G", "media": "MM"}


def test_port_plans_show_the_engine_result_lines(app: api.Api, generated: Path) -> None:
    ports = {p["device"]: p for p in ok(app.panel_page(str(generated), "gis01", "psa1"))["ports"]}

    sfps = {(line["part_id"], line["qty"]) for line in ports["l2"]["lines"]}
    assert ("SFP-1G-LX-SM", "2") in sfps
    assert ("SFP-1G-SX-MM", "7") in sfps
    assert [line["part_id"] for line in ports["ext-fw"]["lines"]] == ["FR-TRAN-SX"]
    assert ports["gw"]["lines"] == []


def test_an_engine_error_still_gives_the_panel_and_says_why(app: api.Api, generated: Path) -> None:
    ok(app.set_panel_option(str(generated), "gis01", "aux_socket_a", 16, 2))

    page = ok(app.panel_page(str(generated), "gis01", "psa2"))
    assert page["panel"]["id"] == "psa2"
    assert "aux_socket_a is 16 A" in page["engine_error"]
    assert all(p["lines"] == [] for p in page["ports"])


def test_a_hand_written_panel_page_lists_its_file_devices(app: api.Api, generated: Path) -> None:
    page = ok(app.panel_page(str(generated), "gis01", "ws"))

    head = page["panel"]
    assert (head["generated"], head["manual"], head["number"]) == (False, True, None)
    assert head["kind"] == "console"
    assert [d["part_id"] for d in page["devices"]] == ["SEL-3355", "NAP-F23", "KEYTEK-KBM"]
    assert page["ports"] == []


def test_a_substation_with_errors_gives_the_problems_and_no_panel(
    app: api.Api, project: Path
) -> None:
    file = project.parent / "substations" / "gis01" / "substation.yaml"
    file.write_text(file.read_text("utf-8").replace("part_id: SEL-2488", "part_id: NOPE"), "utf-8")

    page = ok(app.panel_page(str(project), "gis01", "psa1"))
    assert page["panel"] is None
    assert page["reason"]
    assert any("NOPE" in p["message"] for p in page["problems"])


def test_a_panel_that_is_not_there_is_refused(app: api.Api, generated: Path) -> None:
    envelope = app.panel_page(str(generated), "gis01", "psa9")
    assert envelope["ok"] is False
    assert "psa9" in envelope["error"]["message"]  # type: ignore[index]


def test_an_unknown_part_names_the_installed_library_not_its_file(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    """APP-7: "not in psa-devices x.y.z" when the project uses the installed library."""
    package = tmp_path / "lib.bomlib"
    library = read_yaml(project).data["library"]
    pack(EXAMPLES / "library.yaml", package, name=library["name"], version=library["version"])
    LibraryStore(tmp_path / "libraries").import_package(package)
    text = project.read_text("utf-8")
    project.write_text(text.replace("  file: library.yaml\n", "", 1), "utf-8")
    file = project.parent / "substations" / "gis01" / "substation.yaml"
    file.write_text(file.read_text("utf-8").replace("part_id: SEL-2488", "part_id: NOPE"), "utf-8")

    problems = ok(app.panel_page(str(project), "gis01", "psa1"))["problems"]
    [message] = [p["message"] for p in problems if "NOPE" in p["message"]]
    assert message == f"unknown part_id 'NOPE' (not in {library['name']} {library['version']})"


def test_a_generated_panel_page_gives_the_shared_numbering_patterns(
    app: api.Api, generated: Path
) -> None:
    """ALI-5/ALI-13: the generated-panel template is edited in the app, not only in YAML."""
    page = ok(app.panel_page(str(generated), "gis01", "psa2"))
    assert page["template"] == {
        "cabinet_name": "PSA Cabinet - {n:03d}",
        "cabinet_number": "861-GIS01-PSA-{n:04d}",
        "tag_prefix": "PSA{n}",
        "sheet_name": "{n}",
    }
    path = ["generated_panels", "cabinet_number"]
    ok(app.set_substation_field(str(generated), "gis01", path, "861-GIS01-XYZ-{n:04d}"))
    page = ok(app.panel_page(str(generated), "gis01", "psa2"))
    assert page["panel"]["cabinet_number"] == "861-GIS01-XYZ-0002"
    assert ok(app.panel_page(str(generated), "gis01", "ws"))["template"] is None


def test_an_edited_numbering_pattern_drops_its_assumed_mark(app: api.Api, generated: Path) -> None:
    """Pre-release finding 6: an edit is a confirmation, as for a project.yaml field."""
    file = generated.parent / "substations" / "gis01" / "substation.yaml"
    text = file.read_text("utf-8")
    old = 'cabinet_number: "861-GIS01-PSA-{n:04d}"'
    file.write_text(text.replace(old, f"{old}  # ASSUMED"), "utf-8")

    path = ["generated_panels", "cabinet_number"]
    ok(app.set_substation_field(str(generated), "gis01", path, "861-GIS01-XYZ-{n:04d}"))
    line = next(x for x in file.read_text("utf-8").splitlines() if "cabinet_number" in x)
    assert line.strip() == 'cabinet_number: "861-GIS01-XYZ-{n:04d}"'


def test_hand_written_rows_carry_the_alarm_toggle_and_its_library_default(
    app: api.Api, generated: Path
) -> None:
    """Plan M58: a row with a branch MCB may turn the alarm on its trip on or off."""
    path: list[str | int] = ["devices", 0, "alarm_on_branch_mcb"]
    ok(app.set_panel_field(str(generated), "gis01", "ws", path, True))
    devices = ok(app.panel_page(str(generated), "gis01", "ws"))["devices"]

    server, monitor, keyboard = devices
    assert (server["branch_mcb"], server["alarm_default"], server["alarm_on_branch_mcb"]) == (
        True,
        False,
        True,
    )
    assert monitor["branch_mcb"] is False  # single-fed, through a QCOD
    assert "alarm_on_branch_mcb" not in keyboard


def test_the_page_lists_the_busbar_catalogue(app: api.Api, generated: Path) -> None:
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    keys = [b["key"] for b in page["busbars"]]
    assert {"ac_safety_ground", "instrument_ground"} <= set(keys)


def test_hand_written_rows_carry_their_tags_and_a_duplicate_tag(
    app: api.Api, generated: Path
) -> None:
    """Plan M59 on the panel editor: tag, type code and first number on hand-written rows,
    with the generated tags as placeholders and the duplicate-tag check inline."""
    server = ok(app.panel_page(str(generated), "gis01", "ws"))["devices"][0]
    assert server["duplicate"] is None
    [tag] = server["tags"]

    path: list[str | int] = ["devices", 1, "tag"]
    ok(app.set_panel_field(str(generated), "gis01", "ws", path, tag))
    devices = ok(app.panel_page(str(generated), "gis01", "ws"))["devices"]
    assert devices[1]["tag"] == tag
    assert devices[0]["duplicate"].startswith(f"{tag}: 2 device units share this tag")


def test_notes_and_misc_items_round_trip_on_a_generated_panel(
    app: api.Api, generated: Path
) -> None:
    # Plan M70: a generated panel's notes are its own (notes_by_panel); misc rows are options.
    notes: list[str | int] = ["generated_panels", "notes_by_panel", 2]
    ok(app.set_substation_field(str(generated), "gis01", notes, "Glass door\nAsk the client"))
    misc: list[str | int] = ["generated_panels", "options_by_panel", 2, "misc_items"]
    ok(app.set_substation_field(str(generated), "gis01", misc, ["Miscellaneous: cable ties"]))

    page = ok(app.panel_page(str(generated), "gis01", "psa2"))
    assert page["panel"]["notes"] == "Glass door\nAsk the client"
    options = {o["key"]: o for o in page["options"]}
    assert options["misc_items"]["value"] == ["Miscellaneous: cable ties"]
    assert ok(app.panel_page(str(generated), "gis01", "psa1"))["panel"]["notes"] is None


def test_notes_round_trip_on_a_hand_written_panel(app: api.Api, project: Path) -> None:
    ok(app.set_panel_field(str(project), "gis01", "ws", ["notes"], "Console desk by others"))
    assert ok(app.panel_page(str(project), "gis01", "ws"))["panel"]["notes"] == (
        "Console desk by others"
    )


# Plan M89, Ali's v0.5.0 point 5: Panels > Ports offers a port allocation only to a device
# that can be on the network (``io.parts_edit.has_l2_link``) or has a port plan written.
HWIO = "  - { id: hwio, part_id: SEL-2240, role: other }  # Axion I/O, no L2 link\n"
DESK = """  - { id: mon, part_id: NAP-F23, role: other }
  - { id: kbm, part_id: KEYTEK-KBM, role: other }
"""


@pytest.fixture
def desk(app: api.Api, project: Path) -> Path:
    """The example laid out with a monitor and a keyboard row; both land on psa2."""
    file = project.parent / "substations" / "gis01" / "substation.yaml"
    text = file.read_text("utf-8").replace(HWIO, HWIO + DESK, 1)
    file.write_text(text[: text.index("\nloose_material:") + 1], "utf-8")  # fed from psa3
    ok(app.generate_panels(str(project), "gis01"))
    return project


def ports_of(app: api.Api, project: Path, panel_id: str) -> dict[str, Any]:
    return {p["device"]: p for p in ok(app.panel_page(str(project), "gis01", panel_id))["ports"]}


def test_m89_a_monitor_on_the_ports_tab_is_not_offered_an_allocation(
    app: api.Api, desk: Path
) -> None:
    """Ali: "Monitors and KVMs are showing SFPs that shouldn't be there"."""
    ports = ports_of(app, desk, "psa2")

    for device in ("mon", "kbm"):
        assert ports[device]["offered"] is False
        assert ports[device]["l2"] is None  # no link, not "0 x 1G MM"
        assert ports[device]["own"] is None


def test_m89_the_patch_panel_is_not_offered_an_allocation(app: api.Api, desk: Path) -> None:
    """The rule gives the patch panel no link to the L2 switch."""
    assert ports_of(app, desk, "psa1")["fopp"]["offered"] is False


def test_m89_a_device_with_a_written_port_plan_keeps_its_table(app: api.Api, desk: Path) -> None:
    """Written data is never hidden, whatever the device's category."""
    plan = {"uplinks_l3": [], "uplinks": [], "downlinks": [], "serial_ports": 1}
    assert ok(app.set_port_plan(str(desk), "gis01", "mon", plan))["written"]

    monitor = ports_of(app, desk, "psa2")["mon"]
    assert monitor["offered"] is True
    assert monitor["own"]["serial_ports"] == 1
    assert monitor["l2"] is None


def test_m89_a_networked_device_is_still_offered_an_allocation(app: api.Api, desk: Path) -> None:
    ports = ports_of(app, desk, "psa2")

    assert ports["rtac"]["offered"] is True
    assert ports["rtac"]["l2"] == {"ports": 2, "speed": "1G", "media": "MM"}
    assert ports["gw"]["offered"] is True
    # Q78 (a): the I/O chassis and the EXT switch may be linked; the example links neither
    hwio = ports_of(app, desk, "psa1")["hwio"]
    assert (hwio["offered"], hwio["l2"]) == (True, {"ports": 0, "speed": "1G", "media": "MM"})
    assert ports["ext-esw"]["offered"] is True


def test_m89_the_sized_switches_keep_their_generated_plans(app: api.Api, desk: Path) -> None:
    ports = ports_of(app, desk, "psa1")

    for device in ("l1", "l2"):
        assert ports[device]["editable"] is False
        assert ports[device]["used"] is not None
    sfps = {(line["part_id"], line["qty"]) for line in ports["l2"]["lines"]}
    assert ("SFP-1G-LX-SM", "2") in sfps


# Plan M96: each generated row reads its own port plan, so two rows of one part in a panel
# show their own plans and the lines the engine made of each.
def _layout_with(app: api.Api, project: Path, old: str, new: str) -> Path:
    file = project.parent / "substations" / "gis01" / "substation.yaml"
    text = file.read_text("utf-8")
    assert old in text
    text = text.replace(old, new, 1)
    file.write_text(text[: text.index("\nloose_material:") + 1], "utf-8")  # fed from psa3
    ok(app.generate_panels(str(project), "gis01"))
    return project


def test_r3_two_rows_of_one_part_each_show_their_own_port_plan(app: api.Api, project: Path) -> None:
    """The L1 switch part on the L2 row: psa1 has two rows of RST2228-L1-24MM."""
    old, new = "{ id: l2, part_id: RST2228-L2,", "{ id: l2, part_id: RST2228-L1-24MM,"
    ports = ports_of(app, _layout_with(app, project, old, new), "psa1")

    l2, l1 = ports["l2"], ports["l1"]
    assert l2["part_id"] == l1["part_id"] == "RST2228-L1-24MM"
    assert l2["used"]["uplinks_l3"] == [{"count": 2, "speed": "1G", "media": "SM", "spare": 0}]
    assert l2["used"]["uplinks"] == []
    assert l1["used"]["uplinks_l3"] == []
    assert l1["used"]["uplinks"] == [{"count": 6, "speed": "1G", "media": "MM", "spare": 3}]
    assert ("SFP-1G-LX-SM", "2") in {(x["part_id"], x["qty"]) for x in l2["lines"]}
    assert "SFP-1G-LX-SM" not in {x["part_id"] for x in l1["lines"]}


def test_r3_editing_a_row_that_shares_its_part_writes_its_own_entry(
    app: api.Api, project: Path
) -> None:
    """The gateway on the RTAC part: psa2 has two other rows of SEL-3555-RTAC."""
    old, new = "    part_id: SEL-3555-GW\n", "    part_id: SEL-3555-RTAC\n"
    generated = _layout_with(app, project, old, new)
    plan = {"uplinks_l3": [], "uplinks": [], "downlinks": [], "serial_ports": 2}
    assert ok(app.set_port_plan(str(generated), "gis01", "gw", plan))["written"]

    ports = ports_of(app, generated, "psa2")
    gw, rtac = ports["gw"], ports["rtac"]
    assert (gw["own"]["serial_ports"], rtac["own"]["serial_ports"]) == (2, 6)
    assert (gw["used"]["serial_ports"], rtac["used"]["serial_ports"]) == (2, 6)


def test_r3_a_unit_moved_to_the_other_sides_panel_shows_its_rows_own_plan(
    app: api.Api, generated: Path
) -> None:
    """L1 B unit 1 moved into psa1: two L1 rows there, each with its own uplinks."""
    move = {"device": "l1", "panel": 1, "unit": 1, "side": "b", "position": None, "top_u": None}
    ok(app.set_layout_overrides(str(generated), "gis01", [move]))

    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    l1 = [p["used"]["uplinks"] for p in page["ports"] if p["device"] == "l1"]
    assert l1 == [
        [{"count": 6, "speed": "1G", "media": "MM", "spare": 3}],
        [{"count": 2, "speed": "1G", "media": "MM", "spare": 3}],
    ]


def test_r3_each_ports_entry_names_its_rows_bom_tag(app: api.Api, generated: Path) -> None:
    """Plan Q97 (a): the section heading tells two rows of one device apart by their tag."""
    move = {"device": "l1", "panel": 1, "unit": 1, "side": "b", "position": None, "top_u": None}
    ok(app.set_layout_overrides(str(generated), "gis01", [move]))

    ports = ok(app.panel_page(str(generated), "gis01", "psa1"))["ports"]
    assert [p["tag"] for p in ports if p["device"] == "l2"] == ["PSA1-L2-ESW-A01"]
    assert [p["tag"] for p in ports if p["device"] == "l1"] == [
        "PSA1-L1-ESW-A11 to A13",
        "PSA1-L1-ESW-B11",
    ]
