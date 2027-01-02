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


async def ask(*names):
    async with Client(server.mcp) as client:
        return await client.call_tool("check_allergens", {"allergens": list(names)})


async def test_an_ingredient_that_is_not_known_is_never_called_free(monkeypatch):
    """No row is marked ? today. A shop that does not know a recipe says so with one."""
    row = next(line for line in PAGE.splitlines() if line.startswith("| Ham "))
    unknown = read_page(PAGE.replace(row, "| Ham | ? | ? | ? | ? | ? |"))
    monkeypatch.setattr(allergens, "ROWS", unknown)
    result = await ask("celery", "milk", "fish")
    _, milk, celery, fish, _ = result.content[1].text.split("\n")
    assert celery.endswith("We do not know it for: Meat Lovers pizza.")
    assert "Meat Lovers pizza" in milk and milk.endswith(
        "Nothing else on our menu is made with it."
    )
    assert fish == "fish: We do not know it for: Meat Lovers pizza."
    assert "Meat Lovers pizza" not in result.data["celery"]["not_in"]


async def test_the_bot_gets_allergens_only_together_with_the_customers_line():
    async with Client(server.mcp) as client:
        menu = await client.call_tool("browse_menu", {})
        assert not any("allergens" in item for item in menu.data)
        with pytest.raises(ToolError, match="No document"):
            await client.call_tool("faq_read", {"filename": "allergens.md"})
    result = await ask("celery")
    data, line = result.content
    assert data.annotations.audience == ["assistant"] and line.annotations.audience == ["user"]
    assert line.text == (
        "Shop allergen list:\n"
        "Made with celery: BBQ Chicken pizza, Chicken Wings. Nothing else on our menu is made with it.\n"
        "Traces are possible: we make everything in one kitchen."
    )
    assert result.data["celery"]["in"]["BBQ Chicken pizza"] == ["BBQ Base"]
    assert "Pepperoni pizza" in result.data["celery"]["not_in"]


async def test_an_item_shows_its_allergens_when_it_is_added():
    async with Client(server.mcp) as client:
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


async def test_an_empty_list_answers_for_every_allergen_and_every_item():
    result = await ask()
    assert list(result.data) == list(allergens.NAMES.values())
    for item in MENU:
        food = f"{item.name} pizza" if item.category == Category.PIZZA else item.name
        contains = [name for name, found in result.data.items() if food in found["in"]]
        assert set(allergens.allergens_of(item.ingredients)) <= set(contains)
        assert all(
            (food in found["in"]) != (food in found["not_in"]) for found in result.data.values()
        )
    assert "Nothing on our menu is made with: crustaceans, fish, lupin" in result.content[1].text


async def test_an_allergen_that_only_one_crust_has_counts_for_every_pizza(monkeypatch):
    """The shop does not know yet which crust the customer takes, so it warns."""
    soya = read_page(
        PAGE.replace(
            "| Stuffed Crust  | ✓  | ✓  |    |    |", "| Stuffed Crust  | ✓  | ✓  |    | ✓  |"
        )
    )
    monkeypatch.setattr(allergens, "ROWS", soya)
    found = (await ask("soya")).data["soya"]["in"]
    assert found["Margherita pizza"] == ["Stuffed Crust"] and "Coke" not in found


@pytest.mark.parametrize("word", ["another allergen", "strawberries", "dairy", "BBQ sauce"])
async def test_a_word_outside_the_list_is_never_refused_and_never_a_no(word):
    result = await ask(word)
    line = result.content[1].text
    assert "we have no information here on any allergen except these 14: gluten, milk" in line
    assert "is made with" not in line and list(result.data) == ["another allergen"]


@pytest.mark.parametrize(
    ("word", "meanings"),
    [("nuts", "peanuts or tree nuts"), ("shellfish", "crustaceans or molluscs")],
)
async def test_the_shop_asks_which_one_a_vague_word_means(word, meanings):
    line = (await ask(word)).content[1].text
    assert line == (
        f'Shop allergen list: "{word}" can mean {meanings}. Which do you mean, or both?'
    )


async def test_each_allergen_in_one_question_gets_its_own_answer():
    line = (await ask(" Milk", "nuts", "strawberries")).content[1].text
    assert "Made with milk:" in line and "Which do you mean" in line and "no information" in line


@pytest.mark.parametrize(
    ("given", "found"),
    [
        ("celery", ["celery"]),
        ("egg, celery", ["egg", "celery"]),
        ('["celery"]', ["celery"]),
        (["Eggs", "soy"], ["egg", "soya"]),
        (["nut"], ["nuts"]),
        (["tree nuts"], ["tree nuts"]),
        (None, list(allergens.NAMES.values())),
        (["all"], list(allergens.NAMES.values())),
        ("All, garlic", [*allergens.NAMES.values(), "another allergen"]),
    ],
)
async def test_no_way_of_writing_the_names_is_refused(given, found):
    async with Client(server.mcp) as client:
        result = await client.call_tool("check_allergens", {"allergens": given})
    assert list(result.data) == found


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
