"""The app lays out generated panels as ``bomgen build`` does (plan M10d, M1c)."""

import json
import shutil
from dataclasses import replace
from pathlib import Path
from typing import Any

import openpyxl
import pytest
from typer.testing import CliRunner

from bomgen.app import api
from bomgen.app.parts import _sfp_needs
from bomgen.cli import app as cli
from bomgen.engine.layout import layout_preview
from bomgen.io.loader import load_substation

EXAMPLES = Path(__file__).parents[3] / "examples"
runner = CliRunner()


@pytest.fixture
def project(tmp_path: Path) -> Path:
    shutil.copytree(EXAMPLES, tmp_path / "workspace" / "jfgp2-pkg3")
    return tmp_path / "workspace" / "jfgp2-pkg3" / "project.yaml"


@pytest.fixture
def substation(project: Path) -> Path:
    path = project.parent / "substations" / "gis01" / "substation.yaml"
    # As in the CLI layout tests: feed the annunciator from psa1, which the layout writes
    path.write_text(path.read_text().replace("fed_from: psa3", "fed_from: psa1"))
    return path


@pytest.fixture
def generated(substation: Path) -> Path:
    result = runner.invoke(cli, ["layout", "--substation", str(substation), "--force"])
    assert result.exit_code == 0, result.output
    return substation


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


def refused(envelope: dict[str, object]) -> str:
    assert envelope["ok"] is False, envelope
    return envelope["error"]["kind"]  # type: ignore[index,no-any-return]


def values(path: Path) -> dict[str, list[tuple[object, ...]]]:
    book = openpyxl.load_workbook(path)
    return {sheet.title: list(sheet.iter_rows(values_only=True)) for sheet in book}


def test_the_app_builds_generated_panels_as_the_cli_does(
    app: api.Api, project: Path, generated: Path, tmp_path: Path
) -> None:
    # An override added after the last `bomgen layout`: the files on disk are stale
    text = generated.read_text().replace(
        "  overrides: []", "  overrides: [{device: gps, panel: 2}]"
    )
    generated.write_text(text)
    result = runner.invoke(cli, ["build", str(generated), "--out", str(tmp_path / "cli")])
    assert result.exit_code == 0, result.output

    built = ok(app.build_workbook(str(project), "gis01", str(tmp_path / "app")))

    assert built["sheets"][:3] == ["1", "2", "4"]  # psa3's devices sit in psa1 and psa2
    assert "SEL-2488" in str(values(Path(built["path"]))["2"])  # the GPS clock moved
    assert values(Path(built["path"])) == values(next((tmp_path / "cli").glob("*.xlsx")))


def test_preview_and_build_target_show_the_laid_out_panels(
    app: api.Api, project: Path, generated: Path
) -> None:
    preview = ok(app.preview_substation(str(project), "gis01"))
    target = ok(app.build_target(str(project), "gis01"))

    assert [p["sheet"] for p in preview["panels"]][:3] == ["1", "2", "4"]
    assert [s["name"] for s in target["sheets"]][:3] == ["1", "2", "4"]


def test_a_layout_error_blocks_build_and_preview(
    app: api.Api, project: Path, generated: Path, tmp_path: Path
) -> None:
    text = generated.read_text().replace(
        "  overrides: []", "  overrides: [{pair: gw, panel: [9, 10]}]"
    )
    generated.write_text(text)

    checks = ok(app.run_checks(str(project), "gis01"))
    layout = [p for p in checks["problems"] if p["location"].startswith("layout")]
    assert layout
    assert {p["level"] for p in layout} == {"error"}
    assert checks["engine"]["run"] is False
    assert refused(app.build_workbook(str(project), "gis01", str(tmp_path))) == "has_errors"
    assert ok(app.preview_substation(str(project), "gis01"))["reason"]


def test_layout_warnings_show_and_do_not_block_build(
    app: api.Api, project: Path, substation: Path, tmp_path: Path
) -> None:
    psa1 = substation.parent / "panels" / "psa1.yaml"
    psa1.write_text(psa1.read_text() + "generated: true\n")  # psa2, psa3 stay hand-written

    checks = ok(app.run_checks(str(project), "gis01"))

    warnings = {p["location"] for p in checks["problems"] if p["level"] == "warning"}
    assert {"layout: psa2", "layout: psa3"} <= warnings
    assert checks["engine"]["run"] is True
    assert ok(app.build_workbook(str(project), "gis01", str(tmp_path)))["path"]


def test_n11_13_a_layout_problem_names_the_panel_not_its_id(
    app: api.Api, project: Path, substation: Path
) -> None:
    """polish-v07 N11.13: "layout: psa2" stays the location Go to the field reads; the
    screen prints the label and the panel's name."""
    psa1 = substation.parent / "panels" / "psa1.yaml"
    psa1.write_text(psa1.read_text() + "generated: true\n")

    checks = ok(app.run_checks(str(project), "gis01"))

    (found,) = [p for p in checks["problems"] if p["location"] == "layout: psa2"]
    assert found["label"] == "Panel layout"
    assert found["where"] == found["panel_name"] == "PSA Cabinet - 002"


def test_hand_written_panels_are_built_as_they_are(app: api.Api, project: Path) -> None:
    target = ok(app.build_target(str(project), "gis01"))

    assert [s["name"] for s in target["sheets"]][:4] == ["1", "2", "3", "4"]
    assert target["problems"] == []


def test_api_generate_panels_makes_the_board_editable(
    app: api.Api, project: Path, substation: Path
) -> None:
    assert ok(app.substation_layout(str(project), "gis01"))["generated"] is False
    hand_written = (substation.parent / "panels" / "psa1.yaml").read_bytes()

    reply = ok(app.generate_panels(str(project), "gis01"))

    assert sorted(Path(p).name for p in reply["written"]) == ["psa1.yaml", "psa2.yaml"]
    assert reply["backup"] is not None
    assert (Path(reply["backup"]) / "psa1.yaml").read_bytes() == hand_written
    assert reply["issues"] == []
    assert reply["page"]["generated"] is True
    assert ok(app.substation_layout(str(project), "gis01"))["generated"] is True


# --- One port plan per row (plan M96) --------------------------------------------------

L2_ROW = "{ id: l2, part_id: RST2228-L2,"


def _l1_part_on_the_l2_row(substation: Path) -> None:
    text = substation.read_text()
    assert L2_ROW in text
    substation.write_text(text.replace(L2_ROW, "{ id: l2, part_id: RST2228-L1-24MM,"))


def test_r3_generated_panels_whose_rows_share_a_part_load_back(substation: Path) -> None:
    _l1_part_on_the_l2_row(substation)
    result = runner.invoke(cli, ["layout", "--substation", str(substation), "--force"])
    assert result.exit_code == 0, result.output

    loaded = load_substation(substation)

    assert [p.id for p in loaded.panels][:2] == ["psa1", "psa2"]


def _page_needs(substation: Path) -> dict[str, Any]:
    """The Parts page's SFP links per switch entry, read from freshly generated panels:
    each BOM row's cabinet, links and spare."""
    loaded = load_substation(substation)
    result = layout_preview(loaded)
    needs = _sfp_needs(replace(loaded, panels=tuple(result.panels)), result)
    return {e: {k: [r[:3] for r in rows] for k, rows in n.items()} for e, n in needs.items()}


def test_r3_the_parts_page_counts_each_switch_rows_own_sfp_links(substation: Path) -> None:
    before = _page_needs(substation)
    _l1_part_on_the_l2_row(substation)

    after = _page_needs(substation)

    assert (after["l1"], after["l2"]) == (before["l1"], before["l2"])


EXT_ROW = "{ id: ext-esw, part_id: SEL-2730M-EXT,"
NETWORK = "network:\n"


def test_r3_the_parts_page_leaves_an_ext_row_of_the_l2_part_out_of_the_l2_links(
    substation: Path,
) -> None:
    text = substation.read_text()
    assert EXT_ROW in text
    assert NETWORK in text
    # a link that lands on the external switch gives its row a port plan of its own
    text = text.replace(NETWORK, NETWORK + "  external_links: [{ name: pcc, lands_on: ext }]\n")
    substation.write_text(text)
    before = _page_needs(substation)
    substation.write_text(text.replace(EXT_ROW, "{ id: ext-esw, part_id: RST2228-L2,"))

    after = _page_needs(substation)

    assert after["l2"] == before["l2"]


def test_r3_a_manual_panel_beside_generated_ones_gives_the_switch_rows_of_its_part(
    substation: Path,
) -> None:
    loaded = load_substation(substation)  # the example's hand-written panels
    manual = loaded.panels[0].model_copy(update={"id": "man1", "cabinet_name": "Manual"})
    assert "RST2228-L2" in manual.port_plans
    result = layout_preview(loaded)
    built = replace(loaded, panels=(*result.panels, manual), manual_panel_ids=frozenset({"man1"}))

    needs = _sfp_needs(built, result)

    assert ("Manual", 2, 0) in [r[:3] for r in needs["l2"][("1G", "SM")]]
