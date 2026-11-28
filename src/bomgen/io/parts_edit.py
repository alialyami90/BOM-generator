"""Writers for the Parts page (plan M23, ADR 0024).

The generic field writer (``io/fields.py``) writes any key; these add the rules it cannot
know: an override equal to the library value is no override, a changed part drops what
described the old one, and a new substation's rows are written together with its sized
L1 switch. Every writer is checked against the whole project before it writes.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any, Literal

from pydantic import ValidationError
from ruamel.yaml.comments import CommentedMap, CommentedSeq

from bomgen.engine.layout import CABLE_MANAGED
from bomgen.io.edit import EditError, EditResult, edit_substation, substation_file
from bomgen.io.errors import InputError
from bomgen.io.ied_csv import parse_ports
from bomgen.io.loader import load_library, load_project
from bomgen.io.round_trip import insert_entry, load_text, remove_entry, set_entry
from bomgen.io.yaml_source import read_yaml
from bomgen.models.library import SFP_SPEEDS, Category, DeviceType, Library, Media, PortKind
from bomgen.models.project import Project
from bomgen.models.substation import Equipment, EquipmentRole, PartOverrides

if TYPE_CHECKING:
    from bomgen.library_store.store import LibraryStore

# the ids a new substation's rows get, by role (design §3 rows)
ROLE_IDS = {
    EquipmentRole.TIME_SERVER: "gps",
    EquipmentRole.L2_SWITCH: "l2",
    EquipmentRole.L1_SWITCH: "l1",
    EquipmentRole.OPERATOR_WS: "ows",
    EquipmentRole.ENGINEERING_WS: "ews",
    EquipmentRole.DA_SERVER: "da",
    EquipmentRole.KVM: "kvm",
    EquipmentRole.CONSOLE: "console",
    EquipmentRole.ANNUNCIATOR: "ann",
}
# a networked row's L2 link per unit, by library category (M31 design note): ports, speed
CATEGORY_LINKS = {
    Category.GATEWAY: (1, "1G"),
    Category.FIREWALL: (1, "1G"),
    Category.GPS_CLOCK: (1, "100M"),
    Category.RTAC: (2, "1G"),
    Category.WORKSTATION: (1, "1G"),
    Category.REDBOX: (1, "100M"),  # ADR 0038
    Category.MEDIA_CONVERTER: (1, "1G"),  # ADR 0038; its fibre port's when it lists one (Q109)
}
# the seeded media where it is not the model's MM: a workstation lists no fibre port (Q79 (a))
CATEGORY_MEDIA = {Category.WORKSTATION: "RJ45"}
FIREWALL_SFPS = 2  # a firewall's own MM SFPs, at most its SFP slots (A1, 2026-11-01)
LINK_KEYS = ("l2_ports", "l2_speed", "l2_media", "port_plan")
SIZED_ROLES = (EquipmentRole.L1_SWITCH.value, EquipmentRole.L2_SWITCH.value)
NO_L2 = "Pick the L2 switch first: the network is sized from it."
# what a part change clears: it described the old part (decision 1 of the M23 plan)
OLD_PART_KEYS = ("overrides", "sfp", "ordering_code")


def link_defaults(part: DeviceType | None, role: object) -> dict[str, Any]:
    """The L2 link a new row of ``part`` starts with, and a firewall's own SFPs, two or its SFP
    slots if fewer; empty for a sized switch or a part with no link (M31). A media converter
    takes the speed and media of the first fibre port it lists that SFPs size (Q109 (a))."""
    if part is None or role in SIZED_ROLES or part.category not in CATEGORY_LINKS:
        return {}
    ports, speed = CATEGORY_LINKS[part.category]
    seeded: dict[str, Any] = {"l2_ports": ports, "l2_speed": speed}
    if part.category in CATEGORY_MEDIA:
        seeded["l2_media"] = CATEGORY_MEDIA[part.category]
    fibre = next(
        (g for g in part.ports if g.media in (Media.MM, Media.SM) and g.speed in SFP_SPEEDS), None
    )
    if part.category is Category.MEDIA_CONVERTER and fibre is not None:
        seeded |= {"l2_speed": fibre.speed.value, "l2_media": str(fibre.media)}
    downlinks, left = [], FIREWALL_SFPS
    for group in part.ports if part.category is Category.FIREWALL else ():
        if group.kind is PortKind.SFP_SLOT and left:
            count, left = min(group.count, left), left - min(group.count, left)
            downlinks.append({"count": count, "speed": group.speed.value, "media": "MM"})
    if downlinks:
        seeded["port_plan"] = {"downlinks": downlinks}
    return seeded


# the categories whose rows have a link to the L2 switch (plan M89, Q78 (a)): those seeded
# with one, the I/O chassis, and a switch that is not sized (an EXT switch)
LINKED_CATEGORIES = frozenset({*CATEGORY_LINKS, Category.IO_CHASSIS, Category.NETWORK_SWITCH})
UNLINKED_ROLES = (EquipmentRole.L1_SWITCH, EquipmentRole.L2_SWITCH, EquipmentRole.FOPP)


def has_l2_link(entry: Equipment, part: DeviceType | None) -> bool:
    """Whether row ``entry`` of ``part`` has a link to the L2 switch (plan M89): a link it
    writes always; never a sized switch or the patch panel; else its part's category, or a
    part that lists a network port, as an IP KVM does. A monitor or a plain KVM has none."""
    if entry.l2_ports:
        return True
    if part is None or entry.role in UNLINKED_ROLES:
        return False
    return part.category in LINKED_CATEGORIES or bool(part.ports)


def _ordered(row: Mapping[str, Any]) -> dict[str, Any]:
    """``row`` with id, part_id and role first, as a hand-written row has them."""
    lead = ("id", "part_id", "role")
    return {**{k: row[k] for k in lead if k in row}, **row}


def with_link_defaults(row: Mapping[str, Any], library: Library | None) -> dict[str, Any]:
    """``row`` with the link defaults for the keys it leaves out, after its own keys."""
    part = library.get(row["part_id"]) if library and row.get("part_id") else None
    defaults = link_defaults(part, row.get("role"))
    return {**row, **{k: v for k, v in defaults.items() if k not in row}}


def seeded_row(
    project_file: Path, row: Mapping[str, Any], *, store: LibraryStore | None = None
) -> dict[str, Any]:
    """A row the Parts page adds, with the link defaults of its part."""
    return with_link_defaults(row, _library_of(project_file, store))


def _plain(value: object) -> object:
    """A value read from the YAML file as plain dicts, lists and scalars."""
    return json.loads(json.dumps(value, default=str))


def _library_of(project_file: Path, store: LibraryStore | None) -> Library | None:
    """The project's library on its own: a new substation may not load yet."""
    from bomgen.library_store.errors import LibraryPackageError

    try:
        selection = Project.model_validate(read_yaml(project_file).data).library
        if selection.file is not None:
            return load_library(project_file.parent / selection.file)
        from bomgen.library_store.store import LibraryStore, default_library_home

        store = store or LibraryStore(default_library_home())
        return load_library(store.library_file(selection.name, selection.version))
    except (InputError, ValidationError, OSError, LibraryPackageError):
        return None


def _entry(data: CommentedMap, index: int) -> CommentedMap:
    rows = data.get("equipment")
    if not isinstance(rows, CommentedSeq) or not 0 <= index < len(rows):
        raise EditError(f"no equipment row {index + 1}")
    row = rows[index]
    if not isinstance(row, CommentedMap):
        raise EditError(f"equipment row {index + 1} is not a mapping")
    return row


def _base_part(
    project_file: Path, part_id: object, store: LibraryStore | None
) -> DeviceType | None:
    """The project library's part ``part_id``, or None when the project does not load."""
    if not isinstance(part_id, str):
        return None
    try:
        return load_project(project_file, store=store).library.get(part_id)
    except InputError:
        return None


def _typed(field: str, value: object) -> object | None:
    """``value`` as the YAML file holds a valid ``field`` override, or None if invalid."""
    try:
        checked = PartOverrides.model_validate({field: value})
    except ValidationError:
        return None
    found: object = checked.model_dump(mode="json")[field]
    return found


def _row_of(project_file: Path, substation_id: str, index: int) -> CommentedMap:
    file = substation_file(project_file, substation_id)
    return _entry(load_text(file.read_text(encoding="utf-8-sig")), index)


def set_override(
    project_file: Path,
    substation_id: str,
    index: int,
    field: str,
    value: object,
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Override ``field`` of equipment row ``index``. ``None``, or the library part's own
    value, removes the override; the last one removed takes ``overrides`` with it."""
    if field not in PartOverrides.model_fields:
        raise EditError(f"'{field}' is not a value a part can override")
    base = _base_part(
        project_file, _row_of(project_file, substation_id, index).get("part_id"), store
    )
    typed = _typed(field, value) if value is not None else None
    same = (
        base is not None
        and typed is not None
        and PartOverrides.model_validate({field: typed}).values()[field] == getattr(base, field)
    )

    def change(data: CommentedMap) -> None:
        row = _entry(data, index)
        overrides = row.get("overrides")
        if value is None or same:
            if isinstance(overrides, CommentedMap) and field in overrides:
                remove_entry(overrides, field)
                if not overrides:
                    remove_entry(row, "overrides")
            return
        if not isinstance(overrides, CommentedMap):
            set_entry(row, "overrides", {})
            overrides = row["overrides"]
        set_entry(overrides, field, typed if typed is not None else value)

    return edit_substation(project_file, substation_id, change, store=store)


def set_sfp_choice(
    project_file: Path,
    substation_id: str,
    index: int,
    speed: str,
    media: str,
    part_id: str | None,
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Choose the SFP for ``speed`` and ``media`` on equipment row ``index``; ``None``
    goes back to the automatic pick, and the last choice removed takes ``sfp`` with it."""
    return _set_sfp(project_file, substation_id, index, speed, media, "part_id", part_id, store)


def set_sfp_count(
    project_file: Path,
    substation_id: str,
    index: int,
    speed: str,
    media: str,
    field: Literal["spare", "extra"],
    value: int | None,
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Set the spare or extra SFPs for ``speed`` and ``media`` on each BOM row of switch
    ``index`` (plan M49); a spare of ``None`` and an extra of 0 go back to the default."""
    return _set_sfp(project_file, substation_id, index, speed, media, field, value, store)


@dataclass(frozen=True)
class SfpBasis:
    """The BOM row a typed SFP total is computed on (plan M87): its links of the speed and
    media; its units of the row, since a port plan's spare is per unit (ADR 0041 (ii)); the
    row as a refusal names it, its BOM tag off a switch; and the external links among the
    links, by name (plan M61)."""

    links: int
    units: int = 1
    host: str | None = None  # None: a sized switch, "the switch"
    external: tuple[str, ...] = ()


def _own_allocations(row: CommentedMap, speed: str, media: str) -> list[CommentedMap]:
    """The allocations of ``speed`` and ``media`` in the row's own port plan, in order."""
    plan = row.get("port_plan")
    if row.get("role") in SIZED_ROLES or not isinstance(plan, CommentedMap):
        return []
    return [
        a
        for key in ("uplinks_l3", "uplinks", "downlinks")
        for a in plan.get(key) or []
        if (str(a.get("speed")), str(a.get("media"))) == (speed, media)
    ]


def sfp_spare_for_total(
    project_file: Path,
    substation_id: str,
    index: int,
    speed: str,
    media: str,
    total: int,
    *,
    basis: SfpBasis,
    extra: int | None = None,
) -> int:
    """The spare SFPs a typed ``total`` on each BOM row implies: what it leaves after the
    links and the extra (plan M87, Q77 (a)). ``extra`` is the one the same save writes;
    None reads the row's. A total below them is refused: an SFP per link is the least that
    works. A spare written in the row's own port plan is per unit (ADR 0041 (ii) (a)), so
    on a BOM row of several units it must share out evenly."""
    row = _row_of(project_file, substation_id, index)
    if extra is None:
        extra = next(
            (
                int(c.get("extra", 0))
                for c in row.get("sfp") or []
                if (str(c.get("speed")), str(c.get("media"))) == (speed, media)
            ),
            0,
        )
    least, host = basis.links + extra, basis.host or "the switch"
    spare = total - least
    if spare >= 0 and (spare % basis.units == 0 or not _own_allocations(row, speed, media)):
        return spare
    if spare >= 0:
        low = least + spare // basis.units * basis.units
        raise EditError(
            f"Enter {low} or {low + basis.units}: {host} has {basis.units} units, and each "
            "takes the same spare SFPs."
        )
    each = f"{basis.links} {speed} {media} link" + ("" if basis.links == 1 else "s")
    if basis.external:
        names = " and ".join(basis.external)
        each += f", the external link{'s' if len(basis.external) > 1 else ''} {names} among "
        each += "them (set under External links)"
    where = "" if basis.host else " on each BOM row"
    why = (
        f"and the {extra} extra SFPs come on top. Lower Extra to go below that."
        if extra
        else "and each link needs an SFP."
    )
    raise EditError(f"Enter at least {least}: {host} has {each}{where}, {why}")


def set_sfp_total(
    project_file: Path,
    substation_id: str,
    index: int,
    speed: str,
    media: str,
    total: int | None,
    *,
    basis: SfpBasis,
    extra: int | None = None,
    store: LibraryStore | None = None,
) -> EditResult:
    """Set the SFPs on each BOM row of row ``index`` for ``speed`` and ``media`` to
    ``total``, stored as the spare it implies (plan M87); None goes back to the automatic
    spare. The extra is kept. Off a sized switch the spare goes in the row's own port plan,
    per unit, on its first allocation of that speed and media (ADR 0041 (ii) (a)); a row
    with none, an EXT switch whose links are all external, keeps it as on a switch."""
    spare = (
        None
        if total is None
        else sfp_spare_for_total(
            project_file, substation_id, index, speed, media, total, basis=basis, extra=extra
        )
    )
    if not _own_allocations(_row_of(project_file, substation_id, index), speed, media):
        return _set_sfp(project_file, substation_id, index, speed, media, "spare", spare, store)
    each = (spare or 0) // basis.units

    def change(data: CommentedMap) -> None:
        row = _entry(data, index)
        for n, allocation in enumerate(_own_allocations(row, speed, media)):
            if n == 0 and each:
                set_entry(allocation, "spare", each)
            elif "spare" in allocation:
                remove_entry(allocation, "spare")
        _drop_sfp_key(row, speed, media, "spare")  # the port plan's spare is the one

    return edit_substation(project_file, substation_id, change, store=store)


def _set_sfp(
    project_file: Path,
    substation_id: str,
    index: int,
    speed: str,
    media: str,
    key: str,
    value: str | int | None,
    store: LibraryStore | None,
) -> EditResult:
    """Write ``key`` on the row's SFP choice for ``speed`` and ``media``. The default
    removes the key, and a choice left with no key, or ``sfp`` left empty, goes too."""
    unset = value is None or (key == "extra" and value == 0)

    def change(data: CommentedMap) -> None:
        row = _entry(data, index)
        if unset:
            _drop_sfp_key(row, speed, media, key)
            return
        choices = row.get("sfp")
        if not isinstance(choices, CommentedSeq):
            set_entry(row, "sfp", [])
            choices = row["sfp"]
        at = _sfp_at(choices, speed, media)
        if at is None:
            insert_entry(choices, len(choices), {"speed": speed, "media": media, key: value})
        else:
            set_entry(choices[at], key, value)

    return edit_substation(project_file, substation_id, change, store=store)


def _sfp_at(choices: CommentedSeq, speed: str, media: str) -> int | None:
    return next(
        (
            i
            for i, c in enumerate(choices)
            if str(c.get("speed")) == speed and str(c.get("media")) == media
        ),
        None,
    )


def _drop_sfp_key(row: CommentedMap, speed: str, media: str, key: str) -> None:
    """Remove ``key`` from the row's SFP choice for ``speed`` and ``media``; a choice left
    with no key, or ``sfp`` left empty, goes too."""
    choices = row.get("sfp")
    if not isinstance(choices, CommentedSeq):
        return
    at = _sfp_at(choices, speed, media)
    if at is not None:
        if key in choices[at]:
            remove_entry(choices[at], key)
        if not set(choices[at]) - {"speed", "media"}:
            remove_entry(choices, at)
    if not choices:
        remove_entry(row, "sfp")


def set_cable_manager(
    project_file: Path,
    substation_id: str,
    index: int,
    on: bool,
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Give network row ``index`` a cable manager or not. The key is written only when
    ``on`` differs from the part category's default (ADR 0013, amended)."""
    row = _row_of(project_file, substation_id, index)
    base = _base_part(project_file, row.get("part_id"), store)
    switch = row.get("role") in (EquipmentRole.L1_SWITCH, EquipmentRole.L2_SWITCH)
    category = base.category if base is not None else Category.NETWORK_SWITCH if switch else None
    default = category in CABLE_MANAGED

    def change(data: CommentedMap) -> None:
        target = _entry(data, index)
        if on == default:
            if "cable_manager" in target:
                remove_entry(target, "cable_manager")
        else:
            set_entry(target, "cable_manager", on)

    return edit_substation(project_file, substation_id, change, store=store)


def set_equipment_part(
    project_file: Path,
    substation_id: str,
    index: int,
    part_id: str,
    *,
    store: LibraryStore | None = None,
) -> tuple[EditResult, tuple[str, ...]]:
    """Give equipment row ``index`` another part. Its overrides, SFP choices and part
    number described the old part, so they go; returns the result and what was cleared."""
    row = _row_of(project_file, substation_id, index)
    if row.get("part_id") == part_id:
        return EditResult(False, ()), ()
    cleared = tuple(k for k in OLD_PART_KEYS if k in row)
    library = _library_of(project_file, store)
    old_part = library.get(str(row.get("part_id"))) if library else None
    new_part = library.get(part_id) if library else None
    role = row.get("role")
    written = {k: _plain(row[k]) for k in LINK_KEYS if k in row}
    reseed = written == link_defaults(old_part, role)  # the engineer changed nothing

    def change(data: CommentedMap) -> None:
        target = _entry(data, index)
        set_entry(target, "part_id", part_id)
        for key in cleared:
            remove_entry(target, key)
        if reseed:
            seeded = link_defaults(new_part, role)
            for key in LINK_KEYS:
                if key in seeded:
                    set_entry(target, key, seeded[key])
                elif key in target:
                    remove_entry(target, key)

    return edit_substation(project_file, substation_id, change, store=store), cleared


def start_parts(
    project_file: Path,
    substation_id: str,
    rows: Sequence[Mapping[str, Any]],
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """A new substation's first equipment: the rows with a part, in order, and the sized
    L1 switch, written together because the model takes no equipment without the L1 and
    L2 switches (ADR 0013)."""
    picked: list[dict[str, Any]] = []
    for row in rows:
        role = EquipmentRole(row["role"])
        if row.get("part_id") or role is EquipmentRole.L1_SWITCH:
            picked.append(dict(row))
    if not any(r["role"] == EquipmentRole.L2_SWITCH and r.get("part_id") for r in picked):
        raise EditError(NO_L2)
    if not any(r["role"] == EquipmentRole.L1_SWITCH for r in picked):
        picked.append({"role": EquipmentRole.L1_SWITCH.value, "redundant": True})
    library = _library_of(project_file, store)
    picked = [with_link_defaults(r, library) for r in picked]
    taken: set[str] = set()
    for r in picked:
        if not r.get("id"):
            base = ROLE_IDS.get(EquipmentRole(r["role"]), "device")
            r["id"], n = base, 2
            while r["id"] in taken:
                r["id"], n = f"{base}-{n}", n + 1
        taken.add(r["id"])

    def change(data: CommentedMap) -> None:
        if data.get("equipment"):
            raise EditError("This substation already has equipment.")
        set_entry(
            data,
            "equipment",
            [{k: v for k, v in _ordered(r).items() if v not in (None, "")} for r in picked],
        )

    return edit_substation(project_file, substation_id, change, store=store)


# --- The IED schedule (plan M60, ADR 0034) ---------------------------------------------

IED_FIELDS = ("bay", "name", "qty", "ports", "attachment", "lands_on", "notes")


def _network(data: CommentedMap) -> CommentedMap:
    network = data.get("network")
    if not isinstance(network, CommentedMap):
        set_entry(data, "network", {})
        network = data["network"]
    assert isinstance(network, CommentedMap)
    return network


def _schedule(data: CommentedMap, key: str = "ied_schedule") -> CommentedSeq:
    network = _network(data)
    rows = network.get(key)
    if not isinstance(rows, CommentedSeq):
        set_entry(network, key, [])
        rows = network[key]
    assert isinstance(rows, CommentedSeq)
    return rows


def _ied_row(data: CommentedMap, index: int, key: str = "ied_schedule") -> CommentedMap:
    rows = _schedule(data, key)
    if not 0 <= index < len(rows) or not isinstance(rows[index], CommentedMap):
        what = "IED schedule row" if key == "ied_schedule" else "external link"
        raise EditError(f"no {what} {index + 1}")
    row: CommentedMap = rows[index]
    return row


def _drop_count(data: CommentedMap) -> None:
    """A schedule replaces ``ied_count`` (ADR 0034 item 1)."""
    network = _network(data)
    if "ied_count" in network:
        remove_entry(network, "ied_count")


def add_ied_row(
    project_file: Path,
    substation_id: str,
    row: Mapping[str, Any],
    index: int | None = None,
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Insert an IED schedule row (at the end when ``index`` is None); the first one
    replaces the quick count."""

    def change(data: CommentedMap) -> None:
        _drop_count(data)
        rows = _schedule(data)
        insert_entry(rows, len(rows) if index is None else index, _plain(dict(row)))

    return edit_substation(project_file, substation_id, change, store=store)


def set_ied_field(
    project_file: Path,
    substation_id: str,
    index: int,
    field: str,
    value: object,
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Write one field of IED row ``index``; ``ports`` is the text the CSV takes
    ("2x100M MM + 1G RJ45"), and an empty value removes the field."""
    if field not in IED_FIELDS:
        raise EditError(f"an IED row has no field '{field}'")
    if field == "ports" and isinstance(value, str) and value.strip():
        try:
            value = parse_ports(value)
        except ValueError as exc:
            raise EditError(str(exc)) from None

    def change(data: CommentedMap) -> None:
        target = _ied_row(data, index)
        if value is None or value == "":
            if field in target:
                remove_entry(target, field)
        else:
            set_entry(target, field, _plain(value))

    return edit_substation(project_file, substation_id, change, store=store)


def remove_ied_row(
    project_file: Path, substation_id: str, index: int, *, store: LibraryStore | None = None
) -> EditResult:
    def change(data: CommentedMap) -> None:
        _ied_row(data, index)
        remove_entry(_schedule(data), index)

    return edit_substation(project_file, substation_id, change, store=store)


def set_ied_schedule(
    project_file: Path,
    substation_id: str,
    rows: Sequence[Mapping[str, Any]],
    *,
    store: LibraryStore | None = None,
    dry_run: bool = False,
) -> EditResult:
    """Replace the whole schedule, as a CSV import does; ``dry_run`` only checks."""

    def change(data: CommentedMap) -> None:
        _drop_count(data)
        set_entry(_network(data), "ied_schedule", _plain([dict(r) for r in rows]))

    return edit_substation(project_file, substation_id, change, store=store, dry_run=dry_run)


# --- External links (plan M61) --------------------------------------------------------

LINK_FIELDS = (
    "name",
    "count",
    "speed",
    "media",
    "lands_on",
    "through_firewall",
    "redundant",
    "cable_length_m",
)


def add_external_link(
    project_file: Path,
    substation_id: str,
    row: Mapping[str, Any],
    index: int | None = None,
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Insert an external link (at the end when ``index`` is None)."""

    def change(data: CommentedMap) -> None:
        rows = _schedule(data, "external_links")
        insert_entry(rows, len(rows) if index is None else index, _plain(dict(row)))

    return edit_substation(project_file, substation_id, change, store=store)


def set_external_link_field(
    project_file: Path,
    substation_id: str,
    index: int,
    field: str,
    value: object,
    *,
    store: LibraryStore | None = None,
) -> EditResult:
    """Write one field of external link ``index``; an empty value removes the field."""
    if field not in LINK_FIELDS:
        raise EditError(f"an external link has no field '{field}'")

    def change(data: CommentedMap) -> None:
        target = _ied_row(data, index, "external_links")
        if value is None or value == "":
            if field in target:
                remove_entry(target, field)
        else:
            set_entry(target, field, _plain(value))

    return edit_substation(project_file, substation_id, change, store=store)


def remove_external_link(
    project_file: Path, substation_id: str, index: int, *, store: LibraryStore | None = None
) -> EditResult:
    def change(data: CommentedMap) -> None:
        _ied_row(data, index, "external_links")
        remove_entry(_schedule(data, "external_links"), index)

    return edit_substation(project_file, substation_id, change, store=store)
