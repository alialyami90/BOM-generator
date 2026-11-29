"""Saving an edited library as a local version, and the .bomlib backup of it (ADR 0018)."""

from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml

from bomgen.bundle.container import MANIFEST_NAME, sha256
from bomgen.io.loader import load_library
from bomgen.library_store.edit import Insert, Remove, SetValue
from bomgen.library_store.errors import LibraryPackageError, RefusalKind
from bomgen.library_store.local import dump_library, save_edits, save_local_version
from bomgen.library_store.package import pack, read_package
from bomgen.library_store.store import LibraryStore
from bomgen.library_store.versions import Version
from bomgen.models.library import Library

ROOT = Path(__file__).parents[3]
EXAMPLE_LIBRARY = ROOT / "examples" / "library.yaml"
DEVICE_DB = ROOT / "data" / "device-db"


@pytest.fixture
def store(tmp_path: Path) -> LibraryStore:
    store = LibraryStore(tmp_path / "libraries")
    package = tmp_path / "psa-1.0.0.bomlib"
    pack(EXAMPLE_LIBRARY, package, name="psa", version="1.0.0", extra_dirs=[DEVICE_DB])
    store.import_package(package)
    return store


def _active(store: LibraryStore) -> Library:
    return load_library(store.library_file("psa"))


def _edited(library: Library, **changes: Any) -> Library:
    """The first device with `changes` applied, as a new library."""
    data = library.model_dump(mode="json")
    data["devices"][0].update(changes)
    return Library.model_validate(data)


def test_a_library_dumped_and_loaded_again_is_equal(tmp_path: Path) -> None:
    library = load_library(EXAMPLE_LIBRARY)
    file = tmp_path / "library.yaml"
    file.write_bytes(dump_library(library))

    assert load_library(file) == library


def test_the_dump_is_the_same_every_time() -> None:
    library = load_library(EXAMPLE_LIBRARY)

    assert dump_library(library) == dump_library(library)


def test_a_saved_edit_becomes_the_active_local_version_and_the_old_one_stays(
    store: LibraryStore,
) -> None:
    library = _active(store)
    edited = _edited(library, make="Acme")

    saved = save_local_version(store, "psa", edited)

    assert saved.manifest.version == "1.0.0+local.1"
    assert saved.previous == "1.0.0"
    assert store.active_version("psa") == "1.0.0+local.1"
    assert store.versions("psa") == ["1.0.0", "1.0.0+local.1"]
    assert _active(store).devices[0].make == "Acme"
    assert load_library(store.library_file("psa", "1.0.0")).devices[0].make != "Acme"


def test_the_saved_version_lists_what_changed(store: LibraryStore) -> None:
    library = _active(store)
    first = library.devices[0].part_id

    saved = save_local_version(store, "psa", _edited(library, make="Acme"), note="Ali's change")

    assert saved.diff.changed == {first: ["make"]}
    notes = saved.manifest.release_notes
    assert notes.startswith("Local edit from 1.0.0: 1 part changed")
    assert "Ali's change" in notes


def test_the_other_files_of_the_base_version_are_carried_over(store: LibraryStore) -> None:
    save_local_version(store, "psa", _edited(_active(store), make="Acme"))

    base = store.root / "psa" / "1.0.0"
    local = store.root / "psa" / "1.0.0+local.1"
    names = sorted(p.relative_to(base).as_posix() for p in base.rglob("*") if p.is_file())
    assert sorted(p.relative_to(local).as_posix() for p in local.rglob("*") if p.is_file()) == names
    assert (local / "device-db" / "network.yaml").read_bytes() == (
        base / "device-db" / "network.yaml"
    ).read_bytes()


def test_the_manifest_checksums_match_the_files(store: LibraryStore) -> None:
    saved = save_local_version(store, "psa", _edited(_active(store), make="Acme"))

    folder = store.root / "psa" / "1.0.0+local.1"
    assert set(saved.manifest.files) == {
        p.relative_to(folder).as_posix()
        for p in folder.rglob("*")
        if p.is_file() and p.name != MANIFEST_NAME
    }
    for name, digest in saved.manifest.files.items():
        assert sha256((folder / name).read_bytes()) == digest


def test_the_manifest_keeps_the_schema_and_app_requirements_of_the_base(
    store: LibraryStore,
) -> None:
    base = store.manifest("psa", "1.0.0")

    saved = save_local_version(store, "psa", _edited(_active(store), make="Acme"))

    assert saved.manifest.name == "psa"
    assert saved.manifest.schema_version == base.schema_version
    assert saved.manifest.min_app_version == base.min_app_version


def test_the_next_edit_takes_the_next_local_number(store: LibraryStore) -> None:
    first = save_local_version(store, "psa", _edited(_active(store), make="One"))
    second = save_local_version(store, "psa", _edited(_active(store), make="Two"))

    assert (first.manifest.version, second.manifest.version) == (
        "1.0.0+local.1",
        "1.0.0+local.2",
    )
    assert second.previous == "1.0.0+local.1"


def test_an_edit_starting_from_the_release_takes_a_number_that_is_not_in_use(
    store: LibraryStore,
) -> None:
    save_local_version(store, "psa", _edited(_active(store), make="One"))

    again = save_local_version(store, "psa", _edited(_active(store), make="Two"), base="1.0.0")

    assert again.manifest.version == "1.0.0+local.2"
    assert again.previous == "1.0.0"


def test_a_version_orders_between_its_base_and_the_next_release(store: LibraryStore) -> None:
    saved = save_local_version(store, "psa", _edited(_active(store), make="One"))

    assert Version.parse("1.0.0") < Version.parse(saved.manifest.version) < Version.parse("1.0.1")


def test_a_change_to_a_brand_set_alone_is_a_change(store: LibraryStore) -> None:
    library = _active(store)
    data = library.model_dump(mode="json")
    brand = data["catalogue_brands"]["mcb"][0]
    brand["make"] = "Edited Make"
    edited = Library.model_validate(data)

    saved = save_local_version(store, "psa", edited)

    assert saved.diff.catalogues_changed == [f"mcb:{brand['id']}"]
    assert saved.manifest.release_notes.startswith("Local edit from 1.0.0:")
    assert "catalogue" in saved.manifest.release_notes


def test_saving_without_a_change_is_refused_and_writes_nothing(store: LibraryStore) -> None:
    with pytest.raises(LibraryPackageError) as caught:
        save_local_version(store, "psa", _active(store))

    assert caught.value.kind is RefusalKind.NO_CHANGES
    assert store.versions("psa") == ["1.0.0"]


def test_a_library_that_fails_the_loader_checks_is_refused_and_writes_nothing(
    store: LibraryStore,
) -> None:
    library = _active(store)
    data = library.model_dump(mode="json")
    data["devices"][0]["children"] = [{"part_id": "NO-SUCH-PART", "qty": 1}]
    broken = Library.model_validate(data)

    with pytest.raises(LibraryPackageError) as caught:
        save_local_version(store, "psa", broken)

    assert caught.value.kind is RefusalKind.VALIDATION_FAILED
    assert "NO-SUCH-PART" in str(caught.value)
    assert store.versions("psa") == ["1.0.0"]
    assert store.active_version("psa") == "1.0.0"


def test_saving_into_a_library_that_is_not_installed_is_refused(store: LibraryStore) -> None:
    with pytest.raises(LibraryPackageError) as caught:
        save_local_version(store, "other", _active(store))

    assert caught.value.kind is RefusalKind.NOT_INSTALLED
    with pytest.raises(LibraryPackageError) as caught:
        save_local_version(store, "psa", _active(store), base="9.9.9")
    assert caught.value.kind is RefusalKind.NOT_INSTALLED


def test_a_base_with_a_damaged_file_is_refused(store: LibraryStore) -> None:
    (store.root / "psa" / "1.0.0" / "device-db" / "network.yaml").write_text("changed")

    with pytest.raises(LibraryPackageError) as caught:
        save_local_version(store, "psa", _edited(_active(store), make="Acme"))

    assert caught.value.kind is RefusalKind.STORE_DAMAGED
    assert store.versions("psa") == ["1.0.0"]


def test_the_backup_of_an_edited_library_is_a_package_that_imports_elsewhere(
    tmp_path: Path, store: LibraryStore
) -> None:
    save_local_version(store, "psa", _edited(_active(store), make="Acme"))
    backup = tmp_path / "backup.bomlib"

    store.export_package("psa", "1.0.0+local.1", backup)

    contents = read_package(backup)
    assert contents.manifest.version == "1.0.0+local.1"
    other = LibraryStore(tmp_path / "other")
    other.import_package(backup)
    assert other.active_version("psa") == "1.0.0+local.1"
    assert load_library(other.library_file("psa")) == _active(store)
    assert (other.root / "psa" / "1.0.0+local.1" / "device-db" / "network.yaml").is_file()


def test_the_backup_is_the_same_bytes_every_time(tmp_path: Path, store: LibraryStore) -> None:
    store.export_package("psa", "1.0.0", tmp_path / "a.bomlib")
    store.export_package("psa", "1.0.0", tmp_path / "b.bomlib")

    assert (tmp_path / "a.bomlib").read_bytes() == (tmp_path / "b.bomlib").read_bytes()


def test_the_backup_of_a_missing_version_is_refused(tmp_path: Path, store: LibraryStore) -> None:
    with pytest.raises(LibraryPackageError) as caught:
        store.export_package("psa", "2.0.0", tmp_path / "x.bomlib")

    assert caught.value.kind is RefusalKind.NOT_INSTALLED


def test_the_backup_of_a_tampered_version_is_refused(tmp_path: Path, store: LibraryStore) -> None:
    (store.root / "psa" / "1.0.0" / "library.yaml").write_text("devices: []\n")

    with pytest.raises(LibraryPackageError) as caught:
        store.export_package("psa", "1.0.0", tmp_path / "x.bomlib")

    assert caught.value.kind is RefusalKind.STORE_DAMAGED
    assert not (tmp_path / "x.bomlib").exists()


def test_edits_are_applied_to_the_active_version_and_saved(store: LibraryStore) -> None:
    first = _active(store).devices[0].part_id
    new = {"part_id": "NEW-1", "category": "component", "description_template": "New part"}

    saved = save_edits(
        store,
        "psa",
        [
            SetValue(path=["devices", first, "make"], value="Acme"),
            Insert(path=["devices"], value=new),
        ],
        note="two edits",
    )

    assert saved.manifest.version == "1.0.0+local.1"
    assert saved.diff.added == ["NEW-1"]
    assert saved.diff.changed == {first: ["make"]}
    assert _active(store).devices[0].make == "Acme"


def test_edits_with_problems_are_refused_with_every_problem_listed(store: LibraryStore) -> None:
    first, second = (d.part_id for d in _active(store).devices[:2])

    with pytest.raises(LibraryPackageError) as caught:
        save_edits(
            store,
            "psa",
            [
                SetValue(path=["devices", first, "voltage_v"], value=-1),
                SetValue(path=["devices", second, "voltage_v"], value=-2),
            ],
        )

    assert caught.value.kind is RefusalKind.VALIDATION_FAILED
    assert f"devices[{first}].voltage_v" in str(caught.value)
    assert f"devices[{second}].voltage_v" in str(caught.value)
    assert store.versions("psa") == ["1.0.0"]


def test_edits_that_break_a_reference_are_refused(store: LibraryStore) -> None:
    library = _active(store)
    used = next(c.part_id for d in library.devices for c in d.children)

    with pytest.raises(LibraryPackageError) as caught:
        save_edits(store, "psa", [Remove(path=["devices", used])])

    assert caught.value.kind is RefusalKind.VALIDATION_FAILED
    assert f'"{used}" is not in this library' in str(caught.value)
    assert store.versions("psa") == ["1.0.0"]


def test_edits_that_change_nothing_are_refused(store: LibraryStore) -> None:
    with pytest.raises(LibraryPackageError) as caught:
        save_edits(store, "psa", [])

    assert caught.value.kind is RefusalKind.NO_CHANGES


def test_a_saved_library_leaves_out_lifecycle_defaults() -> None:
    # ADR 0037: a released part with no sources is written as before, so older apps read it.
    library = load_library(EXAMPLE_LIBRARY)
    text = dump_library(library).decode("utf-8")
    assert "state:" not in text
    assert "sources:" not in text


def test_a_saved_library_keeps_a_set_state_and_its_sources() -> None:
    data = load_library(EXAMPLE_LIBRARY).model_dump(mode="json")
    powered = next(d for d in data["devices"] if d.get("unit_power_w") is not None)
    powered["state"] = "draft"
    powered["sources"] = {"unit_power_w": {"kind": "assumed", "ref": "no datasheet"}}
    library = Library.model_validate(data)
    again = Library.model_validate(yaml.safe_load(dump_library(library)))
    assert again == library


def test_a_saved_library_leaves_out_empty_function_tags() -> None:
    text = dump_library(load_library(EXAMPLE_LIBRARY)).decode("utf-8")
    assert "tags:" not in text


def test_a_save_that_uses_function_tags_needs_this_app_version(
    store: LibraryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("bomgen.__version__", "9.9.0")

    saved = save_local_version(store, "psa", _edited(_active(store), tags=["24-port"]))

    assert saved.manifest.min_app_version == "9.9.0"


# ADR 0037 items 4, 5 and 8: a sized change needs its source; the save says who and when


def _powered(library: Library) -> str:
    return next(d.part_id for d in library.devices if d.unit_power_w is not None)


def _set_part(library: Library, part_id: str, **changes: Any) -> Library:
    data = library.model_dump(mode="json")
    next(d for d in data["devices"] if d["part_id"] == part_id).update(changes)
    return Library.model_validate(data)


def test_changing_a_sized_value_without_its_source_is_refused_naming_the_field(
    store: LibraryStore,
) -> None:
    library = _active(store)
    part = _powered(library)

    with pytest.raises(LibraryPackageError) as caught:
        save_local_version(store, "psa", _set_part(library, part, unit_power_w=99.0))

    assert caught.value.kind is RefusalKind.VALIDATION_FAILED
    assert f"{part}: unit_power_w changed without its source" in str(caught.value)
    assert store.versions("psa") == ["1.0.0"]


def test_a_sized_change_with_its_source_saves(store: LibraryStore) -> None:
    library = _active(store)
    part = _powered(library)
    source = {"kind": "measured", "ref": "site test 2026-11-02"}

    saved = save_local_version(
        store, "psa", _set_part(library, part, unit_power_w=99.0, sources={"unit_power_w": source})
    )

    assert saved.diff.changed == {part: ["sources", "unit_power_w"]}


def test_assumed_is_a_source(store: LibraryStore) -> None:
    library = _active(store)
    part = _powered(library)
    source = {"kind": "assumed", "ref": "no datasheet figure"}

    save_local_version(
        store, "psa", _set_part(library, part, unit_power_w=99.0, sources={"unit_power_w": source})
    )

    assert _active(store).get(part).sources["unit_power_w"].kind == "assumed"  # type: ignore[union-attr]


def test_a_new_part_with_sized_values_needs_their_sources(store: LibraryStore) -> None:
    new = {
        "part_id": "NEW-1",
        "category": "component",
        "description_template": "New part",
        "height_u": 1,
    }

    with pytest.raises(LibraryPackageError, match="NEW-1: height_u changed without its source"):
        save_edits(store, "psa", [Insert(path=["devices"], value=new)])

    new["sources"] = {"height_u": {"kind": "datasheet", "ref": "p. 3"}}
    assert save_edits(store, "psa", [Insert(path=["devices"], value=new)]).diff.added == ["NEW-1"]


def test_the_save_stamps_who_when_and_the_note_on_the_parts_it_touched(
    store: LibraryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("bomgen.library_store.local.getpass.getuser", lambda: "ali")
    library = _active(store)
    first, second = library.devices[0].part_id, library.devices[1].part_id

    save_local_version(store, "psa", _edited(library, make="Acme"), note="  new make  ")

    saved = _active(store)
    touched, untouched = saved.get(first), saved.get(second)
    assert touched is not None
    assert untouched is not None
    assert (touched.changed_by, touched.changed_on, touched.note) == (
        "ali",
        date.today(),
        "new make",
    )
    assert (untouched.changed_by, untouched.changed_on, untouched.note) == (None, None, None)


def test_a_note_given_on_the_part_is_kept_over_the_saves_note(store: LibraryStore) -> None:
    library = _active(store)
    part = library.devices[0].part_id

    save_local_version(
        store, "psa", _edited(library, state="draft", note="power not confirmed"), note="review"
    )

    sent_back = _active(store).get(part)
    assert sent_back is not None
    assert sent_back.note == "power not confirmed"


def test_the_stamp_alone_is_not_a_change(store: LibraryStore) -> None:
    library = _active(store)
    save_local_version(store, "psa", _edited(library, make="Acme"), note="first")

    stamped_again = _edited(_active(store), changed_by="someone else", changed_on="2020-01-01")
    for same in (_active(store), stamped_again):
        with pytest.raises(LibraryPackageError, match=r"nothing differs from 1\.0\.0\+local\.1"):
            save_local_version(store, "psa", same, note="second")


def test_a_note_the_set_gives_a_part_alone_is_a_change_and_is_stamped(
    store: LibraryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    # ADR 0037 amendment (M174): the engineer wrote the part's note and nothing else.
    monkeypatch.setattr("bomgen.library_store.local.getpass.getuser", lambda: "ali")
    library = _active(store)
    part = library.devices[0].part_id
    note = "waiting for the 125 V sheet"

    saved = save_local_version(store, "psa", _edited(library, note=note), note="Local edits")

    assert saved.manifest.version == "1.0.0+local.1"
    assert saved.diff.changed == {part: ["note"]}
    assert saved.manifest.release_notes == "Local edit from 1.0.0: 1 part changed.\nLocal edits"
    noted = _active(store).get(part)
    assert noted is not None
    assert (noted.changed_by, noted.changed_on, noted.note) == ("ali", date.today(), note)
    with pytest.raises(LibraryPackageError) as caught:  # the same set once more
        save_local_version(store, "psa", _edited(_active(store), note=note))
    assert caught.value.kind is RefusalKind.NO_CHANGES


def test_a_note_the_set_empties_stays_empty(store: LibraryStore) -> None:
    library = _active(store)
    part = library.devices[0].part_id
    save_local_version(store, "psa", _edited(library, note="old remark"))

    saved = save_local_version(store, "psa", _edited(_active(store), note=None), note="Local edits")

    assert saved.diff.changed == {part: ["note"]}
    cleared = _active(store).get(part)
    assert cleared is not None
    assert cleared.note is None


def test_a_save_that_uses_the_lifecycle_fields_needs_this_app_version(
    store: LibraryStore, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("bomgen.__version__", "9.9.0")

    saved = save_local_version(store, "psa", _edited(_active(store), make="Acme"))

    assert saved.manifest.min_app_version == "9.9.0"
