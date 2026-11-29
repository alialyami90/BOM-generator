"""The projects the app knows: the workspace's and the ones opened from elsewhere (plan M10b).

Everything here reads project files through the loader and the stores; the status
words match the Checks screen (``docs/ui/screens.md``, Home).
"""

from __future__ import annotations

import contextlib
import dataclasses
import json
import os
import sys
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from bomgen import __version__
from bomgen.app import settings
from bomgen.app.launcher import BUNDLED_LIBRARY
from bomgen.build import issue_refusal
from bomgen.bundle.container import inspect_bundle
from bomgen.io.errors import InputError, Issue
from bomgen.io.fields import assumed_fields, document_users
from bomgen.io.lifecycle import project_id_for, vendor_list_users
from bomgen.io.loader import PROJECT_FILE, LoadedProject, LoadedSubstation, load_project
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.errors import LibraryPackageError
from bomgen.library_store.package import parse_manifest
from bomgen.library_store.store import LibraryRef, LibraryStore, library_mismatch
from bomgen.library_store.versions import Version
from bomgen.models.library import DEFAULT_BRAND, CatalogueBrands, Library
from bomgen.models.project import LayoutDefaults, Project, ProjectInfo

RECENT_FILE = "recent-projects.json"
MAX_RECENT = 50
DISMISSED_UPDATES = "dismissed_library_updates"  # library name -> the shipped version dismissed


class RecentProjects:
    """Project files opened outside the workspace, newest first, kept per user."""

    def __init__(self, folder: Path) -> None:
        self.file = folder / RECENT_FILE

    def load(self) -> list[Path]:
        try:
            paths = json.loads(self.file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return []
        return [Path(p) for p in paths if isinstance(p, str)] if isinstance(paths, list) else []

    def add(self, project_file: Path) -> None:
        """Remember a project; best effort, since opening it must not depend on this list."""
        paths = [project_file, *(p for p in self.load() if p != project_file)][:MAX_RECENT]
        partial = self.file.with_name(f".{self.file.name}.partial")
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            partial.write_text(json.dumps([str(p) for p in paths], indent=2), encoding="utf-8")
            os.replace(partial, self.file)
        except OSError:
            with contextlib.suppress(OSError):
                partial.unlink(missing_ok=True)

    def remove(self, project_file: Path) -> None:
        """Forget a project (it was deleted); best effort, like ``add``."""
        paths = [p for p in self.load() if p != project_file]
        with contextlib.suppress(OSError):
            self.file.parent.mkdir(parents=True, exist_ok=True)
            self.file.write_text(json.dumps([str(p) for p in paths], indent=2), encoding="utf-8")


def free_id(name: str, taken: Path) -> str:
    """A folder id from ``name`` (lower case, words joined by ``-``) that ``taken`` does not
    hold yet: ``-2``, ``-3``, ... are added when it does."""
    base = project_id_for(name)
    candidate, number = base, 2
    while (taken / candidate).exists():
        candidate, number = f"{base}-{number}", number + 1
    return candidate


def project_files(workspace: Path, recent: RecentProjects) -> list[Path]:
    """Every project file to list: the workspace's folders, then the remembered ones."""
    found = sorted(workspace.glob(f"*/{PROJECT_FILE}")) if workspace.is_dir() else []
    seen = {p.resolve() for p in found}
    for path in recent.load():
        if path.is_file() and path.resolve() not in seen:
            found.append(path)
            seen.add(path.resolve())
    return found


def _status(errors: int, library_note: str | None) -> dict[str, Any]:
    """The project's own files, as the rail's Project tail says it (``docs/ui/states.md``
    5.2): never "Ready", which is a substation's readiness."""
    if errors:
        return {
            "level": "bad",
            "text": f"{errors} error{'s' if errors != 1 else ''}",
            "errors": errors,
        }
    if library_note:
        return {"level": "warn", "text": "1 warning", "errors": 0}
    return {"level": "ok", "text": "No errors", "errors": 0}


# The most serious first (docs/ui/states.md 4, "Aggregating for a list"; plan G9).
WORST_FIRST = ("blocked", "do_not_issue", "could_not_run", "not_checked", "partly_checked", "ready")
COUNTS = ("errors", "failed", "warnings", "skipped")


def substation_readiness(
    project_file: Path,
    substation_id: str,
    store: LibraryStore,
    loaded: LoadedProject | None,
    issues: Sequence[Issue],
) -> dict[str, Any]:
    """The readiness Checks gives the substation (``output.readiness``), from the project as
    ``load_with_issues`` gave it (Q149); Checks could not run when its run fails, as the
    shell says for a failed ``run_checks``."""
    from bomgen.app.output import loaded_readiness  # output imports this module

    try:
        return loaded_readiness(project_file, substation_id, store, loaded, issues)
    except Exception:  # one substation's failed run must not hide the list
        return {"state": "could_not_run", "counts": None}


def worst_readiness(readings: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """A project's readiness: the most serious of its substations', and their counts added up."""
    if not readings:
        return {"state": "no_substations", "counts": None}
    state = min((r["state"] for r in readings), key=WORST_FIRST.index)
    counted = [r["counts"] for r in readings if r.get("counts")]
    return {"state": state, "counts": {k: sum(c[k] for c in counted) for k in COUNTS}}


def _project_readiness(
    substations: list[dict[str, Any]], issues: list[Issue], note: str | None
) -> dict[str, Any]:
    """The project row: each problem of its files and its library note counted once, though
    every substation's Checks lists them (states.md 4, "Project files")."""
    if issues:  # the project does not load, so every substation is blocked
        counts = dict.fromkeys(COUNTS, 0) | {"errors": len(issues), "warnings": int(bool(note))}
        return {"state": "blocked", "counts": counts}
    combined = worst_readiness([s["readiness"] for s in substations])
    if note and combined["counts"]:
        counted = sum(1 for s in substations if s["readiness"].get("counts"))
        combined["counts"]["warnings"] -= max(counted - 1, 0)
    return combined


def project_only(project_file: Path) -> Project | None:
    """project.yaml validated on its own, for the header when the whole project has errors."""
    try:
        return Project.model_validate(read_yaml(project_file).data)
    except (InputError, ValidationError):
        return None


def library_note(project: Project, store: LibraryStore) -> str | None:
    """Why the recorded library differs from the active one; None when a local file is used."""
    selection = project.library
    if selection.file is not None:
        return None
    try:
        active = store.active_version(selection.name)
    except LibraryPackageError as exc:
        return str(exc)
    recorded = LibraryRef(selection.name, selection.version)
    return library_mismatch(recorded, LibraryRef(selection.name, active) if active else None)


def library_uses(project: Project, store: LibraryStore) -> str | None:
    """The library version the project names, in words, when it is not the active one."""
    selection = project.library
    if selection.file is not None:
        return None
    try:
        active = store.active_version(selection.name)
    except LibraryPackageError:
        return None  # library_note says why
    named = f"{selection.name} {selection.version}"
    if active is None:
        return f"Uses {named}, which is not installed"
    return None if active == selection.version else f"Uses {named}; {active} is installed"


def shipped_package() -> Path:
    """The library package the installed app ships, beside its exe (``{app}\\library``); the
    first start installs it into an empty store (``launcher.install_bundled_library``)."""
    return Path(sys.executable).parent / BUNDLED_LIBRARY


def shipped_library_update(
    package: Path, store: LibraryStore, app_home: Path
) -> dict[str, str] | None:
    """What Home's library-update banner says: the shipped package's library and version and
    the active version of that library, when the package is newer in the store's version
    order and that version was not dismissed. None with no package (a development run), a
    package that does not verify, no active version of that library, or one as new."""
    if not package.is_file():
        return None
    inspection = inspect_bundle(
        package, lambda raw: parse_manifest(raw, __version__), ".bomlib package"
    )
    shipped = inspection.manifest
    if inspection.error is not None or shipped is None:
        return None
    try:
        active = store.active_version(shipped.name)
    except LibraryPackageError:
        return None
    if active is None or Version.parse(active) >= shipped.parsed_version:
        return None
    dismissed = settings.read(app_home).get(DISMISSED_UPDATES)
    if isinstance(dismissed, dict) and dismissed.get(shipped.name) == shipped.version:
        return None
    return {
        "name": shipped.name,
        "version": shipped.version,
        "installed": active,
        "file": str(package),
    }


def dismiss_library_update(app_home: Path, name: str, version: str) -> None:
    """Remember that the banner was dismissed for this shipped version of ``name``."""
    dismissed = settings.read(app_home).get(DISMISSED_UPDATES)
    kept = dismissed if isinstance(dismissed, dict) else {}
    settings.write(app_home, DISMISSED_UPDATES, kept | {name: version})


def _changed(path: Path) -> datetime | None:
    try:
        return datetime.fromtimestamp(path.stat().st_mtime, UTC)
    except OSError:
        return None


def load_with_issues(
    project_file: Path, store: LibraryStore
) -> tuple[LoadedProject | None, list[Issue]]:
    try:
        return load_project(project_file, store=store), []
    except InputError as exc:
        return None, list(exc.issues)


def _substations(
    project_file: Path, project: Project | None, loaded: LoadedProject | None, issues: list[Issue]
) -> list[dict[str, Any]]:
    def errors_in(file: Path) -> int:
        folder = file.parent.resolve()
        return sum(1 for i in issues if folder in i.file.resolve().parents)

    if loaded is not None:
        return [
            {
                "id": s.substation.substation.id,
                "name": s.substation.substation.name,
                "file": s.file,
                "panels": len(s.panels),
                "changed": _changed(s.file),
                "errors": 0,
                "issued_rev": _issued_rev(s),
            }
            for s in loaded.substations
        ]
    if project is None:
        return []

    def name_in(file: Path) -> str:  # the name as written, so a file that does not load keeps it
        with contextlib.suppress(InputError):
            data = read_yaml(file).data
            name = data.get("substation", {}).get("name") if isinstance(data, dict) else None
            if isinstance(name, str) and name:
                return name
        return file.parent.name

    rows = []
    for path in project.substations:
        file = project_file.parent / path
        rows.append(
            {
                "id": file.parent.name,
                "name": name_in(file),
                "file": file,
                "panels": None,
                "changed": _changed(file),
                "errors": errors_in(file),
                "issued_rev": None,
            }
        )
    return rows


def _issued_rev(loaded: LoadedSubstation) -> str | None:
    """The main document's rev while it is already recorded as issued: then Build and the
    register's band offer *Start the next revision* (plan M180). Else None."""
    if issue_refusal(loaded) is None:
        return None
    return loaded.documents[loaded.substation.document].rev


def brands(library: Library) -> dict[str, list[dict[str, str | None]]]:
    """The brand sets a project can choose per catalogue, the library default first; the DC
    MCBs choose from every MCB brand, the AC ones from the AC-rated brands (ADR 0023).

    Each has the ``product`` it stands for (make and family when the set has no name), so
    "Same as the project" can name it; the library default's is read from ``catalogues``."""
    catalogues = library.catalogues
    defaults: dict[str, str | None] = {
        "mcb": _product(catalogues.mcb),
        "mcb_dc": _product(catalogues.dc_mcb),
        "aux_contact": _product(catalogues.aux_contact),
        "terminal_blocks": _makes(catalogues.terminal_blocks.values()),
        "busbars": None,
        "housekeeping": None,
    }

    def default(kind: str) -> dict[str, str | None]:
        product = defaults[kind]
        name = f"Library default ({product})" if product else "Library default"
        return {"id": DEFAULT_BRAND, "name": name, "product": product}

    found: dict[str, list[dict[str, str | None]]] = {}
    for kind in CatalogueBrands.model_fields:
        sets = getattr(library.catalogue_brands, kind)
        named = [(b, b.name or _product(b) or b.id) for b in sets]
        found[kind] = [default(kind), *({"id": b.id, "name": n, "product": n} for b, n in named)]
    dc = [default("mcb_dc"), *found["mcb"][1:]]
    found["mcb"] = [  # a DC-only family is refused for the AC branches (ADR 0023)
        b
        for b, s in zip(found["mcb"], [None, *library.catalogue_brands.mcb], strict=True)
        if s is None or s.ac_rated
    ]
    found["mcb_dc"] = dc
    return found


def _product(item: object) -> str | None:
    """Make and family (or model), as a brand set names what it stands for."""
    words = [
        getattr(item, "make", None),
        getattr(item, "family", None) or getattr(item, "model", None),
    ]
    return " ".join(str(w) for w in words if w) or None


def _makes(items: Iterable[object]) -> str | None:
    makes = list(dict.fromkeys(m for m in (getattr(i, "make", None) for i in items) if m))
    return ", ".join(makes) or None


def register(
    project_file: Path, project: Project, loaded: LoadedProject | None
) -> list[dict[str, Any]]:
    """The register's documents in file order, each with its fields marked ``ASSUMED`` and
    what uses it, by id and by name (None while the project does not load, so Remove stays
    off)."""
    assumed: dict[int, list[str]] = {}
    for loc in assumed_fields(project_file):
        if len(loc) == 3 and loc[0] == "documents" and isinstance(loc[1], int):
            assumed.setdefault(loc[1], []).append(str(loc[2]))
    rows = []
    for index, entry in enumerate(project.documents):
        used_by: list[str] | None = None
        names: list[str] | None = None
        if loaded is not None:
            used_by = document_users(loaded, entry.key)
            names = _named_users(loaded, used_by)
        rows.append(
            {
                "index": index,
                **entry.model_dump(mode="json"),
                "assumed": assumed.get(index, []),
                "used_by": used_by,
                "used_by_names": names,
            }
        )
    return rows


def _named_users(loaded: LoadedProject, users: list[str]) -> list[str]:
    """``document_users`` in the screens' words (M150): "gis01: panel psa1" reads "GIS
    Substation: PSA Cabinet - 001"; the workbook, sheets and generated panels keep theirs."""
    names = {
        s.substation.substation.id: (
            s.substation.substation.name,
            {f"panel {p.id}": p.cabinet_name for p in s.panels},
        )
        for s in loaded.substations
    }
    named = []
    for user in users:
        substation_id, what = user.split(": ", 1)
        name, panels = names[substation_id]
        named.append(f"{name}: {panels.get(what, what)}")
    return named


def layout_assumed(project_file: Path) -> dict[str, str]:
    """The layout heights still assumed: not in the file, so the model's ``ASSUMED`` default
    applies ("default"), or written with an ``ASSUMED`` mark ("marked")."""
    data = read_yaml(project_file).data
    defaults = data.get("defaults") if isinstance(data, dict) else None
    written = (defaults or {}).get("layout") if isinstance(defaults, dict) else None
    written = written if isinstance(written, dict) else {}
    marked = {loc[2] for loc in assumed_fields(project_file) if loc[:2] == ("defaults", "layout")}
    return {
        key: "marked" if key in marked else "default"
        for key in LayoutDefaults.model_fields
        if key not in written or key in marked
    }


def summarize(project_file: Path, store: LibraryStore, *, details: bool = False) -> dict[str, Any]:
    """One project as Home lists it; with ``details`` also what the Project page shows."""
    loaded, issues = load_with_issues(project_file, store)
    project = loaded.project if loaded is not None else project_only(project_file)
    note = library_note(project, store) if project is not None else None
    substations = _substations(project_file, project, loaded, issues)
    for row in substations:
        row["readiness"] = substation_readiness(project_file, row["id"], store, loaded, issues)
    summary: dict[str, Any] = {
        "id": project.project.id if project else project_file.parent.name,
        "name": project.project.name if project else project_file.parent.name,
        "client": project.project.client if project else None,
        "file": project_file,
        "folder": project_file.parent,
        "changed": _changed(project_file),
        "library": (
            {
                "name": project.library.name,
                "version": project.library.version,
                "local_file": project.library.file is not None,
                "note": note,
                "uses": library_uses(project, store),
            }
            if project
            else None
        ),
        "substations": substations,
        "status": _status(len(issues), note),
        "readiness": _project_readiness(substations, issues, note),
    }
    if details:
        summary |= {
            "brands": brands(loaded.library) if loaded is not None else {},
            "project": _project_info(project.project) if project else None,
            "defaults": project.defaults if project else None,
            "documents": project.documents if project else [],
            "register": register(project_file, project, loaded) if project else [],
            "layout_assumed": layout_assumed(project_file) if project else {},
            "problems": _problems(project_file, project, substations, issues),
            "vendor_lists": _vendor_lists(project, loaded),
            "makes": sorted({d.make for d in loaded.library.devices if d.make})
            if loaded is not None
            else [],
        }
    return summary


def _problems(
    project_file: Path,
    project: Project | None,
    substations: list[dict[str, Any]],
    issues: list[Issue],
) -> list[dict[str, Any]]:
    """Each problem as Checks names it (polish-v07 N11.22): the label of its field and where
    it is set, after the name of the substation whose files hold it."""
    from bomgen.app.substations import described, places  # substations imports this module

    folders = {
        (project_file.parent / path).parent.resolve(): project_file.parent / path
        for path in (project.substations if project else [])
    }
    names = {Path(row["file"]).parent.resolve(): row["name"] for row in substations}
    found = []
    for issue in issues:
        folder = next((f for f in folders if f in issue.file.resolve().parents), None)
        at = places(project_file, folders[folder] if folder else project_file, None, None)
        problem = described({"level": "error", **dataclasses.asdict(issue)}, at)
        if folder is not None:
            problem["where"] = ", ".join(filter(None, (names.get(folder), problem["where"])))
        found.append(problem)
    return found


def _project_info(info: ProjectInfo) -> dict[str, Any]:
    """The ``project`` block, with the logo path as the file writes it ('/' on Windows too)."""
    return info.model_dump(mode="json") | {"logo": info.logo.as_posix() if info.logo else None}


def _vendor_lists(project: Project | None, loaded: LoadedProject | None) -> list[dict[str, Any]]:
    """The project's vendor lists, each with the names of the substations whose design basis
    names it (``None`` while the project has errors; plan M53b)."""
    if project is None:
        return []
    rows = []
    for entry in project.vendor_lists:
        used_by = (
            [s.substation.name for s in vendor_list_users(loaded, entry.key)]
            if loaded is not None
            else None
        )
        rows.append(entry.model_dump(mode="json") | {"used_by": used_by})
    return rows
