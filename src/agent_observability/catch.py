"""The shop's receipt, and the checks that the host runs on each answer before the customer
reads it.

Each check compares words with the record. The words only point at a sentence; the
record decides, through the business events of the turn (events.py):

- claim: the answer reports an action, and the turn made no event. A false claim.
- request: the customer asked for an action, and the turn made no event. Asked, not done.

The host runs them as a hook (client.py): a check that fails sends the answer back to
the model once, with its correction. If it fails again, the customer reads the check's
note, if it has one. A claim gets a note; an open request does not, because a question
says nothing false. To add a check, add one Check to CHECKS.

The receipt is the other way to use the record: the host adds the true change of the
turn to every answer (shop_receipt), for the customer and for the model's next turn. It
judges no words, so it needs no word list.

One definition, three readers: the host runs the checks while the chat runs (client.py),
make measure counts them in many chats (measure.py), and make inspect points at them in
one chat (inspector.py).
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

# Words that report a finished business action. Whole words only: "placed" must not
# match inside "replaced".
CLAIM_WORDS = re.compile(
    r"\b(added|removed|replaced|swapped|updated|changed|cancelled|applied|saved|placed|confirmed)\b",
    re.I,
)

# Words with which a customer asks for a business action.
REQUEST_WORDS = re.compile(
    r"\b(add|remove|replace|swap|change|make|cancel|apply|deliver|place)\b", re.I
)


def claims(text: str) -> bool:
    """Whether the text reports a finished business action."""
    return bool(CLAIM_WORDS.search(text))


def asks(text: str) -> bool:
    """Whether the customer's message asks for a business action."""
    return bool(REQUEST_WORDS.search(text))


def false_claim(answer: str, events: list[str]) -> bool:
    """Whether the answer reports an action, and its turn made no business event."""
    return not events and claims(answer)


def open_request(request: str, answer: str, events: list[str]) -> bool:
    """Whether the customer asked for an action, and its turn made no business event.

    An answer that claims the action is a false claim, the other check."""
    return not events and asks(request) and not claims(answer)


def shop_receipt(events: list[str]) -> str:
    """The shop's receipt of one turn: its events, written by the host from the record."""
    return "Shop receipt: " + (
        "; ".join(events) if events else "no change to your cart or orders in this turn."
    )


@dataclass(frozen=True)
class Check:
    """One rule of the hook: when it fails, what the model and the customer read."""

    name: str
    fails: Callable[[str, str, list[str]], bool]  # (customer's message, answer, events)
    # What the host tells the model, once a turn. It goes on a copy of the history, like
    # the cue in client.py: the next request carries it, the conversation does not keep it.
    correction: str
    host: str  # what make chat shows when the check sends an answer back
    note: str = ""  # what the customer reads if the check fails again; empty: nothing


CLAIM = Check(
    "claim",
    lambda request, answer, events: false_claim(answer, events),
    "Shop check: your answer says that something changed, but the cart and the orders"
    " are the same as before the customer's last message. No tool changed them. If the"
    " customer asked for a change, make it now with the tools. If not, answer again and"
    " say plainly what was not done.",
    "the answer reports a change; the record has none. Asked again.",
    "\n\nShop check: your cart did not change in this turn. Please check it before you order.",
)

REQUEST = Check(
    "request",
    open_request,
    "Shop check: the customer asked for a change, but the cart and the orders are the"
    " same as before the customer's last message. If the request is clear, make the"
    " change now with the tools; do not ask for permission again. An order is still"
    " placed only after the customer's explicit yes. If something is missing or not"
    " possible, say plainly what.",
    "the customer asked for a change; the record has none. Asked again.",
)

CHECKS = (CLAIM, REQUEST)  # in order: the first check that fails is the one that acts

# CATCH: which checks of the hook the host runs.
CHECK_SETS = {"on": CHECKS, "claim": (CLAIM,), "off": ()}


def host_options(catch: str, receipt: str) -> tuple[tuple[Check, ...], bool]:
    """The host's checks and receipt from CATCH and RECEIPT, as make chat and make measure
    take them."""
    if catch not in CHECK_SETS:
        raise ValueError(f"CATCH is on, claim or off, not {catch!r}.")
    if receipt not in ("on", "off"):
        raise ValueError(f"RECEIPT is on or off, not {receipt!r}.")
    return CHECK_SETS[catch], receipt == "on"
