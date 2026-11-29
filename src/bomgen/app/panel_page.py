"""One panel for the panel editor (plan M32a; ``docs/ui/screens.md``, Panel editor).

Generated panels come from the layout as ``bomgen build`` makes them: their devices are
the board's units, their options are read with ``bomgen.io.edit.panel_options``, and
their port plans are the equipment rows' with the BOM lines the engine made of them.
"""

from __future__ import annotations

import dataclasses
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from ruamel.yaml.comments import CommentedMap

from bomgen.app.network import _board
from bomgen.app.output import problems_of, stopped
from bomgen.app.substations import Resolved, resolve
from bomgen.checks import check_report, duplicate_tag_checks
from bomgen.engine.ac_dist import kit_loads
from bomgen.engine.errors import EngineError
from bomgen.engine.housekeeping import (
    FORCED_FANS,
    FORCED_THERMOSTATS,
    LAMPS,
    NATURAL_FILTERS,
    NATURAL_THERMOSTATS,
    missing_roles,
)
from bomgen.engine.layout import PanelFill, layout_preview, runs
from bomgen.engine.mcb import has_branch_mcb
from bomgen.engine.names import row_names
from bomgen.engine.network import cable_managers, port_plan
from bomgen.engine.pipeline import build
from bomgen.engine.rules_text import cable_manager_rule, grounding_rule
from bomgen.engine.terminals import StrayStripOverridesError
from bomgen.engine.units import DeviceRow, expand_devices
from bomgen.io.edit import panel_options
from bomgen.io.errors import Issue, Loc
from bomgen.io.loader import LoadedSubstation
from bomgen.io.parts_edit import has_l2_link
from bomgen.io.references import RATING_FIELDS, ROLE_FIELDS
from bomgen.io.round_trip import dump_text, load_text, remove_entry
from bomgen.io.yaml_source import pending_texts, read_yaml
from bomgen.library_store.store import LibraryStore
from bomgen.models.bom import BomLine, Group, QtySum, StripRow
from bomgen.models.calc import DcMains, FanChoice, HousekeepingBranch, SpareRatings
from bomgen.models.library import Category
from bomgen.models.output import Derived
from bomgen.models.panel import Panel, PanelOptions
from bomgen.models.substation import EquipmentRole, GeneratedPanels

SIZED = (EquipmentRole.L1_SWITCH, EquipmentRole.L2_SWITCH)  # their port plans are computed
TEMPLATE = ("cabinet_name", "cabinet_number", "tag_prefix", "sheet_name")
KIT_DEFAULTS = {  # the spec's kit (Housekeeping kit (group D)); unset counts take these
    "lamps": LAMPS,
    "fans": FORCED_FANS,
    "thermostats_forced": FORCED_THERMOSTATS,
    "thermostats_natural": NATURAL_THERMOSTATS,
    "filters": NATURAL_FILTERS,
}


class PanelNotFoundError(LookupError):
    """The substation has no panel with this id."""


def _qty(line: BomLine) -> str:
    return "+".join(map(str, line.qty.parts)) if isinstance(line.qty, QtySum) else str(line.qty)


def _ports(
    loaded: LoadedSubstation, panel: Panel, fill: PanelFill, lines: Sequence[BomLine]
) -> list[Any]:
    """Each row's port plan: its device's own (editable unless sized), the one the row reads
    (plan M96), the engine's lines.

    A device is offered an allocation only when it has a link to the L2 switch or a port plan
    written (plan M89): a monitor or a plain KVM has neither."""
    equipment = loaded.substation.equipment
    names = row_names(equipment, loaded.library)  # a section is a row: no "(1 of 3)" (M147)
    try:
        tagged: Sequence[DeviceRow] = expand_devices(panel, loaded.library, tagging=loaded.tagging)
    except EngineError:  # a first number that cannot be used: the build says so
        tagged = ()
    rows = []
    for n, run in enumerate(runs(fill)):
        device, part_id = run[0].device, run[0].part_id
        index, entry = next((i, e) for i, e in enumerate(equipment) if e.id == device)
        row = tagged[n] if tagged else None
        tag = row.tag if row else None
        short = (tag or "").removeprefix(f"{panel.tag_prefix}-")
        used = port_plan(panel, row) if row else panel.port_plans.get(part_id)
        base = loaded.library.get(entry.part_id) if entry.part_id else None  # not a derived id
        linked = has_l2_link(entry, base)
        rows.append(
            {
                "device": device,
                "name": names[device],
                "role": entry.role.value,
                "part_id": part_id,
                "tag": tag,  # the row's BOM tag, which tells two rows of a device apart
                "editable": entry.role not in SIZED,
                "offered": entry.role not in SIZED and (linked or entry.port_plan is not None),
                "equipment": index,
                "own": entry.port_plan.model_dump(mode="json") if entry.port_plan else None,
                "used": used.model_dump(mode="json") if used else None,
                "label": _part_label(loaded, part_id),  # make and model (polish-v07 N11.43)
                "l2": {
                    "ports": entry.l2_ports,
                    "speed": entry.l2_speed.value,
                    "media": entry.l2_media.value,
                }
                if linked
                else None,
                "lines": [
                    {
                        "description": x.description,
                        "part_id": x.part_id,
                        "label": _part_label(loaded, x.part_id) if x.part_id else None,
                        "qty": _qty(x),
                    }
                    for x in lines
                    if x.group is Group.C and tag and (x.tag or "").startswith(f"{short} ")
                ],
            }
        )
    return rows


def _part_label(loaded: LoadedSubstation, part_id: str) -> str:
    found = loaded.library.get(part_id)
    return " ".join(x for x in (found.make, found.model) if x) if found else part_id


def _alarm(loaded: LoadedSubstation, part_id: str) -> dict[str, bool]:
    """Whether the part has a branch MCB, and the library's alarm on its trip (plan M58)."""
    found = loaded.library.get(part_id)
    if found is None:
        return {"branch_mcb": False, "alarm_default": False}
    return {"branch_mcb": has_branch_mcb(found), "alarm_default": found.alarm_on_branch_mcb}


def _tagging(loaded: LoadedSubstation, panel: Panel) -> list[dict[str, Any]]:
    """Per device row: its units' tags (the placeholders of the tag fields) and the
    duplicate-tag check's sentence when one of them is another unit's too (plan M59)."""
    blank: list[dict[str, Any]] = [{"tags": [], "duplicate": None} for _ in panel.devices]
    try:
        expanded = [
            (p, expand_devices(p, loaded.library, tagging=loaded.tagging)) for p in loaded.panels
        ]
    except EngineError:
        return blank
    rows = next((r for p, r in expanded if p.id == panel.id), ())
    if len(rows) != len(panel.devices):
        return blank
    duplicate = {
        item.subject: f"{item.subject}: {item.message}" for item in duplicate_tag_checks(expanded)
    }
    return [
        {
            "tags": [t for t in row.unit_tags if t is not None],
            "duplicate": next((duplicate[t] for t in row.unit_tags if t in duplicate), None),
        }
        for row in rows
    ]


def part_list(loaded: LoadedSubstation) -> list[dict[str, str]]:
    """Every part of the substation's library, for the hand-written panels' device picker."""
    return [
        {
            "part_id": d.part_id,
            "label": _part_label(loaded, d.part_id),
            "category": d.category.value,
        }
        for d in loaded.library.devices
    ]


RATING_AT = re.compile(r"(options|generated_panels\.options(?:_by_panel\[(\d+)\])?)\.(.+)")


def _refused_path(location: str) -> Loc | None:
    """The path of an MCB rating field (plan M106) or a housekeeping part's field (plan M124)
    at ``location``: a panel file's ``options``, or the generated panels' shared ``options``
    or ``options_by_panel[n]`` in substation.yaml."""
    match = RATING_AT.fullmatch(location)
    if match is None:
        return None
    head, number, rest = match.groups()
    field = tuple(rest.split("."))
    if not (
        (len(field) == 1 and field[0] in RATING_FIELDS)
        or (len(field) == 3 and field[:2] == ("housekeeping", "branch_ratings"))
        or any(field == path for path, _, _ in ROLE_FIELDS.values())
    ):
        return None
    if head == "options":
        return ("options", *field)
    if number is None:
        return ("generated_panels", "options", *field)
    return ("generated_panels", "options_by_panel", int(number), *field)


def _without_refused(
    project_file: Path, substation_id: str, found: Resolved, store: LibraryStore
) -> tuple[Resolved, list[tuple[Issue, Loc]]]:
    """When the only problems are refused MCB ratings (plan M106) or housekeeping parts the
    library lacks (plan M124) in panel options, the substation loaded as if those values were
    not written, and the refusals; else ``found`` as it is. So the editor still opens on a
    file that holds such a value."""
    refused = [(i, path) for i in found.problems if (path := _refused_path(i.location))]
    if found.loaded is not None or not refused or len(refused) != len(found.problems):
        return found, []
    texts: dict[Path, CommentedMap] = {}
    for issue, path in refused:
        file = issue.file.resolve()
        if file not in texts:
            texts[file] = load_text(file.read_text(encoding="utf-8-sig"))
        node: Any = texts[file]
        for key in path[:-1]:
            node = node[key]
        remove_entry(node, path[-1])
    with pending_texts({file: dump_text(data) for file, data in texts.items()}):
        again = resolve(project_file, substation_id, store)
    return (again, refused) if again.loaded is not None else (found, [])


def _written_refused(
    options: list[dict[str, Any]],
    refused: list[tuple[Issue, Loc]],
    file: Path,
    number: int | None,
) -> list[dict[str, Any]]:
    """This panel's refused values with their messages; ``options`` show them as written.
    ``file`` holds the panel's options: its own file, or substation.yaml for generated panel
    ``number``, whose shared options and its own count, not another panel's."""
    data = read_yaml(file).data
    rows = {o["key"]: o for o in options}
    found = []
    for issue, path in refused:
        shared = path[:2] == ("generated_panels", "options")
        if issue.file.resolve() != file.resolve() or (
            number is not None and not shared and path[2] != number
        ):
            continue
        value: Any = data
        for key in path:
            value = value[key]
        found.append({"path": list(path), "value": value, "message": issue.message})
        field = path[1:] if number is None else path[2:] if shared else path[3:]
        row = rows.get(str(field[0]))
        if row is None:
            continue
        columns = ["shared", *([] if row["own"] else ["value"])] if shared else ["value"]
        row["own"] = row["own"] or not shared
        for column in columns:
            if len(field) == 1:
                row[column] = value
                continue
            node = row[column]
            for key in field[1:-1]:
                node = node.setdefault(key, {})
            node[field[-1]] = value
    return found


def panel_page(
    project_file: Path, substation_id: str, panel_id: str, store: LibraryStore
) -> dict[str, Any]:
    """The panel editor's view of one panel, or the substation's problems when it can't load;
    when the engine stops the panel still loads, ``reason`` says so in words and ``detail``
    holds the engine's own text (M160)."""
    found = resolve(project_file, substation_id, store)
    page: dict[str, Any] = {
        "problems": problems_of(project_file, found, store),
        "reason": None,
        "detail": None,
        "panel": None,
        # refused values in the panel's options, on their fields (plans M106, M124)
        "refused": [],
        # overrides on strips the panel does not have, which stop the values (M181)
        "stray_strips": [],
    }
    found, refused = _without_refused(project_file, substation_id, found, store)
    loaded = found.loaded
    if loaded is None:
        count = len(found.problems)
        page["reason"] = f"{count} error{'' if count == 1 else 's'} in the input files"
        return page
    panel = next((p for p in loaded.panels if p.id == panel_id), None)
    if panel is None:
        raise PanelNotFoundError(panel_id)
    file = loaded.panel_files[panel.id]
    layout = layout_preview(found.source or loaded) if panel.generated else None
    board = next(b for b in _board(loaded, layout) if b["id"] == panel.id) if layout else None
    fill = (
        next(f for p, f in zip(layout.panels, layout.fills, strict=True) if p.id == panel.id)
        if layout
        else None
    )
    units = board["units"] if board else []
    lines: Sequence[BomLine] = []
    main: DcMains | None = None
    spares: SpareRatings | None = None
    strips: Sequence[StripRow] = ()
    kit: list[HousekeepingBranch] = []
    fan: FanChoice | None = None
    managers: Derived[int] | None = None
    named: dict[str, dict[str, str | None]] = {}
    try:
        result = build(loaded)
        lines = next(b.lines for b in result.panels if b.panel_id == panel.id)
        main = next((m for m in result.mains if m.panel_id == panel.id), None)
        spares = next((s for s in result.spares if s.panel_id == panel.id), None)
        strips = next((s.strips for s in result.strips if s.panel_id == panel.id), ())
        kit = [b for b in result.housekeeping if b.panel_id == panel.id]
        fan = next((f for f in result.fans if f.panel_id == panel.id), None)
        count = cable_managers(expand_devices(panel, loaded.library, tagging=loaded.tagging))
        managers = Derived[int](value=count, rule=cable_manager_rule(count))
        named = {  # each override in the words Checks and Build print (polish-v07 N11.41)
            i.subject: {"label": i.label, "panel_name": i.panel_name}
            for i in check_report(loaded, result).items
            if i.check == "override" and i.panel_id == panel.id and i.subject
        }
    except EngineError as exc:
        page["reason"] = stopped("automatic values for this substation")  # M160: as on Checks
        page["detail"] = str(exc)
        if isinstance(exc, StrayStripOverridesError) and exc.panel_id == panel.id:
            page["stray_strips"] = _strays(panel, exc)
    busbars = loaded.library.catalogues.busbars
    chosen = [busbars[k].tag or k for k in panel.options.grounding_busbars if k in busbars]
    tagging = _tagging(loaded, panel)
    mirror_of = read_yaml(file).data.get("mirror_of")
    mirrored = next((p for p in loaded.panels if p.id == mirror_of), None)
    page |= {
        "panel": {
            "id": panel.id,
            "number": board["number"] if board else None,
            "cabinet_number": panel.cabinet_number,
            "cabinet_name": panel.cabinet_name,
            "sheet": panel.sheet_name,
            "kind": panel.kind.value,
            "side": board["side"] if board else panel.lan,
            "pair": board["pair"] if board else None,
            "tag_prefix": panel.tag_prefix,
            "lan": panel.lan,
            "generated": panel.generated,
            "manual": panel.id in loaded.manual_panel_ids,
            "mirror_of": mirror_of,
            # the mirrored panel's name, which the screen prints (polish-v07 N11.42)
            "mirror_name": mirrored.cabinet_name if mirrored else None,
            "notes": panel.notes,  # never printed (plan M70)
            "file": str(file),
        },
        # the numbering every generated panel shares (ALI-5, ALI-13); {n} is the panel number
        "template": {k: getattr(loaded.substation.generated_panels, k) for k in TEMPLATE}
        if panel.generated and loaded.substation.generated_panels
        else None,
        "enclosure": panel.enclosure.model_dump(mode="json", exclude_none=True),
        # what every generated panel shares, and whether this one has its own (plan M50)
        "shared": _shared(loaded.substation.generated_panels, board["number"]) if board else None,
        "document": panel.document,
        "documents": [
            e.model_dump(mode="json")
            for e in loaded.project.documents
            if e.substation == substation_id
        ],
        "options": (
            [dataclasses.asdict(o) for o in panel_options(loaded, board["number"])]
            if board
            else _own_options(panel, mirrored, file)
        ),
        "devices": (
            [
                {
                    **{k: u[k] for k in ("device", "part_id", "label", "role", "side", "n")},
                    "name": u["name"],  # as Panel layout names the unit (plan M147)
                    **{k: u[k] for k in ("height_u", "position")},
                    "part_label": _part_label(loaded, u["part_id"]),  # make and model
                    "origin": "pinned" if u["pinned"] else "layout",
                }
                for u in units
            ]
            if board
            else [
                {
                    **d.model_dump(mode="json", exclude_none=True),
                    "label": _part_label(loaded, d.part_id),
                    **_alarm(loaded, d.part_id),
                    **tagging[i],
                }
                for i, d in enumerate(panel.devices)
            ]
        ),
        # values the engine derives, each with its rule (plan M48)
        "derived": {
            "main_mcb_a": Derived[int](
                value=main.rule_rating_a,
                rule=main.rule,
                override=panel.options.main_mcb_override_a,
                unit="A",
            ).model_dump(mode="json")
            if main is not None and main.rule_rating_a
            else None,
            # the spare breakers' ratings (plan M58)
            "ac_spare_a": Derived[int](
                value=spares.ac_rule_a,
                rule=spares.ac_rule,
                override=panel.options.ac_spare_rating_a,
                unit="A",
            ).model_dump(mode="json")
            if spares is not None
            else None,
            "dc_spare_a": Derived[int](
                value=spares.dc_rule_a,
                rule=spares.dc_rule,
                override=panel.options.dc_spare_rating_a,
                unit="A",
            ).model_dump(mode="json")
            if spares is not None and spares.dc_rule_a
            else None,
            # read-only rules (ADR 0040): the fan a forced cabinet gets, the busbars, the
            # cable managers; none of them is overridden here
            "fan": Derived[str](value=_part_label(loaded, fan.part_id), rule=fan.rule).model_dump(
                mode="json"
            )
            if fan is not None
            else None,
            "grounding": Derived[int](value=len(chosen), rule=grounding_rule(chosen)).model_dump(
                mode="json"
            ),
            "cable_managers": managers.model_dump(mode="json") if managers is not None else None,
        },
        # why an override weakens a check, by the Overrides check's subject (ADR 0040)
        "override_reasons": dict(panel.options.override_reasons),
        # the Overrides check's label and panel name by subject, for the reason dialog
        "overrides": named,
        # the busbar catalogue, for the grounding choice (plan M58)
        "busbars": [
            {"key": k, "tag": b.tag, "description": b.description}
            for k, b in loaded.library.catalogues.busbars.items()
        ],
        # group G's strips, each quantity with its rule (ADR 0033)
        "terminals": [
            {
                **s.model_dump(mode="json", include={"code", "description", "block", "spared"}),
                "block_override": s.block_override,
                "qty": Derived[int](value=s.auto_qty, rule=s.rule, override=s.override).model_dump(
                    mode="json"
                ),
            }
            for s in strips
        ],
        "terminal_blocks": list(loaded.library.catalogues.terminal_blocks),
        # the housekeeping kit (ADR 0032): the spec's counts and each branch load's rating
        "housekeeping": {
            "defaults": KIT_DEFAULTS,
            # the parts the library lacks, which the editor offers greyed (plan M124)
            "unavailable": missing_roles(loaded.library),
            "ratings": _ratings(panel, kit, stopped=page["reason"] is not None),
            "branches": [{"tag": b.tag, "load": b.load, "key": b.key} for b in kit],
            # the socket pick list: the library's sockets; unset is the catalogue's
            "sockets": [
                {"part_id": d.part_id, "label": _part_label(loaded, d.part_id)}
                for d in loaded.library.devices
                if d.category is Category.SOCKET
            ],
            "socket_default": loaded.library.catalogues.housekeeping.socket.part_id,
        },
        "ports": _ports(loaded, panel, fill, lines) if fill else [],
        "parts": [] if board else part_list(loaded),
        "yaml": file.read_text(encoding="utf-8"),
    }
    if refused:  # a generated panel's options are substation.yaml's (plan M50)
        held = loaded.file if board else file
        number = board["number"] if board else None
        page["refused"] = _written_refused(page["options"], refused, held, number)
    return page


def _own_options(panel: Panel, mirrored: Panel | None, file: Path) -> list[dict[str, Any]]:
    """A hand-written panel's options: each value, the one it falls back to ("shared") and
    whether its file sets it ("own"). The fallback is the default; a mirror's is the panel it
    mirrors, whose options the loader merges under the mirror file's (M189)."""
    if mirrored is None:
        shared = PanelOptions().model_dump(mode="json")
        written: set[str] = panel.options.model_fields_set
    else:
        shared = mirrored.options.model_dump(mode="json")
        written = set(read_yaml(file).data.get("options") or {})
    return [
        {"key": k, "value": v, "shared": shared[k], "own": k in written}
        for k, v in panel.options.model_dump(mode="json").items()
    ]


STRAY_LABELS = {"terminal_overrides": "Quantity", "terminal_block_overrides": "Block type"}


def _strays(panel: Panel, stop: StrayStripOverridesError) -> list[dict[str, Any]]:
    """Each override the stop names, with its field's label on the Terminals tab and the
    value written, so the tab can list it to clear while the values are stopped (M181)."""
    return [
        {
            "field": field,
            "label": STRAY_LABELS[field],
            "code": code,
            "value": getattr(panel.options, field)[code],
        }
        for field, code in stop.strays
    ]


def _ratings(panel: Panel, kit: Sequence[HousekeepingBranch], *, stopped: bool) -> dict[str, Any]:
    """Each kit breaker's rating with its rule (ADR 0032). No automatic value (``None``)
    where no rule gives one, and for every breaker the kit can have while the values are
    stopped, so its field still shows (M181)."""
    own = panel.options.housekeeping.branch_ratings
    if stopped:
        return {
            key: Derived[int | None](
                value=None, rule="", override=own.get(key), unit="A"
            ).model_dump(mode="json")
            for key in kit_loads(panel)
        }
    return {
        b.key: Derived[int | None](
            value=b.rule_rating_a or None, rule=b.rule, override=own.get(b.key), unit="A"
        ).model_dump(mode="json")
        for b in reversed(kit)  # the first branch of each load wins
    }


def _shared(generated: GeneratedPanels | None, number: int) -> dict[str, Any] | None:
    if generated is None:
        return None
    return {
        "enclosure": generated.enclosure.model_dump(mode="json", exclude_none=True),
        "kind": generated.kind.value,
        "own_enclosure": number in generated.enclosure_by_panel,
        "own_kind": number in generated.kind_by_panel,
    }
