"""Wire the configured model, MCP client and terminal into one conversation.

python -m agent_observability.agent.chat [CATCH] [RECEIPT] [CONSENT]
    CATCH: the host's checks, on (default), claim or off; RECEIPT: on or off (default);
    CONSENT: the order lock, on or off (default)
"""

import asyncio
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import httpx2 as httpx
from fastmcp import Client

from agent_observability.agent.catch import Check, host_options
from agent_observability.agent.host import Agent, consent_option
from agent_observability.agent.model import APIModel
from agent_observability.agent.terminal import Console
from agent_observability.observe.record import Recorder
from agent_observability.pizza.prompt import prompt
from agent_observability.pizza.words import CHECKS, facts, said_yes
from agent_observability.settings.config import describe_model, llm_api_key, settings
from agent_observability.settings.keys import KeyExpiredError, KeyMissingError
from agent_observability.settings.netpolicy import EgressDeniedError


async def desk_snapshot() -> dict[str, Any]:
    """Read the business records from the server's own view, not from the model."""
    async with httpx.AsyncClient() as http:
        data: dict[str, Any] = (await http.get("http://localhost:8000/desk/snapshot")).json()
        return data


async def run(checks: tuple[Check, ...], receipt: bool, consent: bool) -> None:
    # One record for each chat. .run/ is not in Git: a record holds the full conversation.
    record = Path(".run/records") / f"{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    model = APIModel(
        settings.llm_base_url,
        settings.llm_model,
        api_key=llm_api_key(),
        temperature=settings.llm_temperature,
    )
    try:
        async with Client("http://localhost:8000/mcp") as client:
            agent = Agent(
                client,
                model,
                prompt(consent),
                max_tool_iterations=settings.max_tool_iterations,
                max_tool_calls=settings.max_tool_calls,
                recorder=Recorder(record, desk_snapshot),
                checks=checks,
                receipt=receipt,
                consent=said_yes if consent else None,
                facts=facts,
            )
            await agent.prepare()
            print(describe_model())
            print("Lantern Pizza — /quit to leave. Delivery desk: http://localhost:8000")
            print(f"record: {record} (read it with make inspect)")
            while True:
                try:
                    text = await asyncio.to_thread(input, "you> ")
                except EOFError:
                    return
                if text.strip() == "/quit":
                    return
                if not text.strip():
                    continue
                console = Console()
                model.on_metrics = console.metrics
                turn = await agent.send(
                    text, on_text=console.text, on_tool=console.tool, on_host=console.host
                )
                console.finish(turn)
    finally:
        await model.client.close()


def main() -> None:
    args = sys.argv[1:] + ["on", "off", "off"][len(sys.argv[1:]) :]
    try:
        checks, receipt = host_options(args[0], args[1], CHECKS)
        consent = consent_option(args[2])
    except (ValueError, TypeError) as exc:
        raise SystemExit(f"{exc}\n{__doc__}") from exc
    try:
        asyncio.run(run(checks, receipt, consent))
    except KeyboardInterrupt:
        print("\nGoodbye.")
    except (KeyExpiredError, KeyMissingError, EgressDeniedError) as exc:
        print(f"Cannot start chat: {exc}")
        raise SystemExit(1) from exc
    except (RuntimeError, ConnectionError, OSError) as exc:
        print(
            f"Cannot complete chat: {exc}\n"
            f"Is make server running? Does the model endpoint answer? ({describe_model()})"
        )
        raise SystemExit(1) from exc


if __name__ == "__main__":
    main()
