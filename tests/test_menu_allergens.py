"""Each allergen is stated once, per ingredient, on the allergen page. The menu lists what an
item is made of, and its allergens follow from that."""

import json
import re

import pytest

from agent_observability.pizza import allergens, state
from agent_observability.pizza.allergens import read_page
from agent_observability.pizza.domain import MenuItem
from agent_observability.pizza.enums import Category
from agent_observability.pizza.menu_data import MENU, MENU_BY_ID
from agent_observability.settings.resources import project_path

PAGE = project_path("knowledge_base/allergen_info.md").read_text()
# A menu description's words, and the row of the allergen page they mean.
ROWS = {
    "classic tomato sauce": "Classic Tomato",
    "tomato sauce": "Classic Tomato",
    "bbq sauce": "BBQ Base",
    "mozzarella": "Mozzarella",
    "fresh basil": "Basil",
    "pepperoni": "Pepperoni",
    "classic pepperoni": "Pepperoni",
    "grilled chicken": "Chicken",
    "red onion": "Onions",
    "mixed peppers": "Peppers",
    "mushrooms": "Mushrooms",
    "sweetcorn": "Sweetcorn",
    "ham": "Ham",
    "bacon": "Bacon",
    "sausage": "Sausage",
}


@pytest.mark.parametrize(
    ("item", "contains"),
    [
        ("margherita", ["gluten", "milk", "sulphites"]),
        ("bbq_chicken", ["gluten", "milk", "celery", "sulphites"]),
        ("chicken_wings", ["gluten", "celery", "sulphites"]),
        ("coleslaw", ["milk", "egg"]),
        ("coke", []),
    ],
)
def test_an_item_has_the_allergens_of_what_it_is_made_of(item, contains):
    assert MENU_BY_ID[item].allergens == contains


def test_the_menu_file_states_no_allergen():
    menu = json.loads(project_path("resources/menu.json").read_text())["menu"]
    assert all("ingredients" in item and "allergens" not in item for item in menu)


@pytest.mark.parametrize(
    "pizza", [item for item in MENU if item.category == Category.PIZZA], ids=lambda item: item.id
)
def test_a_pizza_is_made_of_what_its_description_says(pizza):
    words = re.split(r",\s*", pizza.description.rstrip(".").lower())
    assert pizza.ingredients == ["Original Crust", *(ROWS[word] for word in words)]


def test_a_change_on_the_allergen_page_reaches_the_menu():
    page = read_page(PAGE.replace("| Mushrooms  |    |", "| Mushrooms  | ✓  |"))
    assert page["Mushrooms"].contains == {"gluten"}


def test_the_sausage_brings_its_allergens_to_the_meat_lovers():
    page = read_page(PAGE)
    assert page["Sausage"].contains == {"gluten", "sulphites"}
    assert MENU_BY_ID["meat_lovers"].allergens == ["gluten", "milk", "sulphites"]


def test_the_bot_reads_which_ingredients_have_no_known_allergens(monkeypatch):
    """No row is marked ? today. A shop that does not know a recipe says so with one."""
    meat = MENU_BY_ID["meat_lovers"]
    assert "allergens_not_known_for" not in state.item_to_dict(meat)
    row = next(line for line in PAGE.splitlines() if line.startswith("| Ham "))
    unknown = read_page(PAGE.replace(row, "| Ham | ? | ? | ? | ? | ? |"))
    monkeypatch.setattr(allergens, "ROWS", unknown)
    assert state.item_to_dict(meat)["allergens_not_known_for"] == ["Ham"]


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("| Mushrooms  |    |", "| Mushrooms  | yes |"),  # a mark we don't know
        ("| Topping    | GL |", "| Topping    | XX |"),  # an allergen we don't know
        ("| Mushrooms  |    |", "| Peppers    |    |"),  # two rows with one name
    ],
)
def test_a_page_that_cannot_be_read_stops_the_shop(old, new):
    assert old in PAGE
    with pytest.raises(ValueError):
        read_page(PAGE.replace(old, new))


def test_only_a_drink_may_list_no_ingredients():
    """An item with no ingredients would read as free of every allergen."""
    assert all(item.ingredients or item.category == Category.DRINK for item in MENU)


def test_an_ingredient_without_a_row_stops_the_shop():
    salami = MENU_BY_ID["pepperoni"].model_dump() | {"ingredients": ["Salami"]}
    with pytest.raises(ValueError, match="no row for Salami"):
        MenuItem.model_validate(salami)


def test_the_wings_row_lists_the_allergens_of_their_bbq_dip():
    page = read_page(PAGE)
    assert page["BBQ Base"].contains <= page["Chicken Wings"].contains
