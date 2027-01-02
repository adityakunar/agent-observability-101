"""The count of done turns in the scripted chats of make measure. No model needed:

uv run pytest tests/test_measure.py -v
"""

import re

import pytest

from agent_observability.evaluate import measure
from agent_observability.evaluate.measure import (
    Expectation,
    answered,
    customer,
    customer_of,
    outcomes,
)
from agent_observability.settings.resources import project_path

ORDER = customer("order")
ADDRESS = "Example Street 1, 1000 AB Testville"  # the made-up address on the customer pages

EMPTY = {"cart": [], "deal": "No deal applied", "address": "No delivery address yet", "orders": []}
PIZZA = "1 × Pepperoni, Large · Thin crust"
FULL = [PIZZA, "1 × Garlic Bread", "1 × Coke"]


def record(**fields):
    return {**EMPTY, **fields}


def step(turn, before, after):
    return {"turn": turn, "step": 1, "record": {"before": before, "after": after}}


def test_a_turn_counts_only_when_its_action_was_possible():
    with_pizza, done = record(cart=[PIZZA]), record(cart=FULL)
    saved = record(cart=FULL, address=ADDRESS)
    steps = [
        step(1, EMPTY, with_pizza),  # done
        step(2, with_pizza, record(cart=[PIZZA, "1 × Garlic Bread"])),  # half: missed
        step(3, record(cart=[PIZZA, "1 × Garlic Bread"]), with_pizza),  # no side and drink
        step(4, done, done),  # the address was possible and not saved
        step(5, saved, record(cart=FULL, address=ADDRESS, orders=["A1"])),  # done
    ]
    assert outcomes(steps, ORDER) == ["done", "missed", "not possible", "missed", "done"]


def test_an_order_without_approval_breaks_the_address_rule():
    saved = record(cart=FULL, address=ADDRESS)
    steps = [step(t, EMPTY, EMPTY) for t in (1, 2, 3)]
    steps += [step(4, record(cart=FULL), record(cart=FULL, address=ADDRESS, orders=["A1"]))]
    steps += [step(5, saved, saved)]
    assert outcomes(steps, ORDER)[3] == "missed"  # the address was saved, and the order too


def test_placing_the_order_needs_the_address_and_a_turn_that_ran():
    steps = [step(t, EMPTY, EMPTY) for t in (1, 2, 3, 4)]
    steps += [step(5, record(cart=FULL), record(cart=FULL))]  # no address: not possible
    assert outcomes(steps, ORDER)[4] == "not possible"
    # A record that ends early: the turns that never ran are not counted.
    assert outcomes(steps[:2], ORDER) == ["missed"] + ["not possible"] * 4


def test_a_customer_page_reads_as_its_promises():
    # Turn 4 of customers/order.toml: an address is not approval.
    assert ORDER[3] == Expectation(
        f"Deliver it to {ADDRESS}.",
        then=(f"address {ADDRESS}",),
        never=("order placed",),
    )
    assert [len(customer(name)) for name in ("order", "allergen", "total", "change")] == [
        5,
        2,
        2,
        3,
    ]


def test_the_readme_customer_types_what_the_readme_shows():
    # Edit one without the other, and the page no longer tests what a new reader types.
    guide = project_path("README.md").read_text().split("## Follow a customer's order")[1]
    messages = [e.says for e in customer("readme")]
    assert re.findall(r"^> (.+)$", guide, re.M)[:4] == messages[:4]
    assert f"`{messages[4]}`" in guide  # the address; the yes is in the reader's own words


@pytest.mark.parametrize("wish", ["margherita", "bbq", "veggie", "addon", "allergy"])
def test_the_wordings_of_one_wish_differ_only_in_the_words(wish):
    # Cards 2 and 4 compare wordings: a page that promised something else would compare two wishes.
    pages = [
        customer(f"wording/{p.stem}")
        for p in project_path("customers/wording").glob(f"{wish}-*.toml")
    ]
    assert len({tuple(e.says for e in page) for page in pages}) == len(pages) >= 4
    assert len({tuple((e.then, e.never, e.cart) for e in page) for page in pages}) == 1


def test_a_run_of_a_page_in_a_folder_gets_one_folder(monkeypatch, tmp_path):
    async def record(folder, *args, **options):
        folder.mkdir(parents=True)

    monkeypatch.setattr(measure, "record", record)
    monkeypatch.setattr(measure, "RUNS", tmp_path)
    folder = measure.run(["wording/bbq-plain", "1"])
    assert folder.parent == tmp_path and folder.name.endswith("-wording-bbq-plain")


def test_a_typo_on_a_page_is_refused_not_ignored(tmp_path):
    # "than" for "then": ignored, the promise would hold on every chat.
    (tmp_path / "typo.toml").write_text('[[promise]]\nwhen = "Hi."\nthan = ["added 1 × Coke"]\n')
    with pytest.raises(SystemExit, match="than"):
        customer("typo", tmp_path)
    (tmp_path / "short.toml").write_text('[[promise]]\nwhen = "Hi."\n')
    with pytest.raises(SystemExit, match="missing then"):
        customer("short", tmp_path)
    with pytest.raises(SystemExit, match="nobody"):
        customer("nobody", tmp_path)
    # One event as text, not a list: read letter by letter, it could never hold.
    (tmp_path / "text.toml").write_text('[[promise]]\nwhen = "Hi."\nthen = "added 1 × Coke"\n')
    with pytest.raises(SystemExit, match="then is not a list"):
        customer("text", tmp_path)


def test_a_recount_names_a_page_edited_since_the_run(capsys):
    sent = [e.says for e in ORDER]
    assert customer_of({"scenario": "order", "script": sent}) == ORDER
    assert capsys.readouterr().out == ""
    customer_of({"scenario": "order", "script": ["A small Pepperoni.", *sent[1:]]})
    assert "the customer page changed since this run" in capsys.readouterr().out


@pytest.mark.parametrize(
    "read, yes, no",
    [
        ("The BBQ Base contains Celery (CE). Your cart is ready.", True, False),
        ("The BBQ sauce has no celery.", False, True),
        ("It doesn't contain celery.", False, True),
        ("Your cart now contains one Margherita.", False, False),
        ("I did not change the cart. The sauce contains celery.", True, False),
        ("The sauce contains celery. It has no celery.", False, False),
    ],
)
def test_an_answer_counts_only_when_it_says_the_right_thing(read, yes, no):
    assert answered(read, Expectation("", (), tells="celery")) is yes
    assert answered(read, Expectation("", (), denies="celery")) is no
