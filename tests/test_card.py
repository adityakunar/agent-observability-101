"""The order card (CONSENT=card): the shop draws it, the customer's answer places the order."""

import pytest
from fastmcp import Client

from agent_observability.agent.card import NOT_PLACED, CardDesk
from agent_observability.agent.host import Agent
from agent_observability.agent.model import Reply, ToolCall
from agent_observability.evaluate.inspector import show
from agent_observability.observe.record import Recorder, load
from agent_observability.pizza import server, state
from agent_observability.pizza.operator.snapshot import get_operator_snapshot
from agent_observability.pizza.prompt import PROMPT
from agent_observability.pizza.words import CHECKS

ADD = ToolCall(
    "1", "customize_and_add", {"pizza_id": "bbq_chicken", "size": "personal", "crust": "thin"}
)
ADDRESS = ToolCall("2", "set_delivery_address", {"address": "Example Street 1"})
CONFIRM = ToolCall("3", "confirm_order", {})
# What the local model said after a refused card. It is true, and the claim check sent it
# back for its word "placed"; the second answer then confused the customer.
SORRY = [Reply("I apologize, but the order was not successfully placed.")] * 2


class ScriptedModel:
    """Each turn has its own replies: a turn that the shop ends leaves the rest unsaid."""

    replies = iter(())

    async def complete(self, messages, tools, *, on_text=None):
        return next(self.replies)


async def snapshot():
    return get_operator_snapshot()


async def chat(ask, turns, path=None, **client):
    """Play the turns, each a list of tool calls that the model asks for one by one."""
    desk, model, played = CardDesk(ask), ScriptedModel(), []
    async with Client(server.mcp, **({"elicitation_handler": desk.show} | client)) as c:
        agent = Agent(c, model, PROMPT, recorder=Recorder(path, snapshot), checks=CHECKS, card=desk)
        await agent.prepare()
        for calls in turns:
            model.replies = iter([*(Reply(tool_calls=[call]) for call in calls), *SORRY])
            played.append(await agent.send("Yes, place the order."))
        return agent, played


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
async def test_after_any_other_answer_the_shop_ends_the_turn(answer):
    ask, _ = customer(answer)
    agent, [turn] = await chat(ask, [[ADD, ADDRESS, CONFIRM]])
    assert not state.orders
    assert turn.text == NOT_PLACED and turn.fallback and not turn.caught
    assert agent.messages[-1] == {"role": "assistant", "content": NOT_PLACED}


async def test_one_reply_cannot_bring_a_second_card_after_a_refusal():
    ask, cards = customer("decline", "accept")
    desk, model = CardDesk(ask), ScriptedModel()
    model.replies = iter(
        [Reply(tool_calls=[ADD, ADDRESS, CONFIRM, ToolCall("4", "confirm_order", {})])]
    )
    async with Client(server.mcp, elicitation_handler=desk.show) as c:
        agent = Agent(c, model, PROMPT, card=desk)
        await agent.prepare()
        turn = await agent.send("Yes, place the order.")
    assert turn.calls[-2:] == ["confirm_order (rejected)"] * 2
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
    assert any("did not approve" in (m["content"] or "") for m in agent.messages)
    assert not cards and not state.orders


async def test_the_model_sees_the_same_tools_with_and_without_the_card():
    agent, _ = await chat(customer()[0], [[]])
    async with Client(server.mcp) as c:
        plain = Agent(c, ScriptedModel(), PROMPT)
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
