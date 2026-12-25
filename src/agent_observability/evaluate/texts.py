"""Which version of its texts a run gave the model: the prompt, and each tool's text.

A model reads all of them with every message, so a new sentence in one tool can break an
order that never uses that tool. A commit says that some code changed. It does not say
whether the model reads anything else now, or which text that is.

A version here is a fingerprint, the first 8 characters of the text's SHA-256. Nobody has
to raise it by hand: the same text gives the same version, and one changed letter another.

    read       the texts in a run's saved chats, so also for runs older than this file
    recorded   their versions
    today      the versions that the code in this folder gives the model
    changed    the names of the texts that differ between two of these
    diff       the lines that differ, for the prompt and each tool

It covers what the host sends with every request, taken before the model server's chat
template lays it out for the model. A template that comes with a new server version does not
show here; the server's version in the run's conditions does. Also not in it: what a tool
returns, the FAQ files, and what the host itself says to the model now and then (the
corrections in catch.py, the wrap-up and the cue in host.py). For those there is the commit
in the run's conditions.
"""

import asyncio
import difflib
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

Texts = dict[str, str]  # a text's name and the text, tools in the order sent
Versions = dict[str, str]  # a text's name and its fingerprint, tools in the order sent
# The order lock takes two lines out of the prompt, so it is a text of its own.
PROMPTS = {False: "prompt", True: "prompt with the order lock"}
ORDER = "the order of the tools"


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:8]


def versions(of: Texts) -> Versions:
    return {name: fingerprint(text) for name, text in of.items()}


def of_tools(tools: list[dict[str, Any]]) -> Texts:
    """Each tool's name, description and arguments, as the host sends them."""
    return {t["function"]["name"]: json.dumps(t["function"]) for t in tools}


def read(chats: Iterable[tuple[Path, bool]]) -> Texts | None:
    """The texts in saved chats, each given with whether its order lock was on. None when
    the chats did not record their texts. A ValueError when two chats read different texts
    under one name: they have no one version."""
    found: Texts = {}
    for path, consent in chats:
        session, steps = load(path)
        request = next((s["request"] for s in steps if s.get("request")), None)
        if "tools" not in session:
            return None
        if not request:
            continue  # the model never answered, so it read nothing
        sent = {PROMPTS[consent]: request[0]["content"], **of_tools(session["tools"])}
        if mixed := [name for name in sent if found.get(name, sent[name]) != sent[name]]:
            raise ValueError(f"not the same in every chat: {', '.join(mixed)}")
        found |= sent
    return found or None


def recorded(chats: Iterable[tuple[Path, bool]]) -> Versions | None:
    """The versions of the texts in saved chats, or None (read)."""
    found = read(chats)
    return versions(found) if found else None


@cache
def today() -> Versions:
    """The versions that the code in this folder gives the model. No model needed: the host
    builds the tool list from the shop's server, as it does for a chat."""

    async def tools() -> list[dict[str, Any]]:
        async with Client(server.mcp) as client:
            agent = Agent(client, cast(Model, None), prompt(False))
            await agent.prepare()
            return agent.tools

    prompts = {name: prompt(consent) for consent, name in PROMPTS.items()}
    return versions(prompts | of_tools(asyncio.run(tools())))


def changed(then: dict[str, str], now: dict[str, str]) -> list[str]:
    """The texts that differ, new and removed tools included. A prompt that the earlier run
    did not use says nothing about it, so it is left out. An edit to the lines that both
    prompts share is one change, named once."""
    names = [n for n in {**then, **now} if n in then or n not in PROMPTS.values()]
    differ = [n for n in names if then.get(n) != now.get(n)]
    if PROMPTS[False] in differ and PROMPTS[True] in differ:
        differ.remove(PROMPTS[True])
    # The same tools in another order are another text for the model.
    order = [[n for n in side if n not in PROMPTS.values()] for side in (then, now)]
    return differ or ([ORDER] if order[0] != order[1] else [])


def lines(name: str, text: str) -> list[str]:
    """A text as lines to compare: a prompt as it is, a tool with one line per setting."""
    if name in PROMPTS.values():
        return text.split("\n")
    function = json.loads(text)
    out = [f"description: {line}" for line in function.pop("description", "").split("\n")]
    parameters = function.pop("parameters", {})
    settings = parameters.pop("properties", {})
    for part in (settings, parameters, function):
        out += [f"{key}: {json.dumps(value)}" for key, value in part.items()]
    return out


def side(texts: Texts, name: str) -> list[str]:
    """The lines of one changed text on one side of a diff. None when that side has no such text."""
    if name == ORDER:
        return [", ".join(n for n in texts if n not in PROMPTS.values())]
    if name in PROMPTS.values() and name not in texts:  # the order lock is on one side only
        name = next((n for n in PROMPTS.values() if n in texts), name)
    return lines(name, texts[name]) if name in texts else []


def diff(then: Texts, now: Texts) -> list[str]:
    """What changed in each text that differs: "-" for a line that went, "+" for one that came."""
    out = []
    for name in changed(then, now):
        before, after = side(then, name), side(now, name)
        out.append(name + (" (new)" if not before else " (removed)" if not after else ""))
        moves = difflib.ndiff(before, after)
        out += [f"  {line}" for line in moves if line[0] in "+-"]
    return out
