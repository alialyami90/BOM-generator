"""The Spares page endpoint (plan M64, ADR 0035)."""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bomgen.app import api
from bomgen.app import spares as spares_module
from bomgen.engine.errors import EngineError

EXAMPLES = Path(__file__).parents[3] / "examples"
SX = "6GK6000-8FG51-0AA0"
POLICY = {"percent": {"sfp": 10}, "minimum_per_part": 1, "categories": ["sfp"]}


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


def test_no_policy_means_no_lines(app: api.Api, project: Path) -> None:
    page = ok(app.spares(str(project), "gis01"))
    assert page["reason"] is None
    assert page["policy"] is None
    assert page["lines"] == []
    assert page["sheet_name"] == "Spare Parts"
    assert any(p["part_id"] == "SK3243-FAN" for p in page["parts"])


def test_policy_lines_carry_the_key_an_override_names(app: api.Api, project: Path) -> None:
    ok(app.set_substation_field(str(project), "gis01", ["design_basis", "spares_policy"], POLICY))
    page = ok(app.spares(str(project), "gis01"))
    assert page["policy"] == POLICY | {"families": [], "family_percent": {}}  # ADR 0047
    sx = next(line for line in page["lines"] if line["key"] == SX)
    assert (sx["spare"], sx["overridden"]) == (9, False)


def test_override_exclude_and_extra_through_substation_fields(app: api.Api, project: Path) -> None:
    file, sub = str(project), "gis01"
    ok(app.set_substation_field(file, sub, ["design_basis", "spares_policy"], POLICY))
    ok(app.set_substation_field(file, sub, ["spares_list", "items", SX], 12))
    ok(app.set_substation_field(file, sub, ["spares_list", "excluded"], ["FR-TRAN-SX"]))
    extra = [{"description": "Fuse kit", "qty": 2}]
    ok(app.set_substation_field(file, sub, ["spares_list", "extra"], extra))
    page = ok(app.spares(file, sub))
    keys = [line["key"] for line in page["lines"]]
    assert "FR-TRAN-SX" not in keys
    sx = next(line for line in page["lines"] if line["key"] == SX)
    assert (sx["spare"], sx["overridden"]) == (12, True)
    assert page["lines"][-1]["description"] == "Fuse kit"
    assert page["excluded"] == ["FR-TRAN-SX"]
    assert page["extra"] == extra

    ok(app.set_substation_field(file, sub, ["spares_list", "items", SX], None))
    sx = next(line for line in ok(app.spares(file, sub))["lines"] if line["key"] == SX)
    assert sx["spare"] == 9


def test_family_lines_take_overrides_and_exclusions_like_a_parts_line(
    app: api.Api, project: Path
) -> None:
    """ADR 0047 (Proposed): an MCB or terminal block line from the policy's families is keyed
    by its ordering code, so Set by hand and Leave out work on it as on a library part's."""
    file, sub = str(project), "gis01"
    policy = POLICY | {"families": ["mcb", "terminal_blocks"], "family_percent": {"mcb": 10}}
    ok(app.set_substation_field(file, sub, ["design_basis", "spares_policy"], policy))
    page = ok(app.spares(file, sub))
    assert page["policy"]["families"] == ["mcb", "terminal_blocks"]
    lines = {line["key"]: line for line in page["lines"]}
    assert (lines["A9F74202"]["spare"], lines["A9F74202"]["basis"]) == (8, "10% of 77, min 1 = 8")
    assert lines["3046362"]["basis"] == "0% of 382, min 1 = 1"

    ok(app.set_substation_field(file, sub, ["spares_list", "items", "A9F74202"], 12))
    ok(app.set_substation_field(file, sub, ["spares_list", "excluded"], ["3046362"]))
    page = ok(app.spares(file, sub))
    lines = {line["key"]: line for line in page["lines"]}
    assert (lines["A9F74202"]["spare"], lines["A9F74202"]["basis"]) == (
        12,
        "set to 12 (rule gives 8)",
    )
    assert "3046362" not in lines
    assert page["left_out"] == [{"key": "3046362", "name": "Phoenix UT-2.5-MT"}]


def test_n11_30_a_left_out_line_is_named_by_make_and_model(app: api.Api, project: Path) -> None:
    """polish-v07 N11.30: the Left out list names the part, not the key it is stored under;
    a key no BOM line has any more keeps its own text."""
    file, sub = str(project), "gis01"
    ok(app.set_substation_field(file, sub, ["design_basis", "spares_policy"], POLICY))
    sx = next(line for line in ok(app.spares(file, sub))["lines"] if line["key"] == SX)
    ok(app.set_substation_field(file, sub, ["spares_list", "excluded"], [SX, "GONE-1"]))

    page = ok(app.spares(file, sub))

    assert page["excluded"] == [SX, "GONE-1"]
    assert page["left_out"] == [
        {"key": SX, "name": f"{sx['make']} {sx['model']}"},
        {"key": "GONE-1", "name": "GONE-1"},
    ]


def test_n11_31_each_library_part_carries_its_make_and_model(app: api.Api, project: Path) -> None:
    """polish-v07 N11.31: Add item lists a part as make and model, with its description."""
    parts = ok(app.spares(str(project), "gis01"))["parts"]

    fan = next(p for p in parts if p["part_id"] == "SK3243-FAN")
    assert set(fan) == {"part_id", "make", "model", "description"}
    assert fan["make"]
    assert fan["model"]


def test_an_engine_stop_on_spares_says_so_in_words_and_keeps_the_engines_text(
    app: api.Api, project: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """M148: as on Checks (polish-v07 N11.14), the reason is a sentence in words and the
    engine's own text, which often names what to fix, comes with it as ``detail``."""

    def stops(loaded: object) -> object:
        raise EngineError("psa1: busbar 'x' is not in the library catalogue")

    monkeypatch.setattr(spares_module, "build", stops)
    page = ok(app.spares(str(project), "gis01"))

    assert page["reason"] == "The spares list stopped inside the app. Nothing was changed."
    assert page["detail"] == "psa1: busbar 'x' is not in the library catalogue"
    assert page["lines"] == []


def test_a_spares_list_with_no_stop_has_no_detail(app: api.Api, project: Path) -> None:
    assert ok(app.spares(str(project), "gis01"))["detail"] is None
