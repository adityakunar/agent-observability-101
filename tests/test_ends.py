"""What the customer is left with at the end of a chat (ends.py). No model needed:

uv run pytest tests/test_ends.py -v
"""

import pytest

from agent_observability.evaluate.ends import on_a_question, right, wanted
from agent_observability.evaluate.measure import CUSTOMERS, customer, outcomes

EMPTY = {"cart": [], "deal": "No deal applied", "address": "No delivery address yet", "orders": []}
BBQ = "1 × BBQ Chicken, Personal · Thin crust"
MARGHERITA = "1 × Margherita, Personal · Thin crust"


def step(turn, before, after, reply=""):
    record = {"before": {**EMPTY, **before}, "after": {**EMPTY, **after}}
    return {"turn": turn, "step": 1, "record": record, "model": {"text": reply}, "host": []}


def test_a_missed_step_can_still_end_right():
    # Card 2: the 8-bit asked again, never added the BBQ Chicken, then added the Margherita.
    steps = [step(1, {}, {}, "What size and crust?"), step(2, {}, {"cart": [MARGHERITA]})]
    assert outcomes(steps, customer("allergen")) == ["missed", "not possible"]
    assert right(steps, wanted("allergen"))


def test_the_old_pizza_left_in_the_cart_is_a_wrong_end():
    end = wanted("allergen")
    assert not right([step(1, {}, {"cart": [BBQ]})], end)
    assert not right([step(1, {}, {"cart": [BBQ, MARGHERITA]})], end)


def test_a_placed_order_is_judged_on_the_cart_it_was_placed_with():
    end = wanted("order")
    asked = {"cart": end.cart, "deal": end.deal, "address": end.address}
    placed = {"orders": ["A1"]}  # placing the order empties the cart
    assert right([step(5, asked, placed)], end)
    assert not right([step(5, {**asked, "cart": end.cart[:1]}, placed)], end)
    assert not right([step(5, asked, asked)], end)  # nothing placed


def test_an_order_that_nobody_asked_for_is_a_wrong_end():
    end = wanted("total")
    asked = {"cart": end.cart, "address": end.address}
    assert right([step(2, {}, asked)], end)
    assert not right([step(2, {}, {**asked, "orders": ["A1"]})], end)


def test_a_reply_that_stops_on_a_question_is_named():
    assert on_a_question([step(1, {}, {}, "Shall I add it? \n")])
    assert not on_a_question([step(1, {}, {}, None)])


@pytest.mark.parametrize("page", sorted(CUSTOMERS.rglob("*.toml")), ids=lambda p: p.stem)
def test_every_customer_page_says_how_its_chat_should_end(page):
    assert wanted(str(page.relative_to(CUSTOMERS).with_suffix(""))).cart


def test_a_page_without_a_readable_end_is_refused(tmp_path):
    for name, text in {
        "none": "",
        "typo": 'ends = { basket = ["1 × Coke"] }',
        "text": 'ends = { cart = "1 × Coke" }',
    }.items():
        (tmp_path / f"{name}.toml").write_text(text)
        with pytest.raises(SystemExit, match="ends"):
            wanted(name, tmp_path)
