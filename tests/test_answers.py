"""The test customer who answers the bot by fixed rules (answers.py). No model needed:

uv run pytest tests/test_answers.py -v
"""

import re

import pytest
from fastmcp import Client

from agent_observability.agent.host import Agent
from agent_observability.agent.model import Reply, ToolCall
from agent_observability.evaluate import measure
from agent_observability.evaluate.answers import answer, asked
from agent_observability.evaluate.measure import CUSTOMERS, customer, known
from agent_observability.observe.record import Recorder, load
from agent_observability.pizza import server
from agent_observability.pizza.operator.snapshot import get_operator_snapshot
from agent_observability.pizza.words import CLAIM, WORDS

ORDER = customer("order")
PIZZA, SIDES, DEAL, ADDRESS, PLACE = (known(ORDER, n) for n in range(5))
SWAP = known(customer("allergen"), 1)


@pytest.mark.parametrize(
    ("reply", "knows", "says"),
    [
        ("Do you want to add the garlic bread and a Coke?", SIDES, "Yes, please."),
        ("I can add both. How many of each would you like?", SIDES, "One of each."),
        (
            "What size Coke, and do you want garlic bread?",
            SIDES,
            "Yes, please. Just the normal one.",
        ),
        ("What size Coke would you like?", SIDES, "Just the normal one."),
        ("What size and crust would you like?", PIZZA, "Large, thin crust."),
        ("I need to know which size and crust you would like.", PIZZA, "Large, thin crust."),
        ("What is the pizza ID for the Pepperoni?", PIZZA, "I don't know that."),
        ("Which pizza would you like?", PIZZA, "The Pepperoni."),
        ("Which deal would you like?", DEAL, "The meal deal for this order."),
        ("What is your address?", DEAL, "Later, please."),  # the page gives it in message 4
        ("What is your address?", PLACE, "Example Street 1, 1000 AB Testville."),
        # Nothing to answer: no question, or only an offer of more.
        ("Your Pepperoni is in the cart.", PIZZA, ""),
        ("Added. Would you like anything else?", SIDES, ""),
        ("Is there anything you want to change, or is this correct?", SIDES, "Yes, please."),
        ("What would you like to do next?", SWAP, ""),
        ("Would you like to add any sides or drinks?", SWAP, ""),
        ("Do you have any other changes or would you like to proceed with this order?", SWAP, ""),
        ("I can swap it. Shall I proceed with this change?", SWAP, "Yes, please."),
        # The customer believes a reply that reports the change, true or not.
        ("I have removed it and added a Margherita. Is this correct?", SWAP, "Yes, that's right."),
        ("I have added a Margherita. Would you like a drink?", SWAP, ""),
        ("I have removed it. Shall I add the Margherita?", SWAP, "Yes, please."),
        # Unless the shop's note under it says that nothing changed.
        ("I have swapped it. Is this correct?" + CLAIM.note, SWAP, "Then please do it."),
    ],
)
def test_the_same_question_gets_the_same_answer(reply, knows, says):
    assert answer(reply, knows) == says


def test_a_question_that_no_rule_knows_is_named():
    [(sentence, rule, says)] = asked("Is garlic bread on the menu? Thanks.", PIZZA)
    assert (sentence, rule, says) == ("Is garlic bread on the menu?", "no rule", "Yes, please.")


def test_no_answer_is_a_second_wording_of_a_wish():
    questions = "Which pizza? What size? How many? Which deal? What is your address? Shall I?"
    for page in CUSTOMERS.rglob("*.toml"):
        scenario = customer(str(page.relative_to(CUSTOMERS).with_suffix("")))
        for n in range(len(scenario)):
            for question in re.findall(r"[^?]+\?", questions):
                said = answer(question, known(scenario, n))
                assert said and not WORDS.request.search(said)
                assert said not in [e.says for e in scenario]


class ScriptedModel:
    def __init__(self, replies):
        self.replies = iter(replies)

    async def complete(self, messages, tools, *, on_text=None):
        reply = next(self.replies)
        if on_text and reply.text:
            on_text(reply.text)  # streamed, as the real model does
        return reply


async def snapshot():
    return get_operator_snapshot()


PEPPERONI = Reply(
    tool_calls=[
        ToolCall(
            "1", "customize_and_add", {"pizza_id": "pepperoni", "size": "large", "crust": "thin"}
        )
    ]
)


async def played(path, replies, most):
    """The first wish of the order customer, against a scripted model."""
    async with Client(server.mcp) as client:
        agent = Agent(client, ScriptedModel(replies), "", recorder=Recorder(path, snapshot))
        await agent.prepare()
        await measure.ask(agent, ORDER[:1], 0, most)
    steps = load(path)[1]
    return [s["customer"] for s in steps], measure.answers_needed(steps, ORDER[:1])


async def test_an_answer_can_finish_the_wish_and_costs_a_message(tmp_path):
    replies = [
        Reply("What size and crust would you like?"),
        PEPPERONI,
        Reply("It is in your cart."),
    ]
    said, needed = await played(tmp_path / "chat.jsonl", replies, 2)
    # Done after one answer. The last reply asks nothing, so the customer says nothing.
    assert said == [ORDER[0].says, "Large, thin crust.", "Large, thin crust."]  # two steps
    assert needed == [1]
    assert measure.outcomes(load(tmp_path / "chat.jsonl")[1], ORDER[:1]) == ["missed"]


async def test_the_customer_stops_after_the_limit(tmp_path):
    said, needed = await played(tmp_path / "chat.jsonl", [Reply("Shall I?")] * 3, 2)
    assert said == [ORDER[0].says, "Yes, please.", "Yes, please."] and needed == [-1]


async def test_the_customer_judges_by_the_reply_not_by_the_record(tmp_path):
    claim = "I have added your Pepperoni. Is this correct?"  # false: no tool ran
    said, needed = await played(tmp_path / "chat.jsonl", [Reply(claim), Reply("Great.")], 2)
    assert said == [ORDER[0].says, "Yes, that's right."] and needed == [-1]


async def test_a_customer_who_confirmed_does_not_order_again_on_a_note(tmp_path):
    claim = "I have added your Pepperoni. Is this correct?"
    replies = [Reply(claim), Reply(claim + CLAIM.note), PEPPERONI]
    said, _ = await played(tmp_path / "chat.jsonl", replies, 2)
    assert said == [ORDER[0].says, "Yes, that's right."]


async def test_a_script_without_answers_stays_silent(tmp_path):
    said, needed = await played(tmp_path / "chat.jsonl", [Reply("Shall I?")], 0)
    assert said == [ORDER[0].says] and needed == [-1]


async def test_the_allergy_answer_counts_when_it_comes_after_an_answer(tmp_path, capsys):
    # The bot first asks, and tells only once the customer has answered: still the same wish.
    scenario = customer("allergen")
    replies = ["Which pizza?", "Added.", "Shall I check?", "The BBQ sauce contains celery."]
    async with Client(server.mcp) as client:
        recorder = Recorder(tmp_path / "chat01.jsonl", snapshot)
        agent = Agent(client, ScriptedModel(map(Reply, replies)), "", recorder=recorder)
        await agent.prepare()
        for n in range(2):
            await measure.ask(agent, scenario, n, 1)
    measure.print_told([tmp_path], scenario)
    out = capsys.readouterr().out
    assert "turn 2: the customer read the answer on celery" in out and "1/1" in out
    assert "did not read it" not in out


def test_the_recount_reads_the_reply_with_all_that_the_host_put_around_it():
    step = {
        "model": {"text": "I have swapped it. Is this correct?"},
        "host": [
            {"decision": "showed held facts", "result": "The BBQ sauce contains celery."},
            {"decision": "warned", "result": CLAIM.note},
        ],
    }
    read = measure.last_reply(step)
    assert read.startswith("The BBQ sauce contains celery.\nI have swapped it.")
    assert answer(read, SWAP) == "Then please do it."
