"""Lantern Pizza menu business actions."""

from enum import StrEnum
from typing import Any

from fastmcp import FastMCP
from fastmcp.tools import ToolResult

from agent_observability.pizza import state
from agent_observability.pizza.allergens import allergens_of, full_line, not_known, with_line
from agent_observability.pizza.enums import Category, Crust
from agent_observability.pizza.menu_data import DEALS, MENU

mcp = FastMCP("Lantern Pizza Menu")

# What a customer can ask about, by name. The pizza Pepperoni hides the topping Pepperoni: a
# question about either gets the pizza's answer, which also holds the topping's allergens.
DISHES = {item.name: item.ingredients for item in MENU}
CRUSTS = [f"{crust.title()} Crust" for crust in Crust]
INGREDIENTS = dict.fromkeys(CRUSTS + [part for parts in DISHES.values() for part in parts])
FOODS = {name: [name] for name in INGREDIENTS} | DISHES
Food = StrEnum("Food", {name: name for name in FOODS})  # type: ignore[misc]
PIZZAS = {item.name for item in MENU if item.category == Category.PIZZA}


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
def check_allergens(name: Food) -> ToolResult:
    """Look up the allergens of one menu item or one ingredient. The shop shows the customer the answer too."""
    food = str(name)
    ingredients = FOODS[food]
    data = {"name": food, "contains": allergens_of(ingredients)}
    if unknown := not_known(ingredients):
        data["allergens_not_known_for"] = unknown
    if food not in DISHES:  # "Chicken" has no allergens; the BBQ Chicken does
        data["about"] = "this ingredient alone, not a dish"
        text = full_line(f"{food} (this ingredient alone)", ingredients)
        return with_line(data, text + " A dish made with it can contain more.")
    return with_line(data, full_line(f"{food} pizza" if food in PIZZAS else food, ingredients))
