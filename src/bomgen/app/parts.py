"""The Parts page of one substation (plan M23; ``docs/ui/screens.md``, Parts).

One row per equipment entry, with the *base* library part's values next to the entry's
overrides (ADR 0024), the SFP speeds and media its ports use, and, on the time server row,
the loose material linked to it by part. Every value comes from the files and the engine;
the screen only shows it.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any, NamedTuple

from pydantic import ValidationError

from bomgen.app.loose import _records
from bomgen.app.substations import _library, resolve, substation_page
from bomgen.checks import design_basis_checks, duplicate_tag_checks, supply_checks
from bomgen.engine.errors import EngineError
from bomgen.engine.layout import (
    CABLE_MANAGED,
    DESK,
    PRIORITY,
    LayoutResult,
    layout_preview,
    runs,
)
from bomgen.engine.mcb import has_branch_mcb
from bomgen.engine.names import (
    CATEGORY_LABEL,
    ROLE_CATEGORY,
    ROLE_LABEL,
    category_of,
    label_of,
    numbered_labels,
    row_label,
    row_names,
)
from bomgen.engine.network import automatic_sfp, port_plan, unserved_links
from bomgen.engine.rules_text import sfp_rule, sfp_spare_rule, sfp_total_rule
from bomgen.engine.sizing import external_sides
from bomgen.engine.units import expand_devices
from bomgen.io import ied_csv
from bomgen.io.derived import effective_part_id
from bomgen.io.edit import EditError
from bomgen.io.errors import InputError
from bomgen.io.loader import LoadedSubstation
from bomgen.io.parts_edit import ROLE_IDS, SfpBasis, has_l2_link
from bomgen.io.references import NETWORK_DEVICES
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.device_db import DeviceRecord
from bomgen.library_store.store import LibraryStore
from bomgen.models.bom import BomLine, BomTable, Group
from bomgen.models.library import (
    Category,
    DeviceType,
    Library,
    Media,
    PortKind,
    PortSpeed,
    PurdueLevel,
    SupplyType,
)
from bomgen.models.output import Derived
from bomgen.models.panel import Panel
from bomgen.models.project import Project, VendorList
from bomgen.models.report import CheckStatus
from bomgen.models.substation import Equipment, EquipmentRole, Side, Substation

# the design §3 rows a new substation starts with, in order
DEFAULT_ROWS = (
    EquipmentRole.TIME_SERVER,
    EquipmentRole.L2_SWITCH,
    EquipmentRole.L1_SWITCH,
    EquipmentRole.OPERATOR_WS,
    EquipmentRole.ENGINEERING_WS,
    EquipmentRole.DA_SERVER,
    EquipmentRole.KVM,
    EquipmentRole.CONSOLE,
    EquipmentRole.ANNUNCIATOR,
)
# the categories "Add a device" offers after the roles (design §3, plus row; plan M91)
ADD_CATEGORIES = (
    Category.PATCH_PANEL,
    Category.FIREWALL,
    Category.NETWORK_SWITCH,
    Category.GATEWAY,
    Category.REDBOX,  # ADR 0038
    Category.MEDIA_CONVERTER,
    Category.RTAC,
    Category.IO_CHASSIS,
    Category.WORKSTATION,  # a computer with no role: its part's type code
    Category.MONITOR,  # APP-23: the console's screen and keyboard
    Category.PERIPHERAL,
)
VALUES = (
    "height_u",
    "unit_power_w",
    "supply_type",
    "voltage_v",
    "power_supplies",
    "inrush_a",
    "load_type",
)
SIZED = (EquipmentRole.L1_SWITCH, EquipmentRole.L2_SWITCH)
# "Add a device" offers each default row's role first (plan M91): the role gives a
# workstation its tag's type code and keeps an annunciator in loose material. Never a
# sized switch: the model takes exactly one of each.
ADD_ROLES = tuple(r for r in DEFAULT_ROWS if r not in SIZED)


# Add a device makes a row of this role for its category; "other" for the rest
ADD_ROLE = {
    Category.PATCH_PANEL: EquipmentRole.FOPP,
    Category.FIREWALL: EquipmentRole.FIREWALL,
    Category.NETWORK_SWITCH: EquipmentRole.EXT_SWITCH,
    Category.REDBOX: EquipmentRole.REDBOX,
    Category.MEDIA_CONVERTER: EquipmentRole.MEDIA_CONVERTER,
}
# the switch roles offer the switches of their Purdue level (the loader's L1 rule, plan M83)
ROLE_LEVEL = {
    EquipmentRole.L1_SWITCH: PurdueLevel.L1,
    EquipmentRole.L2_SWITCH: PurdueLevel.L2,
    EquipmentRole.EXT_SWITCH: PurdueLevel.EXT,
}


def _parts(library: Library) -> list[DeviceType]:
    """The library's own parts: derived parts are this design's, never a choice."""
    return [d for d in library.devices if d.derived_from is None]


def row_choices(
    library: Library, role: EquipmentRole, category: Category, current: str | None
) -> list[DeviceType]:
    """The parts a row of ``role`` offers (plan M83, Q74 (a)): its category, at the role's
    level for a switch; an alternative only of the current part's group; no obsolete part;
    and the current part always."""
    return [
        d
        for d in _parts(library)
        if d.part_id == current
        or (d.category is category and offer_refusal(library, role, current, d) is None)
    ]


def not_offered(
    library: Library, role: EquipmentRole, category: Category, current: str | None
) -> list[tuple[DeviceType, str]]:
    """The parts of ``category`` a row of ``role`` does not offer, each with its reason
    (plan N19: the picker's "Not offered for this row")."""
    return [
        (d, reason)
        for d in _parts(library)
        if d.category is category and (reason := offer_refusal(library, role, current, d))
    ]


def part_name(part: DeviceType) -> str:
    """A part as the screens name it: its make and model, else its id (Q82)."""
    return " ".join(x for x in (part.make, part.model) if x) or part.part_id


def _original(library: Library, part: DeviceType) -> DeviceType | None:
    """The part an alternative replaces: its group's untiered member."""
    if part.alt_group is None:
        return None
    return next((d for d in library.alt_group(part.alt_group) if d.tier is None), None)


def _obsolete(library: Library, part: DeviceType) -> str:
    successor = library.get(part.successor) if part.successor else None
    if successor is not None:
        return f"Obsolete. {part_name(successor)} replaces it."
    if part.successor:
        return f"Obsolete. {part.successor} replaces it."
    return "Obsolete. The library names no successor."


def offer_refusal(
    library: Library, role: EquipmentRole, current: str | None, part: DeviceType
) -> str | None:
    """Why a row of ``role`` holding ``current`` does not offer ``part`` of its category, in
    the picker's words; ``None`` when it does (plan M83; N19 gives each its reason)."""
    if part.part_id == current:
        return None
    level = ROLE_LEVEL.get(role)
    if level is not None and part.purdue_level is not level:
        what = (
            f"An {part.purdue_level.value} switch"
            if part.purdue_level
            else "A switch with no level"
        )
        return f"{what}. This row takes {level.value} switches."
    own = library.get(current) if current else None
    group = own.alt_group if own is not None else None
    if part.tier is not None and (group is None or part.alt_group != group):
        original = _original(library, part)
        of = part_name(original) if original is not None else "another part"
        return f"A {part.tier}-tier alternative to {of}, not to this row's part."
    if part.state == "obsolete":
        return _obsolete(library, part)
    return None


def offer_rule(
    library: Library, role: EquipmentRole, category: Category, current: str | None
) -> str:
    """What a row offers, for the picker's rule line: "L2 switches, and the alternatives of
    the row's part" (plan N19)."""
    level = ROLE_LEVEL.get(role)
    if level is not None:
        what = f"{level.value} switches"
    else:
        what = f"{CATEGORY_LABEL.get(category, label_of(role, category))} parts"
    own = library.get(current) if current else None
    if own is not None and own.alt_group is not None and len(library.alt_group(own.alt_group)) > 1:
        what += ", and the alternatives of the row's part"
    return what


_PLACEHOLDER = re.compile(r"\s*\{\w+\}")
_TIER = {"low": "Low", "mid": "Mid", "high": "High"}
_ASSUMED = {
    "unit_power_w": "power",
    "inrush_a": "inrush",
    "ports": "ports",
    "height_u": "mounting",
    "input_v_max": "input voltage",
}
_SEVERITY = {"bad": 0, "warn": 1, "info": 2, "plain": 3}
_MEDIA_WORD = {"MM": "multi-mode", "SM": "single-mode", "RJ45": "RJ45"}
# the M101 tags by what they state (data/library/build.py); a port count is typed, not a chip
_TAG_GROUPS = (
    (re.compile(r"(L1|L2|L3|EXT) switch"), "Level", None),
    (re.compile(r"\d+-port"), None, None),
    (re.compile(r"\S+ (SFP|MM|SM|RJ45)"), "Ports", None),
    (re.compile(r"\d+ V (DC|AC)"), "Supply", None),
    (re.compile(r"dual feed"), "Dual feed", "Dual feed"),
    (re.compile(r"-40 °C"), "Temperature", "Rated to \u221240 °C"),
    (re.compile(r"rack"), "Rack-mount", "Rack-mount"),
)


def _role(part: DeviceType) -> str:
    """What a part is for: a switch by its level, any other part by its category."""
    if part.category is Category.NETWORK_SWITCH and part.purdue_level is not None:
        return f"{part.purdue_level.value} switch"
    if part.category in CATEGORY_LABEL:
        return CATEGORY_LABEL[part.category]
    return (
        "SFP"
        if part.category is Category.SFP
        else part.category.value.replace("_", " ").capitalize()
    )


def _facts(part: DeviceType, original: DeviceType | None) -> list[str]:
    """What tells parts apart on the picker's second line, in order: an alternative's tier
    line, the supply, the power, the height and the first port group."""
    facts = []
    if part.tier is not None and original is not None:
        facts.append(f"{_TIER[part.tier]}-tier alternative to {part_name(original)}")
    if (supply := supply_text(part)) is not None:
        facts.append(supply)
        if part.unit_power_w is not None:
            facts.append(f"{part.unit_power_w:g} W")
    if part.height_u:
        facts.append(f"{part.height_u} U")
    elif part.height_u == 0 and part.supply_type is not None:
        facts.append("DIN rail")
    if part.ports:
        g = part.ports[0]
        kind = "SFP" if g.kind is PortKind.SFP_SLOT or g.media is None else g.media.value
        facts.append(f"{g.count} \u00d7 {g.speed.value} {kind}")
    return facts


def _chips(part: DeviceType) -> list[dict[str, str]]:
    """The part's tags, each with the group its chip sits in (plan N19, M140-10); the first
    tag names the category."""
    chips = []
    for i, tag in enumerate(part.tags):
        found = next(((g, label) for rx, g, label in _TAG_GROUPS if rx.fullmatch(tag)), None)
        if found is None and i == 0:
            found = ("Category", tag)
        if found is not None and found[0] is not None:
            chips.append({"group": found[0], "label": found[1] or tag})
    return chips


def _marks(
    part: DeviceType, grade: str | None, on_list: bool, obsolete: str
) -> list[dict[str, str]]:
    """What needs a person, worst first: the state, the vendor list, the assumed figures and
    the record's grade; a confirmed record and a released part show nothing (Q153 (2) (a))."""
    marks = []
    if part.state == "obsolete":
        marks.append({"kind": "bad", "text": "Obsolete", "title": obsolete})
    if not on_list:
        marks.append(
            {
                "kind": "warn",
                "text": "Not on the list",
                "title": "The project's vendor list does not allow this part. It still builds; "
                "Checks warns.",
            }
        )
    assumed = [(f, s.ref) for f, s in part.sources.items() if s.kind == "assumed"]
    if assumed:
        text = f"Assumed {_ASSUMED[assumed[0][0]]}" if len(assumed) == 1 else "Assumed figures"
        said = "; ".join(f"the {_ASSUMED[f]}: {ref}" for f, ref in assumed)
        marks.append({"kind": "warn", "text": text, "title": f"The library assumes {said}."})
    if part.state == "draft":
        marks.append({"kind": "warn", "text": "Draft", "title": "A draft, not yet reviewed."})
    if part.state == "reviewed":
        marks.append({"kind": "info", "text": "Reviewed", "title": "Reviewed, not yet released."})
    if grade in ("partial", "unverified"):
        marks.append(
            {
                "kind": "plain",
                "text": f"{grade.capitalize()} record",
                "title": f"The device database has a {grade} record for this part.",
            }
        )
    return sorted(marks, key=lambda m: _SEVERITY[m["kind"]])


def picker_option(
    part: DeviceType,
    *,
    grade: str | None,
    on_list: bool,
    original: DeviceType | None,
    obsolete: str = "Obsolete. The library names no successor.",
) -> dict[str, Any]:
    """What the part picker shows of a part (plan N19; docs/ui/screens.md "What the API
    returns for the picker"): ``grade`` is its device record's, ``on_list`` whether the
    vendor list allows it, ``original`` the part an alternative replaces, ``obsolete`` the
    sentence of an obsolete part. An alternative names the part it replaces (M83)."""
    total = sum(g.count for g in part.ports)
    replaced = original if part.tier is not None else None
    return {
        "part_id": part.part_id,
        "make": part.make,
        "model": part.model,
        "tags": part.tags,
        "supply": supply_text(part),  # plan M119: "125 V DC", "230 V AC"
        "unit_power_w": part.unit_power_w,
        "data_quality": grade,
        "on_list": on_list,
        "tier": part.tier,
        # two switches may share a make and model: the level tells them apart (Q82)
        "level": f"{part.purdue_level.value} switch"
        if part.category is Category.NETWORK_SWITCH and part.purdue_level is not None
        else None,
        "replaces": None
        if replaced is None
        else {"part_id": replaced.part_id, "make": replaced.make, "model": replaced.model},
        # plan N19: what the picker shows, searches and filters by
        "role": _role(part),
        "category": part.category.value,
        "ordering_code": part.ordering_code,
        "description": " ".join(_PLACEHOLDER.sub("", part.description_template).split()),
        "port_total": total if total and part.category is not Category.SFP else None,
        "state": part.state,
        "facts": _facts(part, replaced),
        "chips": _chips(part),
        "marks": _marks(part, grade, on_list, obsolete),
    }


def supply_marks(
    part: DeviceType | None, listed: list[dict[str, Any]]
) -> dict[str, list[dict[str, str]]]:
    """The listed parts whose supply differs from the row's ``part``, each with its mark
    (plan M119, Q136 (3) (a): the picker compares with the row's part)."""
    mine = supply_text(part) if part is not None else None
    if part is None or mine is None:
        return {}
    return {
        o["part_id"]: [
            {
                "kind": "warn",
                "text": f"{o['supply']} supply",
                "title": f"The row's part, {part_name(part)}, runs on {mine}; "
                f"this one on {o['supply']}.",
            }
        ]
        for o in listed
        if o["supply"] and o["supply"] != mine
    }


def picker_options(
    library: Library, records: Mapping[str, DeviceRecord], avl: VendorList | None
) -> dict[str, dict[str, Any]]:
    """Every own part of ``library`` as the picker shows it, by id, in the library's order;
    ``records`` give the data quality, ``avl`` the vendor list (plan M53)."""
    return {
        d.part_id: picker_option(
            d,
            grade=records[d.part_id].verified if d.part_id in records else None,
            on_list=avl is None or avl.allows(d.part_id, d.make),
            original=_original(library, d),
            obsolete=_obsolete(library, d),
        )
        for d in _parts(library)
    }


def supply_text(part: DeviceType) -> str | None:
    """A powered part's supply as the picker shows it (plan M119): "125 V DC", "230 V AC";
    ``None`` for a part with no supply."""
    if part.supply_type is None:
        return None
    kind = "DC" if part.supply_type is SupplyType.VDC else "AC"
    return f"{part.voltage_v} V {kind}" if part.voltage_v is not None else kind


_VOLTAGE_FIELDS = ("design_basis.dc_voltage_v", "design_basis.ac_voltage_v")


def supply_note(loaded: LoadedSubstation, entry: Equipment) -> dict[str, str] | None:
    """The row's "24 V DC supply" mark (plan Q178 (3) (a), M119): when Checks' supply
    check, or the design basis check of a stated voltage, finds the row's part (its derived
    part, with the row's overrides) off the station's supply; the sentence is the check's.
    The checks run on the part alone, as one BOM line of it, so the rule stays theirs."""
    part_id = effective_part_id(entry)
    part = loaded.library.get(part_id) if part_id else None
    if part is None or part_id is None:
        return None
    basis = loaded.substation.design_basis
    alone = BomTable(
        title=("", ""), lines=(BomLine(group=Group.B, description="", qty=1, part_id=part_id),)
    )
    found = supply_checks([alone], {part_id}, loaded.library, loaded.constants, basis)
    found += [
        i
        for i in design_basis_checks([part_id], loaded.library, basis)
        if i.status is not CheckStatus.PASS and i.values.get("field") in _VOLTAGE_FIELDS
    ]
    if not found:
        return None
    item = min(found, key=lambda i: i.status is not CheckStatus.FAIL)  # a failure first
    return {
        "kind": "bad" if item.status is CheckStatus.FAIL else "warn",
        "text": f"{supply_text(part)} supply",
        "title": item.message,
    }


def time_accessory_parts(library: Library, part_id: str) -> frozenset[str]:
    """The parts a time server row links to: its part's own loose items and the parts
    that share an alternative group with one of them (ADR 0017)."""
    part = library.get(part_id)
    if part is None:
        return frozenset()
    found: set[str] = set()
    for item in part.loose_items:
        found.add(item.part_id)
        own = library.get(item.part_id)
        if own is not None and own.alt_group is not None:
            found |= {d.part_id for d in library.alt_group(own.alt_group)}
    return frozenset(found)


BOM_TEXT = ("purpose", "tag", "tag_type", "first_nn", "hwio_points", "note")  # M59; note M71


class SfpRow(NamedTuple):
    """One BOM row of an entry, for one speed and media of its SFPs (plan M87)."""

    cabinet: str
    links: int
    spare: int  # the port plan's: a sized switch's automatic spare, else the written one
    units: int = 1  # the entry's units on the row: a written spare is per unit (ADR 0041)
    tag: str | None = None  # the row's tag, as the BOM prints it
    external: tuple[str, ...] = ()  # the external links among the links (plan M61)


SfpCounts = dict[tuple[str, str], list[SfpRow]]  # (speed, media) -> its BOM rows, panel order


def _typed_on(rows: list[SfpRow]) -> SfpRow:
    """The BOM row a typed SFP total is computed on: the one with the most links, the first
    of equals (plan M87), so the spare it implies leaves no row short of its links."""
    return max(rows, key=lambda r: r.links)


NOT_LOADED = (
    "The SFPs cannot be counted until the substation loads: fix the problems listed at the "
    "top of this page."
)


def _preview(loaded: LoadedSubstation | None) -> tuple[LayoutResult | None, str | None]:
    """The layout the page describes, or why the switch rows have no SFP rows (plan M86);
    neither for a blank substation, which has no switches to size yet (the model takes
    both or none, ADR 0013)."""
    if loaded is None:
        return None, NOT_LOADED
    if not loaded.substation.equipment:
        return None, None
    try:
        return layout_preview(loaded), None
    except EngineError as exc:
        return None, f"The SFPs cannot be counted while the layout fails: {str(exc).rstrip('.')}."


def _tag_info(
    loaded: LoadedSubstation, result: LayoutResult
) -> tuple[dict[str, list[str]], dict[str, str]]:
    """For each entry, the tags the layout generates, one per panel row, ignoring a tag the
    entry writes (the BOM text placeholders), and the duplicate-tag sentence of the first
    tag of its units another unit shares (plan M59)."""
    generated: dict[str, list[str]] = {}
    owners: dict[str, list[str]] = {}  # unit tag -> entry ids
    expanded = []
    fills = [f for f in result.fills if f.units]
    for panel, fill in zip(result.panels, fills, strict=True):
        rows = expand_devices(panel, loaded.library, tagging=loaded.tagging)
        expanded.append((panel, rows))
        devices = [d.model_copy(update={"tag": None}) for d in panel.devices]
        untagged = expand_devices(
            panel.model_copy(update={"devices": devices}), loaded.library, tagging=loaded.tagging
        )
        for run, row, auto in zip(runs(fill), rows, untagged, strict=True):
            entry = run[0].device
            if auto.tag is not None:
                generated.setdefault(entry, []).append(auto.tag)
            for tag in row.unit_tags:
                if tag is not None:
                    owners.setdefault(tag, []).append(entry)
    duplicates: dict[str, str] = {}
    for item in duplicate_tag_checks(expanded):
        for entry in owners.get(item.subject or "", []):
            duplicates.setdefault(entry, f"{item.subject}: {item.message}")
    return generated, duplicates


HAND_WRITTEN = (
    "These cabinets are hand-written: the BOM takes these SFPs from the port plans in the "
    "panel files, which name the library part, so an SFP choice made here does not reach "
    "it. Generate the panels on Panels to set them here, or change the panel files."
)
NOT_PLACED = "The hand-written panel files do not place this switch, so the BOM has no SFPs for it."


def _hand_written(loaded: LoadedSubstation) -> bool:
    """Whether a build uses the panel files as they are: panels are listed and none was
    generated, the case where ``engine/layout.with_layout`` leaves them alone (plan M87)."""
    listed = [p for p in loaded.panels if p.id not in loaded.manual_panel_ids]
    return bool(listed) and not any(p.generated for p in listed)


def _built_panels(loaded: LoadedSubstation, result: LayoutResult) -> tuple[Panel, ...]:
    """The panels a build of ``loaded`` uses, as ``with_layout`` gives them: the files when
    they are hand-written, else the layout's with the manual panels after them (before any
    panel is listed, the layout's: what Generate writes)."""
    if _hand_written(loaded):
        return loaded.panels
    manual = tuple(p for p in loaded.panels if p.id in loaded.manual_panel_ids)
    return (*result.panels, *manual)


def _own_links(entry: Equipment, pair: tuple[str, str]) -> int:
    """The links of ``pair`` in the entry's own port plan, per unit."""
    plan = entry.port_plan
    allocations = (*plan.uplinks_l3, *plan.uplinks, *plan.downlinks) if plan else ()
    return sum(a.count for a in allocations if (a.speed.value, a.media.value) == pair)


def _external(
    loaded: LoadedSubstation, entry: Equipment, side: Side, pair: tuple[str, str]
) -> tuple[str, ...]:
    """The names of the external links of ``pair`` landing on EXT switch ``entry``'s unit
    of ``side`` (plan M61); none on any other row."""
    if entry.role is not EquipmentRole.EXT_SWITCH:
        return ()
    return tuple(
        x.name
        for x in loaded.substation.network.external_links
        if x.lands_on == "ext"
        and (x.speed.value, x.media.value) == pair
        and (side is Side.NONE or side.value in external_sides(x))
    )


def _sfp_needs(loaded: LoadedSubstation, result: LayoutResult) -> dict[str, SfpCounts]:
    """The (speed, media) pairs of fibre each entry's ports use, with the links and spare
    of every BOM row that hosts it (plan M49), read from the panels the build uses, as the
    BOM reads them (plan M87); any row with fibre, not only a switch (ADR 0041). An L1 row
    with no part has those of the switch the sizing picked (plan M86); hand-written files
    place the library part. A generated panel gives an entry only the rows the layout made
    from it, so two rows of one part each count their own links (plan M96)."""
    hand = _hand_written(loaded)
    built = [
        (panel, expand_devices(panel, loaded.library, tagging=loaded.tagging))
        for panel in _built_panels(loaded, result)
    ]
    # the units of each row of the layout's panels, which come first unless hand-written
    fills = [] if hand else [f for f in result.fills if f.units]
    made = [runs(fill) for fill in fills]
    needs: dict[str, SfpCounts] = {}
    for entry in loaded.substation.equipment:
        if entry.part_id is None and entry.role is not EquipmentRole.L1_SWITCH:
            continue
        key = (
            result.plan.l1_part_id
            if entry.role is EquipmentRole.L1_SWITCH
            else effective_part_id(entry)
        )
        keys = {key, entry.part_id} if hand else {key}
        for n, (panel, rows) in enumerate(built):
            for i, row in enumerate(rows):
                units = made[n][i] if n < len(made) else None
                ours = units[0].device == entry.id if units else row.device.part_id in keys
                plan = port_plan(panel, row) if ours else None
                if plan is None:
                    continue
                counts: dict[tuple[str, str], tuple[int, int]] = {}
                for a in (*plan.uplinks_l3, *plan.uplinks, *plan.downlinks):
                    if a.media is not Media.RJ45:
                        links, spare = counts.get((a.speed.value, a.media.value), (0, 0))
                        counts[(a.speed.value, a.media.value)] = (links + a.count, spare + a.spare)
                side = units[0].side if units else Side.NONE
                found = needs.setdefault(entry.id, {})
                for pair, (links, spare) in counts.items():
                    # links past the row's own are the external links its unit carries (M61)
                    more = units and links > _own_links(entry, pair) * len(units)
                    external = _external(loaded, entry, side, pair) if more else ()
                    found.setdefault(pair, []).append(
                        SfpRow(
                            panel.cabinet_name,
                            links,
                            spare,
                            len(units) if units else row.instance.qty,
                            row.tag,
                            external,
                        )
                    )
    return needs


def sfp_basis(
    project_file: Path,
    substation_id: str,
    store: LibraryStore,
    index: int,
    speed: str,
    media: str,
) -> SfpBasis:
    """The BOM row of row ``index`` a typed ``speed`` ``media`` total is computed on, as its
    SFP row on the page counts it (plan M87, M88); an ``EditError`` says why there is none."""
    _substation, _lib, loaded, _project = _source(project_file, substation_id, store)
    result, reason = _preview(loaded)
    if loaded is None or result is None:
        raise EditError(reason or NOT_LOADED)
    if _hand_written(loaded):
        raise EditError(HAND_WRITTEN)
    rows = loaded.substation.equipment
    if not 0 <= index < len(rows):
        raise EditError(f"no equipment row {index + 1}")
    counts = _sfp_needs(loaded, result).get(rows[index].id, {}).get((speed, media))
    if counts is None:
        raise EditError(f"Equipment row {index + 1} has no {speed} {media} SFPs to count.")
    on = _typed_on(counts)
    sized = rows[index].role in SIZED
    host = None if sized else on.tag or row_label(rows[index], loaded.library)
    return SfpBasis(on.links, on.units, host, on.external)


def _sfp(
    entry: Equipment,
    speed: str,
    media: str,
    counts: list[SfpRow],
    candidates: list[str],
    pick: str | None,
    *,
    hand: bool = False,
) -> dict[str, Any]:
    """One SFP sub-row of a row with fibre: its part choice, the part the engine takes
    without one (``pick``, plan M86) and its quantity, computed on the BOM row a typed
    total is computed on, then on each BOM row (plan M87). On ``hand``-written panels the
    BOM takes none of the entry's choices, so neither does the row (plan M87). Off a sized
    switch nothing sizes a spare: the port plan's is the one written (ADR 0041 (ii))."""
    choices = () if hand else entry.sfp
    choice = next((c for c in choices if (c.speed.value, c.media.value) == (speed, media)), None)
    sized = entry.role in SIZED
    extra = choice.extra if choice is not None else 0

    def spares(row: SfpRow) -> tuple[int, int | None]:
        """The row's automatic spare, and the spare written over it, if any."""
        if choice is not None and choice.spare is not None:
            return (row.spare if sized else 0), choice.spare
        return (row.spare, None) if sized else (0, row.spare or None)

    def cabinet(row: SfpRow) -> dict[str, Any]:
        row_auto, written = spares(row)
        row_spare = row_auto if written is None else written
        return {
            "cabinet": row.cabinet,
            "tag": row.tag,
            "links": row.links,
            "auto_spare": row_auto,
            "spare": row_spare,
            "extra": extra,
            "quantity": row.links + row_spare + extra,
            "rule": sfp_rule(row.links, row_spare, extra),
        }

    typed_on = _typed_on(counts)
    on, used = typed_on.cabinet, typed_on.links
    auto, override = spares(typed_on)
    spare = auto if override is None else override
    l1 = entry.role is EquipmentRole.L1_SWITCH
    rule = sfp_spare_rule(auto, l1=l1)
    # M87, Q77 (a): the quantity is the value typed; it is stored as the spare it implies
    quantity = Derived[int](
        value=used + auto + extra,
        rule=sfp_total_rule(used, auto, extra, l1=l1),
        override=None if override is None else used + override + extra,
    )
    return {
        "speed": speed,
        "media": media,
        "choice": choice.part_id if choice is not None else None,
        "candidates": candidates,
        "auto": pick,
        "used": used,
        "spare": Derived[int](value=auto, rule=rule, override=override).model_dump(mode="json"),
        "extra": extra,
        "total": used + spare + extra,
        "quantity": quantity.model_dump(mode="json"),
        "rule": sfp_rule(used, spare, extra),
        "picker": {"rule": f"SFPs for {speed} {_MEDIA_WORD.get(media, media)}"},  # plan N19
        # M87: the BOM rows that carry these SFPs, each with what it prints; the typed total
        # is computed on ``on``, and the spare it implies goes on every row
        "on": on,
        "agree": len({(r.links, r.spare) for r in counts}) == 1,
        # M88: where the links come from, for the Links value's title
        "links_from": "From the switch sizing"
        if sized
        else "From the row's ports on the Ports tab of Panels"
        + (" and its external links" if typed_on.external else ""),
        "rows": [cabinet(r) for r in counts],
    }


def _serves(device: DeviceType, speed: str, media: str) -> bool:
    return device.category is Category.SFP and any(
        p.speed.value == speed and p.media is not None and p.media.value == media
        for p in device.ports
    )


def _effective(part: DeviceType | None, entry: Equipment) -> DeviceType | None:
    """``part`` with ``entry``'s overrides, the values its derived part has (ADR 0024)."""
    if part is None or entry.overrides is None:
        return part
    return part.model_copy(update=entry.overrides.values())


def offers_ab(role: EquipmentRole) -> bool:
    """Whether a row of ``role`` offers the A and B box (plan M90): never a sized switch,
    which the model needs redundant, nor an annunciator, one loose item of its qty."""
    return role not in SIZED and role is not EquipmentRole.ANNUNCIATOR


def _row(
    index: int,
    entry: Equipment,
    library: Library | None,
    needs: SfpCounts,
    loose: list[dict[str, Any]],
    host_panel: str | None,
    named: dict[str, dict[str, Any]],
    sized_part: DeviceType | None,
    sfp_reason: str | None,
    hand: bool = False,
) -> dict[str, Any]:
    """``named``: each library part as the picker names it; ``sized_part``: the switch the
    sizing picked for an L1 row with no part; ``sfp_reason``: why a switch row has no SFP
    rows (plan M86); ``hand``: the build uses hand-written panel files (plan M87). An SFP
    row names its parts by id; ``options["sfp"]`` names them."""
    part = library.get(entry.part_id) if library and entry.part_id else None
    category = category_of(entry.role, part)
    default = category in CABLE_MANAGED  # the layout's rule (ADR 0013, amended)
    host = part or sized_part  # the switch whose ports take the SFPs
    # M90: the layout racks no annunciator and gives a 0 U part no cable manager; the
    # engine takes the supply from the derived part; M94: nor a desk part
    racked = entry.role is not EquipmentRole.ANNUNCIATOR and category not in DESK
    effective = _effective(host, entry)
    zero_u = effective is not None and not effective.height_u
    supplied = _effective(part, entry)

    def auto(speed: str, media: str) -> str | None:
        if host is None or library is None:
            return None
        pick = automatic_sfp(host, PortSpeed(speed), Media(media), library)
        return pick.part_id if pick is not None else None

    sfp = [
        _sfp(
            entry,
            speed,
            media,
            needs[(speed, media)],
            [d.part_id for d in _parts(library) if _serves(d, speed, media)] if library else [],
            auto(speed, media),
            hand=hand,
        )
        for speed, media in sorted(needs)
    ]
    accessories = None
    if part is not None and part.category is Category.GPS_CLOCK and library is not None:
        linked = time_accessory_parts(library, part.part_id)
        accessories = {
            "library": [{"part_id": i.part_id, "qty": i.qty} for i in part.loose_items],
            "added": [x for x in loose if x["part_id"] in linked],
            "parts": sorted(linked),
            "host_panel": host_panel,
            "picker": {"rule": f"The accessories of {part_name(part)} and their alternatives"},
            # polish-v07 N11.34: each accessory as the picker names it, by its id
            "names": {
                i: named[i]
                for i in sorted(linked | {x.part_id for x in part.loose_items})
                if i in named
            },
        }
    return {
        "index": index,
        "id": entry.id,
        "role": entry.role.value,
        "label": label_of(entry.role, category),
        "category": category.value if category is not None else None,
        "part_id": entry.part_id,
        "known": part is not None or entry.part_id is None,
        "ordering_code": entry.ordering_code,
        "qty": entry.qty,
        "sized": entry.role in SIZED,
        "redundant": entry.redundant,
        "ab": offers_ab(entry.role),  # M90
        "network": category in NETWORK_DEVICES,
        "library": {k: getattr(part, k) for k in VALUES} if part is not None else None,
        # ADR 0037: the figures its part assumes, for the chip on the row
        "assumed": [
            {"field": name, "ref": source.ref}
            for name in ("unit_power_w", "inrush_a")
            if part is not None
            and (source := part.sources.get(name)) is not None
            and source.kind == "assumed"
        ],
        "overrides": entry.overrides.values() if entry.overrides is not None else {},
        "sfp": sfp,
        # M86, Q76 (a): the sized L1's SFP rows are read-only until its switch is pinned;
        # M87: on hand-written panels they are read-only, and pinning would change nothing
        "pin": named.get(sized_part.part_id) if sized_part is not None and not hand else None,
        "sfp_reason": None
        if entry.role not in SIZED
        else sfp_reason or (NOT_PLACED if hand and not needs else None),
        "sfp_hand": HAND_WRITTEN if hand and needs else None,  # M88: any row with fibre
        "bom_text": {k: getattr(entry, k) for k in BOM_TEXT} if racked else None,  # M59
        # M74: a common row may be steered to a panel; a redundant or one-side row follows its LAN
        "placement": {
            "panel_hint": entry.panel_hint,
            "steerable": not entry.redundant and entry.side is Side.NONE,
            "priority": entry.priority,  # M76: the row's rack stack order, or the category's
            "default_priority": PRIORITY.get(category, 4) if category is not None else 4,
        }
        if racked
        else None,
        # M31: the link to the L2 switch, on the rows that have one (M89)
        "link": None
        if not has_l2_link(entry, part)
        else {
            "l2_ports": entry.l2_ports,
            "l2_speed": entry.l2_speed.value,
            "l2_media": entry.l2_media.value,
            "no_sfp": library is not None and bool(unserved_links([entry], library)),  # M46
        },
        "serial_ports": (entry.port_plan.serial_ports if entry.port_plan else 0)
        if category is Category.RTAC
        else None,
        "accessories": accessories,
        # M90: a 0 U part shows only a choice written in the file; the BOM has none for it
        "cable_manager": {
            "on": entry.cable_manager if entry.cable_manager is not None else default,
            "default": default,
            "zero_u": zero_u,
        }
        if category in NETWORK_DEVICES and (not zero_u or entry.cable_manager is not None)
        else None,
        # M58: the alarm on its branch MCBs' trip, over the library's value
        "alarm": {
            "on": entry.alarm_on_branch_mcb
            if entry.alarm_on_branch_mcb is not None
            else supplied.alarm_on_branch_mcb,
            "default": supplied.alarm_on_branch_mcb,
        }
        if supplied is not None and racked and has_branch_mcb(supplied)
        else None,
    }


def _source(
    project_file: Path, substation_id: str, store: LibraryStore
) -> tuple[Substation | None, Library | None, LoadedSubstation | None, Project]:
    found = resolve(project_file, substation_id, store)
    loaded = found.source or found.loaded
    if loaded is not None:
        return loaded.substation, loaded.library, loaded, found.project
    try:
        substation: Substation | None = Substation.model_validate(read_yaml(found.file).data)
    except (InputError, ValidationError):
        substation = None
    return substation, _library(project_file, found.project, store), None, found.project


def parts_page(project_file: Path, substation_id: str, store: LibraryStore) -> dict[str, Any]:
    """The substation page plus ``parts``: the rows, the options per category and the
    default rows; ``parts`` is ``None`` when the substation file cannot be read."""
    page = substation_page(project_file, substation_id, store)
    substation, library, loaded, project = _source(project_file, substation_id, store)
    if substation is None:
        return page | {"parts": None}
    result, sfp_reason = _preview(loaded)
    needs = _sfp_needs(loaded, result) if loaded is not None and result is not None else {}
    hand = loaded is not None and result is not None and _hand_written(loaded)  # plan M87
    picked = library.get(result.plan.l1_part_id) if library and result else None
    tags, duplicates = _tag_info(loaded, result) if loaded and result else ({}, {})
    items = substation.loose_material.items if substation.loose_material else []
    # loose material starts with its host panel, so accessories can be added only then
    host = substation.loose_material.host_panel if substation.loose_material else None
    loose = [
        {"index": i, "part_id": x.part_id, "item": x.model_dump(mode="json", exclude_unset=True)}
        for i, x in enumerate(items)
        if x.part_id is not None
    ]
    own = _parts(library) if library is not None else []
    records = _records(project, store)  # the data quality the Device picker shows
    basis = substation.design_basis
    avl = project.vendor_list(basis.vendor_list) if basis is not None else None

    def on_list(part_id: str | None) -> bool:  # plan M53: off the list gets a warning chip
        part = library.get(part_id) if library is not None and part_id else None
        return avl is None or part is None or avl.allows(part.part_id, part.make)

    opts = picker_options(library, records, avl) if library is not None else {}

    def first(d: DeviceType) -> bool:  # the list's parts first
        return not opts[d.part_id]["on_list"]

    def offer(
        role: EquipmentRole, category: Category | None, current: str | None
    ) -> dict[str, Any]:
        """A row's ``choices`` (M83) and its ``picker``: the rule line, the parts it does
        not offer with their reasons, and the marks of the parts on that row (plan N19)."""
        if library is None or category is None:
            return {"choices": [], "picker": {"rule": "", "others": [], "marks": {}}}
        offered = sorted(row_choices(library, role, category, current), key=first)
        left = sorted(not_offered(library, role, category, current), key=lambda x: first(x[0]))
        found = [opts[d.part_id] for d in offered]
        listed = found + [opts[d.part_id] for d, _ in left]
        part = library.get(current) if current else None
        return {
            "choices": found,
            "picker": {
                "rule": offer_rule(library, role, category, current),
                "others": [{"part_id": d.part_id, "reason": reason} for d, reason in left],
                "marks": supply_marks(part, listed),
            },
        }

    def row_category(entry: Equipment) -> Category | None:
        return category_of(
            entry.role, library.get(entry.part_id) if library and entry.part_id else None
        )

    has_clock = any(row_category(e) is Category.GPS_CLOCK for e in substation.equipment)
    # SFP: the names of the parts the SFP rows offer (plan M86)
    categories = {*ROLE_CATEGORY.values(), *ADD_CATEGORIES, Category.ACCESSORY, Category.SFP}
    found = page | {
        "parts": {
            "rows": [
                _row(
                    i,
                    e,
                    library,
                    needs.get(e.id, {}),
                    loose,
                    host,
                    opts,
                    picked if e.role is EquipmentRole.L1_SWITCH and e.part_id is None else None,
                    sfp_reason,
                    hand,
                )
                | {"tags": tags.get(e.id, []), "duplicate": duplicates.get(e.id)}
                | {"on_list": on_list(e.part_id)}
                | {"supply_note": supply_note(loaded, e) if loaded is not None else None}
                | offer(e.role, row_category(e), e.part_id)  # M83, N19
                for i, e in enumerate(substation.equipment)
            ],
            # the whole category: the names of every part a row shows (plan N19)
            "options": {
                c.value: [opts[d.part_id] for d in sorted(own, key=first) if d.category is c]
                for c in sorted(categories)
            },
            "ieds": [ied_csv.shown(r) for r in substation.network.ied_schedule],  # M60
            "links": [x.model_dump(mode="json") for x in substation.network.external_links],
            "default_rows": [
                {
                    "role": r.value,
                    "label": ROLE_LABEL[r],
                    "category": ROLE_CATEGORY[r].value,
                    **offer(r, ROLE_CATEGORY[r], None),
                    "ab": offers_ab(r),  # M90
                }
                for r in DEFAULT_ROWS
            ],
            # M91: each role, then each category; "id" is the set-up card's for a role, else
            # None (the screen names the row by its part)
            "add_categories": [
                {
                    "category": ROLE_CATEGORY[r].value,
                    "label": ROLE_LABEL[r],
                    "role": r.value,
                    "id": ROLE_IDS[r],
                    **offer(r, ROLE_CATEGORY[r], None),
                    "ab": offers_ab(r),
                }
                for r in ADD_ROLES
                # one time server: its accessories are listed under its row
                if r is not EquipmentRole.TIME_SERVER or not has_clock
            ]
            + [
                {
                    "category": c.value,
                    "label": CATEGORY_LABEL[c],
                    "role": (role := ADD_ROLE.get(c, EquipmentRole.OTHER)).value,
                    "id": None,
                    **offer(role, c, None),
                    "ab": offers_ab(role),
                }
                for c in ADD_CATEGORIES
            ],
            "vendor_list": avl.name if avl is not None else None,
        }
    }
    numbered_labels(found["parts"]["rows"])
    return found


def picker_page(
    project_file: Path, substation_id: str, store: LibraryStore, *, as_ordered: bool = False
) -> dict[str, Any]:
    """Every own part of the substation's library as the part picker shows it, for the
    screens that pick from any part (plan N19: the panel editor, Panels, Loose material,
    Spares): ``{"library", "rule", "parts"}``; no parts when the library cannot be read.
    ``as_ordered`` adds ``ordered``, the rows' parts as ordered (plan M183)."""
    substation, library, loaded, project = _source(project_file, substation_id, store)
    basis = substation.design_basis if substation is not None else None
    avl = project.vendor_list(basis.vendor_list) if basis is not None else None
    records = _records(project, store)
    found = picker_options(library, records, avl) if library else {}
    page = {
        "library": {"name": project.library.name, "version": project.library.version},
        "rule": "Any library part",
        "parts": list(found.values()),
    }
    if not as_ordered:
        return page
    ordered = as_ordered_options(loaded, records, avl) if loaded is not None else []
    if ordered:
        page["rule"] = "The parts as ordered on Parts, and any library part"
    return page | {"ordered": ordered}


def as_ordered_options(
    loaded: LoadedSubstation, records: Mapping[str, DeviceRecord], avl: VendorList | None
) -> list[dict[str, Any]]:
    """Each row's derived part (ADR 0024) as the picker shows it, in the rows' order, with
    ``row``, the row's name as Parts gives it, and what the row changed first among its
    facts: its part number, then its overrides and SFP choices as one count (plan M183)."""
    library = loaded.library
    names = row_names(loaded.substation.equipment, library)
    found = []
    for entry in loaded.substation.equipment:
        part_id = effective_part_id(entry)
        part = library.get(part_id) if part_id else None
        base = library.get(part.derived_from) if part and part.derived_from else None
        if part is None or base is None:
            continue
        option = picker_option(
            part,
            grade=records[base.part_id].verified if base.part_id in records else None,
            on_list=avl is None or avl.allows(base.part_id, base.make),
            original=_original(library, base),
            obsolete=_obsolete(library, base),
        )
        changed = [f"Part number {entry.ordering_code}"] if entry.ordering_code else []
        count = len(entry.overrides.values()) if entry.overrides else 0
        if count := count + len(entry.sfp):
            changed.append(f"{count} override{'' if count == 1 else 's'}")
        found.append(option | {"row": names[entry.id], "facts": changed + option["facts"]})
    return found
