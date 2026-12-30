"""The pizza shop's words for the host (host.py): what reports an action, what asks for one,
what each check (catch.py) says back, and how the shop itself tells the customer what changed."""

import re
from typing import Any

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


def shop_says(events: list[str], record: dict[str, Any]) -> str:
    """What the shop tells the customer about one turn, from its events (events.py) and the
    record after it. No word of the model goes in, so it cannot say more than happened."""
    cart = "; ".join(record["cart"])
    if not events:
        # The customer already asked, and the code cannot tell which change they meant. So it
        # names what is still there and offers the change again: one word is enough to answer.
        still = f"Your cart still has: {cart}." if cart else "Your cart is still empty."
        return f"Sorry, I have not done what you asked yet. {still} Shall I do it now?"
    # Each event is a verb and its object: "added 1 × Coke".
    parts = [event.partition(" ") for event in events]
    added = [thing for verb, _, thing in parts if verb == "added"]
    removed = [thing for verb, _, thing in parts if verb == "removed"]
    if "order placed" in events:  # placing it empties the cart: what left the cart is the order
        return f"Order placed: {'; '.join(removed)}." if removed else "Order placed."
    said = []
    if len(added) == len(removed) == 1:
        said.append(f"Swapped: {removed[0]} out; {added[0]} in.")
    else:
        said += [f"Added: {'; '.join(added)}."] if added else []
        said += [f"Removed: {'; '.join(removed)}."] if removed else []
    said += [
        f"{verb.capitalize()}: {thing}." for verb, _, thing in parts if verb in ("deal", "address")
    ]
    if added or removed:
        said.append(f"Your cart now: {cart}." if cart else "Your cart is now empty.")
    return " ".join(said)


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
