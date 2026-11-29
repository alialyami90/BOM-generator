"""The spares policy and the cord lengths on Settings > Design basis (plan M123, gap G18):
each field written, changed and cleared through the endpoints the tab calls, and a bad
value refused in the engineer's words before anything is written."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api

EXAMPLES = Path(__file__).parents[3] / "examples"
SPARES = ("design_basis", "spares_policy")
CABLES = ("design_basis", "cables")


@pytest.fixture
def project(tmp_path: Path) -> Path:
    shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3")
    return tmp_path / "workspace" / "jfgp2-pkg3" / "project.yaml"


@pytest.fixture
def app(tmp_path: Path) -> api.Api:
    return api.Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )


def ok(envelope: dict[str, object]) -> Any:
    assert envelope["ok"] is True, envelope
    json.dumps(envelope)
    return envelope["data"]


def substation_yaml(project: Path) -> Path:
    return project.parent / "substations" / "gis01" / "substation.yaml"


def at(data: Any, path: tuple[str, ...]) -> Any:
    for key in path:
        data = data[key]
    return data


@pytest.mark.parametrize(
    ("path", "first", "second"),
    [
        ((*SPARES, "percent", "sfp"), 10, 12.5),
        ((*SPARES, "minimum_per_part"), 2, 0),
        ((*SPARES, "categories"), ["sfp"], ["sfp", "fan"]),
        ((*CABLES, "in_cabinet_m"), 3, 1.5),
        ((*CABLES, "inter_cabinet_m"), 10, 15),
        ((*CABLES, "external_m"), 80, 120),
    ],
    ids=lambda v: ".".join(v[2:]) if isinstance(v, tuple) else None,
)
def test_a_spares_or_cord_field_is_set_changed_and_cleared_back_to_the_default(
    app: api.Api, project: Path, path: tuple[str, ...], first: Any, second: Any
) -> None:
    file, before = substation_yaml(project), substation_yaml(project).read_text("utf-8")
    for value in (first, second):
        page = ok(app.set_substation_field(str(project), "gis01", list(path), value))
        assert at(page["design_basis"]["written"], path[1:]) == value
    page = ok(app.set_substation_field(str(project), "gis01", list(path), None))
    assert page["design_basis"]["written"] == {}
    assert file.read_text("utf-8") == before


def test_the_page_gives_the_spares_minimum_and_cord_lengths_an_empty_field_leaves(
    app: api.Api, project: Path
) -> None:
    """The tab shows the model's defaults in an empty field, so it repeats no number; a
    written value does not change them."""
    ok(app.set_substation_field(str(project), "gis01", [*CABLES, "in_cabinet_m"], 3))
    defaults = ok(app.parts_page(str(project), "gis01"))["design_basis"]["defaults"]
    assert defaults["spares_policy"] == {
        "percent": {},
        "minimum_per_part": 1,
        "categories": [],
        "families": [],  # ADR 0047 (Proposed, M171)
        "family_percent": {},
    }
    assert defaults["cables"] == {"in_cabinet_m": 2, "inter_cabinet_m": 5, "external_m": None}


PERCENT_WORDS = "Enter a percentage of 0 or more, for example 10."
LENGTH_WORDS = "Enter a length in metres above 0, for example 2."


@pytest.mark.parametrize(
    ("path", "value", "words"),
    [
        ((*SPARES, "percent", "sfp"), -5, PERCENT_WORDS),
        ((*CABLES, "in_cabinet_m"), 0, LENGTH_WORDS),
        ((*CABLES, "inter_cabinet_m"), -1, LENGTH_WORDS),
        ((*CABLES, "external_m"), 0, LENGTH_WORDS),
    ],
    ids=lambda v: ".".join(v[2:]) if isinstance(v, tuple) else None,
)
def test_a_bad_spares_or_cord_value_is_refused_in_words_before_anything_is_written(
    app: api.Api, project: Path, path: tuple[str, ...], value: float, words: str
) -> None:
    file, before = substation_yaml(project), substation_yaml(project).read_text("utf-8")
    assert ok(app.check_substation_field(str(project), "gis01", list(path), value)) == words
    refused = app.set_substation_field(str(project), "gis01", list(path), value)
    assert refused["ok"] is False
    assert words in str(refused["error"])
    assert file.read_text("utf-8") == before


def test_an_unknown_kind_in_the_percentages_keeps_the_models_own_message(
    app: api.Api, project: Path
) -> None:
    """Only a bad percentage is reworded; a misspelt kind (from the YAML tab) is named."""
    path = [*SPARES, "percent", "sfpp"]
    message = ok(app.check_substation_field(str(project), "gis01", path, 10))
    assert message is not None
    assert message != PERCENT_WORDS
