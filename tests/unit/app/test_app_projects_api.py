"""Project endpoints of the desktop app: Home, Project page, Backup and share (plan M10b)."""

import json
import os
import shutil
import sys
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api, output, projects
from bomgen.io.loader import load_project
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.package import pack

EXAMPLES = Path(__file__).parents[3] / "examples"
LIBRARY = read_yaml(EXAMPLES / "project.yaml").data["library"]  # what the example asks for
EXAMPLE_ID = "jfgp2-pkg3"
EXAMPLE_NAME = "JAFURAH JFGP2 PKG.3 UTILITIES, SULFUR and INTERCONNECTING SYSTEMS"


class FakeWindow:
    def __init__(self) -> None:
        self.answers: list[tuple[str, ...] | None] = []
        self.asked: list[dict[str, Any]] = []

    def create_file_dialog(self, dialog_type: int = 10, **options: Any) -> tuple[str, ...] | None:
        self.asked.append({"dialog_type": dialog_type, **options})
        return self.answers.pop(0)


@pytest.fixture
def workspace(tmp_path: Path) -> Path:
    return tmp_path / "workspace"


@pytest.fixture
def window() -> FakeWindow:
    return FakeWindow()


@pytest.fixture
def app(tmp_path: Path, workspace: Path, window: FakeWindow) -> api.Api:
    instance = api.Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(workspace),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )
    instance._set_window(window)
    return instance


def copy_example(folder: Path) -> Path:
    shutil.copytree(EXAMPLES, folder)
    return folder / "project.yaml"


@pytest.fixture
def example(workspace: Path) -> Path:
    return copy_example(workspace / EXAMPLE_ID)


def ok(envelope: dict[str, object]) -> Any:
    assert envelope["ok"] is True, envelope
    json.dumps(envelope)  # pywebview sends it to the page as JSON
    return envelope["data"]


def error_kind(envelope: dict[str, object]) -> str:
    assert envelope["ok"] is False, envelope
    return envelope["error"]["kind"]  # type: ignore[index,no-any-return]


# -- Home: the projects on this PC --


def test_no_projects_in_an_empty_workspace(app: api.Api) -> None:
    assert ok(app.list_projects()) == []


def test_projects_in_the_workspace_are_listed_with_their_substations(
    app: api.Api, example: Path
) -> None:
    (project,) = ok(app.list_projects())

    assert project["id"] == EXAMPLE_ID
    assert project["name"] == EXAMPLE_NAME
    assert project["file"] == str(example)
    assert project["library"]["name"] == LIBRARY["name"]
    assert project["library"]["version"] == LIBRARY["version"]
    assert [(s["id"], s["panels"]) for s in project["substations"]] == [("gis01", 4)]
    assert project["status"] == {"level": "ok", "text": "No errors", "errors": 0}


# -- plan G9: one meaning of Ready (docs/ui/states.md 4 and 5.4) --


def _g9l_reading(state: str, **counts: int) -> dict[str, Any]:
    zero = {"errors": 0, "failed": 0, "warnings": 0, "skipped": 0}
    return {"state": state, "counts": {**zero, **counts}}


def test_g9_a_substation_row_is_the_readiness_its_checks_give(app: api.Api, example: Path) -> None:
    (project,) = ok(app.list_projects())
    page = ok(app.open_project(str(example)))
    checks = ok(app.run_checks(str(example), "gis01"))

    assert project["substations"][0]["readiness"] == checks["readiness"]
    assert page["substations"][0]["readiness"] == checks["readiness"]
    # the example states no design basis, so three of its checks are skipped (ADR 0044)
    assert checks["readiness"]["state"] == "partly_checked"


@pytest.mark.parametrize(
    ("states", "worst"),
    [
        (["ready", "partly_checked"], "partly_checked"),
        (["partly_checked", "not_checked"], "not_checked"),
        (["not_checked", "could_not_run"], "could_not_run"),
        (["could_not_run", "do_not_issue"], "do_not_issue"),
        (["ready", "do_not_issue", "blocked", "partly_checked"], "blocked"),
        (["ready", "ready"], "ready"),
    ],
)
def test_g9_a_project_row_takes_the_worst_readiness_of_its_substations(
    states: list[str], worst: str
) -> None:
    readings = [_g9l_reading(s) for s in states]

    assert projects.worst_readiness(readings)["state"] == worst


def test_g9_a_project_row_counts_what_its_substations_count() -> None:
    readings = [
        _g9l_reading("do_not_issue", failed=2, warnings=1),
        _g9l_reading("partly_checked", warnings=3, skipped=4),
        {"state": "could_not_run"},
    ]

    assert projects.worst_readiness(readings)["counts"] == {
        "errors": 0,
        "failed": 2,
        "warnings": 4,
        "skipped": 4,
    }


def test_g9_a_project_with_no_substation_reads_no_substations() -> None:
    assert projects.worst_readiness([]) == {"state": "no_substations", "counts": None}


def test_g9_a_substation_whose_checks_cannot_run_reads_checks_could_not_run(
    app: api.Api, example: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def broken(*_: object) -> None:
        raise RuntimeError("the run failed")

    monkeypatch.setattr(output, "loaded_readiness", broken)

    (project,) = ok(app.list_projects())

    assert project["substations"][0]["readiness"] == {"state": "could_not_run", "counts": None}
    assert project["readiness"]["state"] == "could_not_run"


def _m150_count_loads(monkeypatch: pytest.MonkeyPatch) -> list[Path]:
    """Every project file loaded from now on: the list and Checks load through ``projects``."""
    loads: list[Path] = []
    real = load_project

    def counting(project_file: Path, **kwargs: Any) -> Any:
        loads.append(project_file)
        return real(project_file, **kwargs)

    monkeypatch.setattr(projects, "load_project", counting)
    return loads


def test_q149_the_list_loads_a_project_once_for_all_its_substations(
    app: api.Api, example: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ok(app.create_substation(str(example), "GIS 02", "gis01"))
    loads = _m150_count_loads(monkeypatch)

    (project,) = ok(app.list_projects())
    listed = list(loads)
    loads.clear()
    page = ok(app.open_project(str(example)))

    assert len(project["substations"]) == len(page["substations"]) == 2
    assert listed == [example]
    assert loads == [example]


def test_q149_a_project_that_does_not_load_is_not_loaded_again_for_its_readiness(
    app: api.Api, example: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ok(app.create_substation(str(example), "GIS 02", "gis01"))
    named_library(example)  # and none installed: an error in project.yaml
    loads = _m150_count_loads(monkeypatch)

    (project,) = ok(app.list_projects())

    assert [s["readiness"]["state"] for s in project["substations"]] == ["blocked", "blocked"]
    assert loads == [example]


def test_g9_a_project_that_does_not_load_is_blocked_with_each_error_once(
    app: api.Api, example: Path
) -> None:
    """States.md 4 "Project files": an error in the project's own files blocks every
    substation; the project row counts each problem once, as the Project page lists them."""
    copy = ok(app.create_substation(str(example), "GIS 02", "gis01"))["id"]
    named_library(example)  # and none installed: an error in project.yaml

    (project,) = ok(app.list_projects())

    assert [(s["id"], s["errors"]) for s in project["substations"]] == [("gis01", 0), (copy, 0)]
    assert {s["readiness"]["state"] for s in project["substations"]} == {"blocked"}
    assert project["status"]["errors"] == 1
    assert project["readiness"]["state"] == "blocked"
    assert project["readiness"]["counts"]["errors"] == 1  # not once per substation


def test_g9_an_unreadable_project_file_is_blocked(app: api.Api, workspace: Path) -> None:
    broken = workspace / "broken"
    broken.mkdir(parents=True)
    (broken / "project.yaml").write_text("project: [", "utf-8")

    (project,) = ok(app.list_projects())

    assert project["readiness"] == _g9l_reading("blocked", errors=1)


def test_g9_a_library_out_of_date_is_one_warning_not_a_status(
    app: api.Api, example: Path, tmp_path: Path
) -> None:
    """States.md 3: "Library out of date" becomes one Warning; the rail's Project tail says
    "1 warning", and the project row counts it once, not once per substation."""
    copy = ok(app.create_substation(str(example), "GIS 02", "gis01"))["id"]
    named_library(example)
    install_version(app, tmp_path, LIBRARY["version"])
    install_version(app, tmp_path, "1.99.0")
    first, second = (ok(app.run_checks(str(example), s))["readiness"] for s in ("gis01", copy))

    (project,) = ok(app.list_projects())

    assert project["status"] == {"level": "warn", "text": "1 warning", "errors": 0}
    # a warning never changes readiness; the example's is Partly checked (ADR 0044)
    assert project["readiness"]["state"] == "partly_checked"
    assert project["readiness"]["counts"]["warnings"] == (
        first["counts"]["warnings"] + second["counts"]["warnings"] - 1
    )


def test_a_project_with_errors_is_listed_with_the_count(app: api.Api, example: Path) -> None:
    text = example.read_text(encoding="utf-8")
    example.write_text(text.replace("doc_no: VD-EL0009-861GISPSA-001", "doc_no: 7"), "utf-8")
    (example.parent / "substations" / "gis01" / "substation.yaml").write_text(
        "substation: {id: gis01}\n", "utf-8"
    )

    (project,) = ok(app.list_projects())

    assert project["status"]["level"] == "bad"
    assert project["status"]["errors"] >= 1
    assert project["status"]["text"].endswith(("error", "errors"))


def test_an_unreadable_project_file_is_listed_not_hidden(app: api.Api, workspace: Path) -> None:
    broken = workspace / "broken"
    broken.mkdir(parents=True)
    (broken / "project.yaml").write_text("project: [", "utf-8")

    (project,) = ok(app.list_projects())

    assert project["file"] == str(broken / "project.yaml")
    assert project["name"] == "broken"
    assert project["status"]["level"] == "bad"


def test_a_project_opened_from_another_folder_is_remembered(app: api.Api, tmp_path: Path) -> None:
    elsewhere = copy_example(tmp_path / "D" / "Projects" / "jafurah")

    ok(app.open_project(str(elsewhere)))

    assert [p["file"] for p in ok(app.list_projects())] == [str(elsewhere)]


def test_a_remembered_project_that_was_deleted_is_dropped(app: api.Api, tmp_path: Path) -> None:
    elsewhere = copy_example(tmp_path / "elsewhere")
    ok(app.open_project(str(elsewhere)))
    shutil.rmtree(elsewhere.parent)

    assert ok(app.list_projects()) == []


# -- Home: the library the installed app ships (plan M129) --

SHIPPED_NAME = LIBRARY["name"]


@pytest.fixture
def ships(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Any:
    """Put a package of ``version`` where the installed app keeps it: ``library\\default.bomlib``
    beside the exe (``launcher.BUNDLED_LIBRARY``). Without a call the app ships nothing."""
    app_dir = tmp_path / "installed-app"
    monkeypatch.setattr(sys, "executable", str(app_dir / "BOM Generator.exe"))

    def put(version: str) -> Path:
        shipped = app_dir / "library" / "default.bomlib"
        shipped.parent.mkdir(parents=True, exist_ok=True)
        pack(EXAMPLES / "library.yaml", shipped, name=SHIPPED_NAME, version=version)
        return shipped

    return put


def install_version(app: api.Api, tmp_path: Path, version: str) -> None:
    package = tmp_path / f"installed-{version}.bomlib"
    pack(EXAMPLES / "library.yaml", package, name=SHIPPED_NAME, version=version)
    ok(app.import_library(str(package)))


def test_the_banner_names_the_shipped_library_when_it_is_newer_than_the_installed_one(
    app: api.Api, ships: Any, tmp_path: Path
) -> None:
    shipped = ships("1.26.0")
    install_version(app, tmp_path, "1.15.0")

    assert ok(app.library_update()) == {
        "name": SHIPPED_NAME,
        "version": "1.26.0",
        "installed": "1.15.0",
        "file": str(shipped),
    }


def test_no_banner_when_the_app_ships_no_library(app: api.Api, ships: Any, tmp_path: Path) -> None:
    install_version(app, tmp_path, "1.15.0")  # a development run: no package beside the exe

    assert ok(app.library_update()) is None


@pytest.mark.parametrize("installed", ["1.26.0", "1.27.0", "1.26.0+local.1"])
def test_no_banner_when_the_same_release_or_a_newer_one_is_installed(
    app: api.Api, ships: Any, tmp_path: Path, installed: str
) -> None:
    ships("1.26.0")
    install_version(app, tmp_path, installed)

    assert ok(app.library_update()) is None


def test_the_banner_names_an_older_local_version_as_installed(
    app: api.Api, ships: Any, tmp_path: Path
) -> None:
    ships("1.26.0")
    install_version(app, tmp_path, "1.25.0+local.2")

    assert ok(app.library_update())["installed"] == "1.25.0+local.2"


def test_no_banner_when_the_shipped_library_is_not_installed(
    app: api.Api, ships: Any, tmp_path: Path
) -> None:
    """Importing it would add a second library next to the one in use; the first start
    installs the shipped package only into an empty store."""
    ships("1.26.0")
    other = tmp_path / "other.bomlib"
    pack(EXAMPLES / "library.yaml", other, name="other-devices", version="1.0.0")
    ok(app.import_library(str(other)))

    assert ok(app.library_update()) is None


def test_the_banner_is_gone_once_the_shipped_package_is_imported(
    app: api.Api, ships: Any, tmp_path: Path
) -> None:
    shipped = ships("1.26.0")
    install_version(app, tmp_path, "1.15.0")

    ok(app.import_library(ok(app.library_update())["file"]))

    assert ok(app.library_update()) is None
    assert shipped.is_file()  # the installed app's package stays where it was


def test_a_dismissed_banner_stays_away_until_another_version_ships(
    app: api.Api, ships: Any, tmp_path: Path
) -> None:
    ships("1.26.0")
    install_version(app, tmp_path, "1.15.0")

    assert ok(app.dismiss_library_update(SHIPPED_NAME, "1.26.0")) is None

    assert ok(app.library_update()) is None
    restarted = api.Api(env=app._env)
    assert ok(restarted.library_update()) is None
    settings = json.loads((tmp_path / "app" / "settings.json").read_text("utf-8"))
    assert settings == {"dismissed_library_updates": {SHIPPED_NAME: "1.26.0"}}

    ships("1.27.0")
    assert ok(restarted.library_update())["version"] == "1.27.0"


def test_m141_a_dismissal_keeps_the_theme_the_app_saved(
    app: api.Api, ships: Any, tmp_path: Path
) -> None:
    """M141: the banner and the theme (M137) share the app's one settings file."""
    ships("1.26.0")
    install_version(app, tmp_path, "1.15.0")
    assert ok(app.set_theme("dark")) is None

    ok(app.dismiss_library_update(SHIPPED_NAME, "1.26.0"))

    settings = json.loads((tmp_path / "app" / "settings.json").read_text("utf-8"))
    assert settings == {"theme": "dark", "dismissed_library_updates": {SHIPPED_NAME: "1.26.0"}}
    assert ok(app.app_info())["theme"] == "dark"


def test_a_damaged_settings_file_does_not_hide_the_banner(
    app: api.Api, ships: Any, tmp_path: Path
) -> None:
    ships("1.26.0")
    install_version(app, tmp_path, "1.15.0")
    (tmp_path / "app").mkdir()
    (tmp_path / "app" / "settings.json").write_text("{not json", "utf-8")

    assert ok(app.library_update())["version"] == "1.26.0"


def named_library(example: Path) -> Path:
    """The example project on the installed library it names, not its own copy."""
    text = example.read_text("utf-8")
    example.write_text(text.replace("  file: library.yaml\n", ""), "utf-8")
    return example


def test_a_project_row_says_which_library_it_uses_when_another_version_is_active(
    app: api.Api, example: Path, tmp_path: Path
) -> None:
    named_library(example)
    before = example.read_bytes()
    install_version(app, tmp_path, "1.99.0")

    (row,) = ok(app.list_projects())
    page = ok(app.open_project(str(example)))

    uses = f"Uses {SHIPPED_NAME} {LIBRARY['version']}; 1.99.0 is installed"
    assert row["library"]["uses"] == uses
    assert page["library"]["uses"] == uses
    assert row["library"]["version"] == LIBRARY["version"]  # the build still uses this one
    assert example.read_bytes() == before


def test_a_project_row_says_nothing_more_when_its_library_is_the_active_one(
    app: api.Api, example: Path, tmp_path: Path
) -> None:
    named_library(example)
    install_version(app, tmp_path, LIBRARY["version"])

    (row,) = ok(app.list_projects())

    assert row["library"]["uses"] is None


def test_a_project_row_says_when_its_library_is_not_installed(app: api.Api, example: Path) -> None:
    named_library(example)

    (row,) = ok(app.list_projects())

    assert row["library"]["uses"] == (
        f"Uses {SHIPPED_NAME} {LIBRARY['version']}, which is not installed"
    )


def test_a_project_on_its_own_library_file_names_no_installed_version(
    app: api.Api, example: Path, tmp_path: Path
) -> None:
    install_version(app, tmp_path, "1.99.0")

    (row,) = ok(app.list_projects())

    assert row["library"]["uses"] is None


# -- Project page --


def test_open_project_returns_the_project_page(app: api.Api, example: Path) -> None:
    page = ok(app.open_project(str(example)))

    assert page["project"]["name"] == EXAMPLE_NAME
    assert page["defaults"]["constants"]["dc_voltage_v"] == 125
    assert page["defaults"]["spares"]["rack_u_reserved"] == 10
    assert [d["key"] for d in page["documents"]] == ["gis01-bom", "gis01-power", "gis01-heat"]
    assert page["substations"][0]["name"]
    assert page["substations"][0]["file"].endswith("substation.yaml")
    assert page["problems"] == []


def test_open_project_with_errors_returns_located_problems(app: api.Api, example: Path) -> None:
    substation = example.parent / "substations" / "gis01" / "substation.yaml"
    substation.write_text("substation: {id: gis01}\n", "utf-8")

    page = ok(app.open_project(str(example)))

    assert page["project"]["name"] == EXAMPLE_NAME
    assert page["problems"]
    problem = page["problems"][0]
    assert set(problem) == {
        *("file", "line", "location", "message"),
        *("level", "label", "where", "panel_name"),  # polish-v07 N11.22, as Checks names it
    }
    assert problem["file"] == str(substation)


def test_n11_22_the_project_page_names_a_problem_by_its_field_its_substation_and_its_place(
    app: api.Api, example: Path
) -> None:
    file = example.parent / "substations" / "gis01" / "substation.yaml"
    file.write_text(file.read_text("utf-8").replace("ied_count: 40", "ied_count: lots"), "utf-8")

    page = ok(app.open_project(str(example)))

    (found,) = [p for p in page["problems"] if p["location"] == "network.ied_count"]
    assert (found["level"], found["label"], found["where"]) == (
        "error",
        "Field IEDs",
        "GIS Substation, Parts",
    )


def test_n11_22_the_project_page_names_an_unknown_key_by_its_file_and_line(
    app: api.Api, example: Path
) -> None:
    """A key no screen names keeps its key (``location``), its file and its line; a
    substation's file follows that substation's name."""
    file = example.parent / "substations" / "gis01" / "substation.yaml"
    file.write_text(file.read_text("utf-8") + "not_a_field: 1\n", "utf-8")
    line = len(file.read_text("utf-8").splitlines())

    in_substation = ok(app.open_project(str(example)))["problems"]
    example.write_text(example.read_text("utf-8") + "libary: 1\n", "utf-8")
    own = len(example.read_text("utf-8").splitlines())
    in_project = ok(app.open_project(str(example)))["problems"]

    named = {p["location"]: (p["label"], p["where"]) for p in in_substation + in_project}
    assert named["not_a_field"] == (None, f"GIS Substation, substation.yaml, line {line}")
    assert named["libary"] == (None, f"project.yaml, line {own}")


def test_a_substation_that_does_not_load_keeps_its_name(app: api.Api, example: Path) -> None:
    """Audit 2026-10-31 APP-14: the top bar and the switcher show the name, not the folder."""
    file = example.parent / "substations" / "gis01" / "substation.yaml"
    text = file.read_text("utf-8")
    file.write_text(text.replace("part_id: RST2228-L2,", "part_id: NOPE,"), "utf-8")

    page = ok(app.open_project(str(example)))

    assert page["problems"]
    (row,) = page["substations"]
    assert row["id"] == "gis01"
    assert row["name"] == "GIS Substation"


def test_layout_heights_are_assumed_until_written_or_confirmed(app: api.Api, example: Path) -> None:
    """Audit 2026-10-31 APP-19: waist height and rack start on the project Overview."""
    layout = ["defaults", "layout"]
    page = ok(app.open_project(str(example)))
    assert page["defaults"]["layout"] == {"waist_height_mm": 1000, "rack_start_mm": 200}
    assert page["layout_assumed"] == {"waist_height_mm": "default", "rack_start_mm": "default"}

    page = ok(app.set_project_field(str(example), [*layout, "waist_height_mm"], 1100))
    assert page["defaults"]["layout"]["waist_height_mm"] == 1100
    assert page["layout_assumed"] == {"rack_start_mm": "default"}

    text = example.read_text("utf-8")
    marked = "    waist_height_mm: 1100\n    rack_start_mm: 250  # ASSUMED"
    example.write_text(text.replace("    waist_height_mm: 1100", marked), "utf-8")
    page = ok(app.open_project(str(example)))
    assert page["layout_assumed"] == {"rack_start_mm": "marked"}

    page = ok(app.confirm_project_field(str(example), [*layout, "rack_start_mm"]))
    assert page["layout_assumed"] == {}


def test_open_project_on_a_missing_file_is_an_io_error(app: api.Api, tmp_path: Path) -> None:
    assert error_kind(app.open_project(str(tmp_path / "nowhere" / "project.yaml"))) == "io"


def test_choose_project_folder_returns_its_project_file(
    app: api.Api, window: FakeWindow, example: Path
) -> None:
    window.answers.append((str(example.parent),))

    assert ok(app.choose_project_folder()) == str(example)
    assert window.asked[0]["dialog_type"] == 20  # folder


def test_choose_project_folder_without_a_project_file_says_so(
    app: api.Api, window: FakeWindow, tmp_path: Path
) -> None:
    window.answers.append((str(tmp_path),))

    assert error_kind(app.choose_project_folder()) == "not_a_project"


def test_choose_project_folder_cancelled_is_none(app: api.Api, window: FakeWindow) -> None:
    window.answers.append(None)

    assert ok(app.choose_project_folder()) is None


# -- Backup and share --


def test_export_writes_where_the_save_dialog_says(
    app: api.Api, window: FakeWindow, example: Path, tmp_path: Path
) -> None:
    target = tmp_path / "out" / "shared.bomproj"
    target.parent.mkdir()
    window.answers.append((str(target),))

    exported = ok(app.export_project(str(example)))

    assert exported["path"] == str(target)
    assert exported["size"] == target.stat().st_size > 0
    assert window.asked[0]["dialog_type"] == 30  # save
    assert window.asked[0]["save_filename"].startswith(EXAMPLE_ID)
    assert window.asked[0]["save_filename"].endswith(".bomproj")


def test_export_cancelled_writes_nothing(app: api.Api, window: FakeWindow, example: Path) -> None:
    window.answers.append(None)

    assert ok(app.export_project(str(example))) is None


def test_back_up_now_then_list_backups(app: api.Api, example: Path) -> None:
    saved = ok(app.backup_project(str(example)))

    (backup,) = ok(app.list_backups(str(example)))
    assert backup["path"] == saved["path"]
    assert backup["project_id"] == EXAMPLE_ID
    assert backup["library_version"] == LIBRARY["version"]
    assert backup["size"] > 0
    assert backup["problem"] is None


def test_import_review_of_a_project_already_on_this_pc_warns_and_can_replace(
    app: api.Api, window: FakeWindow, example: Path, tmp_path: Path
) -> None:
    target = tmp_path / "shared.bomproj"
    window.answers.append((str(target),))
    ok(app.export_project(str(example)))

    preview = ok(app.preview_project_import(str(target)))

    assert preview["can_import"] is True
    assert preview["exists"] is True
    assert preview["project_id"] == EXAMPLE_ID
    assert preview["file_name"] == "shared.bomproj"
    assert error_kind(app.import_project(str(target))) == "project_exists"
    result = ok(app.import_project(str(target), True))
    assert result["replaced"] is True
    assert result["backup"]
    assert result["project_file"] == str(example)


def test_import_review_offers_a_free_id_to_keep_both(
    app: api.Api, window: FakeWindow, example: Path, tmp_path: Path
) -> None:
    target = tmp_path / "shared.bomproj"
    window.answers.append((str(target),))
    ok(app.export_project(str(example)))

    preview = ok(app.preview_project_import(str(target)))
    result = ok(app.import_project(str(target), False, preview["suggested_id"]))

    assert preview["suggested_id"]
    assert preview["suggested_id"] != EXAMPLE_ID
    assert result["replaced"] is False
    assert result["manifest"]["project_id"] == preview["suggested_id"]
    ids = sorted(p["id"] for p in ok(app.list_projects()))
    assert ids == sorted([EXAMPLE_ID, preview["suggested_id"]])


def test_keep_both_under_an_id_that_is_taken_is_refused(
    app: api.Api, window: FakeWindow, example: Path, tmp_path: Path
) -> None:
    target = tmp_path / "shared.bomproj"
    window.answers.append((str(target),))
    ok(app.export_project(str(example)))

    assert error_kind(app.import_project(str(target), False, EXAMPLE_ID)) == "project_exists"


def test_import_into_an_empty_workspace(app: api.Api, window: FakeWindow, tmp_path: Path) -> None:
    source = copy_example(tmp_path / "colleague" / EXAMPLE_ID)
    target = tmp_path / "from-colleague.bomproj"
    window.answers.append((str(target),))
    ok(app.export_project(str(source)))
    shutil.rmtree(source.parent)

    preview = ok(app.preview_project_import(str(target)))
    result = ok(app.import_project(str(target)))

    assert preview["exists"] is False
    assert result["replaced"] is False
    assert [p["id"] for p in ok(app.list_projects())] == [EXAMPLE_ID]


def test_restore_a_backup(app: api.Api, example: Path) -> None:
    saved = ok(app.backup_project(str(example)))
    (example.parent / "notes.txt").write_text("changed after the backup", "utf-8")

    preview = ok(app.preview_backup_restore(saved["path"]))
    result = ok(app.restore_backup(saved["path"]))

    assert preview["can_import"] is True
    assert preview["exists"] is True
    assert result["replaced"] is True
    assert not (example.parent / "notes.txt").exists()


def test_a_restore_over_a_folder_in_use_is_refused_in_words(
    app: api.Api, example: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    saved = ok(app.backup_project(str(example)))
    real_replace = os.replace

    def held(src: str | Path, dst: str | Path) -> None:  # as Windows does for an open workbook
        if Path(dst).name.startswith(".replaced-"):
            raise PermissionError(13, "Access is denied", str(src))
        real_replace(src, dst)

    monkeypatch.setattr(os, "replace", held)
    envelope = app.restore_backup(saved["path"])

    assert error_kind(envelope) == "invalid_project"
    message = envelope["error"]["message"]  # type: ignore[index]
    assert "is in use by another program" in message
    assert "Access is denied" not in message
    assert [p.name for p in (example.parent / "Backups").iterdir()] == [Path(saved["path"]).name]


def test_restore_review_refuses_a_backup_outside_its_backups_folder(
    app: api.Api, example: Path, tmp_path: Path
) -> None:
    saved = ok(app.backup_project(str(example)))
    moved = tmp_path / "moved.bomproj"
    shutil.copy(saved["path"], moved)

    preview = ok(app.preview_backup_restore(str(moved)))

    assert preview["can_import"] is False
    assert preview["checks"][0]["id"] == "location"
    assert preview["checks"][0]["status"] == "failed"


def test_show_in_folder_selects_the_file_in_explorer_on_windows(tmp_path: Path) -> None:
    target = tmp_path / "a backup.bomproj"
    target.write_bytes(b"x")
    ran: list[list[str]] = []
    api.reveal(target, platform="win32", run=ran.append)
    assert ran == [["explorer", f"/select,{target}"]]


@pytest.mark.parametrize(("platform", "opener"), [("darwin", "open"), ("linux", "xdg-open")])
def test_show_in_folder_opens_the_folder_elsewhere(
    tmp_path: Path, platform: str, opener: str
) -> None:
    target = tmp_path / "x.bomproj"
    target.write_bytes(b"x")
    ran: list[list[str]] = []
    api.reveal(target, platform=platform, run=ran.append)
    assert ran == [[opener, str(tmp_path)]]


def test_show_in_folder_refuses_a_backup_deleted_since_it_was_listed(
    app: api.Api, example: Path
) -> None:
    ran: list[Path] = []
    app._reveal = ran.append
    saved = ok(app.backup_project(str(example)))
    Path(saved["path"]).unlink()

    envelope = app.show_in_folder(saved["path"])

    assert envelope["ok"] is False
    assert envelope["error"]["kind"] == "io"  # type: ignore[index]
    assert ran == []


def test_show_in_folder_reveals_the_files_the_app_listed(app: api.Api, example: Path) -> None:
    ran: list[Path] = []
    app._reveal = ran.append
    saved = ok(app.backup_project(str(example)))
    (listed,) = ok(app.list_backups(str(example)))
    ok(app.list_projects())

    for path in (saved["path"], listed["path"], str(example)):
        ok(app.show_in_folder(path))

    assert ran == [Path(saved["path"]), Path(listed["path"]), example]


def test_show_in_folder_refuses_a_path_the_app_did_not_list(app: api.Api, tmp_path: Path) -> None:
    ran: list[Path] = []
    app._reveal = ran.append
    other = tmp_path / "anything.exe"
    other.write_bytes(b"x")

    envelope = app.show_in_folder(str(other))

    assert envelope["ok"] is False
    assert envelope["error"]["kind"] == "not_listed"  # type: ignore[index]
    assert ran == []


def test_recent_projects_live_in_the_app_home(app: api.Api, tmp_path: Path) -> None:
    elsewhere = copy_example(tmp_path / "elsewhere")

    ok(app.open_project(str(elsewhere)))

    assert (tmp_path / "app" / "recent-projects.json").is_file()


def test_app_home_defaults_next_to_the_libraries_not_beside_an_overridden_one() -> None:
    windows = {"LOCALAPPDATA": r"C:\Users\ali\AppData\Local", "BOMGEN_LIBRARY_HOME": r"D:\libs"}

    assert api.default_app_home(windows, platform="win32") == Path(
        windows["LOCALAPPDATA"], "bomgen", "app"
    )
    assert api.default_app_home({"BOMGEN_APP_HOME": "/x"}) == Path("/x")
    assert api.default_app_home({"XDG_DATA_HOME": "/d"}, platform="linux") == Path("/d/bomgen/app")


def test_a_project_opens_when_the_recent_list_cannot_be_written(
    app: api.Api, tmp_path: Path
) -> None:
    (tmp_path / "app").write_text("a file where the folder should be", "utf-8")
    elsewhere = copy_example(tmp_path / "elsewhere")

    page = ok(app.open_project(str(elsewhere)))

    assert page["id"] == EXAMPLE_ID
