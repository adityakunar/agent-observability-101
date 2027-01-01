"""The pizza shop's words for the host's checks (catch.py): what reports an action, what
asks for one, and what each check says back to the model and the customer."""

import re

from agent_observability.agent.catch import Check, Words, false_claim, open_request

WORDS = Words(
    claim=re.compile(
        r"\b(added|removed|replaced|swapped|updated|changed|cancelled|applied|saved|placed|confirmed)\b",
        re.I,
    ),
    request=re.compile(
        r"\b(add|remove|replace|swap|change|make|cancel|apply|deliver|place)\b", re.I
    ),
)

CLAIM = Check(
    "claim",
    lambda request, answer, events: false_claim(answer, events, WORDS),
    "Shop check: your answer says that something changed, but the cart and the orders"
    " are the same as before the customer's last message. No tool changed them. If the"
    " customer asked for a change, make it now with the tools. If not, answer again and"
    " say plainly what was not done.",
    "the answer reports a change; the record has none. Asked again.",
    "\n\nShop check: your cart did not change in this turn. Please check it before you order.",
)

REQUEST = Check(
    "request",
    lambda request, answer, events: open_request(request, answer, events, WORDS),
    "Shop check: the customer asked for a change, but the cart and the orders are the"
    " same as before the customer's last message. If the request is clear, make the"
    " change now with the tools; do not ask for permission again. An order is still"
    " placed only after the customer's explicit yes. If something is missing or not"
    " possible, say plainly what.",
    "the customer asked for a change; the record has none. Asked again.",
)

CHECKS = (CLAIM, REQUEST)  # in order: the first check that fails is the one that acts

# Where a held reply stops being a fact for the customer: the bot speaks of itself ("I need
# the line_id", "I will now ...") or about the customer ("The user has ..."), or of the cart
# or the order, which a later step of the turn can still change.
ASIDE = re.compile(r"\bI\b|\b([Uu]ser|[Cc]ustomer|[Cc]art|[Oo]rder)\b")


def facts(reply: str) -> list[str]:
    """The sentences at the start of a reply that the customer may read when the host holds
    back the rest: "The BBQ sauce contains celery. I have removed ..." gives the first one.

    Stop at the first sentence that reports an action, asks something, is an aside or does
    not end: what follows often builds on it. Like the checks, this reads words: a fact
    that stands after such a sentence, or inside it, stays hidden."""
    kept = []
    for sentence in re.split(r"(?<=[.!?])\s+", reply.strip()):
        ends = sentence.endswith((".", "!"))
        if not ends or WORDS.claim.search(sentence) or ASIDE.search(sentence):
            break
        kept.append(sentence)
    return kept


# The order lock (CONSENT=on): the customer's yes, read from their own message by the host.
# A word list is a stand-in that fits a chat demo, and it guesses: "Do it" is no yes here.
# A shop in production writes the confirmation itself ("Place order: ..., total €y?") and
# lets the customer press it; the press carries a token tied to that cart, which
# confirm_order checks. The lock in the host stays the same; only the reader changes.
YES = re.compile(
    r"\b(yes|yeah|yep|sure|ok|okay|correct|confirm|go ahead|place (it|the order))\b", re.I
)
# Words that hold an order back, even next to a yes: "yes, but change the crust".
NOT_YET = re.compile(
    r"\b(no|not|don't|wait|cancel|change|add|remove|instead|but|and|also|too|with|make|swap|"
    r"extra|plus|thanks|what|which|how)\b",
    re.I,
)


def said_yes(message: str) -> bool:
    """Whether the customer's message approves the order. A question is not a yes, and
    neither is a yes with a change: the customer has not seen the changed order."""
    text = message.strip()
    return bool(YES.search(text)) and not NOT_YET.search(text) and not text.endswith("?")
