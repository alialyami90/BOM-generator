"""A housekeeping part the library lacks is refused where it is asked for (plan M124, G20).

The example library's housekeeping catalogue has no heater, hygrostat or smoke detector part.
A panel that asks for one (``housekeeping.heater``, ``housekeeping.hygrostat``,
``smoke_detector: supplied``) is refused by ``bomgen validate`` and by the panel editor's field
check, ``bomgen build`` says so in one located line, and a file that already asks still opens
in the panel editor with the message on the field. With a library that has the parts, the
choices work as before.
"""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from bomgen.app import api
from bomgen.cli import app as cli
from bomgen.io.errors import InputError
from bomgen.io.loader import load_project
from bomgen.io.round_trip import child_map, dump_text, load_text, set_entry

EXAMPLES = Path(__file__).parents[2] / "examples"

# (path in the panel file, the value that asks for the part, label, reason)
ROLES = [
    (("options", "housekeeping", "heater"), True, "Heater", "This library has no heater part"),
    (
        ("options", "housekeeping", "hygrostat"),
        True,
        "Hygrostat",
        "This library has no hygrostat part",
    ),
    (
        ("options", "smoke_detector"),
        "supplied",
        "Smoke detector",
        "This library has no smoke detector part",
    ),
]
NO_PARTS = {
    "heater": "This library has no heater part",
    "hygrostat": "This library has no hygrostat part",
    "smoke_detector": "This library has no smoke detector part",
}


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
    shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3")
    return tmp_path / "workspace" / "jfgp2-pkg3" / "project.yaml"


def ok(envelope: dict[str, object]) -> Any:
    assert envelope["ok"] is True, envelope
    json.dumps(envelope)
    return envelope["data"]


def panel_file(project: Path, panel: str) -> Path:
    return project.parent / "substations" / "gis01" / "panels" / f"{panel}.yaml"


def write_value(file: Path, path: tuple[str | int, ...], value: object) -> None:
    """Write ``value`` at ``path`` of ``file`` by hand, as an engineer's editor would."""
    data = load_text(file.read_text(encoding="utf-8"))
    node = data
    for key in path[:-1]:
        node = child_map(node, key)
    set_entry(node, path[-1], value)
    file.write_text(dump_text(data), encoding="utf-8")


def assert_one_located_line(project: Path, file: Path, location: str, message: str) -> None:
    """``bomgen build`` says so in one line: the file, the key and the message, no traceback."""
    result = CliRunner().invoke(cli, ["build", str(project), "-o", str(project.parent / "out")])
    assert result.exit_code == 1
    assert "Traceback" not in result.stderr
    assert result.exception is None or isinstance(result.exception, SystemExit)
    problems = [line for line in result.stderr.splitlines() if "problem(s) found" not in line]
    assert len(problems) == 1, problems
    assert problems[0].startswith(f"{file.as_posix()}:")
    assert problems[0].endswith(f": {location}: {message}")


@pytest.mark.parametrize(("path", "asks", "label", "reason"), ROLES)
def test_a_housekeeping_part_the_library_lacks_is_refused(
    app: api.Api, project: Path, path: tuple[str, ...], asks: object, label: str, reason: str
) -> None:
    message = f"PSA Cabinet - 003, {label}: {reason}"
    file = panel_file(project, "psa3")
    before = file.read_text(encoding="utf-8")

    # the panel editor says the library has none of it
    page = ok(app.panel_page(str(project), "gis01", "psa3"))
    assert page["housekeeping"]["unavailable"] == NO_PARTS

    # the field check answers before anything is written, with the same sentence
    assert ok(app.check_panel_field(str(project), "gis01", "psa3", list(path), asks)) == message
    assert file.read_text(encoding="utf-8") == before

    write_value(file, path, asks)

    # bomgen validate refuses it, located in the panel file
    with pytest.raises(InputError) as caught:
        load_project(project)
    location = ".".join(path)
    assert [(i.file.name, i.location, i.message) for i in caught.value.issues] == [
        ("psa3.yaml", location, message)
    ]
    assert_one_located_line(project, file, location, message)

    # the panel editor still opens, with the message on the field and the value as written
    page = ok(app.panel_page(str(project), "gis01", "psa3"))
    assert page["panel"]["id"] == "psa3"
    assert page["engine_error"] is None
    assert page["refused"] == [{"path": list(path), "value": asks, "message": message}]
    options = {o["key"]: o for o in page["options"]}
    written = options[path[1]]
    assert written["own"] is True
    value = written["value"]
    for key in path[2:]:
        value = value[key]
    assert value == asks


def test_a_mirror_asking_for_a_part_the_library_lacks_is_refused_in_its_file(
    app: api.Api, project: Path
) -> None:
    """psa2 mirrors psa1; a heater its own options ask for is refused in psa2.yaml."""
    message = "PSA Cabinet - 002, Heater: This library has no heater part"
    file = panel_file(project, "psa2")
    path = ("options", "housekeeping", "heater")
    assert ok(app.check_panel_field(str(project), "gis01", "psa2", list(path), True)) == message
    write_value(file, path, True)
    assert_one_located_line(project, file, ".".join(path), message)


# --- the generated panels' options in substation.yaml: shared, or one panel's own ---


@pytest.fixture
def generated(app: api.Api, project: Path) -> Path:
    """The example laid out: psa1 and psa2 generated, ws hand-written (manual)."""
    file = project.parent / "substations" / "gis01" / "substation.yaml"
    text = file.read_text("utf-8")
    file.write_text(text[: text.index("\nloose_material:") + 1], "utf-8")  # fed from psa3
    ok(app.generate_panels(str(project), "gis01"))
    return project


@pytest.mark.parametrize(
    ("scope", "name"),
    [(("options",), "All generated panels"), (("options_by_panel", 1), "PSA Cabinet - 001")],
)
@pytest.mark.parametrize(("field", "asks", "label", "reason"), [(p[1:], *r) for p, *r in ROLES])
def test_a_generated_panel_asking_for_a_part_the_library_lacks_is_refused(
    app: api.Api,
    generated: Path,
    scope: tuple[str | int, ...],
    name: str,
    field: tuple[str, ...],
    asks: object,
    label: str,
    reason: str,
) -> None:
    message = f"{name}, {label}: {reason}"
    file = generated.parent / "substations" / "gis01" / "substation.yaml"
    path: tuple[str | int, ...] = ("generated_panels", *scope, *field)
    location = ".".join(str(k) for k in path).replace(".options_by_panel.1", ".options_by_panel[1]")

    # the field check the panel editor uses answers before anything is written
    assert ok(app.check_substation_field(str(generated), "gis01", list(path), asks)) == message

    write_value(file, path, asks)

    # bomgen validate refuses it in one located line naming the file and the key
    result = CliRunner().invoke(cli, ["validate", str(generated)])
    assert result.exit_code == 1
    problems = [line for line in result.stderr.splitlines() if "problem(s) found" not in line]
    assert len(problems) == 1, problems
    assert problems[0].startswith(f"{file.as_posix()}:")
    assert problems[0].endswith(f": {location}: {message}")

    # the generated panel's editor opens, with the message on the field and no engine stop
    page = ok(app.panel_page(str(generated), "gis01", "psa1"))
    assert page["engine_error"] is None
    assert page["refused"] == [{"path": list(path), "value": asks, "message": message}]
    shared = scope == ("options",)
    written = {o["key"]: o for o in page["options"]}[field[0]]
    value = written["shared" if shared else "value"]
    for key in field[1:]:
        value = value[key]
    assert value == asks


# --- a library that has the parts: the choices work as today ---


def add_the_parts(project: Path) -> None:
    """A heater, a hygrostat and a smoke detector in the project's library and its
    housekeeping catalogue (M103's parts are not on main yet)."""
    file = project.parent / "library.yaml"
    data = load_text(file.read_text(encoding="utf-8"))
    common = {"category": "component", "make": "Test", "voltage_v": 230, "supply_type": "VAC"}
    parts = [
        ("HEATER-T", "Panel heater, 100W", "HTR", 100, "CONTINUOUS"),
        ("HYGRO-T", "Hygrostat", "HYG", 1, "INTERMITTENT"),
        ("SMOKE-T", "Smoke detector", "SD", 1, "CONTINUOUS"),
    ]
    for part_id, text, tag_type, watts, load in parts:
        data["devices"].append(
            {
                "part_id": part_id,
                **common,
                "model": part_id,
                "ordering_code": part_id,
                "description_template": text,
                "tag_type": tag_type,
                "unit_power_w": watts,
                "load_type": load,
            }
        )
    kit = data["catalogues"]["housekeeping"]
    for role, part_id in (("heater", "HEATER-T"), ("hygrostat", "HYGRO-T")):
        kit[role] = {"part_id": part_id}
    kit["smoke_detector"] = {"part_id": "SMOKE-T"}
    file.write_text(dump_text(data), encoding="utf-8")


@pytest.mark.parametrize(("path", "asks", "label", "reason"), ROLES)
def test_a_housekeeping_part_the_library_has_can_be_chosen(
    app: api.Api, project: Path, path: tuple[str, ...], asks: object, label: str, reason: str
) -> None:
    add_the_parts(project)
    page = ok(app.panel_page(str(project), "gis01", "psa3"))
    assert page["housekeeping"]["unavailable"] == {}
    assert ok(app.check_panel_field(str(project), "gis01", "psa3", list(path), asks)) is None

    page = ok(app.set_panel_field(str(project), "gis01", "psa3", list(path), asks))
    assert page["engine_error"] is None
    assert page["refused"] == []
    loaded = load_project(project)
    panel = next(p for p in loaded.substations[0].panels if p.id == "psa3")
    value: Any = panel
    for key in path:
        value = getattr(value, key)
    assert value == asks
    result = CliRunner().invoke(cli, ["build", str(project), "-o", str(project.parent / "out")])
    assert result.exit_code == 0, result.stderr
