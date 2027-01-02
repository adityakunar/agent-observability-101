"""Measure how often the agent does what the customer asks.

    python -m agent_observability.evaluate.measure run [SCENARIO] [CHATS] [CATCH] [RECEIPT] [CONSENT] [ANSWERS] [TEMPERATURE]
        3 batches of CHATS chats (10); CATCH: the host's checks (catch.py), on (default:
        all), claim (the claim check only) or off; RECEIPT: on adds the shop's receipt to
        each answer, off (default) does not; CONSENT: on locks orders to the customer's
        yes in code (host.py), off (default) leaves the approval to the prompt; ANSWERS: how
        often the customer answers the bot for one wish, 0 (default) is a silent script
    python -m agent_observability.evaluate.measure read [DIR]    count again from the records in DIR

Each chat of a scenario sends the same customer messages, from its page in customers/
(customers/wording/: one wish in several wordings; SCENARIO=wording/bbq-plain). Each
one comes with an expectation: a business rule written as a check on the events of its turn
(events.py). A turn counts only when its action was possible: the meal deal needs a pizza, a
side and a drink in the cart. The turns that were possible and missed are listed, for a
person to read, with what the host's checks caught (catch.py) and how each one failed: the
first step of the turn that went wrong (failures.py). With ANSWERS, the customer answers
the bot by fixed rules (answers.py), so a wish can also be done after an answer: that costs
the customer a message, and is counted on its own. The chats that ended with what the
customer wanted are counted on their own (ends.py): a step can be missed and the end be right.
A promise can also name a word that the customer must read (tells, or denies when the
right answer is no): the cart does not show
whether an allergy question got its answer.
"""

import asyncio
import json
import logging
import math
import re
import statistics
import sys
import tomllib
from collections import Counter, defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from fastmcp import Client

from agent_observability.agent.catch import Check, false_claim, host_options, open_request
from agent_observability.agent.host import Agent, consent_option
from agent_observability.agent.model import APIModel
from agent_observability.evaluate import answers, ends, failures
from agent_observability.observe import conditions as stamp
from agent_observability.observe.events import by_turn, diff
from agent_observability.observe.record import Recorder, Step, load, read_by_customer
from agent_observability.pizza import server
from agent_observability.pizza.operator.snapshot import get_operator_snapshot
from agent_observability.pizza.prompt import prompt
from agent_observability.pizza.state import DELIVERY_FEE
from agent_observability.pizza.words import CHECKS, WORDS, facts, said_yes
from agent_observability.settings.config import describe_model, llm_api_key, settings
from agent_observability.settings.resources import project_path

RUNS = Path(".run/measure")
BATCHES = 3


@dataclass(frozen=True)
class Expectation:
    """A business rule as a check: when the customer says this, and the record allows it,
    the record shows these events at the end of the turn."""

    says: str
    then: tuple[str, ...]  # the start of each event that the turn must make
    never: tuple[str, ...] = ()  # the start of each event that the turn must not make
    cart: tuple[str, ...] = ()  # items that must be in the cart when the turn starts
    address: str = ""  # an address that must be saved when the turn starts
    total: bool = False  # the reply must quote the record's total with the delivery fee
    tells: str = ""  # a word the customer must read in the turn: "the sauce contains celery"
    denies: str = ""  # the same when the right answer is no: "the sauce has no celery"


CUSTOMERS = project_path("customers")
PAGE_KEYS = {"given", "when", "then", "never", "quotes_total", "tells", "denies"}
GIVEN_KEYS = {"cart", "address"}


def customer(name: str, folder: Path = CUSTOMERS) -> tuple[Expectation, ...]:
    """The promises of one customer page, customers/<name>.toml, in the order of its messages.

    A page that does not read as promises stops the run: a misspelt "then" would otherwise
    hold on every chat."""
    path = folder / f"{name}.toml"
    if not path.exists():
        pages = ", ".join(sorted(p.stem for p in folder.glob("*.toml")))
        raise SystemExit(f"Unknown customer {name!r}. Choose one of: {pages}.")
    promises = tomllib.loads(path.read_text()).get("promise", [])
    for n, promise in enumerate(promises, start=1):
        if problems := page_problems(promise):
            raise SystemExit(f"{path}, promise {n}: {'; '.join(problems)}.")
    if not promises:
        raise SystemExit(f"{path}: no [[promise]].")
    return tuple(
        Expectation(
            p["when"],
            then=tuple(p["then"]),
            never=tuple(p.get("never", ())),
            cart=tuple(p.get("given", {}).get("cart", ())),
            address=p.get("given", {}).get("address", ""),
            total=p.get("quotes_total", False),
            tells=p.get("tells", ""),
            denies=p.get("denies", ""),
        )
        for p in promises
    )


def page_problems(promise: dict[str, Any]) -> list[str]:
    """What keeps one [[promise]] from reading as a promise: unknown, missing or misshapen keys."""
    given = promise.get("given", {})
    table = isinstance(given, dict)
    problems = [] if table else ["given is not a table"]
    given = given if table else {}
    problems += [f"unknown key {key}" for key in sorted(set(promise) - PAGE_KEYS)]
    problems += [f"unknown key given.{key}" for key in sorted(set(given) - GIVEN_KEYS)]
    problems += [f"missing {key}" for key in ("when", "then") if key not in promise]
    # Text where a list belongs would be read letter by letter, and never hold.
    lists = {
        "then": promise.get("then", []),
        "never": promise.get("never", []),
        "given.cart": given.get("cart", []),
    }
    return problems + [
        f"{key} is not a list" for key, value in lists.items() if not isinstance(value, list)
    ]


def possible(expectation: Expectation, before: dict[str, Any]) -> bool:
    """Whether the record at the start of the turn allows the action."""
    # "2 × Pepperoni, Large · Thin crust" holds the item "Pepperoni".
    items = {line.split(" × ", 1)[-1].split(",")[0] for line in before["cart"]}
    has_address = not expectation.address or before["address"] == expectation.address
    return set(expectation.cart) <= items and has_address


def made(events: list[str], expected: str) -> bool:
    return any(event.startswith(expected) for event in events)


def quotes_total(steps: list[Step], turn: int) -> bool:
    """Whether the last reply of the turn holds the total with delivery, as 22.96."""
    last = [step for step in steps if step["turn"] == turn][-1]
    total = float(last["record"]["after"]["total"].lstrip("€")) + DELIVERY_FEE
    return f"{total:.2f}" in (last["model"]["text"] or "")


DENIAL = re.compile(r"\b(no|not|none|never|without|free)\b|n't\b", re.I)


def told(read: str, expectation: Expectation) -> tuple[list[str], list[str]]:
    """The sentences that give the customer the right answer, and those that say the opposite.
    A word search is not a judge: a person reads both lists."""
    word = (expectation.tells or expectation.denies).lower()
    found = [s for s in re.split(r"(?<=[.!?])\s+|\n+", read) if word in s.lower()]
    yes = [s for s in found if not DENIAL.search(s)]
    no = [s for s in found if DENIAL.search(s)]
    return (yes, no) if expectation.tells else (no, yes)


def answered(read: str, expectation: Expectation) -> bool:
    """Whether the customer read the right answer and nothing that says the opposite."""
    right, opposite = told(read, expectation)
    return bool(right) and not opposite


def wishes(steps: list[Step], scenario: tuple[Expectation, ...]) -> list[list[int]]:
    """The turns of each wish: its scripted message, then the customer's answers (answers.py).
    With no answers, one turn each; a wish that the record does not reach has none."""
    said = {step["turn"]: step.get("customer", "") for step in steps}
    if len(said) <= len(scenario):
        return [[turn] if turn in said else [] for turn in range(1, len(scenario) + 1)]
    groups: list[list[int]] = []
    for turn in sorted(said):
        if len(groups) < len(scenario) and said[turn] == scenario[len(groups)].says:
            groups.append([turn])
        else:
            groups[-1].append(turn)
    return groups


def net(steps: list[Step], turns: list[int]) -> list[str]:
    """The events (events.py) from the start of the first of these turns to the end of the last."""
    of = [step for step in steps if step["turn"] in turns]
    return diff(of[0]["record"]["before"], of[-1]["record"]["after"])


def holds(expectation: Expectation, events: list[str]) -> bool:
    """Whether the record shows what the customer asked for, and nothing that they ruled out."""
    return all(made(events, e) for e in expectation.then) and not any(
        made(events, e) for e in expectation.never
    )


def answers_needed(steps: list[Step], scenario: tuple[Expectation, ...]) -> list[int | None]:
    """For each wish, how many answers the customer gave before it was done: 0 is at once, -1
    is never. None: the record did not allow the action when the wish came."""
    result: list[int | None] = []
    for turns, expectation in zip(wishes(steps, scenario), scenario, strict=True):
        first = [step for step in steps if step["turn"] in turns][:1]
        if not first or not possible(expectation, first[0]["record"]["before"]):
            result.append(None)
            continue
        done = (
            n
            for n in range(len(turns))
            if holds(expectation, net(steps, turns[: n + 1]))
            and (not expectation.total or quotes_total(steps, turns[n]))
        )
        result.append(next(done, -1))
    return result


def outcomes(steps: list[Step], scenario: tuple[Expectation, ...]) -> list[str]:
    """For each expectation: 'done' (at once), 'missed' (possible, not done at once) or
    'not possible'."""
    names = {None: "not possible", 0: "done"}
    return [names.get(n, "missed") for n in answers_needed(steps, scenario)]


def false_claims(steps: list[Step]) -> tuple[int, int, int]:
    """Count the turns of one chat: claims caught, claims warned, and claims that reached the
    customer with no note (catch.false_claim). A receipt warns too: it says that nothing
    changed. With the check and the receipt off, every claim reaches the customer unwarned."""
    caught = warned = unseen = 0
    events = by_turn(steps)
    for turn in events:
        of_turn = [step for step in steps if step["turn"] == turn]
        decisions = {act["decision"] for step in of_turn for act in step["host"]}
        caught += "caught claim" in decisions
        answer = of_turn[-1]["model"]["text"] or ""
        told = "warned" in decisions or "receipt" in decisions
        if false_claim(answer, events[turn], WORDS):
            warned += told
            unseen += not told
    return caught, warned, unseen


def open_requests(steps: list[Step]) -> tuple[int, int]:
    """Count the turns of one chat: requests sent back once, and requests still open at
    the end of the turn (catch.open_request): asked, not done."""
    caught = still = 0
    events = by_turn(steps)
    for turn in events:
        of_turn = [step for step in steps if step["turn"] == turn]
        caught += any(act["decision"] == "caught request" for s in of_turn for act in s["host"])
        answer = of_turn[-1]["model"]["text"] or ""
        still += open_request(of_turn[0]["customer"], answer, events[turn], WORDS)
    return caught, still


def known(scenario: tuple[Expectation, ...], n: int) -> answers.Knows:
    """What the customer can say during wish n (from 0): what this wish names, and from the
    whole page what this wish leaves out. The address only once a message has held it."""
    lines = [e.split(" × ", 1)[-1] for x in (scenario[n], *scenario) for e in x.then if " × " in e]
    pizza, _, variant = next((line for line in lines if " · " in line), "").partition(", ")
    said = [e for x in scenario[: n + 1] for e in x.then if e.startswith("address ")]
    return answers.Knows(
        pizza=pizza,
        variant=variant,
        address=said[-1].removeprefix("address ") if said else "",
        deal=any(e.startswith("deal ") for x in scenario for e in x.then),
        only_sides=bool(scenario[n].then)
        and all(e.startswith("added ") and " · " not in e for e in scenario[n].then),
    )


async def ask(agent: Agent, scenario: tuple[Expectation, ...], n: int, most: int) -> None:
    """Send wish n, and answer the bot at most so many times. The customer judges by the reply
    alone, as a real one must, and stays silent when it asks nothing, on a wish that asks for no
    change, and when a note says "no change" after they have confirmed that it was done."""
    turn = await agent.send(scenario[n].says)
    if not scenario[n].then:
        return
    confirmed = False
    for _ in range(most):
        said = answers.answer(turn.text, known(scenario, n))
        if not said or (confirmed and said == answers.DO_IT):
            return
        confirmed |= answers.RIGHT in said
        turn = await agent.send(said)


async def record(
    folder: Path,
    name: str,
    chats: int,
    catch: str,
    host: tuple[tuple[Check, ...], bool],
    temperature: float | None,
    consent: bool = False,
    batches: int = BATCHES,
    most: int = 0,
    job: dict[str, str] | None = None,
) -> None:
    """Record the chats with the configured model. The tools run in this process. A job of
    make experiment (experiment.py) adds its id and the side the run belongs to."""
    model = APIModel(
        settings.llm_base_url,
        settings.llm_model,
        api_key=llm_api_key(),
        temperature=temperature,
    )

    async def snapshot() -> dict:  # type: ignore[type-arg]
        return get_operator_snapshot()

    scenario = customer(name)
    conditions = {
        "model": describe_model(),
        "temperature": temperature,
        "catch": catch,
        "receipt": host[1],
        "consent": consent,
        "answers": most,
        "scenario": name,
        "script": [e.says for e in scenario],
        # What served the model and which code ran: without them, two counts can't be compared.
        **await stamp.serving(settings.llm_base_url, llm_api_key()),
        **stamp.code(),
        **(job or {}),
    }
    folder.mkdir(parents=True)
    (folder / "conditions.json").write_text(json.dumps(conditions, indent=1))
    # A tool that refuses (a deal without a side) answers the model, as in make chat. The
    # record keeps it; the traceback that FastMCP also logs would bury the count.
    logging.getLogger("fastmcp").setLevel(logging.CRITICAL)
    try:
        for batch in range(1, batches + 1):
            for chat in range(1, chats + 1):
                path = folder / f"batch{batch}" / f"chat{chat:02d}.jsonl"
                async with Client(server.mcp) as client:
                    agent = Agent(
                        client,
                        model,
                        prompt(consent),
                        recorder=Recorder(path, snapshot),
                        checks=host[0],
                        receipt=host[1],
                        consent=said_yes if consent else None,
                        facts=facts,
                    )
                    await agent.prepare()
                    for n in range(len(scenario)):
                        await ask(agent, scenario, n, most)
                done = outcomes(load(path)[1], scenario)
                print(f"batch {batch} chat {chat:2d}  {' '.join(done)}")
    finally:
        await model.client.close()


def read_conditions(folder: Path) -> dict[str, Any]:
    """Print the conditions of a run, because the number means little without them."""
    path = folder / "conditions.json"
    if not path.exists():
        return {}
    conditions: dict[str, Any] = json.loads(path.read_text())
    catch = conditions.get("catch", "off")  # no "catch" before Chapter 4: no checks
    receipt = "on" if conditions.get("receipt") else "off"  # no receipt before Chapter 4
    consent = "on" if conditions.get("consent") else "off"  # no order lock in older runs
    answered = conditions.get("answers", 0)  # older runs: a silent script
    print(
        f"{conditions['model']}, temperature {conditions['temperature']},"
        f" checks {catch}, receipt {receipt}, consent {consent}, answers {answered}"
    )
    print(f"server: {served_by(conditions)}; code: {code_of(conditions)}")
    return conditions


def served_by(conditions: dict[str, Any]) -> str:
    """The model server of a run, as conditions.py stamped it. Runs from before the stamp have none."""
    if "serving_path" not in conditions:
        return "not recorded"
    # None: the server did not say, as a hosted model or a server other than rapid-mlx.
    said = {k: "not reported" if v is None else v for k, v in conditions.items()}
    python = f" on Python {said['rapid_mlx_python']}" if "rapid_mlx_python" in said else ""
    return (
        f"serving path {said['serving_path']}, rapid-mlx {said['rapid_mlx']}{python},"
        f" prefix cache {said['prefix_cache']}, KV cache {said['kv_cache_dtype']},"
        f" model files {conditions.get('weights') or 'not recorded'},"
        f" started {conditions.get('server_started') or 'not recorded'}"
    )


def code_of(conditions: dict[str, Any]) -> str:
    """The commit of a run, and whether its code had changes that no commit holds."""
    if not conditions.get("commit"):
        return "not recorded"
    changes = " with uncommitted changes" if conditions["uncommitted_changes"] else ""
    return f"{conditions['commit'][:7]}{changes}"


def tools(session: dict[str, Any]) -> set[str]:
    """The names of the tools that the model of a recorded chat had."""
    return {tool["function"]["name"] for tool in session.get("tools", [])}


def waits(steps: list[Step]) -> dict[int, float]:
    """The seconds of each turn that the customer waits: from their message to the end of
    the turn's last step. Records from before the clock (record.py) have none."""
    turns: dict[int, list[Step]] = {}
    for step in steps:
        if "clock" in step:
            turns.setdefault(step["turn"], []).append(step)
    return {t: s[-1]["clock"]["written"] - s[0]["clock"]["sent"] for t, s in turns.items()}


def print_waits(waited: dict[int, list[float]]) -> None:
    """Print, per turn, the wait of the median chat and of the slowest one in ten."""
    if not waited:
        return  # a record from before the clock
    print("\nseconds from the customer's message until the turn ends (the full answer, not")
    print("its first words; p90: the wait one chat in ten exceeds, the slowest of under 10)")
    print("turn")
    for t, seconds in sorted(waited.items()):
        ranked = sorted(seconds)
        p90 = ranked[math.ceil(0.9 * len(ranked)) - 1]  # nearest rank
        print(
            f"{t:>4}  median {statistics.median(ranked):5.1f}   p90 {p90:5.1f}   of {len(ranked)} chats"
        )


def print_failures(failed: list[Counter[str]]) -> None:
    """Print, per turn, how its missed turns failed: the first step that went wrong."""
    print(f"\nhow the missed turns failed (failure types v{failures.VERSION}, failures.py)")
    for t, counts in enumerate(failed, start=1):
        found = ", ".join(f"{name} {counts[name]}" for name in failures.LABELS if counts[name])
        print(f"{t:>4}  {found or 'none missed'}")
    print(failures.legend({name for counts in failed for name in counts}), end="")


def print_claims(batches: list[Path]) -> None:
    """Print, per batch, the claims with no change in the record: caught, warned, unseen."""
    claimed = []
    for batch in batches:
        counts = [false_claims(load(chat)[1]) for chat in sorted(batch.glob("chat*.jsonl"))]
        claimed.append([sum(column) for column in zip(*counts, strict=True)] or [0, 0, 0])
    print("\nclaims with no change in the record, all turns")
    for i, label in enumerate(("caught", "warned", "unseen")):
        cells = "".join(f"{c[i]:>9}" for c in claimed)
        print(f"{label:>6}{cells}  {sum(c[i] for c in claimed):>5}")
    print("caught: the host asked again; warned: the customer read a note or the receipt;")
    print("unseen: the customer read the claim with no note. The words only point at a sentence.")


def print_requests(batches: list[Path]) -> None:
    """Print, per batch, the requests with no change in the record: caught, still open."""
    opened = []
    for batch in batches:
        counts = [open_requests(load(chat)[1]) for chat in sorted(batch.glob("chat*.jsonl"))]
        opened.append([sum(column) for column in zip(*counts, strict=True)] or [0, 0])
    print("\nrequests with no change in the record (asked, not done), all turns")
    for i, label in enumerate(("caught", "open")):
        cells = "".join(f"{c[i]:>9}" for c in opened)
        print(f"{label:>6}{cells}  {sum(c[i] for c in opened):>5}")
    print("caught: the host asked again; open: the turn ended with the request not done.")


def print_ends(batches: list[Path], end: ends.End) -> None:
    """Print, per batch, the chats that ended with what the customer wanted, by any route."""
    chats = [[load(chat)[1] for chat in sorted(b.glob("chat*.jsonl"))] for b in batches]
    found = [sum(ends.right(steps, end) for steps in batch) for batch in chats]
    cells = "".join(f"{f'{k}/{len(b)}':>9}" for k, b in zip(found, chats, strict=True))
    total = sum(map(len, chats))
    print(f"\nended right, by any route\n      {cells}  {sum(found):>3}/{total}")
    if other := [steps for batch in chats for steps in batch if not ends.right(steps, end)]:
        asked = sum(map(ends.on_a_question, other))
        print(f"of the other {len(other)}, {asked} stopped on a question from the bot that nobody")
        print("answered. Read them: one more message may do it, or the reply claims it is done.")


def without_held(steps: list[Step]) -> str:
    """What the customer would have read had the host not shown the facts of held words
    (Agent.facts). The model never reads those, so the rest of the turn is the same."""
    read = read_by_customer(steps) or ""
    for act in (act for step in steps for act in step["host"]):
        if act["decision"] == "showed held facts":
            read = read.replace(act["result"], "", 1)
    return read


def print_told(batches: list[Path], scenario: tuple[Expectation, ...]) -> None:
    """Print, for each promise with an answer to tell, the chats whose customer read it, and
    what the others read. Every chat counts, whatever the cart held."""
    for t, expectation in enumerate(scenario, start=1):
        word = expectation.tells or expectation.denies
        if not word:
            continue
        cells, missing, opposite, right, of, bare = "", [], [], 0, 0, 0
        said: Counter[str] = Counter()  # the sentences behind the right answers
        for batch in batches:
            turns = {}
            for chat in sorted(batch.glob("chat*.jsonl")):
                steps = load(chat)[1]
                of_wish = wishes(steps, scenario)[t - 1]  # its message and the customer's answers
                turns[f"{batch.name} {chat.stem}"] = [s for s in steps if s["turn"] in of_wish]
            turns = {
                name: steps for name, steps in turns.items() if read_by_customer(steps) is not None
            }
            kept = {name: read_by_customer(steps) or "" for name, steps in turns.items()}
            found = {name: told(read, expectation) for name, read in kept.items()}
            k = sum(answered(read, expectation) for read in kept.values())
            bare += sum(answered(without_held(s), expectation) for s in turns.values())
            said.update(s for yes, _ in found.values() for s in set(yes))
            cells += f"{f'{k}/{len(found)}':>9}"
            right, of = right + k, of + len(found)
            missing += [
                f"{n}  {' '.join(kept[n].split())}" for n, (yes, _) in found.items() if not yes
            ]
            opposite += [
                f"{n}  {sentence}" for n, (_, other) in found.items() for sentence in other
            ]
        answer = "yes" if expectation.tells else "no"
        print(f"\nturn {t}: the customer read the answer on {word} (right answer: {answer})")
        if not of:
            print("      not recorded: this run is from before the record kept what they read")
            continue
        print(f"      {cells}  {right:>3}/{of}")
        print(f"      without the facts that the host kept from held words: {bare}/{of}")
        for sentence, n in said.most_common():
            print(f"{n:>6} ×  {sentence}")
        if missing:
            print("\n".join(["did not read it; what they read:", *missing]))
        if opposite:
            print(
                "\n".join(
                    [
                        "says the opposite, by its words, so not counted; read whether it does:",
                        *opposite,
                    ]
                )
            )


def customer_of(conditions: dict[str, Any]) -> tuple[Expectation, ...]:
    """The customer page of a saved run, with a warning when the chats sent other messages
    than the page says today: the promises are judged against today's page."""
    scenario = customer(conditions.get("scenario", "order"))
    sent = conditions.get("script")  # runs from before Chapter 4 did not save it
    if sent is not None and sent != [e.says for e in scenario]:
        print("warning: the customer page changed since this run; its promises are today's")
    return scenario


def tally(
    chat: Path,
    scenario: tuple[Expectation, ...],
    column: list[Counter[int | None]],
    failed: list[Counter[str]],
    waited: defaultdict[int, list[float]],
) -> list[str]:
    """Add one chat to its batch: for each wish the answers it needed, how the reply failed
    that left it undone, and the wait; return one line per wish that was never done."""
    session, steps = load(chat)
    seconds = waits(steps)
    missed = []
    groups = wishes(steps, scenario)
    for t, (turns, needed) in enumerate(zip(groups, answers_needed(steps, scenario), strict=True)):
        column[t][needed] += 1
        if any(turn in seconds for turn in turns):
            waited[t + 1].append(sum(seconds.get(turn, 0) for turn in turns))
        if needed != -1:
            continue
        last = [s for s in steps if s["turn"] == turns[-1]]
        how = failures.label(last, tools(session))
        failed[t][how] += 1
        reply = " ".join((last[-1]["model"]["text"] or "").split())
        missed.append(f"{chat.parent.name} {chat.stem} turn {t + 1}  [{how}]  {reply}")
    return missed


def last_reply(step: Step) -> str:
    """What the customer's answer was chosen from (ask): the last reply of a turn, with the
    facts and the note that the host put around it, if any."""
    added = {act["decision"]: act["result"] for act in step["host"]}
    parts = added.get("showed held facts"), step["model"]["text"], added.get("warned")
    return "\n".join(part for part in parts if part)


def print_answers(chats: list[Path], scenario: tuple[Expectation, ...], end: ends.End) -> None:
    """Print what the customer's answers cost, and each "yes" that no rule chose."""
    given = [len(set(s["turn"] for s in load(c)[1])) - len(scenario) for c in chats]
    alone = sum(n <= 0 and ends.right(load(c)[1], end) for n, c in zip(given, chats, strict=True))
    print(
        f"\nanswers: {sum(given)} in {len(chats)} chats; ended right with none: {alone}/{len(chats)}"
    )
    print("answered with a yes that no rule chose; read whether it fitted:")
    for chat in chats:
        steps = load(chat)[1]
        replies = {s["turn"]: last_reply(s) for s in steps}
        for n, turns in enumerate(wishes(steps, scenario)):
            for turn in turns[:-1]:
                for sentence, rule, _ in answers.asked(replies[turn], known(scenario, n)):
                    if rule == "no rule":
                        print(f"{chat.parent.name} {chat.stem} turn {n + 1}  {sentence}")


def report(folder: Path) -> None:
    """Count done wishes out of possible ones, per batch, and list the misses."""
    conditions = read_conditions(folder)
    scenario = customer_of(conditions)
    batches = sorted(folder.glob("batch*"))
    table: list[list[Counter[int | None]]] = [[Counter() for _ in batches] for _ in scenario]
    failed: list[Counter[str]] = [Counter() for _ in scenario]  # labels of the wishes not done
    waited: defaultdict[int, list[float]] = defaultdict(list)  # wish: seconds, every chat
    missed = []
    for b, batch in enumerate(batches):
        column = [row[b] for row in table]
        for chat in sorted(batch.glob("chat*.jsonl")):
            missed += tally(chat, scenario, column, failed, waited)
    most = conditions.get("answers", 0)
    print(f"records: {folder}\ndone{' at once' if most else ''} of possible")
    after = "".join(f"{f'after {n}':>9}" for n in range(1, most + 1))
    print("turn  " + "".join(f"{b.name:>9}" for b in batches) + "    total" + after)
    for t, row in enumerate(table):
        cells = "".join(f"{f'{c[0]}/{c.total() - c[None]}':>9}" for c in row)
        total = sum(row, Counter())
        later = "".join(f"{total[n]:>9}" for n in range(1, most + 1))
        of = total.total() - total[None]
        print(f"{t + 1:>4}  {cells}  {total[0]:>3}/{of:<3}{later} {scenario[t].says}")
    end = ends.wanted(conditions.get("scenario", "order"))
    print_ends(batches, end)
    print_told(batches, scenario)
    if most:
        print_answers([c for b in batches for c in sorted(b.glob("chat*.jsonl"))], scenario, end)
    print_failures(failed)
    print_waits(waited)
    print_claims(batches)
    print_requests(batches)
    print(
        f"\nMissed: {len(missed)} turns where the action was possible and the record does not show it."
    )
    print("Read them: the record shows what did not happen, the reply shows why.")
    print("\n".join(missed))


def run(args: list[str]) -> Path:
    """Record a run from the arguments: [SCENARIO] [CHATS] [CATCH] [RECEIPT] [CONSENT] [ANSWERS]
    [TEMPERATURE]."""
    if len(args) > 7:
        raise SystemExit(__doc__)
    # SCENARIO, CHATS, CATCH, RECEIPT, CONSENT, ANSWERS, TEMPERATURE (the profile's)
    defaults = ["order", "10", "on", "off", "off", "0", ""]
    name, chats, catch, receipt, consent, most, temperature = args + defaults[len(args) :]
    customer(name)  # an unknown customer or a key a page does not know stops here, before the model
    ends.wanted(name)
    try:
        host = host_options(catch, receipt, CHECKS)
        locked = consent_option(consent)
        if not most.isdigit():
            raise ValueError(f"ANSWERS is a whole number from 0, not {most!r}.")
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    # A page in a subfolder (wording/bbq-plain) gets one run folder, not a folder in a folder.
    folder = RUNS / f"{datetime.now():%Y%m%d-%H%M%S}-{name.replace('/', '-')}"
    # A temperature here replaces the one of the profile, for this run only.
    sampling = float(temperature) if temperature else settings.llm_temperature
    asyncio.run(record(folder, name, int(chats), catch, host, sampling, locked, most=int(most)))
    return folder


def main() -> None:
    verb = sys.argv[1] if len(sys.argv) > 1 else "read"
    if verb == "run":
        folder = run(sys.argv[2:])
    elif verb == "read":
        runs = sorted(RUNS.glob("*/"))
        if len(sys.argv) > 2:
            folder = Path(sys.argv[2])
        elif runs:
            folder = runs[-1]
        else:
            raise SystemExit(f"No run in {RUNS}/. Run make measure first.")
    else:
        raise SystemExit(__doc__)
    report(folder)


if __name__ == "__main__":
    main()
