"""The Library's Devices list (plan N2): each part with the fields the list shows, searches,
filters and sorts, and no others (docs/ui/screens.md "Library list: search, filters and
sort", "The list's field set"). The page computes the rows' text, the chips and their counts
from these fields."""

import re
from collections.abc import Mapping
from typing import Any

from bomgen.app.library_detail import assumed_figures
from bomgen.library_store.alternatives import alternative_of
from bomgen.library_store.device_db import DeviceRecord
from bomgen.models.library import Category, DeviceType, Library

_PLACEHOLDER = re.compile(r"\s*\{\w+\}")


def list_parts(library: Library, records: Mapping[str, DeviceRecord]) -> list[dict[str, Any]]:
    """The library's parts in its own order, each as the list's 22 fields."""
    original_of = alternative_of(library)
    return [_part(device, records.get(device.part_id), original_of) for device in library.devices]


def _part(
    device: DeviceType, record: DeviceRecord | None, original_of: Mapping[str, str]
) -> dict[str, Any]:
    ports = [
        group.model_dump(mode="json", include={"count", "speed", "media", "kind"})
        for group in device.ports
    ]
    total = sum(group.count for group in device.ports)
    return {
        "part_id": device.part_id,
        "make": device.make,
        "model": device.model,
        "ordering_code": device.ordering_code,
        "description": " ".join(_PLACEHOLDER.sub("", device.description_template).split()),
        "category": device.category.value,
        "purdue_level": device.purdue_level.value if device.purdue_level else None,
        "tier": device.tier,
        "original": original_of.get(device.part_id),
        "state": device.state,
        "tags": list(device.tags),
        "supply_type": device.supply_type.value if device.supply_type else None,
        "voltage_v": device.voltage_v,
        "power_supplies": device.power_supplies,
        "unit_power_w": device.unit_power_w,
        "ports": ports,
        # the number the "N-port" tag carries (data/library/build.py): none on an SFP
        "port_total": total if total and device.category is not Category.SFP else None,
        "height_u": device.height_u,
        "operating_temp_c": device.operating_temp_c.model_dump(mode="json")
        if device.operating_temp_c
        else None,
        "verified": record.verified if record else None,
        "has_alternatives": bool(record and record.alternatives),
        "assumed": assumed_figures(device),  # plan N19: the Assumed mark names them
    }
