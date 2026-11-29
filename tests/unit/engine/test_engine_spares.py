"""The spares list: spare quantities from the design basis policy, then the substation's
overrides, exclusions and extras (ADR 0035, plan M64, Q65)."""

from dataclasses import replace
from pathlib import Path

import pytest

from bomgen.engine.pipeline import build
from bomgen.engine.spares import spares
from bomgen.io.loader import LoadedSubstation, load_substation
from bomgen.models.bom import SpareLine
from bomgen.models.library import Category
from bomgen.models.substation import (
    CatalogueFamily,
    DesignBasis,
    SpareExtra,
    SparesList,
    SparesPolicy,
)

EXAMPLE = Path(__file__).parents[3] / "examples" / "substations" / "gis01" / "substation.yaml"
SX = "6GK6000-8FG51-0AA0"  # 84 installed
LX = "6GK6000-8FG52-0AA0"  # 4 installed


@pytest.fixture(scope="module")
def example() -> LoadedSubstation:
    return load_substation(EXAMPLE)


def setup(
    loaded: LoadedSubstation, policy: SparesPolicy | None, overrides: SparesList | None = None
) -> list[SpareLine]:
    substation = loaded.substation.model_copy(
        update={
            "design_basis": DesignBasis(spares_policy=policy) if policy else None,
            "spares_list": overrides,
        }
    )
    target = replace(loaded, substation=substation)
    return list(spares(target, build(target)).lines)


SFP_10 = SparesPolicy(percent={Category.SFP: 10}, minimum_per_part=1, categories=[Category.SFP])


def by_code(lines: list[SpareLine]) -> dict[str | None, SpareLine]:
    return {line.ordering_code: line for line in lines}


def test_no_policy_and_no_overrides_is_an_empty_list(example: LoadedSubstation) -> None:
    assert setup(example, None) == []


def test_percent_with_minimum_one(example: LoadedSubstation) -> None:
    lines = by_code(setup(example, SFP_10))
    assert set(lines) == {SX, LX, "6GK6000-8FE51-0AA0", "FR-TRAN-SX"}
    assert (lines[SX].installed, lines[SX].spare) == (84, 9)
    assert lines[SX].basis == "10% of 84, min 1 = 9"
    assert (lines[LX].installed, lines[LX].spare) == (4, 1)
    assert lines[LX].basis == "10% of 4, min 1 = 1"
    assert lines[SX].percent == 10
    assert lines[SX].minimum == 1


def test_a_category_without_a_percent_gets_the_minimum(example: LoadedSubstation) -> None:
    policy = SparesPolicy(minimum_per_part=2, categories=[Category.FAN])
    (fan,) = setup(example, policy)
    assert (fan.installed, fan.spare, fan.basis) == (6, 2, "0% of 6, min 2 = 2")


def test_a_zero_result_is_left_out(example: LoadedSubstation) -> None:
    assert setup(example, SparesPolicy(minimum_per_part=0, categories=[Category.FAN])) == []


def test_the_minimum_is_one_unless_the_policy_says_otherwise(example: LoadedSubstation) -> None:
    # Q65 (answered 2026-11-04): percent of installed, rounded up, at least one.
    (fan,) = setup(example, SparesPolicy(categories=[Category.FAN]))
    assert (fan.installed, fan.spare, fan.basis) == (6, 1, "0% of 6, min 1 = 1")


def test_override_replaces_computed_qty(example: LoadedSubstation) -> None:
    lines = by_code(setup(example, SFP_10, SparesList(items={SX: 12})))
    assert (lines[SX].spare, lines[SX].basis, lines[SX].overridden) == (
        12,
        "set to 12 (rule gives 9)",
        True,
    )


def test_an_override_adds_a_line_outside_the_policy(example: LoadedSubstation) -> None:
    (mcb,) = setup(example, None, SparesList(items={"A9F74202": 5}))
    assert (mcb.installed, mcb.spare, mcb.basis) == (77, 5, "set to 5")


def test_excluded_line_absent(example: LoadedSubstation) -> None:
    lines = by_code(setup(example, SFP_10, SparesList(excluded=[LX])))
    assert LX not in lines
    assert SX in lines


def test_extras_follow_with_no_installed_qty(example: LoadedSubstation) -> None:
    extras = [
        SpareExtra(part_id="SK3243-FAN", qty=2),
        SpareExtra(description="Fuse kit", qty=1),
    ]
    *_, fan, fuse = setup(example, SFP_10, SparesList(extra=extras))
    assert (fan.installed, fan.spare, fan.ordering_code, fan.basis) == (
        None,
        2,
        "SK 3243.100",
        "added",
    )
    assert (fuse.description, fuse.make, fuse.spare) == ("Fuse kit", None, 1)


def test_an_extra_needs_a_part_or_a_description() -> None:
    with pytest.raises(ValueError, match="exactly one"):
        SpareExtra(qty=1)


# ADR 0047 (Proposed, plan M171, D12 (a)): a rule per catalogue family beside the categories.
MCB_10 = SparesPolicy(families=[CatalogueFamily.MCB], family_percent={CatalogueFamily.MCB: 10})


def test_a_family_rule_gives_each_mcb_rating_its_own_line(example: LoadedSubstation) -> None:
    lines = by_code(setup(example, MCB_10))
    assert {code: (line.installed, line.spare) for code, line in lines.items()} == {
        "A9F74206": (7, 1),
        "A9F74201": (9, 1),
        "A9F74202": (77, 8),
        "A9F74216": (5, 1),
        "A9F74210": (1, 1),
    }
    two = lines["A9F74202"]
    assert two.basis == "10% of 77, min 1 = 8"
    assert (two.percent, two.minimum, two.overridden) == (10, 1, False)
    assert two.summary_line is not None


def test_each_terminal_block_type_is_its_own_line(example: LoadedSubstation) -> None:
    family = CatalogueFamily.TERMINAL_BLOCKS
    policy = SparesPolicy(families=[family], family_percent={family: 5})
    lines = by_code(setup(example, policy))
    assert {code: (line.model, line.installed, line.spare) for code, line in lines.items()} == {
        "3044199": ("UT-16", 66, 4),
        "3064085": ("UT-2.5-MTD", 313, 16),
        "3046362": ("UT-2.5-MT", 382, 20),
    }
    assert lines["3046362"].basis == "5% of 382, min 1 = 20"


def test_auxiliary_contacts_are_a_family_of_their_own(example: LoadedSubstation) -> None:
    family = CatalogueFamily.AUX_CONTACT
    policy = SparesPolicy(families=[family], family_percent={family: 10})
    (aux,) = setup(example, policy)
    assert (aux.ordering_code, aux.installed, aux.spare) == ("A9A26924", 22, 3)
    assert "A9A26924" not in by_code(setup(example, MCB_10))


def test_a_family_without_a_percent_gets_the_minimum(example: LoadedSubstation) -> None:
    policy = SparesPolicy(minimum_per_part=2, families=[CatalogueFamily.MCB])
    lines = by_code(setup(example, policy))
    assert (lines["A9F74202"].spare, lines["A9F74202"].basis) == (2, "0% of 77, min 2 = 2")


def test_a_percent_for_a_family_not_named_gives_nothing(example: LoadedSubstation) -> None:
    assert setup(example, SparesPolicy(family_percent={CatalogueFamily.MCB: 10})) == []


def test_categories_and_families_together_keep_the_summary_order(
    example: LoadedSubstation,
) -> None:
    both = SFP_10.model_copy(
        update={"families": MCB_10.families, "family_percent": MCB_10.family_percent}
    )
    lines = setup(example, both)
    assert {SX, LX, "A9F74202", "A9F74216"} <= {line.ordering_code for line in lines}
    order = [line.summary_line for line in lines]
    assert order == sorted(n for n in order if n is not None)


def test_an_override_on_a_family_line_says_what_the_rule_gives(
    example: LoadedSubstation,
) -> None:
    two = by_code(setup(example, MCB_10, SparesList(items={"A9F74202": 5})))["A9F74202"]
    assert (two.spare, two.basis, two.overridden, two.rule_spare) == (
        5,
        "set to 5 (rule gives 8)",
        True,
        8,
    )


def test_an_excluded_family_line_is_left_out(example: LoadedSubstation) -> None:
    lines = by_code(setup(example, MCB_10, SparesList(excluded=["A9F74202"])))
    assert "A9F74202" not in lines
    assert "A9F74201" in lines


def test_a_dc_mcb_set_of_its_own_is_in_the_mcb_family(example: LoadedSubstation) -> None:
    catalogues = example.library.catalogues
    dc = catalogues.mcb.model_copy(
        update={
            "make": "ABB",
            "code_pattern": "S202M-C{rating}DC",
            "codes": None,
            "dc_rating_v": 250.0,
        }
    )
    library = example.library.model_copy(
        update={"catalogues": catalogues.model_copy(update={"mcb_dc": dc})}
    )
    lines = by_code(setup(replace(example, library=library), MCB_10))
    assert lines["S202M-C16DC"].make == "ABB"
    assert "A9F74202" in lines  # the AC set's lines stay


def test_a_family_percentage_reads_in_words() -> None:
    with pytest.raises(ValueError, match=r"Enter a percentage of 0 or more, for example 10."):
        SparesPolicy.model_validate({"families": ["mcb"], "family_percent": {"mcb": -1}})


def test_a_family_must_be_one_the_bom_lists_by_code() -> None:
    with pytest.raises(ValueError, match="'mcb', 'aux_contact' or 'terminal_blocks'"):
        SparesPolicy.model_validate({"families": ["busbars"]})
