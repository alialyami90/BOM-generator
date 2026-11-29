"""Expand a panel's device instances into tagged rows (spec: Data model and generation
order, step 1)."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from bomgen.engine.errors import EngineError
from bomgen.engine.tags import DEFAULT_TAGGING, device_tags, first_number
from bomgen.models.library import DeviceType, Library
from bomgen.models.panel import DeviceInstance, Lan, Panel
from bomgen.models.substation import Tagging


@dataclass(frozen=True)
class DeviceRow:
    """One device instance of a panel with its tags resolved."""

    device: DeviceType
    instance: DeviceInstance
    lan: Lan | None
    tag: str | None
    unit_tags: tuple[str | None, ...]

    @property
    def alarmed(self) -> bool:
        """Whether the row's branch MCBs carry an aux contact: the row's choice, else the
        library's (plan M58)."""
        own = self.instance.alarm_on_branch_mcb
        return self.device.alarm_on_branch_mcb if own is None else own


def expand_devices(
    panel: Panel,
    library: Library,
    instances: Sequence[DeviceInstance] | None = None,
    *,
    tagging: Tagging = DEFAULT_TAGGING,
) -> tuple[DeviceRow, ...]:
    """Tag ``instances`` (default: the panel's devices) in order, numbering per level, type
    and side across rows (ADR 0030); a row's ``first_nn`` restarts the count (ADR 0013).
    ``tagging`` is the design basis's (ADR 0031)."""
    used: Counter[tuple[str | None, str | None, str | None]] = Counter()
    rows: list[DeviceRow] = []
    for instance in panel.devices if instances is None else instances:
        device = lookup(library, instance.part_id)
        lan = instance.lan or panel.lan
        key = (instance.tag_type or device.tag_type, device.purdue_level, lan)
        first = first_number(device, tagging)
        start = next_free = first + used[key]
        if instance.first_nn is not None:
            if instance.first_nn < first:
                raise EngineError(
                    f"{panel.cabinet_name}: {_name(device)} has First number "
                    f"{instance.first_nn}, below {first}, the first number of its level. "
                    "Raise it or clear it."
                )
            if instance.first_nn < next_free:
                raise EngineError(
                    f"{panel.cabinet_name}: {_name(device)} has First number "
                    f"{instance.first_nn}, which repeats numbers already used in the panel. "
                    f"The next free number is {next_free}."
                )
            start = instance.first_nn
        tags = device_tags(
            device,
            prefix=panel.tag_prefix,
            lan=lan,
            qty=instance.qty,
            start=start,
            override=instance.tag,
            tag_type=instance.tag_type,
            side_letters=tagging.side_letters,
        )
        used[key] = start - first + instance.qty
        rows.append(DeviceRow(device, instance, lan, tags.row, tags.units))
    return tuple(rows)


def lookup(library: Library, part_id: str) -> DeviceType:
    """The library record for ``part_id``; the loader has already checked it exists."""
    device = library.get(part_id)
    if device is None:
        raise EngineError(f'"{part_id}" is not in this library. Pick another part.')
    return device


def _name(device: DeviceType) -> str:
    """A part as the screens name it: its make and model, the id where it has no model."""
    return f"{device.make or ''} {device.model or device.part_id}".strip()


def describe(device: DeviceType, lan: Lan | None, purpose: str | None) -> str:
    """BOM column C from the device's description template."""
    level = device.purdue_level.value if device.purdue_level else ""
    return device.description_template.format(
        lan=lan or "", level=level, purpose=purpose or ""
    ).strip()
