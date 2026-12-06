"""The shop's receipt, and the checks that the host runs on each answer before the customer
reads it.

Each check compares words with the record. The words only point at a sentence; the
record decides, through the business events of the turn (events.py):

- claim: the answer reports an action, and the turn made no event. A false claim.
- request: the customer asked for an action, and the turn made no event. Asked, not done.

The host runs them as a hook (client.py): a check that fails sends the answer back to
the model once, with its correction. If it fails again, the customer reads the check's
note, if it has one. A claim gets a note; an open request does not, because a question
says nothing false.

The checks hold no word list. The words of one business, and what its checks say back,
are in its own file: pizza/words.py for the pizza shop. Another business writes its own
and keeps the checks. To add a check, add one Check to that file's CHECKS; name the claim
check "claim", which is the one that CATCH=claim keeps.

The receipt is the other way to use the record: the host adds the true change of the
turn to every answer (shop_receipt), for the customer and for the model's next turn. It
judges no words, so it needs no word list. It names the shop's record, the cart and the
orders, as events.py does: a business with another record changes both.

One definition, three readers: the host runs the checks while the chat runs (client.py),
make measure counts them in many chats (measure.py), and make inspect points at them in
one chat (inspector.py).
"""

import re
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Words:
    """The words of one business that the checks look for. Whole words only: "placed" must
    not match inside "replaced"."""

    claim: re.Pattern[str]  # words that report a finished business action
    request: re.Pattern[str]  # words with which a customer asks for one


def claims(text: str, words: Words) -> bool:
    """Whether the text reports a finished business action."""
    return bool(words.claim.search(text))


def asks(text: str, words: Words) -> bool:
    """Whether the customer's message asks for a business action."""
    return bool(words.request.search(text))


def false_claim(answer: str, events: list[str], words: Words) -> bool:
    """Whether the answer reports an action, and its turn made no business event."""
    return not events and claims(answer, words)


def open_request(request: str, answer: str, events: list[str], words: Words) -> bool:
    """Whether the customer asked for an action, and its turn made no business event.

    An answer that claims the action is a false claim, the other check."""
    return not events and asks(request, words) and not claims(answer, words)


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


def host_options(
    catch: str, receipt: str, checks: tuple[Check, ...]
) -> tuple[tuple[Check, ...], bool]:
    """The host's checks and receipt from CATCH and RECEIPT, as make chat and make measure
    take them. CATCH is on (all checks, in order), claim (the claim check only) or off."""
    chosen = {"on": checks, "claim": tuple(c for c in checks if c.name == "claim"), "off": ()}
    if catch not in chosen:
        raise ValueError(f"CATCH is on, claim or off, not {catch!r}.")
    if receipt not in ("on", "off"):
        raise ValueError(f"RECEIPT is on or off, not {receipt!r}.")
    return chosen[catch], receipt == "on"
