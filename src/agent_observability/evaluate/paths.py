"""Show the paths that one turn took through many saved chats, and where they part.

    python -m agent_observability.evaluate.paths FOLDER[,FOLDER...] TURN

Each chat of a run sends the same message, so the first step where a done chat and a missed
one differ is the place to look for the cause. The paths are printed as a tree: the number
of chats, then the step. Each path ends with one chat to read (make inspect VERB=show).

A path holds the tools that ran, what the host did, and the kind of each answer. An answer
is sorted by words (catch.py), which only point at a sentence. Whether the turn is done
comes from the business record alone (measure.py).
"""

import sys
from pathlib import Path

from agent_observability.agent.catch import claims
from agent_observability.evaluate.measure import customer_of, outcomes, read_conditions
from agent_observability.observe.events import diff
from agent_observability.observe.record import Step, load
from agent_observability.pizza.words import WORDS


def path(steps: list[Step], outcome: str) -> tuple[str, ...]:
    """The path of one turn. A done turn ends at its last change: what the bot says after it
    no longer decides the outcome."""
    if outcome == "done":
        changed = [
            i for i, s in enumerate(steps, 1) if diff(s["record"]["before"], s["record"]["after"])
        ]
        steps = steps[: changed[-1]] if changed else steps
    start = steps[0]["record"]["before"]
    found = []
    for step in steps:
        text = step["model"]["text"] or ""
        if text.strip() and not step["model"]["calls"]:
            found.append(said(text, bool(diff(start, step["record"]["after"]))))
        for act in step["host"]:
            ran = act["decision"] == "ran"
            found.append(act["tool"] if ran else f"host: {act['decision']} {act.get('tool', '')}")
    return (*(name.strip() for name in found), outcome)


def said(text: str, changed: bool) -> str:
    """The kind of an answer: a claim with no change in the record, a question, or other."""
    if changed:
        return "says"
    if claims(text, WORDS):
        return "says it is done, nothing changed"
    return "asks" if "?" in text else "says"


def tree(chats: list[tuple[tuple[str, ...], str]], depth: int = 0) -> list[str]:
    """The paths as indented lines, the largest branch first. chats: each path and its chat."""
    branches: dict[str, list[tuple[tuple[str, ...], str]]] = {}
    for steps, chat in chats:
        if len(steps) > depth:
            branches.setdefault(steps[depth], []).append((steps, chat))
    lines = []
    for name, of_branch in sorted(branches.items(), key=lambda b: -len(b[1])):
        steps, chat = of_branch[0]
        example = f"  ({chat})" if len(steps) == depth + 1 else ""
        lines.append(f"{len(of_branch):>3}  {'  ' * depth}{name}{example}")
        lines += tree(of_branch, depth + 1)
    return lines


def main() -> None:
    if len(sys.argv) != 3 or not sys.argv[2].isdigit():
        raise SystemExit(__doc__)
    turn = int(sys.argv[2])
    chats, impossible, asked = [], 0, set()
    for folder in map(Path, sys.argv[1].split(",")):
        scenario = customer_of(read_conditions(folder))
        if not 1 <= turn <= len(scenario):
            raise SystemExit(f"{folder}: this customer has turns 1 to {len(scenario)}.")
        asked.add(scenario[turn - 1].says)
        for file in sorted(folder.glob("batch*/chat*.jsonl")):
            steps = load(file)[1]
            outcome = outcomes(steps, scenario)[turn - 1]
            if outcome == "not possible":
                impossible += 1
                continue
            of_turn = [s for s in steps if s["turn"] == turn]
            # With the run folder in front: several runs can hold a batch1/chat01.
            name = f"{folder.name}/{file.parent.name}/{file.stem}"
            chats.append((path(of_turn, outcome), name))
    if len(asked) > 1:
        raise SystemExit("These runs send different messages in this turn: show them apart.")
    done = sum(steps[-1] == "done" for steps, _ in chats)
    print(f"\nturn {turn}: {asked.pop()}")
    print(f"{len(chats)} chats where it was possible, {done} done; {impossible} where it was not\n")
    print("\n".join(tree(chats)))


if __name__ == "__main__":
    main()
