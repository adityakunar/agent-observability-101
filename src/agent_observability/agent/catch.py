"""The checks that the host runs on each answer before the customer reads it.

Each check compares words with the record. The words only point at a sentence; the
record decides, through the business events of the turn (events.py):

- claim: the answer reports an action, and the turn made no event. A false claim.
- request: the customer asked for an action, and the turn made no event. Asked, not done.

The host runs them as a hook (host.py): a check that fails sends the answer back to
the model once, with its correction. If a claim fails again, the customer does not read
it: the shop's own words take its place, written by code from the record (host.py). An
open request goes out as it is, because a question says nothing false.

The checks hold no word list. The words of one business, and what its checks say back,
are in its own file: pizza/words.py for the pizza shop. Another business writes its own
and keeps the checks. To add a check, add one Check to that file's CHECKS; name the claim
check "claim", which is the one that CATCH=claim keeps.

One definition, three readers: the host runs the checks while the chat runs (host.py),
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


@dataclass(frozen=True)
class Check:
    """One rule of the hook: when it fails, what the model and the customer read."""

    name: str
    fails: Callable[[str, str, list[str]], bool]  # (customer's message, answer, events)
    # What the host tells the model, once a turn. It goes on a copy of the history, like
    # the cue in host.py: the next request carries it, the conversation does not keep it.
    correction: str
    host: str  # what make chat shows when the check sends an answer back
    # What the customer reads under the answer if the check fails again, with CATCH=note;
    # empty: nothing, and the shop's words never take the answer's place either.
    note: str = ""


def host_options(catch: str, checks: tuple[Check, ...]) -> tuple[tuple[Check, ...], bool]:
    """The host's checks from CATCH, as make chat and make measure take it, and whether the
    shop's code confirms each change (host.py). CATCH is on (all checks, and the shop
    confirms), claim (the same with the claim check only), note (all checks, and a claim that
    stays goes out with a note under it) or off (no checks, and the model speaks alone)."""
    claim = tuple(c for c in checks if c.name == "claim")
    chosen = {"on": checks, "claim": claim, "note": checks, "off": ()}
    if catch not in chosen:
        raise ValueError(f"CATCH is on, claim, note or off, not {catch!r}.")
    return chosen[catch], catch in ("on", "claim")
