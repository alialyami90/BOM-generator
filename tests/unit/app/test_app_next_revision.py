"""Start the next revision on Build (plan M170, gap-closure N15): after an issue, one action
sets a new revision and issue date on every document of the substation, so Build as issued
can record the next issue; Undo writes the register back as it was."""

import json
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import openpyxl
import pytest

from bomgen.app import api
from bomgen.io.fields import assumed_fields
from bomgen.io.yaml_source import read_yaml

EXAMPLES = Path(__file__).parents[3] / "examples"
SUBSTATION = Path("substations") / "gis01" / "substation.yaml"
TODAY = date.today().isoformat()
DOCS = ("gis01-bom", "gis01-power", "gis01-heat")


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


def refused(envelope: dict[str, object]) -> tuple[str, str]:
    assert envelope["ok"] is False, envelope
    error: dict[str, str] = envelope["error"]  # type: ignore[assignment]
    return error["kind"], error["message"]


def issue(app: api.Api, project: Path, description: str = "For review") -> Any:
    folder = project.parent / "substations" / "gis01" / "out"
    return ok(app.build_workbook(str(project), "gis01", str(folder), issue=description))


def register(project: Path) -> list[dict[str, Any]]:
    return [dict(d) for d in read_yaml(project).data["documents"]]


def start(app: api.Api, project: Path, day: str = TODAY, **revs: str) -> dict[str, object]:
    chosen = {"gis01-bom": "03", "gis01-power": "01", "gis01-heat": "01"} | {
        key.replace("_", "-"): rev for key, rev in revs.items()
    }
    return app.start_next_revision(str(project), "gis01", chosen, day)


def test_m170_the_dialog_lists_each_document_with_its_rev_now_and_next(
    app: api.Api, project: Path
) -> None:
    issue(app, project)
    page = ok(app.next_revision(str(project), "gis01"))

    assert page["today"] == TODAY
    assert [d["key"] for d in page["documents"]] == list(DOCS)
    bom, power, _heat = page["documents"]
    assert bom == {
        "key": "gis01-bom",
        "name": "VD-EL0009-861GISPSA-001",  # ADR 0045: the title, else the number
        "doc_no": "VD-EL0009-861GISPSA-001",
        "rev": "02",
        "issue_date": "2026-10-28",
        "next": "03",
        "main": True,
    }
    assert (power["rev"], power["next"], power["main"]) == ("00", "01", False)


def test_m170_a_titled_document_is_named_by_its_title(app: api.Api, project: Path) -> None:
    ok(app.set_project_field(str(project), ["documents", 0, "title"], "BOM sheets"))
    assert ok(app.next_revision(str(project), "gis01"))["documents"][0]["name"] == "BOM sheets"


def test_m170_a_revision_no_rule_advances_is_asked_for(app: api.Api, project: Path) -> None:
    ok(app.set_project_field(str(project), ["documents", 1, "rev"], "Z"))
    power = ok(app.next_revision(str(project), "gis01"))["documents"][1]
    assert (power["rev"], power["next"]) == ("Z", None)


def test_m170_starting_writes_every_document_and_build_can_issue_again(
    app: api.Api, project: Path
) -> None:
    issue(app, project)
    reply = ok(start(app, project))

    rows = register(project)
    assert [(d["rev"], str(d["issue_date"])) for d in rows] == [
        ("03", TODAY),
        ("01", TODAY),
        ("01", TODAY),
    ]
    assert assumed_fields(project) == []  # the engineer stated the date
    target = reply["target"]
    assert target["revision"] == "03"
    assert target["file_name"] == "VD-EL0009-861GISPSA-001_PSA_BOM_Rev03.xlsx"
    assert target["issue"]["refusal"] is None
    assert target["issue"]["last"] == {"rev": "02", "date": TODAY}
    assert target["issue"]["issued"] is None
    assert reply["target"] == ok(app.build_target(str(project), "gis01"))

    second = issue(app, project, "For approval")
    assert second["issued"]["rev"] == "03"
    records = read_yaml(project.parent / SUBSTATION).data["issues"]
    assert [(r["rev"], r["description"]) for r in records] == [
        ("02", "For review"),
        ("03", "For approval"),
    ]


def history(path: str) -> list[tuple[Any, ...]]:
    """The Revision History sheet's rows: rev, date, description."""
    sheet = openpyxl.load_workbook(path)["Revision History"]
    rows = (tuple(c.value for c in row[:3]) for row in sheet.iter_rows())
    return [row for row in rows if row[0] in ("02", "03")]


def test_m170_the_revision_history_sheet_after_two_issues(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    """The sheet is as before: the issued workbook is written before its record, so Rev 03's
    own workbook shows Rev 03 as the current revision, with the register's date and no
    description; the next build lists both records."""
    issue(app, project)
    ok(start(app, project, day="2026-12-01"))
    second = issue(app, project, "For approval")["path"]
    draft = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))["path"]

    assert [(rev, text) for rev, _day, text in history(second)] == [
        ("02", "For review"),
        ("03", None),
    ]
    assert str(history(second)[1][1]).startswith("2026-12-01")
    assert [(rev, text) for rev, _day, text in history(draft)] == [
        ("02", "For review"),
        ("03", "For approval"),
    ]


def test_m170_the_date_is_the_one_the_engineer_gives(app: api.Api, project: Path) -> None:
    issue(app, project)
    ok(start(app, project, day="2026-12-01"))
    assert {str(d["issue_date"]) for d in register(project)} == {"2026-12-01"}


def test_m170_a_document_may_keep_its_revision(app: api.Api, project: Path) -> None:
    issue(app, project)
    ok(start(app, project, gis01_heat="00"))
    assert [d["rev"] for d in register(project)] == ["03", "01", "00"]


def test_m170_undo_writes_the_register_back_as_it_was(app: api.Api, project: Path) -> None:
    issue(app, project)
    before = project.read_text("utf-8")
    reply = ok(start(app, project))

    assert reply["before"][0] == {
        "key": "gis01-bom",
        "rev": "02",
        "issue_date": "2026-10-28",
        "assumed": True,
    }
    undone = ok(app.restore_revisions(str(project), "gis01", reply["before"]))

    assert project.read_text("utf-8") == before  # the Assumed marks too
    assert undone["target"]["revision"] == "02"
    assert "Rev 02 is already issued" in undone["target"]["issue"]["refusal"]


def test_m170_a_rev_already_issued_is_refused_and_nothing_is_written(
    app: api.Api, project: Path
) -> None:
    issue(app, project)
    before = project.read_text("utf-8")
    kind, message = refused(start(app, project, gis01_bom="02"))
    assert kind == "already_issued"
    assert message == (
        "Rev 02 of VD-EL0009-861GISPSA-001 is already issued. Give it a revision not issued yet."
    )
    assert project.read_text("utf-8") == before


def test_m170_a_blank_rev_is_refused(app: api.Api, project: Path) -> None:
    kind, message = refused(start(app, project, gis01_power="  "))
    assert kind == "bad_revision"
    assert message == "Type the new revision of VD-EL0009-861GISPSA-002."


@pytest.mark.parametrize("day", ["", "29/11/2026", "2026-13-01"])
def test_m170_a_date_not_written_as_iso_is_refused(app: api.Api, project: Path, day: str) -> None:
    kind, message = refused(start(app, project, day=day))
    assert kind == "bad_date"
    assert message == f"Type the issue date as YYYY-MM-DD, for example {TODAY}."


def test_m170_a_register_that_changed_since_the_dialog_opened_is_refused(
    app: api.Api, project: Path
) -> None:
    revs = {"gis01-bom": "03", "gis01-power": "01"}  # the dialog had two documents
    kind, message = refused(app.start_next_revision(str(project), "gis01", revs, TODAY))
    assert kind == "register_changed"
    assert message == "The register changed since this dialog opened. Close it and open it again."


def test_m170_a_project_with_errors_is_refused(app: api.Api, project: Path) -> None:
    text = (project.parent / SUBSTATION).read_text("utf-8")
    (project.parent / SUBSTATION).write_text(text + "\nnot_a_key: 1\n", encoding="utf-8")
    kind, _ = refused(app.next_revision(str(project), "gis01"))
    assert kind == "has_errors"
    kind, _ = refused(start(app, project))
    assert kind == "has_errors"
