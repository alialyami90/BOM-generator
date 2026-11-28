"""The Loose material page: the substation's own list of items not mounted in a cabinet
(plan M18, ADRs 0020 and 0022). ``bomgen.io.loose_edit`` writes it; this module reads it
for the page, with each library part's make and model and the panels an item can name."""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from bomgen.app.substations import resolve
from bomgen.library_store.device_db import DeviceRecord, load_device_records
from bomgen.library_store.errors import LibraryPackageError
from bomgen.library_store.store import LibraryStore
from bomgen.models.project import Project


def loose_page(project_file: Path, substation_id: str, store: LibraryStore) -> dict[str, Any]:
    """The items in sheet order, the host panel, the sheet's name, the panels the sheet
    can be issued under (``host_options``) and an item can be fed from (``fed_options``:
    the generated cabinets, or every panel when none is generated), and the substation's
    library ``parts`` an item can name."""
    found = resolve(project_file, substation_id, store)
    page: dict[str, Any] = {
        "reason": None,
        "sheet_name": None,
        "title": None,
        "host_panel": None,
        "items": [],
        "host_options": [],
        "fed_options": [],
        "parts": [],
    }
    loaded = found.loaded or found.source
    if loaded is None:
        count = len(found.problems)
        page["reason"] = f"{count} error{'' if count == 1 else 's'} in the input files"
        return page
    substation = loaded.substation
    panels = [
        {"id": p.id, "name": p.cabinet_name, "sheet": p.sheet_name, "generated": p.generated}
        for p in loaded.panels
    ]
    generated = [p for p in panels if p["generated"]]
    records = _records(loaded.project, store)
    page |= {
        "sheet_name": substation.output.sheet_names.loose_material,
        "host_options": panels,
        "fed_options": generated or panels,
        "parts": [
            {
                "part_id": d.part_id,
                "make": d.make,
                "model": d.model,
                "category": d.category.value,
                "data_quality": records[d.part_id].verified if d.part_id in records else None,
            }
            for d in loaded.library.devices
        ],
    }
    material = substation.loose_material
    if material is None:
        return page
    page |= {"title": material.title, "host_panel": material.host_panel}
    for item in material.items:
        part = loaded.library.get(item.part_id) if item.part_id else None
        page["items"].append(
            {
                **item.model_dump(mode="json"),
                "make": part.make if part else None,
                "model": part.model if part else None,
                "ordering_code": part.ordering_code if part else None,
            }
        )
    return page


def _records(project: Project, store: LibraryStore) -> Mapping[str, DeviceRecord]:
    """The installed library's device records (their data quality); none for a library
    loaded from a file, or when the records cannot be read."""
    if project.library.file is not None:
        return {}
    try:
        return load_device_records(store, project.library.name, project.library.version)
    except (LibraryPackageError, OSError):
        return {}
