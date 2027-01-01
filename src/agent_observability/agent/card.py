"""The order card (CONSENT=card): the customer approves the order itself, not a sentence.

The shop draws the card from the real cart (pizza/tools/orders.py) and sends it to the
host as an MCP elicitation. The host shows it and returns the answer. The model writes
no word of the card. When the customer does not accept it, the shop answers and the turn
ends: the order is the customer's again, and the model has nothing to add.
"""

from collections.abc import Awaitable, Callable
from typing import Any, Literal

from fastmcp.client.elicitation import ElicitResult

Answer = Literal["accept", "decline", "cancel"]
NOT_PLACED = "Your order is not placed. What would you like to change?"


class CardDesk:
    """The host's side of the card. Give show to the MCP client as its elicitation handler."""

    def __init__(self, ask: Callable[[str], Awaitable[Answer]]) -> None:
        self.ask = ask  # shows the card to the customer and waits for their answer
        self.refused = False  # the customer did not accept a card in this turn
        self.last: dict[str, str] | None = None  # the card of the current tool call

    async def show(self, message: str, *_: Any) -> ElicitResult[dict[str, Any]]:
        answer = await self.ask(message)
        self.refused = answer != "accept"
        self.last = {"text": message, "answer": answer}
        return ElicitResult(action=answer, content={} if answer == "accept" else None)

    def take(self) -> dict[str, dict[str, str]]:
        """What the record keeps of the card that the last tool call showed, if any."""
        card, self.last = self.last, None
        return {"card": card} if card else {}
