"""Measure how often the agent does what the customer asks.

    python -m agent_observability.evaluate.measure run [SCENARIO] [CHATS] [CATCH] [RECEIPT] [CONSENT] [TEMPERATURE]
        3 batches of CHATS chats (10); CATCH: the host's checks (catch.py), on (default:
        all), claim (the claim check only) or off; RECEIPT: on adds the shop's receipt to
        each answer, off (default) does not; CONSENT: on locks orders to the customer's
        yes in code (host.py), off (default) leaves the approval to the prompt
    python -m agent_observability.evaluate.measure read [DIR]    count again from the records in DIR

Each chat of a scenario sends the same customer messages, from its page in customers/
(customers/wording/: one wish in several wordings; SCENARIO=wording/bbq-plain). Each
one comes with an expectation: a business rule written as a check on the events of its turn
(events.py). A turn counts only when its action was possible: the meal deal needs a pizza, a
side and a drink in the cart. The turns that were possible and missed are listed, for a
person to read, with what the host's checks caught (catch.py) and how each one failed: the
first step of the turn that went wrong (failures.py). The chats that ended with what the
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
from agent_observability.evaluate import ends, failures
from agent_observability.observe import conditions as stamp
from agent_observability.observe.events import by_turn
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


def outcomes(steps: list[Step], scenario: tuple[Expectation, ...]) -> list[str]:
    """For each expectation: 'done', 'missed' (possible, not done) or 'not possible'."""
    events = by_turn(steps)
    result = []
    for turn, expectation in enumerate(scenario, start=1):
        first = [step for step in steps if step["turn"] == turn][:1]
        if not first or not possible(expectation, first[0]["record"]["before"]):
            result.append("not possible")  # also a turn that the record does not reach
        elif (
            all(made(events[turn], e) for e in expectation.then)
            and not any(made(events[turn], e) for e in expectation.never)
            and (not expectation.total or quotes_total(steps, turn))
        ):
            result.append("done")
        else:
            result.append("missed")
    return result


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


async def record(
    folder: Path,
    name: str,
    chats: int,
    catch: str,
    host: tuple[tuple[Check, ...], bool],
    temperature: float | None,
    consent: bool = False,
    batches: int = BATCHES,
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
                    for expectation in scenario:
                        await agent.send(expectation.says)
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
    print(
        f"{conditions['model']}, temperature {conditions['temperature']},"
        f" checks {catch}, receipt {receipt}, consent {consent}"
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
        print(
            f"of the other {len(other)}, {asked} stopped on a question from the bot, which a script does"
        )
        print("not answer. Read them: one more message may do it, or the reply claims it is done.")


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
            turns = {
                f"{batch.name} {chat.stem}": [s for s in load(chat)[1] if s["turn"] == t]
                for chat in sorted(batch.glob("chat*.jsonl"))
            }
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
    column: list[list[int]],
    failed: list[Counter[str]],
    waited: defaultdict[int, list[float]],
) -> list[str]:
    """Add one chat to its batch's [done, possible] per turn, label its misses and keep the
    wait of each turn; return one line per missed turn."""
    session, steps = load(chat)
    for t, seconds in waits(steps).items():
        if t <= len(scenario):
            waited[t].append(seconds)
    missed = []
    for t, outcome in enumerate(outcomes(steps, scenario)):
        if outcome == "not possible":
            continue
        column[t][1] += 1
        if outcome == "done":
            column[t][0] += 1
            continue
        of_turn = [s for s in steps if s["turn"] == t + 1]
        how = failures.label(of_turn, tools(session))
        failed[t][how] += 1
        reply = " ".join((of_turn[-1]["model"]["text"] or "").split())
        missed.append(f"{chat.parent.name} {chat.stem} turn {t + 1}  [{how}]  {reply}")
    return missed


def report(folder: Path) -> None:
    """Count done turns out of possible turns, per batch, and list the misses."""
    conditions = read_conditions(folder)
    scenario = customer_of(conditions)
    batches = sorted(folder.glob("batch*"))
    table = [[[0, 0] for _ in batches] for _ in scenario]  # [done, possible]
    failed: list[Counter[str]] = [Counter() for _ in scenario]  # labels of the missed turns
    waited: defaultdict[int, list[float]] = defaultdict(list)  # turn: seconds, every chat
    missed = []
    for b, batch in enumerate(batches):
        column = [row[b] for row in table]
        for chat in sorted(batch.glob("chat*.jsonl")):
            missed += tally(chat, scenario, column, failed, waited)
    print(f"records: {folder}\ndone of possible")
    print("turn  " + "".join(f"{b.name:>9}" for b in batches) + "    total")
    for t, row in enumerate(table):
        done, possible = sum(c[0] for c in row), sum(c[1] for c in row)
        cells = "".join(f"{f'{c[0]}/{c[1]}':>9}" for c in row)
        print(f"{t + 1:>4}  {cells}  {done:>3}/{possible:<3} {scenario[t].says}")
    print_ends(batches, ends.wanted(conditions.get("scenario", "order")))
    print_told(batches, scenario)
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
    """Record a run from the arguments: [SCENARIO] [CHATS] [CATCH] [RECEIPT] [CONSENT] [TEMPERATURE]."""
    if len(args) > 6:
        raise SystemExit(__doc__)
    # SCENARIO, CHATS, CATCH, RECEIPT, CONSENT, TEMPERATURE (the profile's)
    defaults = ["order", "10", "on", "off", "off", ""]
    name, chats, catch, receipt, consent, temperature = args + defaults[len(args) :]
    customer(name)  # an unknown customer or a key a page does not know stops here, before the model
    ends.wanted(name)
    try:
        host = host_options(catch, receipt, CHECKS)
        locked = consent_option(consent)
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc
    # A page in a subfolder (wording/bbq-plain) gets one run folder, not a folder in a folder.
    folder = RUNS / f"{datetime.now():%Y%m%d-%H%M%S}-{name.replace('/', '-')}"
    # A temperature here replaces the one of the profile, for this run only.
    sampling = float(temperature) if temperature else settings.llm_temperature
    asyncio.run(record(folder, name, int(chats), catch, host, sampling, locked))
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
