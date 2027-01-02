"""The shop states its allergens twice: per item in menu.json, per ingredient in
allergen_info.md. The bot reads both, so they must say the same."""

import re

import pytest

from agent_observability.pizza.domain import MenuItem
from agent_observability.pizza.enums import Category
from agent_observability.pizza.menu_data import MENU
from agent_observability.settings.resources import project_path

WORDS = {"GL": "gluten", "MI": "milk", "EG": "egg", "CE": "celery", "SU": "sulphites"}
# A menu description's words, and the row of the allergen page they mean.
ROWS = {
    "classic tomato sauce": "Classic Tomato",
    "tomato sauce": "Classic Tomato",
    "bbq sauce": "BBQ Base",
    "mozzarella": "Mozzarella",
    "pepperoni": "Pepperoni",
    "classic pepperoni": "Pepperoni",
    "grilled chicken": "Chicken",
    "red onion": "Onions",
    "mixed peppers": "Peppers",
    "mushrooms": "Mushrooms",
}
# The allergen page has no row for these, so this test cannot vouch for them.
NO_ROW = {"fresh basil", "sweetcorn", "ham", "bacon", "sausage"}


def allergen_page() -> dict[str, set[str]]:
    """Each row of the page's tables, with the allergens it ticks."""
    rows: dict[str, set[str]] = {}
    head: list[str] = []
    for line in project_path("knowledge_base/allergen_info.md").read_text().splitlines():
        if not line.startswith("|"):
            head = []
            continue
        name, *cells = [cell.strip() for cell in line.strip("|").split("|")]
        if not head:
            head = cells
        elif not name.startswith("-"):
            ticked = [code for code, cell in zip(head, cells, strict=True) if cell == "✓"]
            rows[name] = {WORDS[code] for code in ticked}
    return rows


def ingredients(description: str) -> list[str]:
    return [part.lower() for part in re.split(r",\s*", description.rstrip("."))]


def items(*categories: Category) -> list[MenuItem]:
    return [item for item in MENU if item.category in categories]


@pytest.mark.parametrize("pizza", items(Category.PIZZA), ids=lambda item: item.id)
def test_a_pizza_lists_the_allergens_of_its_crust_sauce_and_toppings(pizza):
    page = allergen_page()
    parts = [part for part in ingredients(pizza.description) if part not in NO_ROW]
    expected = page["Original Crust"].union(*(page[ROWS[part]] for part in parts))
    assert sorted(pizza.allergens) == sorted(expected)


@pytest.mark.parametrize(
    "item", items(Category.SIDE, Category.EXTRA, Category.DESSERT), ids=lambda item: item.id
)
def test_a_side_or_dessert_lists_the_allergens_of_its_row(item):
    assert sorted(item.allergens) == sorted(allergen_page()[item.name])


def test_the_wings_list_the_allergens_of_their_bbq_dip():
    page = allergen_page()
    assert page["BBQ Base"] <= page["Chicken Wings"]


def test_drinks_list_no_allergens():
    assert all(not item.allergens for item in items(Category.DRINK))
