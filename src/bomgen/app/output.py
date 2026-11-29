"""Checks and Build for one substation (plan M10d; ``docs/ui/screens.md``, Checks and Build).

The checks are the loader's located problems and the engine's step 15 report; the
build is ``bomgen build``'s own ``build_substation``, with its failures mapped to the
refusals the Build page explains.
"""

from __future__ import annotations

import csv
import dataclasses
import io
import os
from collections.abc import Mapping, Sequence
from datetime import date
from pathlib import Path
from typing import Any

import openpyxl

from bomgen import pdf
from bomgen.app.projects import library_note, project_only
from bomgen.app.substations import (
    ProjectInvalidError,
    Resolved,
    SubstationNotFoundError,
    _laid_out,
    _library,
    _substation_file,
    described,
    places,
    resolve,
)
from bomgen.build import build_substation, issue_refusal, record_issue, workbook_name
from bomgen.checks import check_report, unused_acceptances
from bomgen.engine.errors import EngineError
from bomgen.engine.names import row_label
from bomgen.engine.network import unserved_links
from bomgen.engine.overrides import risky_notes
from bomgen.engine.pipeline import build as build_bom
from bomgen.engine.summary import summarize
from bomgen.io.errors import InputError, Issue, Loc
from bomgen.io.fields import assumed_fields, set_fields
from bomgen.io.loader import LoadedProject, LoadedSubstation
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.store import LibraryStore
from bomgen.models.bom import BuildResult
from bomgen.models.project import _FILE_NAME_FORBIDDEN, RegisterEntry
from bomgen.models.report import CheckReport, CheckStatus, PreviousIssue
from bomgen.models.substation import IssueRecord
from bomgen.revision import (
    change_list,
    compare_with_previous,
    edited_since,
    inputs_sha256,
    next_rev,
    previous_from_record,
    read_previous_issue,
    record_warning,
)
from bomgen.sheets.summary_sheet import HEADERS as SUMMARY_HEADERS
from bomgen.sheets.workbook import build_workbook
from bomgen.writer import WriterError

OUT_FOLDER = "out"
WORKBOOK_SUFFIX = ".xlsx"


def stopped(what: str) -> str:
    """An engine stop in words, one wording on every page (polish-v07 N11.14, M148, M151);
    the page shows the engine's own text under it and copies both."""
    return f"The {what} stopped inside the app. Nothing was changed."


class OutputRefusedError(Exception):
    """A build that cannot go ahead; ``kind`` names why for the page."""

    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind

    @classmethod
    def engine(cls, what: str, exc: Exception) -> OutputRefusedError:
        """An engine stop: the sentence in words, then the engine's own text on its own
        line, which the page shows under it (M151)."""
        return cls("engine", f"{stopped(what)}\n{exc}")


def problems_of(project_file: Path, found: Resolved, store: LibraryStore) -> list[dict[str, Any]]:
    rows = [{"level": "error", **dataclasses.asdict(i)} for i in found.problems]
    rows += [{"level": "warning", **dataclasses.asdict(i)} for i in found.warnings]
    note = library_note(found.project, store)
    if note is not None:
        rows.append(
            {"level": "warning", "file": project_file, "location": "library", "message": note}
        )
    return _described(project_file, found, store, rows)


def _described(
    project_file: Path, found: Resolved, store: LibraryStore, rows: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Each problem with its field's label and its place by name (polish-v07 N11.13)."""
    if not rows:
        return rows
    loaded = found.loaded or found.source
    library = loaded.library if loaded else _library(project_file, found.project, store)
    at = places(project_file, found.file, loaded, library)
    return [described(row, at) for row in rows]


def _errors(found: Resolved) -> str:
    count = len(found.problems)
    return f"{count} error{'' if count == 1 else 's'} in the input files"


def _not_ready(found: Resolved) -> list[dict[str, Any]]:
    """What a substation that loads still lacks before it can be built: parts, then panels."""
    loaded = found.loaded
    if loaded is None:
        return []
    if not loaded.substation.equipment:
        location, message = "equipment", "No parts yet: pick this substation's parts on Parts."
    elif not loaded.panels:
        location, message = "panels", "No panels yet: lay them out on Panels."
    else:
        return _unserved_links(found.file, loaded)
    return [{"level": "error", "file": found.file, "location": location, "message": message}]


def _unserved_links(file: Path, loaded: LoadedSubstation) -> list[dict[str, Any]]:
    """Each L2 link no library SFP serves, on its Parts row, before the engine stops on it."""
    source = read_yaml(file)
    problems = []
    for index in unserved_links(loaded.substation.equipment, loaded.library):
        entry = loaded.substation.equipment[index]
        link = f"{entry.l2_speed.value} {entry.l2_media.value}"
        part = loaded.library.get(entry.part_id) if entry.part_id else None
        made = f"{part.make or ''} {part.model or part.part_id}".strip() if part else None
        row = row_label(entry, loaded.library) + (f" ({made})" if made else "")  # N11.14
        problems.append(
            {
                "level": "error",
                "file": file,
                "location": f"equipment[{index}].l2_speed",
                "line": source.line_for(("equipment", index, "l2_speed")),
                "message": f"no SFP in the library for {link}, so the L2 switch cannot take "
                f"the link of {row}: pick another speed or media, or add a {link} SFP.",
            }
        )
    return problems


def checks_page(project_file: Path, substation_id: str, store: LibraryStore) -> dict[str, Any]:
    """The located problems, then the engine checks; these run only when the files load."""
    return _checks(project_file, resolve(project_file, substation_id, store), store)


def loaded_readiness(
    project_file: Path,
    substation_id: str,
    store: LibraryStore,
    loaded: LoadedProject | None,
    issues: Sequence[Issue],
) -> dict[str, Any]:
    """``checks_page``'s readiness from the project as ``load_with_issues`` gave it, so a
    list that has loaded the project does not load it again for each substation (Q149)."""
    found = _found_in(project_file, substation_id, loaded, issues)
    readiness: dict[str, Any] = _checks(project_file, found, store)["readiness"]
    return readiness


def _found_in(
    project_file: Path,
    substation_id: str,
    loaded: LoadedProject | None,
    issues: Sequence[Issue],
) -> Resolved:
    """``resolve`` on a project already loaded: the same answer, read from ``loaded``."""
    if loaded is not None:
        for substation in loaded.substations:
            if substation.substation.substation.id == substation_id:
                return _laid_out(Resolved(substation.project, substation.file, substation, []))
        raise SubstationNotFoundError(substation_id)
    project = project_only(project_file)
    if project is None:
        at = places(project_file, project_file, None, None)
        located = [described({"level": "error", **dataclasses.asdict(i)}, at) for i in issues]
        raise ProjectInvalidError(list(issues), located)
    file = _substation_file(project_file, project, substation_id)
    others = {(project_file.parent / p).parent.resolve() for p in project.substations} - {
        file.parent.resolve()
    }
    problems = [i for i in issues if not others & set(i.file.resolve().parents)]
    return Resolved(project, file, None, problems)


def _checks(project_file: Path, found: Resolved, store: LibraryStore) -> dict[str, Any]:
    engine: dict[str, Any] = {"run": False, "reason": None, "failed": False, "items": []}
    unused: list[dict[str, Any]] = []
    report: CheckReport | None = None
    missing = _described(project_file, found, store, _not_ready(found))
    if found.loaded is None:
        count = len(found.problems)  # polish-v07 N11.14: the Not checked row's sentence
        engine["reason"] = (
            f"{count} error{'' if count == 1 else 's'} must be fixed before the checks can run."
        )
    elif missing:
        engine["reason"] = missing[0]["message"]
    else:
        try:
            report = check_report(found.loaded, build_bom(found.loaded))
        except EngineError as exc:  # polish-v07 N11.14: the engine's text is for Copy details
            engine["reason"] = stopped("checks")
            engine["detail"] = str(exc)
        else:
            engine = {"run": True, "reason": None, "failed": report.failed, "items": report.items}
            unused = _unused(found.loaded, report)
    problems = problems_of(project_file, found, store) + missing
    return {
        "problems": problems,
        "engine": engine,
        "unused": unused,  # acceptances no warning matches any more (ADR 0036)
        "readiness": readiness(problems, report),  # plan G9
    }


def readiness(problems: Sequence[Mapping[str, Any]], report: CheckReport | None) -> dict[str, Any]:
    """A substation's readiness (``docs/ui/states.md`` section 4, plan G9) from the loader's
    located problems and the engine's check report, with the counts the screens show beside
    it: ``{"state": "blocked" | "do_not_issue" | "partly_checked" | "ready", "counts":
    {"errors", "failed", "warnings", "skipped"}}``. Without a report the engine did not
    check and the build cannot run, so its stop counts as an error. A ``skipped`` check
    (plan G13) keeps a substation from Ready; an item that stands for a group counts the
    checks it names (``values["skipped"]``, ADR 0044)."""
    items = report.items if report is not None else ()
    errors = sum(1 for p in problems if p["level"] == "error")
    counts = {
        "errors": errors if report is not None else max(errors, 1),
        "failed": sum(1 for i in items if i.status == CheckStatus.FAIL),
        "warnings": sum(1 for p in problems if p["level"] == "warning")
        + (report.open_warnings if report is not None else 0),
        "skipped": sum(int(i.values.get("skipped", 1)) for i in items if i.status == "skipped"),
    }
    state = (
        "blocked"
        if counts["errors"]
        else "do_not_issue"
        if counts["failed"]
        else "partly_checked"
        if counts["skipped"]
        else "ready"
    )
    return {"state": state, "counts": counts}


def _unused(loaded: LoadedSubstation, report: CheckReport) -> list[dict[str, Any]]:
    accepted = loaded.substation.checks.accepted if loaded.substation.checks else []
    unused = unused_acceptances(report, accepted)
    shown = {"check", "panel_id", "subject", "reason"}
    names = {p.id: p.cabinet_name for p in loaded.panels}
    return [
        {
            "index": index,
            **a.model_dump(mode="json", include=shown),
            "panel_name": names.get(a.panel_id) if a.panel_id else None,  # polish-v07 C12
        }
        for index, a in enumerate(accepted)
        if a in unused
    ]


def build_target(project_file: Path, substation_id: str, store: LibraryStore) -> dict[str, Any]:
    """Where Build writes by default, and what blocks it."""
    found = resolve(project_file, substation_id, store)
    folder = found.file.parent / OUT_FOLDER
    loaded = found.loaded
    name = sheets = revision = inputs = None
    flags = 0
    report: CheckReport | None = None
    issue: dict[str, Any] = {"refusal": None, "record": None}  # ADR 0036
    if loaded is not None:
        issue = _issue(loaded)
        inputs = inputs_sha256(loaded)
        name = workbook_name(loaded)
        revision = loaded.documents[loaded.substation.document].rev
        try:
            bom = build_bom(loaded)
            workbook = build_workbook(loaded, bom)
            report = check_report(loaded, bom)
        except EngineError:
            report = None  # Checks names the engine's problem; Build refuses with it
        else:
            flags = report.open_warnings
            cabinets = {panel.sheet_name: panel.cabinet_name for panel in loaded.panels}
            sheets = [{"name": s.name, "cabinet": cabinets.get(s.name)} for s in workbook.sheets]
    library = found.project.library
    problems = problems_of(project_file, found, store) + _described(
        project_file, found, store, _not_ready(found)
    )
    return {
        "file_name": name,
        "folder": folder,
        "exists": name is not None and (folder / name).exists(),
        "sheets": sheets,
        "library": {"name": library.name, "version": library.version},
        "revision": revision,
        "flags": flags,  # the engine checks' open warnings, as Checks counts them
        "include": sorted(loaded.substation.output.include) if loaded else [],  # ADR 0035
        "issue": issue,
        "inputs": inputs,  # plan G11: a build's result stands while its inputs are these
        "problems": problems,
        "readiness": readiness(problems, report),  # plan G9
    }


def _issue(loaded: LoadedSubstation) -> dict[str, Any]:
    """Why Build as issued is refused, and the latest record the next build compares with;
    for the issue line (plan G11), the record of the register's rev, the latest record and
    whether the inputs changed since the register's rev was issued."""
    records = loaded.substation.issues
    record = None
    if records:
        latest = records[-1]
        record = {
            "rev": latest.rev,
            "file": latest.file.as_posix(),
            "warning": record_warning(loaded),
        }
    rev = loaded.documents[loaded.substation.document].rev
    issued = next((r for r in reversed(records) if r.rev == rev), None)
    return {
        "refusal": issue_refusal(loaded),
        "record": record,
        "issued": _dated(issued),
        "last": _dated(records[-1] if records else None),
        "edited": edited_since(loaded, issued) if issued is not None else None,
    }


def _dated(record: IssueRecord | None) -> dict[str, str] | None:
    return None if record is None else {"rev": record.rev, "date": record.date.isoformat()}


def summary_rows(loaded: LoadedSubstation, result: BuildResult) -> list[dict[str, Any]]:
    """The Summary BOM's lines as the sheet prints them (ADR 0035)."""
    tables: dict[str | None, str] = {p.panel_id: p.sheet_name for p in result.panels}
    tables[None] = loaded.substation.output.sheet_names.loose_material
    return [
        {
            "description": line.description,
            "qty": line.qty,
            "make": line.make,
            "model": line.model,
            "ordering_code": line.ordering_code,
            "where_used": line.where_used(tables),
        }
        for line in summarize(result).lines
    ]


def export_summary_csv(
    project_file: Path, substation_id: str, store: LibraryStore, path: Path
) -> dict[str, Any]:
    """Write the Summary BOM as CSV, UTF-8 with a byte-order mark so Excel reads it."""
    found = resolve(project_file, substation_id, store)
    if found.loaded is None:
        raise OutputRefusedError("has_errors", f"{_errors(found)} block the export.")
    try:
        rows = summary_rows(found.loaded, build_bom(found.loaded))
    except EngineError as exc:
        raise OutputRefusedError.engine("Summary BOM export", exc) from None
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\r\n")
    writer.writerow(SUMMARY_HEADERS)
    for number, row in enumerate(rows, start=1):
        writer.writerow([number, *("" if value is None else value for value in row.values())])
    try:
        path.write_text(buffer.getvalue(), encoding="utf-8-sig", newline="")
    except OSError as exc:
        raise OutputRefusedError("io", f"The CSV was not written: {exc}") from None
    return {"path": path, "lines": len(rows)}


# Windows device names, refused with or without an extension
_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"{d}{n}" for d in ("COM", "LPT") for n in range(1, 10))}


def _checked_name(name: str) -> str:
    stem = name[: -len(WORKBOOK_SUFFIX)] if name.lower().endswith(WORKBOOK_SUFFIX) else ""
    if (
        not stem.strip(" .")
        or name != name.strip()
        or set(name) & _FILE_NAME_FORBIDDEN
        or "\0" in name
        or any(ord(c) < 32 for c in name)
        or stem.split(".")[0].upper() in _RESERVED
    ):
        raise OutputRefusedError(
            "bad_name",
            f"Use a file name ending in {WORKBOOK_SUFFIX}, without a folder or any of "
            '< > : " / \\ | ? *.',
        )
    return name


def _checked_folder(folder: Path) -> Path:
    if not str(folder).strip() or not folder.is_absolute():
        raise OutputRefusedError("bad_folder", "Choose the folder to save the workbook in.")
    return folder


def _locked(exc: BaseException) -> bool:
    """Whether a write failed for want of permission: another program, such as Excel,
    holds the file, or the folder is read-only."""
    seen: BaseException | None = exc
    while seen is not None:
        if isinstance(seen, PermissionError) or any(
            isinstance(arg, PermissionError) for arg in seen.args
        ):
            return True
        seen = seen.__cause__ or seen.__context__
    return False


def issue_changes(
    project_file: Path, substation_id: str, store: LibraryStore, compare: Path | None = None
) -> dict[str, Any]:
    """What Build as issued would record (plan M79): the compare's changes with ``compare``,
    else with the latest recorded issue, then the rows marked as revised."""
    found = resolve(project_file, substation_id, store)
    loaded = found.loaded
    if loaded is None:
        raise OutputRefusedError("has_errors", f"{_errors(found)} block the build.")
    previous: PreviousIssue | None
    if compare is not None:
        try:
            previous = read_previous_issue(compare)
        except InputError as exc:
            raise OutputRefusedError("bad_previous", str(exc)) from None
    else:
        previous, _ = previous_from_record(loaded)
    try:
        result = build_bom(loaded)
    except EngineError as exc:
        raise OutputRefusedError.engine("build", exc) from None
    report = None
    if previous is not None:
        loose_sheet = loaded.substation.output.sheet_names.loose_material
        _, report = compare_with_previous(result, previous, loose_sheet=loose_sheet)
    return {
        "previous": report.previous if report else None,
        "rows": change_list(loaded, result, report),
    }


def build_file(
    project_file: Path,
    substation_id: str,
    store: LibraryStore,
    folder: Path,
    file_name: str | None = None,
    compare: Path | None = None,
    replace: bool = False,
    issue: str | None = None,
) -> dict[str, Any]:
    """Write one substation's workbook and its check report next to it; with ``issue`` (its
    description) also record it as issued unless a check failed (ADR 0036)."""
    found = resolve(project_file, substation_id, store)
    loaded = found.loaded
    if loaded is None:
        raise OutputRefusedError("has_errors", f"{_errors(found)} block the build.")
    path = _checked_folder(folder) / _checked_name(
        file_name if file_name is not None else workbook_name(loaded)
    )
    if issue is not None:
        if not issue.strip():
            raise OutputRefusedError("bad_description", "Describe the issue, e.g. For review.")
        refusal = issue_refusal(loaded)
        if refusal is not None:
            raise OutputRefusedError("already_issued", refusal)
    if path.exists() and not replace:
        raise OutputRefusedError("file_exists", f"{path.name} is already in {folder}.")
    previous = warning = None
    if compare is not None:
        try:
            previous = read_previous_issue(compare)
        except InputError as exc:
            raise OutputRefusedError("bad_previous", str(exc)) from None
    else:
        previous, warning = previous_from_record(loaded)
    try:
        outcome = build_substation(loaded, path, previous=previous)
    except EngineError as exc:
        raise OutputRefusedError.engine("build", exc) from None
    except (WriterError, PermissionError) as exc:
        if _locked(exc) and folder.is_dir() and not os.access(folder, os.W_OK):
            raise OutputRefusedError(
                "io", f"{folder} is read-only. Choose another folder."
            ) from None
        if _locked(exc):
            raise OutputRefusedError(
                "file_open",
                f"{path.name} is open in another program, such as Excel.",
            ) from None
        raise OutputRefusedError("write", f"The workbook was not written: {exc}") from None
    except OSError as exc:  # write_workbook wraps its own: only the .checks.json is left
        raise OutputRefusedError(
            "io", f"The workbook {path} was written, but its check report was not: {exc}"
        ) from None
    report = outcome.checks
    assert report is not None
    issued = not_issued = None
    inputs: str | None = inputs_sha256(loaded)
    if issue is not None and report.failed:
        rev = loaded.documents[loaded.substation.document].rev
        not_issued = f"Rev {rev} was not recorded as issued."  # docs/ui/states.md 6.1
    elif issue is not None:
        recorded = record_issue(
            project_file,
            loaded,
            path,
            issue.strip(),
            overrides=risky_notes(loaded, outcome.result),
        )
        issued = {"rev": recorded.rev, "file": recorded.file.as_posix()}
        inputs = recorded.inputs_sha256
    return {
        "path": path,
        "size": path.stat().st_size,
        "sheets": list(outcome.sheets),
        "checks": {
            "failed": report.failed,
            "failed_count": report.count(CheckStatus.FAIL),  # plan G10: the Build banner's N
            "items": report.items,
        },
        "revisions": outcome.revisions,
        "record_warning": warning,
        "issued": issued,
        "not_issued": not_issued,
        "inputs": inputs,  # plan G11: what it was built from, as build_target gives it
        "readiness": readiness(problems_of(project_file, found, store), report),  # plan G9
    }


# -- Start the next revision (plan M170, gap-closure N15) --


def _documents(
    project_file: Path, substation_id: str, store: LibraryStore
) -> tuple[LoadedSubstation, list[tuple[int, RegisterEntry]]]:
    """The substation, and its register entries with their place in the register."""
    found = resolve(project_file, substation_id, store)
    if found.loaded is None:
        raise OutputRefusedError("has_errors", f"{_errors(found)} block a new revision.")
    entries = enumerate(found.loaded.project.documents)
    return found.loaded, [(i, d) for i, d in entries if d.key in found.loaded.documents]


def _name(document: RegisterEntry) -> str:
    return document.title or document.doc_no  # ADR 0045: the title, else the number


def next_revision(project_file: Path, substation_id: str, store: LibraryStore) -> dict[str, Any]:
    """Each document of the substation with its revision and date now and the revision
    after it, None where no rule advances it; and today's date, the default."""
    loaded, documents = _documents(project_file, substation_id, store)
    return {
        "documents": [
            {
                "key": d.key,
                "name": _name(d),
                "doc_no": d.doc_no,
                "rev": d.rev,
                "issue_date": d.issue_date.isoformat(),
                "next": next_rev(d.rev),
                "main": d.key == loaded.substation.document,
            }
            for _, d in documents
        ],
        "today": date.today().isoformat(),
    }


def _write_revisions(
    project_file: Path, store: LibraryStore, rows: Sequence[tuple[int, str, date, bool]]
) -> None:
    """Write each (register place, rev, issue date, assumed) in one edit."""
    values: dict[Loc, Any] = {}
    for index, rev, day, _ in rows:
        values |= {("documents", index, "rev"): rev, ("documents", index, "issue_date"): day}
    marks: dict[Loc, bool] = {("documents", i, "issue_date"): a for i, _, _, a in rows}
    result = set_fields(project_file, values, assumed=marks, store=store)
    if not result.written:
        raise OutputRefusedError("edit_refused", " ".join(i.message for i in result.issues))


def start_next_revision(
    project_file: Path,
    substation_id: str,
    store: LibraryStore,
    revs: Mapping[str, str],
    issue_date: str,
) -> dict[str, Any]:
    """Set each document's new revision (``revs`` by key) and one issue date, which the
    engineer states, so its Assumed mark goes; refused, with nothing written, when the main
    document's revision is already issued. Returns the Build target and the register's
    values before, for Undo."""
    loaded, documents = _documents(project_file, substation_id, store)
    if set(revs) != {d.key for _, d in documents}:
        raise OutputRefusedError(
            "register_changed",
            "The register changed since this dialog opened. Close it and open it again.",
        )
    try:
        day = date.fromisoformat(issue_date.strip())
    except ValueError:
        today = date.today().isoformat()
        raise OutputRefusedError(
            "bad_date", f"Type the issue date as YYYY-MM-DD, for example {today}."
        ) from None
    issued = {record.rev for record in loaded.substation.issues}
    for _, d in documents:
        rev = revs[d.key].strip()
        if not rev:
            raise OutputRefusedError("bad_revision", f"Type the new revision of {_name(d)}.")
        if d.key == loaded.substation.document and rev in issued:
            raise OutputRefusedError(
                "already_issued",
                f"Rev {rev} of {_name(d)} is already issued. Give it a revision not issued yet.",
            )
    assumed = set(assumed_fields(project_file))
    before = [
        {
            "key": d.key,
            "rev": d.rev,
            "issue_date": d.issue_date.isoformat(),
            "assumed": ("documents", i, "issue_date") in assumed,
        }
        for i, d in documents
    ]
    _write_revisions(
        project_file, store, [(i, revs[d.key].strip(), day, False) for i, d in documents]
    )
    return {"target": build_target(project_file, substation_id, store), "before": before}


def restore_revisions(
    project_file: Path, substation_id: str, store: LibraryStore, rows: Sequence[Mapping[str, Any]]
) -> dict[str, Any]:
    """Undo: write back the values ``start_next_revision`` gave as before."""
    _, documents = _documents(project_file, substation_id, store)
    place = {d.key: i for i, d in documents}
    if any(row["key"] not in place for row in rows):
        raise OutputRefusedError(
            "register_changed",
            "The register changed since. Set the revisions on Project \u203a Documents.",
        )
    _write_revisions(
        project_file,
        store,
        [
            (place[r["key"]], r["rev"], date.fromisoformat(r["issue_date"]), r["assumed"])
            for r in rows
        ],
    )
    return {"target": build_target(project_file, substation_id, store)}


def _issued_workbook(workbook: Path) -> Path:
    if workbook.suffix.lower() != ".xlsx" or not workbook.is_file():
        raise OutputRefusedError("not_found", f"{workbook.name} is not a workbook on this PC.")
    return workbook


def pdf_options(workbook: Path) -> dict[str, Any]:
    """What *Export PDF…* offers for a written workbook (plan M78, ADR 0039): its visible
    sheets in order, the PDF's path, and why Excel can't be used, if it can't."""
    book = openpyxl.load_workbook(_issued_workbook(workbook), read_only=True)
    target = workbook.with_suffix(".pdf")
    return {
        "sheets": [ws.title for ws in book.worksheets if ws.sheet_state == "visible"],
        "file": target,
        "exists": target.exists(),
        "excel": pdf.excel_refusal(),
    }


def export_pdf(
    workbook: Path,
    sheets: list[str] | None,
    engine: str = "builtin",
    replace: bool = False,
) -> dict[str, Any]:
    """Write the workbook's ``sheets`` (default: all visible) as ``<workbook>.pdf`` with the
    built-in renderer or, on a PC with Excel, with Excel (ADR 0039)."""
    source = _issued_workbook(workbook)
    target = source.with_suffix(".pdf")
    if target.exists() and not replace:
        raise OutputRefusedError("file_exists", f"{target.name} is already in {target.parent}.")
    try:
        if engine == "excel":
            refusal = pdf.excel_refusal()
            if refusal is not None:
                raise OutputRefusedError("excel", refusal)
            chosen = sheets if sheets is not None else pdf_options(source)["sheets"]
            pdf.excel_pdf(source, target, chosen)
            pages = None
        else:
            pages = pdf.render_pdf(source, target, sheets)
    except pdf.PdfError as exc:
        raise OutputRefusedError("pdf", str(exc)) from None
    except PermissionError:
        raise OutputRefusedError(
            "file_open", f"{target.name} is open in another program, such as a PDF viewer."
        ) from None
    return {"path": target, "pages": pages, "size": target.stat().st_size}
