"""Located input errors: formatting and conversion from pydantic validation errors."""

import re
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import pytest
from pydantic import (
    AnyUrl,
    BaseModel,
    ConfigDict,
    Field,
    PositiveInt,
    StringConstraints,
    ValidationError,
    field_validator,
)
from pydantic_core import InitErrorDetails

from bomgen.io.errors import (
    PATTERN_SENTENCES,
    InputError,
    Issue,
    format_location,
    issues_from_validation_error,
)
from bomgen.io.yaml_source import read_yaml


class _Item(BaseModel):
    model_config = ConfigDict(extra="forbid")

    part_id: str
    qty: PositiveInt


class _Doc(BaseModel):
    model_config = ConfigDict(extra="forbid")

    devices: list[_Item]


def _validate(tmp_path: Path, text: str) -> list[Issue]:
    path = tmp_path / "doc.yaml"
    path.write_text(text, encoding="utf-8")
    source = read_yaml(path)
    with pytest.raises(ValidationError) as error:
        _Doc.model_validate(source.data)
    return issues_from_validation_error(error.value, source)


def test_format_location_uses_brackets_for_indices() -> None:
    assert format_location(("devices", 2, "part_id")) == "devices[2].part_id"
    assert format_location((0,)) == "[0]"
    assert format_location(()) == ""


def test_issue_str_with_and_without_line() -> None:
    path = Path("a") / "b.yaml"
    assert str(Issue(path, "devices[0].qty", "bad", 4)) == "a/b.yaml:4: devices[0].qty: bad"
    assert str(Issue(path, "devices[0].qty", "bad")) == "a/b.yaml: devices[0].qty: bad"
    assert str(Issue(path, "", "file not found")) == "a/b.yaml: file not found"
    assert str(Issue(path, "", "bad", 7)) == "a/b.yaml:7: bad"


def test_input_error_lists_every_issue() -> None:
    first = Issue(Path("a.yaml"), "x", "one", 1)
    second = Issue(Path("b.yaml"), "", "two")
    error = InputError([first, second])
    assert error.issues == (first, second)
    assert str(error) == "a.yaml:1: x: one\nb.yaml: two"


def test_validation_error_becomes_located_issue(tmp_path: Path) -> None:
    issues = _validate(
        tmp_path,
        "devices:\n  - part_id: X\n    qty: 0\n",
    )
    assert len(issues) == 1
    issue = issues[0]
    assert issue.file == tmp_path / "doc.yaml"
    assert issue.location == "devices[0].qty"
    assert issue.line == 3
    assert issue.message == "Enter a number above 0."


def test_value_error_prefix_is_stripped_and_prefix_loc_applied(tmp_path: Path) -> None:
    class _Checked(BaseModel):
        part_id: str

        @field_validator("part_id")
        @classmethod
        def _reject(cls, value: str) -> str:
            raise ValueError("nope")

    path = tmp_path / "doc.yaml"
    path.write_text("devices:\n  - part_id: X\n", encoding="utf-8")
    source = read_yaml(path)
    with pytest.raises(ValidationError) as error:
        _Checked.model_validate({"part_id": "X"})
    issues = issues_from_validation_error(error.value, source, prefix=("devices", 0))
    assert [(i.location, i.message, i.line) for i in issues] == [("devices[0].part_id", "nope", 2)]


def test_unknown_key_message_suggests_spelling(tmp_path: Path) -> None:
    issues = _validate(tmp_path, "devices: []\nbogus: 1\n")
    assert [(i.location, i.message, i.line) for i in issues] == [
        ("bogus", "This setting is not known. Check the spelling.", 2)
    ]


def test_missing_key_reports_parent_line(tmp_path: Path) -> None:
    issues = _validate(tmp_path, "devices:\n  - qty: 1\n")
    assert [(i.location, i.message, i.line) for i in issues] == [
        ("devices[0].part_id", "A value is needed here.", 2)
    ]


def test_duplicate_messages_at_one_location_are_dropped(tmp_path: Path) -> None:
    path = tmp_path / "doc.yaml"
    path.write_text("devices: []\n", encoding="utf-8")
    source = read_yaml(path)
    line_error: InitErrorDetails = {"type": "int_type", "loc": ("devices",), "input": []}
    error = ValidationError.from_exception_data("_Doc", [line_error, line_error])
    issues = issues_from_validation_error(error, source)
    assert [(i.location, i.line) for i in issues] == [("devices", 1)]


# polish-v07 N11.12 (M156): the model's own sentences, in the engineer's words


class _Kinds(BaseModel):
    model_config = ConfigDict(extra="forbid")

    count: int = 1
    ratio: float = 1.0
    on: bool = True
    name: Annotated[str, StringConstraints(min_length=1)] = "x"
    at_least: Annotated[int, Field(ge=2)] = 2
    at_most: Annotated[int, Field(le=5)] = 2
    below: Annotated[float, Field(lt=10)] = 1
    side: Literal["A", "B"] = "A"
    day: date = date(2026, 1, 1)
    key: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._+-]*$")] = "a"
    items: list[int] = []
    group: dict[str, int] = {}


def _n11_12_message(tmp_path: Path, field: str, value: object) -> str:
    path = tmp_path / "doc.yaml"
    path.write_text(f"{field}: x\n", encoding="utf-8")
    with pytest.raises(ValidationError) as error:
        _Kinds.model_validate({field: value})
    (issue,) = issues_from_validation_error(error.value, read_yaml(path))
    assert issue.location.startswith(field)
    return issue.message


@pytest.mark.parametrize(
    ("field", "value", "message"),
    [
        ("count", "two", "Enter a whole number, for example 2."),
        ("count", 1.5, "Enter a whole number, for example 2."),
        ("count", None, "Enter a whole number, for example 2."),
        ("ratio", "x", "Enter a number, for example 2.5."),
        ("on", "maybe", "Enter true or false."),
        ("name", "", "A value is needed here."),
        ("name", 3, "Enter text here."),
        ("at_least", 1, "Enter 2 or more."),
        ("at_most", 6, "Enter 5 or less."),
        ("below", 10, "Enter a number below 10."),
        ("side", "C", "Use one of: A or B."),
        ("day", "soon", "Enter a date as YYYY-MM-DD, for example 2026-11-30."),
        ("key", "a b", "Use letters, digits, dots and dashes."),
        ("items", "x", "A list is needed here."),
        ("group", "x", "A group of settings is needed here."),
    ],
)
def test_n11_12_a_model_error_reads_in_the_engineers_words(
    tmp_path: Path, field: str, value: object, message: str
) -> None:
    assert _n11_12_message(tmp_path, field, value) == message


def test_n11_12_every_pattern_a_model_uses_has_a_sentence() -> None:
    """A new pattern in a model gets its sentence here, or the engineer reads a regular
    expression. The one left out is a checksum the app writes itself."""
    models = Path(__file__).resolve().parents[2] / "src" / "bomgen" / "models"
    used: set[str] = set()
    for file in models.glob("*.py"):
        used |= set(re.findall(r'pattern=r"([^"]+)"', file.read_text(encoding="utf-8")))

    assert len(used) >= 9
    assert used - set(PATTERN_SENTENCES) == {"^[0-9a-f]{64}$"}
    assert all(s.endswith(".") and "^" not in s for s in PATTERN_SENTENCES.values())


def test_n11_12_an_error_the_table_does_not_know_keeps_the_models_text(tmp_path: Path) -> None:
    class _Url(BaseModel):
        home: AnyUrl

    path = tmp_path / "doc.yaml"
    path.write_text("home: x\n", encoding="utf-8")
    with pytest.raises(ValidationError) as error:
        _Url.model_validate({"home": "not a url"})
    (issue,) = issues_from_validation_error(error.value, read_yaml(path))

    assert issue.message.startswith("Input should be a valid URL")
