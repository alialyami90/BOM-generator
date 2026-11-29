"""The fibre links that leave the cabinets against the patch panels' cores (plan N20; the
workflow review after v0.6, finding 11). Each duplex link takes two cores; a patch panel
whose part states no cores leaves the check Skipped (ADR 0044); a message names parts by
make and model and cabinets by name (ADR 0045)."""

import shutil
from pathlib import Path

from bomgen.checks import check_report
from bomgen.engine.pipeline import build
from bomgen.io.loader import load_substation
from bomgen.models.report import CheckItem, CheckStatus

REPO = Path(__file__).resolve().parents[3]
CORES = "    cores: 96\n"
PIGTAILS = "      - { part_id: FOPP-PIGTAIL-LC-SM, qty: cores }\n"


def _items(
    tmp_path: Path, *, substation: str = "", library: tuple[tuple[str, str], ...] = ()
) -> list[CheckItem]:
    """The fibre-core items of the example, with ``substation`` added to its network block
    and each (old, new) of ``library`` replaced in its library file."""
    root = tmp_path / "ex"
    shutil.copytree(REPO / "examples", root)
    lib = root / "library.yaml"
    text = lib.read_text(encoding="utf-8")
    for old, new in library:
        assert old in text
        text = text.replace(old, new, 1)  # the FOPP-96SM part, the first of its group
    lib.write_text(text, encoding="utf-8")
    file = root / "substations" / "gis01" / "substation.yaml"
    text = file.read_text(encoding="utf-8")
    anchor = "  l3_uplinks_per_l2: 2\n"
    file.write_text(text.replace(anchor, anchor + substation), encoding="utf-8")
    loaded = load_substation(file)
    return [i for i in check_report(loaded, build(loaded)).items if i.check == "fibre_cores"]


PCC = """  external_links:
    - { name: PCC, count: 100, speed: 1G, media: SM }
    - { name: Third party, count: 1, speed: 1G, media: MM, redundant: false }
"""


def test_n20_the_example_fits_its_patch_panels_and_adds_no_item(tmp_path: Path) -> None:
    # 4 L3 uplinks need 8 of the two FOPPs' 192 cores; a check that passes adds no item, so
    # the example's pinned check report does not move.
    assert _items(tmp_path) == []


def test_n20_links_that_outnumber_the_cores_warn_by_make_model_and_cabinet(
    tmp_path: Path,
) -> None:
    (item,) = _items(tmp_path, substation=PCC)

    assert item.status is CheckStatus.WARN
    assert (item.panel_id, item.subject) == (None, None)
    assert item.message == (
        "205 fibre links leave the cabinets (204 single-mode, 1 multi-mode) and need 410 "
        "cores, 2 a link, but the patch panels have 192: Hubbell FEUR96LCSM, 96 cores, in "
        "PSA Cabinet - 001 and PSA Cabinet - 002. Add a patch panel or pick one with more "
        "fibre cores on Parts, or under a hand-written panel's Devices \u203a Add device."
    )
    assert item.values == {
        "links": 205,
        "single_mode": 204,
        "multi_mode": 1,
        "cores_needed": 410,
        "cores": 192,
    }


def test_n20_only_the_links_that_leave_the_cabinets_count(tmp_path: Path) -> None:
    # The example's 4 L3 uplinks take 8 cores; its inter-cabinet and in-cabinet cords (about
    # 50 multi-mode links) go straight between the switches and take none.
    assert _items(tmp_path, library=((CORES, "    cores: 4\n"),)) == []
    (item,) = _items(tmp_path / "3", library=((CORES, "    cores: 3\n"),))
    assert (item.values["links"], item.values["cores_needed"], item.values["cores"]) == (4, 8, 6)


def test_n20_a_patch_panel_with_no_cores_is_skipped(tmp_path: Path) -> None:
    (item,) = _items(tmp_path, substation=PCC, library=((CORES, ""), (PIGTAILS, "")))

    assert item.status is CheckStatus.SKIPPED
    assert item.message == (
        "Fibre cores of Hubbell FEUR96LCSM (PSA Cabinet - 001 and PSA Cabinet - 002) not "
        "stated: 1 check skipped. Set Fibre cores on the part in the Library to run it"
    )
    assert item.values == {"skipped": 1, "checks": "fibre cores"}


def test_n20_no_patch_panel_adds_no_item(tmp_path: Path) -> None:
    root = tmp_path / "ex"
    shutil.copytree(REPO / "examples", root)
    panel = root / "substations" / "gis01" / "panels" / "psa1.yaml"  # psa2 mirrors it
    text = panel.read_text(encoding="utf-8")
    start, end = text.index("  - part_id: FOPP-96SM"), text.index("  - part_id: RST2228-L2")
    panel.write_text(text[:start] + text[end:], encoding="utf-8")
    loaded = load_substation(root / "substations" / "gis01" / "substation.yaml")

    assert [i for i in check_report(loaded, build(loaded)).items if i.check == "fibre_cores"] == []


def test_n20_a_copper_link_takes_no_core(tmp_path: Path) -> None:
    rj45 = "  external_links:\n    - { name: SCADA LAN, count: 100, speed: 1G, media: RJ45 }\n"

    assert _items(tmp_path, substation=rj45, library=((CORES, "    cores: 4\n"),)) == []


def test_n20_generated_panels_are_fixed_on_parts(tmp_path: Path) -> None:
    from bomgen.engine.layout import write_generated_panels

    root = tmp_path / "ex"
    shutil.copytree(REPO / "examples", root)
    file = root / "substations" / "gis01" / "substation.yaml"
    text = file.read_text(encoding="utf-8").replace("fed_from: psa3", "fed_from: psa1")
    anchor = "  l3_uplinks_per_l2: 2\n"
    file.write_text(text.replace(anchor, anchor + PCC), encoding="utf-8")
    write_generated_panels(file, replace_hand_written=True, backup=False)
    loaded = load_substation(file)

    (item,) = [i for i in check_report(loaded, build(loaded)).items if i.check == "fibre_cores"]
    assert item.message.endswith(
        "Hubbell FEUR96LCSM, 96 cores, in PSA Cabinet - 001 and PSA Cabinet - 002. Add a patch "
        "panel or pick one with more fibre cores on Parts."
    )


def test_n20_links_accepted_into_loose_material_still_count(tmp_path: Path) -> None:
    import yaml

    from bomgen.engine.cables import loose_item, suggest_cables

    (before,) = _items(tmp_path, substation=PCC)
    file = tmp_path / "ex" / "substations" / "gis01" / "substation.yaml"
    rows = suggest_cables(load_substation(file)).rows
    text = file.read_text(encoding="utf-8")
    accepted = "".join(
        "    - " + yaml.safe_dump(loose_item(r), default_flow_style=True, width=1000) for r in rows
    )
    file.write_text(text.replace("  items:\n", "  items:\n" + accepted, 1), encoding="utf-8")
    loaded = load_substation(file)
    assert suggest_cables(loaded).rows == ()  # every suggestion is now a loose row

    (after,) = [i for i in check_report(loaded, build(loaded)).items if i.check == "fibre_cores"]
    assert after.message == before.message
