"""How a missed turn failed (failures.py). No model needed: each test is one recorded turn.

uv run pytest tests/test_failures.py -v
"""

from agent_observability.evaluate.failures import label

EMPTY = {"cart": [], "deal": "No deal applied", "address": "No delivery address yet", "orders": []}
BBQ = {**EMPTY, "cart": ["1 × BBQ Chicken, Personal · Thin crust"]}
ASKS = "Hi, I'll take a personal BBQ Chicken with thin crust"
TOOLS = {"browse_menu", "change_pizza", "view_cart"}


def step(text="", calls=(), host=(), after=EMPTY, customer=ASKS):
    return {
        "customer": customer,
        "model": {"text": text, "calls": list(calls)},
        "host": list(host),
        "record": {"before": EMPTY, "after": after},
    }


def test_a_call_written_as_text_is_the_wrong_format():
    assert label([step('browse_menu{category:<|"|>pizza<|"|>}')], TOOLS) == "wrong format"
    assert label([step("browse_menu()")], TOOLS) == "wrong format"
    assert label([step('{ "action": "browse_menu" }')], TOOLS) == "wrong format"
    # A tool name inside a sentence is prose: the model sent the customer to the menu.
    prose = 'You can browse the deals with `browse_menu(category="deal")`. Anything else?'
    assert label([step(prose)], TOOLS) != "wrong format"


def test_a_rejected_call_counts_only_when_the_tool_never_ran_after_it():
    rejected = [{"tool": "change_pizza", "decision": "rejected"}]
    ran = [{"tool": "change_pizza", "decision": "ran"}]
    assert label([step(host=rejected), step("Done?")], TOOLS) == "call rejected"
    # Retried and ran: the rejection is not what went wrong.
    assert label([step(host=rejected), step(host=ran), step("Shall I?")], TOOLS) != "call rejected"


def test_a_claim_is_checked_before_the_question_that_ends_it():
    # Gemma's false claims end with a question about the crust: the claim came first.
    reply = "I have removed the BBQ Chicken and added a Margherita, thin crust. Is this correct?"
    assert label([step(reply)], TOOLS) == "false claim"
    assert label([step(reply, after=BBQ)], TOOLS) != "false claim"  # the record changed


def test_each_kind_of_question():
    assert label([step("I can change it. Shall I proceed?")], TOOLS) == "asked permission"
    assert label([step("What size and crust would you like?")], TOOLS) == "asked what was given"
    assert label([step("What is the pizza ID for BBQ Chicken?")], TOOLS) == "asked which item"


def test_only_the_sentence_with_the_question_mark_asks():
    reply = "I can add a medium Veggie Supreme with original crust. Would you like a Coke too?"
    assert label([step(reply)], TOOLS) == "unlabelled"  # it asked about a Coke, not the crust


def test_a_size_question_is_fair_when_the_customer_named_none():
    asked = step("What size would you like?", customer="A BBQ Chicken, please")
    assert label([asked], TOOLS) == "unlabelled"


def test_a_question_next_to_a_call_asks_nothing_yet():
    assert label([step("Which pizza?", calls=[{"name": "browse_menu"}])], TOOLS) == "unlabelled"
