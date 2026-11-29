"""One substation as the Settings and Network screens show it (plan M10c).

Values come from the loader: the effective constants and spares are the project
defaults with this substation's written keys on top, and "changed" marks the keys
the substation writes itself (``docs/ui/screens.md``, Substation settings).
"""

from __future__ import annotations

import contextlib
import copy
import dataclasses
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, NamedTuple

from pydantic import BaseModel, ValidationError

from bomgen.app.projects import brands, load_with_issues, project_only
from bomgen.engine.errors import EngineError
from bomgen.engine.layout import LayoutIssue, with_layout
from bomgen.engine.names import category_of, label_of, numbered_labels
from bomgen.io.edit import substation_file
from bomgen.io.errors import InputError, Issue
from bomgen.io.fields import check_yaml
from bomgen.io.lifecycle import BASIS_FIELDS, assumed_design_basis, new_substation_prefill
from bomgen.io.loader import LoadedSubstation, load_library, with_design_basis
from bomgen.io.references import ALL_GENERATED, BRANCH_LABELS, RATING_FIELDS, ROLE_FIELDS
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.errors import LibraryPackageError
from bomgen.library_store.store import LibraryStore
from bomgen.models._base import InputModel
from bomgen.models.library import Library
from bomgen.models.project import (
    DesignConstants,
    Project,
    RegisterEntry,
    Spares,
    merge_defaults,
)
from bomgen.models.substation import (
    CableDefaults,
    EquipmentRole,
    SparesPolicy,
    Substation,
    Tagging,
)

CALCULATION_SHEETS = ("power_consumption", "heat_dissipation", "heat_calculations")


class SubstationNotFoundError(LookupError):
    """The project lists no substation with this id."""


class ProjectInvalidError(Exception):
    """project.yaml itself cannot be read, so no substation in it can be found."""

    def __init__(self, issues: list[Issue], problems: Sequence[dict[str, Any]] = ()) -> None:
        super().__init__("\n".join(str(i) for i in issues))
        self.issues = issues
        self.problems = problems  # the issues as Checks lists them (plan Q140)


def _rows(
    effective: BaseModel, default: BaseModel, written: BaseModel | None
) -> list[dict[str, Any]]:
    changed = written.model_fields_set if written is not None else set()
    return [
        {
            "key": key,
            "value": getattr(effective, key),
            "default": getattr(default, key),
            "changed": key in changed,
        }
        for key in type(effective).model_fields
    ]


def _device(library: Library | None, part_id: str | None) -> dict[str, Any] | None:
    if library is None or part_id is None:
        return None
    device = next((d for d in library.devices if d.part_id == part_id), None)
    if device is None:
        return {"known": False}
    return {
        "known": True,
        "make": device.make,
        "model": device.model,
        "category": device.category,
        "height_u": device.height_u,
    }


def _file_name(substation: Substation, entries: dict[str, RegisterEntry]) -> str | None:
    main = entries.get(substation.document)
    if main is None:
        return None
    return substation.output.resolve_file_name(main.doc_no, main.rev)


def _effective[M: InputModel](default: M, written: InputModel | None) -> M:
    """The default with the written keys on top; unvalidated when the merge is refused,
    so the page shows what the file says next to the loader's located issue."""
    try:
        return merge_defaults(default, written)
    except ValidationError:
        assert written is not None
        return default.model_copy(update={k: getattr(written, k) for k in written.model_fields_set})


def _library(project_file: Path, project: Project, store: LibraryStore) -> Library | None:
    """The project's library on its own, to name each part when the project has errors."""
    selection = project.library
    try:
        file = (
            project_file.parent / selection.file
            if selection.file is not None
            else store.library_file(selection.name, selection.version)
        )
        return load_library(file)
    except (InputError, LibraryPackageError, OSError):
        return None


def _substation_file(project_file: Path, project: Project, substation_id: str) -> Path:
    """The listed ``substation.yaml`` whose folder is ``substation_id``."""
    for path in project.substations:
        file = project_file.parent / path
        if file.parent.name == substation_id:
            return file
    raise SubstationNotFoundError(substation_id)


def _page(
    project_file: Path,
    project: Project | None,
    file: Path,
    substation: Substation | None,
    loaded: LoadedSubstation | None,
    problems: list[Issue],
    library: Library | None,
) -> dict[str, Any]:
    entries = (
        {
            e.key: e
            for e in project.documents
            if substation and e.substation == substation.substation.id
        }
        if project is not None
        else {}
    )
    try:
        text = file.read_text(encoding="utf-8")
    except OSError:
        text = ""
    at = places(project_file, file, loaded, library)
    page: dict[str, Any] = {
        "id": substation.substation.id if substation else file.parent.name,
        "name": substation.substation.name if substation else file.parent.name,
        "file": file,
        "project": (
            {
                "file": project_file,
                "name": project.project.name,
                "client": project.project.client,
                "library": {"name": project.library.name, "version": project.library.version},
            }
            if project is not None
            else None
        ),
        "yaml": text,
        "problems": [  # N11.13; each is an error, as on Checks (`fixButtons` looks for one)
            described({"level": "error", **dataclasses.asdict(i)}, at) for i in problems
        ],
    }
    if substation is None:
        return page
    defaults_c = with_design_basis(
        project.defaults.constants if project else DesignConstants(), substation
    )
    defaults_s = project.defaults.spares if project else Spares()
    constants = loaded.constants if loaded else _effective(defaults_c, substation.constants)
    spares = loaded.spares if loaded else _effective(defaults_s, substation.spares)
    page |= {
        "documents": list(entries.values()),
        "calculations": [
            {
                "key": key,
                "document": (sheet := getattr(substation.calculations, key)).document,
                "scope": sheet.scope,
                "entry": entries.get(sheet.document),
            }
            for key in CALCULATION_SHEETS
        ],
        "output": {
            "document": substation.document,
            "entry": entries.get(substation.document),
            "file_name": substation.output.file_name,
            "result": _file_name(substation, entries),
            "sheet_names": substation.output.sheet_names,
        },
        "constants": _rows(constants, defaults_c, substation.constants),
        "spares": _rows(spares, defaults_s, substation.spares),
        "design_basis": _design_basis(substation, file)
        | {  # the lists its vendor_list can name (plan M53)
            "vendor_lists": [
                {"key": v.key, "name": v.name} for v in (project.vendor_lists if project else [])
            ]
        },
        "loose_material": substation.loose_material,
        "equipment": [
            {**e.model_dump(mode="json"), "device": _device(library, e.part_id)}
            for e in substation.equipment
        ],
        "network": substation.network,
        "max_panels": substation.layout.max_panels,  # M62: None lets the fill open any
        "panels": len(loaded.panels) if loaded else None,
        # brand sets: the substation's own choice wins over the project's, key by key
        "catalogue_choice": (
            substation.catalogue_choice.model_dump(exclude_none=True)
            if substation.catalogue_choice
            else {}
        ),
        "project_choice": (
            project.defaults.catalogue_choice.model_dump(exclude_none=True) if project else {}
        ),
        "brands": brands(library) if library is not None else {},
    }
    return page


def _design_basis(substation: Substation, file: Path) -> dict[str, Any]:
    """What the substation writes in its design basis, the tagging in force, and which
    constants it feeds or the substation's own values override (ADR 0031), the spares
    policy and cord lengths an emptied field leaves (plan M123), and the values still
    assumed with where they came from (plan N8, ADR 0046)."""
    basis = substation.design_basis
    written = basis.model_dump(mode="json", exclude_unset=True) if basis else {}
    own = substation.constants.model_fields_set if substation.constants else set()
    feeds = {
        key: "substation" if key in own else "design_basis"
        for key in ("dc_voltage_v", "ac_voltage_v")
        if basis is not None and getattr(basis, key) is not None
    }
    tagging = basis.tagging if basis else Tagging()
    assumed = assumed_design_basis(file) if basis else None
    return {
        "written": written,
        "assumed": list(assumed.fields) if assumed else [],
        "filled_in": assumed.filled_in if assumed else None,
        "tagging": tagging.model_dump(mode="json"),
        "feeds": feeds,
        "defaults": {
            "spares_policy": SparesPolicy().model_dump(mode="json"),
            "cables": CableDefaults().model_dump(mode="json"),
        },
    }


def new_substation_basis(project_file: Path) -> dict[str, Any]:
    """The New substation dialog's step 2 (plan N8): each design basis value with where it
    came from ("previous", "standard" or None: not stated), the previous substation's name,
    whose enclosure a blank one takes, and the project's vendor lists."""
    prefill = new_substation_prefill(project_file)
    lists = read_yaml(project_file).data.get("vendor_lists") or []
    return {
        "previous": prefill.previous,
        "enclosure_from": prefill.enclosure_from,
        "design_basis": {
            key: {"value": prefill.values.get(key), "source": prefill.sources.get(key)}
            for key in BASIS_FIELDS
        },
        "vendor_lists": [{"key": v.get("key"), "name": v.get("name")} for v in lists],
    }


class Resolved(NamedTuple):
    """One substation of a project: loaded, or its file and located problems."""

    project: Project
    file: Path
    loaded: LoadedSubstation | None
    problems: list[Issue]
    warnings: Sequence[Issue] = ()
    source: LoadedSubstation | None = None  # as loaded, before the layout


# polish-v07 N11.13: a located problem's field by the label its screen gives it
# (docs/ui/editing.md "Field inventory"), by its path with the list indices left out
_FIELD_LABELS = {
    "substation.name": "Substation name",
    "document": "Main document",
    "output.file_name": "File name pattern",
    "output.include": "Optional sheets",
    "design_basis.dc_voltage_v": "DC supply voltage",
    "design_basis.ac_voltage_v": "AC supply voltage",
    "design_basis.lan": "LAN redundancy",
    "design_basis.time_sync": "Time synchronisation",
    "design_basis.purdue_scope": "Purdue scope",
    "design_basis.vendor_list": "Vendor list",
    "design_basis.notes": "Notes",
    "design_basis.spares_policy.minimum_per_part": "Minimum spares per part",
    "design_basis.spares_policy.categories": "Spare parts",
    "design_basis.spares_policy.families": "Spare parts",  # plan M175, ADR 0047
    "design_basis.cables.in_cabinet_m": "Patch cord length inside a cabinet",
    "design_basis.cables.inter_cabinet_m": "Patch cord length between cabinets",
    "design_basis.cables.external_m": "Cord length to the L3 network and external links",
    "network.ied_count": "Field IEDs",
    "network.topology": "Topology",
    "network.ring_max_switches": "Switches per ring",
    "network.l1_uplinks_per_switch": "L1 uplinks per switch",
    "network.l1_interlink": "A-B interlink",
    "network.l3_uplinks_per_l2": "L3 uplinks per L2",
    "network.l1_per_side": "L1 switches per side",
    "network.l2_per_side": "L2 switches per side",
    "network.ied_schedule": "IED schedule",
    "network.external_links": "External links",
    "spares.port_fraction": "Ports kept free on each switch",
    "spares.sfp_per_l1": "Spare SFPs on each L1 switch",
    "spares.dc_branches_per_feed": "Spare DC branches per feed",
    "spares.ac_branches": "Spare AC branches",
    "spares.rack_u_reserved": "Rack space kept free",
    "spares.terminals_fraction": "Spare terminals on each wiring strip",
    "catalogue_choice.mcb": "MCB make and series, AC",
    "catalogue_choice.mcb_dc": "MCB make and series, DC",
    "catalogue_choice.terminal_blocks": "Terminal blocks",
    "layout.max_panels": "Most panels",
    "loose_material.host_panel": "Document of",
    "equipment": "Parts",
    "panels": "Panels",
    "library": "Device library",
    "layout": "Panel layout",
}
# the last key of a path, where it means the same in every list
_KEY_LABELS = {
    "part_id": "Part",
    "ordering_code": "Part number",
    "qty": "Qty",
    "redundant": "A and B",
    "cable_manager": "Cable manager",
    "purpose": "Purpose",
    "tag": "Tag",
    "tag_type": "Type code",
    "first_nn": "First number",
    "hwio_points": "HWIO points",
    "note": "Note",
    "l2_ports": "Ports of the link to the L2 switch",
    "l2_speed": "Speed of the link to the L2 switch",
    "l2_media": "Media of the link to the L2 switch",
    "sfp": "SFP",
    "description": "Description",
    "fed_from": "Fed from",
    "cable": "Cable",
    "children": "Kit items",
    "cabinet_name": "Cabinet name",
    "cabinet_number": "Cabinet number",
    "tag_prefix": "Tag prefix",
    "ventilation": "Ventilation",
    "terminal_overrides": "Terminal quantities",
    "doc_no": "Document no.",
    "rev": "Rev",
    "issue_date": "Issue date",
    **{key: label for key, (label, _dc) in RATING_FIELDS.items()},
    **BRANCH_LABELS,
}
_CONSTANT_LABELS = {
    "dc_voltage_v": "DC supply voltage",
    "ac_voltage_v": "AC supply voltage",
    "power_margin": "Power margin",
    "current_factor": "Current factor",
    "btu_per_w": "Heat conversion",
    "t_max_c": "Maximum ambient",
    "t_int_c": "Internal limit",
    "air_constant_m3k_per_wh": "Air constant",
    "steel_coefficient_w_per_m2c": "Sheet-steel heat transfer",
    "min_main_mcb_a": "Minimum main MCB",
    "min_branch_mcb_a": "Smallest branch MCB",
    "inrush_min_ms": "Shortest inrush that sizes an MCB",
    "dc_float_v": "Battery float voltage",
}
# where in the app a substation.yaml key is set, by its first key
_SUBSTATION_PLACES = {
    "substation": "Settings, General",
    "document": "Settings, Output",
    "output": "Settings, Output",
    "calculations": "Settings, Documents",
    "constants": "Settings, Design constants",
    "design_basis": "Settings, Design basis",
    "network": "Parts",
    "spares": "Parts",
    "catalogue_choice": "Parts",
    "equipment": "Parts",
    "loose_material": "Loose material",
    "layout": "Panels board",
    "panels": "Panels",
    "library": "Device library",
}
_PROJECT_PLACES = {
    "documents": "Project, Documents",
    "vendor_lists": "Project, Vendor lists",
}


class Places(NamedTuple):
    """What names the places of one substation's problems: its panels, its parts and the
    rows of its substation.yaml as written, so a file that does not load is named too."""

    project_file: Path
    file: Path  # substation.yaml
    data: dict[str, Any]  # substation.yaml as written
    panels: dict[str, str]  # panel id to cabinet name
    library: Library | None


def places(
    project_file: Path, file: Path, loaded: LoadedSubstation | None, library: Library | None
) -> Places:
    try:
        data = read_yaml(file).data
    except InputError:
        data = {}
    panels = {p.id: p.cabinet_name for p in loaded.panels} if loaded is not None else {}
    return Places(project_file, file, data if isinstance(data, dict) else {}, panels, library)


def _tokens(location: str) -> list[str | int]:
    return [int(t) if t.isdigit() else t for t in re.findall(r"[^.\[\]]+", location)]


def _part_name(at: Places, part_id: object) -> str | None:
    part = at.library.get(str(part_id)) if at.library is not None and part_id else None
    if part is None:
        return str(part_id) if part_id else None
    return f"{part.make or ''} {part.model or part.part_id}".strip()


def _row_names(at: Places) -> list[str]:
    """The equipment rows as Parts names them (plan M146), from the rows as written, so a
    file that does not load is named too."""
    rows = at.data.get("equipment")
    labels = []
    for row in rows if isinstance(rows, list) else []:
        written = row if isinstance(row, dict) else {}
        role = None
        with contextlib.suppress(ValueError):
            role = EquipmentRole(str(written.get("role")))
        part_id = written.get("part_id")
        part = at.library.get(str(part_id)) if at.library is not None and part_id else None
        labels.append({"label": label_of(role, category_of(role, part))})
    numbered_labels(labels)
    return [r["label"] for r in labels]


def _row(data: dict[str, Any], key: str, index: int) -> dict[str, Any]:
    rows = data.get(key)
    row = rows[index] if isinstance(rows, list) and 0 <= index < len(rows) else None
    return row if isinstance(row, dict) else {}


def _field_label(tokens: Sequence[str | int]) -> str | None:
    keys = [t for t in tokens if isinstance(t, str)]
    if not keys:
        return None
    if keys[0] == "constants" and len(keys) > 1:
        return _CONSTANT_LABELS.get(keys[1])
    if keys[:2] == ["design_basis", "tagging"]:
        return "Device tags"
    if keys[:3] == ["design_basis", "spares_policy", "percent"]:
        return "Spare percentage"
    if keys[:3] == ["design_basis", "spares_policy", "family_percent"]:  # plan M175
        return "Spare percentage"
    if keys[:2] == ["output", "sheet_names"]:
        return "Sheet name"
    if keys[0] == "calculations":
        return "Calculation sheet document"
    for path, _asks, label in ROLE_FIELDS.values():  # a housekeeping part, by its own label
        if tuple(keys[-len(path) :]) == path and keys[-len(path) - 1 : -len(path)] in (
            ["options"],
            ["options_by_panel"],
        ):
            return label
    return _FIELD_LABELS.get(".".join(keys)) or _KEY_LABELS.get(keys[-1])


def _substation_place(at: Places, tokens: Sequence[str | int]) -> tuple[str | None, str | None]:
    """Where a substation.yaml path is set, and the panel it is on (``where``, ``panel``)."""
    head = tokens[0] if tokens else None
    if head == "equipment" and len(tokens) > 1 and isinstance(tokens[1], int):
        labels = _row_names(at)
        if not 0 <= tokens[1] < len(labels):
            return f"Parts, row {tokens[1] + 1}", None
        name = _part_name(at, _row(at.data, "equipment", tokens[1]).get("part_id"))
        label = labels[tokens[1]]  # the part in brackets tells which part (states.md section 7)
        return (f"Parts, {label} ({name})" if name else f"Parts, {label}"), None
    if tokens[:2] == ["loose_material", "items"] and len(tokens) > 2 and isinstance(tokens[2], int):
        loose = at.data.get("loose_material")
        item = _row(loose if isinstance(loose, dict) else {}, "items", tokens[2])
        loose_name = item.get("description") or _part_name(at, item.get("part_id"))
        number = f"Loose material, item {tokens[2] + 1}"
        return (f"{number} ({loose_name})" if loose_name else number), None
    if head == "generated_panels":
        generated = at.data.get("generated_panels")
        template = generated.get("cabinet_name") if isinstance(generated, dict) else None
        if tokens[1:2] == ["options_by_panel"] and len(tokens) > 2 and isinstance(template, str):
            with contextlib.suppress(KeyError, IndexError, ValueError):
                name = template.format(n=tokens[2])
                return name, name
        return ALL_GENERATED, None
    return _SUBSTATION_PLACES.get(str(head)), None


def _layout_place(at: Places, subject: str) -> tuple[str | None, str | None]:
    """The place a layout issue's subject names: a path, a panel or a panel number."""
    if subject in at.panels:
        return at.panels[subject], at.panels[subject]
    number = re.fullmatch(r"panel (\d+)", subject)
    generated = at.data.get("generated_panels")
    template = generated.get("cabinet_name") if isinstance(generated, dict) else None
    if number and isinstance(template, str):
        with contextlib.suppress(KeyError, IndexError, ValueError):
            name = template.format(n=int(number[1]))
            return name, name
    if "." in subject or "[" in subject:
        return _substation_place(at, _tokens(subject))
    rows = at.data.get("equipment")
    for index, row in enumerate(rows if isinstance(rows, list) else []):
        if isinstance(row, dict) and row.get("id") == subject.split("#")[0].split("/")[0]:
            return _substation_place(at, ["equipment", index])
    return None, None


def described(problem: dict[str, Any], at: Places) -> dict[str, Any]:
    """``problem`` with the ``label`` of its field and ``where`` it is set, in the words of
    the screens (polish-v07 N11.13; ``docs/ui/states.md`` section 7), and the ``panel_name``
    of the panel it is on. ``file`` and ``location`` stay, for Go to the field and the log."""
    file, location = Path(problem["file"]).resolve(), str(problem.get("location") or "")
    label = where = panel = None
    if location.startswith("layout: "):
        label = _FIELD_LABELS["layout"]
        where, panel = _layout_place(at, location.removeprefix("layout: "))
    elif file.parent.name == "panels" and file.parent.parent == at.file.resolve().parent:
        tokens = _tokens(location)
        label = _field_label(tokens)
        panel = at.panels.get(file.stem)
        if panel is None:
            with contextlib.suppress(InputError):
                named = read_yaml(file).data.get("cabinet_name")
                panel = named if isinstance(named, str) else None
        where = panel
    elif file == at.project_file.resolve():
        tokens = _tokens(location)
        label = _field_label(tokens)
        where = _PROJECT_PLACES.get(str(tokens[0]) if tokens else "", "Project")
    else:
        tokens = _tokens(location)
        label = _field_label(tokens)
        where, panel = _substation_place(at, tokens)
    if label is None:  # a key no screen names (a typo in a hand-edited file): its file and line
        where = ", ".join(filter(None, (panel, _file_line(file, problem.get("line"), at))))
    return {**problem, "label": label, "where": where, "panel_name": panel}


def _file_line(file: Path, line: object, at: Places) -> str:
    """``file`` as the engineer finds it: from the open substation's folder for its own
    files, else with its folder (``gis02/substation.yaml``), then the line when known."""
    own = at.file.resolve().parent
    name = (
        file.relative_to(own).as_posix() if file.is_relative_to(own) else "/".join(file.parts[-2:])
    )
    return f"{name}, line {line}" if line else name


def layout_message(issue: LayoutIssue) -> str:
    """The issue's message without the subject it repeats at the start."""
    lead = f"{issue.subject} "
    return issue.message[len(lead) :] if issue.message.startswith(lead) else issue.message


def _laid_out(found: Resolved) -> Resolved:
    """Generated panels re-laid out, as ``bomgen build`` does; layout errors block."""
    source = found.loaded
    assert source is not None
    found = found._replace(source=source)
    try:
        loaded, report = with_layout(source)
    except EngineError as exc:
        return found._replace(loaded=None, problems=[Issue(found.file, "layout", str(exc))])
    if report is None:
        return found._replace(loaded=loaded)
    errors = [
        Issue(found.file, f"layout: {i.subject}", i.message) for i in report.issues if i.is_error
    ]
    warnings = [
        Issue(found.file, f"layout: {i.subject}", i.message)
        for i in report.issues
        if not i.is_error
    ]
    return found._replace(loaded=None if errors else loaded, problems=errors, warnings=warnings)


def resolve(project_file: Path, substation_id: str, store: LibraryStore) -> Resolved:
    """Load the project and find ``substation_id`` in it.

    When the project has errors, ``problems`` holds this substation's issues and the
    project's own, not those of its other substations.
    """
    loaded_project, issues = load_with_issues(project_file, store)
    if loaded_project is not None:
        for loaded in loaded_project.substations:
            if loaded.substation.substation.id == substation_id:
                return _laid_out(Resolved(loaded.project, loaded.file, loaded, []))
        raise SubstationNotFoundError(substation_id)
    project = project_only(project_file)
    if project is None:
        at = places(project_file, project_file, None, None)
        located = [described({"level": "error", **dataclasses.asdict(i)}, at) for i in issues]
        raise ProjectInvalidError(issues, located)
    file = _substation_file(project_file, project, substation_id)
    others = {(project_file.parent / p).parent.resolve() for p in project.substations} - {
        file.parent.resolve()
    }
    problems = [i for i in issues if not others & set(i.file.resolve().parents)]
    return Resolved(project, file, None, problems)


def substation_page(project_file: Path, substation_id: str, store: LibraryStore) -> dict[str, Any]:
    """The Settings and Network view of one substation, or its located problems."""
    found = resolve(project_file, substation_id, store)
    if found.loaded is not None:
        loaded = found.loaded
        return _page(
            project_file, loaded.project, loaded.file, loaded.substation, loaded, [], loaded.library
        )
    try:
        substation: Substation | None = Substation.model_validate(read_yaml(found.file).data)
    except (InputError, ValidationError):
        substation = None
    library = _library(project_file, found.project, store)
    return _page(project_file, found.project, found.file, substation, None, found.problems, library)


_MISSING = object()


def check_settings_yaml(
    project_file: Path,
    substation_id: str,
    text: str,
    paths: Sequence[Sequence[str]],
    store: LibraryStore,
) -> dict[str, Any]:
    """``text`` as the new substation.yaml, checked and read for the Settings form (plan M37):
    its problems with their lines, the value at each of ``paths`` (``None`` when absent), and
    the top-level keys it changes outside them. Nothing is written."""
    file = substation_file(project_file, substation_id)
    check = check_yaml(project_file, text, substation=substation_id, store=store)
    problems = [
        {"file": str(i.file), "location": i.location, "message": i.message, "line": i.line}
        for i in check.issues
    ]
    if check.data is None:
        return {"problems": problems, "values": None, "other_changes": []}
    values = {}
    for path in paths:
        found = _at(check.data, path)
        values[".".join(path)] = None if found is _MISSING else found
    saved = read_yaml(file).data
    new, old = _without(check.data, paths), _without(saved, paths)
    other = [key for key in dict.fromkeys([*old, *new]) if old.get(key) != new.get(key)]
    return {"problems": problems, "values": values, "other_changes": other}


def _at(data: Any, path: Sequence[str]) -> Any:
    for key in path:
        if not isinstance(data, dict) or key not in data:
            return _MISSING
        data = data[key]
    return data


def _without(data: dict[str, Any], paths: Sequence[Sequence[str]]) -> dict[str, Any]:
    """``data`` without the values at ``paths``, and without mappings that leaves empty."""
    data = copy.deepcopy(data)
    for path in paths:
        parents = [data]
        for key in path[:-1]:
            child = parents[-1].get(key) if isinstance(parents[-1], dict) else None
            if not isinstance(child, dict):
                break
            parents.append(child)
        else:
            parents[-1].pop(path[-1], None)
            for depth in range(len(path) - 1, 0, -1):
                if parents[depth] == {}:
                    parents[depth - 1].pop(path[depth - 1], None)
    return data
