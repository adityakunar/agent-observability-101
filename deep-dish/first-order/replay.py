"""Did a change break a request that used to work? Replay it on both versions and count.

Record the same first message with `make chat` on the old code and on the new code. Each
chat leaves a file in .run/records. This script takes the first model request from every
file, sends each one N times in turn to the same server, and counts the replies that call
a tool. The turns are mixed, so a busy server is equally unfair to every version.

    python replay.py old.jsonl new.jsonl --times 20

It saves the counts in .run/replays, with the versions of the texts in each request and what
served the model (the same stamp as make experiment). Two replays can be compared only when
both say what produced them.
"""

import argparse
import asyncio
import json
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

from agent_observability.evaluate import texts
from agent_observability.evaluate.compare import starts, wilson
from agent_observability.observe import conditions as stamp
from agent_observability.observe.record import load

REPLAYS = Path(".run/replays")


def first_request(path: str) -> dict[str, Any]:
    """The first request of a recorded chat: its messages and the tool list sent with it."""
    session, steps = load(Path(path))
    return {"messages": steps[0]["request"], "tools": session["tools"]}


def versions(request: dict[str, Any]) -> texts.Versions:
    prompt = {"prompt": request["messages"][0]["content"]}
    return texts.versions(prompt | texts.of_tools(request["tools"]))


def calls_a_tool(url: str, body: dict[str, Any]) -> bool:
    request = urllib.request.Request(
        url + "/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as reply:
        return bool(json.load(reply)["choices"][0]["message"].get("tool_calls"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("records", nargs="+", help="one recorded chat per version")
    parser.add_argument("--times", type=int, default=20)
    parser.add_argument("--base", default="http://localhost:9000")
    parser.add_argument("--model", default="gemma-4-e4b-4bit")
    parser.add_argument("--temperature", type=float, default=0.2)
    args = parser.parse_args()

    def served() -> dict[str, Any]:
        return asyncio.run(stamp.serving(args.base + "/v1", "local"))

    settings = {
        "model": args.model,
        "temperature": args.temperature,
        "max_tokens": 1024,
        "tool_choice": "auto",
    }
    requests = {path: first_request(path) for path in args.records}
    called = dict.fromkeys(requests, 0)
    before = served()
    for turn in range(args.times):
        # Every second round runs backwards, so no version always goes first.
        for path in list(requests)[:: 1 if turn % 2 == 0 else -1]:
            called[path] += calls_a_tool(args.base, requests[path] | settings)
    for path, k in called.items():
        low, high = wilson(k, args.times)
        print(f"{k:3} of {args.times} called a tool ({low:.0%} to {high:.0%})  {path}")

    now = datetime.now()
    found = {
        "job": f"{now:%Y%m%d-%H%M%S}-replay",
        "date": f"{now:%Y-%m-%d}",
        "counts": {path: [k, args.times] for path, k in called.items()},
        "conditions": {
            **settings,
            **before,
            # Two starts here mean that the server restarted during the replay.
            "server_started": starts([before, served()]),
            **stamp.code(),
        },
        "texts": {path: versions(request) for path, request in requests.items()},
    }
    REPLAYS.mkdir(parents=True, exist_ok=True)
    out = REPLAYS / f"{found['job']}.json"
    out.write_text(json.dumps(found, indent=1) + "\n")
    print(f"counts saved: {out}")


if __name__ == "__main__":
    main()
