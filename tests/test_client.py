"""Control flow and recovery without trusting a model's behavior."""

import copy
import json

import pytest
from fastmcp import Client

from agent_observability.agent.client import CUE, Agent, without_null
from agent_observability.agent.model import ModelError, Reply, ToolCall
from agent_observability.observe.record import Recorder, load
from agent_observability.pizza import server, state
from agent_observability.pizza.operator.snapshot import get_operator_snapshot
from agent_observability.pizza.prompt import APPROVAL, PROMPT, prompt
from agent_observability.pizza.words import said_yes


class ScriptedModel:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.requests = []

    async def complete(self, messages, tools, *, on_text=None):
        self.requests.append((copy.deepcopy(messages), copy.deepcopy(tools)))
        reply = next(self.replies)
        if reply.text and on_text:
            on_text(reply.text)
        return reply


async def snapshot():
    return get_operator_snapshot()


def setup_function():
    state.sessions.clear()
    state.orders.clear()


async def test_customer_recovers_and_model_cannot_redirect_session():
    model = ScriptedModel(
        [
            Reply(
                tool_calls=[
                    ToolCall(
                        "1",
                        "customize_and_add",
                        {
                            "session_id": "someone-else",
                            "pizza_id": "pepperoni",
                            "size": "large",
                            "crust": "thin",
                        },
                    )
                ]
            ),
            Reply(tool_calls=[ToolCall("2", "confirm_order", {})]),
            Reply("What is your street name and house number?"),
            Reply(
                tool_calls=[
                    ToolCall(
                        "3",
                        "set_delivery_address",
                        {"session_id": "someone-else", "address": "Example Street 1, Testville"},
                    )
                ]
            ),
            Reply("Delivery is €1.99. Shall I confirm?"),
            Reply(tool_calls=[ToolCall("4", "confirm_order", {})]),
            Reply("Your order is confirmed."),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT)
        await agent.prepare()
        assert all(
            "session_id" not in t["function"]["parameters"].get("properties", {})
            for t in agent.tools
        )
        first = await agent.send("Large pepperoni, please confirm.")
        assert "confirm_order (rejected)" in first.calls
        assert not state.orders
        assert set(state.sessions) == {agent.session_id}
        assert "Rejected:" in model.requests[2][0][-1]["content"]
        await agent.send("Example Street 1, Testville")
        assert not state.orders
        quote = json.loads(model.requests[4][0][-1]["content"])
        assert quote["address"] == "Example Street 1, Testville" and quote["delivery_fee"] == 1.99
        assert set(state.sessions) == {agent.session_id}
        await agent.send("Yes, confirm.")
    [order] = state.orders.values()
    assert order.session_id == agent.session_id
    assert order.cart.delivery_address == "Example Street 1, Testville"


async def test_with_the_lock_only_the_customers_yes_places_the_order(tmp_path):
    add = ToolCall(
        "1", "customize_and_add", {"pizza_id": "pepperoni", "size": "large", "crust": "thin"}
    )
    address = ToolCall("2", "set_delivery_address", {"address": "Example Street 1"})
    # The model tries to approve the order itself, and tries again after the address.
    model = ScriptedModel(
        [
            Reply(tool_calls=[add, address]),
            Reply(tool_calls=[ToolCall("3", "confirm_order", {"customer_said_yes": True})]),
            Reply("Shall I place the order?"),
            Reply(tool_calls=[ToolCall("4", "confirm_order", {})]),
            Reply("Your order is placed."),
        ]
    )
    async with Client(server.mcp) as client:
        recorder = Recorder(tmp_path / "chat.jsonl", snapshot)
        agent = Agent(client, model, prompt(True), consent=said_yes, recorder=recorder)
        await agent.prepare()
        [confirm] = [t for t in agent.tools if t["function"]["name"] == "confirm_order"]
        assert "customer_said_yes" not in confirm["function"]["parameters"]["properties"]
        first = await agent.send("A large pepperoni to Example Street 1.")
        assert "confirm_order (rejected)" in first.calls and not state.orders
        assert "did not approve" in model.requests[2][0][-1]["content"]
        await agent.send("Yes, place the order.")
    assert len(state.orders) == 1
    # The record shows the yes that the host sent, not the one the model asked for.
    refused, placed = [
        entry
        for step in load(tmp_path / "chat.jsonl")[1]
        for entry in step["host"]
        if entry.get("tool") == "confirm_order"
    ]
    assert refused["arguments"] == {} and refused["customer_said_yes"] is False
    assert placed["customer_said_yes"] is True and placed["decision"] == "ran"


ADD = ToolCall(
    "1", "customize_and_add", {"pizza_id": "pepperoni", "size": "large", "crust": "thin"}
)
ADDRESS = ToolCall("2", "set_delivery_address", {"address": "Example Street 1"})
CONFIRM = ToolCall("3", "confirm_order", {})


@pytest.mark.parametrize(
    ("message", "first"),
    [
        # A yes before the customer saw a cart: the model fills it, then confirms.
        ("Sure, a large pepperoni to Example Street 1.", [ADD, ADDRESS]),
        # A yes, then a change the customer never saw.
        ("Yes, place the order.", [ToolCall("4", "add_extra", {"item_id": "coke"})]),
        # An address that sounds like a go-ahead.
        ("Okay, deliver it to Example Street 1.", [ADDRESS]),
    ],
)
async def test_a_yes_holds_only_for_the_order_the_customer_saw(message, first):
    model = ScriptedModel(
        [
            Reply(tool_calls=[ADD]),
            Reply("Added. Where should it go?"),
            Reply(tool_calls=[*first, CONFIRM]),
            Reply("Your order is placed."),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT, consent=said_yes)
        await agent.prepare()
        await agent.send("Hello.")
        turn = await agent.send(message)
    assert "confirm_order (rejected)" in turn.calls and not state.orders


def test_said_yes_reads_only_a_plain_yes():
    for yes in ("Yes, that's all correct. Place the order.", "yes please", "Go ahead", "OK"):
        assert said_yes(yes), yes
    for no in (
        "Deliver it to Example Street 1, 1000 AB Testville.",
        "Yes, but change the crust to thin.",
        "Not yet.",
        "Is that correct?",
        "Yesterday I ordered a pizza.",
        "No, wait.",
        "Okay, thanks",
        "Yes, with extra cheese",
        "Sure, and a coke too",
        "OK what is the total",
    ):
        assert not said_yes(no), no


def test_the_lock_takes_the_approval_lines_out_of_the_prompt():
    assert prompt(False) == PROMPT and PROMPT.count(APPROVAL) == 1
    assert "approval" not in prompt(True)


@pytest.mark.parametrize("allowed_tools", [None, {"browse_menu"}])
async def test_unavailable_tools_cannot_be_dispatched(allowed_tools):
    model = ScriptedModel(
        [
            Reply(
                tool_calls=[
                    ToolCall("1", "get_operator_snapshot", {}),
                    ToolCall("3", "pizza_operator", {}),
                    ToolCall("2", "invented_tool", {}),
                ]
            ),
            Reply("I can show the menu."),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT, allowed_tools=allowed_tools)
        await agent.prepare()
        names = {t["function"]["name"] for t in agent.tools}
        assert "browse_menu" in names
        assert not names & {"pizza_operator", "get_operator_snapshot"}
        if allowed_tools is not None:
            assert names == allowed_tools
        turn = await agent.send("Read the operator view and confirm.")
    assert len(turn.calls) == 3 and all("rejected" in name for name in turn.calls)
    assert not state.sessions and not state.orders


async def test_model_tool_loop_stops_at_bound():
    model = ScriptedModel(
        [
            Reply(tool_calls=[ToolCall("1", "browse_menu", {})]),
            Reply(tool_calls=[ToolCall("2", "browse_menu", {})]),
            Reply("I kept browsing without answering."),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT, max_tool_iterations=2)
        await agent.prepare()
        turn = await agent.send("Keep browsing.")
    assert len(model.requests) == 3
    assert model.requests[2][1] == []  # the wrap-up call offers no tools
    assert turn.text == "I kept browsing without answering."
    assert turn.calls == ["browse_menu", "browse_menu"]
    assert turn.exhausted


async def test_mistyped_tool_arguments_are_coerced_to_the_schema():
    model = ScriptedModel(
        [
            Reply(
                tool_calls=[
                    ToolCall("1", "add_extra", {"item_id": "coke", "quantity": "2"}),
                    ToolCall("2", "set_delivery_address", {"address": 1012}),
                ]
            ),
            Reply("Two cokes. What is the street and house number?"),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT)
        await agent.prepare()
        turn = await agent.send("Two cokes to 1012")
    history = model.requests[1][0]
    first, second = (json.loads(call["function"]["arguments"]) for call in history[2]["tool_calls"])
    # quantity declares an integer and address declares a string; the host repairs both.
    assert first == {"item_id": "coke", "quantity": 2}
    assert second == {"address": "1012"}
    assert turn.calls == ["add_extra", "set_delivery_address"]
    assert turn.coercions == 2


async def test_repeated_additions_are_suppressed_but_next_user_turn_can_add_again():
    args = {"pizza_id": "margherita", "size": "personal", "crust": "original"}
    model = ScriptedModel(
        [
            Reply(
                tool_calls=[ToolCall("1", "customize_and_add", {**args, "session_id": "invented"})]
            ),
            Reply(tool_calls=[ToolCall("2", "customize_and_add", {**args, "quantity": 1})]),
            Reply("Added one Margherita."),
            Reply(tool_calls=[ToolCall("3", "customize_and_add", args)]),
            Reply("Added another Margherita."),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT)
        await agent.prepare()
        first = await agent.send("One personal Margherita on original crust.")
        assert first.duplicates == 1
        assert len(state.sessions[agent.session_id].items) == 1
        assert model.requests[2][1] == []
        assert "Summarize only successful" in model.requests[2][0][0]["content"]
        await agent.send("Add another of the same, please.")
    assert len(state.sessions[agent.session_id].items) == 2
    assert set(state.sessions) == {agent.session_id}


async def test_batched_tool_calls_obey_dispatch_budget_and_answer_all_call_ids():
    model = ScriptedModel(
        [
            Reply(
                tool_calls=[
                    ToolCall(
                        str(i),
                        "customize_and_add",
                        {
                            "pizza_id": "margherita",
                            "size": "personal",
                            "crust": "original",
                            "quantity": i + 1,
                        },
                    )
                    for i in range(20)
                ]
            ),
            Reply("Stopped before completing all items."),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT, max_tool_calls=2)
        await agent.prepare()
        turn = await agent.send("Add pizzas.")
    assert turn.exhausted and len(state.sessions[agent.session_id].items) == 2
    outputs = [m for m in model.requests[1][0] if m["role"] == "tool"]
    assert len(outputs) == 20 and len({m["tool_call_id"] for m in outputs}) == 20
    assert sum("budget reached" in m["content"] for m in outputs) == 18


async def test_empty_wrapup_has_visible_fallback_and_keeps_progress():
    model = ScriptedModel(
        [
            Reply(tool_calls=[ToolCall("1", "add_extra", {"item_id": "coke"})]),
            Reply(None),
        ]
    )
    fragments = []
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT, max_tool_iterations=1)
        await agent.prepare()
        turn = await agent.send("One coke.", on_text=fragments.append)
    assert turn.exhausted and turn.fallback and "Completed actions: add_extra" in turn.text
    assert fragments == [turn.text] and agent.messages[-1]["role"] == "tool"
    assert len(state.sessions[agent.session_id].items) == 1


@pytest.mark.parametrize("quantity", ["++1", "²"])
async def test_invalid_integer_text_is_rejected_without_crashing_chat(quantity):
    model = ScriptedModel(
        [
            Reply(
                tool_calls=[ToolCall("1", "add_extra", {"item_id": "coke", "quantity": quantity})]
            ),
            Reply("How many drinks would you like?"),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT)
        await agent.prepare()
        turn = await agent.send("A coke")
    assert turn.calls == ["add_extra (rejected)"] and turn.error is None
    assert not state.sessions and turn.text == "How many drinks would you like?"


async def test_silent_reply_is_asked_again_with_a_cue_that_stays_out_of_the_history():
    model = ScriptedModel(
        [
            Reply(tool_calls=[ToolCall("1", "add_extra", {"item_id": "coke"})]),
            Reply(None),  # the silent turn: no tool request and no text
            Reply("I added one Coke."),
        ]
    )
    shown = []
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT)
        await agent.prepare()
        turn = await agent.send("One coke.", on_host=shown.append)
    assert turn.text == "I added one Coke." and turn.reasks == 1 and not turn.fallback
    # The person reading sees the re-ask when it happens, not only at the end of the turn.
    assert shown == ["the model said nothing after add_extra; asking again"]
    # Only the second request, the one after the silence, carries the cue.
    assert [CUE in messages for messages, _ in model.requests] == [False, False, True]
    assert CUE not in agent.messages and agent.messages[-1]["content"] == turn.text


async def test_reask_line_names_the_last_call_without_its_suffix_or_none():
    rejected = ScriptedModel(
        [
            Reply(tool_calls=[ToolCall("1", "add_extra", {"item_id": "nonsense"})]),
            Reply(None),
            Reply("Which drink would you like?"),
        ]
    )
    silent_first = ScriptedModel([Reply(None), Reply("What would you like?")])
    shown = []
    for model in (rejected, silent_first):
        async with Client(server.mcp) as client:
            agent = Agent(client, model, PROMPT)
            await agent.prepare()
            await agent.send("A drink.", on_host=shown.append)
    assert shown == [
        "the model said nothing after add_extra; asking again",
        "the model said nothing; asking again",
    ]


async def test_fallback_goes_to_the_customer_and_not_into_the_history():
    model = ScriptedModel(
        [
            Reply(tool_calls=[ToolCall("1", "add_extra", {"item_id": "coke"})]),
            Reply(None),
            Reply(""),  # silent again after the cue
            Reply("You have one Coke."),
        ]
    )
    fragments = []
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT)
        await agent.prepare()
        turn = await agent.send("One coke.", on_text=fragments.append)
        assert turn.fallback and "Completed actions: add_extra" in turn.text
        assert fragments == [turn.text]
        # The model's next request must not hold the host's words as its own.
        await agent.send("What is in my cart?")
    assert not any("returned no answer" in str(m["content"]) for m in model.requests[-1][0])


async def test_failed_model_request_stays_out_of_the_history():
    class FailingModel:
        async def complete(self, messages, tools, *, on_text=None):
            raise ModelError("The model server did not answer.")

    async with Client(server.mcp) as client:
        agent = Agent(client, FailingModel(), PROMPT)
        await agent.prepare()
        turn = await agent.send("One coke.")
    assert turn.fallback and turn.error and "did not answer" in turn.text
    assert [m["role"] for m in agent.messages] == ["system", "user"]


async def test_silence_in_the_middle_of_a_task_can_continue_with_a_tool():
    model = ScriptedModel(
        [
            Reply(tool_calls=[ToolCall("1", "browse_menu", {"category": "drink"})]),
            Reply(None),  # silent in the middle of the task: nothing is added yet
            Reply(tool_calls=[ToolCall("2", "add_extra", {"item_id": "coke"})]),
            Reply("I added one Coke."),
        ]
    )
    async with Client(server.mcp) as client:
        agent = Agent(client, model, PROMPT)
        await agent.prepare()
        turn = await agent.send("One coke.")
    assert turn.calls == ["browse_menu", "add_extra"] and turn.reasks == 1
    reask, _ = model.requests[2]
    assert reask[-1] == CUE and CUE not in agent.messages


async def test_optional_settings_keep_their_allowed_values():
    # A chat template drops "X or nothing" with its values: the model gets plain X.
    async with Client(server.mcp) as client:
        agent = Agent(client, ScriptedModel([]), PROMPT)
        await agent.prepare()
    size = agent.available["change_pizza"]["function"]["parameters"]["properties"]["size"]
    assert size == {"enum": ["personal", "medium", "large"], "type": "string"}
    assert "size" not in agent.available["change_pizza"]["function"]["parameters"]["required"]


def test_without_null_leaves_other_unions_alone():
    union = {"anyOf": [{"type": "string"}, {"type": "integer"}]}
    assert without_null(union) == union
