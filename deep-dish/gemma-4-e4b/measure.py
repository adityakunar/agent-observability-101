"""Time a local model the way the E4B deep-dish does, against a server you already started.

Start the server with the setting you want to test, then run this script. Restart the
server between settings and run each setting three times: a difference smaller than the
spread between runs is not real. Every timing run kept the cache off disk
(--disable-disk-caches, now the default), so the server never saved the test chats.

The two weight tables are read from the checkpoint's files, not measured here.

Each measured table on the page, as it was measured. All but the speed table ran on rapid-mlx
1.0.1. `make model` checks the version, so install 1.0.1 for those tables and pass
RAPID_MLX_VERSION=1.0.1; install 1.1.0 again (the version this repo pins) for the speed
table and everything else:

    uv tool install rapid-mlx==1.0.1

    # Memory path table, multimodal row (needs mlx-vlm installed, as it was for us)
    make model RAPID_MLX_VERSION=1.0.1 TEXT_ONLY= MLX_ARGS="--disable-prefix-cache"
    uv run python deep-dish/gemma-4-e4b/measure.py --tokens 28000
    # The cache_memory_gb readings at 3.5K and 14K, once each, same server
    uv run python deep-dish/gemma-4-e4b/measure.py --tokens 3500 14000

    # Memory path table, --text-only row; also the 2,048 (default) row of the prefill table
    make model RAPID_MLX_VERSION=1.0.1 MLX_ARGS="--disable-prefix-cache"
    uv run python deep-dish/gemma-4-e4b/measure.py --tokens 28000

    # The int8 KV cache run
    make model RAPID_MLX_VERSION=1.0.1 MLX_ARGS="--kv-cache-dtype int8 --disable-prefix-cache"
    uv run python deep-dish/gemma-4-e4b/measure.py --tokens 28000

    # Prefill table, one server per chunk size: 256, 512, 8192
    make model RAPID_MLX_VERSION=1.0.1 MLX_ARGS="--prefill-step-size 512 --disable-prefix-cache"
    uv run python deep-dish/gemma-4-e4b/measure.py --tokens 28000

    # Prefix cache table: cache off, then cache on (drop --disable-prefix-cache).
    # With the cache on, the 0.3 GB per turn is the rise in the memory line between turns.
    make model RAPID_MLX_VERSION=1.0.1 MLX_ARGS="--disable-prefix-cache"
    uv run python deep-dish/gemma-4-e4b/measure.py --turns 4 --max-tokens 32

    # The 1.1 GB disk write: the cache-on chat without --disable-disk-caches, then stop the
    # server (Ctrl+C); its log's `SAVED ... MB total` line gives the size written
    make model RAPID_MLX_VERSION=1.0.1 DISK_CACHES=
    uv run python deep-dish/gemma-4-e4b/measure.py --turns 4 --max-tokens 32
    # Start it again the same way: a `LOADED ... entries` line would show the load (expected
    # on 1.0.1 per the code; seen only on 1.1.0 and later starts)

    uv tool install rapid-mlx==1.1.0

    # Memory at rest on 1.1.0 (the README and the take-home), one start each: the multimodal
    # path, then text only. Read metal.active_memory_gb before any request.
    make model TEXT_ONLY=
    curl -s localhost:9000/v1/status
    make model
    curl -s localhost:9000/v1/status

    # Speed table, Gemma column
    make model MLX_ARGS="--disable-prefix-cache"
    uv run python deep-dish/gemma-4-e4b/measure.py --tokens 3500 7000 14000 28000

    # Speed table, Nemotron column
    make model LLM_MODEL=nemotron-3.5-bolt-e4b-8bit MLX_ARGS="--disable-prefix-cache"
    uv run python deep-dish/gemma-4-e4b/measure.py --model nemotron-3.5-bolt-e4b-8bit --tokens 3500 7000 14000 28000

Each request prints one line: prompt tokens, time to first token, decode speed and the
server's memory from /v1/status. Only the standard library is used.
"""

import argparse
import json
import time
import urllib.request

# A filler paragraph: the text does not matter, only the prompt length.
PARAGRAPH = (
    "The pizzeria opens at five. Orders arrive by phone and by chat. The oven holds twelve "
    "pizzas, and each pizza bakes for ninety seconds. Drivers leave every ten minutes. "
)
TOKENS_PER_PARAGRAPH = 35  # for Gemma; the server reports the true count


def ask(base: str, model: str, messages: list, max_tokens: int) -> tuple[str, dict]:
    """Send one streamed request; return the reply and its timings."""
    body = json.dumps(
        {
            "model": model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": 0,
            "stream": True,
            "stream_options": {"include_usage": True},
        }
    ).encode()
    request = urllib.request.Request(
        f"{base}/v1/chat/completions", body, {"Content-Type": "application/json"}
    )
    start = time.time()
    first = None
    usage = {}
    text = []
    with urllib.request.urlopen(request, timeout=900) as response:
        for line in response:
            line = line.decode().strip()
            if not line.startswith("data:") or line.endswith("[DONE]"):
                continue
            chunk = json.loads(line[5:])
            usage = chunk.get("usage") or usage
            for choice in chunk.get("choices", []):
                if piece := (choice.get("delta") or {}).get("content"):
                    first = first or time.time()
                    text.append(piece)
    end = time.time()
    out = usage.get("completion_tokens", len(text))
    return "".join(text), {
        "prompt_tokens": usage.get("prompt_tokens"),
        "cached_tokens": (usage.get("prompt_tokens_details") or {}).get("cached_tokens"),
        "ttft_s": round(first - start, 2) if first else None,
        # Decode speed counts the tokens after the first, so prefill time stays out of it.
        "decode_tok_s": round((out - 1) / (end - first), 1) if first and out > 1 else None,
    }


def memory(base: str) -> dict:
    """The server's own memory numbers: peak, in use, and freed buffers kept for reuse."""
    with urllib.request.urlopen(f"{base}/v1/status", timeout=10) as response:
        return json.load(response).get("metal") or {}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=9000, help="the port of `make model`")
    parser.add_argument("--model", default="gemma-4-e4b-4bit", help="the name the server serves")
    parser.add_argument(
        "--tokens",
        type=int,
        nargs="+",
        default=[7000, 14000, 28000],
        help="approximate prompt lengths to time",
    )
    parser.add_argument(
        "--turns",
        type=int,
        default=0,
        help="instead, run one chat of this many turns on a 7K-token start",
    )
    parser.add_argument("--max-tokens", type=int, default=64, help="reply length per request")
    args = parser.parse_args()
    base = f"http://localhost:{args.port}"

    def report(label: str, timings: dict) -> None:
        print(json.dumps({"run": label, **timings, "metal": memory(base)}))

    report("rest", ask(base, args.model, [{"role": "user", "content": "Hi"}], 1)[1])
    if args.turns:
        # The real replies go back into the history, so each turn starts with the one before.
        messages = [
            {
                "role": "user",
                "content": PARAGRAPH * (7000 // TOKENS_PER_PARAGRAPH)
                + "\nWhen does the pizzeria open?",
            }
        ]
        for turn in range(1, args.turns + 1):
            reply, timings = ask(base, args.model, messages, args.max_tokens)
            report(f"turn {turn}", timings)
            messages += [
                {"role": "assistant", "content": reply},
                {"role": "user", "content": PARAGRAPH * 5 + "\nHow long does a pizza bake?"},
            ]
    else:
        for n in args.tokens:
            prompt = (
                PARAGRAPH * (n // TOKENS_PER_PARAGRAPH)
                + "\nSummarise the text above in one sentence."
            )
            report(
                f"{n} tokens",
                ask(base, args.model, [{"role": "user", "content": prompt}], args.max_tokens)[1],
            )


if __name__ == "__main__":
    main()
