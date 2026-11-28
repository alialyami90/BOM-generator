"""Cross-record checks that single-file validation cannot do: duplicate and dangling
references within the library, a panel, and the project as a whole.

Each function returns located issues; none raises.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from bomgen.engine.housekeeping import missing_roles
from bomgen.engine.mcb import amps_list
from bomgen.engine.names import ROLE_LABEL, numbered_labels, row_label
from bomgen.io.errors import Issue, Loc, format_location
from bomgen.io.yaml_source import YamlSource
from bomgen.models.library import (
    DEFAULT_BRAND,
    CatalogueChoice,
    Category,
    ChangeOverDiodes,
    DeviceType,
    Housekeeping,
    Library,
    McbCatalogue,
    PurdueLevel,
)
from bomgen.models.panel import Panel, PanelMirror
from bomgen.models.project import Project, RegisterEntry, SheetNames
from bomgen.models.substation import (
    Equipment,
    EquipmentRole,
    GeneratedPanels,
    PairMove,
    Substation,
    UnitRef,
)

# The parts a cable_manager choice may switch on or off (ADR 0013, amended)
NETWORK_DEVICES = frozenset(
    {
        Category.NETWORK_SWITCH,
        Category.PATCH_PANEL,
        Category.FIREWALL,
        Category.GATEWAY,
        Category.REDBOX,
        Category.MEDIA_CONVERTER,
    }
)
NO_CABLE_MANAGER = "Only network devices have a cable manager. Leave it unset for this part."


def _issue(source: YamlSource, loc: Loc, message: str) -> Issue:
    return Issue(source.path, format_location(loc), message, source.line_for(loc))


def _unknown_part(source: YamlSource, loc: Loc, part_id: str, library_name: str) -> Issue:
    return _issue(source, loc, f'"{part_id}" is not in {library_name}. Pick another part.')


def _unknown_busbar(source: YamlSource, loc: Loc, busbar: str) -> Issue:
    message = f'"{busbar}" is not one of the library\'s busbars. Choose the busbars from the list.'
    return _issue(source, loc, message)


def _part_name(device: DeviceType) -> str:
    """A part by make and model, as the app's screens name it (states.md section 7)."""
    return f"{device.make or ''} {device.model or device.part_id}".strip()


def _category(category: Category) -> str:
    return category.value.replace("_", " ")


def socket_issues(source: YamlSource, loc: Loc, part_id: object, library: Library) -> list[Issue]:
    """A panel's chosen socket (``options.housekeeping.socket``) must be a library socket."""
    if not isinstance(part_id, str):
        return []  # absent, or refused by the model
    part = library.get(part_id)
    if part is None:
        message = f'"{part_id}" is not in the library.'
    elif part.category is not Category.SOCKET:
        message = f'"{part_id}" is not a socket (its category is {_category(part.category)}).'
    else:
        return []
    return [_issue(source, loc, f"{message} Pick a socket from the list.")]


def library_issues(library: Library, source: YamlSource) -> list[Issue]:
    """Duplicate part ids and references from the library to parts and catalogue entries."""
    issues: list[Issue] = []
    first_at: dict[str, int] = {}
    for index, device in enumerate(library.devices):
        if device.part_id in first_at:
            first = _part_name(library.devices[first_at[device.part_id]])
            message = (
                f'"{device.part_id}" is already used by {first}. Give each part its own Part ID.'
            )
            issues.append(_issue(source, ("devices", index, "part_id"), message))
        else:
            first_at[device.part_id] = index
    name = "this library"
    for index, device in enumerate(library.devices):
        for k, child in enumerate(device.children):
            if child.part_id not in first_at:
                loc = ("devices", index, "children", k, "part_id")
                issues.append(_unknown_part(source, loc, child.part_id, name))
        for k, item in enumerate(device.loose_items):
            if item.part_id not in first_at:
                loc = ("devices", index, "loose_items", k, "part_id")
                issues.append(_unknown_part(source, loc, item.part_id, name))
        if device.successor is not None and device.successor not in first_at:
            at: Loc = ("devices", index, "successor")
            issues.append(_unknown_part(source, at, device.successor, name))
        for k, rule in enumerate(device.terminals):
            if rule.block not in library.catalogues.terminal_blocks:
                loc = ("devices", index, "terminals", k, "block")
                message = (
                    f'"{rule.block}" is not in the library\'s terminal blocks. '
                    "Pick a terminal block from the catalogue."
                )
                issues.append(_issue(source, loc, message))
    housekeeping_sets: list[tuple[Loc, Housekeeping]] = [
        (("catalogues", "housekeeping"), library.catalogues.housekeeping)
    ]
    for index, brand in enumerate(library.catalogue_brands.housekeeping):
        housekeeping_sets.append((("catalogue_brands", "housekeeping", index), brand))
    for base, housekeeping in housekeeping_sets:
        for role_loc, part_id in _housekeeping_refs(base, housekeeping):
            if part_id not in first_at:
                issues.append(_unknown_part(source, role_loc, part_id, name))
    return issues


def catalogue_choice_issues(
    choice: CatalogueChoice | None,
    source: YamlSource,
    prefix: Loc,
    library: Library,
    library_name: str,
) -> list[Issue]:
    """Brand ids in ``choice`` that the library does not have (ADR 0017), an MCB brand not
    rated for AC as ``mcb`` (that choice sizes the AC branches), and an ``mcb_dc`` brand with
    no DC rating (ADR 0023)."""
    if choice is None:
        return []
    issues: list[Issue] = []
    for kind in sorted(choice.model_fields_set):
        brand_id = getattr(choice, kind)
        known = library.brand_ids(kind)
        if brand_id is not None and brand_id != DEFAULT_BRAND and brand_id not in known:
            message = (
                f'"{brand_id}" is not in {library_name}, which has {", ".join(known)}. '
                "Pick one of them."
            )
            issues.append(_issue(source, (*prefix, kind), message))
        elif kind == "mcb" and brand_id in _dc_only_mcb_brands(library):
            ac_rated = [b for b in known if b not in _dc_only_mcb_brands(library)]
            message = (
                f'"{brand_id}" is not rated for AC, and this choice also sizes the AC branches. '
                f"Pick an AC-rated one: {', '.join(ac_rated)}."
            )
            issues.append(_issue(source, (*prefix, kind), message))
        elif kind == "mcb_dc" and brand_id is not None:
            rated = [b for b in known if _dc_set(library, b).dc_rating_v is not None]
            if brand_id not in rated:
                cannot = f'"{brand_id}" has no DC rating, so it cannot size the DC branches'
                message = (
                    f"{cannot}. Pick a DC-rated one: {', '.join(rated)}."
                    if rated
                    else f"{cannot}, and the library has no DC-rated one. "
                    "Give one a DC rating in the library."
                )
                issues.append(_issue(source, (*prefix, kind), message))
    return issues


def _dc_only_mcb_brands(library: Library) -> set[str]:
    return {brand.id for brand in library.catalogue_brands.mcb if not brand.ac_rated}


def _dc_set(library: Library, brand_id: str) -> McbCatalogue:
    """The MCB set that ``mcb_dc: brand_id`` would size the DC branches with (ADR 0023)."""
    if brand_id == DEFAULT_BRAND:
        return library.catalogues.dc_mcb
    return next(brand for brand in library.catalogue_brands.mcb if brand.id == brand_id)


def _housekeeping_refs(base: Loc, housekeeping: Housekeeping) -> list[tuple[Loc, str]]:
    refs: list[tuple[Loc, str]] = []
    for role in Housekeeping.model_fields:
        ref = getattr(housekeeping, role)
        if isinstance(ref, ChangeOverDiodes):
            refs.append(((*base, role, "negative"), ref.negative))
            refs.append(((*base, role, "positive"), ref.positive))
        elif isinstance(ref, list):  # larger_fans
            refs += [((*base, role, i, "part_id"), fan.part_id) for i, fan in enumerate(ref)]
        elif ref is not None:
            refs.append(((*base, role, "part_id"), ref.part_id))
    return refs


# The MCB rating fields of a panel's options, by label as the panel editor shows them, and
# whether the DC set sizes them (ADR 0023); every other rating is on the AC set.
RATING_FIELDS: dict[str, tuple[str, bool]] = {
    "main_mcb_override_a": ("Main MCB rating", True),
    "dc_spare_rating_a": ("DC spare rating", True),
    "ac_spare_rating_a": ("AC spare rating", False),
}
BRANCH_LABELS: dict[str, str] = {
    "lamp": "Lamp breaker rating",
    "fan": "Fan and thermostat breaker rating",
    "thermostat": "Thermostat breaker rating",
    "heater": "Heater breaker rating",
}


ALL_GENERATED = "All generated panels"  # the name of the options they share


def generated_name(generated: GeneratedPanels, loc: Loc) -> str:
    """Who ``generated_panels.options`` (every panel) or ``options_by_panel.<n>`` speaks for."""
    return generated.cabinet_name.format(n=loc[-1]) if len(loc) == 3 else ALL_GENERATED


def rating_issues(
    source: YamlSource,
    name: str,
    options: Mapping[str, object],
    library: Library,
    prefix: Loc = ("options",),
) -> list[Issue]:
    """Each MCB rating in ``options`` (found at ``prefix`` in ``source``) that its catalogue
    set lacks (plan M106), in the engineer's words: the panel's name, the field's label and
    the set's ratings."""
    catalogues = library.catalogues
    found: list[tuple[Loc, str, bool, object]] = [
        ((*prefix, key), label, dc, options.get(key)) for key, (label, dc) in RATING_FIELDS.items()
    ]
    housekeeping = options.get("housekeeping")
    branches = housekeeping.get("branch_ratings") if isinstance(housekeeping, Mapping) else None
    if isinstance(branches, Mapping):
        for load, label in BRANCH_LABELS.items():
            loc: Loc = (*prefix, "housekeeping", "branch_ratings", load)
            found.append((loc, label, False, branches.get(load)))
    issues: list[Issue] = []
    for loc, label, dc, rating in found:
        mcb = catalogues.dc_mcb if dc else catalogues.mcb
        if not isinstance(rating, int) or isinstance(rating, bool) or rating < 1:
            continue  # absent, or refused by the model (a mirror's options are raw)
        if rating in mcb.ratings_a:
            continue
        message = (
            f"{name}, {label}: {rating} A is not in the {'DC' if dc else 'AC'} MCB set "
            f"({mcb.family}); it has {amps_list(mcb)}"
        )
        issues.append(_issue(source, loc, message))
    return issues


# The housekeeping parts a panel option asks for (ADR 0032): the option's path under
# ``options``, the value that asks, and its label as the panel editor shows it (plan M124).
ROLE_FIELDS: dict[str, tuple[Loc, object, str]] = {
    "heater": (("housekeeping", "heater"), True, "Heater"),
    "hygrostat": (("housekeeping", "hygrostat"), True, "Hygrostat"),
    "smoke_detector": (("smoke_detector",), "supplied", "Smoke detector"),
}


def role_issues(
    source: YamlSource,
    name: str,
    options: Mapping[str, object],
    library: Library,
    prefix: Loc = ("options",),
) -> list[Issue]:
    """Each housekeeping part ``options`` (found at ``prefix`` in ``source``) asks for that
    the library has none of (plan M124), in the engineer's words: the panel's name, the
    field's label and the reason."""
    missing = missing_roles(library)
    issues: list[Issue] = []
    for role, (path, asks, label) in ROLE_FIELDS.items():
        value: object = options
        for key in path:
            value = value.get(str(key)) if isinstance(value, Mapping) else None
        if role in missing and type(value) is type(asks) and value == asks:
            issues.append(_issue(source, (*prefix, *path), f"{name}, {label}: {missing[role]}"))
    return issues


def panel_issues(
    panel: Panel, source: YamlSource, library: Library, library_name: str
) -> list[Issue]:
    """Unknown parts, port-plan keys matching no device, unknown grounding busbars, MCB
    ratings the catalogue set lacks, and housekeeping parts the library lacks."""
    issues: list[Issue] = []
    known_parts = set(library.part_ids())
    for index, device in enumerate(panel.devices):
        if device.part_id not in known_parts:
            loc = ("devices", index, "part_id")
            issues.append(_unknown_part(source, loc, device.part_id, library_name))
        elif device.cable_manager is not None:
            part = library.get(device.part_id)
            if part is not None and part.category not in NETWORK_DEVICES:
                loc = ("devices", index, "cable_manager")
                issues.append(_issue(source, loc, NO_CABLE_MANAGER))
    keys = {device.part_id for device in panel.devices}
    keys |= {device.tag for device in panel.devices if device.tag is not None}
    # a generated panel keys a row that shares its part by the row's BOM tag (plan M96, Q95)
    for key in () if panel.generated else panel.port_plans:
        if key not in keys:
            message = (
                f'No device in this panel has the part or tag "{key}". '
                "Use the part or the tag of one of its devices."
            )
            issues.append(_issue(source, ("port_plans", key), message))
    for index, busbar in enumerate(panel.options.grounding_busbars):
        if busbar not in library.catalogues.busbars:
            issues.append(_unknown_busbar(source, ("options", "grounding_busbars", index), busbar))
    socket_loc: Loc = ("options", "housekeeping", "socket")
    issues += socket_issues(source, socket_loc, panel.options.housekeeping.socket, library)
    read = set(RATING_FIELDS) | {"housekeeping", "smoke_detector"}
    options = panel.options.model_dump(include=read)
    issues += rating_issues(source, panel.cabinet_name, options, library)
    issues += role_issues(source, panel.cabinet_name, options, library)
    return issues


def mirror_issues(mirror: PanelMirror, source: YamlSource, library: Library) -> list[Issue]:
    """Unknown grounding busbars named in the mirror file's own ``options``.

    A mirror inherits the busbars of the panel it mirrors, which ``panel_issues`` already
    checked there; only a list the mirror file sets itself is checked here. So are a chosen
    socket, the MCB ratings and the housekeeping parts asked for.
    """
    housekeeping = mirror.options.get("housekeeping")
    socket = housekeeping.get("socket") if isinstance(housekeeping, dict) else None
    issues = socket_issues(source, ("options", "housekeeping", "socket"), socket, library)
    issues += rating_issues(source, mirror.cabinet_name, mirror.options, library)
    issues += role_issues(source, mirror.cabinet_name, mirror.options, library)
    busbars = mirror.options.get("grounding_busbars")
    if not isinstance(busbars, list):
        return issues
    return issues + [
        _unknown_busbar(source, ("options", "grounding_busbars", index), busbar)
        for index, busbar in enumerate(busbars)
        if isinstance(busbar, str) and busbar not in library.catalogues.busbars
    ]


def substation_issues(
    substation: Substation,
    source: YamlSource,
    panels: Sequence[tuple[Panel, YamlSource]],
    library: Library,
    library_name: str,
) -> list[Issue]:
    """Duplicate panel ids, tag prefixes and sheet names, and loose-material references."""
    issues: list[Issue] = []
    sheets: dict[str, str] = {}  # a sheet's name, casefolded, to the sheet in words
    for key, name in substation.output.sheet_names.model_dump().items():
        if name.casefold() in sheets:
            message = _sheet_taken(name, sheets[name.casefold()])
            issues.append(_issue(source, ("output", "sheet_names", key), message))
        else:
            sheets[name.casefold()] = f"the {SheetNames.model_fields[key].default} sheet"
    ids: dict[str, str] = {}  # a panel's id to its name
    prefixes: dict[str, str] = {}
    for panel, panel_source in panels:
        if panel.id in ids:
            message = f'"{panel.id}" is already used by panel {ids[panel.id]}. {_EACH_PANEL}'
            issues.append(_issue(panel_source, ("id",), message))
        else:
            ids[panel.id] = panel.cabinet_name
        if panel.tag_prefix in prefixes:
            owner = prefixes[panel.tag_prefix]
            message = f'"{panel.tag_prefix}" is already used by panel {owner}. {_EACH_PANEL}'
            issues.append(_issue(panel_source, ("tag_prefix",), message))
        else:
            prefixes[panel.tag_prefix] = panel.cabinet_name
        sheet = panel.sheet_name.casefold()
        if sheet in sheets:
            message = _sheet_taken(panel.sheet_name, sheets[sheet])
            issues.append(_issue(panel_source, ("sheet_name",), message))
        else:
            sheets[sheet] = f"the sheet of panel {panel.cabinet_name}"

    loose = substation.loose_material
    if loose is not None:
        known_parts = set(library.part_ids())
        if ids and loose.host_panel not in ids:  # none yet: a new substation (plan M55)
            message = _no_panel(loose.host_panel)
            issues.append(_issue(source, ("loose_material", "host_panel"), message))
        for index, item in enumerate(loose.items):
            base: Loc = ("loose_material", "items", index)
            if item.part_id is not None and item.part_id not in known_parts:
                issues.append(_unknown_part(source, (*base, "part_id"), item.part_id, library_name))
            for k, child in enumerate(item.children):
                if child not in known_parts:
                    issues.append(
                        _unknown_part(source, (*base, "children", k), child, library_name)
                    )
            if item.fed_from is not None and item.fed_from not in ids:
                message = _no_panel(item.fed_from)
                issues.append(_issue(source, (*base, "fed_from"), message))
    return issues


_EACH_PANEL = "Give each panel its own."


def _sheet_taken(name: str, owner: str) -> str:
    return f'"{name}" is already the name of {owner}. Give each sheet its own name.'


def _no_panel(panel_id: str) -> str:
    return f'"{panel_id}" is not one of this substation\'s panels. Pick a panel from the list.'


def project_issues(
    project: Project, source: YamlSource, substations: Sequence[tuple[Substation, YamlSource]]
) -> list[Issue]:
    """Duplicate substation ids, register entries naming a substation not listed, and a
    design basis naming no vendor list of the project."""
    issues: list[Issue] = []
    first: dict[str, str] = {}
    lists = [v.key for v in project.vendor_lists]
    for substation, sub_source in substations:
        basis = substation.design_basis
        if basis is not None and basis.vendor_list is not None and basis.vendor_list not in lists:
            message = (
                f'"{basis.vendor_list}" is not in the project, which has {", ".join(lists)}. '
                "Pick one of them."
                if lists
                else f'"{basis.vendor_list}" is not in the project, which has no vendor list. '
                "Leave it empty, or add the list to the project."
            )
            issues.append(_issue(sub_source, ("design_basis", "vendor_list"), message))
        sub_id = substation.substation.id
        if sub_id in first:
            message = (
                f'"{sub_id}" is already used by substation {first[sub_id]}. '
                "Give each substation its own."
            )
            issues.append(_issue(sub_source, ("substation", "id"), message))
        else:
            first[sub_id] = substation.substation.name
    for index, entry in enumerate(project.documents):
        if entry.substation not in first:
            message = (
                f'"{entry.substation}" is not one of the project\'s substations. '
                "Pick a substation from the list."
            )
            issues.append(_issue(source, ("documents", index, "substation"), message))
    return issues


def _document_issue(
    source: YamlSource, loc: Loc, key: str, sub_id: str, register: Mapping[str, RegisterEntry]
) -> Issue | None:
    entry = register.get(key)
    if entry is None:
        message = f'"{key}" is not in the project\'s documents. Pick a document from the list.'
        return _issue(source, loc, message)
    if entry.substation != sub_id:
        message = (
            f'"{key}" belongs to substation "{entry.substation}", not this one. '
            "Pick one of this substation's documents."
        )
        return _issue(source, loc, message)
    return None


def document_issues(
    substation: Substation,
    source: YamlSource,
    panels: Sequence[tuple[YamlSource, Panel | PanelMirror]],
    register: Mapping[str, RegisterEntry],
) -> list[Issue]:
    """Every document key a substation and its panels name must be one of its own."""
    sub_id = substation.substation.id
    refs: list[tuple[YamlSource, Loc, str]] = [(source, ("document",), substation.document)]
    for sheet, calc in substation.calculations:
        refs.append((source, ("calculations", sheet, "document"), calc.document))
    if substation.generated_panels is not None:
        refs.append(
            (source, ("generated_panels", "document"), substation.generated_panels.document)
        )
    refs.extend((panel_source, ("document",), panel.document) for panel_source, panel in panels)
    found = (_document_issue(src, loc, key, sub_id, register) for src, loc, key in refs)
    return [issue for issue in found if issue is not None]


def equipment_issues(
    substation: Substation, source: YamlSource, library: Library, library_name: str
) -> list[Issue]:
    """Equipment ids are unique, the parts exist, have a rack height, and the switch roles
    are switches."""
    issues = _duplicate_equipment_issues(substation, source, library)
    for index, item in enumerate(substation.equipment):
        if item.part_id is None:
            if not any(_is_l1_switch(d) and d.height_u is not None for d in library.devices):
                message = (
                    f"{library_name} has no L1 switch with a rack height to pick. "
                    "Add one to the library, or pick the part for this row."
                )
                issues.append(_issue(source, ("equipment", index), message))
            continue
        loc: Loc = ("equipment", index, "part_id")
        device = library.get(item.part_id)
        if device is None:
            issues.append(_unknown_part(source, loc, item.part_id, library_name))
            continue
        if device.height_u is None and item.role is not EquipmentRole.ANNUNCIATOR:  # loose (M45)
            message = (
                f'"{item.part_id}" has no rack height, and the panel layout needs one. '
                "Add it in the library, or pick another part."
            )
            issues.append(_issue(source, loc, message))
        if item.cable_manager is not None and device.category not in NETWORK_DEVICES:
            issues.append(_issue(source, ("equipment", index, "cable_manager"), NO_CABLE_MANAGER))
        switch_roles = (EquipmentRole.L1_SWITCH, EquipmentRole.L2_SWITCH)
        if item.role in switch_roles and device.category is not Category.NETWORK_SWITCH:
            message = (
                f'"{item.part_id}" is not a network switch (its category is '
                f"{_category(device.category)}), so it cannot be an {ROLE_LABEL[item.role]}. "
                "Pick a switch."
            )
            issues.append(_issue(source, loc, message))
        elif item.role is EquipmentRole.L1_SWITCH and not _is_l1_switch(device):
            level = device.purdue_level
            what = f"is an {level} switch" if level else "has no Purdue level"
            message = (
                f'"{item.part_id}" {what}, and this row needs an L1 switch. Pick an L1 switch.'
            )
            issues.append(_issue(source, loc, message))
    return issues


def _duplicate_equipment_issues(
    substation: Substation, source: YamlSource, library: Library
) -> list[Issue]:
    """An equipment id given twice, the first row named as Parts names it (plan M146)."""
    rows = [{"label": row_label(item, library)} for item in substation.equipment]
    numbered_labels(rows)
    issues: list[Issue] = []
    first: dict[str, int] = {}
    for index, item in enumerate(substation.equipment):
        if item.id not in first:
            first[item.id] = index
            continue
        at = substation.equipment[first[item.id]]
        part = library.get(at.part_id) if at.part_id else None
        row = rows[first[item.id]]["label"]
        name = f"{row} ({_part_name(part)})" if part is not None else row
        message = f'"{item.id}" is already used by the row {name}. Give each row its own.'
        issues.append(_issue(source, ("equipment", index, "id"), message))
    return issues


def layout_issues(substation: Substation, source: YamlSource) -> list[Issue]:
    """Layout overrides and removals name the equipment correctly. An id given twice is
    ``equipment_issues``'s; the first of the two is the one meant here."""
    issues: list[Issue] = []
    entries: dict[str, Equipment] = {}
    for item in substation.equipment:
        entries.setdefault(item.id, item)
    for index, move in enumerate(substation.layout.overrides):
        base: Loc = ("layout", "overrides", index)
        if isinstance(move, PairMove):
            entry = entries.get(move.pair)
            if entry is None:
                issues.append(_issue(source, (*base, "pair"), _no_row(move.pair)))
            elif not entry.redundant:
                message = (
                    f'"{move.pair}" is not set to A and B, so it has no pair. '
                    "Move it as one device."
                )
                issues.append(_issue(source, (*base, "pair"), message))
            else:
                issues.extend(_unit_issues(source, base, entry, move.unit))
        else:
            issues.extend(_unit_ref_issues(source, base, entries, move, side_required=True))
    for index, ref in enumerate(substation.layout.removed):
        base = ("layout", "removed", index)
        issues.extend(_unit_ref_issues(source, base, entries, ref, side_required=False))
    return issues


def _unit_ref_issues(
    source: YamlSource,
    base: Loc,
    entries: Mapping[str, Equipment],
    ref: UnitRef,
    *,
    side_required: bool,
) -> list[Issue]:
    entry = entries.get(ref.device)
    if entry is None:
        return [_issue(source, (*base, "device"), _no_row(ref.device))]
    if entry.redundant and ref.side is None and side_required:
        message = f'"{ref.device}" is set to A and B. Name the side to move, a or b.'
        return [_issue(source, (*base, "side"), message)]
    if not entry.redundant and ref.side is not None:
        message = f'"{ref.device}" is not set to A and B. Leave the side out.'
        return [_issue(source, (*base, "side"), message)]
    return _unit_issues(source, base, entry, ref.unit)


def _unit_issues(source: YamlSource, base: Loc, entry: Equipment, unit: int | None) -> list[Issue]:
    # The L1 switch count is computed from the IED count, so its units are not known here.
    if unit is None or entry.role is EquipmentRole.L1_SWITCH or unit <= entry.qty:
        return []
    units = f"Name a unit from 1 to {entry.qty}." if entry.qty > 1 else "Name unit 1."
    message = f'"{entry.id}" has a Qty of {entry.qty}, so it has no unit {unit}. {units}'
    return [_issue(source, (*base, "unit"), message)]


def _no_row(equipment_id: str) -> str:
    return f'"{equipment_id}" names no row of Parts. Check the spelling.'


def _is_l1_switch(device: DeviceType) -> bool:
    return device.category is Category.NETWORK_SWITCH and device.purdue_level is PurdueLevel.L1
