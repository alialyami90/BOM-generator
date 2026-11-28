"""The names of Parts rows, below the app (plan M146, Q156 (1) option (a)): the engine's
sentences and every screen name a row alike (docs/ui/components.md "Names of rows")."""

import subprocess
import sys
from pathlib import Path

from bomgen.engine.names import (
    CATEGORY_LABEL,
    ROLE_LABEL,
    category_of,
    label_of,
    numbered_labels,
    row_label,
    row_names,
)
from bomgen.io.loader import load_substation
from bomgen.models.library import Category
from bomgen.models.substation import Equipment, EquipmentRole

EXAMPLE = Path(__file__).parents[3] / "examples" / "substations" / "gis01" / "substation.yaml"


def test_q156_a_the_names_module_and_the_engine_import_no_app_module() -> None:
    """The engine cannot import the app; the names live below it."""
    code = (
        "import sys, bomgen.engine.names, bomgen.engine.layout, bomgen.engine.preview, "
        "bomgen.engine.overrides; print([m for m in sys.modules if m.startswith('bomgen.app')])"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"


def test_q156_a_a_row_is_named_by_its_role_else_its_parts_category() -> None:
    assert label_of(EquipmentRole.L1_SWITCH, Category.NETWORK_SWITCH) == "L1 switch"
    assert label_of(EquipmentRole.OTHER, Category.IO_CHASSIS) == "I/O rack"
    assert label_of(EquipmentRole.OTHER, None) == "Other"
    assert label_of(None, Category.RTAC) == "RTAC"  # a role a hand-edited file misspelt
    assert ROLE_LABEL[EquipmentRole.TIME_SERVER] == CATEGORY_LABEL[Category.GPS_CLOCK]


def test_q156_a_a_row_without_a_part_takes_its_roles_category() -> None:
    assert category_of(EquipmentRole.L1_SWITCH, None) is Category.NETWORK_SWITCH
    assert category_of(EquipmentRole.OTHER, None) is None


def test_q156_a_rows_that_share_a_label_are_all_numbered_in_parts_order() -> None:
    rows = [{"label": "Monitor"}, {"label": "RTAC"}, {"label": "Monitor"}]
    numbered_labels(rows)
    assert [r["label"] for r in rows] == ["Monitor 1", "RTAC", "Monitor 2"]


def test_q156_a_row_names_are_each_rows_numbered_label_by_its_id() -> None:
    example = load_substation(EXAMPLE)
    clock = Equipment(id="clock", part_id="SEL-2488", role=EquipmentRole.TIME_SERVER)
    rows = [*example.substation.equipment, clock]

    names = row_names(rows, example.library)

    assert names["l1"] == "L1 switch"
    assert names["hwio"] == "I/O rack"
    assert (names["gps"], names["clock"]) == ("Time server clock 1", "Time server clock 2")
    assert row_label(clock, example.library) == "Time server clock"
