"""Save an edited library as a local version of an installed one (ADR 0018).

A local version is `<base>+local.<n>`. It carries the base version's other files unchanged
(for example `device-db/`), keeps the base installed for rollback, and becomes the active
version. The edits come from the edit operations or a CSV import; this module only saves.
"""

from __future__ import annotations

import getpass
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any

import yaml

import bomgen
from bomgen.bundle.container import sha256
from bomgen.io.errors import InputError
from bomgen.io.loader import load_library
from bomgen.library_store.device_db import DeviceRecord, load_device_records, parse_device_records
from bomgen.library_store.diff import LibraryDiff, diff_libraries, parse_library
from bomgen.library_store.edit import Insert, Remove, SetValue, apply_edits
from bomgen.library_store.errors import LibraryPackageError, RefusalKind
from bomgen.library_store.manifest import FORMAT_VERSION, LIBRARY_FILE, Manifest
from bomgen.library_store.package import PackageContents
from bomgen.library_store.records import apply_record_edits, changed_records, write_records
from bomgen.library_store.service import validate_library
from bomgen.library_store.store import LibraryStore
from bomgen.library_store.versions import Version
from bomgen.models.library import SOURCED_FIELDS, Library

# Who last changed a part, when and why (ADR 0037): written by the save, never a change itself
# but for a note the edits gave the part (ADR 0037 amendment, M174)
CHANGE_FIELDS = ("changed_by", "changed_on", "note")


@dataclass(frozen=True)
class LocalSave:
    """The version written, the version it started from, and what changed against it."""

    manifest: Manifest
    previous: str
    diff: LibraryDiff


def dump_library(library: Library) -> bytes:
    """The `library.yaml` bytes of a library; loading them again gives an equal library."""
    data = library.model_dump(mode="json", exclude_none=True)
    for device in data["devices"]:  # ADR 0037 defaults, left out so older apps read the file
        if device.get("state") == "released":
            del device["state"]
        if not device.get("sources"):
            device.pop("sources", None)
        if not device.get("tags"):  # plan M81
            device.pop("tags", None)
    return yaml.safe_dump(data, sort_keys=False, allow_unicode=True).encode("utf-8")


def save_local_version(
    store: LibraryStore,
    name: str,
    library: Library,
    *,
    base: str | None = None,
    records: Mapping[str, DeviceRecord] | None = None,
    note: str = "",
) -> LocalSave:
    """Install `library` as the next local version of `name` and make it active.

    `base` is the installed version the edits started from (default: the active one).
    `records`, when given, are the device-database records the version holds instead of the
    base's (see `records.write_records`). Raises
    `LibraryPackageError` with `NO_CHANGES` when `library` equals the base, and with
    `VALIDATION_FAILED` when it fails the loader's checks; the store is untouched either way.
    """
    base = base or store.active_version(name)
    if base is None:
        raise LibraryPackageError(f"library {name} is not installed", RefusalKind.NOT_INSTALLED)
    base_contents = store.read_version(name, base)
    try:
        base_library = load_library(store.library_file(name, base))
    except InputError as exc:
        raise LibraryPackageError(
            f"library {name} {base}: the installed library is damaged", RefusalKind.STORE_DAMAGED
        ) from exc

    unsourced = _unsourced(base_library, library)
    if unsourced:
        listed = "\n".join(f"  {line}" for line in unsourced)
        raise LibraryPackageError(
            f"the edits leave the library invalid:\n{listed}", RefusalKind.VALIDATION_FAILED
        )
    library = _stamped(base_library, library, note)

    # Compare dumps of both, so defaults the base file leaves out do not show as edits.
    old_bytes = dump_library(base_library)
    new_bytes = dump_library(library)
    old_files = {**base_contents.manifest.files, LIBRARY_FILE: sha256(old_bytes)}
    files = {**base_contents.files, LIBRARY_FILE: new_bytes}
    records_changed = 0
    if records is not None:
        base_records = parse_device_records(base_contents.files)
        records_changed = len(changed_records(base_records, records))
        files = write_records(files, records)
    digests = {member: sha256(data) for member, data in sorted(files.items())}
    new_library = parse_library(new_bytes)
    diff = diff_libraries(parse_library(old_bytes), new_library, old_files, digests)
    if diff.is_empty:
        raise LibraryPackageError(
            f"library {name}: nothing differs from {base}", RefusalKind.NO_CHANGES
        )

    manifest = Manifest(
        format_version=FORMAT_VERSION,
        name=name,
        version=str(next_local_version(store, name, Version.parse(base))),
        schema_version=base_contents.manifest.schema_version,
        min_app_version=_min_app_version(base_contents.manifest.min_app_version, library),
        release_notes=_release_notes(base, diff, records_changed, note),
        created=datetime.now(UTC).replace(microsecond=0),
        files=digests,
    )
    store.install(PackageContents(manifest, files, new_library), validate=validate_library)
    return LocalSave(manifest, base, diff)


def save_edits(
    store: LibraryStore,
    name: str,
    edits: Sequence[SetValue | Insert | Remove],
    *,
    record_edits: Sequence[SetValue | Insert | Remove] = (),
    base: str | None = None,
    note: str = "",
) -> LocalSave:
    """Apply `edits` to the installed version `base` (default: the active one) and save the result.

    `record_edits` edit its device-database records (`records.apply_record_edits`). Problems
    with either come back as one `VALIDATION_FAILED` refusal listing each; the store is
    untouched.
    """
    base = base or store.active_version(name)
    if base is None:
        raise LibraryPackageError(f"library {name} is not installed", RefusalKind.NOT_INSTALLED)
    try:
        current = load_library(store.library_file(name, base))
    except InputError as exc:
        raise LibraryPackageError(
            f"library {name} {base}: the installed library is damaged", RefusalKind.STORE_DAMAGED
        ) from exc
    result = apply_edits(current, edits)
    records = None
    problems = list(result.problems)
    if record_edits:
        edited = apply_record_edits(load_device_records(store, name, base), record_edits)
        records = edited.records
        problems += edited.problems
    if result.library is None or problems:
        listed = "\n".join(f"  {p.location}: {p.message}" for p in problems)
        raise LibraryPackageError(
            f"the edits leave the library invalid:\n{listed}", RefusalKind.VALIDATION_FAILED
        )
    return save_local_version(store, name, result.library, base=base, records=records, note=note)


def _unsourced(base: Library, library: Library) -> list[str]:
    """Each sized field whose value the edits set or changed while its source stayed as it
    was (ADR 0037 item 4)."""
    found: list[str] = []
    for device in library.devices:
        old = base.get(device.part_id)
        for name in SOURCED_FIELDS:
            value = getattr(device, name)
            if value in (None, []) or (old is not None and getattr(old, name) == value):
                continue
            if device.sources.get(name) == (old.sources.get(name) if old else None):
                found.append(
                    f"{device.part_id}: {name} changed without its source; give where the value "
                    "comes from (datasheet, contractor, measured or assumed)"
                )
    return found


def _stamped(base: Library, library: Library, note: str) -> Library:
    """`library` with who, when and the note written on each part the edits touched. A note
    the edits gave the part itself (a review sent back) is kept over the save's note, and is
    an edit on its own (ADR 0037 amendment, M174): the stamp is not written yet, so a note
    that differs from the base here is the edits'."""
    stamp = {
        "changed_by": _user(),
        "changed_on": date.today().isoformat(),
        "note": note.strip() or None,
    }
    data = library.model_dump(mode="json")
    for device in data["devices"]:
        old = base.get(device["part_id"])
        noted = old is not None and device["note"] != old.note
        if old is None or noted or _content(old.model_dump(mode="json")) != _content(device):
            own = device["note"]
            device.update(stamp)
            if noted or (old is None and own):
                device["note"] = own
    return Library.model_validate(data)


def _content(device: Mapping[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in device.items() if k not in CHANGE_FIELDS}


def _user() -> str | None:
    try:
        return getpass.getuser()
    except OSError:  # no login name in the environment
        return None


def _min_app_version(base: str, library: Library) -> str:
    """The base's requirement, raised to this app when the library uses ADR 0037 fields,
    or function tags (plan M81), which older apps refuse (ADR 0037 item 8)."""
    uses = any(
        d.state != "released"
        or d.sources
        or d.tags  # plan M81
        or any(getattr(d, f) is not None for f in CHANGE_FIELDS)
        for d in library.devices
    )
    if uses and Version.parse(bomgen.__version__) > Version.parse(base):
        return bomgen.__version__
    return base


def next_local_version(store: LibraryStore, name: str, base: Version) -> Version:
    release = base.base
    used = [
        parsed.local
        for parsed in map(Version.parse, store.versions(name))
        if parsed.base == release
    ]
    return release.with_local(max(used, default=0) + 1)


def _release_notes(base: str, diff: LibraryDiff, records_changed: int, note: str) -> str:
    counts = [
        (len(diff.added), "part", "added"),
        (len(diff.changed), "part", "changed"),
        (len(diff.removed), "part", "removed"),
        (len(diff.catalogues_changed), "catalogue", "changed"),
        (records_changed, "device record", "changed"),
    ]
    parts = [f"{n} {noun}{'s' if n != 1 else ''} {verb}" for n, noun, verb in counts if n]
    text = f"Local edit from {base}: {', '.join(parts)}."
    return f"{text}\n{note.strip()}" if note.strip() else text
