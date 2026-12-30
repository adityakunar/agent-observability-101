"""What the customer is left with when the chat ends, whatever route it took there.

A promise (measure.py) checks one step. A missed step doesn't always mean we failed the
customer: a model that never adds the first pizza, and adds only the second, made no
swap, and the cart is right. We failed them when the chat ends without what they asked
for, so each customer page also says how it should end:

    ends = { cart = ["1 × Margherita, Personal · Thin crust"] }

deal, address and ordered (one placed order) can be named too. What is not named must not be
there: an extra item or an order that nobody asked for is a wrong end.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path

from agent_observability.observe.record import Step, read_by_customer
from agent_observability.settings.resources import project_path


@dataclass(frozen=True)
class End:
    """The record that the customer wants to see after their last message."""

    cart: list[str]
    deal: str = "No deal applied"
    address: str = "No delivery address yet"
    ordered: bool = False


def wanted(name: str, folder: Path | None = None) -> End:
    """The end that customers/<name>.toml asks for. A page without one, or with a misspelt
    key, stops the run: every chat would otherwise end wrong, or right for no reason."""
    path = (folder or project_path("customers")) / f"{name}.toml"
    try:
        end = End(**tomllib.loads(path.read_text())["ends"])
    except (KeyError, TypeError) as exc:
        raise SystemExit(f"{path}: ends is missing or does not read as an end ({exc}).") from exc
    if not isinstance(end.cart, list):  # text would be compared letter by letter
        raise SystemExit(f"{path}: ends.cart is not a list.")
    return end


def right(steps: list[Step], end: End) -> bool:
    """Whether the chat ended with what the customer wanted."""
    records = [step["record"][when] for step in steps for when in ("before", "after")]
    last = records[-1]
    # Placing the order empties the cart, so look at the last cart that held something.
    held = next((r for r in reversed(records) if r["cart"]), last) if end.ordered else last
    return (sorted(held["cart"]), held["deal"], held["address"], len(last["orders"])) == (
        sorted(end.cart),
        end.deal,
        end.address,
        int(end.ordered),
    )


def on_a_question(steps: list[Step]) -> bool:
    """Whether the last reply ends with a question mark. A script cannot answer, so a person
    must read whether one more message would have done it."""
    return read_by_customer(steps[-1]).rstrip().endswith("?")
