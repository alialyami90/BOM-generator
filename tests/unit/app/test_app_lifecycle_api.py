"""Creating, renaming and deleting projects and substations in the app (plan M17d, ADR 0021).

The writers are tested in the io tests; these cover the bridge: ids from names, what the page
gets back, the recent list and the backups a delete leaves.
"""

import json
import os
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
    package = tmp_path / "lib.bomlib"
    pack(EXAMPLES / "library.yaml", package, name="psa-devices", version="1.0.0")
    LibraryStore(tmp_path / "libraries").import_package(package)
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


def refused(envelope: dict[str, object]) -> dict[str, str]:
    assert envelope["ok"] is False, envelope
    return envelope["error"]  # type: ignore[return-value]


def test_new_project_dialog_offers_installed_versions_and_the_folder(
    app: api.Api, tmp_path: Path
) -> None:
    form = ok(app.new_project_form("North Gas Plant"))
    assert form["folder"] == str(tmp_path / "workspace" / "north-gas-plant")
    assert form["library"] == {"name": "psa-devices", "version": "1.0.0"}
    assert form["versions"] == ["1.0.0"]


def test_a_new_project_is_written_in_the_workspace_with_its_first_substation(
    app: api.Api, tmp_path: Path
) -> None:
    made = ok(app.create_project("North Gas Plant", "Aramco", "1.0.0", "GIS Building 1"))
    file = Path(made["project_file"])
    assert file == tmp_path / "workspace" / "north-gas-plant" / "project.yaml"
    assert made["substation"] == "gis-building-1"
    data = read_yaml(file).data
    assert data["project"]["client"] == "Aramco"
    assert data["library"] == {"name": "psa-devices", "version": "1.0.0"}
    assert data["substations"] == ["substations/gis-building-1/substation.yaml"]
    assert any(p["file"] == str(file) for p in ok(app.list_projects()))


def test_a_new_project_without_a_name_is_refused(app: api.Api) -> None:
    assert refused(app.create_project("  ", None, "1.0.0", None))["kind"] == "invalid_edit"


def test_a_new_substation_takes_its_folder_from_the_name(app: api.Api, project: Path) -> None:
    made = ok(app.create_substation(str(project), "Substation 2", None))
    assert made["id"] == "substation-2"
    assert (project.parent / "substations" / "substation-2" / "substation.yaml").is_file()


def test_a_copied_substation_keeps_the_panels(app: api.Api, project: Path) -> None:
    made = ok(app.create_substation(str(project), "GIS 02", "gis01"))
    folder = project.parent / "substations" / made["id"]
    assert sorted(p.name for p in folder.rglob("*.yaml")) == sorted(
        p.name for p in (project.parent / "substations" / "gis01").rglob("*.yaml")
    )


def test_a_substation_name_whose_folder_exists_gets_a_free_id(app: api.Api, project: Path) -> None:
    assert ok(app.create_substation(str(project), "gis01", None))["id"] == "gis01-2"


def test_rename_changes_the_name_not_the_folder(app: api.Api, project: Path) -> None:
    ok(app.rename_substation(str(project), "gis01", "GIS Building A"))
    file = project.parent / "substations" / "gis01" / "substation.yaml"
    assert read_yaml(file).data["substation"]["name"] == "GIS Building A"
    ok(app.rename_project(str(project), "Renamed project"))
    assert read_yaml(project).data["project"]["name"] == "Renamed project"
    assert read_yaml(project).data["project"]["id"] == "jfgp2-pkg3"


def test_an_empty_name_is_refused_on_rename(app: api.Api, project: Path) -> None:
    assert refused(app.rename_project(str(project), " "))["kind"] == "invalid_edit"


def test_deleting_a_substation_saves_a_backup_first(app: api.Api, project: Path) -> None:
    made = ok(app.create_substation(str(project), "Spare", None))
    deleted = ok(app.delete_substation(str(project), made["id"]))
    assert Path(deleted["backup"]).is_file()
    assert not (project.parent / "substations" / made["id"]).exists()


def test_deleting_a_project_keeps_a_restorable_file_and_drops_it_from_the_list(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    deleted = ok(app.delete_project(str(project)))
    saved = Path(deleted["saved"])
    assert saved.is_file()
    assert saved.parent == tmp_path / "app" / "deleted-projects"
    assert not project.parent.exists()
    assert all(p["file"] != str(project) for p in ok(app.list_projects()))


def test_deleting_a_project_in_a_git_folder_is_refused_with_the_reason(
    app: api.Api, project: Path
) -> None:
    (project.parent / ".git").mkdir()
    error = refused(app.delete_project(str(project)))
    assert error["kind"] == "edit_refused"
    assert ".git" in error["message"]
    assert project.is_file()


def test_a_deleted_project_is_listed_for_30_days(app: api.Api, project: Path) -> None:
    """APP-26: Home keeps "Restore deleted project" for 30 days (docs/ui/editing.md)."""
    saved = Path(ok(app.delete_project(str(project)))["saved"])

    [row] = ok(app.deleted_projects())
    assert row["file"] == str(saved)
    assert row["name"] == "jfgp2-pkg3"
    assert row["deleted"]
    old = saved.stat().st_mtime - 31 * 24 * 3600
    os.utime(saved, (old, old))
    assert ok(app.deleted_projects()) == []
    assert saved.is_file()  # hidden, not removed


def test_restoring_a_deleted_project_brings_it_back_and_takes_it_off_the_list(
    app: api.Api, project: Path
) -> None:
    saved = ok(app.delete_project(str(project)))["saved"]

    restored = ok(app.restore_deleted_project(saved))
    assert Path(restored["project_file"]) == project
    assert project.is_file()
    assert ok(app.deleted_projects()) == []


def test_file_stamps_name_each_project_file_with_its_modified_time(
    app: api.Api, project: Path
) -> None:
    """APP-25: the page compares these when the window comes back into focus."""
    stamps = ok(app.file_stamps(str(project)))
    assert "project.yaml" in stamps
    assert "substations/gis01/substation.yaml" in stamps
    assert "substations/gis01/panels/ws.yaml" in stamps
    substation = project.parent / "substations" / "gis01" / "substation.yaml"
    later = substation.stat().st_mtime + 5
    os.utime(substation, (later, later))
    again = ok(app.file_stamps(str(project)))
    assert again["substations/gis01/substation.yaml"] != stamps["substations/gis01/substation.yaml"]
    assert again["project.yaml"] == stamps["project.yaml"]


# --- the New substation dialog's setup step (plan M51) ---


def test_new_substation_form_gives_the_seeds_without_a_previous_substation(
    app: api.Api, tmp_path: Path
) -> None:
    made = ok(app.create_project("North Gas Plant", None, "1.0.0", None))
    form = ok(app.new_substation_form(str(made["project_file"]), "GIS 02"))
    assert form["previous"] is None
    assert form["defaults"] == form["seeds"]
    assert form["seeds"]["cabinet_number"] == "GIS-02-PSA-{n:04d}"
    assert form["seeds"]["documents"]["bom"]["doc_no"] == "TBD"


def test_new_substation_form_prefills_from_previous(app: api.Api, project: Path) -> None:
    sub = project.parent / "substations" / "gis01" / "substation.yaml"
    text = sub.read_text("utf-8")
    previous = read_yaml(sub).data["generated_panels"]
    form = ok(app.new_substation_form(str(project), "GIS 02"))
    assert form["previous"] == "gis01"
    defaults = form["defaults"]
    assert defaults["cabinet_name"] == previous["cabinet_name"]
    assert defaults["tag_prefix"] == previous["tag_prefix"]
    assert defaults["enclosure"]["make"] == previous["enclosure"]["make"]
    # the previous substation's id in its cabinet number becomes the new one's
    old = str(previous["cabinet_number"])
    assert defaults["cabinet_number"] == old.replace("GIS01", "GIS-02")
    assert defaults["documents"] == form["seeds"]["documents"]  # numbers are per substation
    assert sub.read_text("utf-8") == text


def test_create_substation_writes_the_setup(app: api.Api, project: Path) -> None:
    setup = {
        "cabinet_name": "SCADA Cabinet {n}",
        "documents": {"bom": {"doc_no": "X-001", "issue_date": "2026-11-03"}},
    }
    made = ok(app.create_substation(str(project), "GIS 02", None, setup))
    data = read_yaml(project.parent / "substations" / made["id"] / "substation.yaml").data
    assert data["generated_panels"]["cabinet_name"] == "SCADA Cabinet {n}"
    entry = next(d for d in read_yaml(project).data["documents"] if d["key"] == "gis-02-bom")
    assert entry["doc_no"] == "X-001"
    assert str(entry["issue_date"]) == "2026-11-03"


# --- substation templates (plan M55) ---


def test_save_a_template_and_start_a_substation_from_it(app: api.Api, project: Path) -> None:
    from bomgen.io.loader import load_project

    saved = ok(app.save_template(str(project), "gis01", "GIS standard", "Two LANs"))
    assert saved["templates"] == [
        {"key": "gis-standard", "name": "GIS standard", "description": "Two LANs"}
    ]
    assert ok(app.list_templates(str(project))) == saved["templates"]
    made = ok(app.create_substation(str(project), "GIS 02", None, None, "gis-standard"))
    ok(app.set_substation_field(str(project), made["id"], ["network", "ied_count"], 40))
    ok(app.generate_panels(str(project), made["id"]))
    loaded = {s.substation.substation.id: s for s in load_project(project).substations}
    new, old = loaded[made["id"]], loaded["gis01"]
    generated = {"psa1", "psa2", "psa3"}

    def parts(sub: Any) -> set[str]:
        return {d.part_id for p in sub.panels if p.id in generated for d in p.devices}

    assert parts(new) == parts(old)
    assert new.substation.catalogue_choice == old.substation.catalogue_choice


def test_a_taken_template_name_is_refused(app: api.Api, project: Path) -> None:
    ok(app.save_template(str(project), "gis01", "GIS standard", None))
    error = refused(app.save_template(str(project), "gis01", "GIS standard", None))
    assert error["kind"] == "edit_refused"


# --- N8: the dialog's design basis step (plan M163, ADR 0046) ---


def test_n8_the_basis_step_gets_each_value_with_its_source_and_the_lists(
    app: api.Api, project: Path
) -> None:
    form = ok(app.new_substation_basis(str(project)))
    assert form["previous"] == "GIS Substation"
    assert form["enclosure_from"] == "GIS Substation"
    assert form["design_basis"] == {
        "dc_voltage_v": {"value": 125, "source": "standard"},
        "ac_voltage_v": {"value": 230, "source": "standard"},
        "time_sync": {"value": None, "source": None},
        "purdue_scope": {"value": None, "source": None},
        "vendor_list": {"value": None, "source": None},
    }
    assert form["vendor_lists"] == []


def test_n8_a_refused_basis_value_is_named_at_its_field(app: api.Api, project: Path) -> None:
    values = {"dc_voltage_v": "0", "ac_voltage_v": "230"}
    assert ok(app.check_new_substation_basis(values)) == {
        "dc_voltage_v": "Enter a voltage above 0, for example 125."
    }
    assert ok(app.check_new_substation_basis({"dc_voltage_v": "110"})) == {}


def test_n8_the_page_says_which_values_are_assumed_and_confirm_drops_them(
    app: api.Api, project: Path
) -> None:
    setup = {
        "cabinet_name": "SCADA Cabinet {n}",
        "design_basis": {"dc_voltage_v": "125", "ac_voltage_v": "230", "time_sync": ""},
        "confirmed": ["ac_voltage_v"],
    }
    made = ok(app.create_substation(str(project), "GIS 02", None, setup))
    page = ok(app.parts_page(str(project), made["id"]))
    assert page["design_basis"]["assumed"] == ["dc_voltage_v"]
    assert page["design_basis"]["filled_in"] == "filled in with the standard values"
    page = ok(app.confirm_design_basis(str(project), made["id"], ["dc_voltage_v"]))
    assert page["design_basis"]["assumed"] == []
    assert page["design_basis"]["written"]["dc_voltage_v"] == 125
    gis01 = ok(app.parts_page(str(project), "gis01"))["design_basis"]
    assert (gis01["assumed"], gis01["filled_in"]) == ([], None)
