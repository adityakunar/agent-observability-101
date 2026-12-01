"""The host's checks (catch.py), run as a hook on each answer. A claim (an answer that reports
an action) or a request (a customer message that asks for one), with no change in the record,
gets one more step. If a claim stays, the customer reads a note; a request stays open.

A scripted model makes each claim on purpose, so the tests need no model server:

    uv run pytest tests/test_catch.py -v
"""

import copy

import pytest
from fastmcp import Client

from agent_observability import measure
from agent_observability.catch import (
    CHECKS,
    REQUEST,
    Check,
    claims,
    false_claim,
    open_request,
)
from agent_observability.catch import (
    CLAIM as CLAIM_CHECK,
)
from agent_observability.chat import PROMPT
from agent_observability.client import Agent
from agent_observability.model import Reply, ToolCall
from agent_observability.pizza import server, state
from agent_observability.pizza.operator.snapshot import get_operator_snapshot
from agent_observability.record import Recorder, load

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


def setup_function():
    state.sessions.clear()
    state.orders.clear()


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
        agent = Agent(client, model, PROMPT)
        await agent.prepare()
        turn = await agent.send("Swap it for a personal Margherita.")
    assert not turn.caught and turn.text == CLAIM


def test_the_words_point_at_a_sentence_they_cannot_judge_it():
    assert claims("Your pizza has been updated to a large.")
    assert not claims("Would you like me to swap it?")
    # A false alarm: a refusal with an action word. The extra step makes it cheap.
    assert claims("I cannot change the size once it has been added to the cart.")


def test_the_events_decide_whether_a_claim_is_false():
    assert false_claim(CLAIM, [])
    assert not false_claim(CLAIM, ["added 1 × Margherita, Personal · Thin crust"])
    assert not false_claim("Shall I swap it?", [])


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


def test_a_request_is_open_when_the_customer_asked_and_nothing_changed():
    assert open_request("Swap it for a Margherita.", ASK, [])
    assert not open_request("Swap it for a Margherita.", ASK, ["added 1 × Margherita"])
    assert not open_request("Is there celery in it?", "Yes, there is.", [])
    # An answer that claims the action is the claim check's: one check acts on it.
    assert not open_request("Swap it for a Margherita.", CLAIM, [])


def test_measure_refuses_unknown_arguments():
    with pytest.raises(SystemExit, match="CATCH is on, claim or off"):
        measure.run(["allergen", "10", "1.0"])  # a temperature where CATCH belongs
    with pytest.raises(SystemExit):
        measure.run(["allergen", "10", "on", "0.2", "extra"])
