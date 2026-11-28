"""Located input errors: every problem names its file, location and line where known."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from pydantic import ValidationError

if TYPE_CHECKING:
    from pydantic_core import ErrorDetails

    from bomgen.io.yaml_source import YamlSource

Loc = tuple[str | int, ...]

_VALUE_ERROR_PREFIX = "Value error, "

# polish-v07 N11.12: what a text field takes, said in words. Keyed by the pattern a model gives
# the field; a test checks that every pattern in `models/` has its sentence here.
_ID = "Use letters, digits, dots and dashes."
PATTERN_SENTENCES = {
    r"^[A-Za-z0-9][A-Za-z0-9._+-]*$": _ID,
    r"^[A-Za-z0-9][A-Za-z0-9._-]*$": _ID,
    r"^[a-z0-9][a-z0-9-]*$": "Use lower-case letters, digits and dashes.",
    r"^[a-z0-9][a-z0-9_-]*$": "Use lower-case letters, digits, dashes and underscores.",
    r"^[A-Z0-9][A-Z0-9-]*$": "Use capital letters, digits and dashes.",
    r"^[A-Z][A-Z0-9]*$": "Use capital letters and digits, starting with a letter.",
    r"^[A-Z]$": "Use one capital letter.",
    r"^IP[0-9X]{2}[A-Z]?$": "Enter an IP rating, for example IP54.",
    r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(\+local\.[1-9][0-9]*)?$": (
        "Enter a version as three numbers, for example 1.2.0."
    ),
}
_WHOLE_NUMBER = "Enter a whole number, for example 2."
_NUMBER = "Enter a number, for example 2.5."
_NEEDED = "A value is needed here."
_FIXED_SENTENCES = {
    "extra_forbidden": "This setting is not known. Check the spelling.",
    "missing": _NEEDED,
    "string_too_short": _NEEDED,
    "int_parsing": _WHOLE_NUMBER,
    "int_type": _WHOLE_NUMBER,
    "int_from_float": _WHOLE_NUMBER,
    "float_parsing": _NUMBER,
    "float_type": _NUMBER,
    "bool_parsing": "Enter true or false.",
    "bool_type": "Enter true or false.",
    "string_type": "Enter text here.",
    "date_parsing": "Enter a date as YYYY-MM-DD, for example 2026-11-30.",
    "date_from_datetime_parsing": "Enter a date as YYYY-MM-DD, for example 2026-11-30.",
    "date_type": "Enter a date as YYYY-MM-DD, for example 2026-11-30.",
    "list_type": "A list is needed here.",
    "dict_type": "A group of settings is needed here.",
    "model_type": "A group of settings is needed here.",
}
_LIMIT_SENTENCES = {
    "greater_than": ("gt", "Enter a number above {}."),
    "greater_than_equal": ("ge", "Enter {} or more."),
    "less_than": ("lt", "Enter a number below {}."),
    "less_than_equal": ("le", "Enter {} or less."),
}


def _in_words(item: ErrorDetails) -> str | None:
    """A model error in the engineer's words (polish-v07 N11.12), or None for a kind this
    table does not know: the model's own text then stands."""
    kind, ctx = item["type"], item.get("ctx") or {}
    if kind in _FIXED_SENTENCES:
        return _FIXED_SENTENCES[kind]
    if kind in _LIMIT_SENTENCES:
        key, sentence = _LIMIT_SENTENCES[kind]
        return sentence.format(f"{ctx[key]:g}")
    if kind == "string_pattern_mismatch":
        return PATTERN_SENTENCES.get(str(ctx.get("pattern")))
    if kind in ("literal_error", "enum"):
        return "Use one of: {}.".format(str(ctx["expected"]).replace("'", ""))
    return None


@dataclass(frozen=True)
class Issue:
    """One problem in one input file."""

    file: Path
    location: str
    message: str
    line: int | None = None

    def __str__(self) -> str:
        where = self.file.as_posix()
        if self.line is not None:
            where += f":{self.line}"
        if self.location:
            where += f": {self.location}"
        return f"{where}: {self.message}"


class InputError(Exception):
    """Raised when inputs are unusable; carries every issue found, not just the first."""

    def __init__(self, issues: Sequence[Issue]) -> None:
        if not issues:
            raise ValueError("InputError needs at least one issue")
        super().__init__("\n".join(str(issue) for issue in issues))
        self.issues: tuple[Issue, ...] = tuple(issues)

    def __str__(self) -> str:
        return "\n".join(str(issue) for issue in self.issues)


def format_location(loc: Loc) -> str:
    """Render a path as ``devices[2].part_id``."""
    text = ""
    for part in loc:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text += f".{part}" if text else part
    return text


def issues_from_validation_error(
    error: ValidationError, source: YamlSource, prefix: Loc = ()
) -> list[Issue]:
    """Turn a pydantic error into located issues, one per distinct (location, message)."""
    issues: list[Issue] = []
    seen: set[tuple[str, str]] = set()
    for item in error.errors():
        loc = prefix + tuple(item["loc"])
        location = format_location(loc)
        message = _in_words(item) or item["msg"].removeprefix(_VALUE_ERROR_PREFIX)
        if (location, message) in seen:
            continue
        seen.add((location, message))
        issues.append(Issue(source.path, location, message, source.line_for(loc)))
    return issues
