"""Revision comparison with the previous issue (spec: Output requirements, OUT-8; plan
M7, Q10; ADR 0016).

Reads the BOM tables of a previously issued workbook and marks the cells of the new
build whose written value differs, as yellow highlighting on top of the panel files'
``revision.highlight``. Rows match by tag; rows without one match under the tag above
them, first by description, then in order.
"""

import hashlib
import json
import re
import zipfile
from collections import defaultdict
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path, PurePath

import openpyxl
from openpyxl.utils.exceptions import InvalidFileException

from bomgen.io.errors import InputError, Issue
from bomgen.io.loader import LoadedSubstation
from bomgen.models.bom import BomLine, BomTable, BuildResult, Column, QtySum
from bomgen.models.project import SheetNames
from bomgen.models.report import (
    PreviousIssue,
    PreviousTable,
    RevisionChange,
    RevisionKind,
    RevisionReport,
)
from bomgen.models.substation import IssueRecord

# The panel BOM column headers A-G (spec: Columns of a panel BOM).
BOM_HEADERS = (
    "SR.NO",
    "ITEM DESIGNATION",
    "DESCRIPTION",
    "QUANTITY",
    "MAKE",
    "MODEL",
    "ORDERING CODE",
)
COLUMNS: tuple[Column, ...] = ("B", "C", "D", "E", "F", "G", "H")
LOOSE_SHEET = SheetNames().loose_material

Cells = dict[Column, str]
_Key = Callable[[Cells, str], tuple[str, ...] | None]


def file_sha256(path: Path) -> str:
    """The SHA-256 of ``path``'s bytes, as an issue record keeps it (ADR 0036)."""
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 16), b""):
            digest.update(block)
    return digest.hexdigest()


def inputs_sha256(loaded: LoadedSubstation, *, marks_cleared: bool = False) -> str:
    """The SHA-256 of what ``loaded``'s build reads (plan G11): the substation less its
    issue records, its register entries, the project's own settings, the panels, the
    library and the logo. A value at its default is left out, so a field a later version
    adds is no edit. ``marks_cleared``: as it stands once an issue has taken the rows
    marked for it (plan M79)."""
    substation = loaded.substation
    if marks_cleared:
        substation = substation.model_copy(update={"revision_marks": []})
    project = loaded.project
    inputs = {
        "substation": substation.model_dump(exclude={"issues"}, exclude_defaults=True),
        "documents": {
            key: entry.model_dump(exclude_defaults=True) for key, entry in loaded.documents.items()
        },
        "project": project.model_dump(exclude={"documents", "substations"}, exclude_defaults=True),
        "panels": [panel.model_dump(exclude_defaults=True) for panel in loaded.panels],
        "library": loaded.library.model_dump(exclude_defaults=True),
        "logo": file_sha256(loaded.logo) if loaded.logo is not None else None,
    }
    text = json.dumps(inputs, sort_keys=True, default=_plain)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _plain(value: object) -> object:
    """A value JSON lacks, in a form that is the same in every run: a set sorted."""
    if isinstance(value, set | frozenset):
        return sorted(value, key=str)
    if isinstance(value, PurePath):
        return value.as_posix()
    return str(value)


def edited_since(loaded: LoadedSubstation, record: IssueRecord) -> bool | None:
    """Whether ``loaded``'s inputs differ from those ``record`` was issued from; None for a
    record from before plan G11, which keeps no fingerprint."""
    if record.inputs_sha256 is None:
        return None
    return record.inputs_sha256 != inputs_sha256(loaded)


def previous_from_record(loaded: LoadedSubstation) -> tuple[PreviousIssue | None, str | None]:
    """The latest recorded issue's workbook (ADR 0036), when its file is there and its
    hash matches; otherwise no previous issue and the warning that says why."""
    if not loaded.substation.issues:
        return None, None
    warning = record_warning(loaded)
    if warning is not None:
        return None, warning
    return read_previous_issue(loaded.file.parent / loaded.substation.issues[-1].file), None


def record_warning(loaded: LoadedSubstation) -> str | None:
    """Why the latest recorded issue's workbook can't be compared with: missing or changed
    since it was issued; None when it can, or nothing is recorded."""
    if not loaded.substation.issues:
        return None
    record = loaded.substation.issues[-1]
    path = loaded.file.parent / record.file
    if not path.is_file():
        reason = "is not there"
    elif file_sha256(path) != record.sha256:
        reason = "has changed since it was issued"
    else:
        return None
    return (
        f"Rev {record.rev}'s recorded file {record.file.as_posix()} {reason}; "
        "choose the previous issue to compare with."
    )


def next_rev(rev: str) -> str | None:
    """The revision after ``rev`` in its own form (plan M170): a number keeps its width
    ("02" to "03"), letters before it stay ("P1" to "P2"), and one letter goes to the next
    ("A" to "B"). None for any other form, or "Z": the engineer types the next one."""
    match = re.fullmatch(r"([A-Za-z]*)([0-9]+)", rev)
    if match:
        head, number = match.groups()
        return f"{head}{int(number) + 1:0{len(number)}d}"
    if re.fullmatch(r"[A-Ya-y]", rev):
        return chr(ord(rev) + 1)
    return None


def read_previous_issue(path: Path) -> PreviousIssue:
    """Every BOM table of the workbook at ``path``, from the values Excel last saved."""
    try:
        book = openpyxl.load_workbook(path, read_only=True, data_only=True)
    except (OSError, KeyError, zipfile.BadZipFile, InvalidFileException) as error:
        message = f"not a readable .xlsx workbook ({error})"
        raise InputError([Issue(file=path, location="", message=message)]) from None
    try:
        sheets = {}
        for sheet in book.worksheets:
            tables = tuple(_tables(sheet.iter_rows(max_col=8, values_only=True)))
            if tables:
                sheets[sheet.title] = tables
    finally:
        book.close()
    return PreviousIssue(source=path.name, sheets=sheets)


def _tables(rows: Iterator[tuple[object, ...]]) -> Iterator[PreviousTable]:
    """A table starts at a BOM header row; its rows are those with a description."""
    current: list[Cells] | None = None
    for values in rows:
        text = [_text(value) for value in (*values, *(None,) * 8)[:8]]
        if tuple(text[:7]) == BOM_HEADERS:
            if current is not None:
                yield PreviousTable(rows=tuple(current))
            current = []
        elif current is not None and text[2]:
            current.append(dict(zip(COLUMNS, text[1:], strict=True)))
    if current is not None:
        yield PreviousTable(rows=tuple(current))


def _text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return str(value).replace("\r\n", "\n").strip()


def compare_with_previous(
    result: BuildResult, previous: PreviousIssue, *, loose_sheet: str = LOOSE_SHEET
) -> tuple[BuildResult, RevisionReport]:
    """``result`` with changed and added cells marked, and the list of changes.

    The loose-material table is compared with the previous issue's ``loose_sheet``; an
    issue from before ADR 0020 has none, so it is the second table on the host's sheet.
    """
    sheets = {panel.panel_id: panel.sheet_name for panel in result.panels}
    changes: list[RevisionChange] = []
    used: set[tuple[str, int]] = set()

    def against(table: BomTable, sheet: str, index: int) -> tuple[BomLine, ...]:
        tables = previous.sheets.get(sheet, ())
        before = tables[index].rows if index < len(tables) else ()
        used.add((sheet, index))
        lines, found = _compare_table(table.lines, before, sheet)
        changes.extend(found)
        return lines

    panels = tuple(
        panel.model_copy(update={"lines": against(panel, panel.sheet_name, 0)})
        for panel in result.panels
    )
    loose = result.loose
    if loose is not None:
        if loose_sheet in previous.sheets:
            lines = against(loose, loose_sheet, 0)
        else:
            lines = against(loose, sheets[loose.host_panel], 1)
        loose = loose.model_copy(update={"lines": lines})
    for sheet, tables in previous.sheets.items():
        for index, table in enumerate(tables):
            if (sheet, index) not in used:
                changes.extend(_removed(sheet, table.rows, range(len(table.rows))))
    marked = result.model_copy(update={"panels": panels, "loose": loose})
    return marked, RevisionReport(previous=previous.source, changes=tuple(changes))


def _compare_table(
    lines: Sequence[BomLine], before: Sequence[Cells], sheet: str
) -> tuple[tuple[BomLine, ...], list[RevisionChange]]:
    now = [_cells(line) for line in lines]
    pairs = _match(now, before)
    out: list[BomLine] = []
    changes: list[RevisionChange] = []
    anchors = _anchors(now)
    for index, (line, cells) in enumerate(zip(lines, now, strict=True)):
        old = pairs.get(index)
        if old is None:
            kind, columns = RevisionKind.ADDED, frozenset(COLUMNS)
        else:
            columns = frozenset(c for c in COLUMNS if cells[c] != before[old][c])
            kind = RevisionKind.CHANGED
        if columns:
            out.append(line.model_copy(update={"revised": line.revised | columns}))
            change = RevisionChange(
                sheet=sheet,
                kind=kind,
                tag=anchors[index] or None,
                description=line.description,
                columns=columns if kind is RevisionKind.CHANGED else frozenset(),
            )
            changes.append(change)
        else:
            out.append(line)
    gone = sorted(set(range(len(before))) - set(pairs.values()))
    changes.extend(_removed(sheet, before, gone))
    return tuple(out), changes


def _removed(sheet: str, rows: Sequence[Cells], indexes: Sequence[int]) -> list[RevisionChange]:
    anchors = _anchors(rows)
    return [
        RevisionChange(
            sheet=sheet,
            kind=RevisionKind.REMOVED,
            tag=anchors[i] or None,
            description=rows[i]["C"],
        )
        for i in indexes
    ]


def _cells(line: BomLine) -> Cells:
    """The B-H text the writer puts on ``line``'s row; a kit child's tag cell is merged
    under its parent's."""
    qty = line.qty
    return {
        "B": "" if line.parent is not None else _text(line.tag),
        "C": _text(line.description),
        "D": _text(qty.value if isinstance(qty, QtySum) else qty),
        "E": _text(line.make),
        "F": _text(line.model),
        "G": _text(line.ordering_code),
        "H": _text(line.hwio or None),
    }


def _anchors(rows: Sequence[Cells]) -> list[str]:
    """Each row's own tag, or the last tag above it."""
    anchors, tag = [], ""
    for cells in rows:
        tag = cells["B"] or tag
        anchors.append(tag)
    return anchors


def _match(now: Sequence[Cells], before: Sequence[Cells]) -> dict[int, int]:
    """Current row → previous row: tagged rows by tag and occurrence; untagged rows
    under the same tag by description and occurrence, then the rest in order."""
    pairs: dict[int, int] = {}
    for key in (_tag_key, _description_key, _order_key):
        free = defaultdict(list)
        for index, key_value in _keys(before, key, set(pairs.values())):
            free[key_value].append(index)
        for index, key_value in _keys(now, key, set(pairs)):
            if free.get(key_value):
                pairs[index] = free[key_value].pop(0)
    return pairs


def _keys(
    rows: Sequence[Cells], key: _Key, taken: set[int]
) -> Iterator[tuple[int, tuple[str, ...]]]:
    seen: defaultdict[tuple[str, ...], int] = defaultdict(int)
    anchors = _anchors(rows)
    for index, cells in enumerate(rows):
        if index in taken:
            continue
        base = key(cells, anchors[index])
        if base is None:
            continue
        seen[base] += 1
        yield index, (*base, str(seen[base]))


def _tag_key(cells: Cells, anchor: str) -> tuple[str, ...] | None:
    return ("tag", cells["B"]) if cells["B"] else None


def _description_key(cells: Cells, anchor: str) -> tuple[str, ...] | None:
    return None if cells["B"] else ("description", anchor, cells["C"])


def _order_key(cells: Cells, anchor: str) -> tuple[str, ...] | None:
    return None if cells["B"] else ("order", anchor)


def render_revisions(report: RevisionReport) -> str:
    """One line per change, then the counts."""
    lines = []
    for change in report.changes:
        parts = [
            change.sheet,
            change.tag or "",
            change.description,
            ",".join(sorted(change.columns)),
        ]
        lines.append(f"{change.kind.value:<7}  " + "  ".join(p for p in parts if p))
    counts = ", ".join(
        f"{sum(1 for c in report.changes if c.kind is kind)} {kind.value}" for kind in RevisionKind
    )
    lines.append(f"against {report.previous}: {counts}")
    return "\n".join(lines)


def change_list(
    loaded: LoadedSubstation, result: BuildResult, report: RevisionReport | None
) -> list[dict[str, str | None]]:
    """What the next issue changes, to read before Build as issued writes (plan M79): the
    compare's changes, then each row marked as revised with its reason."""
    rows: list[dict[str, str | None]] = [
        {
            "kind": change.kind.value,
            "sheet": change.sheet,
            "tag": change.tag,
            "description": change.description.split("\n")[0],
            "detail": ",".join(sorted(change.columns)) or None,
        }
        for change in (report.changes if report else ())
    ]
    tables: dict[str | None, tuple[str, BomTable]] = {
        p.panel_id: (p.sheet_name, p) for p in result.panels
    }
    if result.loose is not None:
        tables[None] = (loaded.substation.output.sheet_names.loose_material, result.loose)
    for mark in loaded.substation.revision_marks:
        sheet, table = tables.get(mark.panel_id, (mark.panel_id or "", None))
        line = next((x for x in table.lines if x.tag == mark.tag), None) if table else None
        detail = mark.reason or ""
        if line is None:
            detail = f"{detail} (the row is no longer on the sheet)".strip()
        rows.append(
            {
                "kind": "marked",
                "sheet": sheet,
                "tag": mark.tag,
                "description": line.description.split("\n")[0] if line else "",
                "detail": detail or None,
            }
        )
    return rows
