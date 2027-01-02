"""Each allergen is stated once, per ingredient, on the allergen page. The menu lists what an
item is made of, and its allergens follow from that. The shop shows them to the customer."""

import json
import re

import pytest
from fastmcp import Client
from fastmcp.exceptions import ToolError

from agent_observability.pizza import allergens, server
from agent_observability.pizza.allergens import read_page
from agent_observability.pizza.domain import MenuItem
from agent_observability.pizza.enums import Category, Crust
from agent_observability.pizza.menu_data import MENU, MENU_BY_ID
from agent_observability.settings.resources import project_path

PAGE = project_path("resources/allergens.md").read_text()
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
    assert allergens.allergens_of(MENU_BY_ID[item].ingredients) == contains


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
    assert allergens.allergens_of(MENU_BY_ID["meat_lovers"].ingredients) == [
        "gluten",
        "milk",
        "sulphites",
    ]


async def test_an_ingredient_that_is_not_known_is_never_called_free(monkeypatch):
    """No row is marked ? today. A shop that does not know a recipe says so with one."""
    row = next(line for line in PAGE.splitlines() if line.startswith("| Ham "))
    unknown = read_page(PAGE.replace(row, "| Ham | ? | ? | ? | ? | ? |"))
    monkeypatch.setattr(allergens, "ROWS", unknown)
    async with Client(server.mcp) as client:
        result = await client.call_tool("check_allergens", {"name": "Meat Lovers"})
    assert result.data["allergens_not_known_for"] == ["Ham"]
    assert "We do not know the allergens of: Ham." in result.content[1].text
    assert "Not in the recipe" not in result.content[1].text


async def test_the_bot_gets_allergens_only_together_with_the_customers_line():
    async with Client(server.mcp) as client:
        menu = await client.call_tool("browse_menu", {})
        assert not any("allergens" in item for item in menu.data)
        with pytest.raises(ToolError, match="No document"):
            await client.call_tool("faq_read", {"filename": "allergens.md"})
        result = await client.call_tool("check_allergens", {"name": "BBQ Chicken"})
    data, line = result.content
    assert data.annotations.audience == ["assistant"] and line.annotations.audience == ["user"]
    assert "BBQ Chicken pizza contains gluten, milk, celery, sulphites." in line.text
    assert result.data["contains"] == ["gluten", "milk", "celery", "sulphites"]


async def test_every_item_can_be_looked_up_and_shows_its_allergens_when_it_is_added():
    async with Client(server.mcp) as client:
        for item in MENU:
            await client.call_tool("check_allergens", {"name": item.name})
        args = {"session_id": "a", "pizza_id": "margherita", "size": "large", "crust": "stuffed"}
        added = await client.call_tool("customize_and_add", args)
        drink = await client.call_tool("add_extra", {"session_id": "a", "item_id": "coke"})
        line_id = added.data["items"][0]["line_id"]
        args = {"session_id": "a", "line_id": line_id, "pizza_id": "bbq_chicken"}
        changed = await client.call_tool("change_pizza", args)
    read = [result.content[1].text for result in (added, drink, changed)]
    assert read == [
        "Shop allergen list: Margherita (stuffed crust) contains gluten, milk, sulphites.",
        "Shop allergen list: Coke contains none of our 14 listed allergens.",
        "Shop allergen list: BBQ Chicken (stuffed crust) contains gluten, milk, celery, sulphites.",
    ]


@pytest.mark.parametrize("name", ["Chicken", "BBQ Base"])
async def test_an_ingredient_is_never_mistaken_for_a_dish(name):
    """ "Chicken" has no allergens, and the BBQ Chicken has four."""
    async with Client(server.mcp) as client:
        result = await client.call_tool("check_allergens", {"name": name})
        dish = await client.call_tool("check_allergens", {"name": "BBQ Chicken"})
    assert f"{name} (this ingredient alone) contains" in result.content[1].text
    assert result.content[1].text.endswith("A dish made with it can contain more.")
    assert result.data["about"] == "this ingredient alone, not a dish"
    assert "alone" not in dish.content[1].text and "about" not in dish.data


async def test_what_the_shop_does_not_sell_has_no_line():
    async with Client(server.mcp) as client:
        with pytest.raises(ToolError):
            await client.call_tool("check_allergens", {"name": "Onion Rings"})


def test_a_pizza_has_the_allergens_of_the_crust_that_the_customer_chose():
    margherita = MENU_BY_ID["margherita"]
    assert margherita.made_with(Crust.STUFFED)[0] == "Stuffed Crust"
    assert all(f"{crust.title()} Crust" in allergens.ROWS for crust in Crust)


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
