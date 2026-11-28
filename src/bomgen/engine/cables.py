"""Cable suggestions: the patch cords the port plans call for, as loose rows waiting to be
accepted (plan M65, ADR 0035). Nothing is written here.

Each link is one cord, counted once at its upper end (Q71): an L2 switch's downlinks,
its L3 uplinks and the external links, which leave from the EXT switch when they land on
it (M100). A downlink is in the cabinet when the panel holds
the device it serves (its own L1 switches, or a device whose port plan sends downlinks
to it), else between cabinets. The L1 A-B interlinks, which have no upper end, count once
from side A; ring links once per neighbour pair. Lengths per class come from the design
basis (Q66); an external link uses its own ``cable_length_m``.
"""

import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from typing import Any, Literal

from bomgen.engine.layout import network_inputs
from bomgen.engine.network import port_plan
from bomgen.engine.sizing import NetworkInputs, external_sides, l1_links
from bomgen.engine.units import DeviceRow, expand_devices
from bomgen.io.loader import LoadedSubstation
from bomgen.models.library import Category, Media, PortSpeed, PurdueLevel
from bomgen.models.panel import Lan, Panel, PortAllocation, PortPlan
from bomgen.models.substation import CableDefaults, Topology

LengthClass = Literal["in_cabinet", "inter_cabinet", "external"]
OTHER_CABINETS = "Other cabinets"
L3_NETWORK = "L3 network"


@dataclass(frozen=True)
class CableSuggestion:
    """One suggested loose row: ``qty`` cords from the upper end ``from_tag``."""

    from_tag: str
    to_tag: str
    qty: int
    speed: PortSpeed | None
    media: Media | None
    length_class: LengthClass
    length_m: float | None
    part_id: str | None
    description: str
    rule: str


@dataclass(frozen=True)
class CableSuggestions:
    rows: tuple[CableSuggestion, ...]
    warnings: tuple[str, ...]


@dataclass(frozen=True)
class _Cord:
    from_tag: str
    to_tag: str
    qty: int
    speed: PortSpeed | None
    media: Media | None
    length_class: LengthClass
    rule: str
    length_m: float | None = None  # set: an external link's own length


def suggest_cables(loaded: LoadedSubstation) -> CableSuggestions:
    basis = loaded.substation.design_basis
    defaults = (basis.cables if basis else None) or CableDefaults()
    lengths: dict[LengthClass, float | None] = {
        "in_cabinet": defaults.in_cabinet_m,
        "inter_cabinet": defaults.inter_cabinet_m,
        "external": defaults.external_m,
    }
    taken = _existing(loaded)
    cables = [d for d in loaded.library.devices if d.category is Category.CABLE]
    rows: list[CableSuggestion] = []
    missing: dict[tuple[Media | None, float | None], int] = {}
    for cord in _cords(loaded):
        if (cord.from_tag, cord.to_tag, cord.media, cord.speed) in taken:
            continue
        length = cord.length_m if cord.length_m is not None else lengths[cord.length_class]
        part = next((d for d in cables if d.media == cord.media and d.length_m == length), None)
        if part is None:
            missing[(cord.media, length)] = missing.get((cord.media, length), 0) + cord.qty
        rows.append(
            CableSuggestion(
                from_tag=cord.from_tag,
                to_tag=cord.to_tag,
                qty=cord.qty,
                speed=cord.speed,
                media=cord.media,
                length_class=cord.length_class,
                length_m=length,
                part_id=part.part_id if part else None,
                description=_description(cord.media),
                rule=cord.rule,
            )
        )
    warnings = tuple(
        f"No library cable for {_kind(media, length)}: {n} cords are free text"
        for (media, length), n in missing.items()
    )
    return CableSuggestions(rows=tuple(rows), warnings=warnings)


def loose_item(row: CableSuggestion) -> dict[str, Any]:
    """The loose-material item an accepted suggestion becomes."""
    cable: dict[str, Any] = {"from_tag": row.from_tag, "to_tag": row.to_tag}
    if row.length_m is not None:
        cable["length_m"] = row.length_m
    if row.media is not None:
        cable["media"] = row.media.value
    if row.speed is not None:
        cable["speed"] = row.speed.value
    named = {"part_id": row.part_id} if row.part_id else {"description": row.description}
    return {**named, "qty": row.qty, "cable": cable}


def _existing(loaded: LoadedSubstation) -> set[tuple[str, str, Media | None, PortSpeed | None]]:
    material = loaded.substation.loose_material
    items = material.items if material else []
    return {
        (i.cable.from_tag, i.cable.to_tag, i.cable.media, i.cable.speed)
        for i in items
        if i.cable is not None
    }


def _description(media: Media | None) -> str:
    if media is Media.RJ45:
        return "RJ45 patch cord"
    return f"LC-LC duplex patch cord, {media.value}" if media else "Patch cord"


def _kind(media: Media | None, length: float | None) -> str:
    parts = [media.value if media else "any media"]
    if length is not None:
        parts.append(f"{length:g} m")
    return " ".join(parts)


def _cords(loaded: LoadedSubstation) -> Iterator[_Cord]:
    net = network_inputs(loaded)
    panels = loaded.panels
    rows = {p.id: expand_devices(p, loaded.library, tagging=loaded.tagging) for p in panels}
    ext_homes = _ext_homes(panels, rows)
    l2_sides: set[Lan] = set()  # a side's L2 links leave from its first panel's L2 switch
    for panel in panels:
        plans = _plans(panel, rows[panel.id])
        switches = [(row, plan) for row, plan in plans if _is_l2(row, plan)]
        l1 = _l1_rows(panel, rows[panel.id])
        l1_media = _l1_link(panel, l1[0]) if l1 else None
        for row, plan in switches:
            upper = _tag(row)
            for alloc in plan.downlinks:
                left = alloc.count
                served: list[tuple[str, int, str]] = []
                for device in l1:
                    if l1_media == (alloc.speed, alloc.media):
                        served.append(
                            (
                                _tag(device),
                                l1_links(device.instance.qty, net),
                                "L2 downlinks to the L1 switches in the cabinet",
                            )
                        )
                for other, other_plan in plans:
                    if other.device.purdue_level is PurdueLevel.L1 or _is_l2(other, other_plan):
                        continue
                    n = sum(_same(a, alloc) for a in other_plan.downlinks)
                    if n:
                        rule = "L2 downlinks to a device in the cabinet"
                        served.append((_tag(other), n, rule))
                for to_tag, n, rule in served:
                    n = min(n, left)
                    if n:
                        left -= n
                        yield _Cord(upper, to_tag, n, alloc.speed, alloc.media, "in_cabinet", rule)
                if left:
                    rule = "L2 downlinks to other cabinets"
                    yield _Cord(
                        upper, OTHER_CABINETS, left, alloc.speed, alloc.media, "inter_cabinet", rule
                    )
            for alloc in plan.uplinks_l3:
                rule = "L2 uplinks to L3"
                yield _Cord(
                    upper, L3_NETWORK, alloc.count, alloc.speed, alloc.media, "external", rule
                )
        if switches and panel.lan and panel.lan not in l2_sides:
            l2_sides.add(panel.lan)
            yield from _external(loaded, _tag(switches[0][0]), "l2", panel.lan)
        for home_id, side, row in ext_homes:
            if home_id == panel.id:
                yield from _external(loaded, _tag(row), "ext", side)
        if l1:
            yield from _l1_links(panels, panel, l1, net, rows, l1_media)


def _plans(panel: Panel, rows: Sequence[DeviceRow]) -> list[tuple[DeviceRow, PortPlan]]:
    """Each port plan of the panel once, with the first row that reads it: a row that
    shares its part has a plan of its own (M96), rows keyed by one part id share one."""
    found: dict[int, tuple[DeviceRow, PortPlan]] = {}
    for row in rows:
        plan = port_plan(panel, row)
        if plan is not None:
            found.setdefault(id(plan), (row, plan))
    return list(found.values())


def _is_l2(row: DeviceRow, plan: PortPlan) -> bool:
    """An L2 switch's plan: an L2 part's, or one with L3 uplinks (an L1 part on the L2 row)."""
    return row.device.purdue_level is PurdueLevel.L2 or bool(plan.uplinks_l3)


def _l1_rows(panel: Panel, rows: Sequence[DeviceRow]) -> list[DeviceRow]:
    """The panel's L1 switch rows: the rows of an L1 part, but for one on the L2 row."""
    return [
        row
        for row in rows
        if row.device.purdue_level is PurdueLevel.L1
        and not ((plan := port_plan(panel, row)) and _is_l2(row, plan))
    ]


def _tag(row: DeviceRow) -> str:
    return row.tag or row.device.part_id


def _same(a: PortAllocation, b: PortAllocation) -> int:
    return a.count if (a.speed, a.media) == (b.speed, b.media) else 0


def _l1_link(panel: Panel, row: DeviceRow) -> tuple[PortSpeed, Media | None]:
    """The speed and media of an L1 switch's uplinks: its port plan's, else 1G MM."""
    plan = port_plan(panel, row)
    if plan and plan.uplinks:
        return plan.uplinks[0].speed, plan.uplinks[0].media
    return PortSpeed.G1, Media.MM


def _ext_homes(
    panels: Sequence[Panel], rows: dict[str, tuple[DeviceRow, ...]]
) -> list[tuple[str, Lan | None, DeviceRow]]:
    """The first EXT switch row of each side, with its panel: the links landing on EXT
    leave from it, as the layout puts them on its port plan (plan M61, M100). A generated
    row's side is its own (none: a switch of no side); a hand-written one's is its panel's."""
    firsts: dict[Lan | None, tuple[str, Lan | None, DeviceRow]] = {}
    for panel in panels:
        for row in rows[panel.id]:
            if row.device.category is Category.NETWORK_SWITCH and (
                row.device.purdue_level is PurdueLevel.EXT
            ):
                side = row.instance.lan if panel.generated else row.lan
                firsts.setdefault(side, (panel.id, side, row))
    return list(firsts.values())


def _external(
    loaded: LoadedSubstation, upper: str, lands_on: str, side: Lan | None
) -> Iterator[_Cord]:
    """The links leaving the substation that land on ``lands_on``, from ``upper``, the
    switch that takes them on ``side``; one of no side takes every link (plan M61)."""
    for link in loaded.substation.network.external_links:
        if link.lands_on != lands_on:
            continue
        if side is None or side.lower() in external_sides(link):
            yield _Cord(
                upper,
                link.name,
                link.count,
                link.speed,
                link.media,
                "external",
                f"External link {link.name}",
                link.cable_length_m,
            )


def _l1_links(
    panels: Sequence[Panel],
    panel: Panel,
    l1: list[DeviceRow],
    net: NetworkInputs,
    rows: dict[str, tuple[DeviceRow, ...]],
    media: tuple[PortSpeed, Media | None] | None,
) -> Iterator[_Cord]:
    speed, kind = media or (PortSpeed.G1, Media.MM)
    if net.topology is Topology.RING:
        for device in l1:
            tag, qty = _tag(device), device.instance.qty
            n = qty - math.ceil(qty / net.ring_max_switches)
            if n:
                yield _Cord(tag, tag, n, speed, kind, "in_cabinet", "L1 ring links")
        return
    if not net.l1_interlink or panel.lan != "A":
        return
    others = [row for p in panels if p.lan == "B" for row in _l1_rows(p, rows[p.id])]
    for index, device in enumerate(l1):
        to_tag = _tag(others[index]) if index < len(others) else "Side B L1 switches"
        rule = "L1 A-B interlinks, counted from side A"
        yield _Cord(_tag(device), to_tag, device.instance.qty, speed, kind, "inter_cabinet", rule)
