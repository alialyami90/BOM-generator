"""What the one part picker shows (plan N19, M168; docs/ui/components.md "Part picker").

The API says what a row offers and why it leaves a part out, with the same function
(``offer_refusal``, under ``row_choices``); each part comes with its facts, its marks and
its tags in groups, so the picker formats and compares nothing.
"""

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from bomgen.app.api import Api
from bomgen.app.parts import parts_page, picker_option
from bomgen.io.yaml_source import read_yaml
from bomgen.library_store.store import LibraryStore
from bomgen.models.library import Category, DeviceType, Library

REPO = Path(__file__).parents[3]
EXAMPLES = REPO / "examples"
SHIPPED = REPO / "data" / "library" / "psa-devices.yaml"


def _project(root: Path, library: Path | None = None) -> Path:
    shutil.copytree(EXAMPLES, root / "workspace" / "jfgp2-pkg3")
    project = root / "workspace" / "jfgp2-pkg3"
    if library is not None:
        shutil.copyfile(library, project / "library.yaml")
    return project / "project.yaml"


@pytest.fixture
def project(tmp_path: Path) -> Path:
    return _project(tmp_path)


@pytest.fixture
def store(tmp_path: Path) -> LibraryStore:
    return LibraryStore(tmp_path / "libraries")


@pytest.fixture(scope="module")
def shipped(tmp_path_factory: pytest.TempPathFactory) -> Any:
    root = tmp_path_factory.mktemp("shipped")
    found = parts_page(_project(root, SHIPPED), "gis01", LibraryStore(root / "libraries"))
    json.dumps(found["parts"])
    return found["parts"]


@pytest.fixture(scope="module")
def shipped_library() -> Library:
    return Library.model_validate(read_yaml(SHIPPED).data)


def edit(file: Path, old: str, new: str) -> None:
    text = file.read_text(encoding="utf-8")
    assert old in text
    file.write_text(text.replace(old, new, 1), encoding="utf-8")


def parts(project: Path, store: LibraryStore) -> Any:
    found = parts_page(project, "gis01", store)["parts"]
    json.dumps(found)
    return found


def row(found: Any, entry_id: str) -> Any:
    return next(r for r in found["rows"] if r["id"] == entry_id)


def option(found: Any, category: str, part_id: str) -> Any:
    return next(o for o in found["options"][category] if o["part_id"] == part_id)


def reasons(r: Any) -> dict[str, str]:
    return {x["part_id"]: x["reason"] for x in r["picker"]["others"]}


# ---------- what a row offers, and why it leaves a part out ----------


def test_a_row_offers_or_explains_every_part_of_its_category(
    shipped: Any, shipped_library: Library
) -> None:
    switches = {d.part_id for d in shipped_library.devices if d.category is Category.NETWORK_SWITCH}
    for entry in ("l1", "l2", "ext-esw"):
        r = row(shipped, entry)
        offered = {c["part_id"] for c in r["choices"]}
        others = set(reasons(r))
        assert offered | others == switches, entry
        assert not offered & others, entry


def test_a_part_of_another_level_says_which_level_the_row_takes(shipped: Any) -> None:
    said = reasons(row(shipped, "l2"))

    assert said["RST2228-L1-24MM"] == "An L1 switch. This row takes L2 switches."
    assert said["SEL-2730M-EXT"] == "An EXT switch. This row takes L2 switches."


def test_a_tiered_alternative_says_its_tier_and_its_original(shipped: Any) -> None:
    # the row's part is in the RST2228-L2 group: none of the group is left out as an alternative
    assert not any(k.startswith("RST2228-L2.") for k in reasons(row(shipped, "l2")))
    # a new substation's L2 row has no part yet: the group's alternatives say why they wait
    fresh = {d["role"]: d for d in shipped["default_rows"]}["l2_switch"]

    assert reasons(fresh)["RST2228-L2.MOXA-LOW"] == (
        "A low-tier alternative to Siemens RST-2228, not to this row's part."
    )


def test_an_obsolete_part_names_its_successor_or_says_there_is_none(
    project: Path, store: LibraryStore
) -> None:
    library = project.parent / "library.yaml"
    old = "  - part_id: RST2228-L2.MOXA-LOW\n"
    edit(library, old, old + "    state: obsolete\n    successor: RST2228-L2\n")
    old = "  - part_id: RST2228-L2.MOXA-MID\n"
    edit(library, old, old + "    state: obsolete\n")

    said = reasons(row(parts(project, store), "l2"))

    assert said["RST2228-L2.MOXA-LOW"] == "Obsolete. Siemens RST-2228 replaces it."
    assert said["RST2228-L2.MOXA-MID"] == "Obsolete. The library names no successor."


def test_the_rule_line_says_what_the_row_offers(shipped: Any) -> None:
    assert row(shipped, "l2")["picker"]["rule"] == (
        "L2 switches, and the alternatives of the row's part"
    )
    fresh = {d["role"]: d for d in shipped["default_rows"]}
    assert fresh["l2_switch"]["picker"]["rule"] == "L2 switches"
    assert fresh["kvm"]["picker"]["rule"] == "KVM parts"


# ---------- each part's facts, marks and tags ----------


def test_an_option_carries_its_facts_role_code_and_description(shipped: Any) -> None:
    o = option(shipped, "network_switch", "RST2228-L2")

    assert o["role"] == "L2 switch"
    assert o["facts"] == ["125 V DC", "77 W", "1 U", "20 \u00d7 1G SFP"]
    assert o["ordering_code"].startswith("6GK6222-6AB00")
    # as the Library list takes it out, so the one search finds the same words (M140)
    assert o["description"] == "LAN- Industrial Ethernet switch (Level-2)"
    assert o["port_total"] == 24
    assert o["category"] == "network_switch"


def test_an_alternative_option_leads_its_facts_with_its_tier_line(shipped: Any) -> None:
    o = option(shipped, "network_switch", "RST2228-L2.MOXA-LOW")

    assert o["facts"][0] == "Low-tier alternative to Siemens RST-2228"


def test_an_options_tags_come_in_groups_and_the_port_count_has_no_chip(shipped: Any) -> None:
    chips = option(shipped, "network_switch", "RST2228-L2")["chips"]

    assert chips == [
        {"group": "Category", "label": "Network switch"},
        {"group": "Level", "label": "L2 switch"},
        {"group": "Ports", "label": "1G SFP"},
        {"group": "Supply", "label": "125 V DC"},
        {"group": "Dual feed", "label": "Dual feed"},
        {"group": "Temperature", "label": "Rated to \u221240 °C"},
        {"group": "Rack-mount", "label": "Rack-mount"},
    ]


def test_an_assumed_figure_is_marked_by_name(shipped: Any) -> None:
    marks = option(shipped, "network_switch", "RST2228-L2")["marks"]

    assert marks == [
        {
            "kind": "warn",
            "text": "Assumed ports",
            "title": "The library assumes the ports: the spec's example workbook.",
        }
    ]


def _part(**more: Any) -> DeviceType:
    return DeviceType.model_validate(
        {
            "part_id": "X-1",
            "category": "firewall",
            "make": "Acme",
            "model": "FW-1",
            "description_template": "Firewall {lan}",
            "supply_type": "VDC",
            "voltage_v": 125,
            "unit_power_w": 20,
            "load_type": "CONTINUOUS",
            "power_supplies": 1,
            "height_u": 1,
        }
        | more
    )


def test_a_confirmed_record_shows_no_mark_and_the_others_say_their_grade() -> None:
    def texts(grade: str | None, **more: Any) -> list[str]:
        found = picker_option(_part(**more), grade=grade, on_list=True, original=None)
        return [m["text"] for m in found["marks"]]

    assert texts("confirmed") == []
    assert texts(None) == []
    assert texts("partial") == ["Partial record"]
    assert texts("unverified") == ["Unverified record"]


def test_marks_come_worst_first_with_state_list_and_figures() -> None:
    sources = {
        "unit_power_w": {"kind": "assumed", "ref": "a guess"},
        "inrush_a": {"kind": "assumed", "ref": "another"},
    }
    found = picker_option(
        _part(state="draft", sources=sources, inrush_a=4),
        grade="partial",
        on_list=False,
        original=None,
    )

    assert [(m["kind"], m["text"]) for m in found["marks"]] == [
        ("warn", "Not on the list"),
        ("warn", "Assumed figures"),
        ("warn", "Draft"),
        ("plain", "Partial record"),
    ]
    assert found["marks"][1]["title"] == (
        "The library assumes the power: a guess; the inrush: another."
    )
    obsolete = picker_option(_part(state="obsolete"), grade=None, on_list=True, original=None)
    assert obsolete["marks"][0] == {
        "kind": "bad",
        "text": "Obsolete",
        "title": "Obsolete. The library names no successor.",
    }
    reviewed = picker_option(_part(state="reviewed"), grade=None, on_list=True, original=None)
    assert reviewed["marks"] == [
        {"kind": "info", "text": "Reviewed", "title": "Reviewed, not yet released."}
    ]


def test_a_part_with_another_supply_than_the_rows_part_is_marked_for_that_row(
    shipped: Any,
) -> None:
    """Q136 (3) (a): the picker compares a part with the row's part; the API does it."""
    r = row(shipped, "l2")
    found = {k: v for k, v in r["picker"]["marks"].items()}
    other = [
        o for o in shipped["options"]["network_switch"] if o["supply"] and o["supply"] != "125 V DC"
    ]
    assert other
    for o in other:
        assert found[o["part_id"]] == [
            {
                "kind": "warn",
                "text": f"{o['supply']} supply",
                "title": f"The row's part, Siemens RST-2228, runs on 125 V DC; "
                f"this one on {o['supply']}.",
            }
        ]
    assert "RST2228-L2" not in found


def test_an_sfp_row_and_the_accessories_say_their_rule(project: Path, store: LibraryStore) -> None:
    found = parts(project, store)
    sfps = [f for r in found["rows"] for f in r["sfp"]]
    assert sfps
    words = {"MM": "multi-mode", "SM": "single-mode"}
    for f in sfps:
        assert f["picker"]["rule"] == f"SFPs for {f['speed']} {words[f['media']]}"
    gps = next(r for r in found["rows"] if r["accessories"])
    assert gps["accessories"]["picker"]["rule"].startswith("The accessories of ")


# ---------- the list every other screen picks from ----------


def test_the_part_picker_endpoint_lists_every_own_part(project: Path, tmp_path: Path) -> None:
    api = Api(env={"BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries")})
    reply = api.part_picker(str(project), "gis01")

    data: Any = reply["data"]
    data = reply["data"]
    library = Library.model_validate(read_yaml(project.parent / "library.yaml").data)
    assert [p["part_id"] for p in data["parts"]] == [d.part_id for d in library.devices]
    assert data["rule"] == "Any library part"
    assert set(data["library"]) == {"name", "version"}
    first = data["parts"][0]
    assert {"facts", "marks", "chips", "role", "description", "ordering_code"} <= set(first)


# ---------- the substation's own parts as ordered (plan M183; ADR 0024) ----------

GW = "SEL-3555-GW+gw"  # the gateway row's part as ordered: io/derived.py's id
ORDERED = ("    l2_ports: 1  # ASSUMED\n", "    l2_ports: 1\n    ordering_code: 3555-GW-X1\n")


def _api(tmp_path: Path) -> Api:
    return Api(
        env={
            "BOMGEN_LIBRARY_HOME": str(tmp_path / "libraries"),
            "BOMGEN_WORKSPACE": str(tmp_path / "workspace"),
            "BOMGEN_APP_HOME": str(tmp_path / "app"),
        }
    )


def _ok(envelope: dict[str, Any]) -> Any:
    assert envelope["ok"] is True, envelope
    json.dumps(envelope)
    return envelope["data"]


def _ordered(project: Path, *more: tuple[str, str]) -> None:
    substation = project.parent / "substations" / "gis01" / "substation.yaml"
    for old, new in (ORDERED, *more):
        edit(substation, old, new)


def test_m183_the_substations_parts_list_adds_each_rows_part_as_ordered(
    project: Path, tmp_path: Path
) -> None:
    """The panel editor's Add device and Spares' Add item pick a row's part as ordered: the
    list of every library part, and the derived parts in a list of their own, each with the
    row's name as Parts gives it and what the row changed first among its facts."""
    _ordered(project)
    api = _api(tmp_path)

    found = _ok(api.substation_part_picker(str(project), "gis01"))
    every = _ok(api.part_picker(str(project), "gis01"))

    assert found["parts"] == every["parts"]  # the library's own parts, as App.allParts has them
    assert [o["part_id"] for o in found["ordered"]] == [GW]
    gw = found["ordered"][0]
    assert gw["row"] == "Gateway"
    assert (gw["make"], gw["model"]) == ("SEL", "SEL-3555")
    assert gw["ordering_code"] == "3555-GW-X1"  # the search finds the row's part number
    base = next(p for p in every["parts"] if p["part_id"] == "SEL-3555-GW")
    assert gw["facts"] == ["Part number 3555-GW-X1", *base["facts"]]
    assert found["rule"] == "The parts as ordered on Parts, and any library part"


def test_m183_a_rows_overrides_and_sfp_choices_are_counted_as_parts_counts_them(
    project: Path, tmp_path: Path
) -> None:
    """components.md "Part row": "N overrides", value overrides and SFP choices together, a
    count and never a list; the figures are the part's as ordered."""
    code = "    ordering_code: 3555-GW-X1\n"
    _ordered(project, (code, code + "    overrides: { voltage_v: 24, unit_power_w: 40 }\n"))

    (gw,) = _ok(_api(tmp_path).substation_part_picker(str(project), "gis01"))["ordered"]

    assert gw["facts"][:4] == ["Part number 3555-GW-X1", "2 overrides", "24 V DC", "40 W"]


def test_m183_with_no_part_as_ordered_the_list_is_every_library_part(
    project: Path, tmp_path: Path
) -> None:
    api = _api(tmp_path)

    found = _ok(api.substation_part_picker(str(project), "gis01"))

    assert found == _ok(api.part_picker(str(project), "gis01")) | {"ordered": []}
    assert "ordered" not in _ok(api.part_picker(str(project), "gis01"))  # unchanged


def test_m183_a_hand_written_panel_takes_a_rows_part_as_ordered(
    project: Path, tmp_path: Path
) -> None:
    """Add device writes the whole device list; a derived id is one of the substation's
    library, so the panel's row prints the row's part number and figures."""
    _ordered(project)
    devices = [{"part_id": "NAP-F23"}, {"part_id": GW}]

    page = _ok(_api(tmp_path).set_panel_field(str(project), "gis01", "ws", ["devices"], devices))

    assert [d["part_id"] for d in page["devices"]] == ["NAP-F23", GW]


def test_m183_a_spare_item_takes_a_rows_part_as_ordered(project: Path, tmp_path: Path) -> None:
    _ordered(project)
    api = _api(tmp_path)
    extra = [{"part_id": GW, "qty": 1}]

    _ok(api.set_substation_field(str(project), "gis01", ["spares_list", "extra"], extra))
    page = _ok(api.spares(str(project), "gis01"))

    assert page["reason"] is None, page["detail"]
    assert page["extra"] == extra
    assert page["lines"][-1]["ordering_code"] == "3555-GW-X1"
