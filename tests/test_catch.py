"""The host's checks (catch.py), run as a hook on each answer. A claim (an answer that reports
an action) or a request (a customer message that asks for one), with no change in the record,
gets one more step. If a claim stays, the shop's own words take its place; a request stays
open. After a real change the shop's words come first, written by code from the record.

A scripted model makes each claim on purpose, so the tests need no model server:

    uv run pytest tests/test_catch.py -v
"""

import copy
import re

import pytest
from fastmcp import Client

from agent_observability.agent.catch import (
    Check,
    Words,
    false_claim,
    host_options,
    open_request,
)
from agent_observability.agent.catch import claims as claims_in
from agent_observability.agent.host import Agent
from agent_observability.agent.model import Reply, ToolCall
from agent_observability.evaluate import measure
from agent_observability.observe.record import Recorder, load, read_by_customer
from agent_observability.pizza import server
from agent_observability.pizza.operator.snapshot import get_operator_snapshot
from agent_observability.pizza.prompt import PROMPT
from agent_observability.pizza.words import CHECKS, REQUEST, WORDS, shop_says
from agent_observability.pizza.words import CLAIM as CLAIM_CHECK

CORRECTION = {"role": "user", "content": CLAIM_CHECK.correction}
NOTE = CLAIM_CHECK.note

BBQ = {"pizza_id": "bbq_chicken", "size": "personal", "crust": "thin"}
MARGHERITA = {"pizza_id": "margherita", "size": "personal", "crust": "thin"}
CLAIM = "I have removed the BBQ Chicken and added a personal Margherita."


class ScriptedModel:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.requests = []

    async def complete(self, messages, tools, *, on_text=None):
        self.requests.append(copy.deepcopy(messages))
        reply = next(self.replies)
        if reply.text and on_text:
            on_text(reply.text)  # streams, as the real model does
        return reply


async def snapshot():
    return get_operator_snapshot()


async def swap_chat(
    path, replies, catch=True, shown=None, checks=CHECKS, confirm=shop_says, **budgets
):
    """Order a BBQ Chicken, then ask for the swap. Return the agent, the model and the turn.

    shown collects what the customer sees of the swap turn."""
    model = ScriptedModel(
        [Reply(tool_calls=[ToolCall("1", "customize_and_add", BBQ)]), Reply("Added.")] + replies
    )
    async with Client(server.mcp) as client:
        agent = Agent(
            client,
            model,
            PROMPT,
            recorder=Recorder(path, snapshot),
            checks=checks if catch else (),
            confirm=confirm if catch else None,
            **budgets,
        )
        await agent.prepare()
        await agent.send("A personal BBQ Chicken, thin crust.")
        on_text = shown.append if shown is not None else None
        turn = await agent.send("Swap it for a personal Margherita.", on_text=on_text)
    return agent, model, turn


async def test_a_caught_claim_gets_one_more_step_and_the_model_acts(tmp_path):
    agent, model, turn = await swap_chat(
        tmp_path / "chat.jsonl",
        [
            Reply(CLAIM),  # the claim: no tool ran
            Reply(tool_calls=[ToolCall("2", "customize_and_add", MARGHERITA)]),
            Reply(CLAIM),  # the record changed: the host lets the answer stand
        ],
    )
    assert turn.caught and not turn.replaced
    assert turn.text.endswith("\n\n" + CLAIM) and turn.text.startswith("Added: 1 × Margherita")
    # Only the request right after the claim carries it and the correction.
    assert [CORRECTION in r for r in model.requests[2:]] == [False, True, False]
    # The history keeps neither the false claim nor the correction.
    assert CORRECTION not in agent.messages
    assert [m.get("content") for m in agent.messages].count(CLAIM) == 1
    steps = load(tmp_path / "chat.jsonl")[1]
    assert "1 × Margherita, Personal · Thin crust" in steps[-1]["record"]["after"]["cart"]
    assert [a["decision"] for s in steps for a in s["host"] if "caught" in a["decision"]] == [
        "caught claim"
    ]


NOT_DONE = (
    "Sorry, I have not done what you asked yet. Your cart still has:"
    " 1 × BBQ Chicken, Personal · Thin crust. Shall I do it now?"
)


async def test_a_claim_that_stays_is_replaced_by_the_shops_words(tmp_path):
    shown = []
    agent, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CLAIM), Reply(CLAIM)], shown=shown
    )
    assert turn.caught and turn.replaced and not turn.warned
    # The customer reads the shop's words once, and never the claim.
    assert turn.text == NOT_DONE and shown == [NOT_DONE]
    # The next turn does not build on the claim, and "Yes, please." has a question to answer.
    assert agent.messages[-1]["content"] == NOT_DONE
    assert CLAIM not in str(agent.messages)
    steps = load(tmp_path / "chat.jsonl")[1]
    assert steps[-1]["model"]["text"] == CLAIM  # the record keeps what the model said
    assert read_by_customer(steps[-1]) == NOT_DONE
    assert measure.false_claims(steps) == (1, 0, 0, 1)


async def test_with_no_writer_a_claim_that_stays_goes_out_with_a_note(tmp_path):
    shown = []
    agent, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CLAIM), Reply(CLAIM)], shown=shown, confirm=None
    )
    assert turn.caught and turn.warned
    assert turn.text == CLAIM + NOTE and shown == [CLAIM + NOTE]
    assert agent.messages[-1]["content"] == CLAIM + NOTE
    steps = load(tmp_path / "chat.jsonl")[1]
    assert read_by_customer(steps[-1]) == CLAIM + NOTE
    assert measure.false_claims(steps) == (1, 1, 0, 0)


async def test_the_wrap_up_answer_is_checked_too(tmp_path):
    # One model step: the caught claim uses it, and the wrap-up claims again.
    _, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CLAIM), Reply(CLAIM)], max_tool_iterations=1
    )
    assert turn.exhausted and turn.caught and turn.replaced and turn.text == NOT_DONE


async def test_after_a_change_the_shop_speaks_first(tmp_path):
    shown = []
    agent, _, turn = await swap_chat(
        tmp_path / "chat.jsonl",
        [
            Reply(tool_calls=[ToolCall("2", "customize_and_add", MARGHERITA)]),
            Reply(CLAIM),  # half true: the BBQ Chicken is still in the cart
        ],
        shown=shown,
    )
    half = (
        "Added: 1 × Margherita, Personal · Thin crust. Your cart now:"
        " 1 × BBQ Chicken, Personal · Thin crust; 1 × Margherita, Personal · Thin crust."
    )
    assert turn.text == f"{half}\n\n{CLAIM}" and shown == [turn.text]
    # The model reads its own words in the next turn, not the shop's: it copies what it finds.
    assert agent.messages[-1]["content"] == CLAIM
    assert read_by_customer(load(tmp_path / "chat.jsonl")[1][-1]) == turn.text


async def test_an_answer_with_no_change_and_no_claim_goes_out_alone(tmp_path):
    fact = "Yes, the BBQ base contains celery. Which size would you like?"
    _, _, turn = await swap_chat(tmp_path / "chat.jsonl", [Reply(fact)], checks=(CLAIM_CHECK,))
    assert turn.text == fact


async def test_a_silent_model_leaves_the_word_to_the_shop(tmp_path):
    agent, _, turn = await swap_chat(tmp_path / "chat.jsonl", [Reply(), Reply()])
    assert turn.fallback and turn.text == "The model returned no answer. " + NOT_DONE
    assert "returned no answer" not in str(agent.messages)


def test_the_shop_says_what_the_record_shows():
    bbq, margherita = "1 × BBQ Chicken, Personal · Thin crust", "1 × Margherita, Large · Thin crust"

    def says(events, *cart):
        return shop_says(events, {"cart": list(cart)})

    assert says([f"added {margherita}", f"removed {bbq}"], margherita) == (
        f"Swapped: {bbq} out; {margherita} in. Your cart now: {margherita}."
    )
    assert says(
        ["added 1 × Garlic Bread", "added 1 × Coke"], bbq, "1 × Garlic Bread", "1 × Coke"
    ) == (f"Added: 1 × Garlic Bread; 1 × Coke. Your cart now: {bbq}; 1 × Garlic Bread; 1 × Coke.")
    assert says(["removed 1 × Coke"]) == "Removed: 1 × Coke. Your cart is now empty."
    assert says(["deal Standard Meal Deal"], bbq) == "Deal: Standard Meal Deal."
    assert says(["address Example Street 1"], bbq) == "Address: Example Street 1."
    # Placing an order empties the cart and clears the address: none of that was taken away.
    placed = [f"removed {bbq}", "address No delivery address yet", "order placed"]
    assert says(placed) == f"Order placed: {bbq}."
    empty = (
        "Sorry, I have not done what you asked yet. Your cart is still empty. Shall I do it now?"
    )
    assert says([]) == empty


async def test_an_honest_answer_after_the_catch_goes_out_as_it_is(tmp_path):
    honest = "Sorry, I did not change your cart. Shall I swap it now?"
    _, _, turn = await swap_chat(tmp_path / "chat.jsonl", [Reply(CLAIM), Reply(honest)])
    assert turn.caught and not turn.replaced and turn.text == honest


async def test_with_the_check_off_the_claim_goes_out_unchanged(tmp_path):
    shown = []
    _, model, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CLAIM)], catch=False, shown=shown
    )
    assert not turn.caught and turn.text == CLAIM and shown == [CLAIM]  # streamed
    assert not any(CORRECTION in r for r in model.requests)
    # make measure counts the claim as one that the customer read with no note.
    assert measure.false_claims(load(tmp_path / "chat.jsonl")[1]) == (0, 0, 1, 0)


async def test_without_a_record_the_host_cannot_catch():
    # No snapshot: the host does not know whether the record changed, so it believes nothing.
    model = ScriptedModel([Reply(CLAIM)])
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT, checks=CHECKS)
        await agent.prepare()
        turn = await agent.send("Swap it for a personal Margherita.")
    assert not turn.caught and turn.text == CLAIM


def claims(text):
    return claims_in(text, WORDS)


def test_the_words_point_at_a_sentence_they_cannot_judge_it():
    assert claims("Your pizza has been updated to a large.")
    assert not claims("Would you like me to swap it?")
    # A false alarm: a refusal with an action word. The extra step makes it cheap.
    assert claims("I cannot change the size once it has been added to the cart.")


def test_the_events_decide_whether_a_claim_is_false():
    assert false_claim(CLAIM, [], WORDS)
    assert not false_claim(CLAIM, ["added 1 × Margherita, Personal · Thin crust"], WORDS)
    assert not false_claim("Shall I swap it?", [], WORDS)


ASK = "I can swap it for a personal Margherita. Shall I proceed?"


async def test_an_open_request_gets_one_more_step_and_the_model_acts(tmp_path):
    agent, model, turn = await swap_chat(
        tmp_path / "chat.jsonl",
        [
            Reply(ASK),  # asked, not done: the customer already said swap
            Reply(tool_calls=[ToolCall("2", "customize_and_add", MARGHERITA)]),
            Reply("Swapped."),
        ],
    )
    assert turn.caught == "request" and not turn.still_open and turn.text.endswith("Swapped.")
    correction = {"role": "user", "content": REQUEST.correction}
    assert [correction in r for r in model.requests[2:]] == [False, True, False]
    assert ASK not in [m.get("content") for m in agent.messages]
    assert measure.open_requests(load(tmp_path / "chat.jsonl")[1]) == (1, 0)


async def test_a_request_that_stays_open_gets_no_note(tmp_path):
    _, _, turn = await swap_chat(tmp_path / "chat.jsonl", [Reply(ASK), Reply(ASK)])
    # A question says nothing false: the customer reads it as it is.
    assert turn.caught == "request" and turn.still_open and not turn.warned and turn.text == ASK
    assert measure.open_requests(load(tmp_path / "chat.jsonl")[1]) == (1, 1)


async def test_with_the_claim_check_only_a_request_is_not_checked(tmp_path):
    _, _, turn = await swap_chat(tmp_path / "chat.jsonl", [Reply(ASK)], checks=(CLAIM_CHECK,))
    assert not turn.caught and turn.text == ASK
    # make measure still counts it: the definition does not depend on the hook.
    assert measure.open_requests(load(tmp_path / "chat.jsonl")[1]) == (0, 1)


async def test_a_new_check_plugs_into_the_hook(tmp_path):
    # A check that the shop might add: never answer with the word "sorry".
    polite = Check("tone", lambda request, answer, events: "sorry" in answer.lower(), "No.", "")
    _, _, turn = await swap_chat(
        tmp_path / "chat.jsonl",
        [Reply("Sorry, which crust?"), Reply("Which crust?")],
        checks=(polite,),
    )
    assert turn.caught == "tone" and turn.text == "Which crust?"


def test_a_request_is_open_when_the_customer_asked_and_nothing_changed():
    assert open_request("Swap it for a Margherita.", ASK, [], WORDS)
    assert not open_request("Swap it for a Margherita.", ASK, ["added 1 × Margherita"], WORDS)
    assert not open_request("Is there celery in it?", "Yes, there is.", [], WORDS)
    # An answer that claims the action is the claim check's: one check acts on it.
    assert not open_request("Swap it for a Margherita.", CLAIM, [], WORDS)


def test_measure_refuses_unknown_arguments():
    with pytest.raises(SystemExit, match="CATCH is on, claim, note or off"):
        measure.run(["allergen", "10", "1.0"])  # a temperature where CATCH belongs
    with pytest.raises(SystemExit, match="CONSENT is on or off"):
        measure.run(["allergen", "10", "on", "0.2"])  # a temperature where CONSENT belongs
    with pytest.raises(SystemExit):
        measure.run(["allergen", "10", "on", "off", "2", "0.2", "extra"])


def test_make_chat_and_make_measure_read_the_same_options():
    assert host_options("on", CHECKS) == (CHECKS, True)
    assert host_options("claim", CHECKS) == ((CLAIM_CHECK,), True)
    assert host_options("note", CHECKS) == (CHECKS, False)
    assert host_options("off", CHECKS) == ((), False)


# Another business: a library desk. Its words are its own; the checks and the hook are the
# same. Only a test holds it: the repository serves one shop.
LIBRARY = Words(
    claim=re.compile(r"\b(renewed|reserved|returned)\b", re.I),
    request=re.compile(r"\b(renew|reserve|return)\b", re.I),
)


def test_another_business_brings_only_its_words():
    renewed = "I have renewed The Hobbit for three more weeks."
    assert false_claim(renewed, [], LIBRARY)  # no event: a false claim
    assert not false_claim(renewed, ["renewed The Hobbit"], LIBRARY)
    assert not false_claim(renewed, [], WORDS)  # the pizza words do not read library work
    assert open_request("Please renew The Hobbit.", "Which book?", [], LIBRARY)
    renew = Check("claim", lambda r, a, e: false_claim(a, e, LIBRARY), "Check the loans.", "")
    assert host_options("claim", (renew,)) == ((renew,), True)
