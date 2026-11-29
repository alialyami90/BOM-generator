"""YAML reader: line tracking, syntax and structure errors."""

from pathlib import Path
from typing import Any

import pytest
import yaml

from bomgen.io.errors import InputError, Issue
from bomgen.io.yaml_source import read_yaml


def write(tmp_path: Path, text: str, name: str = "in.yaml") -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def only_issue(error: pytest.ExceptionInfo[InputError]) -> Issue:
    assert len(error.value.issues) == 1
    return error.value.issues[0]


def test_read_yaml_records_line_of_each_key_and_item(tmp_path: Path) -> None:
    path = write(
        tmp_path,
        "name: a\n"
        "devices:\n"
        "  - part_id: X\n"
        "    qty: 1\n"
        "  - part_id: Y\n"
        "nested:\n"
        "  inner:\n"
        "    deep: 1\n",
    )
    source = read_yaml(path)
    assert source.path == path
    assert source.data["name"] == "a"
    assert source.lines[("name",)] == 1
    assert source.lines[("devices",)] == 2
    assert source.lines[("devices", 0)] == 3
    assert source.lines[("devices", 0, "part_id")] == 3
    assert source.lines[("devices", 0, "qty")] == 4
    assert source.lines[("devices", 1)] == 5
    assert source.lines[("devices", 1, "part_id")] == 5
    assert source.lines[("nested", "inner", "deep")] == 8


def test_read_yaml_accepts_utf8_bom(tmp_path: Path) -> None:
    path = tmp_path / "bom.yaml"
    path.write_bytes(b"\xef\xbb\xbfname: a\n")
    assert read_yaml(path).data == {"name": "a"}


def test_missing_file_is_an_issue(tmp_path: Path) -> None:
    path = tmp_path / "nope.yaml"
    with pytest.raises(InputError) as error:
        read_yaml(path)
    issue = only_issue(error)
    assert issue.file == path
    assert issue.location == ""
    assert issue.message == "file not found"
    assert issue.line is None


def test_file_that_is_not_utf8_is_an_issue(tmp_path: Path) -> None:
    path = tmp_path / "bad.yaml"
    path.write_bytes(b"name: \xff\xfe\n")
    with pytest.raises(InputError) as error:
        read_yaml(path)
    assert only_issue(error).message == "not valid UTF-8 text"


def test_syntax_error_reports_line(tmp_path: Path) -> None:
    path = write(tmp_path, "name: a\nitems: [1, 2\nother: 3\n")
    with pytest.raises(InputError) as error:
        read_yaml(path)
    issue = only_issue(error)
    assert issue.line == 3
    assert issue.location == ""
    assert issue.message


def test_top_level_list_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(InputError) as error:
        read_yaml(write(tmp_path, "- a\n- b\n"))
    assert only_issue(error).message == "expected a mapping at the top level"


def test_empty_file_is_rejected(tmp_path: Path) -> None:
    with pytest.raises(InputError) as error:
        read_yaml(write(tmp_path, ""))
    assert only_issue(error).message == "expected a mapping at the top level"


def test_duplicate_key_is_rejected_with_both_lines(tmp_path: Path) -> None:
    path = write(tmp_path, "name: a\nother: 1\nname: b\n")
    with pytest.raises(InputError) as error:
        read_yaml(path)
    issue = only_issue(error)
    assert issue.location == "name"
    assert issue.message == "duplicate key 'name' (first at line 1)"
    assert issue.line == 3


def test_duplicate_key_in_nested_mapping_inside_sequence_is_rejected(tmp_path: Path) -> None:
    path = write(tmp_path, "devices:\n  - part_id: X\n    qty: 1\n    qty: 2\n")
    with pytest.raises(InputError) as error:
        read_yaml(path)
    issue = only_issue(error)
    assert issue.location == "devices[0].qty"
    assert issue.message == "duplicate key 'qty' (first at line 3)"
    assert issue.line == 4


def test_line_for_falls_back_to_parent(tmp_path: Path) -> None:
    source = read_yaml(write(tmp_path, "devices:\n  - part_id: X\n"))
    assert source.line_for(("devices", 0, "part_id")) == 2
    assert source.line_for(("devices", 0, "qty")) == 2
    assert source.line_for(("devices", 5)) == 1
    assert source.line_for(("unknown",)) is None
    assert source.line_for(()) is None


def test_merge_key_is_accepted(tmp_path: Path) -> None:
    path = write(tmp_path, "b: &b {a: 1}\nx:\n  <<: *b\n  c: 2\n")
    source = read_yaml(path)
    assert source.data["x"] == {"a": 1, "c": 2}
    assert source.lines[("x", "c")] == 4


def test_rev_keeps_leading_zero_when_unquoted(tmp_path: Path) -> None:
    source = read_yaml(write(tmp_path, "a:\n  rev: 02\n  b: 00\n  c: 010\n  d: -07\n"))
    assert source.data["a"] == {"rev": "02", "b": "00", "c": "010", "d": "-07"}


def test_plain_integers_still_load_as_int(tmp_path: Path) -> None:
    source = read_yaml(
        write(tmp_path, "qty: 6\ncount: 24\nzero: 0\nneg: -3\nplus: +5\nrate: 1.5\n")
    )
    assert source.data == {"qty": 6, "count": 24, "zero": 0, "neg": -3, "plus": 5, "rate": 1.5}
    assert all(type(source.data[key]) is int for key in ("qty", "count", "zero", "neg", "plus"))


def test_sexagesimal_is_not_an_int(tmp_path: Path) -> None:
    source = read_yaml(write(tmp_path, "rev: 1:30\nratio: 1:30.5\n"))
    assert source.data == {"rev": "1:30", "ratio": "1:30.5"}


def test_directory_path_is_an_issue(tmp_path: Path) -> None:
    with pytest.raises(InputError) as error:
        read_yaml(tmp_path)
    issue = only_issue(error)
    assert issue.file == tmp_path
    assert issue.message.startswith("cannot read file: ")
    assert issue.line is None


def _count_composes(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    calls: list[str] = []
    real = yaml.compose

    def counting(text: str, **kwargs: Any) -> Any:
        calls.append(text)
        return real(text, **kwargs)

    monkeypatch.setattr(yaml, "compose", counting)
    return calls


def test_an_unchanged_file_is_parsed_once(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "a.yaml"
    path.write_text("a: 1\nb: [x, y]\n", encoding="utf-8")
    calls = _count_composes(monkeypatch)
    first, second = read_yaml(path), read_yaml(path)
    assert len(calls) == 1
    assert (second.data, dict(second.lines)) == (first.data, dict(first.lines))


def test_a_changed_file_is_read_again(tmp_path: Path) -> None:
    path = tmp_path / "a.yaml"
    path.write_text("a: 1\n", encoding="utf-8")
    assert read_yaml(path).data == {"a": 1}
    path.write_text("a: 2\n", encoding="utf-8")
    assert read_yaml(path).data == {"a": 2}


def test_changing_the_data_read_does_not_change_the_next_read(tmp_path: Path) -> None:
    path = tmp_path / "a.yaml"
    path.write_text("a: {b: [1, 2]}\n", encoding="utf-8")
    read_yaml(path).data["a"]["b"].append(3)
    assert read_yaml(path).data == {"a": {"b": [1, 2]}}


def test_the_same_text_in_another_file_reports_that_file(tmp_path: Path) -> None:
    for name in ("a.yaml", "b.yaml"):
        (tmp_path / name).write_text("a: 1\na: 2\n", encoding="utf-8")
    for name in ("a.yaml", "b.yaml"):
        with pytest.raises(InputError) as error:
            read_yaml(tmp_path / name)
        assert {issue.file for issue in error.value.issues} == {tmp_path / name}


def test_the_same_text_in_another_file_is_not_parsed_again(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    text = "unique_to_this_test: 1\n"
    for name in ("a.yaml", "b.yaml"):
        (tmp_path / name).write_text(text, encoding="utf-8")
    calls = _count_composes(monkeypatch)
    assert read_yaml(tmp_path / "a.yaml").path == tmp_path / "a.yaml"
    assert read_yaml(tmp_path / "b.yaml").path == tmp_path / "b.yaml"
    assert len(calls) == 1


# Gap closure N3 (audit 3.2): libyaml parses the library and the device records about eight
# times faster than the pure-Python loader, with the same result and the same line numbers.
REPO = Path(__file__).resolve().parents[2]
SHIPPED_FILES = [
    REPO / "data" / "library" / "psa-devices.yaml",
    *sorted((REPO / "data" / "device-db").glob("*.yaml")),
]


def test_the_input_loader_parses_with_libyaml_when_pyyaml_has_it() -> None:
    from bomgen.io import yaml_source

    expected = yaml.CSafeLoader if yaml.__with_libyaml__ else yaml.SafeLoader
    assert issubclass(yaml_source._InputLoader, expected)
    assert yaml_source.SAFE_LOADER is expected


@pytest.mark.parametrize("path", SHIPPED_FILES, ids=lambda path: path.name)
def test_the_fast_loader_reads_a_shipped_file_as_the_plain_loader_does(path: Path) -> None:
    from bomgen.io.yaml_source import load_yaml

    text = path.read_text(encoding="utf-8")
    assert load_yaml(text) == yaml.safe_load(text)


def test_the_library_store_reads_its_files_with_the_fast_loader() -> None:
    store = REPO / "src" / "bomgen" / "library_store"
    for name in ("device_db.py", "records.py", "diff.py"):
        source = (store / name).read_text(encoding="utf-8")
        assert "yaml.safe_load(" not in source, name
        assert "load_yaml(" in source, name
    # health.py reads no file since M178: where a part is used is the app's Where used scan
    assert "yaml" not in (store / "health.py").read_text(encoding="utf-8")
