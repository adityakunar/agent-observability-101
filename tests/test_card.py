"""The order card (CONSENT=card): the shop draws it, the customer's answer places the order."""

import pytest
from fastmcp import Client

from agent_observability.agent.card import CardDesk
from agent_observability.agent.host import Agent
from agent_observability.agent.model import Reply, ToolCall
from agent_observability.evaluate.inspector import show
from agent_observability.observe.record import Recorder, load
from agent_observability.pizza import server, state
from agent_observability.pizza.operator.snapshot import get_operator_snapshot
from agent_observability.pizza.prompt import PROMPT

ADD = ToolCall(
    "1", "customize_and_add", {"pizza_id": "bbq_chicken", "size": "personal", "crust": "thin"}
)
ADDRESS = ToolCall("2", "set_delivery_address", {"address": "Example Street 1"})
CONFIRM = ToolCall("3", "confirm_order", {})


class ScriptedModel:
    def __init__(self, replies):
        self.replies = iter(replies)

    async def complete(self, messages, tools, *, on_text=None):
        return next(self.replies)


async def snapshot():
    return get_operator_snapshot()


async def chat(ask, turns, path=None, **client):
    """Play the turns, each a list of tool calls that the model asks for one by one."""
    desk = CardDesk(ask)
    replies = [
        r for calls in turns for r in (*(Reply(tool_calls=[c]) for c in calls), Reply("Right."))
    ]
    async with Client(server.mcp, **({"elicitation_handler": desk.show} | client)) as c:
        agent = Agent(
            c, ScriptedModel(replies), PROMPT, recorder=Recorder(path, snapshot), card=desk
        )
        await agent.prepare()
        return agent, [await agent.send("Yes, place the order.") for _ in turns]


def customer(*answers):
    """A customer who answers the cards in order, and the cards that they saw."""
    left, cards = iter(answers), []

    async def ask(card):
        cards.append(card)
        return next(left)

    return ask, cards


async def test_accepting_the_card_places_the_order_it_shows():
    ask, cards = customer("accept")
    _, [turn] = await chat(ask, [[ADD, ADDRESS, CONFIRM]])
    [order] = state.orders.values()
    assert turn.calls[-1] == "confirm_order"
    assert cards == [
        "Place this order?\n"
        f"  1 × BBQ Chicken, Personal · Thin crust  €{order.cart.subtotal:.2f}\n"
        "  Deliver to: Example Street 1\n"
        f"  Delivery €1.99, total €{order.grand_total:.2f}"
    ]


async def test_the_card_shows_a_deal():
    ask, cards = customer("decline")
    extras = [ToolCall(i, "add_extra", {"item_id": i}) for i in ("garlic_bread", "coke")]
    large = ToolCall(
        "1", "customize_and_add", {"pizza_id": "pepperoni", "size": "large", "crust": "thin"}
    )
    deals = [ToolCall(d, "apply_deal", {"deal_id": d}) for d in state.DEALS_BY_ID]
    agent, _ = await chat(ask, [[large, *extras, *deals, ADDRESS, CONFIRM]])
    cart = state.sessions[agent.session_id]
    assert cart.applied_deal_id
    name = state.DEALS_BY_ID[cart.applied_deal_id].name
    assert f"  {name}  −€{cart.deal_discount:.2f}\n" in cards[0]


@pytest.mark.parametrize("answer", ["decline", "cancel"])
async def test_any_other_answer_places_nothing_and_the_card_comes_once_a_message(answer):
    ask, cards = customer(answer, "accept")
    # The model asks again in the same turn: the customer has said nothing new.
    again = ToolCall("4", "confirm_order", {})
    _, [first] = await chat(ask, [[ADD, ADDRESS, CONFIRM, again]])
    assert first.calls[-2:] == ["confirm_order (rejected)"] * 2
    assert len(cards) == 1 and not state.orders


async def test_a_new_message_can_bring_the_card_back():
    ask, cards = customer("decline", "accept")
    await chat(ask, [[ADD, ADDRESS, CONFIRM], [CONFIRM]])
    assert len(cards) == 2 and len(state.orders) == 1


async def test_a_yes_holds_only_for_the_cart_on_the_card():
    async def ask(card):
        [cart] = state.sessions.values()
        cart.delivery_address = "Elsewhere 2"  # changed while the customer reads
        return "accept"

    _, [turn] = await chat(ask, [[ADD, ADDRESS, CONFIRM]])
    assert turn.calls[-1] == "confirm_order (rejected)" and not state.orders


@pytest.mark.parametrize("client", [{"elicitation_handler": None}, {"mode": "legacy"}])
async def test_a_client_that_cannot_show_the_card_gets_a_refusal(client):
    ask, cards = customer("accept")
    agent, [turn] = await chat(ask, [[ADD, ADDRESS, CONFIRM]], **client)
    assert turn.calls[-1] == "confirm_order (rejected)"
    assert "did not approve" in agent.messages[-2]["content"]
    assert not cards and not state.orders


async def test_the_model_sees_the_same_tools_with_and_without_the_card():
    agent, _ = await chat(customer()[0], [[]])
    async with Client(server.mcp) as c:
        plain = Agent(c, ScriptedModel([]), PROMPT)
        await plain.prepare()
    assert agent.tools == plain.tools


async def test_the_record_keeps_the_card_and_the_answer(tmp_path, capsys):
    ask, cards = customer("decline")
    path = tmp_path / "chat.jsonl"
    await chat(ask, [[ADD, ADDRESS, CONFIRM]], path)
    steps = load(path)[1]
    acts = [act for step in steps for act in step["host"] if "card" in act]
    assert [act["card"] for act in acts] == [{"text": cards[0], "answer": "decline"}]
    show(steps)
    shown = capsys.readouterr().out
    assert "card    Place this order?" in shown and "card    answer: decline" in shown
