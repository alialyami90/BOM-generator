"""Breaker and auxiliary-contact rows (spec: Derivation rules -> Breaker part numbers;
Columns of a panel BOM, DESCRIPTION)."""

from collections.abc import Iterator
from contextlib import contextmanager

from bomgen.engine.errors import EngineError
from bomgen.models.bom import BomLine, Group
from bomgen.models.library import DeviceType, Library, McbCatalogue, SupplyType
from bomgen.models.panel import Panel, PanelKind

ADD_LARGER = "Add a larger rating under Library \u203a Catalogues \u203a MCBs."


@contextmanager
def for_breakers(panel: Panel, breakers: str) -> Iterator[None]:
    """Puts the cabinet and the breakers being sized in front of a stop of the helpers
    below, which know neither (ADR 0045 rule 1)."""
    try:
        yield
    except EngineError as error:
        raise EngineError(f"{panel.cabinet_name}, {breakers}: {error}") from error


def rating_at_least(mcb: McbCatalogue, amps: float) -> int:
    """The smallest rating of the MCB set ``mcb`` of at least ``amps``."""
    ratings = mcb.ratings_a
    for rating in ratings:
        if rating >= amps:
            return rating
    raise EngineError(
        f"The {mcb.make} {mcb.family} MCB set has no rating of at least {amps:.2f} A; its "
        f"largest is {ratings[-1]} A. {ADD_LARGER}"
    )


def rating_above(mcb: McbCatalogue, amps: float) -> int:
    """The smallest rating of the MCB set ``mcb`` strictly above ``amps``."""
    ratings = mcb.ratings_a
    for rating in ratings:
        if rating > amps:
            return rating
    raise EngineError(
        f"The {mcb.make} {mcb.family} MCB set has no rating above {amps:g} A; its largest is "
        f"{ratings[-1]} A. {ADD_LARGER}"
    )


def amps_list(mcb: McbCatalogue) -> str:
    """The set's ratings as a sentence says them: ``1, 2, 6, 10 and 16 A``."""
    ratings = [str(rating) for rating in mcb.ratings_a]
    head = ", ".join(ratings[:-1])
    return f"{head} and {ratings[-1]} A" if head else f"{ratings[-1]} A"


def mcb_line(mcb: McbCatalogue, group: Group, tag: str, rating: int, load: str) -> BomLine:
    """``<rating>A, <poles>P MCB For <load>`` with the set's code in F and G. The AC
    branches take ``catalogues.mcb``, the DC ones ``catalogues.dc_mcb`` (ADR 0023)."""
    if rating not in mcb.ratings_a:  # the loader refuses a typed one first (plan M106)
        raise EngineError(
            f"{tag}: {rating} A is not in the {mcb.make} {mcb.family} MCB set; it has "
            f"{amps_list(mcb)}. Set one of these ratings."
        )
    code = mcb.code_for(rating)
    return BomLine(
        group=group,
        tag=tag,
        description=f"{rating}A, {mcb.poles}P MCB For {load}",
        qty=1,
        make=mcb.make,
        model=code,
        ordering_code=code,
    )


def aux_contact_line(
    library: Library, group: Group, description: str, qty: int, hwio: int
) -> BomLine:
    """The auxiliary contacts of a group's breakers, one untagged row."""
    aux = library.catalogues.aux_contact
    return BomLine(
        group=group,
        description=description,
        qty=qty,
        make=aux.make,
        model=aux.model,
        ordering_code=aux.ordering_code,
        hwio=hwio,
    )


def has_branch_mcb(device: DeviceType) -> bool:
    """Whether each unit gets its own branch MCB: a DC device with two supplies (group F)
    or an AC-powered one (group E, ADR 0025)."""
    if device.power_supplies == 2:
        return True
    return device.supply_type is SupplyType.VAC and not device.excluded_from_power


def alarms_wired(panel: Panel) -> bool:
    """Whether the panel's aux contacts are wired to the Axion DI cards (plan Q31: the
    console's are not; the workbook gives it no HWIO column)."""
    return panel.kind is not PanelKind.CONSOLE
