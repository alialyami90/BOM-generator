"""Automatic panel layout (ADR 0013, rules R5-R9).

``fill`` places units into panels of ``capacity_u``: redundant units in lock-step A
(odd panels) and B (even panels) streams, then common units into the panel with the
most free U. ``auto_layout`` drops removed units first and applies the engineer's moves
after. Units are named by equipment id and unit number, never by tag.
"""

import re
import shutil
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path
from typing import TYPE_CHECKING, Literal

import yaml

from bomgen.engine.errors import EngineError
from bomgen.engine.names import ROLE_LABEL, row_names
from bomgen.engine.sizing import (
    L1Candidate,
    L2Link,
    NetworkInputs,
    NetworkPlan,
    external_l2_links,
    external_sides,
    ied_l2_links,
    ied_ports_per_side,
    l1_links,
    l1_reserved_ports,
    l1_slot_downlinks,
    l2_count,
    l2_port_plan,
    pick_l1_switch,
    rank_l1_switches,
    size_network,
    switch_ports,
)
from bomgen.engine.tags import ROLE_TYPES, first_number
from bomgen.engine.units import expand_devices
from bomgen.io.derived import effective_part_id
from bomgen.io.loader import LoadedSubstation, load_substation
from bomgen.io.references import NETWORK_DEVICES
from bomgen.models.library import Category, DeviceType, Media, PortSpeed, PurdueLevel
from bomgen.models.panel import (
    DeviceInstance,
    Lan,
    Panel,
    PanelOptions,
    PortAllocation,
    PortPlan,
)
from bomgen.models.project import LayoutDefaults, LooseExtra
from bomgen.models.substation import DeviceMove, Equipment, EquipmentRole, PairMove, Side, UnitRef
from bomgen.models.substation import Layout as LayoutInputs

if TYPE_CHECKING:
    from bomgen.library_store.store import LibraryStore

IssueKind = Literal[
    "device-too-tall",
    "move-does-not-fit",
    "stale-override",
    "stale-removal",
    "unknown-panel",
    "panel-empty",
    "missing-height",
    "missing-panel",
    "port-capacity",
    "replaced-panel",
    "waist-height",
    "pin-overlaps",
    "pin-outside-rack",
    "panel-limit",
    "panel-hint",
    "desk-part",
]
WARNING_KINDS: frozenset[IssueKind] = frozenset(
    {"stale-override", "stale-removal", "replaced-panel", "panel-hint", "desk-part"}
)


@dataclass(frozen=True)
class Unit:
    """One placeable unit of an equipment entry; ``(key, side)`` identifies it."""

    device: str  # equipment id
    n: int  # unit number, 1-based
    side: Side
    part_id: str
    rank: int  # the entry's position in BOM group order
    height_u: int
    cable_manager_u: int = 0  # a 1U manager directly under a rack switch or patch panel
    priority: int = 4  # stack order inside a panel, 1 = top (ADR 0013, amended M21)
    waist: bool = False  # a KVM or console, placed at waist height
    panel_hint: int | None = None  # a common unit's panel when it fits (plan M74)

    @property
    def key(self) -> str:
        return f"{self.device}#{self.n}"

    @property
    def block_u(self) -> int:
        return self.height_u + self.cable_manager_u


@dataclass(frozen=True)
class LayoutRules:
    capacity_u: int = 32
    blank_plate_u: int = 1
    waist_u: int | None = None  # where a KVM or console's bottom edge goes; None: no anchor
    max_panels: int | None = None  # the fill opens no panel past it (plan M62)


RACK_UNIT_MM = 44.45


def waist_u(layout: LayoutDefaults) -> int:
    """The rack U, counted from 1 at the bottom, nearest the project's waist height."""
    return round((layout.waist_height_mm - layout.rack_start_mm) / RACK_UNIT_MM)


@dataclass(frozen=True)
class LayoutIssue:
    kind: IssueKind
    subject: str
    message: str

    @property
    def is_error(self) -> bool:
        return self.kind not in WARNING_KINDS


@dataclass(frozen=True)
class Names:
    """How the layout's sentences name a device and a panel: as the engineer knows them
    (docs/ui/states.md section 7, polish N11.15), never by a unit key. The substation
    adapter gives each equipment row's name as Parts gives it (plan M146) and the panels'
    name pattern; without them a device is named by its part id. ``units`` is each row's
    units per side, so a unit is counted, "(2 of 3)", only where a row has more than one
    (design ruling 4 of M135, docs/ui/components.md "Names of rows")."""

    devices: Mapping[str, str] = field(default_factory=dict)  # equipment id -> row's name
    panel_name: str = "Panel {n}"
    units: Mapping[str, int] = field(default_factory=dict)

    def panel(self, number: int) -> str:
        return self.panel_name.format(n=number)

    def unit(self, unit: Unit, side: bool = True) -> str:
        letter = unit.side.value if side and unit.side is not Side.NONE else None
        return self._qualified(self.devices[unit.device], unit.device, unit.n, letter)

    def ref(self, ref: UnitRef, side: str | None = None) -> str | None:
        """The device a pin or deletion names; None when the substation has no such row."""
        name = self.devices.get(ref.device)
        return (
            None if name is None else self._qualified(name, ref.device, ref.unit, side or ref.side)
        )

    def _qualified(self, name: str, device: str, n: int | None, side: str | None) -> str:
        count = self.units.get(device, 0)
        parts: list[str] = []
        if n is not None and n > count:  # a unit the row no longer has
            parts = [f"unit {n}"]
        elif n is not None and count > 1:
            parts = [f"{n} of {count}"]
        parts += [f"side {side.upper()}"] if side else []
        return f"{name} ({', '.join(parts)})" if parts else name


def _names(names: Names, units: Sequence[Unit]) -> Names:
    """``names`` with every unit's row named (by part id when the adapter gave no name) and
    counted."""
    counts = Counter((x.device, x.side) for x in units)
    return replace(
        names,
        devices={**{x.device: x.part_id for x in units}, **names.devices},
        units={device: n for (device, _), n in counts.items()},
    )


def blank_plates(units: Iterable[Unit]) -> int:
    """Blank plates in a stack, top to bottom (R5).

    A plate goes between two rack neighbours only when the upper block ends in its
    active device; a block that ends in its cable manager, a passive plate, may touch
    the device below it (Ali, 2026-10-28, backlog point 8).
    """
    rack = [x for x in units if x.block_u > 0]
    return sum(1 for upper in rack[:-1] if upper.cable_manager_u == 0)


def used_u(units: Iterable[Unit], blank_plate_u: int) -> int:
    """Rack units used: every block plus the blank plates between them (R5)."""
    stack = list(units)
    return sum(x.block_u for x in stack) + blank_plates(stack) * blank_plate_u


def _order(unit: Unit) -> tuple[int, str, int]:
    return (unit.rank, unit.device, unit.n)


# Stack order inside a panel (part-picking design §5); every other category is 4.
PRIORITY: dict[Category, int] = {
    Category.GPS_CLOCK: 1,
    **dict.fromkeys(NETWORK_DEVICES, 2),  # plan M92: one definition of a network device
    Category.WORKSTATION: 3,
}
WAIST: frozenset[Category] = frozenset({Category.KVM, Category.CONSOLE})
# on the workstation desk: no generated panel takes them (plan M94, Q81 (a))
DESK: frozenset[Category] = frozenset({Category.MONITOR, Category.PERIPHERAL})


def _stack_order(unit: Unit) -> tuple[int, int, str, int]:
    return (unit.priority, *_order(unit))


@dataclass(frozen=True)
class Placement:
    tops: dict[Unit, int]  # placed rack units
    unplaced: list[Unit]  # rack units that do not fit, in stack order
    used_u: int  # placed blocks and the blank plates between them
    overflow_u: int  # the unplaced units' blocks


@dataclass
class PanelFill:
    number: int
    units: list[Unit] = field(default_factory=list)
    pins: dict[Unit, int | None] = field(default_factory=dict)  # pinned units, position (R7)
    fixed: dict[Unit, int] = field(default_factory=dict)  # units pinned by top U

    def stack(self) -> list[Unit]:
        """The units top to bottom: priority, then group order, with positioned pins at
        their place."""
        placed = {x: p for x, p in self.pins.items() if p is not None and x.block_u > 0}
        order = [x for x in sorted(self.units, key=_stack_order) if x not in placed]
        taken: dict[int, int] = {}
        for unit in sorted(placed, key=lambda x: (placed[x], _order(x))):
            position = placed[unit] + taken.get(placed[unit], 0)
            taken[placed[unit]] = taken.get(placed[unit], 0) + 1
            rack = [i for i, x in enumerate(order) if x.block_u > 0]
            order.insert(rack[position - 1] if position <= len(rack) else len(order), unit)
        return order

    def used_u(self, rules: LayoutRules) -> int:
        return used_u(self.stack(), rules.blank_plate_u)

    def free_u(self, rules: LayoutRules) -> int:
        return rules.capacity_u - self.used_u(rules)

    def blank_plates(self) -> int:
        return blank_plates(self.stack())

    def din_rail_count(self) -> int:
        return sum(1 for x in self.units if x.block_u == 0)

    def fits(self, unit: Unit, rules: LayoutRules) -> bool:
        trial = PanelFill(self.number, [*self.units, unit], dict(self.pins), dict(self.fixed))
        return trial.place(rules) is not None

    def place(self, rules: LayoutRules) -> dict[Unit, int] | None:
        """Each rack unit's top U (U1 at the bottom), or None when the stack does not fit."""
        placement = self.placement(rules)
        return None if placement.unplaced else placement.tops

    def placement(self, rules: LayoutRules) -> Placement:
        """Each rack unit's top U (U1 at the bottom), and the units that do not fit.

        Units pinned by top U sit there, and unpinned KVM and console units are anchored
        with the first one's bottom edge at ``waist_u``. The other units fill from the top
        in stack order, each going below a fixed block it would overlap or touch without
        its clearance (ADR 0013, amended M21 and M24).
        """
        tops = self.blocks(rules)
        unplaced: list[Unit] = []
        cursor = rules.capacity_u
        for unit in self.stack():
            if unit.block_u == 0 or unit in tops:
                continue
            top = _free_top(unit, cursor, self.blocks(rules), rules)
            bottom = top - unit.block_u + 1
            if bottom < 1:
                unplaced.append(unit)
                continue
            tops[unit] = top
            cursor = bottom - 1 - _clearance(unit, rules)
        placed = [x for x in self.stack() if x in tops]
        return Placement(
            tops,
            unplaced,
            used_u(placed, rules.blank_plate_u),
            sum(x.block_u for x in unplaced),
        )

    def blocks(self, rules: LayoutRules) -> dict[Unit, int]:
        """The units placed before the fill: top U pins, then the waist anchor."""
        rack = {x for x in self.units if x.block_u > 0}
        tops = {x: top for x, top in self.fixed.items() if x in rack}
        anchored = self._anchored()
        if rules.waist_u is not None and anchored and self.waist_short(rules) is None:
            tops |= _anchor(anchored, rules.waist_u, rules)
        return tops

    def _anchored(self) -> list[Unit]:
        """The KVM and console units held at waist height: rack units with no pinned place."""
        return [
            x
            for x in self.stack()
            if x.waist and x.block_u > 0 and self.pins.get(x) is None and x not in self.fixed
        ]

    def waist_short(self, rules: LayoutRules) -> int | None:
        """The anchor's top U when the panel is too short to hold it at waist height."""
        anchored = self._anchored()
        if rules.waist_u is None or not anchored:
            return None
        top = max(_anchor(anchored, rules.waist_u, rules).values())
        return top if top > rules.capacity_u else None

    def top_u(self, unit: Unit, rules: LayoutRules) -> int | None:
        """The unit's top U in the panel; None on DIN rail or when the panel overflows."""
        placed = self.place(rules)
        return None if placed is None else placed.get(unit)

    def add(self, unit: Unit) -> None:
        self.units.append(unit)
        self.units.sort(key=_order)

    def is_pinned(self, unit: Unit) -> bool:
        """A layout override placed this unit here, even where the fill would have."""
        return unit in self.pins

    def away_from_waist(self, unit: Unit, top: int | None, rules: LayoutRules) -> bool:
        """A KVM or console pinned to a place, ``top`` its top U, whose bottom edge misses
        waist height: Panel layout and the Panels board flag it (plan M152)."""
        pinned = self.pins.get(unit) is not None or unit in self.fixed
        return (
            unit.waist
            and pinned
            and top is not None
            and rules.waist_u is not None
            and top - unit.block_u + 1 != rules.waist_u
        )

    def position(self, unit: Unit) -> int | None:
        """The unit's place among the panel's rack devices, 1 = top; None on DIN rail."""
        rack = [x for x in self.stack() if x.block_u > 0]
        return rack.index(unit) + 1 if unit in rack else None


def _clearance(upper: Unit, rules: LayoutRules) -> int:
    """Space under a block: a blank plate unless it ends in its cable manager (R5)."""
    return 0 if upper.cable_manager_u else rules.blank_plate_u


def _anchor(anchored: Sequence[Unit], waist: int, rules: LayoutRules) -> dict[Unit, int]:
    """Top U of each anchored unit, bottom up: the first in stack order sits at ``waist``."""
    tops: dict[Unit, int] = {}
    top = waist - 1
    for unit in anchored:
        bottom = top + 1 + (_clearance(unit, rules) if tops else 0)
        top = bottom + unit.block_u - 1
        tops[unit] = top
    return tops


def _free_top(unit: Unit, top: int, blocks: dict[Unit, int], rules: LayoutRules) -> int:
    """The highest top U at or below ``top`` where ``unit`` clears every fixed block."""
    moved = True
    while moved:
        moved = False
        for other, other_top in blocks.items():
            under = other_top - other.block_u - _clearance(other, rules)
            if under >= top or top - unit.block_u - _clearance(unit, rules) >= other_top:
                continue
            top, moved = under, True
            break
    return top


def _span(unit: Unit, top: int) -> str:
    bottom = top - unit.block_u + 1
    return f"U{top}" if bottom == top else f"U{top} to U{bottom}"


@dataclass(frozen=True)
class RackBlock:
    """One piece of a drawn rack, top down: a placed unit, the blank plate under it (R5),
    or a run of free U (docs/ui/editing.md "Racks: one component and one key map")."""

    kind: Literal["unit", "plate", "free"]
    top_u: int
    height_u: int
    unit: Unit | None = None


def rack_blocks(panel: PanelFill, rules: LayoutRules) -> list[RackBlock]:
    """The panel's rack from U ``capacity_u`` down to U1, as the screens draw it: each placed
    unit at its top U, a blank plate under a unit that ends in its active device and has a
    unit below it, and the free U between. Units that do not fit are not in it."""
    tops = panel.placement(rules).tops
    placed = sorted(tops, key=lambda x: -tops[x])
    blocks: list[RackBlock] = []
    cursor = rules.capacity_u  # the highest U not drawn yet
    for i, unit in enumerate(placed):
        top = tops[unit]
        if top < cursor:
            blocks.append(RackBlock("free", cursor, cursor - top))
        blocks.append(RackBlock("unit", top, unit.block_u, unit))
        cursor = min(cursor, top - unit.block_u)
        below = placed[i + 1] if i + 1 < len(placed) else None
        plate = min(rules.blank_plate_u, cursor - tops[below]) if below else 0
        if unit.cable_manager_u == 0 and plate > 0:
            blocks.append(RackBlock("plate", cursor, plate))
            cursor -= plate
    if cursor >= 1:
        blocks.append(RackBlock("free", cursor, cursor))
    return blocks


@dataclass
class Layout:
    panels: list[PanelFill]
    issues: list[LayoutIssue] = field(default_factory=list)

    @property
    def has_errors(self) -> bool:
        return any(issue.is_error for issue in self.issues)


class _Builder:
    def __init__(self, rules: LayoutRules, names: Names) -> None:
        self.rules = rules
        self.names = names
        self.panels: list[PanelFill] = []
        self.issues: list[LayoutIssue] = []

    def open_pair(self) -> tuple[PanelFill, PanelFill]:
        count = len(self.panels)
        self.panels += [PanelFill(count + 1), PanelFill(count + 2)]
        return self.panels[-2], self.panels[-1]

    def panel(self, number: int) -> PanelFill | None:
        while len(self.panels) < number <= len(self.panels) + 2 and len(self.panels) % 2 == 0:
            self.open_pair()
        return self.panels[number - 1] if 1 <= number <= len(self.panels) else None

    def can_open(self, both: bool) -> bool:
        """Whether a new pair may open under the panel cap: both its panels, or its A
        panel only for a common device."""
        cap = self.rules.max_panels
        return cap is None or len(self.panels) + (2 if both else 1) <= cap

    def refuse(self, unit: Unit, trials: Iterable[PanelFill]) -> None:
        """A unit the capped panels cannot take, with the U it is short in the best one;
        a pair is refused whole, so its side is not named."""
        short = min(
            used_u(trial.stack(), self.rules.blank_plate_u) - self.rules.capacity_u
            for trial in trials
        )
        self.issues.append(
            LayoutIssue(
                "panel-limit",
                unit.key,
                f"{self.names.unit(unit, side=False)} does not fit in "
                f"{_panels(self.rules.max_panels)}: it is {short} U short. "
                "Raise Most panels on Parts, or remove a device.",
            )
        )

    def check_height(self, unit: Unit) -> bool:
        if unit.block_u <= self.rules.capacity_u:
            return True
        self.issues.append(
            LayoutIssue(
                "device-too-tall",
                f"{unit.key}/{unit.side.value}",
                f"{self.names.devices[unit.device]} needs {unit.block_u} U; "
                f"a panel has {self.rules.capacity_u} U.",
            )
        )
        return False

    def fill_streams(self, units: Sequence[Unit]) -> None:
        """A and B units in lock-step: a pair moves to new panels when either side is full."""
        sides: dict[str, dict[Side, Unit]] = {}
        for unit in sorted(units, key=_order):
            sides.setdefault(unit.key, {})[unit.side] = unit
        current: tuple[PanelFill, PanelFill] | None = None
        for halves in sides.values():
            tall = [not self.check_height(x) for x in halves.values()]
            fits = current is not None and all(
                current[0 if side is Side.A else 1].fits(x, self.rules)
                for side, x in halves.items()
            )
            if current is None and not self.can_open(both=True):
                first = next(iter(halves.values()))
                message = (
                    f"{self.names.unit(first, side=False)} does not fit in 1 panel: an A and B "
                    "pair needs a panel for each side. Set Most panels on Parts to 2 or more."
                )
                self.issues.append(LayoutIssue("panel-limit", first.key, message))
                continue
            if current is None or not fits or any(tall):
                if current is not None and not any(tall) and not self.can_open(both=True):
                    self.refuse(
                        next(iter(halves.values())),
                        [_with(current[0 if s is Side.A else 1], x) for s, x in halves.items()],
                    )
                    continue
                current = self.open_pair()
            for side, x in halves.items():
                current[0 if side is Side.A else 1].add(x)

    def place_common(self, units: Sequence[Unit]) -> None:
        for unit in sorted(units, key=_order):
            tall = not self.check_height(unit)
            cap = self.rules.max_panels
            usable = [p for p in self.panels if cap is None or p.number <= cap]
            hint = next((p for p in usable if p.number == unit.panel_hint), None)
            count = len(usable)
            if hint is not None and not tall and hint.fits(unit, self.rules):
                hint.add(unit)
                continue
            best = max(usable, key=lambda p: (p.free_u(self.rules), -p.number), default=None)
            if tall or best is None or not best.fits(unit, self.rules):
                if best is not None and not tall and not self.can_open(both=False):
                    self.refuse(unit, [_with(p, unit) for p in usable])
                    continue
                best = self.open_pair()[0]
            best.add(unit)
            if unit.panel_hint is not None:
                self.missed_hint(unit, best.number, None if hint else count)

    def missed_hint(self, unit: Unit, placed: int, panels: int | None) -> None:
        """A panel hint the fill could not follow (plan M74): a warning, never an error.
        ``panels`` is how many there were when the hinted panel is not one of them."""
        name, there = self.names.unit(unit), self.names.panel(placed)
        if panels is None:
            hint = self.names.panel(unit.panel_hint or 0)
            message = f"{name} does not fit in {hint}, the panel set for it on Parts"
        else:
            message = (
                f"{name} is set on Parts to go in panel {unit.panel_hint}, but the layout has "
                f"{_panels(panels)}"
            )
        self.issues.append(
            LayoutIssue("panel-hint", unit.key, f"{message}, so it goes in {there}.")
        )

    def move(
        self,
        units: Sequence[Unit],
        number: int,
        what: str,
        name: str,
        position: int | None = None,
        top_u: int | None = None,
    ) -> None:
        """Move ``units`` to panel ``number``; ``what`` is the issue's subject (the unit key)
        and ``name`` the device as its sentence names it."""
        target = self.panel(number)
        if target is None:
            self.issues.append(
                LayoutIssue(
                    "unknown-panel",
                    what,
                    f"{name} cannot go to panel {number}: the layout has "
                    f"{_panels(len(self.panels))}. Pin it in one of them.",
                )
            )
            return
        for unit in units:
            for panel in self.panels:
                if unit in panel.units:
                    panel.units.remove(unit)
                    panel.pins.pop(unit, None)
                    panel.fixed.pop(unit, None)
            target.add(unit)
            target.pins[unit] = position
            if top_u is not None:
                target.fixed[unit] = top_u
        if target.used_u(self.rules) > self.rules.capacity_u:
            self.issues.append(
                LayoutIssue(
                    "move-does-not-fit",
                    f"panel {number}",
                    f"{self.names.panel(number)} cannot take {name}: that makes "
                    f"{target.used_u(self.rules)} U of {self.rules.capacity_u} U. "
                    "Pick another panel.",
                )
            )

    def finish(self) -> Layout:
        while self.panels and not self.panels[-1].units:
            self.panels.pop()
        for panel in self.panels:
            panel.units = panel.stack()
            short = panel.waist_short(self.rules)
            if short is not None and self.rules.waist_u is not None:
                span = f"U{self.rules.waist_u}" + (
                    f" to U{short}" if short > self.rules.waist_u else ""
                )
                self.issues.append(
                    LayoutIssue(
                        "waist-height",
                        f"panel {panel.number}",
                        f"{self.names.panel(panel.number)} has {self.rules.capacity_u} U, but "
                        f"a KVM or console at waist height needs {span}. Pin it inside the "
                        "rack, or lower the Waist height on Project.",
                    )
                )
            self.issues += _pin_issues(panel, self.rules, self.names)
            if not panel.units:
                self.issues.append(
                    LayoutIssue(
                        "panel-empty",
                        f"panel {panel.number}",
                        f"{self.names.panel(panel.number)} has no devices left. Move a device "
                        "into it, or move the devices of the later panels down.",
                    )
                )
        return Layout(self.panels, self.issues)


def _panels(count: int | None) -> str:
    return f"{count} panel" + ("" if count == 1 else "s")


def _with(panel: PanelFill, unit: Unit) -> PanelFill:
    return PanelFill(panel.number, [*panel.units, unit], dict(panel.pins), dict(panel.fixed))


def _pin_issues(panel: PanelFill, rules: LayoutRules, names: Names) -> list[LayoutIssue]:
    """A top U pin that leaves the rack or overlaps another fixed block (ADR 0013, M24)."""
    issues: list[LayoutIssue] = []
    where, name = f"panel {panel.number}", names.panel(panel.number)
    blocks = panel.blocks(rules)
    order = [x for x in panel.stack() if x in blocks]
    for i, unit in enumerate(order):
        top = blocks[unit]
        if unit in panel.fixed and (top > rules.capacity_u or top - unit.block_u < 0):
            issues.append(
                LayoutIssue(
                    "pin-outside-rack",
                    where,
                    f"{names.unit(unit)} pinned at {_span(unit, top)} leaves the rack of {name} "
                    f"(U1 to U{rules.capacity_u}). Pin it inside the rack.",
                )
            )
        for other in order[i + 1 :]:
            if unit not in panel.fixed and other not in panel.fixed:
                continue
            other_top = blocks[other]
            if top - unit.block_u < other_top and other_top - other.block_u < top:
                issues.append(
                    LayoutIssue(
                        "pin-overlaps",
                        where,
                        f"{names.unit(unit)} at {_span(unit, top)} overlaps {names.unit(other)} "
                        f"at {_span(other, other_top)} in {name}. Pin one of them elsewhere.",
                    )
                )
    return issues


def fill(units: Sequence[Unit], rules: LayoutRules, names: Names | None = None) -> Layout:
    """The automatic fill (R5, R6)."""
    builder = _Builder(rules, _names(names or Names(), units))
    builder.fill_streams([x for x in units if x.side is not Side.NONE])
    builder.place_common([x for x in units if x.side is Side.NONE])
    return builder.finish()


def _matches(unit: Unit, ref: UnitRef) -> bool:
    return (
        unit.device == ref.device
        and (ref.unit is None or unit.n == ref.unit)
        and (ref.side is None or unit.side.value == ref.side)
    )


def _describe(ref: UnitRef) -> str:
    unit = f"#{ref.unit}" if ref.unit is not None else ""
    side = f" side {ref.side.upper()}" if ref.side is not None else ""
    return f"{ref.device}{unit}{side}"


def auto_layout(
    units: Sequence[Unit],
    rules: LayoutRules,
    *,
    removed: Sequence[UnitRef] = (),
    moves: Sequence[DeviceMove | PairMove] = (),
    names: Names | None = None,
) -> Layout:
    """Drop ``removed``, fill, then apply ``moves`` in order (R7).

    Every moved unit is pinned, also when the move names the panel the fill chose, so
    the pin holds when later changes would place it elsewhere. A move's ``position``
    puts the unit at that place among the panel's rack devices (1 = top, past the
    bottom = last); a later move of the same unit replaces it.

    A move to the next one or two panel numbers opens a new pair, as when a device is
    dragged onto the board's empty column; the unit keeps its own LAN letter there.
    """
    builder = _Builder(rules, _names(names or Names(), units))
    kept = list(units)
    for ref in removed:
        matched = [x for x in kept if _matches(x, ref)]
        if not matched:
            builder.issues.append(
                LayoutIssue(
                    "stale-removal",
                    _describe(ref),
                    f"A deletion on the Panels board names {_gone(builder.names.ref(ref))}. "
                    "Restore it on the Panels board to clear this.",
                )
            )
        kept = [x for x in kept if x not in matched]
    builder.fill_streams([x for x in kept if x.side is not Side.NONE])
    builder.place_common([x for x in kept if x.side is Side.NONE])
    for move in moves:
        if isinstance(move, PairMove):
            ref = UnitRef(device=move.pair, unit=move.unit)
            targets: list[tuple[str | None, int]] = [("a", move.panel[0]), ("b", move.panel[1])]
        else:
            ref = move
            targets = [(None, move.panel)]
        matched = [x for x in kept if _matches(x, ref)]
        name = builder.names.ref(ref)
        if isinstance(move, PairMove) and matched and all(x.side is Side.NONE for x in matched):
            # not a redundant entry: it has no A/B pair to move
            builder.issues.append(
                LayoutIssue(
                    "stale-override",
                    _describe(ref),
                    f"A pin on the Panels board names {name} as an A and B pair, but this "
                    "substation has no A and B units of it. Unpin it on the Panels board to "
                    "clear this.",
                )
            )
            continue
        if not matched:
            builder.issues.append(
                LayoutIssue(
                    "stale-override",
                    _describe(ref),
                    f"A pin on the Panels board names {_gone(name)}. Unpin it on the Panels "
                    "board to clear this.",
                )
            )
            continue
        for side, number in targets:
            group = [x for x in matched if side is None or x.side.value == side]
            if not group:
                continue
            what = _describe(ref) if side is None else f"{_describe(ref)} side {side.upper()}"
            said = builder.names.ref(ref, side) or what
            builder.move(group, number, what, said, move.position, move.top_u)
    return builder.finish()


def _gone(name: str | None) -> str:
    """A device a pin or deletion names that the substation no longer has."""
    if name is None:  # its equipment row is gone, and with it its name
        return "a device this substation no longer has"
    return f"{name}, which this substation no longer has"


def fill_lines(layout: Layout, rules: LayoutRules) -> list[str]:
    """One check-report line per panel, blank plates included (R8)."""
    return [f"Panel {p.number}: {p.used_u(rules)} U / {rules.capacity_u} U" for p in layout.panels]


# --- The substation adapter: LoadedSubstation -> units -> generated Panel models -------

CABLE_MANAGED = frozenset({Category.NETWORK_SWITCH, Category.FIREWALL, Category.PATCH_PANEL})
_LAN: dict[Side, Lan | None] = {Side.A: "A", Side.B: "B", Side.NONE: None}
GENERATED_HEADER = (
    "# Generated by bomgen layout (ADR 0013). Change equipment, network or\n"
    "# layout.overrides in substation.yaml and run it again; edits here are overwritten.\n"
)


@dataclass
class LayoutReport:
    """The check-report lines of the layout step; the IED count appears only here (R4)."""

    ied_count: int
    port_lines: list[str]
    fill_lines: list[str]
    issues: list[LayoutIssue]

    @property
    def has_errors(self) -> bool:
        return any(issue.is_error for issue in self.issues)

    def problem_lines(self) -> list[str]:
        return [
            f"{'error' if i.is_error else 'warning'}: {i.subject}: {i.message}" for i in self.issues
        ]

    def lines(self) -> list[str]:
        return [
            f"IED count: {self.ied_count}",
            *self.port_lines,
            *self.fill_lines,
            *self.problem_lines(),
        ]


@dataclass
class LayoutResult:
    """Generated panels, the fill behind them, the sizing and the report."""

    panels: list[Panel]
    fills: list[PanelFill]
    plan: NetworkPlan
    l1_candidates: list[L1Candidate]
    report: LayoutReport
    rules: LayoutRules


def network_inputs(loaded: LoadedSubstation) -> NetworkInputs:
    network = loaded.substation.network
    schedule = network.ied_schedule
    return NetworkInputs(
        ied_count=sum(row.qty for row in schedule) if schedule else network.ied_count,
        ied_ports_per_side=ied_ports_per_side(schedule) if schedule else None,
        topology=network.topology,
        ring_max_switches=network.ring_max_switches,
        l1_uplinks_per_switch=network.l1_uplinks_per_switch,
        l1_interlink=network.l1_interlink,
        l3_uplinks_per_l2=network.l3_uplinks_per_l2,
        port_fraction=loaded.spares.port_fraction,
        l1_per_side=network.l1_per_side,
        l2_per_side=network.l2_per_side,
    )


def l1_candidates(loaded: LoadedSubstation) -> list[L1Candidate]:
    """Every library L1 switch with its count per side, best first (the Network tab)."""
    devices = [
        switch_ports(d)
        for d in loaded.library.devices
        if d.category is Category.NETWORK_SWITCH
        and d.purdue_level is PurdueLevel.L1
        and d.derived_from is None
    ]
    return rank_l1_switches(devices, network_inputs(loaded))


def _role(loaded: LoadedSubstation, role: EquipmentRole) -> Equipment:
    found = next((e for e in loaded.substation.equipment if e.role is role), None)
    if found is None:  # a blank substation: its parts are not picked yet
        raise EngineError(
            f"{loaded.substation.substation.name} has no {ROLE_LABEL[role]} yet. "
            "Pick its parts on Parts and save them."
        )
    return found


def _links(loaded: LoadedSubstation, side: Side) -> list[L2Link]:
    return (
        [
            L2Link(e.id, e.l2_ports, e.l2_speed, e.l2_media)
            for e in loaded.substation.equipment
            if e.l2_ports and (e.redundant or e.side in (Side.NONE, side))
        ]
        + ied_l2_links(loaded.substation.network.ied_schedule, side.value)
        + _external(loaded, side)
    )


def _external(loaded: LoadedSubstation, side: Side) -> list[L2Link]:
    return external_l2_links(loaded.substation.network.external_links, side.value)


def _units(loaded: LoadedSubstation, plan: NetworkPlan, issues: list[LayoutIssue]) -> list[Unit]:
    devices = {d.part_id: d for d in loaded.library.devices}
    manual = {
        d.part_id for p in loaded.panels if p.id in loaded.manual_panel_ids for d in p.devices
    }
    units: list[Unit] = []
    for rank, entry in enumerate(loaded.substation.equipment):
        if entry.role is EquipmentRole.ANNUNCIATOR:  # loose material, not racked (M45, Q51)
            continue
        part_id = _part_id(entry, plan)
        device = devices[part_id]
        if device.category in DESK:
            if entry.part_id not in manual:
                issues.append(
                    LayoutIssue(
                        "desk-part",
                        entry.id,
                        f"{make_model(device)} sits on the workstation desk, so no generated "
                        "panel takes it. Add it to the console panel's devices to have it in "
                        "the BOM.",
                    )
                )
            continue
        if device.height_u is None:
            issues.append(
                LayoutIssue(
                    "missing-height",
                    entry.id,
                    f"{make_model(device)} has no height in the library, so the layout gives "
                    "it no rack space. Set its Height in the Library.",
                )
            )
        height = device.height_u or 0
        managed = device.category in CABLE_MANAGED
        if entry.cable_manager is not None:
            managed = entry.cable_manager
        manager = 1 if managed and height > 0 else 0
        count = units_per_side(entry, plan)
        sides = [Side.A, Side.B] if entry.redundant else [entry.side]
        priority = entry.priority or PRIORITY.get(device.category, 4)  # M76: the row's own
        waist = device.category in WAIST
        units += [
            Unit(
                entry.id, n, side, part_id, rank, height, manager, priority, waist, entry.panel_hint
            )
            for n in range(1, count + 1)
            for side in sides
        ]
    return units


def units_per_side(entry: Equipment, plan: NetworkPlan) -> int:
    """The units an equipment row has on each side, the deleted ones included: the sizing's
    count for the L1 and L2 switches, else the row's quantity."""
    return {
        EquipmentRole.L1_SWITCH: plan.l1_per_side,
        EquipmentRole.L2_SWITCH: plan.l2_per_side,
    }.get(entry.role, entry.qty)


def make_model(device: DeviceType) -> str:
    """A library part as the engineer knows it: make and model, else its part id."""
    return " ".join(x for x in (device.make, device.model) if x) or device.part_id


def _substation_names(loaded: LoadedSubstation) -> Names:
    """Each equipment row as Parts names it (plan M146), each panel by its name."""
    devices = row_names(loaded.substation.equipment, loaded.library)
    spec = loaded.substation.generated_panels
    return Names(devices, spec.cabinet_name if spec is not None else Names.panel_name)


def unit_names(loaded: LoadedSubstation) -> Names:
    """Each unit as the layout's sentences name it: its row as Parts names it, counted by
    the row's units per side, the deleted ones included (plan M152, for Checks' pins and
    deletions)."""
    plan = layout_preview(loaded).plan
    return _names(_substation_names(loaded), _units(loaded, plan, []))


def _part_id(entry: Equipment, plan: NetworkPlan) -> str:
    if entry.role is EquipmentRole.L1_SWITCH:
        return plan.l1_part_id
    if entry.role is EquipmentRole.L2_SWITCH:
        return plan.l2_part_id
    return str(effective_part_id(entry))


@dataclass(frozen=True)
class _SidePorts:
    """One side's L2 demand from the units the layout keeps (R2, R7)."""

    links: list[L2Link]
    l1_switches: int
    l1_links: int
    external: list[L2Link]  # the links leaving the substation from L2 (plan M61)

    @property
    def demand(self) -> int:
        return self.l1_links + sum(link.ports for link in (*self.links, *self.external))


def _side_ports(
    loaded: LoadedSubstation, kept: Sequence[Unit], side: Side, net: NetworkInputs
) -> _SidePorts:
    counts: dict[str, int] = {}
    for unit in kept:
        if unit.side in (side, Side.NONE):
            counts[unit.device] = counts.get(unit.device, 0) + 1
    links = [
        L2Link(e.id, e.l2_ports, e.l2_speed, e.l2_media)  # per entry, as R2 counts them
        for e in loaded.substation.equipment
        if e.l2_ports and counts.get(e.id)
    ] + ied_l2_links(loaded.substation.network.ied_schedule, side.value)
    l1 = sum(
        n for device, n in counts.items() if _entry(loaded, device).role is EquipmentRole.L1_SWITCH
    )
    return _SidePorts(links, l1, l1_links(l1, net), _external(loaded, side))


def _entry(loaded: LoadedSubstation, device: str) -> Equipment:
    return next(e for e in loaded.substation.equipment if e.id == device)


def _removed(unit: Unit, removed: Sequence[UnitRef]) -> bool:
    return any(_matches(unit, ref) for ref in removed)


def _capacity_issues(
    plan: NetworkPlan, sides: dict[Side, _SidePorts], kept: Sequence[Unit], loaded: LoadedSubstation
) -> list[LayoutIssue]:
    issues = []
    for side, ports in sides.items():
        letter = side.value.upper()
        if ports.l1_switches < plan.l1_by_side[0 if side is Side.A else 1]:
            issues.append(
                LayoutIssue(
                    "port-capacity",
                    f"side {letter} L1",
                    f"Side {letter} has {ports.l1_switches} L1 "
                    f"{'switch' if ports.l1_switches == 1 else 'switches'} with "
                    f"{ports.l1_switches * plan.l1_usable_ports} IED ports, too few for the "
                    "IEDs. Restore a deleted L1 switch on the Panels board.",
                )
            )
        l2 = sum(
            1
            for x in kept
            if x.side is side and _entry(loaded, x.device).role is EquipmentRole.L2_SWITCH
        )
        if l2 * plan.l2_usable_ports < ports.demand:
            issues.append(
                LayoutIssue(
                    "port-capacity",
                    f"side {letter} L2",
                    f"Side {letter} needs {ports.demand} L2 ports and its L2 switches have "
                    f"{l2 * plan.l2_usable_ports}. Restore a deleted L2 switch on the Panels "
                    "board.",
                )
            )
    return issues


def _size(loaded: LoadedSubstation) -> tuple[NetworkPlan, NetworkInputs, list[L1Candidate]]:
    net = network_inputs(loaded)
    devices = {d.part_id: d for d in loaded.library.devices}
    candidates = l1_candidates(loaded)
    l1_entry = _role(loaded, EquipmentRole.L1_SWITCH)
    pinned = effective_part_id(l1_entry)
    if pinned is not None:
        l1 = switch_ports(devices[pinned])
    else:
        l1 = pick_l1_switch((c.ports for c in candidates), net)
    l2 = switch_ports(devices[str(effective_part_id(_role(loaded, EquipmentRole.L2_SWITCH)))])
    by_side = [_links(loaded, Side.A), _links(loaded, Side.B)]
    busiest = max(by_side, key=lambda links: sum(link.ports for link in links))
    return size_network(net, l1, l2, busiest), net, candidates


def runs(panel: PanelFill) -> list[list[Unit]]:
    """The panel's units grouped as its generated rows: one run per row, in row order."""
    result: list[list[Unit]] = []
    for unit in sorted(panel.units, key=lambda x: (x.rank, x.side.value, x.n)):
        last = result[-1][-1] if result else None
        if last and (last.device, last.side, last.n + 1) == (unit.device, unit.side, unit.n):
            result[-1].append(unit)
        else:
            result.append([unit])
    return result


def _rows(panel: PanelFill, loaded: LoadedSubstation) -> list[DeviceInstance]:
    devices = {d.part_id: d for d in loaded.library.devices}
    entries = {e.id: e for e in loaded.substation.equipment}
    rows = []
    for run in runs(panel):
        first = run[0]
        entry = entries[first.device]
        start = (
            first_number(devices[first.part_id], loaded.tagging) + first.n - 1
            if first.n > 1
            else None
        )
        if entry.first_nn is not None:  # the engineer's first number (plan M59)
            start = entry.first_nn + first.n - 1
        # the BOM counts a generated panel's managers from the layout (ADR 0013, Q32)
        managed = None
        if devices[first.part_id].category in NETWORK_DEVICES:
            managed = first.cable_manager_u == 1
        rows.append(
            DeviceInstance(
                part_id=first.part_id,
                qty=len(run),
                tag=entry.tag,
                tag_type=entry.tag_type or ROLE_TYPES.get(entry.role),
                purpose=entry.purpose,
                lan=_LAN[first.side],
                hwio_points=entry.hwio_points,  # a row total, as on DeviceInstance
                first_nn=start,
                cable_manager=managed,
                alarm_on_branch_mcb=entry.alarm_on_branch_mcb,
                note=entry.note,
            )
        )
    return rows


def _merge(allocations: Iterable[PortAllocation]) -> list[PortAllocation]:
    merged: dict[tuple[PortSpeed, Media | None], PortAllocation] = {}
    for a in allocations:
        key = (a.speed, a.media)
        if key in merged:
            old = merged[key]
            a = old.model_copy(update={"count": old.count + a.count, "spare": old.spare + a.spare})
        merged[key] = a
    return list(merged.values())


def _row_keys(rows: Sequence[list[Unit]], tags: Sequence[str | None]) -> dict[Unit, str]:
    """Each unit's port-plan key: its part id, or its row's tag when another row of the
    panel has the same part, so each row reads only its own plan (plan M96). Rows that
    share a part and have no tag of their own keep the part id."""
    parts = Counter(run[0].part_id for run in rows)
    repeated = Counter(tags)
    keys: dict[Unit, str] = {}
    for run, tag in zip(rows, tags, strict=True):
        own = tag if parts[run[0].part_id] > 1 and repeated[tag] == 1 else None
        keys.update(dict.fromkeys(run, own or run[0].part_id))
    return keys


def _port_plans(
    panel: PanelFill,
    fills: Sequence[PanelFill],
    loaded: LoadedSubstation,
    plan: NetworkPlan,
    net: NetworkInputs,
    sides: dict[Side, _SidePorts],
    tags: Sequence[str | None],
) -> dict[str, PortPlan]:
    """The port plan of each of the panel's rows (R3), keyed as ``_row_keys`` says."""
    entries = {e.id: e for e in loaded.substation.equipment}
    rows = runs(panel)
    key = _row_keys(rows, tags)
    plans: dict[str, list[PortPlan]] = {}
    opened: set[Side] = set()  # the side's first L1 row in the panel takes its spare
    for run in rows:
        if entries[run[0].device].role is not EquipmentRole.L1_SWITCH:
            continue
        side = run[0].side
        first = side not in opened
        opened.add(side)
        uplink = PortAllocation(
            count=len(run) * l1_reserved_ports(net),
            speed=PortSpeed.G1,
            media=Media.MM,
            spare=loaded.spares.sfp_per_l1 if first else 0,
        )
        downlinks = _l1_downlinks(panel, fills, loaded, net, sides, side) if first else []
        plans.setdefault(key[run[0]], []).append(PortPlan(uplinks=[uplink], downlinks=downlinks))
    for side in (Side.A, Side.B):
        l2_runs = [
            run
            for run in rows
            if entries[run[0].device].role is EquipmentRole.L2_SWITCH and run[0].side is side
        ]
        if not l2_runs:
            continue
        side_plan = l2_port_plan(
            replace(plan, l1_links_per_side=sides[side].l1_links), net, sides[side].links
        )
        first_home = next(
            p for p in fills if any(x in p.units for x in _all_l2(fills, entries, side))
        )
        for n, run in enumerate(l2_runs):
            uplinks = [
                a.model_copy(update={"count": net.l3_uplinks_per_l2 * len(run)})
                for a in side_plan.uplinks_l3
            ]
            home = first_home is panel and n == 0
            downlinks = side_plan.downlinks if home else []
            external = _allocations(sides[side].external) if home else []
            plans.setdefault(key[run[0]], []).append(
                PortPlan(uplinks_l3=uplinks, uplinks=external, downlinks=downlinks)
            )
    for unit in panel.units:
        extra = entries[unit.device].port_plan
        if extra is not None:
            plans.setdefault(key[unit], []).append(extra)
    for unit in _ext_homes(panel, fills, entries):
        links = [
            x
            for x in loaded.substation.network.external_links
            if x.lands_on == "ext"
            and (unit.side is Side.NONE or unit.side.value in external_sides(x))
        ]
        if links:
            uplinks = _allocations(L2Link(x.name, x.count, x.speed, x.media) for x in links)
            plans.setdefault(key[unit], []).append(PortPlan(uplinks=uplinks))
    return {
        part: PortPlan(
            uplinks_l3=_merge(a for p in parts for a in p.uplinks_l3),
            uplinks=_merge(a for p in parts for a in p.uplinks),
            downlinks=_merge(a for p in parts for a in p.downlinks),
            serial_ports=sum(p.serial_ports for p in parts),
        )
        for part, parts in plans.items()
    }


def _l1_downlinks(
    panel: PanelFill,
    fills: Sequence[PanelFill],
    loaded: LoadedSubstation,
    net: NetworkInputs,
    sides: dict[Side, _SidePorts],
    side: Side,
) -> list[PortAllocation]:
    """The scheduled IED ports on ``side``'s L1 switches' SFP slots, in the first panel
    holding that side's L1 switches (ADR 0034, item 3); the quick count has none."""
    if net.ied_ports_per_side is None or side not in (Side.A, Side.B):
        return []
    entries = {e.id: e for e in loaded.substation.equipment}
    devices = {d.part_id: d for d in loaded.library.devices}
    l1 = [
        x
        for p in fills
        for x in p.units
        if entries[x.device].role is EquipmentRole.L1_SWITCH and x.side is side
    ]
    home = next((p for p in fills if any(x in p.units for x in l1)), None)
    if home is not panel:
        return []
    demand = net.ied_ports_per_side.get(side.value, {})
    part = switch_ports(devices[l1[0].part_id])
    slots = l1_slot_downlinks(part, sides[side].l1_switches, demand)
    return [
        PortAllocation(count=count, speed=speed, media=media)
        for (speed, media), count in slots.items()
    ]


def _allocations(links: Iterable[L2Link]) -> list[PortAllocation]:
    return _merge(PortAllocation(count=x.ports, speed=x.speed, media=x.media) for x in links)


def _ext_homes(
    panel: PanelFill, fills: Sequence[PanelFill], entries: dict[str, Equipment]
) -> list[Unit]:
    """The first external switch unit of each side, when it is in ``panel``: the external
    links that land on EXT go on its port plan (plan M61)."""
    ext = [x for p in fills for x in p.units if entries[x.device].role is EquipmentRole.EXT_SWITCH]
    firsts = [next(x for x in ext if x.side is side) for side in dict.fromkeys(x.side for x in ext)]
    return [x for x in firsts if x in panel.units]


def _all_l2(fills: Sequence[PanelFill], entries: dict[str, Equipment], side: Side) -> list[Unit]:
    return [
        x
        for p in fills
        for x in p.units
        if entries[x.device].role is EquipmentRole.L2_SWITCH and x.side is side
    ]


def _panel(
    fill: PanelFill,
    fills: Sequence[PanelFill],
    loaded: LoadedSubstation,
    plan: NetworkPlan,
    net: NetworkInputs,
    sides: dict[Side, _SidePorts],
) -> Panel:
    spec = loaded.substation.generated_panels
    assert spec is not None  # the model requires it whenever equipment is listed
    n = fill.number
    options = spec.options | spec.options_by_panel.get(n, {})
    panel = Panel(
        id=spec.id.format(n=n),
        cabinet_number=spec.cabinet_number.format(n=n),
        cabinet_name=spec.cabinet_name.format(n=n),
        tag_prefix=spec.tag_prefix.format(n=n),
        lan="A" if n % 2 else "B",
        sheet_name=spec.sheet_name.format(n=n),
        kind=spec.kind_by_panel.get(n, spec.kind),
        enclosure=spec.enclosure_by_panel.get(n, spec.enclosure),
        devices=_rows(fill, loaded),
        options=PanelOptions.model_validate(options),
        document=spec.document,
        generated=True,
        notes=spec.notes_by_panel.get(n),
    )
    plans = _port_plans(fill, fills, loaded, plan, net, sides, _row_tags(panel, loaded))
    return panel.model_copy(update={"port_plans": plans})


def _row_tags(panel: Panel, loaded: LoadedSubstation) -> list[str | None]:
    """The tag each of the panel's rows prints in the BOM; none at all when a row's first
    number cannot be used, which the build reports."""
    try:
        return [r.tag for r in expand_devices(panel, loaded.library, tagging=loaded.tagging)]
    except EngineError:
        return [None] * len(panel.devices)


def layout_preview(loaded: LoadedSubstation, overrides: LayoutInputs | None = None) -> LayoutResult:
    """Size the network and lay out the panels (R1-R9); ``overrides`` replaces the file's.

    The UI's Panels board calls this with the dragged overrides before saving them.
    """
    inputs = overrides if overrides is not None else loaded.substation.layout
    rules = LayoutRules(
        capacity_u=loaded.panel_capacity_u,
        blank_plate_u=inputs.blank_plate_u,
        waist_u=waist_u(loaded.project.defaults.layout),
        max_panels=inputs.max_panels,
    )
    plan, net, candidates = _size(loaded)
    issues: list[LayoutIssue] = []
    units = _units(loaded, plan, issues)
    # Size the L2 switches and their port plans from the units the layout keeps (R7).
    kept = [x for x in units if not _removed(x, inputs.removed)]
    sides = {side: _side_ports(loaded, kept, side, net) for side in (Side.A, Side.B)}
    demand = max(s.demand for s in sides.values())
    l2_per_side, l2_needed = l2_count(net, demand, plan.l2_usable_ports)
    kept_plan = replace(
        plan,
        l2_per_side=l2_per_side,
        l2_needed=l2_needed,
        l2_demand_per_side=demand,
        l1_links_per_side=max(s.l1_links for s in sides.values()),
    )
    if kept_plan.l2_per_side != plan.l2_per_side:
        units = _units(loaded, kept_plan, [])
        kept = [x for x in units if not _removed(x, inputs.removed)]
    plan = kept_plan
    names = _substation_names(loaded)
    layout = auto_layout(units, rules, removed=inputs.removed, moves=inputs.overrides, names=names)
    panels = [_panel(f, layout.panels, loaded, plan, net, sides) for f in layout.panels if f.units]
    issues += _capacity_issues(plan, sides, kept, loaded)
    issues += _loose_material_issues(loaded, panels)
    report = LayoutReport(
        ied_count=plan.ied_count,
        port_lines=_port_lines(plan, net),
        fill_lines=fill_lines(layout, rules),
        issues=issues + layout.issues,
    )
    return LayoutResult(panels, layout.panels, plan, candidates, report, rules)


Move = DeviceMove | PairMove


def places(move: Move, unit: UnitRef) -> bool:
    """Whether ``move`` places ``unit`` (a common unit has no side): a pair move of its row,
    or a move of the unit itself. A new pin of the unit replaces such a move."""
    if isinstance(move, PairMove):
        return move.pair == unit.device and move.unit in (None, unit.unit)
    return (
        move.device == unit.device
        and move.unit in (None, unit.unit)
        and (move.side is None or unit.side is None or move.side == unit.side)
    )


def _ref(unit: Unit) -> UnitRef:
    side = None if unit.side is Side.NONE else unit.side.value
    return UnitRef(device=unit.device, unit=unit.n, side=side)


def _found(result: LayoutResult, ref: UnitRef) -> list[tuple[PanelFill, Unit]]:
    return [(f, x) for f in result.fills for x in f.units if _matches(x, ref)]


def _errors(result: LayoutResult) -> set[tuple[str, str]]:
    return {(i.subject, i.message) for i in result.report.issues if i.is_error}


def _pin(result: LayoutResult, unit: Unit, panel: PanelFill, top_u: int) -> Move:
    """A pin of ``unit`` at ``top_u``; a redundant unit moves with its partner (the board's
    and Panel layout's rule: a pair moves together)."""
    if unit.side is Side.NONE:
        return DeviceMove(device=unit.device, unit=unit.n, panel=panel.number, top_u=top_u)
    halves = {x.side: f.number for f, x in _found(result, UnitRef(device=unit.device, unit=unit.n))}
    if set(halves) != {Side.A, Side.B}:
        return DeviceMove(
            device=unit.device, unit=unit.n, side=unit.side.value, panel=panel.number, top_u=top_u
        )
    return PairMove(
        pair=unit.device, unit=unit.n, panel=(halves[Side.A], halves[Side.B]), top_u=top_u
    )


def next_place(loaded: LoadedSubstation, ref: UnitRef, *, up: bool) -> Move | None:
    """The pin Alt+Up (``up``) or Alt+Down gives the unit ``ref`` names: one U into the free
    space beside it, else past the neighbouring unit (docs/ui/editing.md "The key map").
    None when it has no such place, or the layout would then report an error it does not
    report now."""
    result = layout_preview(loaded)
    found = _found(result, ref)
    if len(found) != 1:
        return None
    panel, unit = found[0]
    blocks = rack_blocks(panel, result.rules)
    index = next((i for i, b in enumerate(blocks) if b.unit == unit), None)
    if index is None:  # it does not fit in the panel
        return None
    beside = blocks[:index][::-1] if up else blocks[index + 1 :]
    if not up and beside and beside[0].kind == "plate":
        beside = beside[1:]  # its own blank plate goes with it
    if not beside:
        return None
    top = blocks[index].top_u
    if beside[0].kind == "free":
        target = top + 1 if up else top - 1
    else:
        other = next(b for b in beside if b.kind == "unit")
        target = other.top_u if up else other.top_u - other.height_u + unit.block_u
    move = _pin(result, unit, panel, target)
    layout = loaded.substation.layout
    kept = [o for o in layout.overrides if not places(o, _ref(unit))]
    after = layout_preview(loaded, layout.model_copy(update={"overrides": [*kept, move]}))
    return None if _errors(after) - _errors(result) else move


def landing_tops(loaded: LoadedSubstation, others: Sequence[Move], move: Move) -> list[int | None]:
    """The top U each unit of ``move`` lands at after ``others``, in panel order; None for a
    unit the layout does not place."""
    inputs = loaded.substation.layout.model_copy(update={"overrides": [*others, move]})
    result = layout_preview(loaded, inputs)
    ref = UnitRef(device=move.pair, unit=move.unit) if isinstance(move, PairMove) else move
    return [f.placement(result.rules).tops.get(x) for f, x in _found(result, ref)]


def pin_at(loaded: LoadedSubstation, others: Sequence[Move], move: Move) -> Move:
    """``move`` as a pin at a U (plan Q135 (6)): one without ``top_u`` gets the U the layout
    gives its units after ``others``; it stays as it is when they land at different U."""
    if move.top_u is not None:
        return move
    tops = set(landing_tops(loaded, others, move))
    if len(tops) != 1 or None in tops:
        return move
    return move.model_copy(update={"top_u": tops.pop(), "position": None})


def _loose_material_issues(loaded: LoadedSubstation, panels: Sequence[Panel]) -> list[LayoutIssue]:
    """Loose material that names a panel the layout no longer writes."""
    loose = loaded.substation.loose_material
    if loose is None:
        return []
    manual = [p for p in loaded.panels if p.id in loaded.manual_panel_ids]
    known = {p.id: p.cabinet_name for p in (*panels, *manual)}
    names = {p.id: p.cabinet_name for p in loaded.panels} | known
    # where (the CLI's path), and the place and field label a screen shows (polish N11.15)
    named = [("loose_material.host_panel", "Loose material: Document of", loose.host_panel)]
    named += [
        (
            f"loose_material.items[{i}].fed_from",
            f"Loose material, item {i + 1}{_loose_label(loaded, item)}: Fed from",
            item.fed_from,
        )
        for i, item in enumerate(loose.items)
        if item.fed_from is not None
    ]
    return [
        LayoutIssue(
            "missing-panel",
            where,
            f'{field} is "{names.get(panel, panel)}", which the layout does not write. '
            f"Pick one of {', '.join(known.values())}.",
        )
        for where, field, panel in named
        if panel not in known
    ]


def _loose_label(loaded: LoadedSubstation, item: LooseExtra) -> str:
    """`` (make and model)`` of a fed loose item's part (only a library part is fed), or
    nothing when the library lacks the part."""
    part = loaded.library.get(item.part_id) if item.part_id else None
    return f" ({make_model(part)})" if part is not None else ""


def layout_substation(loaded: LoadedSubstation) -> LayoutResult:
    """The layout from the substation file's own overrides (``bomgen layout``)."""
    return layout_preview(loaded)


def _port_lines(plan: NetworkPlan, net: NetworkInputs) -> list[str]:
    lines = [
        f"L1 switches: {plan.l1_per_side} per side of {plan.l1_part_id}, "
        f"{plan.l1_usable_ports} usable ports each "
        f"({l1_reserved_ports(net)} reserved, {net.port_fraction:.0%} spare)",
        f"L2 switches: {plan.l2_per_side} per side of {plan.l2_part_id}, "
        f"{plan.l2_demand_per_side} of {plan.l2_per_side * plan.l2_usable_ports} usable ports "
        f"used per side",
    ]
    if plan.rings_per_side:
        lines.append(f"L1 rings: {plan.rings_per_side} per side")
    return lines


def render_panel_yaml(panel: Panel) -> str:
    """The generated ``panels/<id>.yaml`` text."""
    data = panel.model_dump(mode="json", exclude_defaults=True)
    data["generated"] = True
    return GENERATED_HEADER + yaml.safe_dump(data, sort_keys=False, allow_unicode=True)


def with_layout(loaded: LoadedSubstation) -> tuple[LoadedSubstation, LayoutReport | None]:
    """The substation with its generated panels re-laid out, for ``bomgen build``.

    The layout replaces the ``panels`` list only once it owns it: when at least one of
    those files was written by ``bomgen layout`` (``generated: true``). Hand-written
    panels, such as the spec example's, are built as they are; manual panels always.
    """
    listed = [p for p in loaded.panels if p.id not in loaded.manual_panel_ids]
    if not loaded.substation.equipment or not any(p.generated for p in listed):
        return loaded, None
    result = layout_substation(loaded)
    result.report.issues += [
        LayoutIssue(
            "replaced-panel",
            p.id,
            f"{p.cabinet_name} is hand-written and also listed to be laid out. Keep it "
            "hand-written, or let the layout write it.",
        )
        for p in listed
        if not p.generated
    ]
    manual = [p for p in loaded.panels if p.id in loaded.manual_panel_ids]
    return replace(loaded, panels=(*result.panels, *manual)), result.report


def reconcile_panels_list(text: str, files: Sequence[str]) -> str:
    """``substation.yaml`` text with its ``panels:`` list set to ``files``, comments kept.

    ``bomgen layout`` calls this so a layout that grows or shrinks stays listed.
    """
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if re.match(r"panels:(\s|$)", line)), None)
    indent = "  "
    if start is None:
        head = text if not text or text.endswith("\n") else text + "\n"
        return head + "panels:\n" + "".join(f"{indent}- {f}\n" for f in files)
    end = start + 1
    while end < len(lines) and re.match(r"[ \t]+\S|-(\s|$)", lines[end]):
        item = re.match(r"([ \t]*)-", lines[end])
        if item and end == start + 1:
            indent = item.group(1)
        end += 1
    block = re.match(r"panels:\s*(#.*)?$", lines[start])
    head = lines[start] if block else "panels:\n"  # a flow list becomes a block list
    items = [f"{indent}- {f}\n" for f in files]
    return "".join([*lines[:start], head, *items, *lines[end:]])


@dataclass(frozen=True)
class WrittenPanels:
    """What ``write_generated_panels`` did: the files written, the hand-written ones it left
    alone, where it copied the hand-written files it replaced, the layout report, and one
    line per change to the ``panels`` list."""

    written: list[Path]
    refused: list[Path]
    backup_dir: Path | None
    report: LayoutReport
    notes: list[str]


def write_generated_panels(
    substation_file: Path,
    *,
    replace_hand_written: bool,
    backup: bool,
    folder: Path | None = None,
    store: "LibraryStore | None" = None,
) -> WrittenPanels:
    """Lay out ``substation_file`` and write its panel files (``bomgen layout``, ADR 0013).

    Hand-written files in the way are left alone unless ``replace_hand_written``; with
    ``backup`` they are first copied to ``panels/hand-written-<YYYYMMDD-HHMMSS>/``. Written
    to the substation's own ``panels/`` folder (``folder`` unset), the ``panels`` list is
    pointed at the written files and stale generated files are removed.
    Raises ``InputError`` or ``EngineError`` when the substation cannot be laid out.
    """
    result = layout_substation(load_substation(substation_file, store=store))
    target_folder = folder if folder is not None else substation_file.parent / "panels"
    targets = {target_folder / f"{panel.id}.yaml": panel for panel in result.panels}
    hand_written = [t for t in targets if t.exists() and not _is_generated(t)]
    if hand_written and not replace_hand_written:
        return WrittenPanels([], hand_written, None, result.report, [])
    backup_dir = None
    if hand_written and backup:
        backup_dir = target_folder / f"hand-written-{datetime.now():%Y%m%d-%H%M%S}"
        backup_dir.mkdir(parents=True)
        for target in hand_written:
            shutil.copy2(target, backup_dir / target.name)
    target_folder.mkdir(parents=True, exist_ok=True)
    for target, panel in targets.items():
        target.write_text(render_panel_yaml(panel), encoding="utf-8")
    notes = []
    if folder is None:
        notes = _relist_panels(substation_file, target_folder, list(targets))
    return WrittenPanels(list(targets), [], backup_dir, result.report, notes)


def _relist_panels(substation: Path, folder: Path, written: list[Path]) -> list[str]:
    """Point substation.yaml's ``panels:`` at the written files; drop stale generated ones."""
    notes: list[str] = []
    text = substation.read_text(encoding="utf-8")
    data = yaml.safe_load(text) or {}
    base = substation.parent
    files = [path.relative_to(base).as_posix() for path in written]
    new_text = reconcile_panels_list(text, files)
    if new_text != text:
        substation.write_text(new_text, encoding="utf-8")
        notes.append(f"updated the panels list in {substation}")
    kept = {path.resolve() for path in written}
    listed = {(base / entry).resolve() for entry in data.get("panels") or []}
    for path in sorted(listed | {p.resolve() for p in folder.glob("*.yaml")}):
        if path in kept or not path.exists():
            continue
        if _is_generated(path):
            path.unlink()
            notes.append(f"removed {path}: the layout no longer writes it")
        elif path in listed:
            notes.append(
                f"{path}: hand-written, no longer listed in panels (manual_panels keeps it)"
            )
    return notes


def _is_generated(path: Path) -> bool:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, yaml.YAMLError):
        return False
    return isinstance(data, dict) and data.get("generated") is True
