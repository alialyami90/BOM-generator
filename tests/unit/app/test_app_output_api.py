"""Checks and Build endpoints of the desktop app (plan M10d)."""

import csv
import io
import json
import os
import shutil
from datetime import date
from pathlib import Path
from typing import Any

import pytest
import xlsxwriter.workbook

from bomgen import build, pdf
from bomgen.app import api, output
from bomgen.app.projects import load_with_issues
from bomgen.engine.errors import EngineError
from bomgen.io import lifecycle
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.store import LibraryStore
from bomgen.models.report import CheckItem, CheckReport, CheckStatus

EXAMPLES = Path(__file__).parents[3] / "examples"
LIBRARY = read_yaml(EXAMPLES / "project.yaml").data["library"]  # what the example asks for
SUBSTATION = Path("substations") / "gis01" / "substation.yaml"
WORKBOOK = "VD-EL0009-861GISPSA-001_PSA_BOM_Rev02.xlsx"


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


def refused(envelope: dict[str, object]) -> str:
    assert envelope["ok"] is False, envelope
    return envelope["error"]["kind"]  # type: ignore[index,no-any-return]


def edit(file: Path, old: str, new: str) -> None:
    text = file.read_text(encoding="utf-8")
    assert old in text
    file.write_text(text.replace(old, new, 1), encoding="utf-8")


# -- Checks --


def test_checks_on_a_clean_substation_run_the_engine_checks(app: api.Api, project: Path) -> None:
    page = ok(app.run_checks(str(project), "gis01"))

    assert page["problems"] == []
    assert page["engine"]["run"] is True
    items = page["engine"]["items"]
    assert items
    assert {"check", "status", "panel_id", "subject", "message", "values"} <= set(items[0])
    assert {i["status"] for i in items} <= {"pass", "warn", "fail", "skipped"}
    assert page["engine"]["failed"] is any(i["status"] == "fail" for i in items)


def test_checks_and_build_are_blocked_until_the_substation_has_parts(
    app: api.Api, project: Path
) -> None:
    """A blank substation must not read "You can build" (audit APP-8)."""
    lifecycle.create_substation(project, "b", "b")

    checks = ok(app.run_checks(str(project), "b"))
    target = ok(app.build_target(str(project), "b"))

    for problems in (checks["problems"], target["problems"]):
        assert [(p["level"], p["location"]) for p in problems] == [("error", "equipment")]
        assert "Parts" in problems[0]["message"]
    assert checks["engine"]["run"] is False


def test_a_link_no_library_sfp_serves_is_a_problem_on_its_parts_row(
    app: api.Api, project: Path
) -> None:
    """M46: not "The engine stopped", but a located problem Where to fix can open."""
    sub = project.parent / SUBSTATION
    edit(sub, "l2_ports: 1, l2_speed: 100M }", "l2_ports: 1, l2_speed: 10G, l2_media: SM }")
    gps = [e["id"] for e in read_yaml(sub).data["equipment"]].index("gps")

    checks = ok(app.run_checks(str(project), "gis01"))
    target = ok(app.build_target(str(project), "gis01"))

    for problems in (checks["problems"], target["problems"]):
        (problem,) = problems
        assert problem["level"] == "error"
        assert problem["location"] == f"equipment[{gps}].l2_speed"
        assert problem["line"] == 70
        assert problem["message"].startswith("no SFP in the library for 10G SM")
    assert checks["engine"]["run"] is False
    assert checks["engine"]["reason"] == checks["problems"][0]["message"]


def test_n11_14_a_link_no_sfp_serves_names_its_parts_row_by_label_and_part(
    app: api.Api, project: Path
) -> None:
    sub = project.parent / SUBSTATION
    edit(sub, "l2_ports: 1, l2_speed: 100M }", "l2_ports: 1, l2_speed: 10G, l2_media: SM }")

    (problem,) = ok(app.run_checks(str(project), "gis01"))["problems"]

    assert problem["message"] == (
        "no SFP in the library for 10G SM, so the L2 switch cannot take the link of"
        " Time server clock (SEL SEL-2488): pick another speed or media, or add a 10G SM SFP."
    )


def test_n11_14_an_engine_stop_says_the_checks_stopped_and_keeps_the_text_for_copy(
    app: api.Api, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def stops(loaded: object) -> object:
        raise EngineError("psa1: busbar 'x' is not in the library catalogue")

    monkeypatch.setattr(output, "build_bom", stops)
    engine = ok(app.run_checks(str(project), "gis01"))["engine"]

    assert engine["run"] is False
    assert engine["reason"] == "The checks stopped inside the app. Nothing was changed."
    assert engine["detail"] == "psa1: busbar 'x' is not in the library catalogue"


def test_checks_list_input_errors_and_do_not_run_the_engine(app: api.Api, project: Path) -> None:
    edit(project.parent / SUBSTATION, "ied_count: 40", "ied_count: lots")

    page = ok(app.run_checks(str(project), "gis01"))

    assert page["problems"]
    assert {p["level"] for p in page["problems"]} == {"error"}
    assert page["problems"][0]["file"].endswith("substation.yaml")
    assert page["engine"]["run"] is False
    # polish-v07 N11.14, C9: the Not checked row's sentence
    assert page["engine"]["reason"] == "1 error must be fixed before the checks can run."


def _m133_problem(app: api.Api, project: Path, location: str) -> dict[str, Any]:
    """The one problem Checks and Build give at ``location``, the same on both."""
    checks = ok(app.run_checks(str(project), "gis01"))["problems"]
    target = ok(app.build_target(str(project), "gis01"))["problems"]
    found: dict[str, Any]
    (found,) = [p for p in checks if p["location"] == location]
    assert found in target
    return found


def test_n11_13_a_problem_names_its_field_by_label_and_where_it_is(
    app: api.Api, project: Path
) -> None:
    """polish-v07 N11.13: the screen prints the label and the place, never the key or file."""
    edit(project.parent / SUBSTATION, "ied_count: 40", "ied_count: lots")

    found = _m133_problem(app, project, "network.ied_count")

    assert (found["label"], found["where"], found["panel_name"]) == ("Field IEDs", "Parts", None)


def test_n11_13_a_loose_item_is_named_by_its_number_and_part(app: api.Api, project: Path) -> None:
    edit(project.parent / SUBSTATION, "fed_from: psa3", "fed_from: psa9")

    found = _m133_problem(app, project, "loose_material.items[0].fed_from")

    # the example's annunciator, by make and model (docs/ui/states.md section 7)
    where = "Loose material, item 1 (Ultraview NAP-K55)"
    assert (found["label"], found["where"]) == ("Fed from", where)


def test_n11_13_a_problem_in_a_panel_file_names_the_panel(app: api.Api, project: Path) -> None:
    psa1 = project.parent / "substations" / "gis01" / "panels" / "psa1.yaml"
    edit(psa1, "main_mcb_override_a: 16", "main_mcb_override_a: 7")

    found = _m133_problem(app, project, "options.main_mcb_override_a")

    assert found["label"] == "Main MCB rating"
    assert found["where"] == found["panel_name"] == "PSA Cabinet - 001"


def test_n11_13_an_equipment_problem_names_the_parts_row(app: api.Api, project: Path) -> None:
    edit(project.parent / SUBSTATION, "  - id: fopp\n", "  - id: fopp\n    qty: 0\n")

    found = _m133_problem(app, project, "equipment[0].qty")

    where = "Parts, Fibre patch panel (Hubbell FEUR96LCSM)"  # the row as Parts names it (M146)
    assert (found["label"], found["where"]) == ("Qty", where)


def _m133_line(file: Path, text: str) -> int:
    lines = file.read_text(encoding="utf-8").splitlines()
    return next(n for n, line in enumerate(lines, start=1) if line.startswith(text))


def test_n11_13_a_problem_with_no_field_names_its_key_and_its_file_and_line(
    app: api.Api, project: Path
) -> None:
    """A typo in a hand-edited file has no field in words: the key and the file are its
    subject, so where it is reads as the file and its line (the key goes in the message)."""
    file = project.parent / SUBSTATION
    file.write_text(file.read_text(encoding="utf-8") + "not_a_field: 1\n", encoding="utf-8")

    found = _m133_problem(app, project, "not_a_field")

    line = _m133_line(file, "not_a_field: 1")
    assert (found["label"], found["where"], found["panel_name"]) == (
        None,
        f"substation.yaml, line {line}",
        None,
    )


def test_n11_13_an_unknown_key_in_a_panel_file_names_the_panel_and_its_file(
    app: api.Api, project: Path
) -> None:
    psa1 = project.parent / "substations" / "gis01" / "panels" / "psa1.yaml"
    edit(psa1, "  inter_panel_terminals: 40", "  inter_panel_terminals: 40\n  not_a_field: 1")

    found = _m133_problem(app, project, "options.not_a_field")

    line = _m133_line(psa1, "  not_a_field: 1")
    assert (found["label"], found["where"], found["panel_name"]) == (
        None,
        f"PSA Cabinet - 001, panels/psa1.yaml, line {line}",
        "PSA Cabinet - 001",
    )


def test_checks_of_an_unknown_substation_are_refused(app: api.Api, project: Path) -> None:
    assert refused(app.run_checks(str(project), "nope")) == "not_found"


# -- Readiness (plan G9, docs/ui/states.md section 4): one meaning, decided here --

WARNING = {"level": "warning", "file": "s.yaml", "location": "library", "message": "old"}
ERROR = {"level": "error", "file": "s.yaml", "location": "equipment", "message": "no parts"}


def _item(status: str, accepted: str | None = None) -> CheckItem:
    """A check item; ``model_construct`` lets a test use ``skipped``, which G13 adds."""
    known: dict[str, Any] = {s.value: s for s in CheckStatus}
    return CheckItem.model_construct(
        check="airflow",
        status=known.get(status, status),
        panel_id="psa1",
        message="m",
        values={},
        accepted=accepted,
    )


def _report(*statuses: str) -> CheckReport:
    return CheckReport.model_construct(items=tuple(_item(s) for s in statuses))


def test_g9_readiness_is_blocked_by_an_error() -> None:
    assert output.readiness([ERROR, WARNING], None) == {
        "state": "blocked",
        "counts": {"errors": 1, "failed": 0, "warnings": 1, "skipped": 0},
    }


def test_g9_readiness_is_blocked_when_the_engine_stopped_with_no_input_error() -> None:
    """No report and no located error: the engine stopped, so the build cannot run, and its
    stop is the one error the count names."""
    assert output.readiness([WARNING], None)["state"] == "blocked"
    assert output.readiness([WARNING], None)["counts"]["errors"] == 1


def test_g9_readiness_is_do_not_issue_with_a_failed_check_and_no_error() -> None:
    assert output.readiness([], _report("fail", "fail", "warn", "skipped", "pass")) == {
        "state": "do_not_issue",
        "counts": {"errors": 0, "failed": 2, "warnings": 1, "skipped": 1},
    }


def test_g9_readiness_is_partly_checked_with_a_skipped_check_and_no_failure() -> None:
    assert output.readiness([], _report("skipped", "warn", "pass")) == {
        "state": "partly_checked",
        "counts": {"errors": 0, "failed": 0, "warnings": 1, "skipped": 1},
    }


def test_g13_readiness_counts_the_checks_a_skipped_item_stands_for() -> None:
    """ADR 0044: the engine writes one Skipped item for a group and counts its checks in
    ``values["skipped"]``, so the screens' "3 skipped" and the item's own "3 checks skipped"
    agree. An item with no count is one check."""
    group = CheckItem(
        check="design_basis", status=CheckStatus.SKIPPED, message="m", values={"skipped": 3}
    )
    report = CheckReport(items=(group, _item("skipped"), _item("pass")))
    assert output.readiness([], report) == {
        "state": "partly_checked",
        "counts": {"errors": 0, "failed": 0, "warnings": 0, "skipped": 4},
    }


def test_g9_readiness_is_ready_with_only_warnings_left() -> None:
    """Warnings never change Ready; an accepted warning is not counted (ADR 0036)."""
    report = CheckReport.model_construct(
        items=(_item("pass"), _item("warn"), _item("warn", accepted="agreed"))
    )
    assert output.readiness([WARNING], report) == {
        "state": "ready",
        "counts": {"errors": 0, "failed": 0, "warnings": 2, "skipped": 0},
    }


def test_g9_run_checks_and_build_target_give_the_same_readiness(
    app: api.Api, project: Path
) -> None:
    checks = ok(app.run_checks(str(project), "gis01"))
    target = ok(app.build_target(str(project), "gis01"))

    assert checks["readiness"]["state"] in {"ready", "do_not_issue", "partly_checked"}
    assert target["readiness"] == checks["readiness"]
    items = checks["engine"]["items"]
    assert checks["readiness"]["counts"]["failed"] == sum(i["status"] == "fail" for i in items)


def _m143_store(tmp_path: Path) -> LibraryStore:
    return LibraryStore(tmp_path / "libraries")


def _m143_same_readiness(project: Path, store: LibraryStore, substation_id: str) -> Any:
    """Q149 (1) (a): the readiness from the project already loaded is checks_page's own."""
    loaded, issues = load_with_issues(project, store)
    given = output.loaded_readiness(project, substation_id, store, loaded, issues)
    assert given == output.checks_page(project, substation_id, store)["readiness"]
    return given["state"]


def _g13_state_the_design_basis(project: Path) -> None:
    """The example states no design basis; this states what its checks need (ADR 0044)."""
    edit(
        project,
        "substations:",
        "vendor_lists:\n  - { key: avl, name: Client AVL, makes: [Moxa] }\nsubstations:",
    )
    with (project.parent / SUBSTATION).open("a", encoding="utf-8") as f:
        f.write(
            "design_basis:\n  time_sync: gps_clock\n  purdue_scope: [L1, L2, EXT]\n"
            "  vendor_list: avl\n"
        )


def test_q149_a_loaded_project_gives_checks_readiness_for_a_ready_substation(
    project: Path, tmp_path: Path
) -> None:
    _g13_state_the_design_basis(project)
    assert _m143_same_readiness(project, _m143_store(tmp_path), "gis01") == "ready"


def test_g13_the_example_states_no_design_basis_so_it_is_partly_checked(
    project: Path, tmp_path: Path
) -> None:
    """ADR 0044: three design basis checks did not run, and the app says so: never Ready."""
    store = _m143_store(tmp_path)
    assert _m143_same_readiness(project, store, "gis01") == "partly_checked"
    page = output.checks_page(project, "gis01", store)
    assert page["readiness"]["counts"]["skipped"] == 3
    (item,) = [i for i in page["engine"]["items"] if i.status is CheckStatus.SKIPPED]
    assert item.message.startswith("Design basis not stated: 3 checks skipped")


def test_q149_a_loaded_project_gives_checks_readiness_for_a_blocked_substation(
    project: Path, tmp_path: Path
) -> None:
    """Blocked twice: a substation with no parts (the project loads), and one whose file
    has an error (the project does not load)."""
    store = _m143_store(tmp_path)
    lifecycle.create_substation(project, "b", "b")
    assert _m143_same_readiness(project, store, "b") == "blocked"
    edit(project.parent / SUBSTATION, "ied_count: 40", "ied_count: lots")
    assert _m143_same_readiness(project, store, "gis01") == "blocked"
    assert _m143_same_readiness(project, store, "b") == "blocked"


def test_q149_a_loaded_project_gives_checks_readiness_for_a_do_not_issue_substation(
    project: Path, tmp_path: Path
) -> None:
    edit(project, "t_int_c: 25", "t_int_c: 34")  # 1 degree of rise: the airflow fails

    assert _m143_same_readiness(project, _m143_store(tmp_path), "gis01") == "do_not_issue"


def test_q149_one_loaded_project_serves_every_substation_unchanged(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    """The list asks once per substation from one load: each answer is checks_page's."""
    store = _m143_store(tmp_path)
    copy = ok(app.create_substation(str(project), "GIS 02", "gis01"))["id"]
    lifecycle.create_substation(project, "b", "b")
    loaded, issues = load_with_issues(project, store)
    for substation_id in ("gis01", copy, "b", "gis01"):
        given = output.loaded_readiness(project, substation_id, store, loaded, issues)
        assert given == output.checks_page(project, substation_id, store)["readiness"]


def test_g9_a_substation_without_parts_reads_blocked(app: api.Api, project: Path) -> None:
    lifecycle.create_substation(project, "b", "b")

    for page in (ok(app.run_checks(str(project), "b")), ok(app.build_target(str(project), "b"))):
        assert page["readiness"]["state"] == "blocked"
        assert page["readiness"]["counts"]["errors"] == 1


def test_g9_the_build_gives_the_readiness_of_its_own_check_report(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = CheckReport(
        items=tuple(
            CheckItem(check="dc_main", status=s, panel_id="psa1", message="x")
            for s in (CheckStatus.FAIL, CheckStatus.PASS)
        )
    )
    monkeypatch.setattr(build, "check_report", lambda loaded, result: report)

    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))

    assert result["readiness"]["state"] == "do_not_issue"
    assert result["readiness"]["counts"]["failed"] == 1


# -- Build --


def test_build_writes_the_workbook_and_its_check_report(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path / "out")))

    path = Path(result["path"])
    assert path == tmp_path / "out" / WORKBOOK
    assert path.is_file()
    assert result["size"] == path.stat().st_size
    assert result["sheets"][-3:] == ["Power Consumption", "Heat Dissipation", "Heat Calculations"]
    assert result["checks"]["items"]
    report = json.loads(path.with_suffix(".checks.json").read_text(encoding="utf-8"))
    assert len(report["items"]) == len(result["checks"]["items"])
    assert result["revisions"] is None


def test_build_target_gives_the_file_name_and_default_folder(app: api.Api, project: Path) -> None:
    target = ok(app.build_target(str(project), "gis01"))

    assert target["file_name"] == WORKBOOK
    assert target["folder"] == str(project.parent / "substations" / "gis01" / "out")
    assert target["exists"] is False
    assert target["sheets"][0] == {"name": "1", "cabinet": "PSA Cabinet - 001"}
    assert target["sheets"][-1] == {"name": "Heat Calculations", "cabinet": None}
    assert target["revision"] == "02"
    assert target["library"] == {"name": LIBRARY["name"], "version": LIBRARY["version"]}
    assert target["problems"] == []


def test_build_target_counts_the_engine_flags_checks_shows(app: api.Api, project: Path) -> None:
    """Build's Warnings matches Checks (audit APP-12)."""
    items = ok(app.run_checks(str(project), "gis01"))["engine"]["items"]
    flags = sum(1 for item in items if item["status"] == "warn")

    assert flags
    assert ok(app.build_target(str(project), "gis01"))["flags"] == flags


def test_build_does_not_replace_a_file_unless_asked(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    out = str(tmp_path / "out")
    ok(app.build_workbook(str(project), "gis01", out))

    assert refused(app.build_workbook(str(project), "gis01", out)) == "file_exists"
    assert ok(app.build_workbook(str(project), "gis01", out, replace=True))["path"]


def test_build_under_another_name(app: api.Api, project: Path, tmp_path: Path) -> None:
    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path), "gis01 copy.xlsx"))

    assert Path(result["path"]) == tmp_path / "gis01 copy.xlsx"


@pytest.mark.parametrize(
    "name",
    [
        "  ",
        ".xlsx",
        "a/b.xlsx",
        "..\\b.xlsx",
        "book.txt",
        "book.xlsx:stream",
        "a:b.xlsx",
        "CON.xlsx",
        "lpt1.xlsx",
        "nul.old.xlsx",
        "a\x00b.xlsx",
        " book.xlsx",
    ],
)
def test_build_refuses_a_bad_file_name(
    app: api.Api, project: Path, tmp_path: Path, name: str
) -> None:
    assert refused(app.build_workbook(str(project), "gis01", str(tmp_path), name)) == "bad_name"


def test_build_is_blocked_by_input_errors(app: api.Api, project: Path, tmp_path: Path) -> None:
    edit(project.parent / SUBSTATION, "ied_count: 40", "ied_count: lots")

    assert refused(app.build_workbook(str(project), "gis01", str(tmp_path))) == "has_errors"


_M151_STOP = "psa1: busbar 'x' is not in the library catalogue"


@pytest.mark.parametrize(
    ("call", "what"),
    [
        ("build_workbook", "build"),
        ("issue_changes", "build"),
        ("export_summary_csv", "Summary BOM export"),
    ],
)
def test_an_engine_stop_on_build_says_so_in_words_and_keeps_the_engines_text(
    app: api.Api,
    project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    call: str,
    what: str,
) -> None:
    """M151 (Q161): the refusal's first line is the sentence in words, as on Checks; the
    engine's own text, which often names what to fix, is its second line."""

    def stops(*args: object, **kwargs: object) -> object:
        raise EngineError(_M151_STOP)

    monkeypatch.setattr(output, "build_bom", stops)
    monkeypatch.setattr(output, "build_substation", stops)
    args = {
        "build_workbook": (str(tmp_path / "out"),),
        "issue_changes": (),
        "export_summary_csv": (str(tmp_path / "summary.csv"),),
    }[call]
    envelope = getattr(app, call)(str(project), "gis01", *args)

    assert refused(envelope) == "engine"
    assert envelope["error"]["message"] == (
        f"The {what} stopped inside the app. Nothing was changed.\n{_M151_STOP}"
    )


def test_a_workbook_open_in_excel_is_reported_as_open(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Excel holds the old workbook: the writer's move onto it is refused
    def held(*args: object, **kwargs: object) -> None:
        raise PermissionError(13, "The process cannot access the file")

    monkeypatch.setattr(os, "replace", held)

    assert refused(app.build_workbook(str(project), "gis01", str(tmp_path))) == "file_open"


@pytest.mark.parametrize("folder", ["", "relative/out"])
def test_build_needs_a_full_folder_path(app: api.Api, project: Path, folder: str) -> None:
    assert refused(app.build_workbook(str(project), "gis01", folder)) == "bad_folder"


def test_a_previous_issue_that_is_not_a_workbook_is_refused(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    previous = tmp_path / "old.xlsx"
    previous.write_text("not a workbook", encoding="utf-8")

    envelope = app.build_workbook(
        str(project), "gis01", str(tmp_path / "out"), compare=str(previous)
    )

    assert refused(envelope) == "bad_previous"


def test_an_engine_failure_is_refused_with_its_message(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def stops(loaded: object) -> object:
        raise EngineError("no rule for this panel")

    monkeypatch.setattr(build, "build_bom", stops)
    envelope = app.build_workbook(str(project), "gis01", str(tmp_path))

    assert refused(envelope) == "engine"
    assert "no rule for this panel" in envelope["error"]["message"]  # type: ignore[index]


def test_a_failed_check_still_writes_the_workbook(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    failed = CheckReport(
        items=(CheckItem(check="dc_main", status=CheckStatus.FAIL, panel_id="psa1", message="x"),)
    )
    monkeypatch.setattr(build, "check_report", lambda loaded, result: failed)

    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))

    assert Path(result["path"]).is_file()
    assert result["checks"]["failed"] is True


def test_g10_a_build_gives_the_engines_count_of_failed_checks(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Plan G10: Build says "Written with N failed checks"; N is the engine's, not the screen's.
    report = CheckReport(
        items=(
            CheckItem(check="dc_main", status=CheckStatus.FAIL, panel_id="psa1", message="x"),
            CheckItem(check="ac_main", status=CheckStatus.FAIL, panel_id="psa1", message="y"),
            CheckItem(check="dc_main", status=CheckStatus.WARN, panel_id="psa2", message="z"),
            CheckItem(check="dc_main", status=CheckStatus.PASS, panel_id="psa3", message="ok"),
        )
    )
    monkeypatch.setattr(build, "check_report", lambda loaded, result: report)

    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))

    assert result["checks"]["failed_count"] == 2


def test_g10_a_build_with_no_failed_check_counts_none(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report = CheckReport(
        items=(CheckItem(check="dc_main", status=CheckStatus.WARN, panel_id="psa1", message="z"),)
    )
    monkeypatch.setattr(build, "check_report", lambda loaded, result: report)

    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))

    assert result["checks"]["failed"] is False
    assert result["checks"]["failed_count"] == 0


def test_build_compares_with_a_previous_issue(app: api.Api, project: Path, tmp_path: Path) -> None:
    first = ok(app.build_workbook(str(project), "gis01", str(tmp_path / "rev01")))

    result = ok(
        app.build_workbook(str(project), "gis01", str(tmp_path / "rev02"), compare=first["path"])
    )

    assert result["revisions"]["previous"]
    assert isinstance(result["revisions"]["changes"], list)


def test_a_built_workbook_can_be_opened_and_shown(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    opened: list[Path] = []
    app._open = opened.append
    app._reveal = opened.append
    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))

    ok(app.open_file(result["path"]))
    ok(app.show_in_folder(result["path"]))

    assert opened == [Path(result["path"])] * 2


def test_only_listed_files_are_opened(app: api.Api, tmp_path: Path) -> None:
    other = tmp_path / "other.xlsx"
    other.write_bytes(b"x")

    assert refused(app.open_file(str(other))) == "not_listed"


@pytest.mark.parametrize(("platform", "command"), [("darwin", "open"), ("linux", "xdg-open")])
def test_open_uses_the_systems_default_app(tmp_path: Path, platform: str, command: str) -> None:
    ran: list[list[str]] = []
    api.open_with_default_app(tmp_path / "a.xlsx", platform=platform, run=ran.append)
    assert ran == [[command, str(tmp_path / "a.xlsx")]]


def test_open_on_windows_uses_the_file_association(tmp_path: Path) -> None:
    started: list[str] = []
    target = tmp_path / "a, b.xlsx"
    api.open_with_default_app(
        target, platform="win32", run=lambda c: pytest.fail("ran"), start=started.append
    )
    assert started == [str(target)]


def test_a_read_only_folder_is_not_reported_as_an_open_file(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def denied(*args: object, **kwargs: object) -> None:
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(xlsxwriter.workbook, "ZipFile", denied)
    monkeypatch.setattr(os, "access", lambda path, mode: False)

    envelope = app.build_workbook(str(project), "gis01", str(tmp_path))

    assert refused(envelope) == "io"
    assert "read-only" in envelope["error"]["message"]  # type: ignore[index]


def test_a_check_report_that_cannot_be_saved_says_the_workbook_was_written(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    write_text = Path.write_text

    def refuse_json(p: Path, *a: Any, **k: Any) -> int:
        if p.name.endswith(".checks.json"):
            raise OSError(28, "No space left on device")
        return write_text(p, *a, **k)

    monkeypatch.setattr(Path, "write_text", refuse_json)
    envelope = app.build_workbook(str(project), "gis01", str(tmp_path))

    assert refused(envelope) == "io"
    assert "was written" in envelope["error"]["message"]  # type: ignore[index]


# -- Summary BOM (ADR 0035, plan M63) --


def include_summary(project: Path) -> None:
    edit(
        project.parent / SUBSTATION,
        '\n  file_name: "{doc_no}',
        '\n  include: [summary_bom]\n  file_name: "{doc_no}',
    )


def test_build_target_says_whether_the_summary_is_included(app: api.Api, project: Path) -> None:
    assert ok(app.build_target(str(project), "gis01"))["include"] == []
    ok(app.set_substation_field(str(project), "gis01", ["output", "include"], ["summary_bom"]))
    target = ok(app.build_target(str(project), "gis01"))
    assert target["include"] == ["summary_bom"]
    assert target["sheets"][-1] == {"name": "Summary BOM", "cabinet": None}


def test_build_writes_the_summary_when_included(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    include_summary(project)
    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path / "out")))
    assert result["sheets"][-1] == "Summary BOM"


def test_export_summary_csv_writes_the_sheet_rows(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "summary.csv"
    result = ok(app.export_summary_csv(str(project), "gis01", str(out)))
    assert result["path"] == str(out)
    assert result["lines"] == 63
    raw = out.read_bytes()
    assert raw.startswith(b"\xef\xbb\xbf")  # Excel reads the BOM as UTF-8
    rows = list(csv.reader(io.StringIO(raw.decode("utf-8-sig"))))
    assert rows[0] == [
        "SR.NO",
        "DESCRIPTION",
        "QUANTITY",
        "MAKE",
        "MODEL",
        "ORDERING CODE",
        "WHERE USED",
    ]
    mcb = next(r for r in rows if r[5] == "A9F74202")
    assert mcb[2] == "77"
    assert mcb[6].startswith("1: PSA1-C2")
    assert len(rows) == 64


# -- Recorded issues and accepted warnings (ADR 0036, plan M66b) --


def substation_yaml(project: Path) -> dict[str, Any]:
    return read_yaml(project.parent / SUBSTATION).data


def test_build_target_has_no_record_before_the_first_issue(app: api.Api, project: Path) -> None:
    target = ok(app.build_target(str(project), "gis01"))
    assert target["issue"]["refusal"] is None
    assert target["issue"]["record"] is None


def test_build_as_issued_records_the_issue(app: api.Api, project: Path) -> None:
    folder = project.parent / "substations" / "gis01" / "out"
    result = ok(app.build_workbook(str(project), "gis01", str(folder), issue="For review"))

    assert Path(result["path"]).is_file()
    assert result["issued"] == {"rev": "02", "file": f"out/{WORKBOOK}"}
    assert result["not_issued"] is None
    (recorded,) = substation_yaml(project)["issues"]
    assert recorded["rev"] == "02"
    assert recorded["description"] == "For review"
    target = ok(app.build_target(str(project), "gis01"))
    assert target["issue"]["record"] == {"rev": "02", "file": f"out/{WORKBOOK}", "warning": None}
    assert "Rev 02 is already issued" in target["issue"]["refusal"]


def test_a_recorded_rev_is_not_issued_again(app: api.Api, project: Path, tmp_path: Path) -> None:
    ok(app.build_workbook(str(project), "gis01", str(tmp_path / "a"), issue="For review"))
    envelope = app.build_workbook(str(project), "gis01", str(tmp_path / "b"), issue="Again")
    assert refused(envelope) == "already_issued"
    assert not (tmp_path / "b").exists()


def test_build_as_issued_needs_a_description(app: api.Api, project: Path, tmp_path: Path) -> None:
    envelope = app.build_workbook(str(project), "gis01", str(tmp_path), issue="  ")
    assert refused(envelope) == "bad_description"


def test_a_failed_check_writes_the_workbook_but_records_nothing(
    app: api.Api, project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    failed = CheckReport(
        items=(CheckItem(check="dc_main", status=CheckStatus.FAIL, panel_id="psa1", message="x"),)
    )
    monkeypatch.setattr(build, "check_report", lambda loaded, result: failed)

    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path), issue="For review"))

    assert Path(result["path"]).is_file()
    assert result["issued"] is None
    assert result["not_issued"] == "Rev 02 was not recorded as issued."  # docs/ui/states.md 6.1
    assert "issues" not in substation_yaml(project)


def test_the_next_build_compares_with_the_recorded_issue(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    folder = project.parent / "substations" / "gis01" / "out"
    ok(app.build_workbook(str(project), "gis01", str(folder), issue="For review"))

    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path / "next")))

    assert result["revisions"]["previous"] == WORKBOOK
    assert result["record_warning"] is None


def test_a_changed_recorded_file_warns_and_compares_with_nothing(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    folder = project.parent / "substations" / "gis01" / "out"
    ok(app.build_workbook(str(project), "gis01", str(folder), issue="For review"))
    with (folder / WORKBOOK).open("ab") as file:
        file.write(b"edited")

    target = ok(app.build_target(str(project), "gis01"))
    result = ok(app.build_workbook(str(project), "gis01", str(tmp_path / "next")))

    message = f"Rev 02's recorded file out/{WORKBOOK} has changed since it was issued"
    assert target["issue"]["record"]["warning"].startswith(message)
    assert result["record_warning"].startswith(message)
    assert result["revisions"] is None


def test_a_chosen_previous_issue_wins_over_the_record(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    folder = project.parent / "substations" / "gis01" / "out"
    chosen = ok(app.build_workbook(str(project), "gis01", str(tmp_path / "chosen"), "x.xlsx"))
    ok(app.build_workbook(str(project), "gis01", str(folder), issue="For review"))

    result = ok(
        app.build_workbook(str(project), "gis01", str(tmp_path / "next"), compare=chosen["path"])
    )

    assert result["revisions"]["previous"] == "x.xlsx"


# -- The issue line and the last result (plan G11, docs/ui/states.md 5.5) --


def issue_facts(app: api.Api, project: Path) -> dict[str, Any]:
    issue = ok(app.build_target(str(project), "gis01"))["issue"]
    return {key: issue[key] for key in ("issued", "last", "edited")}


def issue_rev_02(app: api.Api, project: Path) -> Any:
    folder = project.parent / "substations" / "gis01" / "out"
    return ok(app.build_workbook(str(project), "gis01", str(folder), issue="For review"))


TODAY = {"rev": "02", "date": date.today().isoformat()}


def test_g11_before_any_issue_the_rev_is_not_issued_yet(app: api.Api, project: Path) -> None:
    assert issue_facts(app, project) == {"issued": None, "last": None, "edited": None}


def test_g11_after_an_issue_nothing_has_changed_since(app: api.Api, project: Path) -> None:
    issue_rev_02(app, project)
    assert issue_facts(app, project) == {"issued": TODAY, "last": TODAY, "edited": False}


def test_g11_a_save_after_the_issue_is_edited_since(app: api.Api, project: Path) -> None:
    issue_rev_02(app, project)
    ok(app.set_substation_field(str(project), "gis01", ["substation", "name"], "GIS 2"))
    assert issue_facts(app, project) == {"issued": TODAY, "last": TODAY, "edited": True}


def test_g11_a_file_edited_behind_the_app_is_edited_since(app: api.Api, project: Path) -> None:
    issue_rev_02(app, project)
    edit(project.parent / SUBSTATION, 'name: "GIS Substation"', 'name: "GIS 2"')
    assert issue_facts(app, project)["edited"] is True


def test_g11_a_comment_is_not_an_edit(app: api.Api, project: Path) -> None:
    """The fingerprint is of the inputs as the engine reads them, not of the file's text."""
    issue_rev_02(app, project)
    edit(project.parent / SUBSTATION, 'name: "GIS Substation"', 'name: "GIS Substation"  # x')
    assert issue_facts(app, project)["edited"] is False


def test_g11_a_new_rev_in_the_register_is_not_issued_yet(app: api.Api, project: Path) -> None:
    issue_rev_02(app, project)
    edit(project, 'rev: "02"', 'rev: "03"')
    assert issue_facts(app, project) == {"issued": None, "last": TODAY, "edited": None}


def test_g11_the_build_says_which_inputs_it_was_built_from(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    """Build clears its last result when the target's inputs are no longer the build's."""
    target = ok(app.build_target(str(project), "gis01"))
    built = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))
    assert built["inputs"] == target["inputs"]
    ok(app.set_substation_field(str(project), "gis01", ["substation", "name"], "GIS 2"))
    assert ok(app.build_target(str(project), "gis01"))["inputs"] != built["inputs"]


def test_g11_an_issue_is_built_from_the_inputs_the_next_target_reads(
    app: api.Api, project: Path
) -> None:
    mark = {"panel_id": "psa1", "tag": L2, "reason": "New firmware"}
    ok(app.set_substation_field(str(project), "gis01", ["revision_marks"], [mark]))
    issued = issue_rev_02(app, project)  # records the issue and clears the mark
    assert issued["inputs"] == ok(app.build_target(str(project), "gis01"))["inputs"]


def first_warning(app: api.Api, project: Path) -> dict[str, Any]:
    items = ok(app.run_checks(str(project), "gis01"))["engine"]["items"]
    return next(i for i in items if i["status"] == "warn")


def test_accept_a_warning_with_a_reason(app: api.Api, project: Path) -> None:
    item = first_warning(app, project)

    page = ok(
        app.accept_warning(
            str(project), "gis01", item["check"], item["panel_id"], item["subject"], "Agreed", "Ali"
        )
    )

    key = ("check", "panel_id", "subject")
    same = next(i for i in page["engine"]["items"] if all(i[k] == item[k] for k in key))
    assert same["accepted"] == "Agreed"
    assert page["unused"] == []
    (accepted,) = substation_yaml(project)["checks"]["accepted"]
    assert accepted["reason"] == "Agreed"
    assert accepted["by"] == "Ali"


def test_an_acceptance_needs_a_reason(app: api.Api, project: Path) -> None:
    item = first_warning(app, project)
    envelope = app.accept_warning(
        str(project), "gis01", item["check"], item["panel_id"], item["subject"], " "
    )
    assert refused(envelope) == "invalid_edit"


def test_an_unused_acceptance_is_listed_until_removed(app: api.Api, project: Path) -> None:
    page = ok(app.accept_warning(str(project), "gis01", "dc_main", "psa1", "gone", "Old"))
    assert page["unused"] == [
        {
            "index": 0,
            "check": "dc_main",
            "panel_id": "psa1",
            "subject": "gone",
            "reason": "Old",
            "panel_name": "PSA Cabinet - 001",  # polish-v07 C12
        }
    ]

    page = ok(app.remove_acceptance(str(project), "gis01", 0))

    assert page["unused"] == []
    assert "checks" not in substation_yaml(project)


def test_an_accepted_warning_leaves_builds_flag_count(app: api.Api, project: Path) -> None:
    flags = ok(app.build_target(str(project), "gis01"))["flags"]
    item = first_warning(app, project)
    ok(
        app.accept_warning(
            str(project), "gis01", item["check"], item["panel_id"], item["subject"], "Ok"
        )
    )
    assert ok(app.build_target(str(project), "gis01"))["flags"] == flags - 1


# --- override reasons (ADR 0040) ---


def override_items(app: api.Api, project: Path) -> list[dict[str, Any]]:
    items = ok(app.run_checks(str(project), "gis01"))["engine"]["items"]
    return [i for i in items if i["check"] == "override"]


def test_the_checks_list_every_override_with_its_automatic_value(
    app: api.Api, project: Path
) -> None:
    items = override_items(app, project)
    main = next(i for i in items if (i["panel_id"], i["subject"]) == ("psa1", "main_mcb"))
    assert main["status"] == "pass"
    assert main["message"] == "16 A instead of the automatic 10 A"
    assert main["values"] == {"automatic": "10 A", "override": "16 A"}


def test_a_reason_on_a_hand_written_panel_goes_to_its_file(app: api.Api, project: Path) -> None:
    ok(app.set_panel_field(str(project), "gis01", "psa1", ["options", "main_mcb_override_a"], 6))
    (item,) = [
        i
        for i in override_items(app, project)
        if (i["panel_id"], i["subject"]) == ("psa1", "main_mcb")
    ]
    assert item["status"] == "warn"

    page = ok(app.set_override_reason(str(project), "gis01", "psa1", "main_mcb", " Feeder is 6 A "))

    item = next(
        i
        for i in page["engine"]["items"]
        if (i["check"], i["panel_id"], i["subject"]) == ("override", "psa1", "main_mcb")
    )
    assert (item["status"], item["values"]["reason"]) == ("pass", "Feeder is 6 A")
    panel = read_yaml(project.parent / "substations" / "gis01" / "panels" / "psa1.yaml").data
    assert panel["options"]["override_reasons"] == {"main_mcb": "Feeder is 6 A"}
    reasons = ok(app.panel_page(str(project), "gis01", "psa1"))["override_reasons"]
    assert reasons == {"main_mcb": "Feeder is 6 A"}

    ok(app.set_override_reason(str(project), "gis01", "psa1", "main_mcb", ""))
    panel = read_yaml(project.parent / "substations" / "gis01" / "panels" / "psa1.yaml").data
    assert "override_reasons" not in panel["options"]


def test_a_spares_reason_goes_to_the_spares_list(app: api.Api, project: Path) -> None:
    code = "6GK6000-8FG51-0AA0"
    ok(app.set_substation_field(str(project), "gis01", ["spares_list", "items", code], 2))

    page = ok(app.set_override_reason(str(project), "gis01", None, f"spares.{code}", "Client's"))

    assert substation_yaml(project)["spares_list"]["reasons"] == {code: "Client's"}
    item = next(i for i in page["engine"]["items"] if i["subject"] == f"spares.{code}")
    assert item["values"]["reason"] == "Client's"


def test_a_panel_reason_needs_its_panel(app: api.Api, project: Path) -> None:
    envelope = app.set_override_reason(str(project), "gis01", None, "main_mcb", "x")
    assert refused(envelope) == "edit_refused"
    assert "names its panel" in str(envelope["error"])


L2 = "PSA1-L2-ESW-A01"


def test_marking_a_row_shows_it_in_preview_and_the_change_list(app: api.Api, project: Path) -> None:
    """Plan M79: a row marked as revised is stored for the next issue, highlighted, and
    listed before Build as issued writes."""
    mark = {"panel_id": "psa1", "tag": L2, "reason": "New firmware"}
    ok(app.set_substation_field(str(project), "gis01", ["revision_marks"], [mark]))

    page = ok(app.preview_substation(str(project), "gis01"))
    assert page["revision_marks"] == [mark]
    psa1 = next(p for p in page["panels"] if p["panel_id"] == "psa1")
    assert next(r for r in psa1["rows"] if r["tag"] == L2)["revised"] == list("BCDEFGH")
    changes = ok(app.issue_changes(str(project), "gis01"))
    assert changes == {
        "previous": None,
        "rows": [
            {
                "kind": "marked",
                "sheet": "1",
                "tag": L2,
                "description": next(r for r in psa1["rows"] if r["tag"] == L2)["description"].split(
                    "\n"
                )[0],
                "detail": "New firmware",
            }
        ],
    }


def test_build_as_issued_records_the_marks_and_clears_them(app: api.Api, project: Path) -> None:
    mark = {"panel_id": "psa1", "tag": L2, "reason": "New firmware"}
    ok(app.set_substation_field(str(project), "gis01", ["revision_marks"], [mark]))
    folder = project.parent / "substations" / "gis01" / "out"
    ok(app.build_workbook(str(project), "gis01", str(folder), issue="For review"))

    data = substation_yaml(project)
    assert "revision_marks" not in data
    assert data["issues"][0]["marked"] == [mark]
    assert ok(app.preview_substation(str(project), "gis01"))["revision_marks"] == []


def test_the_change_list_compares_with_the_recorded_issue(app: api.Api, project: Path) -> None:
    folder = project.parent / "substations" / "gis01" / "out"
    ok(app.build_workbook(str(project), "gis01", str(folder), issue="For review"))
    assert ok(app.issue_changes(str(project), "gis01")) == {"previous": WORKBOOK, "rows": []}


# --- PDF export (plan M78, ADR 0039) ---


def test_pdf_options_list_the_workbooks_sheets_and_the_renderers(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    built = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))
    options = ok(app.pdf_options(str(built["path"])))
    assert options["sheets"] == built["sheets"]
    assert options["file"] == str(tmp_path / WORKBOOK.replace(".xlsx", ".pdf"))
    assert options["exists"] is False
    assert options["excel"] == pdf.excel_refusal()


def test_export_pdf_writes_the_chosen_sheets_next_to_the_workbook(
    app: api.Api, project: Path, tmp_path: Path
) -> None:
    built = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))
    done = ok(app.export_pdf(str(built["path"]), ["Loose Material"]))
    assert done["path"] == str(tmp_path / WORKBOOK.replace(".xlsx", ".pdf"))
    assert done["pages"] == 1
    assert Path(done["path"]).is_file()
    assert refused(app.export_pdf(str(built["path"]), ["Loose Material"])) == "file_exists"
    assert ok(app.export_pdf(str(built["path"]), None, replace=True))["pages"] > 1


def test_export_pdf_refusals(app: api.Api, project: Path, tmp_path: Path) -> None:
    built = ok(app.build_workbook(str(project), "gis01", str(tmp_path)))
    assert refused(app.export_pdf(str(tmp_path / "gone.xlsx"), None)) == "not_found"
    assert refused(app.export_pdf(str(built["path"]), ["Nope"])) == "pdf"
    if pdf.excel_refusal() is not None:
        assert refused(app.export_pdf(str(built["path"]), None, engine="excel")) == "excel"
