"""Everything the model reads in one scripted chat, against a saved copy.

The model reads the prompt, the tools, and each result and refusal that comes back. A new
version of a package can change any of them while the other tests pass, and then the counts
in the chapters are of another input. So this test plays one chat through the real host,
tools and client, with a script in place of the model, and compares each request.

When it fails on a dependency update, the model would read something new: read the diff, and
run make promise-check OLD=main before merging. When you meant the change, save the new copy
and read its git diff:

    uv run --locked python tests/test_model_input.py
"""

import asyncio
import difflib
import json
import re
from pathlib import Path
from typing import Any

import httpx2 as httpx
from fastmcp import Client
from openai import AsyncOpenAI

from agent_observability.agent.host import Agent
from agent_observability.agent.model import APIModel
from agent_observability.pizza import server
from agent_observability.pizza.prompt import prompt

SAVED = Path(__file__).with_name("model_input.json")
CUSTOMER = (
    "A personal BBQ Chicken, thin crust. Then swap it for a Margherita.",
    "Two Cokes. No, one. To 1 Main Street.",
    "Yes, place the order.",
)
LINE = "the newest line in the cart"  # the script cannot know its ID
# One entry for each reply of the model: the tools it asks for, or its words. Refusals are in
# it on purpose: FastMCP and Pydantic write most of their text.
SCRIPT: list[str | list[tuple[str, dict[str, Any]]]] = [
    [("browse_menu", {}), ("browse_menu", {"category": "soup"})],
    [("faq_read", {"filename": "allergen_info.md"}), ("faq_read", {"filename": "nope.md"})],
    [("customize_and_add", {"pizza_id": "bbq_chicken", "size": "personal", "crust": "thin"})],
    [
        ("customize_and_add", {"pizza_id": "bbq_chicken", "size": "huge", "crust": "thin"}),
        ("customize_and_add", {"pizza_id": "bbq_chicken"}),
        ("add_extra", {"item_id": "coke", "quantity": 0}),
    ],
    [("change_pizza", {"line_id": LINE, "pizza_id": "margherita"})],
    "Your cart has a Margherita.",
    [
        ("add_extra", {"item_id": "coke", "quantity": 2}),
        ("apply_deal", {"deal_id": "none"}),
        ("view_cart", {}),
    ],
    [("set_cart_item_quantity", {"line_id": LINE, "quantity": 1}), ("confirm_order", {})],
    [("set_delivery_address", {"address": "1 Main Street"}), ("not_a_tool", {})],
    "Shall I place the order?",
    [("confirm_order", {})],
    "Your order is placed.",
]


async def play() -> list[dict[str, Any]]:
    """The body of every request the host sends in the chat."""
    sent: list[dict[str, Any]] = []
    replies = iter(SCRIPT)

    def respond(request: httpx.Request) -> httpx.Response:
        if request.method == "GET":  # the host asks a local server for its memory use
            return httpx.Response(404)
        sent.append(json.loads(request.content))
        reply = next(replies)
        if isinstance(reply, str):
            return stream({"content": reply}, "stop")
        calls = []
        for index, (name, arguments) in enumerate(reply):
            if arguments.get("line_id") == LINE:
                results = " ".join(
                    m["content"] for m in sent[-1]["messages"] if m["role"] == "tool"
                )
                arguments = arguments | {"line_id": re.findall(r'"line_id": "(\w+)"', results)[-1]}
            function = {"name": name, "arguments": json.dumps(arguments)}
            call_id = f"call-{len(sent)}-{index}"
            calls.append({"index": index, "id": call_id, "type": "function", "function": function})
        return stream({"tool_calls": calls}, "tool_calls")

    model = APIModel("http://localhost:9000/v1", "local-model")
    await model.client.close()
    model.client = AsyncOpenAI(
        base_url=model.base_url,
        api_key="not-needed",
        max_retries=0,
        http_client=httpx.AsyncClient(transport=httpx.MockTransport(respond)),
    )
    try:
        async with Client(server.mcp) as client:
            agent = Agent(client, model, prompt(False))
            agent.session_id = "0" * 32  # Pydantic quotes the end of it, which written() misses
            await agent.prepare()
            for says in CUSTOMER:
                await agent.send(says)
    finally:
        await model.client.close()
    assert next(replies, None) is None, "the chat ended before the script did"
    return sent


def stream(delta: dict[str, Any], finish_reason: str) -> httpx.Response:
    chunk = {"id": "reply", "object": "chat.completion.chunk", "created": 0, "model": "local-model"}
    choice = {"index": 0, "delta": delta, "finish_reason": finish_reason}
    body = f"data: {json.dumps(chunk | {'choices': [choice]})}\n\ndata: [DONE]\n\n"
    return httpx.Response(200, headers={"content-type": "text/event-stream"}, text=body)


def written(sent: list[dict[str, Any]]) -> str:
    """The requests as the saved copy holds them. Each one repeats the chat so far, so only
    what differs from the request before it is written: "keeps" counts the messages that are
    the same. The random IDs become id-1, id-2, in the order they appear."""
    out = []
    old: list[dict[str, Any]] = []
    before: dict[str, Any] = {}
    for request in sent:
        new = request["messages"]
        pairs = zip(old, new, strict=False)
        keeps = next((i for i, (a, b) in enumerate(pairs) if a != b), min(len(old), len(new)))
        settings = {name: value for name, value in request.items() if name != "messages"}
        changed = settings if settings != before else {}
        out.append(changed | {"keeps": keeps, "messages": new[keeps:]})
        old, before = new, settings
    ids: dict[str, str] = {}
    return re.sub(
        r"\b[0-9a-f]{8}-?(?:[0-9a-f]{4}-?){3}[0-9a-f]{12}\b",
        lambda m: ids.setdefault(m[0], f"id-{len(ids) + 1}"),
        json.dumps(out, indent=1, ensure_ascii=False) + "\n",
    )


async def test_the_model_reads_what_it_read_before() -> None:
    saved, now = SAVED.read_text(encoding="utf-8"), written(await play())
    differ = list(difflib.unified_diff(saved.split("\n"), now.split("\n"), n=0, lineterm=""))[2:]
    assert not differ, "\n".join(
        ["the model reads something else now; the top of this file says what to do", *differ]
    )


if __name__ == "__main__":
    SAVED.write_text(written(asyncio.run(play())), encoding="utf-8")
