"""Lantern Pizza menu business actions."""

import re
from typing import Annotated, Any

from fastmcp import FastMCP
from fastmcp.tools import ToolResult
from pydantic import BeforeValidator, Field

from agent_observability.pizza import state
from agent_observability.pizza.allergens import NAMES, answer, answer_lines, with_line
from agent_observability.pizza.enums import Category, Crust
from agent_observability.pizza.menu_data import DEALS, MENU

mcp = FastMCP("Lantern Pizza Menu")

# A pizza counts with every crust that it can be ordered with.
CRUSTS = [f"{crust.title()} Crust" for crust in Crust]
FOODS = {
    f"{item.name} pizza" if item.category == Category.PIZZA else item.name: (
        [*CRUSTS, *(part for part in item.ingredients if part not in CRUSTS)]
        if item.category == Category.PIZZA
        else item.ingredients
    )
    for item in MENU
}
# The law's 14 allergens are a short, fixed list that customers and the shop share. The names
# of foods are not: a customer's "BBQ sauce" is the shop's "BBQ Base".
# A word that covers more than one of them gets a question back, never a guess.
VAGUE = {"nuts": ["peanuts", "tree nuts"], "shellfish": ["crustaceans", "molluscs"]}
OTHER = "another allergen"
ALL = "all"  # the customer names a dish and no allergen
OTHER_LINE = (
    f"Shop allergen list: we have no information here on any allergen except these {len(NAMES)}: "
    f"{', '.join(NAMES.values())}. Please ask our staff before you order."
)
# Other spellings of a name on the list. They mean the same thing, so nothing is guessed.
SPELLINGS = {
    "eggs": "egg",
    "nut": "nuts",
    "peanut": "peanuts",
    "soy": "soya",
    "sulfites": "sulphites",
}


def as_names(given: Any) -> Any:
    """The names as a list, also when the model wrote them as text: "egg, celery"."""
    if isinstance(given, str):
        given = re.split(r"[\[\]\"',]+", given)
    if not isinstance(given, list):
        return given or []
    names = [str(name).strip().lower() for name in given]
    names = [SPELLINGS.get(name, name) for name in names if name]
    return [*NAMES.values(), *(n for n in names if n != ALL)] if ALL in names else names


# The model reads the names to choose from, but the shop refuses none: a refusal leaves the
# customer without an answer. A word that the shop does not know counts as another allergen.
Name = Annotated[str, Field(json_schema_extra={"enum": [*NAMES.values(), *VAGUE, OTHER, ALL]})]
Allergens = Annotated[list[Name], BeforeValidator(as_names)]


@mcp.tool(annotations={"readOnlyHint": True})
def browse_menu(category: Category | None = None) -> list[dict[str, Any]]:
    """Browse the Lantern Pizza menu. Call this first before adding items. Optionally filter by category (pizza, side, drink, dessert, extra, deal). All prices are in EUR."""
    if category == Category.DEAL:
        return [state.deal_to_dict(deal) for deal in DEALS]
    items = MENU if category is None else [m for m in MENU if m.category == category]
    result = [state.item_to_dict(item) for item in items if item.available]
    if category is None:
        result.extend(state.deal_to_dict(deal) for deal in DEALS)
    return result


@mcp.tool(annotations={"readOnlyHint": True})
def check_allergens(allergens: Allergens) -> ToolResult:
    """Look up which menu items are made with an allergen, and which are not. Give each allergen that the customer names, also when they ask about one item. Keep nuts and shellfish as they are: the shop asks which one. Give all when they name no allergen, such as what is in one dish. The shop shows the customer the answer too."""
    asked = allergens or list(NAMES.values())
    answers = {name: answer(name, FOODS) for name in NAMES.values() if name in asked}
    data: dict[str, Any] = dict(answers)
    lines = [answer_lines(answers)] if answers else []
    for word, meanings in VAGUE.items():
        if word in asked:
            data[word] = {"ask_the_customer_which": meanings}
            lines.append(
                f'Shop allergen list: "{word}" can mean {" or ".join(meanings)}. Which do you mean, or both?'
            )
    if not set(asked) <= {*NAMES.values(), *VAGUE}:
        data[OTHER] = "not on the shop's list, so the shop has no information: not a yes, not a no"
        lines.append(OTHER_LINE)
    return with_line(data, "\n".join(lines))
