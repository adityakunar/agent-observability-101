"""See the text the model reads for a recorded request, and what the prefix cache keeps of it.

    # The text of one request, coloured by source, with tokens per source. Needs the server's
    # chat template and the model's tokenizer; uv adds jinja2 and tokenizers for this one run.
    uv run --no-project --with jinja2 --with tokenizers python deep-dish/what-the-model-reads/reads.py show RECORD

    # The same count over every request of many records, and what each request shares with
    # the one before it: the tables "Where the tokens go" and "What the cache keeps".
    uv run --no-project --with jinja2 --with tokenizers python deep-dish/what-the-model-reads/reads.py count RECORD [RECORD ...]

    # Send each request of one or more records again, in four layouts, and count what the
    # server's prefix cache served. Needs `make model`; only the standard library.
    uv run --no-project python deep-dish/what-the-model-reads/reads.py cache RECORD [RECORD ...] --runs 3

RECORD is a chat record (.run/records/*.jsonl, or a chat in a `make measure` run).
"""

from __future__ import annotations  # the type hints below on the Python 3.9 that macOS ships

import argparse
import glob
import json
import os
import re
import statistics
import time
import urllib.request
import uuid
from datetime import datetime, timedelta
from pathlib import Path

# Where the files are when rapid-mlx and the model were installed for this user. With the
# second macOS user of SECURITY.md, give the paths in /Users/ai-playground instead.
TEMPLATE = "~/.local/share/uv/tools/rapid-mlx/lib/python3.*/site-packages/rapid_mlx/templates/gemma4_compact.jinja"
TOKENIZER = (
    "~/.cache/huggingface/hub/models--mlx-community--gemma-4-e4b-it-4bit/snapshots/*/tokenizer.json"
)

# Tool results, by what they carry. A tool not listed here counts as "other results".
RESULTS = {
    "browse_menu": "menu results",
    "faq_read": "FAQ results",
    "set_delivery_address": "address and order results",
    "confirm_order": "address and order results",
    **dict.fromkeys(
        [
            "customize_and_add",
            "add_extra",
            "change_pizza",
            "apply_deal",
            "view_cart",
            "set_cart_item_quantity",
        ],
        "cart results",
    ),
}
COLOUR = {
    "template markers": 90,
    "system prompt": 34,
    "tool schemas": 35,
    "customer": 32,
    "model text": 33,
    "model tool calls": 33,
    "host additions": 31,
    "cart results": 36,
    "menu results": 94,
}
OTHER = 37  # sources without a colour of their own


def find(pattern: str) -> str:
    found = sorted(glob.glob(os.path.expanduser(pattern)))
    if not found:
        raise SystemExit(f"Not found: {pattern}. Give the path with --template or --tokenizer.")
    return found[-1]


def load(record: str) -> tuple[list[dict], list[dict]]:
    """The tool list of the chat and its steps, from one record."""
    lines = [json.loads(line) for line in Path(record).read_text().splitlines()]
    return lines[0]["tools"], [s for s in lines[1:] if s.get("request")]


def render(template: str, messages: list[dict], tools: list[dict] | None) -> str:
    """The text the server makes from the request: its own chat template, as rapid-mlx calls it."""
    from jinja2.sandbox import ImmutableSandboxedEnvironment

    env = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True)
    env.globals["raise_exception"] = lambda message: (_ for _ in ()).throw(ValueError(message))
    messages = json.loads(json.dumps(messages))
    for message in messages:  # the server reads tool-call arguments as JSON before templating
        for call in message.get("tool_calls") or []:
            call["function"]["arguments"] = json.loads(call["function"]["arguments"])
    return env.from_string(template).render(
        messages=messages, tools=tools or None, add_generation_prompt=True, bos_token="<bos>"
    )


# The parts of Gemma 4's text format: a tool declaration, a tool call, a tool result, the start
# and end of a turn. Everything between them is the text of the current turn.
PART = re.compile(
    r"(?P<schema><\|tool>.*?<tool\|>)|(?P<call><\|tool_call>.*?<tool_call\|>)"
    r"|(?P<result><\|tool_response>response:(?P<tool>\w+)\{.*?<tool_response\|>)"
    r"|<\|turn>(?P<role>system|user|model)\n|<turn\|>\n?|<bos>",
    re.S,
)


def label(text: str) -> list[tuple[int, int, str]]:
    """Cut the text into (start, end, source), covering all of it."""
    spans, role, position = [], "", 0

    def words(start: int, end: int) -> None:
        if start >= end:
            return
        if role == "system":
            spans.append((start, end, "system prompt"))
        elif role == "user":  # the host's check notes go in as user messages
            host = text.startswith("Shop check:", start)
            spans.append((start, end, "host additions" if host else "customer"))
        else:  # the host adds the shop receipt to the model's answer
            cut = text.find("Shop receipt:", start, end)
            cut = end if cut < 0 else cut
            spans.extend(
                s for s in [(start, cut, "model text"), (cut, end, "host additions")] if s[0] < s[1]
            )

    for match in PART.finditer(text):
        words(position, match.start())
        if match["schema"]:
            source = "tool schemas"
        elif match["call"]:
            source = "model tool calls"
        elif match["result"]:
            source = RESULTS.get(match["tool"], "other results")
        else:
            source, role = "template markers", match["role"] or role
        spans.append((match.start(), match.end(), source))
        position = match.end()
    words(position, len(text))
    return spans


def reader(args: argparse.Namespace):
    """Render a recorded step to text, and cut text into tokens (their character offsets)."""
    from tokenizers import Tokenizer

    template = Path(args.template or find(TEMPLATE)).read_text()
    tokenizer = Tokenizer.from_file(args.tokenizer or find(TOKENIZER))

    def text(tools: list[dict], step: dict) -> str:
        return render(template, step["request"], tools if step.get("with_tools", True) else None)

    def tokens(text: str) -> list[tuple[int, int]]:
        return tokenizer.encode(text, add_special_tokens=False).offsets

    return text, tokens


def by_source(text: str, offsets: list[tuple[int, int]]) -> dict[str, int]:
    """Tokens per source. A token belongs to the part it starts in."""
    spans, counts = label(text), {}
    for start, _ in offsets:
        source = next(s for a, b, s in spans if a <= start < b)
        counts[source] = counts.get(source, 0) + 1
    return counts


# The 32 hex digits of a session or line ID, as the cart results carry them.
HEX_ID = re.compile(r"(?:session_id|line_id)\W+([0-9a-f]{32})")


def id_tokens(text: str, offsets: list[tuple[int, int]]) -> int:
    """Tokens that are ID digits inside cart results."""
    carts = [(a, b) for a, b, s in label(text) if s == "cart results"]
    ids = [m.span(1) for m in HEX_ID.finditer(text) if any(a <= m.start() < b for a, b in carts)]
    return sum(1 for start, _ in offsets if any(a <= start < b for a, b in ids))


def table(counts: dict[str, int]) -> None:
    total = sum(counts.values())
    for source, n in sorted(counts.items(), key=lambda item: -item[1]):
        print(
            f"  \033[{COLOUR.get(source, OTHER)}m{source:26}\033[0m {n:9,} {100 * n / total:5.1f}%"
        )


def show(args: argparse.Namespace) -> None:
    text_of, tokens = reader(args)
    tools, steps = load(args.record)
    text = text_of(tools, steps[args.step])
    for start, end, source in label(text):
        print(f"\033[{COLOUR.get(source, OTHER)}m{text[start:end]}\033[0m", end="")
    counts = by_source(text, tokens(text))
    print(f"\n\n{sum(counts.values())} tokens (the server's own count was 3 to 7 higher)")
    table(counts)


def count(args: argparse.Namespace) -> None:
    """Tokens per source over all requests, and what each request kept of the one before it."""
    text_of, tokens = reader(args)
    totals: dict[str, int] = {}
    ids = 0
    pairs: dict[str, list[float]] = {}
    for record in args.records:
        tools, steps = load(record)
        before, before_offsets = None, []
        for step in steps:
            text = text_of(tools, step)
            offsets = tokens(text)
            for source, n in by_source(text, offsets).items():
                totals[source] = totals.get(source, 0) + n
            ids += id_tokens(text, offsets)
            if before is not None:
                # The cache keeps the text up to the first character that differs. What the
                # last request read past that point is thrown away, and read again if it returns.
                same = min(len(before), len(text))
                kept = next((i for i in range(same) if before[i] != text[i]), same)
                lost = sum(1 for _, end in before_offsets if end > kept) / len(before_offsets)
                kind = (
                    "only added to the end"
                    if kept == len(before)
                    else "the wrap-up: tools removed"
                    if not step.get("with_tools", True)
                    else "dropped or reshaped something sent"
                )
                pairs.setdefault(kind, []).append(lost)
            before, before_offsets = text, offsets
    print(f"{sum(totals.values()):,} tokens in all")
    table(totals)
    cart = totals.get("cart results", 0)
    print(f"  of the cart results, ID digits: {ids:,} tokens, {100 * ids / max(cart, 1):.1f}%")
    print(f"\n{sum(len(v) for v in pairs.values()):,} requests after the first of their chat")
    for kind, lost in pairs.items():
        print(
            f"  {kind:34} {len(lost):6,}  of the last request's tokens, cache lost"
            f" {100 * min(lost):.1f}% to {100 * max(lost):.1f}%"
        )


# Four places for the facts that change during a chat. Only the first is the host's own.
LAYOUTS = {
    "as-recorded": "system prompt and tools fixed; the chat only grows",
    "tools-by-step": "confirm_order offered only after an address is saved",
    "cart-on-top": "the cart written at the end of the system prompt",
    "clock-on-top": "the time written at the end of the system prompt",
}


def layout(name: str, tag: str, step: dict, tools: list[dict], clock: datetime):
    """The request this layout would have sent for this recorded step."""
    messages = json.loads(json.dumps(step["request"]))
    # A tag of its own for each run, at the very start: no run reuses another run's cache.
    messages[0]["content"] = f"Session {tag}.\n{messages[0]['content']}"
    before = step["record"]["before"]
    if name == "cart-on-top":
        cart = "; ".join(before["cart"]) or "empty"
        messages[0]["content"] += f"\nCurrent cart: {cart}. Total {before['total']}."
    if name == "clock-on-top":
        messages[0]["content"] += f"\nCurrent time: {clock:%H:%M:%S}."
    offered = tools if step.get("with_tools", True) else None
    if offered and name == "tools-by-step" and before["address"].startswith("No delivery"):
        offered = [t for t in offered if t["function"]["name"] != "confirm_order"]
    return messages, offered


def ask(base: str, model: str, messages: list[dict], tools: list[dict] | None) -> dict:
    """One request with max_tokens=1: the time is the prompt read plus one token."""
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": 1,
        "temperature": 0,
        "stream": True,
        "stream_options": {"include_usage": True},
    }
    if tools:
        body.update(tools=tools, tool_choice="auto")
    request = urllib.request.Request(
        f"{base}/v1/chat/completions",
        json.dumps(body).encode(),
        {"Content-Type": "application/json"},
    )
    start, usage = time.perf_counter(), {}
    with urllib.request.urlopen(request, timeout=600) as response:
        for line in response:
            line = line.decode().strip()
            if line.startswith("data: {"):
                usage = json.loads(line[6:]).get("usage") or usage
    return {
        "prompt": usage["prompt_tokens"],
        "cached": (usage.get("prompt_tokens_details") or {}).get("cached_tokens") or 0,
        "seconds": time.perf_counter() - start,
    }


def cache(args: argparse.Namespace) -> None:
    # The conditions of this run, so a table made from it says what it was measured on.
    with urllib.request.urlopen(f"{args.base}/v1/models", timeout=10) as response:
        served = [m["id"] for m in json.load(response)["data"]]
    print(
        f"{datetime.now():%Y-%m-%d %H:%M}  served: {', '.join(served)}  records: {len(args.records)}"
    )
    rows = []
    for run in range(1, args.runs + 1):
        for name in LAYOUTS:
            tag, prompt, cached, seconds = uuid.uuid4().hex[:8], 0, 0, 0.0
            for record in args.records:
                tools, steps = load(record)
                clock = datetime(2026, 12, 1, 18)
                for step in steps:
                    clock += timedelta(seconds=7)  # a few seconds between requests
                    result = ask(args.base, args.model, *layout(name, tag, step, tools, clock))
                    prompt, cached = prompt + result["prompt"], cached + result["cached"]
                    seconds += result["seconds"]
            rows.append((name, run, 100 * cached / prompt, seconds, prompt - cached))
            print(
                f"run {run}  {name:14} cached {100 * cached / prompt:5.1f}%  {seconds:6.1f} s",
                flush=True,
            )
    print()
    medians = []  # (tokens read again, seconds) per layout, for the line below
    for name, what in LAYOUTS.items():
        share = [r[2] for r in rows if r[0] == name]
        secs = [r[3] for r in rows if r[0] == name]
        again = statistics.median(r[4] for r in rows if r[0] == name)
        medians.append((again, statistics.median(secs)))
        print(
            f"{name:14} cached {statistics.median(share):5.1f}%  read again {again:8,.0f} tok"
            f"  median {statistics.median(secs):6.1f} s (runs {min(secs):.1f}-{max(secs):.1f})  {what}"
        )
    # A straight line through the layouts: a fixed part that no layout changes, plus a time
    # per token read again. The fixed part is the line at zero tokens read again, an
    # estimate below the smallest point. Fitted to the medians, then to each run alone.
    requests = sum(len(load(record)[1]) for record in args.records)
    fixed, rate = fit(medians)
    print(
        f"\nfit, medians: time = {fixed:.1f} s + tokens read again / {rate:,.0f} per s"
        f"  ({fixed / requests:.2f} s per request)"
    )
    runs = [fit([(r[4], r[3]) for r in rows if r[1] == run]) for run in range(1, args.runs + 1)]
    print(
        f"fit, each run: {min(f for f, _ in runs):.1f} to {max(f for f, _ in runs):.1f} s"
        f" + tokens read again / {min(r for _, r in runs):,.0f} to {max(r for _, r in runs):,.0f} per s"
    )

    # A test the line was not fitted to: predict each layout from the other three.
    misses = []
    for i, (x, y) in enumerate(medians):
        f, r = fit(medians[:i] + medians[i + 1 :])
        misses.append(abs(f + x / r - y))
    print(f"each layout from the other three: off by at most {max(misses):.1f} s")


def fit(points: list[tuple[float, float]]) -> tuple[float, float]:
    """Least squares by hand (statistics.linear_regression needs Python 3.10): the time at
    zero tokens read again, and the tokens read again per second."""
    mx = statistics.mean(x for x, _ in points)
    my = statistics.mean(y for _, y in points)
    slope = sum((x - mx) * (y - my) for x, y in points) / sum((x - mx) ** 2 for x, _ in points)
    return my - slope * mx, 1 / slope


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    one = sub.add_parser("show", help="the text of one request, coloured by source")
    one.add_argument("record")
    one.add_argument("--step", type=int, default=-1, help="which request: 0 is the first")
    all_ = sub.add_parser("count", help="tokens per source, and what the cache keeps")
    all_.add_argument("records", nargs="+")
    for mode in (one, all_):  # both read the text, so both need the template and tokenizer
        mode.add_argument("--template", help=f"default: {TEMPLATE}")
        mode.add_argument("--tokenizer", help=f"default: {TOKENIZER}")
    many = sub.add_parser("cache", help="replay records in four layouts and count the cache")
    many.add_argument("records", nargs="+")
    many.add_argument("--runs", type=int, default=3)
    many.add_argument("--base", default="http://localhost:9000")
    many.add_argument("--model", default="gemma-4-e4b-4bit")
    args = parser.parse_args()
    {"show": show, "count": count, "cache": cache}[args.command](args)


if __name__ == "__main__":
    main()
