"""An MCB rating the catalogue set lacks is refused where it is read (plan M106, G1).

The example's MCB sets have 1, 2, 6, 10 and 16 A. A rating of 7 A typed into one of the four
rating fields of a panel is refused by ``bomgen validate`` and by the panel editor's field
check, ``bomgen build`` says so in one located line, and a file that already holds the value
still opens in the panel editor with the message on the field.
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
RATINGS = "it has 1, 2, 6, 10 and 16 A"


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


def write_value(project: Path, path: tuple[str, ...], value: int) -> Path:
    """Write ``value`` at ``path`` of psa3's file by hand, as an engineer's editor would."""
    file = project.parent / "substations" / "gis01" / "panels" / "psa3.yaml"
    data = load_text(file.read_text(encoding="utf-8"))
    node = data
    for key in path[:-1]:
        node = child_map(node, key)
    set_entry(node, path[-1], value)
    file.write_text(dump_text(data), encoding="utf-8")
    return file


def assert_refused(app: api.Api, project: Path, path: tuple[str, ...], message: str) -> None:
    location = ".".join(path)

    # the field check answers before anything is written
    assert ok(app.check_panel_field(str(project), "gis01", "psa3", list(path), 7)) == message

    file = write_value(project, path, 7)

    # bomgen validate refuses it, located in the panel file
    with pytest.raises(InputError) as caught:
        load_project(project)
    assert [(i.file.name, i.location, i.message) for i in caught.value.issues] == [
        ("psa3.yaml", location, message)
    ]

    # bomgen build says so in one line: the file, the key and the message, no traceback
    result = CliRunner().invoke(cli, ["build", str(project), "-o", str(project.parent / "out")])
    assert result.exit_code == 1
    assert "Traceback" not in result.stderr
    assert result.exception is None or isinstance(result.exception, SystemExit)
    problems = [line for line in result.stderr.splitlines() if "problem(s) found" not in line]
    assert len(problems) == 1
    assert problems[0].startswith(f"{file.as_posix()}:")
    assert problems[0].endswith(f": {location}: {message}")

    # the panel editor still opens, with the message on the field and the value as written
    page = ok(app.panel_page(str(project), "gis01", "psa3"))
    assert page["panel"]["id"] == "psa3"
    assert page["refused"] == [{"path": list(path), "value": 7, "message": message}]
    options = {o["key"]: o for o in page["options"]}
    written = options[path[1]]
    assert written["own"] is True
    value = written["value"]
    for key in path[2:]:
        value = value[key]
    assert value == 7


def test_a_main_mcb_rating_the_dc_set_lacks_is_refused(app: api.Api, project: Path) -> None:
    message = (
        f"PSA Cabinet - 003, Main MCB rating: 7 A is not in the DC MCB set (Acti9 2P); {RATINGS}"
    )
    assert_refused(app, project, ("options", "main_mcb_override_a"), message)


def test_a_dc_spare_rating_the_dc_set_lacks_is_refused(app: api.Api, project: Path) -> None:
    message = (
        f"PSA Cabinet - 003, DC spare rating: 7 A is not in the DC MCB set (Acti9 2P); {RATINGS}"
    )
    assert_refused(app, project, ("options", "dc_spare_rating_a"), message)


def test_an_ac_spare_rating_the_ac_set_lacks_is_refused(app: api.Api, project: Path) -> None:
    message = (
        f"PSA Cabinet - 003, AC spare rating: 7 A is not in the AC MCB set (Acti9 2P); {RATINGS}"
    )
    assert_refused(app, project, ("options", "ac_spare_rating_a"), message)


def test_a_housekeeping_branch_rating_the_ac_set_lacks_is_refused(
    app: api.Api, project: Path
) -> None:
    message = (
        "PSA Cabinet - 003, Fan and thermostat breaker rating: 7 A is not in the AC MCB set "
        f"(Acti9 2P); {RATINGS}"
    )
    assert_refused(app, project, ("options", "housekeeping", "branch_ratings", "fan"), message)
