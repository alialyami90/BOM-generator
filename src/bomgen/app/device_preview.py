"""The Panel layout page (plan M24; docs/ui/screens.md "Panel layout").

The engine's ``device_preview`` as the screen reads it, with each unit named as Parts names
its row. Pins are written through the board's ``set_layout_overrides``, so the page also
carries the layout inputs they replace.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any, get_args

from bomgen.app.output import problems_of
from bomgen.app.substations import resolve
from bomgen.engine import names
from bomgen.engine.layout import IssueKind
from bomgen.engine.preview import device_preview
from bomgen.io.loader import LoadedSubstation
from bomgen.library_store.store import LibraryStore

LAYOUT_KINDS = frozenset(get_args(IssueKind))


def row_names(loaded: LoadedSubstation) -> dict[str, str]:
    """Each equipment row's name as Parts gives it, numbered where rows share a label
    (design ruling 4 of M135, docs/ui/components.md "Names of rows")."""
    return names.row_names(loaded.substation.equipment, loaded.library)


def unit_name(row: str, n: int, of: int) -> str:
    """A unit by its row's name; a unit of a row with several on a side adds "(1 of 2)"."""
    return f"{row} ({n} of {of})" if of > 1 else row


def device_preview_page(
    project_file: Path, substation_id: str, store: LibraryStore
) -> dict[str, Any]:
    """The preview of the saved substation, or why there is none (``reason``)."""
    found = resolve(project_file, substation_id, store)
    page: dict[str, Any] = {
        "problems": problems_of(project_file, found, store),
        "reason": None,
        "saved_at": datetime.fromtimestamp(found.file.stat().st_mtime, UTC).isoformat(),
    }
    loaded = found.source or found.loaded
    if loaded is None:
        count = len(found.problems)
        return page | {"reason": f"{count} error{'' if count == 1 else 's'} in the input files"}
    if not loaded.substation.equipment:  # a blank substation: nothing to lay out yet
        return page | {"blank": True}
    preview = device_preview(loaded).model_dump(mode="json")
    labels = row_names(loaded)
    for panel in preview["panels"]:
        for unit in panel["units"]:
            unit["label"] = labels.get(unit["device"], unit["device"])
            unit["name"] = unit_name(unit["label"], unit["n"], unit["of"])
    for issue in preview["issues"]:  # a check about an equipment row names it as its subject
        named = issue["label"]  # what the check is about, in words, as Checks prints it (M152)
        if issue["device"] is None and issue["subject"] in labels:
            issue["device"] = issue["subject"]
            if issue["kind"] not in LAYOUT_KINDS:  # the layout's own sentence names the device
                named = named or labels[issue["subject"]]
        if named:
            issue["message"] = f"{named}: {issue['message']}"
    layout = loaded.substation.layout.model_dump(mode="json", exclude_none=True)
    generated = any(p.generated for p in loaded.panels)  # pins reach only generated panels
    extra = {
        "generated": generated,
        "panel_files": len(loaded.panels),  # none yet: the screen offers to lay them out
        "overrides": layout["overrides"],
        "removed": layout["removed"],
        "reserved_u": loaded.spares.rack_u_reserved,  # the rack's reserve, as on the board
    }
    return page | preview | extra
