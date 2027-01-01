"""Lantern Pizza orders business actions."""

import json
from typing import Any

from fastmcp import Context, FastMCP
from mcp_types import (
    ClientCapabilities,
    ElicitationCapability,
    ElicitRequest,
    ElicitRequestFormParams,
    InputRequiredResult,
)
from mcp_types.version import MODERN_PROTOCOL_VERSIONS

from agent_observability.pizza import state
from agent_observability.pizza.domain import Cart, Order
from agent_observability.pizza.menu_data import DEALS_BY_ID
from agent_observability.pizza.operator.lines import item_lines

mcp = FastMCP("Lantern Pizza Orders")


def order_card(cart: Cart) -> str:
    """The order as the customer approves it, drawn from the cart. It names no allergens:
    the menu and the allergen page do not agree on them yet."""
    lines = []
    for line in item_lines(cart):
        variant = f", {line['variant']}" if line["variant"] else ""
        lines.append(f"{line['title']}{variant}  {line['line_total']}")
    if cart.applied_deal_id:
        deal = DEALS_BY_ID[cart.applied_deal_id].name
        lines.append(f"{deal}  −€{cart.deal_discount:.2f}")
    lines.append(f"Deliver to: {cart.delivery_address}")
    total = cart.total + state.DELIVERY_FEE
    lines.append(f"Delivery €{state.DELIVERY_FEE:.2f}, total €{total:.2f}")
    return "\n  ".join(["Place this order?", *lines])


def can_show_card(ctx: Context) -> bool:
    """Whether the client can put a card in front of the customer during a tool call."""
    request = ctx.request_context
    return (
        request is not None
        and request.protocol_version in MODERN_PROTOCOL_VERSIONS
        and ctx.session.check_client_capability(
            ClientCapabilities(elicitation=ElicitationCapability())
        )
    )


@mcp.tool()
def confirm_order(
    ctx: Context, session_id: str, customer_said_yes: bool = False
) -> dict[str, Any] | InputRequiredResult:
    """Place the mock order after customer approval. Requires a non-empty cart, a saved delivery address and the customer's yes."""
    cart = state.get_cart(session_id)

    if not cart.items:
        raise ValueError("Cannot confirm an empty cart. Add items first.")
    if not cart.delivery_address:
        raise ValueError(
            "A delivery address is required. Ask the customer, then call set_delivery_address."
        )
    # The host passes the yes, like the session ID: it reads the customer's last message,
    # so the model cannot approve an order on the customer's behalf. The server trusts its
    # host for both, as it does today for the session ID.
    # With no yes from the host, the shop asks the customer itself: it returns the card, and
    # the client calls again with the answer. The yes holds only for the cart on the card.
    shown = json.dumps(state.cart_to_dict(cart), sort_keys=True)
    answer = (ctx.input_responses or {}).get("card")
    if answer is not None:
        if getattr(answer, "action", None) != "accept":
            raise ValueError(
                "The customer saw the order card and did not place the order. Ask what to change."
            )
        if ctx.request_state != shown:
            raise ValueError(
                "The cart changed after the customer saw the order card. Nothing was placed."
            )
        customer_said_yes = True
    if not customer_said_yes and can_show_card(ctx):
        card = ElicitRequestFormParams(
            message=order_card(cart), requested_schema={"type": "object", "properties": {}}
        )
        return InputRequiredResult(
            input_requests={"card": ElicitRequest(params=card)}, request_state=shown
        )
    if not customer_said_yes:
        raise ValueError(
            "The customer's last message did not approve this order. Show the cart and the"
            " delivery quote, and ask whether to place the order."
        )

    order = Order(session_id=session_id, cart=cart, delivery_fee=state.DELIVERY_FEE)
    state.orders[str(order.order_id)] = order
    # The cart is now an order. The next message of this chat starts a new cart.
    state.sessions.pop(session_id, None)

    return {
        "order_id": str(order.order_id),
        "status": "confirmed",
        "items": len(cart.items),
        "subtotal": cart.subtotal,
        "deal_discount": cart.deal_discount,
        "total": cart.total,
        "delivery_fee": order.delivery_fee,
        "grand_total": order.grand_total,
        "delivery_address": cart.delivery_address,
        "estimated_minutes": state.DELIVERY_MINUTES,
        "currency": state.CURRENCY,
        "message": (
            f"Order confirmed! Your pizza will arrive in {state.DELIVERY_MINUTES} minutes. "
            f"Total: €{order.grand_total:.2f}."
        ),
    }
