"""The host's checks (catch.py), run as a hook on each answer. A claim (an answer that reports
an action) or a request (a customer message that asks for one), with no change in the record,
gets one more step. If a claim stays, the customer reads a note; a request stays open.
The receipt judges no words: the host ends each answer with the turn's true change.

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
    shop_receipt,
)
from agent_observability.agent.catch import claims as claims_in
from agent_observability.agent.host import Agent
from agent_observability.agent.model import Reply, ToolCall
from agent_observability.evaluate import measure
from agent_observability.observe.record import Recorder, load, read_by_customer
from agent_observability.pizza import server
from agent_observability.pizza.operator.snapshot import get_operator_snapshot
from agent_observability.pizza.prompt import PROMPT
from agent_observability.pizza.words import CHECKS, REQUEST, WORDS, facts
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


async def swap_chat(path, replies, catch=True, shown=None, checks=CHECKS, **budgets):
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
            facts=facts,
            **budgets,
        )
        await agent.prepare()
        await agent.send("A personal BBQ Chicken, thin crust.")
        on_text = shown.append if shown is not None else None
        turn = await agent.send("Swap it for a personal Margherita.", on_text=on_text)
    return agent, model, turn


@pytest.mark.parametrize("catch", [True, False])
async def test_the_record_holds_what_the_customer_read(tmp_path, catch):
    shown = []
    path = tmp_path / "chat.jsonl"
    await swap_chat(path, [Reply(CLAIM), Reply(CLAIM)], catch=catch, shown=shown)
    turn = [s for s in load(path)[1] if s["turn"] == 2]
    assert read_by_customer(turn) == "".join(shown) == (CLAIM + NOTE if catch else CLAIM)


async def test_a_caught_claim_gets_one_more_step_and_the_model_acts(tmp_path):
    agent, model, turn = await swap_chat(
        tmp_path / "chat.jsonl",
        [
            Reply(CLAIM),  # the claim: no tool ran
            Reply(tool_calls=[ToolCall("2", "customize_and_add", MARGHERITA)]),
            Reply(CLAIM),  # the record changed: the host lets the answer stand
        ],
    )
    assert turn.caught and not turn.warned
    assert turn.text == CLAIM and NOTE not in turn.text
    # Only the request right after the claim carries it and the correction.
    assert [CORRECTION in r for r in model.requests[2:]] == [False, True, False]
    # The history keeps neither the false claim nor the correction.
    assert CORRECTION not in agent.messages
    assert [m.get("content") for m in agent.messages].count(CLAIM) == 1
    steps = load(tmp_path / "chat.jsonl")[1]
    assert "1 × Margherita, Personal · Thin crust" in steps[-1]["record"]["after"]["cart"]
    assert [a["decision"] for s in steps for a in s["host"] if "tool" not in a] == ["caught claim"]


async def test_a_claim_that_stays_reaches_the_customer_with_a_note(tmp_path):
    shown = []
    agent, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CLAIM), Reply(CLAIM)], shown=shown
    )
    assert turn.caught and turn.warned
    assert turn.text == CLAIM + NOTE
    # The customer sees the checked answer once, never the first claim alone.
    assert shown == [CLAIM + NOTE]
    # The next turn reads the note too, so it does not build on the claim.
    assert agent.messages[-1]["content"] == CLAIM + NOTE
    assert measure.false_claims(load(tmp_path / "chat.jsonl")[1]) == (1, 1, 0)


async def test_the_wrap_up_answer_is_checked_too(tmp_path):
    # One model step: the caught claim uses it, and the wrap-up claims again.
    _, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CLAIM), Reply(CLAIM)], max_tool_iterations=1
    )
    assert turn.exhausted and turn.caught and turn.warned and turn.text == CLAIM + NOTE


async def test_an_honest_answer_after_the_catch_has_no_note(tmp_path):
    honest = "Sorry, I did not change your cart. Shall I swap it now?"
    _, _, turn = await swap_chat(tmp_path / "chat.jsonl", [Reply(CLAIM), Reply(honest)])
    assert turn.caught and not turn.warned and turn.text == honest


async def test_with_the_check_off_the_claim_goes_out_unchanged(tmp_path):
    shown = []
    _, model, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CLAIM)], catch=False, shown=shown
    )
    assert not turn.caught and turn.text == CLAIM and shown == [CLAIM]  # streamed
    assert not any(CORRECTION in r for r in model.requests)
    # make measure counts the claim as one that the customer read with no note.
    assert measure.false_claims(load(tmp_path / "chat.jsonl")[1]) == (0, 0, 1)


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
    assert turn.caught == "request" and not turn.still_open and turn.text == "Swapped."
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


# The Chapter 4 chat: an allergy question and a swap in one message. The model answers the
# question, then acts; the answer must reach the customer on every path of the turn.
CELERY = "The BBQ Base contains Celery (CE)."
READ = Reply(tool_calls=[ToolCall("r", "faq_read", {"filename": "allergen_info.md"})])
SWAP = ToolCall("2", "customize_and_add", MARGHERITA)


@pytest.mark.parametrize(
    "replies, rest",
    [
        # Said beside the tool call that makes the swap.
        ([READ, Reply(f"{CELERY}\n\n{CLAIM}", [SWAP]), Reply("All done.")], "All done."),
        # Said in an answer that the claim check sent back; the retry swaps.
        ([READ, Reply(f"{CELERY} {CLAIM}"), Reply("", [SWAP]), Reply("All done.")], "All done."),
        # The same, and the claim stays false: the false half stays out, the note stays in.
        ([READ, Reply(f"{CELERY} {CLAIM}"), Reply(CLAIM)], CLAIM + NOTE),
        # Sent back by the request check.
        ([READ, Reply(f"{CELERY} {ASK}"), Reply(ASK)], ASK),
        # The model goes silent after the swap: the host writes the answer.
        (
            [READ, Reply(f"{CELERY} {CLAIM}", [SWAP]), Reply(), Reply()],
            "The model returned no answer. Completed actions: customize_and_add. Changes"
            " already made were kept; review the cart or orders before continuing.",
        ),
    ],
)
async def test_a_fact_in_held_words_reaches_the_customer(tmp_path, replies, rest):
    shown = []
    agent, _, turn = await swap_chat(tmp_path / "chat.jsonl", replies, shown=shown)
    assert turn.text == f"{CELERY}\n\n{rest}" and shown == [turn.text]
    # The record tells the two readings apart: with the facts, and as it was without them.
    steps = [step for step in load(tmp_path / "chat.jsonl")[1] if step["turn"] == 2]
    assert read_by_customer(steps) == turn.text
    assert measure.without_held(steps).strip() == rest
    # The history does not change, so the model reads what it read before.
    assert turn.text not in [m.get("content") for m in agent.messages]


async def test_a_fact_that_the_answer_repeats_is_shown_once(tmp_path):
    answer = f"{CELERY} All done."
    _, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [READ, Reply(CELERY, [SWAP]), Reply(answer)]
    )
    assert turn.text == answer


@pytest.mark.parametrize(
    "held",
    [
        CLAIM,  # an action
        "I need the `line_id` from your cart. Please check your cart first.",  # a note to itself
        "The user has sent an empty message. The cart is ready.",  # a note about the customer
        "Your cart still contains the BBQ Chicken pizza.",  # true only until the swap
        'faq_read{filename:<|"|>allergen_info.md<|"|>}',  # a broken tool call
        "Is that correct?",  # a question that the customer cannot answer any more
    ],
)
async def test_other_held_words_stay_hidden(tmp_path, held):
    _, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [READ, Reply(held, [SWAP]), Reply("All done.")]
    )
    assert turn.text == "All done."


async def test_a_fact_with_no_lookup_stays_hidden(tmp_path):
    # Before a read tool runs, the model has looked nothing up: its "fact" is a guess.
    _, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CELERY, [SWAP]), Reply("All done.")]
    )
    assert turn.text == "All done."


def test_a_request_is_open_when_the_customer_asked_and_nothing_changed():
    assert open_request("Swap it for a Margherita.", ASK, [], WORDS)
    assert not open_request("Swap it for a Margherita.", ASK, ["added 1 × Margherita"], WORDS)
    assert not open_request("Is there celery in it?", "Yes, there is.", [], WORDS)
    # An answer that claims the action is the claim check's: one check acts on it.
    assert not open_request("Swap it for a Margherita.", CLAIM, [], WORDS)


def test_measure_refuses_unknown_arguments():
    with pytest.raises(SystemExit, match="CATCH is on, claim or off"):
        measure.run(["allergen", "10", "1.0"])  # a temperature where CATCH belongs
    with pytest.raises(SystemExit, match="RECEIPT is on or off"):
        measure.run(["allergen", "10", "on", "0.2"])  # a temperature where RECEIPT belongs
    with pytest.raises(SystemExit):
        measure.run(["allergen", "10", "on", "off", "off", "2", "0.2", "extra"])


NO_CHANGE = shop_receipt([])


async def test_the_receipt_tells_the_customer_and_the_model_what_changed(tmp_path):
    shown = []
    agent, model, turn = await swap_chat(
        tmp_path / "chat.jsonl",
        [Reply(CLAIM), Reply("Is there anything else?")],
        catch=False,
        shown=shown,
        receipt=True,
    )
    # The answer streams as it comes; the receipt follows it, from the record.
    assert turn.text == CLAIM + "\n\n" + NO_CHANGE and shown == [CLAIM, "\n\n" + NO_CHANGE]
    assert agent.messages[-1]["content"] == turn.text  # the model reads it in the next turn
    # make measure counts the claim as warned: the customer read that nothing changed.
    assert measure.false_claims(load(tmp_path / "chat.jsonl")[1]) == (0, 1, 0)
    # The first turn's receipt names its real change.
    assert shop_receipt(["added 1 × BBQ Chicken, Personal · Thin crust"]) in str(model.requests[2])


async def test_with_the_receipt_and_the_check_the_receipt_replaces_the_note(tmp_path):
    shown = []
    _, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(CLAIM), Reply(CLAIM)], shown=shown, receipt=True
    )
    # The check sends the claim back once; the receipt, not the note, tells the customer.
    assert turn.caught and turn.warned and turn.text == CLAIM + "\n\n" + NO_CHANGE
    assert shown == [turn.text]  # held by the check, shown once
    assert measure.false_claims(load(tmp_path / "chat.jsonl")[1]) == (1, 1, 0)


async def test_the_host_answer_gets_a_receipt_too(tmp_path):
    shown = []
    agent, _, turn = await swap_chat(
        tmp_path / "chat.jsonl", [Reply(), Reply()], catch=False, shown=shown, receipt=True
    )
    # Twice silent: the host answers. The receipt goes into the history on its own.
    assert turn.fallback and turn.text.endswith(NO_CHANGE)
    assert agent.messages[-1] == {"role": "assistant", "content": NO_CHANGE}


def test_make_chat_and_make_measure_read_the_same_options():
    assert host_options("off", "on", CHECKS) == ((), True)
    assert host_options("on", "off", CHECKS) == (CHECKS, False)
    assert host_options("claim", "off", CHECKS) == ((CLAIM_CHECK,), False)
    with pytest.raises(ValueError, match="RECEIPT is on or off"):
        host_options("on", "yes", CHECKS)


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
    assert host_options("claim", "off", (renew,)) == ((renew,), False)
