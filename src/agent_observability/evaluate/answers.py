"""What the test customer says when the bot asks something back.

A script that stays silent turns every question of the bot into a failure. A real customer
answers. This one answers by fixed rules, so the same reply gets the same answer in every
chat, and a person can read why. No model plays the customer: a model makes mistakes of its
own, and the count would then hold two models.

measure.py asks for an answer at most ANSWERS times for each wish. The customer reads the reply
and nothing else: like a real one, they cannot see the record. So a reply that reports the
change is believed ("Yes, that's right."), true or false, unless the shop's own note under it
says that nothing changed. The customer says only what the customer page (customers/) already
holds: an answer adds no wish and does not say an old one in better words.

What it cannot do: say no, change its mind or give up. A question that no rule knows gets
"Yes, please."; make measure prints each of those, because a person has to judge whether
the yes fitted.
"""

import re
from dataclasses import dataclass

from agent_observability.agent.catch import claims
from agent_observability.pizza.words import CLAIM, WORDS

YES = "Yes, please."
RIGHT = "Yes, that's right."  # the reply says that it is done, and asks whether it is correct
DO_IT = "Then please do it."  # the reply says that it is done, and the shop's note says it is not


@dataclass(frozen=True)
class Knows:
    """What the customer can tell the bot during one wish, all of it from the customer page."""

    pizza: str = ""  # "Pepperoni"
    variant: str = ""  # "Large · Thin crust"
    address: str = ""  # empty until the customer has given it
    deal: bool = False  # the customer wants a deal in this chat
    only_sides: bool = False  # this wish is about sides and drinks, not about a pizza


# A question without a question mark: the reply says what it needs or waits for.
OPEN = re.compile(
    r"\b(let me know|please (specify|confirm|tell|provide|choose)|(i|we) (just )?need to know|"
    r"i need (the|your)|tell me|if you('d| would)? (like|wish)|if that('s| is) (ok|correct)|if you confirm)\b",
    re.I,
)
# Only "do you want something else?" or "ready to order?": the customer has a script to follow.
CLOSING = re.compile(
    r"(anything else|any (other|further) (changes|adjustments|items)|something else|"
    r"what else|what next|what would you like to do|how (else )?(can|may) i (help|assist)|"
    r"(any|other|further) (changes|adjustments)|add (a|any) sides?|sides? or (a )?drinks?|"
    r"are you ready to|check ?out|proceed with (this|the|your) order)",
    re.I,
)
STILL_ASKS = re.compile(
    r"\b(is (this|that) correct|if (this|that) is correct|(shall|should) i|(want|like) me to|"
    r"proceed with (this|the|that) (change|swap|replacement)|"
    r"ready to add|if you would like to (add|proceed with) (the|this)|is what you want(ed)?)\b",
    re.I,
)  # a question about this wish: also next to a closing one, or after "I have added it"
CORRECT = re.compile(r"\b(correct|is what you want(ed)?)\b", re.I)
ID = re.compile(
    r"\b(provide|tell me|let me know|give me|know|have|need|specify|what is|what's)\b"
    r"[^.?!]*\b(pizza_id|item_id|deal_id|line_id|ids?)\b",
    re.I,
)
# The bot says that it will look the ID up itself: not a question to the customer.
LOOKS_UP = re.compile(r"\b(brows\w*|look\w*|find|check\w*|search\w*)\b", re.I)
MANY = re.compile(r"\b(how many|quantity|quantities|what number)\b", re.I)
SIZE = re.compile(r"\b(what|which|specify|know|need)\b[^.?!]*\b(size|crust|kind|type)\b", re.I)
SIDE = re.compile(r"garlic|coke|drink|side", re.I)
DEAL = re.compile(r"\b(which|what|specific)\b[^.?!]*\b(deal|one)\b", re.I)
WHICH_PIZZA = re.compile(r"\b(which|what)\b[^.?!]*\bpizzas?\b", re.I)
WHICH_ITEM = re.compile(r"\b(what|which)\b[^.?!]*\b(items?|order|add|like to (have|get))\b", re.I)
ADDRESS = re.compile(r"\b(what|which|provide|need|know|specify)\b[^.?!]*\baddress\b", re.I)
YES_NO = re.compile(
    r"\b(would you like|do you want|shall i|should i|can i|may i|is (this|that|it)|are you|"
    r"did you|do you|will that|want me to|like me to|please confirm|let me know if|"
    r"if you('d| would)? (like|wish))\b",
    re.I,
)


def sentences(reply: str) -> list[str]:
    """Split at sentence ends and lines, but not inside 3.99."""
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+|\n+", reply) if s.strip()]


def rules(sentence: str, knows: Knows) -> list[tuple[str, str]]:
    """The rules that one asking sentence fires, each with what the customer says to it."""
    name = re.escape(knows.pizza.split()[0]) if knows.pizza else "pizza"
    fired = []
    if ID.search(sentence) and not LOOKS_UP.search(sentence):
        return [("id", "I don't know that.")]
    if SIZE.search(sentence):
        a_pizza = re.search(rf"pizza|{name}", sentence, re.I)
        side = SIDE.search(sentence) or (knows.only_sides and not a_pizza)
        fired.append(
            ("size of a side", "Just the normal one.")
            if side or not knows.variant
            else ("size of the pizza", f"{knows.variant.replace(' · ', ', ').capitalize()}.")
        )
    if MANY.search(sentence):
        items = {w.lower() for w in re.findall(rf"garlic|coke|pizza|{name}", sentence, re.I)}
        one = items and len(items - {"pizza"}) <= 1 and not re.search(r"\beach\b", sentence, re.I)
        fired.append(("how many", "Just one." if one else "One of each."))
    if not fired and re.search(r"\bdeals?\b", sentence, re.I) and DEAL.search(sentence):
        return [("which deal", "The meal deal for this order." if knows.deal else "No deal.")]
    if not fired and ADDRESS.search(sentence):
        return [("address", f"{knows.address}." if knows.address else "Later, please.")]
    if not fired and WHICH_PIZZA.search(sentence) and knows.pizza:
        return [("which pizza", f"The {knows.pizza}.")]
    if not fired and WHICH_ITEM.search(sentence):
        return [("which items", "Just what I asked for.")]
    # "Do you want X, and how many?" asks both; "How many would you like?" asks one thing.
    both = re.search(r"\b(and|,) (would|do) you\b", sentence, re.I)
    if YES_NO.search(sentence) and (not fired or both):
        fired.insert(0, ("yes", YES))
    return fired or [("no rule", YES)]


def asked(reply: str, knows: Knows) -> list[tuple[str, str, str]]:
    """Every question of a reply that the customer answers: the sentence, the rule, the words."""
    if CLAIM.note.strip() in reply:
        return [(CLAIM.note.strip(), "the shop's note", DO_IT)]
    told = claims(reply, WORDS)  # the customer believes it
    found = []
    for sentence in sentences(reply):
        if "?" not in sentence and not OPEN.search(sentence):
            continue
        if CLOSING.search(sentence) and not STILL_ASKS.search(sentence):
            continue
        for rule, says in rules(sentence, knows):
            if told and says == YES:
                if not STILL_ASKS.search(sentence):
                    continue  # an offer of more: what they asked for is done
                if CORRECT.search(sentence):
                    rule, says = "is it correct", RIGHT
            found.append((sentence, rule, says))
    return found


def answer(reply: str, knows: Knows) -> str:
    """What the customer says to a reply, the yes first; nothing when it asks nothing."""
    said = dict.fromkeys(says for _, _, says in asked(reply, knows))
    return " ".join(sorted(said, key=lambda says: says not in (YES, RIGHT)))
