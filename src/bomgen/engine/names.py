"""The names of Parts rows (plan M146, Q156 (1) option (a); docs/ui/components.md "Names of
rows"): below the app, so the engine's sentences, the command line and every screen name a
row alike."""

from collections import Counter
from collections.abc import Iterable
from typing import Any

from bomgen.models.library import Category, DeviceType, Library
from bomgen.models.substation import Equipment, EquipmentRole

ROLE_LABEL = {
    EquipmentRole.TIME_SERVER: "Time server clock",
    EquipmentRole.L2_SWITCH: "L2 switch",
    EquipmentRole.L1_SWITCH: "L1 switch",
    EquipmentRole.OPERATOR_WS: "Operator workstation",
    EquipmentRole.ENGINEERING_WS: "Engineering workstation",
    EquipmentRole.DA_SERVER: "DA server",
    EquipmentRole.KVM: "KVM",
    EquipmentRole.CONSOLE: "Console",
    EquipmentRole.ANNUNCIATOR: "Annunciator",
    EquipmentRole.TIME_ACCESSORY: "Time accessory",
    EquipmentRole.EXT_SWITCH: "External switch",
    EquipmentRole.FIREWALL: "Firewall",
    EquipmentRole.FOPP: "Fibre patch panel",
    EquipmentRole.REDBOX: "RedBox",
    EquipmentRole.MEDIA_CONVERTER: "Media converter",
}
# a row with role "other" is named by its part's category
CATEGORY_LABEL = {
    Category.GPS_CLOCK: "Time server clock",
    Category.GATEWAY: "Gateway",
    Category.RTAC: "RTAC",
    Category.IO_CHASSIS: "I/O rack",
    Category.WORKSTATION: "Workstation",
    Category.FIREWALL: "Firewall",
    Category.PATCH_PANEL: "Fibre patch panel",
    Category.NETWORK_SWITCH: "Switch",
    Category.ANNUNCIATOR: "Annunciator",
    Category.KVM: "KVM",
    Category.CONSOLE: "Console",
    Category.MONITOR: "Monitor",
    Category.PERIPHERAL: "Keyboard and mouse",
    Category.REDBOX: "RedBox",
    Category.MEDIA_CONVERTER: "Media converter",
}
ROLE_CATEGORY = {
    EquipmentRole.TIME_SERVER: Category.GPS_CLOCK,
    EquipmentRole.L2_SWITCH: Category.NETWORK_SWITCH,
    EquipmentRole.L1_SWITCH: Category.NETWORK_SWITCH,
    EquipmentRole.EXT_SWITCH: Category.NETWORK_SWITCH,
    EquipmentRole.OPERATOR_WS: Category.WORKSTATION,
    EquipmentRole.ENGINEERING_WS: Category.WORKSTATION,
    EquipmentRole.DA_SERVER: Category.WORKSTATION,
    EquipmentRole.KVM: Category.KVM,
    EquipmentRole.CONSOLE: Category.CONSOLE,
    EquipmentRole.ANNUNCIATOR: Category.ANNUNCIATOR,
    EquipmentRole.FIREWALL: Category.FIREWALL,
    EquipmentRole.FOPP: Category.PATCH_PANEL,
    EquipmentRole.REDBOX: Category.REDBOX,
    EquipmentRole.MEDIA_CONVERTER: Category.MEDIA_CONVERTER,
}


def category_of(role: EquipmentRole | None, part: DeviceType | None) -> Category | None:
    """A row's category: its part's, else its role's (an L1 switch the sizing picks)."""
    if part is not None:
        return part.category
    return ROLE_CATEGORY.get(role) if role is not None else None


def label_of(role: EquipmentRole | None, category: Category | None) -> str:
    """A row's label: its role, or else its category; ``role`` is None for one a
    hand-edited file misspelt."""
    if role is not None and role in ROLE_LABEL:
        return ROLE_LABEL[role]
    return CATEGORY_LABEL.get(category, "Other") if category is not None else "Other"


def numbered_labels(rows: list[dict[str, Any]]) -> None:
    """Rows that share a label get a number in page order ("Monitor 1", "Monitor 2"): Parts
    titles a row by its label alone (polish-v07 N11.32). Panel layout and the Panels board
    name rows through it too (design ruling 4 of M135)."""
    total = Counter(r["label"] for r in rows)
    seen: Counter[str] = Counter()
    for r in rows:
        label = r["label"]
        if total[label] > 1:
            seen[label] += 1
            r["label"] = f"{label} {seen[label]}"


def row_label(entry: Equipment, library: Library) -> str:
    """The name Parts gives equipment ``entry``: its role, or else its part's category."""
    part = library.get(entry.part_id) if entry.part_id else None
    return label_of(entry.role, category_of(entry.role, part))


def row_names(equipment: Iterable[Equipment], library: Library) -> dict[str, str]:
    """Each equipment row's name as Parts gives it, by id, numbered where rows share a label."""
    rows = [{"id": e.id, "label": row_label(e, library)} for e in equipment]
    numbered_labels(rows)
    return {r["id"]: r["label"] for r in rows}
