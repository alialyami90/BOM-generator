"""The Library detail pane (plan N19): the figures the engine sizes with, each with where the
model says it comes from (docs/ui/components.md "Figures the engine uses"), the parts that
bring a part, and where the projects Home lists use it ("Where used"). The page formats the
sources; it computes nothing."""

from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from bomgen.app.projects import load_with_issues, project_only
from bomgen.engine.names import row_names
from bomgen.io.errors import InputError
from bomgen.io.loader import LoadedSubstation
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.store import LibraryStore
from bomgen.models.library import DeviceType, Library, PortGroup, PortKind, PortUse, SupplyType

MINUS = "\u2212"
TIMES = "\u00d7"
# The sized figures by the words the pane and the list's Assumed mark use (ADR 0037).
SOURCED_WORDS = {
    "unit_power_w": "rated power",
    "inrush_a": "inrush",
    "input_v_max": "highest input voltage",
    "height_u": "mounting",
    "ports": "ports",
}
NOT_GIVEN = ["Not given"]


def _n(value: float) -> str:
    return f"{value:g}"


def _deg(value: float) -> str:
    return f"{MINUS}{_n(-value)}" if value < 0 else _n(value)


def _row(
    device: DeviceType,
    key: str,
    label: str,
    value: list[str] | None,
    sourced: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    """One figure; ``value`` None is a figure the part should give and does not."""
    is_set = (
        value is not None and sourced is not None and getattr(device, sourced) not in (None, [])
    )
    source = device.sources.get(sourced) if is_set and sourced else None  # type: ignore[call-overload]
    return {
        "key": key,
        "label": label,
        "value": value if value is not None else NOT_GIVEN,
        "source": source.model_dump(mode="json") if source else None,
        "sized": is_set and source is None,  # a sized figure with no source: "No source"
        "missing": value is None,
        "note": note if is_set else None,
    }


def _ports(group: PortGroup) -> str:
    what = (
        "SFP slot" if group.kind is PortKind.SFP_SLOT else group.media.value if group.media else ""
    )
    use = {PortUse.UPLINK: ", uplink", PortUse.IED: ", for IEDs"}.get(group.usable_for, "")
    return f"{group.count} {TIMES} {group.speed.value} {what}".rstrip() + use


def part_figures(device: DeviceType) -> list[dict[str, Any]]:
    """The figures of the pane, in the design's order: each the part gives, and the input
    range, inrush and mounting of a powered part (the supply check, the branch MCB and the
    layout read them) as "Not given" when it lacks them."""
    powered = not device.excluded_from_power
    rows = []
    watts = f"{_n(device.unit_power_w)} W" if device.unit_power_w is not None else None
    if powered and watts and device.load_type:
        power = [f"{watts}, {device.load_type.value.lower()}"]
    else:
        power = [
            f"{watts}, left out of the power total" if watts else "Left out of the power total"
        ]
    rows.append(_row(device, "power", "Rated power", power, "unit_power_w"))
    if device.supply_type is not None:
        kind = "DC" if device.supply_type is SupplyType.VDC else "AC"
        supply = f"{device.voltage_v} V {kind}" if device.voltage_v else kind
        if device.power_supplies:
            plural = "supply" if device.power_supplies == 1 else "supplies"
            supply += f", {device.power_supplies} {plural}"
        rows.append(_row(device, "supply", "Supply", [supply]))
    low, high = device.input_v_min, device.input_v_max
    if low is not None or high is not None or powered:
        value = None  # a powered part that gives neither end
        if low is not None and high is not None:
            value = [f"{_n(low)} to {_n(high)} V"]
        elif low is not None:
            value = [f"{_n(low)} V or more"]
        elif high is not None:
            value = [f"up to {_n(high)} V"]
        rows.append(
            _row(device, "range", "Input range", value, "input_v_max", "for the highest value")
        )
    if device.inrush_a is not None or powered:
        inrush = None
        if device.inrush_a is not None:
            ms = f" for {_n(device.inrush_ms)} ms" if device.inrush_ms is not None else ""
            inrush = [f"{_n(device.inrush_a)} A{ms}"]
        rows.append(_row(device, "inrush", "Inrush", inrush, "inrush_a"))
    if device.height_u is not None or powered:
        height = device.height_u
        mount = None if height is None else ["DIN rail"] if height == 0 else [f"Rack, {height} U"]
        rows.append(_row(device, "mount", "Mounting", mount, "height_u"))
    if device.ports:
        rows.append(_row(device, "ports", "Ports", [_ports(g) for g in device.ports], "ports"))
    if device.cores is not None:
        rows.append(_row(device, "cores", "Fibre cores", [str(device.cores)]))
    if device.operating_temp_c is not None:
        t = device.operating_temp_c
        rows.append(
            _row(device, "temp", "Temperature", [f"{_deg(t.min)} to {_deg(t.max)} \u00b0C"])
        )
    return rows


def assumed_figures(device: DeviceType) -> list[str]:
    """The sized figures whose source is assumed, in words, for the list's Assumed mark."""
    return [
        words
        for name, words in SOURCED_WORDS.items()
        if (source := device.sources.get(name)) is not None  # type: ignore[call-overload]
        and source.kind == "assumed"
    ]


def brought_by(library: Library, part_id: str) -> list[str]:
    """The parts whose children or loose parts include ``part_id``, in the library's order."""
    return [
        d.part_id
        for d in library.devices
        if any(c.part_id == part_id for c in d.children)
        or any(item.part_id == part_id for item in d.loose_items)
    ]


# -- Where used --


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def _substation_uses(loaded: LoadedSubstation) -> dict[str, list[dict[str, str]]]:
    """Every place in the substation that names a part, by part id, in the screens' words
    and with the route that opens it."""
    uses: dict[str, list[dict[str, str]]] = {}

    def add(part_id: str, text: str, go: str) -> None:
        uses.setdefault(part_id, []).append({"text": text, "go": go})

    sub = loaded.substation
    names = row_names(sub.equipment, loaded.library)
    for row in sub.equipment:
        if row.part_id:
            add(row.part_id, f"Parts: {names[row.id]}", f"#/parts/{row.id}")
        for choice in row.sfp:
            if choice.part_id:
                add(choice.part_id, f"Parts: {names[row.id]}, SFP", f"#/parts/{row.id}")
    for panel in loaded.panels:
        # a generated panel's rows are the Parts rows; a mirror's are its source panel's
        if panel.generated or "mirror_of" in read_yaml(loaded.panel_files[panel.id]).data:
            continue
        counts = Counter(d.part_id for d in panel.devices)
        for part_id, n in counts.items():
            text = f"{panel.cabinet_name}, hand-written: {_plural(n, 'device')}"
            add(part_id, text, f"#/panels/{panel.id}/devices")
    if sub.loose_material is not None:
        loose = Counter(
            part_id
            for item in sub.loose_material.items
            for part_id in [item.part_id, *item.children]
            if part_id
        )
        for part_id, n in loose.items():
            add(part_id, f"Loose material: {_plural(n, 'item')}", "#/loose")
    if sub.spares_list is not None:
        spares = Counter(extra.part_id for extra in sub.spares_list.extra if extra.part_id)
        for part_id, n in spares.items():
            add(part_id, f"Spares: {_plural(n, 'item')}", "#/spares")
    return uses


def _name_in(file: Path) -> str:
    """A substation's name as written, so one that does not load keeps it."""
    try:
        data = read_yaml(file).data
    except InputError:
        return file.parent.name
    name = data.get("substation", {}).get("name") if isinstance(data, dict) else None
    return name if isinstance(name, str) and name else file.parent.name


def _project_usage(
    file: Path, store: LibraryStore, active: tuple[str, str] | None
) -> dict[str, Any]:
    loaded, issues = load_with_issues(file, store)
    project = loaded.project if loaded is not None else project_only(file)
    entry: dict[str, Any] = {
        "name": project.project.name if project else file.parent.name,
        "file": str(file),
        "folder": str(file.parent),
        "library": None,
        "problem": None,
        "substations": [],
    }
    if project is None:
        entry["problem"] = (
            "Its project file has errors, so its substations were not read. Open it from Home "
            "to see them."
        )
        return entry
    chosen = project.library
    if chosen.file is not None:
        entry["library"] = "its own library file"
    elif (chosen.name, chosen.version) != active:
        entry["library"] = f"{chosen.name} {chosen.version}"
    if loaded is not None:
        entry["substations"] = [
            {
                "id": s.substation.substation.id,
                "name": s.substation.substation.name,
                "problem": None,
                "uses": _substation_uses(s),
            }
            for s in loaded.substations
        ]
        return entry
    for path in project.substations:
        sub_file = file.parent / path
        folder = sub_file.parent.resolve()
        errors = sum(1 for i in issues if folder in i.file.resolve().parents)
        why = (
            f"Its files have {_plural(errors, 'error')}, so its rows were not read."
            if errors
            else "Another file of the project has errors, so its rows were not read."
        )
        entry["substations"].append(
            {
                "id": sub_file.parent.name,
                "name": _name_in(sub_file),
                "problem": f"{why} Open Checks there.",
                "uses": None,
            }
        )
    return entry


def part_usage(
    project_files: Iterable[Path], store: LibraryStore, active: tuple[str, str] | None
) -> dict[str, Any]:
    """Where every part is used in ``project_files`` (the projects Home lists): per project
    and substation, each part's places. A project or substation that does not load is listed
    with why and counted, never an error; ``active`` is the active library's name and
    version, so a project built with another says so."""
    projects = [_project_usage(file, store, active) for file in project_files]
    substations = [s for p in projects for s in p["substations"]]
    unreadable = sum(1 for s in substations if s["uses"] is None)
    unreadable += sum(1 for p in projects if p["problem"])
    return {
        "projects": projects,
        "counted": {
            "projects": len(projects),
            "substations": len(substations),
            "unreadable": unreadable,
        },
    }
