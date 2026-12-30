"""Compare the two sides of one change for a customer: is it better, and what broke?

    make compare BEFORE=<run> AFTER=<run>

BEFORE and AFTER are saved runs of make measure, each one folder or several joined by
commas (their chats are pooled). For each promise of the customer page it prints both
counts with their 95% interval, the gap with its 95% interval, and one word:

- better / worse: the gap's interval does not reach zero
- can't tell: it does; the line says about how many chats per side would settle it
- broke: a "never" event appeared in the AFTER runs. A never promise is also printed with
  the highest rate its count still allows: 0 of 30 does not prove 0%.

When the customer answered the bot (ANSWERS, answers.py), a promise counts as done by the end
of the answers, and the line under it says how often it was done at once: the difference is
what it cost the customer to get it.

The line "end" does the same for what the customer is left with (ends.py). Read it first: a
promise that moved while the end did not is a different route, not a better result.

Under each promise, indented, a line per kind of miss (failures.py) counts it on both sides,
with the gap and no word: the promise carries the verdict, and a kind that moved is read as
a side effect, or as the target that an experiment was run for.

Before any word, it names every condition that differs between the two sides
(conditions.json), and each that differs inside one side, then the prompt and tools whose
text differs, with the lines that changed (texts.py). Runs that were not one job of
make experiment carry a warning: a side can drift between runs. Exit code 1 means no
pass: not one change, or a promise got worse or broke. So the command is a release check.
"""

import json
import math
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from agent_observability.evaluate import ends, texts
from agent_observability.evaluate.failures import LABELS, VERSION, label, legend
from agent_observability.evaluate.measure import (
    Expectation,
    answers_needed,
    customer_of,
    made,
    net,
    tools,
    wishes,
)
from agent_observability.observe.record import load

Z = 1.96  # 95%
POWER = 0.84  # 80% chance to see a real gap of the size seen


def wilson(k: int, n: int) -> tuple[float, float]:
    """The 95% interval of a rate k/n (Wilson score): honest at 0 of n and n of n."""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    centre = p + Z * Z / (2 * n)
    spread = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n))
    scale = 1 + Z * Z / n
    return max(0.0, (centre - spread) / scale), min(1.0, (centre + spread) / scale)


def newcombe(k1: int, n1: int, k2: int, n2: int) -> tuple[float, float, float]:
    """The gap after minus before, with its 95% interval (Newcombe, from two Wilson intervals)."""
    p1, p2 = k1 / n1, k2 / n2
    (l1, u1), (l2, u2) = wilson(k1, n1), wilson(k2, n2)
    gap = p2 - p1
    return gap, gap - math.hypot(p2 - l2, u1 - p1), gap + math.hypot(u2 - p2, p1 - l1)


def chats_needed(p1: float, p2: float) -> int:
    """About how many chats per side would call a gap this size, 4 times in 5."""
    if p1 == p2:
        return 0
    return math.ceil((Z + POWER) ** 2 * (p1 * (1 - p1) + p2 * (1 - p2)) / (p2 - p1) ** 2)


@dataclass
class Count:
    """One promise on one side: done by the end of the customer's answers, possible, and
    possible with a never event."""

    done: int = 0
    possible: int = 0
    never: int = 0
    failed: Counter[str] = field(default_factory=Counter)  # how the missed turns failed
    after: Counter[int] = field(default_factory=Counter)  # done, by the answers it took: 0 at once


def count(folders: list[Path], scenario: tuple[Expectation, ...]) -> list[Count]:
    """Pool the chats of the folders, promise by promise."""
    counts = [Count() for _ in scenario]
    for chat in sorted(c for folder in folders for c in folder.glob("batch*/chat*.jsonl")):
        session, steps = load(chat)
        rows = zip(
            counts,
            scenario,
            wishes(steps, scenario),
            answers_needed(steps, scenario),
            strict=True,
        )
        for c, expectation, turns, needed in rows:
            if needed is None:
                continue
            c.possible += 1
            c.never += any(made(net(steps, turns), e) for e in expectation.never)
            if needed >= 0:
                c.done += 1
                c.after[needed] += 1
            else:  # what the last reply did, after every answer
                c.failed[label([s for s in steps if s["turn"] == turns[-1]], tools(session))] += 1
    return counts


def count_ends(folders: list[Path], end: ends.End) -> Count:
    """Pool the chats of the folders: how many ended with what the customer wanted."""
    chats = [load(c)[1] for folder in folders for c in folder.glob("batch*/chat*.jsonl")]
    return Count(done=sum(ends.right(steps, end) for steps in chats), possible=len(chats))


# The side a run of make experiment belongs to differs between the sides by design. The start
# of the server gets a line of its own (starts): a new version always needs a new start.
FREE = {"side", "server_started"}


def conditions(folder: Path) -> dict[str, Any]:
    path = folder / "conditions.json"
    return json.loads(path.read_text()) if path.exists() else {}


def chats_of(runs: list[Path]) -> list[tuple[Path, bool]]:
    """Every saved chat of these runs, and whether its order lock was on (texts.recorded)."""
    return [
        (chat, bool(conditions(run).get("consent")))
        for run in runs
        for chat in sorted(run.glob("batch*/chat*.jsonl"))
    ]


def print_texts(before: list[Path], after: list[Path]) -> None:
    """Show the texts the model read that differ between the sides, and their changed lines:
    what a change of commit did to the prompt and the tools. No condition of its own: a
    commit or a switch did it."""
    try:
        b, a = texts.read(chats_of(before)), texts.read(chats_of(after))
    except ValueError as mixed:  # pooled runs of two versions: count them all the same
        print(f"texts the model read, inside one side: {mixed}")
        return
    if b is None or a is None:
        print("texts the model read: not recorded")
    else:
        print(f"texts the model read that differ: {', '.join(texts.changed(b, a)) or 'none'}")
        print("".join(f"  {line}\n" for line in texts.diff(b, a)), end="")


def not_compared(stamps: list[dict[str, Any]]) -> set[str]:
    """The conditions that are no change of their own. The model's files are one while any run
    is from before that stamp, or make promise-check could not judge older code: print_server
    says that they are not known. So is a switch that was off in every run: older or newer
    code may not stamp it at all."""
    free = FREE if all(c.get("weights") for c in stamps) else FREE | {"weights"}
    return free | {k for k in ("receipt", "answers") if not any(c.get(k) for c in stamps)}


def differences(before: list[dict[str, Any]], after: list[dict[str, Any]]) -> list[str]:
    """Every condition that differs between the two sides, or inside one of them. A run from
    before a condition was recorded differs too: nobody knows its value."""
    free = not_compared(before + after)
    found = []
    for name, side in (("before", before), ("after", after)):
        for key in sorted(set().union(*side) - free):
            values = {json.dumps(c.get(key)) for c in side}
            if len(values) > 1:
                found.append(f"inside {name}: {key} is {' and '.join(sorted(values))}")
    for key in sorted(set().union(*before, *after) - free):
        b, a = {json.dumps(c.get(key)) for c in before}, {json.dumps(c.get(key)) for c in after}
        if len(b) == len(a) == 1 and b != a:
            found.append(f"{key}: {b.pop()} before, {a.pop()} after")
    return found


def starts(stamps: list[dict[str, Any]]) -> list[str]:
    """The server starts behind these runs, oldest first. A start is worked out from the
    server's uptime, so two readings of the same one can fall in two neighbouring seconds."""
    found: list[datetime] = []
    for start in sorted(
        datetime.fromisoformat(s["server_started"]) for s in stamps if s.get("server_started")
    ):
        if not found or start - found[-1] > timedelta(seconds=2):
            found.append(start)
    return [start.isoformat() for start in found]


def verdict(b: Count, a: Count) -> tuple[str, str]:
    """The gap column and the word for one promise."""
    if not b.possible or not a.possible:
        return "", "no possible turn"
    gap, low, high = newcombe(b.done, b.possible, a.done, a.possible)
    cell = f"{round(100 * gap):+d} ({round(100 * low):+d}..{round(100 * high):+d})"
    if low > 0:
        return cell, "better"
    if high < 0:
        return cell, "worse"
    needed = chats_needed(b.done / b.possible, a.done / a.possible)
    return cell, f"can't tell: about {needed} chats per side" if needed else "no gap seen"


def rate(k: int, n: int) -> str:
    low, high = wilson(k, n)
    return f"{k}/{n} ({100 * low:.0f}-{100 * high:.0f}%)"


def python_known(conds: tuple[list[dict[str, Any]], list[dict[str, Any]]], one_job: bool) -> bool:
    """False when a server named its rapid-mlx but its Python was not recorded, across jobs:
    None on both sides would look the same, and that is not knowing. Inside one job both
    sides asked the same server, so its Python cannot differ between them."""
    if any(c.get("rapid_mlx") and c.get("rapid_mlx_python", "") is None for s in conds for c in s):
        if one_job:
            print("the server's Python was not recorded; one job, so the same server on both sides")
            return True
        print("the server's Python was not recorded, so it may differ: no verdict")
        return False
    return True


def print_server(conds: tuple[list[dict[str, Any]], list[dict[str, Any]]], one_job: bool) -> None:
    """What is known of the server behind each side, beyond the conditions that are compared."""
    if not one_job and any(c.get("rapid_mlx") and not c.get("weights") for s in conds for c in s):
        print("the model's exact files were not recorded for every run, so they may differ")
    for name, side in zip(("before", "after"), conds, strict=True):
        print(f"server started, {name}: {', '.join(starts(side)) or 'not recorded'}")


def one_change(conds: tuple[list[dict[str, Any]], list[dict[str, Any]]]) -> bool:
    """Print what differs between the two sides; return whether it is exactly one thing."""
    differ = differences(*conds)
    print("conditions that differ:" if differ else "conditions: the same on both sides")
    print("".join(f"  {line}\n" for line in differ), end="")
    jobs = {c.get("job") for c in conds[0] + conds[1]}
    one_job = len(jobs) == 1 and None not in jobs
    if not one_job:
        print("not one job: a side can drift between runs, so read a gap with care")
    print_server(conds, one_job)
    # Two changes give a gap two causes: count, but give no word.
    single = (
        len(differ) == 1 and not differ[0].startswith("inside") and python_known(conds, one_job)
    )
    if not single:
        print("not exactly one change, so no verdict: the counts follow for reading only")
    return single


def print_at_once(b: Count, a: Count) -> None:
    """Under a promise that sometimes took an answer: the count without any, and the gap."""
    if b.possible and a.possible and (b.after[0], a.after[0]) != (b.done, a.done):
        gap, low, high = newcombe(b.after[0], b.possible, a.after[0], a.possible)
        print(
            f"      at once, with no answer from the customer: {b.after[0]}/{b.possible} before,"
            f" {a.after[0]}/{a.possible} after,"
            f" gap {round(100 * gap):+d} ({round(100 * low):+d}..{round(100 * high):+d})"
        )


def print_failures(b: Count, a: Count) -> None:
    """Under a promise, one line per kind of miss: its count of the possible turns on each
    side, and the gap. A count with no word: the promise above carries the verdict."""
    for name in LABELS:
        if not (b.failed[name] or a.failed[name]):
            continue
        line = f"      {name} ({LABELS[name][0]}): {b.failed[name]}/{b.possible} before, {a.failed[name]}/{a.possible} after"
        if b.possible and a.possible:
            gap, low, high = newcombe(b.failed[name], b.possible, a.failed[name], a.possible)
            line += f", gap {round(100 * gap):+d} ({round(100 * low):+d}..{round(100 * high):+d})"
        print(line)


def print_never(e: Expectation, b: Count, a: Count) -> bool:
    """Print the never line of a promise that has one; return whether the after side kept it."""
    if not e.never:
        return True
    # Never means zero; a count of zero still allows a rate up to its upper bound.
    highest = 100 * wilson(a.never, a.possible)[1]
    word = "broke" if a.never else f"none, but the rate could still be up to {highest:.0f}%"
    print(
        f"      never {', '.join(e.never)}: {b.never}/{b.possible} before, {a.never}/{a.possible} after, {word}"
    )
    return not a.never


def print_end(b: Count, a: Count, single: bool) -> bool:
    """Print the line of what the customer is left with; return whether it did not get worse."""
    gap, word = verdict(b, a) if single else ("", "")
    print(f" end  {rate(b.done, b.possible):<16}{rate(a.done, a.possible):<16}{gap:<20}{word}")
    print("      end: what the customer is left with, by any route (ends.py); the turns say why")
    return word != "worse"


def compare(before: list[Path], after: list[Path]) -> bool:
    """Print the comparison; return whether it is one change, and nothing got worse or broke."""
    conds = [conditions(f) for f in before], [conditions(f) for f in after]
    names = {c.get("scenario", "order") for c in conds[0] + conds[1]}
    if len(names) != 1:
        raise SystemExit(f"The runs hold different customers: {', '.join(sorted(names))}.")
    scenario = customer_of(conds[0][0])
    single = one_change(conds)
    print_texts(before, after)
    ok = single
    print(f"\n{'turn':>4}  {'before':<16}{'after':<16}{'gap, points (95%)':<20}verdict")
    print(f"      indented: how the misses failed (failure types v{VERSION}); + is more misses")
    rows = zip(scenario, count(before, scenario), count(after, scenario), strict=True)
    found: set[str] = set()  # the kinds of miss seen, for the legend
    for turn, (e, b, a) in enumerate(rows, start=1):
        found |= {name for name in LABELS if b.failed[name] or a.failed[name]}
        gap, word = verdict(b, a) if single else ("", "")
        ok &= word != "worse"
        print(
            f"{turn:>4}  {rate(b.done, b.possible):<16}{rate(a.done, a.possible):<16}{gap:<20}{word}"
        )
        print_at_once(b, a)
        print_failures(b, a)
        ok &= print_never(e, b, a)
    end = ends.wanted(names.pop())
    ok &= print_end(count_ends(before, end), count_ends(after, end), single)
    if found:
        print("\nwhat each kind of miss means for the customer (severity, meaning):")
        print(legend(found), end="")
    return ok


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    before, after = ([Path(p) for p in arg.split(",")] for arg in sys.argv[1:])
    sys.exit(0 if compare(before, after) else 1)


if __name__ == "__main__":
    main()
