"""Group C: SFPs, cable managers and serial cables (spec: Derivation rules -> Network
accessories (group C); Data model and generation order, step 3)."""

from collections.abc import Sequence

from bomgen.engine.errors import EngineError
from bomgen.engine.items import BomItem
from bomgen.engine.kits import device_item
from bomgen.engine.layout import CABLE_MANAGED
from bomgen.engine.tags import without_prefix
from bomgen.engine.units import DeviceRow, describe, expand_devices
from bomgen.models.bom import BomLine, Group, Qty, QtySum
from bomgen.models.library import (
    Category,
    DeviceType,
    HousekeepingRef,
    Library,
    Media,
    PortSpeed,
    SfpChoice,
)
from bomgen.models.panel import DeviceInstance, Panel, PortAllocation, PortPlan
from bomgen.models.substation import Equipment


def accessories(panel: Panel, rows: Sequence[DeviceRow], library: Library) -> list[BomItem]:
    """SFPs per host in group B order, then cable managers, then serial cables."""
    items = [item for row in rows for item in _sfp_items(panel, row, library)]
    for category, qty in commodity_counts(panel, rows).items():
        if qty:
            items.append(_commodity(panel, library, category, qty))
    return items


# Group C's commodity rows, each a role of the housekeeping catalogue (N14), in BOM order.
COMMODITY_ROLES = (Category.CABLE_MANAGER, Category.SERIAL_CABLE)


def commodity_counts(panel: Panel, rows: Sequence[DeviceRow]) -> dict[Category, int]:
    """The cable managers and serial cables (one per used serial port) a panel's rows take."""
    serial_ports = sum(plan.serial_ports for row in rows if (plan := port_plan(panel, row)))
    return {Category.CABLE_MANAGER: cable_managers(rows), Category.SERIAL_CABLE: serial_ports}


def commodity_part(library: Library, category: Category) -> DeviceType | None:
    """The part of the cable manager or serial cable role (N14): the one the library's
    housekeeping catalogue names, else the library's first part of the category, so a library
    that names no role builds as before."""
    ref: HousekeepingRef | None = getattr(library.catalogues.housekeeping, category.value)
    if ref is not None:
        return library.get(ref.part_id)
    return next((d for d in library.devices if d.category is category), None)


def cable_managers(rows: Sequence[DeviceRow]) -> int:
    """The cable managers a panel's rows take: one under each managed unit (Q32)."""
    return sum(row.instance.qty for row in rows if _managed(row))


def _managed(row: DeviceRow) -> bool:
    choice = row.instance.cable_manager
    return row.device.category in CABLE_MANAGED if choice is None else choice


def port_plan(panel: Panel, row: DeviceRow) -> PortPlan | None:
    """The row's port plan, keyed by its tag or else by its part id."""
    if row.tag is not None and row.tag in panel.port_plans:
        return panel.port_plans[row.tag]
    return panel.port_plans.get(row.device.part_id)


def _sfp_items(panel: Panel, row: DeviceRow, library: Library) -> list[BomItem]:
    plan = port_plan(panel, row)
    if plan is None:
        return []
    # One row per SFP part and media: the tag names the media.
    terms: dict[tuple[str, Media], list[int]] = {}
    parts: dict[str, DeviceType] = {}
    added: dict[tuple[str, Media], list[SfpChoice]] = {}
    for allocation in (*plan.uplinks_l3, *plan.uplinks, *plan.downlinks):
        if allocation.media is Media.RJ45:
            continue
        part = _sfp_for(panel, row, allocation, library)
        parts[part.part_id] = part
        counts = terms.setdefault((part.part_id, allocation.media), [])
        counts.append(allocation.count)
        choice = _choice(row, allocation)
        if choice is not None and (choice.spare is not None or choice.extra):
            if choice not in added.setdefault((part.part_id, allocation.media), []):
                added[(part.part_id, allocation.media)].append(choice)
            if choice.spare is not None:
                continue  # the choice's spare replaces the project's (plan M49)
        if allocation.spare:
            counts.append(allocation.spare)
    for key, choices in added.items():
        terms[key] += [n for c in choices for n in (c.spare or 0, c.extra) if n]
    host = without_prefix(row.tag, panel.tag_prefix) if row.tag else None
    items = []
    for (part_id, media), counts in terms.items():
        part = parts[part_id]
        qty: Qty = counts[0] if len(counts) == 1 else QtySum(parts=tuple(counts))
        tag = f"{host} SFP ({media.value})" if host else f"SFP ({media.value})"
        line = BomLine(
            group=Group.C,
            tag=tag,
            description=describe(part, row.lan, None),
            qty=qty,
            make=part.make,
            model=part.model,
            ordering_code=part.ordering_code,
            part_id=part.part_id,
        )
        items.append(BomItem(line))
    return items


def _sfp_for(
    panel: Panel, row: DeviceRow, allocation: PortAllocation, library: Library
) -> DeviceType:
    """The SFP serving ``allocation``: the host's choice for its speed and media (ADR 0024),
    else the automatic pick (``automatic_sfp``). A stop names the cabinet, the host by its
    tag and make and model, and one fix (ADR 0045)."""
    ports = f"{allocation.speed.value} {allocation.media.value}"
    name = _name(row.device)
    host = f"{row.tag} ({name})" if row.tag else name
    choice = _choice(row, allocation)
    chosen = choice.part_id if choice is not None else None
    if chosen is not None:
        part = library.get(chosen)
        if part is None or not _serves(part, allocation.speed, allocation.media):
            wrong = (
                f"{chosen}, is not in the library"
                if part is None
                else (f"{_name(part)}, is not a {ports} SFP")
            )
            raise EngineError(
                f"{panel.cabinet_name}: the SFP chosen for the {ports} ports of {host}, "
                f"{wrong}. Choose another SFP for them on Parts."
            )
        return part
    part = automatic_sfp(row.device, allocation.speed, allocation.media, library)
    if part is None:
        raise EngineError(
            f"{panel.cabinet_name}: {host} has {ports} ports, but the library has no {ports} "
            "SFP. Add one to the Library."
        )
    return part


def _name(part: DeviceType) -> str:
    """A part by its make and model, as the screens name it (ADR 0045)."""
    return " ".join(x for x in (part.make, part.model) if x) or part.part_id


def automatic_sfp(
    host: DeviceType, speed: PortSpeed, media: Media, library: Library
) -> DeviceType | None:
    """The SFP ``host``'s ``speed`` ``media`` ports take with no choice: the host's make
    first, its lowest tier rated down to -40 °C (ADR 0042 item 7), else its mid tier (Q83),
    else the rest of its make, else library order; none when no library SFP serves them."""
    matches = [device for device in library.devices if _serves(device, speed, media)]
    same_make = [device for device in matches if device.make == host.make]
    rated = sorted(
        (d for d in same_make if d.operating_temp_c is not None and d.operating_temp_c.min <= -40),
        key=lambda d: _TIER_ORDER[d.tier],
    )
    mid = [device for device in same_make if device.tier == "mid"]
    return next(iter(rated or mid or same_make or matches), None)


_TIER_ORDER: dict[str | None, int] = {"low": 0, "mid": 1, "high": 2, None: 3}


def other_make_sfps(
    panel: Panel, row: DeviceRow, library: Library
) -> list[tuple[PortSpeed, Media, DeviceType]]:
    """The automatic SFPs of ``row``'s fibre ports whose make is not the host's, once per
    speed and media (plan M121): the library has none of the host's make for them. An SFP
    chosen for the row (ADR 0024) is the engineer's and is never listed."""
    plan = port_plan(panel, row)
    if plan is None or row.device.make is None:
        return []
    found: dict[tuple[PortSpeed, Media], DeviceType] = {}
    for allocation in (*plan.uplinks_l3, *plan.uplinks, *plan.downlinks):
        key = (allocation.speed, allocation.media)
        choice = _choice(row, allocation)
        if allocation.media is Media.RJ45 or key in found or (choice and choice.part_id):
            continue
        part = automatic_sfp(row.device, allocation.speed, allocation.media, library)
        if part is not None and part.make != row.device.make:
            found[key] = part
    return [(speed, media, part) for (speed, media), part in found.items()]


def _choice(row: DeviceRow, allocation: PortAllocation) -> SfpChoice | None:
    """The host's SFP choice for ``allocation``'s speed and media, if it has one."""
    return next(
        (
            c
            for c in row.device.sfp_choice
            if (c.speed, c.media) == (allocation.speed, allocation.media)
        ),
        None,
    )


def _serves(device: DeviceType, speed: PortSpeed, media: Media) -> bool:
    return device.category is Category.SFP and any(
        p.speed is speed and p.media is media for p in device.ports
    )


def unserved_links(equipment: Sequence[Equipment], library: Library) -> list[int]:
    """Indexes of the equipment rows whose L2 link no library SFP serves: the L2 switch end
    of a fibre link takes an SFP of its speed and media (plan M46)."""
    return [
        index
        for index, entry in enumerate(equipment)
        if entry.l2_ports
        and entry.l2_media is not Media.RJ45
        and not any(
            device.category is Category.SFP
            and any(p.speed is entry.l2_speed and p.media is entry.l2_media for p in device.ports)
            for device in library.devices
        )
    ]


def _commodity(panel: Panel, library: Library, category: Category, qty: int) -> BomItem:
    """One row of the part of the ``category`` role (``commodity_part``)."""
    part = commodity_part(library, category)
    if part is None:
        words = category.value.replace("_", " ")
        raise EngineError(
            f"{panel.cabinet_name}: the panel takes {qty} {words}{'' if qty == 1 else 's'}, "
            f"but the library has no {words} part. Add one to the Library."
        )
    (row,) = expand_devices(panel, library, [DeviceInstance(part_id=part.part_id, qty=qty)])
    return device_item(row, library, Group.C)
