"""Which version of its texts a run gave the model: the prompt, and each tool's text.

A model reads all of them with every message, so a new sentence in one tool can break an
order that never uses that tool. A commit says that some code changed. It does not say
whether the model reads anything else now, or which text that is.

A version here is a fingerprint, the first 8 characters of the text's SHA-256. Nobody has
to raise it by hand: the same text gives the same version, and one changed letter another.

    recorded   the versions in a run's saved chats, so also for runs older than this file
    today      the versions that the code in this folder gives the model
    changed    the names of the texts that differ between the two

It covers what goes out with every request. Not in it: what a tool returns, the FAQ files,
and what the host itself says to the model now and then (the corrections in catch.py, the
wrap-up and the cue in host.py). For those there is the commit in the run's conditions.
"""

import asyncio
import hashlib
import json
from collections.abc import Iterable
from functools import cache
from pathlib import Path
from typing import Any, cast

from fastmcp import Client

from agent_observability.agent.host import Agent
from agent_observability.agent.model import Model
from agent_observability.observe.record import load
from agent_observability.pizza import server
from agent_observability.pizza.prompt import prompt

Versions = dict[str, str]  # a text's name and its fingerprint, tools in the order sent
# The order lock takes two lines out of the prompt, so it is a text of its own.
PROMPTS = {False: "prompt", True: "prompt with the order lock"}


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def of_tools(tools: list[dict[str, Any]]) -> Versions:
    """Each tool's name, description and arguments, as the host sends them."""
    return {t["function"]["name"]: fingerprint(json.dumps(t["function"])) for t in tools}


def recorded(chats: Iterable[tuple[Path, bool]]) -> Versions | None:
    """The versions in saved chats, each given with whether its order lock was on. None when
    the chats did not record their texts. A ValueError when two chats read different texts
    under one name: they have no one version."""
    found: Versions = {}
    for path, consent in chats:
        session, steps = load(path)
        request = next((s["request"] for s in steps if s.get("request")), None)
        if "tools" not in session:
            return None
        if not request:
            continue  # the model never answered, so it read nothing
        read = {PROMPTS[consent]: fingerprint(request[0]["content"]), **of_tools(session["tools"])}
        if mixed := [name for name in read if found.get(name, read[name]) != read[name]]:
            raise ValueError(f"not the same in every chat: {', '.join(mixed)}")
        found |= read
    return found or None


@cache
def today() -> Versions:
    """The versions that the code in this folder gives the model. No model needed: the host
    builds the tool list from the shop's server, as it does for a chat."""

    async def tools() -> list[dict[str, Any]]:
        async with Client(server.mcp) as client:
            agent = Agent(client, cast(Model, None), prompt(False))
            await agent.prepare()
            return agent.tools

    prompts = {name: fingerprint(prompt(consent)) for consent, name in PROMPTS.items()}
    return prompts | of_tools(asyncio.run(tools()))


def changed(then: Versions, now: Versions) -> list[str]:
    """The texts that differ, new and removed tools included. A prompt that the earlier run
    did not use says nothing about it, so it is left out. An edit to the lines that both
    prompts share is one change, named once."""
    names = [n for n in {**then, **now} if n in then or n not in PROMPTS.values()]
    differ = [n for n in names if then.get(n) != now.get(n)]
    if PROMPTS[False] in differ and PROMPTS[True] in differ:
        differ.remove(PROMPTS[True])
    # The same tools in another order are another text for the model.
    order = [[n for n in side if n not in PROMPTS.values()] for side in (then, now)]
    return differ or (["the order of the tools"] if order[0] != order[1] else [])
