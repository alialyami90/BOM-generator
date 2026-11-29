"""Group H: grounding busbars (spec: How each panel BOM groups its materials; Data model
and generation order, step 9)."""

from bomgen.engine.errors import EngineError
from bomgen.engine.items import BomItem
from bomgen.models.bom import BomLine, Group
from bomgen.models.library import Library
from bomgen.models.panel import Panel


def grounding(panel: Panel, library: Library) -> list[BomItem]:
    """One row per busbar the panel names, description only."""
    busbars = library.catalogues.busbars
    items = []
    for key in panel.options.grounding_busbars:
        busbar = busbars.get(key)
        if busbar is None:
            raise EngineError(  # as the loader says it (io/references.unknown_busbar)
                f'{panel.cabinet_name}: "{key}" is not one of the library\'s busbars. Choose the '
                f"grounding busbars from the list under Panels \u203a {panel.cabinet_name} \u203a "
                "Options."
            )
        items.append(
            BomItem(BomLine(group=Group.H, tag=busbar.tag, description=busbar.description, qty=1))
        )
    return items


def misc_items(panel: Panel) -> list[BomItem]:
    """The panel's free-text rows, one lot each (plan M70)."""
    return [
        BomItem(BomLine(group=Group.H, description=text, qty="1 Lot"))
        for text in panel.options.misc_items
    ]
