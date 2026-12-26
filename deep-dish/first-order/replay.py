"""Did a change break a request that used to work? Replay it on both versions and count.

Record the same first message with `make chat` on the old code and on the new code. Each
chat leaves a file in .run/records. This script takes the first model request from every
file, sends each one N times in turn to the same server, and counts the replies that call
a tool. The turns are mixed, so a busy server is equally unfair to every version.

    python replay.py old.jsonl new.jsonl --times 20
"""

import argparse
import json
import math
import urllib.request


def first_request(path: str) -> dict:
    """The first request of a recorded chat: its messages and the tool list sent with it."""
    with open(path) as file:
        lines = [json.loads(line) for line in file]
    session = next(line for line in lines if line["kind"] == "session")
    step = next(line for line in lines if line["kind"] == "step")
    return {"messages": step["request"], "tools": session["tools"]}


def calls_a_tool(url: str, body: dict) -> bool:
    request = urllib.request.Request(
        url + "/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as reply:
        return bool(json.load(reply)["choices"][0]["message"].get("tool_calls"))


def interval(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """The 95% range of k out of n (Wilson): honest for small n, and at 0 or n of n."""
    p, scale = k / n, 1 + z * z / n
    centre = (p + z * z / (2 * n)) / scale
    spread = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / scale
    return max(0.0, centre - spread), min(1.0, centre + spread)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("records", nargs="+", help="one recorded chat per version")
    parser.add_argument("--times", type=int, default=20)
    parser.add_argument("--base", default="http://localhost:9000")
    parser.add_argument("--model", default="gemma-4-e4b-4bit")
    parser.add_argument("--temperature", type=float, default=0.2)
    args = parser.parse_args()

    settings = {
        "model": args.model,
        "temperature": args.temperature,
        "max_tokens": 1024,
        "tool_choice": "auto",
    }
    requests = {path: first_request(path) | settings for path in args.records}
    called = dict.fromkeys(requests, 0)
    for turn in range(args.times):
        # Every second round runs backwards, so no version always goes first.
        for path in list(requests)[:: 1 if turn % 2 == 0 else -1]:
            called[path] += calls_a_tool(args.base, requests[path])
    for path, k in called.items():
        low, high = interval(k, args.times)
        print(f"{k:3} of {args.times} called a tool ({low:.0%} to {high:.0%})  {path}")


if __name__ == "__main__":
    main()
