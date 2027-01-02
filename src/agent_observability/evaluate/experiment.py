"""Run one experiment: the same customers before and after one change, in one job.

    make experiment CONFIG=experiments/<name>.toml
    make experiment RUN=.run/experiments/<job>     compare a saved job again, no model needed

An experiment page names a question, the customers to run (all pages by default), the
switches of the BEFORE side, and the one switch that the AFTER side changes. For each
customer the job runs 3 batches a side, in the order before, after, after, before, before,
after: a model that drifts during the job then drifts on both sides alike. Each batch is a
make measure run with the job's id and its side in conditions.json; compare.py then sets
the two sides of each customer side by side. The job's counts are saved as result.json in its
folder: the one place a count is stored, from which pages.py builds figures and numbers.

Before the first chat the job checks the server against the page's [expect] and stops on
code with uncommitted changes: a count that cannot say what produced it cannot be compared.
"""

import asyncio
import json
import re
import sys
import tomllib
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any

from agent_observability.agent.catch import host_options
from agent_observability.agent.host import consent_option
from agent_observability.evaluate import ends, texts
from agent_observability.evaluate.compare import chats_of, compare, conditions, count, starts
from agent_observability.evaluate.measure import (
    CUSTOMERS,
    Expectation,
    customer,
    customer_of,
    false_claims,
    open_requests,
    outcomes,
    record,
    waits,
    wishes,
)
from agent_observability.observe import conditions as stamp
from agent_observability.observe.record import load
from agent_observability.pizza.words import CHECKS
from agent_observability.settings.config import llm_api_key, settings

RUNS = Path(".run/experiments")
ORDER = ("before", "after", "after", "before", "before", "after")  # 3 batches a side
PAGE_KEYS = {"question", "customers", "chats", "expect", "before", "after"}
SWITCHES = {"catch", "receipt", "consent", "answers", "temperature"}  # as make measure takes them
EXPECT_KEYS = {"serving_path", "rapid_mlx", "prefix_cache", "kv_cache_dtype"}


def page(path: Path) -> dict[str, Any]:
    """Read an experiment page; stop on anything that would make it two changes, or none."""
    if not path.exists():
        raise SystemExit(f"No experiment page at {path}.")
    p = tomllib.loads(path.read_text())
    if problems := shape_problems(p):
        raise SystemExit(f"{path}: {'; '.join(problems)}.")
    before = {
        "catch": "on",
        "receipt": "off",
        "consent": "off",
        "answers": 0,
        "temperature": settings.llm_temperature,
    }
    before |= p.get("before", {})
    after = before | p.get("after", {})
    if problems := page_problems(p, before, after):
        raise SystemExit(f"{path}: {'; '.join(problems)}.")
    # Every page in customers/, not its subfolders: the messy pages are a test of wording.
    names = p.get("customers") or sorted(c.stem for c in CUSTOMERS.glob("*.toml"))
    for name in names:
        customer(name)  # an unknown customer stops here, before the model
    return {**p, "customers": names, "chats": p.get("chats", 10), "sides": (before, after)}


def shape_problems(p: dict[str, Any]) -> list[str]:
    """Values of the wrong kind, found before the model rather than halfway through the job."""
    problems = [
        f"[{k}] is a table"
        for k in ("expect", "before", "after")
        if not isinstance(p.get(k, {}), dict)
    ]
    chats = p.get("chats", 10)
    if not isinstance(chats, int) or isinstance(chats, bool) or chats < 1:
        problems.append("chats is a whole number from 1")
    names = p.get("customers", [])
    if (
        not isinstance(names, list)
        or not all(isinstance(n, str) for n in names)
        or len(set(names)) < len(names)
    ):
        problems.append("customers is a list of different customer names")
    return problems


def page_problems(p: dict[str, Any], before: dict[str, Any], after: dict[str, Any]) -> list[str]:
    """Unknown keys, a missing question, and anything but exactly one changed switch."""
    problems = [f"unknown key {k}" for k in sorted(set(p) - PAGE_KEYS)]
    problems += [f"unknown switch {k}" for k in sorted(set(after) - SWITCHES)]
    problems += [f"unknown expect.{k}" for k in sorted(set(p.get("expect", {})) - EXPECT_KEYS)]
    if "question" not in p:
        problems.append("missing question")
    changed = [k for k in sorted(SWITCHES) if before.get(k) != after.get(k)]
    if len(changed) != 1:
        problems.append(f"[after] must change exactly one switch, not {len(changed)}")
    return problems + [problem for side in (before, after) if (problem := side_problem(side))]


def side_problem(switches: dict[str, Any]) -> str:
    """What make measure would refuse in one side's switches, or nothing."""
    try:
        host_options(switches.get("catch", ""), switches.get("receipt", ""), CHECKS)
        consent_option(switches.get("consent", ""))
    except ValueError as exc:
        return str(exc).rstrip(".")
    most = switches.get("answers")
    if not isinstance(most, int) or isinstance(most, bool) or most < 0:
        return "answers is a whole number from 0"
    t = switches.get("temperature")
    # None: the model profile leaves temperature out (a hosted model may reject one).
    if t is not None and (isinstance(t, bool) or not isinstance(t, int | float) or not 0 <= t <= 2):
        return "temperature is a number from 0 to 2, or left out"
    return ""


async def check_stamp(expect: dict[str, Any]) -> None:
    """Stop before the first chat if the server or the code is not what the page expects."""
    served = await stamp.serving(settings.llm_base_url, llm_api_key())
    wrong = [
        f"{k}: page {v!r}, server {served.get(k)!r}"
        for k, v in expect.items()
        if served.get(k) != v
    ]
    if stamp.code().get("uncommitted_changes"):
        wrong.append(
            "uncommitted changes: commit the code and the page, so the stamp names what ran"
        )
    if wrong:
        raise SystemExit("Not started. " + "; ".join(wrong) + ".")


async def run_job(folder: Path, experiment: dict[str, Any]) -> None:
    """Record every customer's batches, sides interleaved."""
    await check_stamp(experiment.get("expect", {}))
    for name in experiment["customers"]:
        for n, side in enumerate(ORDER, start=1):
            switches = experiment["sides"][side == "after"]
            host = host_options(switches["catch"], switches["receipt"], CHECKS)
            print(f"{name}: batch {n} of {len(ORDER)}, {side}")
            await record(
                folder / name.replace("/", "-") / f"{n}-{side}",
                name,
                experiment["chats"],
                switches["catch"],
                host,
                switches["temperature"],
                consent_option(switches["consent"]),
                batches=1,
                most=switches["answers"],
                job={"job": folder.name, "side": side},
            )


def report(folder: Path) -> bool:
    """Compare the two sides of each customer of a job; return whether all passed."""
    ok = True
    for name in sorted(p.name for p in folder.iterdir() if p.is_dir()):
        runs = sorted((folder / name).iterdir())
        print(f"\n== {name}")
        ok &= compare(
            [r for r in runs if r.name.endswith("before")],
            [r for r in runs if r.name.endswith("after")],
        )
    return ok


Chat = list[dict[str, Any]]  # the steps of one chat
Scenario = tuple[Expectation, ...]  # what one customer's turns should change


def turn_counts(runs: list[Path], chats: list[Chat], scenario: Scenario) -> list[dict[str, Any]]:
    """Each wish of one side: done at once of possible, done after 1, 2 ... answers, how the
    rest failed, and what it cost."""
    turns = []
    groups = [wishes(chat, scenario) for chat in chats]
    for t, c in enumerate(count(runs, scenario)):
        turn: dict[str, Any] = {"done": c.after[0], "possible": c.possible}
        if later := max(c.after, default=0):
            turn["after"] = [c.after[n] for n in range(1, later + 1)]
        if c.never:
            turn["never"] = c.never
        if c.failed:
            turn["missed"] = dict(c.failed)
        # The cost, summed over the side's chats: model requests, and seconds from each of the
        # customer's messages to the end of its turn.
        pairs = list(zip(chats, groups, strict=True))
        turn["requests"] = sum(s["turn"] in g[t] for chat, g in pairs for s in chat)
        seconds = [(waits(chat), g[t]) for chat, g in pairs]
        turn["seconds"] = round(sum(w.get(n, 0) for w, turns in seconds for n in turns), 1)
        turns.append(turn)
    return turns


def side_counts(runs: list[Path], scenario: Scenario, end: ends.End) -> dict[str, Any]:
    """One side of one customer, summed over its batches."""
    chats = [load(c)[1] for r in runs for c in sorted(r.glob("batch*/chat*.jsonl"))]
    claims = [sum(c) for c in zip(*map(false_claims, chats), strict=True)] or [0, 0, 0]
    asks = [sum(c) for c in zip(*map(open_requests, chats), strict=True)] or [0, 0]
    given = [max(0, len({s["turn"] for s in c}) - len(scenario)) for c in chats]
    by_effort = Counter(n for n, c in zip(given, chats, strict=True) if ends.right(c, end))
    return {
        "chats": len(chats),
        # Chats with every turn done, and chats that ended right by any route (ends.py).
        "whole": sum(set(outcomes(c, scenario)) == {"done"} for c in chats),
        "ended_right": sum(ends.right(c, end) for c in chats),
        # The same chats by the messages that the customer typed beyond the script.
        "ended_right_by_answers": [by_effort[n] for n in range(max(by_effort, default=0) + 1)],
        "turns": turn_counts(runs, chats, scenario),
        # False claims in the final answers: sent back, read with a note, read without.
        "claims": dict(zip(("caught", "warned", "unseen"), claims, strict=True)),
        # Open requests (asked, not done): sent back, still open at the turn's end.
        "asks": dict(zip(("caught", "open"), asks, strict=True)),
    }


def shared(stamps: list[dict[str, Any]]) -> dict[str, Any]:
    """What every batch shares. What differs between them is the experiment's one change."""
    same = {k: v for k, v in stamps[0].items() if all(s.get(k) == v for s in stamps)}
    found = {k: v for k, v in same.items() if k not in ("script", "job")}
    if began := starts(stamps):  # a list, because the server can restart during a job
        found["server_started"] = began
    return found


def result(folder: Path) -> dict[str, Any]:
    """What a job found, as counts only. Intervals and verdicts are worked out from the
    counts where they are shown, so they cannot go stale beside them."""
    day = re.match(r"(\d{4})(\d\d)(\d\d)-", folder.name)
    found: dict[str, Any] = {"job": folder.name, "date": "-".join(day.groups()) if day else None}
    stamps: list[dict[str, Any]] = []
    for name in sorted(p.name for p in folder.iterdir() if p.is_dir()):
        found[name] = {}
        for side in ("before", "after"):
            runs = sorted(r for r in (folder / name).iterdir() if r.name.endswith(side))
            stamps += [conditions(r) for r in runs]
            found[name][side] = side_counts(
                runs, customer_of(stamps[-1]), ends.wanted(stamps[-1]["scenario"])
            )
    found["conditions"] = shared(stamps)
    # Which prompt and tools the model read (texts.py), so a later change shows on the pages.
    found["texts"] = texts.recorded(chats_of(sorted(folder.glob("*/*/"))))
    return found


def main() -> None:
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    path = Path(sys.argv[1])
    if path.is_dir():  # a saved job
        folder = path
    else:
        experiment = page(path)
        folder = RUNS / f"{datetime.now():%Y%m%d-%H%M%S}-{path.stem}"
        print(f"{experiment['question']}\njob: {folder}")
        asyncio.run(run_job(folder, experiment))
    ok = report(folder)
    (folder / "result.json").write_text(json.dumps(result(folder), indent=1) + "\n")
    print(f"\ncounts saved: {folder / 'result.json'}")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
