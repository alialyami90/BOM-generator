"""The panel editor's page (plan M32a; the M32 design brief in docs/superpowers/specs).

``panel_page`` gives one panel: its header facts, enclosure, document, options, devices
with where they came from, the port plans and what the engine made of them, and its YAML.
"""

import json
import re
import shutil
import subprocess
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
    assert "Auxiliary socket is 16 A" in page["detail"]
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
    assert message == (
        f'"NOPE" is not in {library["name"]} {library["version"]}. Pick another part.'
    )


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
    ports = {**ports_of(app, desk, "psa1"), **ports_of(app, desk, "psa2")}

    assert {"mon", "kbm"}.isdisjoint(ports)  # M94: on the desk, in no generated panel


def test_m89_the_patch_panel_is_not_offered_an_allocation(app: api.Api, desk: Path) -> None:
    """The rule gives the patch panel no link to the L2 switch."""
    assert ports_of(app, desk, "psa1")["fopp"]["offered"] is False


def test_m89_a_device_with_a_written_port_plan_keeps_its_table(app: api.Api, desk: Path) -> None:
    """Written data is never hidden, whatever the device's category."""
    plan = {"uplinks_l3": [], "uplinks": [], "downlinks": [], "serial_ports": 1}
    assert ok(app.set_port_plan(str(desk), "gis01", "fopp", plan))["written"]

    fopp = ports_of(app, desk, "psa1")["fopp"]
    assert fopp["offered"] is True
    assert fopp["own"]["serial_ports"] == 1
    assert fopp["l2"] is None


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


# -- M131: the panel editor in the engineer's words (docs/ui/polish-v07.md) --

UI = Path(__file__).parents[3] / "src" / "bomgen" / "app" / "ui"


def _editor_run(pages: dict[str, Any], steps: str, tmp_path: Path) -> Any:
    """Draws the panel editor in node on ``pages`` (``panel_page`` replies by panel id), with
    ui.js's own components. ``steps`` is the body of an async function: ``await view(id, tab)``
    draws a tab once the panel has loaded, ``said`` holds the toasts and dialogs, ``forms`` the
    two draft forms (generated, hand-written), ``replies[name]`` what another bridge call
    answers, ``await tick()`` lets the replies land; it ends with ``out(value)``."""
    node = shutil.which("node")
    if node is None:
        pytest.skip("node is not installed")
    ui = (UI / "ui.js").read_text(encoding="utf-8")
    start = ui.index("  const esc = (v)")
    parts = ui[start : ui.index("\n", start)]
    parts += "\n" + ui[ui.index("  const badge = (kind") : ui.index("  /* Import reviews")]
    script = tmp_path / "panel-editor.js"
    script.write_text(
        "const document = { addEventListener: () => {}, getElementById: () => null,\n"
        "  querySelector: () => null, querySelectorAll: () => [] };\n"
        'const icon = (n) => `<svg data-icon="${n}"></svg>`;\n'
        f"{parts}\n"
        "const said = [], forms = [], replies = {}, calls = [], fields = {};\n"
        "const route = { a: 'panels', c: '' };\n"
        "const S = { project: { file: 'p.yaml' }, sub: 'gis01', tab: {}, dirty: false };\n"
        "const draftForm = (o) => { const D = { draft: {}, errors: {},\n"
        "  err: (k) => D.errors[k] || '', mark: (k, h) => h,\n"
        "  shown: (k) => (k in D.draft ? D.draft[k] : o.saved(k)),\n"
        "  dirty: () => Object.keys(D.draft).length > 0, bar: () => '', reset: () => {},\n"
        "  set: (k, v) => { D.draft[k] = v; }, apply: () => {} }; forms.push(D); return D; };\n"
        "const ACTIONS = {};\n"
        "const App = { esc, S, ACTIONS, badge, banner, tabs, field, input, select, pageHead,\n"
        "  derived, draftForm, toast: (t) => said.push(['toast', t]),\n"
        "  dialog: (d) => said.push(['dialog', d.title, d.body]), closeDialog: () => {},\n"
        "  onDiskChange: () => {}, sub: { resets: [], reload: () => {} },\n"
        "  network: { reload: () => {} }, devicePreview: { reload: () => {}, select: () => {} },\n"
        "  route: () => route, render: () => {}, fixButtons: () => '', fix: () => {},\n"
        "  go: () => {}, curSub: () => null, allParts: () => Promise.resolve([]),\n"
        "  substationParts: () => Promise.resolve([]),\n"
        "  partField: (id, cfg) => { fields[id] = cfg;\n"
        '    return `<button class="select partfield" id="${id}">${cfg.label}</button>`; },\n'
        "  openPartPicker: (id) => said.push(['picker', id]) };\n"
        f"const pages = {json.dumps(pages)};\n"
        "const Bridge = { call: (name, ...a) => { calls.push([name, ...a]);\n"
        "  return Promise.resolve(name === 'panel_page' ? pages[a[2]] : replies[name]); } };\n"
        f"{(UI / 'screens-panel-editor.js').read_text(encoding='utf-8')}\n"
        "const tick = () => new Promise((r) => setTimeout(r, 0));\n"
        "const view = async (id, tab = '') => { route.c = tab; App.panelEditor(id);\n"
        "  await tick(); return App.panelEditor(id); };\n"
        "const out = (v) => process.stdout.write(JSON.stringify(v), () => process.exit(0));\n"
        f"(async () => {{\n{steps}\n}})();\n",
        encoding="utf-8",
    )
    run = subprocess.run([node, str(script)], capture_output=True, encoding="utf-8", check=True)
    return json.loads(run.stdout)


@pytest.fixture
def hand_pages(app: api.Api, project: Path) -> dict[str, Any]:
    """The example's panels as the editor reads them: psa1 and ws hand-written, psa2 its mirror."""
    return {i: ok(app.panel_page(str(project), "gis01", i)) for i in ("psa1", "psa2", "ws")}


def test_m131_while_it_loads_the_page_reads_reading_the_panel_with_no_title(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.42: before the page arrives the panel's name is not known, and its id is
    no title."""
    html = _editor_run(hand_pages, "out(App.panelEditor('psa1'));", tmp_path)

    assert '<h1></h1><p class="lede">Reading the panel…</p>' in html
    assert "psa1" not in html


def test_m131_a_mirror_names_the_panel_it_mirrors(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.42: the page gives the mirrored panel's name; its id is only the link."""
    assert hand_pages["psa2"]["panel"]["mirror_name"] == "PSA Cabinet - 001"

    html = _editor_run(hand_pages, "out(await view('psa2'));", tmp_path)

    assert "<b>Mirror of PSA Cabinet - 001.</b>" in html
    assert "Change them on PSA Cabinet - 001." in html
    # M189: its options are its own to set
    assert "a value you set on Options or Terminals is kept for this panel only." in html
    assert 'href="#/panels/psa1">Open PSA Cabinet - 001</a>' in html
    assert "psa1" not in html.replace('href="#/panels/psa1"', "")


def test_m131_unsaved_changes_on_another_panel_name_that_panel(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.42: the open draft keeps its panel's name for the warning on another."""
    steps = (
        "await view('psa1', 'enclosure');\n"
        "forms[1].draft['c.cabinet_name'] = 'PSA 1';\n"
        "out(await view('ws', 'enclosure'));"
    )
    html = _editor_run(hand_pages, steps, tmp_path)

    assert "<b>Unsaved changes on PSA Cabinet - 001.</b>" in html
    assert 'href="#/panels/psa1">Open PSA Cabinet - 001</a>' in html


def test_m131_the_reason_dialog_names_the_panel_and_the_field_by_its_label(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.41: "PSA Cabinet - 001 · Main MCB rating", not the override's
    subject; a strip's reason names "Terminal strip <code>"."""
    page = hand_pages["psa1"]
    page["override_reasons"] = {"main_mcb": "Client feeds it at 16 A", "terminals.XIP": "Spare"}
    overrides = next(o for o in page["options"] if o["key"] == "terminal_overrides")
    overrides |= {"own": True, "value": {"XIP": 2}}
    steps = (
        "const opened = (html, subject) => {\n"
        '  const at = html.indexOf(`data-action="pe-reason" data-subject="${subject}"`);\n'
        "  const tag = html.slice(at, html.indexOf('>', at));\n"
        '  const dataset = Object.fromEntries([...tag.matchAll(/data-(\\w+)="([^"]*)"/g)]\n'
        "    .map((m) => [m[1], m[2]]));\n"
        "  ACTIONS['pe-reason']({ dataset }); return said[said.length - 1][2]; };\n"
        "out([opened(await view('psa1', 'options'), 'main_mcb'),\n"
        "  opened(await view('psa1', 'terminals'), 'terminals.XIP')]);"
    )
    main, strip = _editor_run({"psa1": page}, steps, tmp_path)

    assert main.startswith('<div class="form"><p>PSA Cabinet - 001 · Main MCB rating</p>')
    assert strip.startswith('<div class="form"><p>PSA Cabinet - 001 · Terminal strip XIP</p>')


def test_m131_hand_written_devices_lead_with_make_and_model(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.43 and L1.3: the label leads and the part id is the muted line under it;
    the buttons and toasts say the label; the row delete is the muted row-delete button."""
    replies = json.dumps({"set_panel_field": hand_pages["psa1"]})
    steps = (
        f"Object.assign(replies, {replies});\n"
        "const html = await view('psa1', 'devices');\n"
        "ACTIONS['ph-dev-remove']({ dataset: { i: '1' } });\n"
        "ACTIONS['ph-dev-move']({ dataset: { i: '3', by: '-1' } });\n"
        "document.getElementById = () => ({ value: 'SEL-2488' });\n"
        "ACTIONS['ph-dev-add-do']();\n"
        "await tick();\n"
        "out([html, said.map((x) => x[1])]);"
    )
    html, toasts = _editor_run(hand_pages, steps, tmp_path)

    assert (
        '<td>Siemens RST-2228<span class="cell-sub"><span class="mono">RST2228-L2</span></span>'
    ) in html
    assert 'aria-label="Move Siemens RST-2228 up"' in html
    assert 'for="ph-d.1.qty">Quantity of Siemens RST-2228</label>' in html
    assert 'class="btn btn--ghost btn--icon btn--sm btn--del" data-action="ph-dev-remove"' in html
    assert re.search(r'aria-label="Remove Siemens RST-2228" (disabled|>)', html)
    assert sorted(toasts) == sorted(
        ["Removed Siemens RST-2228", "Moved SEL SEL-2730M up", "Added SEL SEL-2488"]
    )


def test_m131_a_mirrors_devices_lead_with_make_and_model(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.43: the read-only devices table of a mirror."""
    html = _editor_run(hand_pages, "out(await view('psa2', 'devices'));", tmp_path)

    assert '<td>Hubbell FEUR96LCSM<span class="cell-sub"><span class="mono">FOPP-96SM' in html


def test_m131_generated_devices_and_port_plans_lead_with_make_and_model(
    app: api.Api, generated: Path, tmp_path: Path
) -> None:
    """polish-v07 N11.43, N17.6 and L1.3: the Part column and a sized switch's heading give
    make and model with the id under it or not at all, an engine line leads with its part's
    make and model, the serial ports read "Default 0" and an allocation's delete is the muted
    row-delete button."""
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    l2 = next(p for p in page["ports"] if p["device"] == "l2")
    assert l2["label"] == "Siemens RST-2228"
    assert all(x["label"] and x["label"] != x["part_id"] for x in l2["lines"])
    steps = "out([await view('psa1', 'devices'), await view('psa1', 'ports')]);"
    devices, ports = _editor_run({"psa1": page}, steps, tmp_path)

    assert (
        '<td>Siemens RST-2228<span class="cell-sub"><span class="mono">RST2228-L2</span></span>'
    ) in devices
    at = ports.index("<h3>L2 switch")
    head = ports[at : ports.index("</h3>", at)]
    assert "Siemens RST-2228" in head
    assert "RST2228-L2" not in head
    line = l2["lines"][0]
    assert f"{line['qty']} \N{MULTIPLICATION SIGN} {line['label']}</span>" in ports
    assert 'placeholder="Default 0"' in ports
    assert 'class="btn btn--ghost btn--icon btn--sm btn--del" data-action="pe-alloc-remove"' in (
        ports
    )


def test_m131_a_mirrors_tabs_read_the_labels_of_the_editable_tabs(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.44: a mirror's enclosure, options and document as labels and values, the
    way the editable tabs name them: no keys, no JSON, no register key. Since M189 its
    options are read so only while another panel has unsaved changes."""
    steps = (
        "const enclosure = await view('psa2', 'enclosure');\n"
        "await view('psa1', 'enclosure');\n"
        "forms[1].draft['c.cabinet_name'] = 'PSA 1';  /* unsaved on another panel */\n"
        "const options = await view('psa2', 'options');\n"
        "delete forms[1].draft['c.cabinet_name'];\n"
        "out([enclosure, options, await view('psa2', 'document')]);"
    )
    enclosure, options, document = _editor_run(hand_pages, steps, tmp_path)

    for label, value in (
        ("Make", "Rawabi"),
        ("Height", "2100 mm"),
        ("Base frame height", "100 mm"),
        ("Cable entry", "Top"),
    ):
        assert f"<dt>{label}</dt><dd>{value}</dd>" in enclosure
    for label, value in (
        ("Main MCB rating", "16 A"),
        ("DC spare rating", "2 A, automatic"),
        ("Ventilation", "Automatic (from the heat calculation)"),
        ("Auxiliary socket", "10 A"),
        ("DC spare branches per feed", "3"),
        ("Grounding busbars", "AC SAFETY POWER-GROUND, INSTRUMENT-GROUND"),
        ("Heater", "No"),
        ("Miscellaneous rows", "None"),
    ):
        assert f"<dt>{label}</dt><dd>{value}</dd>" in options
    assert "<dt>Register document</dt><dd>VD-EL0009-861GISPSA-001</dd>" in document
    for text in (enclosure, options, document):
        assert "_mm" not in text
        assert "{" not in text
        assert "gis01-bom" not in text
        assert "main_mcb" not in text


def test_m131_deleting_a_panel_names_it_and_its_in_use_list_has_no_location(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.45: the dialog names the panel, not its file; the writer's sentences stand
    without their list path; the register select reads the document's number."""
    refusal = {
        "written": False,
        "issues": [
            {"location": "loose_material.items[0].fed_from", "message": "Loose material uses it."}
        ],
    }
    steps = (
        f"replies.delete_panel = {json.dumps(refusal)};\n"
        "const doc = await view('ws', 'document');\n"
        "ACTIONS['pe-delete'](); ACTIONS['pe-delete-go'](); await tick();\n"
        "out([doc, said.map((x) => x[2])]);"
    )
    doc, (asked, refused) = _editor_run(hand_pages, steps, tmp_path)

    assert asked == "<p>This deletes WS Console and its sheet in the workbook. You can undo it.</p>"
    assert "<li>Loose material uses it.</li>" in refused
    assert "loose_material" not in refused
    assert '<option value="gis01-bom" selected>VD-EL0009-861GISPSA-001</option>' in doc


def test_m131_stand_ins_say_automatic_default_and_shared_in_words(
    app: api.Api, hand_pages: dict[str, Any], generated: Path, tmp_path: Path
) -> None:
    """polish-v07 N17.6: a placeholder is a word and a value, never bare data or "Auto"."""
    steps = "out([await view('psa1', 'devices'), await view('psa1', 'options')]);"
    devices, options = _editor_run(hand_pages, steps, tmp_path)

    assert 'placeholder="Automatic"' in devices  # HWIO
    assert 'placeholder="Automatic: PSA1-L2-ESW-A01"' in devices  # the tag the engine gives
    assert 'placeholder="Auto"' not in devices
    assert 'placeholder="Default 1"' in options  # AC spare branches, and the kit's counts
    assert 'placeholder="Default:' not in options
    assert 'placeholder="Spec:' not in options

    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    steps = "S.optScope = 'own'; out(await view('psa1', 'options'));"
    shared = _editor_run({"psa1": page}, steps, tmp_path)
    assert 'placeholder="Shared 1"' in shared
    assert 'placeholder="Shared:' not in shared


# -- M142: the panel editor's follow-ups to M133 (docs/ui/polish-v07.md) --


def test_n11_41_the_page_carries_each_override_items_label_and_panel_name(
    hand_pages: dict[str, Any],
) -> None:
    """polish-v07 N11.41: the words Checks and Build print for an override of this panel."""
    assert hand_pages["psa1"]["overrides"]["main_mcb"] == {
        "label": "Main MCB rating",
        "panel_name": "PSA Cabinet - 001",
    }


def test_n11_41_the_reason_dialog_names_its_item_from_the_engines_label(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 N11.41: the dialog's line is the item's ``panel_name · label``, not the
    button's; with no item yet (a strip with no override) the button's label stays."""
    page = hand_pages["psa1"]
    page["override_reasons"] = {"main_mcb": "Client feeds it at 16 A", "terminals.XIP": "Spare"}
    page["overrides"]["main_mcb"] = {"label": "Main MCB (engine)", "panel_name": "PSA one"}
    overrides = next(o for o in page["options"] if o["key"] == "terminal_overrides")
    overrides |= {"own": True, "value": {"XIP": 2}}
    steps = (
        "const opened = (html, subject) => {\n"
        '  const at = html.indexOf(`data-action="pe-reason" data-subject="${subject}"`);\n'
        "  const tag = html.slice(at, html.indexOf('>', at));\n"
        '  const dataset = Object.fromEntries([...tag.matchAll(/data-(\\w+)="([^"]*)"/g)]\n'
        "    .map((m) => [m[1], m[2]]));\n"
        "  ACTIONS['pe-reason']({ dataset }); return said[said.length - 1][2]; };\n"
        "out([opened(await view('psa1', 'options'), 'main_mcb'),\n"
        "  opened(await view('psa1', 'terminals'), 'terminals.XIP')]);"
    )
    main, strip = _editor_run({"psa1": page}, steps, tmp_path)

    assert main.startswith('<div class="form"><p>PSA one · Main MCB (engine)</p>')
    assert strip.startswith('<div class="form"><p>PSA Cabinet - 001 · Terminal strip XIP</p>')


def test_l1_12_the_hand_written_banner_links_to_the_board(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """polish-v07 L1.12: "Hand-written panels" is a link to the board, where it is explained
    once; the panel editor does not explain it again."""
    html = _editor_run(hand_pages, "out(await view('ws'));", tmp_path)

    assert (
        '<b><a href="#/panels">Hand-written panels</a>.</b> Everything on this panel is yours to '
        "set here."
    ) in html
    assert "The layout does not touch it" not in html


# -- M147: a generated panel's devices take the name every other screen uses --


def _m147_preview_names(app: api.Api, project: Path, panel_id: str) -> dict[Any, str]:
    """Panel layout's name of each unit of ``panel_id``, by device, number and side."""
    preview = ok(app.device_preview(str(project), "gis01"))
    panel = next(p for p in preview["panels"] if p["panel_id"] == panel_id)
    return {(u["device"], u["n"], u["side"]): u["name"] for u in panel["units"]}


def test_m147_a_generated_panels_devices_are_named_as_parts_and_panel_layout_name_them(
    app: api.Api, generated: Path
) -> None:
    """docs/ui/components.md "Names of rows": a unit by its row's label as Parts shows it, and
    "(2 of 3)" after it when its row has several on a side; not the editor's own role names."""
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    named = {(d["device"], d["n"], d["side"]): d["name"] for d in page["devices"]}

    assert named[("l1", 2, "A")] == "L1 switch (2 of 3)"
    assert named[("gps", 1, None)] == "Time server clock"
    assert named[("gw", 1, "A")] == "Gateway"
    preview = _m147_preview_names(app, generated, "psa1")
    assert {(k, n, s.lower() if s else None): v for (k, n, s), v in named.items()} == preview


def test_m147_rows_that_share_a_label_are_numbered_in_the_panel_editor(
    app: api.Api, project: Path
) -> None:
    """Number all of them, or none: the I/O rack row on the time server clock's part makes two
    "Time server clock" rows, "Time server clock 1" and "Time server clock 2", as on Parts."""
    old, new = "{ id: hwio, part_id: SEL-2240,", "{ id: hwio, part_id: SEL-2488,"
    page = ok(app.panel_page(str(_layout_with(app, project, old, new)), "gis01", "psa1"))
    devices = {d["device"]: d["name"] for d in page["devices"]}
    ports = {r["device"]: r["name"] for r in page["ports"]}

    assert devices["gps"] == ports["gps"] == "Time server clock 1"
    assert devices["hwio"] == ports["hwio"] == "Time server clock 2"


def test_m147_a_port_plan_section_is_named_by_its_row(app: api.Api, generated: Path) -> None:
    """A port plan section is one generated row, told apart by its BOM tag: it takes its row's
    name, with no unit number ("L1 switch" over "PSA1-L1-ESW-A11 to A13")."""
    ports = ports_of(app, generated, "psa1")

    assert ports["l1"]["name"] == "L1 switch"
    assert ports["gw"]["name"] == "Gateway"
    assert ports["fopp"]["name"] == "Fibre patch panel"


def test_m147_the_devices_tab_and_port_headings_print_the_name_and_still_say_the_part(
    app: api.Api, generated: Path, tmp_path: Path
) -> None:
    """The name leads; under it (Devices) or after the tag (Port plans) the make, model and
    purpose the cell said before, so no row loses which part it is."""
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    steps = "out([await view('psa1', 'devices'), await view('psa1', 'ports')]);"
    devices, ports = _editor_run({"psa1": page}, steps, tmp_path)

    sub = '<span class="cell-sub">'
    assert f"<td>L1 switch (2 of 3){sub}Siemens RST-2228</span></td>" in devices
    assert f"<td>Gateway{sub}SEL SEL-3555 for Dhahran PCC connection</span></td>" in devices
    assert f"<td>Time server clock{sub}SEL SEL-2488</span></td>" in devices
    assert f"<td>Fibre patch panel{sub}Hubbell FEUR96LCSM L2-L3 Interface</span></td>" in devices
    assert (
        '<h3>Gateway <span class="mono pe-head-sub">PSA1-L2-GW-A01</span> '
        '<span class="muted pe-head-sub">SEL SEL-3555 for Dhahran PCC connection</span></h3>'
    ) in ports
    assert (
        '<h3>L1 switch <span class="mono pe-head-sub">PSA1-L1-ESW-A11 to A13</span> '
        '<span class="muted pe-head-sub">Siemens RST-2228</span></h3>'
    ) in ports
    js = (UI / "screens-panel-editor.js").read_text(encoding="utf-8")
    assert "devName" not in js
    assert "const ROLES" not in js


# -- M160: the panel editor's follow-ups (Q166 (2), Q167 (3)) --

_M160_STOPPED = (
    "The automatic values for this substation stopped inside the app. Nothing was changed."
)


def _m160_stopped_page(app: api.Api, generated: Path) -> Any:
    """psa2 with an aux socket the engine refuses: the page loads and the engine stops."""
    ok(app.set_panel_option(str(generated), "gis01", "aux_socket_a", 16, 2))
    return ok(app.panel_page(str(generated), "gis01", "psa2"))


def test_an_engine_stop_in_the_panel_editor_gives_the_sentence_and_the_engines_text(
    app: api.Api, generated: Path
) -> None:
    """docs/ui/states.md 7.1: the reply carries ``reason``, the sentence in words from
    ``output.stopped``, and ``detail``, the engine's own text, as Spares and Checks do."""
    page = _m160_stopped_page(app, generated)

    assert page["panel"]["id"] == "psa2"
    assert page["reason"] == _M160_STOPPED
    assert "Auxiliary socket is 16 A" in page["detail"]
    assert "engine_error" not in page


def test_a_panel_the_engine_runs_on_has_no_stop(app: api.Api, generated: Path) -> None:
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))

    assert (page["reason"], page["detail"]) == (None, None)


def test_an_engine_stop_in_the_panel_editor_says_so_in_words_and_keeps_the_engines_text(
    app: api.Api, generated: Path, tmp_path: Path
) -> None:
    """The banner reads as on every other page: the sentence in words, the engine's own text
    under it as a muted line, Open checks and Copy details, which copies both lines; the panel
    under it still shows and can still be edited."""
    page = _m160_stopped_page(app, generated)
    steps = (
        "Object.defineProperty(globalThis, 'navigator', { configurable: true, value: {\n"
        "  clipboard: { writeText: (t) => { said.push(['copy', t]); return Promise.resolve(); } }\n"
        "} });\n"
        "const html = await view('psa2', 'enclosure');\n"
        "ACTIONS['pe-copy'](); await tick();\n"
        "out([html, said]);"
    )
    html, said = _editor_run({"psa2": page}, steps, tmp_path)

    detail = page["detail"]
    assert f'<b>{_M160_STOPPED}</b><div class="small muted">{detail}</div>' in html
    assert "The engine stopped" not in html
    assert (
        '<a class="btn btn--secondary btn--sm" href="#/checks">Open checks</a>'
        '<button class="btn btn--ghost btn--sm" data-action="pe-copy">Copy details</button>'
    ) in html
    assert 'class="banner banner--warn" role="status"' in html  # not a page that failed
    assert "Cabinet name" in html
    assert ["copy", f"{_M160_STOPPED}\n{detail}"] in said
    assert ["toast", "Copied"] in said


def test_a_panel_the_engine_runs_on_shows_no_stop_banner(
    app: api.Api, generated: Path, tmp_path: Path
) -> None:
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    html = _editor_run({"psa1": page}, "out(await view('psa1', 'enclosure'));", tmp_path)

    assert "stopped inside the app" not in html
    assert "pe-copy" not in html


def test_q166_show_on_panel_layout_names_its_unit(
    app: api.Api, generated: Path, tmp_path: Path
) -> None:
    """Each row's button says which unit it shows, the visible words first, for a screen
    reader that reads the button alone."""
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    html = _editor_run({"psa1": page}, "out(await view('psa1', 'devices'));", tmp_path)

    labels = re.findall(r'aria-label="([^"]*)" data-action="pe-show"', html)
    assert "Show on Panel layout, L1 switch (2 of 3)" in labels
    assert "Show on Panel layout, Gateway" in labels
    assert len(labels) == len(page["devices"]) == len(set(labels))
    assert "Show on Panel layout</button>" in html


# -- M172: the engine's stops in the engineer's words (ADR 0045 rule 1, Q172 (2)) --


def test_m172_the_socket_stop_on_the_example_names_the_cabinet_the_part_and_the_fix(
    app: api.Api, generated: Path
) -> None:
    page = _m160_stopped_page(app, generated)

    assert page["detail"] == (
        "PSA Cabinet - 002: Auxiliary socket is 16 A, but the library's socket, Legrand 730076, "
        "is 10 A. Set Auxiliary socket to 10 A, or pick another Socket, under "
        "Panels \u203a PSA Cabinet - 002 \u203a Options."
    )


def test_m172_the_terminals_tab_of_a_stopped_panel_says_why_without_the_engine(
    app: api.Api, generated: Path, tmp_path: Path
) -> None:
    page = _m160_stopped_page(app, generated)
    html = _editor_run({"psa2": page}, "out(await view('psa2', 'terminals'));", tmp_path)

    assert (
        '<p class="muted">The strips cannot show while the automatic values for this substation '
        "are stopped. The note above says why.</p>"
    ) in html
    js = (UI / "screens-panel-editor.js").read_text(encoding="utf-8")
    assert "once the engine runs" not in js


# -- M181: the panel editor's follow-ups after v0.8.0 (plan N19, Q180) --


def test_m181_add_device_opens_the_one_part_picker_on_every_library_part(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """plan N19: Add device is a dialog whose part field is the one part picker, open with
    the dialog and loaded with every library part and, first, the parts as ordered on
    Parts, which the older select listed too (M183, plan Q188 (1)); no select."""
    steps = (
        "const html = await view('psa1', 'devices');\n"
        "ACTIONS['ph-dev-add']();\n"
        "const f = fields['ph-add-part'];\n"
        "out([html, said, f.label, f.load === App.substationParts, f.value]);"
    )
    html, said, label, every, value = _editor_run(hand_pages, steps, tmp_path)

    assert "<select" not in html[: html.index('data-action="ph-dev-add"')]
    assert "optgroup" not in html
    assert [x[0] for x in said] == ["dialog", "picker"]  # the picker opens with the dialog
    assert said[0][1] == "Add a device to PSA Cabinet - 001"
    assert 'id="ph-add-part"' in said[0][2]
    assert said[1] == ["picker", "ph-add-part"]
    assert (label, every, value) == ("Device to add", True, "")


def test_m181_add_device_writes_the_picked_part_last_and_refuses_no_pick(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """What a pick writes is unchanged: the whole list with ``{part_id}`` last, then the
    toast by make and model; Add with no part picked says so and writes nothing."""
    replies = json.dumps({"set_panel_field": hand_pages["psa1"]})
    steps = (
        f"Object.assign(replies, {replies});\n"
        "await view('psa1', 'devices');\n"
        "ACTIONS['ph-dev-add']();\n"
        "const err = { innerHTML: '' }, part = { value: '', focus: () => said.push(['focus']) };\n"
        "document.getElementById = (id) => (id === 'ph-add-err' ? err : part);\n"
        "ACTIONS['ph-dev-add-do'](); await tick();\n"
        "const writes = () => calls.filter((c) => c[0] === 'set_panel_field');\n"
        "const refused = [err.innerHTML, writes().length];\n"
        "part.value = 'SEL-2488';\n"
        "ACTIONS['ph-dev-add-do'](); await tick();\n"
        "out([refused, writes(), said]);"
    )
    refused, writes, said = _editor_run(hand_pages, steps, tmp_path)

    assert "Pick a part from the library." in refused[0]
    assert refused[1] == 0
    assert ["focus"] in said
    (write,) = writes
    assert write[4] == ["devices"]
    assert write[5][-1] == {"part_id": "SEL-2488"}
    assert len(write[5]) == len(hand_pages["psa1"]["devices"]) + 1
    assert ["toast", "Added SEL SEL-2488"] in said


@pytest.fixture
def heater_stop(app: api.Api, project: Path) -> Path:
    """psa1 asks for a heater whose part gives no rated power: the values stop."""
    library = project.parent / "library.yaml"
    text = library.read_text("utf-8")
    anchor = "    thermostat: { part_id: SK3110-TH }\n"
    assert text.count(anchor) == 1
    heater = "    heater: { part_id: IPR-BASE-2900934 }\n"
    library.write_text(text.replace(anchor, anchor + heater), "utf-8")
    path = ["options", "housekeeping", "heater"]
    ok(app.set_panel_field(str(project), "gis01", "psa1", path, True))
    return project


_HEATER_RATING = ["options", "housekeeping", "branch_ratings", "heater"]


def test_m181_the_heater_stop_offers_the_heater_breaker_rating_again(
    app: api.Api, heater_stop: Path
) -> None:
    """Q180 (1) (a): the field it names is on the page while the values are stopped."""
    page = ok(app.panel_page(str(heater_stop), "gis01", "psa1"))

    assert page["detail"] == (
        "PSA Cabinet - 001: the heater part, Phoenix 2900934, gives no rated power on an AC "
        "supply, so its breaker cannot be sized. Set its Rated power in the Library, or type "
        "the Heater breaker rating under Panels \u203a PSA Cabinet - 001 \u203a Options."
    )
    ratings = page["housekeeping"]["ratings"]
    assert list(ratings) == ["lamp", "fan", "thermostat", "heater"]  # automatic ventilation
    assert all(r["value"] is None and r["override"] is None for r in ratings.values())


def test_m181_the_branch_ratings_show_while_stopped_without_an_automatic_value(
    app: api.Api, heater_stop: Path, tmp_path: Path
) -> None:
    page = ok(app.panel_page(str(heater_stop), "gis01", "psa1"))
    html = _editor_run({"psa1": page}, "out(await view('psa1', 'options'));", tmp_path)

    for label in ("Lamp breaker", "Fan and thermostat breaker", "Heater breaker"):
        assert f">{label}</label>" in html
    assert 'id="ph-hk.branch_ratings.heater"' in html
    assert 'data-key="hk.branch_ratings.heater"' not in html  # no derived value to click
    kit = html[html.index("Cabinet housekeeping") :].split("Miscellaneous")[0]
    assert "dv-lib" not in kit  # no automatic value beside a rating
    at = kit.index('id="ph-hk.branch_ratings.heater"')
    assert 'placeholder="Automatic"' in kit[kit.rindex("<input", 0, at) : kit.index(">", at)]
    assert "null" not in html


def test_m181_a_typed_heater_rating_clears_the_stop(
    app: api.Api, heater_stop: Path, tmp_path: Path
) -> None:
    """The typed rating is the breaker's; there is still no automatic value beside it, and
    the field says why."""
    page = ok(app.set_panel_field(str(heater_stop), "gis01", "psa1", _HEATER_RATING, 6))

    assert (page["reason"], page["detail"]) == (None, None)
    heater = page["housekeeping"]["ratings"]["heater"]
    assert (heater["value"], heater["override"]) == (None, 6)
    assert heater["rule"] == (
        "No automatic rating: the heater part, Phoenix 2900934, gives no rated power on an "
        "AC supply"
    )
    html = _editor_run({"psa1": page}, "out(await view('psa1', 'options'));", tmp_path)
    at = html.index('id="ph-hk.branch_ratings.heater"')
    assert 'value="6"' in html[html.rindex("<input", 0, at) : html.index(">", at)]
    assert "No automatic rating: the heater part, Phoenix 2900934" in html


def test_m181_a_mirror_reads_its_branch_ratings_without_an_automatic_value_in_words(
    app: api.Api, heater_stop: Path, tmp_path: Path
) -> None:
    stopped = ok(app.panel_page(str(heater_stop), "gis01", "psa2"))
    ok(app.set_panel_field(str(heater_stop), "gis01", "psa1", _HEATER_RATING, 6))
    running = ok(app.panel_page(str(heater_stop), "gis01", "psa2"))
    steps = (  # read-only while another panel has unsaved changes (M189)
        "forms[1].draft['c.cabinet_name'] = 'PSA 1';\n"
        "out([await view('stopped', 'options'), await view('running', 'options')]);"
    )
    pages = {"stopped": stopped, "running": running}
    before, after = _editor_run(pages, steps, tmp_path)

    assert "<dt>Heater breaker</dt><dd>Not known while the values are stopped</dd>" in before
    assert "<dt>Heater breaker</dt><dd>6 A</dd>" in after
    assert "null" not in before + after


def _control(html: str, id_: str) -> str:
    """The tag of the control with ``id_``."""
    at = html.index(f'id="{id_}"')
    return html[html.rindex("<", 0, at) : html.index(">", at)]


def test_m189_a_mirrors_heater_breaker_is_its_field_while_stopped_and_running(
    app: api.Api, heater_stop: Path, tmp_path: Path
) -> None:
    """M181's field on a mirror's editable tab: no automatic value while stopped; once psa1
    has a rating, psa2 shows it as psa1's until it sets its own."""
    stopped = ok(app.panel_page(str(heater_stop), "gis01", "psa2"))
    ok(app.set_panel_field(str(heater_stop), "gis01", "psa1", _HEATER_RATING, 6))
    running = ok(app.panel_page(str(heater_stop), "gis01", "psa2"))
    steps = "out([await view('stopped', 'options'), await view('running', 'options')]);"
    before, after = _editor_run({"stopped": stopped, "running": running}, steps, tmp_path)

    key = "ph-hk.branch_ratings.heater"
    assert 'placeholder="Automatic"' in _control(before, key)
    assert "No automatic rating while the values are stopped." in before
    assert 'placeholder="As PSA Cabinet - 001: 6"' in _control(after, key)
    assert 'value=""' in _control(after, key)
    assert "null" not in before + after


def test_m189_a_mirrors_options_tab_is_the_editable_form_over_the_mirrored_values(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """Q180 (2) (a): each option is a field; one psa2 does not set shows psa1's value and
    says so; psa2's own socket says it is its own; the tab links to psa1's options."""
    html = _editor_run(hand_pages, "out(await view('psa2', 'options'));", tmp_path)

    assert '<dl class="kv">' not in html
    spares = _control(html, "ph-o.dc_spare_branches_per_feed")
    assert 'value=""' in spares
    assert 'placeholder="As PSA Cabinet - 001: 3"' in spares
    assert 'value="10"' in _control(html, "ph-o.aux_socket_a")
    assert "Own value · PSA Cabinet - 001: None" in html
    assert (
        'data-action="ph-use-default" data-key="o.aux_socket_a">Use PSA Cabinet - 001\'s '
        "value</button>"
    ) in html
    assert '<option value="" selected>As PSA Cabinet - 001: Automatic (from the heat' in html
    assert 'href="#/panels/psa1/options">Open PSA Cabinet - 001\'s options</a>' in html
    assert "16 A is PSA Cabinet - 001's. Click the rating to type this panel's own." in html
    assert 'data-action="pe-mirrored" data-key="o.main_mcb_override_a"' in html
    assert 'aria-label="Change it on PSA Cabinet - 001"' in html
    assert "As PSA Cabinet - 001." in html  # the grounding busbars
    assert "Default:" not in html
    assert "Use the default" not in html


def test_m189_a_mirrors_reset_of_a_mirrored_value_opens_the_mirrored_panel(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    steps = (
        "let went = '';\n"
        "App.go = (hash) => { went = hash; };\n"
        "await view('psa2', 'options');\n"
        "ACTIONS['pe-mirrored']({ dataset: { key: 'o.main_mcb_override_a' } });\n"
        "out(went);"
    )

    assert _editor_run(hand_pages, steps, tmp_path) == "#/panels/psa1/options"


def test_m189_a_mirrors_own_values_draft_and_save_to_its_own_file(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """The hand-written form: its saved value is the mirror file's own; Use the mirrored
    value drafts its removal; Save writes psa2's file."""
    steps = (
        "await view('psa2', 'options');\n"
        "const HD = forms[1];\n"
        "const saved = ['o.aux_socket_a', 'o.dc_spare_branches_per_feed'].map(HD.shown);\n"
        "ACTIONS['ph-use-default']({ dataset: { key: 'o.aux_socket_a' } });\n"
        "out([saved, HD.draft, App.panelEditor('psa2').includes('ph-o.aux_socket_a')]);"
    )
    saved, draft, drawn = _editor_run(hand_pages, steps, tmp_path)

    assert saved == ["10", ""]
    assert draft == {"o.aux_socket_a": ""}
    assert drawn


def test_m189_a_mirrors_terminals_tab_is_editable_over_the_mirrored_overrides(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    page = hand_pages["psa2"]
    overrides = next(o for o in page["options"] if o["key"] == "terminal_overrides")
    overrides |= {"own": False, "shared": {"XIP": 44}, "value": {"XIP": 44}}
    html = _editor_run({"psa2": page}, "out(await view('psa2', 'terminals'));", tmp_path)

    assert '<dl class="kv">' not in html
    assert 'id="ph-tb.XIP"' in html
    assert 'data-action="pe-dv-edit" data-key="t.XIP"' in html
    assert "44" in html[html.index('data-key="t.XIP"') :].split("</span></span>")[0]
    assert "PSA Cabinet - 001's no longer reach it" not in html
    assert "Empty it to take PSA Cabinet - 001's again." in html


def test_m189_a_mirrors_stray_override_from_the_mirrored_panel_clears_for_it_alone(
    hand_pages: dict[str, Any], tmp_path: Path
) -> None:
    """A stray override psa2 takes from psa1 is cleared by giving psa2 its own list, psa1's
    without it, written at once; one psa2 sets itself drafts its removal, as before."""
    page = hand_pages["psa2"]
    page["reason"] = "The automatic values for this substation are stopped"
    page["terminals"] = []
    page["stray_strips"] = [
        {"field": "terminal_overrides", "label": "Quantity", "code": "XYZ", "value": 2},
        {"field": "terminal_block_overrides", "label": "Block type", "code": "XQ", "value": "U"},
    ]
    for key, own, value in (
        ("terminal_overrides", False, {"XYZ": 2, "XIP": 44}),
        ("terminal_block_overrides", True, {"XQ": "U"}),
    ):
        row = next(o for o in page["options"] if o["key"] == key)
        row |= {"own": own, "shared": value if not own else {}, "value": value}
    steps = (
        "replies.set_panel_field = pages.psa2;\n"
        "const before = await view('psa2', 'terminals');\n"
        "ACTIONS['pe-stray-own']({ dataset: { field: 'terminal_overrides' } }); await tick();\n"
        "out([before, calls.filter((c) => c[0] === 'set_panel_field'), said]);"
    )
    before, writes, said = _editor_run({"psa2": page}, steps, tmp_path)

    assert '<span class="cell-sub">From PSA Cabinet - 001</span>' in before
    assert 'data-action="pe-stray-own" data-field="terminal_overrides"' in before
    assert 'data-action="pe-stray-clear" data-key="tb.XQ"' in before
    path = ["options", "terminal_overrides"]
    assert writes == [["set_panel_field", "p.yaml", "gis01", "psa2", path, {"XIP": 44}]]
    assert ["toast", "Cleared for PSA Cabinet - 002"] in said


@pytest.fixture
def stray_strips(app: api.Api, project: Path) -> Path:
    """psa1's Terminals tab sets a Quantity and a Block type for strips it does not have."""
    options = ["options"]
    ok(
        app.set_panel_field(
            str(project), "gis01", "psa1", [*options, "terminal_overrides"], {"XYZ": 2}
        )
    )
    blocks = {"XQ": "UT-16"}
    ok(
        app.set_panel_field(
            str(project), "gis01", "psa1", [*options, "terminal_block_overrides"], blocks
        )
    )
    return project


def test_m181_the_page_lists_overrides_on_strips_the_panel_does_not_have(
    app: api.Api, stray_strips: Path
) -> None:
    """Q180 (3) (a): they stop the values, so the page carries them for the Terminals tab."""
    page = ok(app.panel_page(str(stray_strips), "gis01", "psa1"))

    assert page["detail"].startswith(
        "PSA Cabinet - 001: the Terminals tab sets a Quantity for strip XYZ and a Block type for "
        "strip XQ, which this panel does not have. Clear them under Panels \u203a "
    )
    assert page["terminals"] == []
    assert page["stray_strips"] == [
        {"field": "terminal_overrides", "label": "Quantity", "code": "XYZ", "value": 2},
        {
            "field": "terminal_block_overrides",
            "label": "Block type",
            "code": "XQ",
            "value": "UT-16",
        },
    ]


def test_m181_a_running_panel_has_no_stray_strip_overrides(app: api.Api, project: Path) -> None:
    assert ok(app.panel_page(str(project), "gis01", "psa1"))["stray_strips"] == []


def test_m181_the_terminals_tab_lists_each_stray_override_with_clear_while_stopped(
    app: api.Api, stray_strips: Path, tmp_path: Path
) -> None:
    """Clear drafts its removal through the save bar, as emptying the field does."""
    page = ok(app.panel_page(str(stray_strips), "gis01", "psa1"))
    steps = (
        "const before = await view('psa1', 'terminals');\n"
        "ACTIONS['pe-stray-clear']({ dataset: { key: 't.XYZ' } });\n"
        "out([before, forms[1].draft, App.panelEditor('psa1')]);"
    )
    before, draft, after = _editor_run({"psa1": page}, steps, tmp_path)

    assert "The strips cannot show while the automatic values" in before
    assert "<h3>Overrides on strips this panel does not have</h3>" in before
    assert '<span class="mono">XYZ</span>' in before
    assert '<span class="mono">XQ</span>' in before
    assert (
        'data-action="pe-stray-clear" data-key="t.XYZ" aria-label="Clear the Quantity of strip '
        'XYZ">Clear</button>'
    ) in before
    assert 'data-key="tb.XQ" aria-label="Clear the Block type of strip XQ"' in before
    assert draft == {"t.XYZ": ""}
    assert "Cleared. Save to apply." in after
    assert 'data-key="t.XYZ"' not in after
    assert 'data-key="tb.XQ"' in after


def test_m181_clear_moves_the_focus_to_the_next_clear_then_to_save(
    app: api.Api, stray_strips: Path, tmp_path: Path
) -> None:
    """The pressed button leaves the page, so the focus goes on rather than to the body."""
    page = ok(app.panel_page(str(stray_strips), "gis01", "psa1"))
    steps = (
        "await view('psa1', 'terminals');\n"
        "const button = (key) => ({ dataset: { key }, focus: () => said.push(['focus', key]) });\n"
        "let shown = [button('t.XYZ'), button('tb.XQ')];\n"
        "const save = { focus: () => said.push(['focus', 'save']) };\n"
        "document.querySelectorAll = () => shown;\n"
        "document.querySelector = (s) => (s.includes('savebar') ? save\n"
        '  : shown.find((b) => s.includes(`"${b.dataset.key}"`)) || null);\n'
        "ACTIONS['pe-stray-clear'](shown[0]); shown = [shown[1]];\n"
        "ACTIONS['pe-stray-clear'](shown[0]); shown = [];\n"
        "out(said.filter((x) => x[0] === 'focus'));"
    )
    focus = _editor_run({"psa1": page}, steps, tmp_path)

    assert focus == [["focus", "tb.XQ"], ["focus", "save"]]


def test_m181_a_generated_panels_stray_override_clears_where_it_is_written(
    app: api.Api, generated: Path, tmp_path: Path
) -> None:
    """A shared override is cleared in the shared options, and says it is shared."""
    ok(app.set_panel_option(str(generated), "gis01", "terminal_overrides", {"XYZ": 2}, None))
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    assert page["stray_strips"] == [
        {"field": "terminal_overrides", "label": "Quantity", "code": "XYZ", "value": 2}
    ]
    html = _editor_run({"psa1": page}, "out(await view('psa1', 'terminals'));", tmp_path)

    assert 'data-key="t.all.XYZ"' in html
    assert "Shared by every generated panel" in html


def test_m181_saving_the_cleared_overrides_clears_the_stop(
    app: api.Api, stray_strips: Path
) -> None:
    """What Save writes for each cleared row: None on its path, which removes it."""
    file = str(stray_strips)
    ok(app.set_panel_field(file, "gis01", "psa1", ["options", "terminal_overrides", "XYZ"], None))
    path = ["options", "terminal_block_overrides", "XQ"]
    page = ok(app.set_panel_field(file, "gis01", "psa1", path, None))

    assert (page["reason"], page["stray_strips"]) == (None, [])
    assert page["terminals"]


# -- M189: a mirror panel's own options (plan Q180 (2) (a)) --


def _options(page: dict[str, Any]) -> dict[str, Any]:
    return {o["key"]: o for o in page["options"]}


def test_m189_a_mirrors_options_fall_back_to_the_mirrored_panels(
    hand_pages: dict[str, Any],
) -> None:
    """A mirror's file may set any option; one it does not set is the mirrored panel's, so
    that is what "shared" holds for it (psa2 sets only aux_socket_a)."""
    options = _options(hand_pages["psa2"])

    assert (options["aux_socket_a"]["value"], options["aux_socket_a"]["own"]) == (10, True)
    assert options["aux_socket_a"]["shared"] is None  # psa1 has no socket
    main = options["main_mcb_override_a"]
    assert (main["value"], main["shared"], main["own"]) == (16, 16, False)
    spares = options["dc_spare_branches_per_feed"]
    assert (spares["value"], spares["shared"], spares["own"]) == (3, 3, False)
    assert [k for k, o in options.items() if o["own"]] == ["aux_socket_a"]


def test_m189_a_hand_written_panels_options_still_fall_back_to_the_defaults(
    hand_pages: dict[str, Any],
) -> None:
    options = _options(hand_pages["psa1"])

    main = options["main_mcb_override_a"]
    assert (main["value"], main["shared"], main["own"]) == (16, None, True)
    assert options["ventilation"] == {
        "key": "ventilation",
        "value": "auto",
        "shared": "auto",
        "own": False,
    }


def test_m189_a_mirrors_own_option_is_written_to_its_file_and_removed_again(
    app: api.Api, project: Path
) -> None:
    file = str(project)
    page = ok(app.set_panel_field(file, "gis01", "psa2", ["options", "ventilation"], "forced"))

    ventilation = _options(page)["ventilation"]
    assert (ventilation["value"], ventilation["own"]) == ("forced", True)
    psa2 = project.parent / "substations" / "gis01" / "panels" / "psa2.yaml"
    assert read_yaml(psa2).data["options"] == {"aux_socket_a": 10, "ventilation": "forced"}
    first = ok(app.panel_page(file, "gis01", "psa1"))
    assert _options(first)["ventilation"]["value"] == "auto"

    page = ok(app.set_panel_field(file, "gis01", "psa2", ["options", "ventilation"], None))
    ventilation = _options(page)["ventilation"]
    assert (ventilation["value"], ventilation["own"]) == ("auto", False)


def test_m189_a_mirrors_option_is_checked_against_the_model(app: api.Api, project: Path) -> None:
    path = ["options", "dc_spare_branches_per_feed"]

    assert ok(app.check_panel_field(str(project), "gis01", "psa2", path, -1))
    assert ok(app.check_panel_field(str(project), "gis01", "psa2", path, 2)) is None


@pytest.fixture
def socket_stop(app: api.Api, project: Path) -> Path:
    """psa2's own Auxiliary socket is 16 A and the library's socket is 10 A: the values
    stop on psa2 alone."""
    ok(app.set_panel_field(str(project), "gis01", "psa2", ["options", "aux_socket_a"], 16))
    return project


def test_m189_a_stop_on_a_mirrors_own_value_names_the_mirror(
    app: api.Api, socket_stop: Path
) -> None:
    page = ok(app.panel_page(str(socket_stop), "gis01", "psa2"))

    assert page["detail"].startswith("PSA Cabinet - 002: Auxiliary socket is 16 A")
    assert page["detail"].endswith("under Panels \u203a PSA Cabinet - 002 \u203a Options.")
    socket = _options(page)["aux_socket_a"]
    assert (socket["value"], socket["own"]) == (16, True)


def test_m189_a_mirror_whose_file_holds_a_refused_rating_opens_with_it_on_its_field(
    app: api.Api, project: Path
) -> None:
    """Plan M106 on a mirror: 7 A is not in the DC set; the page shows it as written, as the
    mirror's own, over the 16 A of psa1."""
    file = project.parent / "substations" / "gis01" / "panels" / "psa2.yaml"
    text = file.read_text("utf-8")
    anchor = "  aux_socket_a: 10"
    assert text.count(anchor) == 1
    file.write_text(text.replace(anchor, "  main_mcb_override_a: 7\n" + anchor), "utf-8")

    page = ok(app.panel_page(str(project), "gis01", "psa2"))

    assert [(r["path"], r["value"]) for r in page["refused"]] == [
        (["options", "main_mcb_override_a"], 7)
    ]
    main = _options(page)["main_mcb_override_a"]
    assert (main["value"], main["shared"], main["own"]) == (7, 16, True)
