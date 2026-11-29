"""Create and delete projects and substations (plan M17d, ADR 0021).

Names are edited with ``fields.set_field`` (``project.name``, ``substation.name``); ids
name folders and register keys, so the app shows them read-only. A delete saves a backup
first (ADR 0012) and returns its file. A vendor list is removed with its users' choice of
it, and put back by Undo (G6).
"""

from __future__ import annotations

import json
import re
import shutil
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import TYPE_CHECKING, Any

from pydantic import ValidationError
from ruamel.yaml.comments import CommentedMap, CommentedSeq
from ruamel.yaml.scalarstring import DoubleQuotedScalarString

from bomgen.io.edit import (
    EditError,
    EditResult,
    commit,
    edit_substation,
    project_problems,
    substation_file,
)
from bomgen.io.errors import InputError, Issue
from bomgen.io.loader import LoadedProject, load_project
from bomgen.io.round_trip import (
    comment_of,
    dump_text,
    edit_document,
    insert_entry,
    load_text,
    remove_entry,
    set_comment,
    set_entry,
    write_atomic,
)
from bomgen.io.yaml_source import read_yaml
from bomgen.models.project import DesignConstants
from bomgen.models.substation import DesignBasis, Substation
from bomgen.models.template import SubstationTemplate
from bomgen.project_store.backup import backup_project
from bomgen.project_store.export import export_project, project_files
from bomgen.project_store.manifest import PROJECT_SUFFIX
from bomgen.project_store.rename import suggest_project_id

if TYPE_CHECKING:
    from bomgen.library_store.store import LibraryStore

PROJECT_FILE = "project.yaml"
SUBSTATIONS = "substations"
TEMPLATES = "templates"  # substation templates, in the project folder (plan M55, Q63)
_ROW_ONLY = ("qty", "tag", "first_nn")  # an equipment row's own values, not a template's
_ID = re.compile(r"^[a-z0-9][a-z0-9_-]*$")  # PanelId: a folder and register-key prefix
ASSUMED = "ASSUMED"  # the mark of a value nobody has confirmed (ADR 0046)
# The design basis values the New substation dialog fills in (plan N8), in the screens'
# order, each named as a sentence names it (docs/ui/states.md 6.5).
BASIS_FIELDS = {
    "dc_voltage_v": "DC voltage",
    "ac_voltage_v": "AC voltage",
    "time_sync": "time sync",
    "purdue_scope": "Purdue scope",
    "vendor_list": "vendor list",
}
_VOLTAGES = {"dc_voltage_v": 125, "ac_voltage_v": 230}  # each with the example in its message
FILLED_IN = "filled in"  # begins the design basis comment saying where its values came from


@dataclass(frozen=True)
class Created:
    """A new project: its file and the problems it has (e.g. a library not installed)."""

    project_file: Path
    issues: tuple[Issue, ...]


@dataclass(frozen=True)
class Template:
    """A saved substation template: its file key, name and content."""

    key: str
    name: str
    description: str | None
    template: SubstationTemplate


@dataclass(frozen=True)
class Deleted:
    """What a delete did; ``backup`` is the ``.bomproj`` saved first."""

    result: EditResult
    backup: Path | None


@dataclass(frozen=True)
class RemovedVendorList:
    """What ``remove_vendor_list`` took out, which ``restore_vendor_list`` puts back."""

    result: EditResult
    index: int
    entry: dict[str, Any]  # the list as the project file wrote it
    users: dict[str, int]  # substation id -> where ``vendor_list`` sat in its design basis


@dataclass(frozen=True)
class Prefill:
    """What the New substation dialog fills in (plan N8): the design basis of the substation
    made last, else the project's voltages; ``sources`` says which, for each value given."""

    previous: str | None  # the name of the substation made last
    values: dict[str, Any]
    sources: dict[str, str]  # "previous" or "standard"
    enclosure_from: str | None  # whose enclosure a blank one takes; None: the example's


@dataclass(frozen=True)
class AssumedBasis:
    """The design basis values marked ``ASSUMED`` and where they came from (ADR 0046)."""

    fields: tuple[str, ...]  # in ``BASIS_FIELDS`` order
    filled_in: str | None  # "filled in from <name>", "filled in with the standard values"


def project_id_for(name: str) -> str:
    """A folder-safe id from a project name: lower case, words joined by ``-``."""
    words = re.findall(r"[a-z0-9]+", name.lower())
    return "-".join(words)[:64].strip("-") or "project"


def create_project(
    workspace: Path,
    name: str,
    *,
    library_name: str,
    library_version: str,
    client: str | None = None,
    store: LibraryStore | None = None,
) -> Created:
    """Write ``<workspace>/<id>/project.yaml`` for a new project with no substations; the
    id comes from ``name`` and gets ``-2``, ``-3``, ... when the folder is taken."""
    if not name.strip():
        raise EditError("a project needs a name")
    project_id = project_id_for(name)
    if (workspace / project_id).exists():
        project_id = suggest_project_id(project_id, workspace)
    project: dict[str, Any] = {"id": project_id, "name": name.strip()}
    if client:
        project["client"] = client
    data = {
        "project": project,
        "library": {"name": library_name, "version": library_version},
        "documents": [],
        SUBSTATIONS: [],
    }
    project_file = workspace / project_id / PROJECT_FILE
    write_atomic(project_file, dump_text(_map(data)))
    return Created(project_file, tuple(project_problems(project_file, store=store)))


def create_substation(
    project_file: Path,
    substation_id: str,
    name: str,
    *,
    copy_from: str | None = None,
    today: date | None = None,
    setup: Mapping[str, Any] | None = None,
    from_template: str | None = None,
    store: LibraryStore | None = None,
) -> EditResult:
    """Add substation ``substation_id``: blank, or a copy of substation ``copy_from`` with
    its panels, settings and register documents. A blank substation gets three register
    documents (BOM, power, heat); ``setup`` gives the values of
    ``new_substation_seeds`` the engineer typed, and those not given keep the seed marked
    ``ASSUMED`` (the enclosure is the previous substation's, when it has one). ``setup``'s
    ``design_basis`` holds the values of the dialog's step 2 (plan N8) and ``confirmed``
    those the engineer stated; the others are marked ``ASSUMED`` (ADR 0046).
    ``from_template`` names a template of the project (plan M55) whose design
    basis, brands, spares, panel look, equipment and loose items the blank one starts with."""
    if not _ID.fullmatch(substation_id):
        raise EditError(
            f"substation id '{substation_id}' must be lower case letters, digits, - or _"
        )
    folder = project_file.parent / SUBSTATIONS / substation_id
    if folder.exists():
        raise EditError(f"{SUBSTATIONS}/{substation_id} already exists")
    project = load_text(project_file.read_text(encoding="utf-8-sig"))
    assumed: set[tuple[int, str]] = set()
    if copy_from is None:
        texts, entries, assumed = _blank(
            folder,
            substation_id,
            name,
            today or date.today(),
            setup or {},
            _template_data(project_file, from_template) if from_template else {},
            project_file,
        )
    else:
        texts, entries = _copy(project_file, project, copy_from, folder, substation_id, name)
    keys = {e.get("key") for e in project.get("documents") or []}
    clash = sorted(str(e["key"]) for e in entries if e["key"] in keys)
    if clash:
        raise EditError(f"the register already has {', '.join(clash)}")

    def change(root: CommentedMap) -> None:
        documents = _list(root, "documents")
        for index, entry in enumerate(entries):
            set_entry(documents, len(documents), entry)
            for field in ("doc_no", "issue_date"):
                if (index, field) in assumed:
                    set_comment(documents[len(documents) - 1], field, "ASSUMED")
        listed = _list(root, SUBSTATIONS)
        set_entry(listed, len(listed), f"{SUBSTATIONS}/{substation_id}/substation.yaml")

    edit_document(project, change)
    texts[project_file] = dump_text(project)
    return commit(project_file, substation_id, texts, store=store)


def new_substation_seeds(substation_id: str, *, today: date) -> dict[str, Any]:
    """What a blank substation gets for each value of the New substation dialog's setup step
    (plan M51) that the dialog leaves unset; the example project's values."""
    return {
        "cabinet_number": f"{substation_id.upper()}-PSA-{{n:04d}}",
        "cabinet_name": "PSA Cabinet - {n:03d}",
        "tag_prefix": "PSA{n}",
        "enclosure": {
            "make": "Rawabi",
            "model": "Fixed Frame",
            "ordering_code": "Fixed Frame",
            "h_mm": 2100,
            "d_mm": 1000,
            "w_mm": 800,
            "base_frame": {"h_mm": 100, "d_mm": 950, "w_mm": 750},
            "cable_entry": "top",
        },
        "documents": {
            kind: {"doc_no": "TBD", "rev": "00", "issue_date": today}
            for kind in ("bom", "power", "heat")
        },
    }


def new_substation_prefill(project_file: Path) -> Prefill:
    """The design basis the New substation dialog fills in (plan N8): each value the
    substation made last states, else the project's supply voltages; the engine has no
    standard for the other values, so they stay not stated."""
    previous = _previous(project_file)
    name, data = previous if previous else (None, {})
    basis = data.get("design_basis") or {}
    defaults = (read_yaml(project_file).data.get("defaults") or {}).get("constants") or {}
    values: dict[str, Any] = {}
    sources: dict[str, str] = {}
    for key in BASIS_FIELDS:
        if basis.get(key) is not None:
            values[key], sources[key] = basis[key], "previous"
        elif key in _VOLTAGES:
            standard = defaults.get(key, getattr(DesignConstants(), key))
            values[key], sources[key] = _number(standard), "standard"
    panels = data.get("generated_panels")
    enclosure = isinstance(panels, Mapping) and bool(panels.get("enclosure"))
    return Prefill(name, values, sources, name if enclosure else None)


def check_design_basis(values: Mapping[str, Any]) -> dict[str, str]:
    """The message for each value of the dialog's design basis (plan N8) the model refuses,
    in words; an empty value is not stated and is fine."""
    try:
        DesignBasis.model_validate(_stated(values))
    except ValidationError as error:
        refused: dict[str, str] = {}
        for problem in error.errors():
            key = str(problem["loc"][0])
            example = _VOLTAGES.get(key)
            words = f"Enter a voltage above 0, for example {example}." if example else None
            refused.setdefault(key, words or problem["msg"])
        return refused
    return {}


def assumed_design_basis(file: Path) -> AssumedBasis:
    """The design basis values ``file`` marks ``ASSUMED``, and the comment saying where a new
    substation's values came from (ADR 0046)."""
    text = file.read_text(encoding="utf-8-sig")
    if "design_basis" not in text:
        return AssumedBasis((), None)
    root = load_text(text)
    basis = root.get("design_basis")
    if not isinstance(basis, CommentedMap):
        return AssumedBasis((), None)
    marked = tuple(
        k for k in BASIS_FIELDS if k in basis and ASSUMED in comment_of(basis, k).split()
    )
    note = comment_of(root, "design_basis")
    return AssumedBasis(marked, note if note.startswith(FILLED_IN) else None)


def confirm_design_basis(
    project_file: Path,
    substation_id: str,
    names: Sequence[str],
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Drop the ``ASSUMED`` mark from the design basis values ``names`` (plan N8); a value no
    longer marked or no longer there is confirmed already. The comment saying where the
    values came from stays: it records how the substation began."""

    def change(root: CommentedMap) -> None:
        basis = root.get("design_basis")
        for key in names if isinstance(basis, CommentedMap) else ():
            words = comment_of(basis, key).split() if key in basis else []
            if ASSUMED in words:
                set_comment(basis, key, " ".join(w for w in words if w != ASSUMED))

    return edit_substation(project_file, substation_id, change, store=store)


def _stated(values: Mapping[str, Any]) -> dict[str, Any]:
    """The dialog's values that state something, a scope typed as text made a list."""
    stated = {k: v for k, v in values.items() if k in BASIS_FIELDS and v not in (None, "", [])}
    if isinstance(stated.get("purdue_scope"), str):
        stated["purdue_scope"] = [v for v in re.split(r"[\s,]+", stated["purdue_scope"]) if v]
    return stated


def _basis_values(values: Mapping[str, Any]) -> dict[str, Any]:
    """The dialog's design basis as the file writes it; refused in words when the model
    refuses a value."""
    refused = check_design_basis(values)
    if refused:
        raise EditError(" ".join(refused.values()))
    stated = _stated(values)
    for key in _VOLTAGES:
        if key in stated:
            stated[key] = _number(stated[key])
    return {key: stated[key] for key in BASIS_FIELDS if key in stated}


def _number(value: Any) -> int | float:
    number = float(value)
    return int(number) if number.is_integer() else number


def _previous(project_file: Path) -> tuple[str, Mapping[str, Any]] | None:
    """The name and data of the substation made last in the project: the last one listed
    whose file reads."""
    for path in reversed(read_yaml(project_file).data.get(SUBSTATIONS) or []):
        file = project_file.parent / str(path)
        try:
            data: Mapping[str, Any] = read_yaml(file).data
        except (InputError, OSError):
            continue
        info = data.get("substation") or {}
        return str(info.get("name") or info.get("id") or file.parent.name), data
    return None


def _filled_in(project_file: Path, keys: Sequence[str]) -> str | None:
    """Where the assumed values ``keys`` came from, as the design basis comment says it."""
    prefill = new_substation_prefill(project_file)
    sources = {prefill.sources.get(key) for key in keys}
    if "previous" in sources:
        also = " and the standard values" if "standard" in sources else ""
        return f"{FILLED_IN} from {prefill.previous}{also}"
    return f"{FILLED_IN} with the standard values" if "standard" in sources else None


def _blank(
    folder: Path,
    substation_id: str,
    name: str,
    today: date,
    setup: Mapping[str, Any],
    template: Mapping[str, Any],
    project_file: Path,
) -> tuple[dict[Path, str | None], list[dict[str, Any]], set[tuple[int, str]]]:
    seeds = new_substation_seeds(substation_id, today=today)
    given_basis = _basis_values(setup.get("design_basis") or {})
    previous = _previous(project_file)
    before = previous[1].get("generated_panels") if previous else None
    if not setup.get("enclosure") and isinstance(before, Mapping) and before.get("enclosure"):
        seeds["enclosure"] = seeds["enclosure"] | dict(before["enclosure"])  # still ASSUMED
    keys = {kind: f"{substation_id}-{kind}" for kind in ("bom", "power", "heat")}
    sheet = {"scope": name}
    given_docs: Mapping[str, Mapping[str, Any]] = setup.get("documents") or {}
    data = {
        "substation": {"id": substation_id, "name": name},
        "document": keys["bom"],
        "calculations": {
            "power_consumption": {"document": keys["power"], **sheet},
            "heat_dissipation": {"document": keys["heat"], **sheet},
            "heat_calculations": {"document": keys["heat"], **sheet},
        },
        "panels": [],
        "generated_panels": {  # as the example project's; equipment needs it (ADR 0013)
            "id": "psa{n}",
            "cabinet_number": setup.get("cabinet_number") or seeds["cabinet_number"],
            "cabinet_name": setup.get("cabinet_name") or seeds["cabinet_name"],
            "tag_prefix": setup.get("tag_prefix") or seeds["tag_prefix"],
            "sheet_name": "{n}",
            "kind": "network",
            "enclosure": seeds["enclosure"] | dict(setup.get("enclosure") or {}),
            "document": keys["bom"],
            "options": {"inter_panel_terminals": 40},  # network cabinets (spec, XIP)
        },
    }
    generated: dict[str, Any] = data["generated_panels"]  # type: ignore[assignment]
    look = dict(template.get("panels") or {})
    generated.update(look)
    for key in ("design_basis", "catalogue_choice", "spares"):
        if template.get(key):
            data[key] = template[key]
    if given_basis:
        data["design_basis"] = {**(template.get("design_basis") or {}), **given_basis}
    if template.get("equipment"):
        data["equipment"] = list(template["equipment"])
    if template.get("loose_items"):
        host = str(generated["id"]).format(n=1)  # the first generated panel
        data["loose_material"] = {"host_panel": host, "items": list(template["loose_items"])}
    entries = []
    assumed: set[tuple[int, str]] = set()  # (entry, field) left at the seed
    for index, (kind, key) in enumerate(keys.items()):
        given = given_docs.get(kind) or {}
        document = seeds["documents"][kind] | {k: v for k, v in given.items() if v}
        document["rev"] = DoubleQuotedScalarString(document["rev"])  # a revision stays text
        entries.append({"key": key, "substation": substation_id, **document})
        assumed |= {(index, field) for field in ("doc_no", "issue_date") if not given.get(field)}
    root = _map(data)
    for field in ("cabinet_number", "enclosure"):  # no source names them for a new substation
        if not setup.get(field) and field not in look:
            set_comment(root["generated_panels"], field, "ASSUMED")
    stated = set(setup.get("confirmed") or ())
    unconfirmed = [key for key in given_basis if key not in stated]
    for key in unconfirmed:
        set_comment(root["design_basis"], key, ASSUMED)
    filled_in = _filled_in(project_file, unconfirmed)
    if filled_in:
        set_comment(root, "design_basis", filled_in)
    texts: dict[Path, str | None] = {folder / "substation.yaml": dump_text(root)}
    return texts, entries, assumed


def save_template(
    project_file: Path, substation_id: str, name: str, description: str | None = None
) -> Path:
    """Write ``templates/<key>.yaml`` from a substation: its design basis, brands, spares, the
    generated panels' look, the equipment's parts and roles, and the loose items; never its
    panels, documents or quantities (plan M55)."""
    if not name.strip():
        raise EditError("a template needs a name")
    file = project_file.parent / TEMPLATES / f"{project_id_for(name)}.yaml"
    if file.exists():
        raise EditError(f"a template named '{name.strip()}' already exists")
    data = read_yaml(substation_file(project_file, substation_id)).data
    template: dict[str, Any] = {"name": name.strip()}
    if description and description.strip():
        template["description"] = description.strip()
    for key in ("design_basis", "catalogue_choice", "spares"):
        if data.get(key):
            template[key] = data[key]
    panels = data.get("generated_panels") or {}
    look = {
        k: panels[k] for k in ("cabinet_name", "tag_prefix", "kind", "enclosure") if k in panels
    }
    if panels.get("options"):
        look["options"] = panels["options"]
    if look:
        template["panels"] = look
    template["equipment"] = [
        {k: v for k, v in entry.items() if k not in _ROW_ONLY}
        for entry in data.get("equipment") or []
    ]
    items = (data.get("loose_material") or {}).get("items") or []
    template["loose_items"] = [{k: v for k, v in i.items() if k != "fed_from"} for i in items]
    try:
        SubstationTemplate.model_validate(template)
    except ValidationError as error:
        raise EditError(f"the substation does not make a valid template: {error}") from None
    write_atomic(file, dump_text(_map(template)))
    return file


def list_templates(project_file: Path) -> list[Template]:
    """The project's templates by name; a file that does not validate is left out."""
    found = []
    for file in sorted((project_file.parent / TEMPLATES).glob("*.yaml")):
        try:
            template = SubstationTemplate.model_validate(read_yaml(file).data)
        except (ValidationError, InputError):
            continue
        found.append(Template(file.stem, template.name, template.description, template))
    return sorted(found, key=lambda t: t.name.lower())


def _template_data(project_file: Path, key: str) -> Mapping[str, Any]:
    file = project_file.parent / TEMPLATES / f"{key}.yaml"
    if not file.is_file():
        raise EditError(f"there is no template '{key}' in this project")
    data: Mapping[str, Any] = read_yaml(file).data
    return data


def _copy(
    project_file: Path,
    project: CommentedMap,
    source_id: str,
    folder: Path,
    substation_id: str,
    name: str,
) -> tuple[dict[Path, str | None], list[dict[str, Any]]]:
    source_file = substation_file(project_file, source_id)
    renamed: dict[str, str] = {}
    entries: list[dict[str, Any]] = []
    for entry in project.get("documents") or []:
        if entry.get("substation") != source_id:
            continue
        key = str(entry["key"])
        new_key = (
            substation_id + key[len(source_id) :]
            if key.startswith(source_id)
            else f"{substation_id}-{key}"
        )
        renamed[key] = new_key
        entries.append({**dict(entry), "key": new_key, "substation": substation_id})
    texts: dict[Path, str | None] = {}
    for path in sorted(source_file.parent.rglob("*.yaml")):
        data = load_text(path.read_text(encoding="utf-8-sig"))
        if path == source_file:
            set_entry(data["substation"], "id", substation_id)
            set_entry(data["substation"], "name", name)
        _rename_documents(data, renamed)
        texts[folder / path.relative_to(source_file.parent)] = dump_text(data)
    return texts, entries


def _rename_documents(node: Any, renamed: Mapping[str, str]) -> None:
    """Point every ``document:`` key at the copy's register entries."""
    if isinstance(node, CommentedMap):
        for key, value in node.items():
            if key == "document" and isinstance(value, str) and value in renamed:
                set_entry(node, key, renamed[value])
            else:
                _rename_documents(value, renamed)
    elif isinstance(node, CommentedSeq):
        for item in node:
            _rename_documents(item, renamed)


def delete_substation(
    project_file: Path,
    substation_id: str,
    *,
    store: LibraryStore | None = None,
) -> Deleted:
    """Back the project up, then remove the substation's folder, its entry in
    ``substations`` and its register documents."""
    file = substation_file(project_file, substation_id)
    project = load_text(project_file.read_text(encoding="utf-8-sig"))

    def change(root: CommentedMap) -> None:
        documents = _list(root, "documents")
        for index in reversed(range(len(documents))):
            if documents[index].get("substation") == substation_id:
                remove_entry(documents, index)
        listed = root[SUBSTATIONS]
        for index in reversed(range(len(listed))):
            if (project_file.parent / str(listed[index])).resolve() == file.resolve():
                remove_entry(listed, index)

    edit_document(project, change)
    texts: dict[Path, str | None] = {project_file: dump_text(project)}
    texts |= {path: None for path in file.parent.rglob("*.yaml")}
    check = commit(project_file, None, texts, store=store, dry_run=True)
    if not check.written:
        return Deleted(check, None)
    backup = backup_project(project_file)
    result = commit(project_file, None, texts, store=store)
    if result.written:
        shutil.rmtree(file.parent, ignore_errors=True)
    return Deleted(result, backup)


def vendor_list_users(loaded: LoadedProject, key: str) -> list[Substation]:
    """The substations whose design basis names vendor list ``key`` (ADR 0031)."""
    return [
        s.substation
        for s in loaded.substations
        if s.substation.design_basis is not None and s.substation.design_basis.vendor_list == key
    ]


def remove_vendor_list(
    project_file: Path, index: int, *, store: LibraryStore | None = None
) -> RemovedVendorList:
    """Remove vendor list ``index`` and, in the same checked write, the ``vendor_list`` of
    each design basis naming it (an emptied design basis goes too, as when the Design basis
    tab picks None); ``restore_vendor_list`` takes the answer back."""
    try:
        loaded = load_project(project_file, store=store)
    except InputError:
        raise EditError(
            "Fix the project's problems first: which substations use the list is not known."
        ) from None
    lists = loaded.project.vendor_lists
    if not 0 <= index < len(lists):
        raise EditError(f"There is no vendor list {index + 1}.")
    project = load_text(project_file.read_text(encoding="utf-8-sig"))
    entry = json.loads(json.dumps(project["vendor_lists"][index], default=str))
    edit_document(project, lambda root: remove_entry(root["vendor_lists"], index))
    texts: dict[Path, str | None] = {project_file: dump_text(project)}
    users: dict[str, int] = {}
    for sub in vendor_list_users(loaded, lists[index].key):
        file = substation_file(project_file, sub.substation.id)
        data = load_text(file.read_text(encoding="utf-8-sig"))
        users[sub.substation.id] = list(data["design_basis"]).index("vendor_list")

        def change(root: CommentedMap) -> None:
            remove_entry(root["design_basis"], "vendor_list")
            if not root["design_basis"]:
                remove_entry(root, "design_basis")

        edit_document(data, change)
        texts[file] = dump_text(data)
    return RemovedVendorList(commit(project_file, None, texts, store=store), index, entry, users)


def restore_vendor_list(
    project_file: Path,
    index: int,
    entry: Mapping[str, Any],
    users: Mapping[str, int],
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Put back what ``remove_vendor_list`` took: the list at ``index`` and each user's
    ``vendor_list`` where it sat in its design basis (Undo)."""
    project = load_text(project_file.read_text(encoding="utf-8-sig"))
    edit_document(project, lambda root: insert_entry(_list(root, "vendor_lists"), index, entry))
    texts: dict[Path, str | None] = {project_file: dump_text(project)}
    for substation_id, position in users.items():
        file = substation_file(project_file, substation_id)
        data = load_text(file.read_text(encoding="utf-8-sig"))

        def change(root: CommentedMap, position: int = position) -> None:
            basis = root.get("design_basis")
            if not isinstance(basis, CommentedMap):
                set_entry(root, "design_basis", {"vendor_list": entry["key"]})
            elif "vendor_list" in basis:
                return  # picked again since the removal: that choice stays
            elif position < len(basis):
                basis.insert(position, "vendor_list", entry["key"])
            else:
                set_entry(basis, "vendor_list", entry["key"])

        edit_document(data, change)
        texts[file] = dump_text(data)
    return commit(project_file, None, texts, store=store)


def delete_project(project_file: Path, deleted_folder: Path) -> Path:
    """Save the project as ``<deleted_folder>/<id>.bomproj``, then remove what it carries plus
    ``out/`` and ``__pycache__``; the returned file restores it (ADR 0012).

    Anything the ``.bomproj`` does not carry (``Backups/``, other ``.bomproj`` files) stays,
    and so does the folder while it holds anything. A folder holding ``.git``, the home
    folder and a drive root are refused before anything is saved or removed.
    """
    folder = project_file.parent.resolve()
    if (folder / ".git").exists():
        raise EditError(
            f"refusing to delete {folder}: it holds a .git folder, which the .bomproj would not "
            "keep; move the project to a folder of its own first"
        )
    if folder == Path.home().resolve() or _is_drive_root(folder):
        raise EditError(f"refusing to delete {folder}: it is the home folder or a drive root")
    data = read_yaml(project_file).data
    project_id = str((data.get("project") or {}).get("id") or project_file.parent.name)
    deleted_folder.mkdir(parents=True, exist_ok=True)
    target = deleted_folder / f"{project_id}{PROJECT_SUFFIX}"
    for number in range(2, 1000):
        if not target.exists():
            break
        target = deleted_folder / f"{project_id}-{number}{PROJECT_SUFFIX}"
    saved = export_project(project_file, target).path
    for name in project_files(folder):
        (folder / name).unlink()
    for skipped in ("out", "__pycache__"):
        for directory in sorted(folder.rglob(skipped), reverse=True):
            if directory.is_dir() and not directory.is_symlink():
                shutil.rmtree(directory)
    for directory in sorted((p for p in folder.rglob("*") if p.is_dir()), reverse=True):
        if not directory.is_symlink() and not any(directory.iterdir()):
            directory.rmdir()
    if not any(folder.iterdir()):
        folder.rmdir()
    return saved


def _is_drive_root(path: Path) -> bool:
    return path == Path(path.anchor)


def _map(data: Mapping[str, Any]) -> CommentedMap:
    node = CommentedMap()
    set_entry(node, "_", dict(data))
    value: CommentedMap = node["_"]
    return value


def _list(root: CommentedMap, key: str) -> CommentedSeq:
    if not isinstance(root.get(key), CommentedSeq):
        set_entry(root, key, [])
    value: CommentedSeq = root[key]
    if value.fa.flow_style():
        value.fa.set_block_style()  # entries one per line, as the files write them
    return value
