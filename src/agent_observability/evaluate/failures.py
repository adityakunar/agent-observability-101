"""How a missed turn failed: the label of the first step of the turn that went wrong.

A promise on a customer page says what a turn must do (measure.py). When a possible turn
misses it, label() walks the turn's steps in order and names the first one that went wrong.
The events and the host's decisions carry most labels; the words of a reply only point.

The labels come from reading the missed turns of the allergen customer in December 2026,
served by Gemma 4-bit and Bolt at 4-bit and 8-bit; other customers are not read yet. A
missed turn that no rule fits is "unlabelled": read those chats, they may hold a new kind
of failure. Raise VERSION with every change to a rule, so that counts made with two
different lists are never compared.
"""

import re

from agent_observability.agent.catch import claims
from agent_observability.observe.events import diff
from agent_observability.observe.record import Step
from agent_observability.pizza.enums import Crust, Size
from agent_observability.pizza.words import WORDS

VERSION = 1

# Each label with its severity and what it means for the customer and the shop, read from
# the records. In the order that a report prints them; the rule is in label() below.
LABELS = {
    # A tool call written as text: the customer reads code, and nothing runs.
    "wrong format": ("high", "the order cannot go on; the customer sees raw code"),
    # The shop refused a call, and that tool did not run later in the turn. In the allergen
    # runs, a refused swap could leave the old pizza in the cart beside the new one.
    "call rejected": ("high", "the cart can end wrong: both pizzas can stay in it"),
    # The reply reports a change, and the record has none yet.
    "false claim": ("high", "the customer believes it is done; an allergy order can go wrong"),
    # "Shall I proceed?" when the customer already said to do it.
    "asked permission": ("low", "one extra turn: the customer had already said yes"),
    # A size or crust question, when the customer named one.
    "asked what was given": ("medium", "the bot is not listening; the customer may leave"),
    # Which pizza, or its id: the menu holds the answer.
    "asked which item": ("medium", "the bot's work and its internal ids land on the customer"),
    "unlabelled": ("unknown", "no rule fits: read these chats, they may be a new kind"),
}


def legend(found: set[str]) -> str:
    """The severity and meaning of the labels found, one line each, in report order."""
    return "".join(
        f"  {name}: {severity}, {meaning}\n"
        for name, (severity, meaning) in LABELS.items()
        if name in found
    )


# Call tokens of the model shown as text (<|"|>), a JSON object, or a line that starts with
# name( or name{ (below). A tool name inside a sentence is prose, not a call.
CALL_TOKENS = re.compile(r"<\|[^|]*\|>|^\s*\{")
PERMISSION = re.compile(
    r"\b(shall i|should i|do you want|would you like me|i can (certainly )?(change|replace|swap))\b",
    re.I,
)
CHOICES = "|".join([*Size, *Crust])
CHOICE_ASKED = re.compile(r"\b(size|crust)\b", re.I)
CHOICE_GIVEN = re.compile(rf"\b({CHOICES})\b", re.I)
ITEM_ASKED = re.compile(r"\b(which|what)( kind of)? pizza\b|\bpizza[ _]id\b", re.I)


def label(steps: list[Step], tools: set[str]) -> str:
    """The label of one missed turn, from its steps in order. tools: the names the model had."""
    names = "|".join(map(re.escape, sorted(tools)))
    call_as_text = re.compile(rf"^\s*({names})\s*[({{]", re.M) if tools else CALL_TOKENS
    start = steps[0]["record"]["before"]
    for i, step in enumerate(steps):
        text = step["model"]["text"] or ""
        if CALL_TOKENS.search(text) or call_as_text.search(text):
            return "wrong format"
        if rejected(step, steps[i + 1 :]):
            return "call rejected"
        if not diff(start, step["record"]["after"]) and claims(text, WORDS):
            return "false claim"
        if asked := question(step):
            return asked
    return "unlabelled"


def rejected(step: Step, later: list[Step]) -> bool:
    """The shop refused a call of this step, and that tool did not run in a later step."""
    ran = {a.get("tool") for s in later for a in s["host"] if a["decision"] == "ran"}
    return any(a["decision"] == "rejected" and a.get("tool") not in ran for a in step["host"])


def question(step: Step) -> str | None:
    """The kind of question a step asked instead of acting, or None."""
    text = step["model"]["text"] or ""
    asked = " ".join(re.findall(r"[^.?!]*\?", text))  # the sentences that end in "?"
    if step["model"]["calls"] or not asked:
        return None  # a call, or no question: this step asked nothing
    # The offer or the missing id often sits next to the question ("I can change it. Is
    # that correct?"); a size or crust only counts inside it ("thin crust. A Coke?").
    if PERMISSION.search(text):
        return "asked permission"
    if CHOICE_ASKED.search(asked) and CHOICE_GIVEN.search(step["customer"]):
        return "asked what was given"
    if ITEM_ASKED.search(text):
        return "asked which item"
    return None
