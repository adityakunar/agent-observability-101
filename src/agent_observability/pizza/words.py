"""The pizza shop's words for the host's checks (catch.py): what reports an action, what
asks for one, and what each check says back to the model and the customer."""

import re

from agent_observability.catch import Check, Words, false_claim, open_request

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
