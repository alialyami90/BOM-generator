"""Step 15: the check report on a built substation (spec: Data model and generation
order, step 15; plan M7, Q3).

Checks SFPs against the hosts' slots, DC mains against ΣQ, each branch MCB's sizing
(plan Q35), the DC MCBs and DC-fed devices against the battery float voltage, fans
and natural
convection against the heat, DI capacity against the HWIO total, and the library
version a project recorded. The CLI
renders the report as text or JSON and exits non-zero when a check fails.
"""

import json
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import replace

from bomgen.engine.cables import suggest_cables
from bomgen.engine.names import row_names
from bomgen.engine.network import (
    COMMODITY_ROLES,
    commodity_counts,
    commodity_part,
    other_make_sfps,
    port_plan,
)
from bomgen.engine.overrides import override_checks
from bomgen.engine.units import DeviceRow, expand_devices
from bomgen.io.derived import derived_id
from bomgen.io.lifecycle import BASIS_FIELDS, FILLED_IN, AssumedBasis, assumed_design_basis
from bomgen.io.loader import LoadedSubstation
from bomgen.io.parts_edit import CATEGORY_LINKS
from bomgen.library_store.store import LibraryRef, library_mismatch
from bomgen.models.bom import BomTable, BuildResult, LooseTable, PanelBom, QtySum
from bomgen.models.calc import BranchMcb, DcMains, HeatResult, HousekeepingBranch
from bomgen.models.library import (
    DEFAULT_BRAND,
    CatalogueChoice,
    Category,
    DeviceType,
    Library,
    McbCatalogue,
    Media,
    PortKind,
    PortSpeed,
    PurdueLevel,
    SupplyType,
)
from bomgen.models.panel import Panel, Ventilation
from bomgen.models.project import DesignConstants, RegisterEntry, VendorList, merge_defaults
from bomgen.models.report import CheckItem, CheckReport, CheckStatus
from bomgen.models.substation import (
    AcceptedWarning,
    DesignBasis,
    Equipment,
    EquipmentRole,
    ExternalLink,
)

SPEED_ORDER = (PortSpeed.M10, PortSpeed.M100, PortSpeed.G1, PortSpeed.G10)


def check_report(loaded: LoadedSubstation, result: BuildResult) -> CheckReport:
    """Every engine check of one built substation, panel by panel."""
    items: list[CheckItem] = []
    expanded = [
        (panel, expand_devices(panel, loaded.library, tagging=loaded.tagging))
        for panel in loaded.panels
    ]
    for panel, rows in expanded:
        items += sfp_slot_checks(panel, rows)
        items += sfp_make_checks(panel, rows, loaded.library)  # plan M121
    items += commodity_role_checks(expanded, loaded.library)  # N14
    items += duplicate_tag_checks(expanded)
    items += untagged_device_checks(expanded)
    names = {panel.id: panel.cabinet_name for panel in loaded.panels}
    items += dc_main_checks(result.mains, result.branch_mcbs, names)
    items += ac_main_checks(
        result.panels, result.housekeeping, loaded.library.catalogues.mcb, names
    )
    items += branch_mcb_checks(result.branch_mcbs)
    tables: list[BomTable] = [*result.panels, *([result.loose] if result.loose else [])]
    items += dc_float_checks(tables, result.mains, loaded.library, loaded.constants)
    items += supply_checks(  # plan M119: with or without a design basis
        tables,
        picked_parts(loaded),
        loaded.library,
        loaded.constants,
        loaded.substation.design_basis,
    )
    if result.heat is not None:
        items += ventilation_checks(result.heat, names)
    di = di_capacity_check(result.panels, loaded.library, loaded.panels)
    if di is not None:
        items.append(di)
    items += part_number_checks(loaded.substation.equipment, loaded.library)
    items += part_source_checks(loaded.substation.equipment, loaded.library)
    items += l2_link_checks(loaded.substation.equipment, loaded.library)
    items += external_link_checks(
        loaded.substation.network.external_links, loaded.substation.equipment
    )
    items += external_ac_checks(result.loose, loaded.library)
    items += sfp_choice_checks(loaded.substation.equipment, expanded)  # ADR 0041
    items += fibre_core_checks(loaded, expanded)  # plan N20
    items += document_number_checks(loaded.documents)
    on_bom = bom_parts(tables)
    items += part_state_checks(on_bom, loaded.library)
    basis = loaded.substation.design_basis
    items += design_basis_checks(picked_parts(loaded), loaded.library, basis)
    if basis is not None:  # plan N8: the values the app filled in for a new substation
        items += assumed_basis_checks(assumed_design_basis(loaded.file))
    avl = loaded.project.vendor_list(basis.vendor_list) if basis is not None else None
    if avl is not None:
        choice = merge_defaults(
            loaded.project.defaults.catalogue_choice, loaded.substation.catalogue_choice
        )
        items += vendor_list_checks(on_bom, choice, loaded.library, avl)
    items += override_checks(loaded, result)
    items = [  # polish-v07 N11.10: the screens name the panel
        i.model_copy(update={"panel_name": names.get(i.panel_id)}) if i.panel_id else i
        for i in items
    ]
    items = _subject_names(items, loaded.substation.equipment, loaded.library)
    report = CheckReport(items=tuple(items))
    checks = loaded.substation.checks
    return apply_acceptances(report, checks.accepted) if checks else report


# The checks whose subject is a key, and what the screens print for it (ADR 0045). The key
# stays: an acceptance and an override's reason are stored under it.
ROW_SUBJECTS = frozenset({"part_number", "part_source", "l2_link", "sfp_choice"})
PART_SUBJECTS = frozenset(
    {
        "untagged_device",
        "dc_float",
        "external_ac",
        "part_state",
        "design_basis",
        "vendor_list",
        "sfp_slots",  # a row with no tag
    }
)


def _subject_names(
    items: Sequence[CheckItem], equipment: Sequence[Equipment], library: Library
) -> list[CheckItem]:
    """``items`` with a ``subject_name`` where the subject is a Parts row's id (the row's name
    on Parts, then its part) or a part id (its make and model)."""
    rows = row_names(equipment, library)
    parts = {e.id: library.get(e.part_id) if e.part_id else None for e in equipment}
    named = []
    for item in items:
        name = None
        if item.subject_name is None and item.subject is not None:
            if item.check in ROW_SUBJECTS and item.subject in rows:
                part = parts[item.subject]
                name = ", ".join(x for x in (rows[item.subject], part and _part_name(part)) if x)
            elif item.check in PART_SUBJECTS and (found := library.get(item.subject)) is not None:
                name = _part_name(found)
        named.append(item.model_copy(update={"subject_name": name}) if name else item)
    return named


def _matches(item: CheckItem, accepted: AcceptedWarning) -> bool:
    return (accepted.check, accepted.panel_id, accepted.subject) == (
        item.check,
        item.panel_id,
        item.subject,
    )


def apply_acceptances(report: CheckReport, accepted: Sequence[AcceptedWarning]) -> CheckReport:
    """Each warning an acceptance matches carries its reason (ADR 0036); failures never."""
    items = []
    for item in report.items:
        found = next((a for a in accepted if _matches(item, a)), None)
        if item.status is CheckStatus.WARN and found is not None:
            item = item.model_copy(update={"accepted": found.reason})
        items.append(item)
    return CheckReport(items=tuple(items))


def unused_acceptances(
    report: CheckReport, accepted: Sequence[AcceptedWarning]
) -> list[AcceptedWarning]:
    """Acceptances no warning in ``report`` matches any more, kept until removed."""
    warnings = [i for i in report.items if i.status is CheckStatus.WARN]
    return [a for a in accepted if not any(_matches(i, a) for i in warnings)]


def sfp_slot_checks(panel: Panel, rows: Sequence[DeviceRow]) -> list[CheckItem]:
    """The SFPs a port plan fits (spares excluded) against the host's SFP slots; an SFP
    fits a slot of its speed or faster."""
    items = []
    for row in rows:
        plan = port_plan(panel, row)
        if plan is None:
            continue
        needed: Counter[PortSpeed] = Counter()
        for allocation in (*plan.uplinks_l3, *plan.uplinks, *plan.downlinks):
            if allocation.media is not Media.RJ45:
                needed[allocation.speed] += allocation.count
        if not needed:
            continue
        subject = row.tag or row.device.part_id
        sfps = sum(needed.values())
        if not row.device.ports:
            items.append(
                CheckItem(
                    check="sfp_slots",
                    status=CheckStatus.WARN,
                    panel_id=panel.id,
                    subject=subject,
                    message=f"{sfps} SFPs; the library lists no ports for "
                    f"{_part_name(row.device)}, so the slots cannot be checked",
                    values={"sfps": sfps},
                )
            )
            continue
        slots: Counter[PortSpeed] = Counter()
        for group in row.device.ports:
            if group.kind is PortKind.SFP_SLOT:
                slots[group.speed] += group.count * row.instance.qty
        short = _short_speeds(needed, slots)
        total_slots = sum(slots.values())
        message = f"{sfps} SFPs in {total_slots} SFP slots"
        values: dict[str, int | float | str] = {"sfps": sfps, "slots": total_slots}
        status = CheckStatus.FAIL if short else CheckStatus.PASS
        if short:
            message += f"; too few slots for the {', '.join(s.value for s in short)} SFPs"
        # extra SFPs (plan M49) warn, never fail, when the free slots can't take them
        extra: Counter[PortSpeed] = Counter()
        for choice in row.device.sfp_choice:
            if choice.extra and choice.media is not Media.RJ45:
                extra[choice.speed] += choice.extra
        if extra:
            values["extra"] = sum(extra.values())
            over = _short_speeds(needed + extra, slots)
            if over and not short:
                status = CheckStatus.WARN
                message += (
                    f"; the {values['extra']} extra SFPs need more "
                    f"{', '.join(s.value for s in over)} slots than are free"
                )
        items.append(
            CheckItem(
                check="sfp_slots",
                status=status,
                panel_id=panel.id,
                subject=subject,
                message=message,
                values=values,
            )
        )
    return items


def sfp_make_checks(panel: Panel, rows: Sequence[DeviceRow], library: Library) -> list[CheckItem]:
    """A warning per row and speed and media whose automatic SFP is of another make than
    the row's part (plan M121): the library has no SFP of the row's make for them."""
    items = []
    for row in rows:
        host = _part_name(row.device)
        for speed, media, part in other_make_sfps(panel, row, library):
            ports = f"{speed.value} {media.value}"
            message = (
                f"{host} takes {_part_name(part)} SFPs for its {ports} ports, as the library "
                f"has no {row.device.make} SFP for {ports}. Choose an SFP for this row on "
                "Parts, or add one of that make to the library"
            )
            items.append(
                CheckItem(
                    check="sfp_make",
                    status=CheckStatus.WARN,
                    panel_id=panel.id,
                    subject=row.tag or host,
                    message=f"{row.tag}: {message}" if row.tag else message,
                    values={"speed": speed.value, "media": media.value, "sfp": part.part_id},
                )
            )
    return items


def commodity_role_checks(
    expanded: Sequence[tuple[Panel, Sequence[DeviceRow]]], library: Library
) -> list[CheckItem]:
    """A warning per cable manager or serial cable role the library's housekeeping catalogue
    leaves unset while the BOM takes the part (N14): the library's first part of the
    category is taken, so the file's order chooses it."""
    taken = {c for panel, rows in expanded for c, n in commodity_counts(panel, rows).items() if n}
    items = []
    for category in COMMODITY_ROLES:
        named = getattr(library.catalogues.housekeeping, category.value) is not None
        part = commodity_part(library, category)
        if named or category not in taken or part is None:  # no part: the build stops on it
            continue
        words = category.value.replace("_", " ")
        items.append(
            CheckItem(
                check="commodity_role",
                status=CheckStatus.WARN,
                subject=words,
                label=f"{words.capitalize()} named in the library",
                message=(
                    f"The library's housekeeping catalogue names no {words}, so the BOM takes "
                    f"{_part_name(part)}, the first {words} in the library file. Name the "
                    f"{words} under {_app_path('Library', 'Catalogues', 'Housekeeping')}."
                ),
                values={"role": category.value, "part": part.part_id},
            )
        )
    return items


def duplicate_tag_checks(
    panels: Iterable[tuple[Panel, Sequence[DeviceRow]]],
) -> list[CheckItem]:
    """A failure per tag that two device units share (ADR 0030). Units of parts with no
    type code carry a label, such as "Keyboard & Mouse", not a device tag."""
    owners: dict[str, list[Panel]] = {}
    for panel, rows in panels:
        for row in rows:
            if row.instance.tag_type is None and row.device.tag_type is None:
                continue
            for tag in row.unit_tags:
                if tag is not None:
                    owners.setdefault(tag, []).append(panel)
    return [
        CheckItem(
            check="duplicate_tag",
            status=CheckStatus.FAIL,
            panel_id=found[0].id,
            subject=tag,
            message=f"{len(found)} device units share this tag "
            f"({', '.join(dict.fromkeys(p.cabinet_name for p in found))}): give each its own.",
        )
        for tag, found in owners.items()
        if len(found) > 1
    ]


# Device categories whose units carry a device tag (spec: Tag naming conventions; ADR 0030).
TAGGED_CATEGORIES = frozenset(
    {
        Category.NETWORK_SWITCH,
        Category.FIREWALL,
        Category.GATEWAY,
        Category.PATCH_PANEL,
        Category.GPS_CLOCK,
        Category.RTAC,
        Category.IO_CHASSIS,
        Category.WORKSTATION,
        Category.REDBOX,
        Category.MEDIA_CONVERTER,
    }
)


def untagged_device_checks(
    panels: Iterable[tuple[Panel, Sequence[DeviceRow]]],
) -> list[CheckItem]:
    """A warning per part, per panel, of a tagged category whose rows print no tag (M45):
    duplicate_tag cannot see them, and they get no nameplate."""
    items: dict[tuple[str, str], CheckItem] = {}
    for panel, rows in panels:
        for row in rows:
            if row.device.category in TAGGED_CATEGORIES and row.tag is None:
                items.setdefault(
                    (panel.id, row.device.part_id),
                    CheckItem(
                        check="untagged_device",
                        status=CheckStatus.WARN,
                        panel_id=panel.id,
                        subject=row.device.part_id,
                        message=f"{_part_name(row.device)} prints with no device tag, so it "
                        "gets no nameplate and its MCB is named by its model. Set its Tag type "
                        "and Purdue level in the Library.",
                    ),
                )
    return list(items.values())


def _short_speeds(needed: Counter[PortSpeed], slots: Counter[PortSpeed]) -> list[PortSpeed]:
    """Speeds s whose SFPs at s or faster outnumber the slots at s or faster."""
    short = []
    for index, speed in enumerate(SPEED_ORDER):
        if not needed[speed]:
            continue
        faster = SPEED_ORDER[index:]
        if sum(needed[s] for s in faster) > sum(slots[s] for s in faster):
            short.append(speed)
    return short


def dc_main_checks(
    mains: Iterable[DcMains],
    branches: Sequence[BranchMcb] = (),
    names: Mapping[str, str] | None = None,
) -> list[CheckItem]:
    """Q1/Q2 against ΣQ; an override that differs from the rule is a warning (Q3); a
    further warning when the main is not above its largest branch (plan Q110)."""
    items = []
    for main in mains:
        if not main.rating_a:
            continue
        current = main.design_current_a
        message = f"Q1/Q2 {main.rating_a} A for ΣQ {current:.2f} A"
        status = CheckStatus.PASS
        if main.rating_a < current:
            status = CheckStatus.FAIL
            message += "; the main is below the design current"
        elif main.rating_a != main.rule_rating_a:
            status = CheckStatus.WARN
            message = (
                f"The main MCB is set to {main.rating_a} A, but the rule gives "
                f"{main.rule_rating_a} A for \u03a3Q {current:.2f} A. Remove the override, or "
                "accept it with a reason."
            )
        items.append(
            CheckItem(
                check="dc_main",
                status=status,
                panel_id=main.panel_id,
                message=message,
                values={
                    "design_current_a": round(current, 3),
                    "rating_a": main.rating_a,
                    "rule_rating_a": main.rule_rating_a,
                },
            )
        )
        under = [b for b in branches if b.panel_id == main.panel_id and _is_dc(b)]
        largest = max(under, key=lambda b: b.rating_a, default=None)
        if largest is None or largest.rating_a < main.rating_a:
            continue
        prefix = largest.tag.split("-")[0]
        items.append(
            _not_above(
                "dc_main",
                main.panel_id,
                f"{(names or {}).get(main.panel_id, main.panel_id)}: the main MCBs {prefix}-Q1 "
                f"and {prefix}-Q2 ({main.rating_a} A) are not above",
                main.rating_a,
                under,
                "the whole feed. Raise the main with Main MCB on the Options tab, or lower "
                "the branch.",
            )
        )
    return items


def _is_dc(branch: BranchMcb) -> bool:
    """A Q1.n, Q2.n or QCOD-n; an AC unit's C-n is under CINC."""
    return branch.tag.split("-", 1)[1].startswith("Q")


def _not_above(
    check: str,
    panel_id: str,
    main: str,
    main_a: int,
    branches: Sequence[BranchMcb | HousekeepingBranch],
    advice: str,
) -> CheckItem:
    """A warning that a main is not above its largest branches (plan Q110), named."""
    largest = max(b.rating_a for b in branches)
    named = [b for b in branches if b.rating_a == largest]
    return CheckItem(
        check=check,
        status=CheckStatus.WARN,
        panel_id=panel_id,
        subject=named[0].tag,
        message=f"{main} {' and '.join(f'{b.tag} ({b.load})' for b in named)} ({largest} A), "
        f"so a fault on that branch can trip {advice}",
        values={"rating_a": main_a, "branch_a": largest},
    )


HOUSEKEEPING_LABELS = {  # the panel editor's labels for housekeeping.branch_ratings
    "lamp": "Lamp breaker",
    "fan": "Fan and thermostat breaker",
    "thermostat": "Thermostat breaker",
    "heater": "Heater breaker",
}


def ac_main_checks(
    tables: Iterable[PanelBom],
    housekeeping: Iterable[HousekeepingBranch],
    mcb: McbCatalogue,
    names: Mapping[str, str] | None = None,
) -> list[CheckItem]:
    """A warning per panel whose CINC is not above its largest housekeeping branch (plan
    Q110): the rule raises CINC above the socket and the AC units, not above the
    housekeeping branches, so a typed rating or a part's watts can reach it."""
    ratings = {mcb.code_for(rating): rating for rating in mcb.ratings_a}
    branches = list(housekeeping)
    items = []
    for table in tables:
        cinc = next((line for line in table.lines if line.tag and line.tag.endswith("-CINC")), None)
        under = [b for b in branches if b.panel_id == table.panel_id]
        if cinc is None or cinc.ordering_code is None or not under:
            continue
        cinc_a = ratings[cinc.ordering_code]
        largest = max(under, key=lambda b: b.rating_a)
        if largest.rating_a < cinc_a:
            continue
        items.append(
            _not_above(
                "ac_main",
                table.panel_id,
                f"{(names or {}).get(table.panel_id, table.panel_id)}: the incoming AC MCB "
                f"{cinc.tag} ({cinc_a} A) is not above",
                cinc_a,
                under,
                f"the whole AC supply. Lower the branch with {HOUSEKEEPING_LABELS[largest.key]} "
                "under Cabinet housekeeping.",
            )
        )
    return items


def branch_mcb_checks(branches: Iterable[BranchMcb]) -> list[CheckItem]:
    """Each branch MCB with the needs behind its rating (plan Q35, ADR 0019); a warning
    when the inrush could not be checked or the library's old floor asks for more."""
    items = []
    for branch in branches:
        status = CheckStatus.PASS
        needs = [f"it runs at {branch.running_a:.2f} A"]
        if branch.inrush_a is not None and not branch.inrush_counted:
            needs.append(
                f"its inrush of {branch.inrush_a:g} A for {branch.inrush_ms:g} ms is too short "
                "to trip"
            )
        elif branch.inrush_a is not None:
            if branch.trip_multiple is None or branch.inrush_need_a is None:
                status = CheckStatus.WARN
                needs.append(
                    f"its inrush is {branch.inrush_a:g} A, but the MCB catalogue has no trip curve"
                )
            else:
                needs.append(
                    f"its inrush of {branch.inrush_a:g} A needs {branch.inrush_need_a:.2f} A "
                    f"({branch.inrush_a:g} A / {branch.trip_multiple:g})"
                )
        needs.append(f"the smallest branch MCB is {branch.floor_a} A")
        label = _branch_label(branch)
        load = "" if label else f" for {branch.load}"  # the label names the load
        message = (
            f"{branch.rating_a} A{load}: {_and(needs)}. "
            f"Set by {_and([SET_BY[condition] for condition in branch.set_by])}."
        )
        if branch.library_min_a is not None and branch.library_min_a > branch.rating_a:
            status = CheckStatus.WARN
            message += (
                f" The library's minimum branch MCB ({branch.library_min_a} A) is no longer used."
            )
        values: dict[str, int | float | str] = {
            "rating_a": branch.rating_a,
            "running_a": round(branch.running_a, 3),
        }
        for key in ("inrush_a", "inrush_ms", "trip_multiple", "inrush_need_a"):
            value = getattr(branch, key)
            if value is not None:
                values[key] = round(value, 3)
        values |= {"floor_a": branch.floor_a, "set_by": ",".join(branch.set_by)}
        items.append(
            CheckItem(
                check="branch_mcb",
                status=status,
                panel_id=branch.panel_id,
                subject=branch.tag,
                message=message,
                values=values,
                label=label,
            )
        )
    return items


# What sets a branch MCB's rating, in words (ADR 0019).
SET_BY = {
    "running": "the running current",
    "inrush": "the inrush",
    "floor": "the smallest branch MCB",
}


def _branch_label(branch: BranchMcb) -> str | None:
    """The breaker's own tag, then its load by make and model, the supply and the unit's tag
    (polish-v07 N11.2); None when the engine gave no make and model. The breaker's tag is in
    it because a screen that prints a label does not print the subject as well."""
    if branch.make_model is None:
        return None
    supply = f"power supply {branch.feed} of " if branch.feed else ""
    unit = f" ({branch.unit_tag})" if branch.unit_tag else ""
    return f"Branch MCB {branch.tag} for {supply}{branch.make_model}{unit}"


def dc_float_checks(
    tables: Sequence[BomTable],
    mains: Iterable[DcMains],
    library: Library,
    constants: DesignConstants,
) -> list[CheckItem]:
    """The DC MCB set's rating (ADR 0023), once, when any panel has DC feeds, and each DC-fed
    device type's highest input voltage, where the library gives one, against the
    battery float voltage."""
    float_v = constants.dc_float_v
    items = []
    if any(main.rating_a for main in mains):
        mcb = library.catalogues.dc_mcb
        if mcb.dc_rating_v is None:
            status = CheckStatus.WARN
            message = (
                f"{mcb.make} {mcb.family}: the catalogue gives no DC voltage rating, so the "
                f"DC MCBs cannot be checked against the {float_v:g} V float"
            )
        else:
            status = CheckStatus.PASS if mcb.dc_rating_v >= float_v else CheckStatus.WARN
            message = (
                f"{mcb.make} {mcb.family} rated {mcb.dc_rating_v:g} V DC for the "
                f"{float_v:g} V float"
            )
        values: dict[str, int | float | str] = {"dc_float_v": float_v}
        if mcb.dc_rating_v is not None:
            values = {"dc_rating_v": mcb.dc_rating_v, **values}
        items.append(
            CheckItem(
                check="dc_float",
                status=status,
                subject=mcb.family,
                subject_name=f"{mcb.make} {mcb.family}",
                message=message,
                values=values,
            )
        )
    seen: set[str] = set()
    for table in tables:
        for line in table.lines:
            device = library.get(line.part_id) if line.part_id else None
            if device is None or device.part_id in seen or device.input_v_max is None:
                continue
            if device.supply_type is not SupplyType.VDC:
                continue
            seen.add(device.part_id)
            ok = device.input_v_max >= float_v
            items.append(
                CheckItem(
                    check="dc_float",
                    status=CheckStatus.PASS if ok else CheckStatus.WARN,
                    subject=device.part_id,
                    message=f"input up to {device.input_v_max:g} V DC for the {float_v:g} V float",
                    values={"input_v_max": device.input_v_max, "dc_float_v": float_v},
                )
            )
    return items


def supply_checks(
    tables: Sequence[BomTable],
    part_ids: Iterable[str],
    library: Library,
    constants: DesignConstants,
    basis: DesignBasis | None,
) -> list[CheckItem]:
    """A warning per BOM row of a picked, station-fed part whose supply does not take the
    station's (plan M119, D3 (a)): by its input range, else its ``voltage_v``, against the
    effective DC or AC voltage, with or without a design basis. A voltage the design basis
    states is left to :func:`design_basis_checks` where that check compares it (ADR 0031)."""
    picked = set(part_ids)
    items = []
    for table in tables:
        panel_id = table.panel_id if isinstance(table, PanelBom) else None
        for line in table.lines:
            part = library.get(line.part_id) if line.part_id in picked else None
            if part is None or part.excluded_from_power or part.supply_type is None:
                continue
            dc = part.supply_type is SupplyType.VDC
            kind, station = ("DC", constants.dc_voltage_v) if dc else ("AC", constants.ac_voltage_v)
            low, high = part.input_v_min, part.input_v_max
            ranged = low is not None or high is not None
            stated = basis is not None and (basis.dc_voltage_v if dc else basis.ac_voltage_v)
            if stated and (ranged if dc else part.voltage_v is not None):
                continue
            if ranged:
                if (low is None or low <= station) and (high is None or station <= high):
                    continue
                rated = (
                    f"is rated {low or 0:g} to {high:g}"
                    if high is not None
                    else f"is rated from {low:g}"
                )
            elif part.voltage_v is None or part.voltage_v == station:
                continue
            else:
                rated = f"takes {part.voltage_v}"
            name = " ".join(x for x in (part.make, part.model) if x) or part.part_id
            message = f"{name} {rated} V {kind}; the station supply is {station:g} V {kind}"
            items.append(
                CheckItem(
                    check="supply",
                    status=CheckStatus.WARN,
                    panel_id=panel_id,
                    subject=line.tag or name,
                    message=f"{line.tag}: {message}" if line.tag else message,
                    values={"station_v": station},
                )
            )
    return items


def ventilation_checks(heat: HeatResult, names: Mapping[str, str] | None = None) -> list[CheckItem]:
    """Fans against the required airflow, or the natural rise against TMax - TInt, as
    the cabinet was built; then the line-up of the fan-ventilated cabinets, each by its
    name in ``names``."""
    items = []
    for cabinet in heat.cabinets:
        if cabinet.ventilation is Ventilation.FORCED:
            forced = cabinet.forced
            items.append(
                CheckItem(
                    check="airflow",
                    status=_status(forced.passes),
                    panel_id=cabinet.panel_id,
                    message=f"fans {forced.fan_m3h:.0f} m³/h for {forced.required_m3h:.1f} "
                    "m³/h required",
                    values={
                        "required_m3h": round(forced.required_m3h, 1),
                        "fan_m3h": forced.fan_m3h,
                    },
                )
            )
        else:
            natural = cabinet.natural
            items.append(
                CheckItem(
                    check="natural_convection",
                    status=_status(natural.passes),
                    panel_id=cabinet.panel_id,
                    message=f"ΔT {natural.delta_t_c:.2f} °C, limit {natural.limit_c:.0f} °C",
                    values={
                        "delta_t_c": round(natural.delta_t_c, 2),
                        "limit_c": natural.limit_c,
                    },
                )
            )
    line_up = heat.line_up
    if line_up is not None:
        items.append(
            CheckItem(
                check="line_up",
                status=_status(line_up.passes),
                message=f"{', '.join((names or {}).get(p, p) for p in line_up.panel_ids)}: "
                f"fans {line_up.fan_m3h:.0f} m³/h for "
                f"{line_up.required_m3h:.1f} m³/h required",
                values={
                    "required_m3h": round(line_up.required_m3h, 1),
                    "fan_m3h": line_up.fan_m3h,
                },
            )
        )
    return items


def di_capacity_check(
    panels: Sequence[PanelBom], library: Library, sources: Sequence[Panel]
) -> CheckItem | None:
    """The hardwired DIs of every row and kit child against the substation's HWIO
    total; None when there is neither. A shortfall counts the modules of the first DI
    module in BOM order and says where to add them (plan M128, D10 (a))."""
    hwio = sum(line.hwio for panel in panels for line in panel.lines)
    inputs = 0
    first: tuple[str, str | None, DeviceType] | None = None  # panel, chassis tag, module
    for panel in panels:
        for line in panel.lines:
            device = library.get(line.part_id) if line.part_id else None
            qty = line.qty.value if isinstance(line.qty, QtySum) else line.qty
            units = qty if isinstance(qty, int) else 1
            if device is not None and device.di_inputs and units:
                inputs += device.di_inputs * units
                if first is None:
                    chassis = panel.lines[line.parent].tag if line.parent is not None else None
                    first = (panel.panel_id, chassis, device)
    if not hwio and not inputs:
        return None
    by_id = {source.id: source for source in sources}
    message = f"{inputs} DIs for {hwio} HWIO points"
    values: dict[str, int | float | str] = {"di_inputs": inputs, "hwio": hwio}
    if first is None:
        status = CheckStatus.WARN
        message += _no_di_inputs(panels, library, by_id)
    elif inputs < hwio:
        status = CheckStatus.FAIL
        panel_id, tag, module = first
        short = hwio - inputs
        more = -(-short // module.di_inputs)
        source = by_id[panel_id]
        where = (
            f"Add an I/O rack that carries them under {_app_path(*ADD_IO_RACK)}."
            if source.generated
            else f"Add them under {_app_path('Panels', source.cabinet_name, *ADD_TO_PANEL)}."
        )
        message += (
            f"; too few DIs: {short} more point{'s' if short > 1 else ''}, {more} more"
            f" {_part_name(module)} module{'s' if more > 1 else ''}"
            f" ({module.di_inputs} DIs each){f' on {tag}' if tag else ''}"
            f" in {source.cabinet_name}. {where}"
        )
        values |= {"shortfall": short, "modules_to_add": more}
    else:
        status = CheckStatus.PASS
    return CheckItem(check="di_capacity", status=status, message=message, values=values)


ADD_IO_RACK = ("Parts", "Add a device", "I/O rack")  # the Parts page's menu (plan M91)
ADD_TO_PANEL = ("Devices", "Add device")  # a hand-written panel's tab and button


def _app_path(*steps: str) -> str:
    """Where a control is in the app, its screens' own names joined as the UI joins them."""
    return " \u203a ".join(steps)


def _no_di_inputs(panels: Sequence[PanelBom], library: Library, by_id: Mapping[str, Panel]) -> str:
    """Why the DI capacity cannot be counted: an I/O rack whose modules list no
    digital inputs, or no rack and no part with them at all (plan M128)."""
    for table in panels:
        for line in table.lines:
            rack = library.get(line.part_id) if line.part_id else None
            if rack is not None and rack.category is Category.IO_CHASSIS:
                name = f"{line.tag} ({_part_name(rack)})" if line.tag else _part_name(rack)
                return (
                    f"; the library gives no digital inputs for the modules of {name}"
                    f" in {by_id[table.panel_id].cabinet_name}, so the shortfall cannot be"
                    " counted. Set Digital inputs on its DI module in the Library."
                )
    return (
        "; no panel has an I/O rack or a part with digital inputs, so the capacity cannot"
        f" be checked. Add an I/O rack under {_app_path(*ADD_IO_RACK)} or under a panel's"
        f" {_app_path(*ADD_TO_PANEL)}, or set Digital inputs on the DI module in the Library."
    )


def part_number_checks(equipment: Iterable[Equipment], library: Library) -> list[CheckItem]:
    """A warning per equipment entry with no part number whose library part has no
    ordering code either (ADR 0024)."""
    items = []
    for entry in equipment:
        part = library.get(entry.part_id) if entry.part_id is not None else None
        if part is None or entry.ordering_code is not None or part.ordering_code is not None:
            continue
        items.append(
            CheckItem(
                check="part_number",
                status=CheckStatus.WARN,
                subject=entry.id,
                message="no part number; the BOM prints the library model",
            )
        )
    return items


# The sourced figures a part's power and inrush rest on, as the Library's editor labels them.
SOURCED_WORDS = {"unit_power_w": "rated power", "inrush_a": "inrush current"}


def part_source_checks(equipment: Iterable[Equipment], library: Library) -> list[CheckItem]:
    """A warning per equipment entry whose part's power or inrush is assumed (ADR 0037)."""
    items = []
    for entry in equipment:
        part = library.get(entry.part_id) if entry.part_id is not None else None
        if part is None:
            continue
        assumed = [
            (name, source.ref)
            for name in ("unit_power_w", "inrush_a")
            if (source := part.sources.get(name)) is not None and source.kind == "assumed"
        ]
        if not assumed:
            continue
        names = [name for name, _ref in assumed]
        refs = "; ".join(dict.fromkeys(ref for _name, ref in assumed))
        verb, them = ("is", "it") if len(names) == 1 else ("are", "them")
        words = " and ".join(SOURCED_WORDS[name] for name in names)
        items.append(
            CheckItem(
                check="part_source",
                status=CheckStatus.WARN,
                subject=entry.id,
                message=f"{_part_name(part)}: its {words} {verb} assumed ({refs}). "
                f"Confirm {them} against a datasheet or a measurement.",
                values={"part_id": part.part_id, "fields": ", ".join(names)},
            )
        )
    return items


def l2_link_checks(equipment: Iterable[Equipment], library: Library) -> list[CheckItem]:
    """A warning per networked equipment entry with no L2 link (M31)."""
    items = []
    for entry in equipment:
        part = library.get(entry.part_id) if entry.part_id is not None else None
        if part is None or part.category not in CATEGORY_LINKS or entry.l2_ports:
            continue
        items.append(
            CheckItem(
                check="l2_link",
                status=CheckStatus.WARN,
                subject=entry.id,
                message="The link to the L2 switch has no ports, so the L2 switch gets no SFP "
                "for it. Set the ports on Parts.",
            )
        )
    return items


def external_link_checks(
    links: Iterable[ExternalLink], equipment: Iterable[Equipment]
) -> list[CheckItem]:
    """A failure per external link whose firewall or external switch has no row (M61)."""
    roles = {entry.role for entry in equipment}
    items = []
    for link in links:
        if link.through_firewall and EquipmentRole.FIREWALL not in roles:
            message = "the link goes through the firewall, but no equipment row is a firewall"
        elif link.lands_on == "ext" and EquipmentRole.EXT_SWITCH not in roles:
            message = "the link lands on the external switch, but no equipment row is one"
        else:
            continue
        items.append(
            CheckItem(
                check="external_link", status=CheckStatus.FAIL, subject=link.name, message=message
            )
        )
    return items


def sfp_choice_checks(
    equipment: Iterable[Equipment], panels: Iterable[tuple[Panel, Sequence[DeviceRow]]]
) -> list[CheckItem]:
    """A warning per SFP choice no port of its row uses (ADR 0041 (i) (a)): the choice is
    kept. A row whose derived part no panel places (hand-written panels, Q87) is skipped."""
    expanded = list(panels)
    items = []
    for entry in equipment:
        if not entry.sfp or entry.part_id is None:
            continue
        rows = [(p, r) for p, rs in expanded for r in rs if r.device.part_id == derived_id(entry)]
        if not rows:
            continue
        used = {
            (a.speed, a.media)
            for p, r in rows
            if (plan := port_plan(p, r)) is not None
            for a in (*plan.uplinks_l3, *plan.uplinks, *plan.downlinks)
        }
        tags = [r.tag for _p, r in rows if r.tag]
        names = " and ".join(tags) if tags else "the row"
        verb = "have" if len(tags) > 1 else "has"
        for choice in entry.sfp:
            if (choice.speed, choice.media) in used:
                continue
            what = f"{choice.speed.value} {choice.media.value}"
            items.append(
                CheckItem(
                    check="sfp_choice",
                    status=CheckStatus.WARN,
                    subject=entry.id,
                    message=f"SFP choice for {what} is not used: {names} {verb} no {what} "
                    "ports. Clear it on Parts, or keep it for when the row has such ports again",
                    values={"speed": choice.speed.value, "media": choice.media.value},
                )
            )
    return items


CORES_PER_LINK = 2  # a duplex fibre link: one core each way (plan N20)
FIBRE = (Media.SM, Media.MM)


def fibre_core_checks(
    loaded: LoadedSubstation, panels: Iterable[tuple[Panel, Sequence[DeviceRow]]]
) -> list[CheckItem]:
    """A warning when the fibre links that leave the cabinets need more cores than the
    substation's patch panels have (plan N20; the cable suggestions' links of the external
    class, M65); one Skipped item when a patch panel's part states no cores (ADR 0044). A
    substation with no patch panel or no such link gets no item, nor does one that fits."""
    found: dict[str, tuple[DeviceType, int, dict[str, None]]] = {}
    hand = False
    for panel, rows in panels:
        for row in rows:
            if row.device.category is Category.PATCH_PANEL:
                part, qty, cabinets = found.get(row.device.part_id, (row.device, 0, {}))
                found[part.part_id] = (part, qty + row.instance.qty, cabinets)
                cabinets[panel.cabinet_name] = None
                hand = hand or not panel.generated
    # every link, also those already accepted into loose material, which the suggestions skip
    every = replace(
        loaded, substation=loaded.substation.model_copy(update={"loose_material": None})
    )
    by_media = Counter[Media]()
    for cord in suggest_cables(every).rows:
        if cord.length_class == "external" and cord.media in FIBRE:
            by_media[cord.media] += cord.qty
    links = sum(by_media.values())
    if not found or not links:
        return []

    def where(part: DeviceType, cabinets: dict[str, None]) -> str:
        return f"{_part_name(part)} ({_and(list(cabinets))})"

    unstated = [(p, c) for p, _, c in found.values() if p.cores is None]
    if unstated:
        names = _and([where(p, c) for p, c in unstated])
        them = "the parts" if len(unstated) > 1 else "the part"
        return [
            CheckItem(
                check="fibre_cores",
                status=CheckStatus.SKIPPED,
                message=f"Fibre cores of {names} not stated: 1 check skipped. Set Fibre cores "
                f"on {them} in the Library to run it",
                values={"skipped": 1, "checks": "fibre cores"},
            )
        ]
    cores = sum((p.cores or 0) * qty for p, qty, _ in found.values())
    needed = links * CORES_PER_LINK
    if needed <= cores:
        return []
    split = ", ".join(
        f"{n} {words}"
        for media, words in ((Media.SM, "single-mode"), (Media.MM, "multi-mode"))
        if (n := by_media[media])
    )
    have = "; ".join(
        f"{_part_name(p)}, {p.cores} cores, in {_and(list(c))}" for p, _, c in found.values()
    )
    lead = f"{links} fibre link leaves" if links == 1 else f"{links} fibre links leave"
    need = "needs" if links == 1 else "need"
    fix = f", or under a hand-written panel's {_app_path(*ADD_TO_PANEL)}" if hand else ""
    return [
        CheckItem(
            check="fibre_cores",
            status=CheckStatus.WARN,
            message=f"{lead} the cabinets ({split}) and {need} {needed} cores, "
            f"{CORES_PER_LINK} a link, but the patch panels have {cores}: {have}. Add a patch "
            f"panel or pick one with more fibre cores on Parts{fix}.",
            values={
                "links": links,
                "single_mode": by_media[Media.SM],
                "multi_mode": by_media[Media.MM],
                "cores_needed": needed,
                "cores": cores,
            },
        )
    ]


def external_ac_checks(loose: LooseTable | None, library: Library) -> list[CheckItem]:
    """A warning per AC loose load: Power Consumption's External Equipment block holds
    station DC loads only, so the load is in neither the power nor the heat totals."""
    items = []
    for line in loose.lines if loose is not None else ():
        part = library.get(line.part_id) if line.part_id is not None else None
        if part is None or part.excluded_from_power or part.supply_type is not SupplyType.VAC:
            continue
        items.append(
            CheckItem(
                check="external_ac",
                status=CheckStatus.WARN,
                subject=line.part_id or line.description,
                message=f"{line.qty} x {part.unit_power_w:g} W AC left out of the power and heat "
                "totals: External Equipment counts station DC loads only",
            )
        )
    return items


def document_number_checks(documents: Mapping[str, RegisterEntry]) -> list[CheckItem]:
    """A warning per register document of the substation still numbered "TBD" (plan M51)."""
    return [
        CheckItem(
            check="document_number_placeholder",
            status=CheckStatus.WARN,
            subject=key,
            subject_name=entry.title,
            message="The document number is still TBD. Type it on "
            f"{_app_path('Project', 'Documents')} before issuing.",
        )
        for key, entry in documents.items()
        if entry.doc_no.strip().upper() == "TBD"
    ]


def bom_parts(tables: Iterable[BomTable]) -> dict[str, tuple[str, ...]]:
    """Every part id the built BOM's lines carry, with the BOM tags of its rows (a kit
    child's row goes by its parent's tag)."""
    parts: dict[str, dict[str, None]] = {}
    for table in tables:
        for line in table.lines:
            if line.part_id is None:
                continue
            tag = line.tag if line.parent is None else table.lines[line.parent].tag
            parts.setdefault(line.part_id, {}).update({tag: None} if tag else {})
    return {part_id: tuple(tags) for part_id, tags in parts.items()}


def _part_name(part: DeviceType) -> str:
    return f"{part.make or ''} {part.model or part.part_id}".strip()


def _rows(tags: Sequence[str]) -> str:
    return f". BOM rows: {'; '.join(tags)}" if tags else ""


def vendor_list_checks(
    parts: Mapping[str, Sequence[str]],
    choice: CatalogueChoice,
    library: Library,
    vendor_list: VendorList,
) -> list[CheckItem]:
    """A warning per part on the built BOM, and per chosen brand set, outside the design
    basis's vendor list (ADR 0031, plan M53)."""
    items = []
    for part_id in sorted(parts):
        part = library.get(part_id)
        if part is None or vendor_list.allows(part_id, part.make):
            continue
        name = _part_name(part) if part.make else f"{_part_name(part)} (no make)"
        items.append(
            CheckItem(
                check="vendor_list",
                status=CheckStatus.WARN,
                subject=part_id,
                message=f"{name} is not on {vendor_list.name}{_rows(parts[part_id])}",
            )
        )
    for kind in CatalogueChoice.model_fields:
        brand = getattr(choice, kind) or DEFAULT_BRAND
        if not vendor_list.allows_brand(kind, brand):
            items.append(
                CheckItem(
                    check="vendor_list",
                    status=CheckStatus.WARN,
                    subject=kind,
                    message=f"the {kind} brand set '{brand}' is not on {vendor_list.name}",
                )
            )
    return items


def part_state_checks(parts: Mapping[str, Sequence[str]], library: Library) -> list[CheckItem]:
    """A warning per part on the built BOM that is a draft or obsolete (ADR 0037, plan M53)."""
    items = []
    for part_id in sorted(parts):
        part = library.get(part_id)
        if part is None or part.state not in ("draft", "obsolete"):
            continue
        message = f"{_part_name(part)} is a draft: its values are not checked yet"
        if part.state == "obsolete":
            successor = library.get(part.successor) if part.successor else None
            replaced_by = _part_name(successor) if successor else part.successor
            message = f"{_part_name(part)} is obsolete" + (
                f"; replaced by {replaced_by}" if replaced_by else ""
            )
        message += _rows(parts[part_id])
        items.append(
            CheckItem(check="part_state", status=CheckStatus.WARN, subject=part_id, message=message)
        )
    return items


def _basis_item(status: CheckStatus, subject: str, message: str, field: str) -> CheckItem:
    return CheckItem(
        check="design_basis",
        status=status,
        subject=subject,
        message=message,
        values={"field": f"design_basis.{field}"},  # where Checks' "Go to the field" leads
    )


# The design basis checks a field not stated skips (plan G13): each check's name as
# docs/ui/states.md 6.3 writes it, the fields it needs, and their label on Design basis.
# The supply voltage is not one of them: without a stated voltage `supply_checks` compares
# with the station's (plan M119).
SKIPPABLE = (
    ("Purdue scope", ("purdue_scope",), "Purdue scope"),
    ("time sync", ("time_sync",), "time synchronisation"),
    ("vendor list", ("vendor_list",), "vendor list"),
)
BASIS_FIELD_ORDER = ("time_sync", "purdue_scope", "vendor_list")


def _and(words: Sequence[str]) -> str:
    return " and ".join((", ".join(words[:-1]), words[-1])) if len(words) > 1 else words[0]


def _skipped_item(basis: DesignBasis | None) -> CheckItem | None:
    """One Skipped item for the design basis checks that cannot run, or None."""
    stated = basis or DesignBasis()
    missing = [s for s in SKIPPABLE if all(getattr(stated, f) is None for f in s[1])]
    if not missing:
        return None
    n = len(missing)
    names = ", ".join(name for name, _, _ in missing)
    if basis is None:
        message = (
            f"Design basis not stated: {n} checks skipped ({names}). "
            "State the design basis to run them"
        )
    else:
        labels = _and([label for _, _, label in missing])
        them = "them" if n > 1 else "it"
        message = (
            f"{labels[0].upper()}{labels[1:]} not stated: {n} check{'s' if n > 1 else ''} "
            f"skipped. State {them} under Design basis to run {them}"
        )
    first = next(f for f in BASIS_FIELD_ORDER if any(f in s[1] for s in missing))
    return CheckItem(
        check="design_basis",
        status=CheckStatus.SKIPPED,
        message=message,
        values={"field": f"design_basis.{first}", "skipped": n, "checks": names},
    )


def design_basis_checks(
    part_ids: Iterable[str], library: Library, basis: DesignBasis | None
) -> list[CheckItem]:
    """The picked parts against the design basis (ADR 0031, plan M54): a DC part rated
    outside its voltage fails; an AC part at another voltage, a level out of the Purdue
    scope, a GPS clock without time sync, and EXT devices without a firewall warn. The
    checks a field not stated leaves out are one Skipped item (plan G13)."""
    skipped = _skipped_item(basis)
    basis = basis or DesignBasis()
    parts = [p for i in sorted(set(part_ids)) if (p := library.get(i)) is not None]
    items = []
    dc = basis.dc_voltage_v
    for part in parts:
        low, high = part.input_v_min, part.input_v_max
        if dc is None or part.supply_type is not SupplyType.VDC or (low is None and high is None):
            continue
        if (low is not None and dc < low) or (high is not None and dc > high):
            rated = f"{low or 0:g}-{high:g} V" if high is not None else f"from {low:g} V"
            message = f"{_part_name(part)} is rated {rated} DC, outside the {dc:g} V design basis"
            items.append(_basis_item(CheckStatus.FAIL, part.part_id, message, "dc_voltage_v"))
    ac = basis.ac_voltage_v
    for part in parts:
        if ac is None or part.supply_type is not SupplyType.VAC or part.voltage_v is None:
            continue
        if part.voltage_v != ac:
            message = (
                f"{_part_name(part)} takes {part.voltage_v} V AC; the design basis says {ac:g} V"
            )
            items.append(_basis_item(CheckStatus.WARN, part.part_id, message, "ac_voltage_v"))
    scope = basis.purdue_scope
    if scope is not None:
        named = ", ".join(level for level in ("L1", "L2", "EXT") if level in scope)
        for level in PurdueLevel:
            at = [_part_name(p) for p in parts if p.purdue_level is level]
            if at and level.value not in scope:
                message = f"{', '.join(at)} at {level.value}, outside the Purdue scope {named}"
                items.append(_basis_item(CheckStatus.WARN, level.value, message, "purdue_scope"))
        ext = [_part_name(p) for p in parts if p.purdue_level is PurdueLevel.EXT]
        if "EXT" in scope and ext and not any(p.category is Category.FIREWALL for p in parts):
            message = f"{', '.join(ext)} at EXT with no firewall picked"
            items.append(_basis_item(CheckStatus.WARN, "EXT", message, "purdue_scope"))
    if basis.time_sync == "none":
        for part in parts:
            if part.category is Category.GPS_CLOCK:
                message = (
                    f"{_part_name(part)} is a GPS clock, but the design basis has no time sync"
                )
                items.append(_basis_item(CheckStatus.WARN, part.part_id, message, "time_sync"))
    ran = (
        dc is not None
        or ac is not None
        or skipped is None
        or skipped.values["skipped"] != len(SKIPPABLE)
    )
    if not items and ran:
        message = "the parts match the design basis"
        items.append(_basis_item(CheckStatus.PASS, "Design basis", message, "dc_voltage_v"))
    return [*items, *([skipped] if skipped else [])]


def assumed_basis_checks(assumed: AssumedBasis) -> list[CheckItem]:
    """One warning for the design basis values a new substation was given and nobody has
    confirmed (plan N8, ADR 0046); it runs no check of its own and is not Skipped. Once the
    last is confirmed it is a pass, for a design basis that was filled in."""
    if not assumed.fields:
        if assumed.filled_in is None:
            return []
        message = "Design basis confirmed: no value is assumed"
        return [CheckItem(check="design_basis", status=CheckStatus.PASS, message=message)]
    n = len(assumed.fields)
    names = _and([BASIS_FIELDS[f] for f in assumed.fields])
    one = n == 1
    how = assumed.filled_in or f"{FILLED_IN} when this substation was created"
    message = (
        f"Design basis not confirmed: {n} value{'' if one else 's'} {'is' if one else 'are'} "
        f"assumed. {names[0].upper()}{names[1:]} {'was' if one else 'were'} {how}. "
        f"Confirm {'it' if one else 'them'} or change {'it' if one else 'them'}"
    )
    return [
        CheckItem(
            check="design_basis",
            status=CheckStatus.WARN,
            message=message,
            values={"field": f"design_basis.{assumed.fields[0]}", "assumed": n},
        )
    ]


def picked_parts(loaded: LoadedSubstation) -> set[str]:
    """Every part the substation's panels and loose material use."""
    parts = {d.part_id for panel in loaded.panels for d in panel.devices}
    loose = loaded.substation.loose_material
    if loose is not None:
        parts |= {i.part_id for i in loose.items if i.part_id is not None}
        parts |= {child for i in loose.items for child in i.children}
    return parts


def library_check(recorded: LibraryRef, active: LibraryRef | None) -> CheckItem:
    """The library the project recorded against the one it was built with (plan M8)."""
    problem = library_mismatch(recorded, active)
    return CheckItem(
        check="library_version",
        status=CheckStatus.WARN if problem else CheckStatus.PASS,
        message=problem or f"library {recorded.name} {recorded.version}",
    )


def _status(passes: bool) -> CheckStatus:
    return CheckStatus.PASS if passes else CheckStatus.FAIL


def render_text(report: CheckReport) -> str:
    """One line per check, then the counts."""
    lines = []
    for item in report.items:
        where = "  ".join(part for part in (item.panel_id, item.subject) if part)
        head = (
            f"{item.status.value.upper():<4}  {where}  "
            if where
            else f"{item.status.value.upper():<4}  "
        )
        note = f"  (accepted: {item.accepted})" if item.accepted else ""
        lines.append(f"{head}{item.check}  {item.message}{note}")
    warnings = report.count(CheckStatus.WARN)
    accepted = warnings - report.open_warnings
    warned = (
        f"{report.open_warnings} open warnings ({accepted} accepted)"
        if accepted
        else f"{warnings} warnings"
    )
    skipped = report.count(CheckStatus.SKIPPED)  # plan G13; left out at 0, as before
    lines.append(
        f"{report.count(CheckStatus.FAIL)} failed, {warned}, "
        f"{f'{skipped} skipped, ' if skipped else ''}{report.count(CheckStatus.PASS)} passed"
    )
    return "\n".join(lines) + "\n"


def render_json(report: CheckReport) -> str:
    data = {
        "failed": report.failed,
        # an acceptance's reason, a label and the names only when there is one, so older
        # reports read the same
        "items": [
            item.model_dump(
                mode="json",
                exclude={
                    k
                    for k in ("accepted", "label", "panel_name", "subject_name")
                    if getattr(item, k) is None
                },
            )
            for item in report.items
        ],
    }
    return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
